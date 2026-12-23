"""Connecting a user's own Gmail, importing new mail, and disconnecting. Gmail itself is never changed."""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import delete, select, true, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, UnavailableError
from app.models import (SHARED_ACCOUNTS, Conversation, ConversationEvent, Email, Embedding, ExtractedEntity, Feedback, GmailConnection, Prediction,
                        PriorityHistory, User, Workflow, WorkflowEvent)
from app.services.gmail_client import GmailClient, GmailError, to_email_input
from app.services.pipeline import ingest_key
from app.services.sign_in_flow import GoogleAttempt

if TYPE_CHECKING:
    from app.container import Container

logger = logging.getLogger("priorix.gmail")
STEP_SECONDS = 20  # of importing in one request, on servers that stop between requests
OVERLAP = timedelta(days=1)  # looked at again on each sync, so late deliveries are not missed
BATCH = 32


def same_mailbox(a: str, b: str) -> bool:
    """Gmail ignores dots and anything after a plus sign."""

    def canonical(address: str) -> str:
        name, _, domain = address.strip().lower().partition("@")
        if domain in ("gmail.com", "googlemail.com"):
            return name.split("+")[0].replace(".", "") + "@gmail.com"
        return f"{name}@{domain}"

    return canonical(a) == canonical(b)


def remove_emails(session: Session, only_gmail: bool) -> None:
    """Remove the user's emails, all or only those imported from Gmail, with everything derived from them."""
    rows = session.execute(select(Email.id, Email.conversation_id, Email.text_hash).where(Email.gmail_id.is_not(None) if only_gmail else true())).all()
    quiet = {"synchronize_session": False}
    for start in range(0, len(rows), 500):
        part = rows[start:start + 500]
        ids = [r.id for r in part]
        tasks = select(Workflow.id).where(Workflow.email_id.in_(ids))
        session.execute(delete(WorkflowEvent).where(WorkflowEvent.workflow_id.in_(tasks)), execution_options=quiet)
        session.execute(update(Email).where(Email.duplicate_of_id.in_(ids)).values(duplicate_of_id=None), execution_options=quiet)
        for model in (Workflow, PriorityHistory, Feedback, Prediction, ExtractedEntity, ConversationEvent):
            session.execute(delete(model).where(model.email_id.in_(ids)), execution_options=quiet)
        session.execute(delete(Email).where(Email.id.in_(ids)), execution_options=quiet)
    for start in range(0, len(rows), 500):
        part = rows[start:start + 500]
        cases, hashes = {r.conversation_id for r in part}, {r.text_hash for r in part}
        used = set(session.scalars(select(Email.conversation_id).where(Email.conversation_id.in_(cases))))
        empty = cases - used
        session.execute(delete(ConversationEvent).where(ConversationEvent.conversation_id.in_(empty)), execution_options=quiet)
        session.execute(delete(Conversation).where(Conversation.id.in_(empty)), execution_options=quiet)
        shared = set(session.scalars(select(Email.text_hash).where(Email.text_hash.in_(hashes)), execution_options={"all_owners": True}))
        session.execute(delete(Embedding).where(Embedding.text_hash.in_(hashes - shared)), execution_options=quiet)


@dataclass
class _Work:
    """What is happening for one user right now. Lost on restart, which is harmless."""

    lock: threading.Lock = field(default_factory=threading.Lock)
    stop: threading.Event = field(default_factory=threading.Event)
    running: bool = False
    done: int = 0
    total: int = 0
    attempted: float = float("-inf")
    more: bool = False  # stopped at the time limit of one request


