"""Suite determinista pytest para w00_06: JSON Schema Manual vs model_json_schema().

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest
from pydantic import ValidationError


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
manual_buscar_orden_schema = mod.manual_buscar_orden_schema
BuscarOrdenArgs = mod.BuscarOrdenArgs
compare_schemas = mod.compare_schemas
schemas_match_structurally = mod.schemas_match_structurally


def test_manual_schema_structure_and_json_serializability() -> None:
    schema = manual_buscar_orden_schema()
    assert json.loads(json.dumps(schema)) == schema
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["order_id"]
    assert schema["properties"]["order_id"]["type"] == "string"
    assert "default" not in schema["properties"]["order_id"]
    assert schema["properties"]["incluir_items"]["type"] == "boolean"
    assert schema["properties"]["incluir_items"]["default"] is False


def test_pydantic_model_schema_has_expected_constraints() -> None:
    pyd_schema = BuscarOrdenArgs.model_json_schema()
    assert pyd_schema["type"] == "object"
    assert pyd_schema["additionalProperties"] is False
    assert pyd_schema["required"] == ["order_id"]
    assert pyd_schema["properties"]["order_id"]["type"] == "string"
    assert pyd_schema["properties"]["incluir_items"]["type"] == "boolean"
    assert pyd_schema["properties"]["incluir_items"]["default"] is False


def test_manual_and_pydantic_schemas_match_structurally() -> None:
    manual = manual_buscar_orden_schema()
    generated = BuscarOrdenArgs.model_json_schema()
    assert compare_schemas(manual, generated) == []
    assert schemas_match_structurally(manual, generated) is True


def test_compare_schemas_ignores_cosmetic_titles_and_required_order() -> None:
    a = {
        "title": "CustomTitle",
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "order_id": {"type": "string", "title": "ID"},
            "incluir_items": {"type": "boolean", "default": False, "description": "desc A"},
        },
        "required": ["incluir_items", "order_id"],
    }
    b = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "order_id": {"type": "string"},
            "incluir_items": {"type": "boolean", "default": False, "description": "desc B"},
        },
        "required": ["order_id", "incluir_items"],
    }
    assert compare_schemas(a, b) == []
    assert schemas_match_structurally(a, b) is True


def test_compare_schemas_detects_missing_additional_properties() -> None:
    manual = manual_buscar_orden_schema()
    relaxed = copy.deepcopy(manual)
    del relaxed["additionalProperties"]

    diffs = compare_schemas(relaxed, BuscarOrdenArgs.model_json_schema())
    assert diffs
    assert schemas_match_structurally(relaxed, BuscarOrdenArgs.model_json_schema()) is False


def test_compare_schemas_detects_required_and_property_type_mismatches() -> None:
    manual = manual_buscar_orden_schema()
    wrong_req = copy.deepcopy(manual)
    wrong_req["required"] = ["order_id", "incluir_items"]
    assert compare_schemas(wrong_req, BuscarOrdenArgs.model_json_schema())

    wrong_type = copy.deepcopy(manual)
    wrong_type["properties"]["order_id"]["type"] = "integer"
    assert compare_schemas(wrong_type, BuscarOrdenArgs.model_json_schema())

    extra_prop = copy.deepcopy(manual)
    extra_prop["properties"]["limit"] = {"type": "integer"}
    assert compare_schemas(extra_prop, BuscarOrdenArgs.model_json_schema())


def test_compare_schemas_distinguishes_false_from_zero_default() -> None:
    manual = manual_buscar_orden_schema()
    zero_default = copy.deepcopy(manual)
    zero_default["properties"]["incluir_items"]["default"] = 0

    diffs = compare_schemas(zero_default, BuscarOrdenArgs.model_json_schema())
    assert diffs
    assert schemas_match_structurally(zero_default, BuscarOrdenArgs.model_json_schema()) is False


def test_pydantic_buscar_orden_args_runtime_validation() -> None:
    valid = BuscarOrdenArgs(order_id="ORD-2026")
    assert valid.order_id == "ORD-2026"
    assert valid.incluir_items is False

    with pytest.raises(ValidationError):
        BuscarOrdenArgs()  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        BuscarOrdenArgs(order_id="ORD-1", unknown_param=True)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        BuscarOrdenArgs(order_id=12345)  # type: ignore[arg-type]
