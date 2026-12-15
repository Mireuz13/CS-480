"""#125 — GraphRAG Entity Merge, Community Detection, and Global Map-Reduce solution."""

from __future__ import annotations

import math
import re
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

_PUNCT_SPACE_RE = re.compile(r"[-_\s.,;:]+")


@dataclass(frozen=True, slots=True)
class RawEntityMention:
    """Raw extracted graph node mention before canonicalization."""

    name: str
    entity_type: str
    description: str = ""


@dataclass(frozen=True, slots=True)
class RawEdgeMention:
    """Raw extracted relationship triple before merging."""

    source: str
    relation: str
    target: str
    weight: float = 1.0
    description: str = ""


@dataclass(frozen=True, slots=True)
class CanonicalNode:
    """Merged canonical entity in the knowledge graph."""

    canonical_id: str
    display_name: str
    entity_type: str
    descriptions: tuple[str, ...]
    mention_count: int


@dataclass(frozen=True, slots=True)
class CanonicalEdge:
    """Merged weighted relationship edge."""

    source_id: str
    relation: str
    target_id: str
    total_weight: float
    descriptions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MergedGraph:
    """Deduplicated knowledge graph ready for community detection."""

    nodes: dict[str, CanonicalNode]
    edges: tuple[CanonicalEdge, ...]


@dataclass(frozen=True, slots=True)
class Community:
    """Connected graph community with node and edge counts."""

    community_id: str
    node_ids: tuple[str, ...]
    edges: tuple[CanonicalEdge, ...]


@dataclass(frozen=True, slots=True)
class PartialMapAnswer:
    """Single community map answer graded for helpfulness."""

    community_id: str
    key_points: str
    helpfulness_score: float


class GraphMapReduceProtocol(Protocol):
    """Protocol for offline/live Map-Reduce over GraphRAG communities."""

    def summarize_community(self, community: Community, nodes: Mapping[str, CanonicalNode]) -> str:
        """Create a community-level summary report."""
        ...

    def map_answer(self, question: str, community_id: str, community_report: str) -> PartialMapAnswer:
        """Generate scored partial answer from one community report."""
        ...

    def reduce_answers(self, question: str, ranked_partials: Sequence[PartialMapAnswer]) -> str:
        """Synthesize final global answer from helpful partial reports."""
        ...


@dataclass(frozen=True, slots=True)
class GlobalAnswerResult:
    """Final output of the GraphRAG Map-Reduce pipeline."""

    question: str
    communities_scanned: int
    helpful_partials: tuple[PartialMapAnswer, ...]
    final_answer: str


def _base_norm(raw: str) -> str:
    return _PUNCT_SPACE_RE.sub(" ", raw.strip().lower()).strip()


