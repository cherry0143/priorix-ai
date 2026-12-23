"""Put the 300 fictional demo emails into an online Postgres database such as Neon.

1. Put the database address in `backend/.env.online`:  PRIORIX_DATABASE_URL=postgresql://...
2. Run `python -m scripts.setup_online_demo`, and choose the password that visitors will use.

Run it again at any time to return the demo to its first state (`--keep-password` does not ask again).
It never reads `priorix.db`, and it stops if the database holds anything except this demo.
"""
from __future__ import annotations

import argparse
import getpass
import time


from app.config import BACKEND_ROOT, Settings
from app.database import build_engine
from app.models import GUEST_EMAIL
from app.schemas.account import MAX_PASSWORD, MIN_PASSWORD
from app.services.demo_data import check_target, load

ENV_FILE = BACKEND_ROOT / ".env.online"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="Only look at the database; change nothing")
    parser.add_argument("--keep-password", action="store_true")
    args = parser.parse_args()
    if not ENV_FILE.exists():
        raise SystemExit(f"Create {ENV_FILE} first, with PRIORIX_DATABASE_URL=postgresql://...")
    settings = Settings(_env_file=ENV_FILE, demo_only=True)
    if not settings.database_url.startswith(("postgres://", "postgresql://")):
        raise SystemExit("PRIORIX_DATABASE_URL in .env.online must start with postgresql://")
    engine = build_engine(settings.database_url)
    present = check_target(engine)
    print(f"Connected to {engine.url.host}, database {engine.url.database}: {'the demo is already there' if present else 'ready for the demo'}")
    engine.dispose()
    if args.check:
        return
    password = None
    if not (args.keep_password and present):
        password = getpass.getpass("Password for visitors (do not reuse one of yours): ")
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            raise SystemExit(f"Use {MIN_PASSWORD} to {MAX_PASSWORD} characters")
        if password != getpass.getpass("Repeat it: "):
            raise SystemExit("The passwords do not match")
    started = time.perf_counter()
    print(f"{load(settings, password=password, keep_hash=present)} fictional emails online in {time.perf_counter() - started:.0f} s. Visitors sign in as {GUEST_EMAIL}")


if __name__ == "__main__":
    main()
