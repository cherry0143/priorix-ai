"""Sign-ins that take more than one request: through Google, connecting Gmail, and those waiting for a second step.

The browser keeps each unfinished step in an encrypted cookie that scripts cannot read, so any server can continue it
and a restart loses nothing. Nobody can read, change or invent one without the server's key.
"""
from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from app.core.secret_box import SecretBox

LIFETIME = timedelta(minutes=10)


@dataclass(frozen=True)
class GoogleAttempt:
    purpose: str  # sign_in | link | gmail
    user_id: int | None  # who asked, when somebody was signed in
    state: str
    verifier: str

    @classmethod
    def new(cls, purpose: str, user_id: int | None = None) -> "GoogleAttempt":
        return cls(purpose, user_id, secrets.token_urlsafe(32), secrets.token_urlsafe(64))


@dataclass(frozen=True)
class Waiting:
    user_id: int
    method: str


class SignInFlow:
    def __init__(self, box: SecretBox):
        self.box = box

    def seal(self, step: GoogleAttempt | Waiting, now: datetime) -> str:
        return self.box.seal(json.dumps({"kind": type(step).__name__, "until": (now + LIFETIME).timestamp(), **asdict(step)}))

    def _open(self, cookie: str | None, kind: type, now: datetime):
        saved = json.loads(self.box.open(cookie) or "{}") if cookie else {}
        if saved.pop("kind", None) != kind.__name__ or saved.pop("until", 0) <= now.timestamp():
            return None
        return kind(**saved)

    def google(self, cookie: str | None, state: str, now: datetime) -> GoogleAttempt | None:
        """The attempt this browser started, if Google's answer belongs to it."""
        attempt = self._open(cookie, GoogleAttempt, now)
        return attempt if attempt and secrets.compare_digest(attempt.state.encode(), state.encode()) else None

    def waiting(self, cookie: str | None, now: datetime) -> Waiting | None:
        return self._open(cookie, Waiting, now)
