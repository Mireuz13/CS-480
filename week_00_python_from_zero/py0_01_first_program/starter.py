"""py0_01: Tu Primer Programa (py0_01_first_program).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Completa cada función: borra la línea `raise NotImplementedError(...)` y escribe tu código.
Ejecuta:
    uv run pytest week_00_python_from_zero/py0_01_first_program/test_solution.py -v
"""
from __future__ import annotations


def hola_mundo() -> str:
    """Devuelve exactamente el texto "¡Hola, mundo!".

    Ejemplo:
        >>> hola_mundo()
        '¡Hola, mundo!'
    """
    raise NotImplementedError("TODO: escribe return \"¡Hola, mundo!\"")


def saludar(nombre: str) -> str:
    """Devuelve un saludo personalizado usando un f-string.

    Ejemplo:
        >>> saludar("Ana")
        '¡Hola, Ana!'
    """
    raise NotImplementedError("TODO: implementa saludar en starter.py")


def sumar(a: int, b: int) -> int:
    """Devuelve la suma de `a` y `b`.

    Ejemplo:
        >>> sumar(2, 3)
        5
    """
    raise NotImplementedError("TODO: implementa sumar en starter.py")


def doble(numero: int) -> int:
    """Devuelve el doble de `numero`.

    Ejemplo:
        >>> doble(21)
        42
    """
    raise NotImplementedError("TODO: implementa doble en starter.py")
