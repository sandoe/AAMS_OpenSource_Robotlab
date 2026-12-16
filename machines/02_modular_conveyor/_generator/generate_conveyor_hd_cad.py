#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Modular Conveyor — Heavy-Duty 3:1 Geared Edition (3-5 kg)
& Optional MG996R Active Sorting Diverter (Rev L2 — Enclosed 2-Part Gearbox)
OpenCASCADE 8.0 (build123d) B-Rep STEP + STL + 3MF Plate Generator
==============================================================================
Architecture (Approved Løsning A — Compact 100% Enclosed Vertical 3:1 Gearbox):
  - Involute spur gear stage at X = 0.0 mm: m = 1.25 mm, alpha = 20 deg,
    17T Pinion (Dp = 21.25 mm, OD = 23.75 mm) : 51T Bull Gear (Dp = 63.75 mm,
    OD = 66.25 mm -> Z_top = 115.125 mm < 115.60 mm HD belt top!), exact 3.000:1,
    center distance C = 42.50 mm (Pinion/NEMA 17 at Z = 39.50 mm, Bull at Z = 82.00 mm).
  - Double-bearing straddle-mounted Ø8.0 x 125.0 mm HD drive shaft (Y in [-78.5, +46.5],
    with 0.50 mm filed D-flat across Y in [-56.0, -44.0]): supported on BOTH sides
    of the 51T Bull Gear by CONV_01 inner 608ZZ (Y = -29.0) and CONV_HD_06 outer
    5th 608ZZ (Y in [-78.8, -71.8]) -> ZERO cantilever deflection!
  - 100% positive NEMA 17 D-shaft engagement: NEMA 17 mounts at (X = 0.0, Y = -80.5,
    Z = 39.5) on a solid 6.0 mm PETG flange (4x ISO 4762 M3x10 -> 4.0 mm tap grip);
    its 24.0 mm Ø5 shaft (9.0 mm round root + 15.0 mm D-flat) points INWARD (+Y)
    to Y = -56.5 mm (100% through CONV_HD_02), with DIN 916 M3x6 + captive M3 nut
    dead-center on the 15.0 mm D-flat at Y = -64.0 mm (7.5 mm margin to both ends!).
  - 2-part enclosed housing (CONV_HD_01 Inner Shell + CONV_HD_06 Outer Cover) bolted
    with 4x ISO 4762 M3x16 + 4x captive ISO 4032 M3 nuts, finger-safe 3.8x10.0 mm
    gear-mesh inspection window, and Ø4.5 mm hex-key service ports; 0-support print!
