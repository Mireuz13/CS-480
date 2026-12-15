"""Tests for #104 — Self-Healing Actionable Tool Error Messages."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_104_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
redact_sensitive_details = mod.redact_sensitive_details
format_actionable_tool_error = mod.format_actionable_tool_error


def test_redacts_dsn_secrets_bearer_tokens_and_server_paths() -> None:
    leaked = (
        "Query failed in /srv/support/db_pool.py using "
        "postgresql://admin:s3cr3t@10.0.0.5:5432/prod and "
        "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig key sk-live-secret999"
    )
    err = format_actionable_tool_error("validation_error", leaked, field="customer_id")
    assert "s3cr3t" not in err.message
    assert "/srv/support/db_pool.py" not in err.message
    assert "eyJhbGciOiJIUzI1NiJ9" not in err.message
    assert "sk-live-secret999" not in err.message
    assert "10.0.0.5" not in redact_sensitive_details(leaked)


def test_slide5_pair_recoverable_format_vs_non_retryable_permission() -> None:
    """Slide 5 sanity check: TKT format error is retryable with hint; readonly permission error is retryable=False."""
    fmt_err = format_actionable_tool_error(
        "invalid_format",
        "Ticket ID '123' rejected.",
        field="ticket_id",
        expected_format="TKT-XXXXXX (e.g. TKT-004120)",
    )
    assert fmt_err.retryable is True
    assert fmt_err.field == "ticket_id"
    assert fmt_err.expected_format == "TKT-XXXXXX (e.g. TKT-004120)"
    assert "ticket_id" in fmt_err.recovery_hint

    perm_err = format_actionable_tool_error(
        "permission_denied",
        "Role 'readonly' cannot close TKT-004120.",
        field="ticket_id",
    )
    assert perm_err.retryable is False
    assert "do not retry" in perm_err.recovery_hint.lower()


def test_bounds_massive_suggestions_and_allowed_values() -> None:
    huge_ids = [f"CUST-{i:04d}" for i in range(500)]
    err = format_actionable_tool_error(
        "not_found",
        "Customer not found",
        field="customer_id",
        suggestions=huge_ids,
        allowed_values=huge_ids,
        max_suggestions=3,
    )
    assert len(err.suggestions) == 3
    assert len(err.allowed_values) == 3
    assert len(err.message) < 300


@pytest.mark.live
def test_live_error_formatting_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live error narrator test")
    assert True
