"""Pipeline local de generación de videos educativos de 20 minutos para CS-480."""

from __future__ import annotations

from .models import (
    DialogueSegment,
    LectureSession,
    QuizQuestion,
    RenderedSegment,
    SlideSpec,
)

__all__ = [
    "DialogueSegment",
    "LectureSession",
    "QuizQuestion",
    "RenderedSegment",
    "SlideSpec",
]