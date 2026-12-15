from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

VotingMode = Literal["majority", "length_normalized_sum", "unnormalized_sum"]


@dataclass(frozen=True, slots=True)
class ReasoningSample:
    """One sampled CoT output with raw answer and log-probability statistics."""

    reasoning: str
    raw_answer: str
    logprob_sum: float = 0.0
    token_count: int = 1


@dataclass(frozen=True, slots=True)
class AggregatedAnswer:
    """Result after canonicalizing answers and margining over reasoning paths."""

    canonical_answer: str
    winning_strategy: VotingMode
    raw_counts: dict[str, int]
    canonical_counts: dict[str, int]
    weighted_scores: dict[str, float]


_BOXED_RE = re.compile(r"\\boxed\{([^{}]+)\}")
_PREFIX_RE = re.compile(
    r"^(?:final\s+answer|answer|respuesta)\s*[:=-]\s*",
    flags=re.IGNORECASE,
)
_NUMERIC_RE = re.compile(r"^([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)$")


def _normalize_decimal_str(num_text: str) -> str:
    clean = num_text.replace(",", "")
    try:
        dec = Decimal(clean).normalize()
    except InvalidOperation:
        return num_text
    if dec == 0:
        return "0"
    rendered = format(dec, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def canonicalize_answer(raw_answer: str) -> str:
    """Normalize prefixes, currency/thousands formatting, decimals, and casing."""
    text = raw_answer.strip()
    if "####" in text:
        text = text.rsplit("####", 1)[-1].strip()
    boxed = _BOXED_RE.search(text)
    if boxed:
        text = boxed.group(1).strip()
    text = _PREFIX_RE.sub("", text).strip()
    text = text.strip().rstrip(".;,!")
    while len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"', "`"}:
        text = text[1:-1].strip()

    is_percent = text.endswith("%")
    core = text[:-1].strip() if is_percent else text
    core = re.sub(r"\bUSD\b", "", core, flags=re.IGNORECASE).strip()
    core = core.replace("$", "").strip()

    if _NUMERIC_RE.match(core):
        norm_num = _normalize_decimal_str(core)
        return f"{norm_num}%" if is_percent else norm_num

    collapsed = " ".join(text.split()).lower().rstrip(".;,!")
    return collapsed


def aggregate_reasoning_paths(
    samples: Sequence[ReasoningSample],
    *,
    mode: VotingMode = "majority",
) -> AggregatedAnswer:
    """Margin out reasoning paths by aggregating over canonicalized answers."""
    if not samples:
        raise ValueError("samples must not be empty")
    if mode not in {"majority", "length_normalized_sum", "unnormalized_sum"}:
        raise ValueError(f"Unsupported voting mode: {mode}")

    raw_counts = dict(Counter(s.raw_answer.strip() for s in samples))
    canonical_counts: dict[str, int] = defaultdict(int)
    weighted_scores: dict[str, float] = defaultdict(float)
    first_seen: dict[str, int] = {}

    for idx, sample in enumerate(samples):
        if sample.token_count <= 0:
            raise ValueError("token_count must be positive")
        canon = canonicalize_answer(sample.raw_answer)
        if not canon:
            continue
        if canon not in first_seen:
            first_seen[canon] = idx
        canonical_counts[canon] += 1
        if mode == "majority":
            weighted_scores[canon] += 1.0
        elif mode == "length_normalized_sum":
            weighted_scores[canon] += math.exp(sample.logprob_sum / sample.token_count)
        else:
            weighted_scores[canon] += math.exp(sample.logprob_sum)

    if not canonical_counts:
        raise ValueError("No non-empty canonical answers found")

    winner = max(
        weighted_scores.keys(),
        key=lambda k: (weighted_scores[k], canonical_counts[k], -first_seen[k]),
    )
    return AggregatedAnswer(
        canonical_answer=winner,
        winning_strategy=mode,
        raw_counts=raw_counts,
        canonical_counts=dict(canonical_counts),
        weighted_scores=dict(weighted_scores),
    )


def compare_voting_strategies(samples: Sequence[ReasoningSample]) -> dict[str, str]:
    """Compare raw-string majority vs canonical voting strategies (Table 1)."""
    if not samples:
        raise ValueError("samples must not be empty")
    raw_counts: dict[str, int] = defaultdict(int)
    first_raw: dict[str, int] = {}
    for idx, sample in enumerate(samples):
        key = sample.raw_answer.strip()
        if key not in first_raw:
            first_raw[key] = idx
        raw_counts[key] += 1
    raw_winner = max(raw_counts.keys(), key=lambda k: (raw_counts[k], -first_raw[k]))

    return {
        "raw_majority": raw_winner,
        "majority": aggregate_reasoning_paths(samples, mode="majority").canonical_answer,
        "length_normalized_sum": aggregate_reasoning_paths(
            samples, mode="length_normalized_sum"
        ).canonical_answer,
        "unnormalized_sum": aggregate_reasoning_paths(
            samples, mode="unnormalized_sum"
        ).canonical_answer,
    }
