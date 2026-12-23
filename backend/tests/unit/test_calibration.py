import numpy as np
from sklearn.linear_model import LogisticRegression

from training.calibration import TemperatureScaledClassifier


def test_temperature_changes_confidence_but_never_the_predicted_class():
    rng = np.random.default_rng(0)
    X, y = rng.normal(size=(300, 40)), rng.choice(["a", "b", "c"], 300, p=[0.7, 0.2, 0.1])
    folds = [(np.flatnonzero(np.arange(300) % 5 != k), np.flatnonzero(np.arange(300) % 5 == k)) for k in range(5)]
    plain = LogisticRegression(C=100, class_weight="balanced", max_iter=1000).fit(X, y)
    scaled = TemperatureScaledClassifier(LogisticRegression(C=100, class_weight="balanced", max_iter=1000), folds).fit(X, y)
    assert (plain.predict(X) == scaled.predict(X)).all()
    probabilities = scaled.predict_proba(X)
    assert (scaled.classes_[probabilities.argmax(axis=1)] == scaled.predict(X)).all() and np.allclose(probabilities.sum(axis=1), 1)
    assert scaled.temperature_ > 1 and probabilities.max(axis=1).mean() < plain.predict_proba(X).max(axis=1).mean()  # labels are noise
