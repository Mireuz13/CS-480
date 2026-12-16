"""Solución de referencia para py0_05: Repetir con Bucles."""
from __future__ import annotations

VOCALES = "aeiouáéíóúü"


def sumar_hasta(n: int) -> int:
    total = 0
    for numero in range(1, n + 1):
        total = total + numero
    return total


def factorial(n: int) -> int:
    producto = 1
    for numero in range(2, n + 1):
        producto = producto * numero
    return producto


def contar_vocales(texto: str) -> int:
    cantidad = 0
    for letra in texto.lower():
        if letra in VOCALES:
            cantidad = cantidad + 1
    return cantidad


def cuenta_regresiva(n: int) -> str:
    resultado = ""
    actual = n
    while actual > 0:
        resultado = resultado + str(actual) + ", "
        actual = actual - 1
    return resultado + "¡despegue!"
