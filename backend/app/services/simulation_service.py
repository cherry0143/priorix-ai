"""Time simulation. Results are returned, never written to operational tables."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.models import Email, SimulationState
from app.schemas.prediction import SimulationAdvance
from app.services.pipeline import AnalysisPipeline


class SimulationService:
    def __init__(self, clock: Clock, pipeline: AnalysisPipeline):
        self.clock, self.pipeline = clock, pipeline

    def restore(self, session: Session) -> None:
        """Continue an active simulation after a restart."""
        if state := session.get(SimulationState, 1):
            self.clock.set_simulated(state.simulated_time)

    def status(self, session: Session) -> dict:
        state = session.get(SimulationState, 1)
        return {
            "active": state is not None,
            "current_time": self.clock.now(),
            "real_time": self.clock.real_now(),
            "simulation_started_from": state.base_time if state else None,
            "advanced_hours": round((state.simulated_time - state.base_time).total_seconds() / 3600, 4) if state else 0.0,
        }

    def advance(self, session: Session, request: SimulationAdvance) -> dict:
        state = session.get(SimulationState, 1)
        if state is None:
            base = self._start(session, request)
            state = SimulationState(id=1, base_time=base, simulated_time=base)
            session.add(state)
        before = state.simulated_time
        after = before + timedelta(hours=request.hours)
        first, second = self.pipeline.recalculate(session, [before, after])
        state.simulated_time = after
        session.commit()
        self.clock.set_simulated(after)
        items = []
        for a, b in zip(first, second):
            items.append({
                "email_id": a.email.id, "conversation_id": a.email.conversation_id, "subject": a.email.subject,
                "before": {"score": a.result.score, "level": a.result.level},
                "after": {"score": b.result.score, "level": b.result.level},
                "changed_factors": {k: {"before": f["points"], "after": b.result.factors[k]["points"]}
                                    for k, f in a.result.factors.items() if f["points"] != b.result.factors[k]["points"]},
                "rules_after": [r["rule"] for r in b.result.rules],
            })
        changed = [i for i in items if i["before"] != i["after"]]
        changed.sort(key=lambda i: (i["before"]["score"] - i["after"]["score"], -i["after"]["score"]))
        return {
            **self.status(session), "previous_time": before, "open_cases_recalculated": len(items), "changed": len(changed),
            "level_changes": sum(i["before"]["level"] != i["after"]["level"] for i in changed), "items": changed,
        }

    def reset(self, session: Session) -> dict:
        if state := session.get(SimulationState, 1):
            session.delete(state)
            session.commit()
        self.clock.reset()
        return self.status(session)

    def _start(self, session: Session, request: SimulationAdvance) -> datetime:
        if request.start_at:
            return request.start_at
        latest = session.scalar(select(func.max(Email.received_at))) if request.start == "latest_email" else None
        return latest or self.clock.real_now()
