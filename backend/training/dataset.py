"""Loads model inputs and targets while keeping them separate."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.services.preprocessing import MODEL_INPUT_FEATURES, build_model_text
from training.common import FORBIDDEN_FEATURES, workspace
from training.split_dataset import load_split


class ForbiddenFeatureError(ValueError):
    pass


def feature_texts(features: pd.DataFrame) -> list[str]:
    """Model inputs. Any column outside the allowlist is an error, never silently ignored."""
    extra = set(features.columns) - set(MODEL_INPUT_FEATURES)
    if extra:
        named = sorted(extra & set(FORBIDDEN_FEATURES)) or sorted(extra)
        raise ForbiddenFeatureError(f"Columns not allowed as model input: {named}")
    if missing := set(MODEL_INPUT_FEATURES) - set(features.columns):
        raise ForbiddenFeatureError(f"Missing model input columns: {sorted(missing)}")
    return [build_model_text(s, b) for s, b in zip(features["subject"], features["body"])]


@dataclass
class SplitData:
    record_ids: list[str]
    texts: list[str]
    labels: pd.DataFrame  # queue, priority
    groups: pd.DataFrame


def load(dataset: str, *splits: str) -> dict[str, SplitData]:
    """Load only the requested splits, so training code never holds test labels."""
    paths = workspace(dataset)
    read = lambda name: pd.read_csv(  # noqa: E731
        paths["processed"] / name, dtype=str, keep_default_na=False).set_index("record_id")
    features, labels, groups = read("features.csv"), read("labels.csv"), read("groups.csv")
    assignment = load_split(paths["splits"])
    result = {}
    for name in splits:
        ids = sorted(assignment.index[assignment == name])
        result[name] = SplitData(ids, feature_texts(features.loc[ids]), labels.loc[ids], groups.loc[ids])
    return result
