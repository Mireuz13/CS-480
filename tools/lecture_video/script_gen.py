"""Generación de guiones: expansión con LLM local y modo determinista offline."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from .models import DialogueSegment, LectureSession, SlideSpec

# Proporciones por slide para ~20 min a ~150 palabras/min (total ~3000 palabras).
_SLIDE_WORD_FRACTIONS = {1: 0.10, 2: 0.30, 3: 0.30, 4: 0.20, 5: 0.10}
_WORDS_PER_MINUTE = 150.0

_FENCE_JSON_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def clean_text_for_tts(text: str) -> str:
    """Limpia sintaxis Markdown cruda que suena mal leída en voz alta."""
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"`(.*?)`", r"\1", text)
    text = re.sub(r"\$\$(.*?)\$\$", r" \1 ", text, flags=re.DOTALL)
    text = re.sub(r"\$(.*?)\$", r" \1 ", text)
    text = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", text)
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.MULTILINE)
    text = re.sub(r"_{2,}", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _extract_json_array(content: str) -> list[dict[str, Any]]:
    """Extrae un array JSON incluso si viene envuelto en fences Markdown o prosa."""
    fenced = _FENCE_JSON_RE.search(content)
    candidate = fenced.group(1) if fenced else content
    start = candidate.find("[")
    end = candidate.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No se encontró un array JSON en la respuesta del LLM")
    data = json.loads(candidate[start : end + 1])
    if not isinstance(data, list):
        raise ValueError("La respuesta del LLM no es un array JSON")
    return data


def _segments_from_llm_json(
    data: list[dict[str, Any]], slide_index: int, start_id: int
) -> list[DialogueSegment]:
    segments: list[DialogueSegment] = []
    for item in data:
        speaker = str(item.get("speaker", "profesor")).lower()
        if speaker not in ("profesor", "mateo"):
            speaker = "profesor"
        text = clean_text_for_tts(str(item.get("text", "")))
        if not text:
            continue
        pause_ms = int(item.get("pause_ms", 450))
        whiteboard_note = clean_text_for_tts(str(item.get("whiteboard_note", "")))
        segments.append(
            DialogueSegment(
                segment_id=start_id + len(segments),
                slide_index=slide_index,
                speaker=speaker,  # type: ignore[arg-type]
                text=text,
                pause_ms=pause_ms,
                whiteboard_note=whiteboard_note,
            )
        )
    return segments


def _slide_prompt(session: LectureSession, slide: SlideSpec, word_budget: int) -> str:
    quiz_hint = ""
    if session.quiz:
        quiz_hint = "\nQuiz relámpago de la sesión: " + session.quiz[0].question
    return (
        "Eres el guionista de una cápsula universitaria en español (CS-480).\n"
        f"Sesión: {session.title}\n"
        f"Slide {slide.index}: {slide.title} (rango {slide.time_range}).\n"
        f"Contenido de la slide:\n{slide.raw_markdown[:2000]}\n"
        f"{quiz_hint}\n"
        "Escribe un diálogo conversacional Anti-TDAH entre 'profesor' (Profesor Senior) y "
        "'mateo' (estudiante escéptico) para esta slide. Mateo interviene al menos una vez. "
        f"Presupuesto: ~{word_budget} palabras en total.\n"
        "Responde SOLO con un array JSON: "
        '[{"speaker": "profesor"|"mateo", "text": "...", "pause_ms": 450, "whiteboard_note": "..."}]. '
        "Sin markdown fuera del JSON. Texto limpio para lectura en voz alta (sin asteriscos ni backticks)."
    )


def _llm_call(client: httpx.Client, llm_url: str, model: str, prompt: str) -> str:
    response = client.post(
        f"{llm_url.rstrip('/')}/chat/completions",
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 4096,
        },
        timeout=300.0,
    )
    response.raise_for_status()
    payload = response.json()
    return str(payload["choices"][0]["message"]["content"])


def _fallback_segments_for_slide(
    session: LectureSession, slide: SlideSpec, start_id: int
) -> list[DialogueSegment]:
    """Generador determinista de respaldo para una slide fallida."""
    segments: list[DialogueSegment] = []
    intro = clean_text_for_tts(slide.voice_seed or slide.title)
    if intro:
        segments.append(
            DialogueSegment(
                segment_id=start_id + len(segments),
                slide_index=slide.index,
                speaker="profesor",
                text=f"Vamos con la slide {slide.index}: {intro}",
                whiteboard_note=slide.title,
            )
        )
    for bullet in slide.bullet_points[:3]:
        segments.append(
            DialogueSegment(
                segment_id=start_id + len(segments),
                slide_index=slide.index,
                speaker="profesor",
                text=clean_text_for_tts(bullet),
                whiteboard_note=slide.title,
            )
        )
    if slide.mateo_question:
        segments.append(
            DialogueSegment(
                segment_id=start_id + len(segments),
                slide_index=slide.index,
                speaker="mateo",
                text=clean_text_for_tts(slide.mateo_question),
            )
        )
    if slide.professor_answer:
        segments.append(
            DialogueSegment(
                segment_id=start_id + len(segments),
                slide_index=slide.index,
                speaker="profesor",
                text=clean_text_for_tts(slide.professor_answer),
                whiteboard_note=slide.title,
            )
        )
    if not segments:
        segments.append(
            DialogueSegment(
                segment_id=start_id,
                slide_index=slide.index,
                speaker="profesor",
                text=f"Slide {slide.index}: {clean_text_for_tts(slide.title)}",
                whiteboard_note=slide.title,
            )
        )
    return segments


def expand_script_with_llm(
    session: LectureSession,
    *,
    llm_url: str,
    model: str,
    target_minutes: float = 20.0,
    client: httpx.Client | None = None,
) -> list[DialogueSegment]:
    """Expande las 5 slides en un guion conversacional con una llamada LLM por slide."""
    owns_client = client is None
    client = client or httpx.Client()
    total_words = int(target_minutes * _WORDS_PER_MINUTE)
    segments: list[DialogueSegment] = []
    try:
        for slide in session.slides:
            fraction = _SLIDE_WORD_FRACTIONS.get(slide.index, 0.20)
            word_budget = max(50, int(total_words * fraction))
            prompt = _slide_prompt(session, slide, word_budget)
            slide_segments: list[DialogueSegment] = []
            for attempt in range(3):  # 1 intento + 2 reintentos
                try:
                    content = _llm_call(client, llm_url, model, prompt)
                    data = _extract_json_array(content)
                    slide_segments = _segments_from_llm_json(
                        data, slide.index, len(segments)
                    )
                    if slide_segments:
                        break
                except (httpx.HTTPError, ValueError, KeyError, json.JSONDecodeError):
                    if attempt == 2:
                        slide_segments = []
            if not slide_segments:
                slide_segments = _fallback_segments_for_slide(
                    session, slide, len(segments)
                )
            segments.extend(slide_segments)
    finally:
        if owns_client:
            client.close()
    return segments


def build_offline_script(
    session: LectureSession, *, target_minutes: float = 20.0
) -> list[DialogueSegment]:
    """Guion determinista sin red, fluido entre profesor y Mateo, limpio para TTS."""
    total_words = int(target_minutes * _WORDS_PER_MINUTE)
    segments: list[DialogueSegment] = []

    # Apertura: el profesor presenta la sesión.
    segments.append(
        DialogueSegment(
            segment_id=len(segments),
            slide_index=1,
            speaker="profesor",
            text=(
                f"Bienvenidos a {session.title}. "
                "En esta cápsula vamos a ver, con ejemplos concretos de producción, "
                "qué se rompe sin esto y cómo lo arregla la ingeniería moderna."
            ),
            whiteboard_note=session.title,
        )
    )
    segments.append(
        DialogueSegment(
            segment_id=len(segments),
            slide_index=1,
            speaker="mateo",
            text=(
                "¿De verdad hace falta toda esta ingeniería si un prototipo rápido "
                "ya parece funcionar en una prueba corta?"
            ),
        )
    )

    for slide in session.slides:
        fraction = _SLIDE_WORD_FRACTIONS.get(slide.index, 0.20)
        budget = max(40, int(total_words * fraction))
        slide_segments = _fallback_segments_for_slide(session, slide, len(segments))
        # Recorta al presupuesto de palabras de la slide.
        used = 0
        kept: list[DialogueSegment] = []
        for seg in slide_segments:
            words = len(seg.text.split())
            if used + words > budget and kept:
                break
            used += words
            kept.append(seg)
        if not kept and slide_segments:
            kept = [slide_segments[0]]
        for seg in kept:
            segments.append(
                DialogueSegment(
                    segment_id=len(segments),
                    slide_index=seg.slide_index,
                    speaker=seg.speaker,
                    text=seg.text,
                    pause_ms=seg.pause_ms,
                    whiteboard_note=seg.whiteboard_note,
                )
            )

    # Cierre con el quiz relámpago si existe.
    if session.quiz:
        q = session.quiz[0]
        segments.append(
            DialogueSegment(
                segment_id=len(segments),
                slide_index=session.slides[-1].index if session.slides else 5,
                speaker="profesor",
                text=f"Pregunta relámpago: {clean_text_for_tts(q.question)}",
                whiteboard_note="Quiz",
            )
        )
        segments.append(
            DialogueSegment(
                segment_id=len(segments),
                slide_index=session.slides[-1].index if session.slides else 5,
                speaker="mateo",
                text=clean_text_for_tts(q.answer or "La opción correcta."),
            )
        )
        segments.append(
            DialogueSegment(
                segment_id=len(segments),
                slide_index=session.slides[-1].index if session.slides else 5,
                speaker="profesor",
                text=clean_text_for_tts(q.explanation or "Continúa con el laboratorio."),
                whiteboard_note="Quiz",
            )
        )

    # Renumerifica ids secuenciales.
    return [
        DialogueSegment(
            segment_id=i,
            slide_index=seg.slide_index,
            speaker=seg.speaker,
            text=seg.text,
            pause_ms=seg.pause_ms,
            whiteboard_note=seg.whiteboard_note,
        )
        for i, seg in enumerate(segments)
    ]