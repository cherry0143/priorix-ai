"""Source-priority (low/medium/high) model. Independent of the category model."""
from __future__ import annotations

from app.core.model_registry import ModelRegistry
from app.services.linear_explain import predict_many

MIN_KNOWN_TERMS = 4


class PriorityClassifier:
    def __init__(self, registry: ModelRegistry):
        self.registry = registry

    def predict(self, model_texts: list[str]) -> list[dict[str, float] | None]:
        """Probabilities per text, or None when the model is absent or knows too few of its words."""
        model = self.registry.get("priority")
        if model is None or not model_texts:
            return [None] * len(model_texts)
        known_terms = [len(model.model.features(text)[0]) for text in model_texts]
        return [p if n >= MIN_KNOWN_TERMS else None for p, n in zip(predict_many(model, model_texts), known_terms)]
