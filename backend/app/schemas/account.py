from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.schemas.common import ORMModel
from app.schemas.email import parse_address

Address = Annotated[str, Field(max_length=320), AfterValidator(parse_address)]
MIN_PASSWORD, MAX_PASSWORD = 10, 128


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Address
    password: str = Field(min_length=1, max_length=MAX_PASSWORD)


class SignupRequest(LoginRequest):
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class CodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=30, description="From the authenticator app, or a recovery code")


class ConfirmRequest(BaseModel):
    """Sensitive changes need the password, or a sign-in through Google within the last 10 minutes."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field("", max_length=MAX_PASSWORD)


class PasswordRequest(ConfirmRequest):
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class RevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(None, max_length=16, description="One session; without it, every session but this one")


class GoogleStart(BaseModel):
    model_config = ConfigDict(extra="forbid")

    link: bool = Field(False, description="Add Google to the signed-in account instead of signing in")


class UrlOut(BaseModel):
    url: str


class TotpSetup(BaseModel):
    secret: str
    qr: str = Field(description="Image as a data URI")


class RecoveryCodes(BaseModel):
    codes: list[str] = Field(description="Shown once")


class SignedInBrowser(BaseModel):
    id: str
    browser: str
    method: str
    created_at: datetime
    last_seen_at: datetime | None
    current: bool


class SecurityOut(BaseModel):
    editable: bool = Field(description="False for the demo account, which several people may share")
    has_password: bool
    google_available: bool
    google_linked: bool
    email_verified: bool
    two_step: bool
    recovery_codes_left: int
    sessions: list[SignedInBrowser]


class UserOut(ORMModel):
    id: int
    email: str
    is_admin: bool


class SessionOut(BaseModel):
    user: UserOut | None
    second_step: bool = Field(False, description="The password or Google was accepted, and a code is needed now")
    google: bool = Field(description="Whether signing in with Google is possible")
    demo: bool = Field(False, description="A public demo with one shared account of fictional emails")
    signup_open: bool = Field(description="True until the first account exists, or when sign-up is enabled")
