"""Servidor local del curso: sirve la interfaz, el contenido y corre las pruebas.

Solo escucha en 127.0.0.1. Toda llamada a /api exige un token que se genera al
arrancar y viaja dentro de la página, así otra pestaña del navegador (otro sitio)
no puede escribir código ni correr pruebas en tu computador.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import secrets
import shlex
import shutil
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .catalog import build_catalog, load_video_links, step_index
from .pasos import guided_steps, run_snippet
from .runner import run_tests

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATE_DIRNAME = ".cs480_local"
RAW_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".ipynb",
    ".md",
    ".txt",
    ".json",
    ".py",
    ".csv",
}
MAX_BODY = 2_000_000


class CourseState:
    """Todo lo que el servidor sabe: catálogo, progreso y copias originales."""

    def __init__(self, repo: Path, videos_dir: Path) -> None:
        self.repo = repo.resolve()
        self.videos_dir = videos_dir.resolve()
        self.state_dir = self.repo / STATE_DIRNAME
        self.token = secrets.token_urlsafe(24)
        self._lock = threading.Lock()
        self._run_locks: dict[str, threading.Lock] = {}
        self.snippet_slots = threading.BoundedSemaphore(4)
        self.reload()

    # ---------- catálogo ----------
    def reload(self) -> None:
        self.catalog = build_catalog(self.repo)
        self.steps = step_index(self.catalog)
        self.lecture_slugs = {s["slug"]: s for s in self.steps.values() if s["kind"] == "lecture"}

    def step(self, step_id: str, kind: str | None = None) -> dict[str, Any]:
        step = self.steps.get(step_id)
        if step is None or (kind is not None and step["kind"] != kind):
            raise LookupError(f"No existe el paso {step_id!r}")
        return step

    def step_dir(self, step: dict[str, Any]) -> Path:
        return Path(self.repo / str(step["path"]))

    # ---------- progreso ----------
    @property
    def progress_file(self) -> Path:
        return self.state_dir / "progress.json"

    def load_progress(self) -> dict[str, Any]:
        data: dict[str, Any]
        try:
            loaded = json.loads(self.progress_file.read_text(encoding="utf-8"))
            data = loaded if isinstance(loaded, dict) else {}
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}
        data.setdefault("steps", {})
        return data

    def update_progress(self, step_id: str, **fields: Any) -> dict[str, Any]:
        with self._lock:
            data = self.load_progress()
            entry = data["steps"].setdefault(step_id, {})
            entry.update(fields)
            data["last_step"] = step_id
            self.state_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.progress_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.progress_file)
            return data

    # ---------- código del estudiante ----------
    def original_copy(self, step: dict[str, Any]) -> Path:
        return self.state_dir / "originals" / str(step["path"]) / "starter.py"

    def save_code(self, step: dict[str, Any], code: str) -> None:
        starter = self.step_dir(step) / "starter.py"
        backup = self.original_copy(step)
        if not backup.is_file():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(starter, backup)
        starter.write_text(code, encoding="utf-8")

    def reset_code(self, step: dict[str, Any]) -> str:
        backup = self.original_copy(step)
        starter = self.step_dir(step) / "starter.py"
        if backup.is_file():
            shutil.copy2(backup, starter)
        return starter.read_text(encoding="utf-8")

    def is_modified(self, step: dict[str, Any]) -> bool:
        """True si el starter.py actual difiere del original del curso."""
        backup = self.original_copy(step)
        if not backup.is_file():
            return False
        starter = self.step_dir(step) / "starter.py"
        return backup.read_bytes() != starter.read_bytes()

    def run_lock(self, step_id: str) -> threading.Lock:
        with self._lock:
            return self._run_locks.setdefault(step_id, threading.Lock())

    # ---------- lecciones paso a paso ----------
    @property
    def pasos_file(self) -> Path:
        return self.state_dir / "pasos.json"

    def load_pasos(self) -> dict[str, Any]:
        try:
            data = json.loads(self.pasos_file.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def pasos_for(self, notebook: str) -> dict[str, Any]:
        entry = self.load_pasos().get(notebook)
        entry = entry if isinstance(entry, dict) else {}
        return {
            "cells": entry.get("cells", {}) if isinstance(entry.get("cells"), dict) else {},
            "done": entry.get("done", []) if isinstance(entry.get("done"), list) else [],
            "last": entry.get("last", 0) if isinstance(entry.get("last"), int) else 0,
        }

    def update_pasos(self, notebook: str, body: dict[str, Any]) -> dict[str, Any]:
        """Guarda lo que el estudiante escribió en las celdas, los pasos hechos y dónde quedó."""
        with self._lock:
            data = self.load_pasos()
            entry = self.pasos_for(notebook)
            cells = body.get("cells")
            if isinstance(cells, dict):
                for key, code in cells.items():
                    if not isinstance(key, str) or len(key) > 40:
                        raise ValueError("Celda inválida")
                    if code is None:
                        entry["cells"].pop(key, None)
                    elif isinstance(code, str):
                        entry["cells"][key] = code
                    else:
                        raise ValueError("Celda inválida")
            done = body.get("done")
            if isinstance(done, list):
                entry["done"] = sorted(
                    {int(n) for n in done if isinstance(n, int) and 0 <= n < 100}
                )
            last = body.get("last")
            if isinstance(last, int) and 0 <= last < 100:
                entry["last"] = last
            data[notebook] = entry
            self.state_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.pasos_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.pasos_file)
            return entry

    def notebook_rel(self, rel: str) -> str:
        target = self.safe_repo_file(rel)
        if target is None or target.suffix != ".ipynb":
            raise LookupError("Notebook no disponible")
        return str(target.relative_to(self.repo))

    # ---------- video ----------
    def video_for(self, step: dict[str, Any]) -> dict[str, Any]:
        slug = step["slug"]
        week = step["module"]
        for candidate in (self.videos_dir / f"{slug}.mp4", self.videos_dir / week / f"{slug}.mp4"):
            if candidate.is_file():
                subs = candidate.with_suffix(".srt").is_file()
                return {
                    "type": "file",
                    "url": f"/media/video/{quote(slug)}.mp4",
                    "subs": f"/media/subs/{quote(slug)}.vtt" if subs else None,
                }
        link = load_video_links(self.repo).get(slug)
        if link:
            return {"type": "link", "url": link, "embed": youtube_embed(link)}
        return {
            "type": "none",
            "command": (
                "uv run python -m tools.lecture_video.cli "
                f"--session {shlex.quote(str(step['path']))} --out videos"
            ),
            "expected": f"videos/{slug}.mp4",
        }

    def video_file(self, slug: str, suffix: str) -> Path | None:
        step = self.lecture_slugs.get(slug)
        if step is None:
            return None
        for candidate in (
            self.videos_dir / f"{slug}{suffix}",
            self.videos_dir / step["module"] / f"{slug}{suffix}",
        ):
            if candidate.is_file():
                return candidate
        return None

    def notebook_info(self, rel: str) -> dict[str, Any]:
        """Título, enlace a Colab y ejercicio conectado de un notebook del catálogo."""
        for module in self.catalog["modules"]:
            for nb in module.get("notebooks", []):
                if nb["path"] == rel:
                    exercise = f"{module['id']}/{nb['exercise']}" if nb["exercise"] else ""
                    if exercise and exercise not in self.steps:
                        exercise = ""
                    return {
                        "title": nb["title"],
                        "colab": nb["colab"],
                        "exercise": exercise,
                        "module": module["id"],
                        "folder": str(Path(rel).parent),
                    }
        return {"title": Path(rel).name, "colab": "", "exercise": "", "module": "", "folder": ""}

    # ---------- archivos del repo ----------
    def safe_repo_file(self, rel: str) -> Path | None:
        rel = unquote(rel).lstrip("/")
        if not rel or any(part.startswith(".") for part in Path(rel).parts):
            return None
        target = (self.repo / rel).resolve()
        if not target.is_relative_to(self.repo) or not target.is_file():
            return None
        if target.suffix.lower() not in RAW_EXTENSIONS:
            return None
        if target.name == ".env" or target.name.startswith(".env"):
            return None
        return target


def _text(value: Any) -> str:
    return "".join(value) if isinstance(value, list) else str(value or "")


def notebook_cells(path: Path) -> list[dict[str, Any]]:
    """Celdas de un .ipynb para mostrarlo en modo lectura (sin ejecutar nada)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    cells: list[dict[str, Any]] = []
    for cell in data.get("cells", []):
        kind = cell.get("cell_type")
        if kind not in {"markdown", "code"}:
            continue
        outputs: list[str] = []
        for out in cell.get("outputs", []) if kind == "code" else []:
            if out.get("output_type") == "stream":
                outputs.append(_text(out.get("text")))
            elif out.get("output_type") == "error":
                outputs.append(f"{out.get('ename', 'Error')}: {out.get('evalue', '')}")
            elif "text/plain" in out.get("data", {}):
                outputs.append(_text(out["data"]["text/plain"]))
        cells.append({"type": kind, "source": _text(cell.get("source")), "outputs": outputs})
    return cells


