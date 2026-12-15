"""#12: Round-Trip Text Through a Tokenizer (ps_012_tokenizer_roundtrip).

Semana: week_01_model_apis
Modo: implement | Stack: transformers | Dificultad: easy

Implementa `ByteBPETokenizer`, `load_offline_hf_tokenizer`, `check_roundtrip` y
`count_tokens_by_role` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_012_tokenizer_roundtrip/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

BOS_TOKEN = "<|bos|>"
EOS_TOKEN = "<|eos|>"
UNK_TOKEN = "<|unk|>"
PAD_TOKEN = "<|pad|>"

DEFAULT_BPE_MERGES: tuple[tuple[bytes, bytes], ...] = (
    (b" ", b" "),
    (b"t", b"h"),
    (b"th", b"e"),
    (b"i", b"n"),
    (b"e", b"r"),
    (b"o", b"n"),
    (b"a", b"n"),
    (b"r", b"e"),
    (b"e", b"s"),
    (b"t", b"i"),
    (b"o", b"r"),
    (b"e", b"n"),
    (b"a", b"t"),
    (b"i", b"s"),
    (b" ", b"the"),
    (b"in", b"g"),
    (b"ti", b"on"),
    (b"q", b"u"),
    (b"l", b"a"),
    (b"d", b"e"),
    (b"c", b"o"),
    (b"p", b"r"),
    (b'"', b":"),
    (b"\n", b"\n"),
)


@runtime_checkable
class TokenizerLike(Protocol):
    """Protocolo compatible con `transformers.AutoTokenizer` y tokenizadores locales."""

    def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
        """Codifica `text` en una lista de IDs enteros."""
        ...

    def decode(self, ids: list[int], skip_special_tokens: bool = True) -> str:
        """Decodifica `ids` de vuelta a `str`."""
        ...


@dataclass(frozen=True, slots=True)
class RoundtripReport:
    """Resultado detallado de verificar `decode(encode(text)) == text`."""

    original: str
    decoded: str
    token_ids: list[int]
    token_count: int
    exact_match: bool
    issues: tuple[str, ...] = ()


class ByteBPETokenizer:
    """Tokenizador BPE determinista 100% offline sobre bytes UTF-8 + tokens especiales."""

    def __init__(
        self,
        merges: Sequence[tuple[bytes, bytes]] = DEFAULT_BPE_MERGES,
    ) -> None:
        raise NotImplementedError("TODO: Implementa ByteBPETokenizer.__init__ en starter.py")

    @property
    def vocab_size(self) -> int:
        """Tamaño total del vocabulario (256 bytes + fusiones BPE + tokens especiales)."""
        raise NotImplementedError("TODO: Implementa ByteBPETokenizer.vocab_size en starter.py")

    @property
    def bos_token_id(self) -> int:
        """ID del token especial `<|bos|>`."""
        raise NotImplementedError("TODO: Implementa ByteBPETokenizer.bos_token_id en starter.py")

    @property
    def eos_token_id(self) -> int:
        """ID del token especial `<|eos|>`."""
        raise NotImplementedError("TODO: Implementa ByteBPETokenizer.eos_token_id en starter.py")

    def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
        """Codifica `text` a IDs aplicando fusiones BPE y opcionalmente `<|bos|>`/`<|eos|>`."""
        raise NotImplementedError("TODO: Implementa ByteBPETokenizer.encode en starter.py")

    def decode(self, ids: list[int], skip_special_tokens: bool = True) -> str:
        """Decodifica `ids` a texto UTF-8, conservando u omitiendo tokens especiales."""
        raise NotImplementedError("TODO: Implementa ByteBPETokenizer.decode en starter.py")


def load_offline_hf_tokenizer(model_name_or_path: str) -> TokenizerLike:
    """Carga `transformers.AutoTokenizer.from_pretrained(..., local_files_only=True)` sin red.

    Debe importar `transformers` perezosamente con `importlib.import_module("transformers")`
    y lanzar `ImportError` descriptivo si la dependencia opcional no está instalada.
    """
    raise NotImplementedError("TODO: Implementa load_offline_hf_tokenizer en starter.py")


def check_roundtrip(
    tokenizer: TokenizerLike,
    text: str,
    *,
    add_special_tokens: bool = False,
    skip_special_tokens: bool = True,
) -> RoundtripReport:
    """Ejecuta `encode` -> `decode` y diagnostica discrepancias comunes de tokenización.

    Códigos de `issues` esperados cuando `decoded != original`:
    - `"unicode_normalization"`: difieren solo bajo normalización NFC o NFKC.
    - `"leading_trailing_whitespace"`: difieren espacios iniciales o finales.
    - `"unknown_token"`: aparecieron marcadores `<unk>`, `[UNK]`, `<|unk|>` o `\\ufffd`.
    - `"control_characters"`: se alteraron o perdieron caracteres de control (`Cc`/`Cf` no espacio).
    - `"special_token_artifact"`: se agregaron o eliminaron tokens especiales (`<s>`, `<|bos|>`, etc.).
    - `"content_mismatch"`: cualquier otra alteración no clasificada arriba.
    """
    raise NotImplementedError("TODO: Implementa check_roundtrip en starter.py")


def count_tokens_by_role(
    tokenizer: TokenizerLike,
    messages: Sequence[Mapping[str, str]],
    *,
    add_special_tokens: bool = False,
) -> dict[str, int]:
    """Suma la cantidad de tokens codificados por cada `"role"` en `messages`."""
    raise NotImplementedError("TODO: Implementa count_tokens_by_role en starter.py")
