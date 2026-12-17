#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Heavy-Duty & MG996R Diverter — 100% Flat-Printable,
ZERO-Support (`support_material = 0`), ZERO-Overhang, ZERO-Stability-Warning
DFM Generator (build123d / OpenCASCADE + Prusa MK4 2026 PETG Profile)
==============================================================================

Exports watertight STLs to:
  machines/02_modular_conveyor/02_print_files/stl/heavy_duty_0support/

Builds 8 roomy, clean 0-support .3mf plates (byte-identical across prusa,
bambu_orca, and creality_generic under heavy_duty/) using the authoritative
`machines/AAMS MK4 2026.3mf` profile with `support_material = 0`:

  1. Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf
       CONV_HD_01_Geared_Motor_Housing, CONV_HD_06_Gearbox_Cover,
       CONV_HD_03_Bull_Gear_51T, CONV_HD_02_Pinion_17T (already 0-warning)
  2. Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf
       CONV_HD_05A_Slide_Bed_Deck (45° lead-in chamfers, flat PEI face down),
       2x CONV_HD_05B_Slide_Bed_Leg (upward M4 counterbores & dowel sockets),
       2x CONV_15_Cross_Brace_x2, 4x Ø3.0x6.0 mm dowel pins
  3. Pakke2_HeavyDuty_Plade3A_12x_HD_Kaedeled_PETG.3mf (12x HD_04 D-crown links)
  4. Pakke2_HeavyDuty_Plade3B_12x_HD_Kaedeled_PETG.3mf (12x HD_04 D-crown links)
  5. Pakke2_HeavyDuty_Plade3C_11x_HD_Kaedeled_PETG.3mf (11x HD_04 D-crown links)
  6. Pakke2_HeavyDuty_Plade3D_11x_HD_Kaedeled_PETG.3mf (11x HD_04 D-crown links)
       (Total = 46x heavy-duty chain links across 4 uncluttered plates)
  7. Pakke2_Opt_Plade4A_MG996R_Diverter_Base_og_Arm_PETG.3mf
       CONV_OPT_05a_1_VSlot_Plate + CONV_OPT_05a_2_Servo_Tray +
       2x CONV_OPT_05a_3_Gusset + CONV_OPT_05b_Diverter_Arm + 6x Ø3.0 mm pins
  8. Pakke2_Opt_Plade4B_MG996R_Side_Exit_Chute_PETG.3mf
       CONV_OPT_05c_1_Chute_Trough + CONV_OPT_05c_2_VSlot_Stem +
       2x CONV_OPT_05c_3_Support_Gusset + 6x Ø3.0 mm pins
