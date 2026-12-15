"""#01: Get the JSON Out of a Model's Reply (ps_001_parse_model_json).

Semana: week_01_model_apis
Modo: implement | Stack: stdlib | Dificultad: easy

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_001_parse_model_json/test_solution.py -v
"""
from __future__ import annotations

from typing import Any


def strip_reasoning_blocks(text: str) -> str:
    """Elimina bloques de razonamiento `<think>...</think>` de la respuesta del modelo.

    Reglas:
    - Debe ser insensible a mayúsculas/minúsculas (`<think>`, `<THINK>`) y soportar saltos de línea.
    - Si hay un bloque `<think>` sin etiqueta de cierre `</think>` (respuesta truncada),
      debe eliminar desde la apertura `<think>` hasta el final del string.

    Args:
        text: Texto crudo devuelto por el modelo.

    Returns:
        Texto limpio sin bloques `<think>`.
    """
    raise NotImplementedError("TODO: Implementa strip_reasoning_blocks en starter.py")


def extract_json_from_reply(reply: str) -> dict[str, Any] | list[Any]:
    """Extrae y retorna el primer objeto (`dict`) o arreglo (`list`) JSON válido de una respuesta LLM.

    Orden de resolución:
    1. Elimina bloques `<think>...</think>` usando `strip_reasoning_blocks`.
    2. Si existen bloques cercados Markdown (```json ... ``` o ``` ... ```), intenta
       parsear cada bloque en orden de aparición y retorna el primero que produzca un `dict` o `list`.
    3. Si ningún bloque Markdown produjo resultado, escanea el texto limpio buscando el primer
       `dict` o `list` JSON válido (pista: `json.JSONDecoder().raw_decode` maneja correctamente
       comillas escapadas y llaves anidadas dentro de strings).
    4. Si no se encuentra ningún `dict` o `list` JSON válido, lanza `ValueError`.

    Args:
        reply: Respuesta completa del modelo en texto plano o Markdown.

    Returns:
        El payload JSON parseado como `dict[str, Any]` o `list[Any]`.

    Raises:
        ValueError: Si la respuesta está vacía, truncada o no contiene ningún objeto/arreglo JSON válido.
    """
    raise NotImplementedError("TODO: Implementa extract_json_from_reply en starter.py")
