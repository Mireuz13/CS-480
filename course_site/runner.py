"""Corre las pruebas reales de un ejercicio con pytest y resume el resultado."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

MAX_OUTPUT_CHARS = 20_000


def parse_junit(xml_text: str) -> list[dict[str, str]]:
    """Cada caso de prueba como {name, outcome, message}.

    outcome es "passed", "failed", "error" o "skipped".
    """
    tests: list[dict[str, str]] = []
    if not xml_text.strip():
        return tests
    root = ET.fromstring(xml_text)
    for case in root.iter("testcase"):
        name = case.get("name", "?")
        outcome, message = "passed", ""
        for child in case:
            tag = child.tag
            if tag in ("failure", "error", "skipped"):
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                message = (child.get("message") or "").strip()
                detail = (child.text or "").strip()
                if detail:
                    message = f"{message}\n\n{detail}" if message else detail
                break
        tests.append({"name": name, "outcome": outcome, "message": message})
    return tests


def run_tests(repo: Path, exercise_dir: Path, *, timeout: float = 120.0) -> dict[str, Any]:
    """Ejecuta pytest sobre la carpeta (solo pruebas offline, sin `live`)."""
    env = {k: v for k, v in os.environ.items() if k != "CS480_TEST_SOLUTION"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    with tempfile.TemporaryDirectory(prefix="cs480-run-") as tmp:
        junit = Path(tmp) / "report.xml"
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            str(exercise_dir.relative_to(repo)),
            "-m",
            "not live",
            "-q",
            "--tb=short",
            "--color=no",
            "-p",
            "no:cacheprovider",
            f"--junitxml={junit}",
        ]
        started = time.monotonic()
        timed_out = False
        proc = subprocess.Popen(
            cmd,
            cwd=repo,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )
        try:
            output, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(proc)
            output, _ = proc.communicate()
        duration = time.monotonic() - started
        xml_text = junit.read_text(encoding="utf-8") if junit.is_file() else ""

    tests = parse_junit(xml_text) if xml_text else []
    counts = {
        k: sum(1 for t in tests if t["outcome"] == k)
        for k in ("passed", "failed", "error", "skipped")
    }
    ran = counts["passed"] + counts["failed"] + counts["error"]
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:2000] + "\n…\n" + output[-(MAX_OUTPUT_CHARS - 2000) :]
    return {
        "ok": (not timed_out) and ran > 0 and counts["failed"] == 0 and counts["error"] == 0,
        "timed_out": timed_out,
        "exit_code": proc.returncode,
        "duration": round(duration, 2),
        "counts": counts,
        "total": ran,
        "tests": tests,
        "output": output,
        "command": "uv run pytest " + str(exercise_dir.relative_to(repo)) + ' -m "not live"',
    }


def _kill_group(proc: subprocess.Popen[str]) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        proc.kill()
