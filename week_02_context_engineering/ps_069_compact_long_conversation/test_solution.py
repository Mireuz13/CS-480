"""Suite determinista pytest para #69: Compact a Long Conversation Without Losing the Decision.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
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
COMPACTION_TAG: str = mod.COMPACTION_TAG
CompactedMemory = mod.CompactedMemory
CompactionResult = mod.CompactionResult
CompactionSummarizer = mod.CompactionSummarizer
OpenAICompactionSummarizer = mod.OpenAICompactionSummarizer
estimate_message_tokens = mod.estimate_message_tokens
estimate_messages_tokens = mod.estimate_messages_tokens
parse_compacted_memory = mod.parse_compacted_memory
format_memory_message = mod.format_memory_message
merge_memories = mod.merge_memories
group_atomic_turns = mod.group_atomic_turns
compact_conversation = mod.compact_conversation


class DeterministicRuleSummarizer:
    """Mock determinista offline que extrae decisiones, restricciones, entidades y preguntas."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, Any]] = []

    def summarize(
        self,
        evicted_messages: Sequence[Mapping[str, Any]],
        *,
        prior_memory: Any | None = None,
        max_summary_tokens: int = 256,
    ) -> Any:
        self.calls.append((len(evicted_messages), prior_memory))
        decisions: list[str] = list(prior_memory.decisions) if prior_memory is not None else []
        constraints: list[str] = list(prior_memory.constraints) if prior_memory is not None else []
        entities: list[str] = list(prior_memory.entities) if prior_memory is not None else []
        open_questions: list[str] = (
            list(prior_memory.open_questions) if prior_memory is not None else []
        )

        for msg in evicted_messages:
            text = str(msg.get("content") or "")
            for line in text.splitlines():
                stripped = line.strip()
                lower = stripped.lower()
                if lower.startswith("decision:"):
                    decisions.append(stripped.split(":", 1)[1].strip())
                elif lower.startswith("constraint:"):
                    constraints.append(stripped.split(":", 1)[1].strip())
                elif lower.startswith("entity:"):
                    entities.append(stripped.split(":", 1)[1].strip())
                elif lower.startswith("open:"):
                    open_questions.append(stripped.split(":", 1)[1].strip())

        return CompactedMemory(
            decisions=tuple(decisions),
            constraints=tuple(constraints),
            entities=tuple(entities),
            open_questions=tuple(open_questions),
            turns_compacted=len(evicted_messages),
        )


def test_estimate_tokens_accounts_for_content_and_tool_calls() -> None:
    plain = {"role": "user", "content": "abcd" * 5}
    with_tools = {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {"id": "call_1", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}
        ],
    }
    plain_tokens = estimate_message_tokens(plain)
    tool_tokens = estimate_message_tokens(with_tools)

    assert plain_tokens == 4 + 6  # len("user")==4, len(content)==20 -> 24/4=6 -> 4+6=10
    assert tool_tokens > plain_tokens
    assert estimate_messages_tokens([]) == 0
    assert estimate_messages_tokens([plain, with_tools]) == plain_tokens + tool_tokens


def test_group_atomic_turns_keeps_tool_calls_and_responses_together() -> None:
    msgs = [
        {"role": "user", "content": "Check DB"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "tc1", "type": "function"}, {"id": "tc2", "type": "function"}],
        },
        {"role": "tool", "tool_call_id": "tc1", "content": "ok1"},
        {"role": "tool", "tool_call_id": "tc2", "content": "ok2"},
        {"role": "assistant", "content": "Done checking."},
    ]
    snapshot = copy.deepcopy(msgs)
    groups = group_atomic_turns(msgs)

    assert msgs == snapshot
    assert len(groups) == 3
    assert [m["role"] for m in groups[0]] == ["user"]
    assert [m["role"] for m in groups[1]] == ["assistant", "tool", "tool"]
    assert [m["role"] for m in groups[2]] == ["assistant"]


def test_merge_memories_and_roundtrip_message_parsing() -> None:
    m1 = CompactedMemory(
        decisions=("Use PostgreSQL 16",),
        constraints=("Monthly cost <= $200",),
        entities=("src/db/pool.py",),
        open_questions=("Confirm backup retention?",),
        turns_compacted=4,
    )
    m2 = CompactedMemory(
        decisions=("use postgresql 16", "Deploy in eu-west-1"),
        constraints=("Latency p99 < 120ms",),
        entities=("src/db/pool.py", "migrations/001.sql"),
        open_questions=("Confirm backup retention?", "Enable read replica?"),
        turns_compacted=3,
    )
    merged = merge_memories(m1, m2)
    assert merged.decisions == ("Use PostgreSQL 16", "Deploy in eu-west-1")
    assert merged.constraints == ("Monthly cost <= $200", "Latency p99 < 120ms")
    assert merged.entities == ("src/db/pool.py", "migrations/001.sql")
    assert merged.open_questions == ("Confirm backup retention?", "Enable read replica?")
    assert merged.turns_compacted == 7

    msg = format_memory_message(merged)
    assert msg["role"] == "system"
    assert msg["content"].startswith(COMPACTION_TAG)
    assert parse_compacted_memory(msg["content"]) == merged
    assert parse_compacted_memory("Regular system prompt") is None


