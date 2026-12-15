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
    module_name = f"cs480_ps094_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
BatchItem = mod.BatchItem
ItemPrediction = mod.ItemPrediction
MockBatchModelClient = mod.MockBatchModelClient
classify_and_extract_batch = mod.classify_and_extract_batch


def _sample_five() -> list:
    return [
        BatchItem("t1", "Duplicate invoice charge need refund"),
        BatchItem("t2", "Login token expired 500 outage"),
        BatchItem("t3", "Update account address please"),
        BatchItem("t4", "Password reset broken on mobile"),
        BatchItem("t5", "Urgent billing breach alert"),
    ]


def test_five_items_run_in_single_call_with_low_token_cost() -> None:
    client = MockBatchModelClient(system_overhead_tokens=200)
    preds = classify_and_extract_batch(_sample_five(), "Classify tickets", client, max_batch_size=10)

    assert [p.item_id for p in preds] == ["t1", "t2", "t3", "t4", "t5"]
    assert [(p.category, p.urgent) for p in preds] == [
        ("billing", False),
        ("auth", True),
        ("general", False),
        ("auth", False),
        ("billing", True),
    ]
    # Quantitative optimization bounds that fail on naive N-call starter
    assert client.call_count <= 1
    assert client.total_prompt_tokens <= 400


def test_out_of_order_model_response_still_matches_input_order() -> None:
    client = MockBatchModelClient(system_overhead_tokens=200, reverse_batch_order=True)
    preds = classify_and_extract_batch(_sample_five(), "Classify tickets", client, max_batch_size=10)
    assert [p.item_id for p in preds] == ["t1", "t2", "t3", "t4", "t5"]
    assert client.call_count == 1


def test_empty_and_chunked_batches() -> None:
    empty_client = MockBatchModelClient()
    assert classify_and_extract_batch([], "Classify", empty_client) == []
    assert empty_client.call_count == 0

    chunk_client = MockBatchModelClient()
    items = [BatchItem(f"id-{i}", f"invoice #{i}") for i in range(5)]
    preds = classify_and_extract_batch(items, "Classify", chunk_client, max_batch_size=2)
    assert len(preds) == 5
    assert chunk_client.call_count == 3


def test_invalid_batch_size_raises() -> None:
    client = MockBatchModelClient()
    with pytest.raises(ValueError):
        classify_and_extract_batch([], "Classify", client, max_batch_size=0)
