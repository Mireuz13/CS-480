from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class BatchItem:
    """Input document or ticket item to classify in batch."""

    item_id: str
    text: str


@dataclass(frozen=True, slots=True)
class ItemPrediction:
    """Structured label and urgency score extracted for one item."""

    item_id: str
    category: str
    urgent: bool


class BatchModelClient(Protocol):
    """Transport interface tracking call count and prompt/completion token usage."""

    call_count: int
    total_prompt_tokens: int

    def complete(self, prompt: str) -> str:
        """Execute a synchronous completion and record token telemetry."""
        ...


class MockBatchModelClient:
    """Deterministic model mock supporting single-item and batched JSON prompts."""

    def __init__(self, *, system_overhead_tokens: int = 200, reverse_batch_order: bool = False) -> None:
        self.system_overhead_tokens = system_overhead_tokens
        self.reverse_batch_order = reverse_batch_order
        self.call_count = 0
        self.total_prompt_tokens = 0
        self.prompts_seen: list[str] = []

    @staticmethod
    def _classify_text(text: str) -> tuple[str, bool]:
        lowered = text.lower()
        urgent = any(k in lowered for k in ("outage", "down", "urgent", "breach", "500"))
        if any(k in lowered for k in ("invoice", "refund", "charge", "billing")):
            return ("billing", urgent)
        if any(k in lowered for k in ("login", "password", "token", "auth")):
            return ("auth", urgent)
        return ("general", urgent)

    def complete(self, prompt: str) -> str:
        """Charge fixed instruction prefix tokens per call and return JSON response."""
        self.call_count += 1
        self.prompts_seen.append(prompt)
        body_tokens = max(1, len(prompt.split()))
        self.total_prompt_tokens += self.system_overhead_tokens + body_tokens

        batch_match = re.search(r"BATCH_JSON:\s*(\[.*\])", prompt, flags=re.DOTALL)
        if batch_match:
            items = json.loads(batch_match.group(1))
            results = []
            for entry in items:
                cat, urg = self._classify_text(entry["text"])
                results.append({"item_id": entry["item_id"], "category": cat, "urgent": urg})
            if self.reverse_batch_order:
                results.reverse()
            return json.dumps({"results": results})

        single_match = re.search(r"ITEM_JSON:\s*(\{.*\})", prompt, flags=re.DOTALL)
        if single_match:
            entry = json.loads(single_match.group(1))
            cat, urg = self._classify_text(entry["text"])
            return json.dumps({"item_id": entry["item_id"], "category": cat, "urgent": urg})

        raise ValueError("Unrecognized prompt format; expected ITEM_JSON: or BATCH_JSON:")


def classify_and_extract_batch(
    items: Sequence[BatchItem],
    instruction: str,
    client: BatchModelClient,
    *,
    max_batch_size: int = 10,
) -> list[ItemPrediction]:
    """Batch items into bounded structured calls and align outputs by item_id."""
    if max_batch_size < 1:
        raise ValueError("max_batch_size must be at least 1")
    if not items:
        return []

    seen_ids = [item.item_id for item in items]
    if len(set(seen_ids)) != len(seen_ids):
        raise ValueError("Duplicate item_id in batch")

    predictions: list[ItemPrediction] = []
    for start in range(0, len(items), max_batch_size):
        chunk = items[start : start + max_batch_size]
        payload = [{"item_id": item.item_id, "text": item.text} for item in chunk]
        prompt = (
            f"INSTRUCTION: {instruction}\n"
            f"BATCH_JSON: {json.dumps(payload, separators=(',', ':'))}"
        )
        raw = client.complete(prompt)
        parsed = json.loads(raw)
        rows = parsed["results"] if isinstance(parsed, dict) and "results" in parsed else parsed
        by_id: dict[str, ItemPrediction] = {}
        for row in rows:
            item_id = str(row["item_id"])
            by_id[item_id] = ItemPrediction(
                item_id=item_id,
                category=str(row["category"]),
                urgent=bool(row["urgent"]),
            )
        for item in chunk:
            if item.item_id not in by_id:
                raise ValueError(f"Model omitted batch prediction for item_id={item.item_id!r}")
            predictions.append(by_id[item.item_id])
    return predictions
