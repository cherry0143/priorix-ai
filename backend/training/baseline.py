"""Score the deterministic keyword baseline (Model A) on the validation split.

The test split is only scored by training/evaluate.py, together with the trained models.
"""
import argparse

from app.services import keyword_baseline
from training.dataset import load
from training.metrics import classification_summary


def predict(texts: list[str]) -> tuple[list[str], list[str]]:
    return [keyword_baseline.classify(t)[0] for t in texts], [keyword_baseline.priority(t)[0] for t in texts]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    data = load(parser.parse_args().dataset, "validation")["validation"]
    for target, predicted in zip(("queue", "priority"), predict(data.texts)):
        summary = classification_summary(data.labels[target], predicted, sorted(data.labels[target].unique()))
        print(target, {k: summary[k] for k in ("samples", "accuracy", "macro_f1", "weighted_f1")})
