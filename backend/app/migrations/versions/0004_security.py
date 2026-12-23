"""Google sign-in, two-step verification and details of signed-in browsers."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("google_sub", sa.String(255), nullable=True))
    op.create_index("ix_users_google_sub", "users", ["google_sub"], unique=True)
    op.add_column("users", sa.Column("totp_secret", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("totp_last_step", sa.Integer(), nullable=True))
    # Connecting Gmail already proved who owns the address.
    op.execute(sa.text("UPDATE users SET email_verified = :yes WHERE id IN (SELECT owner_id FROM gmail_connections)").bindparams(yes=True))
    op.add_column("user_sessions", sa.Column("method", sa.String(20), nullable=False, server_default="password"))
    op.add_column("user_sessions", sa.Column("browser", sa.String(80), nullable=False, server_default="Unknown browser"))
    op.add_column("user_sessions", sa.Column("last_seen_at", sa.DateTime(), nullable=True))
    op.create_table(
        "recovery_codes",
        sa.Column("code_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
    )
    op.create_index("ix_recovery_codes_user_id", "recovery_codes", ["user_id"])
