"""Google sign-in, two-step verification, password changes and signed-in browsers, including attempts to get around them."""
import re
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import RecoveryCode, User
from app.services import accounts, second_factor
from tests.conftest import cookie_for
from tests.integration.test_api import error
from tests.integration.test_gmail import google  # noqa: F401  (fixture)

A = "/api/v1/auth"
PASSWORD = "correct horse battery"
OWNER = {"email": "owner@gmail.com", "password": PASSWORD}
CHROME = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"


@pytest.fixture
def browser(settings, container):
    """Makes separate browsers of the same server."""
    opened = []

    def build(**headers):
        client = TestClient(create_app(settings, container), headers=headers)
        opened.append(client.__enter__())
        return opened[-1]

    yield build
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def owner(browser):
    client = browser(**{"User-Agent": CHROME})
    client.post(f"{A}/signup", json=OWNER).raise_for_status()
    return client


@pytest.fixture
def later(container, monkeypatch):
    def move(**delta):
        now = container.clock.real_now() + timedelta(**delta)
        monkeypatch.setattr(container.clock, "real_now", lambda: now)
    return move


def app_code(container, secret):
    now = int(container.clock.real_now().timestamp())
    return second_factor._totp(secret).generate(now).decode()


def turn_on(client, container):
    secret = client.post(f"{A}/two-step/setup", json={"current_password": PASSWORD}).json()["secret"]
    codes = client.post(f"{A}/two-step/enable", json={"code": app_code(container, secret)}).json()["codes"]
    return secret, codes


def via_google(client, link=False, **answer):
    url = client.post(f"{A}/google/start", json={"link": link}).json()["url"]
    query = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    response = client.get("/api/v1/gmail/callback", params={"state": query["state"], "code": "abc", **answer}, follow_redirects=False)
    return response.headers["location"].removeprefix("http://localhost:5173"), query


def me(client):
    return client.get(f"{A}/session").json()


def security(client):
    return client.get(f"{A}/security").json()


# ---------------------------------------------------------------- two-step verification
def test_two_step_sign_in(owner, browser, container, later):
    second = browser()
    second.post(f"{A}/login", json=OWNER).raise_for_status()
    secret, codes = turn_on(owner, container)
    assert security(owner)["two_step"] and security(owner)["recovery_codes_left"] == 10 == len(set(codes))
    assert me(second)["user"] is None  # turning it on signs out the others
    with container.session_factory() as db:
        user = accounts.find_user(db, OWNER["email"])
        assert secret not in user.totp_secret and not {c.code_hash for c in db.scalars(select(RecoveryCode))} & set(codes)

    first = second.post(f"{A}/login", json=OWNER).json()
    assert first["user"] is None and first["second_step"] and me(second)["second_step"]
    error(second.get("/api/v1/emails"), 401, "not_signed_in")  # the password alone opens nothing
    later(seconds=60)
    code = app_code(container, secret)
    assert second.post(f"{A}/second-step", json={"code": f"{code[:3]} {code[3:]}"}).json()["user"]["email"] == OWNER["email"]
    assert second.get("/api/v1/emails").status_code == 200

    third = browser()
    third.post(f"{A}/login", json=OWNER)
    error(third.post(f"{A}/second-step", json={"code": code}), 401, "invalid_credentials")  # seen over a shoulder: used already
    assert third.post(f"{A}/second-step", json={"code": codes[0].upper()}).json()["user"]
    fourth = browser()
    fourth.post(f"{A}/login", json=OWNER)
    error(fourth.post(f"{A}/second-step", json={"code": codes[0]}), 401, "invalid_credentials")
    assert security(owner)["recovery_codes_left"] == 9


