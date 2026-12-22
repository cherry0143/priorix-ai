"""Group-aware 80/10/10 split with immutable manifests."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from training.common import SEED, workspace, write_json

SPLITS = ("train", "validation", "test")
GROUP_COLUMNS = ("text_hash", "duplicate_cluster", "template_group", "group_id")


HELD_OUT_SHARE = 0.10
OVERSIZED_GROUP_SHARE = 0.01


def make_split(labels: pd.DataFrame, groups: pd.DataFrame, seed: int = SEED, evaluation_round: int = 1) -> pd.Series:
    """Whole groups only. Groups holding over 1% of all records go to training, because one of
    them would otherwise fill most of a held-out split with variations of a single topic.

    Fold 1 is always validation. Fold 0 is the test split of round 1; each later round uses a
    fold never scored before, and earlier test folds become training data."""
    merged = labels.merge(groups, on="record_id", validate="one_to_one").sort_values("record_id", ignore_index=True)
    assignment = pd.Series("train", index=merged["record_id"], name="split", dtype=object)
    sizes = merged["group_id"].map(merged["group_id"].value_counts())
    target = HELD_OUT_SHARE * len(merged)
    merged = merged[sizes <= max(OVERSIZED_GROUP_SHARE * len(merged), 5)].reset_index(drop=True)
    folds = max(round(len(merged) / target), 3)
    strata = merged["queue"] + "|" + merged["priority"]
    counts = strata.map(strata.value_counts())
    strata = strata.where(counts >= folds, merged["queue"])
    if merged["group_id"].nunique() < folds:
        raise SystemExit(f"Only {merged['group_id'].nunique()} independent groups: cannot create {folds} folds")
    splitter = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed)
    test_fold = 0 if evaluation_round == 1 else evaluation_round
    if test_fold >= folds:
        raise SystemExit(f"No unused test fold is left for round {evaluation_round}")
    for fold, (_, held_out) in enumerate(splitter.split(merged, strata, merged["group_id"])):
        if fold in (1, test_fold):
            assignment[merged["record_id"].iloc[held_out]] = "validation" if fold == 1 else "test"
    return assignment


def assert_isolated(split: pd.Series, groups: pd.DataFrame) -> dict[str, int]:
    """Number of identifiers present in more than one split, for every isolation key."""
    if split.index.has_duplicates:
        raise AssertionError("A record ID is assigned to more than one split")
    frame = groups.assign(split=groups["record_id"].map(split))
    if frame["split"].isna().any():
        raise AssertionError("Some records have no split")
    overlaps = {c: int((frame.groupby(c)["split"].nunique() > 1).sum()) for c in ("record_id", *GROUP_COLUMNS)}
    if any(overlaps.values()):
        raise AssertionError(f"Related records cross splits: {overlaps}")
    return overlaps


def ids_hash(ids) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


def write_manifest(directory: Path, split: pd.Series, force: bool = False) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in SPLITS:
        ids = sorted(split.index[split == name])
        path = directory / f"{name}.json"
        if path.exists():
            if json.loads(path.read_text())["sha256"] == ids_hash(ids):
                continue
            if not force:
                raise SystemExit(f"{path} is immutable and differs from the new split. Use --force to replace it.")
            os.chmod(path, 0o644)
        write_json(path, {"split": name, "seed": SEED, "count": len(ids), "sha256": ids_hash(ids), "record_ids": ids})
        os.chmod(path, 0o444)


def load_split(directory: Path) -> pd.Series:
    mapping: dict[str, str] = {}
    for name in SPLITS:
        manifest = json.loads((directory / f"{name}.json").read_text())
        if ids_hash(manifest["record_ids"]) != manifest["sha256"]:
            raise SystemExit(f"Split manifest {name} was modified after creation")
        for record_id in manifest["record_ids"]:
            if record_id in mapping:
                raise SystemExit(f"{record_id} occurs in both {mapping[record_id]} and {name}")
            mapping[record_id] = name
    return pd.Series(mapping, name="split")


def run(dataset: str, force: bool = False, evaluation_round: int = 1) -> dict:
    paths = workspace(dataset)
    labels = pd.read_csv(paths["processed"] / "labels.csv", dtype=str)
    groups = pd.read_csv(paths["processed"] / "groups.csv")
    split = make_split(labels, groups, evaluation_round=evaluation_round)
    overlaps = assert_isolated(split, groups)
    write_manifest(paths["splits"], split, force)
    frame = labels.assign(split=labels["record_id"].map(split))
    share = frame["split"].value_counts(normalize=True)
    report = {
        "seed": SEED, "evaluation_round": evaluation_round, "counts": frame["split"].value_counts().to_dict(), "shares": share.round(4).to_dict(),
        "groups_per_split": groups.assign(s=groups["record_id"].map(split)).groupby("s")["group_id"].nunique().to_dict(),
        "largest_group_per_split": groups.assign(s=groups["record_id"].map(split)).groupby("s")["group_id"]
        .agg(lambda g: int(g.value_counts().iloc[0])).to_dict(),
        "queue_share_by_split": pd.crosstab(frame["queue"], frame["split"], normalize="columns").round(4).to_dict(),
        "priority_share_by_split": pd.crosstab(frame["priority"], frame["split"], normalize="columns").round(4).to_dict(),
        "oversized_groups_kept_in_training": groups["group_id"].value_counts().loc[lambda c: c > OVERSIZED_GROUP_SHARE * len(groups)].tolist(),
        "cross_split_overlaps": overlaps,
        "warnings": [f"{n} share is {share.get(n, 0):.1%}, target {t:.0%}"
                     for n, t in (("train", .8), ("validation", .1), ("test", .1)) if abs(share.get(n, 0) - t) > .03],
    }
    write_json(paths["reports"] / "split_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--round", type=int, default=2, help="Evaluation round; choose the next one after changing anything because of test results")
    args = parser.parse_args()
    report = run(args.dataset, args.force, args.round)
    for key in ("counts", "shares", "groups_per_split", "largest_group_per_split", "oversized_groups_kept_in_training", "cross_split_overlaps", "warnings"):
        print(f"{key}: {report[key]}")


if __name__ == "__main__":
    main()
