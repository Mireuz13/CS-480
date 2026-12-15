"""Solución de referencia para #14: Format a Conversation With a Chat Template."""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal, Protocol, runtime_checkable

TemplateStyle = Literal["chatml", "llama3"]
ALLOWED_ROLES: frozenset[str] = frozenset({"system", "user", "assistant", "tool"})
_ALLOWED_STYLES: frozenset[str] = frozenset({"chatml", "llama3"})

_CONTROL_TOKEN_RE = re.compile(r"<\|([a-zA-Z0-9_]+)\|>")
_TOOL_TAG_RE = re.compile(r"<(/?(?:tool_call|tool_response))>")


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
    """Escapa delimitadores de control (`<|...|>`) y etiquetas de tools inyectados en texto."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
    escaped = _CONTROL_TOKEN_RE.sub(r"&lt;|\1|&gt;", text)
    return _TOOL_TAG_RE.sub(r"&lt;\1&gt;", escaped)


def _normalize_tool_spec(tool: Mapping[str, Any], idx: int) -> dict[str, Any]:
    if not isinstance(tool, Mapping):
        raise ValueError(f"Tool definition at index {idx} must be a mapping.")
    if tool.get("type") == "function" and isinstance(tool.get("function"), Mapping):
        fn = tool["function"]
    else:
        fn = tool
    name = fn.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Tool definition at index {idx} must include a non-empty string `name`.")

    normalized: dict[str, Any] = {"name": name.strip()}
    if "description" in fn and fn["description"] is not None:
        normalized["description"] = str(fn["description"])
    if "parameters" in fn and fn["parameters"] is not None:
        normalized["parameters"] = fn["parameters"]
    return normalized


def _format_tools_block(tools: Sequence[Mapping[str, Any]], *, sanitize: bool) -> str:
    normalized_tools = [_normalize_tool_spec(t, idx) for idx, t in enumerate(tools)]
    rendered_lines = [
        json.dumps(item, ensure_ascii=False, sort_keys=True) for item in normalized_tools
    ]
    joined = "\n".join(rendered_lines)
    if sanitize:
        joined = sanitize_delimiters(joined)
    return f"# Tools\n<tools>\n{joined}\n</tools>"


class ChatTemplateFormatter:
    """Formateador offline multi-turno (ChatML / Llama 3) compatible con `ChatTemplateProtocol`."""

    def __init__(
        self,
        style: TemplateStyle = "chatml",
        *,
        sanitize: bool = True,
    ) -> None:
        if style not in _ALLOWED_STYLES:
            raise ValueError(f"Unsupported chat template style: {style!r}.")
        self.style: TemplateStyle = style
        self.sanitize = sanitize

    def _clean(self, text: str) -> str:
        return sanitize_delimiters(text) if self.sanitize else text

    def _render_message_body(self, msg: Mapping[str, Any], idx: int) -> tuple[str, str]:
        if not isinstance(msg, Mapping):
            raise ValueError(f"Message at index {idx} must be a mapping.")

        role = msg.get("role")
        if not isinstance(role, str) or role not in ALLOWED_ROLES:
            raise ValueError(
                f"Message at index {idx} has invalid role {role!r}; "
                f"expected one of {sorted(ALLOWED_ROLES)}."
            )

        raw_content = msg.get("content")
        tool_calls = msg.get("tool_calls")

        if raw_content is None:
            if role == "assistant" and isinstance(tool_calls, Sequence) and len(tool_calls) > 0:
                content_str = ""
            else:
                raise ValueError(f"Message at index {idx} must include string `content`.")
        elif isinstance(raw_content, str):
            content_str = self._clean(raw_content)
        else:
            raise ValueError(f"Message at index {idx} `content` must be a string.")

        if role == "assistant" and isinstance(tool_calls, Sequence) and len(tool_calls) > 0:
            call_blocks: list[str] = []
            for call_idx, call in enumerate(tool_calls):
                if not isinstance(call, Mapping):
                    raise ValueError(f"Tool call {call_idx} at message {idx} must be a mapping.")
                maybe_fn = call.get("function")
                fn: Mapping[str, Any] = maybe_fn if isinstance(maybe_fn, Mapping) else call
                call_name = fn.get("name")
                if not isinstance(call_name, str) or not call_name.strip():
                    raise ValueError(
                        f"Tool call {call_idx} at message {idx} requires a string `name`."
                    )
                raw_args = fn.get("arguments", {})
                if isinstance(raw_args, str):
                    try:
                        parsed_args: Any = json.loads(raw_args)
                    except json.JSONDecodeError:
                        parsed_args = raw_args
                else:
                    parsed_args = raw_args
                payload_json = json.dumps(
                    {"name": call_name.strip(), "arguments": parsed_args},
                    ensure_ascii=False,
                    sort_keys=True,
                )
                payload_json = self._clean(payload_json)
                call_blocks.append(f"<tool_call>\n{payload_json}\n</tool_call>")
            combined_calls = "\n".join(call_blocks)
            body = f"{content_str}\n{combined_calls}" if content_str else combined_calls
            return role, body

        if role == "tool":
            tool_name = msg.get("name")
            tool_call_id = msg.get("tool_call_id")
            if tool_name is not None or tool_call_id is not None:
                resp_obj: dict[str, Any] = {}
                if tool_name is not None:
                    resp_obj["name"] = self._clean(str(tool_name))
                if tool_call_id is not None:
                    resp_obj["tool_call_id"] = self._clean(str(tool_call_id))
                resp_obj["content"] = content_str
                inner = json.dumps(resp_obj, ensure_ascii=False, sort_keys=True)
            else:
                inner = content_str
            return role, f"<tool_response>\n{inner}\n</tool_response>"

        return role, content_str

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
        if tokenize:
            raise ValueError(
                "Offline ChatTemplateFormatter only supports `tokenize=False`; "
                "pass the returned string to a TokenizerLike."
            )
        if add_generation_prompt and continue_final_message:
            raise ValueError(
                "`add_generation_prompt` and `continue_final_message` cannot both be True."
            )
        if isinstance(conversation, (str, bytes)) or not conversation:
            raise ValueError("`conversation` must be a non-empty sequence of message mappings.")

        turns: list[tuple[str, str]] = [
            self._render_message_body(msg, idx) for idx, msg in enumerate(conversation)
        ]

        if continue_final_message and turns[-1][0] != "assistant":
            raise ValueError(
                "`continue_final_message=True` requires the final message to have role='assistant'."
            )

        if tools:
            tools_section = _format_tools_block(tools, sanitize=self.sanitize)
            if turns[0][0] == "system":
                sys_body = turns[0][1]
                merged_sys = f"{sys_body}\n\n{tools_section}" if sys_body else tools_section
                turns[0] = ("system", merged_sys)
            else:
                turns.insert(0, ("system", tools_section))

        chunks: list[str] = ["<|begin_of_text|>"] if self.style == "llama3" else []
        last_idx = len(turns) - 1

        for idx, (role, body) in enumerate(turns):
            is_continued_last = continue_final_message and idx == last_idx
            if self.style == "chatml":
                end_tok = "" if is_continued_last else "<|im_end|>\n"
                chunks.append(f"<|im_start|>{role}\n{body}{end_tok}")
            else:
                end_tok = "" if is_continued_last else "<|eot_id|>"
                chunks.append(f"<|start_header_id|>{role}<|end_header_id|>\n\n{body}{end_tok}")

        if add_generation_prompt:
            if self.style == "chatml":
                chunks.append("<|im_start|>assistant\n")
            else:
                chunks.append("<|start_header_id|>assistant<|end_header_id|>\n\n")

        return "".join(chunks)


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
    formatter = ChatTemplateFormatter(style=style, sanitize=sanitize)
    return formatter.apply_chat_template(
        messages,
        tools=tools,
        add_generation_prompt=add_generation_prompt,
        tokenize=False,
        continue_final_message=continue_final_message,
    )


def render_with_template(
    engine: ChatTemplateProtocol,
    messages: Sequence[Mapping[str, Any]],
    *,
    tools: Sequence[Mapping[str, Any]] | None = None,
    add_generation_prompt: bool = True,
) -> str:
    """Renderiza una conversación usando cualquier motor compatible con `ChatTemplateProtocol`."""
    rendered = engine.apply_chat_template(
        messages,
        tools=tools,
        add_generation_prompt=add_generation_prompt,
        tokenize=False,
    )
    if not isinstance(rendered, str):
        raise TypeError(f"Expected str from apply_chat_template(tokenize=False), got {type(rendered).__name__}.")
    return rendered
