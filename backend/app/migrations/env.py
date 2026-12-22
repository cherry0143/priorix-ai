"""Runs migrations on the connection supplied by app.database.init_database, which owns the transaction."""
from alembic import context

from app import models  # noqa: F401  (registers every table)
from app.database import Base

context.configure(connection=context.config.attributes["connection"], target_metadata=Base.metadata, render_as_batch=True)
context.run_migrations()
