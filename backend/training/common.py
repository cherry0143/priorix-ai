"""Paths, constants and small helpers shared by the training scripts."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ARTIFACTS = ROOT / "artifacts"
RAW_FILE = DATA / "raw" / "aa_dataset-tickets-multi-lang-5-2-50-version.csv"
SEED = 42

DATASET_INFO = {
    "name": "Tobi-Bueck/customer-support-tickets",
    "url": "https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets",
    "revision": "ddf1c81a5475992c4fa6752bf1e8b4e31f07bbeb",
    "file": RAW_FILE.name,
    "sha256": "f187c090e59581c2bbf3aa1377c8db4dd647464ecf2ae51bf8966e42e0ed6bc0",
    "license": "CC-BY-NC-4.0",
    "doi": "10.57967/hf/6184",
}
DOWNLOAD_URL = f"{DATASET_INFO['url']}/resolve/{DATASET_INFO['revision']}/{RAW_FILE.name}"

TARGETS = {"category": "queue", "priority": "priority"}
FORBIDDEN_FEATURES = (
    "answer", "queue", "priority", "type", "language", "version", "category", "department",
    "resolution", "status", "human_label", "explanation",
    *(f"tag_{i}" for i in range(1, 9)),
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False, default=str) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_raw(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(
            f"Dataset not found: {path}\nRun `python -m training.download_dataset`, or pass --input with a local CSV."
        )
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def workspace(name: str) -> dict[str, Path]:
    """Directories for a dataset. Fixture runs never write over real-dataset outputs."""
    if name == "real":
        return {"processed": DATA / "processed", "splits": DATA / "splits", "reports": DATA / "reports",
                "artifacts": ARTIFACTS}
    base = Path(os.environ.get("PRIORIX_FIXTURE_DIR", DATA / "fixture_run"))
    return {"processed": base / "processed", "splits": base / "splits", "reports": base / "reports",
            "artifacts": base / "artifacts"}
