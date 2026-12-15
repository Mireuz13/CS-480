"""#74 — Per-Sentence Citation and Entailment Verifier reference solution."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

SentenceStatus = Literal[
    "supported",
    "abstention",
    "missing_citation",
    "phantom_citation",
    "unsupported_claim",
]

_DEFAULT_ABBREVS = (
    "ej.",
    "dr.",
    "dra.",
    "sr.",
    "sra.",
    "etc.",
    "vs.",
    "aprox.",
    "pág.",
    "u.s.",
    "ee.uu.",
    "e.g.",
    "i.e.",
)
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_DOC_ID_RE = re.compile(r"[A-Za-z0-9_.:-]+")
_VERSION_OR_DECIMAL_RE = re.compile(r"(?:[Vv]?\d+(?:\.\d+)+)")
_URL_RE = re.compile(r"https?://\S+")
_ABSTENTION_PREFIXES = (
    "no tengo evidencia",
    "no hay evidencia",
    "no hay datos suficientes",
    "no se cuenta con información",
    "no puedo responder",
    "i do not have enough evidence",
    "insufficient evidence",
    "cannot verify",
)


class EntailmentCheckerProtocol(Protocol):
    """Protocol for offline/live natural-language inference support verification."""

    def is_supported(self, claim: str, combined_evidence: str) -> bool:
        """Return True iff ``combined_evidence`` entails ``claim``."""
        ...


@dataclass(frozen=True, slots=True)
class SentenceCheckResult:
    """Verification outcome for a single extracted sentence."""

    index: int
    raw_sentence: str
    claim_text: str
    cited_ids: tuple[str, ...]
    phantom_ids: tuple[str, ...]
    status: SentenceStatus
    supported: bool


@dataclass(frozen=True, slots=True)
class CitationAuditReport:
    """Full per-sentence grounding audit across a model answer."""

    all_passed: bool
    factual_sentence_count: int
    supported_factual_count: int
    support_ratio: float
    phantom_citations: tuple[str, ...]
    sentence_results: tuple[SentenceCheckResult, ...]


def split_sentences(text: str, extra_abbreviations: Sequence[str] = ()) -> list[str]:
    """Split text into sentences while protecting versions, decimals, URLs, and abbreviations."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []

    placeholders: dict[str, str] = {}

    def _stash(match: re.Match[str]) -> str:
        token = f"__PROT_{len(placeholders)}__"
        placeholders[token] = match.group(0)
        return token

    protected = _URL_RE.sub(_stash, cleaned)
    protected = _VERSION_OR_DECIMAL_RE.sub(_stash, protected)

    all_abbrevs = list(_DEFAULT_ABBREVS) + [a.lower() for a in extra_abbreviations if a]
    # Sort longest first so multi-dot abbreviations like ee.uu. are masked before shorter parts.
    for abbr in sorted(set(all_abbrevs), key=len, reverse=True):
        pattern = re.compile(re.escape(abbr), flags=re.IGNORECASE)
        protected = pattern.sub(_stash, protected)

    # Split after sentence-ending punctuation followed by whitespace and uppercase/digit/quote/bracket.
    raw_parts = re.split(r"(?<=[.!?])\s+(?=[\"'¿¡(\[]?[A-ZÁÉÍÓÚÑ0-9])", protected)
    restored: list[str] = []
    for part in raw_parts:
        s = part.strip()
        if not s:
            continue
        for token, orig in placeholders.items():
            s = s.replace(token, orig)
        restored.append(s)
    return restored


def _extract_citations_and_strip(sentence: str) -> tuple[tuple[str, ...], str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for body in _BRACKET_RE.findall(sentence):
        for piece in body.split(","):
            tok = piece.strip()
            if tok and _DOC_ID_RE.fullmatch(tok) and tok not in seen:
                seen.add(tok)
                ordered.append(tok)
    claim = _BRACKET_RE.sub("", sentence)
    claim = re.sub(r"\s+([.,;!?])", r"\1", claim)
    claim = " ".join(claim.split()).strip()
    return tuple(ordered), claim


def is_abstention_or_boilerplate(sentence: str) -> bool:
    """Return True for non-factual abstention statements that should not require a doc citation."""
    normalized = " ".join(sentence.strip().lower().split())
    return any(normalized.startswith(prefix) for prefix in _ABSTENTION_PREFIXES)


def verify_sentence_citations(
    answer: str,
    retrieved_docs: Mapping[str, str],
    entailment_checker: EntailmentCheckerProtocol,
    *,
    extra_abbreviations: Sequence[str] = (),
) -> CitationAuditReport:
    """Audit every sentence for valid citations and joint-passage entailment."""
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("answer must be a non-empty string")

    sentences = split_sentences(answer, extra_abbreviations=extra_abbreviations)
    results: list[SentenceCheckResult] = []
    all_phantoms: list[str] = []
    seen_phantoms: set[str] = set()
    factual_count = 0
    supported_factual = 0

    for idx, sent in enumerate(sentences):
        cited_ids, claim = _extract_citations_and_strip(sent)
        phantoms = tuple(cid for cid in cited_ids if cid not in retrieved_docs)
        for p in phantoms:
            if p not in seen_phantoms:
                seen_phantoms.add(p)
                all_phantoms.append(p)

        if not cited_ids and is_abstention_or_boilerplate(claim):
            results.append(
                SentenceCheckResult(
                    index=idx,
                    raw_sentence=sent,
                    claim_text=claim,
                    cited_ids=(),
                    phantom_ids=(),
                    status="abstention",
                    supported=True,
                )
            )
            continue

        factual_count += 1
        if not cited_ids:
            results.append(
                SentenceCheckResult(
                    index=idx,
                    raw_sentence=sent,
                    claim_text=claim,
                    cited_ids=(),
                    phantom_ids=(),
                    status="missing_citation",
                    supported=False,
                )
            )
            continue

        if phantoms:
            results.append(
                SentenceCheckResult(
                    index=idx,
                    raw_sentence=sent,
                    claim_text=claim,
                    cited_ids=cited_ids,
                    phantom_ids=phantoms,
                    status="phantom_citation",
                    supported=False,
                )
            )
            continue

        combined_evidence = "\n".join(retrieved_docs[cid] for cid in cited_ids)
        is_entailed = bool(entailment_checker.is_supported(claim, combined_evidence))
        if is_entailed:
            supported_factual += 1
            status: SentenceStatus = "supported"
        else:
            status = "unsupported_claim"
        results.append(
            SentenceCheckResult(
                index=idx,
                raw_sentence=sent,
                claim_text=claim,
                cited_ids=cited_ids,
                phantom_ids=(),
                status=status,
                supported=is_entailed,
            )
        )

    ratio = (
        1.0
        if factual_count == 0
        else supported_factual / factual_count
    )
    all_passed = all(r.supported for r in results)
    return CitationAuditReport(
        all_passed=all_passed,
        factual_sentence_count=factual_count,
        supported_factual_count=supported_factual,
        support_ratio=ratio,
        phantom_citations=tuple(all_phantoms),
        sentence_results=tuple(results),
    )
