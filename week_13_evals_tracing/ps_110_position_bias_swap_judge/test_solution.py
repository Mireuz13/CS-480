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
    module_name = f"cs480_ps110_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
judge_with_position_swap = mod.judge_with_position_swap
audit_judge_position_bias = mod.audit_judge_position_bias


class MockBiasedJudge:
    def compare(self, question: str, first_answer: str, second_answer: str):
        if "gold" in first_answer and "gold" not in second_answer:
            return "first"
        if "gold" in second_answer and "gold" not in first_answer:
            return "second"
        # Position bias fallback: always picks whatever appears first!
        return "first"


def test_consistent_winner_survives_swap_while_position_bias_becomes_tie() -> None:
    judge = MockBiasedJudge()

    # B clearly has "gold" so A,B -> second (B) and B,A -> first (B) -> consistent B!
    clean = judge_with_position_swap("Q1", "weak response", "gold response", judge)
    assert clean.winner == "B"
    assert clean.consistent is True
    assert clean.position_bias_triggered is False

    # Neither has clear superiority -> judge always chooses slot 1 -> tie & bias flagged!
    biased = judge_with_position_swap("Q2", "mediocre one", "mediocre two", judge)
    assert biased.winner == "tie"
    assert biased.consistent is False
    assert biased.position_bias_triggered is True


def test_audit_telemetry_reports_rates() -> None:
    judge = MockBiasedJudge()
    j1 = judge_with_position_swap("Q1", "gold", "ok", judge)  # A consistent
    j2 = judge_with_position_swap("Q2", "x", "y", judge)      # first bias
    summary = audit_judge_position_bias([j1, j2])
    assert summary.total_pairs == 2
    assert summary.consistency_rate == pytest.approx(0.5)
    assert summary.first_position_bias_rate == pytest.approx(0.5)
    assert (summary.wins_a, summary.wins_b, summary.ties) == (1, 0, 1)

    with pytest.raises(ValueError):
        audit_judge_position_bias([])
