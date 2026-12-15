"""#14: Format a Conversation With a Chat Template (ps_014_format_chat_template).

Semana: week_01_model_apis
Modo: implement | Stack: transformers | Dificultad: medium

Implementa `sanitize_delimiters`, `ChatTemplateFormatter`, `format_chat_template`
y `render_with_template` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_014_format_chat_template/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal, Protocol, runtime_checkable

TemplateStyle = Literal["chatml", "llama3"]
ALLOWED_ROLES: frozenset[str] = frozenset({"system", "user", "assistant", "tool"})


@runtime_checkable
class ChatTemplateProtocol(Protocol):
    """Protocolo compatible con `transformers.AutoTokenizer.apply_chat_template`."""

    def apply_chat_template(
        self,
        conversation: Sequence[Mapping[str, Any]],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        add_generation_prompt: bool = False,
        tokenize: bool = False,
    ) -> str | list[int]:
        """Formatea una conversación a `str` (con `tokenize=False`) o IDs (`tokenize=True`)."""
        ...


def sanitize_delimiters(text: str) -> str:
    """Escapa delimitadores de control (`<|...|>`) y etiquetas de tools inyectados en texto.

    Reglas:
    - Reemplaza tokens `<|nombre|>` (ej. `<|im_end|>`, `<|im_start|>`, `<|eot_id|>`,
      `<|start_header_id|>`, `<|end_header_id|>`, `<|begin_of_text|>`) por `&lt;|nombre|&gt;`.
    - Escapa `<tool_call>`, `</tool_call>`, `<tool_response>`, `</tool_response>` a entidades `&lt;...&gt;`.
    """
    raise NotImplementedError("TODO: Implementa sanitize_delimiters en starter.py")


class ChatTemplateFormatter:
    """Formateador offline multi-turno (ChatML / Llama 3) compatible con `ChatTemplateProtocol`."""

    def __init__(
        self,
        style: TemplateStyle = "chatml",
        *,
        sanitize: bool = True,
    ) -> None:
        raise NotImplementedError("TODO: Implementa ChatTemplateFormatter.__init__ en starter.py")

    def apply_chat_template(
        self,
        conversation: Sequence[Mapping[str, Any]],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        add_generation_prompt: bool = False,
        tokenize: bool = False,
        continue_final_message: bool = False,
    ) -> str:
        """Renderiza `conversation` al formato ChatML o Llama 3 con soporte opcional de `tools`."""
        raise NotImplementedError(
            "TODO: Implementa ChatTemplateFormatter.apply_chat_template en starter.py"
        )


def format_chat_template(
    messages: Sequence[Mapping[str, Any]],
    *,
    style: TemplateStyle = "chatml",
    tools: Sequence[Mapping[str, Any]] | None = None,
    add_generation_prompt: bool = True,
    continue_final_message: bool = False,
    sanitize: bool = True,
) -> str:
    """Atajo funcional para formatear `messages` con `ChatTemplateFormatter`."""
    raise NotImplementedError("TODO: Implementa format_chat_template en starter.py")


def render_with_template(
    engine: ChatTemplateProtocol,
    messages: Sequence[Mapping[str, Any]],
    *,
    tools: Sequence[Mapping[str, Any]] | None = None,
    add_generation_prompt: bool = True,
) -> str:
    """Renderiza una conversación usando cualquier motor compatible con `ChatTemplateProtocol`."""
    raise NotImplementedError("TODO: Implementa render_with_template en starter.py")
