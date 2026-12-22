from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.api.deps import ContainerDep, SessionDep, paginate, require_admin
from app.core.exceptions import InvalidInputError, NotFoundError
from app.models import Email, Workflow, WorkflowRule
from app.repositories.email_repository import DeadlineStatus, deadline_condition, deadlines_of
from app.schemas.common import Page, PriorityLevel
from app.schemas.workflow import State, WorkflowOut, WorkflowRuleOut, WorkflowRuleUpdate, WorkflowUpdate
from app.services.workflow_engine import change_state

router = APIRouter(tags=["Workflows"])


def _payloads(session: Session, tasks: list[Workflow]) -> list[dict]:
    """Tasks with the email facts needed to act on them. A task is due when its email's scored deadline is."""
    due = deadlines_of(session, list({t.email_id for t in tasks}))
    return [{**{c.name: getattr(t, c.name) for c in Workflow.__table__.columns}, "events": t.events, "email_subject": t.email.subject, "email_sender": t.email.sender,
             "priority_level": t.email.current_level, "priority_score": t.email.current_score, "due_at": due.get(t.email_id)} for t in tasks]


@router.get("/workflows", response_model=Page[WorkflowOut], summary="List recommended tasks")
def list_workflows(session: SessionDep, container: ContainerDep, state: State | None = None, department: str | None = None, email_id: int | None = None,
                   priority: PriorityLevel | None = None, search: Annotated[str | None, Query(max_length=200, description="Text in the task, email subject or sender")] = None,
                   deadline_status: Annotated[DeadlineStatus | None, Query(description="Unfinished tasks past their due date, or due within 48 hours")] = None,
                   page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    conditions = [c == v for c, v in ((Workflow.state, state), (Workflow.department, department), (Workflow.email_id, email_id)) if v is not None]
    if priority:
        conditions.append(Email.current_level == priority)
    if search:
        pattern = "%" + search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conditions.append(or_(*(c.ilike(pattern, escape="\\") for c in (Workflow.recommended_action, Email.subject, Email.sender))))
    if deadline_status:
        conditions += [deadline_condition(deadline_status, container.simulation.now(session)), Workflow.state != "RESOLVED"]
    total = session.scalar(select(func.count(Workflow.id)).join(Email).where(*conditions))
    rows = session.scalars(select(Workflow).join(Email).where(*conditions).options(selectinload(Workflow.events), contains_eager(Workflow.email)).order_by(Workflow.id.desc())
                           .offset((page - 1) * page_size).limit(page_size))
    return paginate(_payloads(session, list(rows)), total, page, page_size)


@router.patch("/workflows/{workflow_id}", response_model=WorkflowOut, summary="Change state, assignee or department")
def update_workflow(workflow_id: int, request: WorkflowUpdate, container: ContainerDep, session: SessionDep):
    """A local, recorded change only: no email, refund or reset is ever triggered."""
    with container.pipeline.write_lock:
        workflow = session.get(Workflow, workflow_id)
        if workflow is None:
            raise NotFoundError(f"Workflow {workflow_id} does not exist")
        now = container.clock.real_now()
        if request.assignee is not None:
            workflow.assignee = request.assignee
        if request.department is not None:
            workflow.department = request.department
        workflow.updated_at = now
        if request.state is not None and change_state(session, workflow, request.state, request.actor, request.note, now):
            container.pipeline.refresh_priorities(session, "conversation_status_changed", [workflow.email.conversation_id])
        session.commit()
    session.refresh(workflow)
    return _payloads(session, [workflow])[0]


@router.get("/workflow-rules", response_model=list[WorkflowRuleOut], summary="Action-to-department routing rules")
def list_rules(session: SessionDep):
    return list(session.scalars(select(WorkflowRule).order_by(WorkflowRule.action_type)))


@router.patch("/workflow-rules/{rule_id}", response_model=WorkflowRuleOut, dependencies=[Depends(require_admin)], summary="Change a routing rule")
def update_rule(rule_id: int, request: WorkflowRuleUpdate, container: ContainerDep, session: SessionDep):
    """Affects emails analysed from now on; existing recommendations are unchanged."""
    rule = session.get(WorkflowRule, rule_id)
    if rule is None:
        raise NotFoundError(f"Workflow rule {rule_id} does not exist")
    changes = {k: v for k, v in request.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise InvalidInputError("No changes were provided")
    with container.pipeline.write_lock:
        for field, value in changes.items():
            setattr(rule, field, value)
        session.commit()
    return rule
