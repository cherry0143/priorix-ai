from __future__ import annotations

from datetime import timedelta
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import GOOGLE_COOKIE, PENDING_COOKIE, SESSION_COOKIE, ContainerDep, OptionalUserDep, PublicSessionDep, TokenDep, UserDep
from app.container import Container
from app.core.exceptions import ConfirmIdentityError, ConflictError, ForbiddenError, InvalidCredentialsError, NotFoundError, NotSignedInError, UnavailableError
from app.models import SHARED_ACCOUNTS, User, UserSession
from app.schemas.account import (CodeRequest, ConfirmRequest, GoogleStart, LoginRequest, PasswordRequest, RecoveryCodes, RevokeRequest, SecurityOut,
                                 SessionOut, SignupRequest, TotpSetup, UrlOut)
from app.schemas.email import parse_address
from app.services import accounts, second_factor
from app.services.gmail_client import GmailError
from app.services.gmail_service import same_mailbox
from app.services.sign_in_flow import LIFETIME, GoogleAttempt, Waiting

router = APIRouter(prefix="/auth", tags=["Accounts"])
PendingDep = Annotated[str | None, Cookie(alias=PENDING_COOKIE, include_in_schema=False)]
RECENT = timedelta(minutes=10)


# ---------------------------------------------------------------------- signing in
def _signup_open(container: Container, session: Session) -> bool:
    s = container.settings
    return not s.demo_only and (s.allow_signup or not accounts.has_admin(session))


def _answer(container: Container, session: Session, user: User | None = None, second_step: bool = False) -> dict:
    shared = container.settings.demo_only and (user is None or user.email in SHARED_ACCOUNTS)
    return {"user": user, "second_step": second_step, "signup_open": _signup_open(container, session), "google": container.gmail.client is not None, "demo": shared}


def _set_cookie(request: Request, response: Response, name: str, value: str, lifetime: timedelta) -> None:
    # Behind a tunnel the backend itself is reached over http, so the page's own address decides.
    secure = (request.headers.get("origin") or request.app.state.container.settings.frontend_url).startswith("https://")
    response.set_cookie(name, value, max_age=int(lifetime.total_seconds()), httponly=True, samesite="lax", secure=secure, path="/")


def _clear_cookie(response: Response, name: str) -> None:
    response.delete_cookie(name, path="/", httponly=True, samesite="lax")


def _start(container: Container, session: Session, user: User, request: Request, response: Response, method: str) -> None:
    """A new session each time, so nothing known before the sign-in is still valid after it."""
    lifetime = timedelta(days=container.settings.session_days)
    accounts.sign_out(session, request.cookies.get(SESSION_COOKIE))
    token = accounts.sign_in(session, user, container.clock.real_now(), lifetime, method, request.headers.get("user-agent", ""))
    session.commit()
    _set_cookie(request, response, SESSION_COOKIE, token, lifetime)
    _clear_cookie(response, PENDING_COOKIE)


def _first_step_done(container: Container, session: Session, user: User, request: Request, response: Response, method: str) -> bool:
    """Signs in, or returns False when a code from the authenticator app is needed first."""
    if not user.totp_enabled:
        _start(container, session, user, request, response, method)
        return True
    now = container.clock.real_now()
    _set_cookie(request, response, PENDING_COOKIE, container.sign_in_flow.seal(Waiting(user.id, method), now), LIFETIME)
    return False


@router.get("/session", response_model=SessionOut, summary="Who is signed in")
def current(container: ContainerDep, session: PublicSessionDep, user: OptionalUserDep, pending: PendingDep = None):
    waiting = user is None and container.sign_in_flow.waiting(pending, container.clock.real_now()) is not None
    return _answer(container, session, user, waiting)


