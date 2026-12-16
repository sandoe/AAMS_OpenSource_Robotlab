#!/usr/bin/env python3
"""
AAMS Pakke 2: 100% Flat, ZERO-Support Frame Side Plates Generator
(CONV_01A_Frame_Side_L_Front, CONV_01B_Frame_Side_L_Rear,
 CONV_02A_Frame_Side_R_Front, CONV_02B_Frame_Side_R_Rear)

Eliminates all "support hell" (thin fused underside supports & overhanging inner features)
so all 4 frame side plates + flat glue-on sub-pieces print 100% flat on Z = 0 with
ZERO support (`support_material = 0`) and ZERO overhang warnings in PrusaSlicer 2.9.6,
while preserving 100% mechanical compatibility with bearings, tensioners, motor mount,
cross braces, 2020 V-slot legs, FC-03 sensor, and chain belt.

Architecture (all 4 main plates print OUTER face y_out = +3.5 flat on Z = 0):
  1. Main Frame Side Plates (4x: CONV_01A, CONV_01B, CONV_02A, CONV_02B):
     - Outer face (y_out = +3.5) is 100% coplanar on Z = 0.
     - Inner upper chain glide shelf (z in [8.0, 25.15]) extended flush to y_out = +3.5
       so it sits 100% flat on Z = 0 (no floating 3.5 mm shelf above z = 16.0).
     - Rear M3 pull-screw spotface boss clipped flush to y_out in [-3.5, +3.5].
     - Outer cosmetic hex-truss step omitted (clean vertical hex-truss through-windows).
     - Modular square butt joint + integral 2D XZ dovetail key (full 7.0 mm web thickness,
       0.15 mm side clearance, 0.4 mm x 45° bed-side elephant-foot chamfer) joined by a
       bolt-on Inner Splice Fishplate (34.0 x 25.0 x 4.5 mm, 4x M4 at x = jx ± 10.0 mm,
       1.60 mm hex nut pocket floor) seated in an inner glide-overhang recess.
     - 0.5 mm x 15° lead-in chamfer on 01B/02B/01M/02M upper glide edges (z = +25.15).
     - Drive 608ZZ bearing bore (CONV_01A/02A) and Idler tensioner pocket (CONV_01B/02B)
       are clean vertical through-pockets (0 overhang), backed by flat glue-on inner
       retaining plates.
  2. Flat Glue-On Sub-Pieces (all 100% flat on Z = 0, ZERO overhangs):
     - 4x VSlot_Shelf (split at y_out = +3.5, printed with top face z = -8.0 on Z = 0,
       alignment tongue on top; aligned with 2x Ø3.0 mm Poka-Yoke dowel pins each).
     - 1x CONV_02B_FC03_Bracket (split at y_out = +3.5, printed with top face z = -5.4
       on Z = 0, twin stiffening ribs + 6.0 mm dowel flange on top; aligned with 2x Ø3.0 mm Poka-Yoke dowel pins).
     - 2x Lap_Splice_Plate (Left & Right, 34.0 x 25.0 x 4.5 mm, with 4x M4 holes + hex nut pockets).
     - 2x Drive_Bearing_Retainer (OD Ø26.0 mm, ID Ø17.6 mm, H = 1.6 mm).
     - 2x Idler_Tensioner_Retainer (40.5 x 31.6 x 1.6 mm with Ø17.6 mm travel slot).
     - 10x Dowel_Pin_3mm (Ø3.00 x 5.40 mm double-chamfered Poka-Yoke dowel pins).

Exports watertight STLs to `02_print_files/stl/flat_frames_0support/` and packs
`Pakke2_RammeSider_0Support_PETG.3mf` into `02_print_files/{bambu_orca,prusa,creality_generic}/standard/`.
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
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Cone,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
    Rot,
    SlotOverall,
    chamfer,
    export_step,
    export_stl,
    extrude,
)

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
OUT_STL_DIR = PRINT_DIR / "stl" / "flat_frames_0support"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"

if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

from generate_conveyor_300mm_occt_cad import CENTER_DIST, GANTRY_X, M4_HEX_AF  # noqa: E402

# Poka-Yoke alignment dowel pin constants
SOCKET_DIA = 3.35        # mm (0.35 mm diametral clearance for Ø3.0 mm pin)
SOCKET_R = SOCKET_DIA / 2.0
SOCKET_DEPTH = 3.0       # mm into each side (6.0 mm total span)
PIN_DIA = 3.00           # mm
PIN_R = PIN_DIA / 2.0
PIN_CHAMFER = 0.40       # mm 45° lead-in chamfer at both ends
PIN_LENGTH = 5.40        # mm (0.60 mm axial glue clearance vs 6.0 mm total span)

# Prusa MK4 250 x 210 mm safe print bed bounds
SAFE_X_MIN, SAFE_X_MAX = 4.0, 246.0
SAFE_Y_MIN, SAFE_Y_MAX = 4.0, 206.0
MIN_XY_GAP = 2.5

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


def _hex_pocket_along_y(x_c: float, y_c: float, z_c: float, af: float, depth: float, rotation: float = 0.0):
    r_circ = af / (3.0 ** 0.5)
    pln = Plane(
        origin=(x_c, y_c - 0.5 * depth, z_c),
        x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0),
    )
    with BuildSketch(pln) as sk:
        RegularPolygon(radius=r_circ, side_count=6, rotation=rotation)
    extrude(sk.sketch, amount=depth, mode=Mode.SUBTRACT)


def _add_puzzle_key(jx: float, male: bool):
    """Integral 2D XZ puzzle-tab key (full 7.0 mm web, z in [-9.15, +3.15], 0.15 mm clearance).

    90-degree neck + rounded T-head ensures >= 1.75 mm walls everywhere and 0 sharp corners.
    """
    z_c = -3.0
    if male:
        with BuildSketch(Plane.XZ.offset(-3.5)) as sk:
            with Locations((jx + 0.5, z_c)):
                Rectangle(4.0, 7.0)
            with Locations((jx + 3.80, z_c)):
                RectangleRounded(3.80, 12.00, 1.80)
        extrude(sk.sketch, amount=7.0, mode=Mode.ADD)
    else:
        with BuildSketch(Plane.XZ.offset(-3.5)) as sk:
            with Locations((jx + 1.0, z_c)):
                Rectangle(3.0, 7.30)
            with Locations((jx + 3.80, z_c)):
                RectangleRounded(4.10, 12.30, 1.95)
        extrude(sk.sketch, amount=7.0, mode=Mode.SUBTRACT)


def _apply_joint_elephant_foot_chamfer(part, joint_xs: tuple[float, ...]):
    """Apply 0.4 mm x 45 deg elephant-foot chamfer to bed-side (Z=0) edges near joint x."""
    bed_joint_edges = [
        e
        for e in part.edges()
        if abs(e.center().Z) < 0.05 and any(abs(e.center().X - jx) < 7.0 for jx in joint_xs)
    ]
    if bed_joint_edges:
        part = chamfer(bed_joint_edges, length=0.4)
    return part


def _shelf_clamp_bore(x_c: float, y_sign: float):
    """Horizontal M3 clearance bore with a 45° roof toward canonical -Z."""
    r = 1.6
    tangent = r / math.sqrt(2.0)
    z_c = -11.2
    with Locations(Pos(x_c, y_sign * 7.35, z_c) * Rot(90, 0, 0)):
        Cylinder(radius=r, height=8.7, mode=Mode.SUBTRACT)
    # Plane.XZ has local y_dir = +Z and normal -Y; span |Y| in [3.0, 11.7].
    y_max = 11.7 if y_sign > 0 else -3.0
    with BuildSketch(Plane.XZ.offset(-y_max)) as sk:
        Polygon(
            (x_c - tangent, z_c - tangent),
            (x_c, z_c - r * math.sqrt(2.0)),
            (x_c + tangent, z_c - tangent),
            align=None,
        )
    extrude(sk.sketch, amount=8.7, mode=Mode.SUBTRACT)


def _orient_outer_down(part, y_sign: float):
    """
    Rotate a canonical frame side rail so its outer wall plane (y = y_sign * 3.5)
    lies 100% flat on Z = 0, with the inner side pointing up (+Z).
    """
    # If y_sign < 0 (Left): outer face is y = -3.5.
    #   Rot(+90, 0, 0) maps (x, y, z) -> (x, -z, y), so y = -3.5 -> Z = -3.5, inner y = +6.5 -> Z = +6.5.
    #   Shift Z by +3.5 -> outer face at Z = 0.0, inner at Z = +10.0.
    # If y_sign > 0 (Right): outer face is y = +3.5.
    #   Rot(-90, 0, 0) maps (x, y, z) -> (x, z, -y), so y = +3.5 -> Z = -3.5, inner y = -6.5 -> Z = +6.5.
    #   Shift Z by +3.5 -> outer face at Z = 0.0, inner at Z = +10.0.
    rot = Rot(90, 0, 0) if y_sign < 0 else Rot(-90, 0, 0)
    return part.moved(Pos(0.0, 0.0, 3.5) * rot)


def build_flat_frame_side(y_sign: float, half_mode: str):
    """
    Build a 100% flat-printable, ZERO-support frame side plate (CONV_01A/B or CONV_02A/B)
    plus its matching flat glue-on VSlot_Shelf (and FC03_Bracket for CONV_02B).
    All returned parts are oriented 100% flat on Z = 0.
    """
    c_dist = CENTER_DIST  # 240.0 mm

    with BuildPart() as p:
        # 1. Main stadium body in XZ plane (local y in [-3.5, +3.5], 7.0 mm thick)
        with BuildSketch(Plane.XZ.offset(-3.5)):
            with Locations((0.5 * c_dist, 0.0)):
                SlotOverall(c_dist + 60.0, 32.0)
            with Locations((c_dist + 1.0, 0.0)):
                RectangleRounded(58.0, 35.6, 4.5)
            if y_sign < 0:
                with Locations((-25.0, 0.0)):
                    Circle(5.6)
                with Locations((25.0, 0.0)):
                    Circle(5.2)
            else:
                with Locations((0.0, 15.2)):
                    Circle(4.8)
            with Locations((c_dist + 0.5, 18.0)):
                Circle(4.8)
            with Locations((c_dist + 23.5, 15.0)):
                Circle(6.2)
        extrude(amount=7.0)
        splice_x = GANTRY_X - 10.0 if half_mode == "FRONT" else GANTRY_X + 10.0

        # 1B. Rear spotface boss clipped FLUSH to y in [-3.5, +3.5] (7.0 mm wide x 9.6 mm tall)
        with BuildSketch(Plane.XZ.offset(-3.5)):
            Polygon(
                [
                    (c_dist + 22.0, -4.8),
                    (c_dist + 30.0, -4.8),
                    (c_dist + 30.0,  4.8),
                    (c_dist + 22.0,  4.8),
                ],
                align=None,
            )
        extrude(amount=7.0)

        # 2. Integrated Inner Upper Chain Glide Support Shelf (x in [32, c_dist - 32], z in [8.0, 25.15])
        #    Extended FLUSH to outer wall y_out = +3.5 (y in [-6.5, +3.5] or [-3.5, +6.5], 10.0 mm thick)
        #    so the entire outer face is 100% coplanar on Z = 0!
        y_ramp_start = -3.5 if y_sign < 0 else -6.5
        ramp_pln = Plane.XZ.offset(-(y_ramp_start + 10.0))
        with BuildSketch(ramp_pln):
            Polygon(
                [
                    (32.0, 8.0),
                    (c_dist - 32.0, 8.0),
                    (c_dist - 32.0, 22.40),
                    (c_dist - 41.0, 25.15),
                    (41.0, 25.15),
                    (32.0, 22.40),
                ],
                align=None,
            )
        extrude(amount=10.0)

        # 4A. Fixed Drive-End 608ZZ Bearing Through-Bore at x = 0.0 (Ø22.15 mm = r 11.075 mm)
        #     Clean vertical through-bore (0 overhang); backed by flat glue-on Drive_Bearing_Retainer!
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.075, height=20.0, mode=Mode.SUBTRACT)
        if y_sign > 0:
            with Locations(Pos(0.0, y_sign * 1.1, 15.2) * Rot(90, 0, 0)):
                Cylinder(radius=1.38, height=6.0, mode=Mode.SUBTRACT)

        # 4B. Idler-End Spring-Loaded Tensioner Through-Pocket at x = c_dist
        #     Clean vertical through-pocket (40.5 x 29.4 mm, 0 overhang); backed by flat glue-on Idler_Tensioner_Retainer!
        with Locations((c_dist + 2.25, 0.0, 0.0)):
            Box(40.5, 20.0, 29.4, mode=Mode.SUBTRACT)
        #     Rear Ø3.4 mm M3x25 spring-tensioner pull-screw clearance bore
        with Locations(Pos(c_dist + 26.2, 0.0, 0.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.7, height=12.0, mode=Mode.SUBTRACT)
        #     Idler outer retention pilot hole (M3x6 + Ø12 mm washer at x=c_dist+0.5, z=+18.0)
        with Locations(Pos(c_dist + 0.5, y_sign * 1.1, 18.0) * Rot(90, 0, 0)):
            Cylinder(radius=1.38, height=6.0, mode=Mode.SUBTRACT)

        # 5. Hex-Truss clean vertical through-windows along the span (no overhanging outer recess!)
        hex_xs = [38.0, 65.0, 92.0, 148.0, 176.0, 204.0]
        with BuildSketch(Plane.XZ.offset(-10.0)):
            for hx in hex_xs:
                with Locations((hx, 0.0)):
                    RegularPolygon(radius=7.0, side_count=6)
        extrude(amount=20.0, mode=Mode.SUBTRACT)

        # 6A. Drive-end (CONV_03 L) & Chute M4 holes with INNER 3.4 mm deep HEXAGONAL captive M4 nut pockets
        #     (Open at top when printed outer-down -> ZERO overhang!)
        captive_m4_holes = [(c_dist + 23.5, 15.0)]
        if y_sign < 0:
            captive_m4_holes.extend([(-25.0, 0.0), (25.0, 0.0)])
        y_nut_recess = -y_sign * 3.5
        for mx, mz in captive_m4_holes:
            with Locations(Pos(mx, 0.0, mz) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=20.0, mode=Mode.SUBTRACT)
            rot_hex = 30.0 if abs(mz) < 1.0 else 0.0
            _hex_pocket_along_y(mx, y_nut_recess, mz, M4_HEX_AF, 6.8, rotation=rot_hex)

        # 6B. M4 splice holes 10 mm away from the split, at z = +11.5 and -2.0.
        for mz in (11.5, -2.0):
            with Locations(Pos(splice_x, 0.0, mz) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=24.0, mode=Mode.SUBTRACT)

        # 9. Square butt joint at x = 120.0 + integral 2D XZ puzzle key (full 7.0 mm web)
        #    + inner glide-shelf overhang recess only (main 7.0 mm web untouched!).
        if half_mode == "FRONT":
            with Locations((119.90 + 100.0, 0.0, 0.0)):
                Box(200.0, 100.0, 90.0, mode=Mode.SUBTRACT)
            _add_puzzle_key(GANTRY_X, male=True)
        elif half_mode == "REAR":
            with Locations((120.10 - 100.0, 0.0, 0.0)):
                Box(200.0, 100.0, 90.0, mode=Mode.SUBTRACT)
            _add_puzzle_key(GANTRY_X, male=False)
            # 0.5 mm x 15 deg lead-in chamfer on upper glide edge (z = +25.15) at x = 120.10
            dx_lead = 0.50 / math.tan(math.radians(15.0))
            with BuildSketch(Plane.XZ.offset(-10.0)):
                Polygon(
                    (119.5, 25.30),
                    (120.10 + dx_lead, 25.30),
                    (120.10, 24.65),
                    (119.5, 24.65),
                    align=None,
                )
            extrude(amount=20.0, mode=Mode.SUBTRACT)
        # Relieve ONLY the 3.0 mm inner glide-shelf overhang (y_in beyond ±3.5) for flush fishplate seating
        with Locations((GANTRY_X, -y_sign * 5.5, 12.75)):
            Box(34.8, 4.0, 9.5, mode=Mode.SUBTRACT)

        # M3 shelf clamps, captive nuts accessible from the inner face.
        clamp_xs = (76.0, 86.0) if half_mode == "FRONT" else (156.0, 166.0)
        for cx in clamp_xs:
            with Locations(Pos(cx, 0.0, -11.2) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=20.0, mode=Mode.SUBTRACT)
            _hex_pocket_along_y(cx, -y_sign * 2.0, -11.2, 5.75, 3.0)

        # 10. Poka-Yoke Ø3.35 mm dowel pin sockets on the outer face (y_out = +3.5) for VSlot_Shelf
        shelf_pin_xs = (52.0, 102.0) if half_mode == "FRONT" else (138.0, 188.0)
        for px in shelf_pin_xs:
            with Locations(Pos(px, y_sign * 3.5, -12.0) * Rot(90, 0, 0)):
                Cylinder(radius=SOCKET_R, height=2.0 * SOCKET_DEPTH, mode=Mode.SUBTRACT)

        # 11. Poka-Yoke Ø3.35 mm dowel pin sockets on CONV_02B outer face for FC03_Bracket
        if y_sign > 0 and half_mode == "REAR":
            x_br = c_dist - 30.8
            for dx in (-4.0, 4.0):
                with Locations(Pos(x_br + dx, y_sign * 3.5, -8.4) * Rot(90, 0, 0)):
                    Cylinder(radius=SOCKET_R, height=2.0 * SOCKET_DEPTH, mode=Mode.SUBTRACT)

    main_plate = _apply_joint_elephant_foot_chamfer(_orient_outer_down(p.part, y_sign), (GANTRY_X,))

    # --- Build matching flat glue-on VSlot_Shelf (y_out in [+3.5, +11.2], z in [-17.4, -8.0]) ---
    #     Oriented with TOP face (z = -8.0) flat on Z = 0, alignment tongue on top -> ZERO overhang!
    x_min_s = 26.0 if half_mode == "FRONT" else 120.2
    x_max_s = 119.8 if half_mode == "FRONT" else (c_dist - 26.0)
    if y_sign > 0 and half_mode == "REAR":
        x_max_s = 200.5  # Clear the FC03 bracket starting at x = 201.7.
    shelf_len = x_max_s - x_min_s
    shelf_xc = 0.5 * (x_min_s + x_max_s)

    with BuildPart() as ps:
        # Main shelf body: y_out in [3.5, 11.2] (width 7.7 mm), z in [-16.0, -8.0] (height 8.0 mm)
        with Locations((shelf_xc, y_sign * 7.35, -12.0)):
            Box(shelf_len, 7.7, 8.0)
        # 2020 V-slot alignment tongue: y_out in [4.4, 9.6] (width 5.2 mm), z in [-17.4, -15.8] (height 1.6 mm)
        with Locations((shelf_xc, y_sign * 7.0, -16.6)):
            Box(shelf_len, 5.2, 1.6)
        # Vertical M4x10 holes + T-nut pockets (all vertical when printed z = -8.0 down!)
        vslot_xs = [64.0, 96.0] if half_mode == "FRONT" else [144.0, 176.0]
        for vx in vslot_xs:
            with Locations((vx, y_sign * 7.0, -14.0)):
                Cylinder(radius=2.1, height=14.0, mode=Mode.SUBTRACT)
            with Locations((vx, y_sign * 7.0, -17.2)):
                Box(8.0, 6.2, 2.4, mode=Mode.SUBTRACT)
        # Poka-Yoke dowel pin sockets on glue face y_out = +3.5
        for px in shelf_pin_xs:
            with Locations(Pos(px, y_sign * 3.5, -12.0) * Rot(90, 0, 0)):
                Cylinder(radius=SOCKET_R, height=2.0 * SOCKET_DEPTH, mode=Mode.SUBTRACT)

        for cx in clamp_xs:
            _shelf_clamp_bore(cx, y_sign)

    # Rotate so canonical z = -8.0 rests on the bed; tongue points upward.
    vslot_shelf = ps.part.moved(Pos(0.0, 0.0, -8.0) * Rot(180, 0, 0))

    fc03_bracket = None
    if y_sign > 0 and half_mode == "REAR":
        x_br = c_dist - 30.8
        with BuildPart() as pf:
            # Main plate: y in [3.5, 33.5] (30.0 mm), z in [-9.4, -5.4] (4.0 mm)
            with Locations((x_br, 18.5, -7.4)):
                Box(15.0, 30.0, 4.0)
            # Local 6.0 mm dowel flange: y in [3.5, 9.5] (6.0 mm), z in [-11.4, -5.4] (>= 1.325 mm skin each side!)
            with Locations((x_br, 6.5, -8.4)):
                Box(15.0, 6.0, 6.0)
            # Twin stiffening ribs: y in [3.5, 23.5] (20.0 mm), z in [-11.65, -9.15] (2.5 mm)
            for gx_s in (-5.75, 5.75):
                with Locations((x_br + gx_s, 13.5, -10.4)):
                    Box(2.5, 20.0, 2.5)
            # 3 parallel X-slotted M3 holes at local y = 16.0, 21.0, 26.0
            for sy_m3 in (16.0, 21.0, 26.0):
                with BuildSketch(Plane.XY.offset(-14.0)):
                    with Locations((x_br, sy_m3)):
                        SlotOverall(3.2 + 3.0, 3.2)
                extrude(amount=12.0, mode=Mode.SUBTRACT)
            # Poka-Yoke dowel pin sockets on glue face y = +3.5
            for dx in (-4.0, 4.0):
                with Locations(Pos(x_br + dx, 3.5, -8.4) * Rot(90, 0, 0)):
                    Cylinder(radius=SOCKET_R, height=2.0 * SOCKET_DEPTH, mode=Mode.SUBTRACT)
        # Rotate 180° around X so z = -5.4 is flat on Z = 0, ribs & dowel flange on top!
        fc03_bracket = pf.part.moved(Pos(0.0, 0.0, -5.4) * Rot(180, 0, 0))

    return main_plate, vslot_shelf, fc03_bracket


def build_flat_frame_mid(y_sign: float):
    """
    Build a 100% flat-printable, ZERO-support 150 mm extension middle rail (CONV_01M or CONV_02M)
    plus its matching flat glue-on VSlot_Shelf.
    Spans x in [120.10, 269.90] (joint datums at x = 120.0 and x = 270.0), matching
    build_flat_frame_side() outer-face-down orientation and inner lap-splice recesses.
    """
    c_dist = CENTER_DIST + 150.0  # 390.0 mm (k_mod = 1)
    x_start, x_end = 120.10, 269.90
    mid_len = x_end - x_start      # 149.80 mm
    mid_xc = 0.5 * (x_start + x_end)  # 195.00 mm

    with BuildPart() as p:
        # 1. Main web body: x in [120.10, 269.90], z in [-16.0, +16.0], y in [-3.5, +3.5]
        with BuildSketch(Plane.XZ.offset(-3.5)):
            with Locations((mid_xc, 0.0)):
                SlotOverall(mid_len + 32.0, 32.0)
        extrude(amount=7.0)

        # 2. Integrated Inner Upper Chain Glide Support Shelf (continuous z in [8.0, 25.15],
        #    extended FLUSH to outer wall y_out = +3.5 -> 10.0 mm thick, 100% coplanar on Z = 0)
        with Locations((mid_xc, -y_sign * 1.5, 16.575)):
            Box(mid_len + 4.0, 10.0, 17.15)

        # 3. Trim strictly to x in [120.10, 269.90]
        with Locations((x_start - 100.0, 0.0, 0.0)):
            Box(200.0, 100.0, 90.0, mode=Mode.SUBTRACT)
        with Locations((x_end + 100.0, 0.0, 0.0)):
            Box(200.0, 100.0, 90.0, mode=Mode.SUBTRACT)

        # 3B. Integral 2D XZ puzzle key: female mortise at left (120.0), male tenon at right (270.0)
        _add_puzzle_key(120.0, male=False)
        _add_puzzle_key(270.0, male=True)

        # 3C. 0.5 mm x 15 deg lead-in chamfers on both upper glide edges (z = +25.15)
        dx_lead = 0.50 / math.tan(math.radians(15.0))
        with BuildSketch(Plane.XZ.offset(-10.0)):
            Polygon(
                (119.5, 25.30),
                (x_start + dx_lead, 25.30),
                (x_start, 24.65),
                (119.5, 24.65),
                align=None,
            )
            Polygon(
                (x_end - dx_lead, 25.30),
                (270.5, 25.30),
                (270.5, 24.65),
                (x_end, 24.65),
                align=None,
            )
        extrude(amount=20.0, mode=Mode.SUBTRACT)

        # 4. Hex-Truss clean vertical through-windows along the 150 mm span (0 overhang)
        hex_xs = [150.0, 180.0, 210.0, 240.0]
        with BuildSketch(Plane.XZ.offset(-10.0)):
            for hx in hex_xs:
                with Locations((hx, 0.0)):
                    RegularPolygon(radius=7.0, side_count=6)
        extrude(amount=20.0, mode=Mode.SUBTRACT)

        # 5. M4 splice holes 10 mm inboard of each joint.
        for mx in (130.0, 260.0):
            for mz in (11.5, -2.0):
                with Locations(Pos(mx, 0.0, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=2.1, height=24.0, mode=Mode.SUBTRACT)

        # 6. Relieve ONLY the 3.0 mm inner glide-shelf overhang (y_in beyond ±3.5) for flush fishplate seating
        for jx in (120.0, 270.0):
            with Locations((jx, -y_sign * 5.5, 12.75)):
                Box(34.8, 4.0, 9.5, mode=Mode.SUBTRACT)

        clamp_xs = (184.0, 218.0)
        for cx in clamp_xs:
            with Locations(Pos(cx, 0.0, -11.2) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=20.0, mode=Mode.SUBTRACT)
            _hex_pocket_along_y(cx, -y_sign * 2.0, -11.2, 5.75, 3.0)

        # 7. Poka-Yoke Ø3.35 mm dowel pin sockets on outer face (y_out = +3.5) for VSlot_Shelf
        shelf_pin_xs = (162.0, 228.0)
        for px in shelf_pin_xs:
            with Locations(Pos(px, y_sign * 3.5, -12.0) * Rot(90, 0, 0)):
                Cylinder(radius=SOCKET_R, height=2.0 * SOCKET_DEPTH, mode=Mode.SUBTRACT)

    main_plate = _apply_joint_elephant_foot_chamfer(_orient_outer_down(p.part, y_sign), (120.0, 270.0))

    # Matching flat glue-on VSlot_Shelf (x in [120.2, 269.8], length 149.6 mm)
    x_min_s, x_max_s = 120.2, 269.8
    shelf_len = x_max_s - x_min_s
    shelf_xc = 0.5 * (x_min_s + x_max_s)

    with BuildPart() as ps:
        with Locations((shelf_xc, y_sign * 7.35, -12.0)):
            Box(shelf_len, 7.7, 8.0)
        with Locations((shelf_xc, y_sign * 7.0, -16.6)):
            Box(shelf_len, 5.2, 1.6)
        for vx in (144.0, 246.0):
            with Locations((vx, y_sign * 7.0, -14.0)):
                Cylinder(radius=2.1, height=14.0, mode=Mode.SUBTRACT)
            with Locations((vx, y_sign * 7.0, -17.2)):
                Box(8.0, 6.2, 2.4, mode=Mode.SUBTRACT)
        for px in shelf_pin_xs:
            with Locations(Pos(px, y_sign * 3.5, -12.0) * Rot(90, 0, 0)):
                Cylinder(radius=SOCKET_R, height=2.0 * SOCKET_DEPTH, mode=Mode.SUBTRACT)

        for cx in clamp_xs:
            _shelf_clamp_bore(cx, y_sign)

    vslot_shelf = ps.part.moved(Pos(0.0, 0.0, -8.0) * Rot(180, 0, 0))
    return main_plate, vslot_shelf


def build_lap_splice_plate():
    """34 x 25 x 4.5 mm inner fishplate splice; 4x M4 at dx=±10 mm + captive hex pockets (1.60 mm floor).

    Plate Y corresponds to canonical z - 4.5; flat hex edges face ±Y (rotation=0).
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 2.25)):
            Box(34.0, 25.0, 4.5)
        for dx in (-10.0, 10.0):
            for dy in (-6.5, 7.0):
                with Locations((dx, dy, 2.25)):
                    Cylinder(radius=2.1, height=6.0, mode=Mode.SUBTRACT)
                r_circ = M4_HEX_AF / (3.0 ** 0.5)
                with BuildSketch(Plane.XY.offset(1.6)):
                    with Locations((dx, dy)):
                        RegularPolygon(radius=r_circ, side_count=6, rotation=0.0)
                extrude(amount=4.0, mode=Mode.SUBTRACT)
    return p.part


