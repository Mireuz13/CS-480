"""Solución de referencia para py0_08: Diccionarios y Conjuntos."""
from __future__ import annotations


def contar_palabras(texto: str) -> dict[str, int]:
    conteo: dict[str, int] = {}
    for palabra in texto.lower().split():
        conteo[palabra] = conteo.get(palabra, 0) + 1
    return conteo


def palabra_mas_comun(texto: str) -> str:
    mejor = ""
    mejor_cantidad = 0
    for palabra, cantidad in contar_palabras(texto).items():
        if cantidad > mejor_cantidad:
            mejor = palabra
            mejor_cantidad = cantidad
    return mejor


def invertir(diccionario: dict[str, str]) -> dict[str, str]:
    return {valor: clave for clave, valor in diccionario.items()}


def letras_en_comun(a: str, b: str) -> set[str]:
    letras_a = set(a.lower().replace(" ", ""))
    letras_b = set(b.lower().replace(" ", ""))
    return letras_a & letras_b


def agrupar_por_largo(palabras: list[str]) -> dict[int, list[str]]:
    grupos: dict[int, list[str]] = {}
    for palabra in palabras:
        largo = len(palabra)
        if largo not in grupos:
            grupos[largo] = []
        grupos[largo].append(palabra)
    return grupos
