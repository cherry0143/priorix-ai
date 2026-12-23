"""Put the 300 fictional demo emails into an online Postgres database such as Neon.

1. Put the database address in `backend/.env.online`:  PRIORIX_DATABASE_URL=postgresql://...
2. Run `python -m scripts.setup_online_demo`, and choose the password that visitors will use.

Run it again at any time to return the demo to its first state (`--keep-password` does not ask again).
It never reads `priorix.db`, and it stops if the database holds anything except this demo.
"""
from __future__ import annotations

import argparse
import getpass
import tempfile
import time

from sqlalchemy import Integer, insert, inspect, select, text

from app import models  # noqa: F401  (registers every table)
from app.config import BACKEND_ROOT, Settings
from app.container import Container
from app.database import Base, build_engine, init_database
from app.models import DEMO_EMAIL, User
from app.schemas.account import MAX_PASSWORD, MIN_PASSWORD
from app.services import accounts
from app.services.csv_io import parse_upload

ENV_FILE = BACKEND_ROOT / ".env.online"


def check_target(engine) -> str | None:
    """Refuse a database with foreign tables or real accounts. Returns the present demo password hash."""
    ours = {*Base.metadata.tables, "alembic_version"}
    found = set(inspect(engine).get_table_names())
    if others := sorted(found - ours):
        raise SystemExit(f"Stopped: this database already contains other tables ({', '.join(others[:5])}). Use an empty database or branch.")
    if "users" not in found:
        if found:
            raise SystemExit("Stopped: this database holds an older, incomplete PRIORIX database.")
        return None
    with engine.connect() as connection:
        users = connection.execute(select(User.email, User.password_hash)).all()
    if any(email != DEMO_EMAIL for email, _ in users):
        raise SystemExit("Stopped: this database holds real accounts, so it is not a demo.")
    return users[0].password_hash if users else None


def load(settings: Settings, password: str | None = None, keep_hash: str | None = None, build=Container) -> int:
    """Analyse on this computer, then replace the online data in one transaction: quick over a slow line, and all or nothing."""
    online = build_engine(settings.database_url)
    check_target(online)
    with tempfile.TemporaryDirectory() as folder:
        container = build(settings.model_copy(update={"database_url": f"sqlite:///{folder}/demo.db"}))
        container.start()
        try:
            with container.session_factory() as session:
                demo = accounts.create_user(session, DEMO_EMAIL, password, container.clock.real_now())
                demo.password_hash = demo.password_hash or keep_hash
                session.commit()
            sources, _, _ = parse_upload((settings.data_dir / "demo" / "emails.csv").read_bytes(), settings)
            with container.session_for(demo.id) as session:
                created, _, failed = container.pipeline.ingest(session, sources)
            if failed or len(created) != len(sources):
                raise SystemExit(f"{len(failed)} emails could not be analysed")
            print(f"{len(created)} emails analysed. Sending them to the online database ...", flush=True)
            init_database(online)
            with container.engine.connect() as local, online.begin() as target:
                target.execute(text("TRUNCATE {} RESTART IDENTITY CASCADE".format(", ".join(f'"{t}"' for t in Base.metadata.tables))))
                for table in Base.metadata.sorted_tables:
                    order = [c for c in table.primary_key.columns]
                    if rows := [dict(r) for r in local.execute(select(table).order_by(*order)).mappings()]:
                        target.execute(insert(table), rows)
                        if "id" in table.c and isinstance(table.c.id.type, Integer):  # later rows continue after the copied ones
                            target.execute(text(f"SELECT setval(pg_get_serial_sequence('\"{table.name}\"', 'id'), (SELECT max(id) FROM \"{table.name}\"))"))
        finally:
            container.stop()
            online.dispose()
    return len(created)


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
    print(f"{load(settings, password=password, keep_hash=present)} fictional emails online in {time.perf_counter() - started:.0f} s. Visitors sign in as {DEMO_EMAIL}")


if __name__ == "__main__":
    main()
