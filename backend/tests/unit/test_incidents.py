"""Meaning-based incident check. Uses the real embedding model when it is cached."""
import pytest

from app.config import BACKEND_ROOT
from app.services.embedding_service import EmbeddingService
from app.services.incident_detector import IncidentDetector
from app.services.preprocessing import clean_email
from app.services.signals import extract_signals, incident_signal

MATCH = {"kind": "safety_hazard", "evidence": "A person is trapped and hurt.", "similarity": 0.6, "margin": 0.3}


def test_a_match_becomes_a_critical_signal_with_its_sentence():
    signal = incident_signal(MATCH, [], False, 0.35, 0.08)
    assert signal["critical"] and signal["evidence"] == MATCH["evidence"] and signal["method"] == "semantic"


@pytest.mark.parametrize("change,promotional", [({"similarity": 0.3}, False), ({"margin": 0.05}, False), ({}, True),
                                                ({"evidence": "The outage has been resolved."}, False), ({"evidence": "Join the webinar on data breaches."}, False)])
def test_weak_promotional_resolved_and_informational_matches_are_ignored(change, promotional):
    assert incident_signal({**MATCH, **change}, [], promotional, 0.35, 0.08) is None


def test_resolved_email_is_not_critical_even_if_a_sentence_matches():
    email = clean_email("Lift", "A person was trapped and hurt. The issue has been resolved.")
    assert extract_signals(email, [], [], MATCH)["impact"] == []


def test_unavailable_embeddings_give_no_match():
    assert IncidentDetector(EmbeddingService("missing")).detect_many([clean_email("a", "b c d e f")]) == [None]


@pytest.fixture(scope="module")
def detector():
    service = EmbeddingService("sentence-transformers/all-MiniLM-L6-v2", offline=True, folder=BACKEND_ROOT / "artifacts" / "embedding")
    if not service.load():
        pytest.skip("Embedding model is not cached")
    return IncidentDetector(service)


@pytest.mark.parametrize("text,severe", [
    ("A cleaner fell from the ladder and is bleeding heavily.", True), ("A stranger is reading our mailboxes with a manager's login.", True),
    ("Please send me the minutes of the last meeting.", False), ("The team dinner has moved to eight in the evening.", False),
])
def test_real_model_separates_severe_from_harmless(detector, text, severe):
    match = detector.detect_many([clean_email("", text)])[0]
    assert (match["similarity"] >= 0.35 and match["margin"] >= 0.08) == severe
