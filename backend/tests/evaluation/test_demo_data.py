import csv
from collections import Counter
from pathlib import Path

from scripts.generate_demo_data import INPUT_COLUMNS, build, build_holdout
from training.metrics import classification_summary, urgency_metrics

ROOT = Path(__file__).resolve().parents[2]


def test_distribution_and_reproducibility():
    inputs, labels = build()
    assert (inputs, labels) == build()
    assert Counter(r["scenario"] for r in labels) == {"normal": 60, "conversation": 60, "fake_urgent": 30, "hidden_critical": 30, "deadline": 30,
                                                      "multi_intent": 30, "commitment": 20, "ambiguous": 20, "duplicate_or_resolved": 20}
    assert len({r["message_id"] for r in inputs}) == 300


def test_inputs_carry_no_labels_and_partitions_share_no_family():
    inputs, labels = build()
    assert list(inputs[0]) == INPUT_COLUMNS
    families = {p: {r["family"] for r in labels if r["partition"] == p} for p in ("dev", "former_holdout")}
    assert not families["dev"] & families["former_holdout"]
    text = " ".join(" ".join(r.values()) for r in inputs)
    assert "holdout" not in text and "expected_" not in text
    assert {r["label_status"] for r in labels} == {"provisional-auto-generated"}


def test_threads_are_chronological_and_addresses_fictional():
    inputs, labels = build()
    by_id = {r["message_id"]: r for r in inputs}
    for row in inputs:
        assert row["sender"].endswith("@example.com")
        if row["in_reply_to"]:
            assert by_id[row["in_reply_to"]]["received_at"] < row["received_at"]


def test_saved_files_match_the_generator():
    inputs, _ = build()
    with (ROOT / "data" / "demo" / "emails.csv").open(encoding="utf-8", newline="") as handle:
        assert list(csv.DictReader(handle)) == inputs


def test_metric_definitions():
    truth, predicted = ["a", "a", "b", "b"], ["a", "b", "b", "b"]
    summary = classification_summary(truth, predicted, ["a", "b", "unused"])
    assert summary["accuracy"] == 0.75 and summary["macro_recall"] == 0.75
    metrics = urgency_metrics(["CRITICAL", "CRITICAL", "LOW", "LOW"], ["CRITICAL", "LOW", "HIGH", "LOW"], "CRITICAL", {"LOW"}, {"HIGH", "CRITICAL"})
    assert metrics["critical_recall"]["value"] == 0.5 and metrics["missed_critical_count"] == 1 and metrics["false_urgency_rate"]["value"] == 0.5


def test_fresh_holdout_shares_nothing_with_the_development_set():
    (inputs, _), (fresh, labels) = build(), build_holdout()
    for column in ("message_id", "subject", "body"):
        assert not {r[column] for r in inputs} & {r[column] for r in fresh}
    assert {r["partition"] for r in labels} == {"holdout"} and list(fresh[0]) == INPUT_COLUMNS
