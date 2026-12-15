from __future__ import annotations

import importlib.util
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps033_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
parse_currency_amount = mod.parse_currency_amount
sum_invoice_totals = mod.sum_invoice_totals


def test_sub_thousand_smoke() -> None:
    lines = ["Hosting: $49.95", "Support: $250.05"]
    assert sum_invoice_totals(lines) == Decimal("300.00")


def test_amounts_over_999_with_thousands_commas() -> None:
    lines = [
        "# Q3 Invoice",
        "GPU Cluster: $1,250.50",
        "Enterprise Support: $12,345.00",
        "Rack 2x Server 4: $2,000",
    ]
    assert parse_currency_amount("GPU Cluster: $1,250.50") == Decimal("1250.50")
    assert sum_invoice_totals(lines) == Decimal("15595.50")


def test_negative_credits_and_accounting_parens() -> None:
    lines = [
        "Compute: $1,500.00",
        "Credit memo: ($250.25)",
        "Discount: -$49.75",
    ]
    assert sum_invoice_totals(lines) == Decimal("1200.00")


def test_invalid_line_raises() -> None:
    with pytest.raises(ValueError):
        parse_currency_amount("No price listed here")
