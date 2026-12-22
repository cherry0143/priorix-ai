"""Metric definitions shared by every report. Denominators are stated next to each value."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support


def classification_summary(truth, predicted, labels: list[str]) -> dict:
    truth, predicted = list(truth), list(predicted)
    p, r, f, support = precision_recall_fscore_support(truth, predicted, labels=labels, zero_division=0)
    present = support > 0
    return {
        "samples": len(truth),
        "accuracy": round(float(accuracy_score(truth, predicted)), 4),
        "macro_precision": round(float(p[present].mean()), 4),
        "macro_recall": round(float(r[present].mean()), 4),
        "macro_f1": round(float(f[present].mean()), 4),
        "weighted_f1": round(float(np.average(f, weights=support)), 4),
        "per_class": {label: {"precision": round(float(p[i]), 4), "recall": round(float(r[i]), 4), "f1": round(float(f[i]), 4), "support": int(support[i])}
                      for i, label in enumerate(labels)},
        "definitions": "accuracy = correct / samples; macro averages cover classes with support > 0",
    }


def matrix(truth, predicted, labels: list[str]) -> dict:
    return {"labels": labels, "orientation": "rows = true label, columns = predicted label",
            "matrix": confusion_matrix(list(truth), list(predicted), labels=labels).tolist()}


def frequent_errors(truth, predicted) -> list[dict]:
    frame = pd.DataFrame({"true": list(truth), "predicted": list(predicted)})
    support = frame["true"].value_counts()
    wrong = frame[frame["true"] != frame["predicted"]].value_counts().reset_index(name="count")
    return [{"true": t, "predicted": p, "count": int(c), "share_of_true_class": round(c / support[t], 4)}
            for t, p, c in wrong.itertuples(index=False)]


def urgency_metrics(truth, predicted, critical: str, not_urgent: set[str], urgent: set[str]) -> dict:
    truth, predicted = np.array(list(truth)), np.array(list(predicted))
    is_critical = truth == critical
    calm = np.isin(truth, list(not_urgent))
    called_urgent = np.isin(predicted, list(urgent))
    return {
        "critical_recall": {"value": round(float((predicted[is_critical] == critical).mean()), 4) if is_critical.any() else None,
                            "definition": f"emails labelled {critical} and predicted {critical} / emails labelled {critical}",
                            "denominator": int(is_critical.sum())},
        "missed_critical_count": int((is_critical & (predicted != critical)).sum()),
        "critical_predicted_as_not_urgent": int((is_critical & ~called_urgent).sum()),
        "false_urgency_rate": {"value": round(float(called_urgent[calm].mean()), 4) if calm.any() else None,
                               "definition": f"emails labelled {sorted(not_urgent)} but predicted {sorted(urgent)} / emails labelled {sorted(not_urgent)}",
                               "denominator": int(calm.sum())},
    }


def bootstrap_interval(truth, predicted, seed: int = 42, rounds: int = 1000) -> list[float]:
    """95% bootstrap interval for accuracy."""
    correct = np.array(list(truth)) == np.array(list(predicted))
    means = np.random.default_rng(seed).choice(correct, (rounds, len(correct))).mean(axis=1)
    return [round(float(v), 4) for v in np.percentile(means, [2.5, 97.5])]
