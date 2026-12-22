from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import ORMModel, PriorityLevel, UTCDatetime

Factor = Literal["ml_urgency", "business_impact", "deadline", "follow_ups", "unresolved_duration", "escalation"]


class CounterfactualRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"disabled_factors": ["business_impact"]}})

    disabled_factors: list[Factor] = Field(min_length=1)
    as_of: UTCDatetime | None = Field(None, description="Defaults to the time of the stored calculation")


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "email_id": 1, "corrected_category": "Billing and Payments", "corrected_priority": "HIGH", "comment": "Refund already promised", "reviewer": "asha"}})

    email_id: int
    corrected_category: str | None = Field(None, max_length=120)
    corrected_priority: PriorityLevel | None = None
    corrected_department: str | None = Field(None, min_length=1, max_length=120)
    is_prediction_correct: bool | None = None
    comment: str = Field("", max_length=2000)
    reviewer: str = Field("anonymous", min_length=1, max_length=200)

    @model_validator(mode="after")
    def _consistent(self) -> "FeedbackCreate":
        corrections = [self.corrected_category, self.corrected_priority, self.corrected_department]
        if self.is_prediction_correct and any(corrections):
            raise ValueError("a correct prediction cannot also carry corrections")
        if self.is_prediction_correct is None and not any(corrections) and not self.comment.strip():
            raise ValueError("provide a correction, a comment or is_prediction_correct")
        return self


class FeedbackOut(ORMModel):
    id: int
    email_id: int
    prediction_id: int
    corrected_category: str | None
    corrected_priority: str | None
    corrected_department: str | None
    is_prediction_correct: bool | None
    comment: str
    reviewer: str
    original: dict
    created_at: datetime


class SimulationAdvance(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"hours": 24}})

    hours: float = Field(gt=0, le=24 * 365)
    start: Literal["latest_email", "now"] = Field("latest_email", description="Starting point when no simulation is active")
    start_at: UTCDatetime | None = Field(None, description="Explicit starting point; overrides `start`")
