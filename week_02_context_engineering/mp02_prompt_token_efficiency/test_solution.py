"""Suite determinista offline para MP2 (Proyecto 04): Make the Prompt Earn Its Tokens.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para auditoría automática del curso).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
PromptEfficiencyError = mod.PromptEfficiencyError
ContextBudgetError = mod.ContextBudgetError
ToolCall = mod.ToolCall
ToolSpec = mod.ToolSpec
ChatMessage = mod.ChatMessage
FewShotExample = mod.FewShotExample
DocumentChunk = mod.DocumentChunk
TurnMetadata = mod.TurnMetadata
CompactedMemory = mod.CompactedMemory
PromptSegment = mod.PromptSegment
PromptCacheStats = mod.PromptCacheStats
CompactionResult = mod.CompactionResult
PromptBuildResult = mod.PromptBuildResult
estimate_tokens = mod.estimate_tokens
estimate_message_tokens = mod.estimate_message_tokens
estimate_messages_tokens = mod.estimate_messages_tokens
tokenize_for_cache = mod.tokenize_for_cache
PrefixCacheSimulator = mod.PrefixCacheSimulator
group_atomic_history = mod.group_atomic_history
trim_history_to_budget = mod.trim_history_to_budget
extract_structured_memory = mod.extract_structured_memory
compact_history = mod.compact_history
compute_text_similarity = mod.compute_text_similarity
select_dynamic_few_shot = mod.select_dynamic_few_shot
position_chunks_lost_in_middle = mod.position_chunks_lost_in_middle
estimate_u_curve_accuracy = mod.estimate_u_curve_accuracy
canonicalize_tools = mod.canonicalize_tools
PromptOptimizer = mod.PromptOptimizer
PromptCompiler = mod.PromptCompiler


def _make_static_system_prompt(repeat: int = 80) -> str:
    clause = (
        "You are an autonomous production reliability assistant. "
        "Follow strict schema validation, cite chunk IDs, protect user data, "
        "and never alter immutable policy directives. "
    )
    return clause * repeat


def _make_sample_tools() -> list[Any]:
    return [
        ToolSpec(
            name="search_runbooks",
            description="Searches internal SRE runbooks and incident postmortems by keyword.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "service": {"type": "string"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "required": ["query"],
            },
        ),
        ToolSpec(
            name="fetch_metrics",
            description="Fetches p95 latency, error rate, and saturation metrics for a cluster.",
            parameters={
                "type": "object",
                "properties": {
                    "cluster": {"type": "string"},
                    "window_minutes": {"type": "integer"},
                    "region": {"type": "string"},
                },
                "required": ["cluster"],
            },
        ),
        ToolSpec(
            name="create_incident_ticket",
            description="Opens a tracked engineering ticket with severity, owner, and summary.",
            parameters={
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["SEV1", "SEV2", "SEV3"]},
                    "summary": {"type": "string"},
                    "owner_team": {"type": "string"},
                },
                "required": ["severity", "summary"],
            },
        ),
    ]


# ---------------------------------------------------------------------------
# Contratos Inmutables & Canonicalización
# ---------------------------------------------------------------------------


def test_models_frozen_validation_and_error_metadata() -> None:
    msg = ChatMessage(
        role="assistant",
        content="",
        tool_calls=(ToolCall(id="tc_1", name="fetch_metrics", arguments='{"cluster":"prod"}'),),
    )
    assert dataclasses.is_dataclass(msg)
    assert msg.to_dict()["tool_calls"][0]["id"] == "tc_1"

    with pytest.raises(dataclasses.FrozenInstanceError):
        msg.content = "mutated"

    with pytest.raises(ValueError):
        ChatMessage(role="tool", content="result without id")
    with pytest.raises(ValueError):
        ChatMessage(role="user", content="illegal", tool_call_id="tc_1")
    with pytest.raises(ValueError):
        ChatMessage(
            role="user",
            content="illegal",
            tool_calls=(ToolCall(id="tc_1", name="fn"),),
        )

    err = ContextBudgetError(
        "overflow", required_tokens=5000, available_tokens=4096, stage="mandatory_minimum"
    )
    assert isinstance(err, PromptEfficiencyError)
    assert err.required_tokens == 5000
    assert err.available_tokens == 4096
    assert err.stage == "mandatory_minimum"


def test_stage4_canonicalize_tools_is_order_and_nested_key_invariant() -> None:
    tool_a_1 = ToolSpec(
        name="alpha_tool",
        description="First tool",
        parameters={"type": "object", "required": ["x"], "properties": {"b": {"type": "string"}, "a": {"type": "integer"}}},
    )
    tool_b_1 = ToolSpec(
        name="zeta_tool",
        description="Last tool",
        parameters={"properties": {"z": {"type": "boolean"}, "y": {"type": "number"}}, "type": "object"},
    )
    tool_a_2 = ToolSpec(
        name="alpha_tool",
        description="First tool",
        parameters={"properties": {"a": {"type": "integer"}, "b": {"type": "string"}}, "required": ["x"], "type": "object"},
    )
    tool_b_2 = ToolSpec(
        name="zeta_tool",
        description="Last tool",
        parameters={"type": "object", "properties": {"y": {"type": "number"}, "z": {"type": "boolean"}}},
    )

    assert canonicalize_tools([tool_b_1, tool_a_1]) == canonicalize_tools([tool_a_2, tool_b_2])
    assert canonicalize_tools([]) == ""


# ---------------------------------------------------------------------------
# Etapa 1: Token Estimator & KV Prefix Cache Simulator
# ---------------------------------------------------------------------------


def test_stage1_token_estimator_empty_unicode_words_and_messages() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("a b c d e") >= 5
    # Multibyte UTF-8 emojis ("🚀🔥" = 8 bytes -> >= 2 tokens at 4 bytes/token)
    assert estimate_tokens("🚀🔥") >= 2

    prose = "Context engineering ensures prompts fit strict budgets without silent truncation."
    prose_tokens = estimate_tokens(prose)
    assert 12 <= prose_tokens <= 30

    tc_msg = ChatMessage(
        role="assistant",
        content="Checking cluster status.",
        tool_calls=(ToolCall(id="call_42", name="fetch_metrics", arguments='{"cluster":"eu-1"}'),),
    )
    plain_msg = ChatMessage(role="user", content="Hola")
    assert estimate_message_tokens(tc_msg) > estimate_message_tokens(plain_msg)

    seq = [plain_msg, tc_msg]
    assert estimate_messages_tokens([]) == 0
    assert estimate_messages_tokens(seq) == (
        estimate_message_tokens(plain_msg) + estimate_message_tokens(tc_msg) + 3
    )
    assert len(tokenize_for_cache(seq)) == estimate_messages_tokens(seq)


def test_stage1_prefix_cache_respects_threshold_block_quantization_and_stats() -> None:
    sim = PrefixCacheSimulator(min_cacheable_tokens=1024, block_size_tokens=64)

    short_sys = ChatMessage(role="system", content="Short system prompt under threshold.")
    s1 = sim.evaluate_turn([short_sys, ChatMessage(role="user", content="Q1")])
    s2 = sim.evaluate_turn([short_sys, ChatMessage(role="user", content="Q2")])
    assert s1.cached_prefix_tokens == 0
    assert s2.cached_prefix_tokens == 0

    long_sys = ChatMessage(role="system", content=_make_static_system_prompt(repeat=50))
    assert estimate_message_tokens(long_sys) >= 1200

    warm1 = sim.evaluate_turn([long_sys, ChatMessage(role="user", content="Question 1?")])
    warm2 = sim.evaluate_turn([long_sys, ChatMessage(role="user", content="Question 2?")])
    assert warm1.cached_prefix_tokens == 0
    assert warm2.cached_prefix_tokens >= 1024
    assert warm2.cached_prefix_tokens % 64 == 0
    assert warm2.cached_prefix_tokens + warm2.uncached_input_tokens == warm2.total_input_tokens
    assert warm2.cache_hit_rate > 0.85


def test_stage1_volatile_prefix_destroys_cache_while_suffix_metadata_preserves_hits() -> None:
    static_rules = _make_static_system_prompt(repeat=55)

    # Anti-pattern: volatile timestamp + user_id at index 0 -> 0% cache hit
    broken_sim = PrefixCacheSimulator(min_cacheable_tokens=1024, block_size_tokens=64)
    broken_turns = [
        [
            ChatMessage(
                role="system",
                content=f"ts=2026-12-14T00:00:0{i}Z | user=u_{i}\n{static_rules}",
            ),
            ChatMessage(role="user", content=f"Explain incident {i}"),
        ]
        for i in range(6)
    ]
    broken_stats = broken_sim.evaluate_sequence(broken_turns)
    assert broken_stats.cache_hit_rate == 0.0
    assert broken_stats.cache_hits == 0

    # Cache-friendly pattern: static prefix first, volatile metadata in suffix
    good_sim = PrefixCacheSimulator(min_cacheable_tokens=1024, block_size_tokens=64)
    good_turns = [
        [
            ChatMessage(role="system", content=static_rules),
            ChatMessage(
                role="user",
                content=f"[meta: ts=2026-12-14T00:00:0{i}Z | user=u_{i}]\nExplain incident {i}",
            ),
        ]
        for i in range(10)
    ]
    good_stats = good_sim.evaluate_sequence(good_turns)
    assert good_stats.turns_evaluated == 10
    assert good_stats.cache_hits == 9
    assert good_stats.cache_hit_rate >= 0.85
    assert good_stats.estimated_cost_savings_ratio > 0.60


def test_stage1_prefix_cache_lru_eviction_and_reset() -> None:
    sim = PrefixCacheSimulator(
        min_cacheable_tokens=128, block_size_tokens=32, max_cached_prefixes=2
    )
    sys_a = ChatMessage(role="system", content="Alpha policy " * 60)
    sys_b = ChatMessage(role="system", content="Beta policy " * 60)
    sys_c = ChatMessage(role="system", content="Gamma policy " * 60)

    sim.evaluate_turn([sys_a, ChatMessage(role="user", content="1")])
    sim.evaluate_turn([sys_b, ChatMessage(role="user", content="2")])
    # Touch A again? No, insert C so A (oldest LRU) gets evicted
    sim.evaluate_turn([sys_c, ChatMessage(role="user", content="3")])

    # B is still cached -> hit; A was evicted -> miss
    hit_b = sim.evaluate_turn([sys_b, ChatMessage(role="user", content="4")])
    miss_a = sim.evaluate_turn([sys_a, ChatMessage(role="user", content="5")])
    assert hit_b.cached_prefix_tokens >= 128
    assert miss_a.cached_prefix_tokens == 0

    sim.reset()
    assert sim.stats.turns_evaluated == 0
    assert sim.stats.total_input_tokens == 0


# ---------------------------------------------------------------------------
# Etapa 2: History Trimming & Compaction (System + Atomic Tool Pairs + Decisions)
# ---------------------------------------------------------------------------


def test_stage2_trim_preserves_system_and_atomic_tool_call_blocks() -> None:
    sys_msg = ChatMessage(role="system", content="Always verify metrics before scaling.")
    u1 = ChatMessage(role="user", content="Old turn 1: " + ("context " * 25))
    a_tools = ChatMessage(
        role="assistant",
        content="",
        tool_calls=(
            ToolCall(id="tc1", name="fetch_metrics", arguments='{"cluster":"eu-1"}'),
            ToolCall(id="tc2", name="search_runbooks", arguments='{"query":"502"}'),
        ),
    )
    t1 = ChatMessage(role="tool", content='{"p95_ms": 420}', tool_call_id="tc1", name="fetch_metrics")
    t2 = ChatMessage(role="tool", content='{"doc": "RB-12"}', tool_call_id="tc2", name="search_runbooks")
    a_final = ChatMessage(role="assistant", content="Rollback RB-12 applied.")
    u2 = ChatMessage(role="user", content="Confirm current cluster state.")

    history = [sys_msg, u1, a_tools, t1, t2, a_final, u2]
    original_snapshot = list(history)

    # Budget enough for sys + atomic tool block + a_final + u2, but NOT u1
    budget_without_u1 = estimate_messages_tokens([sys_msg, a_tools, t1, t2, a_final, u2])
    trimmed = trim_history_to_budget(history, token_budget=budget_without_u1)
    assert trimmed[0] == sys_msg
    assert trimmed == (sys_msg, a_tools, t1, t2, a_final, u2)
    assert history == original_snapshot

    # Budget too tight for the entire atomic tool block -> must evict [a_tools, t1, t2] together!
    budget_no_tools = estimate_messages_tokens([sys_msg, a_final, u2]) + 10
    trimmed_tight = trim_history_to_budget(history, token_budget=budget_no_tools)
    assert trimmed_tight[0] == sys_msg
    assert trimmed_tight == (sys_msg, a_final, u2)
    assert all(m.role != "tool" for m in trimmed_tight)
    assert all(not m.tool_calls for m in trimmed_tight)


def test_stage2_trim_rejects_broken_tool_pairs_and_impossible_budget() -> None:
    sys_msg = ChatMessage(role="system", content="System rules " * 20)
    orphan_tool = ChatMessage(role="tool", content="orphan", tool_call_id="tc_missing")

    with pytest.raises(ValueError):
        group_atomic_history([sys_msg, orphan_tool])

    incomplete_group = [
        sys_msg,
        ChatMessage(
            role="assistant",
            content="",
            tool_calls=(ToolCall(id="tc1", name="a"), ToolCall(id="tc2", name="b")),
        ),
        ChatMessage(role="tool", content="only one", tool_call_id="tc1"),
    ]
    with pytest.raises(ValueError):
        group_atomic_history(incomplete_group)

    heavy_last = ChatMessage(role="user", content="Large mandatory query " * 30)
    with pytest.raises(ContextBudgetError):
        trim_history_to_budget([sys_msg, heavy_last], token_budget=25)


def test_stage2_compaction_preserves_decisions_constraints_and_recent_tail() -> None:
    sys_msg = ChatMessage(role="system", content="Principal architecture agent.")
    conversation = [
        sys_msg,
        ChatMessage(
            role="user",
            content=(
                "We decided to use PostgreSQL 16 in region eu-west-1. "
                "Budget constraint: <= $200/month. "
                "TODO: migrate legacy auth index."
            ),
        ),
        ChatMessage(
            role="assistant",
            content="",
            tool_calls=(ToolCall(id="tc_db", name="check_quota", arguments='{"region":"eu-west-1"}'),),
        ),
        ChatMessage(
            role="tool",
            content='{"region": "eu-west-1", "monthly_usd": 180, "status": "approved"}',
            tool_call_id="tc_db",
            name="check_quota",
        ),
        ChatMessage(
            role="assistant",
            content="Confirmed: PostgreSQL 16 in eu-west-1 fits <= $200/month.",
        ),
        ChatMessage(role="user", content="Great, now generate the Terraform module."),
        ChatMessage(role="assistant", content="Generating Terraform module for PostgreSQL 16."),
    ]

    result = compact_history(
        conversation,
        token_budget=320,
        recent_groups_to_keep=2,
    )
    assert isinstance(result, CompactionResult)
    assert result.total_tokens <= 320
    assert result.messages[0] == sys_msg
    assert result.kept_groups == 2
    assert result.evicted_groups >= 2

    # Recent tail messages preserved verbatim
    assert result.messages[-2].content == "Great, now generate the Terraform module."
    assert result.messages[-1].content == "Generating Terraform module for PostgreSQL 16."

    # Structured memory preserved decisions, constraints, tool facts, and tasks
    mem_rendered = result.memory.render()
    assert "PostgreSQL 16" in mem_rendered
    assert "$200/month" in mem_rendered or "200/month" in mem_rendered
    assert "migrate legacy auth index" in mem_rendered
    assert any("eu-west-1" in f or "monthly_usd=180" in f for f in result.memory.facts)


def test_stage2_recompaction_merges_existing_memory_without_stacking() -> None:
    prior = CompactedMemory(
        decisions=("We decided to use PostgreSQL 16.",),
        constraints=("Budget constraint: <= $200/month.",),
        facts=("check_quota: region=eu-west-1",),
        open_tasks=("TODO: migrate auth index.",),
        compacted_turns=3,
    )
    sys_msg = ChatMessage(role="system", content="Architect.")
    new_turns = [
        sys_msg,
        ChatMessage(
            role="user",
            content=(
                "We decided to use PostgreSQL 16. "
                "Also we selected Redis 7 for session caching. "
                "Constraint: p99 latency <= 25ms."
            ),
        ),
        ChatMessage(role="assistant", content="Approved Redis 7 with p99 <= 25ms."),
        ChatMessage(role="user", content="Deploy staging now."),
    ]

    result = compact_history(
        new_turns,
        token_budget=320,
        recent_groups_to_keep=1,
        existing_memory=prior,
    )
    assert result.total_tokens <= 320
    # Only ONE compacted memory system message (never stacked summaries)
    memory_msgs = [
        m for m in result.messages if m.role == "system" and "COMPACTED CONVERSATION MEMORY" in m.content
    ]
    assert len(memory_msgs) == 1

    # Deduplicated PostgreSQL 16 decision + preserved prior + added Redis 7 / 25ms
    pg_mentions = [d for d in result.memory.decisions if "postgresql 16" in d.lower()]
    assert len(pg_mentions) == 1
    assert any("Redis 7" in d for d in result.memory.decisions)
    assert any("25ms" in c for c in result.memory.constraints)
    assert any("200/month" in c for c in result.memory.constraints)
    assert result.memory.compacted_turns >= 4


# ---------------------------------------------------------------------------
# Etapa 3: Dynamic Few-Shot & Lost-in-the-Middle Edge Positioning
# ---------------------------------------------------------------------------


def test_stage3_dynamic_few_shot_selects_relevant_and_skips_oversized_candidate() -> None:
    query = "Convert HTTP 429 rate limit into exponential backoff with jitter"
    candidates = [
        FewShotExample(
            example_id="fs_sql",
            user_input="Create a B-tree index in PostgreSQL 16",
            assistant_output="CREATE INDEX idx_users_email ON users(email);",
            tags=("sql", "postgres"),
        ),
        FewShotExample(
            example_id="fs_best",
            user_input="Handle HTTP 429 rate limit using exponential backoff",
            assistant_output="Sleep base * (2 ** attempt) with jitter.",
            tags=("http", "retry"),
        ),
        FewShotExample(
            example_id="fs_huge",
            user_input="HTTP 429 rate limit backoff retry guide with verbose docs",
            assistant_output="Detailed essay: " + ("retry backoff jitter 429 " * 60),
            tags=("http", "429", "backoff"),
        ),
        FewShotExample(
            example_id="fs_third",
            user_input="Retry HTTP 429 errors with jitter backoff",
            assistant_output="Respect Retry-After header floor.",
            tags=("http", "jitter"),
        ),
        FewShotExample(
            example_id="fs_dup",
            user_input="Retry HTTP 429 errors with jitter backoff",
            assistant_output="Respect Retry-After header floor.",
            tags=("http", "jitter"),
        ),
    ]

    # Budget fits fs_best + fs_third, but NOT fs_huge (must `continue`, not `break`!)
    budget = (
        estimate_tokens(f"User: {candidates[1].user_input}\nAssistant: {candidates[1].assistant_output}")
        + estimate_tokens(f"User: {candidates[3].user_input}\nAssistant: {candidates[3].assistant_output}")
        + 4
    )
    selected = select_dynamic_few_shot(
        query, candidates, token_budget=budget, max_examples=3, min_similarity=0.25
    )
    selected_ids = [ex.example_id for ex in selected]
    assert selected_ids == ["fs_best", "fs_third"]
    assert "fs_sql" not in selected_ids
    assert "fs_huge" not in selected_ids
    assert "fs_dup" not in selected_ids


def test_stage3_dynamic_few_shot_embeddings_and_boundary_cases() -> None:
    c1 = FewShotExample(
        example_id="e1",
        user_input="Alpha question",
        assistant_output="Alpha answer",
        embedding_hint=(1.0, 0.0, 0.0),
    )
    c2 = FewShotExample(
        example_id="e2",
        user_input="Beta question",
        assistant_output="Beta answer",
        embedding_hint=(0.0, 1.0, 0.0),
    )

    picked = select_dynamic_few_shot(
        "Unrelated lexical text",
        [c1, c2],
        token_budget=200,
        min_similarity=0.8,
        query_embedding=(0.05, 0.99, 0.0),
    )
    assert [e.example_id for e in picked] == ["e2"]

    assert select_dynamic_few_shot("", [c1], token_budget=200) == ()
    assert select_dynamic_few_shot("hello", [c1], token_budget=0) == ()
    assert select_dynamic_few_shot("hello", [c1], token_budget=200, max_examples=0) == ()


def test_stage3_lost_in_the_middle_edge_positioning_and_truncation() -> None:
    chunks = [
        DocumentChunk(chunk_id="d4", content="Fourth", relevance_score=0.60, title="D4"),
        DocumentChunk(chunk_id="d1", content="First", relevance_score=0.98, title="D1"),
        DocumentChunk(chunk_id="d6", content="Sixth", relevance_score=0.40, title="D6"),
        DocumentChunk(chunk_id="d2", content="Second", relevance_score=0.92, title="D2"),
        DocumentChunk(chunk_id="d5", content="Fifth", relevance_score=0.50, title="D5"),
        DocumentChunk(chunk_id="d3", content="Third", relevance_score=0.75, title="D3"),
    ]
    snapshot = list(chunks)

    # Canonical edge layout for 6 items: [d1, d3, d5, d6, d4, d2]
    ordered_6 = position_chunks_lost_in_middle(chunks)
    assert [c.chunk_id for c in ordered_6] == ["d1", "d3", "d5", "d6", "d4", "d2"]
    assert ordered_6[0].chunk_id == "d1"
    assert ordered_6[-1].chunk_id == "d2"
    assert chunks == snapshot

    # Odd length top_k=5 -> [d1, d3, d5, d4, d2]
    ordered_5 = position_chunks_lost_in_middle(chunks, top_k=5)
    assert [c.chunk_id for c in ordered_5] == ["d1", "d3", "d5", "d4", "d2"]

    # Small lists (0, 1, 2, 3)
    assert position_chunks_lost_in_middle([]) == ()
    assert [c.chunk_id for c in position_chunks_lost_in_middle(chunks, top_k=1)] == ["d1"]
    assert [c.chunk_id for c in position_chunks_lost_in_middle(chunks, top_k=2)] == ["d1", "d2"]
    assert [c.chunk_id for c in position_chunks_lost_in_middle(chunks, top_k=3)] == ["d1", "d3", "d2"]


def test_stage3_u_curve_accuracy_proves_edges_beat_middle_and_closed_book() -> None:
    # Build 20 chunks where d_gold is top-1 relevant (0.99), plus 19 distractors
    distractors = [
        DocumentChunk(
            chunk_id=f"dist_{i}",
            content=f"Distractor evidence passage {i}.",
            relevance_score=0.80 - i * 0.02,
        )
        for i in range(19)
    ]
    gold = DocumentChunk(
        chunk_id="gold",
        content="Wilhelm Conrad Röntgen won the first Nobel Prize in Physics in 1901.",
        relevance_score=0.99,
    )

    # Naive worst-case: gold buried right in the middle (index 9 or 10 of 20/21)
    middle_layout = [*distractors[:10], gold, *distractors[10:]]
    middle_acc = estimate_u_curve_accuracy(middle_layout, gold_chunk_id="gold")
    closed_book_acc = estimate_u_curve_accuracy(distractors, gold_chunk_id="gold")

    # Paper 01 headline finding: middle placement performs WORSE than closed-book (0.561)
    assert middle_acc < closed_book_acc == pytest.approx(0.561, abs=1e-6)
    assert middle_acc == pytest.approx(0.538, abs=5e-3)

    # Edge positioning places gold at index 0 (primacy peak = 0.758)
    edge_layout = position_chunks_lost_in_middle([*distractors, gold], top_k=10)
    edge_acc = estimate_u_curve_accuracy(edge_layout, gold_chunk_id="gold")
    assert edge_layout[0].chunk_id == "gold"
    assert edge_acc == pytest.approx(0.758, abs=1e-6)
    assert edge_acc - middle_acc > 0.20

    # Oracle single-doc accuracy (Table 1: 0.883) and recency end accuracy (0.632)
    assert estimate_u_curve_accuracy([gold], gold_chunk_id="gold") == pytest.approx(0.883, abs=1e-6)
    end_layout = [*distractors[:9], gold]
    assert estimate_u_curve_accuracy(end_layout, gold_chunk_id="gold") == pytest.approx(0.632, abs=1e-6)


# ---------------------------------------------------------------------------
# Etapa 4: End-to-End PromptOptimizer / PromptCompiler
# ---------------------------------------------------------------------------


def test_stage4_compiler_hard_token_budget_and_segment_audit() -> None:
    assert PromptCompiler is PromptOptimizer

    optimizer = PromptOptimizer(
        max_context_tokens=600,
        max_output_tokens=150,
        system_prompt="You are a concise incident responder.",
        tools=_make_sample_tools(),
        few_shot_pool=[
            FewShotExample(
                example_id="fs1",
                user_input="Investigate 502 errors in checkout cluster",
                assistant_output="Call fetch_metrics(cluster='checkout').",
                tags=("502", "checkout"),
            )
        ],
        top_k_docs=6,
        few_shot_budget_ratio=0.15,
        docs_budget_ratio=0.35,
    )

    docs = [
        DocumentChunk(
            chunk_id=f"doc_{i}",
            content="Verbose operational trace log entry " * 18,
            relevance_score=0.95 - i * 0.05,
            title=f"Trace {i}",
        )
        for i in range(6)
    ]
    res = optimizer.compile(
        "Investigate 502 errors in checkout cluster",
        documents=docs,
        turn_metadata=TurnMetadata(timestamp="2026-12-14T04:00:00Z", user_id="u_99"),
    )

    assert isinstance(res, PromptBuildResult)
    assert res.available_input_budget == 450
    assert res.total_input_tokens <= res.available_input_budget
    assert res.total_window_tokens <= 600
    assert res.total_input_tokens == estimate_messages_tokens(res.messages)
    assert len(res.selected_chunk_ids) < len(docs)
    assert [s.position_index for s in res.segments] == list(range(len(res.segments)))
    assert any(s.kind == "query" and not s.cacheable for s in res.segments)

    # Impossible budget raises ContextBudgetError
    impossible = PromptOptimizer(
        max_context_tokens=200,
        max_output_tokens=180,
        system_prompt="System rules " * 30,
    )
    with pytest.raises(ContextBudgetError):
        impossible.compile("Trigger budget error")


def test_stage4_compiler_integrates_static_prefix_dynamic_few_shot_and_edge_docs() -> None:
    tools = _make_sample_tools()
    optimizer = PromptOptimizer(
        max_context_tokens=4096,
        max_output_tokens=512,
        system_prompt="Always ground answers in retrieved runbooks.",
        tools=tools,
        few_shot_pool=[
            FewShotExample(
                example_id="fs_cache",
                user_input="Why did prompt cache hit rate drop?",
                assistant_output="Check for volatile timestamps in prefix.",
                tags=("cache", "prefix"),
            ),
            FewShotExample(
                example_id="fs_other",
                user_input="How to restart Kafka broker?",
                assistant_output="Run systemctl restart kafka.",
                tags=("kafka",),
            ),
        ],
        min_few_shot_similarity=0.2,
        top_k_docs=4,
    )

    docs = [
        DocumentChunk(chunk_id="c3", content="Third ranked doc", relevance_score=0.70),
        DocumentChunk(chunk_id="c1", content="Top ranked doc", relevance_score=0.99),
        DocumentChunk(chunk_id="c4", content="Fourth ranked doc", relevance_score=0.55),
        DocumentChunk(chunk_id="c2", content="Second ranked doc", relevance_score=0.90),
        DocumentChunk(chunk_id="c5", content="Dropped low rank", relevance_score=0.20),
    ]
    meta = TurnMetadata(
        timestamp="2026-12-14T12:30:00Z",
        user_id="user_42",
        request_id="req_abc",
    )

    res = optimizer.compile("Why did prompt cache hit rate drop?", documents=docs, turn_metadata=meta)

    # System message contains canonicalized tools and NO volatile TurnMetadata
    sys_content = res.messages[0].content
    assert "Always ground answers in retrieved runbooks." in sys_content
    assert "create_incident_ticket" in sys_content
    assert "2026-12-14T12:30:00Z" not in sys_content
    assert "user_42" not in sys_content
    assert "req_abc" not in sys_content

    # Volatile metadata and query are safely isolated in final user message
    final_user_content = res.messages[-1].content
    assert "timestamp=2026-12-14T12:30:00Z" in final_user_content
    assert "user_id=user_42" in final_user_content
    assert res.selected_few_shot_ids == ("fs_cache",)

    # Anti-Lost-in-the-Middle edge layout for top_k=4: [c1, c3, c4, c2]
    assert res.selected_chunk_ids == ("c1", "c3", "c4", "c2")
    assert final_user_content.index("[c1]") < final_user_content.index("[c3]")
    assert final_user_content.index("[c4]") < final_user_content.index("[c2]")


@pytest.mark.optimize
def test_stage4_compiler_achieves_high_prefix_cache_hit_rate_over_multi_turn_session() -> None:
    sim = PrefixCacheSimulator(min_cacheable_tokens=1024, block_size_tokens=64)
    optimizer = PromptOptimizer(
        max_context_tokens=16384,
        max_output_tokens=1024,
        system_prompt=_make_static_system_prompt(repeat=140),
        tools=_make_sample_tools(),
        few_shot_pool=[
            FewShotExample(
                example_id="fs_latency",
                user_input="Diagnose p95 latency spike in eu-west-1",
                assistant_output="Check fetch_metrics and recent deploys.",
                tags=("latency", "p95"),
            )
        ],
        top_k_docs=3,
        recent_history_groups=12,
        cache_simulator=sim,
    )

    history: list[Any] = []
    for turn_idx in range(12):
        query = f"Turn {turn_idx}: diagnose p95 latency spike in service svc-{turn_idx % 3}"
        docs = [
            DocumentChunk(
                chunk_id=f"t{turn_idx}_d{k}",
                content=f"Evidence snippet {k} for turn {turn_idx}.",
                relevance_score=0.95 - k * 0.1,
            )
            for k in range(3)
        ]
        meta = TurnMetadata(
            timestamp=f"2026-12-14T04:{turn_idx:02d}:00Z",
            user_id="sre_lead",
            request_id=f"req_{turn_idx}",
        )
        res = optimizer.compile(query, history=history, documents=docs, turn_metadata=meta)
        assert res.total_input_tokens <= res.available_input_budget
        assert res.cache_stats is not None
        if turn_idx > 0:
            assert res.cache_stats.cache_hit_rate >= 0.90

        # Append completed turn cleanly (including a tool-call turn midway)
        history.append(ChatMessage(role="user", content=query))
        if turn_idx == 4:
            history.append(
                ChatMessage(
                    role="assistant",
                    content="",
                    tool_calls=(ToolCall(id="tc_t4", name="fetch_metrics", arguments='{"cluster":"eu-1"}'),),
                )
            )
            history.append(
                ChatMessage(role="tool", content='{"p95_ms": 310}', tool_call_id="tc_t4", name="fetch_metrics")
            )
        history.append(ChatMessage(role="assistant", content=f"Analysis complete for turn {turn_idx}."))

    session_stats = optimizer.cache_stats
    assert session_stats is not None
    assert session_stats.turns_evaluated == 12
    assert session_stats.cache_hits == 11
    assert session_stats.cache_hit_rate >= 0.85


@pytest.mark.optimize
def test_stage4_compiler_compacts_long_history_preserving_decisions_tools_and_budget() -> None:
    sim = PrefixCacheSimulator(min_cacheable_tokens=512, block_size_tokens=32)
    optimizer = PromptOptimizer(
        max_context_tokens=2048,
        max_output_tokens=256,
        system_prompt=_make_static_system_prompt(repeat=22),
        tools=_make_sample_tools()[:1],
        recent_history_groups=2,
        docs_budget_ratio=0.20,
        few_shot_budget_ratio=0.10,
        cache_simulator=sim,
    )

    history: list[Any] = [
        ChatMessage(
            role="user",
            content="We decided to use PostgreSQL 16 in eu-west-1. Budget constraint: <= $200/month.",
        ),
        ChatMessage(role="assistant", content="Acknowledged: PostgreSQL 16 with <= $200/month."),
    ]
    for i in range(10):
        history.append(ChatMessage(role="user", content=f"Log step {i}: " + ("diagnostic data " * 14)))
        if i == 9:
            history.append(
                ChatMessage(
                    role="assistant",
                    content="",
                    tool_calls=(ToolCall(id="tc_recent", name="search_runbooks", arguments='{"query":"pg16"}'),),
                )
            )
            history.append(
                ChatMessage(
                    role="tool",
                    content='{"runbook": "RB-PG16"}',
                    tool_call_id="tc_recent",
                    name="search_runbooks",
                )
            )
        else:
            history.append(ChatMessage(role="assistant", content=f"Completed step {i} diagnostics."))

    res = optimizer.compile(
        "Summarize active architecture constraints and next step.",
        history=history,
        documents=[
            DocumentChunk(chunk_id="rb1", content="Runbook RB-PG16 steps.", relevance_score=0.95)
        ],
    )

    assert res.total_input_tokens <= res.available_input_budget
    assert res.trimmed_message_count > 0
    assert res.compacted_memory is not None
    assert any("PostgreSQL 16" in d for d in res.compacted_memory.decisions)
    assert any("200/month" in c for c in res.compacted_memory.constraints)

    # Atomic tool block at the recent tail was NOT broken
    tool_msgs = [m for m in res.messages if m.role == "tool"]
    tc_assistants = [m for m in res.messages if m.role == "assistant" and m.tool_calls]
    assert len(tool_msgs) == len(tc_assistants)
    if tool_msgs:
        assert tool_msgs[0].tool_call_id == tc_assistants[0].tool_calls[0].id
