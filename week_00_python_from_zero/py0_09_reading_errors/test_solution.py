"""Suite determinista pytest para py0_09: Leer Errores y Arreglar Bugs.

Por defecto importa `starter.py` (donde los tests `@pytest.mark.debug` reproducen
los 4 bugs inyectados). Con `CS480_TEST_SOLUTION=1`, valida `solution.py`.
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


@pytest.mark.debug
def test_promedio_notas_incluye_la_primera_nota() -> None:
    assert mod.promedio_notas([4.0, 6.0, 5.0]) == pytest.approx(5.0)
    assert mod.promedio_notas([7.0]) == pytest.approx(7.0)


def test_promedio_notas_lista_vacia() -> None:
    assert mod.promedio_notas([]) == 0.0


@pytest.mark.debug
def test_contar_aprobados_incluye_el_minimo_exacto() -> None:
    assert mod.contar_aprobados([4.0, 3.5, 6.1]) == 2
    assert mod.contar_aprobados([5.0, 5.5], minimo=5.0) == 2


def test_contar_aprobados_sin_aprobados() -> None:
    assert mod.contar_aprobados([1.0, 2.5, 3.9]) == 0
    assert mod.contar_aprobados([]) == 0


@pytest.mark.debug
def test_buscar_posicion_recorre_toda_la_lista() -> None:
    assert mod.buscar_posicion(["a", "b", "c"], "c") == 2
    assert mod.buscar_posicion(["a", "b", "c"], "b") == 1


def test_buscar_posicion_casos_simples() -> None:
    assert mod.buscar_posicion(["a", "b", "c"], "a") == 0
    assert mod.buscar_posicion(["a", "b", "c"], "z") == -1
    assert mod.buscar_posicion([], "a") == -1


@pytest.mark.debug
def test_ultimo_elemento_no_se_sale_de_la_lista() -> None:
    assert mod.ultimo_elemento(["uno", "dos"]) == "dos"
    assert mod.ultimo_elemento(["solo"]) == "solo"


def test_ultimo_elemento_lista_vacia() -> None:
    assert mod.ultimo_elemento([]) == ""
