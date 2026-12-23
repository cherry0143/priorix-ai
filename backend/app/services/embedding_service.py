"""Pretrained sentence embeddings with a database-backed cache.

The model is the published ONNX edition of all-MiniLM-L6-v2, run by ONNX Runtime. It gives the same vectors as the
PyTorch edition (they differ in the seventh decimal) without PyTorch's several hundred megabytes.
"""
from __future__ import annotations

import hashlib
import logging
import threading
from pathlib import Path

import httpx
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Embedding

logger = logging.getLogger("priorix.embeddings")
SOURCE = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
FILES = {  # name here: (path at the source, SHA-256)
    "model.onnx": ("onnx/model.onnx", "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452"),
    "tokenizer.json": ("tokenizer.json", "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
}
MAX_TOKENS, BATCH = 256, 32


def text_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def fetch_model(folder: Path) -> None:
    """Download the public model once (about 90 MB). Each file is checked before it is put in place."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, (path, expected) in FILES.items():
        target = folder / name
        if target.is_file():
            continue
        partial, digest = folder / f"{name}.part", hashlib.sha256()
        with httpx.stream("GET", f"{SOURCE}/{path}", follow_redirects=True, timeout=60) as response, partial.open("wb") as file:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                digest.update(chunk)
                file.write(chunk)
        if digest.hexdigest() != expected:
            partial.unlink()
            raise ValueError(f"{name} does not match its published checksum")
        partial.replace(target)


class EmbeddingService:
    def __init__(self, model_name: str, offline: bool = False, folder: Path | None = None):
        self.model_name = model_name
        self.offline = offline
        self.folder = folder
        self.error: str | None = None
        self._model = None
        self._tokenizer = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        """Load the local files, downloading them once if permitted."""
        try:
            import onnxruntime
            from tokenizers import Tokenizer

            onnxruntime.disable_telemetry_events()  # nothing about its use leaves this server
            if not self.offline:
                fetch_model(self.folder)
            self._tokenizer = Tokenizer.from_file(str(self.folder / "tokenizer.json"))
            self._tokenizer.enable_truncation(MAX_TOKENS)
            self._tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
            options = onnxruntime.SessionOptions()
            options.enable_cpu_mem_arena = False  # gives memory back after a large batch
            self._model = onnxruntime.InferenceSession(str(self.folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
        except Exception as exc:
            self.error = f"{exc.__class__.__name__}: embedding model could not be loaded"
            logger.warning(self.error)
        return self.available

    def encode(self, texts: list[str]) -> np.ndarray:
        """Mean of the token vectors, scaled to length 1."""
        if self._model is None:
            raise RuntimeError("Embedding model is not loaded")
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # similar lengths together: less padding
        result = np.empty((len(texts), 384), dtype=np.float32)
        with self._lock:
            for start in range(0, len(order), BATCH):
                part = order[start:start + BATCH]
                encoded = self._tokenizer.encode_batch([texts[i] for i in part])
                ids, mask = (np.array([getattr(e, name) for e in encoded], dtype=np.int64) for name in ("ids", "attention_mask"))
                tokens = self._model.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
                weights = mask[..., None].astype(np.float32)
                means = (tokens * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1e-9)
                result[part] = means / np.maximum(np.linalg.norm(means, axis=1, keepdims=True), 1e-12)
        return result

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
