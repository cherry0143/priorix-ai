from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import ContainerDep, OptionalUserDep, PublicSessionDep, TokenDep, SESSION_COOKIE
from app.container import Container
from app.core.exceptions import ForbiddenError
from app.models import User
from app.schemas.account import LoginRequest, SessionOut, SignupRequest
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["Accounts"])


def _signup_open(container: Container, session: Session) -> bool:
    return container.settings.allow_signup or not accounts.has_admin(session)


def _start(container: Container, session: Session, user: User, request: Request, response: Response) -> dict:
    lifetime = timedelta(days=container.settings.session_days)
    token = accounts.sign_in(session, user, container.clock.real_now(), lifetime)
    session.commit()
    # Behind a tunnel the backend itself is reached over http, so the page's own address decides.
    secure = request.headers.get("origin", "").startswith("https://")
    response.set_cookie(SESSION_COOKIE, token, max_age=int(lifetime.total_seconds()), httponly=True, samesite="lax", secure=secure, path="/")
    return {"user": user, "signup_open": _signup_open(container, session)}


@router.get("/session", response_model=SessionOut, summary="Who is signed in")
def current(container: ContainerDep, session: PublicSessionDep, user: OptionalUserDep):
    return {"user": user, "signup_open": _signup_open(container, session)}


@router.post("/signup", response_model=SessionOut, status_code=201, summary="Create an account and sign in")
def signup(body: SignupRequest, container: ContainerDep, session: PublicSessionDep, request: Request, response: Response):
    """The first account becomes the administrator. After that, sign-up is closed unless `PRIORIX_ALLOW_SIGNUP` is true."""
    with container.pipeline.write_lock:
        first = not accounts.has_admin(session)
        if not _signup_open(container, session):
            raise ForbiddenError("Sign-up is closed")
        user = accounts.create_user(session, body.email, body.password, container.clock.real_now(), is_admin=first)
        return _start(container, session, user, request, response)


@router.post("/login", response_model=SessionOut, summary="Sign in")
def login(body: LoginRequest, container: ContainerDep, session: PublicSessionDep, request: Request, response: Response):
    container.login_guard.attempt(body.email, container.clock.real_now())
    user = accounts.check_password(session, body.email, body.password)
    container.login_guard.succeeded(body.email)
    with container.pipeline.write_lock:
        return _start(container, session, user, request, response)


@router.post("/logout", response_model=SessionOut, summary="Sign out of this browser")
def logout(container: ContainerDep, session: PublicSessionDep, token: TokenDep, response: Response):
    with container.pipeline.write_lock:
        accounts.sign_out(session, token)
        session.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
    return {"user": None, "signup_open": _signup_open(container, session)}
