"""Solución de referencia para py_01: Protocolo de Contenedores con TokenBuffer."""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import overload


class TokenBuffer:
    """Contenedor inmutable tipo secuencia para tokens de texto de un LLM."""

    def __init__(self, tokens: Iterable[str] = ()) -> None:
        if isinstance(tokens, (str, bytes)):
            raise TypeError(
                "tokens must be an iterable of strings, not a bare str or bytes instance."
            )
        collected: list[str] = []
        for token in tokens:
            if not isinstance(token, str):
                raise TypeError(f"All tokens must be str, got {type(token).__name__}.")
            collected.append(token)
        self._tokens: tuple[str, ...] = tuple(collected)

    @property
    def total_chars(self) -> int:
        return sum(len(token) for token in self._tokens)

    def __len__(self) -> int:
        return len(self._tokens)

    def __iter__(self) -> Iterator[str]:
        return iter(self._tokens)

    @overload
    def __getitem__(self, index: int) -> str: ...

    @overload
    def __getitem__(self, index: slice) -> TokenBuffer: ...

    def __getitem__(self, index: int | slice) -> str | TokenBuffer:
        if isinstance(index, slice):
            return TokenBuffer(self._tokens[index])
        if isinstance(index, int) and not isinstance(index, bool):
            return self._tokens[index]
        raise TypeError(
            f"TokenBuffer indices must be integers or slices, not {type(index).__name__}."
        )

    def __repr__(self) -> str:
        return f"TokenBuffer({list(self._tokens)!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TokenBuffer):
            return NotImplemented
        return self._tokens == other._tokens

    def __add__(self, other: object) -> TokenBuffer:
        if not isinstance(other, TokenBuffer):
            return NotImplemented
        return TokenBuffer(self._tokens + other._tokens)
