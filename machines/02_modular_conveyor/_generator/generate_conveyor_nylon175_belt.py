#!/usr/bin/env python3
"""
AAMS Pakke 2: 1.75 mm Nylon Filament Hinge-Pin Belt Link Generator
Generates dedicated 1.75 mm nylon filament hinge variants of both Pakke 2 belt links:
  1. CONV_06_Chain_Link_Nylon175.stl          (Standard: Ø6.06 mm knuckle OD, Ø2.15 mm bore, Ø3.5x1.0 mm flush heat-stake cones)
  2. CONV_HD_04_Heavy_Chain_Link_Nylon175.stl (Heavy Duty: Ø6.80 mm knuckle OD, Ø2.15 mm bore, Ø3.5x1.0 mm flush heat-stake cones)

Keeps exact external pitch (15.0 mm), width (48.0 mm), and sprocket engagement geometry identical
to the metal-pin links so they run on the exact same sprockets and conveyor frame.
Also generates ready-to-print .3mf plates using the official AAMS MK4 2026.3mf profile into:
  02_print_files/{prusa,bambu_orca,creality_generic}/nylon_175_belt/
"""
from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from build123d import Box, BuildPart, BuildSketch, Cone, Cylinder, Locations, Mode, Plane, Polygon, Pos, Rot, export_step, export_stl, extrude

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
NYLON_STL_DIR = PRINT_DIR / "stl" / "nylon_175_belt"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"

# Hinge geometry constants for 1.75 mm nylon filament
NYLON_BORE_DIA = 2.15       # mm (free-running bore after FDM horizontal-hole shrinkage)
NYLON_BORE_R = NYLON_BORE_DIA / 2.0  # 1.075 mm
RECESS_OUTER_DIA = 3.50     # mm (flush heat-stake / flare cone outer diameter)
RECESS_OUTER_R = RECESS_OUTER_DIA / 2.0  # 1.75 mm
RECESS_DEPTH = 1.00         # mm (cone depth inward from outer knuckle faces at Y = +-23.3 mm)
OUTER_KNUCKLE_Y = 23.30     # mm (yc=20.4 + height/2=2.9)

SAFE_X_MIN, SAFE_X_MAX = 5.0, 215.0
SAFE_Y_MIN, SAFE_Y_MAX = 5.0, 205.0
MIN_XY_GAP = 3.0

CONTENT_TYPES_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="jpeg" ContentType="image/jpeg"/>'
    '<Default Extension="jpg" ContentType="image/jpeg"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    '<Default Extension="png" ContentType="image/png"/>'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="texture" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodeltexture"/>'
    '<Default Extension="config" ContentType="text/x.gcode"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    "</Types>"
)

RELS_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" '
    'Target="/3D/3dmodel.model" Id="rel0"/>'
    "</Relationships>"
)


def _subtract_nylon_hinge_bores(xh_list: tuple[float, ...] = (-7.5, 7.5)):
    """
    Subtract Ø2.15 mm through-bores along both hinge axes (xh = -7.5, +7.5)
    and Ø3.50 mm x 1.00 mm conical heat-stake recesses on both outer faces
    of the xh = +7.5 hinge barrel (Y = -23.3 mm and Y = +23.3 mm).
    """
    for xh in xh_list:
        with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
            Cylinder(radius=NYLON_BORE_R, height=52.0, mode=Mode.SUBTRACT)

    # Flush heat-stake cones on both outer faces of the outer hinge eyes (xh = +7.5, Y = +-23.3 mm)
    # Verified empirically: with Rot(90, 0, 0), Cone bottom_radius sits at +Y and top_radius at -Y.
    # Extend 0.20 mm past |Y|=23.3 to avoid coplanar OCCT boolean face:
    #   at |Y|=22.30: r = 1.075 mm (Ø2.15 mm)
    #   at |Y|=23.30: r = 1.750 mm (Ø3.50 mm)
    #   at |Y|=23.50: r = 1.885 mm
    over = 0.20
    cone_h = RECESS_DEPTH + over
    r_ext = RECESS_OUTER_R + over * (RECESS_OUTER_R - NYLON_BORE_R) / RECESS_DEPTH
    y_center = OUTER_KNUCKLE_Y - RECESS_DEPTH + cone_h / 2.0  # 22.90 mm

    with Locations(Pos(7.5, y_center, -1.2) * Rot(90, 0, 0)):
        Cone(bottom_radius=r_ext, top_radius=NYLON_BORE_R, height=cone_h, mode=Mode.SUBTRACT)

    with Locations(Pos(7.5, -y_center, -1.2) * Rot(90, 0, 0)):
        Cone(bottom_radius=NYLON_BORE_R, top_radius=r_ext, height=cone_h, mode=Mode.SUBTRACT)


