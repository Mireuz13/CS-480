"""#06: Generate Embeddings with Hugging Face (ps_006_generate_hf_embeddings).

Semana: week_03_retrieval_basics
Modo: implement | Stack: pytorch (offline-first con NumPy) | Dificultad: medium

Implementa las funciones y adaptadores públicos respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_006_generate_hf_embeddings/test_solution.py -v
"""
from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import numpy as np
import numpy.typing as npt

_TOKEN_RE = re.compile(r"\w+")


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
    """Encoder offline determinista que simula `last_hidden_state` + `<pad>` no nulo.

    Nota pedagógica: las posiciones de padding (`attention_mask == 0`) se rellenan
    deliberadamente con `pad_fill_value` (por defecto `9.0`) para reflejar que en
    un Transformer real los tokens `<pad>` NO valen cero.
    """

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


def mean_pool_embeddings(
    token_embeddings: npt.ArrayLike,
    attention_mask: npt.ArrayLike,
) -> npt.NDArray[np.float64]:
    """Aplica *masked mean pooling* sobre `(B, T, D)` usando `attention_mask` `(B, T)`.

    Reglas:
    - Acepta arreglos NumPy, listas o tensores compatibles (p.ej. `torch.Tensor` con `.detach()`).
    - Multiplica cada vector de token por su máscara expandida `(B, T, 1)` antes de sumar.
    - Divide entre `max(sum(mask), 1e-9)` para evitar `0 / 0 = NaN` cuando toda la máscara es 0.

    Ejemplo:
        >>> emb = [[[3.0, 0.0], [1.0, 4.0], [8.0, 8.0]]]
        >>> mask = [[1, 1, 0]]
        >>> mean_pool_embeddings(emb, mask).tolist()
        [[2.0, 2.0]]

    Raises:
        ValueError: Si `token_embeddings` no es 3D con `D > 0`, `attention_mask` no es 2D,
            las formas `(B, T)` no coinciden, hay valores no finitos o pesos negativos en máscara.
    """
    raise NotImplementedError("TODO: Implementa mean_pool_embeddings en starter.py")


def l2_normalize_rows(matrix: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """Normaliza L2 cada fila de una matriz 2D `(B, D)` de forma segura ante norma cero.

    Reglas:
    - Cada fila con norma > 0 queda con norma euclidiana `1.0`.
    - Filas con norma `0.0` permanecen en `0.0` sin emitir `NaN` ni `RuntimeWarning`.

    Raises:
        ValueError: Si `matrix` no es 2D, `D == 0` o contiene valores no finitos.
    """
    raise NotImplementedError("TODO: Implementa l2_normalize_rows en starter.py")


def embed_texts(
    texts: Sequence[str],
    encoder: EncoderBackend | None = None,
    *,
    batch_size: int = 32,
    normalize: bool = True,
) -> npt.NDArray[np.float64]:
    """Genera embeddings `(N, D)` por lotes aplicando masked mean pooling y L2 opcional.

    Args:
        texts: Secuencia de textos de entrada.
        encoder: Backend compatible con `EncoderBackend`. Si es `None`, usa `DeterministicMockEncoder()`.
        batch_size: Tamaño de lote (`>= 1`).
        normalize: Si `True`, aplica `l2_normalize_rows` sobre cada lote.

    Returns:
        Matriz `np.float64` de forma `(len(texts), encoder.dimension)`.

    Raises:
        ValueError: Si `batch_size < 1` o algún elemento de `texts` no es `str`.
    """
    raise NotImplementedError("TODO: Implementa embed_texts en starter.py")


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
        """Inicializa el adaptador con dependencias ya resueltas e inyectables."""
        raise NotImplementedError("TODO: Implementa HuggingFaceEncoderBackend.__init__ en starter.py")

    @property
    def dimension(self) -> int:
        """Dimensión `hidden_size` del modelo subyacente."""
        raise NotImplementedError("TODO: Implementa HuggingFaceEncoderBackend.dimension en starter.py")

    def encode_batch(self, texts: Sequence[str]) -> TokenEncodingBatch:
        """Tokeniza con padding/truncation y ejecuta `model.eval()` bajo `torch.no_grad()`."""
        raise NotImplementedError("TODO: Implementa HuggingFaceEncoderBackend.encode_batch en starter.py")


def load_hf_encoder(
    model_name_or_path: str | Path,
    *,
    local_files_only: bool = True,
    device: str = "cpu",
    max_length: int = 512,
) -> HuggingFaceEncoderBackend:
    """Carga perezosamente `torch` y `transformers` sin requerirlos al importar el módulo.

    Raises:
        ImportError: Si `torch` o `transformers` no están instalados (sugiere `uv sync --extra retrieval`).
    """
    raise NotImplementedError("TODO: Implementa load_hf_encoder en starter.py")