def build_drive_bearing_retainer():
    """Flat 1.6 mm inner retaining ring (OD Ø26.0 mm, ID Ø17.6 mm) for Drive 608ZZ."""
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.8)):
            Cylinder(radius=13.0, height=1.6)
            Cylinder(radius=8.8, height=3.0, mode=Mode.SUBTRACT)
    return p.part


def build_idler_tensioner_retainer():
    """Flat 1.6 mm inner retaining plate (40.5 x 31.6 mm) with Ø17.6 mm travel slot for Idler CONV_14."""
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.8)):
            Box(40.5, 31.6, 1.6)
        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((0.0, 0.0)):
                SlotOverall(2.0 * 8.8 + 6.5, 2.0 * 8.8)
        extrude(amount=4.0, mode=Mode.SUBTRACT)
    return p.part


def build_alignment_pin(length_mm: float = PIN_LENGTH):
    """Build a Ø3.00 mm double-chamfered alignment dowel pin standing upright on Z = 0."""
    r_tip = PIN_R - PIN_CHAMFER
    mid_h = length_mm - 2.0 * PIN_CHAMFER
    with BuildPart() as p:
        with Locations((0.0, 0.0, PIN_CHAMFER / 2.0)):
            Cone(bottom_radius=r_tip, top_radius=PIN_R, height=PIN_CHAMFER)
        with Locations((0.0, 0.0, PIN_CHAMFER + mid_h / 2.0)):
            Cylinder(radius=PIN_R, height=mid_h)
        with Locations((0.0, 0.0, length_mm - PIN_CHAMFER / 2.0)):
            Cone(bottom_radius=PIN_R, top_radius=r_tip, height=PIN_CHAMFER)
    return p.part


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


