"""Suite determinista pytest para py0_06: Funciones a Fondo.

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


def test_precio_final_usa_iva_chileno_por_defecto() -> None:
    assert mod.precio_final(1000) == pytest.approx(1190.0)


def test_precio_final_acepta_argumentos_por_nombre() -> None:
    assert mod.precio_final(1000, descuento=0.1) == pytest.approx(1071.0)
    assert mod.precio_final(1000, iva=0.0, descuento=0.5) == pytest.approx(500.0)
    assert mod.precio_final(100, 0.10) == pytest.approx(110.0)


def test_precio_final_redondea_a_dos_decimales() -> None:
    assert mod.precio_final(9.99) == 11.89


@pytest.mark.parametrize(
    ("a", "b", "c", "esperado"),
    [(4, -1, 9, (-1, 9)), (1, 1, 1, (1, 1)), (10, 5, 7, (5, 10))],
)
def test_minimo_y_maximo_devuelve_una_tupla(a: int, b: int, c: int, esperado: tuple[int, int]) -> None:
    resultado = mod.minimo_y_maximo(a, b, c)
    assert resultado == esperado
    menor, mayor = resultado
    assert menor <= mayor


@pytest.mark.parametrize(
    ("anio", "esperado"),
    [(2024, True), (2023, False), (1900, False), (2000, True), (2100, False), (1996, True)],
)
def test_es_bisiesto(anio: int, esperado: bool) -> None:
    assert mod.es_bisiesto(anio) is esperado


@pytest.mark.parametrize(
    ("mes", "anio", "esperado"),
    [
        (1, 2023, 31),
        (2, 2024, 29),
        (2, 2023, 28),
        (2, 1900, 28),
        (4, 2023, 30),
        (7, 2023, 31),
        (11, 2023, 30),
        (12, 2023, 31),
        (0, 2023, 0),
        (13, 2023, 0),
    ],
)
def test_dias_del_mes(mes: int, anio: int, esperado: int) -> None:
    assert mod.dias_del_mes(mes, anio) == esperado


def test_aplicar_dos_veces_recibe_funciones_como_valores() -> None:
    def doble(x: int) -> int:
        return x * 2

    def sumar_diez(x: int) -> int:
        return x + 10

    assert mod.aplicar_dos_veces(doble, 3) == 12
    assert mod.aplicar_dos_veces(sumar_diez, 0) == 20


def test_aplicar_dos_veces_llama_exactamente_dos_veces() -> None:
    llamadas: list[int] = []

    def espia(x: int) -> int:
        llamadas.append(x)
        return x + 1

    assert mod.aplicar_dos_veces(espia, 5) == 7
    assert llamadas == [5, 6]
