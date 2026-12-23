"""Email queries used by the API."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import utc_text
from app.models import ConversationEvent, Email, Feedback, Prediction, Workflow

DeadlineStatus = Literal["overdue", "approaching"]
APPROACHING_HOURS = 48
# Least finished first: one status for an email with several tasks.
TASK_STATE_ORDER = ("REOPENED", "RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED")


def _sql_time(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def scored_deadline():
    """SQL text of the deadline the priority engine used for an email, or NULL. Dates it set aside,
    as in advertisements and resolved cases, are not returned."""
    path = ("factors", "deadline", "evidence", 0, "deadline")
    return (select(utc_text(Prediction.priority_details[path].as_string())).where(Prediction.email_id == Email.id)
            .order_by(Prediction.id.desc()).limit(1).correlate(Email).scalar_subquery())


def case_is_unresolved(now: datetime):
    """The conversation's latest event at `now` is not a resolution."""
    latest = (select(ConversationEvent.event_type).where(ConversationEvent.conversation_id == Email.conversation_id, ConversationEvent.occurred_at <= now)
              .order_by(ConversationEvent.occurred_at.desc(), ConversationEvent.id.desc()).limit(1).correlate(Email).scalar_subquery())
    return func.coalesce(latest, "OPEN") != "RESOLVED"


def deadline_condition(status: DeadlineStatus, now: datetime):
    deadline = scored_deadline()
    if status == "overdue":
        return deadline < _sql_time(now)
    return deadline.between(_sql_time(now), _sql_time(now + timedelta(hours=APPROACHING_HOURS)))


def parse_deadline(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc) if value else None


def deadlines_of(session: Session, email_ids: list[int]) -> dict[int, datetime | None]:
    rows = session.execute(select(Email.id, scored_deadline()).where(Email.id.in_(email_ids)))
    return {email_id: parse_deadline(value) for email_id, value in rows}


def task_states(session: Session, email_ids: list[int]) -> dict[int, str]:
    found: dict[int, set[str]] = {}
    for email_id, state in session.execute(select(Workflow.email_id, Workflow.state).where(Workflow.email_id.in_(email_ids))):
        found.setdefault(email_id, set()).add(state)
    return {email_id: next(s for s in TASK_STATE_ORDER if s in states) for email_id, states in found.items()}


SORT_COLUMNS = {"received_at": Email.received_at, "priority": Email.current_score, "sender": Email.sender, "id": Email.id}


@dataclass
class EmailFilter:
    search: str | None = None
    category: str | None = None
    priority: str | None = None
    department: str | None = None
    needs_review: bool | None = None
    conversation_id: int | None = None
    received_from: datetime | None = None
    received_to: datetime | None = None
    unresolved: bool | None = None
    deadline_status: DeadlineStatus | None = None
    now: datetime | None = None  # required by the two filters above


def _apply(query: Select, f: EmailFilter) -> Select:
    if f.search:
        term = f.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        query = query.where(or_(*(c.ilike(pattern, escape="\\") for c in (Email.subject, Email.body_text, Email.sender))))
    for column, value in ((Email.current_category, f.category), (Email.current_level, f.priority), (Email.current_department, f.department),
                          (Email.needs_review, f.needs_review), (Email.conversation_id, f.conversation_id)):
        if value is not None:
            query = query.where(column == value)
    if f.received_from:
        query = query.where(Email.received_at >= f.received_from)
    if f.received_to:
        query = query.where(Email.received_at <= f.received_to)
    if f.unresolved is not None:
        condition = case_is_unresolved(f.now)
        query = query.where(condition if f.unresolved else ~condition)
    if f.deadline_status:
        # Finished cases have nothing left that could be late.
        query = query.where(deadline_condition(f.deadline_status, f.now), case_is_unresolved(f.now))
    return query


def list_emails(session: Session, f: EmailFilter, sort: str, descending: bool, page: int, page_size: int) -> tuple[list[Email], int, set[int]]:
    """One page, the total, and the ids on that page that have a human correction."""
    total = session.scalar(_apply(select(func.count(Email.id)), f))
    column = SORT_COLUMNS[sort]
    order = (column.desc(), Email.id.desc()) if descending else (column.asc(), Email.id.asc())
    rows = list(session.scalars(_apply(select(Email), f).order_by(*order).offset((page - 1) * page_size).limit(page_size)))
    corrected = set(session.scalars(select(Feedback.email_id).where(
        Feedback.email_id.in_([r.id for r in rows]),
        or_(Feedback.corrected_category.is_not(None), Feedback.corrected_priority.is_not(None), Feedback.corrected_department.is_not(None)))))
    return rows, total, corrected


def get_full(session: Session, email_id: int) -> Email | None:
    return session.scalars(select(Email).where(Email.id == email_id).options(
        selectinload(Email.entities), selectinload(Email.workflows), selectinload(Email.predictions))).first()


def latest_prediction(session: Session, email_id: int) -> Prediction | None:
    return session.scalars(select(Prediction).where(Prediction.email_id == email_id).order_by(Prediction.id.desc()).limit(1)).first()


def corrections(session: Session, email_id: int) -> list[Feedback]:
    return list(session.scalars(select(Feedback).where(Feedback.email_id == email_id).order_by(Feedback.id)))
