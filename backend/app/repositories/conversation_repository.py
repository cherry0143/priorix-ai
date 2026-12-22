"""Queries for conversations and point-in-time case views."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import Text, select
from sqlalchemy.orm import Session, aliased

from app.models import ConversationEvent, Email, ExtractedEntity, Prediction


@dataclass(frozen=True)
class MessageView:
    id: int
    sender: str
    received_at: datetime
    is_auto_reply: bool
    is_duplicate: bool
    reference_ids: list[str]
    preview: str
    signals: dict | None


@dataclass
class CaseView:
    conversation_id: int
    messages: list[MessageView] = field(default_factory=list)
    events: list[ConversationEvent] = field(default_factory=list)


def _chunks(items: list, size: int = 500):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def load_cases(session: Session, conversation_ids: list[int]) -> dict[int, CaseView]:
    """Bulk-load messages with their stored signals, plus events, in a few queries."""
    cases = {i: CaseView(i) for i in conversation_ids}
    newer = aliased(Prediction)
    latest = ~select(newer.id).where(newer.email_id == Prediction.email_id, newer.id > Prediction.id).exists()
    for chunk in _chunks(list(cases)):
        rows = session.execute(
            select(Email.id, Email.conversation_id, Email.sender, Email.received_at, Email.is_auto_reply, Email.duplicate_of_id,
                   Email.reference_ids, Email.body_text, Prediction.signals)
            .outerjoin(Prediction, (Prediction.email_id == Email.id) & latest)
            .where(Email.conversation_id.in_(chunk)).order_by(Email.received_at, Email.id)
        )
        for r in rows:
            cases[r.conversation_id].messages.append(MessageView(
                r.id, r.sender, r.received_at, r.is_auto_reply, r.duplicate_of_id is not None, r.reference_ids or [],
                " ".join(r.body_text.split())[:80], r.signals))
        events = select(ConversationEvent).where(ConversationEvent.conversation_id.in_(chunk)).order_by(ConversationEvent.occurred_at)
        for event in session.scalars(events):
            cases[event.conversation_id].events.append(event)
    return cases


def find_by_message_ids(session: Session, message_ids: list[str | None], before: datetime) -> list[Email]:
    wanted = [m for m in message_ids if m]
    if not wanted:
        return []
    return list(session.scalars(
        select(Email).where(Email.message_id.in_(wanted), Email.received_at <= before).order_by(Email.received_at, Email.id)))


def find_reply_waiting_for(session: Session, message_id: str | None) -> Email | None:
    if not message_id:
        return None
    return session.scalars(select(Email).where(Email.in_reply_to == message_id).order_by(Email.received_at)).first()


def find_recent_by_participants(session: Session, sender: str, earliest: datetime, before: datetime) -> list[Email]:
    """Earlier emails sent by, or addressed to, this sender (oldest first)."""
    window = (Email.received_at >= earliest, Email.received_at <= before, Email.conversation_id.is_not(None))
    sent = session.scalars(select(Email).where(Email.sender == sender, *window)).all()
    # Recipients are a JSON list; the quoted LIKE is a prefilter and callers verify membership.
    escaped = sender.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    addressed = session.scalars(
        select(Email).where(Email.recipients.cast(Text).like(f'%"{escaped}"%', escape="\\"), Email.sender != sender, *window)).all()
    return sorted([*sent, *addressed], key=lambda e: (e.received_at, e.id))


def find_exact_copy(session: Session, email: Email) -> Email | None:
    return session.scalars(
        select(Email).where(Email.content_hash == email.content_hash, Email.sender == email.sender,
                            Email.received_at <= email.received_at, Email.duplicate_of_id.is_(None)).order_by(Email.received_at)
    ).first()


def amounts_of(session: Session, email_id: int) -> set[str]:
    return set(session.scalars(select(ExtractedEntity.normalized_value).where(
        ExtractedEntity.email_id == email_id, ExtractedEntity.entity_type == "MONETARY_AMOUNT")))