class GmailService:
    def __init__(self, container: Container, client: GmailClient | None = None):
        s = container.settings
        self.container, self.settings = container, s
        if client is None and s.google_client_id and s.google_client_secret and (not s.demo_only or s.google_accounts):
            client = GmailClient(s.google_client_id, s.google_client_secret, s.google_redirect_uri)
        self.client = client
        self._work: dict[int, _Work] = {}
        self._guard = threading.Lock()
        self._closing = threading.Event()
        self._scheduler: threading.Thread | None = None

    def _refresh_token(self, connection: GmailConnection) -> str:
        token = self.container.secrets.open(connection.encrypted_token)
        if token is None:
            raise GmailError("The saved connection can no longer be read. Connect Gmail again.", reconnect=True)
        return token

    def _of(self, owner_id: int) -> _Work:
        with self._guard:
            return self._work.setdefault(owner_id, _Work())

    # ------------------------------------------------------------------ connecting
    def status(self, session: Session, user: User) -> dict:
        connection, work = session.get(GmailConnection, user.id), self._of(user.id)
        return {
            "available": user.email not in SHARED_ACCOUNTS, "configured": self.client is not None, "address": connection.address if connection else None,
            "needs_reconnect": bool(connection and connection.needs_reconnect), "last_synced_at": connection.last_synced_at if connection else None,
            "last_error": connection.last_error if connection else None, "syncing": bool(connection) and (work.running or work.more), "on_demand": self.settings.demo_only, "done": work.done, "total": work.total}

    def begin(self, user: User) -> tuple[GoogleAttempt, str]:
        """The attempt to remember, and the Google page where the user gives permission."""
        if user.email in SHARED_ACCOUNTS:
            raise ForbiddenError("This shared account shows fictional emails and cannot be connected to Gmail")
        if self.client is None:
            raise UnavailableError("Gmail is not set up on this server. See backend/README.md.")
        attempt = GoogleAttempt.new("gmail", user.id)
        return attempt, self.client.authorize_url(user.email, attempt.state, attempt.verifier)

    def finish(self, user: User, verifier: str, code: str) -> None:
        """Handles Google's answer to an attempt this user made in this browser."""
        if self.client is None:
            raise GmailError("Gmail is not set up on this server.", "client_setup")
        now = self.container.clock.real_now()
        refresh_token, access_token = self.client.exchange(code, verifier)
        address = self.client.address(access_token)
        if not same_mailbox(address, user.email):
            self._revoke(refresh_token)
            raise GmailError("Choose the Google account with the address you signed in with.", "wrong_account")
        work = self._of(user.id)
        work.stop.set()  # an import that still uses the previous permission
        encrypted = self.container.secrets.seal(refresh_token)
        with work.lock, self.container.pipeline.write_lock, self.container.session_for(user.id) as session:
            connection = session.get(GmailConnection, user.id)
            if connection is None:
                session.add(GmailConnection(owner_id=user.id, address=address, encrypted_token=encrypted, needs_reconnect=False, connected_at=now))
            else:
                connection.address, connection.encrypted_token, connection.needs_reconnect, connection.last_error = address, encrypted, False, None
            session.get(User, user.id).email_verified = True
            session.commit()
            work.stop.clear()
        self.start_sync(user.id)

    def _revoke(self, refresh_token: str) -> None:
        try:
            self.client.revoke(refresh_token)
        except GmailError:
            logger.warning("Google could not be told to end a connection")

    # ------------------------------------------------------------------ importing
    def request_sync(self, session: Session, user: User) -> None:
        connection = session.get(GmailConnection, user.id)
        if connection is None or connection.needs_reconnect or self.client is None:
            raise ConflictError("Connect Gmail first")
        if self.settings.demo_only:
            self.sync(user.id, STEP_SECONDS)
            session.expire_all()
        else:
            self.start_sync(user.id)

    def start_sync(self, owner_id: int) -> None:
        if self.settings.demo_only:  # a thread would be stopped halfway; the website asks for the import itself
            return
        work = self._of(owner_id)
        if work.lock.locked():
            return
        work.running = True  # shown at once, before the thread begins
        threading.Thread(target=self.sync, args=(owner_id,), name=f"gmail-{owner_id}", daemon=True).start()

    def sync(self, owner_id: int, seconds: float = float("inf")) -> int:
        """Import new inbox mail. Returns how many emails were added; problems are stored for the user to see."""
        work = self._of(owner_id)
        if not work.lock.acquire(blocking=False):
            work.running = work.lock.locked()
            return 0  # already running
        work.running, work.more, work.done, work.total, work.attempted = True, False, 0, 0, time.monotonic()
        started, error, added = self.container.clock.real_now(), None, 0
        try:
            added = self._import(owner_id, work, seconds)
        except GmailError as exc:
            error = exc
        except Exception:
            logger.exception("Gmail sync stopped")
            error = GmailError("The import stopped unexpectedly. It will be tried again.")
        try:
            with self.container.pipeline.write_lock, self.container.session_for(owner_id) as session:
                if (connection := session.get(GmailConnection, owner_id)) and not work.stop.is_set():
                    connection.last_error = str(error) if error else None
                    connection.needs_reconnect = bool(error and error.reconnect)
                    if error is None and not work.more:
                        connection.last_synced_at = started
                    session.commit()
        finally:
            work.running = False
            work.lock.release()
        return added

    def _import(self, owner_id: int, work: _Work, seconds: float) -> int:
        with self.container.session_for(owner_id) as session:
            connection = session.get(GmailConnection, owner_id)
            if connection is None or self.client is None:
                return 0
            token = self.client.access_token(self._refresh_token(connection))
            if connection.last_synced_at:
                since, limit = connection.last_synced_at - OVERLAP, None
            else:
                since, limit = self.container.clock.real_now() - timedelta(days=self.settings.gmail_first_days), self.settings.gmail_first_messages
            ids = self.client.message_ids(token, since, limit)
            known = {i for start in range(0, len(ids), 500) for i in session.scalars(select(Email.gmail_id).where(Email.gmail_id.in_(ids[start:start + 500])))}
            # Oldest first, so a conversation is built in the order it happened.
            fresh = [i for i in reversed(ids) if i not in known]
            work.total, added = len(fresh), 0
            with ThreadPoolExecutor(5) as pool:
                for start in range(0, len(fresh), BATCH):
                    if work.stop.is_set() or self._closing.is_set():
                        break
                    if start and time.monotonic() - work.attempted > seconds:
                        work.more = True
                        break
                    messages = list(pool.map(lambda i: self.client.message(token, i), fresh[start:start + BATCH]))
                    sources, gmail_ids = [], {}
                    for message in messages:
                        source = to_email_input(message, self.settings.max_body_chars) if message else None
                        if source:
                            sources.append(source)
                            gmail_ids[ingest_key(source)] = message["id"]
                    created, _, _ = self.container.pipeline.ingest(session, sources, gmail_ids=gmail_ids)
                    added += len(created)
                    work.done = min(start + BATCH, len(fresh))
            if self._closing.is_set():
                raise GmailError("The server stopped during the import. It will continue.")
            return added

    # ------------------------------------------------------------------ disconnecting
    def disconnect(self, user: User, delete_emails: bool) -> None:
        work = self._of(user.id)
        work.stop.set()
        with work.lock:  # waits for the batch in progress
            with self.container.pipeline.write_lock, self.container.session_for(user.id) as session:
                connection = session.get(GmailConnection, user.id)
                if connection is None:
                    return
                try:
                    token = self._refresh_token(connection)
                except GmailError:
                    token = None
                session.delete(connection)
                if delete_emails:
                    remove_emails(session, only_gmail=True)
                session.commit()
                if delete_emails:
                    self.container.pipeline.index.rebuild(session)
            work.done = work.total = 0
        if token and self.client:
            self._revoke(token)

    # ------------------------------------------------------------------ every few minutes
    def start(self) -> None:
        if self.client and self._scheduler is None and not self.settings.demo_only:
            self._scheduler = threading.Thread(target=self._loop, name="gmail-scheduler", daemon=True)
            self._scheduler.start()

    def stop(self) -> None:
        self._closing.set()
        for work in list(self._work.values()):  # let the batch in progress finish before the database closes
            if work.lock.acquire(timeout=20):
                work.lock.release()

    def _loop(self) -> None:
        while not self._closing.wait(15):
            try:
                self.sync_due()
            except Exception:
                logger.exception("Scheduled Gmail sync failed")

    def sync_due(self) -> None:
        with self.container.session_factory() as session:
            owners = list(session.scalars(select(GmailConnection.owner_id).where(GmailConnection.needs_reconnect.is_(False))))
        for owner_id in owners:
            if not self._closing.is_set() and time.monotonic() - self._of(owner_id).attempted >= self.settings.gmail_sync_minutes * 60:
                self.sync(owner_id)
