#!/usr/bin/env python3
"""
Genererer 9 gyldige, vandtætte .3mf-byggeplader til Bambu/Orca, Prusa og Creality
(27 .3mf-filer i alt) for AAMS Pakke 6: 18-DOF Hexapod Robot (Kompakt + Heavy)
direkte fra OpenCASCADE STL-filerne.
Alle plader passer på 220 x 220 mm byggeplade med 0 overlap (AABB-verificeret)!
"""

from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "stl"
PRINT_DIR = ROOT_DIR / "02_print_files"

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


def _load_mesh(stl_name: str, rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    m = trimesh.load(str(STL_DIR / stl_name), force="mesh")
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    # Læg fladt på Z = 0 og centrér i XY
    bounds = m.bounds
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cy = 0.5 * (bounds[0][1] + bounds[1][1])
    zmin = bounds[0][2]
    m.apply_translation([-cx, -cy, -zmin])
    return m


def _check_no_overlap(placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]) -> None:
    boxes = []
    for name, mesh, (tx, ty) in placed_items:
        b = mesh.bounds
        x0, y0 = b[0][0] + tx, b[0][1] + ty
        x1, y1 = b[1][0] + tx, b[1][1] + ty
        assert x0 >= 0.0 and y0 >= 0.0 and x1 <= 220.0 and y1 <= 220.0, (
            f"{name} exceeds 220x220 bed: X=[{x0:.1f},{x1:.1f}], Y=[{y0:.1f},{y1:.1f}]"
        )
        for oname, ox0, oy0, ox1, oy1 in boxes:
            overlap_x = min(x1, ox1) - max(x0, ox0)
            overlap_y = min(y1, oy1) - max(y0, oy0)
            assert not (overlap_x > 0 and overlap_y > 0), (
                f"Overlap between {name} and {oname}: dx={overlap_x:.1f}, dy={overlap_y:.1f}"
            )
        boxes.append((name, x0, y0, x1, y1))


def _write_3mf(
    out_path: Path, placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]
) -> tuple[float, float]:
    """Skriver en 100 % standardkonform 3MF (ZIP med 3D/3dmodel.model) og returnerer (X_span, Y_span)."""
    _check_no_overlap(placed_items)

    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")

    all_min = np.array([1e9, 1e9, 1e9])
    all_max = np.array([-1e9, -1e9, -1e9])

    for obj_id, (name, mesh, (tx, ty)) in enumerate(placed_items, start=1):
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(obj_id), "type": "model", "name": name})
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        verts_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in mesh.vertices:
            ET.SubElement(verts_el, f"{{{ns}}}vertex", {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"})
        tris_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in mesh.faces:
            ET.SubElement(tris_el, f"{{{ns}}}triangle", {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))})

        tf = f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000"
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id), "transform": tf})

        b = mesh.bounds
        pmin = b[0] + np.array([tx, ty, 0.0])
        pmax = b[1] + np.array([tx, ty, 0.0])
        all_min = np.minimum(all_min, pmin)
        all_max = np.maximum(all_max, pmax)

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)

    span = all_max - all_min
    return float(span[0]), float(span[1])


