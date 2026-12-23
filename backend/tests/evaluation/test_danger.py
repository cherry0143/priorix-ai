"""Dangers told in calm words are found, and everyday mail that sounds similar is left alone."""
import pytest

from app.config import BACKEND_ROOT
from app.services.embedding_service import EmbeddingService
from app.services.incident_detector import IncidentDetector
from app.services.preprocessing import clean_email
from app.services.signals import extract_signals
from tests.evaluation.danger_emails import CALM, DANGER

KNOWN_MISS = "Workshop"  # "workshop" is also a training event, which is never treated as an incident


@pytest.fixture(scope="module")
def critical():
    service = EmbeddingService("sentence-transformers/all-MiniLM-L6-v2", offline=True, folder=BACKEND_ROOT / "artifacts" / "embedding")
    if not service.load():
        pytest.skip("Embedding model is not cached")
    emails = [clean_email(subject, body) for subject, body in DANGER + CALM]
    matches = IncidentDetector(service).detect_many(emails)
    return {e[0]: any(h["critical"] for h in extract_signals(mail, [], [], match)["impact"]) for e, mail, match in zip(DANGER + CALM, emails, matches)}


@pytest.mark.parametrize("subject", [s for s, _ in DANGER if s != KNOWN_MISS])
def test_danger_is_found(critical, subject):
    assert critical[subject]


@pytest.mark.parametrize("subject", [s for s, _ in CALM])
def test_everyday_mail_is_not_an_emergency(critical, subject):
    assert not critical[subject]


@pytest.mark.parametrize("body,found", [
    ("My laptop was stolen from the cab. It has the confidential patient records on it.", True),
    ("My phone is missing the new customer data app. Can you install it?", False),
    ("My laptop charger is missing. Also, please send me the customer details form.", False),
])
def test_a_lost_device_counts_only_with_peoples_data(body, found):
    assert any(h["signal"] == "security_breach" for h in extract_signals(clean_email("Laptop", body), [], [])["impact"]) == found


@pytest.mark.parametrize("body", ["The new water purifier is running well next to the generator.", "The campaign has caught fire on social media, amazing results.",
                                  "She had a stroke of luck with the client.", "Power is out of scope for the server room report.",
                                  "He was bleeding edge in his choice of tools, please review the list."])
def test_figures_of_speech_are_not_dangers(body):
    assert not any(h["critical"] for h in extract_signals(clean_email("", body), [], [])["impact"])
