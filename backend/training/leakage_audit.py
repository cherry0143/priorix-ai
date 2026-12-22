"""Data-leakage audit. Mandatory failures stop training."""
from __future__ import annotations

import argparse
import inspect

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from app.services.preprocessing import MODEL_INPUT_FEATURES, build_model_text
from training.common import FORBIDDEN_FEATURES, read_json, utc_iso, workspace, write_json
from training.dataset import ForbiddenFeatureError, feature_texts, load
from training.preprocess import NEAR_DUPLICATE_JACCARD, TEMPLATE_CONTAINMENT, similar_pairs
from training.split_dataset import SPLITS, ids_hash, load_split


class LeakageError(RuntimeError):
    pass


def _check(name: str, passed: bool, **details) -> dict:
    return {"check": name, "status": "PASS" if passed else "FAIL", "mandatory": True, **details}


def _unverifiable(name: str, reason: str) -> dict:
    return {"check": name, "status": "NOT_VERIFIABLE", "mandatory": False, "reason": reason}


def audit_data(features: pd.DataFrame, labels: pd.DataFrame, groups: pd.DataFrame, split: pd.Series) -> list[dict]:
    checks = [
        _check("feature_allowlist", tuple(inspect.signature(build_model_text).parameters) == MODEL_INPUT_FEATURES
               and set(features.columns) == {"record_id", *MODEL_INPUT_FEATURES},
               allowlist=list(MODEL_INPUT_FEATURES), stored_feature_columns=list(features.columns)),
    ]
    accepted = []
    probe = features[list(MODEL_INPUT_FEATURES)].head(1)
    for column in FORBIDDEN_FEATURES:
        try:
            feature_texts(probe.assign(**{column: "x"}))
            accepted.append(column)
        except ForbiddenFeatureError:
            pass
    checks.append(_check("forbidden_features_rejected", not accepted, tested=list(FORBIDDEN_FEATURES), accepted=accepted))
    checks.append(_check("labels_stored_separately", not set(labels.columns) & set(MODEL_INPUT_FEATURES),
                         label_columns=list(labels.columns)))

    frame = groups.assign(split=groups["record_id"].map(split)).reset_index(drop=True)
    checks.append(_check("every_record_in_exactly_one_split", bool(frame["split"].notna().all())
                         and not split.index.has_duplicates and set(split.index) == set(frame["record_id"]), records=len(frame)))
    for column, name in (("text_hash", "exact_text_overlap"), ("duplicate_cluster", "duplicate_cluster_overlap"),
                         ("template_group", "template_overlap"), ("group_id", "combined_group_overlap")):
        crossing = int((frame.groupby(column)["split"].nunique() > 1).sum())
        checks.append(_check(name, crossing == 0, crossing_groups=crossing, groups=int(frame[column].nunique())))

    # Independent of stored group columns: recompute text similarity and look across splits.
    ordered = features.set_index("record_id").loc[frame["record_id"]]
    texts = feature_texts(ordered.reset_index(drop=True))
    side = frame["split"].to_numpy()
    duplicated = pd.DataFrame({"text": texts, "split": side}).groupby("text")["split"].nunique()
    checks.append(_check("recomputed_model_text_overlap", not (duplicated > 1).any(), crossing=int((duplicated > 1).sum())))
    pairs = similar_pairs(texts)
    strong = pairs[(pairs["jaccard"] >= NEAR_DUPLICATE_JACCARD * 1.2) | (pairs["containment"] >= TEMPLATE_CONTAINMENT * 1.2)]
    crossing = int((side[strong["a"].to_numpy(int)] != side[strong["b"].to_numpy(int)]).sum())
    checks.append(_check("recomputed_near_duplicate_overlap", crossing == 0, crossing_pairs=crossing, related_pairs=len(strong)))
    return checks


