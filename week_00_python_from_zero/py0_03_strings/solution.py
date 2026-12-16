"""Solución de referencia para py0_03: Trabajar con Texto."""
from __future__ import annotations


def gritar(texto: str) -> str:
    return texto.upper() + "!"


def iniciales(nombre: str, apellido: str) -> str:
    return f"{nombre[0].upper()}.{apellido[0].upper()}."


def limpiar(texto: str) -> str:
    return texto.strip().lower()


def contar_palabras(texto: str) -> int:
    return len(texto.split())


def es_palindromo(texto: str) -> bool:
    normalizado = texto.replace(" ", "").lower()
    return normalizado == normalizado[::-1]
