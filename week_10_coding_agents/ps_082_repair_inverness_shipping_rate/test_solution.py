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
    module_name = f"cs480_ps082_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
parse_uk_outcode = mod.parse_uk_outcode
classify_shipping_zone = mod.classify_shipping_zone
calculate_shipping_cost = mod.calculate_shipping_cost


def test_mainland_single_letter_smoke() -> None:
    assert classify_shipping_zone("E1 6AN") == "standard"
    assert classify_shipping_zone("M1 1AE") == "standard"
    assert calculate_shipping_cost("G2 3BZ", 1.5) == Decimal("4.99")


def test_inverness_iv_postcodes_always_route_to_highlands() -> None:
    for code in ("IV1 1AA", "iv2 4bb", "IV30 6XX", "IV11AA", "IV63 9ZZ"):
        assert classify_shipping_zone(code) == "highlands", code
        assert calculate_shipping_cost(code, 2.0) == Decimal("14.99")


def test_integer_district_comparison_avoids_lexicographic_false_positives() -> None:
    # PA3 ("3") is between "20" and "49" lexicographically, yet is Renfrewshire mainland!
    assert classify_shipping_zone("PA3 2TQ") == "standard"
    assert classify_shipping_zone("PA20 0AA") == "highlands"
    # AB9 / AB10 are Aberdeen mainland, whereas AB35 and AB55 are Highlands
    assert classify_shipping_zone("AB10 1AA") == "standard"
    assert classify_shipping_zone("AB35 5YN") == "highlands"
    assert classify_shipping_zone("AB55 4AB") == "highlands"
    # Northern Ireland BT
    assert classify_shipping_zone("BT1 5GS") == "northern_ireland"


def test_all_scottish_highland_tiers_and_invalid_inputs() -> None:
    for code in ("HS1 2AB", "KW1 4YT", "ZE1 0AB", "FK19 8AB", "KA27 8AA", "PH22 1AA", "TR21 0NW"):
        assert classify_shipping_zone(code) == "highlands", code

    assert parse_uk_outcode("SW1A 1AA") == ("SW", 1)
    assert parse_uk_outcode("iv306xx") == ("IV", 30)

    with pytest.raises(ValueError):
        classify_shipping_zone("")
    with pytest.raises(ValueError):
        calculate_shipping_cost("IV1 1AA", 0.0)
