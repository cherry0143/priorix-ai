from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import ORMModel

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "name": "Travel Desk", "description": "Flight, hotel and cab bookings for employees",
        "example_phrases": ["Please book a flight to Pune for the client visit"],
        "default_department": "Administration", "default_action": "Assign to the travel coordinator", "sla_hours": 24}})

    name: Name
    description: str = Field("", max_length=2000)
    example_phrases: list[Phrase] = Field(default_factory=list, max_length=50)
    default_department: Name
    default_action: str = Field(min_length=2, max_length=300)
    sla_hours: float = Field(48, gt=0, le=8760)
    is_active: bool = True


class CategoryUpdate(BaseModel):
    """All fields optional. The name is fixed because stored predictions refer to it."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"sla_hours": 12, "is_active": True}})

    description: str | None = Field(None, max_length=2000)
    example_phrases: list[Phrase] | None = Field(None, max_length=50)
    default_department: Name | None = None
    default_action: str | None = Field(None, min_length=2, max_length=300)
    sla_hours: float | None = Field(None, gt=0, le=8760)
    is_active: bool | None = None


class CategoryOut(ORMModel):
    id: int
    name: str
    description: str
    example_phrases: list[str]
    default_department: str
    default_action: str
    sla_hours: float
    is_active: bool
    created_at: datetime
    updated_at: datetime
