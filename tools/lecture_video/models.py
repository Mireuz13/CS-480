"""Modelos tipados del pipeline de videos."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class SlideSpec:
    """Especificación parseada de una diapositiva de cápsula OpenMAIC."""

    index: int
    title: str
    time_range: str
    raw_markdown: str
    mermaid_blocks: list[str] = field(default_factory=list)
    code_blocks: list[tuple[str, str]] = field(default_factory=list)
    table_headers: list[str] = field(default_factory=list)
    table_rows: list[list[str]] = field(default_factory=list)
    bullet_points: list[str] = field(default_factory=list)
    voice_seed: str = ""
    mateo_question: str = ""
    professor_answer: str = ""


@dataclass
class QuizQuestion:
    """Pregunta de quiz relámpago parseada desde ``lightning_quiz.json``."""

    question: str
    options: list[str]
    answer: str
    explanation: str


@dataclass
class LectureSession:
    """Cápsula completa parseada desde ``<semana>/lectures/session_*/``."""

    session_dir: Path
    week_name: str
    session_slug: str
    title: str
    metadata_lines: list[str]
    slides: list[SlideSpec]
    quiz: list[QuizQuestion]
    openmaic_prompt: str


@dataclass
class DialogueSegment:
    """Segmento conversacional del guion (una intervención de voz)."""

    segment_id: int
    slide_index: int
    speaker: Literal["profesor", "mateo"]
    text: str
    pause_ms: int = 450
    whiteboard_note: str = ""


@dataclass
class RenderedSegment:
    """Segmento con audio, diapositiva y tiempos sincronizados."""

    segment: DialogueSegment
    audio_path: Path
    slide_path: Path
    duration_sec: float
    start_sec: float
    end_sec: float