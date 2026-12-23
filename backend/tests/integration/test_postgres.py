"""Only with PRIORIX_TEST_POSTGRES=postgresql://... The other tests can run on Postgres in the same way."""
import os

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text

from app.database import Base, build_engine, init_database
from app.models import DEMO_EMAIL
from app.schemas.email import EmailInput
from app.services import accounts
from scripts.setup_online_demo import check_target, load

pytestmark = pytest.mark.skipif(not os.environ.get("PRIORIX_TEST_POSTGRES"), reason="needs a Postgres server")


def test_schema_matches_the_models(database_url):
    engine = build_engine(database_url)
    init_database(engine)
    init_database(engine)
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    engine.dispose()


def test_demo_can_be_loaded_and_returned_to_its_first_state(settings, make_container):
    public = settings.model_copy(update={"demo_only": True})
    for password, kept in (("a password for visitors", None), (None, True)):
        engine = build_engine(public.database_url)
        present = check_target(engine)
        assert bool(present) is bool(kept)
        engine.dispose()
        assert load(public, password, present, make_container) == 300
        container = make_container(public)
        with container.session_factory() as db:
            assert accounts.check_password(db, DEMO_EMAIL, "a password for visitors").id == 1
        container.start()  # the copied data must accept new emails and answer like the original
        with container.session_for(1) as db:
            source = EmailInput(sender="new@example.com", subject="New", body="Please send the form.", received_at="2026-12-20T10:00:00+05:30")
            assert container.pipeline.analyze(db, source)[0].id == 301


def test_other_data_is_never_touched(settings, make_container):
    engine = build_engine(settings.database_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE customers (id int)"))
    with pytest.raises(SystemExit, match="customers"):
        load(settings, "a password for visitors", build=make_container)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE customers"))
    container = make_container(settings)
    container.start()
    with container.session_factory() as db:
        accounts.create_user(db, "real@example.com", "a password for visitors", container.clock.real_now())
        db.commit()
    with pytest.raises(SystemExit, match="real accounts"):
        load(settings, "a password for visitors", build=make_container)
    engine.dispose()


def test_a_hosts_public_api_role_can_read_nothing(settings, database_url):
    """Supabase grants its `anon` role every new table; the accounts must stay closed all the same."""
    engine = build_engine(database_url)
    with engine.begin() as connection:
        schema = connection.execute(text("SELECT current_schema()")).scalar()
        connection.execute(text("DO $$ BEGIN CREATE ROLE anon; EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL; END $$"))
        connection.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO anon"))
        connection.execute(text(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT ALL ON TABLES TO anon"))
    init_database(engine)
    with engine.connect() as connection:
        for table in (*Base.metadata.tables, "alembic_version"):
            assert not connection.execute(text("SELECT has_table_privilege('anon', :t, 'SELECT, INSERT, UPDATE, DELETE')"), {"t": f"{schema}.{table}"}).scalar(), table
            assert connection.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid = CAST(:t AS regclass)"), {"t": f"{schema}.{table}"}).scalar(), table
    engine.dispose()
