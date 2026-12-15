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
    module_name = f"cs480_exam08_s3_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SandboxPathError = mod.SandboxPathError
validate_sandbox_target = mod.validate_sandbox_target
detect_spin_loop = mod.detect_spin_loop
regression_gate = mod.regression_gate


def test_sandbox_blocks_external_symlinks_and_absolute_paths(tmp_path: Path) -> None:
    (tmp_path / "ok.txt").write_text("hi", encoding="utf-8")
    assert validate_sandbox_target(tmp_path, "ok.txt") == (tmp_path / "ok.txt").resolve()

    (tmp_path / "sym_etc").symlink_to(Path("/etc/passwd"))
    with pytest.raises(SandboxPathError):
        validate_sandbox_target(tmp_path, "sym_etc")
    with pytest.raises(SandboxPathError):
        validate_sandbox_target(tmp_path, "/etc/passwd")


def test_spin_loop_uses_tool_plus_args_not_tool_only() -> None:
    varied = [("read", "a.py"), ("read", "b.py"), ("read", "c.py")]
    assert detect_spin_loop(varied) is False

    stuck = [("read", "a.py"), ("read", "a.py"), ("read", "a.py")]
    assert detect_spin_loop(stuck) is True


def test_regression_gate_blocks_masked_critical_flip() -> None:
    base = {"crit": True, "norm": False}
    cand = {"crit": False, "norm": True}
    assert regression_gate(base, cand, critical_ids={"crit"}) is False