@router.post("/signup", response_model=SessionOut, status_code=201, summary="Create an account and sign in")
def signup(body: SignupRequest, container: ContainerDep, session: PublicSessionDep, request: Request, response: Response):
    """The first account becomes the administrator. After that, sign-up is closed unless `PRIORIX_ALLOW_SIGNUP` is true."""
    accounts.require_good_password(body.email, body.password)
    with container.pipeline.write_lock:
        first = not accounts.has_admin(session)
        if not _signup_open(container, session):
            raise ForbiddenError("Sign-up is closed")
        user = accounts.create_user(session, body.email, body.password, container.clock.real_now(), is_admin=first)
        _start(container, session, user, request, response, "password")
        return _answer(container, session, user)


@router.post("/login", response_model=SessionOut, summary="Sign in")
def login(body: LoginRequest, container: ContainerDep, session: PublicSessionDep, request: Request, response: Response):
    """With two-step verification on, `user` is null and `second_step` true: send the code to `/auth/second-step`."""
    # Everyone may open the public demo account, so a stranger's wrong guesses must not close it for the others.
    if not (container.settings.demo_only and body.email in SHARED_ACCOUNTS):
        container.login_guard.attempt(body.email, container.clock.real_now())
    user = accounts.check_password(session, body.email, body.password)
    container.login_guard.succeeded(body.email)
    with container.pipeline.write_lock:
        done = _first_step_done(container, session, user, request, response, "password")
        return _answer(container, session, user if done else None, not done)


@router.post("/second-step", response_model=SessionOut, summary="Finish signing in with a code")
def second_step(body: CodeRequest, container: ContainerDep, session: PublicSessionDep, request: Request, response: Response, pending: PendingDep = None):
    now, code = container.clock.real_now(), body.code.strip()
    waiting = container.sign_in_flow.waiting(pending, now)
    user = session.get(User, waiting.user_id) if waiting else None
    if user is None:
        raise NotSignedInError("That took too long. Sign in again.")
    guard = f"code:{user.id}"
    container.login_guard.attempt(guard, now)
    with container.pipeline.write_lock:
        session.refresh(user)
        plain = code.replace(" ", "")
        if not (second_factor.check_app_code(user, plain, container.secrets, now) or second_factor.use_recovery_code(session, user, code)):
            raise InvalidCredentialsError("That code is not correct, or was already used")
        container.login_guard.succeeded(guard)
        _start(container, session, user, request, response, waiting.method)
        return _answer(container, session, user)


@router.post("/logout", response_model=SessionOut, summary="Sign out of this browser")
def logout(container: ContainerDep, session: PublicSessionDep, token: TokenDep, response: Response):
    with container.pipeline.write_lock:
        accounts.sign_out(session, token)
        session.commit()
    _clear_cookie(response, SESSION_COOKIE)
    _clear_cookie(response, PENDING_COOKIE)
    return _answer(container, session)


# ---------------------------------------------------------------------- Google
@router.post("/google/start", response_model=UrlOut, summary="Sign in with Google: returns Google's page")
def google_start(body: GoogleStart, container: ContainerDep, user: OptionalUserDep, request: Request, response: Response):
    if container.gmail.client is None:
        raise UnavailableError("Signing in with Google is not set up on this server. See backend/README.md.")
    if body.link and user is None:
        raise NotSignedInError("Sign in to continue")
    if body.link and user.email in SHARED_ACCOUNTS:
        raise ForbiddenError("This shared account cannot be changed")
    attempt = GoogleAttempt.new("link" if body.link else "sign_in", user.id if body.link else None)
    remember_attempt(container, request, response, attempt)
    return {"url": container.gmail.client.sign_in_url(attempt.state, attempt.verifier)}


def remember_attempt(container: Container, request: Request, response: Response, attempt: GoogleAttempt) -> None:
    _set_cookie(request, response, GOOGLE_COOKIE, container.sign_in_flow.seal(attempt, container.clock.real_now()), LIFETIME)


