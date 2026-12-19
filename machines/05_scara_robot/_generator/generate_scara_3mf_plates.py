#!/usr/bin/env python3
"""
Genererer de 5 .3mf-byggeplader (4 standard + Heavy Duty) til Prusa MK4, Bambu/Orca og Creality
direkte fra OpenCASCADE STL-filerne.

BYGGEPLADE: Prusa MK4 = 250 x 210 mm (IKKE 220 x 220). Alle plader valideres mod 250 x 210 uden overlap.
Prusa-filerne indeholder en KOMPLET PrusaSlicer-konfiguration (MK4 0.4 + 0.20mm QUALITY + Prusament filament,
4 perimeters, 30 % gyroid). Plader med overhæng > 44 deg fra lodret (ikke-plan, ikke på byggepladen) får
SNUG support KUN FRA BYGGEPLADEN (support_material_buildplate_only=1) — ingen "zero-support"-påstand.
"""

from __future__ import annotations

import json
import math
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from itertools import combinations
from pathlib import Path

import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN_DIR))
import prusa_profile  # noqa: E402

ROOT_DIR = GEN_DIR.parent
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "stl"
HD_STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "heavy_duty_2kg" / "stl"
PRINT_DIR = ROOT_DIR / "02_print_files"

BED_X, BED_Y = 250.0, 210.0          # Prusa MK4
OVERHANG_DEG = 44.0                  # overhæng fra lodret
SUPPORT_THRESHOLD = 46               # PrusaSlicer: vinkel fra vandret (90 - 44)

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""

# (STL-sti, rotation xyz deg, (x, y) centrum på pladen)
S = STL_DIR
H = HD_STL_DIR
PLATES: dict[str, dict] = {
    "Pakke5_Plade1_Base_og_Z_Vogn_PETG.3mf": dict(filament="Prusament PETG", items=[
        (S / "SCARA_01_Base_Pedestal.stl", (0, 0, 0), (110.0, 76.0)),
        (S / "SCARA_03_Z_Carriage_Shoulder.stl", (0, 0, 0), (72.0, 180.0)),
        (S / "SCARA_02_Column_Top_Cap.stl", (0, 0, 0), (205.0, 180.0)),
    ]),
    "Pakke5_Plade2_Overarm_og_Underarm_PETG.3mf": dict(filament="Prusament PETG", items=[
        (S / "SCARA_04_Upper_Arm_L1.stl", (0, 0, 0), (110.0, 62.0)),
        (S / "SCARA_05_Forearm_L2.stl", (0, 0, 0), (110.0, 114.0)),
        (S / "SCARA_06_Wrist_Tool_Flange.stl", (0, 0, 0), (110.0, 162.0)),
    ]),
    "Pakke5_Plade3_Elektronikboks_og_Griber_PETG.3mf": dict(filament="Prusament PETG", items=[
        (S / "SCARA_09_Electronics_Box_Base.stl", (0, 0, 0), (72.0, 62.0)),
        (S / "SCARA_10_Electronics_Box_Lid.stl", (0, 0, 0), (72.0, 158.0)),
        (S / "SCARA_07_Mini_Parallel_Gripper_Body.stl", (0, 0, 0), (172.0, 70.0)),
        (S / "SCARA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (172.0, 120.0)),
        (S / "SCARA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (172.0, 146.0)),
    ]),
    "Pakke5_Plade4_Sorteringsbakke_PLA.3mf": dict(filament="Prusament PLA", items=[
        (S / "SCARA_11_Workpiece_Sorting_Base.stl", (0, 0, 45.0), (110.0, 110.0)),
    ]),
    "Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf": dict(filament="Prusament PETG", items=[
        (H / "SCARA_HD_04_Upper_Arm_L1_Heavy.stl", (0, 0, 0), (110.0, 34.0)),
        (H / "SCARA_HD_05_Forearm_L2_Heavy.stl", (0, 0, 0), (110.0, 88.0)),
        (H / "SCARA_HD_03_Z_Carriage_MGN12H.stl", (0, 0, 0), (72.0, 162.0)),
        (H / "SCARA_HD_07_Heavy_Gripper_MG996R.stl", (180.0, 0, 0), (172.0, 162.0)),
    ]),
}


def _load_mesh(stl: Path, rot_xyz_deg=(0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    m = trimesh.load(str(stl), force="mesh")
    for axis, ang in zip(([1, 0, 0], [0, 1, 0], [0, 0, 1]), rot_xyz_deg):
        if ang:
            m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), axis))
    b = m.bounds
    m.apply_translation([-0.5 * (b[0][0] + b[1][0]), -0.5 * (b[0][1] + b[1][1]), -b[0][2]])
    return m


def overhang_report(mesh: trimesh.Trimesh) -> dict:
    """Overhæng i printretning: skrå flader > 44 deg fra lodret (ikke på byggepladen) og plane lofter (broer)."""
    nz = mesh.face_normals[:, 2]
    zc = mesh.triangles_center[:, 2]
    area = mesh.area_faces
    up = zc > 0.25
    steep = up & (-nz > math.sin(math.radians(OVERHANG_DEG))) & (-nz < 0.985)
    flat = up & (-nz >= 0.985)
    ang = np.degrees(np.arcsin(np.clip(-nz[steep], 0, 1))) if steep.any() else np.array([0.0])
    return {"steep_mm2": float(area[steep].sum()), "flat_ceiling_mm2": float(area[flat].sum()),
            "max_overhang_deg": float(ang.max())}


def _check_no_overlap(placed) -> None:
    meshes = []
    for name, mesh, (tx, ty) in placed:
        m = mesh.copy()
        m.apply_translation([tx, ty, 0])
        assert (m.bounds[0][:2] >= 0).all() and (m.bounds[1][:2] <= [BED_X, BED_Y]).all(), (name, m.bounds)
        meshes.append(m)
    for a, b in combinations(meshes, 2):
        vol = abs(trimesh.boolean.intersection([a, b], engine="manifold").volume)
        assert vol < 1e-7, vol


def _model_xml(placed) -> bytes:
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")
    for obj_id, (name, mesh, (tx, ty)) in enumerate(placed, start=1):
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(obj_id), "type": "model", "name": name})
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        verts_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in mesh.vertices:
            ET.SubElement(verts_el, f"{{{ns}}}vertex", {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"})
        tris_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in mesh.faces:
            ET.SubElement(tris_el, f"{{{ns}}}triangle", {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))})
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id), "transform": f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000"})
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")


