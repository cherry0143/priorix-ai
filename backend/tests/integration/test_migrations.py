"""Upgrading a database that was made before accounts existed."""
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import select

import app.database as database
from app.database import Base, build_engine, build_session_factory, init_database
from app.models import DEMO_EMAIL, Email, SimulationState, User


def old_database(path: Path) -> None:
    engine = build_engine(f"sqlite:///{path}")
    config = Config()
    config.set_main_option("script_location", str(Path(database.__file__).parent / "migrations"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0001")
        connection.exec_driver_sql("DROP TABLE alembic_version")
        connection.exec_driver_sql("INSERT INTO conversations VALUES (1, 'thr_1', 'Hello', '2026-12-14 04:30:00')")
        for i, original in ((1, "NULL"), (2, "1")):
            connection.exec_driver_sql(
                "INSERT INTO emails (id, ingest_key, message_id, \"references\", sender, recipients, subject, normalized_subject, body, body_text, content_hash, text_hash,"
                " received_at, ingested_at, is_auto_reply, reference_ids, duplicate_of_id, conversation_id, match_evidence, needs_review)"
                f" VALUES ({i}, 'k{i}', '<{i}@x>', '[]', 'a@example.com', '[]', 'Hello', 'hello', 'Hi', 'Hi', 'h', 't', '2026-12-14 04:30:00', '2026-12-14 04:30:00', 0, '[]', {original}, 1, '[]', 0)")
        connection.exec_driver_sql("INSERT INTO extracted_entities VALUES (1, 1, 'PERSON', 'Asha', NULL, 'Asha', 'body', 0, 4, 'spacy', '{}')")
        connection.exec_driver_sql("INSERT INTO simulation_state VALUES (1, '2026-12-14 04:30:00', '2026-12-15 04:30:00')")
    engine.dispose()


def assert_schema_matches_models(engine) -> None:
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1


def test_new_database_matches_the_models(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'new.db'}")
    init_database(engine)
    init_database(engine)
    assert_schema_matches_models(engine)
    with build_session_factory(engine)() as session:
        assert not session.scalars(select(User)).all()
    assert [p.name for p in tmp_path.glob("*before*")] == []


def test_old_data_moves_to_the_demo_account_and_a_copy_is_kept(tmp_path):
    old_database(tmp_path / "old.db")
    engine = build_engine(f"sqlite:///{tmp_path / 'old.db'}")
    init_database(engine)
    assert_schema_matches_models(engine)
    with build_session_factory(engine)() as session:
        demo = session.scalars(select(User)).one()
        assert demo.email == DEMO_EMAIL and demo.password_hash is None and not demo.is_admin
        session.info["owner_id"] = demo.id
        first, second = session.scalars(select(Email).order_by(Email.id))
        assert second.duplicate_of_id == first.id and first.entities[0].original_value == "Asha" and first.conversation.owner_id == demo.id
        assert session.get(SimulationState, demo.id).simulated_time.day == 15
    (copy,) = tmp_path.glob("old-before-0004-*.db")
    with sqlite3.connect(copy) as saved:
        assert saved.execute("SELECT count(*) FROM emails").fetchone() == (2,)
        assert "owner_id" not in {row[1] for row in saved.execute("PRAGMA table_info(emails)")}


def test_a_failed_upgrade_changes_nothing(tmp_path):
    path = tmp_path / "old.db"
    old_database(path)
    with sqlite3.connect(path) as raw:  # an existing fault that the final check must catch
        raw.execute("UPDATE emails SET conversation_id = 99 WHERE id = 2")
    with pytest.raises(RuntimeError, match="refer to missing rows"):
        init_database(build_engine(f"sqlite:///{path}"))
    with sqlite3.connect(path) as raw:
        tables = {r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert "users" not in tables and "alembic_version" not in tables and raw.execute("SELECT count(*) FROM emails").fetchone() == (2,)
