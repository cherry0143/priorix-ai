from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ContainerDep, EmailDep, SessionDep, paginate
from app.container import Container
from app.core.exceptions import NotFoundError, UnavailableError
from app.models import Email, IngestionJob
from app.repositories import email_repository
from app.repositories.conversation_repository import load_cases
from app.repositories.email_repository import DeadlineStatus, EmailFilter
from app.schemas.common import Page, PriorityLevel, UTCDatetime
from app.schemas.email import AnalyzeRequest, EmailInput, EmailListItem, SimilarResponse, UploadResult
from app.schemas.prediction import CounterfactualRequest
from app.services import csv_io
from app.services.conversation_service import summarize
from app.services.explainability import build_explanation, build_review
from app.services.pipeline import embedding_text
from app.services.preprocessing import clean_email

router = APIRouter(prefix="/emails", tags=["Emails"])
EXPORT_COLUMNS = ("id", "sender", "subject", "received_at", "conversation_id", "category", "department", "priority_level", "priority_score", "needs_review",
                  "is_duplicate", "human_corrected")


def _run_job(container: Container, owner_id: int, job_id: str, sources: list[EmailInput]) -> None:
    """Process a parsed upload and record progress on the job row."""
    with container.session_for(owner_id) as session, container.session_for(owner_id) as progress:
        job = progress.get(IngestionJob, job_id)
        rejected, base_errors = job.failed, list(job.errors)

        def update(processed: int, created: int, skipped: int, errors: list[dict]) -> None:
            job.processed, job.created, job.skipped_existing = rejected + processed, created, skipped
            job.failed, job.errors = rejected + len(errors), [*base_errors, *errors][:100]
            progress.commit()

        try:
            created, skipped, errors = container.pipeline.ingest(session, sources, update)
            update(len(sources), len(created), skipped, errors)
            job.status = "COMPLETED"
        except Exception:
            session.rollback()
            progress.rollback()
            job.status = "FAILED"
            raise
        finally:
            job.finished_at = container.clock.real_now()
            progress.commit()


@router.post("/upload", response_model=UploadResult, status_code=201, summary="Upload a CSV of emails")
def upload(container: ContainerDep, session: SessionDep, tasks: BackgroundTasks, response: Response,
           file: Annotated[UploadFile, File(description="UTF-8 CSV with sender, subject, body, received_at")],
           background: Annotated[bool, Query(description="Return 202 at once and poll the job")] = False):
    """Idempotent: emails already stored are skipped. Invalid rows are reported and do not
    stop valid ones. Naive timestamps are read in the application timezone."""
    content = file.file.read(container.settings.max_upload_bytes + 1)
    sources, errors, ignored = csv_io.parse_upload(content, container.settings)
    job = IngestionJob(id=uuid.uuid4().hex, status="RUNNING", total=len(sources) + len(errors), processed=len(errors), created=0,
                       skipped_existing=0, failed=len(errors), errors=errors[:100], ignored_columns=ignored, started_at=container.clock.real_now())
    session.add(job)
    session.commit()
    if background and not container.settings.demo_only:  # servers started on demand stop after answering
        tasks.add_task(_run_job, container, job.owner_id, job.id, sources)
        response.status_code = 202
    else:
        _run_job(container, job.owner_id, job.id, sources)
        session.refresh(job)
    return job


@router.get("/upload/{job_id}", response_model=UploadResult, summary="Progress of an upload")
def upload_status(job_id: str, session: SessionDep):
    if job := session.get(IngestionJob, job_id):
        return job
    raise NotFoundError("Upload job does not exist")


@router.post("/analyze", status_code=201, summary="Analyse one email")
def analyze(request: AnalyzeRequest, container: ContainerDep, session: SessionDep, response: Response) -> dict:
    """Returns the full review. 201 when stored, 200 when it already existed or `persist` is false."""
    source = EmailInput(**request.model_dump(exclude={"persist"}))
    if request.persist:
        email, created, elapsed = container.pipeline.analyze(session, source)
        review = build_review(session, email_repository.get_full(session, email.id))
        if not created:
            response.status_code = 200
        return {"stored": True, "already_existed": not created, "processing_ms": round(elapsed, 2), **review}
    with container.pipeline.write_lock:
        try:
            if found := container.pipeline.existing(session, source):
                review = build_review(session, email_repository.get_full(session, found.id))
                response.status_code = 200
                return {"stored": True, "already_existed": True, "processing_ms": 0.0, **review}
            email = container.pipeline.process(session, container.pipeline.prepare(session, [source])[0])
            session.expire(email)
            review = build_review(session, email_repository.get_full(session, email.id))
        finally:
            session.rollback()
    response.status_code = 200
    review["id"] = review["conversation"]["id"] = review["prediction"]["id"] = None
    for workflow in review["workflows"]:
        workflow["id"] = None
    return {"stored": False, "already_existed": False, **review}


def filters(container: ContainerDep, session: SessionDep, search: Annotated[str | None, Query(max_length=200, description="Text in subject, body or sender")] = None,
            category: str | None = None, priority: PriorityLevel | None = None, department: str | None = None,
            needs_review: bool | None = None, conversation_id: int | None = None,
            received_from: UTCDatetime | None = None, received_to: UTCDatetime | None = None,
            unresolved: Annotated[bool | None, Query(description="Whether the case is still open at the current (or simulated) time")] = None,
            deadline_status: Annotated[DeadlineStatus | None, Query(description="Open cases whose deadline has passed, or falls within 48 hours")] = None) -> EmailFilter:
    return EmailFilter(search, category, priority, department, needs_review, conversation_id, received_from, received_to, unresolved, deadline_status,
                       container.simulation.now(session))


