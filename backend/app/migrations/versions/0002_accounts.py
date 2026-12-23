"""Accounts, login sessions, and an owner for every email, conversation, upload and simulation.

Data stored before accounts existed goes to a demo account that cannot sign in until a password
is set with `python -m scripts.set_password demo@priorix.local`.
"""
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

DEMO_EMAIL = "demo@priorix.local"
OWNED = ("conversations", "emails", "ingestion_jobs")
NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}  # names the unnamed constraints of 0001 so they can be dropped


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(200), nullable=True),
        sa.Column("is_admin", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "user_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    connection = op.get_bind()
    simulation = connection.execute(sa.text("SELECT base_time, simulated_time FROM simulation_state WHERE id = 1")).first()
    demo = None
    if simulation or any(connection.scalar(sa.text(f"SELECT 1 FROM {table} LIMIT 1")) for table in OWNED):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
        connection.execute(sa.text("INSERT INTO users (email, password_hash, is_admin, created_at) VALUES (:e, NULL, :a, :n)"), {"e": DEMO_EMAIL, "a": False, "n": now})
        demo = connection.scalar(sa.text("SELECT id FROM users WHERE email = :e"), {"e": DEMO_EMAIL})

    sqlite = connection.dialect.name == "sqlite"  # only SQLite has to rebuild a table to change it
    for table in OWNED:
        op.add_column(table, sa.Column("owner_id", sa.Integer(), nullable=True))
        connection.execute(sa.text(f"UPDATE {table} SET owner_id = :o"), {"o": demo})
        with op.batch_alter_table(table, naming_convention=NAMING, recreate="always" if sqlite else "never") as batch:
            batch.alter_column("owner_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(f"fk_{table}_owner", "users", ["owner_id"], ["id"])
            batch.create_index(f"ix_{table}_owner_id", ["owner_id"])
            if table == "emails":  # two people may receive the same message
                for column in ("ingest_key", "message_id"):
                    batch.drop_constraint(f"uq_emails_{column}" if sqlite else f"emails_{column}_key", type_="unique")
                    batch.create_unique_constraint(f"uq_emails_owner_{column}", ["owner_id", column])

    op.drop_table("simulation_state")
    op.create_table(
        "simulation_state",
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("base_time", sa.DateTime(), nullable=False),
        sa.Column("simulated_time", sa.DateTime(), nullable=False),
    )
    if simulation:
        connection.execute(sa.text("INSERT INTO simulation_state VALUES (:o, :b, :s)"), {"o": demo, "b": simulation[0], "s": simulation[1]})
