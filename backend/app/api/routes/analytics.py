from __future__ import annotations

import json
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import ContainerDep, SessionDep
from app.container import Container
from app.core.exceptions import UnavailableError
from app.models import Conversation, Email, Feedback, Workflow
from app.repositories.conversation_repository import load_cases
from app.repositories.email_repository import APPROACHING_HOURS, case_is_unresolved, deadline_condition
from app.schemas.analytics import Dashboard
from app.services.conversation_service import case_status

router = APIRouter(tags=["Analytics"])


def _metric(container: Container, name: str) -> dict:
    """Read a report written by training/evaluate.py. Missing reports are an error, not zeros."""
    path = container.settings.artifacts_dir / "metrics" / f"{name}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise UnavailableError(f"Report '{name}' is not available; run `python -m training.evaluate`") from exc


def _audit_summary(report: dict) -> dict:
    """The audit as recorded. Checks that could not be run stay separate from those that passed."""
    return {
        "status": report["audit_status"], "generated_at": report["generated_at"], "scope": report["scope"], "models_audited": report["models_audited"],
        "split_counts": {name: split["count"] for name, split in report["split_hashes"].items()},
        "checks": [{"check": c["check"], "status": c["status"], "reason": c.get("reason")} for c in [*report["verified_checks"], *report["not_verifiable_checks"]]],
        "duplicate_counts": report["duplicate_counts"], "temporal_checks": report["temporal_checks"],
    }


def _counts(session, column) -> list[dict]:
    return [{"name": n, "count": c} for n, c in session.execute(select(column, func.count()).group_by(column).order_by(func.count().desc()))]


@router.get("/dashboard", response_model=Dashboard, summary="Operational counts")
def dashboard(container: ContainerDep, session: SessionDep):
    """Counts of stored predictions; human corrections are counted separately."""
    now = container.simulation.now(session)
    ids = list(session.scalars(select(Conversation.id)))
    # During a simulation, a case whose first message is still in the future does not exist yet.
    started = [c for c in load_cases(session, ids).values() if any(m.received_at <= now for m in c.messages)]
    statuses = [case_status(c.events, now)[0] for c in started]
    open_case = case_is_unresolved(now)
    top = session.scalars(select(Email).where(Email.current_score.is_not(None)).order_by(Email.current_score.desc(), Email.received_at.desc()).limit(10))
    count = lambda *where: session.scalar(select(func.count(Email.id)).where(*where))  # noqa: E731
    return {
        "total_emails": count(), "by_priority": _counts(session, Email.current_level), "by_category": _counts(session, Email.current_category),
        "by_department": _counts(session, Email.current_department), "needs_review": count(Email.needs_review),
        "duplicates": count(Email.duplicate_of_id.is_not(None)), "human_corrections": session.scalar(select(func.count(Feedback.id))),
        "conversations": len(ids), "open_conversations": sum(s != "RESOLVED" for s in statuses),
        "critical_unresolved": count(Email.current_level == "CRITICAL", open_case, Email.received_at <= now),
        "deadlines": {**{s: count(deadline_condition(s, now), open_case, Email.received_at <= now) for s in ("approaching", "overdue")},
                      "window_hours": APPROACHING_HOURS},
        "workflow_states": _counts(session, Workflow.state),
        "top_priority_emails": [{"id": e.id, "subject": e.subject, "sender": e.sender, "level": e.current_level, "score": e.current_score,
                                 "category": e.current_category} for e in top],
    }


@router.get("/analytics", summary="Measured evaluation results")
def analytics(container: ContainerDep) -> dict:
    audit = _metric(container, "leakage_report")
    return {"classification": _metric(container, "classification_report"), "priority": _metric(container, "priority_report"),
            "comparison": _metric(container, "model_comparison"), "leakage_audit_status": audit["audit_status"], "leakage_audit": _audit_summary(audit)}


@router.get("/analytics/confusion-matrix", summary="Confusion matrix on the held-out test set")
def confusion_matrix(container: ContainerDep, task: Literal["category", "priority"] = "category") -> dict:
    return _metric(container, "confusion_matrix")[task]


@router.get("/analytics/misclassifications", summary="Most frequent errors on the held-out test set")
def misclassifications(container: ContainerDep, task: Literal["category", "priority"] = "category",
                       limit: Annotated[int, Query(ge=1, le=100)] = 20) -> dict:
    report = _metric(container, "misclassifications")[task]
    return {**report, "most_frequent": report["most_frequent"][:limit], "examples": report["examples"][:limit]}
