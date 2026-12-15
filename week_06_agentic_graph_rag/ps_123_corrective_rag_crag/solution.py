"""#123 — Corrective Retrieval-Augmented Generation (CRAG) reference solution."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

CRAGVerdict = Literal["correct", "ambiguous", "incorrect"]

_VER_DEC_RE = re.compile(r"(?:[Vv]?\d+(?:\.\d+)+)")


@dataclass(frozen=True, slots=True)
class RetrievedPassage:
    """Initial local document candidate."""

    doc_id: str
    text: str


@dataclass(frozen=True, slots=True)
class KnowledgeStrip:
    """Refined atomic text strip kept in final context."""

    source_id: str
    origin: Literal["local", "external"]
    text: str
    relevance_score: float


class RetrievalEvaluatorProtocol(Protocol):
    """Protocol grading retrieved passages and individual atomic strips."""

    def score_passage(self, query: str, passage: RetrievedPassage) -> float:
        """Return relevance score in [0.0, 1.0]."""
        ...

    def score_strip(self, query: str, strip_text: str) -> float:
        """Return atomic strip relevance score in [0.0, 1.0]."""
        ...


class ExternalWebFallbackProtocol(Protocol):
    """Protocol for rewriting query and fetching external fallback passages."""

    def rewrite_query(self, query: str) -> str:
        """Rewrite query optimized for external web/knowledge lookup."""
        ...

    def search_external(self, rewritten_query: str) -> Sequence[RetrievedPassage]:
        """Return external fallback passages."""
        ...


@dataclass(frozen=True, slots=True)
class CRAGOutput:
    """Result of CRAG grading, purging, external correction, and recomposition."""

    verdict: CRAGVerdict
    used_local_docs: bool
    used_external_search: bool
    rewritten_query: str | None
    kept_strips: tuple[KnowledgeStrip, ...]
    recomposed_context: str


def _validate_unit(val: float, name: str) -> float:
    if isinstance(val, bool) or not math.isfinite(val) or not (0.0 <= val <= 1.0):
        raise ValueError(f"{name} must be finite in [0.0, 1.0], got {val!r}")
    return float(val)


def grade_retrieval(
    passage_scores: Sequence[float],
    *,
    upper_threshold: float = 0.70,
    lower_threshold: float = 0.30,
) -> CRAGVerdict:
    """Classify retrieval batch into 'correct', 'ambiguous', or 'incorrect'."""
    up = _validate_unit(upper_threshold, "upper_threshold")
    low = _validate_unit(lower_threshold, "lower_threshold")
    if low > up:
        raise ValueError("lower_threshold must be <= upper_threshold")
    if not passage_scores:
        return "incorrect"
    validated = [_validate_unit(s, "passage_score") for s in passage_scores]
    if any(s >= up for s in validated):
        return "correct"
    if all(s < low for s in validated):
        return "incorrect"
    return "ambiguous"


def split_into_strips(text: str) -> list[str]:
    """Decompose a passage into clean atomic sentence/line strips."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []
    stash: dict[str, str] = {}

    def _keep(m: re.Match[str]) -> str:
        tok = f"__DEC{len(stash)}__"
        stash[tok] = m.group(0)
        return tok

    masked = _VER_DEC_RE.sub(_keep, cleaned)
    raw = re.split(r"(?<=[.!?])\s+", masked)
    strips: list[str] = []
    for part in raw:
        s = part.strip()
        if not s:
            continue
        for tok, orig in stash.items():
            s = s.replace(tok, orig)
        strips.append(s)
    return strips


def _refine_passages(
    query: str,
    passages: Sequence[RetrievedPassage],
    origin: Literal["local", "external"],
    evaluator: RetrievalEvaluatorProtocol,
    strip_threshold: float,
) -> list[KnowledgeStrip]:
    strips: list[KnowledgeStrip] = []
    for passage in passages:
        for raw_strip in split_into_strips(passage.text):
            score = _validate_unit(evaluator.score_strip(query, raw_strip), "strip_score")
            if score >= strip_threshold:
                strips.append(
                    KnowledgeStrip(
                        source_id=passage.doc_id,
                        origin=origin,
                        text=raw_strip,
                        relevance_score=score,
                    )
                )
    return strips


def run_crag(
    query: str,
    local_passages: Sequence[RetrievedPassage],
    evaluator: RetrievalEvaluatorProtocol,
    external_fallback: ExternalWebFallbackProtocol,
    *,
    upper_threshold: float = 0.70,
    lower_threshold: float = 0.30,
    strip_threshold: float = 0.50,
) -> CRAGOutput:
    """Execute CRAG grading, knowledge refinement, and corrective external fallback."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    _validate_unit(strip_threshold, "strip_threshold")

    cleaned_q = query.strip()
    scores = [
        _validate_unit(evaluator.score_passage(cleaned_q, p), "passage_score")
        for p in local_passages
    ]
    verdict = grade_retrieval(
        scores,
        upper_threshold=upper_threshold,
        lower_threshold=lower_threshold,
    )

    kept_strips: list[KnowledgeStrip] = []
    used_local = False
    used_external = False
    rewritten_q: str | None = None

    if verdict in ("correct", "ambiguous"):
        passing_local = [
            p
            for p, s in zip(local_passages, scores, strict=True)
            if s >= lower_threshold
        ]
        if passing_local:
            kept_strips.extend(
                _refine_passages(
                    cleaned_q, passing_local, "local", evaluator, strip_threshold
                )
            )
            used_local = True

    if verdict in ("incorrect", "ambiguous"):
        used_external = True
        rewritten = external_fallback.rewrite_query(cleaned_q).strip() or cleaned_q
        rewritten_q = rewritten
        ext_passages = external_fallback.search_external(rewritten)
        kept_strips.extend(
            _refine_passages(
                cleaned_q, ext_passages, "external", evaluator, strip_threshold
            )
        )

    kept_strips.sort(key=lambda ks: (-ks.relevance_score, ks.origin, ks.source_id))
    recomposed = "\n".join(f"[{ks.source_id}] {ks.text}" for ks in kept_strips)

    return CRAGOutput(
        verdict=verdict,
        used_local_docs=used_local,
        used_external_search=used_external,
        rewritten_query=rewritten_q,
        kept_strips=tuple(kept_strips),
        recomposed_context=recomposed,
    )