def test_no_compaction_when_conversation_fits_budget() -> None:
    summarizer = DeterministicRuleSummarizer()
    msgs = [
        {"role": "system", "content": "Be concise."},
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello!"},
    ]
    original = copy.deepcopy(msgs)
    budget = estimate_messages_tokens(msgs) + 50

    res = compact_conversation(msgs, summarizer=summarizer, max_input_tokens=budget)
    assert res.compacted is False
    assert res.evicted_count == 0
    assert res.messages == original
    assert res.messages is not msgs
    assert summarizer.calls == []


def test_compact_preserves_decisions_constraints_entities_questions_and_recent_turns() -> None:
    summarizer = DeterministicRuleSummarizer()
    msgs = [
        {"role": "system", "content": "You are a principal database architect."},
        {"role": "user", "content": "Decision: Use PostgreSQL 16\nConstraint: Budget <= $200/month"},
        {"role": "assistant", "content": "Entity: src/db/pool.py\nOpen: Which region for primary?"},
        {"role": "user", "content": "Decision: Deploy primary in eu-west-1\n" + ("context " * 35)},
        {"role": "assistant", "content": "Entity: terraform/rds.tf\n" + ("details " * 35)},
        {"role": "user", "content": "Latest question: What pool size should we configure?"},
        {"role": "assistant", "content": "Set min_size=4 and max_size=20."},
    ]
    total_before = estimate_messages_tokens(msgs)
    budget = total_before - 40

    res = compact_conversation(
        msgs,
        summarizer=summarizer,
        max_input_tokens=budget,
        keep_recent_groups=2,
        max_summary_tokens=160,
    )

    assert res.compacted is True
    assert res.total_tokens <= budget
    assert res.messages[0] == {"role": "system", "content": "You are a principal database architect."}
    assert res.messages[1]["content"].startswith(COMPACTION_TAG)
    assert res.messages[-2:] == msgs[-2:]
    assert res.memory is not None
    assert "Use PostgreSQL 16" in res.memory.decisions
    assert "Deploy primary in eu-west-1" in res.memory.decisions
    assert "Budget <= $200/month" in res.memory.constraints
    assert "src/db/pool.py" in res.memory.entities
    assert "terraform/rds.tf" in res.memory.entities
    assert "Which region for primary?" in res.memory.open_questions


def test_tail_preservation_never_orphans_tool_messages() -> None:
    summarizer = DeterministicRuleSummarizer()
    msgs = [
        {"role": "system", "content": "System rules."},
        {"role": "user", "content": "Decision: Keep audit logs\n" + ("padding " * 80)},
        {"role": "assistant", "content": "Acknowledged.\n" + ("padding " * 80)},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "tc_1", "type": "function", "function": {"name": "check_quota"}}],
        },
        {"role": "tool", "tool_call_id": "tc_1", "content": '{"ok": true}'},
        {"role": "user", "content": "Proceed with deployment."},
    ]
    budget = estimate_messages_tokens(msgs) - 160

    res = compact_conversation(
        msgs,
        summarizer=summarizer,
        max_input_tokens=budget,
        keep_recent_groups=2,
        max_summary_tokens=140,
    )

    assert res.compacted is True
    assert res.total_tokens <= budget
    # El grupo [assistant(tc_1), tool(tc_1)] y el último user forman los 2 grupos recientes íntegros
    roles = [m["role"] for m in res.messages]
    assert roles == ["system", "system", "assistant", "tool", "user"]

    # También cuando se recorta un grupo atómico completo, nunca queda ningún `tool` huérfano
    tight_budget = estimate_messages_tokens([msgs[0], msgs[-1]]) + 140
    res_tight = compact_conversation(
        msgs,
        summarizer=summarizer,
        max_input_tokens=tight_budget,
        keep_recent_groups=2,
        max_summary_tokens=140,
    )
    assert [m["role"] for m in res_tight.messages] == ["system", "system", "user"]


def test_recompaction_merges_prior_memory_into_single_block() -> None:
    summarizer = DeterministicRuleSummarizer()
    round1_msgs = [
        {"role": "system", "content": "Architect assistant."},
        {"role": "user", "content": "Decision: Use Redis 7 for cache\n" + ("alpha " * 35)},
        {"role": "assistant", "content": "Constraint: Max RAM 2GB\n" + ("beta " * 35)},
        {"role": "user", "content": "Check latency target."},
        {"role": "assistant", "content": "Target p95 < 15ms."},
    ]
    budget1 = estimate_messages_tokens(round1_msgs) - 40
    res1 = compact_conversation(
        round1_msgs,
        summarizer=summarizer,
        max_input_tokens=budget1,
        keep_recent_groups=2,
        max_summary_tokens=160,
    )
    assert res1.compacted is True

    round2_msgs = [
        *res1.messages,
        {"role": "user", "content": "Entity: cache/client.py\n" + ("gamma " * 35)},
        {"role": "assistant", "content": "Open: Enable TLS on Redis?\n" + ("delta " * 35)},
        {"role": "user", "content": "Final checklist?"},
    ]
    res2 = compact_conversation(
        round2_msgs,
        summarizer=summarizer,
        max_input_tokens=budget1 + 60,
        keep_recent_groups=1,
        max_summary_tokens=180,
    )

    assert res2.compacted is True
    memory_blocks = [
        m for m in res2.messages if isinstance(m.get("content"), str) and COMPACTION_TAG in m["content"]
    ]
    assert len(memory_blocks) == 1
    assert summarizer.calls[-1][1] is not None
    assert res2.memory is not None
    assert "Use Redis 7 for cache" in res2.memory.decisions
    assert "Max RAM 2GB" in res2.memory.constraints
    assert "cache/client.py" in res2.memory.entities
    assert "Enable TLS on Redis?" in res2.memory.open_questions


