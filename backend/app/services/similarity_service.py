"""In-memory cosine search over committed emails. Results never include the query email,
later emails, other users' emails, or anything not yet received at the query time."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Email, Embedding


@dataclass(frozen=True)
class SimilarEmail:
    email_id: int
    score: float


class SimilarityIndex:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._lock = threading.Lock()
        self._last_id = 0
        self._count = 0
        self._ids = np.empty(0, dtype=np.int64)
        self._owners = np.empty(0, dtype=np.int64)
        self._times = np.empty(0, dtype=np.float64)
        self._matrix = np.empty((0, 0), dtype=np.float32)

    def rebuild(self, session: Session) -> None:
        """Start again after emails were deleted: the database may reuse their ids."""
        with self._lock:
            self._last_id = self._count = 0
        self.refresh(session)

    def refresh(self, session: Session) -> None:
        """Append emails committed since the last call, by any server and for all users. Call only after a commit."""
        with self._lock:
            newest = session.scalar(select(func.max(Email.id)), execution_options={"all_owners": True}) or 0
            if newest < self._last_id:  # another server replaced the emails
                self._last_id = self._count = 0
            if newest == self._last_id:
                return
            rows = session.execute(
                select(Email.id, Email.owner_id, Email.received_at, Embedding.vector)
                .join(Embedding, (Embedding.text_hash == Email.text_hash) & (Embedding.model_name == self.model_name))
                .where(Email.id > self._last_id).order_by(Email.id), execution_options={"all_owners": True}
            ).all()
            if not rows:
                return
            vectors = np.stack([np.frombuffer(r.vector, dtype=np.float32) for r in rows])
            needed = self._count + len(rows)
            if needed > len(self._matrix):  # grow geometrically so ingestion stays linear
                capacity = max(needed, 2 * len(self._matrix), 256)
                self._matrix = self._grow(self._matrix, (capacity, vectors.shape[1]))
                self._ids = self._grow(self._ids, (capacity,))
                self._owners = self._grow(self._owners, (capacity,))
                self._times = self._grow(self._times, (capacity,))
            window = slice(self._count, needed)
            self._matrix[window] = vectors
            self._ids[window] = [r.id for r in rows]
            self._owners[window] = [r.owner_id for r in rows]
            self._times[window] = [r.received_at.timestamp() for r in rows]
            self._count, self._last_id = needed, rows[-1].id

    @staticmethod
    def _grow(array: np.ndarray, shape: tuple) -> np.ndarray:
        grown = np.zeros(shape, dtype=array.dtype)
        if len(array):
            grown[:len(array)] = array
        return grown

    def search(self, owner_id: int, vector: np.ndarray, received_before: datetime, exclude_id: int | None,
               minimum: float, limit: int = 10) -> list[SimilarEmail]:
        with self._lock:
            if not self._count:
                return []
            ids, times = self._ids[:self._count], self._times[:self._count]
            moment = received_before.timestamp()
            earlier = times < moment
            if exclude_id is not None:
                earlier |= (times == moment) & (ids < exclude_id)
                earlier &= ids != exclude_id
            else:
                earlier |= times == moment
            candidates = np.flatnonzero(earlier & (self._owners[:self._count] == owner_id))
            if not len(candidates):
                return []
            scores = self._matrix[candidates] @ vector
            order = np.argsort(-scores)[:limit]
            return [SimilarEmail(int(ids[candidates[i]]), round(float(scores[i]), 4)) for i in order if scores[i] >= minimum]
