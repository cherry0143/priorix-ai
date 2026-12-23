"""Sign-in, locked routes, and separation of one user's data from another's."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.models import Category, Conversation, Email, Feedback, IngestionJob, UserSession, Workflow
from app.services import accounts
from tests.conftest import cookie_for
from tests.integration.test_api import HEADER, ROWS, analyze, error, upload

OWNER = {"email": "Asha@Example.com", "password": "correct horse battery"}
PUBLIC = {"/health", "/ready", "/api/v1/auth/session", "/api/v1/auth/signup", "/api/v1/auth/login", "/api/v1/auth/logout", "/api/v1/gmail/callback", "/api/v1/auth/google/start", "/api/v1/auth/second-step", "/api/v1/demo/enter", "/api/v1/demo/reset"}


@pytest.fixture
def other(settings, container):
    """A second, ordinary user of the same server."""
    with TestClient(create_app(settings, container), cookies=cookie_for(container, "other@example.com", is_admin=False)) as test_client:
        yield test_client


# ---------------------------------------------------------------- signing in
def test_first_account_is_the_administrator_and_then_signup_closes(anonymous):
    assert anonymous.get("/api/v1/auth/session").json() == {"user": None, "second_step": False, "signup_open": True, "google": False, "demo": False}
    response = anonymous.post("/api/v1/auth/signup", json=OWNER)
    assert response.status_code == 201 and response.json()["user"]["email"] == "asha@example.com" and response.json()["user"]["is_admin"]
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "; secure" not in cookie
    assert anonymous.get("/api/v1/emails").status_code == 200
    error(anonymous.post("/api/v1/auth/signup", json={**OWNER, "email": "b@example.com"}), 403, "forbidden")


def test_signup_can_be_opened_for_ordinary_users(settings, container):
    with TestClient(create_app(settings, container)) as client:
        container.settings.allow_signup = True
        client.post("/api/v1/auth/signup", json=OWNER)
        second = client.post("/api/v1/auth/signup", json={**OWNER, "email": "b@example.com"}).json()
        assert second == {"user": {"id": second["user"]["id"], "email": "b@example.com", "is_admin": False}, "second_step": False, "signup_open": True, "google": False, "demo": False}
        error(client.post("/api/v1/auth/signup", json=OWNER), 409, "conflict")


def test_login_logout_and_stored_secrets(anonymous, container):
    anonymous.post("/api/v1/auth/signup", json=OWNER)
    token = anonymous.cookies["priorix_session"]
    with container.session_factory() as db:
        assert accounts.find_user(db, "asha@example.com").password_hash.startswith("$argon2id$")
        assert token not in {s.token_hash for s in db.scalars(select(UserSession))}
    assert anonymous.post("/api/v1/auth/logout").json()["user"] is None
    anonymous.cookies.set("priorix_session", token)  # a kept copy of the cookie no longer works
    error(anonymous.get("/api/v1/emails"), 401, "not_signed_in")
    wrong = error(anonymous.post("/api/v1/auth/login", json={**OWNER, "password": "wrong"}), 401, "invalid_credentials")
    assert wrong == error(anonymous.post("/api/v1/auth/login", json={**OWNER, "email": "nobody@example.com"}), 401, "invalid_credentials")
    secure = anonymous.post("/api/v1/auth/login", json=OWNER, headers={"Origin": "https://demo.example"})
    assert secure.status_code == 200 and "; secure" in secure.headers["set-cookie"].lower()


def test_password_rules_do_not_echo_the_password(anonymous):
    response = anonymous.post("/api/v1/auth/signup", json={**OWNER, "password": "short-pw"})
    error(response, 422, "validation_error")
    assert "short-pw" not in response.text


def test_password_guessing_is_paused(anonymous, container, monkeypatch):
    anonymous.post("/api/v1/auth/signup", json=OWNER)
    for _ in range(5):
        error(anonymous.post("/api/v1/auth/login", json={**OWNER, "password": "wrong"}), 401, "invalid_credentials")
    error(anonymous.post("/api/v1/auth/login", json=OWNER), 429, "too_many_attempts")
    later = container.clock.real_now() + timedelta(minutes=16)
    monkeypatch.setattr(container.clock, "real_now", lambda: later)
    assert anonymous.post("/api/v1/auth/login", json=OWNER).status_code == 200


def test_sessions_expire_and_a_new_password_ends_them(client, container, monkeypatch):
    assert client.get("/api/v1/emails").status_code == 200
    later = container.clock.real_now() + timedelta(days=2)
    with monkeypatch.context() as patch:
        patch.setattr(container.clock, "real_now", lambda: later)
        error(client.get("/api/v1/emails"), 401, "not_signed_in")
    with container.session_factory() as db:
        accounts.set_password(db, accounts.find_user(db, "owner@example.com"), "another good password")
        db.commit()
    error(client.get("/api/v1/emails"), 401, "not_signed_in")


def test_an_account_without_a_password_cannot_sign_in(anonymous, container):
    cookie_for(container, "demo@example.com", is_admin=False)
    for password in ("x", "None"):
        error(anonymous.post("/api/v1/auth/login", json={"email": "demo@example.com", "password": password}), 401, "invalid_credentials")


@pytest.mark.parametrize("headers,allowed", [
    ({}, True), ({"Sec-Fetch-Site": "same-origin", "Origin": "https://any-tunnel.example"}, True),
    ({"Sec-Fetch-Site": "same-site", "Origin": "http://localhost:5173"}, True),
    ({"Sec-Fetch-Site": "same-site", "Origin": "http://localhost:9999"}, False), ({"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"}, False)])
def test_other_websites_cannot_send_changes(client, headers, allowed):
    response = client.post("/api/v1/simulation/reset", headers=headers)
    assert response.status_code == 200 if allowed else error(response, 403, "cross_site")


# ---------------------------------------------------------------- locked routes
def test_every_other_route_needs_a_sign_in(anonymous):
    checked = 0
    for path, methods in anonymous.get("/openapi.json").json()["paths"].items():
        for method in methods:
            if path not in PUBLIC:
                url = path.replace("{job_id}", "x").replace("{", "").replace("}", "")
                for name in ("email_id", "conversation_id", "category_id", "workflow_id", "rule_id"):
                    url = url.replace(name, "1")
                error(anonymous.request(method.upper(), url), 401, "not_signed_in")
                checked += 1
    assert checked >= 24


def test_only_the_administrator_changes_shared_settings(client, other):
    new = {"name": "Travel", "description": "Trips", "default_department": "Admin", "default_action": "Book it"}
    error(other.post("/api/v1/categories", json=new), 403, "forbidden")
    category, rule = other.get("/api/v1/categories").json()[0], other.get("/api/v1/workflow-rules").json()[0]
    error(other.patch(f"/api/v1/categories/{category['id']}", json={"sla_hours": 1}), 403, "forbidden")
    error(other.patch(f"/api/v1/workflow-rules/{rule['id']}", json={"department": "X"}), 403, "forbidden")
    assert client.post("/api/v1/categories", json=new).status_code == 201


# ---------------------------------------------------------------- separation
def test_another_user_cannot_reach_anything(client, other):
    email = analyze(client).json()
    job = upload(client, HEADER + ROWS).json()
    url, task = f"/api/v1/emails/{email['id']}", email["workflows"][0]["id"]
    correction = {"email_id": email["id"], "corrected_priority": "LOW"}
    client.post("/api/v1/feedback", json=correction).raise_for_status()
    for method, path, body in [
        ("GET", url, None), ("GET", f"{url}/similar", None), ("GET", f"{url}/explain", None), ("POST", f"{url}/counterfactual", {"disabled_factors": ["deadline"]}),
        ("GET", f"/api/v1/conversations/{email['conversation']['id']}", None), ("GET", f"/api/v1/emails/upload/{job['id']}", None),
        ("PATCH", f"/api/v1/workflows/{task}", {"state": "RESOLVED"}), ("POST", "/api/v1/feedback", correction), ("GET", f"/api/v1/feedback/{email['id']}", None)]:
        error(other.request(method, path, json=body), 404, "not_found")
        assert client.request(method, path, json=body).status_code < 300, path
    for path in ("emails", "conversations", "conversations?status=OPEN", "workflows", "workflows?search=refund", "emails?search=refund", "emails?unresolved=true"):
        assert other.get(f"/api/v1/{path}").json()["total"] == 0, path
    assert len(other.get("/api/v1/emails/export.csv").text.splitlines()) == 1
    board = other.get("/api/v1/dashboard").json()
    assert all(not board[k] for k in ("total_emails", "by_priority", "by_category", "by_department", "needs_review", "human_corrections", "conversations",
                                      "open_conversations", "critical_unresolved", "workflow_states", "top_priority_emails")), board
    assert other.post("/api/v1/simulation/recalculate").json()["changed"] == 0
    assert other.post("/api/v1/simulation/advance", json={"hours": 5}).json()["open_cases_recalculated"] == 0


def test_the_same_message_is_analysed_separately_for_each_user(client, other):
    mine, theirs = analyze(client).json(), analyze(other)
    assert theirs.status_code == 201
    theirs = theirs.json()
    assert theirs["id"] != mine["id"] and theirs["conversation"]["id"] != mine["conversation"]["id"]
    assert not theirs["duplicate"]["is_duplicate"] and theirs["conversation"]["message_count"] == 1
    assert theirs["prediction"]["priority"]["score"] == mine["prediction"]["priority"]["score"]
    # A reply, a repeat and a similar message stay with the user who received them.
    reply = analyze(other, subject="Re: Refund for ORD-10101", body="Any update?", received_at="2026-12-16T10:00:00+05:30", message_id="<m2@example.com>", in_reply_to="<m1@example.com>").json()
    assert reply["conversation"]["id"] == theirs["conversation"]["id"]
    assert client.get(f"/api/v1/conversations/{mine['conversation']['id']}").json()["message_count"] == 1
    similar = other.get(f"/api/v1/emails/{reply['id']}/similar", params={"minimum": 0}).json()["items"]
    assert [i["email_id"] for i in similar] == [theirs["id"]]


def test_each_user_has_their_own_simulated_time(client, other):
    client.post("/api/v1/simulation/advance", json={"hours": 40, "start": "now"}).raise_for_status()
    assert client.get("/api/v1/simulation/status").json()["active"] and not other.get("/api/v1/simulation/status").json()["active"]
    other.post("/api/v1/simulation/reset")
    assert client.get("/api/v1/simulation/status").json()["advanced_hours"] == 40


def test_a_session_without_a_user_sees_no_personal_rows(client, container):
    email = analyze(client).json()
    upload(client, HEADER + ROWS)
    client.post("/api/v1/feedback", json={"email_id": email["id"], "corrected_priority": "LOW"}).raise_for_status()
    for model in (Email, Conversation, IngestionJob, Workflow, Feedback):
        with container.session_factory() as db:
            assert db.scalar(select(func.count()).select_from(model)) == 0 and not db.scalars(select(model)).all(), model
            assert db.scalar(select(func.count()).select_from(model).execution_options(all_owners=True)) > 0, model
    with container.session_factory() as db:
        assert db.get(Email, email["id"]) is None and db.scalar(select(func.count(Category.id))) > 0


def test_a_public_demo_never_offers_an_account(settings, make_container):
    """Without this, the first visitor could become the administrator."""
    public = settings.model_copy(update={"demo_only": True, "allow_signup": True, "google_client_id": "x", "google_client_secret": "y"})
    container = make_container(public)
    with TestClient(create_app(public, container)) as client:
        assert client.get("/api/v1/auth/session").json() == {"user": None, "second_step": False, "signup_open": False, "google": False, "demo": True}
        error(client.post("/api/v1/auth/signup", json=OWNER), 403, "forbidden")
