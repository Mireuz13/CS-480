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
    module_name = f"cs480_ps031_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
AgentTurnOutput = mod.AgentTurnOutput
VerificationResult = mod.VerificationResult
run_ralph_loop = mod.run_ralph_loop


class ScriptedWorkspaceAgent:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def run_iteration(self, fresh_prompt: str, workspace: Path, iteration: int):
        self.prompts.append(fresh_prompt)
        target = workspace / "app.py"
        if iteration == 1:
            # Premature promise while code still buggy
            target.write_text("VALUE = 10\nUNIQUE_SECRET_ITER1 = True\n", encoding="utf-8")
            return AgentTurnOutput(
                summary="Implemented feature and claiming done",
                completion_promise="<PROMISE_DONE>",
            )
        target.write_text("VALUE = 42\n", encoding="utf-8")
        return AgentTurnOutput(summary="Fixed VALUE to 42", completion_promise="<PROMISE_DONE>")


def _verify_app(workspace: Path):
    target = workspace / "app.py"
    if not target.exists():
        return VerificationResult(passed=False, output="app.py missing")
    text = target.read_text(encoding="utf-8")
    if "VALUE = 42" in text:
        return VerificationResult(passed=True, output="pytest: 1 passed")
    return VerificationResult(passed=False, output="AssertionError: expected VALUE == 42")


def test_false_promise_rejected_and_context_stays_fresh(tmp_path: Path) -> None:
    agent = ScriptedWorkspaceAgent()
    outcome = run_ralph_loop(tmp_path, "Set VALUE=42 in app.py", agent, _verify_app, max_iterations=4)

    assert outcome.status == "completed"
    assert outcome.iterations_run == 2
    assert outcome.history[0].promise_seen is True
    assert outcome.history[0].verified is False
    assert outcome.history[1].verified is True
    # Iteration 2 gets disk progress & last error, not raw chat turn bloat
    assert "AssertionError: expected VALUE == 42" in agent.prompts[1]
    assert "ITERATION: 2" in agent.prompts[1]
    assert "ITERATION: 1" not in agent.prompts[1]


def test_max_iterations_reached_when_verifier_never_passes(tmp_path: Path) -> None:
    class FailingAgent:
        def run_iteration(self, fresh_prompt: str, workspace: Path, iteration: int):
            return AgentTurnOutput(summary=f"attempt {iteration}", completion_promise="<PROMISE_DONE>")

    outcome = run_ralph_loop(tmp_path, "Fix impossible bug", FailingAgent(), _verify_app, max_iterations=3)
    assert outcome.status == "max_iterations"
    assert outcome.iterations_run == 3
    assert all(not rec.verified for rec in outcome.history)


def test_require_promise_false_completes_on_pass_only(tmp_path: Path) -> None:
    class QuietAgent:
        def run_iteration(self, fresh_prompt: str, workspace: Path, iteration: int):
            (workspace / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
            return AgentTurnOutput(summary="updated without magic token", completion_promise=None)

    outcome = run_ralph_loop(
        tmp_path,
        "Fix app",
        QuietAgent(),
        _verify_app,
        max_iterations=3,
        require_promise=False,
    )
    assert outcome.status == "completed"
    assert outcome.iterations_run == 1


@pytest.mark.live
def test_live_ralph_runner_requires_api_key() -> None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        pytest.skip("OPENAI_API_KEY not set for live Ralph loop test")
    assert api_key != ""
