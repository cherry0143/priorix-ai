from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, UTCDateTime


class Prediction(Base):
    """Append-only. Human corrections live in `feedback` and never modify these rows."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    as_of: Mapped[datetime] = mapped_column(UTCDateTime)

    category: Mapped[str | None] = mapped_column(String(120))
    category_engine: Mapped[str] = mapped_column(String(40))
    category_details: Mapped[dict] = mapped_column(JSON)
    department: Mapped[str | None] = mapped_column(String(120))

    ml_priority_label: Mapped[str | None] = mapped_column(String(20))
    ml_priority_details: Mapped[dict] = mapped_column(JSON)
    priority_level: Mapped[str] = mapped_column(String(10))
    priority_score: Mapped[float] = mapped_column(Float)
    priority_details: Mapped[dict] = mapped_column(JSON)
    # Time-independent evidence; lets priority be recalculated without re-running NLP or ML.
    signals: Mapped[dict] = mapped_column(JSON)

    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    review_reasons: Mapped[list] = mapped_column(JSON, default=list)
    classifier_version: Mapped[str | None] = mapped_column(String(80))
    priority_model_version: Mapped[str | None] = mapped_column(String(80))

    email = relationship("Email", back_populates="predictions")


class PriorityHistory(Base):
    __tablename__ = "priority_history"
    __table_args__ = (Index("ix_priority_history_email_time", "email_id", "calculated_for"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id"))
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"))
    score: Mapped[float] = mapped_column(Float)
    level: Mapped[str] = mapped_column(String(10))
    factors: Mapped[dict] = mapped_column(JSON)
    reason: Mapped[str] = mapped_column(String(60))
    calculated_for: Mapped[datetime] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class SimulationState(Base):
    """One simulation clock per user, separate from operational tables."""

    __tablename__ = "simulation_state"

    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    base_time: Mapped[datetime] = mapped_column(UTCDateTime)
    simulated_time: Mapped[datetime] = mapped_column(UTCDateTime)


class ModelMetadata(Base):
    __tablename__ = "model_metadata"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), index=True)
    version: Mapped[str] = mapped_column(String(80), unique=True)
    artifact_sha256: Mapped[str] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSON)
    loaded_at: Mapped[datetime] = mapped_column(UTCDateTime)
    note: Mapped[str] = mapped_column(Text, default="")
