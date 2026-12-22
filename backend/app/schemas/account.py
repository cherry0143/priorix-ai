from __future__ import annotations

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


class UserOut(ORMModel):
    id: int
    email: str
    is_admin: bool


class SessionOut(BaseModel):
    user: UserOut | None
    signup_open: bool = Field(description="True until the first account exists, or when sign-up is enabled")
