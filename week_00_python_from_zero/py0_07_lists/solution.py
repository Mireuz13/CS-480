"""Solución de referencia para py0_07: Listas."""
from __future__ import annotations


def solo_pares(numeros: list[int]) -> list[int]:
    return [numero for numero in numeros if numero % 2 == 0]


def cuadrados(numeros: list[int]) -> list[int]:
    return [numero * numero for numero in numeros]


def promedio(numeros: list[float]) -> float:
    if len(numeros) == 0:
        return 0.0
    return sum(numeros) / len(numeros)


def sin_duplicados(elementos: list[str]) -> list[str]:
    resultado: list[str] = []
    for elemento in elementos:
        if elemento not in resultado:
            resultado.append(elemento)
    return resultado


def los_mas_grandes(numeros: list[int], n: int) -> list[int]:
    return sorted(numeros, reverse=True)[:n]


def agregar_sin_modificar(lista: list[str], elemento: str) -> list[str]:
    nueva = list(lista)
    nueva.append(elemento)
    return nueva
