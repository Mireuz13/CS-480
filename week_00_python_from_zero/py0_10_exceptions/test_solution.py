"""Suite determinista pytest para py0_10: Manejar Errores con try / except.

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


def test_dividir_seguro_divide_normalmente() -> None:
    assert mod.dividir_seguro(10, 4) == pytest.approx(2.5)
    assert mod.dividir_seguro(-9, 3) == pytest.approx(-3.0)
    assert mod.dividir_seguro(0, 5) == pytest.approx(0.0)


def test_dividir_seguro_por_cero_devuelve_none() -> None:
    assert mod.dividir_seguro(1, 0) is None


@pytest.mark.parametrize(("texto", "esperado"), [("30", 30), (" 42 ", 42), ("0", 0), ("150", 150)])
def test_leer_edad_valida(texto: str, esperado: int) -> None:
    assert mod.leer_edad(texto) == esperado


@pytest.mark.parametrize("texto", ["treinta", "", "12.5", "abc1"])
def test_leer_edad_no_numerica(texto: str) -> None:
    with pytest.raises(ValueError, match="La edad debe ser un número entero"):
        mod.leer_edad(texto)


@pytest.mark.parametrize("texto", ["-1", "151", "999"])
def test_leer_edad_fuera_de_rango(texto: str) -> None:
    with pytest.raises(ValueError, match="La edad debe estar entre 0 y 150"):
        mod.leer_edad(texto)


def test_obtener_precio() -> None:
    catalogo = {"pan": 1500.0, "leche": 1100.0}
    assert mod.obtener_precio(catalogo, "leche") == 1100.0


def test_obtener_precio_inexistente_lanza_keyerror_con_mensaje() -> None:
    with pytest.raises(KeyError, match="Producto no encontrado: queso"):
        mod.obtener_precio({"pan": 1500.0}, "queso")


def test_convertir_todos_separa_validos_e_invalidos() -> None:
    assert mod.convertir_todos(["1", "x", "3"]) == ([1, 3], ["x"])
    assert mod.convertir_todos(["-7", "7.5", " 8 ", "nueve"]) == ([-7, 8], ["7.5", "nueve"])
    assert mod.convertir_todos([]) == ([], [])
