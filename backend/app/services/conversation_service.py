"""Conversation matching and point-in-time conversation state."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Conversation, ConversationEvent, Email
from app.repositories import conversation_repository as repo
from app.services.priority_engine import ConversationContext
from app.services.similarity_service import SimilarEmail

CONFIRMED, PROBABLE, SIMILAR, UNRELATED = "CONFIRMED", "PROBABLE", "SIMILAR", "UNRELATED"
GENERIC_SUBJECTS = {"", "hello", "hi", "hello?", "query", "question", "help", "urgent", "update", "request", "issue", "problem",
                    "follow up", "follow-up", "reminder", "invoice", "support", "any update", "any update?", "complaint", "test"}


@dataclass
class Match:
    kind: str
    conversation_id: int | None = None
    evidence: list[dict] = field(default_factory=list)
    ambiguous: bool = False


def same_participants(a: Email, b: Email) -> bool:
    """Same sender, or `b` answers `a`. A shared support mailbox alone never links two customers."""
    if a.sender == b.sender:
        return True
    return a.sender in b.recipients and b.sender in a.recipients


class ConversationService:
    def __init__(self, settings: Settings):
        self.settings = settings

    # ------------------------------------------------------------------ matching
    def match(self, session: Session, email: Email, similar: list[SimilarEmail], context_dependent: bool) -> Match:
        """Find the conversation for `email` using only messages received before it."""
        linked = repo.find_by_message_ids(session, [email.in_reply_to, *email.references], email.received_at)
        if linked:
            parent = linked[-1]
            return Match(CONFIRMED, parent.conversation_id, [
                {"type": "message_header", "detail": "In-Reply-To/References names an earlier message", "email_id": parent.id}])

        earliest = email.received_at - timedelta(days=self.settings.thread_window_days)
        recent = [m for m in repo.find_recent_by_participants(session, email.sender, earliest, email.received_at)
                  if same_participants(email, m)]

        if email.reference_ids:
            wanted = set(email.reference_ids)
            for other in reversed(recent):
                if shared := sorted(wanted & set(other.reference_ids)):
                    return Match(CONFIRMED, other.conversation_id, [
                        {"type": "reference_id", "detail": f"Same participants and reference {', '.join(shared)}", "email_id": other.id}])

        if email.normalized_subject not in GENERIC_SUBJECTS:
            for other in reversed(recent):
                if other.normalized_subject == email.normalized_subject and not self._conflicting_references(email, other):
                    return Match(PROBABLE, other.conversation_id, [
                        {"type": "subject", "detail": "Same participants and normalized subject", "email_id": other.id}])

        by_id = {m.id: m for m in recent}
        semantic_from = email.received_at - timedelta(days=self.settings.semantic_thread_window_days)
        for hit in similar:
            other = by_id.get(hit.email_id)
            if (other and hit.score >= self.settings.same_sender_thread_min_cosine and other.received_at >= semantic_from
                    and not self._conflicting_references(email, other)):
                return Match(PROBABLE, other.conversation_id, [
                    {"type": "semantic", "detail": f"Same participants, similar content (cosine {hit.score:.2f})", "email_id": other.id}])

        if context_dependent and recent:
            return self._match_short_message(session, email, [m for m in recent if m.received_at >= semantic_from])

        if similar and similar[0].score >= self.settings.similar_email_min_cosine:
            return Match(SIMILAR, None, [{"type": "semantic", "email_id": similar[0].email_id,
                                          "detail": f"Similar wording (cosine {similar[0].score:.2f}) but a different case or participant"}])
        return Match(UNRELATED)

    def _match_short_message(self, session: Session, email: Email, recent: list[Email]) -> Match:
        """'Hello?' belongs to the sender's open case. Several open cases make it ambiguous."""
        ids = list(dict.fromkeys(m.conversation_id for m in reversed(recent) if m.sender == email.sender))
        if not ids:
            return Match(UNRELATED)
        cases = repo.load_cases(session, ids)
        still_open = [i for i in ids if case_status(cases[i].events, email.received_at)[0] != "RESOLVED"]
        chosen = (still_open or ids)[0]
        return Match(PROBABLE, chosen, [
            {"type": "short_message", "detail": "Short message from a sender with a recent conversation",
             "email_id": max(m.id for m in recent if m.conversation_id == chosen)}], ambiguous=len(still_open) > 1)

    @staticmethod
    def _conflicting_references(a: Email, b: Email) -> bool:
        return bool(a.reference_ids and b.reference_ids and not set(a.reference_ids) & set(b.reference_ids))

    def assign(self, session: Session, email: Email, match: Match) -> None:
        if match.conversation_id is None:
            late = repo.find_reply_waiting_for(session, email.message_id)
            if late is not None:  # an older message uploaded after its own reply
                match.kind, match.conversation_id = CONFIRMED, late.conversation_id
                match.evidence = [{"type": "message_header", "detail": "A stored reply refers to this message", "email_id": late.id}]
        if match.conversation_id is None:
            conversation = Conversation(thread_id=f"thr_{uuid.uuid4().hex[:16]}", subject=email.subject, created_at=email.received_at)
            session.add(conversation)
            session.flush()
            match.conversation_id = conversation.id
        email.conversation_id, email.match_type, email.match_evidence = match.conversation_id, match.kind, match.evidence

    # ------------------------------------------------------------------ duplicates
    def find_duplicate(self, session: Session, email: Email, similar: list[SimilarEmail], amounts: set[str], is_short: bool) -> tuple[Email, str] | None:
        if is_short:  # repeating "Any update?" is a follow-up, not a duplicate
            return None
        exact = repo.find_exact_copy(session, email)
        if exact:
            return exact, "Identical subject and body from the same sender"
        for hit in similar:
            if hit.score < self.settings.near_duplicate_min_cosine:
                break
            other = session.get(Email, hit.email_id)
            if (other.sender == email.sender and set(other.reference_ids) == set(email.reference_ids)
                    and email.received_at - other.received_at <= timedelta(hours=72)
                    and repo.amounts_of(session, other.id) == amounts):
                return other, f"Near-identical content from the same sender (cosine {hit.score:.2f})"
        return None

    # ------------------------------------------------------------------ events
    def record_events(self, session: Session, email: Email, signals: dict) -> None:
        """Store resolution / reopening stated in the email, dated by the email itself."""
        if email.is_auto_reply:
            return
        case = repo.load_cases(session, [email.conversation_id])[email.conversation_id]
        status, _ = case_status([e for e in case.events if e.occurred_at < email.received_at], email.received_at)
        severe = next((h for h in signals["impact"] if h["critical"]), None)
        if status == "RESOLVED" and (signals["reopened"] or severe):
            self._event(session, email, "REOPENED", (signals["reopened"] or severe)["evidence"])
        elif status != "RESOLVED" and signals["resolution"] and not signals["impact"]:
            self._event(session, email, "RESOLVED", signals["resolution"]["evidence"])

    @staticmethod
    def _event(session: Session, email: Email, kind: str, evidence: str) -> None:
        session.add(ConversationEvent(conversation_id=email.conversation_id, email_id=email.id, event_type=kind,
                                      source="email", evidence=evidence, occurred_at=email.received_at))
        session.flush()


