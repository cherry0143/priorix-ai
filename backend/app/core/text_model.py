"""Runs the trained text classifiers with NumPy alone.

Training uses scikit-learn; running a fitted TF-IDF + linear classifier needs only its numbers. This does the same
calculation (word 1-2 grams, sublinear TF, smooth IDF, L2 norm, temperature-scaled softmax) without that dependency,
and the file holds arrays only, so unlike a pickle it cannot run code when it is loaded.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

_WORD = re.compile(r"(?u)\b\w\w+\b")


@dataclass(frozen=True)
class TextModel:
    classes: list[str]
    terms: list[str]
    vocabulary: dict[str, int]
    idf: np.ndarray
    coefficients: np.ndarray  # one row per class
    intercepts: np.ndarray
    temperature: float

    @classmethod
    def from_pipeline(cls, pipeline) -> "TextModel":
        """From a fitted scikit-learn pipeline made by training/modeling.py."""
        tfidf, classifier = pipeline.named_steps["tfidf"], pipeline.named_steps["clf"]
        used = tfidf.get_params()
        expected = {"analyzer": "word", "binary": False, "lowercase": True, "ngram_range": (1, 2), "norm": "l2", "preprocessor": None, "smooth_idf": True, "stop_words": None,
                    "strip_accents": None, "sublinear_tf": True, "token_pattern": _WORD.pattern, "tokenizer": None, "use_idf": True}
        if changed := {k: used[k] for k, v in expected.items() if used[k] != v}:
            raise ValueError(f"TextModel does not support these TF-IDF settings: {changed}")
        linear, terms = classifier.estimator_, [str(t) for t in tfidf.get_feature_names_out()]
        rows, intercepts = linear.coef_, np.atleast_1d(linear.intercept_)
        if len(rows) == 1:  # two classes share one row
            rows, intercepts = np.vstack([-rows[0], rows[0]]), np.array([-intercepts[0], intercepts[0]])
        return cls([str(c) for c in classifier.classes_], terms, {t: i for i, t in enumerate(terms)}, tfidf.idf_, rows, intercepts, classifier.temperature_)

    def save(self, path: Path) -> None:
        text = lambda items: np.frombuffer("\n".join(items).encode(), dtype=np.uint8)  # noqa: E731
        np.savez_compressed(path, classes=text(self.classes), terms=text(self.terms), idf=self.idf, coefficients=self.coefficients, intercepts=self.intercepts,
                            temperature=np.array(self.temperature))

    @classmethod
    def load(cls, path: Path) -> "TextModel":
        with np.load(path, allow_pickle=False) as saved:
            text = lambda name: saved[name].tobytes().decode().split("\n")  # noqa: E731
            terms = text("terms")
            return cls(text("classes"), terms, {t: i for i, t in enumerate(terms)}, saved["idf"], saved["coefficients"], saved["intercepts"], float(saved["temperature"]))

    def features(self, text: str) -> tuple[np.ndarray, np.ndarray]:
        """Positions of the known terms, ascending, and their TF-IDF weights."""
        words = _WORD.findall(text.lower())
        counts = Counter(i for t in (*words, *(f"{a} {b}" for a, b in zip(words, words[1:]))) if (i := self.vocabulary.get(t)) is not None)
        positions = np.array(sorted(counts), dtype=np.int64)
        weights = np.array([1 + math.log(counts[i]) for i in positions.tolist()]) * self.idf[positions]
        length = math.sqrt(float(weights @ weights))
        return positions, weights / length if length else weights

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        result = np.empty((len(texts), len(self.classes)))
        for row, text in enumerate(texts):
            positions, weights = self.features(text)
            scores = (self.coefficients[:, positions] @ weights + self.intercepts) / self.temperature
            scores = np.exp(scores - scores.max())
            result[row] = scores / scores.sum()
        return result
