"""Suite determinista pytest para w00_11: Tokenizers HuggingFace y Round-Trip.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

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
TokenizerProtocol = mod.TokenizerProtocol
RoundtripResult = mod.RoundtripResult
ByteLevelLocalTokenizer = mod.ByteLevelLocalTokenizer
HFTokenizerAdapter = mod.HFTokenizerAdapter
load_hf_tokenizer = mod.load_hf_tokenizer
count_tokens = mod.count_tokens
roundtrip_check = mod.roundtrip_check
truncate_to_token_budget = mod.truncate_to_token_budget


class _FakeHFTokenizer:
    """Simula un `PreTrainedTokenizerFast` con soporte de tokens especiales."""

    def __init__(self) -> None:
        self.vocab: dict[str, int] = {"<bos>": 1, "<eos>": 2}
        self.inv_vocab: dict[int, str] = {1: "<bos>", 2: "<eos>"}
        self.calls: list[tuple[str, dict[str, object]]] = []

    def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
        self.calls.append(("encode", {"text": text, "add_special_tokens": add_special_tokens}))
        ids: list[int] = [1] if add_special_tokens else []
        for word in text.split(" "):
            if word not in self.vocab:
                idx = len(self.vocab) + 1
                self.vocab[word] = idx
                self.inv_vocab[idx] = word
            ids.append(self.vocab[word])
        if add_special_tokens:
            ids.append(2)
        return ids

    def decode(self, token_ids: list[int], skip_special_tokens: bool = False) -> str:
        self.calls.append(
            ("decode", {"token_ids": list(token_ids), "skip_special_tokens": skip_special_tokens})
        )
        tokens = [
            self.inv_vocab[tid]
            for tid in token_ids
            if not (skip_special_tokens and tid in (1, 2))
        ]
        return " ".join(tokens)


class _LossyLowercaseTokenizer:
    """Simula un tokenizer con pérdida (normaliza a minúsculas y colapsa espacios)."""

    def encode(self, text: str) -> list[int]:
        normalized = " ".join(text.lower().split())
        return [ord(ch) for ch in normalized]

    def decode(self, ids: list[int]) -> str:
        return "".join(chr(i) for i in ids)


def test_protocol_compliance_for_local_and_hf_adapter() -> None:
    local_tok = ByteLevelLocalTokenizer()
    adapter = HFTokenizerAdapter(_FakeHFTokenizer())
    assert isinstance(local_tok, TokenizerProtocol)
    assert isinstance(adapter, TokenizerProtocol)


def test_byte_level_tokenizer_roundtrip_code_and_unicode() -> None:
    tok = ByteLevelLocalTokenizer()
    samples = [
        "",
        "def sumar(a: int, b: int) -> int:\n    return a + b\n",
        "¡Café con Ñandú y agente 🤖!",
    ]
    for sample in samples:
        result = roundtrip_check(tok, sample)
        assert isinstance(result, RoundtripResult)
        assert result.original == sample
        assert result.decoded == sample
        assert result.token_count == len(result.token_ids)
        assert result.exact_match is True


def test_byte_level_tokenizer_rejects_invalid_ids_and_broken_utf8() -> None:
    tok = ByteLevelLocalTokenizer()
    with pytest.raises(ValueError):
        tok.decode([-1])
    with pytest.raises(ValueError):
        tok.decode([256])
    with pytest.raises(ValueError):
        tok.decode([True])  # type: ignore[list-item]
    # Byte inicial UTF-8 de 2 bytes (0xC3) sin byte de continuación
    with pytest.raises(ValueError):
        tok.decode([0xC3])


def test_roundtrip_check_detects_lossy_tokenizer_mismatch() -> None:
    lossy = _LossyLowercaseTokenizer()
    result = roundtrip_check(lossy, "Hola   MUNDO")
    assert result.original == "Hola   MUNDO"
    assert result.decoded == "hola mundo"
    assert result.exact_match is False
    assert result.token_count == len("hola mundo")


def test_count_tokens_and_truncate_to_token_budget() -> None:
    tok = ByteLevelLocalTokenizer()
    text = "abcdef"
    assert count_tokens(tok, "") == 0
    assert count_tokens(tok, text) == 6
    assert truncate_to_token_budget(tok, text, 0) == ""
    assert truncate_to_token_budget(tok, text, 3) == "abc"
    assert truncate_to_token_budget(tok, text, 50) == "abcdef"
    with pytest.raises(ValueError):
        truncate_to_token_budget(tok, text, -1)


def test_hf_tokenizer_adapter_respects_special_token_flags() -> None:
    fake = _FakeHFTokenizer()
    adapter = HFTokenizerAdapter(fake, add_special_tokens=False, skip_special_tokens=True)

    result = roundtrip_check(adapter, "agentic systems")
    assert result.exact_match is True
    assert result.token_count == 2
    assert fake.calls[0] == ("encode", {"text": "agentic systems", "add_special_tokens": False})
    assert fake.calls[1] == (
        "decode",
        {"token_ids": result.token_ids, "skip_special_tokens": True},
    )


def test_load_hf_tokenizer_lazy_import_uses_local_files_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded: dict[str, object] = {}
    fake_hf = _FakeHFTokenizer()

    class _FakeAutoTokenizer:
        @classmethod
        def from_pretrained(cls, model_id: str, **kwargs: object) -> _FakeHFTokenizer:
            recorded["model_id"] = model_id
            recorded["kwargs"] = kwargs
            return fake_hf

    fake_transformers = SimpleNamespace(AutoTokenizer=_FakeAutoTokenizer)
    real_import = importlib.import_module

    def _mock_import(name: str, package: str | None = None) -> object:
        if name == "transformers":
            return fake_transformers
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _mock_import)

    adapter = load_hf_tokenizer("Qwen/Qwen2.5-0.5B-Instruct", local_files_only=True)
    assert isinstance(adapter, HFTokenizerAdapter)
    assert recorded == {
        "model_id": "Qwen/Qwen2.5-0.5B-Instruct",
        "kwargs": {"local_files_only": True},
    }
    assert roundtrip_check(adapter, "hola mundo").exact_match is True


def test_load_hf_tokenizer_raises_clear_import_error_when_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = importlib.import_module

    def _missing_transformers(name: str, package: str | None = None) -> object:
        if name == "transformers":
            raise ImportError("No module named 'transformers'")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _missing_transformers)

    with pytest.raises(ImportError, match="transformers"):
        load_hf_tokenizer("gpt2")
