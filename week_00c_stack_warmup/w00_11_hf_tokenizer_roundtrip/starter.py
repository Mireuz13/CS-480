"""w00_11: Tokenizers HuggingFace y Verificación Round-Trip (w00_11_hf_tokenizer_roundtrip).

Semana: week_00c_stack_warmup
Modo: implement | Stack: transformers / protocol | Dificultad: warmup

Implementa las clases y funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_11_hf_tokenizer_roundtrip/test_solution.py -v
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TokenizerProtocol(Protocol):
    """Interfaz mínima compatible con `transformers.AutoTokenizer` y tokenizers locales."""

    def encode(self, text: str) -> list[int]:
        """Codifica un texto en una lista de IDs enteros."""
        ...

    def decode(self, ids: list[int]) -> str:
        """Decodifica una lista de IDs enteros de vuelta a `str`."""
        ...


@dataclass(frozen=True, slots=True)
class RoundtripResult:
    """Resultado de verificar `decode(encode(text)) == text`."""

    original: str
    token_ids: list[int]
    decoded: str
    token_count: int
    exact_match: bool


class ByteLevelLocalTokenizer:
    """Tokenizer determinista offline basado en bytes UTF-8 (vocab_size=256)."""

    vocab_size: int = 256

    def encode(self, text: str) -> list[int]:
        """Codifica `text` a bytes UTF-8 (`list[int]` en rango `0..255`).

        Lanza `TypeError` si `text` no es `str`.
        """
        raise NotImplementedError("TODO: Implementa ByteLevelLocalTokenizer.encode en starter.py")

    def decode(self, ids: list[int]) -> str:
        """Decodifica `ids` (`0..255`) de vuelta a `str` UTF-8.

        Lanza `ValueError` si algún ID está fuera de `0..255` (o es `bool`) o si la
        secuencia de bytes no es UTF-8 válida.
        """
        raise NotImplementedError("TODO: Implementa ByteLevelLocalTokenizer.decode en starter.py")


class HFTokenizerAdapter:
    """Adaptador fino sobre un tokenizer HuggingFace (`AutoTokenizer` / `PreTrainedTokenizerFast`)."""

    def __init__(
        self,
        hf_tokenizer: Any,
        *,
        add_special_tokens: bool = False,
        skip_special_tokens: bool = True,
    ) -> None:
        self._tokenizer = hf_tokenizer
        self._add_special_tokens = add_special_tokens
        self._skip_special_tokens = skip_special_tokens

    def encode(self, text: str) -> list[int]:
        """Llama a `self._tokenizer.encode(text, add_special_tokens=...)` devolviendo `list[int]`."""
        raise NotImplementedError("TODO: Implementa HFTokenizerAdapter.encode en starter.py")

    def decode(self, ids: list[int]) -> str:
        """Llama a `self._tokenizer.decode(list(ids), skip_special_tokens=...)`."""
        raise NotImplementedError("TODO: Implementa HFTokenizerAdapter.decode en starter.py")


def load_hf_tokenizer(
    model_name_or_path: str | Path,
    *,
    local_files_only: bool = True,
    add_special_tokens: bool = False,
    skip_special_tokens: bool = True,
) -> HFTokenizerAdapter:
    """Carga perezosamente `transformers.AutoTokenizer.from_pretrained(...)` envuelto en adaptador.

    Reglas:
    - Usa `importlib.import_module("transformers")` dentro de la función para no exigir
      `transformers` al importar este módulo.
    - Si `transformers` no está instalado, lanza `ImportError` con instrucción clara (`--extra retrieval`).
    - Llama a `AutoTokenizer.from_pretrained(str(model_name_or_path), local_files_only=local_files_only)`.
    """
    raise NotImplementedError("TODO: Implementa load_hf_tokenizer en starter.py")


def count_tokens(tokenizer: TokenizerProtocol, text: str) -> int:
    """Cuenta la cantidad de tokens producidos por `tokenizer.encode(text)`."""
    raise NotImplementedError("TODO: Implementa count_tokens en starter.py")


def roundtrip_check(tokenizer: TokenizerProtocol, text: str) -> RoundtripResult:
    """Ejecuta `encode` + `decode` y reporta si el round-trip preserva exactamente el texto."""
    raise NotImplementedError("TODO: Implementa roundtrip_check en starter.py")


def truncate_to_token_budget(
    tokenizer: TokenizerProtocol,
    text: str,
    max_tokens: int,
) -> str:
    """Recorta `text` para que no supere `max_tokens` tokens y lo decodifica a `str`.

    Lanza `ValueError` si `max_tokens < 0`. Si `max_tokens == 0` o `text == ""`, retorna `""`.
    """
    raise NotImplementedError("TODO: Implementa truncate_to_token_budget en starter.py")
