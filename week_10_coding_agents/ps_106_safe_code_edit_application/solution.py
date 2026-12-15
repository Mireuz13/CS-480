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


def _to_lf(text: str) -> tuple[str, str]:
    eol = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n"), eol


def _restore_eol(text: str, eol: str) -> str:
    if eol == "\r\n":
        return text.replace("\n", "\r\n")
    return text


def _rstrip_lines_block(norm_content: str, norm_old: str, norm_new: str, replace_all: bool) -> tuple[str, int] | None:
    content_lines = norm_content.splitlines(keepends=True)
    old_lines = norm_old.splitlines(keepends=False)
    if not old_lines:
        return None
    stripped_content = [line.rstrip("\r\n").rstrip(" \t") for line in content_lines]
    stripped_old = [line.rstrip(" \t") for line in old_lines]
    window = len(stripped_old)

    match_starts: list[int] = []
    idx = 0
    while idx <= len(stripped_content) - window:
        if stripped_content[idx : idx + window] == stripped_old:
            match_starts.append(idx)
            idx += window
        else:
            idx += 1

    if not match_starts:
        return None
    if len(match_starts) > 1 and not replace_all:
        raise EditError(
            f"Ambiguous whitespace-normalized match: found {len(match_starts)} occurrences"
        )

    had_trailing_nl = content_lines[match_starts[-1] + window - 1].endswith("\n") if norm_old.endswith("\n") else False
    replacement_lines = norm_new.splitlines(keepends=True)
    if not replacement_lines and norm_new == "":
        replacement_lines = []
    elif norm_new and not norm_new.endswith("\n") and had_trailing_nl:
        replacement_lines[-1] = replacement_lines[-1] + "\n"

    selected = match_starts if replace_all else [match_starts[0]]
    out_parts: list[str] = []
    cursor = 0
    for start in selected:
        out_parts.extend(content_lines[cursor:start])
        last_line = content_lines[start + window - 1]
        rep = norm_new
        if last_line.endswith("\n") and not norm_old.endswith("\n") and not rep.endswith("\n"):
            rep = rep + "\n"
        out_parts.append(rep)
        cursor = start + window
    out_parts.extend(content_lines[cursor:])
    return "".join(out_parts), len(selected)


def apply_edit(content: str, edit: TextEdit) -> EditOutcome:
    """Apply a single surgical edit ensuring uniqueness and EOL preservation."""
    if not edit.old_text:
        raise EditError("old_text must not be empty")

    norm_content, eol = _to_lf(content)
    norm_old = edit.old_text.replace("\r\n", "\n")
    norm_new = edit.new_text.replace("\r\n", "\n")

    exact_count = norm_content.count(norm_old)
    if exact_count == 1 or (exact_count > 1 and edit.replace_all):
        updated_lf = norm_content.replace(norm_old, norm_new)
        return EditOutcome(
            updated_text=_restore_eol(updated_lf, eol),
            edits_applied=1,
            replacements_made=exact_count,
            used_whitespace_fallback=False,
        )
    if exact_count > 1:
        raise EditError(
            f"Ambiguous old_text: found {exact_count} matches; include more context or set replace_all=True"
        )

    fallback = _rstrip_lines_block(norm_content, norm_old, norm_new, edit.replace_all)
    if fallback is None:
        raise EditError("old_text not found in target content")
    updated_lf, replaced = fallback
    return EditOutcome(
        updated_text=_restore_eol(updated_lf, eol),
        edits_applied=1,
        replacements_made=replaced,
        used_whitespace_fallback=True,
    )


def apply_edits_atomic(path: Path, edits: Sequence[TextEdit]) -> EditOutcome:
    """Apply a sequence of edits atomically to a file (all-or-nothing)."""
    if not path.exists():
        raise FileNotFoundError(path)
    original_text = path.read_bytes().decode("utf-8")
    working = original_text
    total_replacements = 0
    used_fallback = False

    for edit in edits:
        step = apply_edit(working, edit)
        working = step.updated_text
        total_replacements += step.replacements_made
        used_fallback = used_fallback or step.used_whitespace_fallback

    if edits:
        path.write_bytes(working.encode("utf-8"))

    return EditOutcome(
        updated_text=working,
        edits_applied=len(edits),
        replacements_made=total_replacements,
        used_whitespace_fallback=used_fallback,
    )
