"""Suite determinista pytest para MP0: Tu Primer Bot de Reglas.

Por defecto importa `starter.py` (tu código).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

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

BotDeReglas = mod.BotDeReglas
POR_DEFECTO = "No entiendo, ¿puedes reformular?"


def _bot_con_reglas() -> Any:
    bot = BotDeReglas("Lola")
    bot.agregar_regla("horario", "Abrimos de 9 a 18.")
    bot.agregar_regla("precio", "Cuesta $1.990.")
    return bot


def test_bot_nuevo_empieza_vacio() -> None:
    bot = BotDeReglas("Lola")
    assert bot.nombre == "Lola"
    assert bot.reglas == {}
    assert bot.historial == []


def test_agregar_regla_normaliza_la_clave() -> None:
    bot = BotDeReglas("Lola")
    bot.agregar_regla("  HoRaRiO ", "Abrimos de 9 a 18.")
    assert bot.reglas == {"horario": "Abrimos de 9 a 18."}
    bot.agregar_regla("horario", "Nuevo horario.")
    assert bot.reglas == {"horario": "Nuevo horario."}


@pytest.mark.parametrize("clave", ["", "   "])
def test_agregar_regla_vacia_lanza_error(clave: str) -> None:
    with pytest.raises(ValueError, match="La palabra clave no puede estar vacía"):
        BotDeReglas("Lola").agregar_regla(clave, "x")


def test_responder_por_palabra_clave_sin_importar_mayusculas() -> None:
    bot = _bot_con_reglas()
    assert bot.responder("¿Cuál es el HORARIO??") == "Abrimos de 9 a 18."
    assert bot.responder("y el precio?") == "Cuesta $1.990."


def test_responder_por_defecto() -> None:
    assert _bot_con_reglas().responder("¿Venden pan?") == POR_DEFECTO


def test_gana_la_primera_regla_agregada() -> None:
    bot = _bot_con_reglas()
    assert bot.responder("dime el precio y el horario") == "Abrimos de 9 a 18."


def test_responder_registra_el_historial_en_orden() -> None:
    bot = _bot_con_reglas()
    bot.responder("hola")
    bot.responder("horario")
    assert bot.historial == [
        ("usuario", "hola"),
        ("asistente", POR_DEFECTO),
        ("usuario", "horario"),
        ("asistente", "Abrimos de 9 a 18."),
    ]


@pytest.mark.parametrize("mensaje", ["", "   ", "\n"])
def test_mensaje_vacio_lanza_error_y_no_se_guarda(mensaje: str) -> None:
    bot = _bot_con_reglas()
    with pytest.raises(ValueError, match="El mensaje está vacío"):
        bot.responder(mensaje)
    assert bot.historial == []


def test_ayuda_lista_las_claves_ordenadas() -> None:
    bot = _bot_con_reglas()
    assert bot.responder("  /AYUDA ") == "Puedo hablar de: horario, precio"


def test_ayuda_sin_reglas() -> None:
    assert BotDeReglas("Lola").responder("/ayuda") == "Todavía no tengo reglas."


def test_estadisticas() -> None:
    bot = _bot_con_reglas()
    assert bot.estadisticas() == {"usuario": 0, "asistente": 0, "sin_respuesta": 0}
    bot.responder("horario")
    bot.responder("¿y los domingos?")
    bot.responder("¿mascotas?")
    assert bot.estadisticas() == {"usuario": 3, "asistente": 3, "sin_respuesta": 2}


def test_guardar_historial(tmp_path: Path) -> None:
    bot = _bot_con_reglas()
    bot.responder("horario")
    ruta = tmp_path / "chat.txt"
    bot.guardar_historial(ruta)
    assert ruta.read_text(encoding="utf-8") == "usuario: horario\nasistente: Abrimos de 9 a 18.\n"


def test_cargar_reglas_desde_archivo(tmp_path: Path) -> None:
    ruta = tmp_path / "reglas.txt"
    ruta.write_text(
        "# reglas de la tienda\n"
        "horario=Abrimos de 9 a 18.\n"
        "\n"
        "esta línea no tiene igual\n"
        "PRECIO = Cuesta $1.990 = barato\n"
        "=respuesta sin clave\n",
        encoding="utf-8",
    )
    bot = BotDeReglas("Lola")
    assert bot.cargar_reglas(ruta) == 2
    assert bot.reglas == {"horario": "Abrimos de 9 a 18.", "precio": "Cuesta $1.990 = barato"}
    assert bot.responder("precio?") == "Cuesta $1.990 = barato"
