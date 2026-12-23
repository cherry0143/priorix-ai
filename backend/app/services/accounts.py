"""Accounts, passwords and signed-in browsers."""
from __future__ import annotations

import hashlib
import re
import secrets
import threading
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, InvalidCredentialsError, InvalidInputError, TooManyAttemptsError
from app.models import User, UserSession

_hasher = PasswordHasher()
SEEN_EVERY = timedelta(minutes=5)
# Long enough for the length rule, yet among the first that are guessed.
_COMMON = {"password", "passw0rd", "qwerty", "qwertyuiop", "asdfghjkl", "letmein", "welcome", "iloveyou", "administrator", "changeme", "priorix"}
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
                raise TooManyAttemptsError("Too many attempts. Wait 15 minutes and try again.")
            recent.append(now)

    def succeeded(self, email: str) -> None:
        with self._lock:
            self._attempts.pop(email, None)


def find_user(session: Session, email: str) -> User | None:
    return session.scalars(select(User).where(User.email == email)).first()


def has_admin(session: Session) -> bool:
    return session.scalars(select(User.id).where(User.is_admin).limit(1)).first() is not None


def require_good_password(email: str, password: str) -> None:
    plain = re.sub(r"[\W\d_]+", "", password.lower())  # without the digits and signs people add
    name = email.split("@")[0]
    digits = re.sub(r"\D", "", password)
    if len(set(password)) < 5 or plain in _COMMON or password.isdigit() or digits and password.lower().replace(digits, "") in _COMMON:
        message = "This password is easy to guess. Use a few unrelated words"
    elif len(name) >= 4 and name in password.lower():
        message = "Do not use your email address in the password"
    else:
        return
    raise InvalidInputError(message, [{"field": "body.password", "message": message}])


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


def set_password(session: Session, user: User, password: str, keep_token: str | None = None) -> None:
    """Also signs the account out everywhere, except in the browser that made the change."""
    user.password_hash = _hasher.hash(password)
    sign_out_others(session, user, keep_token)


def sign_out_others(session: Session, user: User, keep_token: str | None) -> None:
    others = delete(UserSession).where(UserSession.user_id == user.id)
    session.execute(others.where(UserSession.token_hash != _token_hash(keep_token)) if keep_token else others)


def browser_name(user_agent: str) -> str:
    """For example "Chrome on macOS". The full text is not stored."""
    systems = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Mac OS X", "macOS"), ("CrOS", "ChromeOS"), ("Linux", "Linux"))
    browsers = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("CriOS/", "Chrome"), ("FxiOS/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
    browser = next((name for mark, name in browsers if mark in user_agent), "Unknown browser")
    system = next((name for mark, name in systems if mark in user_agent), None)
    return f"{browser} on {system}" if system else browser


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(session: Session, user: User, now: datetime, lifetime: timedelta, method: str = "password", user_agent: str = "") -> str:
    """Returns the cookie value. Expired sessions are cleaned up on the way."""
    session.execute(delete(UserSession).where(UserSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    session.add(UserSession(token_hash=_token_hash(token), user_id=user.id, created_at=now, expires_at=now + lifetime, last_seen_at=now,
                            method=method, browser=browser_name(user_agent)))
    session.flush()
    return token


def session_of(session: Session, token: str | None, now: datetime) -> UserSession | None:
    if not token:
        return None
    return session.scalars(select(UserSession).where(UserSession.token_hash == _token_hash(token), UserSession.expires_at > now)).first()


def user_of(session: Session, token: str | None, now: datetime) -> User | None:
    found = session_of(session, token, now)
    if found is None:
        return None
    user = session.get(User, found.user_id)
    if found.last_seen_at is None or now - found.last_seen_at >= SEEN_EVERY:
        found.last_seen_at = now
        try:
            session.commit()
        except OperationalError:  # the database is busy: only a note of the time is lost
            session.rollback()
            user = session.get(User, user.id)
    return user


def sign_out(session: Session, token: str | None) -> None:
    if token:
        session.execute(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))
