from __future__ import annotations

from datetime import datetime
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ContainerDep, OptionalUserDep, SessionDep, UserDep
from app.api.routes.auth import google_answer
from app.services.gmail_client import GmailError

router = APIRouter(prefix="/gmail", tags=["Gmail"])


class GmailStatus(BaseModel):
    available: bool = Field(description="False for the demo account, which keeps its fictional emails")
    configured: bool = Field(description="Whether this server has a Google client ID and secret")
    address: str | None
    needs_reconnect: bool
    last_synced_at: datetime | None
    last_error: str | None
    syncing: bool
    done: int
    total: int


class ConnectOut(BaseModel):
    url: str


class DisconnectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delete_emails: bool = Field(False, description="Also delete the emails imported from Gmail. Gmail itself is not changed")


@router.get("", response_model=GmailStatus, summary="The signed-in user's Gmail connection")
def status(container: ContainerDep, session: SessionDep, user: UserDep):
    return container.gmail.status(session, user)


@router.post("/connect", response_model=ConnectOut, summary="Start connecting: returns Google's permission page")
def connect(container: ContainerDep, user: UserDep):
    return {"url": container.gmail.begin(user)}


@router.get("/callback", summary="Google sends the browser here", response_class=RedirectResponse, status_code=303)
def callback(container: ContainerDep, user: OptionalUserDep, request: Request, state: Annotated[str, Query(max_length=200)] = "",
             code: Annotated[str, Query(max_length=2000)] = "", error: Annotated[str, Query(max_length=200)] = ""):
    """Ends both signing in with Google and connecting Gmail, so one address is enough at Google.
    Always returns to the app, with a short code for the outcome."""
    if attempt := container.sign_in_flow.google(state, container.clock.real_now()):
        return google_answer(container, attempt, user, state, "" if error else code, request)
    outcome = {"gmail": "connected"}
    try:
        if user is None:
            raise GmailError("Sign in, then connect Gmail again.", "signed_out")
        if error or not code:
            raise GmailError("Gmail was not connected because permission was not given.", "no_permission")
        container.gmail.finish(user, state, code)
    except GmailError as exc:
        outcome = {"gmail_error": exc.code}
    return RedirectResponse(f"{container.settings.frontend_url.rstrip('/')}/settings?{urlencode(outcome)}", status_code=303)


@router.post("/sync", response_model=GmailStatus, status_code=202, summary="Import new mail now")
def sync(container: ContainerDep, session: SessionDep, user: UserDep):
    container.gmail.request_sync(session, user)
    return container.gmail.status(session, user)


@router.post("/disconnect", response_model=GmailStatus, summary="End the connection")
def disconnect(body: DisconnectRequest, container: ContainerDep, session: SessionDep, user: UserDep):
    container.gmail.disconnect(user, body.delete_emails)
    return container.gmail.status(session, user)
