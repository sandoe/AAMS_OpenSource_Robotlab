#!/usr/bin/env python3
"""Read-only reload, topologi, byggeplade-grænser, filnavn/filament-konsistens, support-ærlighed og indlejret-profil-verifikation.

- Læser 3MF direkte med ElementTree (ingen lxml-afhængighed).
- Navn <-> materiale: ingen plade må hedde *_PLA, når den indlejrede profil siger filament_type = PETG.
- Support-ærlighed: overhang_report.json (analyze_overhangs.py) skal findes, og hver plade hvis samlede overhæng (> 44 deg fra lodret) overstiger
  tærsklen SKAL have support_material = 1 (alle 5 plader kræver det -> profilen er 'snug, overalt', ikke kun byggeplade).
"""
from pathlib import Path
import json
import re
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(__file__).resolve().parent
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
REQUIRED = ["printer_model = MK4", "filament_type = PETG", "support_material = 1",
            "support_material_buildplate_only = 0", "support_material_style = snug"]


def _scene_meshes(z: zipfile.ZipFile):
    root = ET.fromstring(z.read("3D/3dmodel.model"))
    meshes = {}
    for obj in root.iter(NS + "object"):
        mesh = obj.find(NS + "mesh")
        v = np.array([[float(e.get(a)) for a in "xyz"] for e in mesh.find(NS + "vertices")])
        f = np.array([[int(e.get(a)) for a in ("v1", "v2", "v3")] for e in mesh.find(NS + "triangles")])
        meshes[obj.get("id")] = (obj.get("name"), trimesh.Trimesh(v, f, process=False))
    placed = []
    for item in root.iter(NS + "item"):
        name, m = meshes[item.get("objectid")]
        t = np.array([float(x) for x in item.get("transform").split()])
        m = m.copy()
        m.apply_translation(t[9:12])
        placed.append((name, m))
    return placed


def verify():
    report = {}
    paths = sorted((ROOT / "02_print_files/prusa").glob("*.3mf"))
    assert len(paths) == 5, f"forventede 5 prusa-plader, fandt {len(paths)}"
    ov = json.loads((GEN / "overhang_report.json").read_text())
    thr = ov["support_area_threshold_mm2"]
    for p in paths:
        assert not re.search(r"_PLA\b", p.stem), f"{p.name}: filnavn siger PLA, men profilen er PETG"
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            config = z.read("Metadata/PrusaSlicer_config.ini").decode()
            standard = z.read("Metadata/Slic3r_PE.config").decode()
            for setting in REQUIRED:
                assert setting in config and "; " + setting in standard, f"{p.name}: mangler {setting}"
            placed = _scene_meshes(z)
        boundary = nonmanifold = faces = 0
        plate_overhang = 0.0
        for name, m in placed:
            mm = m.copy()
            mm.merge_vertices()
            counts = np.bincount(mm.edges_unique_inverse)
            boundary += int((counts == 1).sum())
            nonmanifold += int((counts > 2).sum())
            faces += len(mm.faces)
            assert mm.is_watertight, f"{p.name}/{name} ikke vandtæt"
            plate_overhang += ov["parts"][name + ".stl"]["plate_orientation_overhang_mm2"]
        assert plate_overhang <= thr or "support_material = 1" in config   # redundant sikkerhed
        assert plate_overhang > thr, f"{p.name}: overhæng {plate_overhang:.0f} mm² <= tærskel -> kunne printes uden support (ret profil)"
        allb = np.array([m.bounds for _, m in placed])
        lo, hi = allb[:, 0].min(axis=0), allb[:, 1].max(axis=0)
        assert boundary == nonmanifold == 0
        # Round 2: layout skal være centreret på MK4-bedet (250x210) og have >= 10 mm luft mellem alle emner (snug support må ikke røre naboer)
        ctr = 0.5 * (lo[:2] + hi[:2])
        assert abs(ctr[0] - 125.0) < 1.0 and abs(ctr[1] - 105.0) < 1.0, f"{p.name}: layout ikke centreret på bedet (midte {ctr})"
        min_gap = 1e9
        for i in range(len(placed)):
            for j in range(i + 1, len(placed)):
                bi, bj = placed[i][1].bounds, placed[j][1].bounds
                gx = max(bi[0][0] - bj[1][0], bj[0][0] - bi[1][0])
                gy = max(bi[0][1] - bj[1][1], bj[0][1] - bi[1][1])
                min_gap = min(min_gap, max(gx, gy))
        assert min_gap >= 10.0 - 0.01, f"{p.name}: min. afstand mellem emner {min_gap:.2f} mm < 10 mm"
        assert np.all(lo >= -0.001) and np.all(hi <= [250, 210, 220]), f"{p.name}: uden for MK4-byggeplade {lo} {hi}"
        report[p.name] = {"objects": len(placed), "triangles": faces, "open_edges": boundary, "nonmanifold_edges": nonmanifold,
                          "bounds_mm": [lo.tolist(), hi.tolist()], "size_mm": (hi - lo).tolist(), "embedded_config": True,
                          "support_material": 1, "support_buildplate_only": 0,
                          "overhang_gt_44deg_mm2": round(plate_overhang, 1),
                          "layout_centre_mm": [round(float(ctr[0]), 2), round(float(ctr[1]), 2)], "min_gap_between_objects_mm": round(min_gap, 2)}
    return report


if __name__ == "__main__":
    rep = verify()
    (GEN / "prusa_verification.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep, indent=2))
