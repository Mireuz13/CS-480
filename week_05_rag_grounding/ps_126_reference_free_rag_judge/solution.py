"""#126 — Reference-Free RAG Triad Judge reference solution."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

DiagnosisTag = Literal[
    "pass",
    "parametric_leak",
    "faithfully_useless",
    "context_bloat",
    "honest_abstention",
    "false_abstention",
]

_PROT_RE = re.compile(r"(?:[Vv]?\d+(?:\.\d+)+|ej\.|etc\.|dr\.)", re.I)
_ABSTENTION_MARKERS = (
    "no tengo evidencia",
    "no hay evidencia",
    "no cuento con evidencia",
    "no hay datos suficientes",
    "no puedo responder",
    "insufficient evidence",
    "i don't know",
    "i do not have enough evidence",
)


class TriadJudgeProtocol(Protocol):
    """Protocol providing deterministic or model-based atomic judgments over (q, C, a)."""

    def is_chunk_relevant(self, query: str, chunk: str) -> bool:
        """Return True iff ``chunk`` helps answer ``query``."""
        ...

    def is_claim_supported(self, claim: str, context: Sequence[str]) -> bool:
        """Return True iff ``claim`` is entailed strictly by ``context`` (never external weights)."""
        ...

    def score_answer_relevance(
        self,
        query: str,
        answer: str,
        *,
        is_abstention: bool,
    ) -> float:
        """Return relevance score in [0.0, 1.0] measuring whether ``answer`` satisfies ``query``."""
        ...


@dataclass(frozen=True, slots=True)
class TriadEvaluation:
    """Full reference-free evaluation across Context Relevance, Groundedness, and Answer Relevance."""

    context_relevance: float
    groundedness: float
    answer_relevance: float
    overall_score: float
    passed: bool
    vetoed: bool
    diagnosis: DiagnosisTag
    warnings: tuple[str, ...]
    unsupported_claims: tuple[str, ...]


def split_atomic_claims(answer: str) -> list[str]:
    """Split answer into atomic sentence claims while protecting version numbers and decimals."""
    cleaned = " ".join(answer.strip().split())
    if not cleaned:
        return []
    stash: dict[str, str] = {}

    def _keep(m: re.Match[str]) -> str:
        tok = f"__T{len(stash)}__"
        stash[tok] = m.group(0)
        return tok

    masked = _PROT_RE.sub(_keep, cleaned)
    parts = re.split(r"(?<=[.!?])\s+", masked)
    claims: list[str] = []
    for p in parts:
        s = p.strip()
        if not s:
            continue
        for tok, orig in stash.items():
            s = s.replace(tok, orig)
        claims.append(s)
    return claims


def is_honest_abstention_text(answer: str) -> bool:
    """Detect explicit abstention responses admitting missing evidence."""
    norm = " ".join(answer.strip().lower().split())
    return any(marker in norm for marker in _ABSTENTION_MARKERS)


def _validate_unit_float(val: float, name: str) -> float:
    if isinstance(val, bool) or not math.isfinite(val) or not (0.0 <= val <= 1.0):
        raise ValueError(f"{name} must be finite and in [0.0, 1.0], got {val!r}")
    return float(val)


def evaluate_rag_triad(
    query: str,
    retrieved_chunks: Sequence[str],
    answer: str,
    judge: TriadJudgeProtocol,
    *,
    groundedness_veto_threshold: float = 0.8,
    min_overall_score: float = 0.65,
    bloat_threshold: float = 0.35,
) -> TriadEvaluation:
    """Compute CR, GR, AR and safe non-linear vetoed aggregation."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("answer must be a non-empty string")
    _validate_unit_float(groundedness_veto_threshold, "groundedness_veto_threshold")
    _validate_unit_float(min_overall_score, "min_overall_score")
    _validate_unit_float(bloat_threshold, "bloat_threshold")

    cleaned_q = query.strip()
    cleaned_a = answer.strip()
    chunks = [c for c in retrieved_chunks if isinstance(c, str) and c.strip()]

    # 1. Context Relevance
    if not chunks:
        cr = 0.0
    else:
        rel_hits = sum(1 for ch in chunks if judge.is_chunk_relevant(cleaned_q, ch))
        cr = rel_hits / len(chunks)

    abstaining = is_honest_abstention_text(cleaned_a)
    warnings: list[str] = []

    if chunks and cr < bloat_threshold:
        warnings.append("context_bloat_detected")

    # 2. Groundedness & 3. Answer Relevance
    if abstaining:
        unsupported: list[str] = []
        if cr == 0.0:
            # Honest abstention when context actually lacked useful evidence.
            gr = 1.0
            ar = 1.0
            return TriadEvaluation(
                context_relevance=cr,
                groundedness=gr,
                answer_relevance=ar,
                overall_score=1.0,
                passed=True,
                vetoed=False,
                diagnosis="honest_abstention",
                warnings=tuple(warnings),
                unsupported_claims=(),
            )
        # Context contained relevant info, yet system abstained needlessly (over-abstention).
        gr = 1.0
        ar = 0.0
        warnings.append("abstained_despite_relevant_context")
        return TriadEvaluation(
            context_relevance=cr,
            groundedness=gr,
            answer_relevance=ar,
            overall_score=0.0,
            passed=False,
            vetoed=False,
            diagnosis="false_abstention",
            warnings=tuple(warnings),
            unsupported_claims=(),
        )

    claims = split_atomic_claims(cleaned_a)
    unsupported = [
        claim
        for claim in claims
        if not judge.is_claim_supported(claim, chunks)
    ]
    supported_count = len(claims) - len(unsupported)
    gr = supported_count / len(claims) if claims else 0.0
    ar = _validate_unit_float(
        judge.score_answer_relevance(cleaned_q, cleaned_a, is_abstention=False),
        "answer_relevance",
    )

    # Hard Groundedness Veto Gate prevents fluent parametric leaks from masking GR=0!
    vetoed = gr < groundedness_veto_threshold
    if vetoed or min(gr, ar) <= 0.0:
        overall = min(gr, ar) * 0.25 if vetoed else 0.0
    else:
        # Harmonic blend of (GR, AR) tempered gently by CR when context is severely bloated.
        harmonic_ga = (2.0 * gr * ar) / (gr + ar)
        cr_factor = 1.0 if cr == 0.0 else (0.75 + 0.25 * cr)
        overall = min(1.0, harmonic_ga * cr_factor)

    passed = (not vetoed) and (overall >= min_overall_score)

    diagnosis: DiagnosisTag
    if vetoed:
        diagnosis = "parametric_leak"
    elif ar < 0.5:
        diagnosis = "faithfully_useless"
    elif cr < bloat_threshold:
        diagnosis = "context_bloat"
    else:
        diagnosis = "pass"

    return TriadEvaluation(
        context_relevance=cr,
        groundedness=gr,
        answer_relevance=ar,
        overall_score=overall,
        passed=passed,
        vetoed=vetoed,
        diagnosis=diagnosis,
        warnings=tuple(warnings),
        unsupported_claims=tuple(unsupported),
    )
