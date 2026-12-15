"""MP4B (Proyecto 07): Vectorless Structural RAG System on Jev reference solution."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

_TECH_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_.-]*[a-z0-9]|[a-z0-9]")
_ATX_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")


@dataclass(frozen=True, slots=True)
class JevDocument:
    """Structured Markdown document ingested into the Vectorless Jev store."""

    doc_id: str
    markdown: str
    tenant: str = "public"
    category: str = "general"


@dataclass(frozen=True, slots=True)
class HierarchicalSection:
    """Single structural section parsed from heading hierarchy."""

    section_id: str
    doc_id: str
    parent_section_id: str | None
    title: str
    section_path: tuple[str, ...]
    level: int
    body: str
    tenant: str
    category: str
    token_count: int


@dataclass(frozen=True, slots=True)
class StructuralHit:
    """Scored section returned by the Vectorless structural index."""

    section: HierarchicalSection
    score: float
    body_bm25: float
    heading_boost: float


@dataclass(frozen=True, slots=True)
class VectorlessDraft:
    """Draft response returned by the Jev answer model."""

    answer: str
    cited_section_ids: tuple[str, ...]
    followup_query: str | None = None
    abstained: bool = False


class VectorlessAnswerModelProtocol(Protocol):
    """Protocol for offline/live structural cross-reference follow-up and synthesis."""

    def suggest_followup(
        self, query: str, initial_hits: Sequence[StructuralHit]
    ) -> str | None:
        """Return optional structural cross-reference query for Hop-2 lookup, or None."""
        ...

    def synthesize(
        self, query: str, context_sections: Sequence[HierarchicalSection]
    ) -> VectorlessDraft:
        """Synthesize grounded answer citing retrieved section_id references."""
        ...


@dataclass(frozen=True, slots=True)
class VectorlessRAGResult:
    """Verified end-to-end result of the Vectorless RAG query."""

    query: str
    abstained: bool
    answer: str
    cited_section_ids: tuple[str, ...]
    selected_section_ids: tuple[str, ...]
    hops_executed: int
    total_context_tokens: int


def tokenize_technical(text: str) -> list[str]:
    """Tokenize preserving underscores, dots, and technical identifiers in lowercase."""
    raw_tokens = _TECH_TOKEN_RE.findall(text.lower())
    out: list[str] = []
    for tok in raw_tokens:
        out.append(tok)
        # Also emit sub-parts of snake/kebab/dotted identifiers for partial recall
        if "_" in tok or "-" in tok or "." in tok:
            for sub in re.split(r"[_.-]+", tok):
                if sub and sub != tok:
                    out.append(sub)
    return out


def _estimate_tokens(text: str, chars_per_token: int) -> int:
    return max(1, math.ceil(len(text.strip()) / chars_per_token))


def parse_hierarchical_sections(
    doc: JevDocument,
    *,
    chars_per_token: int = 4,
) -> list[HierarchicalSection]:
    """Parse Markdown into HierarchicalSection nodes ignoring `#` inside fenced code blocks."""
    if not isinstance(doc.doc_id, str) or not doc.doc_id.strip():
        raise ValueError("doc.doc_id must not be empty")
    if isinstance(chars_per_token, bool) or chars_per_token <= 0:
        raise ValueError("chars_per_token must be positive int")

    lines = doc.markdown.splitlines()
    if not lines:
        return []

    sections: list[HierarchicalSection] = []
    # Stack holds (level, section_id, title)
    stack: list[tuple[int, str, str]] = []
    current_title = doc.doc_id
    current_level = 0
    current_parent: str | None = None
    current_path: tuple[str, ...] = (doc.doc_id,)
    buf: list[str] = []
    in_fence = False
    sec_counter = 0

    def _flush() -> None:
        nonlocal sec_counter
        body_text = "\n".join(buf).strip()
        if not body_text and current_level == 0:
            return
        if current_level == 0 and body_text:
            sid = f"{doc.doc_id}::intro"
            sections.append(
                HierarchicalSection(
                    section_id=sid,
                    doc_id=doc.doc_id,
                    parent_section_id=None,
                    title=current_title,
                    section_path=current_path,
                    level=0,
                    body=body_text,
                    tenant=doc.tenant,
                    category=doc.category,
                    token_count=_estimate_tokens(f"{current_title}\n{body_text}", chars_per_token),
                )
            )
            return
        if current_level > 0:
            sec_counter += 1
            sid = stack[-1][1]
            sections.append(
                HierarchicalSection(
                    section_id=sid,
                    doc_id=doc.doc_id,
                    parent_section_id=current_parent,
                    title=current_title,
                    section_path=current_path,
                    level=current_level,
                    body=body_text,
                    tenant=doc.tenant,
                    category=doc.category,
                    token_count=_estimate_tokens(
                        f"{' > '.join(current_path)}\n{body_text}", chars_per_token
                    ),
                )
            )

    for line in lines:
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            buf.append(line)
            continue

        if not in_fence:
            heading_match = _ATX_HEADING_RE.match(line)
            if heading_match:
                _flush()
                buf.clear()
                hashes, raw_title = heading_match.groups()
                lvl = len(hashes)
                title = raw_title.strip()
                while stack and stack[-1][0] >= lvl:
                    stack.pop()
                parent_id = stack[-1][1] if stack else None
                new_idx = len(sections) + 1
                new_sid = f"{doc.doc_id}::sec_{new_idx}"
                stack.append((lvl, new_sid, title))
                current_title = title
                current_level = lvl
                current_parent = parent_id
                current_path = tuple(item[2] for item in stack)
                continue

        buf.append(line)

    _flush()
    return sections


class VectorlessIndex:
    """Vector-free pre-filtered BM25 + section-hierarchy index."""

    def __init__(self, sections: Sequence[HierarchicalSection]) -> None:
        self._sections = list(sections)

    def search(
        self,
        query: str,
        *,
        tenant: str,
        category: str | None = None,
        top_k: int = 4,
        heading_weight: float = 2.0,
    ) -> list[StructuralHit]:
        """Pre-filter by tenant/category and rank via body BM25 + heading/path boost."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must not be empty")
        if isinstance(top_k, bool) or top_k < 0:
            raise ValueError("top_k must be non-negative int")
        if isinstance(heading_weight, bool) or not math.isfinite(heading_weight) or heading_weight < 0.0:
            raise ValueError("heading_weight must be non-negative finite float")
        if top_k == 0 or not self._sections:
            return []

        eligible = [
            s
            for s in self._sections
            if s.tenant == tenant and (category is None or s.category == category)
        ]
        if not eligible:
            return []

        q_terms = list(dict.fromkeys(tokenize_technical(query)))
        if not q_terms:
            return []

        body_toks = [tokenize_technical(f"{s.title}\n{s.body}") for s in eligible]
        path_toks = [tokenize_technical(" ".join(s.section_path)) for s in eligible]

        avg_dl = sum(len(t) for t in body_toks) / len(eligible) or 1.0
        n_docs = len(eligible)

        df_body: Counter[str] = Counter()
        for toks in body_toks:
            df_body.update(set(toks))

        k1 = 1.5
        b = 0.75
        hits: list[StructuralHit] = []
        for sec, b_toks, p_toks in zip(eligible, body_toks, path_toks, strict=True):
            tf_b = Counter(b_toks)
            dl = len(b_toks) or 1
            bm25 = 0.0
            for term in q_terms:
                freq = tf_b.get(term, 0)
                if freq == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df_body[term] + 0.5) / (df_body[term] + 0.5))
                bm25 += idf * ((freq * (k1 + 1.0)) / (freq + k1 * (1.0 - b + b * (dl / avg_dl))))

            title_set = set(tokenize_technical(sec.title))
            ancestor_set = set(p_toks) - title_set
            title_hits = sum(1 for t in q_terms if t in title_set)
            ancestor_hits = sum(1 for t in q_terms if t in ancestor_set)
            h_boost = heading_weight * (
                (1.0 * title_hits + 0.25 * ancestor_hits) / len(q_terms)
            )
            total = bm25 + h_boost
            if total > 0.0:
                hits.append(
                    StructuralHit(
                        section=sec,
                        score=total,
                        body_bm25=bm25,
                        heading_boost=h_boost,
                    )
                )

        hits.sort(key=lambda h: (-h.score, h.section.section_id))
        return hits[:top_k]


