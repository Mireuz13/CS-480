"""w00_05: Parser Defensivo de JSON Sucio (w00_05_dirty_json_parser).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa `parse_dirty_json` y `parse_all_dirty_json`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_05_dirty_json_parser/test_solution.py -v
"""
from __future__ import annotations

from typing import Any


def parse_dirty_json(raw_text: str) -> dict[str, Any] | list[Any]:
    """Extrae y parsea el primer `dict` o `list` JSON válido de un texto sucio.

    Reglas:
    1. Si `raw_text` no es `str` o solo tiene espacios, lanza `ValueError`.
    2. Prioriza cercos Markdown sin etiqueta o etiquetados como `json`/`JSON`,
       ignorando bloques de otros lenguajes (ej. `bash`, `python`).
    3. Si no hay cercos JSON válidos, escanea el texto restante (excluyendo cercos
       de otros lenguajes) con `json.JSONDecoder().raw_decode`.
    4. Ignora primitivos JSON sueltos (`int`, `str`, `bool`, `None`). Si no encuentra
       ningún `dict` o `list` válido (ausencia o truncamiento), lanza `ValueError`.
    """
    raise NotImplementedError("TODO: Implementa parse_dirty_json en starter.py")


def parse_all_dirty_json(raw_text: str) -> list[dict[str, Any] | list[Any]]:
    """Extrae en orden todos los `dict` o `list` JSON válidos encontrados en `raw_text`.

    Reglas:
    - Ignora bloques cercados etiquetados con otros lenguajes (ej. `bash`, `python`).
    - No duplica objetos/arreglos anidados dentro de un contenedor ya extraído.
    - Lanza `ValueError` si `raw_text` está vacío o no contiene ningún `dict`/`list` válido.
    """
    raise NotImplementedError("TODO: Implementa parse_all_dirty_json en starter.py")
