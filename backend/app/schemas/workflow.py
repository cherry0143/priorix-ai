from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import ORMModel, PriorityLevel

State = Literal["RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "REOPENED"]


class WorkflowEventOut(ORMModel):
    from_state: str | None
    to_state: str
    actor: str
    note: str
    occurred_at: datetime


class WorkflowOut(ORMModel):
    id: int
    email_id: int
    action_type: str
    department: str
    recommended_action: str
    evidence: str
    source: str
    state: State
    assignee: str | None
    created_at: datetime
    updated_at: datetime
    events: list[WorkflowEventOut]
    email_subject: str
    email_sender: str
    priority_level: PriorityLevel | None
    priority_score: float | None
    due_at: datetime | None


class WorkflowUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "state": "ASSIGNED", "assignee": "rahul@example.com", "actor": "asha", "note": "Checking with the bank"}})

    state: State | None = None
    assignee: str | None = Field(None, max_length=200)
    department: str | None = Field(None, min_length=1, max_length=120)
    actor: str = Field("anonymous", min_length=1, max_length=200)
    note: str = Field("", max_length=1000)

    @model_validator(mode="after")
    def _has_change(self) -> "WorkflowUpdate":
        if self.state is None and self.assignee is None and self.department is None:
            raise ValueError("provide state, assignee or department")
        return self


class WorkflowRuleOut(ORMModel):
    id: int
    action_type: str
    department: str
    recommended_action: str
    is_active: bool


class WorkflowRuleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"department": "Finance", "is_active": True}})

    department: str | None = Field(None, min_length=1, max_length=120)
    recommended_action: str | None = Field(None, min_length=2, max_length=300)
    is_active: bool | None = None
