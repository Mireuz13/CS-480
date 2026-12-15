"""py0_04: Tomar Decisiones con if (py0_04_conditionals).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_04_conditionals/test_solution.py -v
"""
from __future__ import annotations


def es_par(numero: int) -> bool:
    """Devuelve True si `numero` es par. Pista: el operador `%` da el resto de una división.

    Ejemplo:
        >>> es_par(4), es_par(7)
        (True, False)
    """
    raise NotImplementedError("TODO: implementa es_par en starter.py")


def mayor_de_tres(a: int, b: int, c: int) -> int:
    """Devuelve el mayor de los tres números usando solo if/elif/else (sin la función max).

    Ejemplo:
        >>> mayor_de_tres(3, 9, 2)
        9
    """
    raise NotImplementedError("TODO: implementa mayor_de_tres en starter.py")


def clasificar_edad(edad: int) -> str:
    """Clasifica una edad en años.

    Reglas (en este orden):
        - menor que 0      -> "inválida"
        - 0 a 12           -> "infancia"
        - 13 a 17          -> "adolescencia"
        - 18 a 64          -> "adultez"
        - 65 o más         -> "persona mayor"

    Ejemplo:
        >>> clasificar_edad(15)
        'adolescencia'
    """
    raise NotImplementedError("TODO: implementa clasificar_edad en starter.py")


def nota_a_concepto(nota: float) -> str:
    """Traduce una nota de la escala chilena (1.0 a 7.0) a un concepto.

    Reglas (en este orden):
        - menor que 1.0 o mayor que 7.0 -> "nota inválida"
        - 6.0 o más                     -> "muy bueno"
        - 5.0 o más                     -> "bueno"
        - 4.0 o más                     -> "suficiente"
        - el resto                      -> "insuficiente"

    Ejemplo:
        >>> nota_a_concepto(5.3)
        'bueno'
    """
    raise NotImplementedError("TODO: implementa nota_a_concepto en starter.py")


def precio_con_descuento(precio: float, es_estudiante: bool, es_primera_compra: bool) -> float:
    """Aplica descuentos y redondea el resultado a 2 decimales con round(valor, 2).

    Reglas:
        - estudiante y primera compra -> 15% de descuento
        - solo estudiante             -> 10% de descuento
        - solo primera compra         -> 5% de descuento
        - ninguna                     -> sin descuento

    Ejemplo:
        >>> precio_con_descuento(1000, True, False)
        900.0
    """
    raise NotImplementedError("TODO: implementa precio_con_descuento en starter.py")
