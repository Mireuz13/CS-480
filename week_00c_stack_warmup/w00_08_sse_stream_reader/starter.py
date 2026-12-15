"""w00_08: Lector de Streams SSE con httpx (w00_08_sse_stream_reader).

Semana: week_00c_stack_warmup
Modo: implement | Stack: httpx | Dificultad: warmup

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_08_sse_stream_reader/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import httpx


@dataclass(frozen=True, slots=True)
class SSEStreamResult:
    """Resultado acumulado tras consumir un stream Server-Sent Events."""

    full_text: str
    events: list[dict[str, Any]]
    finish_reason: str | None = None
    done_received: bool = False


def parse_sse_data_line(line: str) -> dict[str, Any] | Literal["[DONE]"] | None:
    """Parsea una línea individual de un stream SSE.

    Reglas:
    - Ignora líneas vacías, comentarios SSE (`: ...`) y campos distintos de `data:`
      (`event:`, `id:`, `retry:`), devolviendo `None`.
    - Si la línea inicia con `data:`:
      - Si el payload queda vacío tras recortar espacios, devuelve `None`.
      - Si el payload es `"[DONE]"`, devuelve `"[DONE]"`.
      - Si es JSON válido de tipo `dict`, devuelve el diccionario parseado.
      - Si es JSON inválido o no es un objeto (`dict`), lanza `ValueError`.

    Args:
        line: Línea decodificada proveniente del stream SSE.

    Returns:
        Diccionario del evento, el marcador `"[DONE]"`, o `None` si la línea no aporta datos.

    Raises:
        ValueError: Si una línea `data:` contiene JSON malformado o no es un `dict`.
    """
    raise NotImplementedError("TODO: Implementa parse_sse_data_line en starter.py")


def extract_delta_text(event: dict[str, Any]) -> str:
    """Extrae el texto incremental (`delta`) de un evento SSE parseado.

    Orden de resolución:
    1. OpenAI Chat Completions: `event["choices"][0]["delta"]["content"]` si es `str`.
    2. Anthropic SSE: `event["delta"]["text"]` si `delta` es `dict` y `text` es `str`.
    3. Genérico: `event["delta"]` si es `str`, o `event["text"]` si es `str`.
    4. En cualquier otro caso (por ejemplo `content: None` o chunk solo de rol), retorna `""`.

    Args:
        event: Diccionario JSON correspondiente a un evento SSE.

    Returns:
        Fragmento de texto del evento (o `""` si no contiene texto nuevo).
    """
    raise NotImplementedError("TODO: Implementa extract_delta_text en starter.py")


def read_sse_stream(
    url: str,
    *,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    transport: httpx.BaseTransport | None = None,
    on_text: Callable[[str], None] | None = None,
) -> SSEStreamResult:
    """Consume un stream SSE HTTP usando `httpx.Client.stream()` y acumula el resultado.

    Reglas:
    - Usa método `"POST"` si `payload is not None`, o `"GET"` si `payload is None`.
    - Inyecta `transport` y `timeout` en `httpx.Client(transport=transport, timeout=timeout)`.
    - Llama a `response.raise_for_status()` antes de procesar las líneas.
    - Lee línea a línea con `response.iter_lines()` para tolerar fragmentación de chunks.
    - Por cada evento JSON válido, lo añade a `events`, extrae su `delta` con
      `extract_delta_text` y, si no está vacío, lo acumula y llama a `on_text(delta)`.
    - Captura el último `finish_reason` / `stop_reason` no nulo que aparezca en los eventos.
    - Si aparece `"[DONE]"`, marca `done_received=True` y deja de leer eventos posteriores.

    Args:
        url: Endpoint HTTP del stream SSE.
        payload: Cuerpo JSON opcional para petición `POST`.
        headers: Cabeceras HTTP opcionales.
        timeout: Timeout en segundos del cliente HTTPX.
        transport: Transporte opcional de HTTPX (útil para tests con `httpx.MockTransport`).
        on_text: Callback opcional invocado en tiempo real por cada fragmento no vacío.

    Returns:
        `SSEStreamResult` con el texto completo, lista de eventos, `finish_reason` y `done_received`.
    """
    raise NotImplementedError("TODO: Implementa read_sse_stream en starter.py")
