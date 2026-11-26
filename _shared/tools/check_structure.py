#!/usr/bin/env python3
"""
AAMS Open-Source Robotlab — Standard Mappestruktur- og Leverance-Validator
==========================================================================
Kontrollerer at hver maskine under machines/<maskine>/ overholder den
fælles open-source standard (01_bom .. 06_firmware + _generator + fælles LaTeX).
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MACHINES_DIR = ROOT / "machines"
SHARED_STY = ROOT / "_shared/latex/aams_engineering.sty"

REQUIRED_DIRS = (
    "01_bom",
    "02_print_files/prusa",
    "02_print_files/bambu_orca",
    "02_print_files/creality_generic",
    "02_print_files/stl",
    "03_cad_and_drawings/step",
    "03_cad_and_drawings/2d_pdf",
    "03_cad_and_drawings/2d_vector",
    "04_calculations",
    "05_assembly_guide",
    "06_firmware",
    "_generator",
)

REQUIRED_FILES = (
    "README.md",
    "LICENSE",
    "01_bom/bom_priser_dkk.csv",
    "01_bom/stykliste.md",
    "02_print_files/README.md",
    "04_calculations/styrkeberegning.tex",
    "04_calculations/styrkeberegning.pdf",
    "05_assembly_guide/samleguide.tex",
    "05_assembly_guide/samleguide.pdf",
    "06_firmware/README.md",
)


def check_machine(mdir: Path) -> list[str]:
    errs: list[str] = []
    for d in REQUIRED_DIRS:
        if not (mdir / d).is_dir():
            errs.append(f"Mangler mappe: {mdir.name}/{d}")
    for f in REQUIRED_FILES:
        p = mdir / f
        if not p.is_file() or p.stat().st_size == 0:
            errs.append(f"Mangler eller tom fil: {mdir.name}/{f}")
    # Kontrollér at LaTeX-kilder bruger fælles preamble
    for tex_rel in ("04_calculations/styrkeberegning.tex", "05_assembly_guide/samleguide.tex"):
        tp = mdir / tex_rel
        if tp.is_file():
            txt = tp.read_text(encoding="utf-8", errors="ignore")
            if r"\usepackage{aams_engineering}" not in txt:
                errs.append(f"{mdir.name}/{tex_rel} bruger ikke \\usepackage{{aams_engineering}}!")
    # Kontrollér at der findes gyldige 3MF-plader (med 3D/3dmodel.model) i alle 3 printer-undermapper
    for psub in ("prusa", "bambu_orca", "creality_generic"):
        plates = sorted((mdir / "02_print_files" / psub).glob("*.3mf"))
        if not plates:
            errs.append(f"Ingen .3mf-filer i {mdir.name}/02_print_files/{psub}/")
            continue
        for p3 in plates:
            try:
                with zipfile.ZipFile(p3, "r") as zf:
                    if "3D/3dmodel.model" not in zf.namelist():
                        errs.append(f"Ugyldig 3MF (mangler 3D/3dmodel.model): {p3.relative_to(ROOT)}")
            except zipfile.BadZipFile:
                errs.append(f"Korrupt 3MF ZIP-arkiv: {p3.relative_to(ROOT)}")
    if not list((mdir / "02_print_files/stl").glob("*.stl")):
        errs.append(f"Ingen .stl-filer i {mdir.name}/02_print_files/stl/")
    if not list((mdir / "03_cad_and_drawings/step").glob("*.step")):
        errs.append(f"Ingen .step-filer i {mdir.name}/03_cad_and_drawings/step/")
    if not list((mdir / "03_cad_and_drawings/2d_pdf").glob("*Tegningssaet_Komplet.pdf")):
        errs.append(f"Mangler komplet 2D tegningssæt PDF i {mdir.name}/03_cad_and_drawings/2d_pdf/")
    return errs


def main() -> int:
    if not SHARED_STY.is_file():
        print(f"[FEJL] Mangler fælles preamble: {SHARED_STY}")
        return 1
    machines = sorted([p for p in MACHINES_DIR.iterdir() if p.is_dir() and not p.name.startswith(".")])
    if not machines:
        print("[FEJL] Ingen maskiner fundet under machines/")
        return 1
    all_errs: list[str] = []
    for m in machines:
        errs = check_machine(m)
        if errs:
            all_errs.extend(errs)
        else:
            print(f"  [PASS] {m.name} overholder AAMS Open-Source standarden (01_bom..06_firmware + fælles LaTeX)")
    if all_errs:
        for e in all_errs:
            print(f"  [FEJL] {e}")
        return 1
    print(f"Alle {len(machines)} maskine(r) bestod struktur- og standardtjekket!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