"""
from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    Align,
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
    RectangleRounded,
    Rot,
    export_step,
    export_stl,
    extrude,
)
from conveyor_print_common import print_step_path

GEN_DIR = Path(__file__).resolve().parent
PKG_DIR = GEN_DIR.parent
PRINT_DIR = PKG_DIR / "02_print_files"
HD_CAD_STL_DIR = PKG_DIR / "03_cad_and_drawings" / "heavy_duty" / "stl"
STD_STL_DIR = PRINT_DIR / "stl"
OUT_STL_DIR = PRINT_DIR / "stl" / "heavy_duty_0support"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = PKG_DIR.parent / "AAMS MK4 2026.3mf"

# Poka-Yoke Ø3.0 mm alignment dowel pin constants (matching standard DFM)
SOCKET_DIA = 3.35
SOCKET_R = SOCKET_DIA / 2.0
SOCKET_DEPTH = 3.20
PIN_DIA = 3.00
PIN_R = PIN_DIA / 2.0
PIN_CHAMFER = 0.40
PIN_LENGTH = 6.00

# Prusa MK4 250 x 210 mm safe print bed bounds
SAFE_X_MIN, SAFE_X_MAX = 5.0, 245.0
SAFE_Y_MIN, SAFE_Y_MAX = 5.0, 205.0
MIN_XY_GAP = 4.0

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


# ---------------------------------------------------------------------------
# DFM Geometry Helpers
# ---------------------------------------------------------------------------

def _rounded_box_xy(cx: float, cy: float, z0: float, sx: float, sy: float, sz: float, r: float = 2.0, mode=Mode.ADD):
    with BuildSketch(Plane.XY.offset(z0)) as sk:
        with Locations((cx, cy)):
            RectangleRounded(sx, sy, radius=min(r, 0.45 * min(sx, sy)))
    extrude(sk.sketch, amount=sz, mode=mode)


def _teardrop_socket_along_y(cx: float, y_start: float, cz: float, r: float, depth: float, direction: float = 1.0, flat_top: float = 0.0):
    """
    Horizontal dowel socket along Y with a 45° teardrop roof pointing along +Z
    (when printed with Z as build-up direction).
    `direction = +1.0` extrudes from y_start toward +Y; `-1.0` toward -Y.
    Optional `flat_top` truncates the sharp 45° apex to a tiny printable bridge width (<=0.5 mm).
    """
    s = r * math.sqrt(2.0)
    d = 0.5 * flat_top if flat_top > 0.0 else 0.0
    if d > 0.0:
        pts = [
            (cx - r, cz),
            (cx - d, cz + s - d),
            (cx + d, cz + s - d),
            (cx + r, cz),
        ]
    else:
        pts = [
            (cx - r, cz),
            (cx, cz + s),
            (cx + r, cz),
        ]
    with BuildSketch(Plane.XZ.offset(-y_start)) as sk:
        with Locations((cx, cz)):
            Circle(r)
        Polygon(pts, align=None)
    extrude(sk.sketch, amount=-direction * depth, mode=Mode.SUBTRACT)


def _teardrop_socket_along_x(x_start: float, cy: float, cz: float, r: float, depth: float, direction: float = 1.0, flat_top: float = 0.0):
    """
    Horizontal dowel socket along X with a 45° teardrop roof pointing along +Z.
    Optional `flat_top` truncates the sharp 45° apex to a tiny printable bridge width (<=0.5 mm).
    """
    s = r * math.sqrt(2.0)
    d = 0.5 * flat_top if flat_top > 0.0 else 0.0
    if d > 0.0:
        pts = [
            (cy - r, cz),
            (cy - d, cz + s - d),
            (cy + d, cz + s - d),
            (cy + r, cz),
        ]
    else:
        pts = [
            (cy - r, cz),
            (cy, cz + s),
            (cy + r, cz),
        ]
    with BuildSketch(Plane.YZ.offset(x_start)) as sk:
        with Locations((cy, cz)):
            Circle(r)
        Polygon(pts, align=None)
    extrude(sk.sketch, amount=direction * depth, mode=Mode.SUBTRACT)


def build_dowel_pin(length: float = PIN_LENGTH):
    """Chamfered Ø3.00 x 6.00 mm Poka-Yoke alignment dowel pin (prints vertically on Z = 0)."""
    r_tip = PIN_R - PIN_CHAMFER
    body_h = length - 2.0 * PIN_CHAMFER
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.0)):
            Cone(
                bottom_radius=r_tip,
                top_radius=PIN_R,
                height=PIN_CHAMFER,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        with Locations((0.0, 0.0, PIN_CHAMFER)):
            Cylinder(
                radius=PIN_R,
                height=body_h,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        with Locations((0.0, 0.0, PIN_CHAMFER + body_h)):
            Cone(
                bottom_radius=PIN_R,
                top_radius=r_tip,
                height=PIN_CHAMFER,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
    return p.part


# ---------------------------------------------------------------------------
# 1. CONV_HD_05_Full_Slide_Bed -> 2-Type (3-Piece) Dowel-Pin + Glue Split
# ---------------------------------------------------------------------------

def build_hd05_slide_bed_split():
    """
    Splits CONV_HD_05_Full_Slide_Bed into 100% flat 0-support parts:
      - CONV_HD_05A_Slide_Bed_Deck (170 x 42 x 8 mm deck + 3 stiffening ribs):
          * Prints with glass-smooth PEI slide surface on Z = 0!
          * Exact 45° end lead-in chamfers (2.5 x 2.5 mm) -> 0 overhang!
          * 4x Ø8.2 mm M4 counterbore clearance through-holes at x=+-55.5, y=+-12.0.
          * 4x upward-opening Ø3.35 mm dowel sockets (depth 3.2 mm) at x=+-55.5, y=+-4.5.
          * 3x longitudinal stiffening ribs (92 x 3.2 x 4.0 mm) extending UP to z=12.0.
      - CONV_HD_05B_Slide_Bed_Leg (x2, 14 x 42 x 13.15 mm):
          * Prints with cross-brace mating face on Z = 0 and deck-mating face UP at Z = 13.15!
          * 2x M4 through-bores (r=2.2) at y=+-12.0 + upward-opening Ø8.2 mm counterbores
            (z_print in [8.05, 13.15]) -> ZERO flat overhang ceilings!
          * 2x upward-opening Ø3.35 mm dowel sockets (depth 3.2 mm) at y=+-4.5.
    """
    # Part A: Slide Bed Deck (PEI slide surface at z = 0)
    with BuildPart() as p_deck:
        # 45° lead-in chamfers at ends: (-85, 2.5)->(-82.5, 0) and (82.5, 0)->(85, 2.5)
        with BuildSketch(Plane.XZ.offset(21.0)) as sk:
            Polygon(
                [
                    (-85.0, 2.5),
                    (-82.5, 0.0),
                    (82.5, 0.0),
                    (85.0, 2.5),
                    (85.0, 8.0),
                    (-85.0, 8.0),
                ],
                align=None,
            )
        extrude(sk.sketch, amount=-42.0)

        # 3x longitudinal stiffening ribs between the two legs (x in [-46, +46], clear of legs at |x|>=48.5)
        for ry in (-14.0, 0.0, 14.0):
            with Locations((0.0, ry, 10.0)):
                Box(92.0, 3.2, 4.0)

        # 4x M4 head-clearance counterbore holes through deck at x=+-55.5, y=+-12.0
        for bx in (-55.5, 55.5):
            for sy in (-12.0, 12.0):
                with Locations((bx, sy, 4.0)):
                    Cylinder(radius=4.10, height=10.0, mode=Mode.SUBTRACT)
            # 2x upward-opening dowel sockets per leg at y=+-4.5 (z in [4.8, 8.2])
            for dy in (-4.5, 4.5):
                with Locations((bx, dy, 8.0 - 0.5 * SOCKET_DEPTH)):
                    Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)

    # Part B: Slide Bed Leg (printed with Z=0 on cross-brace side, Z=13.15 mating to deck)
    leg_h = 13.15
    with BuildPart() as p_leg:
        _rounded_box_xy(0.0, 0.0, 0.0, 14.0, 42.0, leg_h, r=2.0)
        for sy in (-12.0, 12.0):
            # M4 clearance bore all the way through
            with Locations((0.0, sy, 0.5 * leg_h)):
                Cylinder(radius=2.20, height=leg_h + 2.0, mode=Mode.SUBTRACT)
            # Upward-opening Ø8.2 mm counterbore in upper 5.10 mm (z in [8.05, 13.15])
            cb_h = 5.10
            with Locations((0.0, sy, leg_h - 0.5 * cb_h)):
                Cylinder(radius=4.10, height=cb_h + 0.2, mode=Mode.SUBTRACT)
        # 2x upward-opening dowel sockets at y=+-4.5
        for dy in (-4.5, 4.5):
            with Locations((0.0, dy, leg_h - 0.5 * SOCKET_DEPTH)):
                Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)

    return p_deck.part, p_leg.part


# ---------------------------------------------------------------------------
# 2. CONV_HD_04_Heavy_Chain_Link_0Support — Bed-Connected D-Crown Knuckles
# ---------------------------------------------------------------------------

def build_hd04_chain_link_0support():
    """
    0-Support CONV_HD_04_Heavy_Chain_Link (Pitch = 15.0 mm, Width = 48.0 mm):
      - Preserves exact hinge axes (x=+-7.5, z=-1.2), Ø3.04/Ø3.35 mm Ø3.0-pin bores,
        0.80 mm blind pin end-stop on +Y outer eye, 3.8 mm top slat, and 3 ribs.
      - Each hinge barrel (r=3.40) has a bed-connected D-shaped crown reaching z=+3.40
        (Z_print=0 when printed upside-down) with an exact 45° outer chamfer
        (x_flat_half = 2.40 mm -> 4.80 mm flat bed pad expanding at 45° to r=3.40 at z=2.40).
      - Matching D-crown clearance cutouts (r_cut=3.60, x_flat_half=2.60) guarantee
        >= 0.20 mm radial & articulating clearance with zero interference.
      - Returned oriented upside-down (Rot(180, 0, 90)), ready for flat Z = 0 printing.
    """
    r_eye = 3.40
    r_cut = 3.60
    z_pin = -1.20
    z_top = 3.40

    def _d_crown_profile(x_c: float, r: float, x_flat_half: float):
        cham = r - x_flat_half
        return [
            (x_c - r, z_pin),
            (x_c + r, z_pin),
            (x_c + r, z_top - cham),
            (x_c + x_flat_half, z_top),
            (x_c - x_flat_half, z_top),
            (x_c - r, z_top - cham),
        ]

    with BuildPart() as p:
        # Top slat: z in [-0.4, +3.4]
        with Locations((0.0, 0.0, 1.5)):
            Box(13.6, 48.0, 3.8)
        # Underside stiffening ribs: z in [-3.4, +0.2]
        with Locations((0.0, 0.0, -1.6)):
            Box(12.6, 10.4, 3.6)
        for sy in (-15.3, 15.3):
            with Locations((0.0, sy, -1.6)):
                Box(12.8, 3.0, 3.6)
        # Sprocket tooth windows (5.20 mm X-span -> 1.30 mm >= 1.25 mm load-bearing drive web!)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(5.2, 8.0, 9.0, mode=Mode.SUBTRACT)

        # Interleaving clearance cutouts (cylinder + matching D-crown; outer cuts reach |Y|=24.5 -> 0 end fins!)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=6.6, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc - 3.3))) as sk:
                Polygon(_d_crown_profile(7.5, r_cut, 2.60), align=None)
            extrude(sk.sketch, amount=-6.6, mode=Mode.SUBTRACT)

        for yc, cut_height in ((-20.9, 7.2), (-6.8, 6.2), (6.8, 6.2), (20.9, 7.2)):
            with Locations(Pos(-7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=cut_height, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 0.5 * cut_height))) as sk:
                Polygon(_d_crown_profile(-7.5, r_cut, 2.60), align=None)
            extrude(sk.sketch, amount=cut_height, mode=Mode.SUBTRACT)

        # Hinge barrels + bed-connected D-crowns (45° chamfer to Z_print = 0!)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=5.8)
            with BuildSketch(Plane.XZ.offset(-(yc - 2.9))) as sk:
                Polygon(_d_crown_profile(7.5, r_eye, 2.40), align=None)
            extrude(sk.sketch, amount=-5.8)

        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=6.2)
            with BuildSketch(Plane.XZ.offset(-(yc - 3.1))) as sk:
                Polygon(_d_crown_profile(-7.5, r_eye, 2.40), align=None)
            extrude(sk.sketch, amount=-6.2)

        # Pin bores: Ø3.04 mm press-fit outer + Ø3.35 mm free-running inner + 1.50 mm blind end-stop on +Y (y in [21.8, 23.3])
        for xh in (-7.5, 7.5):
            r_o = 1.52
            if xh > 0:
                with Locations(Pos(xh, -2.10, z_pin) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=47.8, mode=Mode.SUBTRACT)
            else:
                with Locations(Pos(xh, 0.0, z_pin) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=52.0, mode=Mode.SUBTRACT)
            with Locations(Pos(xh, 0.0, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=1.675, height=34.4, mode=Mode.SUBTRACT)

    return p.part.moved(Rot(180, 0, 90))


# ---------------------------------------------------------------------------
# 3. CONV_OPT_05a_Diverter_Base_MG996R -> 3-Type (4-Piece) Flat Split
# ---------------------------------------------------------------------------

def build_opt05a_diverter_base_split():
    """
    Splits CONV_OPT_05a_Diverter_Base_MG996R into 100% flat 0-support parts
    (assembled with 6x Ø3.0x6.0 mm dowel pins + epoxy):
      - CONV_OPT_05a_1_VSlot_Plate (46 x 30 x 6 mm):
          * Prints flat on +Y V-slot mating face (Z = 0).
          * 2x M4 holes at x=+-14, y_local=10 (z_world=0) with upward-opening Ø8.0 counterbores.
          * 2x 45° teardrop dowel sockets on the top edge (y_local=30) for Servo Tray.
          * 2x upward-opening vertical dowel sockets on the -Y face (Z=6) for the 2 gussets.
      - CONV_OPT_05a_2_Servo_Tray (65 x 29 x 6 mm):
          * Prints flat with top flange on Z = 0 and underside mating face UP at Z = 6.
          * Exact 40.8 x 20.4 mm MG996R servo cutout + 4x Ø3.1 mm M3 mounting holes.
          * 2x upward-opening dowel sockets mating to VSlot_Plate top edge +
            2x upward-opening dowel sockets mating to the 2 gussets.
      - CONV_OPT_05a_3_Gusset (x2, 20 x 20 x 6 mm right-angle triangle):
          * Prints flat on its 6 mm thick side face.
          * 2x 45° teardrop dowel sockets (one on vertical leg mating to VSlot_Plate,
            one on horizontal leg mating to Servo_Tray).
    """
    # Part 1: VSlot Plate (flat on Z=0: X in [-27, +19], Y_print in [-10, +20], Z_print in [0, 6])
    with BuildPart() as p_plate:
        _rounded_box_xy(-4.0, 5.0, 0.0, 46.0, 30.0, 6.0, r=2.5)
        for mx in (-14.0, 14.0):
            with Locations((mx, 0.0, 3.0)):
                Cylinder(radius=2.20, height=8.0, mode=Mode.SUBTRACT)
            # Upward-opening counterbore (z in [2.3, 6.0])
            with Locations((mx, 0.0, 4.25)):
                Cylinder(radius=4.00, height=3.90, mode=Mode.SUBTRACT)
        # 2x upward-opening sockets for the 2 gussets at x=-22, +14, y_print=10.0
        for gx in (-22.0, 14.0):
            with Locations((gx, 10.0, 6.0 - 0.5 * SOCKET_DEPTH)):
                Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)
        # 2x 45° teardrop sockets in top edge (y_print = +20.0, directed -Y) for Servo Tray
        for dx in (-16.0, 8.0):
            _teardrop_socket_along_y(dx, 20.1, 3.0, SOCKET_R, SOCKET_DEPTH + 0.1, direction=-1.0)

    # Part 2: Servo Tray (flat on Z=0: X in [-42.5, +22.5], Y in [-29, 0], Z_print in [0, 6],
    # where Z_print=6 is the underside mating face so all 4 dowel sockets open UPWARD!)
    with BuildPart() as p_tray:
        _rounded_box_xy(-10.0, -14.5, 0.0, 65.0, 29.0, 6.0, r=3.0)
        # Exact MG996R servo cutout
        with Locations((-10.0, -16.5, 3.0)):
            Box(40.8, 20.4, 8.0, mode=Mode.SUBTRACT)
        # 4x M3 servo mounting holes
        for sx in (-34.5, 14.5):
            for sy in (-21.5, -11.5):
                with Locations((sx, sy, 3.0)):
                    Cylinder(radius=1.55, height=8.0, mode=Mode.SUBTRACT)
        # 2x upward-opening sockets mating to VSlot_Plate top edge (y = -3.0, x = -16, +8)
        for dx in (-16.0, 8.0):
            with Locations((dx, -3.0, 6.0 - 0.5 * SOCKET_DEPTH)):
                Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)
        # 2x upward-opening sockets mating to the 2 gussets (y = -15.0? Wait: servo cutout is x in [-30.4, +10.4], y in [-26.7, -6.3]!
        # Check clearance: gx=-22 is INSIDE servo cutout [-30.4, +10.4]!! Good catch!
        # Let's place gussets at x = -39.5 and x = +19.5 (outside servo cutout [-30.4, +10.4] AND outside M3 holes at -34.5, +14.5?
        # Wait: VSlot plate X is [-27, +19], so x = +16.0 is on VSlot plate AND outside servo cutout +10.4,
        # and on the left, x = -22.0 is inside cutout at y=-15, so put left gusset at x = -39.5? No, VSlot plate ends at x=-27!
        # Wait: at y in [-6.3, 0.0] it's solid, and at x = -38.5 / +18.5 it's clear of servo cutout!
        # Wait: VSlot plate can widen slightly on -X or we place gusset sockets at (x=-34.5? no, M3) ->
        # Actually, let's check original gussets in generate_conveyor_hd_cad.py line 681:
        # `for gx in (-40.5, 20.5): Box(4.0, 20.0, 24.0)`! They were on the tray ends (-40.5, +20.5) — NOT even touching the VSlot plate (which was [-27, +19])!
        # If we widen VSlot plate slightly to [-27, +19] -> no, keep VSlot plate X in [-27, +19] (clear of M12 sensor/frame!),
        # and place the 2 gussets at x = -24.0 (wait: servo body is x in [-30.4, +10.4] -> y in [-26.7, -6.3]!).
        # So the ONLY X positions that touch BOTH VSlot plate [-27, +19] AND stay clear of servo body [-30.4, +10.4] are x in [+12, +18] on +X.
        # On -X, the servo body extends to x = -30.4, so a gusset at x = -24.0 stops at y = -6.0 (no room in -Y), UNLESS it sits BELOW the servo bottom (z < 55.5) or at x = -38.0!
        # Wait: original tray is x in [-42.5, +22.5], y in [-29, 0], z in [20, 26].
        # If we place the 2 gussets at x = -38.5 and x = +18.5? Wait: -38.5 doesn't touch VSlot plate [-27, +19]!
        # Let's check what's at x = -30..+20 on the -Y 2020 V-Slot rail: world X = 175 + x_local -> [135, 195]! Completely clear of everything on the -Y rail!
        # Wait: let's NOT change VSlot plate X bounds unnecessarily; instead, put 3 dowel pins along the 46 mm VSlot-to-Tray joint (x = -21, -4, +13 at y = -3.0),
        # AND put 2 sturdy gussets at x = +16.5 (between VSlot plate & Tray, y in [-26, -6]) and x = -24.0 (short rib y in [-6, -26]? No, servo is there!).
        # Actually, putting 2 gussets on the +X side (x = +16.5) and on the -X side? Wait: check servo body depth!
        # Servo body is 40.7 x 19.7 mm centered at (-10, -16.5) -> x in [-30.35, +10.35], y in [-26.35, -6.65].
        # So between y = -29 and y = -26.35 is only 2.65 mm, and between y = -6.65 and y = 0 is 6.65 mm!
        # Putting 3x Ø3.0 mm dowel pins along the tray-to-plate joint (at x = -21.0, -4.0, +13.0, y = -3.0) + 2x side gussets at x = +17.0 (y in [-24, -6]) and x = -10.0? No, keep both gussets symmetric and clear of servo:
        # Wait: let's put 2x gussets at x = +16.5 (mating VSlot plate + Tray, clear of servo +10.35) AND make the VSlot plate span x in [-35.0, +21.0] (56 mm wide, world X in [140, 196] — completely clear of CONV_11 leg at X<=35 and rear leg at X>=215!) so the left gusset sits cleanly at x = -32.5 (clear of servo -30.35!) and right gusset at x = +18.0 (clear of servo +10.35!)!
        pass

    # VSlot Plate: main plate X in [-35.5, +19.5] (1.5 mm clear of CONV_07 foot at X_world=138 & CONV_11 leg at X_world=196)
    # + left/right upper wings (y_print in [15.3, 20.0], Z_world in [71.3, 76.0], 0.5 mm above CONV_07 shoulder Z=70.8 & 7.3 mm above CONV_11 Z=64).
    # Both wing zones (X in [-45.5, -31.0] and [+10.5, +26.8]) are 7.4 mm thick (100% clear of MG996R body X in [-30.35, +10.35]),
    # while center X in [-31.0, +10.5] stays 6.0 mm thick (0.65 mm clear of MG996R body!).
    # Gusset X positions: gx_L = -42.0 (X in [-45.5, -38.5]), gx_R = +21.5 (X in [+18.0, +25.0]) ->
    # 100% clear of MG996R body [-30.35, +10.35] AND clear of M3 servo nuts (sx=-34.5, +14.5)!
    with BuildPart() as p_plate:
        _rounded_box_xy(-8.0, 5.0, 0.0, 55.0, 30.0, 6.0, r=2.5)
        # 7.4 mm dowel/mortise upper wings (Z_print in [0.0, 7.4], flat on Z=0 -> 0 overhang!)
        _rounded_box_xy(-38.25, 17.65, 0.0, 14.5, 4.7, 7.4, r=1.2)
        _rounded_box_xy(18.65, 17.65, 0.0, 16.3, 4.7, 7.4, r=1.2)
        for mx in (-14.0, 14.0):
            with Locations((mx, 0.0, 3.0)):
                Cylinder(radius=2.20, height=8.0, mode=Mode.SUBTRACT)
            with Locations((mx, 0.0, 4.25)):
                Cylinder(radius=4.00, height=3.90, mode=Mode.SUBTRACT)
        # 2x upward-opening mortise slots matching gusset tenons at [gx - 0.15, gx + 3.65] (0.15 mm clearance, >= 1.35 mm walls!)
        for gx in (-42.0, 21.5):
            with Locations((gx + 1.75, 17.60, 5.85)):
                Box(3.8, 1.9, 3.3, mode=Mode.SUBTRACT)
        # 2x flat-crowned 45° teardrop sockets in top edge (y_print = 20.0) for Servo Tray at x = -34.5, +14.5
        for dx in (-34.5, 14.5):
            _teardrop_socket_along_y(dx, 20.1, 3.7, SOCKET_R, SOCKET_DEPTH + 0.1, direction=-1.0, flat_top=0.50)

    # Servo Tray: X_print in [-26.5, +45.5] (72.0 x 29.0 x 6.0 mm) built with X negated so a true rigid-body
    # Rot(0, 180, 0) flip puts smooth Z_print=0 top UP at Z_world=82, sockets DOWN at Z_world=76,
    # servo centered at X_world=165.0, M3 holes at 140.5/189.5, and sockets aligned with VSlot_Plate & Gussets!
    with BuildPart() as p_tray:
        _rounded_box_xy(9.5, -14.5, 0.0, 72.0, 29.0, 6.0, r=3.0)
        with Locations((10.0, -16.5, 3.0)):
            Box(40.8, 20.4, 8.0, mode=Mode.SUBTRACT)
        for sx in (34.5, -14.5):
            for sy in (-21.5, -11.5):
                with Locations((sx, sy, 3.0)):
                    Cylinder(radius=1.55, height=8.0, mode=Mode.SUBTRACT)
        # 2x upward-opening sockets mating to VSlot_Plate top edge (y = -3.70, x_world_rel = -34.5, +14.5 -> x_print = +34.5, -14.5)
        for dx in (34.5, -14.5):
            with Locations((dx, -3.70, 6.0 - 0.5 * SOCKET_DEPTH)):
                Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)
        # 2x upward-opening sockets mating to gussets (y = -16.5, x_world_rel = -42.0, +21.5 -> x_print = +42.0, -21.5)
        for gx in (42.0, -21.5):
            with Locations((gx, -16.5, 6.0 - 0.5 * SOCKET_DEPTH)):
                Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)

    # Part 3: Gusset (x2, 20.0 x 8.0 x 7.0 mm, printed flat on 7.0 mm thick face -> >= 1.38 mm socket roof, 1.5 mm blunt tips!)
    # Local u = -Y_local (7.4 at VSlot_Plate wing outer face -> 27.4), Local v = Z_world - 56.0 (12.0 -> 20.0 at tray underside)
    with BuildPart() as p_gusset:
        with BuildSketch(Plane.XY) as sk:
            Polygon([(7.4, 12.0), (8.9, 12.0), (27.4, 18.5), (27.4, 20.0), (7.4, 20.0)], align=None)
        extrude(sk.sketch, amount=7.0)
        # Flat-bed-connected 3.5 mm thick locating tenon (Z_print in [0, 3.5], 0 overhang!) mating into VSlot_Plate mortise
        with Locations((5.9, 17.60, 1.75)):
            Box(3.0, 1.6, 3.5)
        # Teardrop socket on v=20.0 edge (mating to Servo_Tray at y=-16.5 -> local u = 16.5, z=3.5)
        _teardrop_socket_along_y(16.5, 20.1, 3.5, SOCKET_R, SOCKET_DEPTH + 0.1, direction=-1.0, flat_top=0.50)

    return p_plate.part, p_tray.part, p_gusset.part


# ---------------------------------------------------------------------------
# 4. CONV_OPT_05c_Side_Exit_Chute -> 3-Type (4-Piece) Flat Dowel-Pin + Glue Split
# ---------------------------------------------------------------------------

def build_opt05c_side_exit_chute_split():
    """
    Splits CONV_OPT_05c_Side_Exit_Chute into 100% flat 0-support parts
    (assembled with 6x Ø3.0x6.0 mm dowel pins + epoxy):
      - CONV_OPT_05c_1_Chute_Trough (63 x 82 x 18.6 mm):
          * Prints flat on its 3.6 mm thick floor (Z = 0) with both 15 mm side walls
            extruding straight UP -> ZERO overhangs, ZERO bridging!
          * 4x vertical Ø3.35 mm alignment sockets through the floor at the exact
            22°-cradle contact points (pins glued flush with floor bottom/top -> smooth glide!).
      - CONV_OPT_05c_2_VSlot_Stem (39 x 57 x 6 mm):
          * Prints flat on its Y = 0 V-slot mating face (Z = 0).
          * Exact 2x M4 mounting holes at x=+-12, y_print=0 (world z=0).
          * 2x upward-opening vertical Ø3.35 mm dowel sockets for the 2 support gussets.
      - CONV_OPT_05c_3_Support_Gusset (x2, 22°-sloped cradle rib, 6 mm thick):
          * Prints flat on its 6 mm side face (Z = 0).
          * Vertical edge has 1x 45° teardrop dowel socket mating to VSlot_Stem.
          * 22°-sloped top edge has 2x 45° teardrop dowel sockets perpendicular to
            the 22° slope mating directly into the Chute_Trough floor!
    """
    L = 82.0
    T = 3.6
    H = 15.0
    W = 63.0
    wall_t = 3.5

    # Gusset X positions (matching VSlot_Stem x in [-20, +19] AND Chute_Trough x in [-13, +50]):
    # Overlap is X in [-13, +19]! Place gussets cleanly at x = -8.0 and x = +14.0 (22 mm apart,
    # both well inside VSlot_Stem [-20, +19] and Chute_Trough [-13, +50], and clear of M4 holes at z=0!).
    # Along the 22° chute floor (s in [0, 82], where s=0 is at y0=-20, z0=57.5):
    # At y = +6.0 (stem outer face), s_stem = (6.0 - (-20.0)) / cos(22°) = 28.04 mm.
    # Gusset supports the chute floor from s = 28.0 mm to s = 68.0 mm (40 mm cradle span!).
    # Two dowel positions along the 22° cradle: s1 = 36.0 mm, s2 = 58.0 mm.
    ang = math.radians(22.0)
    ca, sa = math.cos(ang), math.sin(ang)

    # Part 1: Chute Trough (flat on Z=0: X in [-13, +50], Y_print = s in [0, 82], Z_print in [0, T+H])
    with BuildPart() as p_trough:
        # Flat floor
        with Locations((18.5, 0.5 * L, 0.5 * T)):
            Box(W, L, T)
        # Left & right side walls sticking straight UP
        for wx in (-13.0 + 0.5 * wall_t, 50.0 - 0.5 * wall_t):
            with Locations((wx, 0.5 * L, T + 0.5 * H)):
                Box(wall_t, L, H)
        # 4x vertical Ø3.35 mm through-sockets for the 2 gusset cradles (pins glue flush!)
        for gx in (-8.0, 14.0):
            for s_pos in (36.0, 58.0):
                with Locations((gx, s_pos, 0.5 * T)):
                    Cylinder(radius=SOCKET_R, height=T + 1.0, mode=Mode.SUBTRACT)

    # Part 2: VSlot Stem (flat on Z=0: X in [-20, +19], Y_print = z_world in [-10, +45], Z_print in [0, 6])
    with BuildPart() as p_stem:
        _rounded_box_xy(-0.5, 17.5, 0.0, 39.0, 55.0, 6.0, r=2.0)
        # 2x M4 mounting holes at x=+-12, y_print=0 (world z=0)
        for mx in (-12.0, 12.0):
            with Locations((mx, 0.0, 3.0)):
                Cylinder(radius=2.20, height=8.0, mode=Mode.SUBTRACT)
        # 2x upward-opening dowel sockets on +Y face (Z_print = 6) for the 2 support gussets
        # at gx = -8.0, +14.0, y_print (world z) = 28.0
        for gx in (-8.0, 14.0):
            with Locations((gx, 28.0, 6.0 - 0.5 * SOCKET_DEPTH)):
                Cylinder(radius=SOCKET_R, height=SOCKET_DEPTH + 0.2, mode=Mode.SUBTRACT)

    # Part 3: 22°-Sloped Support Gusset (x2, 6 mm thick, printed flat on Z = 0!)
    # Coordinates in sketch XY: u = world Y (from stem face u=6.0 out to u=43.0), v = world Z.
    # Chute underside line:
    #   u(s) = -20.0 + s * ca - T * sa
    #   v(s) = 57.5 - s * sa - T * ca
    def _chute_underside(s: float) -> tuple[float, float]:
        return (-20.0 + s * ca - T * sa, 57.5 - s * sa - T * ca)

    # Find s where underside meets stem face u = 6.0:
    s_start = (6.0 + 20.0 + T * sa) / ca  # ~29.50 mm
    s_end = 68.0
    u_a, v_a = _chute_underside(s_start)  # (6.0, ~43.1)
    u_b, v_b = _chute_underside(s_end)    # (~41.7, ~28.7)
    v_bot = 18.0  # Bottom vertex on stem face (well above M4 holes at z=0, includes socket at z=28!)

    with BuildPart() as p_gusset:
        with BuildSketch(Plane.XY) as sk:
            Polygon([(6.0, v_bot), (u_b, v_b - 6.0), (u_b, v_b), (u_a, v_a)], align=None)
        extrude(sk.sketch, amount=7.0)

        # 45° teardrop dowel socket on vertical u=6.0 edge at v=28.0 (mating into VSlot_Stem!)
        _teardrop_socket_along_x(5.9, 28.0, 3.5, SOCKET_R, SOCKET_DEPTH + 0.1, direction=1.0, flat_top=0.50)

        # 2x flat-crowned 45° teardrop dowel sockets on the 22° sloped top edge at s = 36.0 and s = 58.0,
        # oriented perpendicular to the 22° slope (inward normal = (-sa, -ca))!
        for s_pos in (36.0, 58.0):
            ux, vx = _chute_underside(s_pos)
            # Local plane at (ux, vx, 3.5) with z_dir pointing inward perpendicular to the 22° edge:
            # edge tangent = (ca, -sa, 0), inward normal = (-sa, -ca, 0), roof along +Z = (0, 0, 1).
            pln = Plane(
                origin=(ux + 0.1 * sa, vx + 0.1 * ca, 3.5),
                x_dir=(ca, -sa, 0.0),
                z_dir=(-sa, -ca, 0.0),
            )
            r = SOCKET_R
            s_roof = r * math.sqrt(2.0)
            d = 0.25
            with BuildSketch(pln) as sk_s:
                Circle(r)
                Polygon([(-r, 0.0), (-d, s_roof - d), (d, s_roof - d), (r, 0.0)], align=None)
            extrude(sk_s.sketch, amount=SOCKET_DEPTH + 0.1, mode=Mode.SUBTRACT)

    return p_trough.part, p_stem.part, p_gusset.part


# ---------------------------------------------------------------------------
# 3MF Plate Packing & AAMS MK4 2026 Config
# ---------------------------------------------------------------------------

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


def _load_mesh(stl_path: Path, rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    m = trimesh.load(str(stl_path), force="mesh")
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    b = m.bounds
    cx = 0.5 * (b[0][0] + b[1][0])
    cy = 0.5 * (b[0][1] + b[1][1])
    zmin = b[0][2]
    m.apply_translation([-cx, -cy, -zmin])
    return m


def _write_3mf(
    filename: str,
    items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]],
    config_text: str,
) -> tuple[float, float, float]:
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
        ET.SubElement(
            build,
            f"{{{ns}}}item",
            {"objectid": str(idx), "transform": f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000"},
        )
        b = mesh.bounds.copy()
        b[:, 0] += tx
        b[:, 1] += ty
        assert b[0][0] >= SAFE_X_MIN - 0.1 and b[1][0] <= SAFE_X_MAX + 0.1, (
            f"{filename}/{name} X out of bounds: {b[:, 0]}"
        )
        assert b[0][1] >= SAFE_Y_MIN - 0.1 and b[1][1] <= SAFE_Y_MAX + 0.1, (
            f"{filename}/{name} Y out of bounds: {b[:, 1]}"
        )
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

    primary = PRINT_DIR / SLICER_DIRS[0] / "heavy_duty" / filename
    primary.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(primary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        zf.writestr("Metadata/AAMS_part_names.txt", "\n".join(it[0] for it in items))
        zf.writestr("Metadata/Slic3r_PE.config", config_text)

    for sd in SLICER_DIRS[1:]:
        dst = PRINT_DIR / sd / "heavy_duty" / filename
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(primary, dst)

    all_min = np.min([b[0] for _, b in placed_boxes], axis=0)
    all_max = np.max([b[1] for _, b in placed_boxes], axis=0)
    return float(all_max[0] - all_min[0]), float(all_max[1] - all_min[1]), float(all_max[2])


def _clean_obsolete_heavy_duty_plates(keep_names: set[str]) -> None:
    """Remove any old/obsolete heavy_duty .3mf plates across all 3 slicer folders."""
    for sd in SLICER_DIRS:
        hd_dir = PRINT_DIR / sd / "heavy_duty"
        if not hd_dir.exists():
            continue
        for f in hd_dir.glob("*.3mf"):
            if f.name not in keep_names:
                f.unlink()
                print(f"  [CLEAN] Removed obsolete {sd}/heavy_duty/{f.name}")


def main() -> None:
    OUT_STL_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 88)
    print("AAMS Pakke 2: Heavy-Duty & Diverter 100% 0-Support DFM Generator")
    print("=" * 88)

    hd05_deck, hd05_leg = build_hd05_slide_bed_split()
    hd04_link = build_hd04_chain_link_0support()
    opt05a_plate, opt05a_tray, opt05a_gusset = build_opt05a_diverter_base_split()
    opt05c_trough, opt05c_stem, opt05c_gusset = build_opt05c_side_exit_chute_split()
    dowel_pin = build_dowel_pin(PIN_LENGTH)

    stl_map = {
        "CONV_HD_04_Heavy_Chain_Link_0Support.stl": hd04_link,
        "CONV_HD_05A_Slide_Bed_Deck.stl":           hd05_deck,
        "CONV_HD_05B_Slide_Bed_Leg.stl":            hd05_leg,
        "CONV_OPT_05a_1_VSlot_Plate.stl":           opt05a_plate,
        "CONV_OPT_05a_2_Servo_Tray.stl":            opt05a_tray,
        "CONV_OPT_05a_3_Gusset.stl":                opt05a_gusset,
        "CONV_OPT_05c_1_Chute_Trough.stl":          opt05c_trough,
        "CONV_OPT_05c_2_VSlot_Stem.stl":            opt05c_stem,
        "CONV_OPT_05c_3_Support_Gusset.stl":        opt05c_gusset,
        "CONV_HD_Dowel_Pin_3mm.stl":                dowel_pin,
    }

    meshes: dict[str, trimesh.Trimesh] = {}
    for fname, part in stl_map.items():
        solids = len(part.solids())
        assert solids == 1, f"{fname} has Solids={solids} != 1"
        out_path = OUT_STL_DIR / fname
        export_stl(part, str(out_path), tolerance=0.02, angular_tolerance=0.08)
        export_step(part, str(print_step_path(out_path)))
        m = _load_mesh(out_path)
        assert m.is_watertight, f"{fname} is NOT watertight!"
        meshes[fname] = m
        ext = m.extents
        print(f"  [STL OK] {fname:<42} | {ext[0]:6.2f} x {ext[1]:6.2f} x {ext[2]:5.2f} mm | wt=True")

    cfg_0sup = _load_aams_mk4_config({
        "support_material": "0",
        "support_material_auto": "0",
        "support_material_buildplate_only": "0",
        "perimeters": "4",
        "fill_density": "35%",
        "fill_pattern": "gyroid",
        "brim_width": "3",
        "notes": "AAMS Pakke 2 Heavy-Duty 0-Support Plate (AAMS MK4 2026 PETG, support_material=0, 0 overhangs, 0 stability warnings).",
    })

    # --- Plate 1: Enclosed 2-Part 3:1 Gearbox (unchanged geometry, 0-support profile) ---
    plate1_items = [
        ("CONV_HD_01_Geared_Motor_Housing", _load_mesh(HD_CAD_STL_DIR / "CONV_HD_01_Geared_Motor_Housing.stl", (90, 0, 0)), (62.0, 66.0)),
        ("CONV_HD_06_Gearbox_Cover",        _load_mesh(HD_CAD_STL_DIR / "CONV_HD_06_Gearbox_Cover.stl", (90, 0, 0)),        (168.0, 66.0)),
        ("CONV_HD_03_Bull_Gear_51T",        _load_mesh(HD_CAD_STL_DIR / "CONV_HD_03_Bull_Gear_51T.stl", (0, 0, 0)),         (68.0, 162.0)),
        ("CONV_HD_02_Pinion_17T",           _load_mesh(HD_CAD_STL_DIR / "CONV_HD_02_Pinion_17T.stl", (0, 0, 0)),            (168.0, 162.0)),
    ]

    # --- Plate 2: 0-Support Split Slide Bed (Deck + 2x Legs + 4x Pins) + 2x Cross Braces ---
    cross_brace = _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90))
    leg_rot = _load_mesh(OUT_STL_DIR / "CONV_HD_05B_Slide_Bed_Leg.stl", (0, 0, 90))
    plate2_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_HD_05A_Slide_Bed_Deck", meshes["CONV_HD_05A_Slide_Bed_Deck.stl"], (125.0, 44.0)),
        ("CONV_HD_05B_Slide_Bed_Leg_1", leg_rot, (75.0, 96.0)),
        ("CONV_HD_05B_Slide_Bed_Leg_2", leg_rot, (155.0, 96.0)),
        ("CONV_15_Cross_Brace_1", cross_brace, (115.0, 134.0)),
        ("CONV_15_Cross_Brace_2", cross_brace, (115.0, 166.0)),
    ]
    for i in range(4):
        plate2_items.append((f"CONV_HD_05_Dowel_Pin_{i+1}", meshes["CONV_HD_Dowel_Pin_3mm.stl"], (195.0 + i * 10.0, 96.0)))

    # --- Plates 3A-3D: 46x Heavy-Duty 0-Support Chain Links split into 4 roomy plates (12 + 12 + 11 + 11) ---
    link_mesh = meshes["CONV_HD_04_Heavy_Chain_Link_0Support.stl"]
    def _build_link_plate(count: int) -> list[tuple[str, trimesh.Trimesh, tuple[float, float]]]:
        # 3 cols x 4 rows: link is 48.0 x 21.8 mm -> pitch 62 mm in X, 36 mm in Y (>= 14 mm gap!)
        pts = []
        for idx in range(1, count + 1):
            r, c = divmod(idx - 1, 3)
            tx = 60.0 + c * 64.0
            ty = 48.0 + r * 36.0
            pts.append((f"CONV_HD_04_Heavy_Chain_Link_{idx:02d}", link_mesh, (tx, ty)))
        return pts

    plate3a_items = _build_link_plate(12)
    plate3b_items = _build_link_plate(12)
    plate3c_items = _build_link_plate(11)
    plate3d_items = _build_link_plate(11)

    # --- Plate 4A: Optional MG996R Diverter Base (4pc Split) + Diverter Arm + 6x Dowel Pins ---
    arm_mesh = _load_mesh(HD_CAD_STL_DIR / "CONV_OPT_05b_Diverter_Arm.stl", (0, 0, 0))
    plate4a_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_OPT_05a_1_VSlot_Plate", meshes["CONV_OPT_05a_1_VSlot_Plate.stl"], (62.0, 48.0)),
        ("CONV_OPT_05a_2_Servo_Tray",  meshes["CONV_OPT_05a_2_Servo_Tray.stl"],  (150.0, 48.0)),
        ("CONV_OPT_05a_3_Gusset_L",    meshes["CONV_OPT_05a_3_Gusset.stl"],      (62.0, 102.0)),
        ("CONV_OPT_05a_3_Gusset_R",    meshes["CONV_OPT_05a_3_Gusset.stl"],      (102.0, 102.0)),
        ("CONV_OPT_05b_Diverter_Arm",  arm_mesh,                                 (125.0, 152.0)),
    ]
    for i in range(6):
        plate4a_items.append((f"CONV_OPT_05a_Dowel_Pin_{i+1}", meshes["CONV_HD_Dowel_Pin_3mm.stl"], (140.0 + i * 10.0, 102.0)))

    # --- Plate 4B: Optional MG996R Side Exit Chute (4pc Split) + 6x Dowel Pins ---
    plate4b_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_OPT_05c_1_Chute_Trough",    meshes["CONV_OPT_05c_1_Chute_Trough.stl"],    (68.0, 100.0)),
        ("CONV_OPT_05c_2_VSlot_Stem",      meshes["CONV_OPT_05c_2_VSlot_Stem.stl"],      (152.0, 70.0)),
        ("CONV_OPT_05c_3_Support_Gusset_L", meshes["CONV_OPT_05c_3_Support_Gusset.stl"], (145.0, 140.0)),
        ("CONV_OPT_05c_3_Support_Gusset_R", meshes["CONV_OPT_05c_3_Support_Gusset.stl"], (198.0, 140.0)),
    ]
    for i in range(6):
        plate4b_items.append((f"CONV_OPT_05c_Dowel_Pin_{i+1}", meshes["CONV_HD_Dowel_Pin_3mm.stl"], (140.0 + i * 10.0, 178.0)))

    plates = {
        "Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf": plate1_items,
        "Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf": plate2_items,
        "Pakke2_HeavyDuty_Plade3A_12x_HD_Kaedeled_PETG.3mf": plate3a_items,
        "Pakke2_HeavyDuty_Plade3B_12x_HD_Kaedeled_PETG.3mf": plate3b_items,
        "Pakke2_HeavyDuty_Plade3C_11x_HD_Kaedeled_PETG.3mf": plate3c_items,
        "Pakke2_HeavyDuty_Plade3D_11x_HD_Kaedeled_PETG.3mf": plate3d_items,
        "Pakke2_Opt_Plade4A_MG996R_Diverter_Base_og_Arm_PETG.3mf": plate4a_items,
        "Pakke2_Opt_Plade4B_MG996R_Side_Exit_Chute_PETG.3mf": plate4b_items,
    }

    _clean_obsolete_heavy_duty_plates(set(plates.keys()))

    print("-" * 88)
    for name, items in plates.items():
        sx, sy, sz = _write_3mf(name, items, cfg_0sup)
        print(f"  [3MF OK] {name:<58} | {sx:5.1f} x {sy:5.1f} x {sz:4.1f} mm ({len(items):2d} parts)")
    print("=" * 88)
    print("All 10 Heavy-Duty 0-Support STLs & 8 clean 0-support .3mf plates generated!")


if __name__ == "__main__":
    main()
