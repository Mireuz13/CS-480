from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextStats:
    """Aggregated word, line, sentence, and vocabulary statistics."""

    word_count: int
    line_count: int
    sentence_count: int
    unique_words: int


_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
_ABBREV_RE = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Prof|Sr|Jr|vs|etc|e\.g|i\.e)\.", flags=re.IGNORECASE)
_DECIMAL_DOT_RE = re.compile(r"(?<=\d)\.(?=\d)")


def extract_words(text: str) -> list[str]:
    """Extract normalized word tokens preserving internal hyphens and apostrophes."""
    return _WORD_RE.findall(text)


def word_count(text: str) -> int:
    """Return the number of words in text across lines, tabs, and punctuation."""
    return len(extract_words(text))


def line_count(text: str) -> int:
    """Return total lines in text (0 when empty)."""
    if not text:
        return 0
    return len(text.splitlines())


def sentence_count(text: str) -> int:
    """Count sentences cleanly without splitting decimals, versions, or common abbreviations."""
    if not text.strip():
        return 0
    masked = _DECIMAL_DOT_RE.sub("<DOT>", text)
    masked = _ABBREV_RE.sub(lambda m: m.group(0).replace(".", "<DOT>"), masked)
    parts = [p.strip() for p in re.split(r"[.!?]+", masked) if _WORD_RE.search(p)]
    return len(parts)


def analyze_text(text: str) -> TextStats:
    """Compute TextStats summary for a document."""
    words = extract_words(text)
    return TextStats(
        word_count=len(words),
        line_count=line_count(text),
        sentence_count=sentence_count(text),
        unique_words=len({w.lower() for w in words}),
    )
