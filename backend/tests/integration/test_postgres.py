"""Only with PRIORIX_TEST_POSTGRES=postgresql://... The other tests can run on Postgres in the same way."""
import os

import pytest
from fastapi.testclient import TestClient
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text

from app.database import Base, build_engine, init_database
from app.main import create_app
from app.models import GUEST_EMAIL
from app.schemas.email import EmailInput
from app.services import accounts
from app.services.demo_data import check_target, load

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
            assert accounts.check_password(db, GUEST_EMAIL, "a password for visitors").id == 1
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


def test_live_demo_opens_with_one_click_and_returns_to_its_first_state(settings, make_container):
    public = settings.model_copy(update={"demo_only": True, "cron_secret": "a-secret-for-the-schedule"})
    load(public, "a password for visitors", build=make_container)
    first, second = make_container(public), make_container(public)  # two servers on one database
    for container in (first, second):
        container.start()
    with TestClient(create_app(public, first)) as visitor, TestClient(create_app(public, second)) as other:
        for client in (visitor, other):
            assert client.post("/api/v1/demo/enter").json()["user"] == {"id": 1, "email": GUEST_EMAIL, "is_admin": False}
        body = {"sender": "judge@example.com", "subject": "Quokka feeding rota", "body": "Please send the quokka feeding rota.", "received_at": "2026-12-20T10:00:00+05:30"}
        added = visitor.post("/api/v1/emails/analyze", json=body).json()["id"]
        later = other.post("/api/v1/emails/analyze", json={**body, "sender": "b@example.com", "received_at": "2026-12-20T11:00:00+05:30"}).json()["id"]
        assert other.get(f"/api/v1/emails/{later}/similar").json()["items"][0]["email_id"] == added  # one server finds what the other stored
        for wrong in ({}, {"Authorization": "Bearer wrong"}):
            assert visitor.get("/api/v1/demo/reset", headers=wrong).status_code == 403
        assert visitor.get("/api/v1/demo/reset", headers={"Authorization": "Bearer a-secret-for-the-schedule"}).json() == {"emails": 300}
        for client in (visitor, other):
            client.post("/api/v1/demo/enter").raise_for_status()
            assert client.get("/api/v1/emails").json()["total"] == 300
        for _ in range(7):  # wrong guesses do not close the shared account
            assert other.post("/api/v1/auth/login", json={"email": GUEST_EMAIL, "password": "wrong"}).status_code == 401
        assert other.post("/api/v1/auth/login", json={"email": GUEST_EMAIL, "password": "a password for visitors"}).status_code == 200
