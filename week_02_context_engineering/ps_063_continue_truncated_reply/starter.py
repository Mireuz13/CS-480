"""#63: Handle the Reply That Got Cut Off (ps_063_continue_truncated_reply).

Semana: week_02_context_engineering
Modo: implement | Stack: agent | Dificultad: medium

Implementa detección de truncamiento (`finish_reason == "length"`), empalme con
eliminación de solapamiento sufijo-prefijo y consolidación de `TokenUsage`.
Ejecuta:
    .venv/bin/pytest week_02_context_engineering/ps_063_continue_truncated_reply -v -m "not live"
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

DEFAULT_CONTINUATION_PROMPT = (
    "Your previous reply was cut off due to length. Continue seamlessly from the exact "
    "character where you stopped without repeating previous text."
)


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Contabilidad de tokens de una o varias llamadas al modelo."""

    input_tokens: int = 0
    output_tokens: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.input_tokens, bool) or self.input_tokens < 0:
            raise ValueError("`input_tokens` must be a non-negative integer.")
        if isinstance(self.output_tokens, bool) or self.output_tokens < 0:
            raise ValueError("`output_tokens` must be a non-negative integer.")

    @property
    def total_tokens(self) -> int:
        """Total combinado de tokens de entrada y salida."""
        return self.input_tokens + self.output_tokens

    def __add__(self, other: TokenUsage) -> TokenUsage:
        if not isinstance(other, TokenUsage):
            return NotImplemented
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
        )


@dataclass(frozen=True, slots=True)
class ModelChunk:
    """Fragmento de respuesta devuelto por una llamada individual al modelo."""

    content: str
    finish_reason: str
    usage: TokenUsage = field(default_factory=TokenUsage)


@dataclass(frozen=True, slots=True)
class ContinuedReply:
    """Respuesta ensamblada tras manejar cero o más continuaciones por truncamiento."""

    content: str
    finish_reason: str
    continuations: int
    total_calls: int
    was_truncated: bool
    usage: TokenUsage
    chunks: tuple[str, ...]


class ContinuationModelProtocol(Protocol):
    """Protocolo estructural mínimo para un modelo con `finish_reason` y `usage`."""

    def generate(self, messages: list[dict[str, str]]) -> ModelChunk:
        """Ejecuta una llamada y devuelve su `ModelChunk`."""
        ...


def find_boundary_overlap(
    existing: str,
    continuation: str,
    *,
    max_overlap: int | None = None,
) -> int:
    """Retorna el largo del mayor sufijo de `existing` que es prefijo de `continuation`.

    Args:
        existing: Texto acumulado hasta el momento.
        continuation: Nuevo fragmento devuelto por el modelo.
        max_overlap: Tope opcional de caracteres a inspeccionar en la frontera.

    Returns:
        Entero `k >= 0` tal que `existing.endswith(continuation[:k])` es verdadero y máximo
        dentro del límite permitido.
    """
    raise NotImplementedError("TODO: Implementa find_boundary_overlap en starter.py")


def merge_reply_chunks(
    existing: str,
    continuation: str,
    *,
    max_overlap: int = 200,
) -> tuple[str, str]:
    """Une `existing` y `continuation` eliminando el mayor solapamiento en la frontera.

    Returns:
        Tupla `(merged_text, added_delta)` donde `added_delta == continuation[overlap:]`.
    """
    raise NotImplementedError("TODO: Implementa merge_reply_chunks en starter.py")


def complete_truncated_reply(
    model: ContinuationModelProtocol,
    messages: Sequence[Mapping[str, str]],
    *,
    max_continuations: int = 3,
    continuation_prompt: str = DEFAULT_CONTINUATION_PROMPT,
    max_overlap: int = 200,
) -> ContinuedReply:
    """Completa automáticamente respuestas cortadas cuando `finish_reason == "length"`.

    Reglas:
    - No muta `messages` del llamador.
    - Si la primera respuesta no tiene `finish_reason == "length"`, retorna de inmediato
      con `continuations=0`, `total_calls=1`, `was_truncated=False`.
    - Mientras `finish_reason == "length"` y queden continuaciones (`< max_continuations`):
      envía `[...base_messages, {"role": "assistant", "content": accumulated},
      {"role": "user", "content": continuation_prompt}]`, acumula el `usage`, y une
      sin duplicar solapamientos en la frontera.
    - Si una continuación bajo `finish_reason == "length"` aporta `added_delta == ""`,
      detiene el bucle de inmediato con `was_truncated=True`.
    """
    raise NotImplementedError("TODO: Implementa complete_truncated_reply en starter.py")
