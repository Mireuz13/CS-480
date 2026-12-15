"""Solución de referencia para #06: Generate Embeddings with Hugging Face."""
from __future__ import annotations

import hashlib
import importlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import numpy as np
import numpy.typing as npt

_TOKEN_RE = re.compile(r"\w+")
_MASK_EPS = 1e-9


@dataclass(frozen=True, slots=True)
class TokenEncodingBatch:
    """Salida cruda de un encoder token-level antes del pooling."""

    token_embeddings: npt.NDArray[np.float64]
    attention_mask: npt.NDArray[np.float64]


@runtime_checkable
class EncoderBackend(Protocol):
    """Protocolo común para encoders offline deterministas y modelos Hugging Face."""

    @property
    def dimension(self) -> int:
        """Dimensión `D` de los hidden states devueltos."""
        ...

    def encode_batch(self, texts: Sequence[str]) -> TokenEncodingBatch:
        """Codifica un lote de textos en `(token_embeddings, attention_mask)`."""
        ...


class DeterministicMockEncoder:
    """Encoder offline determinista que simula `last_hidden_state` + `<pad>` no nulo."""

    def __init__(self, dimension: int = 16, pad_fill_value: float = 9.0) -> None:
        if dimension <= 0:
            raise ValueError(f"`dimension` must be positive, got {dimension}.")
        if not math.isfinite(pad_fill_value):
            raise ValueError("`pad_fill_value` must be finite.")
        self._dimension = dimension
        self._pad_fill_value = pad_fill_value

    @property
    def dimension(self) -> int:
        """Dimensión `D` de salida del encoder."""
        return self._dimension

    def _token_vector(self, token: str) -> npt.NDArray[np.float64]:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        seed = int.from_bytes(digest, "little")
        rng = np.random.default_rng(seed)
        return rng.normal(loc=0.0, scale=1.0, size=self._dimension).astype(np.float64)

    def encode_batch(self, texts: Sequence[str]) -> TokenEncodingBatch:
        """Genera tensores `(B, T, D)` y máscara `(B, T)` con padding no nulo."""
        tokenized = [_TOKEN_RE.findall(t.lower()) for t in texts]
        batch_size = len(tokenized)
        max_len = max((len(toks) for toks in tokenized), default=0)
        seq_len = max(max_len, 1) if batch_size > 0 else 0

        embeddings = np.full(
            (batch_size, seq_len, self._dimension),
            fill_value=self._pad_fill_value,
            dtype=np.float64,
        )
        mask = np.zeros((batch_size, seq_len), dtype=np.float64)

        for row_idx, tokens in enumerate(tokenized):
            for col_idx, tok in enumerate(tokens):
                embeddings[row_idx, col_idx, :] = self._token_vector(tok)
                mask[row_idx, col_idx] = 1.0

        return TokenEncodingBatch(token_embeddings=embeddings, attention_mask=mask)


def _to_numpy_float64(value: Any) -> npt.NDArray[np.float64]:
    """Convierte arreglos, listas o tensores PyTorch (`.detach().cpu().numpy()`) a `float64`."""
    if hasattr(value, "detach"):
        detached = value.detach()
        if hasattr(detached, "cpu"):
            detached = detached.cpu()
        if hasattr(detached, "numpy"):
            return np.asarray(detached.numpy(), dtype=np.float64)
    return np.asarray(value, dtype=np.float64)


def mean_pool_embeddings(
    token_embeddings: npt.ArrayLike,
    attention_mask: npt.ArrayLike,
) -> npt.NDArray[np.float64]:
    """Aplica *masked mean pooling* sobre `(B, T, D)` usando `attention_mask` `(B, T)`."""
    emb = _to_numpy_float64(token_embeddings)
    mask = _to_numpy_float64(attention_mask)

    if emb.ndim != 3 or emb.shape[2] == 0:
        raise ValueError(
            "`token_embeddings` must be a 3D array (B, T, D) with D > 0, "
            f"got shape {emb.shape}."
        )
    if mask.ndim != 2:
        raise ValueError(f"`attention_mask` must be a 2D array (B, T), got shape {mask.shape}.")
    if emb.shape[:2] != mask.shape:
        raise ValueError(
            f"Shape mismatch: `token_embeddings` has (B, T)={emb.shape[:2]}, "
            f"but `attention_mask` has {mask.shape}."
        )
    if not np.all(np.isfinite(emb)) or not np.all(np.isfinite(mask)):
        raise ValueError("`token_embeddings` and `attention_mask` must be finite.")
    if np.any(mask < 0.0):
        raise ValueError("`attention_mask` must contain non-negative weights.")

    if emb.shape[0] == 0:
        return np.empty((0, emb.shape[2]), dtype=np.float64)

    expanded_mask = mask[:, :, None]
    summed = np.sum(emb * expanded_mask, axis=1)
    mask_counts = np.maximum(np.sum(expanded_mask, axis=1), _MASK_EPS)
    pooled: npt.NDArray[np.float64] = summed / mask_counts
    return pooled


