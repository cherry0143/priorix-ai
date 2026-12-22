"""Final evaluation: held-out public test split, then the synthetic scenario set.

Every run is appended to artifacts/metrics/test_set_usage.json, so repeated use of the test
split stays visible. Models are read as trained; nothing is tuned here.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from app.config import Settings
from app.core.model_registry import ModelRegistry
from app.services import keyword_baseline
from app.services.linear_explain import predict_many
from app.services.workflow_engine import DEFAULT_CATEGORIES
from training.baseline import predict as baseline_predict
from training.common import DATA, read_json, utc_iso, workspace, write_json
from training.dataset import SplitData, load
from training.leakage_audit import run as run_audit
from training.metrics import bootstrap_interval, classification_summary, frequent_errors, matrix, urgency_metrics

DEPARTMENT = {name: department for name, _, department, *_ in DEFAULT_CATEGORIES}
LEVELS = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
SHORT = ("samples", "accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")


def latency(predict, texts: list[str], runs: int = 200) -> dict:
    samples = []
    for text in texts[:runs]:
        started = time.perf_counter()
        predict([text])
        samples.append((time.perf_counter() - started) * 1000)
    return {"single_email_ms_median": round(float(np.median(samples)), 3), "single_email_ms_p95": round(float(np.percentile(samples, 95)), 3), "runs": len(samples)}


def evaluate_public(dataset: str, registry: ModelRegistry) -> tuple[dict, dict, dict, dict, dict]:
    test: SplitData = load(dataset, "test")["test"]
    baseline_category, baseline_priority = baseline_predict(test.texts)
    reports, matrices, errors, comparison = {}, {}, {}, {}
    for task, name, target, baseline in (("category", "classifier", "queue", baseline_category), ("priority", "priority", "priority", baseline_priority)):
        model = registry.get(name)
        probabilities = predict_many(model, test.texts)
        predicted = [max(p, key=p.get) for p in probabilities]
        truth = test.labels[target].tolist()
        labels = model.labels if task == "category" else ["low", "medium", "high"]
        summary = classification_summary(truth, predicted, labels)
        thresholds = model.metadata["review_thresholds"]
        ordered = np.sort([[p[l] for l in model.labels] for p in probabilities], axis=1)
        accepted = (ordered[:, -1] >= thresholds["min_probability"]) & (ordered[:, -1] - ordered[:, -2] >= thresholds["min_margin"])
        correct = np.array(truth) == np.array(predicted)
        reports[task] = {
            "generated_at": utc_iso(), "trained_on_real_dataset": model.metadata["trained_on_real_dataset"], "model_version": model.version,
            "split": "test (group-isolated, never used for fitting or selection)", **summary,
            "accuracy_95pct_interval": bootstrap_interval(truth, predicted),
            "majority_class_accuracy": round(max(np.unique(truth, return_counts=True)[1]) / len(truth), 4),
            "review_policy": {**{k: thresholds[k] for k in ("min_probability", "min_margin")}, "share_accepted": round(float(accepted.mean()), 4),
                              "accuracy_when_accepted": round(float(correct[accepted].mean()), 4) if accepted.any() else None,
                              "accuracy_when_sent_to_review": round(float(correct[~accepted].mean()), 4) if (~accepted).any() else None},
            "latency": latency(model.pipeline.predict_proba, test.texts),
        }
        base = classification_summary(truth, baseline, labels)
        comparison[task] = {"records": "identical test records for both models", "model_a_keyword_baseline": {k: base[k] for k in SHORT},
                            "model_b_trained": {k: summary[k] for k in SHORT}}
        matrices[task] = {**matrix(truth, predicted, labels), "samples": len(truth), "model_version": model.version}
        examples = [{"record_id": i, "true": t, "predicted": p, "probability": round(q[p], 4)}
                    for i, t, p, q in zip(test.record_ids, truth, predicted, probabilities) if t != p]
        errors[task] = {"samples": len(truth), "errors": len(examples), "most_frequent": frequent_errors(truth, predicted),
                        "examples_note": "Highest-confidence errors. Text is omitted because of the dataset licence.",
                        "examples": sorted(examples, key=lambda e: -e["probability"])[:100]}
        if task == "category":
            t, p, b = ([DEPARTMENT[c] for c in x] for x in (truth, predicted, baseline))
            routing = lambda x: round(float(np.mean([a == c for a, c in zip(t, x)])), 4)  # noqa: E731
            reports[task]["routing_accuracy"] = {"value": routing(p), "denominator": len(t),
                                                 "definition": "default department of predicted queue equals that of true queue"}
            comparison[task]["routing_accuracy"] = {"model_a_keyword_baseline": routing(b), "model_b_trained": routing(p)}
        else:
            reports[task]["note"] = "Three-level source labels. These are not the four operational levels."
            reports[task]["source_label_urgency"] = urgency_metrics(truth, predicted, "high", {"low"}, {"high"})
    return reports["category"], reports["priority"], matrices, errors, comparison


def write_public(metrics: Path, dataset: str, registry: ModelRegistry) -> tuple[dict, dict, dict]:
    category, priority, matrices, errors, comparison = evaluate_public(dataset, registry)
    write_json(metrics / "classification_report.json", category)
    write_json(metrics / "confusion_matrix.json", matrices)
    write_json(metrics / "misclassifications.json", errors)
    write_json(metrics / "priority_report.json", {"source_labels_public_test": priority})
    write_json(metrics / "model_comparison.json", comparison)
    return category, priority, comparison


SCENARIO_FILES = {
    "development": (DATA / "demo" / "emails.csv", DATA / "evaluation" / "demo_ground_truth.csv"),
    "holdout": (DATA / "evaluation" / "holdout_emails.csv", DATA / "evaluation" / "holdout_ground_truth.csv"),
}


def evaluate_scenarios(settings: Settings, name: str) -> tuple[dict, dict]:
    """Run the full system in time order on an isolated in-memory database."""
    from app.container import Container
    from app.models import DEMO_EMAIL
    from app.repositories.email_repository import latest_prediction
    from app.services.accounts import create_user
    from app.services.csv_io import parse_upload

    inputs, labels = SCENARIO_FILES[name]
    with labels.open(encoding="utf-8") as handle:
        truth = {r["message_id"]: r for r in csv.DictReader(handle)}
    # Inference receives this file only; it has no label columns.
    sources, problems, _ = parse_upload(inputs.read_bytes(), settings)
    if problems:
        raise SystemExit(f"Demo data has invalid rows: {problems[:3]}")
    container = Container(settings.model_copy(update={"database_url": "sqlite://"}))
    container.start()
    rows = []
    with container.session_factory() as session:
        owner = create_user(session, DEMO_EMAIL, None, container.clock.real_now())
        session.commit()
    with container.session_for(owner.id) as session:
        started = time.perf_counter()
        emails, _, failures = container.pipeline.ingest(session, sources)
        elapsed = time.perf_counter() - started
        for email in emails:
            p, label = latest_prediction(session, email.id), truth[email.message_id]
            text = f"{email.subject}\n{email.body_text}"
            deadline = min((d["deadline"] for d in p.signals["deadlines"]), default=None)
            rows.append({**label, "level": p.priority_level, "category": p.category, "department": p.department, "review": p.needs_review,
                         "actions": {a["action_type"] for a in p.signals["actions"]}, "deadline": deadline, "conversation": email.conversation_id,
                         "duplicate": email.duplicate_of_id is not None, "baseline_level": keyword_baseline.operational_priority(text),
                         "baseline_category": keyword_baseline.classify(text)[0]})
    container.stop()

    def report(items: list[dict]) -> dict:
        expected = [r["expected_priority"] for r in items]
        result = {"samples": len(items), "families": len({r["family"] for r in items})}
        for key, column in (("model_a_keyword_baseline", "baseline_level"), ("model_c_hybrid", "level")):
            predicted = [r[column] for r in items]
            result[key] = {**{k: v for k, v in classification_summary(expected, predicted, LEVELS).items() if k != "definitions"},
                           "urgency": urgency_metrics(expected, predicted, "CRITICAL", {"LOW"}, {"HIGH", "CRITICAL"})}
        result["confusion_matrix"] = matrix(expected, [r["level"] for r in items], LEVELS)
        result["priority_accuracy_by_scenario"] = {
            s: {"accuracy": round(float(np.mean([r["level"] == r["expected_priority"] for r in items if r["scenario"] == s])), 4),
                "support": sum(r["scenario"] == s for r in items)} for s in sorted({r["scenario"] for r in items})}
        scored = [r for r in items if r["expected_category"]]
        result["category"] = {
            "samples": len(scored), "accuracy": round(float(np.mean([r["category"] == r["expected_category"] for r in scored])), 4),
            "routing_accuracy": round(float(np.mean([r["department"] == DEPARTMENT[r["expected_category"]] for r in scored])), 4),
            "baseline_accuracy": round(float(np.mean([r["baseline_category"] == r["expected_category"] for r in scored])), 4)}
        wanted = [set(filter(None, r["expected_actions"].split(";"))) for r in items]
        hit = sum(len(w & r["actions"]) for w, r in zip(wanted, items))
        found, total = sum(len(r["actions"]) for r in items), sum(map(len, wanted))
        result["requested_actions"] = {"precision": round(hit / found, 4) if found else None, "recall": round(hit / total, 4) if total else None,
                                       "expected_actions": total, "extracted_actions": found}
        dated = [r for r in items if r["expected_deadline"]]
        close = [r["deadline"] is not None and abs((datetime.fromisoformat(r["deadline"]) - datetime.fromisoformat(r["expected_deadline"])).total_seconds()) <= 60
                 for r in dated]
        undated = [r for r in items if r["scenario"] in {"normal", "commitment", "hidden_critical", "multi_intent", "request", "fake_urgent_or_calm"}]
        result["deadlines"] = {"exact_match_recall": round(float(np.mean(close)), 4) if close else None, "expected": len(dated),
                               "false_deadlines_in_emails_without_one": sum(r["deadline"] is not None for r in undated), "emails_without_deadline": len(undated)}
        by_pair = {(True, True): 0, (True, False): 0, (False, True): 0}
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                key = (a["expected_thread"] == b["expected_thread"], a["conversation"] == b["conversation"])
                if key in by_pair:
                    by_pair[key] += 1
        tp, missed, wrong = by_pair[True, True], by_pair[True, False], by_pair[False, True]
        result["conversation_pairs"] = {"precision": round(tp / (tp + wrong), 4) if tp + wrong else None, "recall": round(tp / (tp + missed), 4) if tp + missed else None,
                                        "true_pairs": tp + missed}
        copies = [r for r in items if r["is_duplicate"] == "1"]
        result["duplicates"] = {"recall": round(float(np.mean([r["duplicate"] for r in copies])), 4) if copies else None, "expected": len(copies),
                                "false_positives": sum(r["duplicate"] and r["is_duplicate"] == "0" for r in items)}
        unclear = [r for r in items if r["expect_review"] == "1"]
        result["manual_review"] = {"recall_on_ambiguous_emails": round(float(np.mean([r["review"] for r in unclear])), 4) if unclear else None,
                                   "ambiguous_emails": len(unclear), "share_of_all_emails_flagged": round(float(np.mean([r["review"] for r in items])), 4)}
        result["priority_errors"] = frequent_errors(expected, [r["level"] for r in items])
        result["wrong_priority_families"] = sorted({f"{r['family']}: expected {r['expected_priority']}, got {r['level']}" for r in items if r["level"] != r["expected_priority"]})
        return result

    timing = {"emails": len(emails), "failures": len(failures), "seconds": round(elapsed, 2), "ms_per_email": round(1000 * elapsed / len(sources), 2),
              "includes": "cleaning, ML, embeddings, spaCy, matching, scoring and in-memory database writes; model loading excluded"}
    return report(rows), timing


def scenario_report(settings: Settings) -> dict:
    development, timing = evaluate_scenarios(settings, "development")
    holdout, _ = evaluate_scenarios(settings, "holdout")
    return {
        "generated_at": utc_iso(),
        "ground_truth_status": "PROVISIONAL: generated by the project author, not reviewed by independent humans",
        "caution": "Synthetic fictional emails. Results do not demonstrate real-world accuracy.",
        "holdout_meaning": "Round 2. Families written after round 1 and before the changes it led to, and not used to adjust anything. "
                           "The same author wrote rules and scenarios, so they are not fully independent. Round 1 is kept in metrics/round_1.",
        "processing": timing,
        "holdout": holdout,
        "development": development,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    parser.add_argument("--development-only", action="store_true", help="Print development scenarios; touch no held-out data and save nothing")
    args = parser.parse_args()
    paths = workspace(args.dataset)
    metrics = paths["artifacts"] / "metrics"
    settings = Settings(artifacts_dir=paths["artifacts"])
    if args.development_only:
        result, timing = evaluate_scenarios(settings, "development")
        print(json.dumps({k: v for k, v in result.items() if k not in ("confusion_matrix", "wrong_priority_families")}, indent=1))
        print("\n".join(result["wrong_priority_families"]), timing)
        return
    registry = ModelRegistry(paths["artifacts"])
    registry.load_all()
    if registry.errors:
        raise SystemExit(f"Models are not ready: {registry.errors}")
    audit = run_audit(args.dataset, with_models=True, strict=True)
    category, priority, comparison = write_public(metrics, args.dataset, registry)
    usage_path = metrics / "test_set_usage.json"
    usage = read_json(usage_path) if usage_path.exists() else []
    split_hash = read_json(paths["splits"] / "test.json")["sha256"]
    usage.append({"at": utc_iso(), "test_split_sha256": split_hash, "models": {n: m.version for n, m in registry.models.items()},
                  "leakage_audit": audit["audit_status"]})
    write_json(usage_path, usage)
    print("Leakage audit:", audit["audit_status"], "| evaluations of this test split so far:", sum(u.get("test_split_sha256") == split_hash for u in usage))
    for name, item in (("category", category), ("priority", priority)):
        print(name, {k: item[k] for k in SHORT}, item["accuracy_95pct_interval"])
    print("comparison", comparison)
    scenarios = scenario_report(settings)
    write_json(metrics / "priority_report.json", {"source_labels_public_test": priority, "operational_levels_synthetic_scenarios": scenarios})
    hold = scenarios["holdout"]
    write_json(metrics / "model_comparison.json", {
        **comparison,
        "operational_priority": {"records": f"{hold['samples']} synthetic holdout emails, provisional labels",
                                 **{m: {**{k: hold[m][k] for k in SHORT}, "urgency": hold[m]["urgency"]} for m in ("model_a_keyword_baseline", "model_c_hybrid")}},
        "not_compared": "The source-priority model predicts three levels and is not scored against four-level operational labels."})
    print(json.dumps({k: v for k, v in hold.items() if k != "confusion_matrix"}, indent=1))
    print("processing", scenarios["processing"])


if __name__ == "__main__":
    main()
