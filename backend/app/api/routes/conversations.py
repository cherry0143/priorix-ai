from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import ContainerDep, SessionDep, paginate
from app.core.exceptions import NotFoundError
from app.models import Conversation, Email
from app.repositories.conversation_repository import load_cases
from app.services.conversation_service import summarize

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("", summary="List conversations, most recent first")
def list_conversations(container: ContainerDep, session: SessionDep, status: Literal["OPEN", "RESOLVED", "REOPENED"] | None = None,
                       min_messages: Annotated[int, Query(ge=1)] = 1, page: Annotated[int, Query(ge=1)] = 1,
                       page_size: Annotated[int, Query(ge=1, le=100)] = 20) -> dict:
    """Status and durations are calculated for the current (or simulated) time."""
    last = func.max(Email.received_at)
    rows = session.execute(
        select(Conversation.id, Conversation.thread_id, Conversation.subject).join(Email).group_by(Conversation.id)
        .having(func.count(Email.id) >= min_messages).order_by(last.desc(), Conversation.id.desc())).all()
    now = container.simulation.now(session)
    if status is None:  # status is derived, so only a status filter needs every case
        shown = rows[(page - 1) * page_size:page * page_size]
        cases, total = load_cases(session, [r.id for r in shown]), len(rows)
    else:
        cases = load_cases(session, [r.id for r in rows])
        matching = [r for r in rows if summarize(cases[r.id], now)["status"] == status]
        shown, total = matching[(page - 1) * page_size:page * page_size], len(matching)
    return paginate([{"id": r.id, "thread_id": r.thread_id, "subject": r.subject, **summarize(cases[r.id], now)} for r in shown], total, page, page_size)


@router.get("/{conversation_id}", summary="One conversation with its messages and events")
def get_conversation(conversation_id: int, container: ContainerDep, session: SessionDep) -> dict:
    conversation = session.get(Conversation, conversation_id)
    if conversation is None:
        raise NotFoundError(f"Conversation {conversation_id} does not exist")
    now = container.simulation.now(session)
    case = load_cases(session, [conversation_id])[conversation_id]
    return {
        "id": conversation.id, "thread_id": conversation.thread_id, "subject": conversation.subject, "as_of": now, **summarize(case, now),
        "messages": [{"id": e.id, "sender": e.sender, "subject": e.subject, "preview": " ".join(e.body_text.split())[:200], "received_at": e.received_at,
                      "match_type": e.match_type, "match_evidence": e.match_evidence, "is_auto_reply": e.is_auto_reply,
                      "is_duplicate": e.duplicate_of_id is not None, "priority_level": e.current_level, "priority_score": e.current_score}
                     for e in sorted(conversation.emails, key=lambda e: (e.received_at, e.id))],
        "events": [{"event_type": e.event_type, "source": e.source, "email_id": e.email_id, "evidence": e.evidence, "occurred_at": e.occurred_at}
                   for e in case.events],
    }
