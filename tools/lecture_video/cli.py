"""CLI del pipeline: `python -m tools.lecture_video.cli`."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from .composer import compose_mp4, probe_video
from .models import LectureSession, RenderedSegment
from .parser import discover_all_sessions, parse_lecture_session
from .script_gen import build_offline_script, expand_script_with_llm
from .slides import render_slide_png
from .tts import synthesize_segments, write_srt

DEFAULT_LLM_URL = "http://127.0.0.1:8080/v1"
DEFAULT_MODEL = "qwen4-35b-a3b-gsq-iq3xxs-abl-hpd7"
ASSETS_DIR = Path(__file__).resolve().parent.parent / "video_assets"
VOICES_DIR = ASSETS_DIR / "voices"


def _elapsed_label(total_sec: float, elapsed_sec: float) -> str:
    def fmt(s: float) -> str:
        m, sec = divmod(int(s), 60)
        return f"{m:02d}:{sec:02d}"

    return f"{fmt(elapsed_sec)} / {fmt(total_sec)}"


def process_session(
    session: LectureSession,
    *,
    out_dir: Path,
    llm_url: str,
    model: str,
    target_minutes: float,
    offline_script: bool,
    burn_subs: bool,
    keep_temp: bool,
) -> Path:
    """Ejecuta el pipeline completo para una sesión y devuelve la ruta del .mp4."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = session.session_slug
    work_dir = out_dir / f"{slug}_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    # 1) Guion.
    if offline_script:
        segments = build_offline_script(session, target_minutes=target_minutes)
    else:
        segments = expand_script_with_llm(
            session, llm_url=llm_url, model=model, target_minutes=target_minutes
        )
    script_json = out_dir / f"{slug}.script.json"
    script_json.write_text(
        json.dumps([asdict(seg) for seg in segments], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 2) TTS.
    synth_results = synthesize_segments(
        segments, work_dir=work_dir, voices_dir=VOICES_DIR
    )

    # 3) Diapositivas + tiempos.
    total_sec = sum(dur for _, _, dur in synth_results)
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
            out_path=work_dir / f"slide_{i:04d}.png",
            speaker=segment.speaker,
            whiteboard_note=segment.whiteboard_note,
            segment_index=i,
            total_segments=len(segments),
            elapsed_label=_elapsed_label(total_sec, cursor),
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

    # 4) SRT + MP4.
    srt_path = out_dir / f"{slug}.srt"
    write_srt(rendered, srt_path)
    out_mp4 = out_dir / f"{slug}.mp4"
    compose_mp4(
        rendered,
        out_mp4=out_mp4,
        srt_path=srt_path,
        burn_subs=burn_subs,
    )

    if not keep_temp:
        shutil.rmtree(work_dir, ignore_errors=True)
    return out_mp4


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.lecture_video.cli",
        description="Pipeline local de videos educativos de 20 minutos para CS-480.",
    )
    parser.add_argument("--session", type=Path, default=None, help="Ruta de una sesión")
    parser.add_argument("--all", action="store_true", help="Procesar todas las sesiones")
    parser.add_argument("--week", type=str, default=None, help="Filtro de semana (prefijo)")
    parser.add_argument("--out", type=Path, default=Path("videos"), help="Carpeta de salida")
    parser.add_argument("--llm-url", type=str, default=DEFAULT_LLM_URL)
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL)
    parser.add_argument("--target-minutes", type=float, default=20.0)
    parser.add_argument("--offline-script", action="store_true")
    parser.add_argument("--burn-subs", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--keep-temp", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = Path.cwd()

    if args.session:
        sessions = [Path(args.session)]
    elif args.all:
        sessions = discover_all_sessions(repo_root, week_filter=args.week)
    else:
        sessions = discover_all_sessions(repo_root, week_filter=args.week)

    if args.dry_run:
        for session_dir in sessions:
            session = parse_lecture_session(session_dir)
            print(
                f"{session.week_name}/{session.session_slug}: "
                f"{len(session.slides)} slides, {len(session.quiz)} preguntas, "
                f"título={session.title[:60]!r}"
            )
        print(f"Total: {len(sessions)} sesiones")
        return 0

    failures = 0
    for session_dir in sessions:
        session = parse_lecture_session(session_dir)
        out_mp4 = Path(args.out) / f"{session.session_slug}.mp4"
        if args.resume and out_mp4.exists():
            try:
                info = probe_video(out_mp4)
                if info["has_video"] and info["has_audio"] and info["duration"] > 0:
                    print(f"[resume] {out_mp4} ya existe y es válido, se omite")
                    continue
            except RuntimeError:
                pass
        try:
            result = process_session(
                session,
                out_dir=Path(args.out),
                llm_url=args.llm_url,
                model=args.model,
                target_minutes=args.target_minutes,
                offline_script=args.offline_script,
                burn_subs=args.burn_subs,
                keep_temp=args.keep_temp,
            )
            print(f"[ok] {result}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"[fail] {session.session_slug}: {exc}", file=sys.stderr)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())