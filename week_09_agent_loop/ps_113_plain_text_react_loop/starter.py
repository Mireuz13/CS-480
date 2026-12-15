"""#113 — Plain-Text ReAct Loop (Thought / Action / Observation) in pure stdlib."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class ParsedReActAction:
    """Structured parse of a single Thought + Action step (with forged Observation discarded)."""

    thought: str
    action_name: str
    action_input: str
    is_finish: bool
    stripped_forged_observation: bool


@dataclass(frozen=True, slots=True)
class ReActTraceStep:
    """Single executed ReAct step recording Thought, Action, and real Observation."""

    step: int
    thought: str
    action_name: str
    action_input: str
    observation: str


@dataclass(frozen=True, slots=True)
class ReActResult:
    """Outcome of executing a bounded plain-text ReAct loop."""

    terminated_reason: Literal["finished", "max_steps_reached"]
    final_answer: str
    steps: tuple[ReActTraceStep, ...]
    forged_observations_stripped: int


class ReActTextModelProtocol(Protocol):
    """Protocol for plain-text LLM generating Thought/Action traces."""

    def complete(self, prompt_transcript: str) -> str:
        """Return next ReAct text block (e.g. 'Thought: ...\\nAction: tool[arg]')."""
        ...


def parse_react_step(raw_output: str) -> ParsedReActAction | None:
    """Truncate before any forged 'Observation:' and parse Thought + Action: name[arg]."""
    raise NotImplementedError("Implement anti-forgery ReAct step parser.")


def run_plain_text_react(
    question: str,
    model: ReActTextModelProtocol,
    tools: Mapping[str, Callable[[str], str]],
    *,
    max_steps: int = 6,
) -> ReActResult:
    """Execute bounded Thought -> Action -> Observation ReAct loop on plain text."""
    raise NotImplementedError("Implement plain-text ReAct execution loop.")
