#!/usr/bin/env python3
"""Overhængsanalyse (trimesh) af alle Pakke 1-STL'er i deres plade-orientering og i de 6 flade-ned-orienteringer.
Overhæng = flade hvis overfladenormal peger nedad og afviger > 44 deg fra lodret (n_z < -cos(46 deg)); flader på byggepladen (z<0.05) tæller ikke.
Skriver overhang_report.json (bruges af generate_6dof_3mf_plates.py og audit_pakke1_fasteners.py)."""
from __future__ import annotations
import json
import math
from pathlib import Path
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent.parent
STL_DIR = ROOT / "02_print_files" / "stl"
OUT = Path(__file__).resolve().parent / "overhang_report.json"
LIMIT_DEG = 44.0
NZ_LIMIT = -math.cos(math.radians(90.0 - LIMIT_DEG))   # n_z < -sin(44 deg) = -0.695  <=> overhang > 44 deg fra lodret
SUPPORT_AREA_MM2 = 15.0   # under dette (samlet) areal betragtes overhænget som printbart med broer/tåre (ingen support)

ROTS = {  # 6 flade-ned orienteringer (rotation om x,y,z i grader)
    "z+": (0, 0, 0), "z-": (180, 0, 0), "y+": (-90, 0, 0), "y-": (90, 0, 0), "x+": (0, 90, 0), "x-": (0, -90, 0),
}


def _rot(mesh: trimesh.Trimesh, rot):
    m = mesh.copy()
    for ang, axis in zip(rot, ([1, 0, 0], [0, 1, 0], [0, 0, 1])):
        if ang:
            m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), axis))
    m.apply_translation([0, 0, -m.bounds[0][2]])
    return m


def overhang_area(m: trimesh.Trimesh) -> float:
    n = m.face_normals
    cz = m.triangles_center[:, 2]
    mask = (n[:, 2] < NZ_LIMIT) & (cz > 0.05)
    return float(m.area_faces[mask].sum())


def analyze(plate_rots: dict[str, tuple]) -> dict:
    res = {}
    for p in sorted(STL_DIR.rglob("*.stl")):
        base = trimesh.load(str(p), force="mesh")
        per = {k: overhang_area(_rot(base, r)) for k, r in ROTS.items()}
        best = min(per, key=per.get)
        used = overhang_area(_rot(base, plate_rots.get(p.name, (0, 0, 0))))
        res[p.name] = {"plate_orientation_overhang_mm2": round(used, 1),
                       "best_orientation": best, "best_overhang_mm2": round(per[best], 1),
                       "all_orientations_mm2": {k: round(v, 1) for k, v in per.items()}}
    return res


if __name__ == "__main__":
    import generate_6dof_3mf_plates as g
    rots = {}
    for specs in g.PLATES.values():
        for stl, rot in specs:
            rots[stl] = rot
    res = analyze(rots)
    OUT.write_text(json.dumps({"limit_deg": LIMIT_DEG, "support_area_threshold_mm2": SUPPORT_AREA_MM2, "parts": res}, indent=2, ensure_ascii=False) + "\n")
    for k, v in res.items():
        print(f"{k:34s} plade={v['plate_orientation_overhang_mm2']:8.1f} mm²   bedste={v['best_orientation']}:{v['best_overhang_mm2']:8.1f} mm²")
