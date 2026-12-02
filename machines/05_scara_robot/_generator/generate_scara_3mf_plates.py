#!/usr/bin/env python3
"""
Genererer standard-layouts til Bambu/Orca, Prusa og Creality
(Prusa MK4 har separat plade 1A/1B) for AAMS Pakke 5: 4-Akset SCARA Robot (RRPR, Rev A)
direkte fra OpenCASCADE STL-filerne. Layout er ikke en godkendelse af mekanisk pasform.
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


def _check_no_overlap(placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], max_y: float) -> None:
    boxes = []
    for name, mesh, (tx, ty) in placed_items:
        b = mesh.bounds
        x0, y0 = b[0][0] + tx, b[0][1] + ty
        x1, y1 = b[1][0] + tx, b[1][1] + ty
        assert x0 >= 0.0 and y0 >= 0.0 and x1 <= 220.0 and y1 <= max_y, (
            f"{name} exceeds 220x{max_y:g} bed: X=[{x0:.1f},{x1:.1f}], Y=[{y0:.1f},{y1:.1f}]"
        )
        for oname, ox0, oy0, ox1, oy1 in boxes:
            overlap_x = min(x1, ox1) - max(x0, ox0)
            overlap_y = min(y1, oy1) - max(y0, oy0)
            assert not (overlap_x > 0 and overlap_y > 0), (
                f"Overlap between {name} and {oname}: dx={overlap_x:.1f}, dy={overlap_y:.1f}"
            )
        boxes.append((name, x0, y0, x1, y1))


def _write_3mf(
    out_path: Path, placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], max_y: float = 220.0
) -> tuple[float, float]:
    """Skriver en 100 % standardkonform 3MF (ZIP med 3D/3dmodel.model) og returnerer (X_span, Y_span)."""
    _check_no_overlap(placed_items, max_y)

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
    plates: dict[str, list[tuple[str, tuple[float, float, float], tuple[float, float]]]] = {
        "Pakke5_Plade1_Base_og_Z_Vogn_PETG.3mf": [
            ("SCARA_01_Base_Pedestal.stl", (0, 0, 0), (110.0, 76.0)),
            ("SCARA_03_Z_Carriage_Shoulder.stl", (0, 0, 0), (72.0, 180.0)),
            ("SCARA_02_Column_Top_Cap.stl", (0, 0, 0), (162.0, 180.0)),
        ],
        "Pakke5_Plade2_Overarm_og_Underarm_PETG.3mf": [
            ("SCARA_04_Upper_Arm_L1.stl", (0, 0, 0), (110.0, 62.0)),
            ("SCARA_05_Forearm_L2.stl", (0, 0, 0), (110.0, 114.0)),
            ("SCARA_06_Wrist_Tool_Flange.stl", (0, 0, 0), (110.0, 162.0)),
        ],
        "Pakke5_Plade3_Elektronikboks_og_Griber_PETG.3mf": [
            ("SCARA_09_Electronics_Box_Base.stl", (0, 0, 0), (72.0, 62.0)),
            ("SCARA_10_Electronics_Box_Lid.stl", (0, 0, 0), (72.0, 158.0)),
            ("SCARA_07_Mini_Parallel_Gripper_Body.stl", (0, 0, 0), (172.0, 70.0)),
            ("SCARA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (172.0, 120.0)),
            ("SCARA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (172.0, 146.0)),
        ],
        "Pakke5_Plade4_Sorteringsbakke_PLA.3mf": [
            ("SCARA_11_Workpiece_Sorting_Base.stl", (0, 0, 45.0), (110.0, 110.0)),
        ],
    }

    print("=" * 88)
    print("AAMS Pakke 5: SCARA Robot — .3mf Build Plate Generator (220x220 mm compatible)")
    print("=" * 88)
    total_files = 0
    for plate_name, specs in plates.items():
        items = [(f"{stl[:-4]}_{idx+1}" if idx > 0 and stl == specs[idx-1][0] else stl[:-4], _load_mesh(stl, rot), xy)
                 for idx, (stl, rot, xy) in enumerate(specs)]
        for folder in ("bambu_orca", "prusa", "creality_generic"):
            out_path = PRINT_DIR / folder / plate_name
            if folder == "bambu_orca":
                sx, sy = _write_3mf(out_path, items)
            elif folder == "prusa":
                if plate_name == "Pakke5_Plade1_Base_og_Z_Vogn_PETG.3mf":
                    # Separate the large support volumes and retain a margin on the MK4's 210 mm Y.
                    base, carriage, cap = items
                    _write_3mf(
                        PRINT_DIR / "prusa" / "Pakke5_Plade1A_Base_PETG.3mf",
                        [(base[0], base[1], (115.0, 105.0))], 210.0,
                    )
                    _write_3mf(
                        PRINT_DIR / "prusa" / "Pakke5_Plade1B_Z_Vogn_og_Topkappe_PETG.3mf",
                        [(carriage[0], carriage[1], (70.0, 100.0)), (cap[0], cap[1], (170.0, 100.0))],
                        210.0,
                    )
                    total_files += 1
                else:
                    _write_3mf(out_path, items, 210.0)
            else:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(PRINT_DIR / "bambu_orca" / plate_name, out_path)
            total_files += 1
        print(f"  [OK] {plate_name:50s} | {sx:5.1f} x {sy:5.1f} mm ({len(items)} dele)")

    print("-" * 88)
    print(f"Generated {len(plates)} plates x 3 printer folders = {total_files} .3mf files.")


if __name__ == "__main__":
    main()
