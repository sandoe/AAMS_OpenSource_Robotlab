#!/usr/bin/env python3
"""
AAMS Pakke 2: 100% Flat-Printable, ZERO-Support, ZERO-Overhang, ZERO-Stability-Warning
DFM Generator for all remaining Pakke 2 standard 3D parts.

Generates watertight STLs in:
  machines/02_modular_conveyor/02_print_files/stl/dfm_0support/

Packs 3 clean, ready-to-print .3mf plates using the official AAMS MK4 2026 PETG profile
with `support_material = 0` in:
  machines/02_modular_conveyor/02_print_files/{bambu_orca,prusa,creality_generic}/standard/

  - Pakke2_0Support_PladeA_Portal_Boks_Laag_PETG.3mf
      CONV_07_Sensor_Gantry (Ry=+90°, flat -X backplane down)
      CONV_09_Electronics_Box_ESP32 (floor down, 45° roofs & ramped snap-lips)
      CONV_13A_Lid_Plate + 2x CONV_13B_Glide_Runner (2-piece split, exterior down)
  - Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG.3mf
      CONV_10A_Chute_Body + CONV_10B/C_Mount_Brackets (3-piece split)
      2x CONV_11_Support_Leg (Ry=90°, broad X side down, 45° roofs)
      2x CONV_14_Tensioner_Slider (Rx=90°, broad Y face down, 45° roof)
      CONV_08A_Encoder_Disc + CONV_08B_Clamping_Collar (2-piece keyed)
      CONV_12A_Puck_Body + CONV_12B_Puck_Cap (2-piece keyed puck, 0 support)
      Poka-Yoke Ø3.0 mm dowel pins
  - Pakke2_0Support_PladeC_Sensorbeslag_OPT01-04_PETG.3mf
      CONV_OPT_01_Inductive_M12_Mount (0-support)
      CONV_OPT_02_TCS34725_Color_Mount (3-piece split flat on Z=0)
      CONV_OPT_03_VL53L0X_ToF_Mount (flat lower corners + 45° roofs)
      CONV_OPT_04_HCSR04_Ultrasonic_Mount (2-piece split, faceplate front-down)
      Poka-Yoke Ø3.0 mm dowel pins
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
    Circle,
    Cone,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    RegularPolygon,
    Rot,
    export_step,
    export_stl,
    extrude,
)

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
OUT_STL_DIR = PRINT_DIR / "stl" / "dfm_0support"
OPT_STL_DIR = PRINT_DIR / "stl" / "optional_addons"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")
AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"

# Poka-Yoke Ø3.0 mm alignment dowel pin constants
SOCKET_DIA = 3.35
SOCKET_R = SOCKET_DIA / 2.0
PIN_DIA = 3.00
PIN_R = PIN_DIA / 2.0
PIN_CHAMFER = 0.40
PIN_LENGTH = 6.00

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


# ---------------------------------------------------------------------------
# DFM Geometry Helpers (45° Printable Roofs & Teardrop Holes)
# ---------------------------------------------------------------------------

def _rounded_box(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, r: float = 2.0, mode=Mode.ADD):
    with BuildSketch(Plane.XY.offset(cz - 0.5 * sz)) as sk:
        with Locations((cx, cy)):
            RectangleRounded(sx, sy, radius=min(r, 0.45 * min(sx, sy)))
    extrude(sk.sketch, amount=sz, mode=mode)


def _teardrop_hole_along_x(cx: float, cy: float, cz: float, r: float, length: float, roof_axis: str = "+Z", flat_top: float = 0.0):
    """Horizontal hole along X with a 45° teardrop roof pointing along `roof_axis` (+Z).
    Optional `flat_top` truncates the sharp 45° apex to a tiny printable bridge width (<=0.5 mm)
    to increase roof wall thickness when needed.
    """
    s = r * math.sqrt(2.0)
    d = 0.5 * flat_top if flat_top > 0.0 else 0.0
    with BuildSketch(Plane.YZ.offset(cx - 0.5 * length)) as sk:
        if roof_axis == "+Z":
            if d > 0.0:
                pts = [
                    (cy - r, cz),
                    (cy - r * 0.7071, cz - r * 0.7071),
                    (cy, cz - r),
                    (cy + r * 0.7071, cz - r * 0.7071),
                    (cy + r, cz),
                    (cy + r * 0.7071, cz + r * 0.7071),
                    (cy + d, cz + s - d),
                    (cy - d, cz + s - d),
                    (cy - r * 0.7071, cz + r * 0.7071),
                ]
            else:
                pts = [
                    (cy - r, cz),
                    (cy - r * 0.7071, cz - r * 0.7071),
                    (cy, cz - r),
                    (cy + r * 0.7071, cz - r * 0.7071),
                    (cy + r, cz),
                    (cy + r * 0.7071, cz + r * 0.7071),
                    (cy, cz + s),
                    (cy - r * 0.7071, cz + r * 0.7071),
                ]
        else:
            if d > 0.0:
                pts = [
                    (cy - r, cz),
                    (cy - r * 0.7071, cz + r * 0.7071),
                    (cy, cz + r),
                    (cy + r * 0.7071, cz + r * 0.7071),
                    (cy + r, cz),
                    (cy + r * 0.7071, cz - r * 0.7071),
                    (cy + d, cz - s + d),
                    (cy - d, cz - s + d),
                    (cy - r * 0.7071, cz - r * 0.7071),
                ]
            else:
                pts = [
                    (cy - r, cz),
                    (cy - r * 0.7071, cz + r * 0.7071),
                    (cy, cz + r),
                    (cy + r * 0.7071, cz + r * 0.7071),
                    (cy + r, cz),
                    (cy + r * 0.7071, cz - r * 0.7071),
                    (cy, cz - s),
                    (cy - r * 0.7071, cz - r * 0.7071),
                ]
        Polygon(pts, align=None)
    extrude(sk.sketch, amount=length, mode=Mode.SUBTRACT)


def _teardrop_hole_along_y(cx: float, cy: float, cz: float, r: float, length: float, roof_axis: str = "+Z"):
    """Horizontal hole along Y with a 45° teardrop roof pointing along +Z (or +X)."""
    s = r * math.sqrt(2.0)
    # Plane.XZ has normal (0, -1, 0), x_dir=(1,0,0), y_dir=(0,0,1)
    pln = Plane(origin=(0.0, cy - 0.5 * length, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    # For z_dir=(0,1,0), x_dir=(1,0,0) => y_dir = z_dir x x_dir = (0,0,-1)! So v = -z!
    with BuildSketch(pln) as sk:
        if roof_axis == "+Z":
            pts = [
                (cx - r, -cz),
                (cx - r * 0.7071, -(cz - r * 0.7071)),
                (cx, -(cz - r)),
                (cx + r * 0.7071, -(cz - r * 0.7071)),
                (cx + r, -cz),
                (cx + r * 0.7071, -(cz + r * 0.7071)),
                (cx, -(cz + s)),
                (cx - r * 0.7071, -(cz + r * 0.7071)),
            ]
        elif roof_axis == "+X":
            pts = [
                (cx, -(cz - r)),
                (cx - r * 0.7071, -(cz - r * 0.7071)),
                (cx - r, -cz),
                (cx - r * 0.7071, -(cz + r * 0.7071)),
                (cx, -(cz + r)),
                (cx + r * 0.7071, -(cz + r * 0.7071)),
                (cx + s, -cz),
                (cx + r * 0.7071, -(cz - r * 0.7071)),
            ]
        else:
            raise ValueError(roof_axis)
        Polygon(pts, align=None)
    extrude(sk.sketch, amount=length, mode=Mode.SUBTRACT)


def _gable_cutout_along_y(cx: float, cy: float, z_bot: float, z_shoulder: float, width_x: float, depth_y: float):
    """Rectangular cutout through a Y-normal wall with a 45° peaked gable roof (0 overhang)."""
    hw = 0.5 * width_x
    z_peak = z_shoulder + hw
    pln = Plane(origin=(0.0, cy - 0.5 * depth_y, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    with BuildSketch(pln) as sk:
        Polygon(
            [
                (cx - hw, -z_bot),
                (cx + hw, -z_bot),
                (cx + hw, -z_shoulder),
                (cx, -z_peak),
                (cx - hw, -z_shoulder),
            ],
            align=None,
        )
    extrude(sk.sketch, amount=depth_y, mode=Mode.SUBTRACT)


def _gable_cutout_along_x(cx: float, cy: float, z_bot: float, z_shoulder: float, width_y: float, depth_x: float):
    """Rectangular cutout through an X-normal wall with a 45° peaked gable roof (0 overhang)."""
    hw = 0.5 * width_y
    z_peak = z_shoulder + hw
    with BuildSketch(Plane.YZ.offset(cx - 0.5 * depth_x)) as sk:
        Polygon(
            [
                (cy - hw, z_bot),
                (cy + hw, z_bot),
                (cy + hw, z_shoulder),
                (cy, z_peak),
                (cy - hw, z_shoulder),
            ],
            align=None,
        )
    extrude(sk.sketch, amount=depth_x, mode=Mode.SUBTRACT)


def build_dowel_pin(length: float = PIN_LENGTH):
    """Double-chamfered Ø3.00 mm Poka-Yoke alignment dowel pin (printed flat vertically with brim)."""
    c = PIN_CHAMFER
    body_h = length - 2.0 * c
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.5 * c)):
            Cone(bottom_radius=PIN_R - c, top_radius=PIN_R, height=c)
        with Locations((0.0, 0.0, c + 0.5 * body_h)):
            Cylinder(radius=PIN_R, height=body_h)
        with Locations((0.0, 0.0, c + body_h + 0.5 * c)):
            Cone(bottom_radius=PIN_R, top_radius=PIN_R - c, height=c)
    return p.part


# ---------------------------------------------------------------------------
# 1. CONV_10_Sorting_Chute_End — 3-Piece Split (100% Flat on Z = 0)
# ---------------------------------------------------------------------------

def build_conv10_sorting_chute_3pc():
    """
    3-piece flat-printable split:
      - CONV_10A_Chute_Body: Flat 42 x 52 x 3.6 mm floor + twin 12.0 mm side walls +
        2 asymmetric Ø3.35 mm through-holes on each side flange for Poka-Yoke pins.
      - CONV_10B_Mount_Bracket_L & CONV_10C_Mount_Bracket_R: Flat 24 x 12 x 4.2 mm
        mounting brackets with vertical Ø4.2 mm M4 hole + matching asymmetric Ø3.35 mm pin holes.
    """
    with BuildPart() as body:
        # Flat slide floor on Z in [0, 3.6]
        with Locations((0.0, 0.0, 1.8)):
            Box(42.0, 52.0, 3.6)
        # Side guide walls (Z in [3.6, 15.6])
        for sy in (-24.4, 24.4):
            with Locations((0.0, sy, 9.6)):
                Box(42.0, 3.2, 12.0)
        # Flat outboard mounting ears at rear (-X) flush on Z in [0, 4.2] for bracket mating
        for sy in (-1.0, 1.0):
            with Locations((-14.5, sy * 30.0, 2.1)):
                Box(13.0, 8.0, 4.2)
            # Asymmetric Poka-Yoke pin holes (x = -17.8 and x = -11.8 -> >= 1.525 mm end walls!)
            for px in (-17.8, -11.8):
                with Locations((px, sy * 30.5, 2.1)):
                    Cylinder(radius=SOCKET_R, height=6.0, mode=Mode.SUBTRACT)

    brackets = []
    for side_sign in (-1.0, 1.0):
        with BuildPart() as brk:
            # Flat mounting arm on Z in [0, 4.2]
            _rounded_box(0.0, 0.0, 2.1, 26.0, 10.0, 4.2, r=2.0)
            # M4 mounting hole at x = -8.0
            with Locations((-8.0, 0.0, 2.1)):
                Cylinder(radius=2.1, height=6.0, mode=Mode.SUBTRACT)
            # Asymmetric Poka-Yoke dowel holes matching ear (6.0 mm pitch)
            for px in (2.7, 8.7):
                with Locations((px, side_sign * 0.5, 2.1)):
                    Cylinder(radius=SOCKET_R, height=6.0, mode=Mode.SUBTRACT)
        brackets.append(brk.part)

    return body.part, brackets[0], brackets[1]


# ---------------------------------------------------------------------------
# 2. CONV_13_Electronics_Box_Lid — 2-Piece Split (Exterior Face Down on Z = 0)
# ---------------------------------------------------------------------------

def build_conv13_lid_2pc():
    """
    2-piece flat-printable split:
      - CONV_13A_Lid_Plate: Printed EXTERIOR face down on Z = 0 (Z in [0, 2.5]).
        Locating skirt sits on TOP (Z in [2.5, 3.7]) -> 0 overhang!
        4x M3 through-holes + 9 ventilation slots + 4x asymmetric Ø3.35 mm runner pin holes.
      - CONV_13B_Glide_Runner (x2): Flat 112.0 x 3.0 x 3.7 mm return-chain glide runners
        with 2x asymmetric Ø3.35 mm Poka-Yoke pin holes.
    """
    with BuildPart() as lid:
        # Main 2.5 mm plate flat on Z in [0, 2.5] (61.0 mm width gives >= 0.40 mm clearance to CONV_09 towers!)
        _rounded_box(0.0, 0.0, 1.25, 147.4, 61.0, 2.5, r=4.0)
        # 1.2 mm locating skirt ON TOP (Z in [2.5, 3.7]) -> 0 overhang!
        _rounded_box(0.0, 0.0, 3.1, 140.4, 56.0, 1.2, r=2.2)
        _rounded_box(0.0, 0.0, 3.1, 135.4, 51.0, 2.0, r=1.8, mode=Mode.SUBTRACT)
        # Clear +Y cable cutouts & 4x corner boss reliefs in skirt
        for cx in (-48.0, 0.0, 48.0):
            with Locations((cx, 26.8, 3.1)):
                Box(13.0, 5.0, 2.4, mode=Mode.SUBTRACT)
        for lx in (-66.0, 66.0):
            for ly in (-23.0, 23.0):
                with Locations((lx, ly, 3.1)):
                    Box(11.0, 12.0, 2.6, mode=Mode.SUBTRACT)
        # 4x M3 through-holes at (+-66.5, +-22.0) (clean vertical bores, 0 overhang)
        for lx in (-66.5, 66.5):
            for ly in (-22.0, 22.0):
                with Locations((lx, ly, 2.0)):
                    Cylinder(radius=1.7, height=8.0, mode=Mode.SUBTRACT)
        # 9 ventilation slots (28.0 mm length -> |Y|<=14.0, >= 3.125 mm clear of |Y|=18.8 dowel holes)
        for lx in (-57.0, -50.0, -43.0, 6.0, 12.0, 18.0, 39.0, 46.0, 53.0):
            with Locations((lx, 0.0, 2.0)):
                Box(2.4, 28.0, 8.0, mode=Mode.SUBTRACT)
        # Asymmetric Poka-Yoke Ø3.35 mm pin holes for the 2 glide runners at |Y|=18.8
        for ry in (-18.8, 18.8):
            for px in (-42.0, 36.0):
                with Locations((px, ry, 1.25)):
                    Cylinder(radius=SOCKET_R, height=6.0, mode=Mode.SUBTRACT)

    with BuildPart() as runner:
        # Printed flat on its 6.2 mm wide face (Z in [0, 3.7] -> >= 1.425 mm side walls around Ø3.35 sockets!)
        with Locations((0.0, 0.0, 1.85)):
            Box(112.0, 6.2, 3.7)
        for px in (-42.0, 36.0):
            with Locations((px, 0.0, 1.85)):
                Cylinder(radius=SOCKET_R, height=6.0, mode=Mode.SUBTRACT)

    return lid.part, runner.part


# ---------------------------------------------------------------------------
# 3. CONV_08_Encoder_Wheel_20Slot — 2-Piece Keyed Disc + Collar (0 Support)
# ---------------------------------------------------------------------------

def build_conv08_encoder_2pc():
    """
    2-piece flat-printable split:
      - CONV_08A_Encoder_Disc: Flat Ø35.6 x 3.0 mm 20-slot codewheel on Z = 0
        (flat underside!) + slim Ø12.4 mm neck rising to Z = 9.5 mm with D-key flat.
      - CONV_08B_Clamping_Collar: Flat Ø19.4 x 10.0 mm collar on Z = 0 + Ø11.2 x 1.7 mm
        inner spacer on TOP (Z in [10.0, 11.7]) -> 0 overhang!
        Radial M3 grub-screw bore + captive M3 hex-nut slot both have 45° printable roofs!
    """
    with BuildPart() as disc:
        # Flat codewheel disc (Z in [0, 3.0])
        with Locations((0.0, 0.0, 1.5)):
            Cylinder(radius=17.8, height=3.0)
        # Slim neck (r = 6.2 mm) rising from Z = 3.0 to Z = 9.5
        with Locations((0.0, 0.0, 6.25)):
            Cylinder(radius=6.2, height=6.5)
        # 20 optical slots through disc
        for i in range(20):
            ang_deg = i * 18.0
            ang_rad = math.radians(ang_deg)
            rc = 13.55
            cx, cy = rc * math.cos(ang_rad), rc * math.sin(ang_rad)
            with Locations(Pos(cx, cy, 1.5) * Rot(0, 0, ang_deg)):
                Box(5.7, 2.0, 5.0, mode=Mode.SUBTRACT)
        # Central Ø8.16 mm shaft bore
        with Locations((0.0, 0.0, 5.0)):
            Cylinder(radius=4.08, height=14.0, mode=Mode.SUBTRACT)
        # Keyed D-flat on neck OD (Z in [3.0, 9.5], x >= 5.40 -> 1.32 mm >= 1.25 mm neck wall, 0 overhang!)
        with Locations((6.40, 0.0, 6.25)):
            Box(2.0, 12.0, 6.5, mode=Mode.SUBTRACT)

    with BuildPart() as collar:
        # 10.0 mm clamping collar flat on Z in [0, 10.0] (OD 22.8 mm -> r=11.4 mm, eliminates crescent sliver!)
        with Locations((0.0, 0.0, 5.0)):
            Cylinder(radius=11.4, height=10.0)
        # +X and +Y wrench/nut flats (x <= 5.55, y <= 9.90) so nut slot and radial grub bore exit
        # onto clean flat faces with >= 1.47 mm wall to shaft bore and ZERO feathered crescent tips!
        with Locations((8.55, 0.0, 5.0)):
            Box(6.0, 24.0, 12.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 11.90, 5.0)):
            Box(24.0, 4.0, 12.0, mode=Mode.SUBTRACT)
        # Ø11.2 x 1.7 mm inner spacer ON TOP (Z in [10.0, 11.7]) -> 0 overhang!
        with Locations((0.0, 0.0, 10.85)):
            Cylinder(radius=5.6, height=1.7)
        # Central Ø8.16 mm shaft bore
        with Locations((0.0, 0.0, 6.0)):
            Cylinder(radius=4.08, height=16.0, mode=Mode.SUBTRACT)
        # Radial M3 grub-screw bore along +Y with 45° teardrop roof (+Z) at z = 4.30 mm
        _teardrop_hole_along_y(0.0, 6.8, 4.3, 1.65, 9.5, roof_axis="+Z")
        # Captive ISO 4032 M3 hex-nut slot (open on +X flat face at x=5.20, x_min=-3.40 -> centered on x=0):
        # 2.80 mm thick along Y (y in [5.40, 8.20], wall to bore=1.32 mm, wall to OD=2.80 mm),
        # 5.90 mm flat-to-flat in Z (z_bot=1.35, z_shoulder=7.25, z_peak=8.65 -> 1.35 mm bottom & top walls!).
        _gable_cutout_along_x(1.2, 6.8, 1.35, 7.25, 2.80, 9.2)

    return disc.part, collar.part


# ---------------------------------------------------------------------------
# 4. CONV_09_Electronics_Box_ESP32 — Floor Down, 45° Roofs & Ramped Snap-Lips
# ---------------------------------------------------------------------------

def build_conv09_electronics_box_0support():
    """
    Floor down on Z = 0, preserving exact 147.4 x 70.0 x 31.5 mm footprint,
    4x V-Slot riser towers to Z = 46.0 mm, and all 4 COTS PCB zones.
    All horizontal cutouts, nut pockets, tower bore transitions, and snap-lips
    use 45° printable roofs/ramps -> ZERO overhangs, ZERO supports!
    """
    with BuildPart() as p:
        # 1. Main body: 147.4 x 70.0 x 31.5 mm (Z in [0.0, 31.5])
        _rounded_box(0.0, 0.0, 15.75, 147.4, 70.0, 31.5, r=4.0)

        # 2. 4x Integrated V-Slot Riser Towers at (X=+-65.0, |Y|=36.0) up to Z = 46.0 mm
        for ex in (-65.0, 65.0):
            for sy in (-1.0, 1.0):
                _rounded_box(ex, sy * 36.75, 15.75, 14.0, 10.5, 31.5, r=1.8)
                _rounded_box(ex, sy * 36.45, 38.75, 14.0, 11.1, 14.5, r=1.8)
                for dx_lug in (-5.25, 5.25):
                    with Locations((ex + dx_lug, sy * 36.0, 46.70)):
                        Box(3.1, 5.2, 1.6)

        # 3. Hollow interior: 141.4 x 64.0 mm, floor Z in [0.0, 2.0] (stops at Z=32.0 -> doesn't carve upper towers!)
        _rounded_box(0.0, 0.0, 17.0, 141.4, 64.0, 30.0, r=2.5, mode=Mode.SUBTRACT)

        # 3B. Local inner tower bosses (|Y| in [30.70, 42.00], Z in [0, 31.5]) so Ø7.4 mm Allen bores have >= 1.60 mm wall
        for ex in (-65.0, 65.0):
            for sy in (-1.0, 1.0):
                _rounded_box(ex, sy * 36.35, 15.75, 14.0, 11.3, 31.5, r=1.8)

        # 4. Vertical M4x10 tower bores (Ø7.4 mm bottom Allen access -> 45° cone -> Ø4.2 mm top grip, wall >= 1.40 mm!)
        for ex in (-65.0, 65.0):
            for sy in (-1.0, 1.0):
                with Locations((ex, sy * 36.0, 24.0)):
                    Cylinder(radius=2.1, height=52.0, mode=Mode.SUBTRACT)
                # Bottom Allen access Ø7.4 mm up to Z = 39.6, then 45° cone to Ø4.2 at Z = 41.2
                with Locations((ex, sy * 36.0, 19.80)):
                    Cylinder(radius=3.7, height=39.6, mode=Mode.SUBTRACT)
                with Locations((ex, sy * 36.0, 40.40)):
                    Cone(bottom_radius=3.7, top_radius=2.1, height=1.6, mode=Mode.SUBTRACT)

        # 5. 4x Inboard Captive M3 Lid Bosses at (+-66.5, +-22.0) with 45° underside support ramp
        #    and 45° peaked hex-nut pocket roof (>= 2.90 mm clearance at |y-ly|=2.75 for 2.40 mm ISO 4032 M3 nut!)
        for lx in (-66.5, 66.5):
            sx_wall = 1.0 if lx > 0 else -1.0
            for ly in (-22.0, 22.0):
                with Locations((lx, ly, 27.25)):
                    Box(8.4, 8.8, 8.5)
                # 45° underside ramp from boss bottom (Z=23.0) down to outer X wall (X = sx_wall*70.7)
                pln_r = Plane(origin=(0.0, ly - 4.4, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
                x_inner = lx - sx_wall * 4.2
                x_wall = sx_wall * 70.7
                ramp_h = abs(x_wall - x_inner)
                with BuildSketch(pln_r):
                    Polygon(
                        [
                            (x_inner, -23.0),
                            (x_wall, -23.0),
                            (x_wall, -(23.0 - ramp_h)),
                        ],
                        align=None,
                    )
                extrude(amount=8.8)
                # Vertical M3 through-bore
                with Locations((lx, ly, 28.0)):
                    Cylinder(radius=1.6, height=11.0, mode=Mode.SUBTRACT)
                # Captive M3 hex-nut slot with 45° gable roof (z_bot=24.60, z_shoulder=27.35, z_peak=30.25 -> 2.90 mm nut height!)
                _gable_cutout_along_x(lx - sx_wall * 1.0, ly, 24.60, 27.35, 5.80, 8.6)

        # 6. Internal Zone Dividers (open-top U-slots -> 0 overhang!)
        for dx_div in (-33.0, -1.0, 24.0):
            with Locations((dx_div, 0.0, 10.0)):
                Box(1.6, 63.0, 16.0)
            for wy in (-14.0, 14.0):
                with Locations((dx_div, wy, 14.0)):
                    Box(4.0, 16.0, 14.0, mode=Mode.SUBTRACT)

        # 7. Front (-Y) USB-C Port Cutout (open to top Z=31.5 -> 0 overhang!)
        with Locations((-49.0, -33.5, 24.5)):
            Box(16.0, 8.0, 16.0, mode=Mode.SUBTRACT)

        # 8. Front (-Y) RJ45 Ethernet Cutout (45° gable roof above Z=22.0 -> 0 overhang!)
        _gable_cutout_along_y(-17.0, -33.5, 7.0, 22.0, 17.5, 8.0)

        # 9. Cooling Louvers on Front Wall (-Y, 45° gable roofs) + Open-top +Y Cable Grommets + DC Jack (teardrop)
        for lx in (4.0, 26.0, 46.0):
            _gable_cutout_along_y(lx, -33.5, 9.0, 22.0, 2.8, 8.0)
        for cx_wire in (-48.0, 0.0, 48.0):
            with Locations((cx_wire, 33.5, 27.5)):
                Box(12.0, 8.0, 10.0, mode=Mode.SUBTRACT)
        _teardrop_hole_along_y(22.0, 33.5, 15.0, 5.75, 10.0, roof_axis="+Z")

        # 10. Zone 1: ESP32 DevKit V1 Elevated Snap-Cradle with 45° ramped snap-lip undersides!
        for sgn_cr in (-1.0, 1.0):
            with Locations((-49.0 + sgn_cr * 14.20, 1.0, 10.0)):
                Box(1.8, 52.0, 16.0)
            with Locations((-49.0 + sgn_cr * 15.25, 1.0, 19.6)):
                Box(1.8, 10.0, 3.6)
            # 45° ramped snap-lip (no horizontal underside!)
            x_outer = -49.0 + sgn_cr * 15.25
            x_tip = -49.0 + sgn_cr * 13.85
            pln_lip = Plane(origin=(0.0, 1.0 - 4.0, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
            with BuildSketch(pln_lip):
                Polygon(
                    [
                        (x_outer, -19.2),
                        (x_tip, -20.6),
                        (x_tip, -21.4),
                        (x_outer, -21.4),
                    ],
                    align=None,
                )
            extrude(amount=8.0)

        # 11-13. Zones 2, 3, 4 M3x6 Standoffs (100% vertical -> 0 overhang)
        standoffs = [
            # Zone 2 (W5500)
            (-28.5, -25.0), (-28.5, 17.0), (-5.5, -25.0), (-5.5, 17.0),
            # Zone 3 (LM2596S)
            (3.9, -14.95), (19.1, 14.20),
            # Zone 4 (TMC2209)
            (28.75, -17.75), (28.75, 17.75), (64.25, -17.75), (64.25, 17.75),
        ]
        for sx, sy in standoffs:
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=2.7, height=4.5)
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=1.38, height=5.5, mode=Mode.SUBTRACT)

        # AAMS Standard 24V PLC Side-Expansion Interface on -Y wall (45° teardrop M3 holes + 45° gable pass-through)
        for px in (-30.0, 10.0):
            _teardrop_hole_along_y(px, -33.5, 16.0, 1.45, 8.0, roof_axis="+Z")
        _gable_cutout_along_y(-10.0, -33.5, 12.0, 18.0, 12.0, 8.0)

    return p.part


# ---------------------------------------------------------------------------
# 5. CONV_11_Support_Leg (x2) — Broad X Side Down (Ry=90°), 45° Roofs
# ---------------------------------------------------------------------------

def build_conv11_support_leg_0support():
    """
    Printed on its broad X = -9.0 side (rotated Ry = +90° so X -> +Z_print in [0, 18.0]).
    - V-Slot alignment tongues extended flush to X = -9.0 (45° chamfer on X = +9.0) -> 0 overhang!
    - Lightening windows along X are vertical through-holes -> 0 overhang!
    - 4x M4 bench-mount holes, 2x M4 V-slot holes, and 2x rubber-foot pockets have 45° roofs
      pointing in +Z_print!
    """
    VSLOT_Z = 56.0
    with BuildPart() as p:
        # Bench-mount base flange (18.0 x 130.0 x 10.0 mm)
        with Locations((0.0, 0.0, 5.0)):
            Box(18.0, 130.0, 10.0)
        # Central cross-beam
        with Locations((0.0, 0.0, 12.0)):
            Box(18.0, 101.6, 4.0)
        for sy in (-1.0, 1.0):
            # Twin vertical columns at Y = +-36.0
            with Locations((0.0, sy * 36.0, 30.0)):
                Box(18.0, 20.0, 32.0)
            # V-Slot alignment tongue flush to X=-9.0..+9.0 (0 overhang!)
            with Locations((0.0, sy * 36.0, 46.7)):
                Box(18.0, 5.2, 1.6)
            # Inner retaining lip
            with Locations((0.0, sy * 25.5, 42.5)):
                Box(18.0, 2.0, 7.0)
            # Outer clamping column
            with Locations((0.0, sy * 48.4, 50.0)):
                Box(18.0, 4.8, 28.0)
            # M4 V-Slot clamping hole along Y -> 45° teardrop roof pointing in +X (+Z_print!)
            _teardrop_hole_along_y(0.0, sy * 48.4, VSLOT_Z, 2.1, 12.0, roof_axis="+X")
            # 4x M4 bench-mount holes along Z -> 45° teardrop roof pointing in +X (+Z_print!)
            for by in (58.0, 19.0):
                s = 2.2 * math.sqrt(2.0)
                r = 2.2
                cy = sy * by
                with BuildSketch(Plane.XY.offset(-1.0)):
                    Polygon(
                        [
                            (0.0, cy - r),
                            (-r * 0.7071, cy - r * 0.7071),
                            (-r, cy),
                            (-r * 0.7071, cy + r * 0.7071),
                            (0.0, cy + r),
                            (r * 0.7071, cy + r * 0.7071),
                            (s, cy),
                            (r * 0.7071, cy - r * 0.7071),
                        ],
                        align=None,
                    )
                extrude(amount=18.0, mode=Mode.SUBTRACT)
            # Column lightening window (along X = vertical in print -> 0 overhang!)
            with Locations(Pos(0.0, sy * 36.0, 28.0) * Rot(0, 90, 0)):
                Cylinder(radius=4.5, height=24.0, mode=Mode.SUBTRACT)

        for hy in (-6.0, 6.0):
            with Locations(Pos(0.0, hy, 7.0) * Rot(0, 90, 0)):
                Cylinder(radius=3.5, height=24.0, mode=Mode.SUBTRACT)

    # Rotate Ry = +90° so X=-9.0 sits flat on Z_print = 0 and +X points to +Z_print!
    # Wait: Rot(0, -90, 0) maps +X -> +Z! Let's verify: Ry(-90): (x, y, z) -> (-z, y, x).
    # So X = -9.0 -> Z = -9.0 (bottom), X = +9.0 -> Z = +9.0 (top)!
    return p.part.rotate(Axis_Y, -90.0)


# Helper axes for rotation
from build123d import Axis  # noqa: E402
Axis_X = Axis.X
Axis_Y = Axis.Y


# ---------------------------------------------------------------------------
# 6. CONV_14_Tensioner_Slider (x2) — Broad Y Face Down (Rx=90°), 45° Roof
# ---------------------------------------------------------------------------

def build_conv14_tensioner_slider_0support():
    """
    Broad Y face down on Z = 0 (Rx = +90° maps +Y -> +Z_print).
    - Ø22.15 mm 608ZZ bore & M3 hex-nut pocket are vertical -> 0 overhang!
    - Horizontal Ø3.4 mm M3 pull-screw bore along X gets a 45° teardrop roof pointing in +Z_print!
    """
    with BuildPart() as p:
        # Build directly in print orientation: X in [-14.5, +19.8], Y in [-14.5, +14.5], Z in [0, 7.0]
        with Locations((2.65, 0.0, 3.5)):
            Box(34.3, 29.0, 7.0)
        # Vertical 608ZZ bore (Ø22.15 mm)
        with Locations((0.0, 0.0, 3.5)):
            Cylinder(radius=11.075, height=10.0, mode=Mode.SUBTRACT)
        # Vertical coaxial captive M3 hex-nut pocket at x = +16.35
        with Locations((16.35, 0.0, 3.5)):
            Box(2.75, 5.75, 10.0, mode=Mode.SUBTRACT)
        # Horizontal Ø3.3 mm M3 pull-screw bore along X with flat-crowned 45° teardrop roof (+Z -> 1.42 mm roof wall!)
        _teardrop_hole_along_x(15.6, 0.0, 3.5, 1.65, 9.5, roof_axis="+Z", flat_top=0.50)
        # Vernier index grooves on TOP face only (Z = 7.0) so bottom Z = 0 is 100% flat!
        for kx in (9.5, 11.5, 13.5):
            with Locations((kx, 10.5, 6.8)):
                Box(0.8, 4.0, 0.8, mode=Mode.SUBTRACT)
    return p.part


# ---------------------------------------------------------------------------
# 7. CONV_07_Sensor_Gantry — Flat -X Backplane Down (Ry=-90°), 45° Roofs
# ---------------------------------------------------------------------------

def build_conv07_sensor_gantry_0support():
    """
    Built in local gantry coordinates where X = -22.0 is the 100% COPLANAR backplane,
    then rotated Ry = -90° so X = -22.0 sits flat on Z_print = 0 and +X points to +Z_print!
    - All horizontal holes (lightening windows, M4 V-slot holes, M12 bore, TCS34725 bore,
      7-pin slot, zip-tie eyes) have 45° teardrop/gable roofs pointing in +X (+Z_print)!
    - Protrusions perpendicular to X (M12 boss, bump lip, collimator skirt, V-slot lug)
      are extended/ramped to X = -22.0 so there are ZERO floating overhangs!
    """
    with BuildPart() as p:
        for sy in (-1.0, 1.0):
            yc = sy * 48.95
            # 1. Main upright column: x in [-22.0, +8.0], z in [-43.5, +61.0]
            with Locations((-7.0, yc, 8.75)):
                Box(30.0, 5.5, 104.5)
            # 2. V-Slot T-Nut Clamping Foot: x in [-22.0, +18.0], z in [-43.5, -22.5]
            with Locations((-2.0, yc, -33.0)):
                Box(40.0, 5.5, 21.0)
            # 3. Load-bearing shoulder: x in [-22.0, +18.0]
            with Locations((-2.0, sy * 46.25, -21.1)):
                Box(40.0, 10.9, 4.8)
            # 4. V-Slot alignment lug extended back to X = -22.0 (0 overhang!)
            with Locations((-9.25, sy * 46.3, -33.5)):
                Box(25.5, 3.4, 5.2)
            # 5. Upper arch corner gusset (coplanar at X = -22.0)
            with BuildSketch(Plane.YZ.offset(-22.0)):
                Polygon([(sy * 49.0, 55.5), (sy * 31.0, 55.5), (sy * 49.0, 38.0)], align=None)
            extrude(amount=26.0)
            # 5B. Outer side gusset ribs (coplanar at X = -22.0, wide enough to keep >= 3.0 mm wall around all 4 windows)
            gusset_pln = Plane(origin=(0.0, sy * 51.7 - (0.0 if sy > 0 else 3.0), 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
            with BuildSketch(gusset_pln):
                Polygon([(-22.0, 23.5), (-1.0, 23.5), (-8.0, -57.0), (-22.0, -57.0)], align=None)
            extrude(amount=3.0)
            # 6. Lightening windows with 45° teardrop roofs pointing in +X (+Z_print!)
            #    All 4 windows (z=-10, 3, 16, 31) at x=-14.0 (r=3.6) keep >= 3.2 mm solid rib in front
            #    and stay cleanly below the upper arch corner gusset (z >= 38.0)!
            for hz in (-10.0, 3.0, 16.0, 31.0):
                _teardrop_hole_along_y(-14.0, yc, hz, 3.6, 14.0, roof_axis="+X")
            # 7. 2x M4x10 V-Slot T-nut mounting holes per leg (45° teardrop roofs in +X!)
            for fx in (-11.5, 7.5):
                _teardrop_hole_along_y(fx, yc, -33.5, 2.1, 18.0, roof_axis="+X")
            # 8. Integrated Tapered Lateral Puck-Centering Guide Cheek (coplanar at X = -22.0!)
            with BuildSketch(Plane.XY.offset(32.3)):
                Polygon(
                    [
                        (-22.0, sy * 23.2),
                        (-10.0, sy * 18.75),
                        (24.0, sy * 18.75),
                        (24.0, sy * 22.0),
                        (-10.0, sy * 22.0),
                        (-22.0, sy * 26.5),
                    ],
                    align=None,
                )
            extrude(amount=3.9)
            with Locations((-16.0, sy * 34.5, 34.25)):
                Box(12.0, 29.0, 3.9)

        # Top Sensor Crossbeam: x in [-22.0, +25.5], z in [53.0, 61.0] (100% flush on X=-22.0!)
        with Locations((1.75, 0.0, 57.0)):
            Box(47.5, 103.4, 8.0)

        # M12 Inductive Sensor Bore at (X=+15.0, Y=0.0) with 45° teardrop roof pointing in +X (+Z_print!)
        r_m12 = 6.1
        s_m12 = r_m12 * math.sqrt(2.0)
        with BuildSketch(Plane.XY.offset(48.0)):
            Polygon(
                [
                    (15.0, -r_m12),
                    (15.0 - r_m12 * 0.7071, -r_m12 * 0.7071),
                    (15.0 - r_m12, 0.0),
                    (15.0 - r_m12 * 0.7071, r_m12 * 0.7071),
                    (15.0, r_m12),
                    (15.0 + r_m12 * 0.7071, r_m12 * 0.7071),
                    (15.0 + s_m12, 0.0),
                    (15.0 + r_m12 * 0.7071, -r_m12 * 0.7071),
                ],
                align=None,
            )
        extrude(amount=20.0, mode=Mode.SUBTRACT)

        # TCS34725 Optical Bore at (X=-10.0, Y=0.0) with 45° teardrop roof pointing in +X!
        r_opt = 4.5
        s_opt = r_opt * math.sqrt(2.0)
        with BuildSketch(Plane.XY.offset(48.0)):
            Polygon(
                [
                    (-10.0, -r_opt),
                    (-10.0 - r_opt * 0.7071, -r_opt * 0.7071),
                    (-10.0 - r_opt, 0.0),
                    (-10.0 - r_opt * 0.7071, r_opt * 0.7071),
                    (-10.0, r_opt),
                    (-10.0 + r_opt * 0.7071, r_opt * 0.7071),
                    (-10.0 + s_opt, 0.0),
                    (-10.0 + r_opt * 0.7071, -r_opt * 0.7071),
                ],
                align=None,
            )
        extrude(amount=20.0, mode=Mode.SUBTRACT)

        # TCS34725 2x M2.5 mounting holes with 45° teardrop roofs pointing in +X!
        for mx in (-7.62, 7.62):
            r_m = 1.25
            s_m = r_m * math.sqrt(2.0)
            cx = -10.0 + mx
            cy = 7.62
            with BuildSketch(Plane.XY.offset(48.0)):
                Polygon(
                    [
                        (cx, cy - r_m),
                        (cx - r_m * 0.7071, cy - r_m * 0.7071),
                        (cx - r_m, cy),
                        (cx - r_m * 0.7071, cy + r_m * 0.7071),
                        (cx, cy + r_m),
                        (cx + r_m * 0.7071, cy + r_m * 0.7071),
                        (cx + s_m, cy),
                        (cx + r_m * 0.7071, cy - r_m * 0.7071),
                    ],
                    align=None,
                )
            extrude(amount=20.0, mode=Mode.SUBTRACT)

        # 7-pin header slot at (X=-10.0, Y=-8.5) with 45° gable roof pointing in +X!
        with BuildSketch(Plane.XY.offset(48.0)):
            Polygon(
                [
                    (-19.1, -10.1),
                    (-19.1, -6.9),
                    (-0.9, -6.9),
                    (0.7, -8.5),
                    (-0.9, -10.1),
                ],
                align=None,
            )
        extrude(amount=20.0, mode=Mode.SUBTRACT)

    # Rotate Ry = -90° so X = -22.0 sits 100% flat on Z_print = 0 and +X points to +Z_print!
    return p.part.rotate(Axis_Y, -90.0)


# ---------------------------------------------------------------------------
# 8. CONV_12_Workpiece_Puck_35mm — 2-Piece Keyed Body + Top Cap (0 Support)
# ---------------------------------------------------------------------------

def build_conv12_puck_2pc():
    """
    2-piece 0-support Workpiece Puck (Ø35.0 x 18.0 mm exact external silhouette):
      - CONV_12A_Puck_Body: Ø35.0 x 14.0 mm with 45° chamfered upper waist (0 overhang!)
        and open-top Ø18.40 x 2.00 mm DIN 9021 M6 washer pocket + Ø20.4 x 1.0 mm cap seat.
      - CONV_12B_Puck_Cap: Ø25.0 x 4.0 mm flat top cap printed TOP-DOWN on Z = 0
        with a Ø20.0 x 1.0 mm locating spigot on top -> 0 overhang!
    """
    with BuildPart() as body:
        # Lower cylinder Z in [0, 4.9]
        with Locations((0.0, 0.0, 2.45)):
            Cylinder(radius=17.5, height=4.9)
        # Waist cylinder Z in [4.9, 9.1] (r = 15.8)
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=15.8, height=4.2)
        # 45° conical ramp from r = 15.8 at Z = 9.1 to r = 17.5 at Z = 10.8 (0 overhang!)
        with Locations((0.0, 0.0, 9.95)):
            Cone(bottom_radius=15.8, top_radius=17.5, height=1.7)
        # Upper cylinder Z in [10.8, 14.0]
        with Locations((0.0, 0.0, 12.4)):
            Cylinder(radius=17.5, height=3.2)
        # Open-top DIN 9021 M6 washer pocket (Ø18.40 mm, Z in [11.0, 14.0])
        with Locations((0.0, 0.0, 12.5)):
            Cylinder(radius=9.20, height=3.5, mode=Mode.SUBTRACT)
        # Cap locating counterbore (Ø20.40 mm, Z in [13.0, 14.0])
        with Locations((0.0, 0.0, 13.5)):
            Cylinder(radius=10.20, height=1.2, mode=Mode.SUBTRACT)

    with BuildPart() as cap:
        # Top cap printed TOP-DOWN on Z in [0, 4.0]
        with Locations((0.0, 0.0, 2.0)):
            Cylinder(radius=12.5, height=4.0)
        # Locating spigot on TOP (Z in [4.0, 5.0]) -> 0 overhang!
        with Locations((0.0, 0.0, 4.5)):
            Cylinder(radius=10.0, height=1.0)

    return body.part, cap.part


# ---------------------------------------------------------------------------
# 9. Optional Sensor Mounts (CONV_OPT_01..04) — 0-Support Flat-Printable
# ---------------------------------------------------------------------------

def build_conv_opt01_inductive_m12_0support():
    """CONV_OPT_01_Inductive_M12_Mount: Flat L-bracket printed on its side (0 overhang)."""
    with BuildPart() as p:
        # Flat plate 40 x 50 x 6.0 mm on Z = 0 with M12 bore + 2x M4 V-slot mounting holes
        _rounded_box(0.0, 0.0, 3.0, 40.0, 50.0, 6.0, r=3.0)
        # M12 sensor bore
        with Locations((0.0, 12.0, 3.0)):
            Cylinder(radius=6.2, height=8.0, mode=Mode.SUBTRACT)
        # 2x M4 V-slot mounting holes
        for sx in (-10.0, 10.0):
            with Locations((sx, -15.0, 3.0)):
                Cylinder(radius=2.2, height=8.0, mode=Mode.SUBTRACT)
    return p.part


def build_conv_opt02_tcs34725_3pc():
    """
    CONV_OPT_02_TCS34725_Color_Mount — 3-Piece Split (100% flat on Z = 0):
      - OPT02A_Base: 40 x 22 x 5.0 mm V-slot base with 2x M4 holes + 2x Ø3.35 mm pin holes.
      - OPT02B_Arm: 42 x 16 x 5.0 mm connecting arm with 4x Ø3.35 mm pin holes.
      - OPT02C_Head: 28 x 28 x 5.0 mm TCS34725 sensor head with optical bore + 2x M2.5 + 2x Ø3.35 mm pin holes.
    """
    with BuildPart() as base:
        _rounded_box(0.0, 0.0, 2.5, 40.0, 22.0, 5.0, r=2.5)
        for sx in (-12.0, 12.0):
            with Locations((sx, -4.0, 2.5)):
                Cylinder(radius=2.2, height=8.0, mode=Mode.SUBTRACT)
        for px in (-6.0, 7.0):
            with Locations((px, 5.5, 2.5)):
                Cylinder(radius=SOCKET_R, height=8.0, mode=Mode.SUBTRACT)

    with BuildPart() as arm:
        _rounded_box(0.0, 0.0, 2.5, 42.0, 16.0, 5.0, r=2.5)
        for px in (-15.0, -2.0, 9.0, 16.0):
            with Locations((px, 0.0, 2.5)):
                Cylinder(radius=SOCKET_R, height=8.0, mode=Mode.SUBTRACT)

    with BuildPart() as head:
        _rounded_box(0.0, 0.0, 2.5, 28.0, 28.0, 5.0, r=2.5)
        with Locations((0.0, 2.0, 2.5)):
            Cylinder(radius=4.5, height=8.0, mode=Mode.SUBTRACT)
        for mx in (-7.62, 7.62):
            with Locations((mx, 9.62, 2.5)):
                Cylinder(radius=1.25, height=8.0, mode=Mode.SUBTRACT)
        for px in (-6.0, 7.0):
            with Locations((px, -9.0, 2.5)):
                Cylinder(radius=SOCKET_R, height=8.0, mode=Mode.SUBTRACT)

    return base.part, arm.part, head.part


def build_conv_opt03_vl53l0x_0support():
    """CONV_OPT_03_VL53L0X_ToF_Mount: Flat lower corners on Z = 0 + 45° roofs on all horizontal holes."""
    with BuildPart() as p:
        # Flat base 40 x 24 x 5.0 mm on Z = 0
        _rounded_box(0.0, 0.0, 2.5, 40.0, 24.0, 5.0, r=2.5)
        # Vertical sensor wall (40 x 5.0 x 22.0 mm) flush at Y = +9.5
        with Locations((0.0, 9.5, 11.0)):
            Box(40.0, 5.0, 22.0)
        # 2x M4 V-slot mounting holes in base (vertical -> 0 overhang)
        for sx in (-12.0, 12.0):
            with Locations((sx, -4.0, 2.5)):
                Cylinder(radius=2.2, height=8.0, mode=Mode.SUBTRACT)
        # VL53L0X optical window & 2x M2.5 holes in vertical wall with 45° roofs (+Z)!
        _gable_cutout_along_y(0.0, 9.5, 10.0, 15.0, 10.0, 8.0)
        for mx in (-9.5, 9.5):
            _teardrop_hole_along_y(mx, 9.5, 13.0, 1.35, 8.0, roof_axis="+Z")
    return p.part


def build_conv_opt04_hcsr04_2pc():
    """
    CONV_OPT_04_HCSR04_Ultrasonic_Mount — 2-Piece Split (100% flat on Z = 0):
      - OPT04A_Faceplate: 52 x 26 x 4.5 mm printed FRONT-DOWN on Z = 0 with twin Ø16.4 mm
        transducer bores (26.0 mm C-C) + 2x Ø3.35 mm Poka-Yoke pin holes.
      - OPT04B_Base: 52 x 22 x 5.0 mm V-slot base flat on Z = 0 with 2x M4 holes + 2x Ø3.35 mm pin holes.
    """
    with BuildPart() as face:
        _rounded_box(0.0, 0.0, 2.25, 52.0, 26.0, 4.5, r=2.5)
        for tx in (-13.0, 13.0):
            with Locations((tx, 2.0, 2.25)):
                Cylinder(radius=8.2, height=8.0, mode=Mode.SUBTRACT)
        for px in (-16.0, 14.0):
            with Locations((px, -9.0, 2.25)):
                Cylinder(radius=SOCKET_R, height=8.0, mode=Mode.SUBTRACT)

    with BuildPart() as base:
        _rounded_box(0.0, 0.0, 2.5, 52.0, 22.0, 5.0, r=2.5)
        for sx in (-16.0, 16.0):
            with Locations((sx, -4.0, 2.5)):
                Cylinder(radius=2.2, height=8.0, mode=Mode.SUBTRACT)
        for px in (-16.0, 14.0):
            with Locations((px, 6.0, 2.5)):
                Cylinder(radius=SOCKET_R, height=8.0, mode=Mode.SUBTRACT)

    return face.part, base.part


# ---------------------------------------------------------------------------
# 10. CONV_06_Chain_Link_0Support — Bed-Connected D-Crown Knuckles (0 Support)
# ---------------------------------------------------------------------------

def build_conv06_chain_link_0support():
    """
    0-Support CONV_06_Chain_Link (Pitch = 15.0 mm, Width = 48.0 mm):
      - Same hinge axes (x=+-7.5, z=-1.2), same knuckle Y spans, same Ø1.95/Ø2.36 bores & blind pin stop.
      - Each hinge knuckle has a bed-connected D-shaped crown reaching z=+3.0 (Z_print=0 when printed upside-down)
        with a 45° outer chamfer (x_outer = +-2.20 at z=+3.0 expanding to +-3.03 at z=+2.17 -> <=45° overhang,
        0 loose extrusions, 0 warnings in PrusaSlicer 2.9.6 with support_material=0).
      - Matching D-profile clearance cutouts (+0.20 mm) verified 0.0000 mm³ interference across 0..30° articulation.
      - Returned oriented upside-down (Rot(180, 0, 90)), ready for flat Z = 0 printing (48.0 x 21.06 x 7.23 mm).
    """
    r_eye = 3.03
    r_cut = 3.23
    z_pin = -1.2
    z_top = 3.0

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
        # Top slat: z in [-0.4, +3.0]
        with Locations((0.0, 0.0, 1.3)):
            Box(13.6, 48.0, 3.4)
        # Underside center & side guide ribs
        with Locations((0.0, 0.0, -1.2)):
            Box(12.4, 10.0, 2.8)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.2)):
                Box(12.8, 2.8, 2.8)
        # Sprocket tooth windows (5.20 mm X-span gives 1.67 mm >= 1.25 mm load-bearing drive web, 0.000 mm³ sprocket clash!)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(5.2, 8.0, 8.0, mode=Mode.SUBTRACT)

        # Interleaving clearance cutouts (matching D-profile + 0.20 mm clearance)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=6.6, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(yc - 3.3)):
                Polygon(_d_crown_profile(7.5, r_cut, 2.40), align=None)
            extrude(amount=6.6, mode=Mode.SUBTRACT)
        for yc, cut_height in ((-20.9, 7.2), (-6.8, 6.2), (6.8, 6.2), (20.9, 7.2)):
            with Locations(Pos(-7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=cut_height, mode=Mode.SUBTRACT)
            # Plane.XZ normal is -Y: start at the positive-Y end of each cut.
            with BuildSketch(Plane.XZ.offset(-(yc + 0.5 * cut_height))):
                Polygon(_d_crown_profile(-7.5, r_cut, 2.40), align=None)
            extrude(amount=cut_height, mode=Mode.SUBTRACT)

        # Strengthened hinge eyes + bed-connected D-crowns (45 deg outer chamfer -> 0 loose extrusions!)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=5.8)
            with BuildSketch(Plane.XZ.offset(yc - 2.9)):
                Polygon(_d_crown_profile(7.5, r_eye, 2.20), align=None)
            extrude(amount=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=6.2)
            with BuildSketch(Plane.XZ.offset(yc - 3.1)):
                Polygon(_d_crown_profile(-7.5, r_eye, 2.20), align=None)
            extrude(amount=6.2)

        # Pin bores: Ø1.95 press-fit outer + Ø2.36 free-running inner + 1.50 mm blind end-stop on +Y outer eye
        for xh in (-7.5, 7.5):
            r_o = 0.975
            if xh > 0:
                with Locations(Pos(xh, -2.10, z_pin) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=47.8, mode=Mode.SUBTRACT)
            else:
                with Locations(Pos(xh, 0.0, z_pin) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=52.0, mode=Mode.SUBTRACT)
            with Locations(Pos(xh, 0.0, z_pin) * Rot(90, 0, 0)):
                Cylinder(radius=1.18, height=34.4, mode=Mode.SUBTRACT)

    return p.part.moved(Rot(180, 0, 90))


def build_conv15_cross_brace_0support():
    """
    CONV_15_Cross_Brace (0-Support flat-printable, flipped so M4 hex nut pockets open UPWARD!):
      - Exact 14.0 x 63.6 x 9.8 mm hex-locking cross-brace matching CONV_15_Cross_Brace_x2.
      - Printed upside down (Z_print in [0, 9.8]) so both ISO 4032 M4 captive hex pockets
        open upward (Z_print in [6.3, 9.8]) -> ZERO bridging, ZERO overhangs!
    """
    m4_hex_r = 7.35 / math.sqrt(3.0)
    with BuildPart() as p:
        _rounded_box(0.0, 0.0, -0.9, 14.0, 50.6, 9.8, r=2.0)
        with BuildSketch(Plane.XZ.offset(-31.8)):
            RegularPolygon(radius=6.75, side_count=6)
        extrude(amount=63.6)
        with Locations((0.0, 0.0, 9.0)):
            Box(20.0, 70.0, 10.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -10.8)):
            Box(20.0, 70.0, 10.0, mode=Mode.SUBTRACT)
        for sy in (-12.0, 12.0):
            with Locations((0.0, sy, -0.9)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XY.offset(-5.9)):
                with Locations((0.0, sy)):
                    RegularPolygon(radius=m4_hex_r, side_count=6)
            extrude(amount=3.5, mode=Mode.SUBTRACT)
    return p.part.moved(Rot(180, 0, 0))


# ---------------------------------------------------------------------------
# Official AAMS MK4 2026 PETG Slicer Config (support_material = 0!)
# ---------------------------------------------------------------------------

def _load_aams_mk4_config(overrides: dict[str, str]) -> str:
    if not AAMS_MK4_PROFILE_3MF.exists():
        raise FileNotFoundError(f"Missing official AAMS MK4 profile: {AAMS_MK4_PROFILE_3MF}")
    with zipfile.ZipFile(AAMS_MK4_PROFILE_3MF, "r") as zf:
        raw = zf.read("Metadata/Slic3r_PE.config").decode("utf-8")
    out_lines: list[str] = []
    seen: set[str] = set()
    for line in raw.splitlines():
        if line.startswith("; ") and " = " in line:
            k, _ = line[2:].split(" = ", 1)
            k = k.strip()
            if k in overrides:
                out_lines.append(f"; {k} = {overrides[k]}")
                seen.add(k)
                continue
        out_lines.append(line)
    for k, v in overrides.items():
        if k not in seen:
            out_lines.append(f"; {k} = {v}")
    return "\n".join(out_lines) + "\n"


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
    print("Building 100% flat-printable, ZERO-support Pakke 2 DFM parts...")

    c10a, c10b, c10c = build_conv10_sorting_chute_3pc()
    c13a, c13b = build_conv13_lid_2pc()
    c08a, c08b = build_conv08_encoder_2pc()
    c09 = build_conv09_electronics_box_0support()
    c11 = build_conv11_support_leg_0support()
    c14 = build_conv14_tensioner_slider_0support()
    c15 = build_conv15_cross_brace_0support()
    c07 = build_conv07_sensor_gantry_0support()
    c12a, c12b = build_conv12_puck_2pc()
    c06 = build_conv06_chain_link_0support()
    opt01 = build_conv_opt01_inductive_m12_0support()
    opt02a, opt02b, opt02c = build_conv_opt02_tcs34725_3pc()
    opt03 = build_conv_opt03_vl53l0x_0support()
    opt04a, opt04b = build_conv_opt04_hcsr04_2pc()
    pin = build_dowel_pin(PIN_LENGTH)

    stl_map = {
        "CONV_06_Chain_Link_0Support.stl":          c06,
        "CONV_07_Sensor_Gantry_0Support.stl":       c07,
        "CONV_08A_Encoder_Disc.stl":                c08a,
        "CONV_08B_Clamping_Collar.stl":             c08b,
        "CONV_09_Electronics_Box_0Support.stl":     c09,
        "CONV_10A_Chute_Body.stl":                  c10a,
        "CONV_10B_Mount_Bracket_L.stl":             c10b,
        "CONV_10C_Mount_Bracket_R.stl":             c10c,
        "CONV_11_Support_Leg_0Support.stl":         c11,
        "CONV_12A_Puck_Body.stl":                   c12a,
        "CONV_12B_Puck_Cap.stl":                    c12b,
        "CONV_13A_Lid_Plate.stl":                   c13a,
        "CONV_13B_Glide_Runner.stl":                c13b,
        "CONV_14_Tensioner_Slider_0Support.stl":    c14,
        "CONV_15_Cross_Brace.stl":                  c15,
        "CONV_OPT_01_Inductive_M12_0Support.stl":   opt01,
        "CONV_OPT_02A_TCS34725_Base.stl":           opt02a,
        "CONV_OPT_02B_TCS34725_Arm.stl":            opt02b,
        "CONV_OPT_02C_TCS34725_Head.stl":           opt02c,
        "CONV_OPT_03_VL53L0X_ToF_0Support.stl":     opt03,
        "CONV_OPT_04A_HCSR04_Faceplate.stl":        opt04a,
        "CONV_OPT_04B_HCSR04_Base.stl":             opt04b,
        "CONV_DFM_Dowel_Pin_3mm.stl":               pin,
    }

    meshes: dict[str, trimesh.Trimesh] = {}
    for fname, part in stl_map.items():
        out_path = OUT_STL_DIR / fname
        export_stl(part, str(out_path), tolerance=0.02, angular_tolerance=0.1)
        export_step(part, str(out_path.with_suffix(".step")))
        m = _load_mesh(out_path)
        meshes[fname] = m
        ext = m.extents
        print(f"  [STL OK] {fname:<42} | {ext[0]:6.2f} x {ext[1]:6.2f} x {ext[2]:5.2f} mm | wt={m.is_watertight}")

    cfg_base = _load_aams_mk4_config({
        "support_material": "0",
        "support_material_auto": "0",
        "perimeters": "3",
        "fill_density": "25%",
        "fill_pattern": "gyroid",
        "brim_width": "3",
        "notes": "AAMS Pakke 2 0-Support DFM Plate (AAMS MK4 2026 PETG, support_material=0, 0 overhangs, 0 stability warnings).",
    })

    # --- Plate A: Portal + Electronics Box + 2-Piece Lid ---
    # Gantry is ~104.5 x 109.4 mm; Box is ~147.4 x 84.0 mm; Lid is ~147.4 x 62.0 mm; Runners are 112 x 4.4 mm
    # Wait: 104.5 + 147.4 = 251.9 (slightly > 242), so let's rotate Gantry 90° or place Box + Lid stacked in Y (84 + 62 = 146)
    # and check extents! Let's pack cleanly:
    gantry_r = _load_mesh(OUT_STL_DIR / "CONV_07_Sensor_Gantry_0Support.stl", rot_z_deg=90.0)
    # Box (147.4 x 84.0) at (82, 50) -> X=[8.3..155.7], Y=[8..92]
    # Lid (147.4 x 62.0) at (82, 130) -> X=[8.3..155.7], Y=[99..161]
    # Runners (112 x 4.4) at (82, 174) & (82, 185) -> X=[26..138], Y=[171.8..187.2]
    # Gantry: rotated 90° -> ~109.4 x 104.5 -> wait: 155.7 + 109.4 > 246!
    # So let's put Gantry + Lid + Runners on Plade A, and Electronics Box + Support Legs + Tensioners + Chute + Encoder + Puck?
    # Let's check: Box is 147.4 x 84.0, Legs are 64 x 130 (x2 -> 130 x 64 each!).
    # Wait: on Plade A (250 x 210):
    #   Box (147.4 x 84.0) rotated 90° -> 84.0 x 147.4 at (50, 105) -> X=[8..92], Y=[31.3..178.7]
    #   Gantry (104.5 x 109.4) at (154, 62) -> X=[101.7..206.3], Y=[7.3..116.7]
    #   Lid (147.4 x 62.0) at (170, 160) -> X=[96.3..243.7], Y=[129..191]
    #   Runners (112 x 4.4) at (154, 198) & (154, 122) -> X=[98..210], Y=[119.8..124.2] & [195.8..200.2]!
    #   4x Dowel pins for lid runners at (220..240, 20)
    box_r = _load_mesh(OUT_STL_DIR / "CONV_09_Electronics_Box_0Support.stl", rot_z_deg=90.0)
    plate_a_items = [
        ("CONV_09_Electronics_Box_0Support", box_r, (50.0, 105.0)),
        ("CONV_07_Sensor_Gantry_0Support", meshes["CONV_07_Sensor_Gantry_0Support.stl"], (155.0, 62.0)),
        ("CONV_13A_Lid_Plate", meshes["CONV_13A_Lid_Plate.stl"], (170.0, 160.0)),
        ("CONV_13B_Glide_Runner_1", meshes["CONV_13B_Glide_Runner.stl"], (156.0, 123.0)),
        ("CONV_13B_Glide_Runner_2", meshes["CONV_13B_Glide_Runner.stl"], (156.0, 198.0)),
    ]
    for i in range(4):
        plate_a_items.append((f"CONV_Lid_Dowel_Pin_{i+1}", meshes["CONV_DFM_Dowel_Pin_3mm.stl"], (220.0 + i * 7.0, 20.0)))

    sx, sy = _write_3mf("Pakke2_0Support_PladeA_Portal_Boks_Laag_PETG.3mf", plate_a_items, cfg_base)
    print(f"  [3MF OK] Pakke2_0Support_PladeA_Portal_Boks_Laag_PETG.3mf | {sx:.1f} x {sy:.1f} mm ({len(plate_a_items)} parts)")

    # --- Plate B: Chute (3pc) + 2x Support Legs + 2x Tensioner Sliders + Encoder (2pc) + Puck (2pc) + 2x Cross Braces + Pins ---
    leg_r = _load_mesh(OUT_STL_DIR / "CONV_11_Support_Leg_0Support.stl", rot_z_deg=90.0)
    brace_r = _load_mesh(OUT_STL_DIR / "CONV_15_Cross_Brace.stl", rot_z_deg=90.0)
    plate_b_items = [
        ("CONV_11_Support_Leg_1", leg_r, (75.0, 40.0)),
        ("CONV_11_Support_Leg_2", leg_r, (75.0, 112.0)),
        ("CONV_10A_Chute_Body", meshes["CONV_10A_Chute_Body.stl"], (174.0, 44.0)),
        ("CONV_10B_Mount_Bracket_L", meshes["CONV_10B_Mount_Bracket_L.stl"], (220.0, 22.0)),
        ("CONV_10C_Mount_Bracket_R", meshes["CONV_10C_Mount_Bracket_R.stl"], (220.0, 38.0)),
        ("CONV_14_Tensioner_Slider_1", meshes["CONV_14_Tensioner_Slider_0Support.stl"], (174.0, 100.0)),
        ("CONV_14_Tensioner_Slider_2", meshes["CONV_14_Tensioner_Slider_0Support.stl"], (218.0, 100.0)),
        ("CONV_08A_Encoder_Disc", meshes["CONV_08A_Encoder_Disc.stl"], (174.0, 140.0)),
        ("CONV_08B_Clamping_Collar", meshes["CONV_08B_Clamping_Collar.stl"], (218.0, 140.0)),
        ("CONV_12A_Puck_Body", meshes["CONV_12A_Puck_Body.stl"], (34.0, 174.0)),
        ("CONV_12B_Puck_Cap", meshes["CONV_12B_Puck_Cap.stl"], (74.0, 174.0)),
        ("CONV_15_Cross_Brace_1", brace_r, (190.0, 172.0)),
        ("CONV_15_Cross_Brace_2", brace_r, (190.0, 194.0)),
    ]
    for i in range(4):
        plate_b_items.append((f"CONV_Chute_Dowel_Pin_{i+1}", meshes["CONV_DFM_Dowel_Pin_3mm.stl"], (100.0 + i * 8.0, 174.0)))

    sx, sy = _write_3mf("Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG.3mf", plate_b_items, cfg_base)
    print(f"  [3MF OK] Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG.3mf | {sx:.1f} x {sy:.1f} mm ({len(plate_b_items)} parts)")

    # --- Plate C: Optional Sensor Mounts OPT01-04 (0-Support) + Pins ---
    plate_c_items = [
        ("CONV_OPT_01_Inductive_M12_0Support", meshes["CONV_OPT_01_Inductive_M12_0Support.stl"], (40.0, 50.0)),
        ("CONV_OPT_02A_TCS34725_Base", meshes["CONV_OPT_02A_TCS34725_Base.stl"], (100.0, 40.0)),
        ("CONV_OPT_02B_TCS34725_Arm", meshes["CONV_OPT_02B_TCS34725_Arm.stl"], (100.0, 72.0)),
        ("CONV_OPT_02C_TCS34725_Head", meshes["CONV_OPT_02C_TCS34725_Head.stl"], (155.0, 50.0)),
        ("CONV_OPT_03_VL53L0X_ToF_0Support", meshes["CONV_OPT_03_VL53L0X_ToF_0Support.stl"], (45.0, 120.0)),
        ("CONV_OPT_04A_HCSR04_Faceplate", meshes["CONV_OPT_04A_HCSR04_Faceplate.stl"], (115.0, 120.0)),
        ("CONV_OPT_04B_HCSR04_Base", meshes["CONV_OPT_04B_HCSR04_Base.stl"], (185.0, 120.0)),
    ]
    for i in range(6):
        plate_c_items.append((f"CONV_OPT_Dowel_Pin_{i+1}", meshes["CONV_DFM_Dowel_Pin_3mm.stl"], (40.0 + i * 10.0, 165.0)))

    sx, sy = _write_3mf("Pakke2_0Support_PladeC_Sensorbeslag_OPT01-04_PETG.3mf", plate_c_items, cfg_base)
    print(f"  [3MF OK] Pakke2_0Support_PladeC_Sensorbeslag_OPT01-04_PETG.3mf | {sx:.1f} x {sy:.1f} mm ({len(plate_c_items)} parts)")

    # --- Plate 4A: 26x CONV_06_Chain_Link_0Support (Batch 1, support_material=0, brim_width=3) ---
    plade4a_items = []
    for idx in range(26):
        r, c = divmod(idx, 4)
        plade4a_items.append((
            f"CONV_06_Chain_Link_0Support_{idx + 1:02d}",
            meshes["CONV_06_Chain_Link_0Support.stl"],
            (33.0 + c * 56.0, 20.0 + r * 27.5),
        ))
    sx, sy = _write_3mf("Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf", plade4a_items, cfg_base)
    print(f"  [3MF OK] Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf | {sx:.1f} x {sy:.1f} mm ({len(plade4a_items)} parts)")

    # --- Plate 4B: 20x CONV_06_Chain_Link_0Support (Batch 2, support_material=0, brim_width=3) ---
    plade4b_items = []
    for idx in range(20):
        r, c = divmod(idx, 4)
        plade4b_items.append((
            f"CONV_06_Chain_Link_0Support_{idx + 27:02d}",
            meshes["CONV_06_Chain_Link_0Support.stl"],
            (33.0 + c * 56.0, 35.0 + r * 32.0),
        ))
    sx, sy = _write_3mf("Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf", plade4b_items, cfg_base)
    print(f"  [3MF OK] Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf | {sx:.1f} x {sy:.1f} mm ({len(plade4b_items)} parts)")

    # --- Plate 5: 5x 2-Piece Keyed 0-Support Pucks (CONV_12A_Puck_Body + CONV_12B_Puck_Cap, 0 support, 0 warnings) ---
    cfg_puck = _load_aams_mk4_config({
        "support_material": "0",
        "support_material_auto": "0",
        "support_material_buildplate_only": "0",
        "perimeters": "3",
        "fill_density": "25%",
        "fill_pattern": "gyroid",
        "brim_width": "3",
        "notes": "AAMS Pakke 2 Plade 5: 5x 2-piece keyed 0-support pucks (CONV_12A_Puck_Body + CONV_12B_Puck_Cap) for DIN 9021 M6 washers (no M601 pause needed, support_material=0).",
    })
    plade5_items = []
    for i in range(5):
        plade5_items.append((f"CONV_12A_Puck_Body_{i + 1:02d}", meshes["CONV_12A_Puck_Body.stl"], (34.0 + i * 44.0, 70.0)))
    for i in range(5):
        plade5_items.append((f"CONV_12B_Puck_Cap_{i + 1:02d}", meshes["CONV_12B_Puck_Cap.stl"], (34.0 + i * 44.0, 130.0)))
    sx, sy = _write_3mf("Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf", plade5_items, cfg_puck)
    print(f"  [3MF OK] Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf | {sx:.1f} x {sy:.1f} mm ({len(plade5_items)} parts)")

    # --- Testplade 0: 0-Support Tolerance & Fit Test (2x CONV_06_0Support + CONV_08A/B + CONV_14_0Support + 2x Dowel Pins) ---
    testplade0_items = [
        ("CONV_06_Chain_Link_Test1", meshes["CONV_06_Chain_Link_0Support.stl"], (45.0, 50.0)),
        ("CONV_06_Chain_Link_Test2", meshes["CONV_06_Chain_Link_0Support.stl"], (45.0, 85.0)),
        ("CONV_08A_Encoder_Disc_Test", meshes["CONV_08A_Encoder_Disc.stl"], (115.0, 55.0)),
        ("CONV_08B_Clamping_Collar_Test", meshes["CONV_08B_Clamping_Collar.stl"], (162.0, 55.0)),
        ("CONV_14_Tensioner_Slider_Test", meshes["CONV_14_Tensioner_Slider_0Support.stl"], (115.0, 105.0)),
        ("CONV_DFM_Dowel_Pin_Test1", meshes["CONV_DFM_Dowel_Pin_3mm.stl"], (155.0, 105.0)),
        ("CONV_DFM_Dowel_Pin_Test2", meshes["CONV_DFM_Dowel_Pin_3mm.stl"], (170.0, 105.0)),
    ]
    sx, sy = _write_3mf("Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf", testplade0_items, cfg_base)
    print(f"  [3MF OK] Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf | {sx:.1f} x {sy:.1f} mm ({len(testplade0_items)} parts)")


if __name__ == "__main__":
    main()
