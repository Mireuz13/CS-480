"""Composición final del video con ffmpeg/ffprobe."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .models import RenderedSegment

_FFMPEG = "/usr/bin/ffmpeg"
_FFPROBE = "/usr/bin/ffprobe"
_AUDIO_SAMPLE_RATE = 22050


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg falló ({result.returncode}): {result.stderr[-800:]}")


def compose_mp4(
    rendered: list[RenderedSegment],
    *,
    out_mp4: Path,
    srt_path: Path | None = None,
    burn_subs: bool = False,
    fps: int = 24,
) -> Path:
    """Compone audio maestra + diapositivas en un .mp4 H.264/AAC atómico."""
    if not rendered:
        raise ValueError("No hay segmentos renderizados para componer")

    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    work_dir = out_mp4.parent / f"{out_mp4.stem}_compose"
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        def _concat_entry(path: Path) -> str:
            escaped = str(path.resolve()).replace("'", r"'\''")
            return f"file '{escaped}'"

        # 1) Concatena los WAVs en una pista de audio maestra normalizada.
        audio_list = work_dir / "audio_list.txt"
        audio_list.write_text(
            "\n".join(_concat_entry(item.audio_path) for item in rendered) + "\n",
            encoding="utf-8",
        )
        master_wav = work_dir / "master.wav"
        _run(
            [
                _FFMPEG,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(audio_list),
                "-ar",
                str(_AUDIO_SAMPLE_RATE),
                "-ac",
                "1",
                str(master_wav),
            ]
        )

        # 2) Arma el concat demuxer de imágenes (repite el último PNG como exige ffmpeg).
        video_list = work_dir / "video_list.txt"
        lines: list[str] = []
        for item in rendered:
            duration = max(item.end_sec - item.start_sec, 1.0 / fps)
            lines.append(_concat_entry(item.slide_path))
            lines.append(f"duration {duration:.6f}")
        lines.append(_concat_entry(rendered[-1].slide_path))
        video_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

        video_only = work_dir / "video_only.mp4"
        _run(
            [
                _FFMPEG,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(video_list),
                "-vf",
                f"fps={fps},scale=1920:1080",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "veryfast",
                str(video_only),
            ]
        )

        # 3) Mux de audio + video, con subtítulos incrustados o quemados.
        tmp_mp4 = work_dir / "final_tmp.mp4"
        cmd: list[str] = [
            _FFMPEG,
            "-y",
            "-i",
            str(video_only),
            "-i",
            str(master_wav),
        ]
        if srt_path is not None and Path(srt_path).exists():
            cmd += ["-i", str(srt_path)]
        if burn_subs and srt_path is not None and Path(srt_path).exists():
            escaped = str(srt_path).replace("'", r"\'").replace(":", r"\:")
            cmd += [
                "-vf",
                f"subtitles='{escaped}'",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "veryfast",
            ]
            cmd += ["-map", "0:v", "-map", "1:a"]
            cmd += ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp_mp4)]
        else:
            cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "128k"]
            if srt_path is not None and Path(srt_path).exists():
                cmd += ["-c:s", "mov_text", "-map", "0:v", "-map", "1:a", "-map", "2"]
            else:
                cmd += ["-map", "0:v", "-map", "1:a"]
            cmd += ["-movflags", "+faststart", str(tmp_mp4)]
        _run(cmd)

        os.replace(tmp_mp4, out_mp4)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    return out_mp4


def probe_video(mp4_path: Path) -> dict[str, Any]:
    """Valida el .mp4 con ffprobe: 1920x1080, streams video+audio, duration > 0."""
    result = subprocess.run(
        [
            _FFPROBE,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe falló: {result.stderr[-400:]}")
    data: dict[str, Any] = json.loads(result.stdout)
    streams = data.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    info: dict[str, Any] = {
        "width": int(video_streams[0]["width"]) if video_streams else 0,
        "height": int(video_streams[0]["height"]) if video_streams else 0,
        "has_video": bool(video_streams),
        "has_audio": bool(audio_streams),
        "duration": float(data.get("format", {}).get("duration", 0)),
    }
    return info