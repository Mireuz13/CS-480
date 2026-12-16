"""py0_12: Archivos e import (py0_12_files_and_modules).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_12_files_and_modules/test_solution.py -v
"""
from __future__ import annotations

import math
from datetime import date
from pathlib import Path


def guardar_lineas(ruta: Path, lineas: list[str]) -> None:
    """Escribe cada línea en el archivo, cada una terminada en "\\n".

    Reemplaza lo que hubiera antes. Usa encoding="utf-8".

    Ejemplo:
        guardar_lineas(Path("notas.txt"), ["hola", "chao"])  # archivo: "hola\\nchao\\n"
    """
    raise NotImplementedError("TODO: implementa guardar_lineas en starter.py")


def agregar_linea(ruta: Path, linea: str) -> None:
    """Agrega `linea` + "\\n" al final del archivo (lo crea si no existe). Usa encoding="utf-8"."""
    raise NotImplementedError("TODO: implementa agregar_linea en starter.py")


def leer_lineas(ruta: Path) -> list[str]:
    """Devuelve las líneas del archivo sin "\\n" y sin líneas vacías.

    Si el archivo no existe, devuelve una lista vacía.

    Ejemplo:
        Si el archivo contiene "hola\\n\\nchao\\n", devuelve ["hola", "chao"].
    """
    raise NotImplementedError("TODO: implementa leer_lineas en starter.py")


def raiz_redondeada(numero: float) -> float:
    """Devuelve la raíz cuadrada de `numero` redondeada a 2 decimales (usa math.sqrt).

    Ejemplo:
        >>> raiz_redondeada(2)
        1.41
    """
    raise NotImplementedError("TODO: implementa raiz_redondeada en starter.py")


def fecha_iso(anio: int, mes: int, dia: int) -> str:
    """Devuelve la fecha en formato "AAAA-MM-DD" (usa date(...).isoformat()).

    Ejemplo:
        >>> fecha_iso(2025, 3, 9)
        '2025-03-09'
    """
    raise NotImplementedError("TODO: implementa fecha_iso en starter.py")


# Los imports de arriba ya están listos para que los uses.
_ = (math, date)
