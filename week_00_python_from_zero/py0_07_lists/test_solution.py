"""Suite determinista pytest para py0_07: Listas.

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


def test_solo_pares_filtra_y_no_modifica_la_entrada() -> None:
    entrada = [1, 2, 3, 4, 6, 7]
    assert mod.solo_pares(entrada) == [2, 4, 6]
    assert entrada == [1, 2, 3, 4, 6, 7], "No modifiques la lista que recibes"
    assert mod.solo_pares([]) == []
    assert mod.solo_pares([1, 3]) == []


def test_cuadrados() -> None:
    entrada = [1, -2, 3]
    assert mod.cuadrados(entrada) == [1, 4, 9]
    assert entrada == [1, -2, 3]
    assert mod.cuadrados([]) == []


@pytest.mark.parametrize(("numeros", "esperado"), [([4, 5, 6], 5.0), ([10], 10.0), ([1, 2], 1.5), ([], 0.0)])
def test_promedio(numeros: list[float], esperado: float) -> None:
    assert mod.promedio(numeros) == pytest.approx(esperado)


def test_sin_duplicados_conserva_el_orden_de_aparicion() -> None:
    entrada = ["a", "b", "a", "c", "b"]
    assert mod.sin_duplicados(entrada) == ["a", "b", "c"]
    assert entrada == ["a", "b", "a", "c", "b"]
    assert mod.sin_duplicados(["z", "y", "z"]) == ["z", "y"], "El orden debe ser el de la primera aparición"
    assert mod.sin_duplicados([]) == []


@pytest.mark.parametrize(
    ("numeros", "n", "esperado"),
    [([5, 1, 9, 3], 2, [9, 5]), ([5, 1, 9, 3], 1, [9]), ([2, 1], 5, [2, 1]), ([4, 4, 1], 2, [4, 4]), ([], 3, [])],
)
def test_los_mas_grandes(numeros: list[int], n: int, esperado: list[int]) -> None:
    copia = list(numeros)
    assert mod.los_mas_grandes(numeros, n) == esperado
    assert numeros == copia, "No ordenes la lista original con .sort(); usa sorted()"


def test_agregar_sin_modificar_devuelve_una_copia() -> None:
    original = ["hola"]
    nueva = mod.agregar_sin_modificar(original, "chao")
    assert nueva == ["hola", "chao"]
    assert original == ["hola"], "La lista original cambió: ¿hiciste append sobre ella?"
    assert nueva is not original, "Debes devolver una lista distinta, no la misma"
