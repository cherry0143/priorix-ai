"""SQLAlchemy engine, migrations, shared column types and per-user data separation."""
from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import DateTime, Engine, ForeignKey, String, create_engine, event, inspect, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker, with_loader_criteria
from sqlalchemy.pool import StaticPool
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.types import TypeDecorator


logger = logging.getLogger("priorix")
BASELINE = "0001"  # the schema of databases created before migrations existed


class Base(DeclarativeBase):
    pass


class Owned:
    """A row that belongs to one user. See `_only_own_rows`."""

    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class UTCDateTime(TypeDecorator):
    """Stores UTC; rejects naive datetimes on write and returns aware ones on read."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetime is not allowed; attach a timezone")
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect):
        return None if value is None else value.replace(tzinfo=timezone.utc)


class utc_text(FunctionElement):  # noqa: N801  (used like an SQL function)
    """An ISO 8601 text as `YYYY-MM-DD HH:MM:SS` in UTC, so that moments compare correctly as text."""

    type = String()
    inherit_cache = True


@compiles(utc_text)
def _utc_text_sqlite(element, compiler, **kw) -> str:
    return f"datetime({compiler.process(element.clauses, **kw)})"


@compiles(utc_text, "postgresql")
def _utc_text_postgres(element, compiler, **kw) -> str:
    return f"to_char(CAST({compiler.process(element.clauses, **kw)} AS TIMESTAMP WITH TIME ZONE) AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')"


def build_engine(url: str) -> Engine:
    """SQLite, or Postgres from a plain `postgresql://` address such as Neon gives."""
    kwargs: dict = {}
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url.removeprefix(prefix)
    if url.startswith("postgresql"):
        # A hosted database closes idle connections, so each is checked before use. Its connection pooler
        # hands every transaction to another server process, which rules out prepared statements.
        kwargs |= {"pool_pre_ping": True, "pool_recycle": 280, "pool_size": 5, "max_overflow": 5, "connect_args": {"prepare_threshold": None}}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _pragmas(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return engine


def _only_own_rows(state) -> None:
    """Restrict every ORM query to the session's user, so a route cannot forget to.

    Covers emails, conversations, uploads, tasks and corrections. Other rows (predictions, entities,
    events) are only ever looked up through one of those. Without a user, nothing is returned.
    Code that must see all users says so with `execution_options(all_owners=True)`.
    """
    if state.is_column_load or state.is_relationship_load or state.execution_options.get("all_owners"):
        return
    from app.models import Conversation, Email, Feedback, IngestionJob, Workflow

    owner = state.session.info.get("owner_id")
    own_emails = select(Email.id).where(Email.owner_id == owner)
    state.statement = state.statement.options(
        *(with_loader_criteria(model, model.owner_id == owner, include_aliases=True) for model in (Email, Conversation, IngestionJob)),
        *(with_loader_criteria(model, model.email_id.in_(own_emails), include_aliases=True) for model in (Workflow, Feedback)))


def _stamp_owner(session: Session, *_) -> None:
    for row in session.new:
        if isinstance(row, Owned) and row.owner_id is None:
            row.owner_id = session.info.get("owner_id")


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    factory = sessionmaker(engine, expire_on_commit=False)
    event.listen(factory, "do_orm_execute", _only_own_rows)
    event.listen(factory, "before_flush", _stamp_owner)
    return factory


def _back_up(engine: Engine, revision: str) -> None:
    path = engine.url.database
    if engine.dialect.name != "sqlite" or not path or path == ":memory:":
        return
    source = Path(path)
    target = source.with_name(f"{source.stem}-before-{revision}-{datetime.now():%Y%m%d-%H%M%S}.db")
    with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(target)) as new:
        old.backup(new)
    logger.warning("Database will be upgraded. A copy was saved as %s", target)


def _close_public_api(connection) -> None:
    """Hosts such as Supabase let their public web API read every new table. Row-level security without
    any policy shuts it out; this application owns the tables, so it is not affected."""
    for table in (*Base.metadata.tables, "alembic_version"):
        connection.exec_driver_sql(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        for role in connection.exec_driver_sql("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')").scalars().all():
            connection.exec_driver_sql(f'REVOKE ALL ON TABLE "{table}" FROM {role}')


def init_database(engine: Engine) -> None:
    """Create the tables, or upgrade an older database after saving a copy of it."""
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    latest = ScriptDirectory.from_config(config).get_current_head()
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
        if current == latest:
            return
        existing = inspect(connection).has_table("emails")
        connection.rollback()
        if existing:
            _back_up(engine, latest)
        sqlite = engine.dialect.name == "sqlite"
        if sqlite:  # rebuilding a table drops the old one, which must not touch rows that refer to it
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
            connection.exec_driver_sql("BEGIN IMMEDIATE")  # all or nothing; the driver would otherwise commit each table change
        config.attributes["connection"] = connection
        try:
            if existing and current is None:
                command.stamp(config, BASELINE)
            command.upgrade(config, "head")
            if sqlite and (broken := connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()):
                raise RuntimeError(f"Database upgrade stopped: {len(broken)} rows refer to missing rows")
            if engine.dialect.name == "postgresql":
                _close_public_api(connection)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            if sqlite:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()
