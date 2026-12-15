# Especificación: Pipeline Local de Videos de 20 Minutos (`tools/lecture_video/`)

## Objetivo
Construir un pipeline 100 % local en Python (`>= 3.11`, tipado estricto con `from __future__ import annotations`) dentro de `tools/lecture_video/` para convertir cualquiera de las **77 cápsulas OpenMAIC** de CS-480 (`<semana>/lectures/session_XX_.../`) en un video educativo **1920x1080 `.mp4` (H.264 + AAC) con subtítulos `.srt`** y **dos voces neuronales en español** (*Profesor Senior* y *Mateo · Estudiante Escéptico*), usando:
- **LLM local OpenAI-compatible** (`http://127.0.0.1:8080/v1`, modelo por defecto `qwen4-35b-a3b-gsq-iq3xxs-abl-hpd7`) para expandir las 5 slides en un guion conversacional Anti-TDAH de ~20 minutos (o modo `--offline-script` determinista sin red para pruebas rápidas).
- **Diapositivas HTML + Mermaid offline** renderizadas a PNG 1920×1080 con `/usr/bin/chromium --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage` usando el bundle local `tools/video_assets/mermaid.min.js` (y fallback limpio con `PIL.Image` si Chromium no está disponible o falla).
- **TTS neural 100 % offline con `piper-tts`** (`from piper_tts.voice import PiperVoice`) y las dos voces ya descargadas en:
  - Profesor IA: `tools/video_assets/voices/es_ES-davefx-medium.onnx`
  - Mateo (Estudiante Escéptico): `tools/video_assets/voices/es_MX-ald-medium.onnx`
- **Composición de video con `ffmpeg` / `ffprobe`** (`/usr/bin/ffmpeg`, `/usr/bin/ffprobe`).

## Entorno ya instalado en `.venv`
- Python 3.12 en `.venv/bin/python` (el `PATH` del sandbox ya prioriza `.venv/bin`).
- Librerías ya instaladas: `httpx`, `pydantic`, `piper-tts` (`1.9.1`, importar `from piper_tts.voice import PiperVoice`; firma `voice.synthesize_wav(text, wav_file)` con `wave.open(..., "wb")`), `pillow`, `markdown`, `pytest`, `ruff`.
- **Importante:** el sandbox no tiene salida a internet ni acceso a `127.0.0.1:8080`, así que las pruebas deben correr 100 % offline usando `httpx.MockTransport` para el cliente LLM y `--offline-script` para la prueba end-to-end real de Piper + Chromium/Pillow + `ffmpeg` + `ffprobe`.

## Arquitectura del paquete `tools/lecture_video/`

1. **`tools/lecture_video/__init__.py`** y **`tools/lecture_video/models.py`**
   - Dataclasses/modelos tipados:
     - `SlideSpec(index: int, title: str, time_range: str, raw_markdown: str, mermaid_blocks: list[str], code_blocks: list[tuple[str, str]], table_headers: list[str], table_rows: list[list[str]], bullet_points: list[str], voice_seed: str, mateo_question: str, professor_answer: str)`
     - `QuizQuestion(question: str, options: list[str], answer: str, explanation: str)`
     - `LectureSession(session_dir: Path, week_name: str, session_slug: str, title: str, metadata_lines: list[str], slides: list[SlideSpec], quiz: list[QuizQuestion], openmaic_prompt: str)`
     - `DialogueSegment(segment_id: int, slide_index: int, speaker: Literal["profesor", "mateo"], text: str, pause_ms: int = 450, whiteboard_note: str = "")`
     - `RenderedSegment(segment: DialogueSegment, audio_path: Path, slide_path: Path, duration_sec: float, start_sec: float, end_sec: float)`

