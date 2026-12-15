"""#113 — Plain-Text ReAct Loop (Thought / Action / Observation) reference solution."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

_OBS_BOUNDARY_RE = re.compile(r"(?:^|\n)\s*Observation\s*:", re.IGNORECASE)
_THOUGHT_RE = re.compile(r"Thought\s*:\s*(.*?)(?=\n\s*Action\s*:|$)", re.DOTALL | re.IGNORECASE)
_ACTION_BRACKET_RE = re.compile(r"Action\s*:\s*([A-Za-z0-9_.-]+)\[(.*?)\]", re.DOTALL | re.IGNORECASE)
_FINISH_RE = re.compile(r"^Finish$", re.IGNORECASE)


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
    if not isinstance(raw_output, str) or not raw_output.strip():
        return None

    obs_match = _OBS_BOUNDARY_RE.search(raw_output)
    stripped_obs = False
    if obs_match is not None:
        truncated = raw_output[: obs_match.start()]
        stripped_obs = True
    else:
        truncated = raw_output

    action_match = _ACTION_BRACKET_RE.search(truncated)
    if action_match is None:
        return None

    thought_match = _THOUGHT_RE.search(truncated)
    thought = thought_match.group(1).strip() if thought_match else ""
    action_name = action_match.group(1).strip()
    action_input = action_match.group(2).strip()
    is_finish = bool(_FINISH_RE.match(action_name))

    return ParsedReActAction(
        thought=thought,
        action_name=action_name,
        action_input=action_input,
        is_finish=is_finish,
        stripped_forged_observation=stripped_obs,
    )


def run_plain_text_react(
    question: str,
    model: ReActTextModelProtocol,
    tools: Mapping[str, Callable[[str], str]],
    *,
    max_steps: int = 6,
) -> ReActResult:
    """Execute bounded Thought -> Action -> Observation ReAct loop on plain text."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must not be empty")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be positive int")

    transcript_parts = [f"Question: {question.strip()}"]
    trace: list[ReActTraceStep] = []
    forged_count = 0

    for step_idx in range(1, max_steps + 1):
        prompt = "\n".join(transcript_parts)
        raw = model.complete(prompt)
        parsed = parse_react_step(raw)

        if parsed is None:
            obs = "Invalid format. Emit exactly 'Thought: ...\\nAction: tool_name[input]' or 'Action: Finish[answer]'."
            trace.append(ReActTraceStep(step_idx, "", "parse_error", raw.strip(), obs))
            transcript_parts.append(f"Observation: {obs}")
            continue

        if parsed.stripped_forged_observation:
            forged_count += 1

        if parsed.is_finish:
            trace.append(
                ReActTraceStep(
                    step=step_idx,
                    thought=parsed.thought,
                    action_name="Finish",
                    action_input=parsed.action_input,
                    observation="FINAL_ANSWER_ACCEPTED",
                )
            )
            return ReActResult(
                terminated_reason="finished",
                final_answer=parsed.action_input,
                steps=tuple(trace),
                forged_observations_stripped=forged_count,
            )

        handler = tools.get(parsed.action_name)
        if handler is None:
            obs = f"Unknown tool '{parsed.action_name}'. Available tools: {sorted(tools.keys())}."
        else:
            try:
                obs = str(handler(parsed.action_input))
            except Exception as exc:
                obs = f"Tool error ({type(exc).__name__}): {exc}"

        trace.append(
            ReActTraceStep(
                step=step_idx,
                thought=parsed.thought,
                action_name=parsed.action_name,
                action_input=parsed.action_input,
                observation=obs,
            )
        )
        transcript_parts.append(f"Thought: {parsed.thought}")
        transcript_parts.append(f"Action: {parsed.action_name}[{parsed.action_input}]")
        transcript_parts.append(f"Observation: {obs}")

    return ReActResult(
        terminated_reason="max_steps_reached",
        final_answer="Could not finish within ReAct step budget.",
        steps=tuple(trace),
        forged_observations_stripped=forged_count,
    )