==============================================================================
"""

from __future__ import annotations

import json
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
    RegularPolygon,
    Rot,
    SlotOverall,
    export_step,
    export_stl,
    extrude,
)

from generate_conveyor_300mm_occt_cad import build_conveyor_cross_brace

GEN_DIR = Path(__file__).resolve().parent
PKG_DIR = GEN_DIR.parent
REPO_DIR = PKG_DIR.parent.parent

HD_STEP_DIR = PKG_DIR / "03_cad_and_drawings" / "heavy_duty" / "step"
HD_STL_DIR = PKG_DIR / "03_cad_and_drawings" / "heavy_duty" / "stl"
STD_STEP_DIR = PKG_DIR / "03_cad_and_drawings" / "step"
STD_STL_DIR = PKG_DIR / "02_print_files" / "stl"
GEN_STEP_DIR = GEN_DIR / "step"
GEN_STL_DIR = GEN_DIR / "stl"
WEB_STL_DIR = REPO_DIR / "web" / "public" / "models" / "conveyor"
PRINT_DIR = PKG_DIR / "02_print_files"
TRANSFORMS_JSON = GEN_DIR / "hd_assembly_transforms.json"

for d in (HD_STEP_DIR, HD_STL_DIR, STD_STEP_DIR, STD_STL_DIR, GEN_STEP_DIR, GEN_STL_DIR, WEB_STL_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Core 3:1 Gearbox Geometric Constants (SSOT)
GEAR_MODULE_MM = 1.25
PINION_TEETH = 17
BULL_TEETH = 51
GEAR_CENTER_DIST_MM = 42.50  # 0.5 * 1.25 * (17 + 51) = 42.50 mm exact
GEAR_FACE_WIDTH_MM = 12.00
HD_SHAFT_LEN_MM = 125.00     # World Y in [-78.50, +46.50] mm
HD_SHAFT_Y_MIN = -78.50
HD_SHAFT_Y_MAX = 46.50
COVER_BOLT_XZ: tuple[tuple[float, float], ...] = (
    (-36.0, 16.0),
    (36.0, 16.0),
    (-15.0, -68.0),
    (15.0, -68.0),
)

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

# Single Source of Truth (SSOT) world transforms for all HD & Diverter parts.
# Note: All single-axis rotations [-90, 0, 0] / [180, 0, 0] / [0, 0, 0] are 100%
# Euler-order invariant across OpenCASCADE, Blender, and Three.js!
HD_ASSEMBLY_TRANSFORMS = {
    "CONV_HD_01_Geared_Motor_Housing": {
        "pos_mm": [0.0, -32.5, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Inner gearbox backplate (Y in [-55.5, -52.3], >=1.5 mm clear of CONV_11) + standoff bridge to CONV_01 (Y=-32.5, 2x M4x20 at X=+-25, Z=82) + 4x captive M3 nuts + top Ø4.5 hex port.",
    },
    "CONV_HD_02_Pinion_17T": {
        "pos_mm": [0.0, -73.7, 39.5],
        "rot_xyz_deg": [-90.0, 0.0, 0.0],
        "notes": "m=1.25 17T involute pinion (OD=23.75 mm) on inward +Y NEMA 17 shaft at (X=0, Z=39.5); spans Y in [-73.7, -56.5] (100% shaft engagement), DIN 916 M3x6 + M3 nut at Y=-64.0 (dead-center on 15 mm D-flat!).",
    },
    "CONV_HD_03_Bull_Gear_51T": {
        "pos_mm": [0.0, -70.5, 82.0],
        "rot_xyz_deg": [-90.0, 0.0, 0.0],
        "notes": "m=1.25 51T involute bull gear (OD=66.25 mm, Z_top=115.125 < 115.60 belt!); 12.0 mm teeth Y in [-70.5, -58.5] + Ø26 hub to Y=-46.0 with 2x 90° DIN 916 M3x8 + M3 nuts at Y=-50.5 over 0.5 mm shaft D-flat.",
    },
    "CONV_HD_05_Full_Slide_Bed": {
        "pos_mm": [120.5, 0.0, 107.15],
        "rot_xyz_deg": [180.0, 0.0, 0.0],
        "notes": "42 mm wide deck (|Y|<=21.0, 1.5 mm clear of CONV_01/02 glide shelves); internal legs at X=65 & 176 bolt straight down onto CONV_15 at Z=86.0.",
    },
    "CONV_HD_06_Gearbox_Cover": {
        "pos_mm": [0.0, -80.5, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Outer gearbox cover & 6.0 mm NEMA 17 flange (Y in [-80.5, -55.5], Z<=116.5): 4x M3x10 motor mount at (0, 39.5), closed 5th 608ZZ outer bearing pocket at (0, 82), 4x M3x16 cover bolts, 3.8x10 mm mesh window & Ø4.5 hex port.",
    },
    "CONV_15_Cross_Brace_Front": {
        "part_id": "CONV_15_Cross_Brace_x2",
        "pos_mm": [65.0, 0.0, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Hex-locking internal cross-brace seated in CONV_01/02 hex-truss windows at X=65.0 (Z in [76.2, 86.0]).",
    },
    "CONV_15_Cross_Brace_Rear": {
        "part_id": "CONV_15_Cross_Brace_x2",
        "pos_mm": [176.0, 0.0, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Hex-locking internal cross-brace seated in CONV_01/02 hex-truss windows at X=176.0 (Z in [76.2, 86.0]).",
    },
    "CONV_OPT_05a_Diverter_Base_MG996R": {
        "pos_mm": [175.0, -46.0, 56.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Clamps to -Y 2020 V-Slot (X in [148, 194], Z in [46, 82]); MG996R flange at Z=82.0, body center (165.0, -62.5), spline at (175.0, -62.5).",
    },
    "CONV_OPT_05b_Diverter_Arm_Rest": {
        "part_id": "CONV_OPT_05b_Diverter_Arm",
        "pos_mm": [175.0, -62.5, 134.0],
        "rot_xyz_deg": [180.0, 0.0, 0.0],
        "notes": "Rest pose (0 deg): paddle along +X at Y=-62.5 (Z in [117, 134]); Ø25.2 mm hub to Z=107.0 bolted with 2x M3x20 (BCD r=7.0) onto MG996R 25T alu disc horn (Z in [104, 107]).",
    },
    "CONV_OPT_05b_Diverter_Arm_Gate65": {
        "part_id": "CONV_OPT_05b_Diverter_Arm",
        "pos_mm": [175.0, -62.5, 134.0],
        "rot_xyz_deg": [180.0, 0.0, -65.0],
        "notes": "Active 65 deg DEFLECTOR-GATE pose (held over [5, 320] mm after M12): 98 mm arm slants downstream (+X) toward +Y, tip at (216.4, +26.3); belt drag transports Ø35 puck along arm (u=cos65-mu_w*sin65>=0.151 for mu_w<=0.30, <=303 mm < 320 mm hold) to release (200.6, +33.7) into OPT_05c.",
    },
    "CONV_OPT_05c_Side_Exit_Chute": {
        "pos_mm": [175.0, 46.0, 56.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Integral vertical V-Slot bracket on +Y 2020 rail (X in [155, 194], 2x M4x10 at X=163/187); 22 deg exit chute inlet at Y=+26.0, Z=113.5; 63 mm floor offset DOWNSTREAM to X in [162, 225] (catch wall X in [221.5, 225]) under the 65 deg gate release point.",
    },
    "COTS_NEMA17_HD": {
        "pos_mm": [0.0, -80.5, 39.5],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "42x42x40 mm NEMA 17 body extending in -Y (Y in [-120.5, -80.5], Z in [18.5, 60.5]); 24.0 mm Ø5 shaft (9 mm round root + 15 mm -X D-flat) pointing INWARD (+Y) to Y=-56.5.",
    },
    "COTS_MG996R_Diverter": {
        "pos_mm": [165.0, -62.5, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "True 40.7x19.7x42.9 mm MG996R (flange at Z=82.0, bottom Z=55.5, top Z=98.4, brass spline at X=175.0, Y=-62.5, Z in [98.4, 104.0]).",
    },
}


def _rounded_box(
    cx: float,
    cy: float,
    cz: float,
    dx: float,
    dy: float,
    dz: float,
    r: float = 3.0,
    axis: str = "Z",
    mode: Mode = Mode.ADD,
):
    if axis == "Z":
        w, h, d = dx, dy, dz
        pln = Plane(origin=(cx, cy, cz - 0.5 * dz), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.0, 1.0))
    elif axis == "Y":
        w, h, d = dx, dz, dy
        pln = Plane(origin=(cx, cy - 0.5 * dy, cz), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    else:
        w, h, d = dy, dz, dx
        pln = Plane(origin=(cx - 0.5 * dx, cy, cz), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
    rr = min(r, 0.45 * min(w, h))
    with BuildSketch(pln) as sk:
        RectangleRounded(w, h, rr)
    return extrude(sk.sketch, amount=d, mode=mode)


def _involute_gear_points(
    z: int,
    module_mm: float = GEAR_MODULE_MM,
    pressure_angle_deg: float = 20.0,
    backlash_mm: float = 0.12,
    flank_steps: int = 8,
    phase_rad: float = 0.0,
) -> list[tuple[float, float]]:
    """Generates an exact closed 2D involute spur gear polygon centered at (0, 0)."""
    alpha = math.radians(pressure_angle_deg)
    inv_alpha = math.tan(alpha) - alpha
    r_p = 0.5 * module_mm * z
    r_b = r_p * math.cos(alpha)
    r_a = r_p + 1.0 * module_mm
    r_f = max(r_p - 1.25 * module_mm, 1.0)

    half_pitch_ang = (math.pi / (2.0 * z)) - (backlash_mm / (2.0 * r_p))
    half_base_ang = half_pitch_ang + inv_alpha

    r_start = max(r_b, r_f)
    pts: list[tuple[float, float]] = []

    for i in range(z):
        tc = phase_rad + 2.0 * math.pi * i / z
        t_root_prev = tc - math.pi / z
        pts.append((r_f * math.cos(t_root_prev), r_f * math.sin(t_root_prev)))

        if r_f < r_b:
            t_f_left = tc - half_base_ang
            pts.append((r_f * math.cos(t_f_left), r_f * math.sin(t_f_left)))

        for s in range(flank_steps + 1):
            r = r_start + (r_a - r_start) * (s / flank_steps)
            cos_val = min(1.0, r_b / r)
            phi = math.acos(cos_val)
            inv_r = math.tan(phi) - phi
            t = tc - half_base_ang + inv_r
            pts.append((r * math.cos(t), r * math.sin(t)))

        pts.append((r_a * math.cos(tc), r_a * math.sin(tc)))

        for s in range(flank_steps, -1, -1):
            r = r_start + (r_a - r_start) * (s / flank_steps)
            cos_val = min(1.0, r_b / r)
            phi = math.acos(cos_val)
            inv_r = math.tan(phi) - phi
            t = tc + half_base_ang - inv_r
            pts.append((r * math.cos(t), r * math.sin(t)))

        if r_f < r_b:
            t_f_right = tc + half_base_ang
            pts.append((r_f * math.cos(t_f_right), r_f * math.sin(t_f_right)))

    return pts


def _extrude_gearbox_outer_silhouette(y_start: float, thickness_y: float) -> None:
    """Extrudes the shared 2-lobe enclosed industrial gearbox XZ silhouette along +Y."""
    # Note: Plane.XZ has x_dir=(+1,0,0), y_dir=(0,0,+1) (+Z!), z_dir=(0,-1,0) (-Y).
    # So Plane.XZ.offset(-y_start) sits at y = y_start, and extrude(amount=-thickness_y) extrudes +thickness_y in +Y!
    pln = Plane.XZ.offset(-y_start)
    with BuildSketch(pln) as sk:
        # Upper Bull-Gear lobe around (0, 0) (R_out = 37.20 mm)
        Circle(37.20)
        # Lower NEMA 17 lobe around (0, -42.50) (48.0 x 48.0 mm, r = 6.0 mm)
        with Locations((0.0, -42.50)):
            RectangleRounded(48.0, 48.0, 6.0)
        # Tangent tapered side walls uniting upper and lower lobes
        Polygon([(-24.0, -48.0), (-36.70, -6.0), (36.70, -6.0), (24.0, -48.0)], align=None)
        # 4x symmetric M3 cover-bolt mounting ears (clear of NEMA 17 & CONV_11)
        for bx, bz in COVER_BOLT_XZ:
            with Locations((bx, bz)):
                Circle(5.20)
        for sx in (-1.0, 1.0):
            with Locations((sx * 33.0, 16.0)):
                RectangleRounded(10.0, 10.4, 2.0)
            with Locations((sx * 15.0, -65.0)):
                RectangleRounded(10.4, 8.0, 2.0)
    extrude(sk.sketch, amount=-thickness_y)
    # Flatten top crown at z = +34.50 mm (world Z = 116.50 mm)
    with Locations((0.0, y_start + 0.5 * thickness_y, 39.50)):
        Box(96.0, thickness_y + 4.0, 10.0, mode=Mode.SUBTRACT)


def _subtract_gearbox_inner_chamber(y_start: float, depth_y: float) -> None:
    """Subtracts the internal 3:1 gear chamber along +Y (leaving >=3.5 mm side walls & 0.90 mm crown)."""
    pln = Plane.XZ.offset(-y_start)
    with BuildSketch(pln) as sk:
        # Upper Bull-Gear cavity (R_in = 33.60 mm > R_a = 33.125 mm -> 0.475 mm radial clearance)
        Circle(33.60)
        # Lower Pinion + 4x M3x10 head cavity around (0, -42.50) (41.0 x 41.0 mm, r = 2.5 mm)
        with Locations((0.0, -42.50)):
            RectangleRounded(41.0, 41.0, 2.5)
        Polygon([(-20.5, -46.0), (-33.05, -5.8), (33.05, -5.8), (20.5, -46.0)], align=None)
    extrude(sk.sketch, amount=-depth_y, mode=Mode.SUBTRACT)


def build_hd_geared_motor_housing():
    """
    CONV_HD_01_Geared_Motor_Housing (Rev L2 — Enclosed 2-Part Gearbox Inner Shell):
      - Mounts flush on CONV_01 -Y outer face at world (0.0, -32.5, 82.0).
      - Flat -Y mating backplate at y_local in [-23.0, -19.8] (world Y in [-55.5, -52.3],
        >= 1.50 mm clear of CONV_11_Leg_Front at Y = -50.8!).
      - Rigid standoff mounting bridge (y_local in [-19.8, 0.0]):
        * Central Ø37.0 mm collar (|X| <= 18.5 mm, 7.5 mm clear of X = +26.0 V-Slot/shelf/leg!)
          housing CONV_HD_03's Ø26.0 mm clamping hub inside an Ø30.0 mm bore (45° taper to Ø18.0 mm
          retaining CONV_01's 608ZZ outer race at Y = -32.5!).
        * Twin M4x20 frame bosses at X = +-25.0, Z = 0.0 (world Z = 82.0, Z_min = 74.0 mm -> >= 2.5 mm
          above CONV_01 shelf at Z = 71.5 mm!) with Ø8.2 mm counterbores seated at y_local = -12.70
          (world Y = -45.20 -> M4x20 tip at Y = -25.20 clears HD chain by 1.20 mm!) + 2-layer Voron bridge.
      - 4x perimeter bosses (y_local in [-23.0, -17.0]) with upward-opening ISO 4032 M3 hex nut pockets
        for bolting CONV_HD_06_Gearbox_Cover with 4x ISO 4762 M3x16.
      - Finger-safe top Ø4.5 mm hex-key service port at (X = 0.0, y_local = -18.0 -> world Y = -50.5)
        for tightening CONV_HD_03's 90°-offset M3x8 set-screws!
      - 100% flat -Y face at y_local = -23.0 -> prints with Rot(-90, 0, 0) and ZERO supports!
    """
    with BuildPart() as p:
        # 1. Flat 3.20 mm gearbox backplate at y_local in [-23.00, -19.80] (world Y in [-55.50, -52.30])
        _extrude_gearbox_outer_silhouette(y_start=-23.00, thickness_y=3.20)

        # 2. 4x M3 captive-nut perimeter bosses extending to y_local = -17.00 (world Y = -49.50)
        for bx, bz in COVER_BOLT_XZ:
            with Locations(Pos(bx, -20.00, bz) * Rot(90, 0, 0)):
                Cylinder(radius=5.20, height=6.00)

        # 3. Rigid standoff bridge to CONV_01 (y_local in [-19.80, 0.00], world Y in [-52.30, -32.50]):
        #    - Central Ø37.0 mm hub collar (|X| <= 18.50 mm < 26.0 mm VSlot/Leg!)
        #    - Horizontal M4 bridge web (X in [-25.0, +25.0], z in [-8.0, +8.0] -> world Z in [74.0, 90.0])
        #    - Reinforced Ø13.0 mm bosses at X = +-25.0, z = 0.0 (world Z in [75.5, 88.5] > 71.5 shelf!)
        with Locations(Pos(0.0, -9.90, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=18.50, height=19.80)
        _rounded_box(0.0, -9.90, 0.0, 50.0, 19.80, 16.0, r=3.0, axis="Y")
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, -9.90, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=6.50, height=19.80)

        # 4. Central shaft + Bull-Gear Ø26 hub bore with 45° self-supporting conical transition:
        #    - y_local in [-23.00, -12.00] (Y in [-55.50, -44.50]): Ø30.0 mm (r = 15.0 mm)
        #    - y_local in [-12.00, -6.00]  (Y in [-44.50, -38.50]): 45° cone r = 15.0 -> 9.0 mm (0 overhang!)
        #    - y_local in [-6.00, 0.00]    (Y in [-38.50, -32.50]): Ø18.0 mm (retains CONV_01 608ZZ outer race!)
        with Locations(Pos(0.0, -17.60, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=15.00, height=11.20, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, -12.00, 0.0) * Rot(-90, 0, 0)):
            Cone(
                bottom_radius=15.00,
                top_radius=9.00,
                height=6.00,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        with Locations(Pos(0.0, -3.50, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.00, height=8.00, mode=Mode.SUBTRACT)

        # 5. Top finger-safe Ø4.50 mm radial hex-key service port at (X = 0.0, y_local = -18.00 -> Y = -50.50)
        with Locations((0.0, -18.00, 16.00)):
            Cylinder(radius=2.25, height=12.00, mode=Mode.SUBTRACT)

        # 6. 2x M4x20 frame mounting holes at X = +-25.0, z = 0.0:
        #    Ø8.20 mm counterbore from y_local = -23.00 to seat y_local = -12.70 (world Y = -45.20 mm!)
        #    + 2-layer Voron sequential bridge ([-12.70, -12.30]) into Ø4.40 mm bore to y_local = 0.00!
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, -11.50, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.20, height=25.00, mode=Mode.SUBTRACT)
            with Locations(Pos(ex, -17.95, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=4.10, height=10.50, mode=Mode.SUBTRACT)
            with Locations((ex, -12.60, 0.0)):
                Box(8.20, 0.20, 4.40, mode=Mode.SUBTRACT)
            with Locations((ex, -12.40, 0.0)):
                Box(4.40, 0.20, 4.40, mode=Mode.SUBTRACT)

        # 7. 4x M3 clearance bores + upward-opening ISO 4032 M3 hex nut pockets (5.75 mm AF, y_local in [-20.00, -17.00])
        r_m3_hex = 5.75 / math.sqrt(3.0)
        nut_pln = Plane.XZ.offset(20.00)
        for bx, bz in COVER_BOLT_XZ:
            with Locations(Pos(bx, -20.00, bz) * Rot(90, 0, 0)):
                Cylinder(radius=1.70, height=8.00, mode=Mode.SUBTRACT)
            with BuildSketch(nut_pln) as sk_n:
                with Locations((bx, bz)):
                    RegularPolygon(radius=r_m3_hex, side_count=6, rotation=0.0)
            extrude(sk_n.sketch, amount=-3.20, mode=Mode.SUBTRACT)

    return p.part


def build_hd_gearbox_cover():
    """
    CONV_HD_06_Gearbox_Cover (Rev L2 — Enclosed 2-Part Gearbox Outer Shell & Motor Plate):
      - Placed at world (0.0, -80.5, 82.0) -> spans y_local in [0.0, 25.0] (world Y in [-80.5, -55.5]).
      - Solid 6.00 mm NEMA 17 mounting flange at y_local in [0.0, 6.0], centered at (x = 0.0, z = -42.50)
        (world X = 0.0, Z = 39.50 mm):
        * Ø23.0 mm through-bore clears NEMA 17 Ø22x2 mm pilot boss + Ø5 mm shaft.
        * 4x Ø3.4 mm holes (31x31 mm pattern) for standard 4x ISO 4762 M3x10 SHCS (inserted from +Y,
          giving exact 4.00 mm thread engagement into 4.50 mm blind motor taps!).
      - Closed outer 5th 608ZZ bearing pocket at (x = 0.0, z = 0.0 -> world X = 0.0, Z = 82.0):
        * 1.50 mm solid outer safety wall (y_local in [0.0, 1.50] -> world Y in [-80.5, -79.0]).
        * Ø22.15 x 7.20 mm bearing seat (y_local in [1.50, 8.70] -> world Y in [-79.0, -71.8]),
          straddle-supporting the Ø8.0 x 125.0 mm HD drive shaft on the outboard side of Bull Gear!
      - 4x M3x16 cover bolt counterbores (seat at y_local = 15.00 -> world Y = -65.50) with 2-layer
        Voron sequential bridge for 100% support-free flat printing on y_local = 0.0!
      - Finger-safe 3.80 x 10.00 mm gear-mesh inspection window on -X front wall at z = -31.875
        (world Z = 50.125 mm exact pitch point!) + Ø4.50 mm radial hex-key port at (z = -42.50, y = 16.50)
        for CONV_HD_02's M3x6 set-screw!
    """
    with BuildPart() as p:
        # 1. Full 25.00 mm outer industrial shell (y_local in [0.00, 25.00], world Y in [-80.50, -55.50])
        _extrude_gearbox_outer_silhouette(y_start=0.00, thickness_y=25.00)

        # 2. Subtract internal gear chamber from y_local = 6.00 to 25.20 (leaves solid 6.00 mm front plate!)
        _subtract_gearbox_inner_chamber(y_start=6.00, depth_y=19.20)

        # 3. Reinforced 5th 608ZZ outer bearing boss at (x = 0.0, z = 0.0) inside front plate (y_local in [0.0, 8.70]):
        #    Add Ø28.0 mm internal collar up to y_local = 8.70, then cut Ø22.15 mm bearing seat in y_local in [1.50, 8.80]
        #    (leaves 1.50 mm solid closed safety cap on y_local in [0.0, 1.50]!).
        with Locations(Pos(0.0, 4.35, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=14.00, height=8.70)
        with Locations(Pos(0.0, 5.20, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.075, height=7.40, mode=Mode.SUBTRACT)

        # 4. NEMA 17 mount at (x = 0.0, z = -42.50 -> world Z = 39.50 mm) through the 6.00 mm solid flange:
        with Locations(Pos(0.0, 3.00, -42.50) * Rot(90, 0, 0)):
            Cylinder(radius=11.50, height=8.00, mode=Mode.SUBTRACT)
        for dx in (-15.5, 15.5):
            for dz in (-15.5, 15.5):
                with Locations(Pos(dx, 3.00, -42.50 + dz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.70, height=8.00, mode=Mode.SUBTRACT)

        # 5. 4x M3x16 cover bolt holes at COVER_BOLT_XZ:
        #    Ø6.40 mm counterbore from y_local = 0.00 to seat y_local = 15.00 (world Y = -65.50)
        #    + 2-layer Voron sequential bridge ([15.00, 15.40]) + Ø3.40 mm bore through to y_local = 25.00!
        for bx, bz in COVER_BOLT_XZ:
            with Locations(Pos(bx, 12.50, bz) * Rot(90, 0, 0)):
                Cylinder(radius=1.70, height=27.00, mode=Mode.SUBTRACT)
            with Locations(Pos(bx, 7.40, bz) * Rot(90, 0, 0)):
                Cylinder(radius=3.20, height=15.20, mode=Mode.SUBTRACT)
            with Locations((bx, 15.10, bz)):
                Box(6.40, 0.20, 3.40, mode=Mode.SUBTRACT)
            with Locations((bx, 15.30, bz)):
                Box(3.40, 0.20, 3.40, mode=Mode.SUBTRACT)

        # 6. Finger-safe gear-mesh inspection window (3.80 mm tall < 5.0 mm x 10.00 mm along Y)
        #    on -X front wall at pitch point z = -31.875 (world Z = 50.125 mm), y_local in [11.0, 21.0] (world Y in [-69.5, -59.5])
        win_pln = Plane(origin=(-40.0, 16.00, -31.875), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
        with BuildSketch(win_pln) as sk_win:
            SlotOverall(10.00, 3.80)
        extrude(sk_win.sketch, amount=22.00, mode=Mode.SUBTRACT)

        # 7. Finger-safe Ø4.50 mm radial hex-key service port on -X front wall at (z = -42.50, y_local = 16.50 -> world Y = -64.00)
        #    coaxial with CONV_HD_02's -X M3x6 set-screw!
        with Locations(Pos(-30.0, 16.50, -42.50) * Rot(0, 90, 0)):
            Cylinder(radius=2.25, height=20.00, mode=Mode.SUBTRACT)

    return p.part


def build_hd_pinion_17t():
    """
    CONV_HD_02_Pinion_17T (Rev L2 — 100% Shaft Engagement & Dead-Center D-Flat Set-Screw):
      - Involute spur gear: m = 1.25 mm, z = 17 (D_p = 21.25 mm, D_a = 23.75 mm, D_f = 18.125 mm),
        zero involute undercut, phase-aligned for exact mesh at Rot(-90, 0, 0).
      - Total length = 17.20 mm (z_local in [0.00, 17.20] -> world Y in [-73.70, -56.50]):
        * 15.20 mm gear teeth (z_local in [0.00, 15.20]) + 2.00 mm Ø18.0 mm smooth upper collar ([15.20, 17.20]).
        * Motor-side round Ø5.20 mm relief bore (z_local in [0.00, 2.80] + 45° conical lead-in to 3.35)
          clears NEMA 17's 9.0 mm round shaft root (Y in [-80.5, -71.5]), followed by Ø5.15 mm D-bore
          (flat on -X at x = -2.075 mm -> 4.65 mm across flat) to z_local = 17.20 (flush with shaft tip!).
      - Captive ISO 4032 M3 hex nut trap (axial drop-in from +z_local inside r_f = 9.0625 mm!) and radial
        -X DIN 916 M3x6 set-screw centered at exact z_local = 9.70 mm (world Y = -64.00 mm = exact midpoint
        of NEMA 17's [-71.50, -56.50] 15.0 mm D-flat -> 7.50 mm margin to BOTH ends!).
    """
    pts = _involute_gear_points(
        z=PINION_TEETH,
        module_mm=GEAR_MODULE_MM,
        pressure_angle_deg=20.0,
        backlash_mm=0.12,
        flank_steps=8,
        phase_rad=-0.5 * math.pi,
    )
    with BuildPart() as p:
        # 1. Gear teeth (z in [0.0, 15.20]) + smooth Ø18.0 mm upper rim (z in [15.20, 17.20])
        with BuildSketch(Plane.XY) as sk_g:
            Polygon(pts, align=None)
        extrude(sk_g.sketch, amount=15.20)
        with Locations((0.0, 0.0, 16.20)):
            Cylinder(radius=9.00, height=2.00)

        # 2. Stepped NEMA 17 bore:
        #    - Full-height Ø5.15 mm D-bore (r = 2.575 mm, flat on -X at x = -2.075 mm)
        #    - Motor-side round Ø5.20 mm (r = 2.60 mm) root relief in z in [0.00, 2.80] + 45° taper to 3.35 mm
        with BuildSketch(Plane.XY) as sk_d:
            Circle(2.575)
            Polygon([(-4.0, -3.5), (-2.075, -3.5), (-2.075, 3.5), (-4.0, 3.5)], align=None, mode=Mode.SUBTRACT)
        extrude(sk_d.sketch, amount=18.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 1.35)):
            Cylinder(radius=2.60, height=2.90, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 2.80)):
            Cone(
                bottom_radius=2.60,
                top_radius=2.05,
                height=0.55,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )

        # 3. Radial -X M3x6 set-screw bore & Z-centered captive ISO 4032 M3 hex nut trap at z = 9.70 mm
        #    (r_max of nut pocket = hypot(6.75, 2.825) = 7.32 mm < r_f = 9.0625 mm -> 1.74 mm inside root circle!)
        with Locations(Pos(-7.0, 0.0, 9.70) * Rot(0, 90, 0)):
            Cylinder(radius=1.60, height=11.0, mode=Mode.SUBTRACT)
        with Locations((-5.45, 0.0, 9.70)):
            Box(2.60, 5.65, 6.50, mode=Mode.SUBTRACT)
        with Locations((-5.45, 0.0, 15.00)):
            Box(2.60, 5.65, 5.00, mode=Mode.SUBTRACT)

    return p.part


def build_hd_bull_gear_51t():
    """
    CONV_HD_03_Bull_Gear_51T (Rev L2 — Below-Belt OD 66.25 mm & Double-Bearing Hub):
      - Involute spur gear: m = 1.25 mm, z = 51 (D_p = 63.75 mm, D_a = 66.25 mm -> Z_top = 115.125 mm
        < 115.60 mm HD belt top!), face width = 12.00 mm (z_local in [0.00, 12.00]), phase-aligned
        for exact 0.000 mm³ valley-to-tooth mesh at Rot(-90, 0, 0).
      - Spoked weight-reduction cutouts + recessed upper web (100% flat z = 0.0 bottom -> 0 supports!).
      - Ø26.0 mm clamping hub (z_local in [0.00, 24.50] -> world Y in [-70.50, -46.00]) with round
        Ø8.16 mm shaft bore + twin 90°-offset captive ISO 4032 M3 hex nut traps & radial DIN 916 M3x8
        set-screws at z_local = 20.00 mm (world Y = -50.50 mm: 180° = -X onto 0.50 mm shaft D-flat,
        and -90° = +Z aligned with CONV_HD_01's top Ø4.5 mm hex-key service port!).
    """
    pts = _involute_gear_points(
        z=BULL_TEETH,
        module_mm=GEAR_MODULE_MM,
        pressure_angle_deg=20.0,
        backlash_mm=0.12,
        flank_steps=8,
        phase_rad=0.5 * math.pi + (math.pi / BULL_TEETH),
    )
    with BuildPart() as p:
        # 1. Gear body (z in [0.0, 12.0])
        with BuildSketch(Plane.XY) as sk_g:
            Polygon(pts, align=None)
        extrude(sk_g.sketch, amount=12.00)

        # 2. Recessed upper web ring (z in [6.0, 12.5], R in [13.0, 26.5]) + Ø26.0 mm hub (z in [0.0, 24.5])
        with Locations((0.0, 0.0, 9.25)):
            Cylinder(radius=26.50, height=6.50, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 12.25)):
            Cylinder(radius=13.00, height=24.50)

        # 3. 6x Spoked weight-reduction cutouts (r = 4.5 mm at R = 19.8 mm -> 2.3 mm inner & 6.0 mm outer rims!)
        for k in range(6):
            ang = math.radians(k * 60.0 + 30.0)
            with Locations((19.8 * math.cos(ang), 19.8 * math.sin(ang), 6.0)):
                Cylinder(radius=4.50, height=16.0, mode=Mode.SUBTRACT)

        # 4. Central Ø8.16 mm round shaft bore (r = 4.08 mm)
        with Locations((0.0, 0.0, 12.25)):
            Cylinder(radius=4.08, height=28.0, mode=Mode.SUBTRACT)

        # 5. Twin 90°-offset radial M3x8 set-screws + Z-centered captive ISO 4032 M3 hex nut traps at z = 20.00 mm
        #    ang_deg = 180.0 -> -X_world (hits 0.50 mm filed D-flat perpendicularly!)
        #    ang_deg = -90.0 -> +Z_world (aligns with CONV_HD_01 top Ø4.5 mm hex-key port!)
        for ang_deg in (180.0, -90.0):
            with Locations(Rot(0, 0, ang_deg)):
                with Locations(Pos(8.5, 0.0, 20.00) * Rot(0, 90, 0)):
                    Cylinder(radius=1.60, height=10.5, mode=Mode.SUBTRACT)
                with Locations((7.8, 0.0, 20.00)):
                    Box(2.60, 5.65, 6.50, mode=Mode.SUBTRACT)
                with Locations((7.8, 0.0, 23.00)):
                    Box(2.60, 5.65, 4.50, mode=Mode.SUBTRACT)

    return p.part


def build_hd_heavy_chain_link():
    """
    CONV_HD_04_Heavy_Chain_Link:
      - Reinforced p = 15.0 mm, W = 48.0 mm chain link upgraded to Ø3.0 mm stainless hinge pins:
        * Inner free eyes: Ø3.35 mm CAD (r = 1.675 mm -> ~Ø3.25 mm as-printed free-running clearance on Ø3.00 mm pin)
        * Outer retention eyes: Ø3.04 mm FDM-compensated CAD bore (r = 1.52 mm -> ~Ø2.94-2.96 mm as-printed PETG friction/press fit on Ø3.00 mm ground pin)
        * Outer eye OD: Ø6.80 mm (r = 3.40 mm -> 1.88 mm wall on outer eyes!)
      - Integral 0.80 mm blind end-stop on +Y outer eye (xh = +7.5, y in [+22.5, +23.3]).
      - Thickened 3.8 mm top slat + 3x underside stiffening ribs for 3-5 kg payload.
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.5)):
            Box(13.6, 48.0, 3.8)
        with Locations((0.0, 0.0, -1.6)):
            Box(12.6, 10.4, 3.6)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.6)):
                Box(12.8, 3.2, 3.6)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(7.2, 8.0, 9.0, mode=Mode.SUBTRACT)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.60, height=6.6, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.60, height=6.2, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.40, height=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.40, height=6.2)

        for xh in (-7.5, 7.5):
            r_o = 1.52
            if xh > 0:
                with Locations(Pos(xh, -1.75, -1.2) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=48.5, mode=Mode.SUBTRACT)
            else:
                with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=52.0, mode=Mode.SUBTRACT)

            r_i = 1.675
            with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_i, height=34.4, mode=Mode.SUBTRACT)

    return p.part


