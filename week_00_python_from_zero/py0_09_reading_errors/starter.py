"""py0_09: Leer Errores y Arreglar Bugs (py0_09_reading_errors).

Semana: week_00_python_from_zero
Modo: debug | Stack: stdlib | Dificultad: intro

Este archivo YA está escrito, pero esconde 4 bugs. Corre las pruebas, lee qué fallan
y corrige la línea culpable de cada función.

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_09_reading_errors/test_solution.py -v
"""
from __future__ import annotations


def promedio_notas(notas: list[float]) -> float:
    """Devuelve el promedio de todas las notas. Si la lista está vacía, devuelve 0.0.

    Ejemplo:
        >>> promedio_notas([4.0, 6.0, 5.0])
        5.0
    """
    if len(notas) == 0:
        return 0.0
    total = 0.0
    for i in range(1, len(notas)):
        total = total + notas[i]
    return total / len(notas)


def contar_aprobados(notas: list[float], minimo: float = 4.0) -> int:
    """Cuenta cuántas notas son mayores o iguales a `minimo`.

    Ejemplo:
        >>> contar_aprobados([4.0, 3.5, 6.1])
        2
    """
    aprobados = 0
    for nota in notas:
        if nota > minimo:
            aprobados = aprobados + 1
    return aprobados


def buscar_posicion(lista: list[str], objetivo: str) -> int:
    """Devuelve la posición (índice) de `objetivo` en la lista, o -1 si no está.

    Ejemplo:
        >>> buscar_posicion(["a", "b", "c"], "c")
        2
    """
    for i in range(len(lista)):
        if lista[i] == objetivo:
            return i
        return -1
    return -1


def ultimo_elemento(lista: list[str]) -> str:
    """Devuelve el último elemento de la lista, o "" si está vacía.

    Ejemplo:
        >>> ultimo_elemento(["uno", "dos"])
        'dos'
    """
    if len(lista) == 0:
        return ""
    return lista[len(lista)]
