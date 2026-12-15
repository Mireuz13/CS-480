"""py0_10: Manejar Errores con try / except (py0_10_exceptions).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_10_exceptions/test_solution.py -v
"""
from __future__ import annotations


def dividir_seguro(a: float, b: float) -> float | None:
    """Divide `a` entre `b`. Si `b` es cero, devuelve None en vez de caerse.

    Usa try / except ZeroDivisionError (no uses un if para revisar el cero).

    Ejemplo:
        >>> dividir_seguro(10, 4)
        2.5
        >>> dividir_seguro(1, 0) is None
        True
    """
    raise NotImplementedError("TODO: implementa dividir_seguro en starter.py")


def leer_edad(texto: str) -> int:
    """Convierte un texto en una edad válida.

    Raises:
        ValueError: con el mensaje "La edad debe ser un número entero" si el texto no es un entero.
        ValueError: con el mensaje "La edad debe estar entre 0 y 150" si está fuera de rango.

    Ejemplo:
        >>> leer_edad("30")
        30
    """
    raise NotImplementedError("TODO: implementa leer_edad en starter.py")


def obtener_precio(catalogo: dict[str, float], producto: str) -> float:
    """Devuelve el precio de `producto` en el catálogo.

    Raises:
        KeyError: con el mensaje "Producto no encontrado: <producto>" si no existe.

    Ejemplo:
        >>> obtener_precio({"pan": 1500.0}, "pan")
        1500.0
    """
    raise NotImplementedError("TODO: implementa obtener_precio en starter.py")


def convertir_todos(textos: list[str]) -> tuple[list[int], list[str]]:
    """Intenta convertir cada texto a entero.

    Devuelve una tupla (convertidos, invalidos): los enteros que sí se pudieron convertir
    y los textos originales que fallaron, ambos en el orden original.

    Ejemplo:
        >>> convertir_todos(["1", "x", "3"])
        ([1, 3], ['x'])
    """
    raise NotImplementedError("TODO: implementa convertir_todos en starter.py")
