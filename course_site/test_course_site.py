"""Pruebas del sitio local: catálogo, corredor de pytest y servidor."""

from __future__ import annotations

import base64
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from course_site.catalog import build_catalog, exam_after_week, expand_connected_labs, step_index
from course_site.pasos import guided_steps, run_snippet
from course_site.runner import parse_junit
from course_site.server import make_server, srt_to_vtt

REPO = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- catálogo real
def test_catalogo_del_repo_incluye_todo_el_curso() -> None:
    catalog = build_catalog(REPO)
    manifest = json.loads((REPO / "docs" / "course_manifest.json").read_text(encoding="utf-8"))
    expected_exercises = sum(
        len(w["exercises"]) + len(w.get("projects", [])) for w in manifest["weeks"]
    )
    expected_lectures = sum(len(w.get("lectures", [])) for w in manifest["weeks"])
    totals = catalog["totals"]
    assert totals["modules"] == len(manifest["weeks"])
    assert totals["exams"] == len(manifest["exams"])
    assert totals["lectures"] == expected_lectures
    # cada prueba quincenal suma su estación 3 como ejercicio con código
    assert totals["exercises"] == expected_exercises + len(manifest["exams"])


def test_cada_ejercicio_aparece_una_sola_vez_y_despues_de_su_clase() -> None:
    catalog = build_catalog(REPO)
    seen: list[str] = []
    for module in catalog["modules"]:
        for lesson in module["lessons"]:
            if module["kind"] == "week" and not lesson["id"].endswith("/practica"):
                assert lesson["steps"][0]["kind"] == "lecture"
            seen.extend(s["id"] for s in lesson["steps"])
    assert len(seen) == len(set(seen))
    for step in step_index(catalog).values():
        assert (REPO / step["path"]).exists()


def test_primer_modulo_es_python_desde_cero_si_existe() -> None:
    catalog = build_catalog(REPO)
    if (REPO / "week_00_python_from_zero").is_dir():
        assert catalog["modules"][0]["id"] == "week_00_python_from_zero"


def test_rangos_de_laboratorios_conectados() -> None:
    dirs = ["py0_01_a", "py0_02_b", "py0_03_c", "py0_04_d", "mp00_bot"]
    assert expand_connected_labs("py0_02 .. py0_04, mp00", dirs) == [
        "py0_02_b",
        "py0_03_c",
        "py0_04_d",
        "mp00_bot",
    ]
    assert expand_connected_labs("`py0_01`, py0_09", dirs) == ["py0_01_a"]


def test_prueba_quincenal_va_despues_del_modulo_que_cierra() -> None:
    weeks = ["week_00a_x", "week_00b_y", "week_00c_z", "week_01_a", "week_14_b", "week_18_c"]
    assert exam_after_week("Módulos 0A + 0B", weeks) == "week_00b_y"
    assert exam_after_week("Módulo 0C + Semana 1", weeks) == "week_01_a"
    assert exam_after_week("Semanas 14 a 18", weeks) == "week_18_c"


# ---------------------------------------------------------------- corredor
def test_parse_junit_separa_resultados() -> None:
    xml = """<testsuites><testsuite>
      <testcase name="test_ok"/>
      <testcase name="test_mal"><failure message="assert 1 == 2">detalle</failure></testcase>
      <testcase name="test_live"><skipped message="live"/></testcase>
    </testsuite></testsuites>"""
    tests = parse_junit(xml)
    assert [t["outcome"] for t in tests] == ["passed", "failed", "skipped"]
    assert "assert 1 == 2" in tests[1]["message"] and "detalle" in tests[1]["message"]


def test_srt_a_vtt() -> None:
    assert srt_to_vtt("1\n00:00:01,500 --> 00:00:02,000\nhola\n").startswith(
        "WEBVTT\n\n1\n00:00:01.500"
    )


