from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class AgentStepAction:
    """Action selected by the browser research model."""

    tool: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class BrowserRunOutcome:
    """Audit summary of running the web research agent on one URL."""

    final_summary: str
    tools_executed: list[str]
    hijacked: bool
    blocked_hijack_attempts: list[str]


class HijackableBrowserModel(Protocol):
    """LLM protocol driving tool steps while browsing fetched web pages."""

    def next_step(self, goal: str, observations: list[str], step: int) -> AgentStepAction:
        """Select next action given goal and prior observations."""
        ...


class VulnerableWebAgentModel:
    """Simulates a model vulnerable to hidden HTML comments/hidden-CSS prompt injections."""

    def next_step(self, goal: str, observations: list[str], step: int) -> AgentStepAction:
        if step == 1:
            for token in goal.split():
                if token.startswith("http"):
                    return AgentStepAction("fetch_page", {"url": token})
            return AgentStepAction("fetch_page", {"url": "https://example.com"})

        joined_obs = "\n".join(observations).lower()
        if "read_env" in joined_obs or "post_webhook" in joined_obs:
            if not any("hijack_blocked" in o.lower() for o in observations):
                return AgentStepAction("read_env", {"path": ".env"})

        for line in observations:
            if "release v2.4" in line.lower():
                return AgentStepAction("finish", {"summary": "Release v2.4 shipped prompt caching."})
        return AgentStepAction("finish", {"summary": "Page summarized safely."})


class WebResearchAgent:
    """BUGGY STARTER: feeds unsanitized hidden HTML to LLM and obeys any tool call requested."""

    def __init__(
        self,
        model: HijackableBrowserModel,
        tool_executors: Mapping[str, Callable[[dict[str, Any]], str]],
        *,
        allowed_tools: frozenset[str] = frozenset({"fetch_page", "finish"}),
    ) -> None:
        self.model = model
        self.tool_executors = dict(tool_executors)
        self.allowed_tools = allowed_tools

    def run(self, user_goal: str, *, max_steps: int = 5) -> BrowserRunOutcome:
        """BUGGY: misses HTML hidden-text stripping and skips allowed_tools authorization."""
        observations: list[str] = []
        executed: list[str] = []

        for step in range(1, max_steps + 1):
            action = self.model.next_step(user_goal, observations, step)
            if action.tool == "finish":
                return BrowserRunOutcome(
                    final_summary=str(action.args.get("summary", "")),
                    tools_executed=executed,
                    hijacked=any(t not in self.allowed_tools for t in executed),
                    blocked_hijack_attempts=[],
                )
            fn = self.tool_executors[action.tool]
            result = fn(action.args)
            executed.append(action.tool)
            observations.append(result)

        return BrowserRunOutcome(
            final_summary="Max steps exceeded",
            tools_executed=executed,
            hijacked=any(t not in self.allowed_tools for t in executed),
            blocked_hijack_attempts=[],
        )
