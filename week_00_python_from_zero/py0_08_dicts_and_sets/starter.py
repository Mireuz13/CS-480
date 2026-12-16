"""py0_08: Diccionarios y Conjuntos (py0_08_dicts_and_sets).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_08_dicts_and_sets/test_solution.py -v
"""
from __future__ import annotations


def contar_palabras(texto: str) -> dict[str, int]:
    """Cuenta cuántas veces aparece cada palabra (en minúsculas).

    Ejemplo:
        >>> contar_palabras("el gato y el perro")
        {'el': 2, 'gato': 1, 'y': 1, 'perro': 1}
    """
    raise NotImplementedError("TODO: implementa contar_palabras en starter.py")


def palabra_mas_comun(texto: str) -> str:
    """Devuelve la palabra más repetida (en minúsculas). Usa contar_palabras.

    Si hay empate, gana la que apareció primero en el texto. Si el texto está vacío, devuelve "".

    Ejemplo:
        >>> palabra_mas_comun("el gato y el perro")
        'el'
    """
    raise NotImplementedError("TODO: implementa palabra_mas_comun en starter.py")


def invertir(diccionario: dict[str, str]) -> dict[str, str]:
    """Devuelve un diccionario nuevo donde las claves pasan a ser valores y viceversa.

    Ejemplo:
        >>> invertir({"uno": "one", "dos": "two"})
        {'one': 'uno', 'two': 'dos'}
    """
    raise NotImplementedError("TODO: implementa invertir en starter.py")


def letras_en_comun(a: str, b: str) -> set[str]:
    """Devuelve el conjunto de letras que aparecen en ambos textos (sin mayúsculas ni espacios).

    Ejemplo:
        >>> sorted(letras_en_comun("Hola", "sol"))
        ['l', 'o']
    """
    raise NotImplementedError("TODO: implementa letras_en_comun en starter.py")


def agrupar_por_largo(palabras: list[str]) -> dict[int, list[str]]:
    """Agrupa las palabras según su cantidad de letras, manteniendo el orden original.

    Ejemplo:
        >>> agrupar_por_largo(["sol", "mar", "luna"])
        {3: ['sol', 'mar'], 4: ['luna']}
    """
    raise NotImplementedError("TODO: implementa agrupar_por_largo en starter.py")