# ---------------------------------------------------------------- servidor sobre un repo mínimo
@pytest.fixture()
def mini_repo(tmp_path: Path) -> Path:
    week = tmp_path / "week_00_demo"
    lecture = week / "lectures" / "session_01_hola"
    exercise = week / "ex_01_sumar"
    lecture.mkdir(parents=True)
    exercise.mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "course_manifest.json").write_text(
        json.dumps(
            {
                "course": "Demo",
                "weeks": [
                    {
                        "week_dir": "week_00_demo",
                        "title": "Módulo Demo",
                        "exercises": [
                            {"dir": "ex_01_sumar", "title": "Sumar", "mode": "implement"}
                        ],
                        "lectures": [
                            {"dir": "session_01_hola", "title": "Hola", "connected_labs": "ex_01"}
                        ],
                    }
                ],
                "exams": [],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\naddopts = "--import-mode=importlib"\nmarkers = ["live: en vivo"]\n'
    )
    (week / "README.md").write_text("# Demo\n")
    (lecture / "slides_and_whiteboard.md").write_text(
        "# Clase\n\n## Slide 1 · Min 00:00 – 02:00 · Hola\n\nTexto\n"
    )
    (lecture / "lightning_quiz.json").write_text(json.dumps({"questions": []}))
    (exercise / "README.md").write_text("# Sumar\n")
    (exercise / "starter.py").write_text("def sumar(a, b):\n    raise NotImplementedError\n")
    (exercise / "solution.py").write_text("def sumar(a, b):\n    return a + b\n")
    (exercise / "test_solution.py").write_text(
        "import importlib.util, pathlib\n"
        "p = pathlib.Path(__file__).with_name('starter.py')\n"
        "spec = importlib.util.spec_from_file_location('starter_demo', p)\n"
        "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
        "def test_sumar():\n    assert mod.sumar(2, 3) == 5\n"
    )
    return tmp_path


@pytest.fixture()
def server(mini_repo: Path) -> Iterator[tuple[str, str, Path]]:
    srv = make_server(mini_repo, port=0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = srv.RequestHandlerClass.state.token  # type: ignore[attr-defined]
    try:
        yield base, token, mini_repo
    finally:
        srv.shutdown()
        srv.server_close()


def _call(
    base: str, path: str, token: str | None, body: dict | None = None, headers: dict | None = None
) -> tuple[int, dict]:
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    if token:
        hdrs["X-CS480-Token"] = token
    req = urllib.request.Request(
        base + path, data=json.dumps(body).encode() if body is not None else None, headers=hdrs
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def test_api_exige_token_y_origen_local(server: tuple[str, str, Path]) -> None:
    base, token, _ = server
    assert _call(base, "/api/course", None)[0] == 403
    assert (
        _call(base, "/api/run", token, {"id": "x"}, {"Origin": "http://otro-sitio.com"})[0] == 403
    )
    assert _call(base, "/api/course", token)[0] == 200


def test_correr_guardar_y_reiniciar(server: tuple[str, str, Path]) -> None:
    base, token, repo = server
    step = "week_00_demo/ex_01_sumar"
    original = (repo / step / "starter.py").read_text()

    status, result = _call(base, "/api/run", token, {"id": step})
    assert status == 200 and result["ok"] is False and result["counts"]["failed"] == 1

    status, result = _call(
        base, "/api/run", token, {"id": step, "code": "def sumar(a, b):\n    return a + b\n"}
    )
    assert status == 200 and result["ok"] is True and result["total"] == 1
    assert _call(base, "/api/progress", token)[1]["steps"][step]["done"] is True
    exercise_url = "/api/exercise?id=" + urllib.parse.quote(step)
    assert _call(base, exercise_url, token)[1]["modified"] is True

    status, reset = _call(base, "/api/reset", token, {"id": step})
    assert status == 200 and reset["code"] == original
    assert (repo / step / "starter.py").read_text() == original
    # Tras reiniciar ya no cuenta como "tu versión", aunque quede la copia del original.
    assert _call(base, exercise_url, token)[1]["modified"] is False


def test_no_acepta_pasos_ni_archivos_fuera_del_curso(server: tuple[str, str, Path]) -> None:
    base, token, _ = server
    assert _call(base, "/api/save", token, {"id": "../../etc", "code": "x"})[0] == 404
    assert _call(base, "/api/doc?path=../../etc/passwd", token)[0] == 404
    lecture = _call(base, "/api/lecture?id=week_00_demo/lectures/session_01_hola", token)[1]
    assert lecture["video"]["type"] == "none"
    assert "session_01_hola" in lecture["video"]["command"]


def test_notebooks_y_videos_quedan_conectados(mini_repo: Path) -> None:
    week = mini_repo / "week_00_demo"
    (week / "notebooks").mkdir()
    (week / "notebooks" / "01_sumar.ipynb").write_text(
        json.dumps(
            {
                "cells": [
                    {"cell_type": "markdown", "source": ["# Sumar\n", "Texto"]},
                    {
                        "cell_type": "code",
                        "source": "print(1 + 1)",
                        "outputs": [{"output_type": "stream", "text": ["2\n"]}],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    (week / "notebooks" / "README.md").write_text(
        "| Notebook | Ejercicio | Colab |\n|---|---|---|\n"
        "| [Notebook 01 · Sumar](./01_sumar.ipynb) | [`ex_01_sumar`](../ex_01_sumar/) "
        "| [Abrir en Colab](https://colab.research.google.com/github/a/b/blob/main/x.ipynb) |\n",
        encoding="utf-8",
    )
    # Una clase cuya carpeta tiene un espacio, con su video local.
    manifest_file = mini_repo / "docs" / "course_manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest["weeks"][0]["lectures"].append({"dir": "session_02_con espacio", "title": "Dos"})
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    lecture = week / "lectures" / "session_02_con espacio"
    lecture.mkdir()
    (lecture / "slides_and_whiteboard.md").write_text("# Clase 2\n")
    (mini_repo / "videos").mkdir()
    (mini_repo / "videos" / "session_02_con espacio.mp4").write_bytes(b"video-de-prueba")

    catalog = build_catalog(mini_repo)
    (nb,) = catalog["modules"][0]["notebooks"]
    assert nb["title"] == "Notebook 01 · Sumar" and nb["exercise"] == "ex_01_sumar"
    assert nb["colab"].startswith("https://colab.research.google.com/")
    step = step_index(catalog)["week_00_demo/ex_01_sumar"]
    assert step["notebook"]["path"] == "week_00_demo/notebooks/01_sumar.ipynb"

    srv = make_server(mini_repo, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = srv.RequestHandlerClass.state.token  # type: ignore[attr-defined]
    try:
        status, data = _call(base, "/api/notebook?path=" + urllib.parse.quote(nb["path"]), token)
        assert status == 200 and data["exercise"] == "week_00_demo/ex_01_sumar"
        assert [c["type"] for c in data["cells"]] == ["markdown", "code"]
        assert data["cells"][1]["outputs"] == ["2\n"]
        assert _call(base, "/api/notebook?path=week_00_demo/README.md", token)[0] == 404

        lecture_id = urllib.parse.quote("week_00_demo/lectures/session_02_con espacio")
        video = _call(base, "/api/lecture?id=" + lecture_id, token)[1]["video"]
        assert video["type"] == "file" and " " not in video["url"]
        with urllib.request.urlopen(base + video["url"], timeout=10) as res:
            assert res.read() == b"video-de-prueba"
    finally:
        srv.shutdown()
        srv.server_close()


def test_modo_tunel_exige_contrasena_y_dominio(mini_repo: Path) -> None:
    with pytest.raises(ValueError):
        make_server(mini_repo, port=0, allowed_hosts=("trycloudflare.com",))
    srv = make_server(
        mini_repo, port=0, allowed_hosts=("trycloudflare.com",), password="clave-secreta"
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = srv.RequestHandlerClass.state.token  # type: ignore[attr-defined]
    auth = "Basic " + base64.b64encode(b"curso:clave-secreta").decode()
    tunnel = {"Host": "algo-al-azar.trycloudflare.com"}
    try:
        assert _call(base, "/api/course", token, headers=tunnel)[0] == 401
        assert (
            _call(base, "/api/course", token, headers={**tunnel, "Authorization": auth})[0] == 200
        )
        wrong = "Basic " + base64.b64encode(b"curso:otra").decode()
        assert (
            _call(base, "/api/course", token, headers={**tunnel, "Authorization": wrong})[0] == 401
        )
        other_host = {"Host": "trycloudflare.com.malo.example", "Authorization": auth}
        assert _call(base, "/api/course", token, headers=other_host)[0] == 403
        bad_origin = {**tunnel, "Authorization": auth, "Origin": "https://otro.example"}
        assert _call(base, "/api/run", token, {"id": "x"}, bad_origin)[0] == 403
        good_origin = {
            **tunnel,
            "Authorization": auth,
            "Origin": "https://algo-al-azar.trycloudflare.com",
        }
        assert _call(base, "/api/progress", token, {"id": "x"}, good_origin)[0] != 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_modo_tunel_con_host_exacto(mini_repo: Path) -> None:
    """Como lo usa el notebook de Colab: solo el subdominio de ese túnel."""
    srv = make_server(
        mini_repo, port=0, allowed_hosts=("mi-tunel.trycloudflare.com",), password="clave"
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = srv.RequestHandlerClass.state.token  # type: ignore[attr-defined]
    auth = "Basic " + base64.b64encode(b"x:clave").decode()
    try:
        for host in ("mi-tunel.trycloudflare.com", "MI-TUNEL.trycloudflare.com:443"):
            status = _call(
                base, "/api/course", token, headers={"Host": host, "Authorization": auth}
            )
            assert status[0] == 200, host
        otro = {"Host": "otro-tunel.trycloudflare.com", "Authorization": auth}
        assert _call(base, "/api/course", token, headers=otro)[0] == 403
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------- lecciones paso a paso
def _md(text: str) -> dict:
    return {"type": "markdown", "source": text}


def _code(text: str) -> dict:
    return {"type": "code", "source": text, "outputs": []}


def test_notebook_se_parte_en_pasos() -> None:
    cells = [
        _md("# Notebook 01 · Demo\n\n[Colab](x)"),
        _code("# ⚙️ Preparación\nimport subprocess"),
        _md("## Bienvenida 👋\nCómo usar Jupyter"),
        _md("## 1. Sumar\nMira:"),
        _code("print(1 + 1)"),
        _md("Texto que cierra el paso 1.\n\n## ✍️ Tu turno 1\nEscribe doble(n)"),
        _code("def doble(n):\n    pass"),
        _code("assert doble(2) == 4\nprint('ok')"),
        _md("## 🏁 Ahora el ejercicio real\nAbre starter.py"),
        _code("import subprocess"),
    ]
    steps = guided_steps(cells)
    assert [s["title"] for s in steps] == ["Sumar", "Tu turno 1"]
    first, second = steps
    assert [c["type"] for c in first["cells"]] == ["markdown", "code", "markdown"]
    assert first["cells"][2]["source"] == "Texto que cierra el paso 1."
    assert [c.get("check") for c in second["cells"] if c["type"] == "code"] == [False, True]
    assert len({c["key"] for s in steps for c in s["cells"] if c["type"] == "code"}) == 3


def test_celda_corre_despues_de_las_anteriores() -> None:
    ok = run_snippet(["x = 20", "print('callado')"], "print(x + 1)")
    assert ok == {**ok, "ok": True, "output": "21\n", "error": ""}
    fail = run_snippet(["def doble(n):\n    pass"], "y = 1\nassert doble(2) == 4, doble(2)")
    assert not fail["ok"] and fail["error"].startswith("Línea 2: assert doble(2) == 4")
    assert "AssertionError: None" in fail["error"]
    # Un error en una celda anterior no impide correr la actual.
    assert run_snippet(["1 / 0"], "print('sigo')")["output"] == "sigo\n"
    # `await` suelto, como en Jupyter.
    awaited = run_snippet(["import asyncio"], "await asyncio.sleep(0)\nprint('listo')")
    assert awaited["ok"] and awaited["output"] == "listo\n"
    syntax = run_snippet([], "def f(:\n    pass")
    assert not syntax["ok"] and "SyntaxError" in syntax["error"]
    assert "EOFError" in run_snippet([], "input()")["error"]
    slow = run_snippet([], "while True:\n    pass", timeout=1)
    assert slow["timed_out"] and not slow["ok"]


def test_lecciones_del_modulo_00_se_resuelven_paso_a_paso() -> None:
    """Con la solución que muestra cada "Tu turno", todas sus comprobaciones pasan."""
    from course_site.server import notebook_cells

    folder = REPO / "week_00_python_from_zero" / "notebooks"
    if not folder.is_dir():
        pytest.skip("sin módulo 00")
    notebook = folder / "01_primer_programa.ipynb"
    steps = guided_steps(notebook_cells(notebook))
    assert len(steps) >= 4
    prelude: list[str] = []
    for step in steps:
        cells = step["cells"]
        for i, cell in enumerate(cells):
            if cell["type"] != "code":
                continue
            code = cell["source"]
            nxt = cells[i + 1] if i + 1 < len(cells) else None
            if nxt and nxt["type"] == "markdown" and "```python" in nxt["source"]:
                solved = nxt["source"].split("```python\n", 1)[1].split("```", 1)[0]
                if cell["check"] is False and "pass" in code:
                    # sin resolver, la comprobación que sigue falla
                    unsolved = cells[i + 2]["source"]
                    assert not run_snippet([*prelude, code], unsolved)["ok"]
                code = solved
            result = run_snippet(prelude, code)
            if cell["check"]:
                assert result["ok"], (step["title"], result)
            prelude.append(code)


def test_api_de_pasos_corre_y_guarda(server: tuple[str, str, Path]) -> None:
    base, token, repo = server
    status, res = _call(base, "/api/snippet", token, {"prelude": ["a = 2"], "code": "print(a * 3)"})
    assert status == 200 and res["output"] == "6\n"
    assert _call(base, "/api/snippet", token, {"code": 5})[0] == 400
    assert _call(base, "/api/snippet", None, {"code": "print(1)"})[0] == 403
    nb = repo / "week_00_demo" / "notebooks"
    nb.mkdir(exist_ok=True)
    (nb / "01.ipynb").write_text(json.dumps({"cells": []}), encoding="utf-8")
    body = {
        "notebook": "week_00_demo/notebooks/01.ipynb",
        "cells": {"abc": "x = 1"},
        "done": [0, 2],
    }
    status, saved = _call(base, "/api/pasos", token, {**body, "last": 3})
    assert status == 200 and saved == {"cells": {"abc": "x = 1"}, "done": [0, 2], "last": 3}
    status, data = _call(base, "/api/notebook?path=week_00_demo/notebooks/01.ipynb", token)
    assert data["saved"]["cells"] == {"abc": "x = 1"} and data["steps"] == []
    cleared = _call(
        base, "/api/pasos", token, {"notebook": body["notebook"], "cells": {"abc": None}}
    )
    assert cleared[1]["cells"] == {}
    bad = {"notebook": "week_00_demo/README.md", "cells": {}}
    assert _call(base, "/api/pasos", token, bad)[0] == 404
