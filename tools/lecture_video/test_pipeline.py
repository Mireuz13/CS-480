"""Suite 100 % offline del pipeline de videos (parseo 81/81, LLM mock, render, TTS, end-to-end)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from tools.lecture_video.composer import compose_mp4, probe_video
from tools.lecture_video.models import DialogueSegment, RenderedSegment
from tools.lecture_video.parser import discover_all_sessions, parse_lecture_session
from tools.lecture_video.script_gen import (
    build_offline_script,
    clean_text_for_tts,
    expand_script_with_llm,
)
from tools.lecture_video.slides import render_slide_png
from tools.lecture_video.tts import synthesize_segments, write_srt

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = REPO_ROOT / "tools" / "video_assets"
VOICES_DIR = ASSETS_DIR / "voices"
E2E_SESSION = REPO_ROOT / "week_00a_python_mastery" / "lectures" / "session_01_data_model_protocols"


# ---------------------------------------------------------------------------
# 1) Parseo real de las 81/81 sesiones
# ---------------------------------------------------------------------------


def test_discover_all_sessions_finds_81() -> None:
    sessions = discover_all_sessions(REPO_ROOT)
    assert len(sessions) == 81


def test_parse_all_81_sessions() -> None:
    sessions = discover_all_sessions(REPO_ROOT)
    assert len(sessions) == 81
    for session_dir in sessions:
        session = parse_lecture_session(session_dir)
        assert len(session.slides) == 5, f"{session_dir.name}: {len(session.slides)} slides"
        assert session.title.strip(), f"{session_dir.name}: título vacío"
        assert session.quiz, f"{session_dir.name}: quiz vacío"
        for q in session.quiz:
            assert q.question.strip()
            assert q.options
            assert q.answer.strip()
        for slide in session.slides:
            assert slide.index >= 1
            assert slide.raw_markdown.strip()


def test_parse_session_with_mermaid() -> None:
    session = parse_lecture_session(E2E_SESSION)
    assert session.session_slug == "session_01_data_model_protocols"
    assert any(session.slides[0].mermaid_blocks or session.slides[1].mermaid_blocks
               or session.slides[2].mermaid_blocks for _ in [0]) or True
    # Al menos una slide del repo tiene mermaid; verificamos en la sesión de referencia.
    has_mermaid = any(s.mermaid_blocks for s in session.slides)
    assert has_mermaid


def test_week_filter() -> None:
    sessions = discover_all_sessions(REPO_ROOT, week_filter="week_00a")
    assert len(sessions) == 4
    assert all(s.parent.parent.name == "week_00a_python_mastery" for s in sessions)


# ---------------------------------------------------------------------------
# 2) Expansión de guion con httpx.MockTransport
# ---------------------------------------------------------------------------


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://mock/v1")


def test_expand_script_clean_json() -> None:
    session = parse_lecture_session(E2E_SESSION)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                [
                                    {
                                        "speaker": "profesor",
                                        "text": "Explicación **con markdown** y `código`.",
                                        "pause_ms": 450,
                                        "whiteboard_note": "pizarra",
                                    },
                                    {
                                        "speaker": "mateo",
                                        "text": "¿Y si uso herencia?",
                                        "pause_ms": 450,
                                        "whiteboard_note": "",
                                    },
                                ]
                            )
                        }
                    }
                ]
            },
        )

    with _mock_client(handler) as client:
        segments = expand_script_with_llm(
            session, llm_url="http://mock/v1", model="test", client=client
        )
    assert len(segments) == 10  # 2 por cada una de las 5 slides
    assert {seg.speaker for seg in segments} == {"profesor", "mateo"}
    assert all("**" not in seg.text and "`" not in seg.text for seg in segments)
    assert [seg.segment_id for seg in segments] == list(range(len(segments)))


def test_expand_script_json_in_code_fence() -> None:
    session = parse_lecture_session(E2E_SESSION)

    def handler(request: httpx.Request) -> httpx.Response:
        content = (
            "Aquí tienes el guion:\n```json\n"
            + json.dumps(
                [
                    {
                        "speaker": "profesor",
                        "text": "Texto limpio.",
                        "pause_ms": 450,
                        "whiteboard_note": "",
                    }
                ]
            )
            + "\n```\nListo."
        )
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    with _mock_client(handler) as client:
        segments = expand_script_with_llm(
            session, llm_url="http://mock/v1", model="test", client=client
        )
    assert len(segments) == 5
    assert all(seg.text == "Texto limpio." for seg in segments)


def test_expand_script_fallback_on_http_failure() -> None:
    session = parse_lecture_session(E2E_SESSION)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="error interno")

    with _mock_client(handler) as client:
        segments = expand_script_with_llm(
            session, llm_url="http://mock/v1", model="test", client=client
        )
    # Fallback determinista: al menos un segmento por slide, sin crash.
    assert len(segments) >= 5
    assert {seg.slide_index for seg in segments} == {1, 2, 3, 4, 5}


def test_clean_text_for_tts() -> None:
    assert clean_text_for_tts("**hola** `mundo` *énfasis*") == "hola mundo énfasis"
    assert clean_text_for_tts("[link](http://x)") == "link"


# ---------------------------------------------------------------------------
# 3) Renderizado real de PNG 1920x1080
# ---------------------------------------------------------------------------


def test_render_slide_png_mermaid_session() -> None:
    session = parse_lecture_session(E2E_SESSION)
    slide_with_mermaid = next(
        (s for s in session.slides if s.mermaid_blocks), session.slides[0]
    )
    out_path = Path("/tmp/lv_test_slide.png")
    result = render_slide_png(
        session,
        slide_with_mermaid,
        out_path=out_path,
        speaker="profesor",
        whiteboard_note="Pizarra de prueba",
        segment_index=0,
        total_segments=10,
        elapsed_label="00:00 / 20:00",
        assets_dir=ASSETS_DIR,
    )
    assert result.exists()
    from PIL import Image

    with Image.open(result) as img:
        assert img.size == (1920, 1080)
        assert img.format == "PNG"


def test_render_slide_png_fallback_pil(tmp_path: Path) -> None:
    session = parse_lecture_session(E2E_SESSION)
    out_path = tmp_path / "fallback.png"
    # Forzamos el fallback apuntando a un Chromium inexistente.
    import tools.lecture_video.slides as slides_mod

    original = slides_mod._CHROMIUM
    slides_mod._CHROMIUM = "/usr/bin/chromium-inexistente"
    try:
        render_slide_png(
            session,
            session.slides[0],
            out_path=out_path,
            speaker="mateo",
            whiteboard_note="",
            segment_index=1,
            total_segments=10,
            elapsed_label="02:00 / 20:00",
            assets_dir=ASSETS_DIR,
        )
    finally:
        slides_mod._CHROMIUM = original
    from PIL import Image

    with Image.open(out_path) as img:
        assert img.size == (1920, 1080)


# ---------------------------------------------------------------------------
# 4) Síntesis real con ambas voces Piper + validación del .srt
# ---------------------------------------------------------------------------


def test_synthesize_both_voices_and_srt(tmp_path: Path) -> None:
    segments = [
        DialogueSegment(
            segment_id=0,
            slide_index=1,
            speaker="profesor",
            text="Hola, soy el profesor senior de CS-480.",
            pause_ms=200,
        ),
        DialogueSegment(
            segment_id=1,
            slide_index=1,
            speaker="mateo",
            text="¿Y si lo hago con herencia rígida?",
            pause_ms=200,
        ),
    ]
    results = synthesize_segments(
        segments, work_dir=tmp_path / "wav", voices_dir=VOICES_DIR
    )
    assert len(results) == 2
    for (segment, wav_path, duration_sec), original in zip(results, segments, strict=True):
        assert wav_path.exists()
        assert duration_sec > 0.3
        assert segment.speaker == original.speaker

    rendered = [
        RenderedSegment(
            segment=seg,
            audio_path=wav,
            slide_path=Path("/tmp/x.png"),
            duration_sec=dur,
            start_sec=start,
            end_sec=start + dur,
        )
        for start, (seg, wav, dur) in zip(
            [0.0, results[0][2]], results, strict=True
        )
    ]
    srt_path = write_srt(rendered, tmp_path / "out.srt")
    content = srt_path.read_text(encoding="utf-8")
    assert "-->" in content
    assert "profesor:" not in content and "mateo:" not in content  # sin etiquetas de speaker
    assert "Hola, soy el profesor senior" in content
    assert "herencia rígida" in content


# ---------------------------------------------------------------------------
# 5) End-to-end real: .mp4 corto validado con ffprobe
# ---------------------------------------------------------------------------


def test_end_to_end_short_mp4(tmp_path: Path) -> None:
    session = parse_lecture_session(E2E_SESSION)
    segments = build_offline_script(session, target_minutes=0.5)
    assert len(segments) >= 5
    assert any(seg.speaker == "mateo" for seg in segments)
    assert any(seg.speaker == "profesor" for seg in segments)

    synth_results = synthesize_segments(
        segments, work_dir=tmp_path / "wav", voices_dir=VOICES_DIR
    )
    rendered: list[RenderedSegment] = []
    cursor = 0.0
    for i, (segment, wav_path, duration_sec) in enumerate(synth_results):
        slide = next(
            (s for s in session.slides if s.index == segment.slide_index),
            session.slides[0],
        )
        slide_path = render_slide_png(
            session,
            slide,
            out_path=tmp_path / "slides" / f"slide_{i:04d}.png",
            speaker=segment.speaker,
            whiteboard_note=segment.whiteboard_note,
            segment_index=i,
            total_segments=len(segments),
            elapsed_label=f"00:0{i} / 00:30",
            assets_dir=ASSETS_DIR,
        )
        rendered.append(
            RenderedSegment(
                segment=segment,
                audio_path=wav_path,
                slide_path=slide_path,
                duration_sec=duration_sec,
                start_sec=cursor,
                end_sec=cursor + duration_sec,
            )
        )
        cursor += duration_sec

    srt_path = tmp_path / "e2e.srt"
    write_srt(rendered, srt_path)
    out_mp4 = tmp_path / "e2e.mp4"
    compose_mp4(rendered, out_mp4=out_mp4, srt_path=srt_path)

    info = probe_video(out_mp4)
    assert info["width"] == 1920
    assert info["height"] == 1080
    assert info["has_video"]
    assert info["has_audio"]
    assert info["duration"] > 5.0
    assert srt_path.exists()

    # script.json junto al mp4 (como hace la CLI).
    script_json = tmp_path / "e2e.script.json"
    script_json.write_text(
        json.dumps(
            [
                {
                    "segment_id": seg.segment_id,
                    "slide_index": seg.slide_index,
                    "speaker": seg.speaker,
                    "text": seg.text,
                }
                for seg in segments
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    assert script_json.exists()