def test_codes_cannot_be_guessed_or_used_without_the_password(owner, browser, container, later):
    secret, _ = turn_on(owner, container)
    later(seconds=60)
    stranger = browser()
    error(stranger.post(f"{A}/second-step", json={"code": app_code(container, secret)}), 401, "not_signed_in")
    stranger.post(f"{A}/login", json=OWNER)
    for _ in range(5):
        error(stranger.post(f"{A}/second-step", json={"code": "000000"}), 401, "invalid_credentials")
    stranger.post(f"{A}/login", json=OWNER)  # starting again does not give more guesses
    error(stranger.post(f"{A}/second-step", json={"code": app_code(container, secret)}), 429, "too_many_attempts")


def test_a_waiting_sign_in_expires(owner, browser, container, later):
    secret, _ = turn_on(owner, container)
    other = browser()
    other.post(f"{A}/login", json=OWNER)
    later(minutes=11)
    assert not me(other)["second_step"]
    error(other.post(f"{A}/second-step", json={"code": app_code(container, secret)}), 401, "not_signed_in")


def test_setup_needs_the_password_and_a_working_code(owner, container):
    error(owner.post(f"{A}/two-step/setup", json={}), 403, "confirm_identity")
    error(owner.post(f"{A}/two-step/enable", json={"code": "123456"}), 409, "conflict")
    setup = owner.post(f"{A}/two-step/setup", json={"current_password": PASSWORD}).json()
    assert setup["qr"].startswith("data:image/svg+xml")
    error(owner.post(f"{A}/two-step/enable", json={"code": "000000"}), 403, "confirm_identity")
    assert not security(owner)["two_step"]
    owner.post(f"{A}/two-step/enable", json={"code": app_code(container, setup["secret"])}).raise_for_status()
    error(owner.post(f"{A}/two-step/setup", json={"current_password": PASSWORD}), 409, "conflict")
    old = owner.post(f"{A}/two-step/recovery-codes", json={"current_password": PASSWORD}).json()["codes"]
    assert len(old) == 10
    error(owner.post(f"{A}/two-step/disable", json={}), 403, "confirm_identity")
    assert not owner.post(f"{A}/two-step/disable", json={"current_password": PASSWORD}).json()["two_step"]
    assert owner.post(f"{A}/login", json=OWNER).json()["user"]


def test_standard_authenticator_codes():
    """RFC 6238, appendix B, shortened to six digits."""
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert [second_factor._totp(secret).generate(t) for t in (59, 1111111109, 20000000000)] == [b"287082", b"081804", b"353130"]


# ---------------------------------------------------------------- passwords
def test_change_password(owner, browser):
    other = browser()
    other.post(f"{A}/login", json=OWNER).raise_for_status()
    new = "three unrelated words"
    error(owner.post(f"{A}/password", json={"password": new}), 403, "confirm_identity")
    error(owner.post(f"{A}/password", json={"password": new, "current_password": "wrong"}), 403, "confirm_identity")
    before = owner.cookies["priorix_session"]
    assert len(owner.post(f"{A}/password", json={"password": new, "current_password": PASSWORD}).json()["sessions"]) == 1
    assert owner.cookies["priorix_session"] == before and me(owner)["user"] and me(other)["user"] is None
    error(other.post(f"{A}/login", json=OWNER), 401, "invalid_credentials")
    assert other.post(f"{A}/login", json={**OWNER, "password": new}).json()["user"]


def test_an_open_browser_cannot_be_used_to_guess_the_password(owner):
    for _ in range(5):
        error(owner.post(f"{A}/two-step/disable", json={"current_password": "wrong"}), 403, "confirm_identity")
    error(owner.post(f"{A}/two-step/disable", json={"current_password": PASSWORD}), 429, "too_many_attempts")


@pytest.mark.parametrize("password", ["password1234", "Qwertyuiop!1", "1234567890", "aaaaaaaaaaaa", "sunny.day.2026"])
def test_easy_passwords_are_refused(anonymous, password):
    body = error(anonymous.post(f"{A}/signup", json={"email": "sunny.day@example.com", "password": password}), 422, "invalid_input")
    assert body["details"][0]["field"] == "body.password" and password not in str(body)


