from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal

_BUGGY_AMOUNT_RE = re.compile(r"\$?\s*(\d+(?:\.\d+)?)")


def parse_currency_amount(text: str) -> Decimal:
    """BUGGY STARTER: regex stops at thousands commas ('$1,250.50' -> Decimal('1'))."""
    match = _BUGGY_AMOUNT_RE.search(text)
    if not match:
        raise ValueError(f"No amount found in line: {text!r}")
    return Decimal(match.group(1)).quantize(Decimal("0.01"))


def sum_invoice_totals(lines: Sequence[str]) -> Decimal:
    """Sum parsed invoice line amounts ignoring blanks and '#' comments."""
    total = Decimal("0.00")
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        total += parse_currency_amount(line)
    return total.quantize(Decimal("0.01"))
