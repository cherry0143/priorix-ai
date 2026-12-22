"""Pretrained sentence embeddings with a database-backed cache."""
from __future__ import annotations

import hashlib
import logging
import os
import threading

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Embedding

logger = logging.getLogger("priorix.embeddings")


def text_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class EmbeddingService:
    def __init__(self, model_name: str, offline: bool = False):
        self.model_name = model_name
        self.offline = offline
        self.error: str | None = None
        self._model = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        """Load from the local cache, downloading once if permitted."""
        try:
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            from sentence_transformers import SentenceTransformer
            from transformers.utils import logging as transformers_logging

            transformers_logging.disable_progress_bar()
            # The model is public: token=False keeps any saved Hugging Face login out of requests.
            options = {"device": "cpu", "token": False}
            try:
                self._model = SentenceTransformer(self.model_name, local_files_only=True, **options)
            except Exception:
                if self.offline:
                    raise
                self._model = SentenceTransformer(self.model_name, **options)
        except Exception as exc:
            self.error = f"{exc.__class__.__name__}: embedding model could not be loaded"
            logger.warning(self.error)
        return self.available

    def encode(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("Embedding model is not loaded")
        with self._lock:
            vectors = self._model.encode(
                texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
            )
        return vectors.astype(np.float32)

    def encode_cached(self, session: Session, texts: list[str]) -> list[np.ndarray] | None:
        """Embeddings for `texts`, computing only those not cached. None if unavailable."""
        if not self.available:
            return None
        keys = [text_key(t) for t in texts]
        unique = dict(zip(keys, texts))
        found: dict[str, np.ndarray] = {}
        key_list = list(unique)
        for i in range(0, len(key_list), 500):
            rows = session.execute(
                select(Embedding.text_hash, Embedding.vector).where(
                    Embedding.model_name == self.model_name, Embedding.text_hash.in_(key_list[i:i + 500])
                )
            )
            found.update({key: np.frombuffer(blob, dtype=np.float32) for key, blob in rows})
        missing = [k for k in key_list if k not in found]
        if missing:
            for key, vector in zip(missing, self.encode([unique[k] for k in missing])):
                found[key] = vector
                session.add(Embedding(text_hash=key, model_name=self.model_name, vector=vector.tobytes()))
            session.flush()
        return [found[k] for k in keys]
