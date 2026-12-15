#!/usr/bin/env python3
"""Panel de estado CS-480 para estudiantes (progreso) y autor/Hydrogen (cobertura de generación)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "docs" / "course_manifest.json"


def is_generated_exercise(ex_dir: Path) -> bool:
    test_file = ex_dir / "test_solution.py"
    if not test_file.exists():
        return False
    content = test_file.read_text(encoding="utf-8")
    return "Pendiente de generación por Gemini 4 Hydrogen" not in content


def is_generated_exam(exam_dir: Path) -> bool:
    s1 = exam_dir / "station_1_bug_autopsy.md"
    s3_test = exam_dir / "station_3_code_surgery" / "test_surgery.py"
    if not s1.exists() or not s3_test.exists():
        return False
    return (
        "Pendiente de generación por **Gemini 4 Hydrogen" not in s1.read_text(encoding="utf-8")
        and "Pendiente de generación por Gemini 4 Hydrogen" not in s3_test.read_text(encoding="utf-8")
    )


def is_generated_lecture(lec_dir: Path) -> bool:
    quiz_file = lec_dir / "lightning_quiz.json"
    if not quiz_file.exists():
        return False
    return '"pending_hydrogen_generation"' not in quiz_file.read_text(encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="CS-480 Course Status & Progress Dashboard")
    parser.add_argument("--week", type=str, default=None, help="Filtrar por carpeta de semana (ej. week_01_model_apis)")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    total_lec = 0
    ready_lec = 0
    total_ex = 0
    ready_ex = 0
    total_mp = 0
    ready_mp = 0

    print("=" * 98)
    print(f"  {manifest['course']}")
    print("=" * 98)
    print(f"{'Semana':<30} | {'Clases 20m (OpenMAIC)':<21} | {'Ejercicios':<16} | {'MPs / Mini-Labs':<15}")
    print("-" * 98)

    for w in manifest["weeks"]:
        if args.week and args.week not in w["week_dir"]:
            continue
        w_dir = ROOT / w["week_dir"]
        lec_list = w.get("lectures", [])
        ex_list = w["exercises"]
        mp_list = w["projects"]

        w_ready_lec = sum(1 for lec in lec_list if is_generated_lecture(w_dir / "lectures" / lec["dir"]))
        w_ready_ex = sum(1 for ex in ex_list if is_generated_exercise(w_dir / ex["dir"]))
        w_ready_mp = sum(1 for mp in mp_list if is_generated_exercise(w_dir / mp["dir"]))

        total_lec += len(lec_list)
        ready_lec += w_ready_lec
        total_ex += len(ex_list)
        ready_ex += w_ready_ex
        total_mp += len(mp_list)
        ready_mp += w_ready_mp

        mp_str = f"{w_ready_mp}/{len(mp_list)}" if mp_list else "—"
        print(
            f"{w['week_dir']:<30} | {w_ready_lec:>2}/{len(lec_list):<2} cápsulas       | "
            f"{w_ready_ex:>3}/{len(ex_list):<3} listos   | {mp_str:<15}"
        )

    exams = manifest["exams"]
    ready_exams = sum(1 for e in exams if is_generated_exam(ROOT / "exams" / e["dir"]))

    print("-" * 98)
    print(
        f"CLASES OPENMAIC: {ready_lec}/{total_lec} | "
        f"EJERCICIOS: {ready_ex}/{total_ex} | "
        f"MPs/LABS: {ready_mp}/{total_mp} | "
        f"PRUEBAS: {ready_exams}/{len(exams)}"
    )
    print("=" * 98)


if __name__ == "__main__":
    main()
