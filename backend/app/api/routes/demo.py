"""Only in the public live demo (`demo_only`): signing in with one click, and the nightly return to the first state."""
from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from sqlalchemy import select

from app.api.deps import ContainerDep, PublicSessionDep
from app.api.routes.auth import _answer, _start
from app.core.exceptions import ForbiddenError, NotFoundError, UnavailableError
from app.models import SHARED_ACCOUNTS, User
from app.schemas.account import SessionOut
from app.services import accounts, demo_data

router = APIRouter(prefix="/demo", tags=["Live demo"])


@router.post("/enter", response_model=SessionOut, summary="Open the shared demo account without a password")
def enter(container: ContainerDep, session: PublicSessionDep, request: Request, response: Response):
    """The account holds only fictional emails, is never an administrator and cannot be changed."""
    if not container.settings.demo_only:
        raise NotFoundError("This server is not a demo")
    user = session.scalars(select(User).where(User.email.in_(SHARED_ACCOUNTS))).first()
    if user is None:
        raise UnavailableError("The emails have not been loaded yet")
    with container.pipeline.write_lock:
        _start(container, session, user, request, response, "quick")
    return _answer(container, session, user)


@router.get("/reset", summary="Return the demo to its first state (for the nightly schedule)")
def reset(container: ContainerDep, authorization: Annotated[str, Header()] = "") -> dict:
    expected = container.settings.cron_secret
    if not container.settings.demo_only or len(expected) < 16 or not secrets.compare_digest(authorization.encode(), f"Bearer {expected}".encode()):
        raise ForbiddenError("Only the schedule can do this")
    with container.pipeline.write_lock:
        count = demo_data.replace_online(container.settings, container)
        with container.session_factory() as session:
            container.pipeline.index.rebuild(session)
    return {"emails": count}
