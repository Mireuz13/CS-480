"""Ejecuta los notebooks del curso de punta a punta, con las soluciones de práctica.

Uso:
    uv run python scripts/check_notebooks.py                 # todos los notebooks
    uv run python scripts/check_notebooks.py week_00a_python_mastery/notebooks/01_*.ipynb

Cómo funciona:
- Cada celda de código se ejecuta en orden, en un mismo espacio de nombres (como un kernel).
- Las celdas marcadas ``practice`` (las que completa el estudiante) se reemplazan por el
  código de la celda ``solution`` que viene después, para comprobar que la práctica,
  su solución y su verificación (``check``) calzan.
- La celda ``setup`` solo cambia a la raíz del repo y la celda ``run-tests`` se omite,
  porque correría las pruebas sobre ``starter.py`` (que está incompleto a propósito).
- Se permite ``await`` en el nivel superior de una celda, igual que en Jupyter.

No necesita Jupyter instalado: solo la biblioteca estándar.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import json
import os
import re
import subprocess
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BLOQUE_PYTHON = re.compile(r"```python\n(.*?)\n```", re.DOTALL)


def _fuente(celda: dict[str, object]) -> str:
    fuente = celda.get("source", "")
    return "".join(fuente) if isinstance(fuente, list) else str(fuente)


def _etiquetas(celda: dict[str, object]) -> list[str]:
    meta = celda.get("metadata", {})
    if isinstance(meta, dict):
        tags = meta.get("tags", [])
        if isinstance(tags, list):
            return [str(t) for t in tags]
    return []


def bloques_a_ejecutar(ruta: Path) -> list[tuple[int, str]]:
    """Retorna (índice_de_celda, código) en el orden en que deben ejecutarse."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    celdas: list[dict[str, object]] = datos["cells"]
    salida: list[tuple[int, str]] = []
    for i, celda in enumerate(celdas):
        tags = _etiquetas(celda)
        if celda.get("cell_type") != "code" or "run-tests" in tags:
            continue
        if "setup" in tags:
            salida.append((i, f"import os\nos.chdir({str(RAIZ)!r})"))
            continue
        if "practice" in tags:
            solucion = next(
                (c for c in celdas[i + 1 :] if "solution" in _etiquetas(c)),
                None,
            )
            if solucion is None:
                raise ValueError(f"{ruta}: la práctica de la celda {i} no tiene solución")
            encontrado = BLOQUE_PYTHON.search(_fuente(solucion))
            if encontrado is None:
                raise ValueError(f"{ruta}: la solución tras la celda {i} no tiene bloque python")
            salida.append((i, encontrado.group(1)))
            continue
        salida.append((i, _fuente(celda)))
    return salida


def ejecutar(ruta: Path) -> None:
    """Ejecuta un notebook en este proceso. Lanza la primera excepción que ocurra."""
    espacio: dict[str, object] = {"__name__": "__main__"}
    bucle = asyncio.new_event_loop()
    try:
        for i, codigo in bloques_a_ejecutar(ruta):
            compilado = compile(
                codigo, f"{ruta.name}[celda {i}]", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT
            )
            resultado = eval(compilado, espacio)  # noqa: S307 - código del propio repo
            if inspect.iscoroutine(resultado):
                bucle.run_until_complete(resultado)
    finally:
        bucle.close()


def main(argv: list[str]) -> int:
    if len(argv) > 1 and argv[1] == "--uno":
        ejecutar(Path(argv[2]).resolve())
        return 0
    rutas = [Path(a).resolve() for a in argv[1:]] or sorted(RAIZ.glob("week_*/notebooks/*.ipynb"))
    fallos = 0
    for ruta in rutas:
        # Un proceso por notebook: cada uno parte con un estado limpio.
        proceso = subprocess.run(
            [sys.executable, __file__, "--uno", str(ruta)],
            capture_output=True,
            text=True,
            cwd=RAIZ,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        nombre = ruta.relative_to(RAIZ)
        if proceso.returncode == 0:
            print(f"ok    {nombre}")
        else:
            fallos += 1
            print(f"FALLA {nombre}\n{proceso.stderr[-3000:]}")
    print(f"\n{len(rutas) - fallos}/{len(rutas)} notebooks ejecutados sin errores")
    return 1 if fallos else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except Exception:
        traceback.print_exc()
        sys.exit(1)