2. **`tools/lecture_video/parser.py`**
   - `parse_lecture_session(session_dir: Path) -> LectureSession`
   - `discover_all_sessions(repo_root: Path, week_filter: str | None = None) -> list[Path]`
   - Debe parsear limpiamente **las 77/77 sesiones** de `<semana>/lectures/session_*/` del repositorio (manejar variaciones menores en encabezados `## Slide 1 ...`, bloques ` ```mermaid `, bloques ` ```text ` / ` ```python `, tablas Markdown, bloques `> "..."`, `lightning_quiz.json` con cualquier estructura válida presente en el repo).

3. **`tools/lecture_video/script_gen.py`**
   - `expand_script_with_llm(session: LectureSession, *, llm_url: str, model: str, target_minutes: float = 20.0, client: httpx.Client | None = None) -> list[DialogueSegment]`
     - Genera el guion **slide por slide** (una llamada al LLM por cada una de las 5 slides, manteniendo el prompt acotado y con presupuestos de palabras proporcionales a `target_minutes` a ~150 palabras/min: Slide 1 = 10 %, Slide 2 = 30 %, Slide 3 = 30 %, Slide 4 = 20 %, Slide 5 = 10 %, total ~3.000 palabras para 20 min).
     - Solicita JSON estructurado (`[{"speaker": "profesor"|"mateo", "text": "...", "pause_ms": 450, "whiteboard_note": "..."}]`), parsea incluso si viene envuelto en fences Markdown, limpia texto para TTS (sin asteriscos Markdown crudos ni backticks literales que suenen mal al leerse) y reintenta hasta 2 veces si falla el JSON antes de caer limpiamente al generador determinista de esa slide.
     - Acepta `client: httpx.Client | None` inyectable para pruebas deterministas con `httpx.MockTransport`.
   - `build_offline_script(session: LectureSession, *, target_minutes: float = 20.0) -> list[DialogueSegment]`
     - Construye un diálogo fluido entre `profesor` y `mateo` directo desde las 5 slides y el `lightning_quiz.json`, limpio para lectura en voz alta (sin sintaxis Markdown cruda), respetando las 5 slides y las intervenciones de Mateo.

4. **`tools/lecture_video/slides.py`**
   - `render_slide_png(session: LectureSession, slide: SlideSpec, *, out_path: Path, speaker: str, whiteboard_note: str, segment_index: int, total_segments: int, elapsed_label: str, assets_dir: Path) -> Path`
   - Genera un HTML moderno en tema oscuro de alto contraste (1920×1080, diseño Anti-TDAH: cabecera con curso/sesión/slide/tiempo, panel visual principal con el diagrama Mermaid renderizado usando `tools/video_assets/mermaid.min.js` embebido o por `file://`, bloques de código/ASCII o tabla de casos borde, panel inferior de pizarra activa con `whiteboard_note` e indicador visual de quién habla — *Profesor IA* azul/cian vs *Mateo · Escéptico* ámbar — y barra de progreso).
   - Renderiza con `/usr/bin/chromium --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --hide-scrollbars --window-size=1920,1080 --virtual-time-budget=3000 --screenshot=<out_path> file://<html_path>`.
   - Si Chromium no existe o falla en el entorno, aplica automáticamente un fallback limpio con `PIL.Image` que produce igualmente un PNG válido de 1920×1080 sin romper el pipeline.
   - Cachea las diapositivas por firma `(slide_index, speaker, whiteboard_note, progress_bucket)` para evitar re-invocar Chromium innecesariamente si varios segmentos comparten exacto estado visual.

5. **`tools/lecture_video/tts.py`**
   - `synthesize_segments(segments: list[DialogueSegment], *, work_dir: Path, voices_dir: Path, length_scale: float = 1.0) -> list[tuple[DialogueSegment, Path, float]]`
   - Carga perezosamente las dos instancias de `PiperVoice` (`es_ES-davefx-medium.onnx` para `"profesor"`, `es_MX-ald-medium.onnx` para `"mateo"`), sintetiza cada segmento a WAV, agrega `pause_ms` de silencio limpio al final del WAV en el mismo sample rate, y devuelve `(segment, wav_path, duration_sec)`.
   - `write_srt(rendered: list[RenderedSegment], srt_path: Path) -> Path`: genera subtítulos `.srt` sincronizados al milisegundo (dividiendo segmentos largos en bloques legibles de ≤ 2 líneas / ~84 caracteres proporcionales a su longitud).

6. **`tools/lecture_video/composer.py`**
   - `compose_mp4(rendered: list[RenderedSegment], *, out_mp4: Path, srt_path: Path | None = None, burn_subs: bool = False, fps: int = 24) -> Path`
   - Concatena los WAVs en una pista de audio maestra (normalizada a 22050 Hz o 24000 Hz mono AAC 128k), arma un concat demuxer de `ffmpeg` con cada PNG y su `duration` exacta (más repetición final del último PNG como exige el demuxer `concat` de `ffmpeg`), codifica `libx264 -pix_fmt yuv420p -movflags +faststart`, incrusta el `.srt` como pista `mov_text` (o quemado si `burn_subs=True`), y escribe atómicamente el `.mp4`.
   - `probe_video(mp4_path: Path) -> dict[str, Any]`: usa `ffprobe -v quiet -print_format json -show_format -show_streams` para validar ancho (`1920`), alto (`1080`), presencia de streams `video` y `audio`, y `duration > 0`.

7. **`tools/lecture_video/cli.py`**
   - Entrada CLI ejecutable con `python -m tools.lecture_video.cli`:
     - `--session <ruta>` o `--all` (opcionalmente `--week <prefijo_semana>`)
     - `--out <carpeta>` (default `videos`)
     - `--llm-url` (default `http://127.0.0.1:8080/v1`)
     - `--model` (default `qwen4-35b-a3b-gsq-iq3xxs-abl-hpd7`)
     - `--target-minutes` (default `20.0`)
     - `--offline-script` (sin llamadas HTTP al LLM)
     - `--burn-subs` (quemar subtítulos en video además de generar `.srt`)
     - `--resume` (omitir sesiones cuyo `.mp4` ya existe y pasa `probe_video`)
     - `--keep-temp` (conservar carpeta de trabajo con guion JSON, WAVs y PNGs)
     - `--dry-run` (solo listar sesiones y validar parseo)
   - Guarda junto a cada `<slug>.mp4` su `<slug>.srt` y `<slug>.script.json` para inspección o re-renderizado rápido.

## Requisitos de Calidad y Verificación
1. **No modificar ningún archivo existente del curso** (`week_*`, `exams/`, `scripts/`, `pyproject.toml`). Solo crear archivos nuevos dentro de `tools/lecture_video/`.
2. **Suite de pruebas `tools/lecture_video/test_pipeline.py`** (100 % offline):
   - Parseo real de **todas las 77/77 sesiones** del repositorio (verificando 5 slides, título no vacío, quiz válido).
   - Expansión de guion con `httpx.MockTransport` (JSON limpio, JSON en code fence, limpieza de Markdown para TTS, y fallback ante fallo HTTP).
   - Renderizado real de PNG 1920×1080 (incluyendo al menos una slide con diagrama Mermaid de `session_01_data_model_protocols`).
   - Síntesis real con ambas voces Piper (`profesor` y `mateo`) y validación del archivo `.srt` generado.
   - Prueba end-to-end real generando un `.mp4` corto (`--offline-script --target-minutes 0.5`) sobre `week_00a_python_mastery/lectures/session_01_data_model_protocols` en `tmp_path`, validando con `probe_video` (`width == 1920`, `height == 1080`, streams `video` y `audio`, `duration > 5.0`) y existencia de `.srt` y `.script.json`.
3. **Verificación final obligatoria:**
   - `.venv/bin/pytest tools/lecture_video -v` → 100 % en verde (`0 failed, 0 skipped`).
   - `.venv/bin/ruff check tools/lecture_video` → 0 errores.