def google_answer(container: Container, attempt: GoogleAttempt, user: User | None, code: str, request: Request) -> Response:
    """Called by the shared Google callback. Always returns the browser to the app."""
    page = "/account" if attempt.purpose == "link" else "/login"
    home = container.settings.frontend_url.rstrip("/")
    response = RedirectResponse(f"{home}{page}?{urlencode({'error': 'failed'})}", status_code=303)

    def go(path: str, **query: str) -> Response:
        response.headers["location"] = home + path + (f"?{urlencode(query)}" if query else "")
        return response

    _clear_cookie(response, GOOGLE_COOKIE)
    if not code:
        return go(page, error="no_permission")
    try:
        person = container.gmail.client.identify(code, attempt.verifier)
        email = parse_address(person["email"])
    except GmailError as exc:
        return go(page, error=exc.code)
    except ValueError:
        return go(page, error="failed")
    with container.pipeline.write_lock, container.session_factory() as session:
        owner = session.scalars(select(User).where(User.google_sub == person["sub"])).first()
        if attempt.purpose == "link":
            account = session.get(User, attempt.user_id)
            if user is None or account is None or user.id != account.id:
                return go("/login", error="expired")
            if (owner and owner.id != account.id) or not same_mailbox(email, account.email):
                return go(page, error="wrong_account")
            account.google_sub, account.email_verified = person["sub"], True
            session.commit()
            return go(page, google="linked")
        if owner is None:
            owner = accounts.find_user(session, email)
            if owner is None:
                settings = container.settings
                if not (_signup_open(container, session) or settings.demo_only and settings.google_accounts):
                    return go(page, error="signup_closed")
                first = not settings.demo_only and not accounts.has_admin(session)  # nobody is administrator of the public website
                owner = accounts.create_user(session, email, None, container.clock.real_now(), is_admin=first)
            else:
                # Google speaks for its own mailboxes and those of its business customers. And an unconfirmed
                # account may have been made by someone else with this address, so its password must come first.
                speaks_for = email.endswith(("@gmail.com", "@googlemail.com")) or bool(person.get("hd"))
                if owner.google_sub or not owner.email_verified or not speaks_for:
                    return go(page, error="link_first")
            owner.google_sub, owner.email_verified = person["sub"], True
        done = _first_step_done(container, session, owner, request, response, "google")
        session.commit()
        return go("/" if done else "/login")


# ---------------------------------------------------------------------- account security
def _confirmed(container: Container, session: Session, user: User, token: str | None, password: str) -> User:
    """The account to change, once the person proved again who they are: a borrowed, unlocked browser is not enough."""
    account, now = session.get(User, user.id), container.clock.real_now()
    if account.email in SHARED_ACCOUNTS:
        raise ForbiddenError("This shared account cannot be changed")
    if password:
        guard = f"confirm:{user.id}"
        container.login_guard.attempt(guard, now)
        try:
            accounts.check_password(session, account.email, password)
        except InvalidCredentialsError as exc:
            raise ConfirmIdentityError("The current password is not correct") from exc
        container.login_guard.succeeded(guard)
        return account
    signed_in = accounts.session_of(session, token, now)
    if signed_in and signed_in.method == "google" and now - signed_in.created_at <= RECENT:
        return account
    raise ConfirmIdentityError("Enter your current password, or sign out and sign in again with Google")


def _security(container: Container, session: Session, user: User, token: str | None) -> dict:
    now, account = container.clock.real_now(), session.get(User, user.id)
    mine = accounts.session_of(session, token, now)
    rows = session.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at > now).order_by(UserSession.created_at.desc()))
    return {
        "editable": account.email not in SHARED_ACCOUNTS, "has_password": account.password_hash is not None, "google_available": container.gmail.client is not None,
        "google_linked": account.google_sub is not None, "email_verified": account.email_verified, "two_step": account.totp_enabled,
        "recovery_codes_left": second_factor.codes_left(session, account),
        "sessions": [{"id": s.public_id, "browser": s.browser, "method": s.method, "created_at": s.created_at, "last_seen_at": s.last_seen_at,
                      "current": mine is not None and s.token_hash == mine.token_hash} for s in rows]}


