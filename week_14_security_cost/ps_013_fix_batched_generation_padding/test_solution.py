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
    module_name = f"cs480_ps013_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToyCausalTransformer = mod.ToyCausalTransformer
generate_single = mod.generate_single
batched_greedy_generate = mod.batched_greedy_generate


def test_equal_length_prompts_smoke() -> None:
    model = ToyCausalTransformer()
    prompts = [[2, 5, 9, 11], [3, 7, 4, 15]]
    batched = batched_greedy_generate(model, prompts, max_new_tokens=4)
    assert batched[0] == generate_single(model, prompts[0], 4)
    assert batched[1] == generate_single(model, prompts[1], 4)


def test_unequal_length_batch_matches_single_prompt_generation_exactly() -> None:
    model = ToyCausalTransformer()
    prompts = [
        [2, 5],
        [4, 8, 12, 16, 20, 24, 28, 30],
        [3, 7, 11, 13],
    ]
    batched = batched_greedy_generate(model, prompts, max_new_tokens=6)
    for row, prompt in enumerate(prompts):
        ref = generate_single(model, prompt, 6)
        assert batched[row] == ref, f"Row {row} corrupted by padding: {batched[row]} != {ref}"


def test_empty_prompt_batch_and_validation() -> None:
    model = ToyCausalTransformer()
    assert batched_greedy_generate(model, [], 4) == []
    with pytest.raises(ValueError):
        batched_greedy_generate(model, [[], [1, 2]], 3)
