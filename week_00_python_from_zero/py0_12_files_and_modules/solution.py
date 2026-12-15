"""Solución de referencia para py0_12: Archivos e import."""
from __future__ import annotations

import math
from datetime import date
from pathlib import Path


def guardar_lineas(ruta: Path, lineas: list[str]) -> None:
    with open(ruta, "w", encoding="utf-8") as archivo:
        for linea in lineas:
            archivo.write(linea + "\n")


def agregar_linea(ruta: Path, linea: str) -> None:
    with open(ruta, "a", encoding="utf-8") as archivo:
        archivo.write(linea + "\n")


def leer_lineas(ruta: Path) -> list[str]:
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8") as archivo:
        contenido = archivo.read()
    return [linea for linea in contenido.split("\n") if linea != ""]


def raiz_redondeada(numero: float) -> float:
    return round(math.sqrt(numero), 2)


def fecha_iso(anio: int, mes: int, dia: int) -> str:
    return date(anio, mes, dia).isoformat()
