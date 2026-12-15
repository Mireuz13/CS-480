from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps016_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
build_judge_prompt = mod.build_judge_prompt
score_with_judge = mod.score_with_judge


class MockJudge:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def judge(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if "REFERENCE_ANSWER:" in prompt and "correct=42" in prompt:
            return '```json\n{"reasoning": "Matches reference step by step.", "score": 5}\n```'
        return json.dumps({"reasoning": "Unverified calculation", "score": 2})


def test_reference_guided_judge_scores_and_normalizes_properly() -> None:
    judge = MockJudge()
    verdict = score_with_judge(
        "Solve 6 * 7",
        "Answer is correct=42",
        "Correct arithmetic",
        judge,
        reference_answer="42",
        pass_threshold=4,
    )
    assert verdict.score == 5
    assert verdict.normalized_score == pytest.approx(1.0)
    assert verdict.passed is True
    assert verdict.reference_guided is True
    assert "REFERENCE_ANSWER:" in judge.prompts[0]


def test_unreferenced_low_score_and_validation() -> None:
    judge = MockJudge()
    verdict = score_with_judge("Solve 6 * 7", "Guess 11", "Correctness", judge, pass_threshold=4)
    assert verdict.score == 2
    assert verdict.normalized_score == pytest.approx(0.25)
    assert verdict.passed is False
    assert verdict.reference_guided is False

    class BadScoreJudge:
        def judge(self, prompt: str) -> str:
            return '{"reasoning": "bad", "score": 9}'

    with pytest.raises(ValueError):
        score_with_judge("Q", "A", "Rubric", BadScoreJudge())

    with pytest.raises(ValueError):
        score_with_judge("Q", "A", "Rubric", judge, pass_threshold=6)


@pytest.mark.live
def test_live_judge_requires_api_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live judge test")
