"""Catálogo del curso: arma módulos, lecciones y pasos a partir del repo.

La fuente de verdad es `docs/course_manifest.json` más lo que existe en disco.
Cada lección es una cápsula (clase + video + quiz) seguida de sus laboratorios
conectados; los ejercicios que ninguna cápsula nombra quedan en una lección final
de práctica para que no se pierda ninguno.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MANIFEST = Path("docs") / "course_manifest.json"
READINGS_README = Path("readings") / "README.md"
VIDEO_LINKS = Path("course_site") / "video_links.json"


@dataclass
class Step:
    """Una pantalla del curso: una clase o un ejercicio con pruebas."""

    id: str
    kind: str  # "lecture" | "exercise" | "exam_station"
    title: str
    path: str  # carpeta relativa al repo
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "path": self.path,
            **self.meta,
        }


@dataclass
class Lesson:
    id: str
    title: str
    steps: list[Step]

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "steps": [s.to_dict() for s in self.steps]}


@dataclass
class Module:
    id: str
    kind: str  # "week" | "exam"
    title: str
    path: str
    lessons: list[Lesson]
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "path": self.path,
            "lessons": [lesson.to_dict() for lesson in self.lessons],
            **self.meta,
        }


def _readme_title(folder: Path) -> str | None:
    """Primer encabezado H1 del README, sin backticks ni el id entre paréntesis."""
    readme = folder / "README.md"
    if not readme.is_file():
        return None
    for line in readme.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            title = re.sub(r"\s*\(`[^`]+`\)\s*$", "", title)
            title = re.sub(r"^`[^`]+`\s*[—-]\s*", "", title)
            return title.replace("`", "").strip()
    return None


def expand_connected_labs(text: str, ordered_dirs: list[str]) -> list[str]:
    """Convierte 'py0_01 .. py0_03, mp00' en las carpetas reales, en orden.

    >>> expand_connected_labs("a_1 .. a_3, mp0", ["a_1_x", "a_2_y", "a_3_z", "mp0_w"])
    ['a_1_x', 'a_2_y', 'a_3_z', 'mp0_w']
    """

    def find(token: str) -> int | None:
        for i, d in enumerate(ordered_dirs):
            if d == token or d.startswith(token + "_"):
                return i
        return None

    result: list[str] = []
    for chunk in text.split(","):
        chunk = chunk.strip().strip("`")
        if not chunk:
            continue
        if ".." in chunk:
            start_tok, end_tok = (p.strip().strip("`") for p in chunk.split("..", 1))
            a, b = find(start_tok), find(end_tok)
            if a is not None and b is not None:
                for d in ordered_dirs[min(a, b) : max(a, b) + 1]:
                    if d not in result:
                        result.append(d)
            continue
        for token in re.findall(r"[A-Za-z0-9_]+", chunk):
            i = find(token)
            if i is not None and ordered_dirs[i] not in result:
                result.append(ordered_dirs[i])
    return result


def parse_readings(repo: Path) -> dict[str, list[dict[str, str]]]:
    """Lecturas por semana, leídas de la tabla de `readings/README.md`."""
    readme = repo / READINGS_README
    by_week: dict[str, list[dict[str, str]]] = {}
    if not readme.is_file():
        return by_week
    for line in readme.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or ".pdf" not in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        link = re.search(r"\]\(\./([^)]+\.pdf)\)", cells[1])
        if not link:
            continue
        rel = f"readings/{link.group(1)}"
        if not (repo / rel).is_file():
            continue
        title_m = re.search(r"\*\*(.+?)\*\*", cells[2])
        authors_m = re.search(r"\*\((.+?)\)\*", cells[2])
        item = {
            "path": rel,
            "title": title_m.group(1) if title_m else Path(rel).stem,
            "authors": authors_m.group(1) if authors_m else "",
            "linked": cells[4].replace("`", "") if len(cells) > 4 else "",
            "kind": "Obligatoria" if "/mandatory/" in rel else "Complementaria",
        }
        for week in re.findall(r"week_[0-9a-z_]+", cells[3]):
            by_week.setdefault(week, []).append(item)
    return by_week


def _module_rank(week_dir: str) -> tuple[int, str]:
    m = re.match(r"week_(\d+)([a-z]?)", week_dir)
    if not m:
        return (999, week_dir)
    return (int(m.group(1)), m.group(2))


def exam_after_week(after: str, week_dirs: list[str]) -> str | None:
    """'Módulos 0A + 0B' -> week_00b...; 'Semanas 14 a 18' -> week_18...."""
    wanted: list[tuple[int, str]] = []
    for letter in re.findall(r"\b0([A-Ca-c])\b", after):
        wanted.append((0, letter.lower()))
    for num in re.findall(r"\b(\d{1,2})\b", after):
        if num != "0":
            wanted.append((int(num), ""))
    if not wanted:
        return None
    target = max(wanted)
    candidates = [w for w in week_dirs if _module_rank(w) == target]
    return candidates[0] if candidates else None


def load_video_links(repo: Path) -> dict[str, str]:
    path = repo / VIDEO_LINKS
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    links = data.get("videos", {}) if isinstance(data, dict) else {}
    return {
        str(k): str(v) for k, v in links.items() if isinstance(v, str) and v.startswith("https://")
    }


_NB_ROW = re.compile(
    r"\|\s*\[(?P<title>[^\]]+)\]\(\./(?P<file>[^)\s]+\.ipynb)\)\s*\|"
    r"(?:\s*\[`?(?P<exercise>[^`\]]+)`?\]\(\.\./[^)]*\)\s*\|)?"
    r"(?:\s*\[[^\]]*\]\((?P<colab>https://colab\.research\.google\.com/[^)\s]+)\))?"
)


def parse_notebooks(repo: Path, week_dir: str) -> list[dict[str, str]]:
    """Notebooks del módulo con su título y el ejercicio que practican.

    Lee la tabla de ``notebooks/README.md`` cuando existe; los ``.ipynb`` que no
    aparezcan ahí se agregan con su nombre de archivo como título.
    """
    nb_dir = repo / week_dir / "notebooks"
    if not nb_dir.is_dir():
        return []
    files = {p.name for p in nb_dir.glob("*.ipynb")}
    found: dict[str, dict[str, str]] = {}
    readme = nb_dir / "README.md"
    if readme.is_file():
        for m in _NB_ROW.finditer(readme.read_text(encoding="utf-8")):
            name = m.group("file")
            if name not in files or name in found:
                continue
            found[name] = {
                "path": f"{week_dir}/notebooks/{name}",
                "title": m.group("title").strip(),
                "exercise": (m.group("exercise") or "").strip(),
                "colab": m.group("colab") or "",
            }
    for name in sorted(files - found.keys()):
        found[name] = {
            "path": f"{week_dir}/notebooks/{name}",
            "title": name,
            "exercise": "",
            "colab": "",
        }
    return sorted(found.values(), key=lambda nb: nb["path"])


def build_catalog(repo: Path) -> dict[str, Any]:
    """Estructura completa del curso lista para servir como JSON."""
    manifest = json.loads((repo / MANIFEST).read_text(encoding="utf-8"))
    readings = parse_readings(repo)
    modules: list[Module] = []

    for week in manifest["weeks"]:
        week_dir: str = week["week_dir"]
        week_path = repo / week_dir
        if not week_path.is_dir():
            continue
        items: list[dict[str, Any]] = list(week.get("exercises", []))
        for project in week.get("projects", []):
            items.append({**project, "kind": "project", "mode": "project"})
        ordered = [it["dir"] for it in items if (week_path / it["dir"] / "starter.py").is_file()]
        by_dir = {it["dir"]: it for it in items}

        def exercise_step(d: str, week_dir: str = week_dir, by_dir: dict = by_dir) -> Step:
            it = by_dir[d]
            title = it.get("title") or d
            if title == d or title == it.get("id"):
                title = _readme_title(repo / week_dir / d) or d
            return Step(
                id=f"{week_dir}/{d}",
                kind="exercise",
                title=title,
                path=f"{week_dir}/{d}",
                meta={
                    "short": d,
                    "mode": it.get("mode", ""),
                    "difficulty": it.get("difficulty", ""),
                    "stack": it.get("stack", ""),
                    "description": it.get("description", ""),
                    "live": bool(it.get("live", False)),
                    "project": it.get("kind") == "project" or d.startswith(("mp", "minilab")),
                },
            )

        lessons: list[Lesson] = []
        used: set[str] = set()
        for n, lecture in enumerate(week.get("lectures", []), start=1):
            session_dir = f"{week_dir}/lectures/{lecture['dir']}"
            if not (repo / session_dir).is_dir():
                continue
            steps = [
                Step(
                    id=session_dir,
                    kind="lecture",
                    title=lecture.get("title", lecture["dir"]),
                    path=session_dir,
                    meta={"slug": lecture["dir"], "session_number": n},
                )
            ]
            for d in expand_connected_labs(lecture.get("connected_labs", ""), ordered):
                if d in used:
                    continue
                used.add(d)
                steps.append(exercise_step(d))
            lessons.append(
                Lesson(id=session_dir, title=lecture.get("title", lecture["dir"]), steps=steps)
            )

        leftovers = [d for d in ordered if d not in used]
        if leftovers:
            lessons.append(
                Lesson(
                    id=f"{week_dir}/practica",
                    title="Práctica adicional del módulo",
                    steps=[exercise_step(d) for d in leftovers],
                )
            )

        notebooks = parse_notebooks(repo, week_dir)
        nb_by_exercise = {nb["exercise"]: nb for nb in notebooks if nb.get("exercise")}
        for lesson in lessons:
            for step in lesson.steps:
                short = step.meta.get("short")
                if step.kind == "exercise" and short in nb_by_exercise:
                    nb = nb_by_exercise[short]
                    step.meta["notebook"] = {"path": nb["path"], "title": nb["title"]}
        guides = sorted(
            f"{week_dir}/{p.name}" for p in week_path.glob("*.md") if p.name != "README.md"
        )
        modules.append(
            Module(
                id=week_dir,
                kind="week",
                title=week.get("title", week_dir),
                path=week_dir,
                lessons=lessons,
                meta={
                    "readings": readings.get(week_dir, []),
                    "notebooks": notebooks,
                    "guides": guides,
                },
            )
        )

    # Pruebas quincenales: se insertan justo después del módulo que cierran.
    week_ids = [m.id for m in modules]
    for exam in manifest.get("exams", []):
        exam_dir = f"exams/{exam['dir']}"
        exam_path = repo / exam_dir
        if not exam_path.is_dir():
            continue
        stations: list[Step] = []
        for station in sorted(exam_path.glob("station_*")):
            if station.is_file() and station.suffix == ".md":
                stations.append(
                    Step(
                        id=f"{exam_dir}/{station.stem}",
                        kind="exam_station",
                        title=_station_title(station),
                        path=f"{exam_dir}/{station.name}",
                    )
                )
            elif station.is_dir() and (station / "starter.py").is_file():
                stations.append(
                    Step(
                        id=f"{exam_dir}/{station.name}",
                        kind="exercise",
                        title=_readme_title(station) or station.name,
                        path=f"{exam_dir}/{station.name}",
                        meta={
                            "short": station.name,
                            "mode": "exam",
                            "difficulty": "",
                            "exam": True,
                        },
                    )
                )
        module = Module(
            id=exam_dir,
            kind="exam",
            title=exam.get("title", exam["dir"]),
            path=exam_dir,
            lessons=[Lesson(id=exam_dir, title="Estaciones (15 min c/u)", steps=stations)],
            meta={
                "after": exam.get("after", ""),
                "focus": exam.get("focus", ""),
                "notes": f"{exam_dir}/solution_notes.md",
            },
        )
        anchor = exam_after_week(exam.get("after", ""), week_ids)
        if anchor and anchor in [m.id for m in modules]:
            idx = [m.id for m in modules].index(anchor) + 1
            while idx < len(modules) and modules[idx].kind == "exam":
                idx += 1
            modules.insert(idx, module)
        else:
            modules.append(module)

    total_steps = sum(len(lesson.steps) for m in modules for lesson in m.lessons)
    return {
        "course": manifest.get("course", "CS-480"),
        "modules": [m.to_dict() for m in modules],
        "totals": {
            "modules": sum(1 for m in modules if m.kind == "week"),
            "exams": sum(1 for m in modules if m.kind == "exam"),
            "lectures": sum(
                1 for m in modules for le in m.lessons for s in le.steps if s.kind == "lecture"
            ),
            "exercises": sum(
                1 for m in modules for le in m.lessons for s in le.steps if s.kind == "exercise"
            ),
            "steps": total_steps,
        },
    }


def _station_title(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].replace("`", "").strip()
    return path.stem


def step_index(catalog: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """id de paso -> paso, para validar todo lo que llega por la API."""
    index: dict[str, dict[str, Any]] = {}
    for module in catalog["modules"]:
        for lesson in module["lessons"]:
            for step in lesson["steps"]:
                index[step["id"]] = {**step, "module": module["id"]}
    return index
