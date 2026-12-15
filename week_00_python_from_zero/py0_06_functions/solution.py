"""Solución de referencia para py0_06: Funciones a Fondo."""
from __future__ import annotations

from collections.abc import Callable


def precio_final(precio: float, iva: float = 0.19, descuento: float = 0.0) -> float:
    return round(precio * (1 - descuento) * (1 + iva), 2)


def minimo_y_maximo(a: int, b: int, c: int) -> tuple[int, int]:
    return min(a, b, c), max(a, b, c)


def es_bisiesto(anio: int) -> bool:
    return anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0)


def dias_del_mes(mes: int, anio: int) -> int:
    if mes in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if mes in (4, 6, 9, 11):
        return 30
    if mes == 2:
        return 29 if es_bisiesto(anio) else 28
    return 0


def aplicar_dos_veces(funcion: Callable[[int], int], valor: int) -> int:
    return funcion(funcion(valor))
