"""Create tables and default categories, then load a CSV (the demo dataset by default) into one account.

The demo account has no password until you run `python -m scripts.set_password demo@priorix.local`.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from app.config import get_settings
from app.container import Container
from app.models import DEMO_EMAIL
from app.services import accounts
from app.services.csv_io import parse_upload

DEMO = Path(__file__).resolve().parent.parent / "data" / "demo" / "emails.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEMO)
    parser.add_argument("--owner", default=DEMO_EMAIL, help="Account that receives the emails (default: %(default)s, created if missing)")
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
            owner = accounts.find_user(session, args.owner.strip().lower())
            if owner is None:
                if args.owner != DEMO_EMAIL:
                    raise SystemExit(f"There is no account for {args.owner}")
                owner = accounts.create_user(session, DEMO_EMAIL, None, container.clock.real_now())
                session.commit()
        with container.session_for(owner.id) as session:
            created, skipped, failed = container.pipeline.ingest(
                session, sources, lambda done, *_: print(f"\r{done}/{len(sources)} processed", end="", flush=True))
        print(f"\ncreated={len(created)} already_present={skipped} failed={len(failed)} invalid_rows={len(errors)} in {time.perf_counter() - started:.1f}s")
    container.stop()


if __name__ == "__main__":
    main()
