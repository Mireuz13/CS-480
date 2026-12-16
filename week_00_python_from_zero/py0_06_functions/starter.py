"""py0_06: Funciones a Fondo (py0_06_functions).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_06_functions/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Callable


def precio_final(precio: float, iva: float = 0.19, descuento: float = 0.0) -> float:
    """Aplica primero el descuento y luego el IVA. Redondea a 2 decimales.

    Fórmula: precio * (1 - descuento) * (1 + iva)

    Ejemplo:
        >>> precio_final(1000)
        1190.0
        >>> precio_final(1000, descuento=0.1)
        1071.0
    """
    raise NotImplementedError("TODO: implementa precio_final en starter.py")


def minimo_y_maximo(a: int, b: int, c: int) -> tuple[int, int]:
    """Devuelve una tupla (menor, mayor). Aquí sí puedes usar min() y max().

    Ejemplo:
        >>> minimo_y_maximo(4, -1, 9)
        (-1, 9)
    """
    raise NotImplementedError("TODO: implementa minimo_y_maximo en starter.py")


def es_bisiesto(anio: int) -> bool:
    """Indica si un año es bisiesto.

    Regla: divisible por 4, excepto los divisibles por 100 que no son divisibles por 400.

    Ejemplo:
        >>> es_bisiesto(2024), es_bisiesto(1900), es_bisiesto(2000)
        (True, False, True)
    """
    raise NotImplementedError("TODO: implementa es_bisiesto en starter.py")


def dias_del_mes(mes: int, anio: int) -> int:
    """Devuelve cuántos días tiene un mes (1 = enero ... 12 = diciembre). Usa es_bisiesto.

    Meses de 31 días: 1, 3, 5, 7, 8, 10, 12. Meses de 30: 4, 6, 9, 11.
    Febrero tiene 29 días en años bisiestos y 28 en los demás.
    Si el mes no está entre 1 y 12, devuelve 0.

    Ejemplo:
        >>> dias_del_mes(2, 2024)
        29
    """
    raise NotImplementedError("TODO: implementa dias_del_mes en starter.py")


def aplicar_dos_veces(funcion: Callable[[int], int], valor: int) -> int:
    """Llama a `funcion` sobre `valor` y luego otra vez sobre el resultado.

    Ejemplo:
        >>> def doble(x: int) -> int:
        ...     return x * 2
        >>> aplicar_dos_veces(doble, 3)
        12
    """
    raise NotImplementedError("TODO: implementa aplicar_dos_veces en starter.py")
