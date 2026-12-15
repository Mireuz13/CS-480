from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

IGNORE_INDEX: int = -100


@dataclass(frozen=True, slots=True)
class TraceTurn:
    """Single message turn inside an agent trajectory."""

    role: Literal["system", "user", "assistant", "tool"]
    content: str


@dataclass(frozen=True, slots=True)
class AgentTrace:
    """Recorded multi-turn agent execution trace with quality flags."""

    trace_id: str
    verified: bool
    loop_detected: bool
    turns: tuple[TraceTurn, ...]


@dataclass(frozen=True, slots=True)
class SFTExample:
    """Tokenized training sequence paired with loss-masked target labels."""

    trace_id: str
    input_ids: list[int]
    labels: list[int]
    supervised_token_count: int


@dataclass(frozen=True, slots=True)
class SFTDatasetReport:
    """Curated SFT dataset plus filtering and masking telemetry."""

    examples: list[SFTExample]
    skipped_unverified_or_loop: int
    skipped_no_supervised_tokens: int
    total_tokens: int
    total_supervised_tokens: int


class ChatSegmentTokenizer:
    """Deterministic invertible word/special-token tokenizer for offline ChatML formatting."""

    SPECIAL_TOKENS: tuple[str, ...] = ("<|im_start|>", "<|im_end|>", "system", "user", "assistant", "tool")

    def __init__(self) -> None:
        self.vocab: dict[str, int] = {tok: idx for idx, tok in enumerate(self.SPECIAL_TOKENS)}

    def encode_piece(self, text: str) -> list[int]:
        """Encode plain text or special delimiters into stable integer IDs."""
        ids: list[int] = []
        for token in text.split():
            if token not in self.vocab:
                self.vocab[token] = len(self.vocab)
            ids.append(self.vocab[token])
        return ids

    def id_of(self, special_token: str) -> int:
        """Return integer ID for a reserved special token."""
        return self.vocab[special_token]


def build_trace_sft_dataset(
    traces: Sequence[AgentTrace],
    tokenizer: ChatSegmentTokenizer,
    *,
    max_seq_len: int = 256,
) -> SFTDatasetReport:
    """Filter verified traces, format ChatML segments, and apply -100 masking to non-assistant turns."""
    if max_seq_len < 1:
        raise ValueError("max_seq_len must be positive")

    start_id = tokenizer.id_of("<|im_start|>")
    end_id = tokenizer.id_of("<|im_end|>")

    examples: list[SFTExample] = []
    skipped_bad = 0
    skipped_empty = 0
    total_toks = 0
    total_sup = 0

    for trace in traces:
        if not trace.verified or trace.loop_detected:
            skipped_bad += 1
            continue

        input_ids: list[int] = []
        labels: list[int] = []

        for turn in trace.turns:
            role_id = tokenizer.id_of(turn.role)
            header = [start_id, role_id]
            body = tokenizer.encode_piece(turn.content)
            footer = [end_id]

            # Opening role header is prompt scaffolding -> always masked (-100)
            input_ids.extend(header)
            labels.extend([IGNORE_INDEX] * len(header))

            # Body + closing EOT supervised ONLY when role == "assistant"
            segment = [*body, *footer]
            input_ids.extend(segment)
            if turn.role == "assistant":
                labels.extend(segment)
            else:
                labels.extend([IGNORE_INDEX] * len(segment))

        input_ids = input_ids[:max_seq_len]
        labels = labels[:max_seq_len]
        sup_count = sum(1 for y in labels if y != IGNORE_INDEX)
        if sup_count == 0:
            skipped_empty += 1
            continue

        examples.append(
            SFTExample(
                trace_id=trace.trace_id,
                input_ids=input_ids,
                labels=labels,
                supervised_token_count=sup_count,
            )
        )
        total_toks += len(input_ids)
        total_sup += sup_count

    return SFTDatasetReport(
        examples=examples,
        skipped_unverified_or_loop=skipped_bad,
        skipped_no_supervised_tokens=skipped_empty,
        total_tokens=total_toks,
        total_supervised_tokens=total_sup,
    )
