"""Accounts, passwords and signed-in browsers."""
from __future__ import annotations

import hashlib
import secrets
import threading
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, InvalidCredentialsError, TooManyAttemptsError
from app.models import User, UserSession

_hasher = PasswordHasher()
# Checked when the account does not exist, so the answer takes as long as for a real one.
_DUMMY_HASH = _hasher.hash(secrets.token_hex(16))


class LoginGuard:
    """Slows down password guessing: a few attempts per account, then a pause. Kept in memory."""

    def __init__(self, limit: int = 5, window: timedelta = timedelta(minutes=15)):
        self.limit, self.window = limit, window
        self._attempts: dict[str, list[datetime]] = {}
        self._lock = threading.Lock()

    def attempt(self, email: str, now: datetime) -> None:
        """Count the attempt before the password is checked, so parallel guesses are counted too."""
        with self._lock:
            earliest = now - self.window
            self._attempts = {k: kept for k, v in self._attempts.items() if (kept := [t for t in v if t > earliest])}
            recent = self._attempts.setdefault(email, [])
            if len(recent) >= self.limit:
                raise TooManyAttemptsError("Too many sign-in attempts. Wait 15 minutes and try again.")
            recent.append(now)

    def succeeded(self, email: str) -> None:
        with self._lock:
            self._attempts.pop(email, None)


def find_user(session: Session, email: str) -> User | None:
    return session.scalars(select(User).where(User.email == email)).first()


def has_admin(session: Session) -> bool:
    return session.scalars(select(User.id).where(User.is_admin).limit(1)).first() is not None


def create_user(session: Session, email: str, password: str | None, now: datetime, is_admin: bool = False) -> User:
    if find_user(session, email):
        raise ConflictError("An account with this email address already exists")
    user = User(email=email, password_hash=_hasher.hash(password) if password else None, is_admin=is_admin, created_at=now)
    session.add(user)
    session.flush()
    return user


def check_password(session: Session, email: str, password: str) -> User:
    user = find_user(session, email)
    try:
        _hasher.verify(user.password_hash if user and user.password_hash else _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        user = None
    if user is None or not user.password_hash:
        raise InvalidCredentialsError("The email address or password is not correct")
    return user


def set_password(session: Session, user: User, password: str) -> None:
    """Also signs the account out everywhere."""
    user.password_hash = _hasher.hash(password)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(session: Session, user: User, now: datetime, lifetime: timedelta) -> str:
    """Returns the cookie value. Expired sessions are cleaned up on the way."""
    session.execute(delete(UserSession).where(UserSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    session.add(UserSession(token_hash=_token_hash(token), user_id=user.id, created_at=now, expires_at=now + lifetime))
    session.flush()
    return token


def user_of(session: Session, token: str | None, now: datetime) -> User | None:
    if not token:
        return None
    return session.scalars(select(User).join(UserSession, UserSession.user_id == User.id).where(
        UserSession.token_hash == _token_hash(token), UserSession.expires_at > now)).first()


def sign_out(session: Session, token: str | None) -> None:
    if token:
        session.execute(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))
