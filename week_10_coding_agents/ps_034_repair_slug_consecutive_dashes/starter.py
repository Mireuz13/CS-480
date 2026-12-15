from __future__ import annotations

import re


def slugify(text: str, *, max_length: int | None = None) -> str:
    """BUGGY STARTER: emits consecutive dashes '--', leading/trailing dashes, and breaks accents."""
    lowered = text.strip().lower()
    raw = re.sub(r"[^a-z0-9]", "-", lowered)
    if max_length is not None and max_length > 0:
        return raw[:max_length]
    return raw


def unique_slug(title: str, existing_slugs: set[str]) -> str:
    """Generate a collision-free slug against an existing set."""
    base = slugify(title) or "item"
    if base not in existing_slugs:
        return base
    counter = 2
    while f"{base}-{counter}" in existing_slugs:
        counter += 1
    return f"{base}-{counter}"
