from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.container import Container
from app.core.exceptions import NotFoundError
from app.models import Email
from app.repositories import email_repository


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_session(container: ContainerDep) -> Iterator[Session]:
    session = container.session_factory()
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