def assemble_budgeted_context(
    hits: Sequence[StructuralHit],
    *,
    max_tokens: int = 600,
) -> list[HierarchicalSection]:
    """Deduplicate sections preserving rank order within strict max_tokens budget."""
    if isinstance(max_tokens, bool) or max_tokens <= 0:
        raise ValueError("max_tokens must be positive int")
    selected: list[HierarchicalSection] = []
    seen_ids: set[str] = set()
    used_tokens = 0
    for hit in hits:
        sid = hit.section.section_id
        if sid in seen_ids:
            continue
        if used_tokens + hit.section.token_count > max_tokens:
            continue
        seen_ids.add(sid)
        selected.append(hit.section)
        used_tokens += hit.section.token_count
    return selected


def run_vectorless_rag(
    query: str,
    index: VectorlessIndex,
    model: VectorlessAnswerModelProtocol,
    *,
    tenant: str,
    category: str | None = None,
    top_k: int = 3,
    max_context_tokens: int = 600,
    abstention_message: str = "No se encontró documentación verificable en la estructura Jev para responder.",
) -> VectorlessRAGResult:
    """Execute 1-to-2 hop vectorless retrieval, context assembly, and citation validation."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if isinstance(top_k, bool) or top_k <= 0:
        raise ValueError("top_k must be positive int")

    cleaned_q = query.strip()
    hop1_hits = index.search(cleaned_q, tenant=tenant, category=category, top_k=top_k)
    if not hop1_hits:
        return VectorlessRAGResult(
            query=cleaned_q,
            abstained=True,
            answer=abstention_message,
            cited_section_ids=(),
            selected_section_ids=(),
            hops_executed=1,
            total_context_tokens=0,
        )

    combined_hits = list(hop1_hits)
    hops = 1
    followup = model.suggest_followup(cleaned_q, hop1_hits)
    if followup and " ".join(followup.lower().split()) != " ".join(cleaned_q.lower().split()):
        hops = 2
        hop2_hits = index.search(followup.strip(), tenant=tenant, category=category, top_k=top_k)
        # Keep highest score per section across both hops
        best_by_sid: dict[str, StructuralHit] = {}
        for h in combined_hits + hop2_hits:
            prev = best_by_sid.get(h.section.section_id)
            if prev is None or h.score > prev.score:
                best_by_sid[h.section.section_id] = h
        combined_hits = sorted(
            best_by_sid.values(), key=lambda h: (-h.score, h.section.section_id)
        )

    context_sections = assemble_budgeted_context(combined_hits, max_tokens=max_context_tokens)
    selected_ids = tuple(s.section_id for s in context_sections)
    total_tokens = sum(s.token_count for s in context_sections)
    if not context_sections:
        return VectorlessRAGResult(
            query=cleaned_q,
            abstained=True,
            answer=abstention_message,
            cited_section_ids=(),
            selected_section_ids=(),
            hops_executed=hops,
            total_context_tokens=0,
        )

    draft = model.synthesize(cleaned_q, context_sections)
    valid_ids = set(selected_ids)
    cited = tuple(dict.fromkeys(draft.cited_section_ids))
    if draft.abstained or not cited or any(cid not in valid_ids for cid in cited):
        return VectorlessRAGResult(
            query=cleaned_q,
            abstained=True,
            answer=draft.answer.strip() if draft.abstained and draft.answer.strip() else abstention_message,
            cited_section_ids=(),
            selected_section_ids=selected_ids,
            hops_executed=hops,
            total_context_tokens=total_tokens,
        )

    return VectorlessRAGResult(
        query=cleaned_q,
        abstained=False,
        answer=draft.answer.strip(),
        cited_section_ids=cited,
        selected_section_ids=selected_ids,
        hops_executed=hops,
        total_context_tokens=total_tokens,
    )
