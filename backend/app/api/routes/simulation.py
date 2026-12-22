from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ContainerDep, SessionDep
from app.core.exceptions import ConflictError
from app.schemas.prediction import SimulationAdvance

router = APIRouter(prefix="/simulation", tags=["Simulation"])


@router.get("/status", summary="Real or simulated time")
def status(container: ContainerDep, session: SessionDep) -> dict:
    return container.simulation.status(session)


@router.post("/advance", summary="Advance simulated time and compare priorities")
def advance(request: SimulationAdvance, container: ContainerDep, session: SessionDep) -> dict:
    """Returns before-and-after priorities of open cases. Stored emails, deadlines and
    priorities are not modified."""
    with container.pipeline.write_lock:
        return container.simulation.advance(session, request)


@router.post("/reset", summary="Return to real time")
def reset(container: ContainerDep, session: SessionDep) -> dict:
    with container.pipeline.write_lock:
        return container.simulation.reset(session)


@router.post("/recalculate", summary="Refresh stored priorities of open cases at the real current time")
def recalculate(container: ContainerDep, session: SessionDep) -> dict:
    """Appends to the priority history. Refused during a simulation so the two never mix."""
    if container.simulation.is_active(session):
        raise ConflictError("Reset the simulation before recalculating stored priorities")
    with container.pipeline.write_lock:
        changes = container.pipeline.refresh_priorities(session, "scheduled_recalculation")
        session.commit()
    return {"calculated_at": container.clock.real_now(), "changed": len(changes), "items": changes}
