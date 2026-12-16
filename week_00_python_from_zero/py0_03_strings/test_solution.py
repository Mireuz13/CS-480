"""Suite determinista pytest para py0_03: Trabajar con Texto.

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


@pytest.mark.parametrize(("texto", "esperado"), [("hola", "HOLA!"), ("Ya Voy", "YA VOY!"), ("", "!")])
def test_gritar(texto: str, esperado: str) -> None:
    assert mod.gritar(texto) == esperado


def test_gritar_no_cambia_el_texto_original() -> None:
    original = "calma"
    mod.gritar(original)
    assert original == "calma"


@pytest.mark.parametrize(
    ("nombre", "apellido", "esperado"),
    [("ada", "lovelace", "A.L."), ("Alan", "Turing", "A.T."), ("grace", "Hopper", "G.H.")],
)
def test_iniciales(nombre: str, apellido: str, esperado: str) -> None:
    assert mod.iniciales(nombre, apellido) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("  HoLa Mundo  ", "hola mundo"), ("YA", "ya"), ("\tlinea\n", "linea"), ("", "")],
)
def test_limpiar(texto: str, esperado: str) -> None:
    assert mod.limpiar(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("uno  dos tres", 3), ("hola", 1), ("", 0), ("   ", 0), ("  muchos   espacios  aquí ", 3)],
)
def test_contar_palabras(texto: str, esperado: int) -> None:
    assert mod.contar_palabras(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Ana", True),
        ("Anita lava la tina", True),
        ("reconocer", True),
        ("Python", False),
        ("ab", False),
        ("a", True),
    ],
)
def test_es_palindromo(texto: str, esperado: bool) -> None:
    assert mod.es_palindromo(texto) is esperado
