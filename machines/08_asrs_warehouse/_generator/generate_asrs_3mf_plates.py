#!/usr/bin/env python3
"""
AAMS Machine #8 — 08_asrs_warehouse (Rev E)
Packs all 3D-printed Rev E STL parts onto <= 210x200 mm build plates (.3mf)
for prusa, bambu_orca, and creality_generic.
"""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT = GEN_DIR.parent
MANIFEST_PATH = GEN_DIR / "reve_assembly_manifest.json"
PRINT_ROOT = ROOT / "02_print_files"
PRINTERS = ("prusa", "bambu_orca", "creality_generic")


def load_oriented_mesh(stl_path: Path) -> trimesh.Trimesh:
    m = trimesh.load_mesh(str(stl_path), force="mesh")
    # Place flat on Z=0 and center XY at origin
    bounds = m.bounds
    center_xy = (bounds[0][:2] + bounds[1][:2]) / 2.0
    m.apply_translation([-center_xy[0], -center_xy[1], -bounds[0][2]])
    return m


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    stl_map = {e["name"]: e["stl"] for e in manifest["parts"]}

    for printer in PRINTERS:
        pdir = PRINT_ROOT / printer
        pdir.mkdir(parents=True, exist_ok=True)
        for old in pdir.glob("*.3mf"):
            old.unlink()

    # Export bounded, individually reviewable plates. Large legacy groups did
    # not fit a 210x200 bed; use one part per plate rather than overflowing rows.
    first_dir = PRINT_ROOT / PRINTERS[0]
    names = [e["name"] for e in manifest["parts"] if e["is_printed"] and "Cable_Chain" not in e["name"]]
    for name in ("ASRS_E24L_X_Belt_Clamp", "ASRS_E24R_X_Belt_Clamp"):
        if name not in names:
            names.append(name)
            stl_map[name] = str(PRINT_ROOT / "stl" / (name + ".stl"))
    for i, name in enumerate(names, 1):
        out_3mf = first_dir / f"Pakke8_{i:02d}_{name}_RevE.3mf"
        mesh = load_oriented_mesh(Path(stl_map[name]))
        size = mesh.extents
        if size[0] > 210.01 or size[1] > 200.01:
            raise ValueError(f"Oversize plate: {name}: {size}")
        mesh.apply_translation([size[0]/2,size[1]/2,0])
        scene = trimesh.Scene(mesh)
        scene.export(str(out_3mf))
        for other in PRINTERS[1:]:
            shutil.copy2(out_3mf, PRINT_ROOT / other / out_3mf.name)
    # Sample link from the exact CAD design, exported separately by CAD generator.
    for other in PRINTERS:
        mesh = load_oriented_mesh(PRINT_ROOT / "stl" / "ASRS_E23_Chain_Sample_Link.stl")
        mesh.apply_translation([10,10,0])
        trimesh.Scene(mesh).export(str(PRINT_ROOT / other / "Pakke8_Chain_Sample_Link_RevE.3mf"))

    profile = PRINT_ROOT / "prusa" / "MK4_PETG_ASRS.ini"
    for plate in first_dir.glob("*.3mf"):
        with zipfile.ZipFile(plate) as archive:
            files = {n: archive.read(n) for n in archive.namelist()}
        files["Metadata/Slic3r_PE.config"] = "".join(
            "; " + line + "\n" for line in profile.read_text().splitlines()).encode()
        with zipfile.ZipFile(plate, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)

    print(f"[Rev E 3MF] Generated {len(names)+1} plates x {len(PRINTERS)} printers = {(len(names)+1)*len(PRINTERS)} .3mf files.")


if __name__ == "__main__":
    main()
