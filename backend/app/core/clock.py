"""Injectable clock. Simulated time belongs to each user: see SimulationService.now."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Clock:
    def __init__(self, source: Callable[[], datetime] = utc_now):
        self._source = source

    def real_now(self) -> datetime:
        return self._source()
