"""Prediction and feature attribution for TF-IDF + linear classifier pipelines."""
from __future__ import annotations

import re

import numpy as np

from app.core.model_registry import LoadedModel


def predict_many(model: LoadedModel, texts: list[str]) -> list[dict[str, float]]:
    probabilities = model.model.predict_proba(texts)
    return [{label: float(p) for label, p in zip(model.labels, row)} for row in probabilities]


def _original_phrase(term: str, original: str) -> str | None:
    match = re.search(r"\W+".join(re.escape(part) for part in term.split()), original, re.I)
    return re.sub(r"\s+", " ", match.group()) if match else None


def contributions(model: LoadedModel, model_text: str, original: str, label: str, top: int = 8) -> list[dict]:
    """Terms that raised `label` above the average class: tfidf * (coef - mean coef)."""
    positions, weights = model.model.features(model_text)
    if not len(positions):
        return []
    coefficients = model.model.coefficients
    values = weights * (coefficients[model.labels.index(label)] - coefficients.mean(axis=0))[positions]
    result = []
    for position in np.argsort(values)[::-1][:top]:
        if values[position] <= 0:
            break
        term = model.model.terms[positions[position]]
        result.append({
            "term": term,
            "contribution": round(float(values[position]), 4),
            "original_phrase": _original_phrase(term, original),
        })
    return result