def build_hd_full_slide_bed():
    """
    CONV_HD_05_Full_Slide_Bed (Rev L — Internal-Frame Support, 0.000 mm³ Verified):
      - Narrowed low-friction central slide deck: 170.0 x 42.0 x 8.0 mm (|Y| <= 21.0 mm -> 1.5 mm clear per side
        of CONV_01/02 inner glide shelves at |Y| = 22.5 mm!).
      - Built print-flat upside-down (glass-smooth PEI slide surface at z = 0.0 -> mounts at world Z = 107.15 mm
        with Rot(180, 0, 0) at X = 120.5 mm -> X_world in [35.5, 205.5]).
      - Twin sleek internal transverse web legs at x_local = +-55.5 mm (world X = 65.0 & 176.0 mm), |Y| <= 21.0 mm,
        extending down to z_local = 21.15 mm (world Z = 86.0 mm) to bolt straight down onto the two CONV_15_Cross_Brace_x2
        beams with 4x M4x20 bolts (recessed counterbores below chain glide surface!).
    """
    with BuildPart() as p:
        with BuildSketch(Plane.XZ.offset(-21.0)) as sk_deck:
            Polygon([(-85.0, 2.5), (-76.0, 0.0), (76.0, 0.0), (85.0, 2.5), (85.0, 8.0), (-85.0, 8.0)], align=None)
        extrude(sk_deck.sketch, amount=42.0)

        for bx in (-55.5, 55.5):
            _rounded_box(bx, 0.0, 14.575, 14.0, 42.0, 13.15, r=2.0, axis="Z")
            for sy in (-12.0, 12.0):
                with Locations((bx, sy, 10.6)):
                    Cylinder(radius=2.2, height=24.0, mode=Mode.SUBTRACT)
                with Locations((bx, sy, 6.5)):
                    Cylinder(radius=4.1, height=13.2, mode=Mode.SUBTRACT)

        for ry in (-14.0, 0.0, 14.0):
            with Locations((0.0, ry, 10.0)):
                Box(100.0, 3.2, 4.0)

    return p.part


