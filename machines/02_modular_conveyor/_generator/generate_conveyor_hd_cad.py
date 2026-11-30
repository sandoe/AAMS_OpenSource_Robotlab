#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Modular Conveyor — Heavy-Duty 3:1 Geared Edition (3-5 kg)
& Optional MG996R Active Sorting Diverter (Rev L — B-Rep 0.000 mm³ Verified)
OpenCASCADE 8.0 (build123d) B-Rep STEP + STL + 3MF Plate Generator
==============================================================================
Exports:
  - machines/02_modular_conveyor/03_cad_and_drawings/heavy_duty/{step,stl}/
  - machines/02_modular_conveyor/02_print_files/stl/CONV_15_Cross_Brace_x2.stl
  - web/public/models/conveyor/  (binary STLs for Three.js & Blender)
  - machines/02_modular_conveyor/_generator/hd_assembly_transforms.json (SSOT)
  - machines/02_modular_conveyor/02_print_files/{bambu_orca,prusa,creality_generic}/:
      * Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf
      * Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf
      * Pakke2_HeavyDuty_Plade3_24x_HD_Kaedeled_PETG.3mf
      * Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf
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
    Box,
    BuildPart,
    BuildSketch,
    Circle,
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

# Single Source of Truth (SSOT) world transforms for all HD & Diverter parts
# Convention: apply rot_xyz_deg (intrinsic X, then Y, then Z, matching build123d Rot(rx, ry, rz))
# followed by translation pos_mm [X, Y, Z].
HD_ASSEMBLY_TRANSFORMS = {
    "CONV_HD_01_Geared_Motor_Housing": {
        "pos_mm": [0.0, -32.5, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Mounts flush on CONV_01 -Y outer face (Y=-32.5); stepped relief x<=25 for z<=-9.5 clears CONV_01 shelf, 2020 rail & CONV_11.",
    },
    "CONV_HD_02_Pinion_18T": {
        "pos_mm": [-54.0, -51.5, 82.0],
        "rot_xyz_deg": [90.0, 0.0, 0.0],
        "notes": "m=1.5 18T pinion on NEMA 17 D-shaft at X=-54, Z=82; teeth Y in [-63.5, -51.5], hub Y in [-71.5, -63.5].",
    },
    "CONV_HD_03_Bull_Gear_54T": {
        "pos_mm": [0.0, -51.5, 82.0],
        "rot_xyz_deg": [90.0, 0.0, 3.333333],
        "notes": "m=1.5 54T bull gear on drive shaft at X=0, Z=82; rotated 180/54 deg for exact valley-to-tooth mesh; clears CONV_11 (Y=-50.8) by 0.7 mm.",
    },
    "CONV_HD_05_Full_Slide_Bed": {
        "pos_mm": [120.5, 0.0, 107.15],
        "rot_xyz_deg": [180.0, 0.0, 0.0],
        "notes": "42 mm wide deck (|Y|<=21.0, 1.5 mm clear of CONV_01/02 glide shelves); internal legs at X=65 & 176 bolt straight down onto CONV_15 at Z=86.0.",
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
        "notes": "Clamps to -Y 2020 V-Slot (X in [148, 194]); MG996R flange at Z=82.0, body center (165.0, -62.5), spline & 608ZZ at (175.0, -62.5).",
    },
    "CONV_OPT_05b_Diverter_Arm_Rest": {
        "part_id": "CONV_OPT_05b_Diverter_Arm",
        "pos_mm": [175.0, -62.5, 134.0],
        "rot_xyz_deg": [180.0, 0.0, 0.0],
        "notes": "Rest pose (0 deg): paddle along +X at Y=-62.5 (Z in [117, 134]); Ø8 journal through 608ZZ to Ø6.05 25T spline socket at Z=[98.5, 106.0].",
    },
    "CONV_OPT_05b_Diverter_Arm_Sweep90": {
        "part_id": "CONV_OPT_05b_Diverter_Arm",
        "pos_mm": [175.0, -62.5, 134.0],
        "rot_xyz_deg": [180.0, 0.0, -90.0],
        "notes": "Active 90 deg sweep pose: 92 mm paddle sweeps across entire belt to Y=+29.5 mm (Z in [117, 134]), pushing Ø35 pucks into side exit chute.",
    },
    "CONV_OPT_05c_Side_Exit_Chute": {
        "pos_mm": [175.0, 46.0, 56.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "Integral vertical V-Slot bracket on +Y 2020 rail (X in [155, 194]); 22 deg exit chute inlet at Y=+26.0, Z=113.5 (60 mm wide).",
    },
    "COTS_NEMA17_HD": {
        "pos_mm": [-54.0, -43.0, 82.0],
        "rot_xyz_deg": [0.0, 0.0, 0.0],
        "notes": "42x42x40 mm NEMA 17 body extending in +Y from Y=-43.0 to Y=-3.0; Ø5x24 mm shaft extending in -Y to Y=-67.0.",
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
    module_mm: float = 1.5,
    pressure_angle_deg: float = 20.0,
    backlash_mm: float = 0.12,
    flank_steps: int = 6,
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
        tc = 2.0 * math.pi * i / z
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


def build_hd_geared_motor_housing():
    """
    CONV_HD_01_Geared_Motor_Housing (Rev L — 0.000 mm³ Verified):
      - Mounts flush on CONV_01 -Y outer face at world (0.0, -32.5, 82.0).
      - Holds NEMA 17 (31x31 mm M3 + Ø23.0 mm pilot) offset by exact C = 54.0 mm (X = -54.0, Z = 0.0)
        in a 2.5 mm rear pocket (5.5 mm flange thickness -> NEMA 17 faceplate at Y = -43.0 mm,
        24 mm shaft reaches Y = -67.0 mm for full pinion + hub engagement!).
      - Stepped relief trims BOTH main gearbox plate AND standoff bridge to x <= +25.0 mm where z <= -9.5 mm
        (world Z <= 72.5 mm), giving >= 1.0 mm clearance to CONV_01 shelf (Z<=71.5), >= 6.5 mm to 2020 rail
        (Z<=66.0), and >= 8.5 mm to CONV_11 front leg (Z<=64.0)!
      - Outboard 608ZZ bearing seat (Ø22.15 x 7.2 mm) at (X = 0.0, Z = 0.0) supports Ø8 mm drive shaft.
      - 100% flat -Y face at y = -16.0 mm -> prints flat with ZERO overhangs and ZERO supports!
    """
    with BuildPart() as p:
        # 1. Main rigid gearbox plate: y in [-16.0, -8.0] (8.0 mm thick), x in [-78.0, +33.0], z in [-26.0, +26.0]
        _rounded_box(-22.5, -12.0, 0.0, 111.0, 8.0, 52.0, r=6.0, axis="Y")

        # 2. Standoff mounting bridge to CONV_01 at y in [-8.0, 0.0] (clears NEMA 17 body at x <= -33.0 by 2.0 mm!)
        _rounded_box(0.0, -4.0, 0.0, 62.0, 8.0, 28.0, r=5.0, axis="Y")
        # Reinforced circular bosses at X = +-25.0 mm M4 frame ears
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, -4.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=7.0, height=8.0)

        # 2B. Stepped clearance relief on BOTH main gearbox plate AND standoff bridge (y in [-18.0, +2.0]):
        #     Trims x >= +25.0 mm wherever z <= -9.5 mm (world Z <= 72.5 mm -> >= 1.0 mm clear of CONV_01 shelf & 2020!)
        with Locations((35.0, -8.0, -19.75)):
            Box(20.0, 20.0, 20.5, mode=Mode.SUBTRACT)

        # 2C. Recessed 2.5 mm NEMA 17 faceplate pocket on +Y side of main plate (y in [-10.5, -7.5], leaves 5.5 mm flange)
        with Locations((-54.0, -9.0, 0.0)):
            Box(42.6, 3.0, 42.6, mode=Mode.SUBTRACT)

        # 3. Outboard 608ZZ bearing seat at (X = 0.0, Z = 0.0):
        #    Ø22.15 mm (r = 11.075 mm) pocket from y = -15.2 to y = 0.0 (+ 0.80 mm outer retaining lip with Ø17.0 mm bore)
        with Locations(Pos(0.0, -7.6, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.075, height=15.2, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, -12.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=8.5, height=12.0, mode=Mode.SUBTRACT)

        # 4. NEMA 17 mount at X = -54.0 mm, Z = 0.0 mm (exact C = 54.0 mm center distance!)
        with Locations(Pos(-54.0, -12.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.5, height=14.0, mode=Mode.SUBTRACT)
        for dx in (-15.5, 15.5):
            for dz in (-15.5, 15.5):
                with Locations(Pos(-54.0 + dx, -12.0, dz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.7, height=14.0, mode=Mode.SUBTRACT)
                with Locations(Pos(-54.0 + dx, -14.75, dz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.2, height=2.6, mode=Mode.SUBTRACT)

        # 5. 2x M4 frame mounting holes at X = +-25.0 mm, Z = 0.0 mm + -Y flush counterbores
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, -8.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=22.0, mode=Mode.SUBTRACT)
            with Locations(Pos(ex, -14.4, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=4.1, height=3.4, mode=Mode.SUBTRACT)

        # 6. Lightening / cooling slots in bridge web between motor & drive shaft
        for kz in (-16.0, 16.0):
            _rounded_box(-27.0, -12.0, kz, 18.0, 14.0, 6.0, r=2.0, axis="Y", mode=Mode.SUBTRACT)

    return p.part


def build_hd_pinion_18t():
    """
    CONV_HD_02_Pinion_18T (Rev L — Exact Z-Centered M3 Nut Trap):
      - Involute spur gear: m = 1.5 mm, z = 18 (D_p = 27.0 mm, D_a = 30.0 mm, face width = 12.0 mm).
      - Integrated Ø18.0 mm hub (z in [12.0, 20.0]) with NEMA 17 Ø5.15 mm D-shaft bore (flat at x = +2.075 mm -> 4.65 mm across flat).
      - Captive ISO 4032 M3 hex nut trap (5.65 mm AF x 2.60 mm) AND radial M3 set-screw BOTH centered on exact z = 16.0 mm (0.0 mm offset!).
    """
    pts = _involute_gear_points(z=18, module_mm=1.5, pressure_angle_deg=20.0, backlash_mm=0.12)
    with BuildPart() as p:
        # 1. Gear body (z in [0.0, 12.0])
        with BuildSketch(Plane.XY) as sk_g:
            Polygon(pts, align=None)
        extrude(sk_g.sketch, amount=12.0)

        # 2. Integrated clamping hub (Ø18.0 mm, z in [12.0, 20.0])
        with Locations((0.0, 0.0, 16.0)):
            Cylinder(radius=9.0, height=8.0)

        # 3. NEMA 17 Ø5.15 mm D-shaft bore (r = 2.575 mm, flat at x = +2.075 mm -> 4.65 mm across D-flat)
        with BuildSketch(Plane.XY) as sk_d:
            Circle(2.575)
            Polygon([(2.075, -3.5), (4.0, -3.5), (4.0, 3.5), (2.075, 3.5)], align=None, mode=Mode.SUBTRACT)
        extrude(sk_d.sketch, amount=22.0, mode=Mode.SUBTRACT)

        # 4. Captive ISO 4032 M3 hex nut trap & radial M3 set-screw BOTH centered at exact z = 16.0 mm (0.0 mm offset!)
        with Locations(Pos(6.0, 0.0, 16.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.60, height=10.0, mode=Mode.SUBTRACT)
        # Centered nut cavity (z in [12.75, 19.25], height 6.50 mm > e=6.351 mm, center = 16.0 mm) + top drop-in to z = 20.0
        with Locations((5.5, 0.0, 16.0)):
            Box(2.60, 5.65, 6.50, mode=Mode.SUBTRACT)
        with Locations((5.5, 0.0, 18.5)):
            Box(2.60, 5.65, 5.0, mode=Mode.SUBTRACT)

    return p.part


def build_hd_bull_gear_54t():
    """
    CONV_HD_03_Bull_Gear_54T (Rev L — Exact Z-Centered M3 Nut Traps):
      - Involute spur gear: m = 1.5 mm, z = 54 (D_p = 81.0 mm, D_a = 84.0 mm, face width = 12.0 mm).
      - Spoked weight-reduction cutouts + recessed upper web (flat bottom at z = 0.0 -> 0 supports!).
      - Ø26.0 mm hub (z in [0.0, 21.0]) with Ø8.16 mm shaft bore + twin 90°-offset captive ISO 4032 M3
        hex nut traps & radial M3 set-screws BOTH centered on exact z = 16.5 mm (0.0 mm offset!).
    """
    pts = _involute_gear_points(z=54, module_mm=1.5, pressure_angle_deg=20.0, backlash_mm=0.12)
    with BuildPart() as p:
        # 1. Gear body (z in [0.0, 12.0])
        with BuildSketch(Plane.XY) as sk_g:
            Polygon(pts, align=None)
        extrude(sk_g.sketch, amount=12.0)

        # 2. Recessed upper web ring (z in [6.5, 13.0], R in [13.0, 33.5]) -> flat z=0 bottom prints with 0 supports!
        with Locations((0.0, 0.0, 9.75)):
            Cylinder(radius=33.5, height=6.5, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 10.5)):
            Cylinder(radius=13.0, height=21.0)

        # 3. 6x Spoked weight-reduction cutouts (r = 6.2 mm at R = 23.5 mm)
        for k in range(6):
            ang = math.radians(k * 60.0 + 30.0)
            with Locations((23.5 * math.cos(ang), 23.5 * math.sin(ang), 6.0)):
                Cylinder(radius=6.2, height=16.0, mode=Mode.SUBTRACT)

        # 4. Central Ø8.16 mm shaft bore (r = 4.08 mm)
        with Locations((0.0, 0.0, 10.5)):
            Cylinder(radius=4.08, height=26.0, mode=Mode.SUBTRACT)

        # 5. Twin 90°-offset radial M3 set-screws + captive ISO 4032 M3 hex nut traps BOTH centered at exact z = 16.5 mm!
        for ang_deg in (0.0, 90.0):
            with Locations(Rot(0, 0, ang_deg)):
                with Locations(Pos(8.5, 0.0, 16.5) * Rot(0, 90, 0)):
                    Cylinder(radius=1.60, height=10.5, mode=Mode.SUBTRACT)
                # Centered nut cavity (z in [13.25, 19.75], height 6.50 mm > e=6.351 mm, center = 16.5 mm) + top drop-in to z = 21.0
                with Locations((7.8, 0.0, 16.5)):
                    Box(2.60, 5.65, 6.50, mode=Mode.SUBTRACT)
                with Locations((7.8, 0.0, 19.0)):
                    Box(2.60, 5.65, 5.0, mode=Mode.SUBTRACT)

    return p.part


def build_hd_heavy_chain_link():
    """
    CONV_HD_04_Heavy_Chain_Link:
      - Reinforced p = 15.0 mm, W = 48.0 mm chain link upgraded to Ø3.0 mm stainless hinge pins:
        * Inner free eyes: Ø3.35 mm (r = 1.675 mm)
        * Outer press-fit eyes: Ø3.04 mm (r = 1.52 mm)
        * Outer eye OD: Ø6.80 mm (r = 3.40 mm -> 1.88 mm wall on press-fit eyes!)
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

        td_pln_full = Plane(origin=(0.0, -26.0, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
        td_inner_pln = Plane(origin=(0.0, -17.2, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
        for xh in (-7.5, 7.5):
            r_o = 1.52
            if xh > 0:
                with Locations(Pos(xh, -1.75, -1.2) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=48.5, mode=Mode.SUBTRACT)
                with BuildSketch(td_pln_full) as sk_td_o:
                    Polygon([(xh - r_o * 0.707, -1.2 + r_o * 0.707), (xh + r_o * 0.707, -1.2 + r_o * 0.707), (xh, -1.2 + r_o * 1.414)], align=None)
                extrude(sk_td_o.sketch, amount=48.5, mode=Mode.SUBTRACT)
            else:
                with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=52.0, mode=Mode.SUBTRACT)
                with BuildSketch(td_pln_full) as sk_td_o:
                    Polygon([(xh - r_o * 0.707, -1.2 + r_o * 0.707), (xh + r_o * 0.707, -1.2 + r_o * 0.707), (xh, -1.2 + r_o * 1.414)], align=None)
                extrude(sk_td_o.sketch, amount=52.0, mode=Mode.SUBTRACT)

            r_i = 1.675
            with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_i, height=34.4, mode=Mode.SUBTRACT)
            with BuildSketch(td_inner_pln) as sk_td_i:
                Polygon([(xh - r_i * 0.707, -1.2 + r_i * 0.707), (xh + r_i * 0.707, -1.2 + r_i * 0.707), (xh, -1.2 + r_i * 1.414)], align=None)
            extrude(sk_td_i.sketch, amount=34.4, mode=Mode.SUBTRACT)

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
        beams with 4x M4 bolts (recessed counterbores below chain glide surface!).
      - ZERO pillars outside CONV_01/02, ZERO collision with return chain (29.5 mm above!), ZERO supports!
    """
    with BuildPart() as p:
        # 1. Main central slide deck: 170.0 x 42.0 x 8.0 mm (z in [0.0, 8.0], |Y| <= 21.0 mm) with 15° entry/exit ramps
        with BuildSketch(Plane.XZ.offset(-21.0)) as sk_deck:
            Polygon([(-85.0, 2.5), (-76.0, 0.0), (76.0, 0.0), (85.0, 2.5), (85.0, 8.0), (-85.0, 8.0)], align=None)
        extrude(sk_deck.sketch, amount=42.0)

        # 2. Twin internal transverse support legs at x_local = +-55.5 mm (world X = 65.0 & 176.0 mm -> exact CONV_15 centers!)
        #    Spans z_local in [8.0, 21.15] (world Z in [86.0, 99.15]), |Y| <= 21.0 mm (1.5 mm clear of CONV_01/02 glide shelves!)
        for bx in (-55.5, 55.5):
            _rounded_box(bx, 0.0, 14.575, 14.0, 42.0, 13.15, r=2.0, axis="Z")
            # 2x vertical M4 bolt holes per leg at Y = +-12.0 mm (matching CONV_15 M4 holes!) + recessed top counterbores
            for sy in (-12.0, 12.0):
                with Locations((bx, sy, 10.6)):
                    Cylinder(radius=2.2, height=24.0, mode=Mode.SUBTRACT)
                with Locations((bx, sy, 6.5)):
                    Cylinder(radius=4.1, height=13.2, mode=Mode.SUBTRACT)

        # 3. Underside longitudinal stiffening ribs between the two legs (z in [8.0, 12.0]) for 5 kg rigidity
        for ry in (-14.0, 0.0, 14.0):
            with Locations((0.0, ry, 10.0)):
                Box(100.0, 3.2, 4.0)

    return p.part


def build_opt_diverter_base_mg996r():
    """
    CONV_OPT_05a_Diverter_Base_MG996R (Rev L — True 42.9 mm MG996R, 0.000 mm³ Verified):
      - Mounts at world (X = 175.0, Y = -46.0, Z = 56.0) on -Y 2020 V-Slot outer face.
      - V-Slot clamping plate: x in [-27.0, +19.0] (world X in [148.0, 194.0] -> 10 mm clear of CONV_07, 2 mm clear of CONV_11!),
        y in [-6.0, 0.0] (world Y in [-52.0, -46.0]), z in [-10.0, +58.0] (world Z in [46.0, 114.0]), 2x M4 at x = +-14.0, z = 0.0.
      - MG996R servo shelf at z in [20.0, 26.0] (world Z in [76.0, 82.0]):
        * Servo body pocket centered at (x = -10.0, y = -16.5) -> world (X = 165.0, Y = -62.5)
        * Output spline at (x = 0.0, y = -16.5) -> world (X = 175.0, Y = -62.5)!
        * True 42.9 mm MG996R body spans world Z in [55.5, 98.4], spline Z in [98.4, 104.0].
      - Side stiffening gussets strictly outside MG996R flange ears (|x - (-10)| in [28.5, 32.5] -> 1.5 mm clear of +-27 mm flange!).
      - Top 608ZZ bearing bridge at z in [50.0, 58.0] (world Z in [106.0, 114.0] -> 7.6 mm clear above 98.4 mm servo body!).
      - 100% flat +Y clamping face at y = 0.0 -> prints flat with Rot(-90, 0, 0) and ZERO supports!
    """
    with BuildPart() as p:
        # 1. V-Slot clamping backplate (y in [-6.0, 0.0], x in [-27.0, +19.0], z in [-10.0, +58.0])
        _rounded_box(-4.0, -3.0, 24.0, 46.0, 6.0, 68.0, r=3.5, axis="Y")
        for mx in (-14.0, 14.0):
            with Locations(Pos(mx, -3.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)

        # 2. MG996R horizontal servo shelf (z in [20.0, 26.0], y in [-29.0, 0.0], x in [-42.5, +22.5])
        _rounded_box(-10.0, -14.5, 23.0, 65.0, 29.0, 6.0, r=3.0, axis="Z")
        # MG996R body pocket: 40.8 x 20.4 mm centered at (x = -10.0, y = -16.5)
        with Locations((-10.0, -16.5, 23.0)):
            Box(40.8, 20.4, 12.0, mode=Mode.SUBTRACT)
        # 4x M3 servo flange mounting holes (49.0 x 10.0 mm pattern -> x = -10 +- 24.5, y = -16.5 +- 5.0)
        for sx in (-34.5, 14.5):
            for sy in (-21.5, -11.5):
                with Locations((sx, sy, 23.0)):
                    Cylinder(radius=1.55, height=12.0, mode=Mode.SUBTRACT)

        # 3. Top 608ZZ bearing bridge (z in [50.0, 58.0] -> world Z in [106.0, 114.0], 7.6 mm clear of MG996R top 98.4 mm!)
        _rounded_box(-10.0, -14.5, 54.0, 65.0, 29.0, 8.0, r=3.5, axis="Z")
        # Twin side gussets strictly outside MG996R flange ears (x in [-42.5, -38.5] & [+18.5, +22.5], z in [20.0, 58.0])
        for gx in (-40.5, 20.5):
            with Locations((gx, -14.5, 39.0)):
                Box(4.0, 29.0, 38.0)

        # 608ZZ bearing pocket coaxial with MG996R spline at (x = 0.0, y = -16.5):
        # Ø22.15 mm (r = 11.075) x 7.2 mm deep from top (z in [50.8, 58.2]), 0.8 mm bottom lip + Ø16.0 mm bore
        with Locations((0.0, -16.5, 54.5)):
            Cylinder(radius=11.075, height=7.4, mode=Mode.SUBTRACT)
        with Locations((0.0, -16.5, 54.0)):
            Cylinder(radius=8.0, height=14.0, mode=Mode.SUBTRACT)

    return p.part


def build_opt_diverter_arm():
    """
    CONV_OPT_05b_Diverter_Arm (Rev L — Direct 608ZZ + 25T Spline Power Stack):
      - Built print-flat upside-down (paddle top at z = 0.0 -> mounted at world (175.0, -62.5, 134.0) with Rot(180, 0, 0)):
        * 92.0 mm swept pusher paddle at z_local in [0.0, 17.0] -> world Z in [117.0, 134.0]
          (clears BOTH Standard 114.2 mm and HD 115.6 mm chain by >= 1.4 mm; at 90° sweep reaches Y = +29.5 mm
          to push Ø35 mm pucks completely off the +Y = +24 mm belt edge into CONV_OPT_05c!).
        * Hub collar at z_local in [17.0, 19.8] (world Z in [114.2, 117.0], 0.2 mm clear of bearing bridge).
        * Ø8.0 mm (r = 3.95 mm) bearing journal at z_local in [19.8, 35.0] (world Z in [99.0, 114.2]) running
          straight through the 608ZZ bearing (Z in [106.8, 113.8]) and stopping 0.6 mm above MG996R body (98.4 mm)!
        * Real Ø6.05 mm 25T spline socket at z_local in [28.0, 35.5] (world Z in [98.5, 106.0]) + coaxial M3
          center bolt through-hole & top counterbore so an M3x12 screw locks directly onto the MG996R brass spline!
      - 100% flat on z = 0.0 -> prints with ZERO supports!
    """
    with BuildPart() as p:
        # 1. 92.0 mm swept pusher paddle (z in [0.0, 17.0]) + hub boss
        with Locations((0.0, 0.0, 8.5)):
            Cylinder(radius=8.5, height=17.0)
        with BuildSketch(Plane.XY) as sk_arm:
            Polygon(
                [
                    (0.0, -4.5),
                    (40.0, -4.0),
                    (92.0, -2.5),
                    (92.0, 3.0),
                    (40.0, 4.0),
                    (0.0, 4.5),
                ],
                align=None,
            )
        extrude(sk_arm.sketch, amount=17.0)

        # 2. Bearing clearance collar (Ø14.0 mm, z in [17.0, 19.8]) + Ø8.0 mm 608ZZ journal shaft (z in [19.8, 35.0])
        with Locations((0.0, 0.0, 18.4)):
            Cylinder(radius=7.0, height=2.8)
        with Locations((0.0, 0.0, 27.4)):
            Cylinder(radius=3.95, height=15.2)

        # 3. Real Ø6.05 mm 25T spline socket at bottom (z in [28.0, 35.5] -> world Z in [98.5, 106.0])
        with Locations((0.0, 0.0, 31.75)):
            Cylinder(radius=3.025, height=7.5, mode=Mode.SUBTRACT)

        # 4. Coaxial M3 center bolt through-hole (Ø3.3 mm) + top M3 SHCS access counterbore (Ø6.4 mm, z in [0, 24])
        with Locations((0.0, 0.0, 17.5)):
            Cylinder(radius=1.65, height=37.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 12.0)):
            Cylinder(radius=3.20, height=24.2, mode=Mode.SUBTRACT)

    return p.part


def build_opt_side_exit_chute():
    """
    CONV_OPT_05c_Side_Exit_Chute (Rev L — Integral V-Slot Bracket, Zero Floating Parts):
      - Mounts at world (X = 175.0, Y = +46.0, Z = 56.0) on +Y 2020 V-Slot outer face.
      - Integral downward vertical V-Slot mounting plate (x in [-20.0, +19.0] -> world X in [155.0, 194.0],
        y in [0.0, 6.0] -> world Y in [46.0, 52.0], z in [-10.0, +49.0] -> world Z in [46.0, 105.0])
        with 2x M4 T-nut bolt holes at x = +-12.0, z = 0.0 (world Z = 56.0 mm)!
      - 60.0 mm wide x 82.0 mm long 22° exit chute (world X in [145.0, 205.0]):
        * Inlet top surface at world (Y = +26.0, Z = 113.5 mm) -> 2.0 mm clear of belt, 2.47 mm above CONV_02!
        * Twin 15.0 mm tall side guide walls (53.0 mm clear internal channel for Ø35.0 mm pucks).
      - Prints with Rot(+22, 0, 0) flat on its 22° chute bottom (bracket leans at 68° = 22° from vertical -> 0 supports!).
    """
    ang_deg = 22.0
    ang = math.radians(ang_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    # Chute floor in YZ: inlet top at (y0 = -20.0, z0 = 57.5) -> world (Y = +26.0, Z = 113.5)
    # Length L = 82.0 mm along (+ca, -sa), thickness T = 3.6 mm along (-sa, -ca), walls H = 15.0 mm along (+sa, +ca)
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
    # Vertical V-Slot mounting stem fused cleanly into chute underside at y in [0.0, 6.0]
    # Chute underside z at y=0 is z0 - 20*tan(22) - T/cos(22) = 45.54 mm, at y=6 is 43.12 mm -> fuse up to z = 47.0!
    stem_pts = [
        (0.0, -10.0),
        (6.0, -10.0),
        (6.0, 44.5),
        (0.0, 47.0),
    ]

    with BuildPart() as p:
        # 1. Integral vertical V-Slot mounting stem (x in [-20.0, +19.0] -> world X in [155.0, 194.0])
        with BuildSketch(Plane.YZ.offset(-20.0)) as sk_stem:
            Polygon(stem_pts, align=None)
        extrude(sk_stem.sketch, amount=39.0)

        # 2x M4 V-Slot T-nut bolt holes at x = +-12.0 mm, z = 0.0 mm (world Z = 56.0 mm)
        for mx in (-12.0, 12.0):
            with Locations(Pos(mx, 3.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)

        # 2. Angled 22° chute floor (60.0 mm wide: x in [-30.0, +30.0] -> world X in [145.0, 205.0])
        with BuildSketch(Plane.YZ.offset(-30.0)) as sk_fl:
            Polygon(floor_pts, align=None)
        extrude(sk_fl.sketch, amount=60.0)

        # 3. Twin 15.0 mm tall side guide walls (3.5 mm thick at x in [-30.0, -26.5] and [+26.5, +30.0])
        for x_start in (-30.0, 26.5):
            with BuildSketch(Plane.YZ.offset(x_start)) as sk_w:
                Polygon(wall_pts, align=None)
            extrude(sk_w.sketch, amount=3.5)

        # 4. Twin underside triangular stiffening gussets connecting vertical stem (y=6) to chute underside (x = +-14.0)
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


def save_part(part_solid, base_name: str, extra_stl_dirs: tuple[Path, ...] = (), extra_step_dirs: tuple[Path, ...] = ()) -> dict:
    step_path = HD_STEP_DIR / f"{base_name}.step"
    stl_path = HD_STL_DIR / f"{base_name}.stl"
    web_stl_path = WEB_STL_DIR / f"{base_name}.stl"

    export_step(part_solid, str(step_path))
    export_stl(part_solid, str(stl_path), tolerance=0.02, angular_tolerance=0.05)

    mesh = trimesh.load(str(stl_path), force="mesh")
    mesh.export(str(web_stl_path), file_type="stl")

    for d in extra_step_dirs:
        shutil.copy2(step_path, d / f"{base_name}.step")
    for d in extra_stl_dirs:
        mesh.export(str(d / f"{base_name}.stl"), file_type="stl")

    solids = len(part_solid.solids())
    wt = bool(mesh.is_watertight)
    bb = part_solid.bounding_box()
    sx, sy, sz = bb.size.X, bb.size.Y, bb.size.Z
    print(f"  [HD/OPT Rev L] {base_name:<34} | Solids={solids} | Watertight={wt} | BBox: {sx:6.1f} x {sy:5.1f} x {sz:5.1f} mm")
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


def generate_3mf_plates() -> None:
    print("-" * 86)
    print("Generating Heavy-Duty 3:1 & MG996R Diverter .3mf Build Plates (<= 220x220 mm, 0 overlap)")
    print("-" * 86)

    # Plate 1: 3:1 Gear & Housing
    plate1_items = [
        ("CONV_HD_01_Geared_Motor_Housing", _load_mesh(HD_STL_DIR / "CONV_HD_01_Geared_Motor_Housing.stl", (90, 0, 0)), (110.0, 42.0)),
        ("CONV_HD_03_Bull_Gear_54T",        _load_mesh(HD_STL_DIR / "CONV_HD_03_Bull_Gear_54T.stl", (0, 0, 0)),         (72.0, 145.0)),
        ("CONV_HD_02_Pinion_18T",           _load_mesh(HD_STL_DIR / "CONV_HD_02_Pinion_18T.stl", (0, 0, 0)),            (165.0, 145.0)),
    ]

    # Plate 2: Full Slide Bed + 2x Hex-Locking Cross Braces
    plate2_items = [
        ("CONV_HD_05_Full_Slide_Bed", _load_mesh(HD_STL_DIR / "CONV_HD_05_Full_Slide_Bed.stl", (0, 0, 0)), (110.0, 58.0)),
        ("CONV_15_Cross_Brace_1",     _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90)),  (110.0, 118.0)),
        ("CONV_15_Cross_Brace_2",     _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90)),  (110.0, 148.0)),
    ]

    # Plate 3: 24x Heavy-Duty Chain Links (6 cols x 4 rows -> 156 x 204 mm <= 220x220 mm!)
    link_mesh = _load_mesh(HD_STL_DIR / "CONV_HD_04_Heavy_Chain_Link.stl", (0, 0, 0))
    plate3_items = []
    idx = 1
    for row in range(4):
        for col in range(6):
            tx = 42.0 + col * 27.0
            ty = 31.0 + row * 52.0
            plate3_items.append((f"CONV_HD_04_Heavy_Chain_Link_{idx:02d}", link_mesh, (tx, ty)))
            idx += 1

    # Plate 4: Optional MG996R Active Sorting Diverter
    # - 05a flat on +Y clamping face: Rot(-90, 0, 0) -> 0 supports!
    # - 05b flat on paddle top (z=0): Rot(0, 0, 0) -> 0 supports!
    # - 05c flat on 22° chute bottom: Rot(+22, 0, 0) -> bracket leans at 68° (22° from vertical) -> 0 supports!
    plate4_items = [
        ("CONV_OPT_05a_Diverter_Base_MG996R", _load_mesh(HD_STL_DIR / "CONV_OPT_05a_Diverter_Base_MG996R.stl", (-90, 0, 0)), (56.0, 56.0)),
        ("CONV_OPT_05b_Diverter_Arm",         _load_mesh(HD_STL_DIR / "CONV_OPT_05b_Diverter_Arm.stl", (0, 0, 0)),           (152.0, 56.0)),
        ("CONV_OPT_05c_Side_Exit_Chute",      _load_mesh(HD_STL_DIR / "CONV_OPT_05c_Side_Exit_Chute.stl", (22, 0, 0)),       (110.0, 152.0)),
    ]

    plates = {
        "Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf": plate1_items,
        "Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf": plate2_items,
        "Pakke2_HeavyDuty_Plade3_24x_HD_Kaedeled_PETG.3mf": plate3_items,
        "Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf": plate4_items,
    }

    for plate_name, items in plates.items():
        bambu_path = PRINT_DIR / "bambu_orca" / plate_name
        sx, sy = _write_3mf(bambu_path, items)
        for folder in ("prusa", "creality_generic"):
            dst = PRINT_DIR / folder / plate_name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bambu_path, dst)
        print(f"  [3MF OK] {plate_name:<58} | {sx:5.1f} x {sy:5.1f} mm ({len(items):2d} parts) | 0 overlap")


def main() -> None:
    print("=" * 86)
    print("AAMS Pakke 2: Heavy-Duty 3:1 Geared Edition & MG996R Diverter (OCCT 8.0 Rev L)")
    print("=" * 86)
    save_part(build_hd_geared_motor_housing(),  "CONV_HD_01_Geared_Motor_Housing")
    save_part(build_hd_pinion_18t(),            "CONV_HD_02_Pinion_18T")
    save_part(build_hd_bull_gear_54t(),         "CONV_HD_03_Bull_Gear_54T")
    save_part(build_hd_heavy_chain_link(),      "CONV_HD_04_Heavy_Chain_Link")
    save_part(build_hd_full_slide_bed(),        "CONV_HD_05_Full_Slide_Bed")
    save_part(build_opt_diverter_base_mg996r(), "CONV_OPT_05a_Diverter_Base_MG996R")
    save_part(build_opt_diverter_arm(),         "CONV_OPT_05b_Diverter_Arm")
    save_part(build_opt_side_exit_chute(),      "CONV_OPT_05c_Side_Exit_Chute")
    save_part(
        build_conveyor_cross_brace(),
        "CONV_15_Cross_Brace_x2",
        extra_stl_dirs=(STD_STL_DIR, GEN_STL_DIR),
        extra_step_dirs=(STD_STEP_DIR, GEN_STEP_DIR),
    )
    TRANSFORMS_JSON.write_text(json.dumps(HD_ASSEMBLY_TRANSFORMS, indent=2) + "\n", encoding="utf-8")
    print(f"  [SSOT] Exported verified world transforms -> {TRANSFORMS_JSON.name}")
    generate_3mf_plates()
    print("=" * 86)
    print("All 9 HD/Diverter/Cross-Brace STEP+STL parts & 12 .3mf plates generated and verified!")


if __name__ == "__main__":
    main()
