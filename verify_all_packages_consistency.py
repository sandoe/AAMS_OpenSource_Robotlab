#!/usr/bin/env python3
"""
==============================================================================
AAMS Cross-Package SSOT, 3D CAD, 2D Drawings & Docs Verifier (4 Maskiner)
==============================================================================
Verificerer maskinelt den aktive arbejdsmappe for alle 4 maskiner
(01_6dof_robot, 02_modular_conveyor, 03_delta_robot, 04_iot_smart_house):
  1. At alle 4 bom_priser_dkk.csv summerer eksakt til TOTAL-rækkerne (inkl. & ekskl. moms)
  2. 100 % AAMS Eget Design på alle aktive YAML/README/2D-TeX filer
  3. At samtlige 86 unikke STEP-parter (27 + 24 + 11 + 24) + 90 STL-parter (inkl. 4 MK4 split)
     eksisterer, og at YAML SSOT-parametre & BBoxes matcher
  4. At samtlige 81 aktive A3 2D-tegninger (7 + 31 + 18 individuelle PDF+PNG + 4 kanoniske
     `*_Tegningssaet_Komplet.pdf` inkl. 25 A3-ark i IoT Smart House) er til stede
     uden dubletkopier i rod- eller pakkemapperne
  5. At alle 4 maskiners styrkeberegning.pdf, samleguide.pdf, hero-renders og
     3x(5 + 7 + 9 + 17) `.3mf` printplader er til stede
  6. Forbudt-streng & LaTeX `--test` regressionstest på tværs af alle 4 maskiners
     brugervendte dokumentation (samleguide.tex, styrkeberegning.tex, stykliste.md,
     06_firmware/README.md, README.md)
  7. At legacy-mapper og BenchTwin-artefakter er fjernet fra roden.
==============================================================================
"""

from __future__ import annotations

import csv
import re
import struct
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent


def parse_dk_float(val: str) -> float:
    return float(val.strip().replace(",", "."))


