"""Parseo de cápsulas OpenMAIC (`slides_and_whiteboard.md` + `lightning_quiz.json`)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .models import LectureSession, QuizQuestion, SlideSpec

_SLIDE_HEADER_RE = re.compile(
    r"^##\s+Slide\s+(\d+)\s*(?:\(Min[^)]*\)|·\s*Min[^·]*)?\s*(?:·\s*)?(.*)$",
    re.IGNORECASE,
)
_TIME_RANGE_RE = re.compile(r"Min\s*([0-9:–\-]+(?:\s*–\s*[0-9:–\-]+)?)", re.IGNORECASE)
_FENCE_RE = re.compile(r"^```(\w*)\n(.*?)^```", re.MULTILINE | re.DOTALL)
_BULLET_RE = re.compile(r"^\s*[-*]\s+(.*)$")
_TABLE_ROW_RE = re.compile(r"^\s*\|(.+)\|\s*$")


def _extract_time_range(header_line: str) -> str:
    match = _TIME_RANGE_RE.search(header_line)
    if match:
        return match.group(1).strip()
    return ""


def _parse_tables(text: str) -> tuple[list[str], list[list[str]]]:
    headers: list[str] = []
    rows: list[list[str]] = []
    for line in text.splitlines():
        match = _TABLE_ROW_RE.match(line)
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if all(set(cell) <= set(":- ") and cell for cell in cells):
            continue  # separador |---|---|
        if not headers:
            headers = cells
        else:
            rows.append(cells)
    return headers, rows


def _parse_bullets(text: str) -> list[str]:
    bullets: list[str] = []
    for line in text.splitlines():
        match = _BULLET_RE.match(line)
        if match:
            bullet = match.group(1).strip()
            if bullet:
                bullets.append(bullet)
    return bullets


def _parse_quotes(text: str) -> tuple[str, str, str]:
    """Extrae voice_seed, mateo_question y professor_answer de bloques `>`."""
    voice_seed = ""
    mateo_question = ""
    professor_answer = ""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith(">"):
            continue
        content = stripped.lstrip(">").strip()
        if not content:
            continue
        lower = content.lower()
        if "escéptico" in lower or "escéptico" in lower or "skeptic" in lower:
            if not mateo_question:
                mateo_question = content
        elif "profesor" in lower or "professor" in lower:
            if not professor_answer:
                professor_answer = content
        elif content.startswith('"') or content.startswith("“"):
            if not voice_seed:
                voice_seed = content
    return voice_seed, mateo_question, professor_answer


def parse_slide_section(index: int, header_line: str, body: str) -> SlideSpec:
    title = header_line.split("·")[-1].strip() if "·" in header_line else header_line.strip()
    title = re.sub(r"^Slide\s+\d+\s*", "", title, flags=re.IGNORECASE).strip(" ·")
    time_range = _extract_time_range(header_line)

    mermaid_blocks: list[str] = []
    code_blocks: list[tuple[str, str]] = []
    for lang, content in _FENCE_RE.findall(body):
        if lang.lower() == "mermaid":
            mermaid_blocks.append(content.strip())
        else:
            code_blocks.append((lang or "text", content.strip()))

    table_headers, table_rows = _parse_tables(body)
    bullet_points = _parse_bullets(body)
    voice_seed, mateo_question, professor_answer = _parse_quotes(body)

    return SlideSpec(
        index=index,
        title=title,
        time_range=time_range,
        raw_markdown=body.strip(),
        mermaid_blocks=mermaid_blocks,
        code_blocks=code_blocks,
        table_headers=table_headers,
        table_rows=table_rows,
        bullet_points=bullet_points,
        voice_seed=voice_seed,
        mateo_question=mateo_question,
        professor_answer=professor_answer,
    )


def parse_quiz(session_dir: Path) -> list[QuizQuestion]:
    quiz_path = session_dir / "lightning_quiz.json"
    if not quiz_path.exists():
        return []
    data = json.loads(quiz_path.read_text(encoding="utf-8"))
    questions: list[QuizQuestion] = []
    for item in data.get("questions", []):
        options = [str(opt) for opt in item.get("options", [])]
        answer = ""
        if "correct_index" in item:
            idx = int(item["correct_index"])
            if 0 <= idx < len(options):
                answer = options[idx]
        elif "answer" in item:
            answer = str(item["answer"])
        elif "correct_answer" in item:
            answer = str(item["correct_answer"])
        questions.append(
            QuizQuestion(
                question=str(item.get("question", "")),
                options=options,
                answer=answer,
                explanation=str(item.get("explanation", "")),
            )
        )
    return questions


def parse_lecture_session(session_dir: Path) -> LectureSession:
    session_dir = Path(session_dir)
    slides_path = session_dir / "slides_and_whiteboard.md"
    text = slides_path.read_text(encoding="utf-8")

    lines = text.splitlines()
    title = ""
    metadata_lines: list[str] = []
    for line in lines:
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        elif line.startswith("- **") or line.startswith("> **"):
            metadata_lines.append(line.strip())

    slides: list[SlideSpec] = []
    current_index: int | None = None
    current_header = ""
    current_body: list[str] = []
    for line in lines:
        match = _SLIDE_HEADER_RE.match(line)
        if match:
            if current_index is not None:
                slides.append(parse_slide_section(current_index, current_header, "\n".join(current_body)))
            current_index = int(match.group(1))
            current_header = line
            current_body = []
        elif current_index is not None:
            current_body.append(line)
    if current_index is not None:
        slides.append(parse_slide_section(current_index, current_header, "\n".join(current_body)))

    openmaic_prompt = ""
    prompt_path = session_dir / "openmaic_prompt.md"
    if prompt_path.exists():
        openmaic_prompt = prompt_path.read_text(encoding="utf-8")

    week_name = session_dir.parent.parent.name
    return LectureSession(
        session_dir=session_dir,
        week_name=week_name,
        session_slug=session_dir.name,
        title=title,
        metadata_lines=metadata_lines,
        slides=slides,
        quiz=parse_quiz(session_dir),
        openmaic_prompt=openmaic_prompt,
    )


def discover_all_sessions(repo_root: Path, week_filter: str | None = None) -> list[Path]:
    repo_root = Path(repo_root)
    sessions: list[Path] = []
    for week_dir in sorted(repo_root.glob("week_*")):
        if week_filter and not week_dir.name.startswith(week_filter):
            continue
        lectures_dir = week_dir / "lectures"
        if not lectures_dir.is_dir():
            continue
        for session_dir in sorted(lectures_dir.glob("session_*")):
            if (session_dir / "slides_and_whiteboard.md").exists():
                sessions.append(session_dir)
    return sessions