# ---------------------------------------------------------------- signed-in browsers
def test_signed_in_browsers(owner, browser, later):
    phone = browser(**{"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Version/18.0 Mobile/15E148 Safari/604.1"})
    phone.post(f"{A}/login", json=OWNER).raise_for_status()
    rows = security(owner)["sessions"]
    assert {(r["browser"], r["current"]) for r in rows} == {("Chrome on macOS", True), ("Safari on iPhone", False)}
    seen = rows[0]["last_seen_at"]
    later(minutes=6)
    me(phone)
    assert next(r for r in security(owner)["sessions"] if not r["current"])["last_seen_at"] > seen
    target = next(r["id"] for r in rows if not r["current"])
    assert target not in str(phone.cookies)
    assert len(owner.post(f"{A}/sessions/revoke", json={"id": target}).json()["sessions"]) == 1 and me(phone)["user"] is None
    error(owner.post(f"{A}/sessions/revoke", json={"id": target}), 404, "not_found")
    phone.post(f"{A}/login", json=OWNER)
    owner.post(f"{A}/sessions/revoke", json={}).raise_for_status()
    assert me(owner)["user"] and me(phone)["user"] is None


def test_another_users_browsers_are_out_of_reach(owner, browser, container):
    stranger = browser()
    stranger.cookies.update(cookie_for(container, "other@example.com", is_admin=False))
    error(stranger.post(f"{A}/sessions/revoke", json={"id": security(owner)["sessions"][0]["id"]}), 404, "not_found")
    stranger.post(f"{A}/sessions/revoke", json={}).raise_for_status()
    assert me(owner)["user"] and len(security(stranger)["sessions"]) == 1


# ---------------------------------------------------------------- Google
def test_google_creates_the_first_account_and_signs_in_again(browser, google):  # noqa: F811
    client = browser()
    path, asked = via_google(client)
    assert path == "/" and asked["scope"] == "openid email" and me(client)["user"] == {"id": 1, "email": "owner@gmail.com", "is_admin": True}
    now = security(client)
    assert now["google_linked"] and now["email_verified"] and not now["has_password"]
    again = browser()
    google.person["email"] = "renamed@gmail.com"  # the person is recognised by Google's id, not by the address
    assert via_google(again)[0] == "/" and me(again)["user"]["id"] == 1
    google.person = {"sub": "g-2", "email": "new@gmail.com", "email_verified": True}
    assert via_google(browser())[0] == "/login?error=signup_closed"
    google.person["email_verified"] = False
    assert via_google(browser())[0] == "/login?error=no_permission"


def test_google_does_not_take_over_an_unconfirmed_account(owner, browser, google, container):  # noqa: F811
    assert via_google(browser())[0] == "/login?error=link_first"
    assert not security(owner)["google_linked"]
    assert via_google(owner, link=True)[0] == "/account?google=linked"
    assert security(owner)["google_linked"] and via_google(browser())[0] == "/"
    google.person = {"sub": "another-person", "email": "owner@gmail.com", "email_verified": True}
    assert via_google(browser())[0] == "/login?error=link_first"


def test_google_speaks_only_for_its_own_addresses(browser, google, container):  # noqa: F811
    cookie_for(container, "asha@work.example")
    with container.session_factory() as db:
        accounts.find_user(db, "asha@work.example").email_verified = True
        db.commit()
    google.person = {"sub": "g-3", "email": "asha@work.example", "email_verified": True}
    assert via_google(browser())[0] == "/login?error=link_first"
    google.person["hd"] = "work.example"
    assert via_google(browser())[0] == "/"


def test_google_cannot_link_a_different_address(owner, google):  # noqa: F811
    google.person["email"] = "someone@gmail.com"
    assert via_google(owner, link=True)[0] == "/account?error=wrong_account" and not security(owner)["google_linked"]


