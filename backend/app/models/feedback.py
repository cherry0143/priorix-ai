from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, UTCDateTime


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id"), index=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"))
    corrected_category: Mapped[str | None] = mapped_column(String(120))
    corrected_priority: Mapped[str | None] = mapped_column(String(10))
    corrected_department: Mapped[str | None] = mapped_column(String(120))
    is_prediction_correct: Mapped[bool | None]
    comment: Mapped[str] = mapped_column(Text, default="")
    reviewer: Mapped[str] = mapped_column(String(200), default="anonymous")
    original: Mapped[dict] = mapped_column(JSON)  # snapshot of what the system predicted
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
