from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SampleCandidate:
    """Single sampled reasoning path and its final extracted answer."""

    answer: str
    reasoning: str
    token_count: int = 1
    sum_logprob: float | None = None


@dataclass(frozen=True, slots=True)
class VoteResult:
    """Result of self-consistency majority voting across sampled paths."""

    winning_answer: str
    vote_counts: dict[str, int]
    total_samples: int
    consensus_ratio: float
    selected_reasonings: list[str]
    samples: list[SampleCandidate]


class ConsistencyModel(Protocol):
    """Client interface capable of sampling independent CoT completions."""

    def generate_sample(
        self,
        prompt: str,
        *,
        temperature: float,
        seed_index: int,
    ) -> SampleCandidate:
        """Return one sampled completion for the given prompt and seed index."""
        ...


class MockConsistencyModel:
    """Deterministic offline test double cycling or scripting candidate answers."""

    def __init__(self, scripted_samples: list[SampleCandidate]) -> None:
        if not scripted_samples:
            raise ValueError("scripted_samples must not be empty")
        self._samples = list(scripted_samples)
        self.calls: list[tuple[str, float, int]] = []

    def generate_sample(
        self,
        prompt: str,
        *,
        temperature: float,
        seed_index: int,
    ) -> SampleCandidate:
        """Record call metadata and return deterministic scripted sample."""
        self.calls.append((prompt, temperature, seed_index))
        return self._samples[seed_index % len(self._samples)]


def compute_length_normalized_prob(sum_logprob: float, token_count: int) -> float:
    """Compute length-normalized geometric probability exp(sum_logprob / token_count)."""
    if token_count <= 0:
        raise ValueError("token_count must be positive")
    if math.isnan(sum_logprob) or math.isinf(sum_logprob) and sum_logprob > 0:
        raise ValueError("sum_logprob must be finite or -inf")
    return math.exp(sum_logprob / token_count)


def normalize_vote_key(answer: str) -> str:
    """Normalize superficial formatting before voting on answers."""
    cleaned = " ".join(answer.strip().split())
    while len(cleaned) >= 2 and (
        cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"', "`"}
    ):
        cleaned = cleaned[1:-1].strip()
    cleaned = cleaned.rstrip(".,;:!")
    return cleaned.strip().lower()


def self_consistency_vote(
    prompt: str,
    client: ConsistencyModel,
    *,
    num_samples: int = 5,
    temperature: float = 0.7,
    early_stop_quorum: int | None = None,
) -> VoteResult:
    """Sample multiple reasoning paths and return the majority-voted answer."""
    if num_samples < 1:
        raise ValueError("num_samples must be at least 1")
    if not (0.0 <= temperature <= 2.0):
        raise ValueError("temperature must be between 0.0 and 2.0")
    if early_stop_quorum is not None and early_stop_quorum < 1:
        raise ValueError("early_stop_quorum must be positive when set")

    samples: list[SampleCandidate] = []
    counts: dict[str, int] = {}
    first_seen: dict[str, int] = {}
    reasonings_by_key: dict[str, list[str]] = {}
    norm_probs_by_key: dict[str, list[float]] = {}

    for idx in range(num_samples):
        candidate = client.generate_sample(prompt, temperature=temperature, seed_index=idx)
        samples.append(candidate)
        key = normalize_vote_key(candidate.answer)
        if not key:
            continue
        if key not in first_seen:
            first_seen[key] = idx
        counts[key] = counts.get(key, 0) + 1
        reasonings_by_key.setdefault(key, []).append(candidate.reasoning)
        if candidate.sum_logprob is not None and candidate.token_count > 0:
            norm_probs_by_key.setdefault(key, []).append(
                compute_length_normalized_prob(candidate.sum_logprob, candidate.token_count)
            )
        if early_stop_quorum is not None and counts[key] >= early_stop_quorum:
            break

    if not counts:
        raise ValueError("All sampled answers normalized to empty strings")

    def rank_key(ans_key: str) -> tuple[int, float, int]:
        probs = norm_probs_by_key.get(ans_key, [])
        mean_prob = sum(probs) / len(probs) if probs else 0.0
        return (counts[ans_key], mean_prob, -first_seen[ans_key])

    winner = max(counts.keys(), key=rank_key)
    total = len(samples)
    return VoteResult(
        winning_answer=winner,
        vote_counts=dict(counts),
        total_samples=total,
        consensus_ratio=counts[winner] / total,
        selected_reasonings=list(reasonings_by_key[winner]),
        samples=samples,
    )
