"""Solución de referencia para #68: Pick the Examples That Fit the Question."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx

_TOKEN_RE = re.compile(r"\w+")


@dataclass(frozen=True, slots=True)
class FewShotExample:
    """Ejemplo few-shot candidato almacenado en el banco de ejemplos."""

    example_id: str
    input_text: str
    output_text: str
    tags: tuple[str, ...] = ()

    def render(self) -> str:
        """Renderiza el par entrada/salida en texto plano determinista."""
        return f"Input: {self.input_text}\nOutput: {self.output_text}"


@dataclass(frozen=True, slots=True)
class ScoredExample:
    """Ejemplo seleccionado junto con su puntuación de relevancia y costo en tokens."""

    example: FewShotExample
    score: float
    tokens: int


@dataclass(frozen=True, slots=True)
class SelectionResult:
    """Resultado de la selección dinámica few-shot bajo presupuesto de tokens."""

    selected: tuple[ScoredExample, ...]
    total_tokens: int
    skipped_over_budget: int
    skipped_duplicates: int
    skipped_low_score: int


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Protocolo inyectable para calcular vectores densos de una lista de textos."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Retorna un vector float por cada texto en el mismo orden."""
        ...


def tokenize_lexical(text: str) -> list[str]:
    """Extrae tokens alfanuméricos normalizados en minúsculas."""
    if not isinstance(text, str):
        raise ValueError("`text` must be a string.")
    return _TOKEN_RE.findall(text.lower())


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Calcula similitud coseno entre dos vectores de igual dimensión."""
    if len(vec_a) != len(vec_b):
        raise ValueError("Vectors must have identical dimensions for cosine similarity.")
    if not vec_a:
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
    norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    raw = dot / (norm_a * norm_b)
    return max(-1.0, min(1.0, raw))


def lexical_similarity(query: str, candidate: str) -> float:
    """Calcula similitud coseno sobre frecuencias de tokens léxicos en `[0.0, 1.0]`."""
    tokens_q = tokenize_lexical(query)
    tokens_c = tokenize_lexical(candidate)
    if not tokens_q or not tokens_c:
        return 0.0
    counts_q = Counter(tokens_q)
    counts_c = Counter(tokens_c)
    common = set(counts_q) & set(counts_c)
    dot = sum(counts_q[tok] * counts_c[tok] for tok in common)
    if dot == 0:
        return 0.0
    norm_q = math.sqrt(sum(v * v for v in counts_q.values()))
    norm_c = math.sqrt(sum(v * v for v in counts_c.values()))
    return max(0.0, min(1.0, dot / (norm_q * norm_c)))


def estimate_example_tokens(example: FewShotExample) -> int:
    """Estima tokens de un ejemplo (`4 + math.ceil(len(example.render()) / 4)`)."""
    return 4 + math.ceil(len(example.render()) / 4)


class OpenAIEmbeddingProvider:
    """Cliente HTTP de embeddings compatible con `POST /embeddings`."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "text-embedding-3-small",
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("`api_key` must be a non-empty string.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("`model` must be a non-empty string.")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("`base_url` must be a non-empty string.")
        if isinstance(timeout, bool) or timeout <= 0.0:
            raise ValueError("`timeout` must be positive.")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self._transport = transport

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Solicita embeddings al endpoint `/embeddings` ordenando por `index`."""
        if not texts:
            return []
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "input": list(texts),
        }
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/embeddings",
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ValueError(f"Embedding HTTP request failed: {exc}") from exc

        if response.status_code >= 400:
            raise ValueError(
                f"Embedding endpoint returned HTTP {response.status_code}: {response.text}"
            )

        try:
            body = response.json()
            data_items = body["data"]
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"Unexpected embeddings response format: {exc}") from exc

        if not isinstance(data_items, list) or len(data_items) != len(texts):
            raise ValueError("Embeddings response length does not match input texts count.")

        ordered = sorted(data_items, key=lambda item: int(item["index"]))
        vectors: list[list[float]] = []
        for item in ordered:
            raw_vec = item.get("embedding")
            if not isinstance(raw_vec, list):
                raise ValueError("Each embedding item must contain a numeric list.")
            vectors.append([float(x) for x in raw_vec])
        return vectors


@dataclass(frozen=True, slots=True)
class _Candidate:
    example: FewShotExample
    orig_index: int
    score: float
    tokens: int
    vector: list[float] | None = None


def _candidate_similarity(cand_a: _Candidate, cand_b: _Candidate) -> float:
    if cand_a.vector is not None and cand_b.vector is not None:
        return cosine_similarity(cand_a.vector, cand_b.vector)
    return lexical_similarity(cand_a.example.input_text, cand_b.example.input_text)


def select_dynamic_few_shot(
    query: str,
    examples: Sequence[FewShotExample],
    *,
    token_budget: int,
    max_examples: int = 4,
    min_score: float = 0.0,
    diversity_lambda: float | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    token_counter: Callable[[FewShotExample], int] | None = None,
) -> SelectionResult:
    """Selecciona ejemplos few-shot relevantes sin duplicados ni exceder `token_budget`."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("`query` must be a non-empty string.")
    if isinstance(token_budget, bool) or token_budget < 0:
        raise ValueError("`token_budget` must be a non-negative integer.")
    if isinstance(max_examples, bool) or max_examples < 0:
        raise ValueError("`max_examples` must be a non-negative integer.")
    if isinstance(min_score, bool) or not (-1.0 <= float(min_score) <= 1.0):
        raise ValueError("`min_score` must be between -1.0 and 1.0.")
    if diversity_lambda is not None and (
        isinstance(diversity_lambda, bool) or not (0.0 <= float(diversity_lambda) <= 1.0)
    ):
        raise ValueError("`diversity_lambda` must be between 0.0 and 1.0.")

    if not examples:
        return SelectionResult(
            selected=(),
            total_tokens=0,
            skipped_over_budget=0,
            skipped_duplicates=0,
            skipped_low_score=0,
        )

    seen_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    unique_examples: list[tuple[int, FewShotExample]] = []
    skipped_duplicates = 0

    for idx, ex in enumerate(examples):
        id_key = ex.example_id.strip().casefold()
        pair_key = (ex.input_text.strip().casefold(), ex.output_text.strip().casefold())
        if id_key in seen_ids or pair_key in seen_pairs:
            skipped_duplicates += 1
            continue
        seen_ids.add(id_key)
        seen_pairs.add(pair_key)
        unique_examples.append((idx, ex))

    if max_examples == 0 or token_budget == 0 or not unique_examples:
        return SelectionResult(
            selected=(),
            total_tokens=0,
            skipped_over_budget=0,
            skipped_duplicates=skipped_duplicates,
            skipped_low_score=0,
        )

    vectors: list[list[float]] | None = None
    query_vec: list[float] | None = None
    if embedding_provider is not None:
        all_texts = [query, *(ex.input_text for _, ex in unique_examples)]
        embedded = embedding_provider.embed(all_texts)
        if len(embedded) != len(all_texts):
            raise ValueError("EmbeddingProvider returned unexpected number of vectors.")
        query_vec = embedded[0]
        vectors = embedded[1:]

    counter = token_counter or estimate_example_tokens
    candidates: list[_Candidate] = []
    skipped_low_score = 0

    for pos, (orig_idx, ex) in enumerate(unique_examples):
        if vectors is not None and query_vec is not None:
            vec = vectors[pos]
            score = cosine_similarity(query_vec, vec)
        else:
            vec = None
            searchable = f"{ex.input_text} {' '.join(ex.tags)}".strip()
            score = lexical_similarity(query, searchable)

        if score < min_score:
            skipped_low_score += 1
            continue

        tokens = counter(ex)
        if tokens < 0:
            raise ValueError("Token count for an example cannot be negative.")
        candidates.append(
            _Candidate(
                example=ex,
                orig_index=orig_idx,
                score=score,
                tokens=tokens,
                vector=vec,
            )
        )

    selected_candidates: list[_Candidate] = []
    used_tokens = 0
    skipped_over_budget = 0

    if diversity_lambda is None:
        ordered = sorted(candidates, key=lambda c: (-c.score, c.orig_index))
        for cand in ordered:
            if len(selected_candidates) >= max_examples:
                break
            if used_tokens + cand.tokens <= token_budget:
                selected_candidates.append(cand)
                used_tokens += cand.tokens
            else:
                skipped_over_budget += 1
    else:
        lam = float(diversity_lambda)
        remaining = list(candidates)
        while remaining and len(selected_candidates) < max_examples:
            affordable: list[_Candidate] = []
            for cand in remaining:
                if used_tokens + cand.tokens <= token_budget:
                    affordable.append(cand)
                else:
                    skipped_over_budget += 1
            remaining = affordable
            if not remaining:
                break

            if not selected_candidates:
                best = max(remaining, key=lambda c: (c.score, -c.orig_index))
            else:
                def _mmr_key(cand: _Candidate) -> tuple[float, float, int]:
                    max_sim = max(
                        _candidate_similarity(cand, chosen) for chosen in selected_candidates
                    )
                    mmr_score = lam * cand.score - (1.0 - lam) * max_sim
                    return (mmr_score, cand.score, -cand.orig_index)

                best = max(remaining, key=_mmr_key)

            selected_candidates.append(best)
            used_tokens += best.tokens
            remaining.remove(best)

    return SelectionResult(
        selected=tuple(
            ScoredExample(example=c.example, score=c.score, tokens=c.tokens)
            for c in selected_candidates
        ),
        total_tokens=used_tokens,
        skipped_over_budget=skipped_over_budget,
        skipped_duplicates=skipped_duplicates,
        skipped_low_score=skipped_low_score,
    )


def format_few_shot_messages(
    query: str,
    selected: Sequence[ScoredExample],
    *,
    system_instruction: str = "Follow the input/output pattern shown in the examples.",
) -> list[dict[str, str]]:
    """Ensambla mensajes `system`, pares `user`/`assistant` de ejemplos y `user` final."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("`query` must be a non-empty string.")
    messages: list[dict[str, str]] = []
    if system_instruction.strip():
        messages.append({"role": "system", "content": system_instruction.strip()})
    for item in selected:
        messages.append({"role": "user", "content": item.example.input_text})
        messages.append({"role": "assistant", "content": item.example.output_text})
    messages.append({"role": "user", "content": query})
    return messages
