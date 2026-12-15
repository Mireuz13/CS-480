from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps056_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SecretRedactor = mod.SecretRedactor


def test_redacts_api_keys_aws_pem_and_db_urls_recursively() -> None:
    redactor = SecretRedactor()
    original = {
        "system": "Check auth logs",
        "messages": [
            {"role": "user", "content": "Key sk-live-secretToken99 and AKIAIOSFODNN7EXAMPLE"},
            {"role": "tool", "content": "postgres://admin:SuperPass123@db.internal:5432/prod"},
        ],
        "cert": "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAK\n-----END RSA PRIVATE KEY-----",
    }
    res = redactor.redact_payload(original)
    serialized = str(res.sanitized)
    assert "sk-live-secretToken99" not in serialized
    assert "AKIAIOSFODNN7EXAMPLE" not in serialized
    assert "admin:SuperPass123" not in serialized
    assert "MIIEowIBAAK" not in serialized
    assert res.secrets_redacted == 4
    # Input object must remain unmutated
    assert "sk-live-secretToken99" in original["messages"][0]["content"]


def test_deterministic_placeholder_reuse_and_local_restore() -> None:
    redactor = SecretRedactor()
    text = "First sk-proj-abcd12345 then sk-proj-abcd12345 and Bearer tok_1234567890"
    res = redactor.redact_text(text)
    assert res.sanitized.count("[REDACTED_API_KEY_1]") == 2
    assert "[REDACTED_BEARER_TOKEN_1]" in res.sanitized
    assert SecretRedactor.restore_local(res.sanitized, res.placeholder_map) == text
