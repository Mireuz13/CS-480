"""Suite determinista pytest para py0_12: Archivos e import.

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


def test_guardar_lineas_escribe_cada_linea_con_salto(tmp_path: Path) -> None:
    ruta = tmp_path / "notas.txt"
    mod.guardar_lineas(ruta, ["hola", "chao"])
    assert ruta.read_text(encoding="utf-8") == "hola\nchao\n"


def test_guardar_lineas_reemplaza_el_contenido(tmp_path: Path) -> None:
    ruta = tmp_path / "notas.txt"
    mod.guardar_lineas(ruta, ["viejo", "contenido"])
    mod.guardar_lineas(ruta, ["nuevo"])
    assert ruta.read_text(encoding="utf-8") == "nuevo\n"


def test_tildes_y_enie_sobreviven_ida_y_vuelta(tmp_path: Path) -> None:
    ruta = tmp_path / "unicode.txt"
    mod.guardar_lineas(ruta, ["Año nuevo, señal", "acción ☕"])
    assert mod.leer_lineas(ruta) == ["Año nuevo, señal", "acción ☕"]


def test_agregar_linea_crea_y_luego_agrega(tmp_path: Path) -> None:
    ruta = tmp_path / "bitacora.txt"
    mod.agregar_linea(ruta, "primera")
    mod.agregar_linea(ruta, "segunda")
    assert ruta.read_text(encoding="utf-8") == "primera\nsegunda\n"


def test_leer_lineas_ignora_vacias(tmp_path: Path) -> None:
    ruta = tmp_path / "datos.txt"
    ruta.write_text("hola\n\nchao\n", encoding="utf-8")
    assert mod.leer_lineas(ruta) == ["hola", "chao"]


def test_leer_lineas_archivo_inexistente(tmp_path: Path) -> None:
    assert mod.leer_lineas(tmp_path / "no_existe.txt") == []


@pytest.mark.parametrize(("numero", "esperado"), [(2, 1.41), (16, 4.0), (0, 0.0), (10, 3.16)])
def test_raiz_redondeada(numero: float, esperado: float) -> None:
    assert mod.raiz_redondeada(numero) == esperado


@pytest.mark.parametrize(
    ("anio", "mes", "dia", "esperado"),
    [(2025, 3, 9, "2025-03-09"), (1999, 12, 31, "1999-12-31"), (2024, 2, 29, "2024-02-29")],
)
def test_fecha_iso(anio: int, mes: int, dia: int, esperado: str) -> None:
    assert mod.fecha_iso(anio, mes, dia) == esperado
