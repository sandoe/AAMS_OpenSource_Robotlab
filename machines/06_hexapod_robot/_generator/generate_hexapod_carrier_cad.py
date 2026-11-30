#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6: Carrier 3:1 v2 Geared Heavy Hexapod (18x MG996R + 3:1 PETG Gears)
100% Ren OpenCASCADE B-Rep (build123d) CAD-Generator — 8+1 Vandtaette Dele
==============================================================================
Genererer single-solid (Solids=1), vandtaette (trimesh.is_watertight=True),
zero-support 3D-printbare .step og binaere .stl filer + 5x .3mf byggeplader
(i 3 printermapper = 15 .3mf filer, alle strengt inden for 220 x 220 mm):

  1. HEX_CARRIER_01_Chassis_Arc_120deg_x3       (PETG, print x3 -> Ø344 mm aaben centerring)
  2. HEX_CARRIER_02_Belly_Adapter_Delta_6DOF    (PETG, Ø212 mm Stewart R=98.5 M5 + 6-DOF MB2/MB3 M3)
  3. HEX_CARRIER_03_Geared_Coxa_Box_x6          (PETG, L_COXA=52 mm, 2x 608ZZ, C=42 mm)
  4. HEX_CARRIER_04_Gear_14T_Pinion_x6          (PETG, m=1.5, Z1=14T, pitch Ø21 mm)
  5. HEX_CARRIER_05_Geared_Femur_42T_x6         (PETG, L_FEMUR=115 mm, 42T 140° sector)
  6. HEX_CARRIER_06a_Tibia_Upper_x6             (PETG, oevre halvdel m. 20 mm lap-joint, 2x M4)
  7. HEX_CARRIER_06b_Tibia_Lower_x6             (PETG, nedre halvdel m. 20 mm lap-joint, 2x M4)
  8. HEX_CARRIER_07_Delta_Drop_Standoff_x3      (PETG, H=48 mm, Ø22 mm flanger, Ø5.4 mm M5 boring)
  +  HEX_CARRIER_06_Tall_Tibia_275mm_x6         (Samlet single-solid L=275 mm til web/Blender!)

Eksportstier:
  - machines/06_hexapod_robot/03_cad_and_drawings/carrier_3to1/step/
  - machines/06_hexapod_robot/03_cad_and_drawings/carrier_3to1/stl/
  - web/public/models/hexapod/
  - machines/06_hexapod_robot/02_print_files/{bambu_orca,prusa,creality_generic}/ (15 .3mf)

LOKALE KOORDINATKONVENTIONER (synkroniseret med Blender & Three.js):
  - 01_Chassis_Arc_120deg_x3 : Ringcentrum i (0,0,0), Z = 0..14.0 mm, vinkel 0..120 deg.
                               R_inner = 132.0 mm, R_pivot = 158.0 mm, R_outer = 172.0 mm.
                               2x Coxa-pivoter ved 30° & 90°, R_PIVOT = 158.0 mm.
                               Indadgaaende monteringsflig ved 60° m. M5 Delta drop-standoff
                               ved R = 125.0 mm og M5 Belly-Adapter hul ved R = 98.5 mm.
                               3 kopier roteret 0°/120°/240° -> Ø344 mm ring (Z_CHASSIS = 330 mm).
  - 02_Belly_Adapter         : Centrum i (0,0,0), Z = 0..12.0 mm, ren Ø212 mm perimeter-ring.
                               6x M5 Stewart (STEW_01) huller ved R=98.5 mm (-29,29,91,149,211,269°).
                               3x M5 Chassis Arc boltehuller ved R=98.5 mm (60, 180, 300°).
                               10x M3 Pakke 1 6-DOF MB2/MB3 bosser + 4x M4 ved (±24, ±24) mm.
  - 03_Geared_Coxa_Box_x6    : Vertikal Coxa-pivot langs Z i (0, 0, 0).
                               Horisontal gearet Femur-pivot langs Y i (+52.0, 0, 0).
                               Pinion MG996R aksel langs Y i (+27.0, 0, +33.75) (C = 42.0 mm).
  - 04_Gear_14T_Pinion_x6    : Tandhjulsakse langs Z i (0, 0, 0), Z = 0..10.0 mm.
  - 05_Geared_Femur_42T_x6   : Femur-pivot (Ø8 mm) langs Y i (0, 0, 0).
                               42T 140° sektor-tandhjul centreret mod pinion (126.5°).
                               Knae/Tibia-pivot langs Y i (+115.0, 0, 0), Y = -5.0..+5.0 mm.
  - 06a/06b & 06_Tall_Tibia  : Knae-pivot langs Y i (0, 0, 0), fodspids i (0, 0, -275.0),
                               Y = -7.0..+7.0 mm. 20 mm lap-joint i Z = -125..-145 mm (2x M4).
  - 07_Delta_Drop_Standoff   : Akse langs Z i (0, 0, 0), Z = 0..48.0 mm, Ø22 mm flanger,
                               Ø5.4 mm M5 boring -> Z_DELTA_TOP = 282 mm (48 mm frihoejde!).
