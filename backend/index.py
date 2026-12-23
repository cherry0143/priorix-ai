"""Entry point of the public website's engine on Vercel. On your own computer use `python -m app` instead.

What keeps it safe is fixed here, so a missing environment variable cannot open it up: nobody can create an account
with a password, nobody is administrator, and only an online Postgres database is accepted. Signing in with Google,
which gives a person a private account, works only when all three of its secrets are set.
It is started here and not in a start-up event, because such servers are started and stopped on demand.
"""
import os

from app.config import Settings
from app.container import Container
from app.main import create_app

SITE = "https://priorix-ai-frontend.vercel.app"
google = {name: os.environ.get(f"PRIORIX_{name.upper()}", "").strip() for name in ("google_client_id", "google_client_secret", "token_key")}
if not all(google.values()):
    google = dict.fromkeys(google, "")
settings = Settings(_env_file=None, environment="public", demo_only=True, google_accounts=bool(google["token_key"]), allow_signup=False, local_only=False, embeddings_offline=True,
                    frontend_url=SITE, google_redirect_uri=f"{SITE}/api/v1/gmail/callback", max_request_bytes=4_400_000, max_upload_bytes=4_000_000, max_upload_rows=300,
                    gmail_first_messages=300, **google)
if not settings.database_url.startswith(("postgres://", "postgresql://")):
    raise RuntimeError("Set PRIORIX_DATABASE_URL to the online Postgres database")
container = Container(settings)
container.start()
app = create_app(settings, container)