@router.get("/security", response_model=SecurityOut, summary="Sign-in methods and signed-in browsers")
def security(container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    return _security(container, session, user, token)


@router.post("/password", response_model=SecurityOut, summary="Set or change the password")
def change_password(body: PasswordRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    """Signs out every other browser."""
    with container.pipeline.write_lock:
        account = _confirmed(container, session, user, token, body.current_password)
        accounts.require_good_password(account.email, body.password)
        accounts.set_password(session, account, body.password, keep_token=token)
        session.commit()
        return _security(container, session, user, token)


@router.post("/google/unlink", response_model=SecurityOut, summary="Stop signing in with Google")
def google_unlink(body: ConfirmRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    with container.pipeline.write_lock:
        account = _confirmed(container, session, user, token, body.current_password)
        if account.password_hash is None:
            raise ConflictError("Set a password first, or you could not sign in any more")
        # Unconfirmed again, so that Google is not linked back by itself at the next sign-in.
        account.google_sub, account.email_verified = None, False
        session.commit()
        return _security(container, session, user, token)


@router.post("/two-step/setup", response_model=TotpSetup, summary="Start two-step verification")
def two_step_setup(body: ConfirmRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    """Not active until `/auth/two-step/enable` receives a first code."""
    with container.pipeline.write_lock:
        account = _confirmed(container, session, user, token, body.current_password)
        if account.totp_enabled:
            raise ConflictError("Two-step verification is already on")
        answer = second_factor.begin(account, container.secrets)
        session.commit()
        return answer


@router.post("/two-step/enable", response_model=RecoveryCodes, summary="Turn on two-step verification")
def two_step_enable(body: CodeRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    """Returns the recovery codes, and signs out every other browser."""
    now = container.clock.real_now()
    container.login_guard.attempt(f"code:{user.id}", now)
    with container.pipeline.write_lock:
        account = session.get(User, user.id)
        if account.totp_enabled or not account.totp_secret:
            raise ConflictError("Start setting up two-step verification again")
        if not second_factor.check_app_code(account, body.code.replace(" ", ""), container.secrets, now):
            raise ConfirmIdentityError("That code is not correct. Check the time on your phone and use the newest code")
        container.login_guard.succeeded(f"code:{user.id}")
        account.totp_enabled = True
        codes = second_factor.new_recovery_codes(session, account)
        accounts.sign_out_others(session, account, token)
        session.commit()
        return {"codes": codes}


@router.post("/two-step/recovery-codes", response_model=RecoveryCodes, summary="Replace the recovery codes")
def recovery_codes(body: ConfirmRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    with container.pipeline.write_lock:
        account = _confirmed(container, session, user, token, body.current_password)
        if not account.totp_enabled:
            raise ConflictError("Two-step verification is off")
        codes = second_factor.new_recovery_codes(session, account)
        session.commit()
        return {"codes": codes}


@router.post("/two-step/disable", response_model=SecurityOut, summary="Turn off two-step verification")
def two_step_disable(body: ConfirmRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    with container.pipeline.write_lock:
        account = _confirmed(container, session, user, token, body.current_password)
        second_factor.turn_off(session, account)
        session.commit()
        return _security(container, session, user, token)


@router.post("/sessions/revoke", response_model=SecurityOut, summary="Sign out other browsers")
def revoke(body: RevokeRequest, container: ContainerDep, session: PublicSessionDep, user: UserDep, token: TokenDep):
    with container.pipeline.write_lock:
        if body.id is None:
            accounts.sign_out_others(session, user, token)
        else:
            mine = session.scalars(select(UserSession).where(UserSession.user_id == user.id))
            target = next((s for s in mine if s.public_id == body.id), None)
            if target is None:
                raise NotFoundError("That browser is already signed out")
            session.execute(delete(UserSession).where(UserSession.token_hash == target.token_hash))
        session.commit()
        return _security(container, session, user, token)
