"""Renderizado de diapositivas HTML + Mermaid a PNG 1920x1080 (Chromium o fallback PIL)."""

from __future__ import annotations

import html
import subprocess
from pathlib import Path

from .models import LectureSession, SlideSpec

_CHROMIUM = "/usr/bin/chromium"
_ASSETS_DIR_DEFAULT = Path(__file__).resolve().parent.parent / "video_assets"

_SPEAKER_STYLES = {
    "profesor": {"name": "Profesor IA", "color": "#22d3ee", "bg": "#0e7490"},
    "mateo": {"name": "Mateo · Escéptico", "color": "#fbbf24", "bg": "#92400e"},
}

_CACHE: dict[tuple, Path] = {}


def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _build_html(
    session: LectureSession,
    slide: SlideSpec,
    *,
    speaker: str,
    whiteboard_note: str,
    segment_index: int,
    total_segments: int,
    elapsed_label: str,
    assets_dir: Path,
) -> str:
    style = _SPEAKER_STYLES.get(speaker, _SPEAKER_STYLES["profesor"])
    progress = int(100 * (segment_index + 1) / max(total_segments, 1))

    visual_parts: list[str] = []
    if slide.mermaid_blocks:
        mermaid_src = "\n".join(slide.mermaid_blocks)
        visual_parts.append(
            f'<pre class="mermaid">{_escape(mermaid_src)}</pre>'
        )
    if slide.code_blocks:
        lang, code = slide.code_blocks[0]
        visual_parts.append(
            f'<div class="code"><span class="lang">{_escape(lang)}</span>'
            f"<pre>{_escape(code)}</pre></div>"
        )
    if slide.table_headers and slide.table_rows:
        head = "".join(f"<th>{_escape(h)}</th>" for h in slide.table_headers[:4])
        rows = "".join(
            "<tr>" + "".join(f"<td>{_escape(c)}</td>" for c in row[:4]) + "</tr>"
            for row in slide.table_rows[:3]
        )
        visual_parts.append(f'<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>')
    if slide.bullet_points and not visual_parts:
        items = "".join(f"<li>{_escape(b)}</li>" for b in slide.bullet_points[:3])
        visual_parts.append(f"<ul>{items}</ul>")
    if not visual_parts:
        visual_parts.append(f"<p>{_escape(slide.title)}</p>")
    visual_html = "\n".join(visual_parts)

    mermaid_js_path = (assets_dir / "mermaid.min.js").resolve()
    mermaid_script = (
        f'<script src="{mermaid_js_path.as_uri()}"></script>'
        if mermaid_js_path.exists()
        else ""
    )

    whiteboard_html = (
        f'<div class="whiteboard"><span class="wb-label">Pizarra activa</span>'
        f"<p>{_escape(whiteboard_note)}</p></div>"
        if whiteboard_note
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{ width: 1920px; height: 1080px; overflow: hidden;
    background: #0b1120; color: #e2e8f0;
    font-family: 'DejaVu Sans', 'Noto Sans', sans-serif; }}
  .header {{ display: flex; justify-content: space-between; align-items: center;
    padding: 28px 48px; background: #111c33; border-bottom: 3px solid #1e3a5f; }}
  .header .course {{ font-size: 30px; font-weight: 700; color: #7dd3fc; }}
  .header .session {{ font-size: 24px; color: #94a3b8; }}
  .header .slide-tag {{ font-size: 26px; color: #f8fafc; background: #1e3a5f;
    padding: 8px 20px; border-radius: 10px; }}
  .title {{ padding: 24px 48px 8px; font-size: 44px; font-weight: 700; color: #f1f5f9; }}
  .timer {{ padding: 0 48px 16px; font-size: 26px; color: #64748b; }}
  .visual {{ margin: 8px 48px; padding: 28px; background: #0f172a;
    border: 2px solid #1e293b; border-radius: 16px; min-height: 420px;
    max-height: 560px; overflow: hidden; }}
  .visual pre {{ font-size: 26px; line-height: 1.45; color: #a5f3fc;
    font-family: 'DejaVu Sans Mono', monospace; white-space: pre-wrap; }}
  .visual pre.mermaid {{ display: flex; justify-content: center; align-items: center;
    background: transparent; min-height: 360px; }}
  .visual pre.mermaid svg {{ max-width: 100%; max-height: 490px; height: auto; }}
  .visual .code .lang {{ display: inline-block; font-size: 20px; color: #0b1120;
    background: #22d3ee; padding: 2px 12px; border-radius: 6px; margin-bottom: 8px; }}
  .visual table {{ border-collapse: collapse; width: 100%; font-size: 24px; }}
  .visual th {{ background: #1e3a5f; color: #7dd3fc; padding: 10px 14px; text-align: left; }}
  .visual td {{ border-bottom: 1px solid #1e293b; padding: 10px 14px; color: #cbd5e1; }}
  .visual ul {{ list-style: none; }}
  .visual li {{ font-size: 30px; padding: 12px 0 12px 36px; position: relative; color: #e2e8f0; }}
  .visual li::before {{ content: '▸'; position: absolute; left: 0; color: #22d3ee; }}
  .visual p {{ font-size: 32px; color: #e2e8f0; }}
  .whiteboard {{ margin: 12px 48px; padding: 18px 24px; background: #1a2e05;
    border-left: 6px solid #84cc16; border-radius: 10px; }}
  .whiteboard .wb-label {{ font-size: 20px; color: #a3e635; font-weight: 700;
    text-transform: uppercase; letter-spacing: 1px; }}
  .whiteboard p {{ font-size: 28px; color: #ecfccb; margin-top: 6px; }}
  .footer {{ position: absolute; bottom: 0; left: 0; right: 0;
    display: flex; align-items: center; gap: 24px; padding: 20px 48px;
    background: #111c33; border-top: 3px solid #1e3a5f; }}
  .speaker {{ font-size: 28px; font-weight: 700; color: {style['color']};
    background: {style['bg']}; padding: 10px 24px; border-radius: 999px; }}
  .progress-wrap {{ flex: 1; height: 14px; background: #1e293b; border-radius: 7px; }}
  .progress-bar {{ height: 14px; width: {progress}%; background: #22d3ee; border-radius: 7px; }}
  .elapsed {{ font-size: 24px; color: #94a3b8; }}
</style>
{mermaid_script}
</head>
<body>
  <div class="header">
    <div>
      <div class="course">CS-480 · {_escape(session.week_name)}</div>
      <div class="session">{_escape(session.session_slug)}</div>
    </div>
    <div class="slide-tag">Slide {slide.index} · {_escape(slide.time_range or '20 min')}</div>
  </div>
  <div class="title">{_escape(slide.title)}</div>
  <div class="timer">{_escape(elapsed_label)}</div>
  <div class="visual">{visual_html}</div>
  {whiteboard_html}
  <div class="footer">
    <div class="speaker">🎙 {style['name']}</div>
    <div class="progress-wrap"><div class="progress-bar"></div></div>
    <div class="elapsed">{_escape(elapsed_label)}</div>
  </div>
  <script>
    if (window.mermaid) {{
      mermaid.initialize({{ startOnLoad: true, theme: 'dark',
        backgroundColor: '#0f172a', fontFamily: 'DejaVu Sans' }});
    }}
  </script>
</body>
</html>"""


def _render_with_chromium(html_path: Path, out_path: Path) -> bool:
    if not Path(_CHROMIUM).exists():
        return False
    abs_html = html_path.resolve()
    abs_out = out_path.resolve()
    cmd = [
        _CHROMIUM,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--hide-scrollbars",
        "--window-size=1920,1080",
        "--virtual-time-budget=3000",
        f"--screenshot={abs_out}",
        abs_html.as_uri(),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=60)
        return result.returncode == 0 and abs_out.exists() and abs_out.stat().st_size > 0
    except (subprocess.TimeoutExpired, OSError):
        return False


def _render_fallback_pil(
    out_path: Path,
    session: LectureSession,
    slide: SlideSpec,
    *,
    speaker: str,
    whiteboard_note: str,
    elapsed_label: str,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1920, 1080), "#0b1120")
    draw = ImageDraw.Draw(img)

    def font(size: int) -> ImageFont.FreeTypeFont:
        for candidate in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ):
            if Path(candidate).exists():
                return ImageFont.truetype(candidate, size)
        return ImageFont.load_default()

    style = _SPEAKER_STYLES.get(speaker, _SPEAKER_STYLES["profesor"])
    draw.rectangle([0, 0, 1920, 110], fill="#111c33")
    draw.text((48, 30), f"CS-480 · {session.week_name}", fill="#7dd3fc", font=font(30))
    draw.text((48, 70), session.session_slug, fill="#94a3b8", font=font(22))
    draw.text(
        (1300, 40),
        f"Slide {slide.index} · {slide.time_range or '20 min'}",
        fill="#f8fafc",
        font=font(26),
    )
    draw.text((48, 150), slide.title[:80], fill="#f1f5f9", font=font(42))
    draw.text((48, 210), elapsed_label, fill="#64748b", font=font(24))

    y = 280
    if slide.mermaid_blocks:
        draw.rectangle([48, y, 1872, y + 380], outline="#1e293b", fill="#0f172a", width=2)
        draw.text((72, y + 20), "Diagrama Mermaid:", fill="#a5f3fc", font=font(26))
        preview = slide.mermaid_blocks[0].splitlines()[:8]
        for i, line in enumerate(preview):
            draw.text((72, y + 60 + i * 36), line[:90], fill="#a5f3fc", font=font(22))
        y += 420
    elif slide.code_blocks:
        lang, code = slide.code_blocks[0]
        draw.rectangle([48, y, 1872, y + 380], outline="#1e293b", fill="#0f172a", width=2)
        draw.text((72, y + 20), lang, fill="#22d3ee", font=font(22))
        for i, line in enumerate(code.splitlines()[:10]):
            draw.text((72, y + 60 + i * 32), line[:95], fill="#cbd5e1", font=font(20))
        y += 420
    elif slide.bullet_points:
        for bullet in slide.bullet_points[:3]:
            draw.text((72, y), "▸ " + bullet[:100], fill="#e2e8f0", font=font(28))
            y += 60
    else:
        draw.text((72, y), slide.title[:100], fill="#e2e8f0", font=font(30))

    if whiteboard_note:
        draw.rectangle([48, 760, 1872, 900], fill="#1a2e05", outline="#84cc16", width=2)
        draw.text((72, 775), "PIZARRA ACTIVA", fill="#a3e635", font=font(20))
        draw.text((72, 810), whiteboard_note[:110], fill="#ecfccb", font=font(26))

    draw.rectangle([0, 960, 1920, 1080], fill="#111c33")
    draw.rounded_rectangle(
        [48, 985, 420, 1050], radius=32, fill=style["bg"]
    )
    draw.text((72, 1000), f"🎙 {style['name']}", fill=style["color"], font=font(26))
    draw.rectangle([460, 1005, 1600, 1025], fill="#1e293b")
    draw.rectangle([460, 1005, 460 + int(1140 * 0.3), 1025], fill="#22d3ee")
    draw.text((1640, 1000), elapsed_label, fill="#94a3b8", font=font(22))

    img.save(out_path, "PNG")


def render_slide_png(
    session: LectureSession,
    slide: SlideSpec,
    *,
    out_path: Path,
    speaker: str,
    whiteboard_note: str,
    segment_index: int,
    total_segments: int,
    elapsed_label: str,
    assets_dir: Path | None = None,
) -> Path:
    """Renderiza una diapositiva a PNG 1920x1080 con cache por firma visual."""
    assets_dir = Path(assets_dir) if assets_dir else _ASSETS_DIR_DEFAULT
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    progress_bucket = min(20, int(20 * (segment_index + 1) / max(total_segments, 1)))
    key = (session.session_slug, slide.index, speaker, whiteboard_note, progress_bucket)
    cached = _CACHE.get(key)
    if cached is not None and cached.exists():
        out_path.write_bytes(cached.read_bytes())
        return out_path

    html_text = _build_html(
        session,
        slide,
        speaker=speaker,
        whiteboard_note=whiteboard_note,
        segment_index=segment_index,
        total_segments=total_segments,
        elapsed_label=elapsed_label,
        assets_dir=assets_dir,
    )
    html_path = out_path.with_suffix(".html")
    html_path.write_text(html_text, encoding="utf-8")

    rendered = _render_with_chromium(html_path, out_path)
    if not rendered:
        _render_fallback_pil(
            out_path,
            session,
            slide,
            speaker=speaker,
            whiteboard_note=whiteboard_note,
            elapsed_label=elapsed_label,
        )

    _CACHE[key] = out_path
    return out_path