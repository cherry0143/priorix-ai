"""Injectable clock. Simulated time never touches stored email timestamps."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Clock:
    def __init__(self, source: Callable[[], datetime] = utc_now):
        self._source = source
        self._simulated: datetime | None = None

    def real_now(self) -> datetime:
        return self._source()

    def now(self) -> datetime:
        """Simulated time when a simulation is active, otherwise real time."""
        return self._simulated or self.real_now()

    @property
    def is_simulated(self) -> bool:
        return self._simulated is not None

    def set_simulated(self, moment: datetime) -> None:
        if moment.tzinfo is None:
            raise ValueError("Simulated time must be timezone-aware")
        self._simulated = moment.astimezone(timezone.utc)

    def advance(self, hours: float) -> datetime:
        if hours <= 0:
            raise ValueError("Simulation can only be advanced forwards")
        self.set_simulated(self.now() + timedelta(hours=hours))
        return self.now()

    def reset(self) -> None:
        self._simulated = None
