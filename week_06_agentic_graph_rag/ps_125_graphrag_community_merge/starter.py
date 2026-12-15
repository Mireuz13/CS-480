"""#125 — GraphRAG Entity Merge, Community Detection, and Global Map-Reduce."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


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


def canonicalize_entity_key(name: str, aliases: Mapping[str, str] | None = None) -> str:
    """Normalize name (plus optional alias lookup) into deterministic canonical key."""
    raise NotImplementedError("Implement entity canonicalization.")


def merge_knowledge_graph(
    entities: Sequence[RawEntityMention],
    edges: Sequence[RawEdgeMention],
    *,
    aliases: Mapping[str, str] | None = None,
    keep_self_loops: bool = False,
) -> MergedGraph:
    """Merge duplicate entity aliases and aggregate edge weights without dropping nodes."""
    raise NotImplementedError("Implement knowledge graph deduplication and merging.")


def detect_communities(graph: MergedGraph) -> list[Community]:
    """Partition MergedGraph into deterministic connected communities."""
    raise NotImplementedError("Implement graph community partitioning.")


def answer_global_question(
    question: str,
    graph: MergedGraph,
    backend: GraphMapReduceProtocol,
    *,
    min_helpfulness: float = 1.0,
    max_partials: int = 5,
) -> GlobalAnswerResult:
    """Run GraphRAG Map-Reduce global synthesis filtering zero-helpfulness partials."""
    raise NotImplementedError("Implement GraphRAG global map-reduce answering.")
