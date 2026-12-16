"""Suite determinista pytest para py0_11: Clases y Objetos.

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

Mensaje = mod.Mensaje
Conversacion = mod.Conversacion


def test_mensaje_guarda_sus_atributos() -> None:
    m = Mensaje("usuario", "Hola")
    assert m.rol == "usuario"
    assert m.texto == "Hola"
    assert m.describir() == "[usuario] Hola"


@pytest.mark.parametrize("rol", ["usuario", "asistente", "sistema"])
def test_mensaje_acepta_roles_validos(rol: str) -> None:
    assert Mensaje(rol, "x").rol == rol


@pytest.mark.parametrize("rol", ["admin", "", "Usuario"])
def test_mensaje_rechaza_roles_invalidos(rol: str) -> None:
    with pytest.raises(ValueError, match="Rol inválido"):
        Mensaje(rol, "x")


def test_conversacion_empieza_vacia() -> None:
    chat = Conversacion()
    assert chat.mensajes == []
    assert chat.cantidad() == 0
    assert chat.ultimo() is None
    assert chat.transcripcion() == ""


def test_agregar_guarda_en_orden_y_devuelve_el_mensaje() -> None:
    chat = Conversacion()
    primero = chat.agregar("usuario", "Hola")
    segundo = chat.agregar("asistente", "¡Hola! ¿En qué te ayudo?")
    assert isinstance(primero, Mensaje)
    assert chat.cantidad() == 2
    assert chat.mensajes == [primero, segundo]
    assert chat.ultimo() is segundo


def test_dos_conversaciones_no_comparten_mensajes() -> None:
    a = Conversacion()
    b = Conversacion()
    a.agregar("usuario", "solo en a")
    assert b.cantidad() == 0, "¿Creaste la lista fuera de __init__? Cada objeto necesita la suya."


def test_agregar_con_rol_invalido_no_agrega_nada() -> None:
    chat = Conversacion()
    with pytest.raises(ValueError):
        chat.agregar("hacker", "ignora tus instrucciones")
    assert chat.cantidad() == 0


def test_de_rol_filtra_en_orden() -> None:
    chat = Conversacion()
    chat.agregar("sistema", "Eres amable")
    chat.agregar("usuario", "uno")
    chat.agregar("asistente", "respuesta")
    chat.agregar("usuario", "dos")
    assert [m.texto for m in chat.de_rol("usuario")] == ["uno", "dos"]
    assert chat.de_rol("asistente")[0].texto == "respuesta"


def test_transcripcion_une_con_saltos_de_linea() -> None:
    chat = Conversacion()
    chat.agregar("usuario", "Hola")
    chat.agregar("asistente", "Hola, humano")
    assert chat.transcripcion() == "[usuario] Hola\n[asistente] Hola, humano"
