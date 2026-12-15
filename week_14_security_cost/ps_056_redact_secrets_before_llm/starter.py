from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RedactionResult:
    """Sanitized payload plus audit count and opaque local-only token vault."""

    sanitized: Any
    secrets_redacted: int
    placeholder_map: dict[str, str]


class SecretRedactor:
    """Deterministic pre-LLM secret scrubber with reversible local-only vault."""

    def redact_text(self, text: str) -> RedactionResult:
        """Scrub secrets from a string before sending it to an LLM API."""
        raise NotImplementedError("Implement regex-based secret redaction with opaque placeholders.")

    def redact_payload(self, payload: Any) -> RedactionResult:
        """Recursively scrub secrets inside nested dicts, lists, tuples, and strings."""
        raise NotImplementedError("Implement recursive payload secret redaction.")

    @staticmethod
    def restore_local(text: str, placeholder_map: dict[str, str]) -> str:
        """Restore redacted secrets ONLY in trusted local execution boundaries."""
        raise NotImplementedError("Implement placeholder reversal for local-only use.")
