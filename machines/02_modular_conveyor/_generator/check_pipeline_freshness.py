#!/usr/bin/env python3
"""Verify Pakke 2 modular conveyor build pipeline freshness without modifying outputs.

Reads CAD, 3MF, verifier, 2D drawing, Blender Cycles render, Web 3D STL sync, and
LaTeX manifests to check that every stage exists, is non-empty, passes format/marker/
SHA-256 signatures, and is at least as new as its upstream sources and dependencies.
"""
from __future__ import annotations

import argparse
import ast
from collections.abc import Callable
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import zipfile


@dataclass
class Stage:
    name: str
    outputs: list[Path]
    inputs: list[Path] = field(default_factory=list)
    dependencies: tuple[int, ...] = ()
    gate_dependencies: tuple[int, ...] = ()
    markers: dict[Path, tuple[str, ...]] = field(default_factory=dict)
    extra_check: Callable[[], list[str]] | None = None


def source_tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_page_count(pdf_path: Path) -> int:
    try:
        res = subprocess.run(
            ["pdfinfo", str(pdf_path)],
            check=True,
            capture_output=True,
            text=True,
        )
        for line in res.stdout.splitlines():
            if line.startswith("Pages:"):
                return int(line.split(":", 1)[1].strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    raw = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", raw))


def build_pipeline(root: Path) -> list[Stage]:
    repo_root = root.parent.parent
    gen = root / "_generator"
    params = gen / "conveyor_params.yaml"
    cad = gen / "generate_conveyor_300mm_occt_cad.py"
    hd_cad = gen / "generate_conveyor_hd_cad.py"
    hd_transforms = gen / "hd_assembly_transforms.json"
    plate_gen = gen / "generate_conveyor_3mf_plates.py"
    drawing = gen / "generate_conveyor_drawings.py"
    drawing_kit = gen / "drawing_kit.py"
    ikea_gen = gen / "generate_ikea_step_illustrations.py"
    cycles_gen = gen / "render_conveyor_hd_cycles.py"
    calc_py = root / "04_calculations" / "calc_strength.py"
    values_tex = root / "04_calculations" / "values.tex"
    calc_tex = root / "04_calculations" / "styrkeberegning.tex"
    calc_pdf = root / "04_calculations" / "styrkeberegning.pdf"
    guide_tex = root / "05_assembly_guide" / "samleguide.tex"
    guide_pdf = root / "05_assembly_guide" / "samleguide.pdf"
    hd_guide_tex = root / "05_assembly_guide" / "samleguide_heavy_duty.tex"
    hd_guide_pdf = root / "05_assembly_guide" / "samleguide_heavy_duty.pdf"

    ikea_dir = root / "05_assembly_guide" / "images" / "ikea_steps"
    ikea_imgs = sorted(ikea_dir.glob("ikea_step_*.png"))
    ikea_hd_imgs = sorted(ikea_dir.glob("ikea_hd_step_*.png"))
    if len(ikea_imgs) != 10 or len(ikea_hd_imgs) != 12:
        raise ValueError(
            f"Forventede 10 Std + 12 HD IKEA-paneler; fandt {len(ikea_imgs)} + {len(ikea_hd_imgs)}"
        )

    # Read manifests through AST: importing these generators would load CAD code.
    std_names = sorted({
        node.args[1].value for node in ast.walk(source_tree(cad))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "save_cad" and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    })
    hd_all_saved = sorted({
        node.args[1].value for node in ast.walk(source_tree(hd_cad))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "save_part" and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    })
    hd_names = [n for n in hd_all_saved if n not in std_names]
    stems = sorted({
        node.args[2].value for node in ast.walk(source_tree(drawing))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "SheetSpec" and len(node.args) > 2
        and isinstance(node.args[2], ast.Constant)
        and isinstance(node.args[2].value, str)
    })

    required_hd_parts = {
        "CONV_HD_01_Geared_Motor_Housing",
        "CONV_HD_02_Pinion_17T",
        "CONV_HD_03_Bull_Gear_51T",
        "CONV_HD_04_Heavy_Chain_Link",
        "CONV_HD_05_Full_Slide_Bed",
        "CONV_HD_06_Gearbox_Cover",
    }
    required_hd_sheets = {
        "AAMS-CONV-HD-01_Geared_Motor_Housing",
        "AAMS-CONV-HD-02_Pinion_17T",
        "AAMS-CONV-HD-03_Bull_Gear_51T",
        "AAMS-CONV-HD-06_Gearbox_Cover",
    }
    if len(std_names) != 25 or len(hd_names) != 9 or len(stems) != 42:
        raise ValueError(
            f"Forventede 25 Std + 9 HD CAD-dele (34 unikke) og 42 ark; "
            f"fandt {len(std_names)} + {len(hd_names)} / {len(stems)}"
        )
    if not required_hd_parts.issubset(hd_names):
        raise ValueError(f"Manglende påkrævede HD-dele i hd_cad: {sorted(required_hd_parts - set(hd_names))}")
    if not required_hd_sheets.issubset(stems):
        raise ValueError(f"Manglende påkrævede HD A3-ark i drawing: {sorted(required_hd_sheets - set(stems))}")

    std_models = [root / "03_cad_and_drawings/step" / f"{name}.step" for name in std_names]
    std_models += [root / "02_print_files/stl" / f"{name}.stl" for name in std_names]
    hd_models = [root / "03_cad_and_drawings/heavy_duty/step" / f"{name}.step" for name in hd_all_saved]
    hd_models += [root / "03_cad_and_drawings/heavy_duty/stl" / f"{name}.stl" for name in hd_all_saved]
    hd_models += [hd_transforms]

    opt_stls = sorted((root / "02_print_files/stl/optional_addons").glob("CONV_OPT_*.stl"))
    plate_names = [
        "Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf",
        "Pakke2_Plade1A_Ramme_Venstre_og_Strammere.3mf",
        "Pakke2_Plade1B_Stoetteben_2x_PETG.3mf",
        "Pakke2_Plade2_Ramme_Hoejre_Drivlinje_og_Sliske.3mf",
        "Pakke2_Plade3A_Gantry_og_Tvaerstivere_PETG.3mf",
        "Pakke2_Plade3B_Elektronikboks_og_Laag_PETG.3mf",
        "Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf",
        "Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf",
        "Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf",
        "Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf",
        "Pakke2_Opt_Plade_Sensorbeslag_OPT01-04.3mf",
        "Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf",
        "Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf",
        "Pakke2_HeavyDuty_Plade3A_24x_HD_Kaedeled_PETG.3mf",
        "Pakke2_HeavyDuty_Plade3B_22x_HD_Kaedeled_PETG.3mf",
        "Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf",
    ]
    plates = [
        root / "02_print_files" / slicer / pname
        for slicer in ("bambu_orca", "prusa", "creality_generic")
        for pname in plate_names
    ]

    verify_std = gen / "verify_conveyor_report.txt"
    verify_hd = gen / "verify_conveyor_hd_report.txt"
    audit_59 = gen / "audit_all_59_fasteners_report.txt"

    sheets = [root / "03_cad_and_drawings/2d_pdf" / f"{stem}.pdf" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_pdf" / f"{stem}.png" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_vector/svg" / f"{stem}.svg" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_vector/dxf" / f"{stem}.dxf" for stem in stems]
    sheets += [root / "03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf"]

    web_renders = [
        repo_root / "web/public/renders/conveyor_hd_base.png",
        repo_root / "web/public/renders/conveyor_hd_diverter.png",
        repo_root / "web/public/renders/conveyor_diverter.png",
    ]
    guide_hd_renders = [
        root / "05_assembly_guide/images/conveyor_hd_base.png",
        root / "05_assembly_guide/images/conveyor_hd_hero.png",
        root / "05_assembly_guide/images/conveyor_diverter.png",
        root / "05_assembly_guide/images/conveyor_hd_exploded_overview.png",
        root / "05_assembly_guide/images/conveyor_hd_all_stls_knolling.png",
    ]

    def verify_web_stl_sha256() -> list[str]:
        errs: list[str] = []
        web_stl_dir = repo_root / "web/public/models/conveyor"
        if not web_stl_dir.is_dir():
            return [f"Mangler web STL-mappe: {web_stl_dir}"]
        web_stls = sorted(web_stl_dir.glob("*.stl"))
        if len(web_stls) != 34:
            errs.append(f"Forventede 34 STL-filer i web/public/models/conveyor/, fandt {len(web_stls)}")
        for stale_dir in (
            root / "03_cad_and_drawings/heavy_duty/step",
            root / "03_cad_and_drawings/heavy_duty/stl",
            web_stl_dir,
        ):
            for pat in ("*18T*", "*54T*"):
                for sp in stale_dir.glob(pat):
                    errs.append(f"Forældet 18T/54T fil fundet: {sp}")
        for w_stl in web_stls:
            candidates = [
                root / "03_cad_and_drawings/heavy_duty/stl" / w_stl.name,
                root / "02_print_files/stl" / w_stl.name,
                root / "02_print_files/stl/optional_addons" / w_stl.name,
            ]
            canon = next((c for c in candidates if c.is_file()), None)
            if canon is None:
                errs.append(f"Ukendt/forældet STL i web/public/models/conveyor/: {w_stl.name}")
                continue
            if sha256_file(w_stl) != sha256_file(canon):
                errs.append(f"SHA-256 afvigelse for {w_stl.name} mod {canon.relative_to(root)}")
        return errs

    def verify_diverter_profile() -> list[str]:
        profile = gen / "diverter_petg_prusaslicer.ini"
        if not profile.is_file():
            return ["Mangler komplet diverter PETG-profil"]
        expected = "".join(
            "; " + line + "\n" for line in profile.read_text().splitlines()
            if line and not line.startswith("#")
        )
        errors = []
        for plate in plates:
            if "MG996R_Diverter" not in plate.name:
                continue
            try:
                with zipfile.ZipFile(plate) as archive:
                    actual = archive.read("Metadata/Slic3r_PE.config").decode()
                if actual != expected:
                    errors.append(f"Forældet diverterprofil: {plate}")
            except (OSError, KeyError, zipfile.BadZipFile, UnicodeError) as exc:
                errors.append(f"Ugyldig diverterprofil: {plate}: {exc}")
        return errors

    def verify_hd_guide_pages() -> list[str]:
        errs: list[str] = []
        if hd_guide_pdf.is_file():
            if hd_guide_pdf.stat().st_size <= 50_000:
                errs.append(f"samleguide_heavy_duty.pdf er for lille ({hd_guide_pdf.stat().st_size} B)")
            pages = pdf_page_count(hd_guide_pdf)
            if pages < 19:
                errs.append(f"samleguide_heavy_duty.pdf har kun {pages} sider (kræver >= 19)")
        return errs

    return [
        Stage("Basis STEP/STL (25 Std dele)", std_models, [params, cad]),
        Stage("Heavy-Duty & Diverter STEP/STL (9 HD dele + SSOT)", hd_models, [params, hd_cad]),
        Stage("Std & Fastener B-Rep Verifikation (5 Gates + 59 Skruer)", [verify_std, audit_59], [
            gen / "verify_conveyor_interferences.py",
            gen / "audit_all_59_fasteners.py",
            root / "01_bom" / "bom_priser_dkk.csv",
            root / "README.md",
        ], (0,), (), {
            verify_std: ("RESULTAT: ALLE 5 GATES (REV L1 — Rigtig COTS-elektronik, 4x608ZZ, Ø20 Idler-Skiver, 45mm Stifter & -1.0..+2.5mm) BESTÅET MED 0 FEJL!",),
            audit_59: ("ALL 17 FASTENER GROUPS & ALL 59 INSTALLED SCREWS PASSED WITH ZERO INTERFERENCE, ZERO BOTTOM-OUT & BOM/README SYNC!",),
        }),
        Stage("HD + Diverter B-Rep & Gate 4 Positiv-Funktionsport", [verify_hd], [
            gen / "verify_conveyor_hd_interferences.py",
            gen / "verify_conveyor_interferences.py",
            hd_transforms,
        ], (0, 1), (), {
            verify_hd: (
                "GATES 1, 2, 2B, 2C, 3 & 4 POSITIVE MECHANICAL FUNCTION AUDIT: 100% PASS!",
                "RESULT: 100% PASS — 0.000 mm³ B-REP INTERFERENCE ACROSS ENTIRE HD + DIVERTER ASSEMBLY!",
            ),
        }),
        Stage(".3MF Byggeplader (16 plader x 3 slicere = 48 filer)", plates, [plate_gen, hd_cad] + opt_stls, (0, 1), extra_check=verify_diverter_profile),
        Stage("2D PDF/PNG/SVG/DXF (42 ark + Kompendium)", sheets, [drawing, drawing_kit, hd_transforms], (0, 1), (2, 3)),
        Stage("IKEA B-Rep HLR Trin-Paneler (10 Std + 12 HD = 22 PNG)", ikea_imgs + ikea_hd_imgs, [ikea_gen, hd_transforms], (0, 1)),
        Stage("Blender Cycles HD Renders (8 PNG) & Web 34-STL SHA-256 Sync", web_renders + guide_hd_renders, [cycles_gen, hd_transforms], (0, 1), (2, 3), extra_check=verify_web_stl_sha256),
        Stage("Styrkeberegning PDF (SSOT)", [calc_pdf], [params, calc_py, values_tex, calc_tex]),
        Stage("Samleguide Standard PDF (17 sider)", [guide_pdf], [guide_tex, root / "05_assembly_guide/images/conveyor_hd_hero.png"] + ikea_imgs, (6, 7)),
        Stage("Samleguide Heavy-Duty 3:1 PDF (>=19 sider)", [hd_guide_pdf], [hd_guide_tex] + ikea_hd_imgs + guide_hd_renders + web_renders, (6, 7), extra_check=verify_hd_guide_pages),
    ]


def content_errors(path: Path, markers: tuple[str, ...]) -> list[str]:
    errors = []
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
    if path.suffix == ".png" and not head.startswith(b"\x89PNG\r\n\x1a\n"):
        errors.append(f"Ugyldig PNG-signatur: {path.name}")
    if path.suffix == ".svg" and not (b"<svg" in head and b"</svg>" in tail):
        errors.append(f"Ufuldstændig SVG: {path.name}")
    if path.suffix == ".step" and not (b"ISO-10303-21;" in head and b"END-ISO-10303-21;" in tail):
        errors.append(f"Ufuldstændig STEP: {path.name}")
    if path.suffix == ".3mf" and not head.startswith(b"PK"):
        errors.append(f"Ugyldig ZIP/3MF-signatur: {path.name}")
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
        if any(dep >= index or dep < 0 for dep in stage.dependencies + stage.gate_dependencies):
            raise ValueError("DAG-afhængigheder skal pege på tidligere trin")
        errors = []
        for dep in dict.fromkeys(stage.dependencies + stage.gate_dependencies):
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
        if stage.extra_check is not None:
            errors.extend(stage.extra_check())
        results.append((not errors, errors))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="Maskinrod (standard: parent til _generator/)")
    parser.add_argument("--allow-stale-mp4", action="store_true",
                        help="Kompatibilitetsflag (uden effekt efter Rev L1)")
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
        print(f"[{number}/{total}] {'PASS' if passed else 'BLOCKED'} {stage.name}")
        for error in errors:
            print(f"  - {error}")
        effective_results.append(passed)
    passed = all(effective_results)
    print("Zero-Overspring: " + ("ALLE TRIN BESTÅET" if passed else "BLOKERET; genbyg fra første fejl"))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
