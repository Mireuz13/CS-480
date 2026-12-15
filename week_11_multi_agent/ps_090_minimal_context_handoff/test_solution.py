from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps090_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ChatTurn = mod.ChatTurn
redact_sensitive_tokens = mod.redact_sensitive_tokens
extract_critical_ids = mod.extract_critical_ids
build_minimal_handoff = mod.build_minimal_handoff


def test_minimal_handoff_strips_noise_redacts_secrets_and_keeps_ids() -> None:
    turns = [
        ChatTurn("user", "Hello!", tags=("greeting",)),
        ChatTurn("assistant", "Hi there, how is the weather today?", tags=("chitchat",)),
        ChatTurn(
            "user",
            "My billing email alice@acme.io got charged twice on INV-404 and TX-9001. Key sk-live-abcdef1234",
            tags=("billing",),
        ),
        ChatTurn("user", "Also my dark mode button looks slightly blue", tags=("ui",)),
        ChatTurn(
            "assistant",
            "Verified duplicate charge on INV-404 using Bearer tok_secret_987654321",
            tags=("billing",),
        ),
    ]
    brief = build_minimal_handoff(turns, "billing", token_budget=35)
    joined = "\n".join(brief.summary_lines)
    assert "alice@acme.io" not in joined
    assert "sk-live-abcdef1234" not in joined
    assert "tok_secret_987654321" not in joined
    assert "weather" not in joined
    assert "dark mode" not in joined
    assert brief.redacted_count == 3
    assert brief.preserved_ids == ["INV-404", "TX-9001"]
    assert brief.estimated_tokens <= 35


def test_helpers_and_budget_validation() -> None:
    cleaned, count = redact_sensitive_tokens("Contact bob@co.uk with sk-proj-99998888")
    assert count == 2
    assert "bob@co.uk" not in cleaned and "sk-proj" not in cleaned
    assert extract_critical_ids("Check ORD-12, INV-99, and ORD-12") == ["ORD-12", "INV-99"]

    with pytest.raises(ValueError):
        build_minimal_handoff([], "billing", token_budget=0)
