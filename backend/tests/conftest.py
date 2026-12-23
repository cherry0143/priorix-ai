"""Shared fixtures. Models used here are trained on the synthetic fixture, in a temporary directory."""
from __future__ import annotations

import os
import re
import uuid
import zlib
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.deps import SESSION_COOKIE
from app.config import Settings
from app.container import Container
from app.core.clock import Clock
from app.main import create_app
from app.schemas.email import EmailInput
from app.services import accounts
from app.services.embedding_service import EmbeddingService
from app.services.entity_extractor import EntityExtractor

IST = ZoneInfo("Asia/Kolkata")
MONDAY = datetime(2026, 12, 14, 10, 0, tzinfo=IST)


class BagOfWordsEmbeddings(EmbeddingService):
    """Deterministic, offline stand-in: similar wording gives a high cosine."""

    def __init__(self):
        super().__init__("test-bag-of-words")
        self._model = object()

    def load(self) -> bool:
        return True

    def encode(self, texts):
        vectors = np.zeros((len(texts), 512), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in re.findall(r"\w+", text.lower()):
                vectors[row, zlib.crc32(word.encode()) % 512] += 1
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


@pytest.fixture(scope="session")
def fixture_run(tmp_path_factory):
    """Run the real preprocessing, split, training and evaluation code on the fixture dataset."""
    base = tmp_path_factory.mktemp("fixture_run")
    os.environ["PRIORIX_FIXTURE_DIR"] = str(base)
    from app.core.model_registry import ModelRegistry
    from training import evaluate, preprocess, split_dataset
    from training.modeling import train_model

    preprocess.run("fixture", use_semantic=False)
    split_dataset.run("fixture")
    config = [{"algorithm": "logistic_regression", "C": 4.0}]
    train_model("classifier", "queue", [*config, {"algorithm": "linear_svc", "C": 0.4}], "fixture")
    train_model("priority", "priority", config, "fixture")
    registry = ModelRegistry(base / "artifacts")
    registry.load_all()
    evaluate.write_public(base / "artifacts" / "metrics", "fixture", registry)
    yield base
    os.environ.pop("PRIORIX_FIXTURE_DIR", None)


@pytest.fixture(scope="session")
def extractor():
    service = EntityExtractor("Asia/Kolkata", "en_core_web_sm")
    service.load()
    return service


@pytest.fixture
def database_url(tmp_path):
    """SQLite by default. With PRIORIX_TEST_POSTGRES set, an empty schema of that server for each test."""
    server = os.environ.get("PRIORIX_TEST_POSTGRES")
    if not server:
        yield f"sqlite:///{tmp_path / 'test.db'}"
        return
    import psycopg

    schema = f"t_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(server, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        yield f"{server}{'&' if '?' in server else '?'}options=-csearch_path%3D{schema}"
        admin.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def settings(tmp_path, database_url, fixture_run):
    return Settings(_env_file=None, database_url=database_url, artifacts_dir=fixture_run / "artifacts",
                    embedding_model="test-bag-of-words", local_only=False, log_level="CRITICAL", token_key_file=tmp_path / "gmail.key")


@pytest.fixture
def make_container(extractor):
    created = []

    def build(settings, **overrides):
        container = Container(settings, **{"embeddings": BagOfWordsEmbeddings(), "extractor": extractor, **overrides})
        created.append(container)
        return container

    yield build
    for container in created:
        container.stop()


@pytest.fixture
def container(settings, make_container):
    built = make_container(settings, clock=Clock(lambda: datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc)))
    built.start()
    return built


def cookie_for(container, email="owner@example.com", is_admin=True) -> dict:
    """A signed-in browser, without the deliberately slow password hashing."""
    with container.session_factory() as db:
        user = accounts.find_user(db, email) or accounts.create_user(db, email, None, container.clock.real_now(), is_admin)
        token = accounts.sign_in(db, user, container.clock.real_now(), timedelta(days=1))
        db.commit()
    return {SESSION_COOKIE: token}


@pytest.fixture
def anonymous(settings, container):
    with TestClient(create_app(settings, container)) as test_client:
        yield test_client


@pytest.fixture
def client(settings, container):
    with TestClient(create_app(settings, container), cookies=cookie_for(container)) as test_client:
        yield test_client


@pytest.fixture
def session(container):
    cookie_for(container)
    with container.session_factory() as db:
        owner = accounts.find_user(db, "owner@example.com")
    with container.session_for(owner.id) as db:
        yield db


@pytest.fixture
def send(container, session):
    """Analyse one email; `hours` is the offset from Monday 14 December 2026, 10:00 IST."""

    def _send(body, subject="", hours=0.0, sender="asha.rao@example.com", recipients=("support@example.com",), **extra):
        source = EmailInput(sender=sender, recipients=list(recipients), subject=subject, body=body, received_at=MONDAY + timedelta(hours=hours), **extra)
        return container.pipeline.analyze(session, source)[0]

    return _send