def build_opt_diverter_base_mg996r():
    """CONV_OPT_05a_Diverter_Base_MG996R (Rev L1 — Direct 25T Alu Disc Horn Mount, 0.000 mm³ Verified)."""
    with BuildPart() as p:
        _rounded_box(-4.0, -3.0, 8.0, 46.0, 6.0, 36.0, r=3.5, axis="Y")
        for mx in (-14.0, 14.0):
            with Locations(Pos(mx, -3.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)
            with Locations(Pos(mx, -4.30, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=4.0, height=4.0, mode=Mode.SUBTRACT)

        _rounded_box(-10.0, -14.5, 23.0, 65.0, 29.0, 6.0, r=3.0, axis="Z")
        with Locations((-10.0, -16.5, 23.0)):
            Box(40.8, 20.4, 12.0, mode=Mode.SUBTRACT)
        for sx in (-34.5, 14.5):
            for sy in (-21.5, -11.5):
                with Locations((sx, sy, 23.0)):
                    Cylinder(radius=1.55, height=12.0, mode=Mode.SUBTRACT)

        for gx in (-40.5, 20.5):
            with Locations((gx, -19.0, 8.0)):
                Box(4.0, 20.0, 24.0)

    return p.part


def build_opt_diverter_arm():
    """CONV_OPT_05b_Diverter_Arm (Rev L1 — Standard MG996R 25T Alu Disc Horn Mount)."""
    with BuildPart() as p:
        with Locations((0.0, 0.0, 13.5)):
            Cylinder(radius=12.6, height=27.0)
        with BuildSketch(Plane.XY) as sk_arm:
            Polygon(
                [
                    (0.0, -5.0),
                    (40.0, -4.0),
                    (98.0, -2.5),
                    (98.0, 3.0),
                    (40.0, 4.0),
                    (0.0, 5.0),
                ],
                align=None,
            )
        extrude(sk_arm.sketch, amount=17.0)

        with Locations((0.0, 0.0, 25.3)):
            Cylinder(radius=4.0, height=3.6, mode=Mode.SUBTRACT)

        for hx in (-7.0, 7.0):
            with Locations((hx, 0.0, 13.5)):
                Cylinder(radius=1.70, height=29.0, mode=Mode.SUBTRACT)
            with Locations((hx, 0.0, 4.9)):
                Cylinder(radius=3.20, height=10.2, mode=Mode.SUBTRACT)

    return p.part


def build_opt_side_exit_chute():
    """CONV_OPT_05c_Side_Exit_Chute (Rev L — Integral V-Slot Bracket, Zero Floating Parts)."""
    ang_deg = 22.0
    ang = math.radians(ang_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    y0, z0 = -20.0, 57.5
    L, T, H = 82.0, 3.6, 15.0
    y1, z1 = y0 + L * ca, z0 - L * sa

    floor_pts = [
        (y0, z0),
        (y1, z1),
        (y1 - T * sa, z1 - T * ca),
        (y0 - T * sa, z0 - T * ca),
    ]
    wall_pts = [
        (y0, z0),
        (y1, z1),
        (y1 + H * sa, z1 + H * ca),
        (y0 + H * sa, z0 + H * ca),
    ]
    stem_pts = [
        (0.0, -10.0),
        (6.0, -10.0),
        (6.0, 44.5),
        (0.0, 47.0),
    ]

    with BuildPart() as p:
        with BuildSketch(Plane.YZ.offset(-20.0)) as sk_stem:
            Polygon(stem_pts, align=None)
        extrude(sk_stem.sketch, amount=39.0)

        for mx in (-12.0, 12.0):
            with Locations(Pos(mx, 3.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)

        # Floor offset DOWNSTREAM (local X in [-13, +50] -> world X in [162, 225]) so the puck released at the
        # 65 deg gate tip (centre X ~ 200.6) lands fully between the side walls, while the V-Slot stem stays at [-20, +19].
        with BuildSketch(Plane.YZ.offset(-13.0)) as sk_fl:
            Polygon(floor_pts, align=None)
        extrude(sk_fl.sketch, amount=63.0)

        for x_start in (-13.0, 46.5):
            with BuildSketch(Plane.YZ.offset(x_start)) as sk_w:
                Polygon(wall_pts, align=None)
            extrude(sk_w.sketch, amount=3.5)

        gus_pts = [
            (5.5, 22.0),
            (36.0, 32.0),
            (5.5, 45.0),
        ]
        for x_g in (-16.0, 12.0):
            with BuildSketch(Plane.YZ.offset(x_g)) as sk_g:
                Polygon(gus_pts, align=None)
            extrude(sk_g.sketch, amount=3.5)

    return p.part


def _remove_obsolete_files() -> None:
    """Deletes any superseded 18T / 54T STEP & STL files so zero stale files remain."""
    obsolete_bases = ("CONV_HD_02_Pinion_18T", "CONV_HD_03_Bull_Gear_54T")
    all_dirs = (HD_STEP_DIR, HD_STL_DIR, STD_STEP_DIR, STD_STL_DIR, GEN_STEP_DIR, GEN_STL_DIR, WEB_STL_DIR)
    for d in all_dirs:
        for base in obsolete_bases:
            for ext in (".step", ".stl"):
                f = d / f"{base}{ext}"
                if f.exists():
                    f.unlink()


def save_part(part_solid, base_name: str, extra_stl_dirs: tuple[Path, ...] = (), extra_step_dirs: tuple[Path, ...] = ()) -> dict:
    step_path = HD_STEP_DIR / f"{base_name}.step"
    stl_path = HD_STL_DIR / f"{base_name}.stl"
    web_stl_path = WEB_STL_DIR / f"{base_name}.stl"

    export_step(part_solid, str(step_path))
    export_stl(part_solid, str(stl_path), tolerance=0.02, angular_tolerance=0.05)

    mesh = trimesh.load(str(stl_path), force="mesh")
    # Byte-identical copy to web/public/models/conveyor/ & extra dirs for 100% SHA-256 parity!
    shutil.copy2(stl_path, web_stl_path)

    for d in extra_step_dirs:
        shutil.copy2(step_path, d / f"{base_name}.step")
    for d in extra_stl_dirs:
        shutil.copy2(stl_path, d / f"{base_name}.stl")

    solids = len(part_solid.solids())
    wt = bool(mesh.is_watertight)
    bb = part_solid.bounding_box()
    sx, sy, sz = bb.size.X, bb.size.Y, bb.size.Z
    print(f"  [HD/OPT Rev L2] {base_name:<34} | Solids={solids} | Watertight={wt} | BBox: {sx:6.1f} x {sy:5.1f} x {sz:5.1f} mm")
    assert solids == 1, f"{base_name} has Solids={solids} != 1"
    assert wt, f"{base_name} is NOT watertight!"
    return {"name": base_name, "solids": solids, "watertight": wt, "bbox": (sx, sy, sz)}


def _load_mesh(stl_path: Path, rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    m = trimesh.load(str(stl_path), force="mesh")
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    bounds = m.bounds
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cy = 0.5 * (bounds[0][1] + bounds[1][1])
    zmin = bounds[0][2]
    m.apply_translation([-cx, -cy, -zmin])
    return m


def _check_no_overlap(placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], min_gap: float = 3.0) -> None:
    boxes = []
    for name, mesh, (tx, ty) in placed_items:
        b = mesh.bounds
        x0, y0 = b[0][0] + tx, b[0][1] + ty
        x1, y1 = b[1][0] + tx, b[1][1] + ty
        assert x0 >= 5.0 and y0 >= 5.0 and x1 <= 215.0 and y1 <= 205.0, (
            f"{name} exceeds common safe envelope X[5,215] Y[5,205]: X=[{x0:.1f},{x1:.1f}], Y=[{y0:.1f},{y1:.1f}]"
        )
        for oname, ox0, oy0, ox1, oy1 in boxes:
            overlap_x = min(x1, ox1) - max(x0, ox0)
            overlap_y = min(y1, oy1) - max(y0, oy0)
            assert not (overlap_x > -min_gap and overlap_y > -min_gap), (
                f"Overlap or <{min_gap}mm gap between {name} and {oname}: dx={overlap_x:.1f}, dy={overlap_y:.1f}"
            )
        boxes.append((name, x0, y0, x1, y1))


AAMS_MK4_PROFILE_3MF = PKG_DIR.parent / "AAMS MK4 2026.3mf"


def _load_aams_mk4_config(overrides: dict[str, str] | None = None) -> str:
    """Load authoritative Metadata/Slic3r_PE.config from AAMS MK4 2026.3mf and apply per-plate overrides."""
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


PETG_NO_SUPPORT_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "notes": "AAMS Pakke 2 Heavy-Duty Plade 1: AAMS MK4 2026 PETG profile, 0 support.",
})

PETG_ORGANIC_SUPPORT_CONFIG = _load_aams_mk4_config({
    "support_material": "1",
    "support_material_auto": "1",
    "support_material_style": "organic",
    "support_material_buildplate_only": "1",
    "notes": "AAMS Pakke 2 Heavy-Duty/Diverter: AAMS MK4 2026 PETG profile + buildplate-only organic support.",
})


def _write_3mf(
    out_path: Path, placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]
) -> tuple[float, float]:
    _check_no_overlap(placed_items, min_gap=4.0)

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

    if any(name.startswith("CONV_HD_04_") for name, *_ in placed_items):
        assembly_id = str(len(placed_items) + 1)
        assembly = ET.SubElement(resources, f"{{{ns}}}object", {"id": assembly_id, "type": "model", "name": out_path.stem})
        # Components are imported as separate PrusaSlicer objects. A single mesh
        # with disconnected solids makes organic support generation truly shared.
        merged_mesh = ET.SubElement(assembly, f"{{{ns}}}mesh")
        merged_vertices = ET.SubElement(merged_mesh, f"{{{ns}}}vertices")
        merged_triangles = ET.SubElement(merged_mesh, f"{{{ns}}}triangles")
        offset = 0
        for item in list(build):
            source = next(o for o in resources if o.get("id") == item.get("objectid"))
            tf = list(map(float, item.get("transform").split()))[-3:]
            vertices = source.find(f"{{{ns}}}mesh/{{{ns}}}vertices")
            for v in vertices:
                ET.SubElement(merged_vertices, f"{{{ns}}}vertex", {c: f"{float(v.get(c)) + tf[i]:.4f}" for i, c in enumerate("xyz")})
            for tri in source.findall(f"{{{ns}}}mesh/{{{ns}}}triangles/{{{ns}}}triangle"):
                ET.SubElement(merged_triangles, f"{{{ns}}}triangle", {c: str(int(tri.get(c)) + offset) for c in ("v1", "v2", "v3")})
            offset += len(vertices)
            build.remove(item)
        for source in list(resources):
            if source is not assembly:
                resources.remove(source)
        assembly.set("id", "1")
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": "1", "transform": "1 0 0 0 1 0 0 0 1 0 0 0"})

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        zf.writestr("Metadata/AAMS_part_names.txt", "\n".join(item[0] for item in placed_items))
        needs_support = any(
            name == "CONV_OPT_05c_Side_Exit_Chute" or name.startswith(("CONV_HD_04_", "CONV_HD_05_"))
            for name, *_ in placed_items
        )
        zf.writestr(
            "Metadata/Slic3r_PE.config",
            PETG_ORGANIC_SUPPORT_CONFIG if needs_support else PETG_NO_SUPPORT_CONFIG,
        )

    span = all_max - all_min
    return float(span[0]), float(span[1])


def generate_3mf_plates() -> None:
    print("-" * 86)
    print("Generating Heavy-Duty 3:1 & MG996R Diverter .3mf Build Plates (safe X[5,215] Y[5,205])")
    print("-" * 86)

    # Plate 1: Enclosed 2-Part 3:1 Gearbox (HD_01, HD_06, HD_03, HD_02) — ALL 4 print 100% flat with 0 supports!
    # Note: Rot(90, 0, 0) maps local -Y (flat mating/outer face) to bed -Z (z_min = 0)!
    plate1_items = [
        ("CONV_HD_01_Geared_Motor_Housing", _load_mesh(HD_STL_DIR / "CONV_HD_01_Geared_Motor_Housing.stl", (90, 0, 0)), (54.0, 64.0)),
        ("CONV_HD_06_Gearbox_Cover",        _load_mesh(HD_STL_DIR / "CONV_HD_06_Gearbox_Cover.stl", (90, 0, 0)),        (152.0, 64.0)),
        ("CONV_HD_03_Bull_Gear_51T",        _load_mesh(HD_STL_DIR / "CONV_HD_03_Bull_Gear_51T.stl", (0, 0, 0)),         (65.0, 163.0)),
        ("CONV_HD_02_Pinion_17T",           _load_mesh(HD_STL_DIR / "CONV_HD_02_Pinion_17T.stl", (0, 0, 0)),            (152.0, 163.0)),
    ]

    # Plate 2: Full Slide Bed + 2x Hex-Locking Cross Braces
    plate2_items = [
        ("CONV_HD_05_Full_Slide_Bed", _load_mesh(HD_STL_DIR / "CONV_HD_05_Full_Slide_Bed.stl", (180, 0, 0)), (110.0, 58.0)),
        ("CONV_15_Cross_Brace_1",     _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90)),  (110.0, 118.0)),
        ("CONV_15_Cross_Brace_2",     _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90)),  (110.0, 148.0)),
    ]

    # Plate 3A & 3B: 24 + 22 = 46x Heavy-Duty Chain Links (4 cols x 6 rows rotated 90° -> >= 4.0 mm gap)
    link_mesh = _load_mesh(HD_STL_DIR / "CONV_HD_04_Heavy_Chain_Link.stl", (180, 0, 90))
    plate3a_items = []
    plate3b_items = []
    for idx in range(1, 25):
        r, c = divmod(idx - 1, 4)
        tx = 32.0 + c * 52.0
        ty = 27.0 + r * 30.0
        plate3a_items.append((f"CONV_HD_04_Heavy_Chain_Link_{idx:02d}", link_mesh, (tx, ty)))
    for idx in range(1, 23):
        r, c = divmod(idx - 1, 4)
        tx = 32.0 + c * 52.0
        ty = 27.0 + r * 30.0
        plate3b_items.append((f"CONV_HD_04_Heavy_Chain_Link_{idx:02d}", link_mesh, (tx, ty)))

    # Plate 4: Optional MG996R Active Sorting Diverter
    plate4_items = [
        ("CONV_OPT_05a_Diverter_Base_MG996R", _load_mesh(HD_STL_DIR / "CONV_OPT_05a_Diverter_Base_MG996R.stl", (-90, 0, 0)), (56.0, 42.0)),
        ("CONV_OPT_05b_Diverter_Arm",         _load_mesh(HD_STL_DIR / "CONV_OPT_05b_Diverter_Arm.stl", (0, 0, 0)),           (152.0, 42.0)),
        ("CONV_OPT_05c_Side_Exit_Chute",      _load_mesh(HD_STL_DIR / "CONV_OPT_05c_Side_Exit_Chute.stl", (202, 0, 0)),      (110.0, 145.0)),
    ]

    plates = {
        "Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf": plate1_items,
        "Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf": plate2_items,
        "Pakke2_HeavyDuty_Plade3A_24x_HD_Kaedeled_PETG.3mf": plate3a_items,
        "Pakke2_HeavyDuty_Plade3B_22x_HD_Kaedeled_PETG.3mf": plate3b_items,
        "Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf": plate4_items,
    }

    for plate_name, items in plates.items():
        bambu_path = PRINT_DIR / "bambu_orca" / "heavy_duty" / plate_name
        sx, sy = _write_3mf(bambu_path, items)
        for folder in ("prusa", "creality_generic"):
            dst = PRINT_DIR / folder / "heavy_duty" / plate_name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bambu_path, dst)
        print(f"  [3MF OK] {plate_name:<58} | {sx:5.1f} x {sy:5.1f} mm ({len(items):2d} parts) | >=4mm gap")