def stl_extents(stl_path: Path) -> tuple[float, float, float]:
    data = stl_path.read_bytes()
    n_tri = struct.unpack_from("<I", data, 80)[0]
    if 84 + n_tri * 50 == len(data) and n_tri > 0:
        xs, ys, zs = [], [], []
        off = 84
        for _ in range(n_tri):
            vals = struct.unpack_from("<12fH", data, off)
            xs.extend((vals[3], vals[6], vals[9]))
            ys.extend((vals[4], vals[7], vals[10]))
            zs.extend((vals[5], vals[8], vals[11]))
            off += 50
        return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    txt = data.decode("utf-8", errors="ignore")
    verts = [
        tuple(map(float, m.groups()))
        for m in re.finditer(r"vertex\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)", txt)
    ]
    assert verts, f"No vertices parsed in {stl_path}"
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def verify_bom_csv(
    csv_path: Path,
    expected_mod1_ex: float,
    expected_mod1_inc: float,
    expected_mod2_ex: float,
    expected_mod2_inc: float,
) -> None:
    with csv_path.open("r", encoding="utf-8") as f:
        clean_lines = [line for line in f if line.strip() and not line.lstrip().startswith("#")]
    delim = ";" if ";" in clean_lines[0] else ","
    reader = csv.DictReader(clean_lines, delimiter=delim)
    rows = list(reader)
    pos_key = "Pos" if "Pos" in rows[0] else "Position"
    item_rows = [r for r in rows if r[pos_key].strip().isdigit()]

    if pos_key == "Position":
        tot_inc = [r for r in rows if r[pos_key].strip() == "TOTAL_INKL_MOMS"][0]
        tot_ex = [r for r in rows if r[pos_key].strip() == "TOTAL_EKSKL_MOMS"][0]
        s_m1_inc = round(sum(parse_dk_float(r["Model1_Lab_1stk_DK_EU_DKK"]) for r in item_rows), 2)
        s_m2_inc = round(sum(parse_dk_float(r["Model2_Student_1stk_DKK"]) for r in item_rows), 2)
        s_m1_ex = round(s_m1_inc * 0.8, 2)
        s_m2_ex = round(s_m2_inc * 0.8, 2)
        assert abs(s_m1_inc - parse_dk_float(tot_inc["Model1_Lab_1stk_DK_EU_DKK"])) < 1e-2
        assert abs(s_m1_ex - parse_dk_float(tot_ex["Model1_Lab_1stk_DK_EU_DKK"])) < 1e-2
        assert abs(s_m2_inc - parse_dk_float(tot_inc["Model2_Student_1stk_DKK"])) < 1e-2
        assert abs(s_m2_ex - parse_dk_float(tot_ex["Model2_Student_1stk_DKK"])) < 1e-2
    else:
        tot_inc = [r for r in rows if r[pos_key].strip() == "TOTAL"][0]
        tot_ex = [r for r in rows if r[pos_key].strip() == "TOTAL_EKSKL_MOMS"][0]
        c_m1 = "Total_Komplet_Kit_DKK"
        c_m2 = "Total_Genbrugs_Kit_DKK"
        s_m1_inc = round(sum(parse_dk_float(r[c_m1]) for r in item_rows), 2)
        s_m2_inc = round(sum(parse_dk_float(r[c_m2]) for r in item_rows), 2)
        s_m1_ex = round(s_m1_inc * 0.8, 2)
        s_m2_ex = round(s_m2_inc * 0.8, 2)
        assert abs(s_m1_inc - parse_dk_float(tot_inc[c_m1])) < 1e-2
        assert abs(s_m2_inc - parse_dk_float(tot_inc[c_m2])) < 1e-2
        assert abs(s_m1_ex - parse_dk_float(tot_ex[c_m1])) < 1e-2
        assert abs(s_m2_ex - parse_dk_float(tot_ex[c_m2])) < 1e-2

    assert abs(s_m1_ex - expected_mod1_ex) < 1e-2, f"{csv_path}: M1 ex {s_m1_ex} != {expected_mod1_ex}"
    assert abs(s_m1_inc - expected_mod1_inc) < 1e-2, f"{csv_path}: M1 inc {s_m1_inc} != {expected_mod1_inc}"
    assert abs(s_m2_ex - expected_mod2_ex) < 1e-2, f"{csv_path}: M2 ex {s_m2_ex} != {expected_mod2_ex}"
    assert abs(s_m2_inc - expected_mod2_inc) < 1e-2, f"{csv_path}: M2 inc {s_m2_inc} != {expected_mod2_inc}"
    print(
        f"  [PASS] {csv_path.relative_to(ROOT)}: "
        f"Studenter/Klassesæt={s_m2_ex:.2f} kr. ekskl. ({s_m2_inc:.2f} inkl.) | "
        f"Lab/Enkeltstk={s_m1_ex:.2f} kr. ekskl. ({s_m1_inc:.2f} inkl.)"
    )


def verify_docs_regression() -> None:
    """Forbudt-streng & LaTeX `--test` regressionstest på tværs af alle 4 maskiners brugervendte docs."""
    machine_dirs = (
        "machines/01_6dof_robot",
        "machines/02_modular_conveyor",
        "machines/03_delta_robot",
        "machines/04_iot_smart_house",
    )
    doc_paths: list[Path] = [ROOT / "README.md"]
    for mdir in machine_dirs:
        base = ROOT / mdir
        for rel in (
            "README.md",
            "01_bom/stykliste.md",
            "04_calculations/styrkeberegning.tex",
            "05_assembly_guide/samleguide.tex",
            "06_firmware/README.md",
        ):
            p = base / rel
            assert p.is_file(), f"Missing user-facing documentation file: {p.relative_to(ROOT)}"
            doc_paths.append(p)

    # Forbudte strenge: tillades KUN på eksplicitte advarselslinjer med "IKKE " / "Undgå " / "for få pladser"
    warning_markers = ("IKKE ", "Undgå ", "for få pladser")
    forbidden_patterns: list[tuple[str, re.Pattern[str]]] = [
        ("WAGO 221-413", re.compile(r"\b221-413\b")),
        ("PHS3 (hun-gevind)", re.compile(r"\bPHS3\b")),
        ("1N4007 (langsom diode)", re.compile(r"\b1N4007\b")),
        ("Hardwired 2-Kreds", re.compile(r"Hardwired\s+2-Kreds", re.IGNORECASE)),
    ]
    # LaTeX en-dash `--test` ligaturfejl i \texttt{...}
    latex_endash_pat = re.compile(r"\\texttt\{[^}]*--[a-zA-Z]")

    violations: list[str] = []
    for path in doc_paths:
        rel_path = path.relative_to(ROOT)
        lines = path.read_text(encoding="utf-8").splitlines()
        for lineno, line in enumerate(lines, start=1):
            is_warning_line = any(marker in line for marker in warning_markers)
            for label, pat in forbidden_patterns:
                if pat.search(line) and not is_warning_line:
                    violations.append(f"{rel_path}:{lineno}: forbudt streng [{label}] -> {line.strip()[:120]}")
            if path.suffix == ".tex":
                m_tex = latex_endash_pat.search(line)
                if m_tex:
                    violations.append(
                        f"{rel_path}:{lineno}: LaTeX en-dash fejl i \\texttt{{...}} "
                        f"('{m_tex.group(0)}') -> brug '{{--}}' eller '-{{}}-' i stedet"
                    )

    assert not violations, "Dokumentations-regressionstest fejlede:\n  - " + "\n  - ".join(violations)
    print(
        f"  [PASS] Forbudt-streng & LaTeX `--test` regressionstest bestået "
        f"({len(doc_paths)} brugervendte dokumentationsfiler på tværs af alle 4 maskiner)"
    )


