from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import ORMModel, PriorityLevel, UTCDatetime

_ADDRESS = re.compile(r"[^\s@<>\",;]+@[^\s@<>\",;]+")


def parse_address(value: str) -> str:
    """Accept `name@host` or `Display Name <name@host>`; return the lower-cased address."""
    match = re.search(r"<([^<>]+)>\s*$", value)
    address = (match.group(1) if match else value).strip().lower()
    if not _ADDRESS.fullmatch(address) or len(address) > 320:
        raise ValueError("not a valid email address")
    return address


class EmailInput(BaseModel):
    """One raw email. Unknown fields (for example a `priority` label) are rejected."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "sender": "ananya.iyer@example.com",
        "recipients": ["support@example.com"],
        "subject": "Payment deducted twice",
        "body": "Please refund my payment of ₹24,500 for invoice INV-20481 before 5 PM tomorrow.\n\nRegards,\nAnanya Iyer",
        "received_at": "2026-12-14T10:30:00+05:30",
        "message_id": "<demo-1@example.com>",
    }})

    sender: str
    recipients: list[str] = Field(default_factory=list, max_length=100)
    subject: str = Field("", max_length=2000)
    body: str = ""
    received_at: UTCDatetime
    message_id: str | None = Field(None, max_length=300)
    in_reply_to: str | None = Field(None, max_length=300)
    references: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("sender")
    @classmethod
    def _sender(cls, value: str) -> str:
        return parse_address(value)

    @field_validator("recipients")
    @classmethod
    def _recipients(cls, value: list[str]) -> list[str]:
        return [parse_address(v) for v in value]

    @field_validator("subject", "body")
    @classmethod
    def _no_null_characters(cls, value: str) -> str:
        return value.replace("\x00", "")  # Postgres cannot store them

    @field_validator("message_id", "in_reply_to")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    @model_validator(mode="after")
    def _has_content(self) -> "EmailInput":
        if not self.subject.strip() and not self.body.strip():
            raise ValueError("subject and body cannot both be empty")
        return self


class AnalyzeRequest(EmailInput):
    persist: bool = Field(True, description="When false the email is analysed but nothing is stored")


class EmailListItem(ORMModel):
    id: int
    sender: str
    subject: str
    received_at: datetime
    conversation_id: int | None
    category: str | None
    department: str | None
    priority_level: PriorityLevel | None
    priority_score: float | None
    needs_review: bool
    is_duplicate: bool
    human_corrected: bool
    preview: str
    deadline: datetime | None
    task_state: str | None
    message_count: int
    customer_follow_ups: int


class UploadResult(ORMModel):
    id: str
    status: Literal["RUNNING", "COMPLETED", "FAILED"]
    total: int
    processed: int
    created: int
    skipped_existing: int
    failed: int
    errors: list[dict]
    ignored_columns: list[str]
    started_at: datetime
    finished_at: datetime | None


class SimilarEmailItem(BaseModel):
    email_id: int
    score: float
    subject: str
    sender: str
    received_at: datetime
    conversation_id: int | None
    relationship: Literal["SAME_CONVERSATION", "SEMANTICALLY_SIMILAR"]


class SimilarResponse(BaseModel):
    email_id: int
    minimum_cosine: float
    items: list[SimilarEmailItem]
