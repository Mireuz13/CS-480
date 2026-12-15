"""Solución de referencia para py0_09: Leer Errores y Arreglar Bugs."""
from __future__ import annotations


def promedio_notas(notas: list[float]) -> float:
    if len(notas) == 0:
        return 0.0
    total = 0.0
    # bug: el rango empezaba en 1 y dejaba fuera la primera nota.
    for i in range(0, len(notas)):
        total = total + notas[i]
    return total / len(notas)


def contar_aprobados(notas: list[float], minimo: float = 4.0) -> int:
    aprobados = 0
    for nota in notas:
        # bug: usaba > y una nota exactamente igual al mínimo no aprobaba.
        if nota >= minimo:
            aprobados = aprobados + 1
    return aprobados


def buscar_posicion(lista: list[str], objetivo: str) -> int:
    for i in range(len(lista)):
        if lista[i] == objetivo:
            return i
    # bug: el return -1 estaba dentro del for y cortaba la búsqueda en la primera vuelta.
    return -1


def ultimo_elemento(lista: list[str]) -> str:
    if len(lista) == 0:
        return ""
    # bug: la última posición es len(lista) - 1, no len(lista).
    return lista[-1]
