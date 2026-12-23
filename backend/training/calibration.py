"""Temperature scaling: honest confidence without changing which class is predicted."""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import log_softmax, softmax
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.model_selection import cross_val_predict


class TemperatureScaledClassifier(ClassifierMixin, BaseEstimator):
    """Fits a linear classifier, then one temperature on out-of-fold decision scores.

    `cv` is a list of (train, test) index pairs so that callers can supply group-safe folds.
    """

    def __init__(self, estimator, cv):
        self.estimator = estimator
        self.cv = cv

    def fit(self, X, y):
        self.classes_, codes = np.unique(y, return_inverse=True)
        scores = self._two_dimensional(cross_val_predict(self.estimator, X, y, cv=self.cv, method="decision_function"))
        rows = np.arange(len(codes))
        loss = lambda log_t: -log_softmax(scores / np.exp(log_t), axis=1)[rows, codes].mean()  # noqa: E731
        self.temperature_ = float(np.exp(minimize_scalar(loss, bounds=(-4, 4), method="bounded").x))
        self.estimator_ = clone(self.estimator).fit(X, y)
        self.cv = None  # fold indices are large and not needed after fitting
        return self

    @staticmethod
    def _two_dimensional(scores: np.ndarray) -> np.ndarray:
        return np.column_stack([-scores, scores]) if scores.ndim == 1 else scores

    def decision_function(self, X):
        return self.estimator_.decision_function(X)

    def predict_proba(self, X):
        return softmax(self._two_dimensional(self.decision_function(X)) / self.temperature_, axis=1)

    def predict(self, X):
        return self.estimator_.predict(X)
