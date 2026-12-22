from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict

T = TypeVar("T")
PriorityLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def _as_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def _require_zone(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("timestamp must include a timezone, for example 2026-12-14T10:30:00+05:30")
    return _as_utc(value)


UTCDatetime = Annotated[datetime, AfterValidator(_require_zone)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict | list | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