# ---------------------------------------------------------------------- point-in-time state
def case_status(events, as_of: datetime) -> tuple[str, datetime | None]:
    """Status and the time of the event that set it. Events after `as_of` are invisible."""
    past = sorted((e for e in events if e.occurred_at <= as_of), key=lambda e: (e.occurred_at, e.id or 0))
    return (past[-1].event_type, past[-1].occurred_at) if past else ("OPEN", None)


def build_context(case: "repo.CaseView", as_of: datetime, focus_id: int | None = None) -> ConversationContext:
    """Context of a case at `as_of`, ignoring every later message and event.

    `focus_id` is the message being scored; impact and deadlines are inherited only from
    messages before it.
    """
    visible = sorted((m for m in case.messages if m.received_at <= as_of), key=lambda m: (m.received_at, m.id))
    if not visible:
        return ConversationContext()
    status, changed = case_status(case.events, as_of)
    if status == "RESOLVED":
        return ConversationContext(status=status, evidence=[{"detail": "Case resolved", "at": changed.isoformat()}])
    customer = visible[0].sender
    if focus_id is not None and any(m.id == focus_id and m.sender != customer for m in visible):
        return ConversationContext(status=status)  # a staff reply is not a customer waiting
    if status == "REOPENED":
        active = [m for m in visible if m.received_at >= changed]
    else:
        active = visible
    from_customer = [m for m in active if m.sender == customer and not m.is_auto_reply]
    if not from_customer:
        return ConversationContext(status=status)
    opened, later = from_customer[0], [m for m in from_customer[1:] if not m.is_duplicate]
    if focus_id is not None and focus_id in {m.id for m in later}:
        cut = next(i for i, m in enumerate(from_customer) if m.id == focus_id)
        earlier = [m for m in from_customer[:cut] if m.signals]
    else:
        earlier = []
    # A resolved-then-reopened case still concerns the original problem.
    if status == "REOPENED" and focus_id is not None:
        earlier = [m for m in visible if m.sender == customer and m.id != focus_id and m.signals and not m.is_auto_reply]
    impact = {h["signal"]: {**h, "email_id": m.id} for m in earlier for h in m.signals["impact"]}
    due = [{**d, "email_id": m.id} for m in earlier for d in m.signals["deadlines"]] if status != "REOPENED" else []
    return ConversationContext(
        follow_ups=len(later),
        unresolved_hours=max((as_of - opened.received_at).total_seconds() / 3600, 0.0),
        status=status,
        inherited_impact=sorted(impact.values(), key=lambda h: -h["severity"]),
        inherited_deadlines=due,
        evidence=[{"email_id": m.id, "received_at": m.received_at.isoformat(), "detail": f"Follow-up: {m.preview}"} for m in later],
    )


def summarize(case: "repo.CaseView", as_of: datetime) -> dict:
    visible = [m for m in case.messages if m.received_at <= as_of]
    status, changed = case_status(case.events, as_of)
    context = build_context(case, as_of)
    return {
        "message_count": len(visible),
        "customer_follow_ups": context.follow_ups,
        "first_message_at": visible[0].received_at if visible else None,
        "last_message_at": visible[-1].received_at if visible else None,
        "unresolved_hours": round(context.unresolved_hours, 2),
        "status": status,
        "status_changed_at": changed,
        "related_reference_ids": sorted({r for m in visible for r in m.reference_ids}),
        "participants": sorted({m.sender for m in visible}),
    }
