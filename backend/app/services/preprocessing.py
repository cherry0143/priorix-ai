"""Deterministic, stateless text preprocessing shared by training and inference.

Nothing here is learned from data, so using it before a train/test split cannot leak.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass

from bs4 import BeautifulSoup

# The ONLY dataset columns that may become model input.
MODEL_INPUT_FEATURES: tuple[str, ...] = ("subject", "body")

_HTML_HINT = re.compile(
    r"<(?:html|body|div|p|br|table|span|a|b|i|ul|ol|li|h[1-6]|strong|em|blockquote|head|style|script)\b[^>]*>",
    re.I,
)
_SUBJECT_PREFIX = re.compile(r"^\s*(?:(?:re|fw|fwd|aw)\s*(?:\[\d+\])?\s*:\s*)+", re.I)
_PLACEHOLDER = re.compile(r"<[a-z][a-z _\-]{1,30}>|\{\{?[a-z_ ]+\}?\}|\[[a-z][a-z _\-]{1,30}\]", re.I)
_URL = re.compile(r"https?://\S+|www\.\S+", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_ZERO_WIDTH = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")

_QUOTE_HEADERS = [
    re.compile(r"^On .{5,200}wrote:\s*$", re.I | re.M),
    re.compile(r"^-{2,}\s*(?:Original Message|Forwarded message)\s*-{2,}.*$", re.I | re.M),
    re.compile(r"^From: .+\n(?:Sent|Date): .+$", re.I | re.M),
]
_QUOTE_LINE = re.compile(r"^[ \t]*>.*$", re.M)

_AUTO_REPLY = re.compile(
    r"\b(?:out of (?:the )?office|automatic reply|auto[- ]?reply|autoreply|on (?:annual )?leave until|"
    r"this is an automated (?:response|message|reply)|do not reply to this (?:email|message)|"
    r"delivery status notification|undeliverable)\b",
    re.I,
)


def html_to_text(value: str) -> str:
    """Convert HTML to text; plain text (including literal ``<name>``) is left alone."""
    if not _HTML_HINT.search(value):
        return value
    soup = BeautifulSoup(value, "html.parser")
    for tag in soup(["script", "style", "head"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for block in soup.find_all(["p", "div", "li", "tr", "h1", "h2", "h3", "h4", "blockquote"]):
        if block.name == "blockquote":
            quoted = "\n".join("> " + line for line in block.get_text().splitlines() if line.strip())
            block.replace_with("\n" + quoted + "\n")
        else:
            block.append("\n")
    return re.sub(r"\n{3,}", "\n\n", soup.get_text()).strip()


def to_plain_text(value: str | None) -> str:
    """Canonical text of a field. All reported offsets refer to this text."""
    if not value:
        return ""
    text = html_to_text(str(value))
    # The public dataset contains the two-character sequence backslash-n for newlines.
    text = text.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    text = _ZERO_WIDTH.sub("", text).replace("\u00a0", " ")
    return unicodedata.normalize("NFC", text).strip()


def mask_quoted(text: str) -> str:
    """Blank out quoted history with spaces so offsets in the new text stay valid."""
    cut = min((m.start() for p in _QUOTE_HEADERS for m in [p.search(text)] if m), default=len(text))

    def blank(fragment: str) -> str:
        return re.sub(r"[^\n]", " ", fragment)

    text = text[:cut] + blank(text[cut:])
    return _QUOTE_LINE.sub(lambda m: blank(m.group()), text)


def normalize_subject(subject: str | None) -> str:
    text = _SUBJECT_PREFIX.sub("", to_plain_text(subject))
    return re.sub(r"\s+", " ", text).strip().lower()[:500]


def is_auto_reply(subject: str, body: str) -> bool:
    return bool(_AUTO_REPLY.search(f"{subject}\n{body[:600]}"))


def build_model_text(subject: str | None, body: str | None) -> str:
    """The single feature-construction function for both classifiers.

    The signature is the feature allowlist: labels or metadata cannot be passed in.
    """
    subject_text = _SUBJECT_PREFIX.sub("", to_plain_text(subject))
    text = f"{subject_text}\n{mask_quoted(to_plain_text(body))}"
    for pattern in (_URL, _EMAIL, _PLACEHOLDER):
        text = pattern.sub(" ", text)
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def normalize_for_duplicates(subject: str | None, body: str | None) -> str:
    text = unicodedata.normalize("NFKC", f"{to_plain_text(subject)} {to_plain_text(body)}").lower()
    return re.sub(r"[\W_]+", " ", text).strip()


def content_hash(subject: str | None, body: str | None) -> str:
    return hashlib.sha256(normalize_for_duplicates(subject, body).encode()).hexdigest()


@dataclass(frozen=True)
class CleanEmail:
    """Text views of one message used by every downstream analyser."""

    subject: str
    body: str  # plain text including quoted history
    body_new: str  # same length as `body`, quoted history blanked out
    model_text: str
    is_auto_reply: bool

    @property
    def analysis_text(self) -> str:
        return f"{self.subject}\n{self.body_new}"

    def locate(self, start: int, end: int) -> tuple[str, int, int]:
        """Map offsets in `analysis_text` back to (field, start, end)."""
        boundary = len(self.subject) + 1
        if start < boundary:
            return "subject", start, min(end, len(self.subject))
        return "body", start - boundary, end - boundary


def clean_email(subject: str | None, body: str | None) -> CleanEmail:
    # A subject is a header: always a single line.
    subject_text = re.sub(r"\s+", " ", to_plain_text(subject))
    body_text = to_plain_text(body)
    return CleanEmail(
        subject=subject_text,
        body=body_text,
        body_new=mask_quoted(body_text),
        model_text=build_model_text(subject, body),
        is_auto_reply=is_auto_reply(subject_text, body_text),
    )
