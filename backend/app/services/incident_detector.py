"""Meaning-based detection of severe incidents that match no phrase rule.

Each sentence is compared with short general descriptions of severe and harmless situations.
The score is the best severe similarity minus the best harmless similarity.
"""
from __future__ import annotations

import numpy as np

from app.services.embedding_service import EmbeddingService
from app.services.preprocessing import CleanEmail
from app.services.text_utils import sentences

SEVERE: tuple[tuple[str, str], ...] = (
    ("safety_hazard", "People are in danger and need emergency help now."),
    ("safety_hazard", "Someone is injured, trapped or has trouble breathing."),
    ("safety_hazard", "There is a fire, gas leak or electrical hazard in the building."),
    ("safety_hazard", "Medical equipment for patients has failed."),
    ("security_breach", "An unknown person has logged in to our systems and is using our accounts."),
    ("security_breach", "Confidential customer data has been exposed to outsiders."),
    ("security_breach", "I entered my password on a fake website and my account is being misused."),
    ("security_breach", "Money was transferred from our account without authorisation."),
    ("data_loss", "Important records were deleted and cannot be restored."),
    ("service_outage", "A critical system has failed and nobody can use it."),
    ("service_outage", "Customers cannot log in, order or pay."),
    ("service_outage", "Production has stopped and all workers are idle."),
)
HARMLESS: tuple[str, ...] = (
    "The problem has been fixed and everything works normally again.",
    "Information about planned maintenance or a safety drill.",
    "An invitation to a training course or webinar about security.",
    "An advertisement with a discount offer.",
    "Please send me a document, an invoice or a quotation.",
    "I would like to apply for leave.",
    "One device has a minor fault, please look at it when possible.",
    "I cannot use one feature of the software.",
    "My order arrived damaged, please replace it or refund me.",
    "Please give a new employee access and a laptop.",
    "I am waiting for a reply to my request.",
    "A friendly message to colleagues about food, sports or an event.",
    "We will send you the files soon.",
    "A document must be submitted before a deadline.",
    "Regards and thanks from a colleague.",
    "A payment, refund or salary has not been credited to my account yet.",
    "The bill was due and is still unpaid.",
    "The refund has been credited back to my account.",
    "Somebody should check an account or a record.",
    "No further action is needed.",
)
MIN_WORDS = 4


def candidate_sentences(email: CleanEmail) -> list[str]:
    """Sentences long enough to carry meaning, with neighbours joined for context."""
    parts = [s.text for s in sentences(email.body_new) if len(s.text.split()) >= MIN_WORDS]
    pairs = [f"{a} {b}" for a, b in zip(parts, parts[1:])]
    return [*parts, *pairs][:40]


class IncidentDetector:
    def __init__(self, embeddings: EmbeddingService):
        self.embeddings = embeddings
        self._severe: np.ndarray | None = None
        self._harmless: np.ndarray | None = None

    def detect_many(self, emails: list[CleanEmail]) -> list[dict | None]:
        """Best-scoring sentence per email, or None when embeddings are unavailable or no sentence qualifies."""
        if not self.embeddings.available:
            return [None] * len(emails)
        if self._severe is None:
            self._severe = self.embeddings.encode([text for _, text in SEVERE])
            self._harmless = self.embeddings.encode(list(HARMLESS))
        texts = [candidate_sentences(e) for e in emails]
        flat = [t for group in texts for t in group]
        if not flat:
            return [None] * len(emails)
        vectors = self.embeddings.encode(flat)
        severe, harmless = vectors @ self._severe.T, vectors @ self._harmless.T
        results, position = [], 0
        for group in texts:
            window = slice(position, position + len(group))
            position += len(group)
            if not group:
                results.append(None)
                continue
            similarity, against = severe[window].max(axis=1), harmless[window].max(axis=1)
            best = int((similarity - against).argmax())
            results.append({"kind": SEVERE[int(severe[window][best].argmax())][0], "evidence": group[best], "similarity": round(float(similarity[best]), 4),
                            "margin": round(float(similarity[best] - against[best]), 4)})
        return results
