"""Suite determinista pytest para py0_04: Tomar Decisiones con if.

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


@pytest.mark.parametrize(("numero", "esperado"), [(4, True), (7, False), (0, True), (-3, False), (-8, True)])
def test_es_par(numero: int, esperado: bool) -> None:
    assert mod.es_par(numero) is esperado


@pytest.mark.parametrize(
    ("a", "b", "c", "esperado"),
    [(3, 9, 2, 9), (10, 1, 5, 10), (1, 2, 30, 30), (5, 5, 1, 5), (-3, -1, -7, -1), (4, 4, 4, 4)],
)
def test_mayor_de_tres(a: int, b: int, c: int, esperado: int) -> None:
    assert mod.mayor_de_tres(a, b, c) == esperado


@pytest.mark.parametrize(
    ("edad", "esperado"),
    [
        (-1, "inválida"),
        (0, "infancia"),
        (12, "infancia"),
        (13, "adolescencia"),
        (17, "adolescencia"),
        (18, "adultez"),
        (64, "adultez"),
        (65, "persona mayor"),
        (99, "persona mayor"),
    ],
)
def test_clasificar_edad_en_los_limites(edad: int, esperado: str) -> None:
    assert mod.clasificar_edad(edad) == esperado


@pytest.mark.parametrize(
    ("nota", "esperado"),
    [
        (0.5, "nota inválida"),
        (7.5, "nota inválida"),
        (1.0, "insuficiente"),
        (3.9, "insuficiente"),
        (4.0, "suficiente"),
        (4.9, "suficiente"),
        (5.0, "bueno"),
        (5.3, "bueno"),
        (6.0, "muy bueno"),
        (7.0, "muy bueno"),
    ],
)
def test_nota_a_concepto(nota: float, esperado: str) -> None:
    assert mod.nota_a_concepto(nota) == esperado


@pytest.mark.parametrize(
    ("estudiante", "primera", "esperado"),
    [(True, True, 850.0), (True, False, 900.0), (False, True, 950.0), (False, False, 1000.0)],
)
def test_precio_con_descuento(estudiante: bool, primera: bool, esperado: float) -> None:
    assert mod.precio_con_descuento(1000, estudiante, primera) == pytest.approx(esperado)


def test_precio_con_descuento_redondea_a_dos_decimales() -> None:
    assert mod.precio_con_descuento(19.99, True, False) == 17.99