def _d_crown_profile(x_c: float, r: float, x_flat_half: float, z_top: float, z_pin: float = -1.2):
    cham = r - x_flat_half
    return [
        (x_c - r, z_pin),
        (x_c + r, z_pin),
        (x_c + r, z_top - cham),
        (x_c + x_flat_half, z_top),
        (x_c - x_flat_half, z_top),
        (x_c - r, z_top - cham),
    ]


def build_standard_nylon175_link():
    """
    CONV_06_Chain_Link_Nylon175 (Pitch = 15.0 mm, Width = 48.0 mm):
      - Identical external slat, underside ribs, sprocket pockets, and Ø6.06 mm (r=3.03 mm) knuckles
        to CONV_06_Chain_Link, with bed-connected 45° D-crowns for zero-support flat printing.
      - Ø2.15 mm (r=1.075 mm) through-bore for 1.75 mm nylon filament (min wall = 1.955 mm >= 1.2 mm).
      - Ø3.50 mm x 1.00 mm conical flush heat-stake recesses at Y = +-23.3 mm (rim wall = 1.28 mm >= 1.2 mm).
    """
    r_eye, r_cut, z_top = 3.03, 3.23, 3.0
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.3)):
            Box(13.6, 48.0, 3.4)
        with Locations((0.0, 0.0, -1.2)):
            Box(12.4, 10.0, 2.8)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.2)):
                Box(12.8, 2.8, 2.8)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(5.2, 8.0, 8.0, mode=Mode.SUBTRACT)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=6.6, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.3))) as sk:
                Polygon(_d_crown_profile(7.5, r_cut, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=6.6, mode=Mode.SUBTRACT)
        for yc, cut_height in ((-20.9, 7.2), (-6.8, 6.2), (6.8, 6.2), (20.9, 7.2)):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=cut_height, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 0.5 * cut_height))) as sk:
                Polygon(_d_crown_profile(-7.5, r_cut, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=cut_height, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=5.8)
            with BuildSketch(Plane.XZ.offset(-(yc + 2.9))) as sk:
                Polygon(_d_crown_profile(7.5, r_eye, 2.20, z_top), align=None)
            extrude(sk.sketch, amount=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=6.2)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.1))) as sk:
                Polygon(_d_crown_profile(-7.5, r_eye, 2.20, z_top), align=None)
            extrude(sk.sketch, amount=6.2)
        _subtract_nylon_hinge_bores()
    return p.part.moved(Rot(180, 0, 90))


def build_hd_nylon175_link():
    """
    CONV_HD_04_Heavy_Chain_Link_Nylon175 (Pitch = 15.0 mm, Width = 48.0 mm):
      - Identical external thickened 3.8 mm slat, 3x stiffening ribs, sprocket pockets, and Ø6.80 mm (r=3.40 mm)
        knuckles to CONV_HD_04_Heavy_Chain_Link, with bed-connected 45° D-crowns for zero-support flat printing.
      - Ø2.15 mm (r=1.075 mm) through-bore for 1.75 mm nylon filament (min wall = 2.325 mm >= 1.2 mm).
      - Ø3.50 mm x 1.00 mm conical flush heat-stake recesses at Y = +-23.3 mm (rim wall = 1.65 mm >= 1.2 mm).
    """
    r_eye, r_cut, z_top = 3.40, 3.60, 3.40
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.5)):
            Box(13.6, 48.0, 3.8)
        with Locations((0.0, 0.0, -1.6)):
            Box(12.6, 10.4, 3.6)
        for sy in (-15.3, 15.3):
            with Locations((0.0, sy, -1.6)):
                Box(12.8, 3.0, 3.6)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(5.2, 8.0, 9.0, mode=Mode.SUBTRACT)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=6.6, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.3))) as sk:
                Polygon(_d_crown_profile(7.5, r_cut, 2.60, z_top), align=None)
            extrude(sk.sketch, amount=6.6, mode=Mode.SUBTRACT)
        for yc, cut_height in ((-20.9, 7.2), (-6.8, 6.2), (6.8, 6.2), (20.9, 7.2)):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=cut_height, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 0.5 * cut_height))) as sk:
                Polygon(_d_crown_profile(-7.5, r_cut, 2.60, z_top), align=None)
            extrude(sk.sketch, amount=cut_height, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=5.8)
            with BuildSketch(Plane.XZ.offset(-(yc + 2.9))) as sk:
                Polygon(_d_crown_profile(7.5, r_eye, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=6.2)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.1))) as sk:
                Polygon(_d_crown_profile(-7.5, r_eye, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=6.2)
        _subtract_nylon_hinge_bores()
    return p.part.moved(Rot(180, 0, 90))


def _load_aams_mk4_config(overrides: dict[str, str] | None = None) -> str:
    with zipfile.ZipFile(AAMS_MK4_PROFILE_3MF, "r") as zf:
        raw = zf.read("Metadata/Slic3r_PE.config").decode("utf-8")
    if not overrides:
        return raw
    lines: list[str] = []
    applied: set[str] = set()
    for line in raw.splitlines():
        replaced = False
        if line.startswith("; ") and " = " in line:
            key = line[2:].split(" = ", 1)[0]
            if key in overrides:
                lines.append(f"; {key} = {overrides[key]}")
                applied.add(key)
                replaced = True
        if not replaced:
            lines.append(line)
    for key, val in overrides.items():
        if key not in applied:
            lines.append(f"; {key} = {val}")
    return "\n".join(lines) + "\n"


NYLON_BELT_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "3",
    "notes": "AAMS Pakke 2 Modular Conveyor — 1.75 mm Nylon Filament Hinge Belt Links (AAMS MK4 2026 PETG, 0 support).",
})


