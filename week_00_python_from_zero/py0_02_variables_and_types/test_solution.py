"""Suite determinista pytest para py0_02: Variables y Tipos de Datos.

Por defecto importa `starter.py` (tu código).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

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


@pytest.mark.parametrize(("base", "altura", "esperado"), [(3, 4.5, 13.5), (2, 2, 4), (0, 10, 0), (1.5, 2, 3.0)])
def test_area_rectangulo(base: float, altura: float, esperado: float) -> None:
    assert mod.area_rectangulo(base, altura) == pytest.approx(esperado)


@pytest.mark.parametrize(("celsius", "esperado"), [(100, 212.0), (0, 32.0), (-40, -40.0), (37, 98.6)])
def test_celsius_a_fahrenheit(celsius: float, esperado: float) -> None:
    assert mod.celsius_a_fahrenheit(celsius) == pytest.approx(esperado)


def test_promedio_de_tres_divide_la_suma_completa() -> None:
    assert mod.promedio_de_tres(4, 5, 6) == pytest.approx(5.0)
    assert mod.promedio_de_tres(1, 2, 2) == pytest.approx(5 / 3), (
        "Si te dio otro número, revisa los paréntesis: (a + b + c) / 3"
    )
    assert isinstance(mod.promedio_de_tres(2, 2, 2), float)


@pytest.mark.parametrize(("texto", "esperado"), [("42", 42), ("0", 0), ("-15", -15), (" 7 ", 7)])
def test_texto_a_entero(texto: str, esperado: int) -> None:
    resultado = mod.texto_a_entero(texto)
    assert resultado == esperado
    assert isinstance(resultado, int), "Debe devolver un int, no un str"


def test_texto_a_entero_permite_hacer_cuentas() -> None:
    assert mod.texto_a_entero("2") + mod.texto_a_entero("3") == 5


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(5, "int"), (3.0, "float"), ("5", "str"), (True, "bool"), ([1, 2], "list"), (None, "NoneType")],
)
def test_nombre_del_tipo(valor: object, esperado: str) -> None:
    assert mod.nombre_del_tipo(valor) == esperado
