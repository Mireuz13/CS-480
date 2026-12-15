"""Suite determinista pytest para #12: Round-Trip Text Through a Tokenizer.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import unicodedata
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
TokenizerLike = mod.TokenizerLike
RoundtripReport = mod.RoundtripReport
ByteBPETokenizer = mod.ByteBPETokenizer
load_offline_hf_tokenizer = mod.load_offline_hf_tokenizer
check_roundtrip = mod.check_roundtrip
count_tokens_by_role = mod.count_tokens_by_role


def test_byte_bpe_tokenizer_protocol_and_bpe_merge_non_additivity() -> None:
    tok = ByteBPETokenizer()
    assert isinstance(tok, TokenizerLike)
    assert tok.vocab_size > 256

    # "the" se fusiona en 1 token (th -> the), mientras "th" + "e" por separado son 2 tokens
    merged_ids = tok.encode("the", add_special_tokens=False)
    split_ids = tok.encode("th", add_special_tokens=False) + tok.encode(
        "e", add_special_tokens=False
    )
    assert len(merged_ids) == 1
    assert len(split_ids) == 2
    assert merged_ids != split_ids


def test_byte_bpe_roundtrip_unicode_code_and_empty_text() -> None:
    tok = ByteBPETokenizer()
    samples = [
        "",
        "   leading and trailing   ",
        "def f(x: int) -> int:\n    return x * 2\n",
        "¡Café con Ñandú, kanjis 日本語 y cohete 🚀!",
    ]
    for sample in samples:
        report = check_roundtrip(tok, sample, add_special_tokens=False, skip_special_tokens=True)
        assert isinstance(report, RoundtripReport)
        assert report.exact_match is True
        assert report.decoded == sample
        assert report.issues == ()
        assert report.token_count == len(report.token_ids)


def test_byte_bpe_special_tokens_flags_and_literal_injection_effect() -> None:
    tok = ByteBPETokenizer()
    ids_with_special = tok.encode("hola", add_special_tokens=True)
    assert ids_with_special[0] == tok.bos_token_id
    assert ids_with_special[-1] == tok.eos_token_id
    assert tok.decode(ids_with_special, skip_special_tokens=True) == "hola"
    assert tok.decode(ids_with_special, skip_special_tokens=False) == "<|bos|>hola<|eos|>"

    # Cuando add_special_tokens=True y skip_special_tokens=False, aparecen artefactos
    report_artifact = check_roundtrip(
        tok, "hola", add_special_tokens=True, skip_special_tokens=False
    )
    assert report_artifact.exact_match is False
    assert "special_token_artifact" in report_artifact.issues

    # Si el texto contenía literalmente "<|eos|>", skip_special_tokens=True lo elimina
    report_stripped = check_roundtrip(
        tok, "hola <|eos|> mundo", add_special_tokens=False, skip_special_tokens=True
    )
    assert report_stripped.exact_match is False
    assert report_stripped.decoded == "hola  mundo"
    assert "special_token_artifact" in report_stripped.issues


def test_byte_bpe_decode_rejects_invalid_token_ids() -> None:
    tok = ByteBPETokenizer()
    with pytest.raises(ValueError):
        tok.decode([-1])
    with pytest.raises(ValueError):
        tok.decode([tok.vocab_size])
    with pytest.raises(ValueError):
        tok.decode([True])  # type: ignore[list-item]


def test_check_roundtrip_detects_unicode_nfkc_and_nfc_normalization() -> None:
    class _NormalizingTokenizer:
        def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
            norm = unicodedata.normalize("NFKC", text)
            return [ord(c) for c in norm]

        def decode(self, ids: list[int], skip_special_tokens: bool = True) -> str:
            return "".join(chr(i) for i in ids)

    tok = _NormalizingTokenizer()
    assert isinstance(tok, TokenizerLike)

    nfd_report = check_roundtrip(tok, "cafe\u0301")
    assert nfd_report.exact_match is False
    assert nfd_report.decoded == "café"
    assert "unicode_normalization" in nfd_report.issues

    ligature_report = check_roundtrip(tok, "ﬁle")
    assert ligature_report.exact_match is False
    assert ligature_report.decoded == "file"
    assert "unicode_normalization" in ligature_report.issues


def test_check_roundtrip_detects_leading_space_unk_and_control_chars() -> None:
    class _SentencePieceQuirkTokenizer:
        def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
            # Simula tokenizador que agrega espacio inicial, reemplaza emojis con <unk>
            # y elimina caracteres de control invisibles.
            cleaned = "".join(ch for ch in text if ch not in ("\x00", "\u200b"))
            if "🚀" in cleaned:
                cleaned = cleaned.replace("🚀", "<unk>")
            out = " " + cleaned if cleaned and not cleaned.startswith(" ") else cleaned
            return [ord(c) for c in out]

        def decode(self, ids: list[int], skip_special_tokens: bool = True) -> str:
            return "".join(chr(i) for i in ids)

    tok = _SentencePieceQuirkTokenizer()

    ws_report = check_roundtrip(tok, "hola")
    assert ws_report.exact_match is False
    assert "leading_trailing_whitespace" in ws_report.issues

    unk_report = check_roundtrip(tok, " lanzamiento 🚀")
    assert unk_report.exact_match is False
    assert "unknown_token" in unk_report.issues

    ctrl_report = check_roundtrip(tok, " token\u200boculto\x00")
    assert ctrl_report.exact_match is False
    assert "control_characters" in ctrl_report.issues


def test_check_roundtrip_reports_content_mismatch_on_lowercase_lossy_tokenizer() -> None:
    class _LowerTokenizer:
        def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
            return [ord(c) for c in text.lower()]

        def decode(self, ids: list[int], skip_special_tokens: bool = True) -> str:
            return "".join(chr(i) for i in ids)

    report = check_roundtrip(_LowerTokenizer(), "Hola Mundo")
    assert report.exact_match is False
    assert report.decoded == "hola mundo"
    assert report.issues == ("content_mismatch",)


def test_count_tokens_by_role_with_byte_bpe_and_hf_style_tokenizer() -> None:
    tok = ByteBPETokenizer()
    messages = [
        {"role": "system", "content": "the"},
        {"role": "user", "content": "hola"},
        {"role": "assistant", "content": "ok"},
        {"role": "user", "content": "the"},
    ]
    counts = count_tokens_by_role(tok, messages, add_special_tokens=False)
    # "hola" -> ["h", "o", "la"] (3 tokens por fusión BPE "la") + "the" (1 token) = 4
    assert counts == {
        "system": 1,
        "user": 3 + 1,
        "assistant": 2,
    }
    assert count_tokens_by_role(tok, [], add_special_tokens=False) == {}

    with pytest.raises(ValueError):
        count_tokens_by_role(tok, [{"role": "", "content": "x"}])


def test_load_offline_hf_tokenizer_lazy_import_and_missing_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded: dict[str, object] = {}

    class _FakeHFAutoModelTok:
        def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
            return ([101] if add_special_tokens else []) + [ord(c) for c in text]

        def decode(self, token_ids: list[int], skip_special_tokens: bool = True) -> str:
            return "".join(chr(i) for i in token_ids if not (skip_special_tokens and i == 101))

    class _FakeAutoTokenizer:
        @classmethod
        def from_pretrained(cls, model_id: str, **kwargs: object) -> _FakeHFAutoModelTok:
            recorded["model_id"] = model_id
            recorded["kwargs"] = kwargs
            return _FakeHFAutoModelTok()

    fake_transformers = SimpleNamespace(AutoTokenizer=_FakeAutoTokenizer)
    real_import = importlib.import_module

    def _mock_import(name: str, package: str | None = None) -> object:
        if name == "transformers":
            return fake_transformers
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _mock_import)
    hf_tok = load_offline_hf_tokenizer("local/qwen-tokenizer")
    assert isinstance(hf_tok, TokenizerLike)
    assert recorded == {
        "model_id": "local/qwen-tokenizer",
        "kwargs": {"local_files_only": True},
    }
    assert check_roundtrip(hf_tok, "hola", add_special_tokens=False).exact_match is True

    def _missing_import(name: str, package: str | None = None) -> object:
        if name == "transformers":
            raise ImportError("No module named 'transformers'")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _missing_import)
    with pytest.raises(ImportError, match="transformers"):
        load_offline_hf_tokenizer("local/qwen-tokenizer")