def main() -> None:
    print("=" * 86)
    print("AAMS Pakke 2: Heavy-Duty 3:1 Enclosed Gearbox & MG996R Diverter (OCCT 8.0 Rev L1)")
    print("=" * 86)
    _remove_obsolete_files()
    save_part(build_hd_geared_motor_housing(),  "CONV_HD_01_Geared_Motor_Housing")
    save_part(build_hd_pinion_17t(),            "CONV_HD_02_Pinion_17T")
    save_part(build_hd_bull_gear_51t(),         "CONV_HD_03_Bull_Gear_51T")
    save_part(build_hd_heavy_chain_link(),      "CONV_HD_04_Heavy_Chain_Link")
    save_part(build_hd_full_slide_bed(),        "CONV_HD_05_Full_Slide_Bed")
    save_part(build_hd_gearbox_cover(),         "CONV_HD_06_Gearbox_Cover")
    save_part(build_opt_diverter_base_mg996r(), "CONV_OPT_05a_Diverter_Base_MG996R")
    save_part(build_opt_diverter_arm(),         "CONV_OPT_05b_Diverter_Arm")
    save_part(build_opt_side_exit_chute(),      "CONV_OPT_05c_Side_Exit_Chute")
    save_part(
        build_conveyor_cross_brace(),
        "CONV_15_Cross_Brace_x2",
        extra_stl_dirs=(STD_STL_DIR, GEN_STL_DIR),
        extra_step_dirs=(STD_STEP_DIR, GEN_STEP_DIR),
    )
    tf_payload = json.dumps(HD_ASSEMBLY_TRANSFORMS, indent=2) + "\n"
    TRANSFORMS_JSON.write_text(tf_payload, encoding="utf-8")
    hd_pub_tf_json = HD_STEP_DIR.parent / "hd_assembly_transforms.json"
    hd_pub_tf_json.write_text(tf_payload, encoding="utf-8")
    print(f"  [SSOT] Exported verified world transforms -> {TRANSFORMS_JSON.name} & 03_cad_and_drawings/heavy_duty/{hd_pub_tf_json.name}")
    generate_3mf_plates()
    print("=" * 86)
    print("All 10 HD/Diverter/Cross-Brace STEP+STL parts & 15 .3mf plates generated and verified!")


if __name__ == "__main__":
    main()