def test_openai_compaction_summarizer_with_mock_transport_and_errors() -> None:
    captured: dict[str, Any] = {}

    def ok_handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": (
                                "```json\n"
                                '{"decisions": ["Use FastAPI"], "constraints": ["Python 3.11+"], '
                                '"entities": ["app/main.py"], "open_questions": ["Auth method?"]}\n'
                                "```"
                            ),
                        }
                    }
                ]
            },
        )

    summarizer = OpenAICompactionSummarizer(
        api_key="sk-mock",
        model="gpt-4o-mini",
        transport=httpx.MockTransport(ok_handler),
    )
    mem = summarizer.summarize(
        [{"role": "user", "content": "Let's build with FastAPI on Python 3.11+ in app/main.py."}],
        prior_memory=CompactedMemory(decisions=("Keep REST API",), turns_compacted=2),
        max_summary_tokens=180,
    )
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-mock"
    assert captured["body"]["max_tokens"] == 180
    assert mem.decisions == ("Use FastAPI",)
    assert mem.constraints == ("Python 3.11+",)
    assert mem.entities == ("app/main.py",)
    assert mem.open_questions == ("Auth method?",)
    assert mem.turns_compacted == 3

    err_summarizer = OpenAICompactionSummarizer(
        api_key="sk-mock",
        transport=httpx.MockTransport(lambda req: httpx.Response(500, text="server error")),
    )
    with pytest.raises(ValueError):
        err_summarizer.summarize([{"role": "user", "content": "hi"}])


def test_impossible_token_budget_raises_value_error() -> None:
    summarizer = DeterministicRuleSummarizer()
    msgs = [
        {"role": "system", "content": "Long system specification " * 30},
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "World"},
    ]
    with pytest.raises(ValueError):
        compact_conversation(msgs, summarizer=summarizer, max_input_tokens=10)


def test_tail_shrinks_when_keep_recent_groups_exceeds_budget_and_invalid_tag_fails() -> None:
    summarizer = DeterministicRuleSummarizer()
    msgs = [
        {"role": "system", "content": "Short sys."},
        {"role": "user", "content": "Decision: Use uv\n" + ("word " * 40)},
        {"role": "assistant", "content": "Constraint: Python 3.12\n" + ("word " * 40)},
        {"role": "user", "content": "Recent middle turn " + ("huge " * 60)},
        {"role": "assistant", "content": "Final reply ok."},
    ]
    # Solo el último mensaje + sistema + memoria caben en el presupuesto; debe reducir cola de 2 -> 1
    min_budget = estimate_messages_tokens([msgs[0], msgs[-1]]) + 120
    res = compact_conversation(
        msgs,
        summarizer=summarizer,
        max_input_tokens=min_budget,
        keep_recent_groups=2,
        max_summary_tokens=120,
    )
    assert res.compacted is True
    assert res.total_tokens <= min_budget
    assert res.messages[-1] == msgs[-1]
    assert res.evicted_count == 3
    assert res.memory is not None
    assert "Use uv" in res.memory.decisions
    assert "Python 3.12" in res.memory.constraints

    with pytest.raises(ValueError):
        parse_compacted_memory(f"{COMPACTION_TAG}\nnot-json")


@pytest.mark.live
def test_live_compaction_with_openai() -> None:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        pytest.skip("Set OPENAI_API_KEY to execute the live compaction test.")

    summarizer = OpenAICompactionSummarizer(
        api_key=api_key,
        model=os.environ.get("CS480_OPENAI_MODEL", "gpt-4o-mini"),
    )
    msgs = [
        {"role": "system", "content": "You are a backend architect."},
        {"role": "user", "content": "We decided to use PostgreSQL 16 and keep monthly infra <= $200."},
        {"role": "assistant", "content": "Noted. We will edit src/db/pool.py. Open question: which AWS region?"},
        {"role": "user", "content": "Now review connection pool sizing for 50 workers."},
        {"role": "assistant", "content": "Use min_size=5 and max_size=25 per worker."},
    ]
    budget = estimate_messages_tokens(msgs) - 10
    result = compact_conversation(
        msgs,
        summarizer=summarizer,
        max_input_tokens=budget,
        keep_recent_groups=2,
        max_summary_tokens=180,
    )
    assert result.compacted is True
    assert result.total_tokens <= budget
    assert result.memory is not None
    assert len(result.memory.decisions) >= 1
