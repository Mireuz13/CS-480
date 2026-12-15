from __future__ import annotations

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
    raise NotImplementedError("Implement length-normalized probability per Wang et al. Eq. 1.")


def normalize_vote_key(answer: str) -> str:
    """Normalize superficial formatting before voting on answers."""
    raise NotImplementedError("Implement canonical key cleanup for voting.")


def self_consistency_vote(
    prompt: str,
    client: ConsistencyModel,
    *,
    num_samples: int = 5,
    temperature: float = 0.7,
    early_stop_quorum: int | None = None,
) -> VoteResult:
    """Sample multiple reasoning paths and return the majority-voted answer.

    Tie-breaking rule:
    1. Highest vote count on normalized key.
    2. Highest mean length-normalized probability across votes for that key.
    3. Earliest normalized key encountered during sampling.
    """
    raise NotImplementedError("Implement majority voting with optional quorum early stopping.")
