"""py0_03: Trabajar con Texto (py0_03_strings).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_03_strings/test_solution.py -v
"""
from __future__ import annotations


def gritar(texto: str) -> str:
    """Devuelve el texto en MAYÚSCULAS con un signo "!" al final.

    Ejemplo:
        >>> gritar("hola")
        'HOLA!'
    """
    raise NotImplementedError("TODO: implementa gritar en starter.py")


def iniciales(nombre: str, apellido: str) -> str:
    """Devuelve las iniciales en mayúscula, cada una seguida de un punto.

    Ejemplo:
        >>> iniciales("ada", "lovelace")
        'A.L.'
    """
    raise NotImplementedError("TODO: implementa iniciales en starter.py")


def limpiar(texto: str) -> str:
    """Quita los espacios del inicio y del final y pasa todo a minúsculas.

    Ejemplo:
        >>> limpiar("  HoLa Mundo  ")
        'hola mundo'
    """
    raise NotImplementedError("TODO: implementa limpiar en starter.py")


def contar_palabras(texto: str) -> int:
    """Cuenta cuántas palabras tiene el texto (separadas por uno o más espacios).

    Ejemplo:
        >>> contar_palabras("uno  dos tres")
        3
    """
    raise NotImplementedError("TODO: implementa contar_palabras en starter.py")


def es_palindromo(texto: str) -> bool:
    """Indica si el texto se lee igual al derecho y al revés, ignorando espacios y mayúsculas.

    Ejemplo:
        >>> es_palindromo("Anita lava la tina")
        True
        >>> es_palindromo("Python")
        False
    """
    raise NotImplementedError("TODO: implementa es_palindromo en starter.py")
