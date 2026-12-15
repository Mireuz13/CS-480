from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class JudgeVerdict:
    """Structured score parsed from an LLM judge evaluation."""

    score: int
    normalized_score: float
    passed: bool
    reasoning: str
    reference_guided: bool


class JudgeModelClient(Protocol):
    """Client returning JSON verdict text given a rubric prompt."""

    def judge(self, prompt: str) -> str:
        """Evaluate prompt and return JSON string with reasoning and integer score (1-5)."""
        ...


def build_judge_prompt(
    question: str,
    candidate_answer: str,
    rubric: str,
    *,
    reference_answer: str | None = None,
) -> str:
    """Build CoT-first judge prompt optionally incorporating an independent reference answer."""
    raise NotImplementedError("Implement reference-guided CoT judge prompt builder.")


def score_with_judge(
    question: str,
    candidate_answer: str,
    rubric: str,
    client: JudgeModelClient,
    *,
    reference_answer: str | None = None,
    pass_threshold: int = 4,
) -> JudgeVerdict:
    """Call judge model, parse structured score (1..5), and compute pass decision."""
    raise NotImplementedError("Implement structured LLM-as-a-judge scorer.")
