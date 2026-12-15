"""Solución de referencia para #12: Round-Trip Text Through a Tokenizer."""
from __future__ import annotations

import importlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, cast, runtime_checkable

BOS_TOKEN = "<|bos|>"
EOS_TOKEN = "<|eos|>"
UNK_TOKEN = "<|unk|>"
PAD_TOKEN = "<|pad|>"
_SPECIAL_TOKENS: tuple[str, ...] = (BOS_TOKEN, EOS_TOKEN, UNK_TOKEN, PAD_TOKEN)
_SPECIAL_SPLIT_RE = re.compile(
    "(" + "|".join(re.escape(token) for token in _SPECIAL_TOKENS) + ")"
)

_UNKNOWN_MARKERS: tuple[str, ...] = ("<unk>", "[UNK]", UNK_TOKEN, "\ufffd")
_KNOWN_SPECIAL_MARKERS: tuple[str, ...] = (
    "<s>",
    "</s>",
    "<bos>",
    "<eos>",
    BOS_TOKEN,
    EOS_TOKEN,
    PAD_TOKEN,
    "<|im_start|>",
    "<|im_end|>",
    "<|begin_of_text|>",
    "<|end_of_text|>",
    "<|eot_id|>",
    "[CLS]",
    "[SEP]",
)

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
        self._id_to_bytes: dict[int, bytes] = {idx: bytes([idx]) for idx in range(256)}
        self._bytes_to_id: dict[bytes, int] = {bytes([idx]): idx for idx in range(256)}
        self._merge_ranks: dict[tuple[bytes, bytes], int] = {}

        next_id = 256
        for rank, (left, right) in enumerate(merges):
            merged = left + right
            if (left, right) not in self._merge_ranks:
                self._merge_ranks[(left, right)] = rank
            if merged not in self._bytes_to_id:
                self._bytes_to_id[merged] = next_id
                self._id_to_bytes[next_id] = merged
                next_id += 1

        self._special_to_id: dict[str, int] = {}
        self._id_to_special: dict[int, str] = {}
        for tok in _SPECIAL_TOKENS:
            self._special_to_id[tok] = next_id
            self._id_to_special[next_id] = tok
            next_id += 1

        self._vocab_size = next_id

    @property
    def vocab_size(self) -> int:
        """Tamaño total del vocabulario (256 bytes + fusiones BPE + tokens especiales)."""
        return self._vocab_size

    @property
    def bos_token_id(self) -> int:
        """ID del token especial `<|bos|>`."""
        return self._special_to_id[BOS_TOKEN]

    @property
    def eos_token_id(self) -> int:
        """ID del token especial `<|eos|>`."""
        return self._special_to_id[EOS_TOKEN]

    def _bpe_encode_chunk(self, chunk: str) -> list[int]:
        raw_bytes = chunk.encode("utf-8")
        if not raw_bytes:
            return []

        pieces: list[bytes] = [bytes([b]) for b in raw_bytes]
        while len(pieces) >= 2:
            best_pair: tuple[bytes, bytes] | None = None
            best_rank: int | None = None
            for i in range(len(pieces) - 1):
                pair = (pieces[i], pieces[i + 1])
                rank = self._merge_ranks.get(pair)
                if rank is not None and (best_rank is None or rank < best_rank):
                    best_rank = rank
                    best_pair = pair
            if best_pair is None:
                break

            merged_pieces: list[bytes] = []
            idx = 0
            while idx < len(pieces):
                if idx + 1 < len(pieces) and (pieces[idx], pieces[idx + 1]) == best_pair:
                    merged_pieces.append(best_pair[0] + best_pair[1])
                    idx += 2
                else:
                    merged_pieces.append(pieces[idx])
                    idx += 1
            pieces = merged_pieces

        return [self._bytes_to_id[p] for p in pieces]

    def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
        """Codifica `text` a IDs aplicando fusiones BPE y opcionalmente `<|bos|>`/`<|eos|>`."""
        if not isinstance(text, str):
            raise TypeError(f"`text` must be a str, got {type(text).__name__}.")

        ids: list[int] = [self.bos_token_id] if add_special_tokens else []
        if text:
            for part in _SPECIAL_SPLIT_RE.split(text):
                if not part:
                    continue
                special_id = self._special_to_id.get(part)
                if special_id is not None:
                    ids.append(special_id)
                else:
                    ids.extend(self._bpe_encode_chunk(part))

        if add_special_tokens:
            ids.append(self.eos_token_id)
        return ids

    def decode(self, ids: list[int], skip_special_tokens: bool = True) -> str:
        """Decodifica `ids` a texto UTF-8, conservando u omitiendo tokens especiales."""
        out_parts: list[str] = []
        byte_buf = bytearray()

        for token_id in ids:
            if isinstance(token_id, bool) or not isinstance(token_id, int):
                raise ValueError(f"Token ID must be an int, got {type(token_id).__name__}.")
            if token_id < 0 or token_id >= self._vocab_size:
                raise ValueError(
                    f"Token ID {token_id} out of range [0, {self._vocab_size - 1}]."
                )

            special_str = self._id_to_special.get(token_id)
            if special_str is not None:
                if not skip_special_tokens:
                    if byte_buf:
                        out_parts.append(bytes(byte_buf).decode("utf-8", errors="replace"))
                        byte_buf.clear()
                    out_parts.append(special_str)
                continue

            byte_buf.extend(self._id_to_bytes[token_id])

        if byte_buf:
            out_parts.append(bytes(byte_buf).decode("utf-8", errors="replace"))
        return "".join(out_parts)


