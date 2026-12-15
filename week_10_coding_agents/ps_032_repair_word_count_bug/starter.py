from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextStats:
    """Aggregated word, line, sentence, and vocabulary statistics."""

    word_count: int
    line_count: int
    sentence_count: int
    unique_words: int


def extract_words(text: str) -> list[str]:
    """BUGGY STARTER: splits only on ASCII spaces, mishandling newlines/tabs/punctuation."""
    if not text.strip():
        return []
    return [token for token in text.strip().split(" ") if token]


def word_count(text: str) -> int:
    """Return the number of words in text."""
    return len(extract_words(text))


def line_count(text: str) -> int:
    """Return total lines in text (0 when empty)."""
    if not text:
        return 0
    return len(text.splitlines())


def sentence_count(text: str) -> int:
    """BUGGY STARTER: naive split on '.' breaks decimals, ellipses, and '?'/'!' endings."""
    stripped = text.strip()
    if not stripped:
        return 0
    return len([part for part in stripped.split(".") if part.strip()])


def analyze_text(text: str) -> TextStats:
    """Compute TextStats summary for a document."""
    words = extract_words(text)
    return TextStats(
        word_count=len(words),
        line_count=line_count(text),
        sentence_count=sentence_count(text),
        unique_words=len({w.lower() for w in words}),
    )
