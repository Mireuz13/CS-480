"""TTS neural offline con Piper y generación de subtítulos SRT."""

from __future__ import annotations

import wave
from pathlib import Path

from .models import DialogueSegment, RenderedSegment

_VOICE_FILES = {
    "profesor": "es_ES-davefx-medium.onnx",
    "mateo": "es_MX-ald-medium.onnx",
}

_VOICES: dict[str, object] = {}


def _load_voice(speaker: str, voices_dir: Path):
    from piper_tts.voice import PiperVoice

    if speaker not in _VOICES:
        model_path = Path(voices_dir) / _VOICE_FILES[speaker]
        _VOICES[speaker] = PiperVoice.load(str(model_path))
    return _VOICES[speaker]


def reset_voices() -> None:
    """Libera las voces cacheadas (útil entre pruebas)."""
    _VOICES.clear()


def synthesize_segments(
    segments: list[DialogueSegment],
    *,
    work_dir: Path,
    voices_dir: Path,
    length_scale: float = 1.0,
) -> list[tuple[DialogueSegment, Path, float]]:
    """Sintetiza cada segmento a WAV con pausa final y devuelve duraciones."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    results: list[tuple[DialogueSegment, Path, float]] = []

    for segment in segments:
        voice = _load_voice(segment.speaker, Path(voices_dir))
        wav_path = work_dir / f"seg_{segment.segment_id:04d}.wav"
        with wave.open(str(wav_path), "wb") as wav_file:
            voice.synthesize_wav(segment.text, wav_file)  # type: ignore[union-attr]

        # Agrega pause_ms de silencio al final en el mismo sample rate.
        with wave.open(str(wav_path), "rb") as wav_file:
            params = wav_file.getparams()
            frames = wav_file.readframes(params.nframes)
        sample_rate = int(params.framerate)
        silence = b"\x00\x00" * (
            int(segment.pause_ms / 1000 * sample_rate) * params.nchannels
        )
        with wave.open(str(wav_path), "wb") as wav_file:
            wav_file.setparams(params)
            wav_file.writeframes(frames + silence)

        with wave.open(str(wav_path), "rb") as wav_file:
            duration_sec = wav_file.getnframes() / wav_file.getframerate()

        results.append((segment, wav_path, duration_sec))

    return results


def _format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _split_text(text: str) -> list[str]:
    """Divide un texto largo en bloques legibles de ≤ 2 líneas / ~84 caracteres."""
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for word in words:
        if current and (current_len + 1 + len(word) > 84 or len(current) >= 12):
            chunks.append(" ".join(current))
            current = []
            current_len = 0
        current.append(word)
        current_len += len(word) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks


def write_srt(rendered: list[RenderedSegment], srt_path: Path) -> Path:
    """Genera subtítulos SRT sincronizados al milisegundo."""
    srt_path = Path(srt_path)
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    entries: list[str] = []
    counter = 1
    for item in rendered:
        chunks = _split_text(item.segment.text)
        if not chunks:
            continue
        total_chars = sum(len(c) for c in chunks)
        span = max(item.end_sec - item.start_sec, 0.1)
        cursor = item.start_sec
        for chunk in chunks:
            chunk_span = span * len(chunk) / total_chars
            entries.append(
                f"{counter}\n"
                f"{_format_srt_time(cursor)} --> {_format_srt_time(cursor + chunk_span)}\n"
                f"{chunk}\n"
            )
            cursor += chunk_span
            counter += 1
    srt_path.write_text("\n".join(entries), encoding="utf-8")
    return srt_path