def load_offline_hf_tokenizer(model_name_or_path: str) -> TokenizerLike:
    """Carga `transformers.AutoTokenizer.from_pretrained(..., local_files_only=True)` sin red."""
    if not isinstance(model_name_or_path, str) or not model_name_or_path.strip():
        raise ValueError("`model_name_or_path` must be a non-empty string.")
    try:
        transformers_mod = importlib.import_module("transformers")
    except ImportError as exc:
        raise ImportError(
            "Se requiere la dependencia opcional `transformers` para cargar tokenizadores "
            "HuggingFace. Instálala con `uv sync --extra retrieval`."
        ) from exc

    auto_tok = transformers_mod.AutoTokenizer
    tok = auto_tok.from_pretrained(model_name_or_path, local_files_only=True)
    return cast(TokenizerLike, tok)


def _leading_ws(text: str) -> str:
    return text[: len(text) - len(text.lstrip())]


def _trailing_ws(text: str) -> str:
    stripped_len = len(text.rstrip())
    return text[stripped_len:]


def _control_chars(text: str) -> list[str]:
    return [
        ch
        for ch in text
        if ch not in ("\n", "\r", "\t") and unicodedata.category(ch) in {"Cc", "Cf"}
    ]


def check_roundtrip(
    tokenizer: TokenizerLike,
    text: str,
    *,
    add_special_tokens: bool = False,
    skip_special_tokens: bool = True,
) -> RoundtripReport:
    """Ejecuta `encode` -> `decode` y diagnostica discrepancias comunes de tokenización."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")

    token_ids = [int(tid) for tid in tokenizer.encode(text, add_special_tokens=add_special_tokens)]
    decoded = str(tokenizer.decode(token_ids, skip_special_tokens=skip_special_tokens))
    exact_match = decoded == text

    if exact_match:
        return RoundtripReport(
            original=text,
            decoded=decoded,
            token_ids=token_ids,
            token_count=len(token_ids),
            exact_match=True,
            issues=(),
        )

    issues: list[str] = []

    if any(decoded.count(marker) > text.count(marker) for marker in _UNKNOWN_MARKERS):
        issues.append("unknown_token")

    if any(decoded.count(tok) != text.count(tok) for tok in _KNOWN_SPECIAL_MARKERS):
        issues.append("special_token_artifact")

    if _control_chars(text) != _control_chars(decoded):
        issues.append("control_characters")

    if _leading_ws(text) != _leading_ws(decoded) or _trailing_ws(text) != _trailing_ws(decoded):
        issues.append("leading_trailing_whitespace")

    stripped_orig = text.strip()
    stripped_dec = decoded.strip()
    if stripped_orig != stripped_dec and (
        unicodedata.normalize("NFC", stripped_orig) == unicodedata.normalize("NFC", stripped_dec)
        or unicodedata.normalize("NFKC", stripped_orig)
        == unicodedata.normalize("NFKC", stripped_dec)
    ):
        issues.append("unicode_normalization")

    if not issues:
        issues.append("content_mismatch")

    return RoundtripReport(
        original=text,
        decoded=decoded,
        token_ids=token_ids,
        token_count=len(token_ids),
        exact_match=False,
        issues=tuple(issues),
    )


def count_tokens_by_role(
    tokenizer: TokenizerLike,
    messages: Sequence[Mapping[str, str]],
    *,
    add_special_tokens: bool = False,
) -> dict[str, int]:
    """Suma la cantidad de tokens codificados por cada `"role"` en `messages`."""
    if isinstance(messages, (str, bytes)):
        raise ValueError("`messages` must be a sequence of message mappings.")

    counts: dict[str, int] = {}
    for idx, msg in enumerate(messages):
        if not isinstance(msg, Mapping):
            raise ValueError(f"Message at index {idx} must be a mapping.")
        role = msg.get("role")
        content = msg.get("content")
        if not isinstance(role, str) or not role.strip():
            raise ValueError(f"Message at index {idx} must have a non-empty string `role`.")
        if not isinstance(content, str):
            raise ValueError(f"Message at index {idx} must have a string `content`.")
        tok_count = len(tokenizer.encode(content, add_special_tokens=add_special_tokens))
        counts[role] = counts.get(role, 0) + tok_count
    return counts