def _load_mesh(stl_path: Path, rot_xyz_deg: tuple[float, float, float]) -> trimesh.Trimesh:
    m = trimesh.load(str(stl_path), force="mesh")
    assert m.is_watertight, f"{stl_path.name} is NOT watertight!"
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    tf = trimesh.transformations.euler_matrix(rx, ry, rz, axes="sxyz")
    m.apply_transform(tf)
    b = m.bounds
    cx, cy = (b[0][0] + b[1][0]) * 0.5, (b[0][1] + b[1][1]) * 0.5
    m.apply_translation([-cx, -cy, -b[0][2]])
    return m


def _write_3mf(filename: str, items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], config_text: str):
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")

    placed_boxes: list[tuple[str, np.ndarray]] = []
    for idx, (name, mesh, (tx, ty)) in enumerate(items, start=1):
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(idx), "type": "model", "name": name})
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        v_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in mesh.vertices:
            ET.SubElement(v_el, f"{{{ns}}}vertex", {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"})
        t_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in mesh.faces:
            ET.SubElement(t_el, f"{{{ns}}}triangle", {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))})
        ET.SubElement(build, f"{{{ns}}}item", {
            "objectid": str(idx),
            "transform": f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000",
        })
        b = mesh.bounds.copy()
        b[:, 0] += tx
        b[:, 1] += ty
        assert b[0][0] >= SAFE_X_MIN - 0.1 and b[1][0] <= SAFE_X_MAX + 0.1, f"{filename}/{name} X out of bounds: {b[:,0]}"
        assert b[0][1] >= SAFE_Y_MIN - 0.1 and b[1][1] <= SAFE_Y_MAX + 0.1, f"{filename}/{name} Y out of bounds: {b[:,1]}"
        placed_boxes.append((name, b))

    for i in range(len(placed_boxes)):
        n1, b1 = placed_boxes[i]
        for j in range(i + 1, len(placed_boxes)):
            n2, b2 = placed_boxes[j]
            dx = max(b1[0][0] - b2[1][0], b2[0][0] - b1[1][0])
            dy = max(b1[0][1] - b2[1][1], b2[0][1] - b1[1][1])
            if max(dx, dy) < MIN_XY_GAP - 0.05:
                raise AssertionError(f"{filename}: {n1} and {n2} gap too small (dx={dx:.2f}, dy={dy:.2f})")

    xml_bytes = ET.tostring(model, encoding="utf-8", xml_declaration=True)

    primary = PRINT_DIR / SLICER_DIRS[0] / "nylon_175_belt" / filename
    primary.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(primary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        zf.writestr("Metadata/Slic3r_PE.config", config_text)

    for sd in SLICER_DIRS[1:]:
        dst = PRINT_DIR / sd / "nylon_175_belt" / filename
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(primary, dst)

    all_min = np.min([b[0] for _, b in placed_boxes], axis=0)
    all_max = np.max([b[1] for _, b in placed_boxes], axis=0)
    return float(all_max[0] - all_min[0]), float(all_max[1] - all_min[1])


def main():
    NYLON_STL_DIR.mkdir(parents=True, exist_ok=True)

    std_stl = NYLON_STL_DIR / "CONV_06_Chain_Link_Nylon175.stl"
    hd_stl = NYLON_STL_DIR / "CONV_HD_04_Heavy_Chain_Link_Nylon175.stl"

    print("Building 1.75 mm nylon filament hinge belt links...")
    standard_part = build_standard_nylon175_link()
    hd_part = build_hd_nylon175_link()
    export_stl(standard_part, str(std_stl), tolerance=0.02, angular_tolerance=0.1)
    export_step(standard_part, str(std_stl.with_suffix(".step")))
    export_stl(hd_part, str(hd_stl), tolerance=0.02, angular_tolerance=0.1)
    export_step(hd_part, str(hd_stl.with_suffix(".step")))
    print(f"  [STL OK] {std_stl}")
    print(f"  [STL OK] {hd_stl}")

    std_mesh = _load_mesh(std_stl, (0, 0, 0))
    hd_mesh = _load_mesh(hd_stl, (0, 0, 0))
    print(f"  Standard link printed footprint: {std_mesh.extents[0]:.2f} x {std_mesh.extents[1]:.2f} x {std_mesh.extents[2]:.2f} mm")
    print(f"  HD link printed footprint:       {hd_mesh.extents[0]:.2f} x {hd_mesh.extents[1]:.2f} x {hd_mesh.extents[2]:.2f} mm")

    # Standard Nylon 1.75 mm plates
    std_test = [
        ("CONV_06_Chain_Link_Nylon175_Test1", std_mesh, (50.0, 80.0)),
        ("CONV_06_Chain_Link_Nylon175_Test2", std_mesh, (50.0, 112.0)),
    ]
    std_4a = [
        (f"CONV_06_Chain_Link_Nylon175_{idx + 1:02d}", std_mesh, (31.0 + (idx % 4) * 52.0, 20.0 + (idx // 4) * 26.0))
        for idx in range(26)
    ]
    std_4b = [
        (f"CONV_06_Chain_Link_Nylon175_{idx + 27:02d}", std_mesh, (31.0 + (idx % 4) * 52.0, 25.0 + (idx // 4) * 26.0))
        for idx in range(20)
    ]

    # Heavy Duty Nylon 1.75 mm plates
    hd_test = [
        ("CONV_HD_04_Heavy_Chain_Link_Nylon175_Test1", hd_mesh, (50.0, 80.0)),
        ("CONV_HD_04_Heavy_Chain_Link_Nylon175_Test2", hd_mesh, (50.0, 112.0)),
    ]
    hd_3a = [
        (f"CONV_HD_04_Heavy_Chain_Link_Nylon175_{idx + 1:02d}", hd_mesh, (31.0 + (idx % 4) * 52.0, 22.0 + (idx // 4) * 27.0))
        for idx in range(24)
    ]
    hd_3b = [
        (f"CONV_HD_04_Heavy_Chain_Link_Nylon175_{idx + 25:02d}", hd_mesh, (31.0 + (idx % 4) * 52.0, 22.0 + (idx // 4) * 27.0))
        for idx in range(22)
    ]

    specs = [
        ("Pakke2_Nylon175_Testplade_2x_Kaedeled_PETG.3mf",            std_test),
        ("Pakke2_Nylon175_Plade4A_26x_Kaedeled_Batch1_PETG.3mf",      std_4a),
        ("Pakke2_Nylon175_Plade4B_20x_Kaedeled_Batch2_PETG.3mf",      std_4b),
        ("Pakke2_Nylon175_HD_Testplade_2x_HD_Kaedeled_PETG.3mf",      hd_test),
        ("Pakke2_Nylon175_HD_Plade3A_24x_HD_Kaedeled_Batch1_PETG.3mf", hd_3a),
        ("Pakke2_Nylon175_HD_Plade3B_22x_HD_Kaedeled_Batch2_PETG.3mf", hd_3b),
    ]

    for fname, items in specs:
        sx, sy = _write_3mf(fname, items, NYLON_BELT_SLIC3R_CONFIG)
        print(f"  [3MF OK] {fname:<60} | {sx:5.1f} x {sy:5.1f} mm ({len(items):2d} parts) | 0 overlap")

    print(f"Done! Generated {len(specs)} plates x {len(SLICER_DIRS)} slicer dirs = {len(specs) * len(SLICER_DIRS)} .3mf files.")


if __name__ == "__main__":
    main()
