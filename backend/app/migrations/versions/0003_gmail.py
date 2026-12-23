"""Gmail connections, and a mark on the emails they import."""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "gmail_connections",
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("address", sa.String(320), nullable=False),
        sa.Column("encrypted_token", sa.Text(), nullable=False),
        sa.Column("needs_reconnect", sa.Boolean(), nullable=False),
        sa.Column("connected_at", sa.DateTime(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(300), nullable=True),
    )
    op.add_column("emails", sa.Column("gmail_id", sa.String(40), nullable=True))
    op.create_index("ix_emails_gmail_id", "emails", ["gmail_id"])
