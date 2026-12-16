"""Suite determinista pytest para py0_01: Tu Primer Programa.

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


def test_hola_mundo_devuelve_el_texto_exacto() -> None:
    assert mod.hola_mundo() == "¡Hola, mundo!", "Revisa mayúsculas, la coma y los signos ¡ !"


def test_hola_mundo_devuelve_texto_y_no_none() -> None:
    resultado = mod.hola_mundo()
    assert resultado is not None, "¿Usaste print() en vez de return? Las pruebas leen lo que devuelves."
    assert isinstance(resultado, str)


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [("Ana", "¡Hola, Ana!"), ("Mateo", "¡Hola, Mateo!"), ("", "¡Hola, !")],
)
def test_saludar_usa_el_nombre(nombre: str, esperado: str) -> None:
    assert mod.saludar(nombre) == esperado


@pytest.mark.parametrize(("a", "b", "esperado"), [(2, 3, 5), (0, 0, 0), (-4, 10, 6), (-2, -3, -5)])
def test_sumar(a: int, b: int, esperado: int) -> None:
    assert mod.sumar(a, b) == esperado


@pytest.mark.parametrize(("numero", "esperado"), [(21, 42), (0, 0), (-4, -8), (1, 2)])
def test_doble(numero: int, esperado: int) -> None:
    assert mod.doble(numero) == esperado
