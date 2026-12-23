"""Shared fitting, validation selection and persistence for both classifiers."""
from __future__ import annotations

import platform
from datetime import datetime, timezone
from importlib.metadata import version

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from training.calibration import TemperatureScaledClassifier
from training.export_runtime import export
from app.services.preprocessing import MODEL_INPUT_FEATURES
from training.common import DATASET_INFO, SEED, read_json, sha256_file, workspace, write_json
from training.dataset import SplitData, load
from training.leakage_audit import run as run_audit

TFIDF = {"ngram_range": (1, 2), "max_features": 30000, "sublinear_tf": True}


def build_pipeline(config: dict) -> Pipeline:
    if config["algorithm"] == "logistic_regression":
        classifier = LogisticRegression(C=config["C"], class_weight="balanced", max_iter=2000, random_state=SEED)
    else:
        classifier = LinearSVC(C=config["C"], class_weight="balanced", random_state=SEED)
    return Pipeline([("tfidf", TfidfVectorizer(**TFIDF)), ("clf", classifier)])


def fit(config: dict, train: SplitData, target: str) -> Pipeline:
    """Fit on training data only. The temperature comes from group-safe training folds.

    Per-class sigmoid calibration was rejected on validation data: with raw class frequencies
    it never predicted the small classes, and with balanced weights it lowered macro F1.
    """
    y = train.labels[target]
    pipeline = build_pipeline(config)
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(train.texts, y, train.groups["group_id"]))
    pipeline.steps[-1] = ("clf", TemperatureScaledClassifier(pipeline.named_steps["clf"], folds))
    return pipeline.fit(train.texts, y)


def _score(config: dict, train: SplitData, validation: SplitData, target: str) -> dict:
    """Score exactly the kind of model that will be shipped, calibration included."""
    predicted = fit(config, train, target).predict(validation.texts)
    truth = validation.labels[target]
    return {**config, "validation_macro_f1": round(float(f1_score(truth, predicted, average="macro")), 4),
            "validation_accuracy": round(float(accuracy_score(truth, predicted)), 4)}


def select(configs: list[dict], train: SplitData, validation: SplitData, target: str) -> tuple[dict, list[dict]]:
    results = joblib.Parallel(n_jobs=4)(joblib.delayed(_score)(c, train, validation, target) for c in configs)
    for r in results:
        print("  ", r)
    best = max(results, key=lambda r: r["validation_macro_f1"])
    return {k: best[k] for k in ("algorithm", "C")}, results


def expected_calibration_error(probabilities: np.ndarray, correct: np.ndarray, bins: int = 10) -> float:
    confidence = probabilities.max(axis=1)
    index = np.minimum((confidence * bins).astype(int), bins - 1)
    return float(sum(abs(correct[index == b].mean() - confidence[index == b].mean()) * (index == b).mean()
                     for b in range(bins) if (index == b).any()))


def review_thresholds(pipeline: Pipeline, validation: SplitData, target: str) -> dict:
    """Validation-only choice of the (probability, margin) pair used to request human review.

    Maximises Youden's J: correct predictions accepted minus wrong predictions accepted.
    """
    probabilities = pipeline.predict_proba(validation.texts)
    correct = pipeline.classes_[probabilities.argmax(axis=1)] == validation.labels[target].to_numpy()
    ordered = np.sort(probabilities, axis=1)
    confidence, margin = ordered[:, -1], ordered[:, -1] - ordered[:, -2]
    share = lambda mask: float(mask.mean()) if len(mask) else 0.0  # noqa: E731
    rate = lambda mask: round(float(mask.mean()), 4) if len(mask) else None  # noqa: E731

    def youden(pair: tuple[float, float]) -> float:
        accepted = (confidence >= pair[0]) & (margin >= pair[1])
        return share(accepted[correct]) - share(accepted[~correct])

    best = max(((p, m) for p in np.arange(0.2, 0.71, 0.05) for m in np.arange(0.0, 0.31, 0.05)), key=youden)
    accepted = (confidence >= best[0]) & (margin >= best[1])
    return {
        "min_probability": round(float(best[0]), 2), "min_margin": round(float(best[1]), 2),
        "validation_coverage": round(float(accepted.mean()), 4),
        "validation_accuracy_when_accepted": rate(correct[accepted]),
        "validation_accuracy_when_sent_to_review": rate(correct[~accepted]),
        "validation_expected_calibration_error": round(expected_calibration_error(probabilities, correct), 4),
    }


def train_model(name: str, target: str, configs: list[dict], dataset: str) -> dict:
    print(f"Pre-training leakage audit ({dataset}) ...")
    audit = run_audit(dataset, with_models=False, strict=True)
    print("  status:", audit["audit_status"])
    data = load(dataset, "train", "validation")  # the test split is never loaded here
    train, validation = data["train"], data["validation"]
    print(f"Training '{name}' on {len(train.texts)} records, selecting on {len(validation.texts)}")
    config, candidates = select(configs, train, validation, target)
    pipeline = fit(config, train, target)
    thresholds = review_thresholds(pipeline, validation, target)

    paths = workspace(dataset)
    model_path = paths["artifacts"] / "models" / f"{name}.joblib"
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, model_path, compress=3)
    digest = sha256_file(model_path)
    runtime_digest = export(pipeline, model_path.parent, name)
    trained_at = datetime.now(timezone.utc)
    metadata = {
        "name": name,
        "version": f"{name}-{trained_at:%Y%m%dT%H%M%S}-{digest[:8]}",
        "trained_at": trained_at.isoformat(timespec="seconds"),
        "trained_on_real_dataset": dataset == "real",
        "artifact_sha256": digest,
        "runtime_sha256": runtime_digest,
        "target_column": target,
        "labels": [str(c) for c in pipeline.classes_],
        "feature_schema": {"inputs": list(MODEL_INPUT_FEATURES), "builder": "app.services.preprocessing.build_model_text"},
        "configuration": {**config, "tfidf": {**TFIDF, "ngram_range": list(TFIDF["ngram_range"])},
                          "class_weight": "balanced", "seed": SEED,
                          "probabilities": "temperature scaling on 5 group-safe training folds"},
        "candidates": candidates,
        "review_thresholds": thresholds,
        "dataset": DATASET_INFO if dataset == "real" else {"note": "SYNTHETIC FIXTURE - not a real training run"},
        "split_hashes": {n: read_json(paths["splits"] / f"{n}.json")["sha256"] for n in ("train", "validation", "test")},
        "training_records": len(train.texts),
        "versions": {"python": platform.python_version(),
                     **{p: version(p) for p in ("scikit-learn", "numpy", "pandas", "joblib", "scipy")}},
    }
    write_json(paths["artifacts"] / "metadata" / f"{name}.json", metadata)
    print("Selected:", config, "\nThresholds:", thresholds, "\nSaved:", metadata["version"])
    audit = run_audit(dataset, with_models=True, strict=True)
    print("Post-training leakage audit:", audit["audit_status"])
    return metadata
