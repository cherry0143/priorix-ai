"""Connecting, importing and disconnecting Gmail, against a stand-in for Google."""
import base64
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.models import Conversation, Email, Embedding, ExtractedEntity, GmailConnection, Prediction, Workflow
from app.services.gmail_client import SCOPE, GmailClient, to_email_input
from app.services.gmail_service import same_mailbox
from tests.conftest import cookie_for
from tests.integration.test_api import analyze, error

NOW = datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc)
encode = lambda text, charset="utf-8": base64.urlsafe_b64encode(text.encode(charset)).decode().rstrip("=")  # noqa: E731


def mail(n, body="Please send the invoice by tomorrow.", days_ago=1.0, subject=None, html=None, **headers):
    parts = [{"mimeType": "text/plain", "body": {"data": encode(body)}}] if body else []
    if html:
        parts.append({"mimeType": "text/html", "body": {"data": encode(html)}})
    parts.append({"mimeType": "application/pdf", "filename": "a.pdf", "body": {"attachmentId": "x"}})
    fields = {"From": f"Person {n} <p{n}@example.com>", "To": "Me <owner@example.com>", "Subject": subject or f"Case {n}", "Message-ID": f"<g{n}@x>", **headers}
    return {"id": f"g{n}", "internalDate": str(int((NOW - timedelta(days=days_ago)).timestamp() * 1000)), "snippet": "snippet",
            "payload": {"mimeType": "multipart/mixed", "headers": [{"name": k, "value": v} for k, v in fields.items()], "parts": parts}}


class FakeGoogle:
    def __init__(self):
        self.address, self.scope, self.messages, self.calls = "owner@example.com", SCOPE, [], []
        self.person = {"sub": "g-1", "email": "Owner@gmail.com", "email_verified": True}
        self.token_error = None
        self.fail_message: httpx.Response | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, query = request.url.path, request.url.params
        self.calls.append((request.method, path))
        if path == "/token":
            if self.token_error:
                return httpx.Response(400, json={"error": self.token_error, "error_description": "private detail"})
            form = parse_qs(request.content.decode())
            if form["grant_type"] == ["authorization_code"]:
                assert form["code_verifier"][0]
                return httpx.Response(200, json={"access_token": "access", "refresh_token": "refresh-secret", "scope": self.scope})
            assert form["refresh_token"] == ["refresh-secret"]
            return httpx.Response(200, json={"access_token": "access"})
        if path == "/v1/userinfo":
            return httpx.Response(200, json=self.person)
        if path == "/revoke":
            return httpx.Response(200)
        assert request.method == "GET" and request.headers["authorization"] == "Bearer access"  # mail is only ever read
        if path.endswith("/profile"):
            return httpx.Response(200, json={"emailAddress": self.address})
        if path.endswith("/messages"):
            assert query["labelIds"] == "INBOX"
            since = int(query["q"].removeprefix("after:")) * 1000
            found = sorted((m for m in self.messages if int(m["internalDate"]) >= since), key=lambda m: -int(m["internalDate"]))
            start = int(query.get("pageToken", 0))
            page = {"messages": [{"id": m["id"]} for m in found[start:start + 2]]}  # small pages, to use paging
            return httpx.Response(200, json=page | ({"nextPageToken": str(start + 2)} if start + 2 < len(found) else {}))
        if self.fail_message:
            response, self.fail_message = self.fail_message, None
            return response
        found = [m for m in self.messages if m["id"] == path.rsplit("/", 1)[1]]
        return httpx.Response(200, json=found[0]) if found else httpx.Response(404)

    def fetched(self):
        return sum("/messages/" in path for _, path in self.calls)


@pytest.fixture
def google(container, monkeypatch):
    fake = FakeGoogle()
    container.gmail.client = GmailClient("id", "client-secret", "http://localhost:8000/api/v1/gmail/callback", httpx.Client(transport=httpx.MockTransport(fake)), 0)
    monkeypatch.setattr(container.gmail, "start_sync", container.gmail.sync)  # no threads: each test waits for the result
    monkeypatch.setattr(container.gmail, "start", lambda: None)
    return fake


