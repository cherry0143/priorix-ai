from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, UTCDateTime

DEMO_EMAIL = "demo@priorix.local"  # the fictional emails on your own computer
GUEST_EMAIL = "guest@priorix.local"  # the shared account of the public website
SHARED_ACCOUNTS = (DEMO_EMAIL, GUEST_EMAIL)  # nobody may change these or connect a mailbox to them


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    # NULL: signs in with Google only, or (the demo account) not until a password is set from the command line.
    password_hash: Mapped[str | None] = mapped_column(String(200))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)  # Google confirmed who owns the address
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)  # Google's fixed id of the person
    totp_secret: Mapped[str | None] = mapped_column(Text)  # encrypted
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_last_step: Mapped[int | None] = mapped_column(Integer)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class UserSession(Base):
    """A signed-in browser. Only a hash of the cookie is stored, so a copied database cannot be used to sign in."""

    __tablename__ = "user_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    method: Mapped[str] = mapped_column(String(20), default="password")  # password | google
    browser: Mapped[str] = mapped_column(String(80), default="Unknown browser")

    @property
    def public_id(self) -> str:
        """Names the session in the interface. Useless for signing in."""
        return self.token_hash[:16]


class RecoveryCode(Base):
    """A one-time replacement for the authenticator app. Only hashes are stored."""

    __tablename__ = "recovery_codes"

    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
