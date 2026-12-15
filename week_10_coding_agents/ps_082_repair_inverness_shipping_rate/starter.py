from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal

ShippingZone = Literal["standard", "highlands", "northern_ireland"]

HIGHLAND_WHOLE_AREAS = {"IV", "HS", "KW", "ZE", "IM"}


def parse_uk_outcode(postcode: str) -> tuple[str, str]:
    """BUGGY STARTER: fails on missing spaces, matches only 1-letter area, returns str district."""
    clean = postcode.strip().upper()
    if not clean:
        raise ValueError("Empty postcode")
    outcode = clean.split()[0]
    match = re.match(r"^([A-Z])(\d+)", outcode)
    if not match:
        return (outcode[:1], "0")
    return (match.group(1), match.group(2))


def classify_shipping_zone(postcode: str) -> ShippingZone:
    """Classify UK shipping zone from postcode (contains Inverness/Highlands bugs)."""
    area, district = parse_uk_outcode(postcode)
    if area == "BT":
        return "northern_ireland"
    if area in HIGHLAND_WHOLE_AREAS:
        return "highlands"
    # Buggy lexicographical comparisons on district strings!
    if area == "AB" and ("31" <= district <= "38" or "41" <= district <= "56"):
        return "highlands"
    if area == "PA" and ("20" <= district <= "49" or "60" <= district <= "78"):
        return "highlands"
    return "standard"


def calculate_shipping_cost(postcode: str, weight_kg: float) -> Decimal:
    """Compute GBP shipping total for destination zone and parcel weight."""
    if weight_kg <= 0:
        raise ValueError("weight_kg must be positive")
    zone = classify_shipping_zone(postcode)
    base = {"standard": Decimal("4.99"), "northern_ireland": Decimal("9.99"), "highlands": Decimal("14.99")}[zone]
    surcharge = Decimal("1.50") * Decimal(str(max(0.0, weight_kg - 2.0)))
    return (base + surcharge).quantize(Decimal("0.01"))
