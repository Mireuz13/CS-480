"""Suite determinista pytest para py_07: Closures, partials y Tool Specs.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import functools
import importlib.util
import inspect
import json
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, get_type_hints

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
annotation_to_json_schema = mod.annotation_to_json_schema
bind_tool_arguments = mod.bind_tool_arguments
generate_tool_spec = mod.generate_tool_spec
make_tool_router = mod.make_tool_router


class _SecretHttpClient:
    """Dependencia interna no serializable que no debe exponerse al LLM."""

    def __init__(self, prefix: str) -> None:
        self.prefix = prefix


@pytest.mark.parametrize(
    ("py_type", "expected"),
    [
        (str, {"type": "string"}),
        (int, {"type": "integer"}),
        (float, {"type": "number"}),
        (bool, {"type": "boolean"}),
        (list, {"type": "array"}),
        (list[int], {"type": "array", "items": {"type": "integer"}}),
        (dict[str, Any], {"type": "object"}),
        (str | None, {"type": "string"}),
    ],
)
def test_annotation_to_json_schema_primitives_and_containers(
    py_type: Any,
    expected: dict[str, Any],
) -> None:
    assert annotation_to_json_schema(py_type) == expected


def test_bool_is_not_confused_with_integer() -> None:
    assert annotation_to_json_schema(bool) == {"type": "boolean"}
    assert annotation_to_json_schema(int) == {"type": "integer"}


def test_generate_tool_spec_from_future_annotations_and_defaults() -> None:
    def fetch_chunks(
        query: str,
        top_k: int = 5,
        min_score: float = 0.75,
        include_meta: bool = False,
        tags: list[str] | None = None,
        filters: dict[str, str] | None = None,
    ) -> list[str]:
        """Retrieve relevant document chunks from the index.

        Ignores extra internal details if needed.
        """
        return [query, str(top_k), str(min_score), str(include_meta), str(tags), str(filters)]

    spec = generate_tool_spec(fetch_chunks)
    assert spec["name"] == "fetch_chunks"
    assert "Retrieve relevant document chunks from the index." in spec["description"]
    params = spec["parameters"]
    assert params["type"] == "object"
    assert params["required"] == ["query"]
    assert params["properties"]["query"] == {"type": "string"}
    assert params["properties"]["top_k"] == {"type": "integer", "default": 5}
    assert params["properties"]["min_score"] == {"type": "number", "default": 0.75}
    assert params["properties"]["include_meta"] == {"type": "boolean", "default": False}
    assert params["properties"]["tags"] == {
        "type": "array",
        "items": {"type": "string"},
        "default": None,
    }
    assert params["properties"]["filters"] == {"type": "object", "default": None}
    # Debe ser 100% serializable a JSON
    assert json.loads(json.dumps(spec)) == spec


def test_bind_tool_arguments_preserves_introspection_and_supports_positional_call() -> None:
    def search_kb(client: _SecretHttpClient, query: str, limit: int = 3) -> list[str]:
        """Search knowledge base."""
        return [f"{client.prefix}:{query}:{limit}"]

    bound = bind_tool_arguments(search_kb, client=_SecretHttpClient("prod"))

    assert bound.__name__ == "search_kb"
    assert bound.__doc__ == "Search knowledge base."
    sig = inspect.signature(bound)
    assert list(sig.parameters.keys()) == ["query", "limit"]
    assert get_type_hints(bound) == {"query": str, "limit": int, "return": list[str]}

    # Llamada posicional y por keyword sin colisión con `client`
    assert bound("rag") == ["prod:rag:3"]
    assert bound("agents", limit=10) == ["prod:agents:10"]

    spec = generate_tool_spec(bound)
    assert "client" not in spec["parameters"]["properties"]
    assert spec["parameters"]["required"] == ["query"]


def test_bind_tool_arguments_can_be_chained() -> None:
    def format_query(client: _SecretHttpClient, index: str, query: str, strict: bool = True) -> str:
        """Format a search query."""
        return f"{client.prefix}/{index}:{query}:strict={strict}"

    step1 = bind_tool_arguments(format_query, _SecretHttpClient("eu"))
    step2 = bind_tool_arguments(step1, index="docs")

    assert list(inspect.signature(step2).parameters.keys()) == ["query", "strict"]
    assert step2("transformers", strict=False) == "eu/docs:transformers:strict=False"

    spec = generate_tool_spec(step2)
    assert spec["parameters"]["required"] == ["query"]
    assert set(spec["parameters"]["properties"].keys()) == {"query", "strict"}


def test_generate_tool_spec_accepts_raw_functools_partial() -> None:
    def send_alert(token: _SecretHttpClient, channel: str, severity: int = 1) -> str:
        """Send alert to channel."""
        return f"{token.prefix}:{channel}:{severity}"

    raw_partial = functools.partial(send_alert, _SecretHttpClient("sec"), severity=2)
    spec = generate_tool_spec(raw_partial)
    assert spec["name"] == "send_alert"
    assert spec["description"] == "Send alert to channel."
    assert list(spec["parameters"]["properties"].keys()) == ["channel"]
    assert spec["parameters"]["required"] == ["channel"]


def test_generate_tool_spec_rejects_untyped_or_variadic_functions() -> None:
    def untyped(x):  # type: ignore[no-untyped-def]
        return x

    def variadic(query: str, *extras: str) -> str:
        return query + "".join(extras)

    with pytest.raises(TypeError):
        generate_tool_spec(untyped)

    with pytest.raises(ValueError):
        generate_tool_spec(variadic)

    with pytest.raises(TypeError):
        bind_tool_arguments(variadic, nonexistent=1)


def test_make_tool_router_dispatches_and_validates() -> None:
    def add_numbers(a: int, b: int = 10) -> int:
        """Add two numbers."""
        return a + b

    def echo(text: str) -> str:
        """Echo text."""
        return text

    router = make_tool_router([add_numbers, echo])
    assert router("add_numbers", {"a": 5}) == 15
    assert router("add_numbers", {"a": 5, "b": 2}) == 7
    assert router("echo", {"text": "hola"}) == "hola"

    with pytest.raises(KeyError):
        router("unknown_tool", {})

    with pytest.raises(ValueError):
        router("add_numbers", {})

    with pytest.raises(ValueError):
        router("echo", {"text": "ok", "extra_field": 1})

    with pytest.raises(ValueError):
        make_tool_router([echo, echo])
