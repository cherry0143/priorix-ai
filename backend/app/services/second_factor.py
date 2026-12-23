"""Two-step verification: codes from an authenticator app (RFC 6238) and one-time recovery codes."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime

import segno
from cryptography.hazmat.primitives.hashes import SHA1
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.secret_box import SecretBox
from app.models import RecoveryCode, User

STEP, RECOVERY_CODES = 30, 10


def _totp(secret: str) -> TOTP:
    return TOTP(base64.b32decode(secret), 6, SHA1(), STEP)  # what authenticator apps support


def begin(user: User, box: SecretBox) -> dict:
    """A new key, not in use until a first code from the app proves it was stored."""
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    user.totp_secret, user.totp_enabled, user.totp_last_step = box.seal(secret), False, None
    uri = _totp(secret).get_provisioning_uri(user.email, "PRIORIX AI")
    return {"secret": secret, "qr": segno.make(uri, error="m").svg_data_uri(scale=5, border=3, dark="#000", light="#fff")}


def check_app_code(user: User, code: str, box: SecretBox, now: datetime) -> bool:
    """Allows one step of clock difference. Each code works once."""
    secret = box.open(user.totp_secret) if user.totp_secret else None
    if secret is None or not (len(code) == 6 and code.isascii() and code.isdigit()):
        return False
    current = int(now.timestamp()) // STEP
    for step in (current - 1, current, current + 1):
        if hmac.compare_digest(_totp(secret).generate(step * STEP), code.encode()) and step > (user.totp_last_step or 0):
            user.totp_last_step = step
            return True
    return False


def _code_hash(user_id: int, code: str) -> str:
    # The codes are random, so a plain hash is enough; the user id keeps them apart.
    return hashlib.sha256(f"{user_id}:{code.lower().replace('-', '').replace(' ', '')}".encode()).hexdigest()


def new_recovery_codes(session: Session, user: User) -> list[str]:
    session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    codes = ["-".join((secrets.token_hex(3), secrets.token_hex(3), secrets.token_hex(3))) for _ in range(RECOVERY_CODES)]
    session.add_all(RecoveryCode(code_hash=_code_hash(user.id, c), user_id=user.id) for c in codes)
    session.flush()
    return codes


def use_recovery_code(session: Session, user: User, code: str) -> bool:
    return session.execute(delete(RecoveryCode).where(RecoveryCode.code_hash == _code_hash(user.id, code), RecoveryCode.user_id == user.id)).rowcount == 1


def codes_left(session: Session, user: User) -> int:
    return session.scalar(select(func.count()).select_from(RecoveryCode).where(RecoveryCode.user_id == user.id))


def turn_off(session: Session, user: User) -> None:
    user.totp_secret, user.totp_enabled, user.totp_last_step = None, False, None
    session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
