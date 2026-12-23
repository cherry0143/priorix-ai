"""Environment-driven application settings (prefix ``PRIORIX_``)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class PriorityWeights(BaseModel):
    """Maximum contribution of each factor. Engineering assumptions, not validated values."""

    ml_urgency: float = Field(25, ge=0, le=100)
    business_impact: float = Field(25, ge=0, le=100)
    deadline: float = Field(20, ge=0, le=100)
    follow_ups: float = Field(15, ge=0, le=100)
    unresolved_duration: float = Field(10, ge=0, le=100)
    escalation: float = Field(5, ge=0, le=100)

    @model_validator(mode="after")
    def _sums_to_100(self) -> "PriorityWeights":
        total = sum(self.model_dump().values())
        if abs(total - 100) > 1e-6:
            raise ValueError(f"Priority weights must sum to 100, got {total}")
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PRIORIX_",
        env_file=BACKEND_ROOT / ".env",
        env_nested_delimiter="__",
        extra="ignore",
    )

    app_name: str = "PRIORIX AI"
    environment: str = "development"
    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000
    # When true, requests whose client address is not loopback are rejected.
    local_only: bool = True

    database_url: str = f"sqlite:///{BACKEND_ROOT / 'priorix.db'}"
    artifacts_dir: Path = BACKEND_ROOT / "artifacts"
    data_dir: Path = BACKEND_ROOT / "data"

    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:5173",
    ]
    # The first account can always be created; this lets other people create their own.
    allow_signup: bool = False
    session_days: int = Field(14, ge=1, le=90)

    # A public demo: nobody can create an account or connect Google, not even the first visitor.
    demo_only: bool = False
    # In a public demo: people may sign in with Google and then get a private account of their own.
    google_accounts: bool = False
    # Vercel sends CRON_SECRET with its scheduled requests.
    cron_secret: str = Field("", validation_alias=AliasChoices("PRIORIX_CRON_SECRET", "CRON_SECRET"))
    # From the Google Cloud console. Gmail can be connected only when both are set.
    google_client_id: str = ""
    google_client_secret: str = ""
    # Must be listed, exactly like this, under the OAuth client's authorized redirect URIs.
    google_redirect_uri: str = "http://localhost:8000/api/v1/gmail/callback"
    # Where the browser returns to afterwards.
    frontend_url: str = "http://localhost:5173"
    # On hosts without a lasting disk the key comes from here instead of the file.
    token_key: str = ""
    token_key_file: Path = BACKEND_ROOT / "gmail-token.key"
    gmail_first_days: int = Field(30, ge=1, le=365)
    gmail_first_messages: int = Field(500, ge=1, le=5000)
    gmail_sync_minutes: float = Field(5, ge=1)

    max_request_bytes: int = 12 * 1024 * 1024
    max_upload_bytes: int = 10 * 1024 * 1024
    max_upload_rows: int = 5000
    max_body_chars: int = 50_000

    default_timezone: str = "Asia/Kolkata"

    spacy_model: str = "en_core_web_sm"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    enable_embeddings: bool = True
    # When true the embedding model is only read from the local cache.
    embeddings_offline: bool = False

    # Classifier probability thresholds and cosine thresholds are different scales and are
    # deliberately configured, and evaluated, separately. When the two classifier values are
    # unset the validation-selected values saved with the model are used.
    classifier_min_probability: float | None = None
    classifier_min_margin: float | None = None
    semantic_category_min_cosine: float = 0.45
    semantic_category_margin: float = 0.05
    # Used only when the trained classifier is below its own threshold. Chosen on validation
    # data (no loss) and development scenarios (clear gain on organisational email).
    semantic_fallback_min_cosine: float = 0.40
    semantic_fallback_margin: float = 0.10
    # Meaning-based incident check; values chosen on the 300 development emails.
    incident_min_similarity: float = 0.35
    incident_min_margin: float = 0.08
    similar_email_min_cosine: float = 0.60
    same_sender_thread_min_cosine: float = 0.72
    near_duplicate_min_cosine: float = 0.97

    thread_window_days: int = 30
    semantic_thread_window_days: int = 7
    default_sla_hours: float = 48

    weights: PriorityWeights = PriorityWeights()

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            value = [v.strip() for v in value.split(",") if v.strip()]
        if "*" in value:
            raise ValueError("Wildcard CORS origins are not allowed; list explicit origins")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
