"""Sign-ins that take more than one request: through Google, and those waiting for a second step.

Kept in memory for a few minutes. A restart only means starting the sign-in again.
"""
from __future__ import annotations

import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta

LIFETIME = timedelta(minutes=10)


@dataclass(frozen=True)
class GoogleAttempt:
    verifier: str
    link_user_id: int | None  # set when a signed-in user adds Google to their account
    expires: datetime


@dataclass(frozen=True)
class Waiting:
    user_id: int
    method: str
    expires: datetime


class SignInFlow:
    def __init__(self):
        self._items: dict[str, GoogleAttempt | Waiting] = {}
        self._lock = threading.Lock()

    def add(self, item: GoogleAttempt | Waiting, now: datetime) -> str:
        key = secrets.token_urlsafe(32)
        with self._lock:
            self._items = {k: v for k, v in self._items.items() if v.expires > now}
            self._items[key] = item
        return key

    def _find(self, key: str | None, kind: type, now: datetime):
        item = self._items.get(key or "")
        return item if isinstance(item, kind) and item.expires > now else None

    def google(self, state: str, now: datetime) -> GoogleAttempt | None:
        """Each attempt can be answered once."""
        with self._lock:
            found = self._find(state, GoogleAttempt, now)
            if found:
                del self._items[state]
            return found

    def waiting(self, token: str | None, now: datetime) -> Waiting | None:
        with self._lock:
            return self._find(token, Waiting, now)

    def finish(self, token: str) -> bool:
        with self._lock:
            return self._items.pop(token, None) is not None
