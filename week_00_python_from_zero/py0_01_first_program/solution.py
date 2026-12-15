"""Solución de referencia para py0_01: Tu Primer Programa."""
from __future__ import annotations


def hola_mundo() -> str:
    return "¡Hola, mundo!"


def saludar(nombre: str) -> str:
    return f"¡Hola, {nombre}!"


def sumar(a: int, b: int) -> int:
    return a + b


def doble(numero: int) -> int:
    return numero * 2
