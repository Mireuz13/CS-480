"""Solución de referencia para py0_10: Manejar Errores con try / except."""
from __future__ import annotations


def dividir_seguro(a: float, b: float) -> float | None:
    try:
        return a / b
    except ZeroDivisionError:
        return None


def leer_edad(texto: str) -> int:
    try:
        edad = int(texto)
    except ValueError as error:
        raise ValueError("La edad debe ser un número entero") from error
    if edad < 0 or edad > 150:
        raise ValueError("La edad debe estar entre 0 y 150")
    return edad


def obtener_precio(catalogo: dict[str, float], producto: str) -> float:
    if producto not in catalogo:
        raise KeyError(f"Producto no encontrado: {producto}")
    return catalogo[producto]


def convertir_todos(textos: list[str]) -> tuple[list[int], list[str]]:
    convertidos: list[int] = []
    invalidos: list[str] = []
    for texto in textos:
        try:
            convertidos.append(int(texto))
        except ValueError:
            invalidos.append(texto)
    return convertidos, invalidos
