"""w00_02: Streaming Perezoso de Tokens con Generadores (w00_02_token_generator).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa `TokenChunk`, `stream_tokens` y `stream_chunks`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_02_token_generator/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Iterator


class TokenChunk:
    """Fragmento inmutable emitido durante un stream simulado.

    Debe implementarse como `@dataclass(frozen=True, slots=True)` con:
    - `index: int`
    - `text: str`
    - `is_final: bool`
    """

    index: int
    text: str
    is_final: bool

    def __init__(self, index: int, text: str, is_final: bool) -> None:
        raise NotImplementedError(
            "TODO: Convierte TokenChunk en @dataclass(frozen=True, slots=True)"
        )


def stream_tokens(text: str, include_whitespace: bool = False) -> Iterator[str]:
    """Emite perezosamente tokens de `text` usando `yield` y `re.finditer` (sin `.split()`).

    Reglas:
    - Si `text` no es `str`, lanza `TypeError` inmediatamente al invocar la función.
    - Con `include_whitespace=False`, emite solo secuencias sin espacios (`\\S+`).
    - Con `include_whitespace=True`, emite tokens y separadores (`\\S+|\\s+`) para
      reconstruir `text` exactamente con `"".join(...)`.
    """
    raise NotImplementedError("TODO: Implementa stream_tokens en starter.py")


def stream_chunks(text: str, chunk_size: int = 4) -> Iterator[TokenChunk]:
    """Emite perezosamente objetos `TokenChunk` de longitud máxima `chunk_size`.

    Reglas:
    - Si `text` no es `str`, lanza `TypeError` inmediatamente.
    - Si `chunk_size <= 0` o es `bool`, lanza `ValueError` inmediatamente.
    - `is_final` debe ser `True` únicamente en el último fragmento emitido.
    """
    raise NotImplementedError("TODO: Implementa stream_chunks en starter.py")