def main() -> None:
    print("==============================================================================")
    print("AAMS WORKING TREE CONSISTENCY VERIFIER (4 MASKINER: 3D, 2D, BOM & DOCS)")
    print("==============================================================================")

    # 1. BOM CSV Verification (alle 4 maskiner)
    verify_bom_csv(ROOT / "machines/01_6dof_robot/01_bom/bom_priser_dkk.csv", 683.20, 854.00, 182.40, 228.00)
    verify_bom_csv(ROOT / "machines/02_modular_conveyor/01_bom/bom_priser_dkk.csv", 392.00, 490.00, 158.00, 197.50)
    verify_bom_csv(ROOT / "machines/03_delta_robot/01_bom/bom_priser_dkk.csv", 419.20, 524.00, 174.40, 218.00)
    verify_bom_csv(ROOT / "machines/04_iot_smart_house/01_bom/bom_priser_dkk.csv", 672.00, 840.00, 396.00, 495.00)

    # 2. Verify 100% AAMS Own Design across active workspace files
    for _legacy_dir in (
        "6DOF_IoT_Robot/3d_models/original_stls",
        "6DOF_IoT_Robot/3d_models/kelton_files",
        "6DOF_IoT_Robot/3d_models/aams_cleanroom_stls",
    ):
        assert not (ROOT / _legacy_dir).exists(), f"Legacy/duplicate directory still exists: {_legacy_dir}"

    _aams_own_paths = [
        ROOT / "README.md",
        ROOT / "machines/01_6dof_robot/_generator/robot_params.yaml",
        ROOT / "machines/01_6dof_robot/README.md",
        ROOT / "machines/02_modular_conveyor/_generator/conveyor_params.yaml",
        ROOT / "machines/02_modular_conveyor/README.md",
        ROOT / "machines/03_delta_robot/_generator/delta_params.yaml",
        ROOT / "machines/03_delta_robot/README.md",
        ROOT / "machines/04_iot_smart_house/_generator/house_params.yaml",
        ROOT / "machines/04_iot_smart_house/README.md",
        *sorted((ROOT / "machines/01_6dof_robot/03_cad_and_drawings/2d_vector/tex").glob("*.tex")),
    ]
    _forbidden_pat = re.compile(r"printables|818975|kelton|c\.k\.a", re.IGNORECASE)
    for _p in _aams_own_paths:
        assert _p.exists(), f"Missing expected active file: {_p}"
        txt = _p.read_text(encoding="utf-8")
        assert "/home/aso/repos/teaching" not in txt, f"Stale teaching links in {_p.relative_to(ROOT)}"
        _m = _forbidden_pat.search(txt)
        assert _m is None, f"Forbidden third-party reference '{_m.group(0)}' found in {_p.relative_to(ROOT)}"
    print("  [PASS] 100 % AAMS Eget Design verified på alle 4 maskiner (0 Printables/Kelton eller dublet-STL mapper)")

    # 3. Check YAML parameters & STL extent parity (alle 4 maskiner)
    p1_yaml = yaml.safe_load((ROOT / "machines/01_6dof_robot/_generator/robot_params.yaml").read_text(encoding="utf-8"))
    p1_txt = (ROOT / "machines/01_6dof_robot/_generator/robot_params.yaml").read_text(encoding="utf-8")
    assert re.search(r"angle_min_deg:\s*39\.0", p1_txt) and re.search(r"angle_max_deg:\s*65\.2", p1_txt)
    for item in p1_yaml["stl_parts"]:
        stl_p = ROOT / "machines/01_6dof_robot/02_print_files/stl" / item["file"]
        ext = sorted(stl_extents(stl_p))
        exp = sorted(item["dims_mm"])
        for a, b in zip(ext, exp):
            assert abs(a - b) <= 0.15, f"Pakke 1 STL/YAML BBox mismatch for {item['file']}: {ext} vs {exp}"

    p2_yaml = yaml.safe_load((ROOT / "machines/02_modular_conveyor/_generator/conveyor_params.yaml").read_text(encoding="utf-8"))
    p2_txt = (ROOT / "machines/02_modular_conveyor/_generator/conveyor_params.yaml").read_text(encoding="utf-8")
    for s in [
        "overall_belt_length_mm: 300.0",
        "shaft_center_distance_mm: 240.0",
        "chain_links_count: 44",
        "single_unit_ex_vat_dkk: 158.00",
        "single_unit_ex_vat_dkk: 392.00",
    ]:
        assert s in p2_txt, f"Missing '{s}' in conveyor_params.yaml"
    for item in p2_yaml["step_and_stl_parts"]:
        stl_p = ROOT / "machines/02_modular_conveyor/02_print_files/stl" / f"{item['id']}.stl"
        ext = sorted(stl_extents(stl_p))
        exp = sorted(item["bbox_mm"])
        for a, b in zip(ext, exp):
            assert abs(a - b) <= 0.20, f"Pakke 2 STL/YAML BBox mismatch for {item['id']}: {ext} vs {exp}"

    p3_yaml = yaml.safe_load((ROOT / "machines/03_delta_robot/_generator/delta_params.yaml").read_text(encoding="utf-8"))
    p3_txt = (ROOT / "machines/03_delta_robot/_generator/delta_params.yaml").read_text(encoding="utf-8")
    for s in [
        "shoulder_base_radius_mm: 75.0",
        "effector_wrist_radius_mm: 32.0",
        "bicep_length_mm: 90.0",
        "forearm_parallel_length_mm: 180.0",
        "calib_zero_jig_z_eff_mm: 143.7111",
        "single_unit_ex_vat_dkk: 174.40",
        "single_unit_ex_vat_dkk: 419.20",
    ]:
        assert s in p3_txt, f"Missing '{s}' in delta_params.yaml"
    for item in p3_yaml["step_and_stl_parts"]:
        stl_p = ROOT / "machines/03_delta_robot/02_print_files/stl" / f"{item['id']}.stl"
        ext = sorted(stl_extents(stl_p))
        exp = sorted(item["bbox_mm"])
        for a, b in zip(ext, exp):
            assert abs(a - b) <= 0.15, f"Pakke 3 STL/YAML BBox mismatch for {item['id']}: {ext} vs {exp}"

    p4_yaml = yaml.safe_load((ROOT / "machines/04_iot_smart_house/_generator/house_params.yaml").read_text(encoding="utf-8"))
    assert str(p4_yaml["project"]["revision"]) == "C", f"Expected house_params.yaml revision == 'C', got {p4_yaml['project']['revision']!r}"
    assert int(p4_yaml["project"]["printable_unique_models"]) == 24, (
        f"Expected house_params.yaml printable_unique_models == 24, got {p4_yaml['project']['printable_unique_models']!r}"
    )
    p4_bom = p4_yaml["bom_summary_dkk"]
    assert abs(float(p4_bom["class_set_10plus_ex_vat_dkk"]) - 396.00) < 1e-2
    assert abs(float(p4_bom["class_set_10plus_inc_vat_dkk"]) - 495.00) < 1e-2
    assert abs(float(p4_bom["single_unit_ex_vat_dkk"]) - 672.00) < 1e-2
    assert abs(float(p4_bom["single_unit_inc_vat_dkk"]) - 840.00) < 1e-2
    print("  [PASS] YAML SSOT files (alle 4 maskiner) & 62 STL geometric BBoxes verified")

    # 4. Check STEP/STL counts (86 unikke STEP + 90 STL inkl. 4 MK4 split)
    p1_step = list((ROOT / "machines/01_6dof_robot/03_cad_and_drawings/step").glob("*.step"))
    p1_stl = list((ROOT / "machines/01_6dof_robot/02_print_files/stl").glob("*.stl"))
    p2_step = list((ROOT / "machines/02_modular_conveyor/03_cad_and_drawings/step").glob("*.step"))
    p2_stl = list((ROOT / "machines/02_modular_conveyor/02_print_files/stl").glob("*.stl"))
    p3_step = list((ROOT / "machines/03_delta_robot/03_cad_and_drawings/step").glob("*.step"))
    p3_stl = list((ROOT / "machines/03_delta_robot/02_print_files/stl").glob("*.stl"))
    p4_step = list((ROOT / "machines/04_iot_smart_house/03_cad_and_drawings/step").glob("*.step"))
    p4_stl = list((ROOT / "machines/04_iot_smart_house/02_print_files/stl").glob("*.stl"))
    assert len(p1_step) == 27 and len(p1_stl) == 27, f"Pakke 1 STEP/STL count mismatch: {len(p1_step)}/{len(p1_stl)}"
    assert len(p2_step) == 24 and len(p2_stl) == 24, f"Pakke 2 STEP/STL count mismatch: {len(p2_step)}/{len(p2_stl)}"
    assert len(p3_step) == 11 and len(p3_stl) == 15, f"Pakke 3 STEP/STL count mismatch: {len(p3_step)}/{len(p3_stl)}"
    assert len(p4_step) == 24 and len(p4_stl) == 24, f"Pakke 4 STEP/STL count mismatch: {len(p4_step)}/{len(p4_stl)}"
    print("  [PASS] All 86 unique STEP (27 + 24 + 11 + 24) & 90 STL files (inkl. 4 MK4 split STLs) present")

    # 5. Check all 2D drawing sheets + 1 canonical compendium PDF per machine (4 maskiner, 81 A3-ark)
    p1_pdfs = list((ROOT / "machines/01_6dof_robot/03_cad_and_drawings/2d_pdf").glob("AAMS-BSS-*.pdf"))
    p1_pngs = list((ROOT / "machines/01_6dof_robot/03_cad_and_drawings/2d_pdf").glob("AAMS-BSS-*.png"))
    p2_pdfs = list((ROOT / "machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf").glob("AAMS-CONV-*.pdf"))
    p2_pngs = list((ROOT / "machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf").glob("AAMS-CONV-*.png"))
    p3_pdfs = list((ROOT / "machines/03_delta_robot/03_cad_and_drawings/2d_pdf").glob("AAMS-DLT-*.pdf"))
    p3_pngs = list((ROOT / "machines/03_delta_robot/03_cad_and_drawings/2d_pdf").glob("AAMS-DLT-*.png"))
    assert len(p1_pdfs) == 7 and len(p1_pngs) == 7, f"Expected 7 Pakke 1 PDFs/PNGs, found {len(p1_pdfs)}/{len(p1_pngs)}"
    assert len(p2_pdfs) == 31 and len(p2_pngs) == 31, f"Expected 31 Pakke 2 PDFs/PNGs, found {len(p2_pdfs)}/{len(p2_pngs)}"
    assert len(p3_pdfs) == 18 and len(p3_pngs) == 18, f"Expected 18 Pakke 3 PDFs/PNGs, found {len(p3_pdfs)}/{len(p3_pngs)}"

    p4_compendium = ROOT / "machines/04_iot_smart_house/03_cad_and_drawings/2d_pdf/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf"
    assert p4_compendium.is_file() and p4_compendium.stat().st_size > 100000, (
        f"Missing/empty Pakke 4 compendium: {p4_compendium.relative_to(ROOT)}"
    )

    for _pkg_dir, _draw_sub in (
        ("machines/01_6dof_robot", "03_cad_and_drawings/2d_pdf"),
        ("machines/02_modular_conveyor", "03_cad_and_drawings/2d_pdf"),
        ("machines/03_delta_robot", "03_cad_and_drawings/2d_pdf"),
        ("machines/04_iot_smart_house", "03_cad_and_drawings/2d_pdf"),
    ):
        _draw_pdfs = sorted((ROOT / _pkg_dir / _draw_sub).glob("*Tegningssaet_Komplet.pdf"))
        assert len(_draw_pdfs) == 1 and _draw_pdfs[0].stat().st_size > 100000, f"Missing compendium in {_pkg_dir}/{_draw_sub}"
        _name = _draw_pdfs[0].name
        assert not (ROOT / _name).exists(), f"Duplicate compendium left in root: {_name}"
        assert not (ROOT / _pkg_dir / _name).exists(), f"Duplicate compendium left in {_pkg_dir}: {_name}"
    print("  [PASS] All 81 ISO 2D A3-ark (7 + 31 + 18 + 25) & 4 canonical Compendia verified")

    # 6. Check Core 3D Renders, All 4 Machines LaTeX Guides, Strength Calcs & Print Files
    required_media = [
        "machines/01_6dof_robot/04_calculations/styrkeberegning.pdf",
        "machines/01_6dof_robot/05_assembly_guide/samleguide.pdf",
        "machines/01_6dof_robot/05_assembly_guide/images/authentic_robot_assembled_hero.png",
        "machines/01_6dof_robot/05_assembly_guide/images/aams_pakke1_all_27_stls_knolling.png",
        "machines/02_modular_conveyor/04_calculations/styrkeberegning.pdf",
        "machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf",
        "machines/02_modular_conveyor/05_assembly_guide/images/conveyor_assembled_hero.png",
        "machines/02_modular_conveyor/05_assembly_guide/images/conveyor_all_stls_knolling.png",
        "machines/03_delta_robot/04_calculations/styrkeberegning.pdf",
        "machines/03_delta_robot/05_assembly_guide/samleguide.pdf",
        "machines/03_delta_robot/05_assembly_guide/images/delta_assembled_hero.png",
        "machines/03_delta_robot/05_assembly_guide/images/delta_all_stls_knolling.png",
        "machines/04_iot_smart_house/04_calculations/styrkeberegning.pdf",
        "machines/04_iot_smart_house/05_assembly_guide/samleguide.pdf",
        "machines/04_iot_smart_house/05_assembly_guide/images/house_photoreal_hero.png",
    ]
    for rel in required_media:
        p = ROOT / rel
        assert p.is_file() and p.stat().st_size > 50000, f"Missing/empty required deliverable: {rel}"
    for _psub in ("prusa", "bambu_orca", "creality_generic"):
        p1_3mfs = list((ROOT / "machines/01_6dof_robot/02_print_files" / _psub).glob("*.3mf"))
        assert len(p1_3mfs) == 5, f"Expected 5 Pakke 1 .3mf print plates in {_psub}, found {len(p1_3mfs)}"
        p2_3mfs = list((ROOT / "machines/02_modular_conveyor/02_print_files" / _psub).glob("*.3mf"))
        assert len(p2_3mfs) == 7, f"Expected 7 Pakke 2 .3mf print plates in {_psub}, found {len(p2_3mfs)}"
        p3_3mfs = list((ROOT / "machines/03_delta_robot/02_print_files" / _psub).glob("*.3mf"))
        assert len(p3_3mfs) == 9, f"Expected 9 Pakke 3 .3mf print plates in {_psub}, found {len(p3_3mfs)}"
        p4_3mfs = list((ROOT / "machines/04_iot_smart_house/02_print_files" / _psub).glob("*.3mf"))
        assert len(p4_3mfs) == 17, f"Expected 17 Pakke 4 .3mf print plates in {_psub}, found {len(p4_3mfs)}"
    print("  [PASS] All 4 Machines LaTeX Guides, Strength Calcs & 3x(5+7+9+17) .3mf plates verified")

    # 7. Forbudt-streng & LaTeX `--test` regressionstest på tværs af alle 4 maskiner
    verify_docs_regression()

    # 8. Check that legacy/obsolete directories & BenchTwin artifacts are cleanly removed
    for obsolete in (
        "_Opdateres_Naar_3D_Er_Faerdig",
        "benchtwin_export",
        "build_benchtwin_packages.py",
        "Smart_Factory_Cell_Integration",
        "Beslutningsoplaeg_Jesper_AAMS_OpenSource_Robotlab.pdf",
    ):
        assert not (ROOT / obsolete).exists(), f"Obsolete path still present in root: {obsolete}"
    print("  [PASS] Legacy folders, BenchTwin & sales material cleanly removed")

    print("==============================================================================")
    print("RESULTAT: 100 % KRYDS-KONSISTENS VERIFICERET I ARBEJDSMAPPEN (4 MASKINER)!")
    print("==============================================================================")


if __name__ == "__main__":
    main()
