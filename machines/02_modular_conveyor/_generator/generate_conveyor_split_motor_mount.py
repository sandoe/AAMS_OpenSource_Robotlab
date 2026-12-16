#!/usr/bin/env python3
"""
AAMS Pakke 2: 1-Piece Zero-Support NEMA 17 Motor Mount Generator (CONV_03_Motor_Mount_0Support)
Redesigns CONV_03_Motor_Mount into a monolithic 1-piece 0-support motor-face-down printable solid:
  - Printed with motor faceplate (Y = -20.5) flat on Z_print = 0 (total height 47.00 mm).
  - Eliminates BOTH the split glue joint at peak bending and the weak 0.825 mm AntiRotLip pin ligament!
  - Continuous 42.4 x 46.0 mm rounded housing body (Y in [-14.0, +20.5]) with top/bottom 45°-safe
    diamond coupler-access/cooling windows (X in [-7.0, +7.0], Y in [-7.0, +13.0]).
  - Internal 40.6° cone (Y in [+15.5, +19.0], R = 12.2 -> 9.2 mm) replaces the 90° 608ZZ retention step,
    clearing the Ø19x25 mm shaft coupler (Y in [-7.5, +17.5]) by >= 0.98 mm radial.
  - Integral Ø10.4 mm (r = 5.2 mm) M4 ear columns + 45° corner wedges + 38.7° internal M4 seat cones
    (Y in [+15.5, +17.625], R = 3.8 -> 2.1 mm) support the X = ±25.0 mm M4 ears with >= 1.40 mm wall
    around the Ø7.6 mm M4 wrench channels and >= 3.7 mm M4x12 thread engagement.
  - 45° gable zip-tie slot at Z = -19.0 (Y in [-12.5, -7.85]) eliminates horizontal bridging ledges.
  - Integral AntiRotLip (Y in [+20.5, +26.5]) sits inside the rail flange outline (0 overhang).

Exports watertight `.stl` + `.step` (in Z = 0 print orientation) to `02_print_files/stl/motor_mount_1pc/`
and generates `Pakke2_Motorhus_1del_0Support_PETG.3mf` in `02_print_files/{bambu_orca,prusa,creality_generic}/standard/`.
"""
from __future__ import annotations

import math
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    Box,
    BuildPart,
    BuildSketch,
    Cone,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    Rot,
    export_step,
    export_stl,
    extrude,
)

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
MOTOR_1PC_DIR = PRINT_DIR / "stl" / "motor_mount_1pc"
LEGACY_SPLIT_DIR = PRINT_DIR / "stl" / "split_motor_mount_2pc"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"

if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

from generate_conveyor_300mm_occt_cad import _rounded_box, build_conveyor_motor_mount  # noqa: E402

MOTOR_FACE_Y = -20.5     # mm
EAR_COL_R = 5.20         # mm (1.40 mm radial wall around Ø7.6 mm M4 key channel)
LAYER_H = 0.20           # mm sacrificial bridge layer height (matches AAMS MK4 2026 profile)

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


