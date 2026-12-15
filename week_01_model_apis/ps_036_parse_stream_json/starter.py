"""#36: Parse JSON From a Stream (ps_036_parse_stream_json).

Semana: week_01_model_apis
Modo: implement | Stack: stdlib | Dificultad: medium

Implementa `IncrementalJsonParser` y `parse_partial_json` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_036_parse_stream_json/test_solution.py -v
"""
from __future__ import annotations

from typing import Any


class IncrementalJsonParser:
    """Parser incremental para objetos (`dict`) y arreglos (`list`) JSON en streaming."""

    def __init__(self) -> None:
        """Inicializa el estado léxico/estructural del parser."""
        raise NotImplementedError("TODO: Implementa IncrementalJsonParser.__init__ en starter.py")

    @property
    def is_complete(self) -> bool:
        """Retorna `True` cuando el contenedor JSON raíz se ha cerrado por completo."""
        raise NotImplementedError("TODO: Implementa IncrementalJsonParser.is_complete en starter.py")

    def reset(self) -> None:
        """Reinicia todos los buffers y estados para procesar un nuevo stream."""
        raise NotImplementedError("TODO: Implementa IncrementalJsonParser.reset en starter.py")

    def feed(self, chunk: str) -> dict[str, Any] | list[Any] | None:
        """Alimenta un fragmento del stream y devuelve la mejor vista parcial (`dict | list | None`).

        Reglas:
        - Lanza `TypeError` si `chunk` no es `str`.
        - Lanza `ValueError` ante sintaxis JSON inválida (comas antes de `}`/`]`, escapes
          inválidos, literales corruptos o datos no blancos tras cerrar el JSON raíz).
        - Retorna `None` mientras solo haya espacios antes del primer `{` o `[`.
        - Repara provisionalmente strings abiertos, descarta claves colgantes sin valor y
          cierra contenedores abiertos hasta completar el JSON exacto.
        """
        raise NotImplementedError("TODO: Implementa IncrementalJsonParser.feed en starter.py")

    def current(self) -> dict[str, Any] | list[Any] | None:
        """Devuelve la vista parcial o final actual sin alimentar nuevos caracteres."""
        raise NotImplementedError("TODO: Implementa IncrementalJsonParser.current en starter.py")

    def finalize(self) -> dict[str, Any] | list[Any]:
        """Valida que el JSON raíz esté completo y lo retorna; lanza `ValueError` si quedó truncado."""
        raise NotImplementedError("TODO: Implementa IncrementalJsonParser.finalize en starter.py")


def parse_partial_json(text: str) -> dict[str, Any] | list[Any] | None:
    """Parsea un prefijo o payload JSON parcial en una sola llamada."""
    raise NotImplementedError("TODO: Implementa parse_partial_json en starter.py")
