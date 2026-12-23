"""End-to-end analysis of an email and point-in-time priority recalculation."""
from __future__ import annotations

import hashlib
import logging
import re
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.clock import Clock
from app.core.exceptions import InvalidInputError
from app.core.model_registry import ModelRegistry
from app.models import Category, Conversation, Email, ExtractedEntity, Prediction, PriorityHistory
from app.repositories import conversation_repository as conversations
from app.schemas.email import EmailInput
from app.services import workflow_engine
from app.services.action_extractor import RequestedAction, extract_actions
from app.services.classifier import CategoryClassifier
from app.services.conversation_service import ConversationService, build_context, case_status
from app.services.embedding_service import EmbeddingService, text_key
from app.services.entity_extractor import EntityExtractor, reference_ids
from app.services.incident_detector import IncidentDetector
from app.services.linear_explain import contributions
from app.services.preprocessing import CleanEmail, clean_email, content_hash, normalize_subject
from app.services.priority_classifier import PriorityClassifier
from app.services.priority_engine import PriorityEngine, PriorityResult
from app.services.signals import extract_signals
from app.services.similarity_service import SimilarityIndex

logger = logging.getLogger("priorix.pipeline")


@dataclass
class Prepared:
    source: EmailInput
    clean: CleanEmail
    category_probabilities: dict[str, float] | None
    priority_probabilities: dict[str, float] | None
    vector: np.ndarray | None
    incident: dict | None


@dataclass
class Recalculated:
    email: Email
    prediction: Prediction
    result: PriorityResult


def ingest_key(source: EmailInput) -> str:
    if source.message_id:
        return "mid_" + hashlib.sha256(source.message_id.encode()).hexdigest()
    raw = "\x1f".join([source.sender, source.received_at.isoformat(), source.subject, source.body])
    return "msg_" + hashlib.sha256(raw.encode()).hexdigest()


def embedding_text(clean: CleanEmail) -> str:
    return re.sub(r"\s+", " ", clean.analysis_text).strip()


