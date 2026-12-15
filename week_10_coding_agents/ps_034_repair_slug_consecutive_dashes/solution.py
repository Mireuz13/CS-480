from __future__ import annotations

import re
import unicodedata


def slugify(text: str, *, max_length: int | None = None) -> str:
    """Convert text to a clean lowercase ASCII slug with single dashes and no edge dashes."""
    if max_length is not None and max_length <= 0:
        raise ValueError("max_length must be positive")
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    # Fold apostrophes cleanly so "What's New" -> "whats-new"
    ascii_text = re.sub(r"['’]", "", ascii_text)
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    if max_length is not None and len(slug) > max_length:
        slug = slug[:max_length].rstrip("-")
    return slug


def unique_slug(title: str, existing_slugs: set[str]) -> str:
    """Generate a collision-free slug against an existing set."""
    base = slugify(title) or "item"
    if base not in existing_slugs:
        return base
    counter = 2
    while f"{base}-{counter}" in existing_slugs:
        counter += 1
    return f"{base}-{counter}"
