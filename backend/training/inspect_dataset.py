"""Inspect the raw dataset and save a report. Reads only; never modifies raw data."""
from __future__ import annotations

import argparse
from pathlib import Path

from app.services.preprocessing import normalize_for_duplicates
from training.common import DATASET_INFO, RAW_FILE, read_raw, sha256_file, utc_iso, workspace, write_json
from training.preprocess import (FIXTURE_FILE, NEAR_DUPLICATE_JACCARD, TEMPLATE_CONTAINMENT, similar_pairs)


def inspect(path: Path, is_real: bool) -> dict:
    raw = read_raw(path)
    missing = {c: int((raw[c].str.strip() == "").sum()) for c in raw.columns}
    report = {
        "generated_at": utc_iso(),
        "is_real_dataset": is_real,
        "source": DATASET_INFO if is_real else {"file": path.name, "note": "SYNTHETIC FIXTURE - not the real dataset"},
        "sha256": sha256_file(path),
        "encoding": "utf-8 (decoded without errors)",
        "rows": len(raw),
        "columns": list(raw.columns),
        "dtypes": {c: "string" for c in raw.columns},
        "missing_values": missing,
        "unique_values": {c: int(raw[c].nunique()) for c in raw.columns},
        "languages": raw["language"].value_counts().to_dict() if "language" in raw else "column absent",
    }
    english = raw[raw["language"] == "en"] if "language" in raw else raw
    for column in ("type", "queue", "priority", "version"):
        if column in english:
            report[f"{column}_distribution_english"] = english[column].value_counts().to_dict()
    queue_counts = english["queue"].value_counts()
    report["class_imbalance_ratio_queue"] = round(queue_counts.max() / queue_counts.min(), 2)
    stripped = english["queue"].str.strip()
    report["label_format_issues"] = {
        "labels_with_outer_whitespace": int((stripped != english["queue"]).sum()),
        "labels_differing_only_by_case": int(stripped.nunique() - stripped.str.lower().nunique()),
    }
    texts = [normalize_for_duplicates(s, b) for s, b in zip(english["subject"], english["body"])]
    english = english.assign(_n=texts).reset_index(drop=True)
    report["exact_duplicates_english"] = int(english["_n"].duplicated().sum())
    pairs = similar_pairs(texts)
    near = pairs[pairs["jaccard"] >= NEAR_DUPLICATE_JACCARD]
    template = pairs[pairs["containment"] >= TEMPLATE_CONTAINMENT]
    report["near_duplicate_pairs_english"] = len(near)
    report["repeated_template_pairs_english"] = len(template)
    q, p = english["queue"].to_numpy(), english["priority"].to_numpy()
    report["near_duplicate_label_inconsistency"] = {
        "pairs_with_different_queue": int((q[near["a"]] != q[near["b"]]).sum()),
        "pairs_with_different_priority": int((p[near["a"]] != p[near["b"]]).sum()),
    }
    openings = english["body"].str.replace("\\n", " ", regex=False).str.split().str[:8].str.join(" ")
    report["most_repeated_body_openings"] = openings.value_counts().head(10).to_dict()
    report["body_length_chars"] = {k: float(v) for k, v in english["body"].str.len().describe().round(1).items()}
    report["timestamps_available"] = any("date" in c or "time" in c for c in raw.columns)
    report["conversation_ids_available"] = any("thread" in c or "conversation" in c for c in raw.columns)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    path = args.input or (RAW_FILE if args.dataset == "real" else FIXTURE_FILE)
    report = inspect(path, args.dataset == "real" and args.input is None)
    write_json(workspace(args.dataset)["reports"] / "dataset_inspection.json", report)
    for key, value in report.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