FLAT_FRAMES_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "3",
    "notes": (
        "AAMS Pakke 2 Modular Conveyor — 100% Flat ZERO-Support Frame Side Plates "
        "(CONV_01A/B, CONV_02A/B + VSlot shelves + FC03 bracket + Lap splice plates + "
        "Bearing/Tensioner retainers + 10x Ø3 mm Poka-Yoke dowel pins, AAMS MK4 2026 PETG, 0 support)."
    ),
})


def _load_mesh(stl_path: Path, rot_z_deg: float = 0.0) -> trimesh.Trimesh:
    m = trimesh.load(str(stl_path), force="mesh")
    assert m.is_watertight, f"{stl_path.name} is NOT watertight!"
    if rot_z_deg != 0.0:
        rad = np.deg2rad(rot_z_deg)
        tf = trimesh.transformations.rotation_matrix(rad, [0, 0, 1])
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
    OUT_STL_DIR.mkdir(parents=True, exist_ok=True)
    print("Building 100% flat, ZERO-support Pakke 2 frame side plates + 150 mm extensions...")

    f01a, s01a, _ = build_flat_frame_side(-1.0, "FRONT")
    f01b, s01b, _ = build_flat_frame_side(-1.0, "REAR")
    f02a, s02a, _ = build_flat_frame_side( 1.0, "FRONT")
    f02b, s02b, fc03 = build_flat_frame_side( 1.0, "REAR")
    f01m, s01m = build_flat_frame_mid(-1.0)
    f02m, s02m = build_flat_frame_mid( 1.0)

    splice = build_lap_splice_plate()
    drv_ret = build_drive_bearing_retainer()
    idl_ret = build_idler_tensioner_retainer()
    pin = build_alignment_pin(PIN_LENGTH)

    stl_map = {
        "CONV_01A_Frame_Side_L_Front_Flat.stl": f01a,
        "CONV_01B_Frame_Side_L_Rear_Flat.stl":  f01b,
        "CONV_02A_Frame_Side_R_Front_Flat.stl": f02a,
        "CONV_02B_Frame_Side_R_Rear_Flat.stl":  f02b,
        "CONV_01M_Frame_Side_L_Mid_150mm_Flat.stl": f01m,
        "CONV_02M_Frame_Side_R_Mid_150mm_Flat.stl": f02m,
        "CONV_01A_VSlot_Shelf.stl":             s01a,
        "CONV_01B_VSlot_Shelf.stl":             s01b,
        "CONV_02A_VSlot_Shelf.stl":             s02a,
        "CONV_02B_VSlot_Shelf.stl":             s02b,
        "CONV_01M_VSlot_Shelf.stl":             s01m,
        "CONV_02M_VSlot_Shelf.stl":             s02m,
        "CONV_02B_FC03_Bracket.stl":            fc03,
        "CONV_Lap_Splice_Plate.stl":            splice,
        "CONV_Drive_Bearing_Retainer.stl":      drv_ret,
        "CONV_Idler_Tensioner_Retainer.stl":    idl_ret,
        "CONV_Frame_Dowel_Pin_3mm.stl":         pin,
    }

    meshes: dict[str, trimesh.Trimesh] = {}
    for fname, part in stl_map.items():
        out_path = OUT_STL_DIR / fname
        export_stl(part, str(out_path), tolerance=0.02, angular_tolerance=0.1)
        export_step(part, str(out_path.with_suffix(".step")))
        m = _load_mesh(out_path)
        meshes[fname] = m
        ext = m.extents
        print(f"  [STL OK] {fname:<42} | {ext[0]:6.2f} x {ext[1]:5.2f} x {ext[2]:5.2f} mm | watertight={m.is_watertight} | vol={m.volume:8.1f} mm³")

    # Remove old single crowded 25-part RammeSider plate (replaced by Venstre + Hoejre)
    for sd in SLICER_DIRS:
        old_p = PRINT_DIR / sd / "standard" / "Pakke2_RammeSider_0Support_PETG.3mf"
        if old_p.exists():
            old_p.unlink()
            print(f"  [REMOVED OLD] {old_p}")
    old_bg = PRINT_DIR / "prusa" / "standard" / "bgcode" / "Pakke2_RammeSider_0Support_PETG.bgcode"
    if old_bg.exists():
        old_bg.unlink()
        print(f"  [REMOVED OLD] {old_bg}")

    idl_r = _load_mesh(OUT_STL_DIR / "CONV_Idler_Tensioner_Retainer.stl", rot_z_deg=90.0)

    # --- Plate 1: Pakke2_RammeSider_Venstre_0Support_PETG.3mf (11 parts, roomy layout) ---
    # 01A (~150x41) at (88, 36), 01B (~150x44) at (88, 92)
    # Shelves (93.8x7.7) horizontal at (75, 138) and (75, 158)
    # Drive retainer (26x26) at (190, 36), Idler retainer (31.6x40.5) at (190, 86), Splice (26x25) at (190, 144)
    # 4x Dowel pins at (36 + i*14, 184)
    venstre_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_01A_Frame_Side_L_Front_Flat", meshes["CONV_01A_Frame_Side_L_Front_Flat.stl"], (88.0,  36.0)),
        ("CONV_01B_Frame_Side_L_Rear_Flat",  meshes["CONV_01B_Frame_Side_L_Rear_Flat.stl"],  (88.0,  92.0)),
        ("CONV_01A_VSlot_Shelf",             meshes["CONV_01A_VSlot_Shelf.stl"],             (75.0, 138.0)),
        ("CONV_01B_VSlot_Shelf",             meshes["CONV_01B_VSlot_Shelf.stl"],             (75.0, 158.0)),
        ("CONV_Drive_Bearing_Retainer_L",    meshes["CONV_Drive_Bearing_Retainer.stl"],      (190.0, 36.0)),
        ("CONV_Idler_Tensioner_Retainer_L",  idl_r,                                          (190.0, 86.0)),
        ("CONV_Lap_Splice_Plate_L",          meshes["CONV_Lap_Splice_Plate.stl"],            (190.0, 144.0)),
    ]
    for i in range(4):
        venstre_items.append((f"CONV_Frame_Dowel_Pin_L{i + 1}", meshes["CONV_Frame_Dowel_Pin_3mm.stl"], (36.0 + i * 14.0, 184.0)))

    sx, sy = _write_3mf("Pakke2_RammeSider_Venstre_0Support_PETG.3mf", venstre_items, FLAT_FRAMES_SLIC3R_CONFIG)
    print(f"  [3MF OK] Pakke2_RammeSider_Venstre_0Support_PETG.3mf | {sx:.1f} x {sy:.1f} mm ({len(venstre_items)} parts)")

    # --- Plate 2: Pakke2_RammeSider_Hoejre_0Support_PETG.3mf (14 parts, roomy layout) ---
    hoejre_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_02A_Frame_Side_R_Front_Flat", meshes["CONV_02A_Frame_Side_R_Front_Flat.stl"], (88.0,  36.0)),
        ("CONV_02B_Frame_Side_R_Rear_Flat",  meshes["CONV_02B_Frame_Side_R_Rear_Flat.stl"],  (88.0,  92.0)),
        ("CONV_02A_VSlot_Shelf",             meshes["CONV_02A_VSlot_Shelf.stl"],             (75.0, 138.0)),
        ("CONV_02B_VSlot_Shelf",             meshes["CONV_02B_VSlot_Shelf.stl"],             (75.0, 158.0)),
        ("CONV_Drive_Bearing_Retainer_R",    meshes["CONV_Drive_Bearing_Retainer.stl"],      (190.0, 36.0)),
        ("CONV_Idler_Tensioner_Retainer_R",  idl_r,                                          (190.0, 86.0)),
        ("CONV_Lap_Splice_Plate_R",          meshes["CONV_Lap_Splice_Plate.stl"],            (184.0, 144.0)),
        ("CONV_02B_FC03_Bracket",            meshes["CONV_02B_FC03_Bracket.stl"],            (220.0, 144.0)),
    ]
    for i in range(6):
        hoejre_items.append((f"CONV_Frame_Dowel_Pin_R{i + 1}", meshes["CONV_Frame_Dowel_Pin_3mm.stl"], (36.0 + i * 14.0, 184.0)))

    sx, sy = _write_3mf("Pakke2_RammeSider_Hoejre_0Support_PETG.3mf", hoejre_items, FLAT_FRAMES_SLIC3R_CONFIG)
    print(f"  [3MF OK] Pakke2_RammeSider_Hoejre_0Support_PETG.3mf  | {sx:.1f} x {sy:.1f} mm ({len(hoejre_items)} parts)")

    # --- Plate 3: Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf (10 parts, 100% flat 0-support) ---
    # 01M & 02M (155.3 x 41.15 mm) at (90, 36) and (90, 90)
    # 01M & 02M VSlot Shelves (149.6 x 7.7 mm) at (90, 136) and (90, 156)
    # 2x Lap Splice Plates (34 x 25 mm) at (190, 42) and (228, 42)
    # 4x Dowel pins at (186 + i*14, 100)
    plade6_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_01M_Frame_Side_L_Mid_150mm_Flat", meshes["CONV_01M_Frame_Side_L_Mid_150mm_Flat.stl"], (90.0,  36.0)),
        ("CONV_02M_Frame_Side_R_Mid_150mm_Flat", meshes["CONV_02M_Frame_Side_R_Mid_150mm_Flat.stl"], (90.0,  90.0)),
        ("CONV_01M_VSlot_Shelf",                 meshes["CONV_01M_VSlot_Shelf.stl"],                 (90.0, 136.0)),
        ("CONV_02M_VSlot_Shelf",                 meshes["CONV_02M_VSlot_Shelf.stl"],                 (90.0, 156.0)),
        ("CONV_Lap_Splice_Plate_Ext_L",          meshes["CONV_Lap_Splice_Plate.stl"],                (190.0, 42.0)),
        ("CONV_Lap_Splice_Plate_Ext_R",          meshes["CONV_Lap_Splice_Plate.stl"],                (228.0, 42.0)),
    ]
    for i in range(4):
        plade6_items.append((f"CONV_Frame_Dowel_Pin_M{i + 1}", meshes["CONV_Frame_Dowel_Pin_3mm.stl"], (186.0 + i * 14.0, 100.0)))

    sx, sy = _write_3mf("Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf", plade6_items, FLAT_FRAMES_SLIC3R_CONFIG)
    print(f"  [3MF OK] Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf | {sx:.1f} x {sy:.1f} mm ({len(plade6_items)} parts)")


if __name__ == "__main__":
    main()
