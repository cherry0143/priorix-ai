"""Sentence and clause helpers that keep offsets into the source text."""
from __future__ import annotations

import re
from dataclasses import dataclass

_ABBREVIATION = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Rs|No|Inv|Ref|Ltd|Pvt|vs|etc|approx|e\.g|i\.e|a\.m|p\.m)\.$", re.I)
_BOUNDARY = re.compile(r"[.!?]+(?=\s|$)|\n+")


@dataclass(frozen=True)
class Span:
    text: str
    start: int
    end: int


def sentences(text: str) -> list[Span]:
    spans: list[Span] = []
    start = 0
    for match in _BOUNDARY.finditer(text):
        if match.group().startswith(".") and _ABBREVIATION.search(text[start:match.start() + 1]):
            continue
        _append(spans, text, start, match.end())
        start = match.end()
    _append(spans, text, start, len(text))
    return spans


def _append(spans: list[Span], text: str, start: int, end: int) -> None:
    raw = text[start:end]
    stripped = raw.strip()
    if stripped:
        offset = start + raw.index(stripped)
        spans.append(Span(stripped, offset, offset + len(stripped)))


def sentence_at(spans: list[Span], position: int) -> Span | None:
    return next((s for s in spans if s.start <= position < s.end), None)