class AnalysisPipeline:
    def __init__(self, settings: Settings, clock: Clock, registry: ModelRegistry, embeddings: EmbeddingService, extractor: EntityExtractor):
        self.settings, self.clock, self.registry = settings, clock, registry
        self.embeddings, self.extractor = embeddings, extractor
        self.index = SimilarityIndex(settings.embedding_model)
        self.classifier = CategoryClassifier(settings, registry, embeddings)
        self.priority_model = PriorityClassifier(registry)
        self.engine = PriorityEngine(settings.weights)
        self.incidents = IncidentDetector(embeddings)
        self.conversations = ConversationService(settings)
        # SQLite allows one writer; matching must also see every earlier message of a batch.
        self.write_lock = threading.RLock()

    # ------------------------------------------------------------------ preparation
    def prepare(self, session: Session, sources: list[EmailInput]) -> list[Prepared]:
        """Batch the expensive, order-independent work: ML inference and embeddings."""
        for source in sources:
            if len(source.body) > self.settings.max_body_chars:
                raise InvalidInputError(f"Email body exceeds {self.settings.max_body_chars} characters")
        clean = [clean_email(s.subject, s.body) for s in sources]
        texts = [c.model_text for c in clean]
        categories = self.classifier.predict_probabilities(texts) or [None] * len(texts)
        priorities = self.priority_model.predict(texts)
        vectors = self.embeddings.encode_cached(session, [embedding_text(c) for c in clean]) or [None] * len(texts)
        return [Prepared(*row) for row in zip(sources, clean, categories, priorities, vectors, self.incidents.detect_many(clean))]

    def existing(self, session: Session, source: EmailInput) -> Email | None:
        return session.scalars(select(Email).where(Email.ingest_key == ingest_key(source))).first()

    # ------------------------------------------------------------------ analysis
    def process(self, session: Session, item: Prepared) -> Email:
        """Analyse and add one email. The caller commits or rolls back."""
        source, clean = item.source, item.clean
        now, as_of = self.clock.real_now(), source.received_at
        entities = self.extractor.extract(clean, as_of)
        actions = extract_actions(clean)
        signals = extract_signals(clean, entities, [a.action_type for a in actions], item.incident,
                                  (self.settings.incident_min_similarity, self.settings.incident_min_margin))

        email = Email(
            ingest_key=ingest_key(source), message_id=source.message_id, in_reply_to=source.in_reply_to, references=source.references,
            sender=source.sender, recipients=source.recipients, subject=clean.subject, normalized_subject=normalize_subject(source.subject),
            body=source.body, body_text=clean.body, content_hash=content_hash(source.subject, clean.body_new),
            text_hash=text_key(embedding_text(clean)), received_at=as_of, ingested_at=now, is_auto_reply=clean.is_auto_reply,
            reference_ids=reference_ids(entities),
        )
        if item.vector is not None and session.bind.dialect.name != "sqlite":
            self.index.refresh(session)  # other servers may share this database
        similar = [] if item.vector is None else self.index.search(
            session.info["owner_id"], item.vector, as_of, None, min(self.settings.similar_email_min_cosine, self.settings.same_sender_thread_min_cosine), limit=20)
        amounts = {e.normalized_value for e in entities if e.entity_type == "MONETARY_AMOUNT"}
        with session.no_autoflush:
            duplicate = self.conversations.find_duplicate(session, email, similar, amounts, signals["context_dependent"])
            match = self.conversations.match(session, email, similar, signals["context_dependent"])
            category = self.classifier.decide(session, clean.model_text, item.category_probabilities, item.vector)
        if duplicate:
            email.duplicate_of_id = duplicate[0].id
        self.conversations.assign(session, email, match)
        session.add(email)
        session.flush()
        self.conversations.record_events(session, email, signals)
        session.add_all(ExtractedEntity(email_id=email.id, **e.as_dict()) for e in entities)

        case = conversations.load_cases(session, [email.conversation_id])[email.conversation_id]
        context = build_context(case, as_of, email.id)
        sla = category.category.sla_hours if category.category else self.settings.default_sla_hours
        result = self.engine.evaluate(signals, item.priority_probabilities, context, as_of, sla)

        reasons = [*category.review_reasons, *result.review_reasons]
        if match.ambiguous:
            reasons.append("Sender has several open conversations: check the thread assignment")
        if self.registry.get("priority") is None:
            reasons.append("Priority model unavailable: score uses rules only")
        if email.is_auto_reply:
            reasons = []
        prediction = self._prediction(email, category, item, result, signals, actions, reasons, duplicate, now)
        session.add(prediction)
        session.flush()
        self._store_priority(session, email, prediction, result, "initial_prediction", now)
        email.current_category, email.current_department = prediction.category, prediction.department
        email.needs_review = prediction.needs_review
        workflow_engine.recommend(session, email, category.category, actions, signals, now)
        return email

    def _prediction(self, email: Email, category, item: Prepared, result: PriorityResult, signals: dict, actions: list[RequestedAction],
                    reasons: list[str], duplicate, now: datetime) -> Prediction:
        details = category.details()
        classifier, priority = self.registry.get("classifier"), self.registry.get("priority")
        original = item.clean.analysis_text
        details["model_evidence"] = (contributions(classifier, item.clean.model_text, original, category.category.name)
                                     if category.engine == "trained_classifier" and category.category else [])
        probabilities = item.priority_probabilities
        label = max(probabilities, key=probabilities.get) if probabilities else None
        return Prediction(
            email_id=email.id, created_at=now, as_of=email.received_at,
            category=category.category.name if category.category else None, category_engine=category.engine, category_details=details,
            department=category.category.default_department if category.category else None,
            ml_priority_label=label,
            ml_priority_details={"probabilities": probabilities,
                                 "model_evidence": contributions(priority, item.clean.model_text, original, label) if label else []},
            priority_level=result.level, priority_score=result.score, priority_details=result.as_dict(),
            signals={**signals, "actions": [a.as_dict() for a in actions], "duplicate_reason": duplicate[1] if duplicate else None},
            needs_review=bool(reasons), review_reasons=reasons,
            classifier_version=category.model_version, priority_model_version=priority.version if priority else None,
        )

    @staticmethod
    def _store_priority(session: Session, email: Email, prediction: Prediction, result: PriorityResult, reason: str, now: datetime) -> None:
        session.add(PriorityHistory(
            email_id=email.id, prediction_id=prediction.id, score=result.score, level=result.level,
            factors={k: v["points"] for k, v in result.factors.items()}, reason=reason,
            calculated_for=datetime.fromisoformat(result.as_of), created_at=now))
        email.current_score, email.current_level = result.score, result.level
        session.flush()

    # ------------------------------------------------------------------ ingestion
    def ingest(self, session: Session, sources: list[EmailInput], on_progress=None, gmail_ids: dict[str, str] | None = None) -> tuple[list[Email], int, list[dict]]:
        """Process a batch in chronological order. Each email is its own transaction."""
        created, skipped, errors = [], 0, []
        ordered = sorted(enumerate(sources), key=lambda pair: pair[1].received_at)
        for start in range(0, len(ordered), 32):
            chunk = ordered[start:start + 32]
            with self.write_lock:
                fresh = []
                for position, source in chunk:
                    if self.existing(session, source):
                        skipped += 1
                    else:
                        fresh.append((position, source))
                prepared = self.prepare(session, [s for _, s in fresh]) if fresh else []
                session.commit()
                for (position, source), item in zip(fresh, prepared):
                    try:
                        if self.existing(session, source):  # repeated inside the same file
                            skipped += 1
                            continue
                        email = self.process(session, item)
                        email.gmail_id = (gmail_ids or {}).get(email.ingest_key)
                        session.commit()
                        created.append(email)
                    except Exception as exc:  # one bad record must not lose the rest of the batch
                        session.rollback()
                        logger.exception("Record %d could not be processed", position + 1)
                        errors.append({"record": position + 1, "error": "processing_failed", "type": exc.__class__.__name__})
                    else:
                        self.index.refresh(session)
            if on_progress:
                on_progress(min(start + 32, len(ordered)), len(created), skipped, errors)
        return created, skipped, errors

    def analyze(self, session: Session, source: EmailInput) -> tuple[Email, bool, float]:
        """Store and analyse one email. Returns (email, was_created, milliseconds)."""
        started = time.perf_counter()
        with self.write_lock:
            if found := self.existing(session, source):
                return found, False, (time.perf_counter() - started) * 1000
            email = self.process(session, self.prepare(session, [source])[0])
            session.commit()
            self.index.refresh(session)
        return email, True, (time.perf_counter() - started) * 1000

    # ------------------------------------------------------------------ recalculation
    def score_at(self, session: Session, email: Email, prediction: Prediction, as_of: datetime, disabled: Iterable[str] = ()) -> PriorityResult:
        """Priority of one email at any moment, using stored evidence only (no NLP or ML runs)."""
        case = conversations.load_cases(session, [email.conversation_id])[email.conversation_id]
        return self.engine.evaluate(prediction.signals, prediction.ml_priority_details["probabilities"],
                                    build_context(case, as_of, email.id), as_of, self._sla(session).get(prediction.category, self.settings.default_sla_hours),
                                    frozenset(disabled))

    @staticmethod
    def _sla(session: Session) -> dict[str, float]:
        return dict(session.execute(select(Category.name, Category.sla_hours)).all())

    def recalculate(self, session: Session, moments: list[datetime], conversation_ids: list[int] | None = None,
                    include_resolved: bool = False) -> list[list[Recalculated]]:
        """Re-score each open case at every moment.

        A case is represented by its latest actionable customer message as of the last moment.
        Returns one list per moment, aligned by position.
        """
        ids = conversation_ids if conversation_ids is not None else list(session.scalars(select(Conversation.id)))
        cases, sla, last = conversations.load_cases(session, ids), self._sla(session), max(moments)
        chosen: dict[int, int] = {}
        for case in cases.values():
            if case_status(case.events, last)[0] == "RESOLVED" and not include_resolved:
                continue
            visible = [m for m in case.messages if m.received_at <= last]
            candidates = [m for m in visible if m.sender == visible[0].sender and not m.is_auto_reply and not m.is_duplicate
                          and m.signals and not m.signals["promotional"]]
            if candidates:
                chosen[candidates[-1].id] = case.conversation_id
        emails: dict[int, Email] = {}
        predictions: dict[int, Prediction] = {}
        wanted = list(chosen)
        for i in range(0, len(wanted), 500):
            part = wanted[i:i + 500]
            emails |= {e.id: e for e in session.scalars(select(Email).where(Email.id.in_(part)))}
            for p in session.scalars(select(Prediction).where(Prediction.email_id.in_(part)).order_by(Prediction.id)):
                predictions[p.email_id] = p
        output: list[list[Recalculated]] = []
        for moment in moments:
            output.append([
                Recalculated(emails[i], predictions[i], self.engine.evaluate(
                    predictions[i].signals, predictions[i].ml_priority_details["probabilities"],
                    build_context(cases[c], max(moment, emails[i].received_at), i), max(moment, emails[i].received_at),
                    sla.get(predictions[i].category, self.settings.default_sla_hours)))
                for i, c in chosen.items()])
        return output

    def refresh_priorities(self, session: Session, reason: str, conversation_ids: list[int] | None = None) -> list[dict]:
        """Persist real-time priorities. Never called with simulated time."""
        now = self.clock.real_now()
        changes = []
        for item in self.recalculate(session, [now], conversation_ids, include_resolved=conversation_ids is not None)[0]:
            before = (item.email.current_score, item.email.current_level)
            if before != (item.result.score, item.result.level):
                self._store_priority(session, item.email, item.prediction, item.result, reason, now)
                changes.append({"email_id": item.email.id, "before": {"score": before[0], "level": before[1]},
                                "after": {"score": item.result.score, "level": item.result.level}})
        return changes


__all__ = ["AnalysisPipeline", "Prepared", "ingest_key"]
