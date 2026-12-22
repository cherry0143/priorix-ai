"""Create tables and default categories, then load a CSV (the demo dataset by default)."""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from app.config import get_settings
from app.container import Container
from app.services.csv_io import parse_upload

DEMO = Path(__file__).resolve().parent.parent / "data" / "demo" / "emails.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEMO)
    parser.add_argument("--init-only", action="store_true", help="Create tables and defaults without loading emails")
    args = parser.parse_args()
    container = Container(get_settings())
    container.start()
    report = container.readiness()
    print("Status:", report["status"], {k: v["ready"] for k, v in report["components"].items()})
    if not args.init_only:
        if not args.file.exists():
            raise SystemExit(f"{args.file} not found; run `python -m scripts.generate_demo_data`")
        sources, errors, _ = parse_upload(args.file.read_bytes(), container.settings)
        started = time.perf_counter()
        with container.session_factory() as session:
            created, skipped, failed = container.pipeline.ingest(
                session, sources, lambda done, *_: print(f"\r{done}/{len(sources)} processed", end="", flush=True))
        print(f"\ncreated={len(created)} already_present={skipped} failed={len(failed)} invalid_rows={len(errors)} in {time.perf_counter() - started:.1f}s")
    container.stop()


if __name__ == "__main__":
    main()