"""

from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import build123d as bd
import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent

STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "carrier_3to1" / "step"
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "carrier_3to1" / "stl"
WEB_STL_DIR = REPO_ROOT / "web" / "public" / "models" / "hexapod"
PRINT_DIR = ROOT_DIR / "02_print_files"

# ==============================================================================
# KINEMATIC & GEAR PARAMETERS (SINGLE SOURCE OF TRUTH — CARRIER 3:1 v2)
# ==============================================================================
R_INNER = 132.0
R_PIVOT = 158.0
R_OUTER = 172.0
RING_H = 14.0

R_DELTA_M5 = 125.0
R_STEWART_M5 = 98.5
STEWART_ANGLES_DEG = (-29.0, 29.0, 91.0, 149.0, 211.0, 269.0)
DELTA_STANDOFF_H = 48.0

L_COXA = 52.0
L_FEMUR = 115.0
L_TIBIA = 275.0  # 2-piece bolted PETG tibia -> Z_CHASSIS = 330 mm!
LAP_Z_TOP = -125.0
LAP_Z_BOT = -145.0
LAP_BOLT_ZS = (-130.0, -140.0)

GEAR_MOD = 1.5
Z_PINION = 14
Z_SECTOR = 42
GEAR_C = GEAR_MOD * (Z_PINION + Z_SECTOR) * 0.5  # 42.0 mm exact
GEAR_FACE_W = 10.0
PRESSURE_ANG_DEG = 20.0
BACKLASH_MM = 0.24  # 0.12 mm per flank for crisp PETG print meshing

# Pinion shaft position in Coxa Box local frame (distance to (52, 0, 0) = 42.000 mm)
PINION_DX = -25.0
PINION_DZ = math.sqrt(GEAR_C**2 - PINION_DX**2)  # 33.749074 mm
PINION_X = L_COXA + PINION_DX  # 27.0 mm
PINION_Z = PINION_DZ  # 33.749 mm
SECTOR_CENTER_DEG = math.degrees(math.atan2(PINION_DZ, PINION_DX))  # 126.529 deg

# MG996R standard servo dimensions (matched to HEAVY_SPEC)
SERVO_L = 40.7
SERVO_W = 20.4
SERVO_HOLE_SPAN = 48.0
SERVO_HOLE_Y_SPAN = 10.0
SERVO_SCREW_D = 3.2
SERVO_SHAFT_OFF = 10.0

# 608ZZ bearing seat
BEARING_608_OD = 22.15
BEARING_608_W = 7.0
BEARING_608_BORE_CLR = 12.0


# ==============================================================================
# INVOLUTE GEAR PROFILE HELPERS
# ==============================================================================
def _involute_tooth_flank_points(
    z_teeth: int,
    module: float,
    pressure_deg: float = PRESSURE_ANG_DEG,
    backlash: float = BACKLASH_MM,
    n_inv: int = 5,
) -> tuple[list[tuple[float, float]], float, float]:
    """Returns right-flank (r, theta_rad) points from root to tip for one tooth centered at theta=0."""
    alpha = math.radians(pressure_deg)
    rp = 0.5 * module * z_teeth
    rb = rp * math.cos(alpha)
    ra = rp + 0.95 * module
    rf = rp - 1.25 * module

    inv_p = math.tan(alpha) - alpha
    half_tooth_p = (math.pi / (2.0 * z_teeth)) - (backlash / (2.0 * rp))
    half_tooth_b = half_tooth_p + inv_p

    flank: list[tuple[float, float]] = []
    if rf < rb:
        flank.append((rf, half_tooth_b + 0.015))
        r_start = rb
    else:
        r_start = rf

    for i in range(n_inv + 1):
        r = r_start + (ra - r_start) * (i / n_inv)
        if r <= rb:
            inv_r = 0.0
        else:
            phi = math.acos(min(1.0, rb / r))
            inv_r = math.tan(phi) - phi
        theta = max(0.002, half_tooth_b - inv_r)
        flank.append((r, theta))

    return flank, rf, ra


def _build_full_gear_polygon(z_teeth: int, module: float) -> list[tuple[float, float]]:
    flank, rf, _ = _involute_tooth_flank_points(z_teeth, module)
    pitch_ang = 2.0 * math.pi / z_teeth
    pts: list[tuple[float, float]] = []
    for k in range(z_teeth):
        c = k * pitch_ang
        root_ang = c - 0.5 * pitch_ang
        pts.append((rf * math.cos(root_ang), rf * math.sin(root_ang)))
        for r, th in flank:
            a = c - th
            pts.append((r * math.cos(a), r * math.sin(a)))
        for r, th in reversed(flank):
            a = c + th
            pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def _build_sector_gear_polygon(
    z_teeth: int,
    module: float,
    center_deg: float,
    arc_deg: float,
    inner_r: float = 16.0,
) -> list[tuple[float, float]]:
    """Builds a closed 2D polygon for an involute sector gear centered at center_deg spanning arc_deg."""
    flank, rf, _ = _involute_tooth_flank_points(z_teeth, module)
    pitch_ang = 2.0 * math.pi / z_teeth
    center_rad = math.radians(center_deg)
    half_arc = math.radians(arc_deg * 0.5)

    n_teeth_sector = max(3, int(math.floor((2.0 * half_arc) / pitch_ang)))
    start_idx = -(n_teeth_sector - 1) * 0.5

    pts: list[tuple[float, float]] = []
    first_ang = center_rad + (start_idx - 0.5) * pitch_ang
    last_ang = center_rad + (start_idx + n_teeth_sector - 0.5) * pitch_ang

    for i in range(n_teeth_sector):
        c = center_rad + (start_idx + i) * pitch_ang
        root_ang = c - 0.5 * pitch_ang
        pts.append((rf * math.cos(root_ang), rf * math.sin(root_ang)))
        for r, th in flank:
            a = c - th
            pts.append((r * math.cos(a), r * math.sin(a)))
        for r, th in reversed(flank):
            a = c + th
            pts.append((r * math.cos(a), r * math.sin(a)))
    pts.append((rf * math.cos(last_ang), rf * math.sin(last_ang)))

    n_inner = 16
    for i in range(n_inner + 1):
        a = last_ang + (first_ang - last_ang) * (i / n_inner)
        pts.append((inner_r * math.cos(a), inner_r * math.sin(a)))

    return pts


def _arc_polygon(r_in: float, r_out: float, a0_deg: float, a1_deg: float, n: int = 48) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(n + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * (i / n))
        pts.append((r_out * math.cos(a), r_out * math.sin(a)))
    for i in range(n, -1, -1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * (i / n))
        pts.append((r_in * math.cos(a), r_in * math.sin(a)))
    return pts


# ==============================================================================
# PART 1: HEX_CARRIER_01_Chassis_Arc_120deg_x3 (v2: R_inner=132, R_outer=172, R_pivot=158)
# ==============================================================================
def build_chassis_arc_120deg() -> bd.Part:
    """
    120° structural open-center chassis arc segment (print x3 -> Ø344 mm ring, Ø264 mm open center!).
    Center at (0,0,0), spans 0°..120°, Z = 0..14.0 mm.
    - R_inner = 132.0 mm, R_pivot = 158.0 mm, R_outer = 172.0 mm.
    - Rotated -15° on bed: 216.5 x 216.5 mm (<= 218 x 218 mm!).
    - 2x tangential MG996R Coxa pockets at 30° & 90°, R_PIVOT = 158.0 mm.
    - Inward mounting tab at 60° carrying:
        * 1x M5 Delta Drop-Standoff hole at (R = 125.0 mm, 60°) with Ø24 mm landing pad.
        * 1x M5 Belly-Adapter tie-down hole at (R = 98.5 mm, 60°) for Ø212 mm Stewart/6-DOF plate.
    - 2x inward M4 joinery flange ears at 0° & 120° seam faces (R = 116..134 mm).
    """
    a60 = math.radians(60.0)
    c60, s60 = math.cos(a60), math.sin(a60)

    with bd.BuildPart() as bp:
        # 1. Main 120° structural arc ring (R_INNER=132..R_OUTER=172, Z=0..14 mm)
        with bd.BuildSketch(bd.Plane.XY):
            bd.Polygon(*_arc_polygon(R_INNER, R_OUTER, 0.0, 120.0, n=84))
            # Inward M4 joinery ears at 0° (0..5.5°) and 120° (114.5..120°), R = 116..135 mm
            bd.Polygon(*_arc_polygon(116.0, 135.0, 0.0, 5.5, n=10))
            bd.Polygon(*_arc_polygon(116.0, 135.0, 114.5, 120.0, n=10))
            # Inward Delta / Belly-Adapter mounting tab along 60° (from R = 98.5 to R = 136 mm)
            tab_local = [
                (98.5, -8.0),
                (118.0, -12.0),
                (136.0, -14.0),
                (136.0, +14.0),
                (118.0, +12.0),
                (98.5, +8.0),
            ]
            tab_world = [(x * c60 - y * s60, x * s60 + y * c60) for x, y in tab_local]
            bd.Polygon(*tab_world)
            # Rounded landing bosses at R=125 mm (Ø24 mm for HEX_CARRIER_07 flange) & R=98.5 mm (Ø16 mm)
            with bd.Locations((R_DELTA_M5 * c60, R_DELTA_M5 * s60)):
                bd.Circle(12.0)
            with bd.Locations((R_STEWART_M5 * c60, R_STEWART_M5 * s60)):
                bd.Circle(8.0)
        bd.extrude(amount=RING_H)

        # 2. Subtract 2x tangential MG996R Coxa servo pockets + 4x M3 mounting holes each
        for leg_deg, tang_sign in ((30.0, +1.0), (90.0, -1.0)):
            rad = math.radians(leg_deg)
            rx, ry = math.cos(rad), math.sin(rad)
            tx, ty = -math.sin(rad), math.cos(rad)
            cx = R_PIVOT * rx + tang_sign * SERVO_SHAFT_OFF * tx
            cy = R_PIVOT * ry + tang_sign * SERVO_SHAFT_OFF * ty
            rot_deg = leg_deg + 90.0

            with bd.BuildSketch(bd.Plane.XY.offset(RING_H + 1.0)):
                with bd.Locations(bd.Location((cx, cy), rot_deg)):
                    bd.Rectangle(SERVO_L, SERVO_W)
                    for sx in (-SERVO_HOLE_SPAN * 0.5, SERVO_HOLE_SPAN * 0.5):
                        for sy in (-SERVO_HOLE_Y_SPAN * 0.5, SERVO_HOLE_Y_SPAN * 0.5):
                            with bd.Locations((sx, sy)):
                                bd.Circle(SERVO_SCREW_D * 0.5)
            bd.extrude(amount=-(RING_H + 2.0), mode=bd.Mode.SUBTRACT)

        # 3. Subtract Delta Drop-Standoff M5, Belly Adapter M5, cable slots & vertical seam holes
        with bd.BuildSketch(bd.Plane.XY.offset(RING_H + 1.0)):
            # 1x M5 Delta drop-standoff hole at (R = 125.0 mm, 60°)
            with bd.Locations((R_DELTA_M5 * c60, R_DELTA_M5 * s60)):
                bd.Circle(5.4 * 0.5)
            # 1x M5 Belly-Adapter tie-down hole at (R = 98.5 mm, 60°)
            with bd.Locations((R_STEWART_M5 * c60, R_STEWART_M5 * s60)):
                bd.Circle(5.4 * 0.5)
            # Weight-reduction & cable-routing slots at 12° and 108° (R = 152 mm)
            for slot_ang in (12.0, 108.0):
                ar = math.radians(slot_ang)
                with bd.Locations(bd.Location((152.0 * math.cos(ar), 152.0 * math.sin(ar)), slot_ang)):
                    bd.SlotOverall(20.0, 9.0)
            # Secondary vertical M4 strap-plate holes near both seams (R = 152 mm, 4° and 116°)
            for d_ang in (4.0, 116.0):
                ar = math.radians(d_ang)
                with bd.Locations((152.0 * math.cos(ar), 152.0 * math.sin(ar))):
                    bd.Circle(4.4 * 0.5)
        bd.extrude(amount=-(RING_H + 2.0), mode=bd.Mode.SUBTRACT)

        # 4. Horizontal M4 joinery bolt holes through the 0° and 120° inward seam ears (R = 124 mm)
        with bd.BuildSketch(bd.Plane.XZ.offset(-2.0)):
            with bd.Locations((124.0, RING_H * 0.5)):
                bd.Circle(4.4 * 0.5)
        bd.extrude(amount=24.0, mode=bd.Mode.SUBTRACT)

        seam120_plane = bd.Plane(
            origin=(124.0 * math.cos(math.radians(120.0)), 124.0 * math.sin(math.radians(120.0)), RING_H * 0.5),
            x_dir=(math.cos(math.radians(120.0)), math.sin(math.radians(120.0)), 0.0),
            z_dir=(math.sin(math.radians(120.0)), -math.cos(math.radians(120.0)), 0.0),
        )
        with bd.BuildSketch(seam120_plane.offset(-2.0)):
            bd.Circle(4.4 * 0.5)
        bd.extrude(amount=24.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 2: HEX_CARRIER_02_Belly_Adapter_Delta_6DOF (v2: Ø212 mm Stewart + 6-DOF MB2/MB3)
# ==============================================================================
def build_belly_adapter() -> bd.Part:
    """
    Universal Payload Belly Adapter Plate (clean Ø212.0 mm perimeter ring, Z = 0..12.0 mm).
    Exact bed footprint: 212.0 x 212.0 mm (<= 218 x 218 mm at any rotation!).
    - 6x M5 Stewart Platform (STEW_01) holes at exact R = 98.5 mm (-29°, 29°, 91°, 149°, 211°, 269°).
    - 3x M5 Chassis Arc tie-down holes at exact R = 98.5 mm (60°, 180°, 300°) -> bolts to HEX_CARRIER_01 tabs.
    - 10x M3 Pakke 1 6-DOF MB2/MB3 raised bosses (Z = 0..12.0 mm) + 4x M4 universal holes at (±24, ±24) mm.
    - Central Ø36 mm umbilical cable pass-through port.
    """
    base_t = 8.0
    rib_h = 4.0
    r_outer = 106.0  # Exact Ø212.0 mm perimeter ring!
    r_ring_in = 88.0
    r_hub = 50.0

    # Exact Pakke 1 6-DOF MB2 (6x) & MB3 (4x) M3 mounting coordinates relative to MB1 center (-151.5, -182.5)
    mb2_m3 = [
        (-19.5, -33.0), (+29.5, -33.0), (+65.5, -33.0),
        (-19.5, +33.0), (+29.5, +33.0), (+65.5, +33.0),
    ]
    mb3_m3 = [
        (-76.5, -15.5), (-76.5, +15.5),
        (-30.5, -31.5), (-30.5, +31.5),
    ]
    all_6dof_m3 = mb2_m3 + mb3_m3

    with bd.BuildPart() as bp:
        # 1. Base plate (Z = 0..8.0 mm): Ø212 mm perimeter ring + 3 spokes + central hub + 6-DOF rails
        with bd.BuildSketch(bd.Plane.XY):
            # Outer Ø212 mm perimeter ring (R = 88..106 mm)
            bd.Circle(r_outer)
            bd.Circle(r_ring_in, mode=bd.Mode.SUBTRACT)
        bd.extrude(amount=base_t)

        with bd.BuildSketch(bd.Plane.XY):
            # Central circular hub (R = 50 mm)
            bd.Circle(r_hub)
            # 3x structural radial spokes connecting hub to Ø212 perimeter ring at 60°, 180°, 300°
            for arm_deg in (60.0, 180.0, 300.0):
                ar = math.radians(arm_deg)
                cx, cy = 68.0 * math.cos(ar), 68.0 * math.sin(ar)
                with bd.Locations(bd.Location((cx, cy), arm_deg)):
                    bd.Rectangle(56.0, 22.0)
            # Longitudinal 6-DOF MB2/MB3 support rails connecting hub to outer ring
            with bd.Locations((+22.0, -33.0)):
                bd.Rectangle(124.0, 15.0)
            with bd.Locations((+22.0, +33.0)):
                bd.Rectangle(124.0, 15.0)
            with bd.Locations((-76.5, 0.0)):
                bd.Rectangle(22.0, 48.0)
            # Local pads around each MB2/MB3 boss
            for mx, my in all_6dof_m3:
                with bd.Locations((mx, my)):
                    bd.Circle(5.5)
        bd.extrude(amount=base_t)

        # 2. Raised stiffening ribs + 10x MB2/MB3 M3 bosses (Z = 8.0..12.0 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(base_t)):
            # Inner stiffening ring on perimeter rim (R = 88..92.5 mm, clear of M5 washers at R=98.5!)
            bd.Circle(92.5)
            bd.Circle(r_ring_in, mode=bd.Mode.SUBTRACT)
        bd.extrude(amount=rib_h)

        with bd.BuildSketch(bd.Plane.XY.offset(base_t)):
            # Central hub stiffening ring (R = 39..46 mm)
            bd.Circle(46.0)
            bd.Circle(39.0, mode=bd.Mode.SUBTRACT)
            # 10x raised Ø8.0 mm M3 bosses for Pakke 1 6-DOF MB2 & MB3
            for mx, my in all_6dof_m3:
                with bd.Locations((mx, my)):
                    bd.Circle(4.0)
            # Radial rib spines along 60°, 180°, 300° (R = 46..90 mm)
            for arm_deg in (60.0, 180.0, 300.0):
                ar = math.radians(arm_deg)
                cx, cy = 68.0 * math.cos(ar), 68.0 * math.sin(ar)
                with bd.Locations(bd.Location((cx, cy), arm_deg)):
                    bd.Rectangle(46.0, 5.0)
        bd.extrude(amount=rib_h)

        # 3. Subtract all mounting holes & central Ø36 mm umbilical cable port
        with bd.BuildSketch(bd.Plane.XY.offset(base_t + rib_h + 1.0)):
            # Central Ø36 mm cable port
            bd.Circle(18.0)
            # 4x M4 universal center mounting holes at (±24.0, ±24.0) mm
            for sx in (-24.0, 24.0):
                for sy in (-24.0, 24.0):
                    with bd.Locations((sx, sy)):
                        bd.Circle(4.4 * 0.5)
            # 10x M3 Pakke 1 6-DOF MB2/MB3 through-holes
            for mx, my in all_6dof_m3:
                with bd.Locations((mx, my)):
                    bd.Circle(3.2 * 0.5)
            # 6x M5 Stewart Platform (STEW_01) holes at exact R = 98.5 mm
            for ang in STEWART_ANGLES_DEG:
                ar = math.radians(ang)
                with bd.Locations((R_STEWART_M5 * math.cos(ar), R_STEWART_M5 * math.sin(ar))):
                    bd.Circle(5.4 * 0.5)
            # 3x M5 Chassis Arc tie-down holes at exact R = 98.5 mm (60°, 180°, 300°)
            for ang in (60.0, 180.0, 300.0):
                ar = math.radians(ang)
                with bd.Locations((R_STEWART_M5 * math.cos(ar), R_STEWART_M5 * math.sin(ar))):
                    bd.Circle(5.4 * 0.5)
        bd.extrude(amount=-(base_t + rib_h + 2.0), mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 3: HEX_CARRIER_03_Geared_Coxa_Box_x6 (Proven C=42.000 mm, L_COXA=52 mm)
# ==============================================================================
def build_geared_coxa_box() -> bd.Part:
    half_gap = 7.2
    cheek_t = 9.0
    half_y = half_gap + cheek_t  # 16.2 mm

    ps_cx = PINION_X + SERVO_SHAFT_OFF  # 37.0 mm
    ps_cz = PINION_Z  # 33.749 mm

    with bd.BuildPart() as bp:
        rear_plane = bd.Plane.XZ.offset(half_gap)
        with bd.BuildSketch(rear_plane):
            with bd.Locations((0.0, 0.0)):
                bd.Circle(13.0)
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(14.8)
            with bd.Locations((26.0, 0.0)):
                bd.Rectangle(52.0, 26.0)
            with bd.Locations((ps_cx, ps_cz)):
                bd.RectangleRounded(SERVO_L + 13.0, SERVO_W + 9.0, radius=4.0)
            bd.Polygon(
                (-8.0, 8.0),
                (14.0, 38.0),
                (61.0, 38.0),
                (63.0, 6.0),
                (52.0, -12.0),
                (0.0, -12.0),
            )
        bd.extrude(amount=cheek_t)

        front_plane = bd.Plane.XZ.offset(-half_gap)
        with bd.BuildSketch(front_plane):
            with bd.Locations((0.0, 0.0)):
                bd.Circle(13.0)
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(14.8)
            with bd.Locations((26.0, 0.0)):
                bd.Rectangle(52.0, 26.0)
        bd.extrude(amount=-cheek_t)

        with bd.BuildSketch(bd.Plane.XY.offset(-13.0)):
            with bd.Locations((0.0, 0.0)):
                bd.Circle(13.0)
            with bd.Locations((7.0, 0.0)):
                bd.Rectangle(14.0, 2.0 * half_y)
        bd.extrude(amount=26.0)

        with bd.BuildSketch(bd.Plane.XY.offset(15.0)):
            bd.Circle(3.3 * 0.5)
        bd.extrude(amount=-30.0, mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XY.offset(-13.1)):
            bd.Circle(6.3 * 0.5)
            bd.Rectangle(20.4, 6.4)
        bd.extrude(amount=4.2, mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XZ.offset(-(half_y + 1.0))):
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(BEARING_608_BORE_CLR * 0.5)
        bd.extrude(amount=2.0 * half_y + 2.0, mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XZ.offset(half_y + 0.2)):
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=-(BEARING_608_W + 0.2), mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XZ.offset(-(half_y + 0.2))):
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=(BEARING_608_W + 0.2), mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XZ.offset(half_gap - 0.5)):
            with bd.Locations((ps_cx, ps_cz)):
                bd.Rectangle(SERVO_L, SERVO_W)
                for sx in (-SERVO_HOLE_SPAN * 0.5, SERVO_HOLE_SPAN * 0.5):
                    for sz in (-SERVO_HOLE_Y_SPAN * 0.5, SERVO_HOLE_Y_SPAN * 0.5):
                        with bd.Locations((sx, sz)):
                            bd.Circle(SERVO_SCREW_D * 0.5)
        bd.extrude(amount=cheek_t + 1.5, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 4: HEX_CARRIER_04_Gear_14T_Pinion_x6 (Proven m=1.5, 14T)
# ==============================================================================
def build_gear_14t_pinion() -> bd.Part:
    pts = _build_full_gear_polygon(Z_PINION, GEAR_MOD)
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY):
            bd.Polygon(*pts)
        bd.extrude(amount=GEAR_FACE_W)

        with bd.BuildSketch(bd.Plane.XY.offset(GEAR_FACE_W + 1.0)):
            bd.Circle(3.3 * 0.5)
        bd.extrude(amount=-(GEAR_FACE_W + 2.0), mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XY.offset(-0.2)):
            bd.Circle(6.3 * 0.5)
            bd.Rectangle(14.5, 5.2)
        bd.extrude(amount=3.8, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 5: HEX_CARRIER_05_Geared_Femur_42T_x6 (Proven m=1.5, 42T, L_FEMUR=115 mm)
# ==============================================================================
def build_geared_femur_42t() -> bd.Part:
    sector_pts = _build_sector_gear_polygon(
        Z_SECTOR, GEAR_MOD, center_deg=SECTOR_CENTER_DEG, arc_deg=140.0, inner_r=11.0
    )
    knee_body_cx = L_FEMUR - SERVO_SHAFT_OFF  # 105.0 mm

    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XZ):
            bd.Polygon(*sector_pts)
            bd.Circle(13.2)
            with bd.Locations((64.75, 0.0)):
                bd.RectangleRounded(129.5, 26.4, radius=4.0)
            bd.Polygon((0.0, 26.0), (24.0, 24.0), (48.0, 12.0), (0.0, 10.0))
        bd.extrude(amount=GEAR_FACE_W * 0.5, both=True)

        with bd.BuildSketch(bd.Plane.XZ.offset(-(GEAR_FACE_W * 0.5 + 1.0))):
            bd.Circle(8.15 * 0.5)
            with bd.Locations((36.0, 0.0)):
                bd.SlotOverall(20.0, 12.0)
            with bd.Locations((63.0, 0.0)):
                bd.SlotOverall(20.0, 12.0)
            with bd.Locations((knee_body_cx, 0.0)):
                bd.Rectangle(SERVO_L, SERVO_W)
                for sx in (-SERVO_HOLE_SPAN * 0.5, SERVO_HOLE_SPAN * 0.5):
                    for sz in (-SERVO_HOLE_Y_SPAN * 0.5, SERVO_HOLE_Y_SPAN * 0.5):
                        with bd.Locations((sx, sz)):
                            bd.Circle(SERVO_SCREW_D * 0.5)
        bd.extrude(amount=GEAR_FACE_W + 2.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 6 (Assembled + 2-Piece Bolted Split): L_TIBIA = 275.0 mm
# ==============================================================================
def _tibia_275_outer_pts() -> list[tuple[float, float]]:
    """
    Sleek arched spider tibia profile in XZ (knee pivot at (0, 0), foot tip at (0, -275.0)).
    Thickened straighter mid-section around Z = -125..-145 mm (X = 2.0..22.0, width 20 mm)
    for the rigid 20 mm 2x M4 bolted lap-joint!
    """
    return [
        (-8.0, 4.0),
        (-5.5, 8.0),
        (5.5, 8.0),
        (11.5, 2.0),
        (18.5, -28.0),
        (22.5, -75.0),
        (22.5, -120.0),
        (22.0, -150.0),
        (20.0, -185.0),
        (14.5, -225.0),
        (7.5, -259.0),
        (5.0, -271.0),
        (2.0, -274.6),
        (0.0, -275.0),
        (-2.0, -274.6),
        (-5.0, -271.0),
        (-6.0, -259.0),
        (-2.0, -222.0),
        (1.5, -182.0),
        (2.5, -150.0),
        (3.0, -120.0),
        (3.5, -75.0),
        (-2.0, -28.0),
        (-8.5, -6.0),
    ]


def build_tall_tibia_275_assembled() -> bd.Part:
    """
    Assembled single-solid 275.0 mm Tall Tibia (for web/Blender rendering & kinematic verification).
    Knee pivot along Y at (0, 0, 0), foot tip at exact (0, 0, -275.0), Y = -7.0..+7.0 mm.
    """
    tibia_t = 14.0
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XZ):
            bd.Polygon(*_tibia_275_outer_pts())
        bd.extrude(amount=tibia_t * 0.5, both=True)  # Y = -7.0 .. +7.0 mm

        with bd.BuildSketch(bd.Plane.XZ.offset(-(tibia_t * 0.5 + 1.0))):
            # Knee M3 through-hole at (0, 0)
            bd.Circle(3.3 * 0.5)
            # 2x M4 lap-joint bolt holes at (12.25, -130) & (12.25, -140)
            for bz in LAP_BOLT_ZS:
                with bd.Locations((12.25, bz)):
                    bd.Circle(4.3 * 0.5)
            # Upper truss slots (clear of knee and lap-joint)
            with bd.Locations(bd.Location((11.5, -48.0), -80.0)):
                bd.SlotOverall(28.0, 7.0)
            with bd.Locations(bd.Location((13.0, -94.0), -90.0)):
                bd.SlotOverall(28.0, 7.5)
            # Lower truss slots (clear of lap-joint and foot)
            with bd.Locations(bd.Location((11.0, -176.0), -96.0)):
                bd.SlotOverall(28.0, 7.0)
            with bd.Locations(bd.Location((7.0, -218.0), -101.0)):
                bd.SlotOverall(24.0, 5.5)
        bd.extrude(amount=tibia_t + 2.0, mode=bd.Mode.SUBTRACT)

        # 25T MG996R servo horn recess on -Y face (Y = -7.0 .. -3.2 mm)
        with bd.BuildSketch(bd.Plane.XZ.offset(tibia_t * 0.5 + 0.2)):
            bd.Circle(6.3 * 0.5)
            bd.Rectangle(14.5, 5.4)
        bd.extrude(amount=-4.0, mode=bd.Mode.SUBTRACT)

    return bp.part


def build_tibia_upper() -> bd.Part:
    """
    HEX_CARRIER_06a_Tibia_Upper_x6: Upper half of 275 mm Tall Tibia (Z = +8.0 .. -145.0 mm, H = 153.0 mm).
    In the 20 mm lap-joint (Z = -125..-145 mm), retains Y = -7.0 .. 0.0 mm with 2x M4 bolt holes.
    Completely flat on Y = -7.0 face for zero-support printing on 220x220 mm bed!
    """
    base = build_tall_tibia_275_assembled()
    with bd.BuildPart() as cut:
        # Remove everything below Z = -145.0 mm
        with bd.Locations((10.0, 0.0, -220.0)):
            bd.Box(80.0, 30.0, 150.0)
        # Remove +Y half (Y = 0.0 .. +10.0 mm) in the lap-joint (Z = -125.0 .. -145.0 mm)
        # Leave 0.15 mm assembly clearance at Z = -125.0 step (cut from -124.85 down)
        with bd.Locations((10.0, 6.0, -135.0)):
            bd.Box(80.0, 12.0, 20.3)
    return base - cut.part


def build_tibia_lower() -> bd.Part:
    """
    HEX_CARRIER_06b_Tibia_Lower_x6: Lower half of 275 mm Tall Tibia (Z = -125.0 .. -275.0 mm, H = 150.0 mm).
    In the 20 mm lap-joint (Z = -125..-145 mm), retains Y = 0.0 .. +7.0 mm with 2x M4 bolt holes.
    Completely flat on Y = +7.0 face for zero-support printing on 220x220 mm bed!
    """
    base = build_tall_tibia_275_assembled()
    with bd.BuildPart() as cut:
        # Remove everything above Z = -125.0 mm
        with bd.Locations((10.0, 0.0, -50.0)):
            bd.Box(80.0, 30.0, 150.0)
        # Remove -Y half (Y = -10.0 .. 0.0 mm) in the lap-joint (Z = -125.0 .. -145.0 mm)
        with bd.Locations((10.0, -6.0, -135.0)):
            bd.Box(80.0, 12.0, 20.3)
    return base - cut.part


# ==============================================================================
# PART 7: HEX_CARRIER_07_Delta_Drop_Standoff_x3 (H = 48.0 mm, Ø22 mm flanges, M5)
# ==============================================================================
def build_delta_drop_standoff() -> bd.Part:
    """
    Rigid flanged hex drop-standoff (H = 48.0 mm, Ø22.0 mm end flanges, AF 16 mm hex shaft,
    Ø5.4 mm M5 through-bore, Z = 0..48.0 mm, print x3).
    Bolts between HEX_CARRIER_01 (R = 125 mm, 60°/180°/300°) and DELTA_01 -> Z_DELTA_TOP = 282 mm,
    giving 48.0 mm completely open vertical clearance above DELTA_01!
    Self-supporting 45° transitions -> 100% zero-support vertical print.
    """
    h = DELTA_STANDOFF_H  # 48.0 mm
    r_flange = 11.0  # Ø22.0 mm
    flange_t = 5.0
    taper_h = 3.0
    hex_r = 9.25  # AF = 16.02 mm hex shaft (circumradius 9.25 mm)

    with bd.BuildPart() as bp:
        # Bottom flange (Z = 0..5 mm)
        with bd.BuildSketch(bd.Plane.XY):
            bd.Circle(r_flange)
        bd.extrude(amount=flange_t)

        # Lower self-supporting taper (Z = 5..8 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(flange_t)):
            bd.Circle(r_flange)
        with bd.BuildSketch(bd.Plane.XY.offset(flange_t + taper_h)):
            bd.RegularPolygon(radius=hex_r, side_count=6)
        bd.loft()

        # Hexagonal shaft (Z = 8..40 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(flange_t + taper_h)):
            bd.RegularPolygon(radius=hex_r, side_count=6)
        bd.extrude(amount=h - 2.0 * (flange_t + taper_h))

        # Upper self-supporting taper (Z = 40..43 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(h - flange_t - taper_h)):
            bd.RegularPolygon(radius=hex_r, side_count=6)
        with bd.BuildSketch(bd.Plane.XY.offset(h - flange_t)):
            bd.Circle(r_flange)
        bd.loft()

        # Top flange (Z = 43..48 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(h - flange_t)):
            bd.Circle(r_flange)
        bd.extrude(amount=flange_t)

        # Central Ø5.4 mm M5 through-bore (Z = 0..48 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 1.0)):
            bd.Circle(5.4 * 0.5)
        bd.extrude(amount=-(h + 2.0), mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# EXPORT & VERIFICATION
# ==============================================================================
def export_and_verify(name: str, part: bd.Part, copy_to_web: bool = True) -> dict[str, object]:
    solids = part.solids()
    assert len(solids) == 1, f"{name}: expected 1 solid, got {len(solids)}"

    step_path = STEP_DIR / f"{name}.step"
    stl_path = STL_DIR / f"{name}.stl"

    bd.export_step(part, str(step_path))
    bd.export_stl(part, str(stl_path), tolerance=0.04, angular_tolerance=0.15)
    if copy_to_web:
        shutil.copy2(stl_path, WEB_STL_DIR / f"{name}.stl")

    mesh = trimesh.load(str(stl_path), force="mesh")
    assert mesh.is_watertight, f"{name}: exported STL is NOT watertight!"

    bb = part.bounding_box()
    return {
        "name": name,
        "solids": len(solids),
        "watertight": bool(mesh.is_watertight),
        "triangles": int(len(mesh.faces)),
        "size_mm": (round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)),
        "min_mm": (round(bb.min.X, 2), round(bb.min.Y, 2), round(bb.min.Z, 2)),
        "max_mm": (round(bb.max.X, 2), round(bb.max.Y, 2), round(bb.max.Z, 2)),
    }


# ==============================================================================
# .3MF BUILD PLATE GENERATOR (5 PLATES x 3 PRINTER FOLDERS = 15 FILES)
# ==============================================================================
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


def _load_mesh(stl_name: str, rot_xyz_deg: tuple[float, float, float]) -> trimesh.Trimesh:
    m = trimesh.load(str(STL_DIR / stl_name), force="mesh")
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


def _verify_plate_bounds_and_no_collision(
    plate_name: str,
    placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]],
    allow_nested_aabb: bool = False,
) -> None:
    boxes = []
    res = 0.5
    grid_n = int(220.0 / res) + 2
    occ = np.zeros((grid_n, grid_n), dtype=np.int16)

    for idx, (name, mesh, (tx, ty)) in enumerate(placed_items, start=1):
        b = mesh.bounds
        x0, y0 = b[0][0] + tx, b[0][1] + ty
        x1, y1 = b[1][0] + tx, b[1][1] + ty
        assert x0 >= 0.0 and y0 >= 0.0 and x1 <= 220.0 and y1 <= 220.0, (
            f"{plate_name} / {name} exceeds 220x220 bed: X=[{x0:.2f},{x1:.2f}], Y=[{y0:.2f},{y1:.2f}]"
        )
        if not allow_nested_aabb:
            for oname, ox0, oy0, ox1, oy1 in boxes:
                ox = min(x1, ox1) - max(x0, ox0)
                oy = min(y1, oy1) - max(y0, oy0)
                assert not (ox > 0 and oy > 0), (
                    f"{plate_name}: AABB overlap between {name} and {oname}: dx={ox:.2f}, dy={oy:.2f}"
                )
        else:
            verts = mesh.vertices[:, :2] + np.array([tx, ty])
            tris = verts[mesh.faces]
            pts = np.vstack([
                verts,
                tris.mean(axis=1),
                0.5 * (tris[:, 0] + tris[:, 1]),
                0.5 * (tris[:, 1] + tris[:, 2]),
                0.5 * (tris[:, 2] + tris[:, 0]),
            ])
            ix = np.clip((pts[:, 0] / res).astype(int), 0, grid_n - 1)
            iy = np.clip((pts[:, 1] / res).astype(int), 0, grid_n - 1)
            mask = np.zeros((grid_n, grid_n), dtype=bool)
            mask[ix, iy] = True
            hit = occ[mask]
            hit_other = hit[(hit > 0) & (hit != idx)]
            assert len(hit_other) == 0, (
                f"{plate_name}: 2D mesh overlap detected on {name} (collides with item #{int(hit_other[0])})!"
            )
            occ[mask] = idx

        boxes.append((name, x0, y0, x1, y1))


def _write_3mf(
    out_path: Path,
    placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]],
    allow_nested_aabb: bool = False,
) -> tuple[float, float]:
    _verify_plate_bounds_and_no_collision(out_path.name, placed_items, allow_nested_aabb=allow_nested_aabb)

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


def generate_3mf_plates() -> list[tuple[str, float, float, int]]:
    """Generates 5 cleanly packed Carrier .3mf plates x 3 printer folders (= 15 files, <= 220x220 mm)."""
    plates: dict[str, tuple[bool, list[tuple[str, tuple[float, float, float], tuple[float, float]]]]] = {
        "Pakke6_Carrier_Plade1_Chassis_og_Adapter_PETG.3mf": (
            True,  # Ø212 mm Belly Adapter centered + 3x Ø22 mm Delta Drop-Standoffs in 3 open corners (>15 mm gap!)
            [
                ("HEX_CARRIER_02_Belly_Adapter_Delta_6DOF.stl", (0, 0, 0), (110.0, 110.0)),
                ("HEX_CARRIER_07_Delta_Drop_Standoff_x3.stl", (0, 0, 0), (18.0, 18.0)),
                ("HEX_CARRIER_07_Delta_Drop_Standoff_x3.stl", (0, 0, 0), (202.0, 18.0)),
                ("HEX_CARRIER_07_Delta_Drop_Standoff_x3.stl", (0, 0, 0), (18.0, 202.0)),
            ],
        ),
        "Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf": (
            False,  # Strict AABB 0-overlap (216.5 x 216.5 mm 120° Open-Center Chassis Arc — print x3)
            [
                ("HEX_CARRIER_01_Chassis_Arc_120deg_x3.stl", (0, 0, -15), (110.0, 110.0)),
            ],
        ),
        "Pakke6_Carrier_Plade2_6x_Coxa_og_14T_Tandhjul_PETG.3mf": (
            False,  # Strict AABB 0-overlap
            [
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (43.0, 36.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (128.0, 36.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (43.0, 108.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (128.0, 108.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (43.0, 180.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (128.0, 180.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 25.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 59.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 93.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 127.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 161.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 195.0)),
            ],
        ),
        "Pakke6_Carrier_Plade3_6x_Gearet_Femur_42T_PETG.3mf": (
            True,  # Interlocked head-to-tail pairs (0.5 mm 2D footprint collision verified)
            [
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 0), (82.0, 25.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 180), (138.0, 46.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 0), (82.0, 96.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 180), (138.0, 117.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 0), (82.0, 167.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 180), (138.0, 188.0)),
            ],
        ),
        "Pakke6_Carrier_Plade4_6x_Lang_Tibia_PETG.3mf": (
            False,  # Strict AABB 0-overlap: 3x Upper (06a) + 3x Lower (06b) = 3 complete 275 mm tibias (print x2!)
            [
                # 06a: flat -Y face down via (-90, 0, 0) -> 31.0 x 153.0 mm
                ("HEX_CARRIER_06a_Tibia_Upper_x6.stl", (-90, 0, 0), (20.0, 110.0)),
                ("HEX_CARRIER_06a_Tibia_Upper_x6.stl", (-90, 0, 0), (56.0, 110.0)),
                ("HEX_CARRIER_06a_Tibia_Upper_x6.stl", (-90, 0, 0), (92.0, 110.0)),
                # 06b: flat +Y face down via (90, 0, 0) -> 28.0 x 150.0 mm
                ("HEX_CARRIER_06b_Tibia_Lower_x6.stl", (90, 0, 0), (128.0, 110.0)),
                ("HEX_CARRIER_06b_Tibia_Lower_x6.stl", (90, 0, 0), (164.0, 110.0)),
                ("HEX_CARRIER_06b_Tibia_Lower_x6.stl", (90, 0, 0), (200.0, 110.0)),
            ],
        ),
    }

    summary = []
    for plate_name, (nested, specs) in plates.items():
        counts: dict[str, int] = {}
        items = []
        for stl, rot, xy in specs:
            base = stl[:-4]
            counts[base] = counts.get(base, 0) + 1
            label = f"{base}_{counts[base]}" if counts[base] > 1 else base
            items.append((label, _load_mesh(stl, rot), xy))

        for folder in ("bambu_orca", "prusa", "creality_generic"):
            out_path = PRINT_DIR / folder / plate_name
            if folder == "bambu_orca":
                sx, sy = _write_3mf(out_path, items, allow_nested_aabb=nested)
            else:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(PRINT_DIR / "bambu_orca" / plate_name, out_path)
        summary.append((plate_name, sx, sy, len(items)))
    return summary


def main() -> None:
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)
    WEB_STL_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 106)
    print("AAMS Pakke 6: Carrier 3:1 v2 Geared Heavy Hexapod — OpenCASCADE B-Rep CAD & .3mf Generator")
    print("=" * 106)

    builders = [
        ("HEX_CARRIER_01_Chassis_Arc_120deg_x3", build_chassis_arc_120deg, True),
        ("HEX_CARRIER_02_Belly_Adapter_Delta_6DOF", build_belly_adapter, True),
        ("HEX_CARRIER_03_Geared_Coxa_Box_x6", build_geared_coxa_box, True),
        ("HEX_CARRIER_04_Gear_14T_Pinion_x6", build_gear_14t_pinion, True),
        ("HEX_CARRIER_05_Geared_Femur_42T_x6", build_geared_femur_42t, True),
        ("HEX_CARRIER_06a_Tibia_Upper_x6", build_tibia_upper, True),
        ("HEX_CARRIER_06b_Tibia_Lower_x6", build_tibia_lower, True),
        ("HEX_CARRIER_06_Tall_Tibia_275mm_x6", build_tall_tibia_275_assembled, True),
        ("HEX_CARRIER_07_Delta_Drop_Standoff_x3", build_delta_drop_standoff, True),
    ]

    for name, fn, to_web in builders:
        part = fn()
        info = export_and_verify(name, part, copy_to_web=to_web)
        sx, sy, sz = info["size_mm"]
        mn = info["min_mm"]
        mx = info["max_mm"]
        print(
            f"  [OK] {name:42s} | Solids={info['solids']} | WT={info['watertight']} "
            f"| {sx:6.2f} x {sy:6.2f} x {sz:6.2f} mm | {info['triangles']:6d} tris"
        )
        print(f"       BBox min={mn}  max={mx}")

    print("-" * 106)
    print("Generating 5x Carrier .3mf build plates x 3 printer folders (= 15 .3mf files, 220x220 mm verified)...")
    plate_summary = generate_3mf_plates()
    for pname, sx, sy, n_items in plate_summary:
        print(f"  [3MF] {pname:56s} | {sx:5.1f} x {sy:5.1f} mm ({n_items:2d} dele)")

    print("-" * 106)
    print(f"Done! {len(builders)} STEP + {len(builders)} STL (CAD & web) + {len(plate_summary) * 3} .3mf files exported.")


if __name__ == "__main__":
    main()
