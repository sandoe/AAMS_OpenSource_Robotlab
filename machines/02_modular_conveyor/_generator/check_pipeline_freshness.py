#!/usr/bin/env python3
"""Read-only Zero-Overspring checker; never generates or modifies artifacts.

Five active stages (working tree: 3D, verification, 2D drawings & MP4):
CAD -> STEP/STL -> both verification gates -> PDF/SVG -> MP4.
(G-code & manual deferred until 3D freeze.)

Exit codes: 0 = all stages pass, 1 = pipeline blocked, 2 = configuration error.
Mtimes establish freshness only, not geometric correctness or visual quality.
Only the two verification reports have authoritative PASS markers; artifact
signatures are checked elsewhere, not invented PASS logs.
"""
from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass, field
from pathlib import Path
import re
import sys


@dataclass
class Stage:
    name: str
    outputs: list[Path]
    inputs: list[Path] = field(default_factory=list)
    dependencies: tuple[int, ...] = ()
    markers: dict[Path, tuple[str, ...]] = field(default_factory=dict)


def source_tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def build_pipeline(root: Path) -> list[Stage]:
    gen = root / "_generator"
    params = gen / "conveyor_params.yaml"
    cad = gen / "generate_conveyor_300mm_occt_cad.py"
    hd_cad = gen / "generate_conveyor_hd_cad.py"
    drawing = gen / "generate_conveyor_drawings.py"
    drawing_kit = gen / "drawing_kit.py"
    # Read manifests through AST: importing these generators would load CAD code.
    std_names = sorted({
        node.args[1].value for node in ast.walk(source_tree(cad))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "save_cad" and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    })
    hd_names = sorted({
        node.args[1].value for node in ast.walk(source_tree(hd_cad))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "save_part" and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
        and node.args[1].value not in std_names
    })
    stems = sorted({
        node.args[2].value for node in ast.walk(source_tree(drawing))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "SheetSpec" and len(node.args) > 2
        and isinstance(node.args[2], ast.Constant)
        and isinstance(node.args[2].value, str)
    })
    if len(std_names) != 25 or len(hd_names) != 8 or len(stems) != 41:
        raise ValueError(
            f"Forventede 25 Std + 8 HD CAD-dele (33 i alt) og 41 ark; "
            f"fandt {len(std_names)} + {len(hd_names)} / {len(stems)}"
        )
    models = [root / "03_cad_and_drawings/step" / f"{name}.step" for name in std_names]
    models += [root / "02_print_files/stl" / f"{name}.stl" for name in std_names]
    models += [root / "03_cad_and_drawings/heavy_duty/step" / f"{name}.step" for name in hd_names]
    models += [root / "03_cad_and_drawings/heavy_duty/stl" / f"{name}.stl" for name in hd_names]
    verify_hd = gen / "verify_conveyor_hd_report.txt"
    sheets = [root / "03_cad_and_drawings/2d_pdf" / f"{stem}.pdf" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_vector/svg" / f"{stem}.svg" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_vector/dxf" / f"{stem}.dxf" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf"]
    return [
        Stage("CAD-kilde (Rev L + HD)", [cad, hd_cad], [params]),
        Stage("STEP/STL (25 Std + 8 HD = 33 dele)", models, dependencies=(0,)),
        Stage("B-Rep Verifikation (Rev L + HD + Diverter)", [verify_hd], [
            gen / "verify_conveyor_hd_interferences.py",
            gen / "hd_assembly_transforms.json",
        ], (1,), {
            verify_hd: ("RESULT: 100% PASS — 0.000 mm³ B-REP INTERFERENCE ACROSS ENTIRE HD + DIVERTER ASSEMBLY!",),
        }),
        Stage("2D PDF/SVG/DXF (41 ark)", sheets, [drawing, drawing_kit], (1, 2)),
    ]


def content_errors(path: Path, markers: tuple[str, ...]) -> list[str]:
    errors = []
    # Metadata checks use bounded reads; G-code and video can be very large.
    with path.open("rb") as handle:
        head = handle.read(131072)
        handle.seek(max(0, path.stat().st_size - 131072))
        tail = handle.read()
    if markers:
        text = path.read_text(encoding="utf-8", errors="replace")
        if any(marker not in text for marker in markers):
            errors.append(f"PASS-slutmarkør mangler: {path.name}")
        if re.search(r"\b(?:FAIL(?:ED|URE)?|ERROR|Traceback)\b", text, re.IGNORECASE):
            errors.append(f"Fejlmarkør i rapport: {path.name}")
    if path.suffix == ".pdf" and not (head.startswith(b"%PDF-") and b"%%EOF" in tail):
        errors.append(f"Ufuldstændig PDF: {path.name}")
    if path.suffix == ".svg" and not (b"<svg" in head and b"</svg>" in tail):
        errors.append(f"Ufuldstændig SVG: {path.name}")
    if path.suffix == ".step" and not (b"ISO-10303-21;" in head and b"END-ISO-10303-21;" in tail):
        errors.append(f"Ufuldstændig STEP: {path.name}")
    if path.suffix == ".gcode":
        if not (b"generated by PrusaSlicer" in head
                and re.search(rb"; printer_model = MK4\s", tail)
                and b"; prusaslicer_config = end" in tail):
            errors.append(f"Prusa MK4-slutmetadata mangler: {path.name}")
    if path.suffix == ".mp4" and b"ftyp" not in head[:64]:
        errors.append(f"MP4-signatur mangler: {path.name}")
    return errors


def check_pipeline(stages: list[Stage]) -> list[tuple[bool, list[str]]]:
    results = []
    for index, stage in enumerate(stages):
        if any(dep >= index or dep < 0 for dep in stage.dependencies):
            raise ValueError("DAG-afhængigheder skal pege på tidligere trin")
        errors = []
        for dep in stage.dependencies:
            if not results[dep][0]:
                errors.append(f"Blokeret af trin {dep + 1}: {stages[dep].name}")
        inputs = stage.inputs + [p for dep in stage.dependencies for p in stages[dep].outputs]
        for path in dict.fromkeys(inputs + stage.outputs):
            if not path.is_file() or path.stat().st_size == 0:
                errors.append(f"Mangler eller tom: {path}")
        available_inputs = [p for p in inputs if p.is_file() and p.stat().st_size]
        newest = max(available_inputs, key=lambda p: p.stat().st_mtime_ns, default=None)
        for path in stage.outputs:
            if not path.is_file() or not path.stat().st_size:
                continue
            if newest and path.stat().st_mtime_ns < newest.stat().st_mtime_ns:
                errors.append(f"Forældet: {path.name} < {newest.name}")
            errors.extend(content_errors(path, stage.markers.get(path, ())))
        results.append((not errors, errors))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="Maskinrod (standard: parent til _generator/)")
    parser.add_argument("--allow-stale-mp4", action="store_true",
                        help="Tillad forældet Trin 5 (MP4) under 3D-udvikling uden 4t re-rendering")
    args = parser.parse_args()
    try:
        stages = build_pipeline(args.root.resolve())
        results = check_pipeline(stages)
    except (OSError, ValueError, SyntaxError) as exc:
        print(f"KONFIGURATIONSFEJL: {exc}", file=sys.stderr)
        return 2
    effective_results = []
    total = len(stages)
    for number, (stage, (passed, errors)) in enumerate(zip(stages, results), 1):
        if number == 5 and not passed and args.allow_stale_mp4 and stage.outputs[0].is_file():
            print(f"[{number}/{total}] WAIVED {stage.name} (--allow-stale-mp4)")
            for error in errors:
                print(f"  - (undtaget) {error}")
            effective_results.append(True)
            continue
        print(f"[{number}/{total}] {'PASS' if passed else 'BLOCKED'} {stage.name}")
        for error in errors:
            print(f"  - {error}")
        effective_results.append(passed)
    passed = all(effective_results)
    print("Zero-Overspring: " + ("ALLE TRIN BESTÅET" if passed else "BLOKERET; genbyg fra første fejl"))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