def _list_items(session: Session, rows: list[Email], corrected: set[int], now: datetime) -> list[dict]:
    """List rows with details fetched in bulk, so a client needs no request per row."""
    ids = [r.id for r in rows]
    deadlines, states = email_repository.deadlines_of(session, ids), email_repository.task_states(session, ids)
    cases = {k: summarize(c, max(now, *(m.received_at for m in c.messages)))
             for k, c in load_cases(session, list({r.conversation_id for r in rows})).items()}
    return [{**_list_item(r, corrected), "preview": " ".join(r.body_text.split())[:160], "deadline": deadlines.get(r.id), "task_state": states.get(r.id),
             "message_count": cases[r.conversation_id]["message_count"], "customer_follow_ups": cases[r.conversation_id]["customer_follow_ups"]} for r in rows]


def _list_item(email: Email, corrected: set[int]) -> dict:
    return {"id": email.id, "sender": email.sender, "subject": email.subject, "received_at": email.received_at,
            "conversation_id": email.conversation_id, "category": email.current_category, "department": email.current_department,
            "priority_level": email.current_level, "priority_score": email.current_score, "needs_review": email.needs_review,
            "is_duplicate": email.duplicate_of_id is not None, "human_corrected": email.id in corrected}


FilterDep = Annotated[EmailFilter, Depends(filters)]


@router.get("", response_model=Page[EmailListItem], summary="List, search, filter and sort emails")
def list_emails(session: SessionDep, container: ContainerDep, criteria: FilterDep, sort: Literal["received_at", "priority", "sender", "id"] = "received_at",
                order: Literal["asc", "desc"] = "desc", page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    rows, total, corrected = email_repository.list_emails(session, criteria, sort, order == "desc", page, page_size)
    return paginate(_list_items(session, rows, corrected, container.simulation.now(session)), total, page, page_size)


@router.get("/export.csv", summary="Export filtered emails without their bodies", response_class=Response)
def export(session: SessionDep, criteria: FilterDep) -> Response:
    """Cells that a spreadsheet would run as a formula are prefixed with an apostrophe."""
    rows, _, corrected = email_repository.list_emails(session, criteria, "id", False, 1, 100_000)
    items = [_list_item(r, corrected) for r in rows]
    header = list(EXPORT_COLUMNS)
    text = csv_io.write_csv(header, ([i[h].isoformat() if isinstance(i[h], datetime) else i[h] for h in header] for i in items))
    return Response(text, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="emails.csv"'})


@router.get("/{email_id}", summary="Complete single-email review")
def get_review(email: EmailDep, session: SessionDep) -> dict:
    """Email, extracted fields, prediction, explanation summary, workflows, conversation and corrections."""
    return build_review(session, email)


@router.get("/{email_id}/similar", response_model=SimilarResponse, summary="Earlier emails with similar content")
def similar(email: EmailDep, container: ContainerDep, session: SessionDep, limit: Annotated[int, Query(ge=1, le=50)] = 5,
            minimum: Annotated[float | None, Query(ge=0, le=1, description="Minimum cosine")] = None):
    """Only emails received before this one are considered; the email never matches itself."""
    threshold = container.settings.similar_email_min_cosine if minimum is None else minimum
    vectors = container.pipeline.embeddings.encode_cached(session, [embedding_text(clean_email(email.subject, email.body_text))])
    if vectors is None:
        raise UnavailableError("Embedding model is unavailable, so similarity search cannot run", {"component": "embedding_model"})
    session.commit()
    container.pipeline.index.refresh(session)
    hits = container.pipeline.index.search(email.owner_id, vectors[0], email.received_at, email.id, threshold, limit)
    found = {e.id: e for e in session.scalars(select(Email).where(Email.id.in_([h.email_id for h in hits])))}
    return {"email_id": email.id, "minimum_cosine": threshold, "items": [{
        "email_id": h.email_id, "score": h.score, "subject": found[h.email_id].subject, "sender": found[h.email_id].sender,
        "received_at": found[h.email_id].received_at, "conversation_id": found[h.email_id].conversation_id,
        "relationship": "SAME_CONVERSATION" if found[h.email_id].conversation_id == email.conversation_id else "SEMANTICALLY_SIMILAR"} for h in hits]}


@router.get("/{email_id}/explain", summary="Evidence behind every prediction")
def explain(email: EmailDep) -> dict:
    return build_explanation(email)


@router.post("/{email_id}/counterfactual", summary="Recalculate priority with some factors disabled")
def counterfactual(email: EmailDep, request: CounterfactualRequest, container: ContainerDep, session: SessionDep) -> dict:
    """Read-only. Rules that depend on a disabled factor are skipped as well."""
    prediction = email.predictions[-1]
    as_of = max(request.as_of or prediction.as_of, email.received_at)
    original = container.pipeline.score_at(session, email, prediction, as_of)
    changed = container.pipeline.score_at(session, email, prediction, as_of, request.disabled_factors)
    skipped = [r["rule"] for r in original.rules if set(r["depends_on"]) & set(request.disabled_factors)]
    return {"email_id": email.id, "as_of": as_of, "disabled_factors": request.disabled_factors, "skipped_rules": skipped,
            "original": original.as_dict(), "counterfactual": changed.as_dict(), "score_change": round(changed.score - original.score, 2), "persisted": False}
