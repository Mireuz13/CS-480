from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


class EditError(ValueError):
    """Raised when a surgical text edit is empty, missing, or ambiguous."""


@dataclass(frozen=True, slots=True)
class TextEdit:
    """Surgical search-and-replace instruction."""

    old_text: str
    new_text: str
    replace_all: bool = False


@dataclass(frozen=True, slots=True)
class EditOutcome:
    """Result of applying one or more edits cleanly."""

    updated_text: str
    edits_applied: int
    replacements_made: int
    used_whitespace_fallback: bool


def apply_edit(content: str, edit: TextEdit) -> EditOutcome:
    """Apply a single surgical edit ensuring uniqueness and EOL preservation."""
    raise NotImplementedError("Implement unique-match surgical edit with CRLF preservation.")


def apply_edits_atomic(path: Path, edits: Sequence[TextEdit]) -> EditOutcome:
    """Apply a sequence of edits atomically to a file (all-or-nothing)."""
    raise NotImplementedError("Implement atomic multi-edit transaction on disk.")
