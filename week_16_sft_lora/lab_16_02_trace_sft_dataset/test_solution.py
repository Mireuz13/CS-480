from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_lab16_02_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
IGNORE_INDEX = mod.IGNORE_INDEX
TraceTurn = mod.TraceTurn
AgentTrace = mod.AgentTrace
ChatSegmentTokenizer = mod.ChatSegmentTokenizer
build_trace_sft_dataset = mod.build_trace_sft_dataset


def test_masks_system_user_and_tool_turns_with_minus_100_while_preserving_assistant_and_eot() -> None:
    tok = ChatSegmentTokenizer()
    good = AgentTrace(
        "t_good",
        verified=True,
        loop_detected=False,
        turns=(
            TraceTurn("system", "Use tools safely"),
            TraceTurn("user", "Find billing bug"),
            TraceTurn("assistant", "call grep billing"),
            TraceTurn("tool", "matched line 42"),
            TraceTurn("assistant", "Fixed line 42"),
        ),
    )
    bad_unverified = AgentTrace("t_fail", verified=False, loop_detected=False, turns=(TraceTurn("assistant", "wrong"),))
    bad_loop = AgentTrace("t_loop", verified=True, loop_detected=True, turns=(TraceTurn("assistant", "repeat"),))

    rep = build_trace_sft_dataset([good, bad_unverified, bad_loop], tok, max_seq_len=128)
    assert rep.skipped_unverified_or_loop == 2
    assert len(rep.examples) == 1

    ex = rep.examples[0]
    assert len(ex.input_ids) == len(ex.labels)
    # Assistant turns: (3 + 1 EOT) + (3 + 1 EOT) = 8 supervised tokens!
    assert ex.supervised_token_count == 8
    # End token ID must appear in labels for assistant turns
    assert tok.id_of("<|im_end|>") in ex.labels
    # Opening tokens (system/user) must strictly be masked
    assert ex.labels[:6] == [IGNORE_INDEX] * 6


def test_drops_examples_whose_truncation_leaves_zero_supervised_tokens() -> None:
    tok = ChatSegmentTokenizer()
    long_prompt = AgentTrace(
        "t_trunc",
        verified=True,
        loop_detected=False,
        turns=(
            TraceTurn("system", " ".join(f"rule{i}" for i in range(20))),
            TraceTurn("assistant", "done"),
        ),
    )
    rep = build_trace_sft_dataset([long_prompt], tok, max_seq_len=10)
    assert rep.examples == []
    assert rep.skipped_no_supervised_tokens == 1


def test_validation() -> None:
    with pytest.raises(ValueError):
        build_trace_sft_dataset([], ChatSegmentTokenizer(), max_seq_len=0)
