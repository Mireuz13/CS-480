from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

ShippingZone = Literal["standard", "highlands", "northern_ireland"]

_INWARD_SUFFIX_RE = re.compile(r"^\d[A-Z]{2}$")
_OUTCODE_RE = re.compile(r"^([A-Z]{1,2})(\d{1,2})[A-Z]?$")

_HIGHLAND_DISTRICT_RANGES: dict[str, tuple[tuple[int, int], ...]] = {
    "IV": ((1, 63),),
    "HS": ((1, 9),),
    "KW": ((1, 17),),
    "ZE": ((1, 3),),
    "IM": ((1, 99),),
    "AB": ((31, 38), (41, 56)),
    "FK": ((17, 21),),
    "KA": ((27, 28),),
    "PA": ((20, 49), (60, 78)),
    "PH": ((17, 26), (30, 44), (49, 50)),
    "TR": ((21, 25),),
}


def parse_uk_outcode(postcode: str) -> tuple[str, int]:
    """Parse UK postcode (spaced or compact) into (area_letters, numeric_district)."""
    compact = re.sub(r"\s+", "", postcode.strip().upper())
    if not compact:
        raise ValueError("Empty postcode")

    outcode = compact
    if len(compact) >= 5 and _INWARD_SUFFIX_RE.match(compact[-3:]):
        outcode = compact[:-3]

    match = _OUTCODE_RE.match(outcode)
    if not match:
        raise ValueError(f"Invalid UK postcode: {postcode!r}")
    area, district_str = match.groups()
    return (area, int(district_str))


def classify_shipping_zone(postcode: str) -> ShippingZone:
    """Classify UK shipping zone using numeric postcode district rules."""
    area, district = parse_uk_outcode(postcode)
    if area == "BT":
        return "northern_ireland"
    for low, high in _HIGHLAND_DISTRICT_RANGES.get(area, ()):
        if low <= district <= high:
            return "highlands"
    return "standard"


def calculate_shipping_cost(postcode: str, weight_kg: float) -> Decimal:
    """Compute GBP shipping total for destination zone and parcel weight."""
    if weight_kg <= 0:
        raise ValueError("weight_kg must be positive")
    zone = classify_shipping_zone(postcode)
    base = {
        "standard": Decimal("4.99"),
        "northern_ireland": Decimal("9.99"),
        "highlands": Decimal("14.99"),
    }[zone]
    extra_kg = Decimal(str(max(0.0, weight_kg - 2.0)))
    total = base + (Decimal("1.50") * extra_kg)
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
