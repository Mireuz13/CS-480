"""Suite determinista pytest para py0_05: Repetir con Bucles.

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


@pytest.mark.parametrize(("n", "esperado"), [(4, 10), (1, 1), (10, 55), (100, 5050), (0, 0), (-5, 0)])
def test_sumar_hasta(n: int, esperado: int) -> None:
    assert mod.sumar_hasta(n) == esperado


@pytest.mark.parametrize(("n", "esperado"), [(0, 1), (1, 1), (5, 120), (10, 3628800)])
def test_factorial(n: int, esperado: int) -> None:
    assert mod.factorial(n) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("Murciélago", 5), ("", 0), ("xyz", 0), ("AEIOU", 5), ("pingüino", 4), ("Canción ÁRBOL", 5)],
)
def test_contar_vocales(texto: str, esperado: int) -> None:
    assert mod.contar_vocales(texto) == esperado


@pytest.mark.parametrize(
    ("n", "esperado"),
    [(3, "3, 2, 1, ¡despegue!"), (1, "1, ¡despegue!"), (0, "¡despegue!"), (-2, "¡despegue!")],
)
def test_cuenta_regresiva(n: int, esperado: str) -> None:
    assert mod.cuenta_regresiva(n) == esperado
