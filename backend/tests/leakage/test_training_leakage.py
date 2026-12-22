import json
import shutil

import joblib
import numpy as np
import pandas as pd
import pytest

from training import leakage_audit
from training.common import FORBIDDEN_FEATURES
from training.dataset import ForbiddenFeatureError, feature_texts, load
from training.leakage_audit import LeakageError, audit_data, audit_model
from training.modeling import build_pipeline
from training.preprocess import FIXTURE_FILE, prepare
from training.split_dataset import assert_isolated, load_split, make_split

CONFIG = {"algorithm": "logistic_regression", "C": 4.0}


@pytest.fixture
def tables(fixture_run):
    read = lambda name: pd.read_csv(fixture_run / "processed" / name, dtype=str, keep_default_na=False)  # noqa: E731
    return read("features.csv"), read("labels.csv"), read("groups.csv"), load_split(fixture_run / "splits")


def failed(checks):
    return {c["check"] for c in checks if c["status"] == "FAIL"}


@pytest.mark.parametrize("column", FORBIDDEN_FEATURES)
def test_forbidden_columns_cannot_reach_the_model(column):
    with pytest.raises(ForbiddenFeatureError, match=column):
        feature_texts(pd.DataFrame({"subject": ["a"], "body": ["b"], column: ["secret"]}))


def test_answers_and_labels_are_not_in_any_model_text(fixture_run):
    texts = [t for s in load("fixture", "train", "validation", "test").values() for t in s.texts]
    assert texts and not [t for t in texts if "leaked answer" in t]


def test_clean_fixture_passes(tables):
    assert failed(audit_data(*tables)) == set()


def test_preprocessing_removes_duplicates_conflicts_and_other_languages():
    raw = pd.read_csv(FIXTURE_FILE, dtype=str, keep_default_na=False)
    features, labels, groups, report = prepare(raw, False, None)
    assert report["exact_duplicates_removed"] == 5  # exactly the copies planted by scripts/generate_fixture.py
    assert report["conflicting_label_records_quarantined"] >= 2
    assert report["groups_with_multiple_records"] >= 8
    assert features["record_id"].is_unique and list(features.columns) == ["record_id", "subject", "body"]


@pytest.mark.parametrize("column,check", [("duplicate_cluster", "duplicate_cluster_overlap"), ("template_group", "template_overlap"),
                                          ("text_hash", "exact_text_overlap"), ("group_id", "combined_group_overlap")])
def test_groups_crossing_splits_are_detected(tables, column, check):
    features, labels, groups, split = tables
    train, test = split.index[split == "train"][0], split.index[split == "test"][0]
    groups = groups.copy()
    groups.loc[groups["record_id"].isin([train, test]), column] = "planted"
    assert check in failed(audit_data(features, labels, groups, split))
    with pytest.raises(AssertionError):
        assert_isolated(split, groups)


def test_near_duplicate_hidden_from_the_group_columns_is_still_found(tables):
    """The audit recomputes similarity instead of trusting stored groups."""
    features, labels, groups, split = tables
    train, test = split.index[split == "train"][0], split.index[split == "test"][0]
    features = features.set_index("record_id")
    features.loc[test, "subject"] = features.loc[train, "subject"]
    features.loc[test, "body"] = features.loc[train, "body"] + " kind regards from everyone"
    assert "recomputed_near_duplicate_overlap" in failed(audit_data(features.reset_index(), labels, groups, split))


def test_vectorizer_fitted_on_all_data_is_detected(fixture_run):
    data = load("fixture", "train", "validation", "test")
    held_out = data["validation"].texts + data["test"].texts
    y = data["train"].labels["queue"]
    honest = build_pipeline(CONFIG).fit(data["train"].texts, y)
    assert failed(audit_model("m", honest, data["train"].texts, held_out)) == set()
    leaky = build_pipeline(CONFIG)
    leaky.named_steps["tfidf"].fit(data["train"].texts + held_out)
    assert "m_idf_matches_training_only_fit" in failed(audit_model("m", leaky, data["train"].texts, held_out))


def test_validation_text_cannot_change_the_vocabulary(fixture_run):
    data = load("fixture", "train", "validation")
    model = joblib.load(fixture_run / "artifacts" / "models" / "classifier.joblib")
    assert "zzunseenword" not in model.named_steps["tfidf"].vocabulary_
    before = dict(model.named_steps["tfidf"].vocabulary_)
    model.predict([data["validation"].texts[0] + " zzunseenword"])
    assert model.named_steps["tfidf"].vocabulary_ == before


def test_changing_test_labels_does_not_change_predictions(fixture_run, tmp_path, monkeypatch):
    model = joblib.load(fixture_run / "artifacts" / "models" / "classifier.joblib")
    before = model.predict_proba(load("fixture", "test")["test"].texts)
    copy = tmp_path / "run"
    shutil.copytree(fixture_run, copy)
    labels = pd.read_csv(copy / "processed" / "labels.csv", dtype=str)
    labels["queue"] = labels["queue"].sample(frac=1, random_state=1).to_numpy()
    labels.to_csv(copy / "processed" / "labels.csv", index=False)
    monkeypatch.setenv("PRIORIX_FIXTURE_DIR", str(copy))
    changed = load("fixture", "test")["test"]
    assert np.array_equal(before, model.predict_proba(changed.texts))


def test_training_stops_when_the_audit_fails(fixture_run, tmp_path, monkeypatch):
    copy = tmp_path / "run"
    shutil.copytree(fixture_run, copy)
    groups = pd.read_csv(copy / "processed" / "groups.csv", dtype=str)
    groups["group_id"] = "same"
    groups.to_csv(copy / "processed" / "groups.csv", index=False)
    monkeypatch.setenv("PRIORIX_FIXTURE_DIR", str(copy))
    from training.modeling import train_model

    with pytest.raises(LeakageError):
        train_model("classifier", "queue", [CONFIG], "fixture")


def test_split_is_reproducible_and_manifests_are_tamper_evident(tables, fixture_run, tmp_path):
    _, labels, groups, split = tables
    again = make_split(labels, groups.astype({"group_id": int}))
    assert again.sort_index().equals(split.sort_index().rename("split"))
    shutil.copytree(fixture_run / "splits", tmp_path / "s")
    path = tmp_path / "s" / "test.json"
    manifest = json.loads(path.read_text())
    manifest["record_ids"].pop()
    path.chmod(0o644)
    path.write_text(json.dumps(manifest))
    with pytest.raises(SystemExit):
        load_split(tmp_path / "s")


def test_a_new_round_uses_a_test_split_never_scored_before(tables):
    _, labels, groups, first = tables
    groups = groups.astype({"group_id": int})
    second = make_split(labels, groups, evaluation_round=2)
    ids = lambda split, name: set(split.index[split == name])  # noqa: E731
    assert ids(second, "test") and not ids(second, "test") & (ids(first, "test") | ids(first, "validation"))
    assert ids(second, "validation") == ids(first, "validation") and ids(first, "test") <= ids(second, "train")
    assert_isolated(second, groups)


def test_report_separates_verified_and_unverifiable_checks(fixture_run):
    report = leakage_audit.run("fixture")
    assert report["audit_status"] == "PASS"
    assert set(report["models_audited"]) == {"classifier", "priority"}
    assert {c["check"] for c in report["not_verifiable_checks"]} >= {"conversation_overlap_public_dataset"}
    assert "not proof" in report["scope"]