def youtube_embed(url: str) -> str | None:
    m = re.match(r"https://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([A-Za-z0-9_-]{6,})", url)
    return f"https://www.youtube-nocookie.com/embed/{m.group(1)}" if m else None


def srt_to_vtt(text: str) -> str:
    body = re.sub(r"(\d\d:\d\d:\d\d),(\d\d\d)", r"\1.\2", text.replace("\r\n", "\n"))
    return "WEBVTT\n\n" + body


class Handler(BaseHTTPRequestHandler):
    server_version = "CS480Course/1.0"
    state: CourseState  # se asigna al crear el servidor
    allowed_hosts: tuple[str, ...] = ()
    password: str = ""

    # ---------- utilidades ----------
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - firma de la stdlib
        if args and isinstance(args[0], str) and args[0].startswith(("POST", "GET /api")):
            super().log_message(format, *args)

    def _send(
        self, status: int, body: bytes, content_type: str, extra: dict[str, str] | None = None
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, payload: Any, status: int = 200) -> None:
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _error(self, status: int, message: str) -> None:
        self._json({"error": message}, status)

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        port = int(self.server.server_address[1])  # type: ignore[index]
        local = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}
        origins = {f"http://{h}" for h in local}
        if host not in local:
            # Acceso por un túnel (por ejemplo desde Colab): solo dominios permitidos.
            host = host.removesuffix(":443").rstrip(".")
            if not any(host == d or host.endswith("." + d) for d in self.allowed_hosts):
                sys.stderr.write(f"Host rechazado: {host!r}\n")
                return False
            origins = {f"https://{host}"}
        origin = self.headers.get("Origin")
        if origin and origin.lower() not in origins:
            sys.stderr.write(f"Origin rechazado: {origin!r} (Host {host!r})\n")
            return False
        return True

    def _auth_ok(self) -> bool:
        """Con contraseña (modo túnel), cada petición debe traerla por HTTP Basic."""
        if not self.password:
            return True
        header = self.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                decoded = base64.b64decode(header[6:], validate=True).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                decoded = ""
            if secrets.compare_digest(decoded.partition(":")[2], self.password):
                return True
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", 'Basic realm="CS-480", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def _api_ok(self) -> bool:
        return secrets.compare_digest(self.headers.get("X-CS480-Token", ""), self.state.token)

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("El cuerpo es demasiado grande")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("Se esperaba un objeto JSON")
        return data

    # ---------- rutas ----------
    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        if not self._host_ok():
            self._error(HTTPStatus.FORBIDDEN, "Host no permitido")
            return
        if not self._auth_ok():
            return
        url = urlsplit(self.path)
        path = url.path
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if path in ("/", "/index.html"):
                html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
                html = html.replace("__CS480_TOKEN__", self.state.token)
                self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            elif path.startswith("/static/"):
                self._static(path[len("/static/") :])
            elif path.startswith("/files/"):
                target = self.state.safe_repo_file(path[len("/files/") :])
                if target is None:
                    self._error(404, "Archivo no disponible")
                else:
                    self._file(target)
            elif path.startswith("/media/video/"):
                slug = unquote(path[len("/media/video/") :]).removesuffix(".mp4")
                target = self.state.video_file(slug, ".mp4")
                if target is None:
                    self._error(404, "Video no encontrado")
                else:
                    self._file(target, ranged=True)
            elif path.startswith("/media/subs/"):
                slug = unquote(path[len("/media/subs/") :]).removesuffix(".vtt")
                target = self.state.video_file(slug, ".srt")
                if target is None:
                    self._error(404, "Subtítulos no encontrados")
                else:
                    vtt = srt_to_vtt(target.read_text(encoding="utf-8", errors="replace"))
                    self._send(200, vtt.encode("utf-8"), "text/vtt; charset=utf-8")
            elif path.startswith("/api/"):
                if not self._api_ok():
                    self._error(HTTPStatus.FORBIDDEN, "Falta el token del curso; recarga la página")
                    return
                self._api_get(path, query)
            else:
                self._error(404, "No encontrado")
        except LookupError as exc:
            self._error(404, str(exc))
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self) -> None:
        if not self._host_ok():
            self._error(HTTPStatus.FORBIDDEN, "Petición no permitida")
            return
        if not self._auth_ok():
            return
        if not self._api_ok():
            self._error(HTTPStatus.FORBIDDEN, "Petición no permitida")
            return
        try:
            body = self._body()
            self._api_post(urlsplit(self.path).path, body)
        except (ValueError, json.JSONDecodeError) as exc:
            self._error(400, str(exc))
        except LookupError as exc:
            self._error(404, str(exc))

    def _api_get(self, path: str, q: dict[str, str]) -> None:
        st = self.state
        if path == "/api/course":
            if q.get("refresh") == "1":
                st.reload()
            self._json(st.catalog)
        elif path == "/api/progress":
            self._json(st.load_progress())
        elif path == "/api/lecture":
            step = st.step(q.get("id", ""), "lecture")
            folder = st.step_dir(step)
            slides = (folder / "slides_and_whiteboard.md").read_text(encoding="utf-8")
            quiz_file = folder / "lightning_quiz.json"
            quiz = json.loads(quiz_file.read_text(encoding="utf-8")) if quiz_file.is_file() else {}
            self._json({"step": step, "slides": slides, "quiz": quiz, "video": st.video_for(step)})
        elif path == "/api/exercise":
            step = st.step(q.get("id", ""), "exercise")
            folder = st.step_dir(step)
            readme = folder / "README.md"
            self._json(
                {
                    "step": step,
                    "readme": readme.read_text(encoding="utf-8") if readme.is_file() else "",
                    "code": (folder / "starter.py").read_text(encoding="utf-8"),
                    "modified": st.is_modified(step),
                    "has_solution": (folder / "solution.py").is_file(),
                }
            )
        elif path == "/api/solution":
            step = st.step(q.get("id", ""), "exercise")
            solution = st.step_dir(step) / "solution.py"
            if not solution.is_file():
                raise LookupError("Este ejercicio no trae solución de referencia")
            self._json({"code": solution.read_text(encoding="utf-8")})
        elif path == "/api/doc":
            target = st.safe_repo_file(q.get("path", ""))
            if target is None or target.suffix != ".md":
                raise LookupError("Documento no disponible")
            self._json(
                {
                    "path": str(target.relative_to(st.repo)),
                    "markdown": target.read_text(encoding="utf-8"),
                }
            )
        elif path == "/api/notebook":
            target = st.safe_repo_file(q.get("path", ""))
            if target is None or target.suffix != ".ipynb":
                raise LookupError("Notebook no disponible")
            rel = str(target.relative_to(st.repo))
            cells = notebook_cells(target)
            self._json(
                {
                    "path": rel,
                    "cells": cells,
                    "steps": guided_steps(cells),
                    "saved": st.pasos_for(rel),
                    **st.notebook_info(rel),
                }
            )
        else:
            self._error(404, "Ruta de API desconocida")

    def _api_post(self, path: str, body: dict[str, Any]) -> None:
        st = self.state
        step_id = str(body.get("id", ""))
        if path == "/api/progress":
            st.step(step_id)
            fields = {k: body[k] for k in ("done", "quiz_score", "viewed") if k in body}
            self._json(st.update_progress(step_id, **fields))
        elif path == "/api/save":
            step = st.step(step_id, "exercise")
            code = body.get("code")
            if not isinstance(code, str):
                raise ValueError("Falta el código")
            with st.run_lock(step_id):
                st.save_code(step, code)
            self._json({"saved": True})
        elif path == "/api/reset":
            step = st.step(step_id, "exercise")
            with st.run_lock(step_id):
                code = st.reset_code(step)
            self._json({"code": code})
        elif path == "/api/pasos":
            rel = st.notebook_rel(str(body.get("notebook", "")))
            self._json(st.update_pasos(rel, body))
        elif path == "/api/snippet":
            code = body.get("code")
            prelude = body.get("prelude", [])
            if not isinstance(code, str) or not isinstance(prelude, list):
                raise ValueError("Falta el código")
            if not all(isinstance(p, str) for p in prelude):
                raise ValueError("Celdas anteriores inválidas")
            if not st.snippet_slots.acquire(timeout=5):
                self._error(409, "Hay demasiadas celdas corriendo a la vez")
                return
            try:
                self._json(run_snippet(prelude, code))
            finally:
                st.snippet_slots.release()
        elif path == "/api/run":
            step = st.step(step_id, "exercise")
            code = body.get("code")
            lock = st.run_lock(step_id)
            if not lock.acquire(timeout=1):
                self._error(409, "Las pruebas de este ejercicio ya están corriendo")
                return
            try:
                if isinstance(code, str):
                    st.save_code(step, code)
                result = run_tests(st.repo, st.step_dir(step))
            finally:
                lock.release()
            prev = st.load_progress()["steps"].get(step_id, {})
            summary: dict[str, Any] = {
                "attempts": int(prev.get("attempts", 0)) + 1,
                "last_result": f"{result['counts']['passed']}/{result['total']}",
            }
            if result["ok"]:
                summary["done"] = True
            st.update_progress(step_id, **summary)
            self._json(result)
        else:
            self._error(404, "Ruta de API desconocida")

    # ---------- archivos ----------
    def _static(self, rel: str) -> None:
        target = (STATIC_DIR / unquote(rel)).resolve()
        if not target.is_relative_to(STATIC_DIR) or not target.is_file():
            self._error(404, "No encontrado")
            return
        self._file(target, cache=True)

    def _file(self, target: Path, *, ranged: bool = False, cache: bool = False) -> None:
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        size = target.stat().st_size
        start, end = 0, size - 1
        status = 200
        header = self.headers.get("Range") if ranged else None
        if header:
            m = re.match(r"bytes=(\d*)-(\d*)$", header.strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                if start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-cache")
        if ranged:
            self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with target.open("rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(256 * 1024, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(chunk)


def make_server(
    repo: Path,
    *,
    port: int,
    videos_dir: Path | None = None,
    allowed_hosts: tuple[str, ...] = (),
    password: str | None = None,
) -> ThreadingHTTPServer:
    """Servidor en 127.0.0.1. ``allowed_hosts`` abre el paso a un túnel y exige contraseña."""
    hosts = tuple(h.strip().lower().lstrip(".") for h in allowed_hosts if h.strip())
    if hosts and not password:
        raise ValueError("Para abrir el sitio por un túnel hace falta una contraseña")
    state = CourseState(repo, videos_dir or repo / "videos")
    handler = type(
        "BoundHandler",
        (Handler,),
        {"state": state, "allowed_hosts": hosts, "password": password or ""},
    )
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server
