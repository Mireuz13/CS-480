from __future__ import annotations

from collections.abc import Sequence

import numpy as np


class ToyCausalTransformer:
    """Deterministic NumPy decoder-only LM modeling rotary/positional attention sensitivity."""

    def __init__(self, vocab_size: int = 32, d_model: int = 16, pad_id: int = 0, seed: int = 7) -> None:
        self.vocab_size = vocab_size
        self.d_model = d_model
        self.pad_id = pad_id
        rng = np.random.default_rng(seed)
        self.tok_emb = rng.normal(0.0, 0.5, size=(vocab_size, d_model))
        self.pos_emb = rng.normal(0.0, 0.35, size=(64, d_model))
        self.wq = rng.normal(0.0, 0.4, size=(d_model, d_model))
        self.wk = rng.normal(0.0, 0.4, size=(d_model, d_model))
        self.wv = rng.normal(0.0, 0.4, size=(d_model, d_model))
        self.lm_head = rng.normal(0.0, 0.6, size=(d_model, vocab_size))

    def forward_last_logits(
        self,
        input_ids: np.ndarray,
        attention_mask: np.ndarray,
        position_ids: np.ndarray,
    ) -> np.ndarray:
        """Compute next-token logits at column -1 respecting causal & padding masks."""
        bsz, seq_len = input_ids.shape
        x = self.tok_emb[input_ids] + self.pos_emb[position_ids]
        q = x @ self.wq
        k = x @ self.wk
        v = x @ self.wv

        causal = np.tril(np.ones((seq_len, seq_len), dtype=bool))
        scores = (q @ np.swapaxes(k, -1, -2)) / np.sqrt(self.d_model)
        key_valid = attention_mask[:, None, :] == 1
        allowed = causal[None, :, :] & key_valid
        masked_scores = np.where(allowed, scores, -1e9)
        masked_scores = masked_scores - np.max(masked_scores, axis=-1, keepdims=True)
        weights = np.exp(masked_scores)
        weights = weights / np.sum(weights, axis=-1, keepdims=True)
        ctx = weights @ v
        hidden = x[:, -1, :] + ctx[:, -1, :]
        return np.asarray(hidden @ self.lm_head, dtype=np.float64)


def generate_single(model: ToyCausalTransformer, prompt_ids: Sequence[int], max_new_tokens: int) -> list[int]:
    """Reference batch=1 decoding free of any padding."""
    seq = list(prompt_ids)
    generated: list[int] = []
    for _ in range(max_new_tokens):
        ids = np.asarray([seq], dtype=np.int64)
        mask = np.ones_like(ids, dtype=np.int64)
        pos = np.arange(len(seq), dtype=np.int64)[None, :]
        logits = model.forward_last_logits(ids, mask, pos)[0]
        nxt = int(np.argmax(logits))
        seq.append(nxt)
        generated.append(nxt)
    return generated


def batched_greedy_generate(
    model: ToyCausalTransformer,
    prompts: Sequence[Sequence[int]],
    max_new_tokens: int,
) -> list[list[int]]:
    """Left-pad prompts and derive position_ids from cumsum(mask)-1 so batch matches single-prompt decoding."""
    if max_new_tokens < 0:
        raise ValueError("max_new_tokens must be non-negative")
    if not prompts:
        return []
    if any(len(p) == 0 for p in prompts):
        raise ValueError("Prompts must be non-empty")

    max_len = max(len(p) for p in prompts)
    bsz = len(prompts)
    input_ids = np.full((bsz, max_len), model.pad_id, dtype=np.int64)
    attention_mask = np.zeros((bsz, max_len), dtype=np.int64)

    for row, p in enumerate(prompts):
        plen = len(p)
        input_ids[row, max_len - plen :] = np.asarray(p, dtype=np.int64)
        attention_mask[row, max_len - plen :] = 1

    generated: list[list[int]] = [[] for _ in range(bsz)]
    for _ in range(max_new_tokens):
        pos_ids = np.maximum(np.cumsum(attention_mask, axis=1) - 1, 0)
        logits = model.forward_last_logits(input_ids, attention_mask, pos_ids)
        next_tokens = np.argmax(logits, axis=-1)
        for row, tok in enumerate(next_tokens):
            generated[row].append(int(tok))
        input_ids = np.concatenate([input_ids, next_tokens[:, None]], axis=1)
        attention_mask = np.concatenate([attention_mask, np.ones((bsz, 1), dtype=np.int64)], axis=1)
    return generated
