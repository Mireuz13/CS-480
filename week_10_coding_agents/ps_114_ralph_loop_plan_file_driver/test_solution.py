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
    module_name = f"cs480_ps114_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
VerificationOutcome = mod.VerificationOutcome
parse_plan_tasks = mod.parse_plan_tasks
mark_task_completed_in_markdown = mod.mark_task_completed_in_markdown
drive_plan_file = mod.drive_plan_file


PLAN_FIXTURE = """# Migration Plan
Human note: do not alter this comment.

```markdown
- [ ] example task inside code block must be ignored
```

- [x] Already done step
- [ ] Create schema module
  - [ ] Add migration script
- [ ] Wire service tests
"""


def test_parse_ignores_fenced_blocks_and_preserves_nesting() -> None:
    tasks = parse_plan_tasks(PLAN_FIXTURE)
    assert [(t.text, t.completed) for t in tasks] == [
        ("Already done step", True),
        ("Create schema module", False),
        ("Add migration script", False),
        ("Wire service tests", False),
    ]
    assert tasks[2].indent == "  "


def test_driver_requires_verification_and_preserves_markdown(tmp_path: Path) -> None:
    plan_file = tmp_path / "PLAN.md"
    plan_file.write_text(PLAN_FIXTURE, encoding="utf-8")

    attempts_seen: list[tuple[str, str | None]] = []
    verified_state: set[str] = set()

    def worker(task, last_error: str | None) -> bool:
        attempts_seen.append((task.text, last_error))
        # Fail first verification attempt on "Add migration script"
        if task.text == "Add migration script" and last_error is None:
            return True  # worker optimistically claims done, but verifier has not passed yet!
        verified_state.add(task.text)
        return True

    def verifier(task):
        if task.text in verified_state:
            return VerificationOutcome(passed=True, message="ok")
        return VerificationOutcome(passed=False, message=f"{task.text} missing output")

    res = drive_plan_file(plan_file, worker, verifier, max_iterations=10, max_attempts_per_task=2)
    assert res.status == "completed"
    assert res.iterations_used == 4
    assert res.remaining_tasks == []
    updated = plan_file.read_text(encoding="utf-8")
    assert "Human note: do not alter this comment." in updated
    assert "- [ ] example task inside code block must be ignored" in updated
    assert updated.count("- [x]") == 4
    assert ("Add migration script", "Add migration script missing output") in attempts_seen


def test_driver_blocks_when_task_exceeds_attempt_limit(tmp_path: Path) -> None:
    plan_file = tmp_path / "PLAN.md"
    plan_file.write_text("- [ ] Unsolvable task\n- [ ] Next task\n", encoding="utf-8")

    res = drive_plan_file(
        plan_file,
        lambda _t, _e: False,
        lambda _t: VerificationOutcome(passed=False, message="permission denied"),
        max_iterations=15,
        max_attempts_per_task=2,
    )
    assert res.status == "blocked"
    assert res.iterations_used == 2
    assert res.remaining_tasks == ["Unsolvable task", "Next task"]


def test_mark_task_completed_rejects_already_checked() -> None:
    tasks = parse_plan_tasks("- [x] Done\n")
    with pytest.raises(ValueError):
        mark_task_completed_in_markdown("- [x] Done\n", tasks[0])
