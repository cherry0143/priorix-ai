"""Category prediction: trained classifier, semantic matching for custom categories, declared fallback."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.model_registry import ModelRegistry
from app.models import Category
from app.services import keyword_baseline
from app.services.embedding_service import EmbeddingService
from app.services.linear_explain import predict_many


@dataclass
class CategoryPrediction:
    category: Category | None
    engine: str  # trained_classifier | semantic_category | keyword_baseline | none
    model_version: str | None
    probability: float | None = None
    margin: float | None = None
    similarity: float | None = None
    alternatives: list[dict] = field(default_factory=list)
    policy: str = ""
    review_reasons: list[str] = field(default_factory=list)

    def details(self) -> dict:
        return {"probability": self.probability, "margin": self.margin, "semantic_similarity": self.similarity,
                "alternatives": self.alternatives, "policy": self.policy}


class CategoryClassifier:
    def __init__(self, settings: Settings, registry: ModelRegistry, embeddings: EmbeddingService):
        self.settings, self.registry, self.embeddings = settings, registry, embeddings

    def predict_probabilities(self, model_texts: list[str]) -> list[dict[str, float]] | None:
        model = self.registry.get("classifier")
        return predict_many(model, model_texts) if model else None

    def _thresholds(self) -> tuple[float, float]:
        chosen = self.registry.get("classifier").metadata["review_thresholds"]
        probability, margin = self.settings.classifier_min_probability, self.settings.classifier_min_margin
        return (chosen["min_probability"] if probability is None else probability,
                chosen["min_margin"] if margin is None else margin)

    def _semantic_scores(self, session: Session, vector: np.ndarray, categories: list[Category]) -> dict[str, float]:
        """Best cosine between the email and each category's own description or examples."""
        prototypes = [(c.name, t) for c in categories for t in [f"{c.name}. {c.description}", *c.example_phrases] if t.strip()]
        vectors = self.embeddings.encode_cached(session, [t for _, t in prototypes])
        scores: dict[str, float] = {}
        for (name, _), prototype in zip(prototypes, vectors or []):
            scores[name] = max(scores.get(name, -1.0), float(prototype @ vector))
        return scores

    def decide(self, session: Session, model_text: str, probabilities: dict[str, float] | None, vector: np.ndarray | None) -> CategoryPrediction:
        categories = {c.name: c for c in session.scalars(select(Category).where(Category.is_active))}
        if not categories:
            return CategoryPrediction(None, "none", None, policy="No active category is configured", review_reasons=["No active category"])
        if not model_text:
            return CategoryPrediction(None, "none", None, policy="The email has no text to classify", review_reasons=["Email has no text"])

        known = self._known(model_text, probabilities, categories)
        trained = set(self.registry.get("classifier").labels) if self.registry.get("classifier") else set(keyword_baseline.CATEGORY_KEYWORDS)
        custom = [c for n, c in categories.items() if n not in trained]
        if vector is None:
            if custom:
                known.review_reasons.append("Embedding model unavailable: custom categories were not considered")
            return known

        # Cosine is only ever compared with cosine, never with a classifier probability.
        ranked = sorted(self._semantic_scores(session, vector, list(categories.values())).items(), key=lambda item: -item[1])
        name, best = ranked[0]
        runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
        known.similarity = round(best, 4)
        config = self.settings
        uncertain = bool(known.review_reasons)

        # 1. A category the classifier was never trained on can only be found by meaning.
        best_known = max((score for n, score in ranked if n in trained), default=-1.0)
        if name not in trained and best >= config.semantic_category_min_cosine and best - best_known >= config.semantic_category_margin:
            return self._semantic(categories[name], known, best,
                                  f"Custom category similarity {best:.2f} beats the closest built-in category ({best_known:.2f})",
                                  [] if uncertain else ["Trained classifier and custom category disagree"])
        # 2. An unsure classifier yields to a clear match with a category's description or examples.
        if uncertain and name != (known.category.name if known.category else None) and (
                best >= config.semantic_fallback_min_cosine and best - runner_up >= config.semantic_fallback_margin):
            return self._semantic(categories[name], known, best,
                                  f"Classifier was unsure or unavailable; similarity {best:.2f} to this category leads the next one ({runner_up:.2f})",
                                  [] if best >= config.semantic_category_min_cosine and known.engine == "trained_classifier" else known.review_reasons)
        # 3. Both methods independently name the same category.
        if uncertain and known.category and name == known.category.name and known.engine == "trained_classifier" and (
                best >= config.semantic_category_min_cosine and best - runner_up >= config.semantic_fallback_margin):
            known.review_reasons = []
            known.policy += "; accepted because the category description matches independently"
        return known

    def _semantic(self, category: Category, known: CategoryPrediction, similarity: float, policy: str, reasons: list[str]) -> CategoryPrediction:
        return CategoryPrediction(
            category, "semantic_category", self.embeddings.model_name, similarity=round(similarity, 4),
            alternatives=[{"category": known.category.name, "probability": known.probability}] if known.category else [],
            policy=policy, review_reasons=list(reasons))

    def _known(self, model_text: str, probabilities: dict[str, float] | None, categories: dict[str, Category]) -> CategoryPrediction:
        if probabilities is None:
            name, hits = keyword_baseline.classify(model_text, set(categories))
            return CategoryPrediction(
                categories.get(name), "keyword_baseline", keyword_baseline.VERSION,
                policy=f"Trained classifier unavailable; keyword fallback matched: {', '.join(hits) or 'nothing'}",
                review_reasons=["Trained classifier unavailable: keyword fallback used"])
        model = self.registry.get("classifier")
        ranked = sorted(((p, n) for n, p in probabilities.items() if n in categories), reverse=True)
        if not ranked:
            return CategoryPrediction(None, "none", model.version, policy="Every trained category is disabled",
                                      review_reasons=["No active trained category"])
        probability, name = ranked[0]
        margin = probability - (ranked[1][0] if len(ranked) > 1 else 0.0)
        min_probability, min_margin = self._thresholds()
        reasons = []
        if probability < min_probability or margin < min_margin:
            reasons.append(f"Category is uncertain (probability {probability:.2f}, margin {margin:.2f})")
        if max(probabilities, key=probabilities.get) != name:
            reasons.append("The most likely category is disabled")
        return CategoryPrediction(
            categories[name], "trained_classifier", model.version, round(probability, 4), round(margin, 4),
            alternatives=[{"category": n, "probability": round(p, 4)} for p, n in ranked[1:4]],
            policy=f"Highest calibrated probability; review below {min_probability} or margin below {min_margin}", review_reasons=reasons)