def start(client):
    url = client.post("/api/v1/gmail/connect").json()["url"]
    return url, {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def connect(client, state=None):
    state = state or start(client)[1]["state"]
    response = client.get("/api/v1/gmail/callback", params={"state": state, "code": "abc"}, follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].removeprefix("http://localhost:5173/settings?")


def status(client):
    return client.get("/api/v1/gmail").json()


# ---------------------------------------------------------------- connecting
def test_connect_asks_only_to_read_and_imports_the_inbox(client, google, container):
    google.messages = [mail(1), mail(2, days_ago=3), mail(3, days_ago=45)]
    url, asked = start(client)
    assert url.startswith("https://accounts.google.com/") and asked["scope"] == SCOPE and asked["login_hint"] == "owner@example.com" and "client-secret" not in url
    assert connect(client, asked["state"]) == "gmail=connected"
    now = status(client)
    assert now["address"] == "owner@example.com" and now["last_error"] is None and not now["syncing"] and now["last_synced_at"]
    assert {i["subject"] for i in client.get("/api/v1/emails").json()["items"]} == {"Case 1", "Case 2"}  # the third is older than 30 days
    assert {m for m, path in google.calls if "/gmail/" in path} == {"GET"}
    with container.session_factory() as db:
        assert "refresh-secret" not in db.scalars(select(GmailConnection)).one().encrypted_token
    assert container.settings.token_key_file.stat().st_mode & 0o777 == 0o600


def test_only_the_mailbox_of_the_signed_in_address(client, google):
    google.address = "someone.else@example.com"
    assert connect(client) == "gmail_error=wrong_account"
    assert status(client)["address"] is None and ("POST", "/revoke") in google.calls


@pytest.mark.parametrize("a,b,same", [("asha.r+app@gmail.com", "AshaR@googlemail.com", True), ("a@gmail.com", "b@gmail.com", False), ("a.b@work.example", "ab@work.example", False)])
def test_same_mailbox(a, b, same):
    assert same_mailbox(a, b) is same


def test_demo_account_and_missing_setup(settings, container, client):
    error(client.post("/api/v1/gmail/connect"), 503, "service_unavailable")
    assert not status(client)["configured"] and status(client)["available"]
    with TestClient(create_app(settings, container), cookies=cookie_for(container, "demo@priorix.local", is_admin=False)) as demo:
        error(demo.post("/api/v1/gmail/connect"), 403, "forbidden")
        assert not status(demo)["available"]


def test_an_answer_is_accepted_once_and_only_from_the_same_user(settings, container, client, google):
    state = start(client)[1]["state"]
    with TestClient(create_app(settings, container), cookies=cookie_for(container, "other@example.com", is_admin=False)) as other:
        assert connect(other, state) == "gmail_error=expired"
        assert status(other)["address"] is None
    assert connect(client, "invented") == "gmail_error=expired"  # not the answer this browser waits for, which also ends the attempt
    state = start(client)[1]["state"]
    assert connect(client, state) == "gmail=connected"
    assert connect(client, state) == "gmail_error=expired"  # used up
    client.cookies.clear()
    signed_out = client.get("/api/v1/gmail/callback", params={"state": state, "code": "abc"}, follow_redirects=False)
    assert signed_out.headers["location"] == "http://localhost:5173/login?error=expired"


def test_refused_permission(client, google):
    google.scope = "openid"
    assert connect(client) == "gmail_error=no_permission"
    refused = client.get("/api/v1/gmail/callback", params={"error": "access_denied", "state": "x"}, follow_redirects=False)
    assert refused.headers["location"].endswith("gmail_error=no_permission")


# ---------------------------------------------------------------- importing
def test_later_syncs_fetch_only_new_mail(client, google):
    google.messages = [mail(1), mail(2)]
    connect(client)
    before = google.fetched()
    google.messages.append(mail(3, body="Any update?", days_ago=0.1, subject="Re: Case 1", **{"From": "p1@example.com", "In-Reply-To": "<g1@x>"}))
    assert client.post("/api/v1/gmail/sync").status_code == 202
    assert google.fetched() == before + 1
    page = client.get("/api/v1/emails").json()
    assert page["total"] == 3 and page["items"][0]["message_count"] == 2  # joined its conversation


def test_first_import_takes_the_newest_up_to_the_limit(client, google, container):
    container.settings.gmail_first_messages = 3
    google.messages = [mail(n, days_ago=n) for n in range(1, 6)]
    connect(client)
    assert {i["subject"] for i in client.get("/api/v1/emails").json()["items"]} == {"Case 1", "Case 2", "Case 3"}


def test_a_busy_gmail_is_retried(client, google):
    google.messages, google.fail_message = [mail(1)], httpx.Response(429)
    connect(client)
    assert client.get("/api/v1/emails").json()["total"] == 1


def test_ended_permission_asks_to_reconnect_and_keeps_the_emails(client, google, container):
    google.messages = [mail(1)]
    connect(client)
    google.token_error = "invalid_grant"
    client.post("/api/v1/gmail/sync")
    now = status(client)
    assert now["needs_reconnect"] and "Connect Gmail again" in now["last_error"] and "private detail" not in now["last_error"]
    error(client.post("/api/v1/gmail/sync"), 409, "conflict")
    calls = len(google.calls)
    container.gmail.sync_due()
    assert len(google.calls) == calls and client.get("/api/v1/emails").json()["total"] == 1
    google.token_error = None
    assert connect(client) == "gmail=connected" and not status(client)["needs_reconnect"]


def test_disabled_api_is_explained(client, google):
    google.messages = [mail(1)]
    google.fail_message = httpx.Response(403, json={"error": {"errors": [{"reason": "accessNotConfigured"}]}})
    connect(client)
    now = status(client)
    assert "not enabled" in now["last_error"] and not now["needs_reconnect"] and now["last_synced_at"] is None
    client.post("/api/v1/gmail/sync")  # the first import starts again, from 30 days back
    assert client.get("/api/v1/emails").json()["total"] == 1 and status(client)["last_error"] is None


def test_scheduled_sync_waits_for_the_interval(client, google, container):
    connect(client)
    google.messages = [mail(1)]
    container.gmail.sync_due()
    assert client.get("/api/v1/emails").json()["total"] == 0
    container.gmail._of(status_owner(container)).attempted = float("-inf")
    container.gmail.sync_due()
    assert client.get("/api/v1/emails").json()["total"] == 1


def status_owner(container):
    with container.session_factory() as db:
        return db.scalars(select(GmailConnection.owner_id)).one()


# ---------------------------------------------------------------- disconnecting
def test_disconnect_keeps_or_deletes_imported_mail(settings, container, client, google):
    kept = analyze(client).json()
    google.messages = [mail(1), mail(2, body="Any update?", subject="Re: Refund for ORD-10101", **{"From": "asha.rao@example.com", "In-Reply-To": "<m1@example.com>"})]
    with TestClient(create_app(settings, container), cookies=cookie_for(container, "other@example.com", is_admin=False)) as other:
        theirs = analyze(other, body="Please send the invoice by tomorrow.", subject="Case 1", sender="p1@example.com", message_id="<own@x>").json()
        connect(client)
        assert client.get("/api/v1/emails").json()["total"] == 3
        assert client.post("/api/v1/gmail/disconnect", json={}).json()["address"] is None
        assert client.get("/api/v1/emails").json()["total"] == 3 and google.calls[-1] == ("POST", "/revoke")
        connect(client)
        client.post("/api/v1/gmail/disconnect", json={"delete_emails": True}).raise_for_status()
        # The CSV email stays, without the imported reply; the other user keeps everything, similarity included.
        assert [i["id"] for i in client.get("/api/v1/emails").json()["items"]] == [kept["id"]]
        assert client.get(f"/api/v1/conversations/{kept['conversation']['id']}").json()["message_count"] == 1
        assert other.get(f"/api/v1/emails/{theirs['id']}").json()["prediction"] == theirs["prediction"]
    with container.session_factory() as db:
        count = lambda model: db.scalar(select(func.count()).select_from(model).execution_options(all_owners=True))  # noqa: E731
        assert (count(Email), count(Conversation), count(Prediction)) == (2, 2, 2)
        orphans = select(func.count()).select_from(ExtractedEntity).where(ExtractedEntity.email_id.not_in([kept["id"], theirs["id"]]))
        assert db.scalar(orphans) == 0 and count(Workflow) == len(kept["workflows"]) + len(theirs["workflows"])
        hashes = set(db.scalars(select(Email.text_hash), execution_options={"all_owners": True}))
        assert hashes <= set(db.scalars(select(Embedding.text_hash)))
        if db.bind.dialect.name == "sqlite":  # Postgres refuses broken references by itself
            assert not db.connection().exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    # Ids are reused by the database, so the similarity index must have been rebuilt.
    again = analyze(client, body="Please send the projector.", subject="Projector", message_id="<new@x>").json()
    assert client.get(f"/api/v1/emails/{again['id']}/similar", params={"minimum": 0}).json()["items"][0]["email_id"] == kept["id"]


# ---------------------------------------------------------------- reading one message
def read(message):
    return to_email_input(message, 200)


def test_message_text_and_headers():
    plain = read(mail(1, body="Hello\r\nthere", html="<p>Other</p>", References="<a@x> <b@x>", Cc="C <c@example.com>, broken"))
    assert plain.body == "Hello\nthere" and plain.references == ["<a@x>", "<b@x>"] and plain.recipients == ["owner@example.com", "c@example.com"]
    html = read(mail(1, body="", html="<style>" + "x" * 500 + "</style><p>Refund ₹500</p>"))
    assert html.body == "Refund ₹500"  # styles do not use up the length limit
    assert read(mail(1, subject="=?utf-8?B?4oK5NTAw?=")).subject == "₹500"
    assert len(read(mail(1, body="y" * 900)).body) == 200
    old = mail(1)
    old["payload"]["parts"][0] = {"mimeType": "text/plain", "headers": [{"name": "Content-Type", "value": "text/plain; charset=iso-8859-1"}], "body": {"data": encode("café", "latin-1")}}
    assert read(old).body == "café"
    assert read(mail(1, body="")).body == "snippet" and read(mail(1, **{"From": "not an address"})) is None
