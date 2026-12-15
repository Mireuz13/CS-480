from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps042_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SpecialistReply = mod.SpecialistReply
route_with_specialists = mod.route_with_specialists


class KeywordRouter:
    def classify(self, ticket_id: str, user_message: str, candidates: list[str]) -> str:
        low = user_message.lower()
        if "invoice" in low or "refund" in low:
            return "billing"
        if "sso" in low or "oauth" in low:
            return "security"
        return "general"


class LambdaSpecialist:
    def __init__(self, fn) -> None:
        self._fn = fn

    def handle(self, ticket_id: str, user_message: str, visited_agents: tuple[str, ...]):
        return self._fn(ticket_id, user_message, visited_agents)


def test_clean_single_hop_and_legitimate_transfer() -> None:
    specialists = {
        "general": LambdaSpecialist(
            lambda _t, _m, _v: SpecialistReply("Forwarding to billing review", handoff_to="billing")
        ),
        "billing": LambdaSpecialist(
            lambda t, _m, _v: SpecialistReply(f"Issued credit for {t}", handoff_to=None)
        ),
    }
    res = route_with_specialists(
        "TKT-10",
        "Need help with something weird",
        KeywordRouter(),
        specialists,
    )
    assert res.final_agent == "billing"
    assert res.visited_agents == ["general", "billing"]
    assert res.hop_count == 2
    assert res.escalated_to_human is False


def test_ping_pong_cycle_breaks_and_escalates_cleanly() -> None:
    specialists = {
        "billing": LambdaSpecialist(
            lambda _t, _m, _v: SpecialistReply("Looks like SSO config", handoff_to="security")
        ),
        "security": LambdaSpecialist(
            lambda _t, _m, _v: SpecialistReply("Actually it is billing plan", handoff_to="billing")
        ),
    }
    res = route_with_specialists("TKT-99", "Broken invoice during SSO", KeywordRouter(), specialists)
    assert res.escalated_to_human is True
    assert res.visited_agents == ["billing", "security"]
    assert "cycle" in (res.escalation_reason or "").lower()


def test_unknown_initial_route_falls_back_and_max_hops_guards() -> None:
    class BadRouter:
        def classify(self, ticket_id: str, user_message: str, candidates: list[str]) -> str:
            return "nonexistent"

    specialists = {
        "general": LambdaSpecialist(lambda _t, _m, _v: SpecialistReply("pass", handoff_to="a")),
        "a": LambdaSpecialist(lambda _t, _m, _v: SpecialistReply("pass", handoff_to="b")),
        "b": LambdaSpecialist(lambda _t, _m, _v: SpecialistReply("done")),
    }
    capped = route_with_specialists("TKT-5", "help", BadRouter(), specialists, max_hops=2)
    assert capped.escalated_to_human is True
    assert capped.visited_agents == ["general", "a"]


@pytest.mark.live
def test_live_specialist_handoff_requires_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live handoff test")
