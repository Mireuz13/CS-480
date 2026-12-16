"""py0_07: Listas (py0_07_lists).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Regla de oro de este ejercicio: ninguna función debe modificar la lista que recibe.

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_07_lists/test_solution.py -v
"""
from __future__ import annotations


def solo_pares(numeros: list[int]) -> list[int]:
    """Devuelve una lista nueva solo con los números pares, en el mismo orden.

    Ejemplo:
        >>> solo_pares([1, 2, 3, 4])
        [2, 4]
    """
    raise NotImplementedError("TODO: implementa solo_pares en starter.py")


def cuadrados(numeros: list[int]) -> list[int]:
    """Devuelve una lista nueva con cada número elevado al cuadrado.

    Ejemplo:
        >>> cuadrados([1, -2, 3])
        [1, 4, 9]
    """
    raise NotImplementedError("TODO: implementa cuadrados en starter.py")


def promedio(numeros: list[float]) -> float:
    """Devuelve el promedio de la lista. Si la lista está vacía, devuelve 0.0.

    Ejemplo:
        >>> promedio([4, 5, 6])
        5.0
    """
    raise NotImplementedError("TODO: implementa promedio en starter.py")


def sin_duplicados(elementos: list[str]) -> list[str]:
    """Devuelve una lista nueva sin elementos repetidos, conservando la primera aparición.

    Ejemplo:
        >>> sin_duplicados(["a", "b", "a", "c", "b"])
        ['a', 'b', 'c']
    """
    raise NotImplementedError("TODO: implementa sin_duplicados en starter.py")


def los_mas_grandes(numeros: list[int], n: int) -> list[int]:
    """Devuelve los `n` números más grandes, de mayor a menor.

    Ejemplo:
        >>> los_mas_grandes([5, 1, 9, 3], 2)
        [9, 5]
    """
    raise NotImplementedError("TODO: implementa los_mas_grandes en starter.py")


def agregar_sin_modificar(lista: list[str], elemento: str) -> list[str]:
    """Devuelve una lista NUEVA con `elemento` al final. La lista original no debe cambiar.

    Ejemplo:
        >>> original = ["hola"]
        >>> agregar_sin_modificar(original, "chao")
        ['hola', 'chao']
        >>> original
        ['hola']
    """
    raise NotImplementedError("TODO: implementa agregar_sin_modificar en starter.py")
