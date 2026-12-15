"""py0_05: Repetir con Bucles (py0_05_loops).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_05_loops/test_solution.py -v
"""
from __future__ import annotations


def sumar_hasta(n: int) -> int:
    """Suma todos los enteros desde 1 hasta `n` (incluido). Si `n <= 0`, devuelve 0.

    Ejemplo:
        >>> sumar_hasta(4)
        10
    """
    raise NotImplementedError("TODO: implementa sumar_hasta con un bucle for en starter.py")


def factorial(n: int) -> int:
    """Devuelve n! = 1 * 2 * ... * n. Por definición, factorial(0) es 1.

    Ejemplo:
        >>> factorial(5)
        120
    """
    raise NotImplementedError("TODO: implementa factorial en starter.py")


def contar_vocales(texto: str) -> int:
    """Cuenta las vocales del texto, sin importar mayúsculas y aceptando tildes y diéresis.

    Vocales válidas: a e i o u á é í ó ú ü (y sus mayúsculas).

    Ejemplo:
        >>> contar_vocales("Murciélago")
        5
    """
    raise NotImplementedError("TODO: implementa contar_vocales en starter.py")


def cuenta_regresiva(n: int) -> str:
    """Arma una cuenta regresiva desde `n` hasta 1 usando un bucle while.

    Los números van separados por ", " y al final se agrega "¡despegue!".
    Si `n <= 0`, devuelve solo "¡despegue!".

    Ejemplo:
        >>> cuenta_regresiva(3)
        '3, 2, 1, ¡despegue!'
    """
    raise NotImplementedError("TODO: implementa cuenta_regresiva con while en starter.py")
