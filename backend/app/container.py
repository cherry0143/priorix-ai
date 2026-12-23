"""Creates and owns long-lived services. Models are loaded once, at startup."""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.clock import Clock
from app.core.secret_box import SecretBox
from app.core.model_registry import ModelRegistry
from app.database import build_engine, build_session_factory, init_database
from app.models import ModelMetadata
from app.services.accounts import LoginGuard
from app.services.embedding_service import EmbeddingService
from app.services.entity_extractor import EntityExtractor
from app.services.gmail_service import GmailService
from app.services.pipeline import AnalysisPipeline
from app.services.sign_in_flow import SignInFlow
from app.services.simulation_service import SimulationService
from app.services.workflow_engine import seed_defaults

logger = logging.getLogger("priorix")


class Container:
    def __init__(self, settings: Settings, clock: Clock | None = None, embeddings: EmbeddingService | None = None,
                 extractor: EntityExtractor | None = None):
        self.settings = settings
        self.started = False
        self.clock = clock or Clock()
        self.login_guard = LoginGuard()
        self.secrets = SecretBox(settings.token_key_file, settings.token_key)
        self.sign_in_flow = SignInFlow(self.secrets)
        self.engine = build_engine(settings.database_url)
        self.session_factory = build_session_factory(self.engine)
        self.registry = ModelRegistry(settings.artifacts_dir)
        self.embeddings = embeddings or EmbeddingService(settings.embedding_model, settings.embeddings_offline, settings.artifacts_dir / "embedding")
        self.extractor = extractor or EntityExtractor(settings.default_timezone, settings.spacy_model)
        self.pipeline = AnalysisPipeline(settings, self.clock, self.registry, self.embeddings, self.extractor)
        self.simulation = SimulationService(self.clock, self.pipeline)
        self.gmail = GmailService(self)

    def start(self) -> None:
        init_database(self.engine)
        self.registry.load_all()
        if not self.extractor.ready:
            self.extractor.load()
        if not self.settings.enable_embeddings:
            self.embeddings.error = "Embeddings are disabled by configuration"
        elif not self.embeddings.available:
            self.embeddings.load()
        with self.session_factory() as session:
            seed_defaults(session, self.clock.real_now())
            for model in self.registry.models.values():
                if not session.scalars(select(ModelMetadata).where(ModelMetadata.version == model.version)).first():
                    session.add(ModelMetadata(name=model.name, version=model.version, artifact_sha256=model.metadata["artifact_sha256"],
                                              details=model.metadata, loaded_at=self.clock.real_now()))
            session.commit()
            self.pipeline.index.refresh(session)
        self.started = True

    def session_for(self, owner_id: int) -> Session:
        """A database session that reads and writes only this user's data."""
        session = self.session_factory()
        session.info["owner_id"] = owner_id
        return session

    def stop(self) -> None:
        self.gmail.stop()
        self.engine.dispose()

    def readiness(self) -> dict:
        """Readiness of each component, checked independently."""
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("SELECT count(*) FROM categories")
            database = {"ready": True}
        except Exception:
            logger.exception("Database readiness check failed")
            database = {"ready": False, "error": "Database query failed"}
        models = self.registry.status()
        nlp = {"ready": True, "model": self.settings.spacy_model} if self.extractor.ready else {"ready": False, "error": self.extractor.error}
        embeddings = ({"ready": True, "model": self.settings.embedding_model} if self.embeddings.available
                      else {"ready": False, "error": self.embeddings.error})
        components = {"database": database, "classification_model": models["classifier"], "priority_model": models["priority"],
                      "nlp_model": nlp, "embedding_model": embeddings}
        ready = all(c["ready"] for c in components.values())
        return {"status": "ready" if ready else "degraded" if database["ready"] else "not_ready", "components": components}
