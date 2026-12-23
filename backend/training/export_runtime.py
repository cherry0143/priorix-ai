"""Write the light run-time files of already trained models: `python -m training.export_runtime`.

Training does this by itself; this is for models trained before the light format existed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib

from app.config import get_settings
from app.core.model_registry import MODEL_NAMES
from app.core.text_model import TextModel


def export(pipeline, folder: Path, name: str) -> str:
    path = folder / f"{name}.npz"
    TextModel.from_pipeline(pipeline).save(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    folder = get_settings().artifacts_dir
    for name in MODEL_NAMES:
        metadata_path, source = folder / "metadata" / f"{name}.json", folder / "models" / f"{name}.joblib"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if hashlib.sha256(source.read_bytes()).hexdigest() != metadata["artifact_sha256"]:
            raise SystemExit(f"{source.name} does not match its recorded checksum")
        metadata["runtime_sha256"] = export(joblib.load(source), folder / "models", name)
        metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(name, metadata["version"], f"{(folder / 'models' / f'{name}.npz').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