def audit_model(name: str, pipeline, train_texts: list[str], held_out_texts: list[str]) -> list[dict]:
    """Prove the fitted vectorizer is exactly what training text alone produces."""
    fitted: TfidfVectorizer = pipeline.named_steps["tfidf"]
    reference = TfidfVectorizer(**fitted.get_params()).fit(train_texts)
    same = fitted.vocabulary_ == reference.vocabulary_ and np.allclose(fitted.idf_, reference.idf_)
    analyzer = fitted.build_analyzer()
    train_terms = {t for text in train_texts for t in analyzer(text)}
    held_only = {t for text in held_out_texts for t in analyzer(text)} - train_terms
    leaked = held_only & set(fitted.vocabulary_)
    return [
        _check(f"{name}_vocabulary_isolation", not leaked, held_out_only_terms=len(held_only), leaked_terms=len(leaked)),
        _check(f"{name}_idf_matches_training_only_fit", bool(same), vocabulary_size=len(fitted.vocabulary_)),
    ]


def audit_context() -> list[dict]:
    """Checks that need metadata the public dataset does not carry."""
    return [
        _unverifiable("conversation_overlap_public_dataset", "Dataset has no conversation or customer identifiers; "
                      "near-duplicate, template and paraphrase groups are the only available proxy."),
        _unverifiable("chronological_split_public_dataset", "Dataset has no timestamps."),
        _unverifiable("undetected_paraphrases", "Loose LLM paraphrases below the similarity thresholds cannot be "
                      "identified because the dataset does not publish generation lineage."),
    ]


def summarise(checks: list[dict], extra: dict) -> dict:
    failed = [c["check"] for c in checks if c["mandatory"] and c["status"] != "PASS"]
    return {
        "generated_at": utc_iso(),
        "audit_status": "FAIL" if failed else "PASS",
        "scope": "PASS means only that the listed checks passed. It is not proof that no leakage exists.",
        "failed_mandatory_checks": failed,
        "verified_checks": [c for c in checks if c["status"] != "NOT_VERIFIABLE"],
        "not_verifiable_checks": [c for c in checks if c["status"] == "NOT_VERIFIABLE"],
        **extra,
    }


def run(dataset: str = "real", with_models: bool = True, strict: bool = True) -> dict:
    paths = workspace(dataset)
    read = lambda name: pd.read_csv(paths["processed"] / name, dtype=str, keep_default_na=False)  # noqa: E731
    features, labels, groups = read("features.csv"), read("labels.csv"), read("groups.csv")
    split = load_split(paths["splits"])
    checks = audit_data(features, labels, groups, split)
    audited_models = []
    if with_models:
        import joblib

        data = load(dataset, *SPLITS)
        held_out = data["validation"].texts + data["test"].texts
        for name in ("classifier", "priority"):
            path = paths["artifacts"] / "models" / f"{name}.joblib"
            if path.exists():
                checks += audit_model(name, joblib.load(path), data["train"].texts, held_out)
                audited_models.append(name)
    checks += audit_context()
    preprocessing = read_json(paths["reports"] / "preprocessing_report.json")
    report = summarise(checks, {
        "dataset": dataset,
        "feature_allowlist": list(MODEL_INPUT_FEATURES),
        "models_audited": audited_models,
        "duplicate_counts": {k: preprocessing[k] for k in (
            "exact_duplicates_removed", "conflicting_label_records_quarantined", "near_duplicate_pairs",
            "template_pairs", "groups_with_multiple_records", "records_in_multi_record_groups")},
        "split_hashes": {n: {"count": int((split == n).sum()), "sha256": ids_hash(split.index[split == n])} for n in SPLITS},
        "temporal_checks": "Enforced at inference time and covered by tests/leakage/test_temporal.py; "
                           "the public dataset itself has no timestamps.",
    })
    write_json(paths["artifacts"] / "metrics" / "leakage_report.json", report)
    if strict and report["audit_status"] != "PASS":
        raise LeakageError(f"Mandatory leakage checks failed: {report['failed_mandatory_checks']}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    parser.add_argument("--data-only", action="store_true", help="Skip checks on trained models")
    args = parser.parse_args()
    report = run(args.dataset, with_models=not args.data_only, strict=False)
    for check in report["verified_checks"] + report["not_verifiable_checks"]:
        print(f"{check['status']:<15}{check['check']}")
    print(f"AUDIT STATUS: {report['audit_status']} (models audited: {report['models_audited'] or 'none'})")
    raise SystemExit(report["audit_status"] != "PASS")


if __name__ == "__main__":
    main()
