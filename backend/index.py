"""Entry point of the public live demo on Vercel. On your own computer use `python -m app` instead.

The settings that keep the demo safe are fixed here, so a missing environment variable cannot open it up:
nobody can create an account or connect Google, and only an online Postgres database is accepted.
It is started here and not in a start-up event, because such servers are started and stopped on demand.
"""
from app.config import Settings
from app.container import Container
from app.main import create_app

settings = Settings(_env_file=None, environment="live-demo", demo_only=True, allow_signup=False, local_only=False, embeddings_offline=True, google_client_id="", google_client_secret="",
                    max_request_bytes=4_400_000, max_upload_bytes=4_000_000, max_upload_rows=300)
if not settings.database_url.startswith(("postgres://", "postgresql://")):
    raise RuntimeError("Set PRIORIX_DATABASE_URL to the online Postgres database")
container = Container(settings)
container.start()
app = create_app(settings, container)