def _write_3mf(path: Path, placed, extra: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", _model_xml(placed))
        for k, v in extra.items():
            zf.writestr(k, v)


def build_plate(plate_name: str, spec: dict):
    meshes = [(p.stem if i == 0 or spec["items"][i - 1][0] != p else f"{p.stem}_{i + 1}", _load_mesh(p, rot), xy)
              for i, (p, rot, xy) in enumerate(spec["items"])]
    # centrér hele pladen på MK4-bordet
    lo = np.min([m.bounds[0][:2] + np.array(xy) for _, m, xy in meshes], axis=0)
    hi = np.max([m.bounds[1][:2] + np.array(xy) for _, m, xy in meshes], axis=0)
    shift = np.array([BED_X / 2, BED_Y / 2]) - (lo + hi) / 2
    placed = [(n, m, tuple(np.array(xy) + shift)) for n, m, xy in meshes]
    _check_no_overlap(placed)
    span = (hi - lo)
    ov = [overhang_report(m) for _, m, _ in placed]
    steep = sum(o["steep_mm2"] for o in ov)
    return placed, span, ov, steep


def main() -> None:
    print("=" * 100)
    print(f"AAMS Pakke 5 SCARA — 5 x .3mf byggeplader til Prusa MK4 ({BED_X:.0f} x {BED_Y:.0f} mm), Bambu/Orca, Creality")
    print("=" * 100)
    summary = {}
    for plate_name, spec in PLATES.items():
        placed, span, ov, steep = build_plate(plate_name, spec)
        needs_support = steep > 2.0
        pla = "PLA" in plate_name
        overrides = {
            "perimeters": "4", "top_solid_layers": "5", "bottom_solid_layers": "4", "fill_density": "30%",
            "fill_pattern": "gyroid", "layer_height": "0.2", "first_layer_height": "0.2",
            "support_material": "1" if needs_support else "0",
            "support_material_auto": "1", "support_material_buildplate_only": "1" if needs_support else "0",
            "support_material_style": "snug", "support_material_threshold": str(SUPPORT_THRESHOLD),
        }
        cfg = prusa_profile.build_config(spec["filament"], overrides)
        note = (
            f"AAMS Pakke 5 SCARA — {plate_name}\nByggeplade: Prusa MK4 250 x 210 mm (ikke 220 x 220)\n"
            f"Materiale: {'PLA' if pla else 'PETG'}; 4 perimeters; 30 % gyroid; 0.20 mm lag.\n"
            f"Overhæng > {OVERHANG_DEG:.0f} deg fra lodret (skrå flader): {steep:.0f} mm2 -> "
            f"{'SNUG support kun fra byggeplade (buildplate-only) er slået TIL i Prusa-filen' if needs_support else 'ingen support'}.\n"
            "Bambu/Orca/Creality: slå tilsvarende 'snug / buildplate only' support til for pladen ved behov.\n"
        )
        # Prusa: komplet profil; Bambu/Orca + Creality: ren geometri + note
        _write_3mf(PRINT_DIR / "prusa" / plate_name, placed, {"Metadata/Slic3r_PE.config": prusa_profile.to_slic3r_pe(cfg),
                                                              "Metadata/AAMS_README.txt": note})
        for folder in ("bambu_orca", "creality_generic"):
            _write_3mf(PRINT_DIR / folder / plate_name, placed, {"Metadata/AAMS_README.txt": note})
        summary[plate_name] = {"span_x": round(float(span[0]), 1), "span_y": round(float(span[1]), 1),
                               "steep_mm2": round(steep, 1), "support": bool(needs_support),
                               "parts": [n for n, _, _ in placed],
                               "per_part": {n: o for (n, _, _), o in zip(placed, ov)}}
        print(f"  [OK] {plate_name:58s} | {span[0]:5.1f} x {span[1]:5.1f} mm | overhæng>44°: {steep:7.1f} mm2 | "
              f"support: {'snug/buildplate-only' if needs_support else 'nej'}")
    (GEN_DIR / "plates_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print("-" * 100)
    print(f"Genereret {len(PLATES)} plader x 3 printerfoldere = {len(PLATES) * 3} .3mf-filer (MK4-bed {BED_X:.0f}x{BED_Y:.0f}).")


if __name__ == "__main__":
    main()
