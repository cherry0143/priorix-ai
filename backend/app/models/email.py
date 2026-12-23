from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, LargeBinary, String, Text
from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Owned, UTCDateTime


class Email(Owned, Base):
    __tablename__ = "emails"
    __table_args__ = (
        Index("ix_emails_conversation_received", "conversation_id", "received_at"),
        UniqueConstraint("owner_id", "ingest_key", name="uq_emails_owner_ingest_key"),
        UniqueConstraint("owner_id", "message_id", name="uq_emails_owner_message_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Idempotency key, unique per owner: Message-ID when present, otherwise a hash of the message itself.
    ingest_key: Mapped[str] = mapped_column(String(80))
    gmail_id: Mapped[str | None] = mapped_column(String(40), index=True)  # set when imported from Gmail
    message_id: Mapped[str | None] = mapped_column(String(300))
    in_reply_to: Mapped[str | None] = mapped_column(String(300), index=True)
    references: Mapped[list] = mapped_column(JSON, default=list)
    sender: Mapped[str] = mapped_column(String(320), index=True)
    recipients: Mapped[list] = mapped_column(JSON, default=list)
    subject: Mapped[str] = mapped_column(Text, default="")
    normalized_subject: Mapped[str] = mapped_column(String(500), default="", index=True)
    body: Mapped[str] = mapped_column(Text, default="")  # as received
    body_text: Mapped[str] = mapped_column(Text, default="")  # HTML converted to text
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    text_hash: Mapped[str] = mapped_column(String(64), index=True)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    ingested_at: Mapped[datetime] = mapped_column(UTCDateTime)
    is_auto_reply: Mapped[bool] = mapped_column(Boolean, default=False)
    reference_ids: Mapped[list] = mapped_column(JSON, default=list)

    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("emails.id"), index=True)
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("conversations.id"))
    match_type: Mapped[str | None] = mapped_column(String(20))
    match_evidence: Mapped[list] = mapped_column(JSON, default=list)

    # Denormalised view of the latest prediction / real-time recalculation, for filtering.
    # The append-only source of truth is `predictions` and `priority_history`.
    current_category: Mapped[str | None] = mapped_column(String(120), index=True)
    current_department: Mapped[str | None] = mapped_column(String(120), index=True)
    current_score: Mapped[float | None] = mapped_column(Float, index=True)
    current_level: Mapped[str | None] = mapped_column(String(10), index=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    conversation = relationship("Conversation", back_populates="emails")
    predictions = relationship("Prediction", back_populates="email", order_by="Prediction.id")
    entities = relationship("ExtractedEntity", back_populates="email", order_by="ExtractedEntity.id")
    workflows = relationship("Workflow", back_populates="email", order_by="Workflow.id")


class ExtractedEntity(Base):
    __tablename__ = "extracted_entities"

    id: Mapped[int] = mapped_column(primary_key=True)
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    original_value: Mapped[str] = mapped_column(Text)
    normalized_value: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[str] = mapped_column(Text)
    field: Mapped[str] = mapped_column(String(10))
    start: Mapped[int | None] = mapped_column(Integer)
    end: Mapped[int | None] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(40))
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)

    email = relationship("Email", back_populates="entities")


class Embedding(Base):
    """Embedding cache keyed by text hash and model name."""

    __tablename__ = "embeddings"
    __table_args__ = (UniqueConstraint("text_hash", "model_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    text_hash: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(200))
    vector: Mapped[bytes] = mapped_column(LargeBinary)


class IngestionJob(Owned, Base):
    __tablename__ = "ingestion_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    status: Mapped[str] = mapped_column(String(20))
    total: Mapped[int] = mapped_column(Integer, default=0)
    processed: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[int] = mapped_column(Integer, default=0)
    skipped_existing: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    ignored_columns: Mapped[list] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
