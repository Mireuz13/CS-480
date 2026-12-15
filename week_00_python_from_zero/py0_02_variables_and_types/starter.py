"""py0_02: Variables y Tipos de Datos (py0_02_variables_and_types).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_02_variables_and_types/test_solution.py -v
"""
from __future__ import annotations


def area_rectangulo(base: float, altura: float) -> float:
    """Devuelve el área de un rectángulo (base por altura).

    Ejemplo:
        >>> area_rectangulo(3, 4.5)
        13.5
    """
    raise NotImplementedError("TODO: implementa area_rectangulo en starter.py")


def celsius_a_fahrenheit(celsius: float) -> float:
    """Convierte grados Celsius a Fahrenheit con la fórmula `c * 9 / 5 + 32`.

    Ejemplo:
        >>> celsius_a_fahrenheit(100)
        212.0
    """
    raise NotImplementedError("TODO: implementa celsius_a_fahrenheit en starter.py")


def promedio_de_tres(a: float, b: float, c: float) -> float:
    """Devuelve el promedio de tres números. Pista: usa paréntesis.

    Ejemplo:
        >>> promedio_de_tres(4, 5, 6)
        5.0
    """
    raise NotImplementedError("TODO: implementa promedio_de_tres en starter.py")


def texto_a_entero(texto: str) -> int:
    """Convierte un texto como "42" en el número entero 42.

    Ejemplo:
        >>> texto_a_entero("42") + 1
        43
    """
    raise NotImplementedError("TODO: implementa texto_a_entero en starter.py")


def nombre_del_tipo(valor: object) -> str:
    """Devuelve el nombre del tipo de `valor` como texto ("int", "float", "str", "bool", ...).

    Ejemplo:
        >>> nombre_del_tipo("hola")
        'str'
    """
    raise NotImplementedError("TODO: implementa nombre_del_tipo en starter.py")
