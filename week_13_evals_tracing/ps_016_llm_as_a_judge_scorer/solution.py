from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Protocol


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
    if not question.strip():
        raise ValueError("question must not be empty")
    if not (1 <= len(rubric.strip())):
        raise ValueError("rubric must not be empty")

    sections = [
        "Evaluate the candidate answer strictly against the rubric on an integer scale from 1 to 5.",
        f"RUBRIC:\n{rubric.strip()}",
        f"QUESTION:\n{question.strip()}",
    ]
    if reference_answer is not None and reference_answer.strip():
        sections.append(f"REFERENCE_ANSWER:\n{reference_answer.strip()}")
    sections.append(f"CANDIDATE_ANSWER:\n{candidate_answer.strip()}")
    sections.append(
        'Explain your reasoning first, then return valid JSON only: {"reasoning": "...", "score": <1..5>}.'
    )
    return "\n\n".join(sections)


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", flags=re.DOTALL | re.IGNORECASE)


def _parse_judge_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    m = _FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    data = json.loads(text)
    if not isinstance(data, dict) or "score" not in data:
        raise ValueError("Judge response JSON must contain integer 'score'")
    return data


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
    if not (1 <= pass_threshold <= 5):
        raise ValueError("pass_threshold must be between 1 and 5")

    prompt = build_judge_prompt(
        question,
        candidate_answer,
        rubric,
        reference_answer=reference_answer,
    )
    raw = client.judge(prompt)
    parsed = _parse_judge_json(raw)

    raw_score = parsed["score"]
    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
        raise ValueError(f"Invalid score type: {raw_score!r}")
    score = int(raw_score)
    if not (1 <= score <= 5):
        raise ValueError(f"Score out of valid range 1..5: {score}")

    reasoning = str(parsed.get("reasoning", "")).strip()
    return JudgeVerdict(
        score=score,
        normalized_score=(score - 1) / 4.0,
        passed=score >= pass_threshold,
        reasoning=reasoning,
        reference_guided=bool(reference_answer and reference_answer.strip()),
    )
