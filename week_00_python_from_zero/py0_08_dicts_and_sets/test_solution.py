"""Suite determinista pytest para py0_08: Diccionarios y Conjuntos.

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


def test_contar_palabras_basico() -> None:
    assert mod.contar_palabras("el gato y el perro") == {"el": 2, "gato": 1, "y": 1, "perro": 1}


def test_contar_palabras_ignora_mayusculas_y_texto_vacio() -> None:
    assert mod.contar_palabras("Hola hola HOLA") == {"hola": 3}
    assert mod.contar_palabras("") == {}
    assert mod.contar_palabras("   ") == {}


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("el gato y el perro", "el"),
        ("uno dos dos tres tres tres", "tres"),
        ("rojo azul rojo azul", "rojo"),
        ("Sol sol mar", "sol"),
        ("", ""),
    ],
)
def test_palabra_mas_comun(texto: str, esperado: str) -> None:
    assert mod.palabra_mas_comun(texto) == esperado


def test_invertir_no_modifica_el_original() -> None:
    original = {"uno": "one", "dos": "two"}
    assert mod.invertir(original) == {"one": "uno", "two": "dos"}
    assert original == {"uno": "one", "dos": "two"}
    assert mod.invertir({}) == {}


@pytest.mark.parametrize(
    ("a", "b", "esperado"),
    [
        ("Hola", "sol", {"o", "l"}),
        ("abc", "xyz", set()),
        ("Gran Sol", "las rocas", {"r", "a", "s", "o", "l"}),
        ("", "algo", set()),
    ],
)
def test_letras_en_comun(a: str, b: str, esperado: set[str]) -> None:
    resultado = mod.letras_en_comun(a, b)
    assert isinstance(resultado, set)
    assert resultado == esperado


def test_agrupar_por_largo_mantiene_el_orden() -> None:
    assert mod.agrupar_por_largo(["sol", "mar", "luna", "a", "pez"]) == {
        3: ["sol", "mar", "pez"],
        4: ["luna"],
        1: ["a"],
    }
    assert mod.agrupar_por_largo([]) == {}