def canonicalize_entity_key(name: str, aliases: Mapping[str, str] | None = None) -> str:
    """Normalize name (plus optional alias lookup) into deterministic canonical key."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Entity name must not be empty")
    normed = _base_norm(name)
    if aliases:
        norm_aliases = {_base_norm(k): _base_norm(v) for k, v in aliases.items()}
        normed = norm_aliases.get(normed, normed)
    return normed.replace(" ", "_")


def merge_knowledge_graph(
    entities: Sequence[RawEntityMention],
    edges: Sequence[RawEdgeMention],
    *,
    aliases: Mapping[str, str] | None = None,
    keep_self_loops: bool = False,
) -> MergedGraph:
    """Merge duplicate entity aliases and aggregate edge weights without dropping nodes."""
    node_builders: dict[str, tuple[str, str, list[str], int]] = {}

    for ent in entities:
        cid = canonicalize_entity_key(ent.name, aliases)
        desc = ent.description.strip()
        if cid not in node_builders:
            descs = [desc] if desc else []
            node_builders[cid] = (ent.name.strip(), ent.entity_type.strip() or "entity", descs, 1)
        else:
            disp, etype, descs, cnt = node_builders[cid]
            if desc and desc not in descs:
                descs.append(desc)
            node_builders[cid] = (disp, etype, descs, cnt + 1)

    edge_builders: dict[tuple[str, str, str], tuple[float, list[str]]] = {}
    for edge in edges:
        if isinstance(edge.weight, bool) or not math.isfinite(edge.weight) or edge.weight <= 0.0:
            raise ValueError(f"Edge weight must be positive finite number, got {edge.weight!r}")
        src = canonicalize_entity_key(edge.source, aliases)
        dst = canonicalize_entity_key(edge.target, aliases)
        rel = _base_norm(edge.relation).upper().replace(" ", "_") or "RELATED_TO"

        # Auto-register edge endpoints if not mentioned separately
        for ep, raw_name in ((src, edge.source), (dst, edge.target)):
            if ep not in node_builders:
                node_builders[ep] = (raw_name.strip(), "entity", [], 1)

        if not keep_self_loops and src == dst:
            continue

        ekey = (src, rel, dst)
        ed = edge.description.strip()
        if ekey not in edge_builders:
            edge_builders[ekey] = (float(edge.weight), [ed] if ed else [])
        else:
            w, edescs = edge_builders[ekey]
            if ed and ed not in edescs:
                edescs.append(ed)
            edge_builders[ekey] = (w + float(edge.weight), edescs)

    canon_nodes = {
        cid: CanonicalNode(
            canonical_id=cid,
            display_name=disp,
            entity_type=etype,
            descriptions=tuple(descs),
            mention_count=cnt,
        )
        for cid, (disp, etype, descs, cnt) in node_builders.items()
    }
    canon_edges = tuple(
        CanonicalEdge(
            source_id=src,
            relation=rel,
            target_id=dst,
            total_weight=w,
            descriptions=tuple(edescs),
        )
        for (src, rel, dst), (w, edescs) in sorted(edge_builders.items())
    )
    return MergedGraph(nodes=canon_nodes, edges=canon_edges)


def detect_communities(graph: MergedGraph) -> list[Community]:
    """Partition MergedGraph into deterministic connected communities."""
    adj: dict[str, set[str]] = {nid: set() for nid in graph.nodes}
    for e in graph.edges:
        adj.setdefault(e.source_id, set()).add(e.target_id)
        adj.setdefault(e.target_id, set()).add(e.source_id)

    visited: set[str] = set()
    components: list[list[str]] = []
    for nid in sorted(graph.nodes.keys()):
        if nid in visited:
            continue
        comp: list[str] = []
        queue: deque[str] = deque([nid])
        visited.add(nid)
        while queue:
            cur = queue.popleft()
            comp.append(cur)
            for nxt in sorted(adj.get(cur, ())):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        components.append(sorted(comp))

    components.sort(key=lambda c: (-len(c), c[0]))
    communities: list[Community] = []
    for idx, comp in enumerate(components):
        node_set = set(comp)
        comp_edges = tuple(
            e for e in graph.edges if e.source_id in node_set and e.target_id in node_set
        )
        communities.append(
            Community(
                community_id=f"comm_{idx}",
                node_ids=tuple(comp),
                edges=comp_edges,
            )
        )
    return communities


def answer_global_question(
    question: str,
    graph: MergedGraph,
    backend: GraphMapReduceProtocol,
    *,
    min_helpfulness: float = 1.0,
    max_partials: int = 5,
) -> GlobalAnswerResult:
    """Run GraphRAG Map-Reduce global synthesis filtering zero-helpfulness partials."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must not be empty")
    if isinstance(min_helpfulness, bool) or not math.isfinite(min_helpfulness):
        raise ValueError("min_helpfulness must be finite")
    if isinstance(max_partials, bool) or max_partials <= 0:
        raise ValueError("max_partials must be positive int")

    cleaned_q = question.strip()
    communities = detect_communities(graph)
    if not communities:
        return GlobalAnswerResult(
            question=cleaned_q,
            communities_scanned=0,
            helpful_partials=(),
            final_answer="No hay comunidades en el grafo para responder la consulta global.",
        )

    helpful: list[PartialMapAnswer] = []
    for comm in communities:
        report = backend.summarize_community(comm, graph.nodes)
        partial = backend.map_answer(cleaned_q, comm.community_id, report)
        if partial.helpfulness_score > 0.0 and partial.helpfulness_score >= min_helpfulness:
            helpful.append(partial)

    helpful.sort(key=lambda p: (-p.helpfulness_score, p.community_id))
    selected = tuple(helpful[:max_partials])

    if not selected:
        return GlobalAnswerResult(
            question=cleaned_q,
            communities_scanned=len(communities),
            helpful_partials=(),
            final_answer="Ninguna comunidad aportó evidencia relevante para la consulta global.",
        )

    final_text = backend.reduce_answers(cleaned_q, selected).strip()
    return GlobalAnswerResult(
        question=cleaned_q,
        communities_scanned=len(communities),
        helpful_partials=selected,
        final_answer=final_text,
    )
