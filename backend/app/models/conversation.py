from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Owned, UTCDateTime


class Conversation(Owned, Base):
    """Thread identity only. Counts, status and durations are derived from messages and
    timestamped events so that they can be computed correctly for any point in time."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(40), unique=True)
    subject: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)

    emails = relationship("Email", back_populates="conversation", order_by="Email.received_at")
    events = relationship(
        "ConversationEvent", back_populates="conversation", order_by="ConversationEvent.occurred_at"
    )


class ConversationEvent(Base):
    """RESOLVED / REOPENED events with the time at which they happened."""

    __tablename__ = "conversation_events"
    __table_args__ = (
        Index("ix_conversation_events_time", "conversation_id", "occurred_at"),
        UniqueConstraint("conversation_id", "event_type", "email_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    email_id: Mapped[int | None] = mapped_column(ForeignKey("emails.id"))
    event_type: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(20))  # email | workflow
    evidence: Mapped[str] = mapped_column(Text, default="")
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime)

    conversation = relationship("Conversation", back_populates="events")
