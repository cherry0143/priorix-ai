"""Loads the trained text models and reports readiness."""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.core.exceptions import ArtifactError
from app.core.text_model import TextModel

logger = logging.getLogger("priorix.models")
MODEL_NAMES = ("classifier", "priority")


@dataclass(frozen=True)
class LoadedModel:
    name: str
    version: str
    model: TextModel
    metadata: dict

    @property
    def labels(self) -> list[str]:
        return self.model.classes


@dataclass
class ModelRegistry:
    artifacts_dir: Path
    models: dict[str, LoadedModel] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    def load_all(self) -> None:
        for name in MODEL_NAMES:
            try:
                self.models[name] = self._load(name)
                logger.info("Loaded model %s", self.models[name].version)
            except ArtifactError as exc:
                self.models.pop(name, None)
                self.errors[name] = exc.message
                logger.warning("Model %s unavailable: %s", name, exc.message)

    def _load(self, name: str) -> LoadedModel:
        model_path = self.artifacts_dir / "models" / f"{name}.npz"
        metadata_path = self.artifacts_dir / "metadata" / f"{name}.json"
        if not model_path.is_file() or not metadata_path.is_file():
            raise ArtifactError(f"Artifact for '{name}' is missing; run the training commands")
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            expected = metadata["runtime_sha256"]
        except (ValueError, KeyError) as exc:
            raise ArtifactError(f"Metadata for '{name}' is unreadable") from exc
        if hashlib.sha256(model_path.read_bytes()).hexdigest() != expected:
            raise ArtifactError(f"Artifact for '{name}' does not match its recorded checksum; not loaded")
        try:
            model = TextModel.load(model_path)
        except Exception as exc:
            raise ArtifactError(f"Artifact for '{name}' could not be loaded") from exc
        return LoadedModel(name, metadata["version"], model, metadata)

    def get(self, name: str) -> LoadedModel | None:
        return self.models.get(name)

    def status(self) -> dict[str, dict]:
        return {
            name: {"ready": True, "version": self.models[name].version,
                   "trained_on_real_dataset": self.models[name].metadata["trained_on_real_dataset"]}
            if name in self.models else {"ready": False, "error": self.errors.get(name, "not loaded")}
            for name in MODEL_NAMES
        }
