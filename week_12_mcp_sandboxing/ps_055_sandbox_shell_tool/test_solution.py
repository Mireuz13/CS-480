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
    module_name = f"cs480_ps055_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SandboxViolationError = mod.SandboxViolationError
SandboxedShell = mod.SandboxedShell


def test_allows_safe_commands_and_truncates_output(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("alpha\nbeta\n" + ("x" * 600), encoding="utf-8")
    sh = SandboxedShell(tmp_path)

    res = sh.run("cat notes.txt", max_output_bytes=32)
    assert res.exit_code == 0
    assert res.truncated is True
    assert len(res.stdout.encode("utf-8")) <= 32
    assert res.stdout.startswith("alpha\nbeta")


def test_blocks_metachars_disallowed_bins_traversal_symlinks_and_flags(tmp_path: Path) -> None:
    (tmp_path / "safe.txt").write_text("ok\n", encoding="utf-8")
    escape_link = tmp_path / "escape_link"
    escape_link.symlink_to(Path("/etc/passwd"))
    sh = SandboxedShell(tmp_path)

    for bad in (
        "cat safe.txt; id",
        "ls | grep safe",
        "echo $(whoami)",
        "rm -rf safe.txt",
        "/bin/cat safe.txt",
        "cat ../../etc/passwd",
        "cat /etc/passwd",
        "cat escape_link",
        "find . -exec id \\;",
    ):
        with pytest.raises(SandboxViolationError):
            sh.run(bad)


def test_strips_host_secrets_from_subprocess_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOP_SECRET_API_KEY", "sk-secret-999")
    sh = SandboxedShell(tmp_path, allowed_commands=("printenv", "ls"))
    res = sh.run("printenv")
    assert "TOP_SECRET_API_KEY" not in res.stdout
    assert "sk-secret-999" not in res.stdout
