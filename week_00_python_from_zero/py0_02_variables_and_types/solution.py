"""Solución de referencia para py0_02: Variables y Tipos de Datos."""
from __future__ import annotations


def area_rectangulo(base: float, altura: float) -> float:
    return base * altura


def celsius_a_fahrenheit(celsius: float) -> float:
    return celsius * 9 / 5 + 32


def promedio_de_tres(a: float, b: float, c: float) -> float:
    return (a + b + c) / 3


def texto_a_entero(texto: str) -> int:
    return int(texto)


def nombre_del_tipo(valor: object) -> str:
    return type(valor).__name__
