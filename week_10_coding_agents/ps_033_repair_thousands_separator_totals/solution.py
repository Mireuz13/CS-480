from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal

_CURRENCY_RE = re.compile(
    r"(?P<paren_neg>\(\s*)?"
    r"(?P<sign>-)?"
    r"(?:USD\s*|\$\s*)+"
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)"
    r"(?P<paren_end>\s*\))?"
    r"|(?P<bare_sign>-)?\b(?P<bare_num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)\b\s*(?:USD)?"
)


def parse_currency_amount(text: str) -> Decimal:
    """Extract an exact Decimal currency amount supporting thousands commas and credits."""
    matches = list(_CURRENCY_RE.finditer(text))
    if not matches:
        raise ValueError(f"No amount found in line: {text!r}")
    # Prefer the last monetary token on an invoice line (e.g., "Rack 2U qty 2: $1,250.50")
    match = matches[-1]
    if match.group("num") is not None:
        raw_num = match.group("num").replace(",", "")
        is_neg = bool(match.group("sign") or (match.group("paren_neg") and match.group("paren_end")))
    else:
        raw_num = match.group("bare_num").replace(",", "")
        is_neg = bool(match.group("bare_sign"))
    value = Decimal(raw_num)
    if is_neg:
        value = -value
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sum_invoice_totals(lines: Sequence[str]) -> Decimal:
    """Sum parsed invoice line amounts ignoring blanks and '#' comments."""
    total = Decimal("0.00")
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        total += parse_currency_amount(line)
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
