"""Deterministic keyword baseline (Model A). Also the declared fallback engine when a
trained artifact is unavailable. Keywords were written from the label names alone."""
from __future__ import annotations

import re

VERSION = "keyword-baseline-1"

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Technical Support": ("error", "crash", "bug", "not working", "troubleshoot", "technical", "software", "failure"),
    "Product Support": ("product", "feature", "how to use", "compatibility", "setup", "installation", "manual"),
    "Customer Service": ("customer service", "complaint", "feedback", "experience", "assistance", "account details"),
    "IT Support": ("password", "login", "vpn", "network", "access", "laptop", "security", "server", "printer"),
    "Billing and Payments": ("invoice", "billing", "payment", "charge", "charged", "transaction", "subscription fee"),
    "Returns and Exchanges": ("return", "exchange", "replacement", "defective", "wrong item", "returned"),
    "Service Outages and Maintenance": ("outage", "downtime", "maintenance", "service disruption", "unavailable", "offline"),
    "Sales and Pre-Sales": ("pricing", "quote", "demo", "purchase", "sales", "plans", "proposal"),
    "Human Resources": ("leave", "payroll", "salary", "hr", "recruitment", "employee", "onboarding", "job"),
    "General Inquiry": ("information", "inquiry", "question", "general", "wondering"),
}
PRIORITY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "high": ("urgent", "urgently", "immediately", "asap", "critical", "emergency", "outage", "breach", "severe"),
    "low": ("information", "inquiry", "question", "suggestion", "feedback", "interested", "general", "whenever"),
}
FALLBACK_CATEGORY = "General Inquiry"


def _hits(text: str, keywords: tuple[str, ...]) -> list[str]:
    return [k for k in keywords if re.search(rf"\b{re.escape(k)}\b", text)]


def classify(text: str, allowed: set[str] | None = None) -> tuple[str, list[str]]:
    scored = {c: _hits(text.lower(), k) for c, k in CATEGORY_KEYWORDS.items() if allowed is None or c in allowed}
    best = max(scored, key=lambda c: len(scored[c]), default=FALLBACK_CATEGORY)
    if not scored.get(best):
        return FALLBACK_CATEGORY, []
    return best, scored[best]


def priority(text: str) -> tuple[str, list[str]]:
    hits = {label: _hits(text.lower(), k) for label, k in PRIORITY_KEYWORDS.items()}
    for label in ("high", "low"):
        if hits[label]:
            return label, hits[label]
    return "medium", []


OPERATIONAL_LEVEL = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}


def operational_priority(text: str) -> str:
    """Four-level baseline for the scenario comparison: two or more urgency words = CRITICAL."""
    label, hits = priority(text)
    return "CRITICAL" if label == "high" and len(hits) >= 2 else OPERATIONAL_LEVEL[label]
