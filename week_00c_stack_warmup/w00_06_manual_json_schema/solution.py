"""Solución de referencia para w00_06: JSON Schema Manual vs model_json_schema()."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def manual_buscar_orden_schema() -> dict[str, Any]:
    """Construye a mano el JSON Schema para `buscar_orden(order_id: str, incluir_items: bool = False)`."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "order_id": {
                "type": "string",
                "description": "Identificador único de la orden a consultar.",
            },
            "incluir_items": {
                "type": "boolean",
                "default": False,
                "description": "Si es True incluye el listado de ítems de la orden.",
            },
        },
        "required": ["order_id"],
    }


class BuscarOrdenArgs(BaseModel):
    """Modelo Pydantic v2 para validar los argumentos de `buscar_orden`."""

    model_config = ConfigDict(extra="forbid")

    order_id: str = Field(..., description="Identificador único de la orden a consultar.")
    incluir_items: bool = Field(
        default=False,
        description="Si es True incluye el listado de ítems de la orden.",
    )


def _same_value_and_type(a: object, b: object) -> bool:
    return type(a) is type(b) and a == b


def compare_schemas(
    manual_schema: Mapping[str, Any],
    generated_schema: Mapping[str, Any],
) -> list[str]:
    """Compara estructuralmente dos JSON Schemas ignorando metadatos cosméticos."""
    diffs: list[str] = []

    if manual_schema.get("type") != generated_schema.get("type"):
        diffs.append(
            f"type mismatch: {manual_schema.get('type')!r} != {generated_schema.get('type')!r}"
        )

    add_a = manual_schema.get("additionalProperties", True)
    add_b = generated_schema.get("additionalProperties", True)
    if not _same_value_and_type(add_a, add_b):
        diffs.append(f"additionalProperties mismatch: {add_a!r} != {add_b!r}")

    req_a = set(manual_schema.get("required", ()))
    req_b = set(generated_schema.get("required", ()))
    if req_a != req_b:
        diffs.append(f"required mismatch: {sorted(req_a)} != {sorted(req_b)}")

    props_a = manual_schema.get("properties", {})
    props_b = generated_schema.get("properties", {})
    if not isinstance(props_a, Mapping) or not isinstance(props_b, Mapping):
        diffs.append("properties must be mappings in both schemas")
        return diffs

    keys_a = set(props_a.keys())
    keys_b = set(props_b.keys())
    if keys_a != keys_b:
        diffs.append(f"properties keys mismatch: {sorted(keys_a)} != {sorted(keys_b)}")
        return diffs

    for prop_name in sorted(keys_a):
        spec_a = props_a[prop_name]
        spec_b = props_b[prop_name]
        if spec_a.get("type") != spec_b.get("type"):
            diffs.append(
                f"property '{prop_name}' type mismatch: "
                f"{spec_a.get('type')!r} != {spec_b.get('type')!r}"
            )
        has_def_a = "default" in spec_a
        has_def_b = "default" in spec_b
        if has_def_a != has_def_b:
            diffs.append(
                f"property '{prop_name}' default presence mismatch: {has_def_a} != {has_def_b}"
            )
        elif has_def_a and not _same_value_and_type(spec_a["default"], spec_b["default"]):
            diffs.append(
                f"property '{prop_name}' default value mismatch: "
                f"{spec_a['default']!r} != {spec_b['default']!r}"
            )

    return diffs


def schemas_match_structurally(
    manual_schema: Mapping[str, Any],
    generated_schema: Mapping[str, Any],
) -> bool:
    """Retorna `True` si ambos esquemas son estructuralmente equivalentes."""
    return len(compare_schemas(manual_schema, generated_schema)) == 0
