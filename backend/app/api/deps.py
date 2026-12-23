from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from app.container import Container
from app.core.exceptions import ForbiddenError, NotFoundError, NotSignedInError
from app.models import Email, User
from app.repositories import email_repository
from app.services import accounts

SESSION_COOKIE = "priorix_session"
PENDING_COOKIE = "priorix_pending"  # password accepted, second step still missing
GOOGLE_COOKIE = "priorix_google"  # ties Google's answer to the browser that asked


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


TokenDep = Annotated[str | None, Security(APIKeyCookie(name=SESSION_COOKIE, auto_error=False))]


def get_optional_user(container: ContainerDep, token: TokenDep) -> User | None:
    with container.session_factory() as session:
        return accounts.user_of(session, token, container.clock.real_now())


OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]


def get_user(user: OptionalUserDep) -> User:
    if user is None:
        raise NotSignedInError("Sign in to continue")
    return user


UserDep = Annotated[User, Depends(get_user)]


def require_admin(user: UserDep) -> None:
    if not user.is_admin:
        raise ForbiddenError("Only the administrator can change this")


def get_public_session(container: ContainerDep) -> Iterator[Session]:
    """For the account routes only: no user, so no emails or other personal rows are visible."""
    with container.session_factory() as session:
        yield session


PublicSessionDep = Annotated[Session, Depends(get_public_session)]


def get_session(container: ContainerDep, user: UserDep) -> Iterator[Session]:
    session = container.session_for(user.id)
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


SessionDep = Annotated[Session, Depends(get_session)]


def get_email(email_id: int, session: SessionDep) -> Email:
    email = email_repository.get_full(session, email_id)
    if email is None:
        raise NotFoundError(f"Email {email_id} does not exist")
    return email


EmailDep = Annotated[Email, Depends(get_email)]


def paginate(items: list, total: int, page: int, page_size: int) -> dict:
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": -(-total // page_size)}
