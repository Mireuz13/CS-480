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
    raise NotImplementedError("Implement trace SFT dataset builder with exact -100 loss masking.")
