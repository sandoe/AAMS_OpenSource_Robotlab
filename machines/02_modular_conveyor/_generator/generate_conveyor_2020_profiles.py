#!/usr/bin/env python3
"""
AAMS Pakke 2: 3D-Printable 20x20x188 mm 2020 T-Slot Profile Generator
Builds a clean, watertight, zero-support 2020 T-slot profile (CONV_2020_Profile_188mm.stl)
oriented upright along +Z (Z in [0, 188] mm) and a ready-to-print Prusa MK4 plate with
2x upright profiles (`Pakke2_2x_2020_Profil_188mm_PETG.3mf`, brim_width=5, support_material=0).

Geometry:
  - Outer cross-section: 20.0 x 20.0 mm with 1.0 mm corner chamfers, height 188.0 mm (along Z)
  - 4x standard 2020 T-slots (6.2 mm opening, 10.10 mm inner pocket, 5.5 mm depth)
    with 2.0 mm vertical pocket walls (y in [6.20, 8.20]) for Series-20 M4 hammer/beveled T-nuts,
    1.80 mm outer lip thickness, and 45° printable chamfers on 1.63 mm diagonal webs
  - Center axial bore: Ø4.8 mm flat-to-flat octagon (45° printable) for M5 end-tapping

Exports:
  - STL/STEP: 02_print_files/stl/profiles_2020/CONV_2020_Profile_188mm.{stl,step}
  - 3MF: 02_print_files/{bambu_orca,prusa,creality_generic}/standard/Pakke2_2x_2020_Profil_188mm_PETG.3mf
"""
from __future__ import annotations

import math
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    BuildLine,
    BuildPart,
    BuildSketch,
    Mode,
    Plane,
    Polygon,
    Polyline,
    RegularPolygon,
    Rot,
    export_step,
    export_stl,
    extrude,
    make_face,
)

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
PROFILES_STL_DIR = PRINT_DIR / "stl" / "profiles_2020"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"

# 2020 T-slot profile parameters (mm)
PROFILE_WIDTH = 20.0
PROFILE_HALF = PROFILE_WIDTH / 2.0  # 10.0 mm


def _load_profile_length() -> float:
    params_text = (GEN_DIR / "conveyor_params.yaml").read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError:
        compact = re.search(
            r"^  version_s_300mm_compact:\s*\n(?P<body>(?:[ \t]{4,}[^\n]*\n|\n)*)",
            params_text, re.MULTILINE,
        )
        match = re.search(
            r"^    vslot_2020_length_mm:\s*([0-9]+(?:\.[0-9]+)?)",
            compact["body"], re.MULTILINE,
        ) if compact else None
        if match is None:
            raise ValueError("Missing compact vslot_2020_length_mm in conveyor_params.yaml")
        return float(match[1])
    params = yaml.safe_load(params_text)
    return float(params["versions"]["version_s_300mm_compact"]["vslot_2020_length_mm"])


PROFILE_LENGTH = _load_profile_length()
CORNER_CHAMFER = 1.0

SLOT_OPENING = 6.2        # ±3.1 mm
SLOT_POCKET_WIDTH = 10.10  # ±5.05 mm
SLOT_DEPTH = 5.5          # floor at 4.5 mm from center
LIP_THICKNESS = 1.80      # outer lip from 10.0 to 8.20 mm
CENTER_BORE_FLATS = 4.8   # Ø4.8 mm flat-to-flat octagon for M5 end-tapping

# MK4 bed bounds (250 x 210 mm), minimum 5 mm margins
SAFE_X_MIN, SAFE_X_MAX = 5.0, 245.0
SAFE_Y_MIN, SAFE_Y_MAX = 5.0, 205.0
MIN_XY_GAP = 10.0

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


def _rotate_2d(pts: list[tuple[float, float]], deg: float) -> list[tuple[float, float]]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def build_2020_profile(length_mm=PROFILE_LENGTH):
    """
    Build a 20x20 mm 2020 T-slot profile of length_mm, oriented upright along +Z:
      X in [-10.0, +10.0], Y in [-10.0, +10.0], Z in [0.0, length_mm].
    """
    h = PROFILE_HALF
    c = CORNER_CHAMFER
    outer_pts = [
        (-h + c, -h),
        (h - c, -h),
        (h, -h + c),
        (h, h - c),
        (h - c, h),
        (-h + c, h),
        (-h, h - c),
        (-h, -h + c),
    ]

    # Single T-slot cutout on the +Y face (opening at y = +10.0, extended to +10.5 for clean boolean)
    sx = SLOT_OPENING / 2.0        # 3.10 mm
    px = SLOT_POCKET_WIDTH / 2.0   # 5.05 mm
    y_lip = h - LIP_THICKNESS      # 8.20 mm
    y_chamfer = 6.20               # sqrt(2) * (6.20 - 5.05) = 1.626 mm diagonal web; 2.0 mm vertical pocket wall
    y_floor = h - SLOT_DEPTH       # 4.50 mm
    x_floor = px - (y_chamfer - y_floor)  # 3.35 mm (45° diagonal web chamfer)

    slot_pts_plus_y = [
        (-sx, h + 0.5),
        (-sx, y_lip),
        (-px, y_lip),
        (-px, y_chamfer),
        (-x_floor, y_floor),
        (x_floor, y_floor),
        (px, y_chamfer),
        (px, y_lip),
        (sx, y_lip),
        (sx, h + 0.5),
    ]

    # Octagon circumscribed radius for flat-to-flat = CENTER_BORE_FLATS (4.8 mm)
    bore_r_outer = (CENTER_BORE_FLATS / 2.0) / math.cos(math.pi / 8.0)

    # Sketch in XY plane, extrude along +Z -> Z in [0.0, length_mm] upright for 0-overhang printing
    with BuildPart() as bp:
        with BuildSketch(Plane.XY) as sk:
            Polygon(*outer_pts, align=None)
            for angle in (0.0, 90.0, 180.0, 270.0):
                pts = _rotate_2d(slot_pts_plus_y, angle)
                Polygon(*pts, align=None, mode=Mode.SUBTRACT)
            RegularPolygon(radius=bore_r_outer, side_count=8, rotation=22.5, mode=Mode.SUBTRACT)
        extrude(amount=length_mm)

    part = bp.part.moved(Rot(0, 0, 0))
    bb = part.bounding_box()
    part = part.translate((0.0, 0.0, -bb.min.Z))
    return part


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


