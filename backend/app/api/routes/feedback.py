from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import ContainerDep, SessionDep
from app.core.exceptions import InvalidInputError, NotFoundError
from app.models import Category, Email, Feedback
from app.repositories.email_repository import corrections, latest_prediction
from app.schemas.prediction import FeedbackCreate, FeedbackOut

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post("", response_model=FeedbackOut, status_code=201, summary="Record a human correction")
def create_feedback(request: FeedbackCreate, container: ContainerDep, session: SessionDep):
    """The original prediction is kept. Corrections are never used as model input."""
    email = session.get(Email, request.email_id)
    if email is None:
        raise NotFoundError(f"Email {request.email_id} does not exist")
    if request.corrected_category and not session.scalars(select(Category).where(Category.name == request.corrected_category)).first():
        raise InvalidInputError(f"Category '{request.corrected_category}' does not exist")
    prediction = latest_prediction(session, email.id)
    record = Feedback(
        **request.model_dump(), prediction_id=prediction.id, created_at=container.clock.real_now(),
        original={"category": prediction.category, "department": prediction.department, "priority": prediction.priority_level,
                  "priority_score": prediction.priority_score, "current_priority": email.current_level,
                  "classifier_version": prediction.classifier_version, "priority_model_version": prediction.priority_model_version})
    with container.pipeline.write_lock:
        session.add(record)
        session.commit()
    return record


@router.get("/{email_id}", response_model=list[FeedbackOut], summary="All corrections for an email")
def get_feedback(email_id: int, session: SessionDep):
    if session.get(Email, email_id) is None:
        raise NotFoundError(f"Email {email_id} does not exist")
    return corrections(session, email_id)
