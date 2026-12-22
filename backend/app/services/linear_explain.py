"""Prediction and feature attribution for TF-IDF + linear classifier pipelines."""
from __future__ import annotations

import re

import numpy as np

from app.core.calibration import TemperatureScaledClassifier
from app.core.model_registry import LoadedModel


def linear_estimator(classifier):
    """The fitted linear model behind the pipeline's final step."""
    return classifier.estimator_ if isinstance(classifier, TemperatureScaledClassifier) else classifier


def predict_many(model: LoadedModel, texts: list[str]) -> list[dict[str, float]]:
    probabilities = model.pipeline.predict_proba(texts)
    return [{label: float(p) for label, p in zip(model.labels, row)} for row in probabilities]


_feature_names: dict[str, np.ndarray] = {}


def _names(model: LoadedModel) -> np.ndarray:
    if model.version not in _feature_names:
        _feature_names[model.version] = model.pipeline.named_steps["tfidf"].get_feature_names_out()
    return _feature_names[model.version]


def _original_phrase(term: str, original: str) -> str | None:
    match = re.search(r"\W+".join(re.escape(part) for part in term.split()), original, re.I)
    return re.sub(r"\s+", " ", match.group()) if match else None


def contributions(model: LoadedModel, model_text: str, original: str, label: str, top: int = 8) -> list[dict]:
    """Terms that raised `label` above the average class: tfidf * (coef - mean coef)."""
    tfidf = model.pipeline.named_steps["tfidf"]
    estimator = linear_estimator(model.pipeline.named_steps["clf"])
    row = tfidf.transform([model_text])
    if row.nnz == 0:
        return []
    coefficients = estimator.coef_
    if coefficients.shape[0] == 1:
        coefficients = np.vstack([-coefficients[0], coefficients[0]])
    index = model.labels.index(label)
    relative = coefficients[index] - coefficients.mean(axis=0)
    values = row.data * relative[row.indices]
    names = _names(model)
    result = []
    for position in np.argsort(values)[::-1][:top]:
        if values[position] <= 0:
            break
        term = str(names[row.indices[position]])
        result.append({
            "term": term,
            "contribution": round(float(values[position]), 4),
            "original_phrase": _original_phrase(term, original),
        })
    return result
