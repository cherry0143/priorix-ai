"""Loads the 300 fictional demo emails into an online Postgres database."""
from __future__ import annotations

import tempfile

from sqlalchemy import Integer, delete, insert, inspect, select, text

from app.config import Settings
from app.core.exceptions import UnavailableError
from app.database import Base, build_engine, init_database
from app.models import GUEST_EMAIL, SHARED_ACCOUNTS, IngestionJob, SimulationState, User
from app.services import accounts
from app.services.csv_io import parse_upload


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
    if any(email not in SHARED_ACCOUNTS for email, _ in users):
        raise SystemExit("Stopped: this database holds real accounts, so it is not a demo.")
    return users[0].password_hash if users else None


def load(settings: Settings, password: str | None = None, keep_hash: str | None = None, build=None) -> int:
    """Analyse on this computer, then replace the online data in one transaction: quick over a slow line, and all or nothing."""
    online = build_engine(settings.database_url)
    check_target(online)
    with tempfile.TemporaryDirectory() as folder:
        from app.container import Container

        container = (build or Container)(settings.model_copy(update={"database_url": f"sqlite:///{folder}/demo.db"}))
        container.start()
        try:
            with container.session_factory() as session:
                demo = accounts.create_user(session, GUEST_EMAIL, password, container.clock.real_now())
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


def reset_guest(container) -> int:
    """Return the shared account to its first state on the running server. Private accounts are not touched."""
    from app.services.gmail_service import remove_emails

    settings = container.settings
    with container.session_factory() as session:
        guest = session.scalars(select(User).where(User.email.in_(SHARED_ACCOUNTS))).first()
    if guest is None:
        raise UnavailableError("The emails have not been loaded yet")
    sources, _, _ = parse_upload((settings.data_dir / "demo" / "emails.csv").read_bytes(), settings)
    with container.session_for(guest.id) as session:
        remove_emails(session, only_gmail=False)
        session.execute(delete(IngestionJob).where(IngestionJob.owner_id == guest.id))
        session.execute(delete(SimulationState).where(SimulationState.owner_id == guest.id))
        session.commit()
        container.pipeline.index.rebuild(session)
        created, _, failed = container.pipeline.ingest(session, sources)
    if failed:
        raise UnavailableError(f"{len(failed)} emails could not be stored")
    return len(created)