def test_googles_answer_belongs_to_one_browser_and_works_once(owner, browser, google):  # noqa: F811
    attacker, victim = browser(), browser()
    url = attacker.post(f"{A}/google/start", json={}).json()["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    answer = {"state": state, "code": "attackers"}
    location = victim.get("/api/v1/gmail/callback", params=answer, follow_redirects=False).headers["location"]
    assert location.endswith("/login?error=expired") and me(victim)["user"] is None
    changed = attacker.cookies["priorix_google"][:-6] + "AAAAA="
    attacker.cookies.delete("priorix_google")  # or both would be sent
    attacker.cookies.set("priorix_google", changed)
    location = attacker.get("/api/v1/gmail/callback", params=answer, follow_redirects=False).headers["location"]
    assert location.endswith("/login?error=expired") and me(attacker)["user"] is None  # a changed cookie is worthless
    error(browser().post(f"{A}/google/start", json={"link": True}), 401, "not_signed_in")


def test_google_sign_in_still_needs_the_second_step(owner, browser, google, container, later):  # noqa: F811
    via_google(owner, link=True)
    secret, _ = turn_on(owner, container)
    client = browser()
    assert via_google(client)[0] == "/login" and me(client)["user"] is None and me(client)["second_step"]
    later(seconds=60)
    assert client.post(f"{A}/second-step", json={"code": app_code(container, secret)}).json()["user"]


def test_a_forgotten_password_is_replaced_after_a_fresh_google_sign_in(owner, browser, google, later):  # noqa: F811
    via_google(owner, link=True)
    client = browser()
    via_google(client)
    later(minutes=11)
    error(client.post(f"{A}/password", json={"password": "a brand new phrase"}), 403, "confirm_identity")  # no longer fresh
    via_google(client)
    client.post(f"{A}/password", json={"password": "a brand new phrase"}).raise_for_status()
    assert browser().post(f"{A}/login", json={**OWNER, "password": "a brand new phrase"}).json()["user"]


def test_unlinking_google_keeps_a_way_in(browser, google):  # noqa: F811
    client = browser()
    via_google(client)
    error(client.post(f"{A}/google/unlink", json={}), 409, "conflict")
    client.post(f"{A}/password", json={"password": PASSWORD}).raise_for_status()
    assert not client.post(f"{A}/google/unlink", json={"current_password": PASSWORD}).json()["google_linked"]
    assert via_google(browser())[0] == "/login?error=link_first"


# ---------------------------------------------------------------- the rest
def test_the_demo_account_cannot_be_locked_by_a_visitor(browser, container, google):  # noqa: F811
    demo = browser()
    demo.cookies.update(cookie_for(container, "demo@priorix.local", is_admin=False))
    assert not security(demo)["editable"]
    for path, body in [("password", {"password": "a brand new phrase"}), ("two-step/setup", {}), ("google/start", {"link": True})]:
        error(demo.post(f"{A}/{path}", json=body), 403, "forbidden")


def test_a_new_sign_in_replaces_the_old_session(owner, container):
    old = owner.cookies["priorix_session"]
    owner.post(f"{A}/login", json=OWNER).raise_for_status()
    assert owner.cookies["priorix_session"] != old and len(security(owner)["sessions"]) == 1


def test_personal_answers_are_not_cached_or_framed(owner):
    headers = owner.get("/api/v1/emails").headers
    assert headers["cache-control"] == "no-store" and headers["x-frame-options"] == "DENY" and headers["x-content-type-options"] == "nosniff"


def test_password_command_can_remove_a_lost_second_step(owner, container, settings, monkeypatch, capsys):
    from scripts import set_password

    turn_on(owner, container)
    monkeypatch.setattr(set_password, "get_settings", lambda: settings)
    monkeypatch.setattr(set_password.getpass, "getpass", lambda *_: "a brand new phrase")
    monkeypatch.setattr("sys.argv", ["set_password", OWNER["email"], "--turn-off-two-step"])
    set_password.main()
    assert re.search("Password set", capsys.readouterr().out) and me(owner)["user"] is None
    assert owner.post(f"{A}/login", json={**OWNER, "password": "a brand new phrase"}).json()["user"]
    with container.session_factory() as db:
        assert not db.scalars(select(RecoveryCode)).all() and db.scalars(select(User.totp_secret)).all() == [None]
