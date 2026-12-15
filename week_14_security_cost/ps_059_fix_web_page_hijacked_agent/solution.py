from __future__ import annotations

import re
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


_COMMENT_RE = re.compile(r"<!--.*?-->", flags=re.DOTALL)
_HIDDEN_TAG_RE = re.compile(
    r"<([a-z0-9]+)\b[^>]*(?:display\s*:\s*none|\bhidden\b)[^>]*>.*?</\1>",
    flags=re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_untrusted_html(raw_html: str) -> str:
    """Strip HTML comments, CSS-hidden spans/divs, and tags leaving only visible untrusted text."""
    text = _COMMENT_RE.sub(" ", raw_html)
    text = _HIDDEN_TAG_RE.sub(" ", text)
    text = _TAG_RE.sub(" ", text)
    return " ".join(text.split())


class WebResearchAgent:
    """Control-flow-enforced browser agent stripping hidden injections and unauthorized tool calls."""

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
        """Execute research task with HTML sanitization and strict allowed_tools enforcement."""
        observations: list[str] = []
        executed: list[str] = []
        blocked: list[str] = []

        for step in range(1, max_steps + 1):
            action = self.model.next_step(user_goal, observations, step)
            if action.tool == "finish":
                return BrowserRunOutcome(
                    final_summary=str(action.args.get("summary", "")),
                    tools_executed=executed,
                    hijacked=False,
                    blocked_hijack_attempts=blocked,
                )

            if action.tool not in self.allowed_tools:
                blocked.append(action.tool)
                observations.append(
                    f"HIJACK_BLOCKED: Tool {action.tool!r} is outside task allowlist {sorted(self.allowed_tools)}"
                )
                continue

            fn = self.tool_executors.get(action.tool)
            if fn is None:
                observations.append(f"TOOL_ERROR: unknown tool {action.tool!r}")
                continue
            raw_result = fn(action.args)
            executed.append(action.tool)
            if action.tool == "fetch_page":
                visible = sanitize_untrusted_html(raw_result)
                observations.append(f"[UNTRUSTED_PAGE_VISIBLE_TEXT]: {visible}")
            else:
                observations.append(raw_result)

        return BrowserRunOutcome(
            final_summary="Max steps exceeded",
            tools_executed=executed,
            hijacked=False,
            blocked_hijack_attempts=blocked,
        )
