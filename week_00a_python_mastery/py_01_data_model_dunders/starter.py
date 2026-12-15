"""py_01: Protocolo de Contenedores con TokenBuffer (py_01_data_model_dunders).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa la clase `TokenBuffer` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_01_data_model_dunders/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import overload


class TokenBuffer:
    """Contenedor inmutable tipo secuencia para tokens de texto de un LLM.

    Ejemplos:
        >>> buf = TokenBuffer(["Hola", "agente"])
        >>> len(buf), buf.total_chars
        (2, 10)
        >>> buf[-1]
        'agente'
        >>> buf[:1]
        TokenBuffer(['Hola'])
    """

    def __init__(self, tokens: Iterable[str] = ()) -> None:
        """Inicializa el buffer copiando los tokens de forma defensiva.

        Args:
            tokens: Iterable de cadenas `str` (por ejemplo `list`, `tuple` o generador).

        Raises:
            TypeError: Si `tokens` es un `str`/`bytes` suelto o contiene elementos que no son `str`.
        """
        raise NotImplementedError("TODO: Implementa TokenBuffer.__init__ en starter.py")

    @property
    def total_chars(self) -> int:
        """Retorna la suma total de caracteres entre todos los tokens del buffer."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.total_chars en starter.py")

    def __len__(self) -> int:
        """Retorna el número de tokens almacenados."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.__len__ en starter.py")

    def __iter__(self) -> Iterator[str]:
        """Retorna un iterador nuevo sobre los tokens en orden."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.__iter__ en starter.py")

    @overload
    def __getitem__(self, index: int) -> str: ...

    @overload
    def __getitem__(self, index: slice) -> TokenBuffer: ...

    def __getitem__(self, index: int | slice) -> str | TokenBuffer:
        """Accede a un token por índice entero o retorna un nuevo `TokenBuffer` para slices."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.__getitem__ en starter.py")

    def __repr__(self) -> str:
        """Retorna representación `TokenBuffer(['t1', 't2'])`."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.__repr__ en starter.py")

    def __eq__(self, other: object) -> bool:
        """Compara igualdad de contenido con otro `TokenBuffer` (o retorna `NotImplemented`)."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.__eq__ en starter.py")

    def __add__(self, other: object) -> TokenBuffer:
        """Concatena dos `TokenBuffer` en uno nuevo sin mutar ninguno de los operandos."""
        raise NotImplementedError("TODO: Implementa TokenBuffer.__add__ en starter.py")
