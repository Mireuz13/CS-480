"""Solución de referencia para py0_04: Tomar Decisiones con if."""
from __future__ import annotations


def es_par(numero: int) -> bool:
    return numero % 2 == 0


def mayor_de_tres(a: int, b: int, c: int) -> int:
    if a >= b and a >= c:
        return a
    elif b >= c:
        return b
    else:
        return c


def clasificar_edad(edad: int) -> str:
    if edad < 0:
        return "inválida"
    elif edad <= 12:
        return "infancia"
    elif edad <= 17:
        return "adolescencia"
    elif edad <= 64:
        return "adultez"
    else:
        return "persona mayor"


def nota_a_concepto(nota: float) -> str:
    if nota < 1.0 or nota > 7.0:
        return "nota inválida"
    elif nota >= 6.0:
        return "muy bueno"
    elif nota >= 5.0:
        return "bueno"
    elif nota >= 4.0:
        return "suficiente"
    else:
        return "insuficiente"


def precio_con_descuento(precio: float, es_estudiante: bool, es_primera_compra: bool) -> float:
    if es_estudiante and es_primera_compra:
        descuento = 0.15
    elif es_estudiante:
        descuento = 0.10
    elif es_primera_compra:
        descuento = 0.05
    else:
        descuento = 0.0
    return round(precio * (1 - descuento), 2)
