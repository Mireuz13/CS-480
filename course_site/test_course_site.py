"""Pruebas del sitio local: catálogo, corredor de pytest y servidor."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from course_site.catalog import build_catalog, exam_after_week, expand_connected_labs, step_index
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