def l2_normalize_rows(matrix: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """Normaliza L2 cada fila de una matriz 2D `(B, D)` sin producir `NaN` en filas nulas."""
    arr = _to_numpy_float64(matrix)
    if arr.ndim != 2 or arr.shape[1] == 0:
        raise ValueError(
            f"`matrix` must be a 2D array (B, D) with D > 0, got shape {arr.shape}."
        )
    if not np.all(np.isfinite(arr)):
        raise ValueError("`matrix` must contain only finite numeric values.")

    if arr.shape[0] == 0:
        return np.empty((0, arr.shape[1]), dtype=np.float64)

    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    normalized = np.zeros_like(arr, dtype=np.float64)
    np.divide(arr, norms, out=normalized, where=norms > 0.0)
    return normalized


def embed_texts(
    texts: Sequence[str],
    encoder: EncoderBackend | None = None,
    *,
    batch_size: int = 32,
    normalize: bool = True,
) -> npt.NDArray[np.float64]:
    """Genera embeddings `(N, D)` por lotes aplicando masked mean pooling y L2 opcional."""
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError(f"`batch_size` must be an integer >= 1, got {batch_size!r}.")
    for text in texts:
        if not isinstance(text, str):
            raise ValueError(f"Each element of `texts` must be a str, got {type(text).__name__}.")

    active_encoder: EncoderBackend = (
        DeterministicMockEncoder() if encoder is None else encoder
    )
    if len(texts) == 0:
        return np.empty((0, active_encoder.dimension), dtype=np.float64)

    batches: list[npt.NDArray[np.float64]] = []
    for start in range(0, len(texts), batch_size):
        chunk = texts[start : start + batch_size]
        encoded = active_encoder.encode_batch(chunk)
        pooled = mean_pool_embeddings(encoded.token_embeddings, encoded.attention_mask)
        if normalize:
            pooled = l2_normalize_rows(pooled)
        batches.append(pooled)

    return np.vstack(batches)


class HuggingFaceEncoderBackend:
    """Adaptador offline/lazy para `(tokenizer, model)` de Hugging Face + PyTorch."""

    def __init__(
        self,
        tokenizer: Any,
        model: Any,
        torch_module: Any,
        *,
        device: str = "cpu",
        max_length: int = 512,
    ) -> None:
        if max_length <= 0:
            raise ValueError(f"`max_length` must be positive, got {max_length}.")
        self._tokenizer = tokenizer
        self._model = model
        self._torch = torch_module
        self._device = device
        self._max_length = max_length
        if hasattr(self._model, "to"):
            self._model.to(device)
        if hasattr(self._model, "eval"):
            self._model.eval()

    @property
    def dimension(self) -> int:
        """Dimensión `hidden_size` del modelo subyacente."""
        config = getattr(self._model, "config", None)
        hidden_size = getattr(config, "hidden_size", None)
        if isinstance(hidden_size, int) and hidden_size > 0:
            return hidden_size
        raise ValueError("Unable to determine positive `config.hidden_size` from HF model.")

    def encode_batch(self, texts: Sequence[str]) -> TokenEncodingBatch:
        """Tokeniza con padding/truncation y ejecuta `model.eval()` bajo `torch.no_grad()`."""
        if hasattr(self._model, "eval"):
            self._model.eval()

        encoded = self._tokenizer(
            list(texts),
            padding=True,
            truncation=True,
            max_length=self._max_length,
            return_tensors="pt",
        )
        moved = {
            key: (val.to(self._device) if hasattr(val, "to") else val)
            for key, val in encoded.items()
        }
        with self._torch.no_grad():
            outputs = self._model(**moved)

        hidden_states = (
            outputs.last_hidden_state if hasattr(outputs, "last_hidden_state") else outputs[0]
        )
        return TokenEncodingBatch(
            token_embeddings=_to_numpy_float64(hidden_states),
            attention_mask=_to_numpy_float64(moved["attention_mask"]),
        )


def load_hf_encoder(
    model_name_or_path: str | Path,
    *,
    local_files_only: bool = True,
    device: str = "cpu",
    max_length: int = 512,
) -> HuggingFaceEncoderBackend:
    """Carga perezosamente `torch` y `transformers` sin requerirlos al importar el módulo."""
    try:
        torch_mod: Any = importlib.import_module("torch")
        transformers_mod: Any = importlib.import_module("transformers")
    except ImportError as exc:
        raise ImportError(
            "Se requieren las dependencias opcionales `torch` y `transformers` para cargar "
            "encoders de Hugging Face. Instálalas con `uv sync --extra retrieval`."
        ) from exc

    model_ref = str(model_name_or_path)
    tokenizer = transformers_mod.AutoTokenizer.from_pretrained(
        model_ref,
        local_files_only=local_files_only,
    )
    model = transformers_mod.AutoModel.from_pretrained(
        model_ref,
        local_files_only=local_files_only,
    )
    return HuggingFaceEncoderBackend(
        tokenizer=tokenizer,
        model=model,
        torch_module=torch_mod,
        device=device,
        max_length=max_length,
    )
