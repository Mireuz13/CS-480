"""w00_06: JSON Schema Manual vs model_json_schema() (w00_06_manual_json_schema).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa `manual_buscar_orden_schema`, `BuscarOrdenArgs`,
`compare_schemas` y `schemas_match_structurally`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_06_manual_json_schema/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel


def manual_buscar_orden_schema() -> dict[str, Any]:
    """Construye a mano el JSON Schema para `buscar_orden(order_id: str, incluir_items: bool = False)`.

    Requisitos:
    - `type`: `"object"`
    - `additionalProperties`: `False`
    - `properties`: `order_id` (`string`, sin default) e `incluir_items` (`boolean`, `default: False`)
    - `required`: `["order_id"]`
    """
    raise NotImplementedError("TODO: Implementa manual_buscar_orden_schema en starter.py")


class BuscarOrdenArgs(BaseModel):
    """Modelo Pydantic v2 equivalente para `buscar_orden(order_id: str, incluir_items: bool = False)`.

    Requisitos:
    - `model_config = ConfigDict(extra="forbid")`
    - `order_id: str` obligatorio
    - `incluir_items: bool = False` opcional con `default=False`
    """


def compare_schemas(
    manual_schema: Mapping[str, Any],
    generated_schema: Mapping[str, Any],
) -> list[str]:
    """Compara estructuralmente dos JSON Schemas ignorando `title` y `description`.

    Debe verificar:
    - `type` de nivel superior.
    - `additionalProperties` (valor y tipo exacto; por defecto en JSON Schema es `True`).
    - Conjunto de claves en `required`.
    - Conjunto de propiedades en `properties`, y para cada propiedad su `type` y
      `default` (presencia, valor y tipo exacto, evitando confundir `False` con `0`).

    Returns:
        Lista de mensajes describiendo diferencias encontradas (`[]` si son equivalentes).
    """
    raise NotImplementedError("TODO: Implementa compare_schemas en starter.py")


def schemas_match_structurally(
    manual_schema: Mapping[str, Any],
    generated_schema: Mapping[str, Any],
) -> bool:
    """Retorna `True` si ambos esquemas son estructuralmente equivalentes."""
    raise NotImplementedError("TODO: Implementa schemas_match_structurally en starter.py")