def build_motor_mount_0support():
    """
    Build the monolithic 1-piece 0-support CONV_03_Motor_Mount_0Support solid,
    oriented motor-faceplate-down (Y = -20.5 -> Z_print = 0.0, total height = 47.00 mm).
    """
    # Build auxiliary Boolean tools outside the main BuildPart context so nested
    # BuildPart contexts never auto-fuse into the main solid.
    wedge_solids = []
    for ex_sign in (-1.0, 1.0):
        with BuildPart() as wedge_bp:
            with BuildSketch(Plane(origin=(0.0, 0.0, -5.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.0, 1.0))):
                Polygon(
                    [(ex_sign * 20.0, 16.5), (ex_sign * 25.0, 16.5), (ex_sign * 25.0, 15.5), (ex_sign * 20.0, 10.5)],
                    align=None,
                )
            extrude(amount=10.0)
        wedge_solids.append(wedge_bp.part)

    with BuildPart() as win_bp:
        with BuildSketch(Plane(origin=(0.0, 0.0, -24.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.0, 1.0))):
            Polygon([(-7.0, 3.0), (0.0, 13.0), (7.0, 3.0), (0.0, -7.0)], align=None)
        extrude(amount=48.0)

    with BuildPart() as zip_bp:
        with BuildSketch(Plane(origin=(0.0, 0.0, -24.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.0, 1.0))):
            Polygon([(-2.25, -12.5), (2.25, -12.5), (2.25, -10.1), (0.0, -7.85), (-2.25, -10.1)], align=None)
        extrude(amount=10.0)

    with BuildPart() as p:
        # 1. Motor faceplate at local Y in [-20.5, -14.0] (6.5 mm thick motor flange)
        _rounded_box(0.0, -17.25, 0.0, 46.0, 6.5, 46.0, r=3.5, axis="Y")

        # 2. Continuous 42.4 x 46.0 mm housing body + rail-side flange (Y in [-14.0, +20.5]) -> zero overhang
        _rounded_box(0.0, 3.25, 0.0, 42.4, 34.5, 46.0, r=3.5, axis="Y")

        # 3. M4 ears (Y in [+15.5, +20.5]) + integral Ø10.4 mm bed-connected columns + 45° corner wedges
        with Locations((0.0, 18.0, 0.0)):
            Box(50.0, 5.0, 10.0)
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, 0.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=EAR_COL_R, height=41.0)
        for ws in wedge_solids:
            p.part = p.part + ws

        # 4. Integral bottom anti-rotation support lip under CONV_01 (Y in [+20.5, +26.5])
        with Locations((0.0, 23.5, -18.5)):
            Box(36.0, 6.0, 5.0)

        # 5. Ø23.0 pilot bore + Ø24.4 coupler cage + 40.6° internal cone (Y in [+15.5, +19.0]) + Ø18.4 608ZZ lip
        with Locations(Pos(0.0, -17.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.5, height=12.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 0.25, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=12.2, height=30.5, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 17.25, 0.0) * Rot(-90, 0, 0)):
            Cone(bottom_radius=12.2, top_radius=9.2, height=3.5, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 20.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.2, height=4.0, mode=Mode.SUBTRACT)

        # 6. 4x M3x10 holes + counterbores at (±15.5, ±15.5) -> exact 6.5 mm motor flange
        for mx in (-15.5, 15.5):
            for mz in (-15.5, 15.5):
                with Locations(Pos(mx, -17.25, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.7, height=12.0, mode=Mode.SUBTRACT)
                with Locations(Pos(mx, 9.5, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.6, height=47.0, mode=Mode.SUBTRACT)

        # 7. 2x Ø4.2 mm M4 holes + 38.7° internal cone seat (Y in [+15.5, +17.625]) + Ø7.6 mm key channels
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, 18.8, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=6.4, mode=Mode.SUBTRACT)
            with Locations(Pos(ex, -2.5, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=3.8, height=36.0, mode=Mode.SUBTRACT)
            with Locations(Pos(ex, 16.5625, 0.0) * Rot(-90, 0, 0)):
                Cone(bottom_radius=3.8, top_radius=2.1, height=2.125, mode=Mode.SUBTRACT)

        # 8. Top & bottom 35°-steep diamond coupler grub-access & cooling windows (Y in [-7.0, +13.0])
        p.part = p.part - win_bp.part

        # 9. 45° gable zip-tie slot at Z = -19.0 (Y in [-12.5, -7.85])
        p.part = p.part - zip_bp.part

    # Orient motor faceplate (Y = -20.5) flat on Z_print = 0 (height = 47.00 mm)
    return p.part.moved(Pos(0.0, 0.0, -MOTOR_FACE_Y) * Rot(90, 0, 0))


def _check_overhang_area(mesh: trimesh.Trimesh, max_deg_from_vertical: float = 46.0) -> float:
    """Return total area (mm²) of downward-facing triangles above Z=0.05 steeper than max_deg_from_vertical."""
    z_thresh = -math.sin(math.radians(90.0 - max_deg_from_vertical))
    tri_z_max = mesh.vertices[mesh.faces, 2].max(axis=1)
    normals = mesh.face_normals
    mask = (tri_z_max > 0.05) & (normals[:, 2] < z_thresh)
    return float(mesh.area_faces[mask].sum())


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


MOTOR_MOUNT_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "3",
    "notes": (
        "AAMS Pakke 2 Modular Conveyor — 1-Piece Zero-Support NEMA 17 Motor Mount "
        "(CONV_03_Motor_Mount_0Support: monolithic motor-face-down print, 40.6-deg internal 608ZZ cone, "
        "35-deg top/bottom diamond coupler windows, integral M4 ear columns w/ 38.7-deg internal seat cones, "
        "45-deg gable zip-tie slot, integral AntiRotLip, AAMS MK4 2026 PETG, 0 overhang, 0 support)."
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
    MOTOR_1PC_DIR.mkdir(parents=True, exist_ok=True)

    print("Building 1-piece 0-support CONV_03_Motor_Mount_0Support (motor-face-down, Z = 0..47.0 mm)...")
    mount_0sup = build_motor_mount_0support()
    assert len(mount_0sup.solids()) == 1 and bool(mount_0sup.is_valid), "Motor mount B-Rep invalid or multi-solid!"
    bb = mount_0sup.bounding_box()
    assert abs(bb.min.Z) < 1e-4 and abs(bb.max.Z - 47.00) < 0.05, f"Unexpected Z range: {bb.min.Z:.3f}..{bb.max.Z:.3f}"

    # Verify canonical Y-length & footprint match
    canon = build_conveyor_motor_mount()
    cbb = canon.bounding_box()
    assert abs((cbb.max.Y - cbb.min.Y) - (bb.max.Z - bb.min.Z)) < 0.05

    stl_path = MOTOR_1PC_DIR / "CONV_03_Motor_Mount_0Support.stl"
    step_path = MOTOR_1PC_DIR / "CONV_03_Motor_Mount_0Support.step"
    export_stl(mount_0sup, str(stl_path), tolerance=0.02, angular_tolerance=0.1)
    export_step(mount_0sup, str(step_path))

    m = _load_mesh(stl_path)
    ext = m.extents
    ovh = _check_overhang_area(m)
    print(
        f"  [STL+STEP OK] {stl_path.name:<36} | {ext[0]:5.2f} x {ext[1]:5.2f} x {ext[2]:5.2f} mm "
        f"| watertight={m.is_watertight} | ovh(>46°)={ovh:.2f} mm² | vol={m.volume:.1f} mm³"
    )

    plate_name = "Pakke2_Motorhus_1del_0Support_PETG.3mf"
    items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_03_Motor_Mount_0Support", m, (110.0, 105.0)),
    ]
    sx, sy = _write_3mf(plate_name, items, MOTOR_MOUNT_SLIC3R_CONFIG)
    print(f"  [3MF OK] {plate_name} | {sx:.1f} x {sy:.1f} mm ({len(items)} part) | saved to {len(SLICER_DIRS)} slicer dirs")

    # Remove obsolete 2-piece split motor mount plates/bgcode/STLs replaced by 1-piece 0-support
    legacy_plate = "Pakke2_Split_Motorhus_2del_Til_Limning_PETG.3mf"
    for sd in SLICER_DIRS:
        old_3mf = PRINT_DIR / sd / "standard" / legacy_plate
        if old_3mf.exists():
            old_3mf.unlink()
    old_bg = PRINT_DIR / "prusa" / "standard" / "bgcode" / "Pakke2_Split_Motorhus_2del_Til_Limning_PETG.bgcode"
    if old_bg.exists():
        old_bg.unlink()
    if LEGACY_SPLIT_DIR.exists():
        shutil.rmtree(LEGACY_SPLIT_DIR)


if __name__ == "__main__":
    main()