PROFILE_2020_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "5",
    "notes": (
        f"AAMS Pakke 2 Modular Conveyor — 2x 3D-Printable 2020 T-Slot Profile (20x20x{PROFILE_LENGTH:g} mm upright, "
        "1.63 mm diagonal webs, 2.0 mm vertical pocket wall, Ø4.8 mm octagonal M5 end-tap bore, AAMS MK4 2026 PETG, "
        "brim_width=5, support_material=0)."
    ),
})


def _load_mesh(stl_path: Path) -> trimesh.Trimesh:
    m = trimesh.load(str(stl_path), force="mesh")
    assert m.is_watertight, f"{stl_path.name} is NOT watertight!"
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

    primary = PRINT_DIR / SLICER_DIRS[0] / "standard" / filename
    primary.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(primary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        zf.writestr("Metadata/Slic3r_PE.config", config_text)

    for sd in SLICER_DIRS[1:]:
        dst = PRINT_DIR / sd / "standard" / filename
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(primary, dst)

    all_min = np.min([b[0] for _, b in placed_boxes], axis=0)
    all_max = np.max([b[1] for _, b in placed_boxes], axis=0)
    return float(all_max[0] - all_min[0]), float(all_max[1] - all_min[1])


def main():
    PROFILES_STL_DIR.mkdir(parents=True, exist_ok=True)

    old_artifacts = [
        PROFILES_STL_DIR / "CONV_2020_Profile_240mm.stl",
        PROFILES_STL_DIR / "CONV_2020_Profile_240mm.step",
        *(PRINT_DIR / sd / "standard" / "Pakke2_2x_2020_Profil_240mm_PETG.3mf" for sd in SLICER_DIRS),
        PRINT_DIR / "prusa" / "standard" / "bgcode" / "Pakke2_2x_2020_Profil_240mm_PETG.bgcode",
    ]
    for old_path in old_artifacts:
        old_path.unlink(missing_ok=True)

    len_tag = f"{int(round(PROFILE_LENGTH))}mm"
    print(f"Building 20x20x{PROFILE_LENGTH:g} mm 3D-printable 2020 T-slot profile...")
    profile_part = build_2020_profile()

    stl_path = PROFILES_STL_DIR / f"CONV_2020_Profile_{len_tag}.stl"
    export_stl(profile_part, str(stl_path), tolerance=0.02, angular_tolerance=0.1)

    export_step(profile_part, str(PROFILES_STL_DIR / f"CONV_2020_Profile_{len_tag}.step"))

    m = _load_mesh(stl_path)
    ext = m.extents
    assert abs(ext[0] - 20.0) < 0.05, f"Expected X=20.0 mm, got {ext[0]:.2f}"
    assert abs(ext[1] - 20.0) < 0.05, f"Expected Y=20.0 mm, got {ext[1]:.2f}"
    assert abs(ext[2] - PROFILE_LENGTH) < 0.05, f"Expected Z={PROFILE_LENGTH:g} mm, got {ext[2]:.2f}"
    print(
        f"  [STL OK] {stl_path.name:<30} | {ext[0]:5.2f} x {ext[1]:5.2f} x {ext[2]:6.2f} mm "
        f"| watertight={m.is_watertight} | vol={m.volume:.1f} mm³"
    )

    # 2x profiles upright along Z: centered at (95.0, 105.0) and (155.0, 105.0) (40 mm gap, roomy for 5 mm brim)
    items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        (f"CONV_2020_Profile_{len_tag}_1", m, (95.0, 105.0)),
        (f"CONV_2020_Profile_{len_tag}_2", m, (155.0, 105.0)),
    ]

    plate_name = f"Pakke2_2x_2020_Profil_{len_tag}_PETG.3mf"
    sx, sy = _write_3mf(plate_name, items, PROFILE_2020_SLIC3R_CONFIG)
    print(
        f"  [3MF OK] {plate_name} | {sx:.1f} x {sy:.1f} mm ({len(items)} parts) "
        f"| saved to {len(SLICER_DIRS)} slicer dirs"
    )


if __name__ == "__main__":
    main()
