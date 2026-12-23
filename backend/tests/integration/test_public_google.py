"""Google sign-in on the public website: private accounts beside the shared one, on servers that share nothing but the database."""
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import GUEST_EMAIL
from app.services import accounts
from tests.integration.test_api import analyze, error
from tests.integration.test_gmail import FakeGoogle, mail
from tests.integration.test_security import me, security, via_google


@pytest.fixture
def site(settings, make_container, container, monkeypatch):
    """Two servers, one database, one Google."""
    import httpx

    from app.services.gmail_client import GmailClient

    public = settings.model_copy(update={"demo_only": True, "google_accounts": True, "token_key": Fernet.generate_key().decode(), "cron_secret": "a-secret-for-the-schedule"})
    google = FakeGoogle()
    google.address = "asha@gmail.com"
    google.person = {"sub": "asha", "email": "asha@gmail.com", "email_verified": True}
    servers = [make_container(public, clock=container.clock) for _ in range(2)]
    for server in servers:
        server.gmail.client = GmailClient("id", "s", "http://localhost:8000/api/v1/gmail/callback", httpx.Client(transport=httpx.MockTransport(google)), 0)
        server.start()
    with servers[0].session_factory() as db:
        accounts.create_user(db, GUEST_EMAIL, None, container.clock.real_now())
        db.commit()
    return public, servers, google


def browser(site, server=0):
    return TestClient(create_app(site[0], site[1][server]))


def test_google_gives_a_private_account_that_is_never_administrator(site):
    with browser(site) as guest, browser(site) as asha:
        assert me(guest)["google"] and me(guest)["demo"] and not me(guest)["signup_open"]
        guest.post("/api/v1/demo/enter").raise_for_status()
        analyze(guest)
        assert via_google(asha)[0] == "/"
        assert me(asha)["user"] == {"id": 2, "email": "asha@gmail.com", "is_admin": False} and not me(asha)["demo"] and me(guest)["demo"]
        assert asha.get("/api/v1/emails").json()["total"] == 0 and security(asha)["editable"]
        error(asha.post("/api/v1/categories", json={"name": "Mine", "description": "x", "default_department": "It", "default_action": "Do"}), 403, "forbidden")
        error(guest.post("/api/v1/gmail/connect"), 403, "forbidden")


def test_import_continues_on_another_server_and_stays_private(site, monkeypatch):
    import app.services.gmail_service as service

    monkeypatch.setattr(service, "STEP_SECONDS", -1)  # each request does one batch
    google = site[2]
    google.messages = [mail(n, days_ago=1 + n / 100) for n in range(1, 71)]
    with browser(site) as asha, browser(site, 1) as elsewhere, browser(site, 1) as guest:
        via_google(asha)
        elsewhere.cookies.update(asha.cookies)
        url = asha.post("/api/v1/gmail/connect").json()["url"]
        state = url.split("state=")[1].split("&")[0]
        elsewhere.cookies.set("priorix_google", asha.cookies["priorix_google"])  # Google's answer may reach the other server
        assert elsewhere.get("/api/v1/gmail/callback", params={"state": state, "code": "c"}, follow_redirects=False).headers["location"].endswith("/settings?gmail=connected")
        steps = [client.post("/api/v1/gmail/sync").json() for client in (asha, elsewhere, asha)]
        assert [s["syncing"] for s in steps] == [True, True, False] and steps[0]["on_demand"] and steps[0]["last_synced_at"] is None and steps[2]["last_synced_at"]
        assert asha.get("/api/v1/emails").json()["total"] == 70
        guest.post("/api/v1/demo/enter").raise_for_status()
        analyze(guest)
        assert guest.get("/api/v1/emails").json()["total"] == 1
        # The nightly reset renews the shared account and leaves private mail alone.
        assert guest.get("/api/v1/demo/reset", headers={"Authorization": "Bearer a-secret-for-the-schedule"}).json() == {"emails": 300}
        assert guest.get("/api/v1/emails").json()["total"] == 300 and asha.get("/api/v1/emails").json()["total"] == 70
        assert asha.get("/api/v1/gmail").json()["address"] == "asha@gmail.com"
        similar = asha.get(f"/api/v1/emails/{asha.get('/api/v1/emails').json()['items'][0]['id']}/similar", params={"minimum": 0, "limit": 50}).json()["items"]
        mine = {i["id"] for page in (1, 2) for i in asha.get("/api/v1/emails", params={"page_size": 50, "page": page}).json()["items"]}
        assert similar and {i["email_id"] for i in similar} <= mine
