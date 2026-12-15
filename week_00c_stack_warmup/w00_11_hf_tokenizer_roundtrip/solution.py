"""Solución de referencia para w00_11: Tokenizers HuggingFace y Verificación Round-Trip."""
from __future__ import annotations

import importlib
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
        """Codifica `text` a bytes UTF-8 (`list[int]` en rango `0..255`)."""
        if not isinstance(text, str):
            raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
        return list(text.encode("utf-8"))

    def decode(self, ids: list[int]) -> str:
        """Decodifica `ids` (`0..255`) de vuelta a `str` UTF-8."""
        validated: list[int] = []
        for token_id in ids:
            if isinstance(token_id, bool) or not isinstance(token_id, int):
                raise ValueError(f"Token ID must be an int, got {type(token_id).__name__}.")
            if token_id < 0 or token_id >= self.vocab_size:
                raise ValueError(f"Token ID out of range 0..255: {token_id}")
            validated.append(token_id)

        try:
            return bytes(validated).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Token IDs do not form a valid UTF-8 byte sequence.") from exc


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
        """Codifica texto delegando a `hf_tokenizer.encode`."""
        raw_ids = self._tokenizer.encode(text, add_special_tokens=self._add_special_tokens)
        return [int(token_id) for token_id in raw_ids]

    def decode(self, ids: list[int]) -> str:
        """Decodifica IDs delegando a `hf_tokenizer.decode`."""
        return str(
            self._tokenizer.decode(
                list(ids),
                skip_special_tokens=self._skip_special_tokens,
            )
        )


def load_hf_tokenizer(
    model_name_or_path: str | Path,
    *,
    local_files_only: bool = True,
    add_special_tokens: bool = False,
    skip_special_tokens: bool = True,
) -> HFTokenizerAdapter:
    """Carga perezosamente `transformers.AutoTokenizer.from_pretrained(...)`."""
    try:
        transformers_mod: Any = importlib.import_module("transformers")
    except ImportError as exc:
        raise ImportError(
            "Se requiere la dependencia opcional `transformers` para cargar modelos "
            "HuggingFace. Instálala con `uv sync --extra retrieval`."
        ) from exc

    auto_tokenizer_cls = transformers_mod.AutoTokenizer
    hf_tok = auto_tokenizer_cls.from_pretrained(
        str(model_name_or_path),
        local_files_only=local_files_only,
    )
    return HFTokenizerAdapter(
        hf_tok,
        add_special_tokens=add_special_tokens,
        skip_special_tokens=skip_special_tokens,
    )


def count_tokens(tokenizer: TokenizerProtocol, text: str) -> int:
    """Cuenta la cantidad de tokens producidos por `tokenizer.encode(text)`."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
    return len(tokenizer.encode(text))


def roundtrip_check(tokenizer: TokenizerProtocol, text: str) -> RoundtripResult:
    """Ejecuta `encode` + `decode` y reporta si el round-trip preserva exactamente el texto."""
    token_ids = [int(token_id) for token_id in tokenizer.encode(text)]
    decoded = tokenizer.decode(token_ids)
    return RoundtripResult(
        original=text,
        token_ids=token_ids,
        decoded=decoded,
        token_count=len(token_ids),
        exact_match=(decoded == text),
    )


def truncate_to_token_budget(
    tokenizer: TokenizerProtocol,
    text: str,
    max_tokens: int,
) -> str:
    """Recorta `text` para que no supere `max_tokens` tokens y lo decodifica a `str`."""
    if max_tokens < 0:
        raise ValueError(f"`max_tokens` must be non-negative, got {max_tokens}.")
    if max_tokens == 0 or not text:
        return ""
    token_ids = tokenizer.encode(text)
    if len(token_ids) <= max_tokens:
        return text
    return tokenizer.decode(token_ids[:max_tokens])
