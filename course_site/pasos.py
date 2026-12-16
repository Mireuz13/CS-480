"""Lecciones paso a paso: un notebook partido en pasos que se ejecutan en el sitio.

Cada sección `## ...` del notebook es un paso. La celda de preparación, la
bienvenida (que explica cómo usar Jupyter) y la sección final "Ahora el
ejercicio real" se quitan: en el sitio ese último paso es el programa
completo, con su starter.py y sus pruebas.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

MAX_OUTPUT_CHARS = 20_000
SNIPPET_TIMEOUT = 10.0

_H2 = re.compile(r"^##\s+(.+?)\s*$", re.M)
_SKIP_SECTION = re.compile(r"bienvenida", re.I)
_FINAL_SECTION = re.compile(r"ejercicio real", re.I)


def cell_key(source: str) -> str:
    """Identifica una celda por su texto original, para guardar lo que el estudiante cambió."""
    return hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]


def _is_check(source: str) -> bool:
    lines = [ln.strip() for ln in source.splitlines()]
    return any(ln.startswith("assert ") for ln in lines)


def _is_setup(source: str) -> bool:
    return "Preparación" in source or "subprocess" in source


def guided_steps(cells: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Parte las celdas de un notebook en pasos (uno por cada `## título`)."""
    steps: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    skipping = True  # hasta el primer `##` solo hay título y preparación
    for cell in cells:
        source = str(cell.get("source", ""))
        if cell.get("type") == "markdown":
            pieces = _H2.split(source)
            # pieces = [texto antes, título1, texto1, título2, texto2, ...]
            before, rest = pieces[0], pieces[1:]
            if current is not None and not skipping and before.strip():
                current["cells"].append({"type": "markdown", "source": before.strip()})
            for title, body in zip(rest[::2], rest[1::2], strict=True):
                if _FINAL_SECTION.search(title):
                    return [s for s in steps if s["cells"]]
                skipping = bool(_SKIP_SECTION.search(title))
                if skipping:
                    current = None
                    continue
                current = {"title": _clean_title(title), "cells": []}
                steps.append(current)
                if body.strip():
                    current["cells"].append({"type": "markdown", "source": body.strip()})
        elif cell.get("type") == "code":
            if current is None or skipping or _is_setup(source):
                continue
            current["cells"].append(
                {
                    "type": "code",
                    "source": source.rstrip("\n"),
                    "check": _is_check(source),
                    "key": cell_key(source.rstrip("\n")),
                }
            )
    return [s for s in steps if s["cells"]]


def _clean_title(title: str) -> str:
    title = re.sub(r"^(\d+\.|Paso \d+:)\s*", "", title.strip())
    return title.replace("✍️", "").replace("🔎", "").strip()


# --------------------------------------------------------------------------- ejecutar
_RUNNER = r"""
import ast, contextlib, inspect, io, json, sys, traceback
data = json.load(open(sys.argv[1], encoding="utf-8"))
ns = {"__name__": "__main__"}
loop = None


def run(src, name):
    # Como en Jupyter: se permite `await` y `async with` sueltos en la celda.
    global loop
    result = eval(compile(src, name, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT), ns)
    if inspect.iscoroutine(result):
        if loop is None:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        loop.run_until_complete(result)


for src in data["prelude"]:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run(src, "<paso-anterior>")
    except BaseException:
        pass
out = io.StringIO()
ok, error = True, ""
code = data["code"]
with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
    try:
        run(code, "<celda>")
    except BaseException as exc:
        ok = False
        if isinstance(exc, SyntaxError):
            error = "".join(traceback.format_exception_only(type(exc), exc)).strip()
        else:
            frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == "<celda>"]
            head = ""
            if frames:
                n = frames[-1].lineno or 0
                lines = code.splitlines()
                text = lines[n - 1].strip() if 0 < n <= len(lines) else ""
                head = f"Línea {n}: {text}\n"
            error = head + "".join(traceback.format_exception_only(type(exc), exc)).strip()
with open(sys.argv[2], "w", encoding="utf-8") as f:
    json.dump({"ok": ok, "output": out.getvalue(), "error": error}, f)
"""


def run_snippet(
    prelude: list[str], code: str, *, timeout: float = SNIPPET_TIMEOUT
) -> dict[str, Any]:
    """Ejecuta una celda después de las anteriores de la lección (calladas).

    Corre en un proceso aparte, dentro de una carpeta temporal que se borra al
    terminar, sin entrada estándar y con tiempo límite.
    """
    with tempfile.TemporaryDirectory(prefix="cs480-paso-") as tmp:
        work = Path(tmp)
        (work / "entrada.json").write_text(
            json.dumps({"prelude": prelude, "code": code}), encoding="utf-8"
        )
        env = {k: v for k, v in os.environ.items() if k != "CS480_PASSWORD"}
        env.update(
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
            TMPDIR=tmp,
            TEMP=tmp,
            TMP=tmp,
        )
        started = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-I", "-c", _RUNNER, "entrada.json", "salida.json"],
            cwd=work,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )
        timed_out = False
        try:
            raw, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()
            raw, _ = proc.communicate()
        duration = round(time.monotonic() - started, 2)
        result_file = work / "salida.json"
        if timed_out:
            result = {
                "ok": False,
                "output": "",
                "error": f"La celda tardó más de {int(timeout)} segundos y se detuvo. "
                "¿Hay un ciclo que nunca termina?",
            }
        elif result_file.is_file():
            result = json.loads(result_file.read_text(encoding="utf-8"))
        else:
            result = {"ok": False, "output": "", "error": raw.strip() or "La celda no terminó."}
    output = str(result.get("output", ""))
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:MAX_OUTPUT_CHARS] + "\n… (salida recortada)"
    return {
        "ok": bool(result.get("ok")),
        "output": output,
        "error": str(result.get("error", "")),
        "timed_out": timed_out,
        "duration": duration,
    }
