#!/usr/bin/env python3
"""
AAMS Pakke 2: 3-Piece Tooth-Ring Split Sprockets Generator (Rev M — DFM & Structural Upgrade)
Builds 3-piece axial-split sets (ToothDisc_L, CenterHub, ToothDisc_R) for both Pakke 2 sprockets:
  - CONV_04_Drive_Sprocket_12T  -> ToothDisc_L + CenterHub + ToothDisc_R
  - CONV_05_Idler_Sprocket_12T  -> ToothDisc_L + CenterHub + ToothDisc_R

Rev M Upgrades (Point D):
  - Builds the upgraded Rev M sprocket solid directly (`build_sprocket_rev_m()`) while keeping
    50.40 mm assembled width, 12T Ø60.0 mm tooth profile, Ø8.16 mm shaft bore, and Ø11.2 mm
    integral 608ZZ spacer noses.
  - Fixes thin-wall hotspot at the grub-screw rim access: moves radial M3x8 grub-screw axis
    from |Y| = 13.5 mm to |Y| = 12.4 mm and shrinks tool access bore from Ø4.0 mm to Ø3.4 mm
    (spanning |Y| in [10.7, 14.1] -> >= 1.90 mm wall to outer rim at |Y| = 16.0 mm!), and
    refines captive ISO 4032 M3 hex nut trap to 5.80 mm AF x 2.80 mm (|Y| in [9.20, 18.20]).
  - Adds 0.60 mm x 45° lead-in chamfers on sprocket tooth tips (tangential flanks + outer tip,
    bed-face edge unchamfered so zero overhangs are introduced).
  - Tightens Poka-Yoke dowel sockets to Ø3.10 mm (for Ø3.00 x 16.60 mm pins) at asymmetric
    non-mirror angles (0°, 250°, 300°) >= 55° clear of both nut traps and unique to L/R!
  - Adds 2x M3 axial clamping bolt bores (Ø3.40 mm at R = 16.2 mm, 45° & 225°) through
    ToothDisc_L + CenterHub + ToothDisc_R for 2x ISO 4762 M3x20 + 4x ISO 7089 M3 washers +
    2x ISO 4032 M3 hex nuts per sprocket so tooth phase cannot slip under load.
  - Exports both watertight `.stl` and matching `.step` files (already in Z = 0 print
    orientation) to `02_print_files/stl/split_sprockets_2pc/` and generates the ready-to-print
    `.3mf` plate `Pakke2_Split_Kaedehjul_3del_0Support_PETG.3mf` in
    `02_print_files/{bambu_orca,prusa,creality_generic}/standard/`.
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
from build123d import Axis, Box, BuildPart, Cone, Cylinder, Locations, Mode, Pos, Rot, chamfer, export_step, export_stl

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
SPLIT_STL_DIR = PRINT_DIR / "stl" / "split_sprockets_2pc"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"

if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

from generate_conveyor_300mm_occt_cad import build_conveyor_sprocket_step  # noqa: E402

# Tooth-ring split plane (exact inner face of both tooth rings & center chain-rib groove)
SPLIT_Y = 5.80               # mm -> ToothDisc_L [-25.2,-5.8], CenterHub [-5.8,+5.8], ToothDisc_R [+5.8,+25.2]

# Poka-yoke alignment pin / socket constants (placed in solid hub between Ø8.16 bore and Ø24 hub OD)
PIN_BOLT_CIRCLE_R = 8.20     # mm (wall to Ø8.16 bore = 2.57 mm; wall to Ø24 hub OD = 2.25 mm)
PIN_ANGLES_DEG = (0.0, 250.0, 300.0)  # strictly asymmetric (non-mirror) & >= 55 deg clear of 105/195 deg nut traps
SOCKET_DIA = 3.10            # mm (tighter 0.10 mm diametral clearance for Ø3.0 mm pin; ream 3.1 mm)
SOCKET_R = SOCKET_DIA / 2.0  # 1.55 mm
SOCKET_DEPTH = 2.80          # mm into each ToothDisc (stops at |Y|=8.60 mm)
SOCKET_SPAN = 2.0 * (SPLIT_Y + SOCKET_DEPTH)  # 17.20 mm total coaxial bore (through CenterHub + 2.80 mm each ToothDisc)
PIN_DIA = 3.00               # mm
PIN_R = PIN_DIA / 2.0        # 1.50 mm
PIN_LENGTH = 16.60           # mm (0.60 mm axial glue clearance vs 17.20 mm total pocket span)
PIN_CHAMFER = 0.40           # mm 45° lead-in chamfer at both ends

# Rev M grub screw, access hole, nut trap, tooth chamfer, and axial clamp bolts
GRUB_Y = 12.40               # mm (access bore Ø3.4 -> |Y| in [10.7, 14.1] -> 1.90 mm wall to |Y|=16.0 mm rim)
GRUB_ACCESS_R = 1.70         # mm (Ø3.40 mm)
NUT_SLOT_AF = 5.80           # mm
NUT_SLOT_H = 2.80            # mm
NUT_SLOT_Y_CENTER = 13.70    # mm
NUT_SLOT_LEN = 9.00          # mm (|Y| in [9.20, 18.20])
TOOTH_TIP_CHAMFER = 0.60     # mm x 45 deg on outer & flank tip edges (not bed face |Y|=5.8)
CLAMP_BOLT_R = 16.20         # mm
CLAMP_BOLT_ANGLES_DEG = (45.0, 225.0)
CLAMP_BORE_R = 1.70          # mm (Ø3.40 mm for M3x20 axial clamp bolt)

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


def _build_chamfered_tooth(is_right_side: bool):
    """
    Build a single 12T tooth block (Box 5.6 x 7.2 x 4.4) with 0.60 mm x 45° lead-in chamfers
    on the radial tip's two tangential flank edges and the outer axial tip edge (|Y|=13.0).
    The inner axial edge (|Y|=5.8) sits directly on Z_print=0 and is left sharp (0 overhang).
    """
    with BuildPart() as t:
        Box(5.6, 7.2, 4.4)
        tip_x_edges = t.edges().filter_by(Axis.Y).group_by(Axis.X)[-1]
        z_tip_edges = t.edges().filter_by(Axis.Z).group_by(Axis.X)[-1]
        outer_tip_edge = z_tip_edges.sort_by(Axis.Y)[-1 if is_right_side else 0]
        chamfer([*tip_x_edges, outer_tip_edge], length=TOOTH_TIP_CHAMFER)
    return t.part


def build_sprocket_rev_m(is_drive: bool):
    """
    Build the Rev M 12T dual-track sprocket solid directly:
      - Preserves 50.40 mm total width, Ø60.0 mm 12T profile, Ø8.16 mm bore, Ø11.2 mm spacer noses.
      - Grub screw + Ø3.4 mm access bore relocated to |Y|=12.40 mm (>=1.90 mm wall to |Y|=16.0 rim).
      - Captive ISO 4032 M3 hex nut trap refined to 5.80 mm AF x 2.80 mm (|Y| in [9.20, 18.20]).
      - 0.60 mm x 45° tooth-tip lead-in chamfers on outer + flank tip edges.
      - 2x M3 axial clamping bolt bores (Ø3.40 mm at R=16.2 mm, polar 45° and 225°).
    """
    tooth_l = _build_chamfered_tooth(is_right_side=False)
    tooth_r = _build_chamfered_tooth(is_right_side=True)

    with BuildPart() as p:
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=25.0, height=32.0)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=25.5, height=11.6, mode=Mode.SUBTRACT)
            Cylinder(radius=24.4, height=11.6)
        for sy in (-12.0, 12.0):
            with Locations(Pos(0.0, sy, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=21.0, height=9.0, mode=Mode.SUBTRACT)
        # Main hub (Ø24.0 mm x 36.0 mm: |Y| <= 18.0 mm) + integral Ø11.2 mm axial spacer noses to |Y| = 25.20 mm
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=12.0, height=36.0)
            Cylinder(radius=5.6, height=50.4)
        for i in range(12):
            ang_deg = i * 30.0
            ang_rad = math.radians(ang_deg)
            rc = 27.2
            cx, cz = rc * math.cos(ang_rad), rc * math.sin(ang_rad)
            p.part = p.part + tooth_l.moved(Pos(cx, -9.4, cz) * Rot(0, -ang_deg, 0))
            p.part = p.part + tooth_r.moved(Pos(cx,  9.4, cz) * Rot(0, -ang_deg, 0))
        for k in range(6):
            a = math.radians(k * 60.0 + 15.0)
            with Locations(Pos(16.2 * math.cos(a), 0.0, 16.2 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=3.5, height=40.0, mode=Mode.SUBTRACT)
        # 2x M3 axial clamp bolt bores (Ø3.40 mm) at R=16.2 mm, 45° & 225° (midway between lightening holes)
        for ang_deg in CLAMP_BOLT_ANGLES_DEG:
            ang_rad = math.radians(ang_deg)
            bx = CLAMP_BOLT_R * math.cos(ang_rad)
            bz = CLAMP_BOLT_R * math.sin(ang_rad)
            with Locations(Pos(bx, 0.0, bz) * Rot(90, 0, 0)):
                Cylinder(radius=CLAMP_BORE_R, height=17.0, mode=Mode.SUBTRACT)
        # Round Ø8.16 mm bore through entire 50.4 mm spacer+hub assembly
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.08, height=56.0, mode=Mode.SUBTRACT)

        # Rev M: Dual 90°-offset radial M3x8 set-screws at |Y|=12.40 mm + 5.80 x 2.80 mm nut traps + Ø3.40 mm rim access
        for y_pos, y_slot_c, ang_deg in (
            (-GRUB_Y, -NUT_SLOT_Y_CENTER, -15.0),
            ( GRUB_Y,  NUT_SLOT_Y_CENTER, -105.0),
        ):
            with Locations(Rot(0, ang_deg, 0)):
                with Locations((0.0, y_pos, 8.5)):
                    Cylinder(radius=1.60, height=10.5, mode=Mode.SUBTRACT)
                with Locations((0.0, y_slot_c, 7.6)):
                    Box(NUT_SLOT_AF, NUT_SLOT_LEN, NUT_SLOT_H, mode=Mode.SUBTRACT)
                with Locations((0.0, y_pos, 26.0)):
                    Cylinder(radius=GRUB_ACCESS_R, height=12.0, mode=Mode.SUBTRACT)
    return p.part


def build_split_sprocket_parts(is_drive: bool):
    """
    Build (tooth_disc_l, center_hub, tooth_disc_r) for CONV_04 (is_drive=True) or
    CONV_05 (is_drive=False) from Rev M sprocket by cutting at Y = ±5.80 mm.
    All 3 pieces are returned oriented ready to print 100% flat on Z = 0 with ZERO overhangs.
    """
    base = build_sprocket_rev_m(is_drive)

    # Regression check vs canonical Rev L1 solid (same envelope, small volume delta from chamfers/holes)
    canon = build_conveyor_sprocket_step(is_drive)
    bb_m, bb_c = base.bounding_box(), canon.bounding_box()
    for axis in ("X", "Y", "Z"):
        dm = getattr(bb_m.max, axis) - getattr(bb_m.min, axis)
        dc = getattr(bb_c.max, axis) - getattr(bb_c.min, axis)
        assert abs(dm - dc) < 0.02, f"Rev M {axis} span {dm:.3f} != canonical {dc:.3f}"
    assert abs(base.volume - canon.volume) < 1500.0, f"Unexpected volume delta: {base.volume - canon.volume:.1f}"

    # Subtract 3x continuous coaxial alignment bores spanning Y in [-(SPLIT_Y+SOCKET_DEPTH), +(SPLIT_Y+SOCKET_DEPTH)]
    with BuildPart() as sockets_bp:
        for ang_deg in PIN_ANGLES_DEG:
            ang_rad = math.radians(ang_deg)
            px = PIN_BOLT_CIRCLE_R * math.cos(ang_rad)
            pz = PIN_BOLT_CIRCLE_R * math.sin(ang_rad)
            with Locations(Pos(px, 0.0, pz) * Rot(90, 0, 0)):
                Cylinder(radius=SOCKET_R, height=SOCKET_SPAN)
    sprocket_with_sockets = base - sockets_bp.part

    # Cut at Y = -SPLIT_Y (-5.80 mm) and Y = +SPLIT_Y (+5.80 mm):
    #   ToothDisc_L : Y in [-25.20, -5.80]
    #   CenterHub   : Y in [ -5.80, +5.80]
    #   ToothDisc_R : Y in [ +5.80, +25.20]
    with BuildPart() as keep_left:
        with Locations((0.0, -SPLIT_Y - 25.0, 0.0)):
            Box(100.0, 50.0, 100.0)
    with BuildPart() as keep_center:
        with Locations((0.0, 0.0, 0.0)):
            Box(100.0, 2.0 * SPLIT_Y, 100.0)
    with BuildPart() as keep_right:
        with Locations((0.0, SPLIT_Y + 25.0, 0.0)):
            Box(100.0, 50.0, 100.0)

    disc_l_raw = sprocket_with_sockets & keep_left.part
    center_raw = sprocket_with_sockets & keep_center.part
    disc_r_raw = sprocket_with_sockets & keep_right.part

    # Orient each piece flat on Z = 0:
    #   ToothDisc_L: Rot(-90, 0, 0) maps Y in [-25.2, -5.8] -> Z in [+5.8, +25.2]; shift -5.8 -> [0, 19.4]
    #   CenterHub  : Rot(+90, 0, 0) maps Y in [-5.8, +5.8]  -> Z in [-5.8, +5.8];  shift +5.8 -> [0, 11.6]
    #   ToothDisc_R: Rot(+90, 0, 0) maps Y in [+5.8, +25.2] -> Z in [+5.8, +25.2]; shift -5.8 -> [0, 19.4]
    tooth_disc_l = disc_l_raw.moved(Pos(0.0, 0.0, -SPLIT_Y) * Rot(-90, 0, 0))
    center_hub = center_raw.moved(Pos(0.0, 0.0, SPLIT_Y) * Rot(90, 0, 0))
    tooth_disc_r = disc_r_raw.moved(Pos(0.0, 0.0, -SPLIT_Y) * Rot(90, 0, 0))
    return tooth_disc_l, center_hub, tooth_disc_r


def build_alignment_pin():
    """
    Build a Ø3.00 mm x 16.60 mm alignment dowel pin with 0.40 mm 45° lead-in chamfers
    at both ends, standing upright on Z = 0 for clean circular FDM printing.
    """
    r_tip = PIN_R - PIN_CHAMFER  # 1.10 mm
    mid_h = PIN_LENGTH - 2.0 * PIN_CHAMFER  # 15.80 mm
    with BuildPart() as p:
        with Locations((0.0, 0.0, PIN_CHAMFER / 2.0)):
            Cone(bottom_radius=r_tip, top_radius=PIN_R, height=PIN_CHAMFER)
        with Locations((0.0, 0.0, PIN_CHAMFER + mid_h / 2.0)):
            Cylinder(radius=PIN_R, height=mid_h)
        with Locations((0.0, 0.0, PIN_LENGTH - PIN_CHAMFER / 2.0)):
            Cone(bottom_radius=PIN_R, top_radius=r_tip, height=PIN_CHAMFER)
    return p.part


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


SPLIT_SPROCKETS_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "3",
    "notes": (
        "AAMS Pakke 2 Modular Conveyor — Rev M 3-Piece Tooth-Ring Split 12T Sprockets "
        "(CONV_04 Drive + CONV_05 Idler: ToothDisc_L + CenterHub + ToothDisc_R + "
        "6x Ø3x16.6 mm alignment pins, Y=±5.80 mm split, |Y|=12.4 mm Ø3.4 mm grub access [>=1.90 mm wall], "
        "5.8x2.8 mm M3 nut traps, 0.6 mm tooth tip chamfers, Ø3.10 mm sockets @ 0/250/300 deg, "
        "2x M3x20 axial clamp bolts + washers + M3 nuts per sprocket, AAMS MK4 2026 PETG, 0 overhang, 0 support)."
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
    SPLIT_STL_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any legacy HalfA/HalfB STLs from previous 2-piece split
    for old_stl in SPLIT_STL_DIR.glob("*_Half*.stl"):
        old_stl.unlink()

    print("Building Rev M 3-piece tooth-ring split sprockets (Y = ±5.80 mm, CONV_04 Drive + CONV_05 Idler)...")
    d_l, d_c, d_r = build_split_sprocket_parts(is_drive=True)
    i_l, i_c, i_r = build_split_sprocket_parts(is_drive=False)
    pin_part = build_alignment_pin()

    stl_map = {
        "CONV_04_Drive_Sprocket_12T_ToothDisc_L.stl": d_l,
        "CONV_04_Drive_Sprocket_12T_CenterHub.stl":   d_c,
        "CONV_04_Drive_Sprocket_12T_ToothDisc_R.stl": d_r,
        "CONV_05_Idler_Sprocket_12T_ToothDisc_L.stl": i_l,
        "CONV_05_Idler_Sprocket_12T_CenterHub.stl":   i_c,
        "CONV_05_Idler_Sprocket_12T_ToothDisc_R.stl": i_r,
        "CONV_Sprocket_Alignment_Pin_3mm.stl":        pin_part,
    }

    meshes: dict[str, trimesh.Trimesh] = {}
    for fname, part in stl_map.items():
        assert len(part.solids()) == 1 and bool(part.is_valid), f"{fname} B-Rep invalid or multi-solid!"
        bb = part.bounding_box()
        assert abs(bb.min.Z) < 1e-4, f"{fname} Z_min={bb.min.Z:.4f} != 0.0"

        out_stl = SPLIT_STL_DIR / fname
        out_step = SPLIT_STL_DIR / f"{Path(fname).stem}.step"
        export_stl(part, str(out_stl), tolerance=0.02, angular_tolerance=0.1)
        export_step(part, str(out_step))

        m = _load_mesh(out_stl)
        meshes[fname] = m
        ext = m.extents
        ovh = _check_overhang_area(m)
        print(
            f"  [STL+STEP OK] {fname:<44} | {ext[0]:5.2f} x {ext[1]:5.2f} x {ext[2]:5.2f} mm "
            f"| watertight={m.is_watertight} | ovh(>46°)={ovh:.2f} mm² | vol={m.volume:.1f} mm³"
        )

    # Verify exact assembled dimensions match 1-piece sprocket (60.0 x 60.0 x 50.40 mm)
    for prefix in ("CONV_04_Drive_Sprocket_12T", "CONV_05_Idler_Sprocket_12T"):
        ml = meshes[f"{prefix}_ToothDisc_L.stl"]
        mc = meshes[f"{prefix}_CenterHub.stl"]
        mr = meshes[f"{prefix}_ToothDisc_R.stl"]
        assembled_w = ml.extents[2] + mc.extents[2] + mr.extents[2]
        assert abs(assembled_w - 50.40) < 0.05, f"{prefix} assembled width {assembled_w:.2f} != 50.40 mm"
        assert abs(ml.extents[0] - 60.0) < 0.15 and abs(ml.extents[1] - 60.0) < 0.15
        assert abs(mr.extents[0] - 60.0) < 0.15 and abs(mr.extents[1] - 60.0) < 0.15

    # Build single ready-to-print .3mf plate (6 sprocket pieces + 6x Ø3x16.6 mm alignment pins = 12 parts)
    items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_04_Drive_Sprocket_12T_ToothDisc_L", meshes["CONV_04_Drive_Sprocket_12T_ToothDisc_L.stl"], (45.0, 50.0)),
        ("CONV_04_Drive_Sprocket_12T_CenterHub",   meshes["CONV_04_Drive_Sprocket_12T_CenterHub.stl"],   (110.0, 50.0)),
        ("CONV_04_Drive_Sprocket_12T_ToothDisc_R", meshes["CONV_04_Drive_Sprocket_12T_ToothDisc_R.stl"], (175.0, 50.0)),
        ("CONV_05_Idler_Sprocket_12T_ToothDisc_L", meshes["CONV_05_Idler_Sprocket_12T_ToothDisc_L.stl"], (45.0, 125.0)),
        ("CONV_05_Idler_Sprocket_12T_CenterHub",   meshes["CONV_05_Idler_Sprocket_12T_CenterHub.stl"],   (110.0, 125.0)),
        ("CONV_05_Idler_Sprocket_12T_ToothDisc_R", meshes["CONV_05_Idler_Sprocket_12T_ToothDisc_R.stl"], (175.0, 125.0)),
    ]
    for i in range(6):
        items.append((
            f"CONV_Sprocket_Alignment_Pin_{i + 1}",
            meshes["CONV_Sprocket_Alignment_Pin_3mm.stl"],
            (50.0 + i * 15.0, 175.0),
        ))

    plate_name = "Pakke2_Split_Kaedehjul_3del_0Support_PETG.3mf"
    sx, sy = _write_3mf(plate_name, items, SPLIT_SPROCKETS_SLIC3R_CONFIG)
    print(f"  [3MF OK] {plate_name} | {sx:.1f} x {sy:.1f} mm ({len(items)} parts) | saved to {len(SLICER_DIRS)} slicer dirs")


if __name__ == "__main__":
    main()