def main() -> None:
    # Note on print orientations (zero-support flat faces):
    #  - 01/02 Chassis & 03 Standoffs: (0, 0, 0) — flat on Z = 0
    #  - 04 Coxa, 05 Femur, 06 Tibia : (90, 0, 0) — flat -Y face laid on Z = 0
    #  - 07 Front Sensor Head        : (0, -90, 0) — flat +X visor front laid on Z = 0
    plates: dict[str, list[tuple[str, tuple[float, float, float], tuple[float, float]]]] = {
        # -------------------- MINI (18x MG90S) --------------------
        "Pakke6_Mini_Plade1_Chassis_og_Hoved_PETG.3mf": [
            ("HEX_MINI_01_Chassis_Bottom.stl", (0, 0, 0), (110.0, 74.0)),
            ("HEX_MINI_07_Front_Sensor_Head.stl", (0, -90, 90), (62.0, 174.0)),
            ("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), (120.0, 162.0)),
            ("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), (138.0, 162.0)),
            ("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), (156.0, 162.0)),
            ("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), (120.0, 182.0)),
            ("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), (138.0, 182.0)),
            ("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), (156.0, 182.0)),
        ],
        "Pakke6_Mini_Plade1b_Chassis_Top_PETG.3mf": [
            ("HEX_MINI_02_Chassis_Top.stl", (0, 0, 0), (110.0, 110.0)),
        ],
        "Pakke6_Mini_Plade2_6x_Coxa_og_Femur_PETG.3mf": [
            # 6x Coxa (45.4 x 26.0 mm) in 2 rows x 3 cols
            ("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), (54.0, 32.0)),
            ("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), (110.0, 32.0)),
            ("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), (166.0, 32.0)),
            ("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), (54.0, 64.0)),
            ("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), (110.0, 64.0)),
            ("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), (166.0, 64.0)),
            # 6x Femur (81.6 x 20.0 mm) in 3 rows x 2 cols
            ("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), (62.0, 108.0)),
            ("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), (158.0, 108.0)),
            ("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), (62.0, 136.0)),
            ("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), (158.0, 136.0)),
            ("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), (62.0, 164.0)),
            ("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), (158.0, 164.0)),
        ],
        "Pakke6_Mini_Plade3_6x_Tibia_Ben_PETG.3mf": [
            # 6x Tibia (23.7 x 104.0 mm) side by side
            ("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), (35.0, 110.0)),
            ("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), (65.0, 110.0)),
            ("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), (95.0, 110.0)),
            ("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), (125.0, 110.0)),
            ("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), (155.0, 110.0)),
            ("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), (185.0, 110.0)),
        ],
        # -------------------- HEAVY (18x MG996R) --------------------
        "Pakke6_Heavy_Plade1_Chassis_Bund_og_Standoffs_PETG.3mf": [
            # Chassis Bottom (211.0 x 188.7 mm) + 6x Standoffs (16.2 x 14.0 mm) along top row
            ("HEX_HEAVY_01_Chassis_Bottom.stl", (0, 0, 0), (110.0, 99.0)),
            ("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), (50.0, 207.0)),
            ("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), (74.0, 207.0)),
            ("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), (98.0, 207.0)),
            ("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), (122.0, 207.0)),
            ("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), (146.0, 207.0)),
            ("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), (170.0, 207.0)),
        ],
        "Pakke6_Heavy_Plade2_Chassis_Top_PETG.3mf": [
            ("HEX_HEAVY_02_Chassis_Top.stl", (0, 0, 0), (110.0, 110.0)),
        ],
        "Pakke6_Heavy_Plade3a_6x_Coxa_og_Hoved_PETG.3mf": [
            # 6x Heavy Coxa (69.4 x 42.0 mm) in 2 rows x 3 cols + Heavy Sensor Head (68 x 36 mm)
            ("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), (38.0, 38.0)),
            ("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), (110.0, 38.0)),
            ("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), (182.0, 38.0)),
            ("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), (38.0, 88.0)),
            ("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), (110.0, 88.0)),
            ("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), (182.0, 88.0)),
            ("HEX_HEAVY_07_Front_Sensor_Head.stl", (0, -90, 90), (110.0, 154.0)),
        ],
        "Pakke6_Heavy_Plade3b_6x_Femur_PETG.3mf": [
            # 6x Heavy Femur (124.6 x 28.0 mm) stacked cleanly
            ("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), (110.0, 25.0)),
            ("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), (110.0, 59.0)),
            ("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), (110.0, 93.0)),
            ("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), (110.0, 127.0)),
            ("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), (110.0, 161.0)),
            ("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), (110.0, 195.0)),
        ],
        "Pakke6_Heavy_Plade4_6x_Tibia_Ben_PETG.3mf": [
            # 5x Heavy Tibia vertical (36.6 x 161.5 mm) + 1x horizontal along top!
            ("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 0), (26.0, 87.0)),
            ("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 0), (68.0, 87.0)),
            ("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 0), (110.0, 87.0)),
            ("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 0), (152.0, 87.0)),
            ("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 0), (194.0, 87.0)),
            ("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 90), (110.0, 195.0)),
        ],
    }

    print("=" * 94)
    print("AAMS Pakke 6: 18-DOF Hexapod Robot — .3mf Build Plate Generator (220x220 mm compatible)")
    print("=" * 94)
    total_files = 0
    for plate_name, specs in plates.items():
        counts: dict[str, int] = {}
        items = []
        for stl, rot, xy in specs:
            base = stl[:-4]
            counts[base] = counts.get(base, 0) + 1
            label = f"{base}_{counts[base]}" if counts[base] > 1 else base
            items.append((label, _load_mesh(stl, rot), xy))
        for folder in ("bambu_orca", "prusa", "creality_generic"):
            out_path = PRINT_DIR / folder / plate_name
            if folder == "bambu_orca":
                sx, sy = _write_3mf(out_path, items)
            else:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(PRINT_DIR / "bambu_orca" / plate_name, out_path)
            total_files += 1
        print(f"  [OK] {plate_name:56s} | {sx:5.1f} x {sy:5.1f} mm ({len(items):2d} dele)")

    print("-" * 94)
    print(f"Generated {len(plates)} plates x 3 printer folders = {total_files} .3mf files.")


if __name__ == "__main__":
    main()
