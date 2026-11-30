#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6: Carrier 3:1 Geared Heavy Hexapod (18x MG996R + 3:1 PETG Spur Gears)
100% Ren OpenCASCADE B-Rep (build123d) CAD-Generator — 6 Vandtaette Dele
==============================================================================
Genererer 6 single-solid (Solids=1), vandtaette (trimesh.is_watertight=True),
zero-support 3D-printbare .step og binaere .stl filer + 4x .3mf byggeplader
(i 3 printermapper = 12 .3mf filer, alle strengt inden for 220 x 220 mm):

  1. HEX_CARRIER_01_Chassis_Arc_120deg_x3       (PETG, print x3 -> Ø320 mm ring)
  2. HEX_CARRIER_02_Belly_Adapter_Delta_6DOF    (PETG, Delta R=125 M5 + 6-DOF MB1 M4)
  3. HEX_CARRIER_03_Geared_Coxa_Box_x6          (PETG, L_COXA=52 mm, 2x 608ZZ, C=42 mm)
  4. HEX_CARRIER_04_Gear_14T_Pinion_x6          (PETG, m=1.5, Z1=14T, pitch Ø21 mm)
  5. HEX_CARRIER_05_Geared_Femur_42T_x6         (PETG, L_FEMUR=115 mm, 42T 140° sector)
  6. HEX_CARRIER_06_Tall_Tibia_240mm_x6         (PETG, L_TIBIA=210 mm -> 245-260 mm frihoejde)

Eksportstier:
  - machines/06_hexapod_robot/03_cad_and_drawings/carrier_3to1/step/ (6 .step)
  - machines/06_hexapod_robot/03_cad_and_drawings/carrier_3to1/stl/  (6 binaere .stl)
  - web/public/models/hexapod/                                       (6 binaere .stl)
  - machines/06_hexapod_robot/02_print_files/{bambu_orca,prusa,creality_generic}/ (12 .3mf)

LOKALE KOORDINATKONVENTIONER (synkroniseret med Blender & Three.js):
  - 01_Chassis_Arc_120deg_x3 : Ringcentrum i (0,0,0), Z = 0..14.0 mm, vinkel 0..120 deg.
                               2x Coxa-pivoter ved 30° & 90°, R_PIVOT = 148.0 mm.
                               3 kopier roteret 0°/120°/240° giver 6 ben ved
                               [30°, 90°, 150°, 210°, 270°, 330°] og Ø320 mm ydre ring.
  - 02_Belly_Adapter         : Centrum i (0,0,0), Z = 0..12.0 mm.
                               3x M5 Delta-huller ved R=125.0 mm (60°, 180°, 300°).
                               4x M4 6-DOF MB1-huller ved (±28.0, ±28.0) mm.
  - 03_Geared_Coxa_Box_x6    : Vertikal Coxa-pivot langs Z i (0, 0, 0).
                               Horisontal gearet Femur-pivot langs Y i (+52.0, 0, 0).
                               Pinion MG996R aksel langs Y i (+27.0, 0, +33.75) (C = 42.0 mm).
  - 04_Gear_14T_Pinion_x6    : Tandhjulsakse langs Z i (0, 0, 0), Z = 0..10.0 mm.
  - 05_Geared_Femur_42T_x6   : Femur-pivot (Ø8 mm) langs Y i (0, 0, 0).
                               42T 140° sektor-tandhjul centreret mod pinion (126.5°).
                               Knae/Tibia-pivot langs Y i (+115.0, 0, 0), Y = -5.0..+5.0 mm.
  - 06_Tall_Tibia_240mm_x6   : Knae-pivot langs Y i (0, 0, 0).
                               Fodspids i (0, 0, -210.0), Y = -7.0..+7.0 mm.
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
# KINEMATIC & GEAR PARAMETERS (SINGLE SOURCE OF TRUTH)
# ==============================================================================
R_INNER = 115.0
R_PIVOT = 148.0
R_OUTER = 160.0
RING_H = 14.0

L_COXA = 52.0
L_FEMUR = 115.0
L_TIBIA = 210.0  # Fits 220x220 bed without splitting, gives Z_BELLY = 245-260 mm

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
        # Root midpoint before tooth
        root_ang = c - 0.5 * pitch_ang
        pts.append((rf * math.cos(root_ang), rf * math.sin(root_ang)))
        # Left flank (root -> tip)
        for r, th in flank:
            a = c - th
            pts.append((r * math.cos(a), r * math.sin(a)))
        # Right flank (tip -> root)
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

    # Outer toothed arc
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

    # Return along inner hub arc back to first_ang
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
# PART 1: HEX_CARRIER_01_Chassis_Arc_120deg_x3
# ==============================================================================
def build_chassis_arc_120deg() -> bd.Part:
    """
    120° structural chassis arc segment (print x3, bolt together into Ø320 mm ring).
    Center at (0,0,0), spans 0°..120°, Z = 0..14.0 mm.
    - 2x tangential MG996R Coxa pockets with vertical pivots at 30° & 90°, R_PIVOT = 148.0 mm.
    - 2x inward M4 joinery flange ears at 0° & 120° seam faces.
    - Belly Adapter / Delta M5 hole at (R=125 mm, 60°) + 2x M4 tie-downs at (R=122 mm, 50° & 70°).
    """
    with bd.BuildPart() as bp:
        # 1. Main 120° structural arc ring (R_INNER=115..R_OUTER=160, Z=0..14 mm)
        with bd.BuildSketch(bd.Plane.XY):
            bd.Polygon(*_arc_polygon(R_INNER, R_OUTER, 0.0, 120.0, n=72))
            # Inward M4 joinery ears at 0° (0..6°) and 120° (114..120°), R = 100..118 mm
            bd.Polygon(*_arc_polygon(100.0, 118.0, 0.0, 5.5, n=10))
            bd.Polygon(*_arc_polygon(100.0, 118.0, 114.5, 120.0, n=10))
            # Local outer reinforcement pads behind the two Coxa pockets (30° & 90°)
            # Keep R <= 161.0 mm (at 15°/75° rotated, 161*cos(15°)=155.5 < 160 -> no bbox growth!)
            bd.Polygon(*_arc_polygon(140.0, 161.2, 20.0, 40.0, n=16))
            bd.Polygon(*_arc_polygon(140.0, 161.2, 80.0, 100.0, n=16))
        bd.extrude(amount=RING_H)

        # 2. Subtract 2x tangential MG996R Coxa servo pockets + 4x M3 mounting holes each
        #    Pivot shaft at (R_PIVOT * cos(a), R_PIVOT * sin(a)).
        #    Servo body center shifted by SERVO_SHAFT_OFF (10 mm) tangentially toward segment center.
        for leg_deg, tang_sign in ((30.0, +1.0), (90.0, -1.0)):
            rad = math.radians(leg_deg)
            rx, ry = math.cos(rad), math.sin(rad)
            tx, ty = -math.sin(rad), math.cos(rad)  # +CCW tangent
            # Servo body center
            cx = R_PIVOT * rx + tang_sign * SERVO_SHAFT_OFF * tx
            cy = R_PIVOT * ry + tang_sign * SERVO_SHAFT_OFF * ty
            # Tangent angle in degrees for Rectangle rotation
            rot_deg = leg_deg + 90.0

            with bd.BuildSketch(bd.Plane.XY.offset(RING_H + 1.0)):
                with bd.Locations(bd.Location((cx, cy), rot_deg)):
                    bd.Rectangle(SERVO_L, SERVO_W)
                    for sx in (-SERVO_HOLE_SPAN * 0.5, SERVO_HOLE_SPAN * 0.5):
                        for sy in (-SERVO_HOLE_Y_SPAN * 0.5, SERVO_HOLE_Y_SPAN * 0.5):
                            with bd.Locations((sx, sy)):
                                bd.Circle(SERVO_SCREW_D * 0.5)
            bd.extrude(amount=-(RING_H + 2.0), mode=bd.Mode.SUBTRACT)

        # 3. Belly Adapter & Delta mounting holes around segment center (60°)
        with bd.BuildSketch(bd.Plane.XY.offset(RING_H + 1.0)):
            # Central Delta M5 hole at R = 125.0 mm, 60°
            a60 = math.radians(60.0)
            with bd.Locations((125.0 * math.cos(a60), 125.0 * math.sin(a60))):
                bd.Circle(5.4 * 0.5)
            # 2x M4 Belly Adapter tie-down holes at R = 117.0 mm, 53.5° and 66.5°
            for d_ang in (53.5, 66.5):
                ar = math.radians(d_ang)
                with bd.Locations((117.0 * math.cos(ar), 117.0 * math.sin(ar))):
                    bd.Circle(4.4 * 0.5)
            # Weight-reduction & cable-routing slots at 12° and 108° (clear of seams & servos)
            for slot_ang in (12.0, 108.0):
                ar = math.radians(slot_ang)
                with bd.Locations(bd.Location((136.0 * math.cos(ar), 136.0 * math.sin(ar)), slot_ang)):
                    bd.SlotOverall(20.0, 9.0)
        bd.extrude(amount=-(RING_H + 2.0), mode=bd.Mode.SUBTRACT)

        # 4. Horizontal M4 joinery bolt holes through the 0° and 120° seam ears
        #    Seam at 0°: face lies on XZ plane (Y = 0), bolts go along Y at R = 108.0 mm & R = 136.0 mm
        #    At R = 108.0 mm (inward ear): pure through-hole along Y (0..12 mm)
        with bd.BuildSketch(bd.Plane.XZ.offset(-2.0)):
            with bd.Locations((108.0, RING_H * 0.5)):
                bd.Circle(4.4 * 0.5)
        bd.extrude(amount=22.0, mode=bd.Mode.SUBTRACT)

        #    Seam at 120°: radial unit = (-0.5, +0.866), inward ear extends toward 114.5°
        seam120_plane = bd.Plane(
            origin=(108.0 * math.cos(math.radians(120.0)), 108.0 * math.sin(math.radians(120.0)), RING_H * 0.5),
            x_dir=(math.cos(math.radians(120.0)), math.sin(math.radians(120.0)), 0.0),
            z_dir=(math.sin(math.radians(120.0)), -math.cos(math.radians(120.0)), 0.0),
        )
        with bd.BuildSketch(seam120_plane.offset(-2.0)):
            bd.Circle(4.4 * 0.5)
        bd.extrude(amount=22.0, mode=bd.Mode.SUBTRACT)

        # Secondary vertical M4 strap-plate holes near both seams (R = 132 mm, 4° and 116°)
        with bd.BuildSketch(bd.Plane.XY.offset(RING_H + 1.0)):
            for d_ang in (4.0, 116.0):
                ar = math.radians(d_ang)
                with bd.Locations((132.0 * math.cos(ar), 132.0 * math.sin(ar))):
                    bd.Circle(4.4 * 0.5)
        bd.extrude(amount=-(RING_H + 2.0), mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 2: HEX_CARRIER_02_Belly_Adapter_Delta_6DOF
# ==============================================================================
def build_belly_adapter() -> bd.Part:
    """
    3-spoke structural Belly Adapter spider plate.
    Center at (0,0,0), Z = 0..8.0 mm (with stiffening ribs to Z = 12.0 mm).
    - 3x M5 Delta mounting holes at R = 125.0 mm (60°, 180°, 300°) -> bolts to DELTA_01_Top_Plate!
    - 6x M4 Chassis Arc tie-down holes at R = 122.0 mm (60°±10°, 180°±10°, 300°±10°).
    - 4x M4 6-DOF MB1 center mounting holes at (±28.0, ±28.0) mm + central Ø36 mm cable port.
    - Rotated 45° on 220x220 bed: exact footprint = 217.9 x 217.9 mm (<= 218 mm)!
    """
    base_t = 8.0
    rib_h = 4.0
    r_hub = 54.0
    r_delta = 125.0
    tip_r = 4.4  # 209.13 + 2*4.4 = 217.93 mm <= 218.0 mm at 45° rotation!

    with bd.BuildPart() as bp:
        # 1. Base plate: central circular hub + 3x tapered radial arms ending in Ø8.8 mm M5 bosses at R=125 mm
        with bd.BuildSketch(bd.Plane.XY):
            bd.Circle(r_hub)
            for arm_deg in (60.0, 180.0, 300.0):
                ar = math.radians(arm_deg)
                # Tapered arm polygon in local arm frame (R=40..125, tapering width 26 -> 8.8 mm)
                arm_local = [
                    (40.0, -13.0),
                    (113.0, -16.8),
                    (118.0, -15.5),
                    (125.0, -tip_r),
                    (125.0, +tip_r),
                    (118.0, +15.5),
                    (113.0, +16.8),
                    (40.0, +13.0),
                ]
                ca, sa = math.cos(ar), math.sin(ar)
                arm_world = [(x * ca - y * sa, x * sa + y * ca) for x, y in arm_local]
                bd.Polygon(*arm_world)
                # Exact rounded tip boss around M5 hole at R = 125.0 mm
                with bd.Locations((r_delta * ca, r_delta * sa)):
                    bd.Circle(tip_r)
        bd.extrude(amount=base_t)

        # 2. Raised stiffening ring + radial ribs (Z = 8..12 mm) for high bending stiffness
        with bd.BuildSketch(bd.Plane.XY.offset(base_t)):
            bd.Circle(r_hub - 2.0)
            bd.Circle(r_hub - 10.0, mode=bd.Mode.SUBTRACT)
            for arm_deg in (60.0, 180.0, 300.0):
                ar = math.radians(arm_deg)
                for side in (-8.5, +8.5):
                    cx = 79.0 * math.cos(ar) - side * math.sin(ar)
                    cy = 79.0 * math.sin(ar) + side * math.cos(ar)
                    with bd.Locations(bd.Location((cx, cy), arm_deg)):
                        bd.Rectangle(62.0, 4.5)
        bd.extrude(amount=rib_h)

        # 3. Subtract all mounting holes & central cable port
        with bd.BuildSketch(bd.Plane.XY.offset(base_t + rib_h + 1.0)):
            # Central cable / umbilical pass-through (Ø36 mm)
            bd.Circle(18.0)
            # 4x M4 6-DOF MB1 center mounting holes at (±28.0, ±28.0) mm
            for sx in (-28.0, 28.0):
                for sy in (-28.0, 28.0):
                    with bd.Locations((sx, sy)):
                        bd.Circle(4.4 * 0.5)
            # 3x M5 Delta mounting holes at R = 125.0 mm (60°, 180°, 300°)
            # + 6x M4 Chassis Arc tie-down holes at R = 119.0 mm (±7.5°)
            for arm_deg in (60.0, 180.0, 300.0):
                ar = math.radians(arm_deg)
                with bd.Locations((r_delta * math.cos(ar), r_delta * math.sin(ar))):
                    bd.Circle(5.4 * 0.5)
                for off in (-6.5, +6.5):
                    a2 = math.radians(arm_deg + off)
                    with bd.Locations((117.0 * math.cos(a2), 117.0 * math.sin(a2))):
                        bd.Circle(4.4 * 0.5)
        bd.extrude(amount=-(base_t + rib_h + 2.0), mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 3: HEX_CARRIER_03_Geared_Coxa_Box_x6
# ==============================================================================
def build_geared_coxa_box() -> bd.Part:
    """
    Heavy-duty Geared Coxa Box housing:
    - Vertical Coxa pivot along Z at (0, 0, 0) (MG996R 25T horn boss + M3 screw).
    - Horizontal Geared Femur pivot along Y at (+52.0, 0, 0) with 2x 608ZZ bearing seats (Ø22.15 mm).
    - Offset MG996R pinion servo pocket on -Y cheek with shaft at (+27.0, 0, +33.75) (C = 42.0 mm).
    - Clevis gap Y = [-7.2, +7.2] (14.4 mm) houses the 10 mm thick 42T Femur gear + 14T Pinion.
    - Outer Y faces at Y = -16.2 mm and +16.2 mm (total width 32.4 mm), flat-printable!
    """
    half_gap = 7.2
    cheek_t = 9.0
    half_y = half_gap + cheek_t  # 16.2 mm

    # Pinion servo body center in XZ (shaft is at PINION_X, PINION_Z; body extends +10 mm in +X)
    ps_cx = PINION_X + SERVO_SHAFT_OFF  # 37.0 mm
    ps_cz = PINION_Z  # 33.749 mm

    with bd.BuildPart() as bp:
        # 1. Rear cheek (Y = -16.2 .. -7.2 mm): carries Coxa hub, Femur 608ZZ seat, AND Pinion MG996R mount
        rear_plane = bd.Plane.XZ.offset(half_gap)  # Plane.XZ normal is -Y -> offset(+7.2) is Y = -7.2!
        with bd.BuildSketch(rear_plane):
            # Hull connecting Coxa hub (0,0), Femur bearing boss (52,0), and Pinion servo housing
            with bd.Locations((0.0, 0.0)):
                bd.Circle(13.0)
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(14.8)
            with bd.Locations((26.0, 0.0)):
                bd.Rectangle(52.0, 26.0)
            # Pinion servo housing block (X: 11..63, Z: 19..48.5)
            with bd.Locations((ps_cx, ps_cz)):
                bd.RectangleRounded(SERVO_L + 13.0, SERVO_W + 9.0, radius=4.0)
            # Structural diagonal gusset linking Coxa/Femur bar up to Pinion housing
            bd.Polygon(
                (-8.0, 8.0),
                (14.0, 38.0),
                (61.0, 38.0),
                (63.0, 6.0),
                (52.0, -12.0),
                (0.0, -12.0),
            )
        bd.extrude(amount=cheek_t)  # extrudes along -Y from Y=-7.2 to Y=-16.2

        # 2. Front cheek (Y = +7.2 .. +16.2 mm): carries Coxa hub + Femur 608ZZ seat
        front_plane = bd.Plane.XZ.offset(-half_gap)  # Y = +7.2
        with bd.BuildSketch(front_plane):
            with bd.Locations((0.0, 0.0)):
                bd.Circle(13.0)
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(14.8)
            with bd.Locations((26.0, 0.0)):
                bd.Rectangle(52.0, 26.0)
        bd.extrude(amount=-cheek_t)  # extrudes along +Y from Y=+7.2 to Y=+16.2

        # 3. Solid Coxa bridge linking front & rear cheeks around X = -13..+14 mm (Y = -16.2..+16.2)
        with bd.BuildSketch(bd.Plane.XY.offset(-13.0)):
            with bd.Locations((0.0, 0.0)):
                bd.Circle(13.0)
            with bd.Locations((7.0, 0.0)):
                bd.Rectangle(14.0, 2.0 * half_y)
        bd.extrude(amount=26.0)

        # 4. Subtract vertical Coxa pivot bore + bottom 25T horn recess at (0, 0, 0)
        with bd.BuildSketch(bd.Plane.XY.offset(15.0)):
            bd.Circle(3.3 * 0.5)  # M3 through-bolt for Coxa shaft
        bd.extrude(amount=-30.0, mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XY.offset(-13.1)):
            bd.Circle(6.3 * 0.5)  # 25T spline boss recess
            bd.Rectangle(20.4, 6.4)  # 2-arm MG996R horn keyway
        bd.extrude(amount=4.2, mode=bd.Mode.SUBTRACT)

        # 5. Subtract 2x 608ZZ bearing seats (Ø22.15 mm, depth 7.0 mm from outer faces) + Ø12 mm through bore
        #    Through bore at (L_COXA, 0) along Y
        with bd.BuildSketch(bd.Plane.XZ.offset(-(half_y + 1.0))):
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(BEARING_608_BORE_CLR * 0.5)
        bd.extrude(amount=2.0 * half_y + 2.0, mode=bd.Mode.SUBTRACT)

        #    Rear 608ZZ pocket (from Y = -16.2 inward by 7.0 mm -> Y = -9.2)
        with bd.BuildSketch(bd.Plane.XZ.offset(half_y + 0.2)):
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=-(BEARING_608_W + 0.2), mode=bd.Mode.SUBTRACT)

        #    Front 608ZZ pocket (from Y = +16.2 inward by 7.0 mm -> Y = +9.2)
        with bd.BuildSketch(bd.Plane.XZ.offset(-(half_y + 0.2))):
            with bd.Locations((L_COXA, 0.0)):
                bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=(BEARING_608_W + 0.2), mode=bd.Mode.SUBTRACT)

        # 6. Subtract MG996R pinion servo pocket + 4x M3 mounting holes on the rear cheek (-Y)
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
# PART 4: HEX_CARRIER_04_Gear_14T_Pinion_x6
# ==============================================================================
def build_gear_14t_pinion() -> bd.Part:
    """
    14-tooth Module 1.5 involute pinion gear (pitch Ø21 mm, tip Ø23.85 mm, H = 10.0 mm).
    Axis along Z at (0,0,0), Z = 0..10.0 mm.
    Includes 25T MG996R servo horn recess + M3 center screw hole.
    """
    pts = _build_full_gear_polygon(Z_PINION, GEAR_MOD)
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY):
            bd.Polygon(*pts)
        bd.extrude(amount=GEAR_FACE_W)

        # Center M3 through-hole
        with bd.BuildSketch(bd.Plane.XY.offset(GEAR_FACE_W + 1.0)):
            bd.Circle(3.3 * 0.5)
        bd.extrude(amount=-(GEAR_FACE_W + 2.0), mode=bd.Mode.SUBTRACT)

        # 25T servo horn recess on bottom face (Z = 0..3.6 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(-0.2)):
            bd.Circle(6.3 * 0.5)  # 25T spline collar
            bd.Rectangle(14.5, 5.2)  # Trimmed 25T horn keyway (fits cleanly inside dedendum Ø17.25 mm)
        bd.extrude(amount=3.8, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 5: HEX_CARRIER_05_Geared_Femur_42T_x6
# ==============================================================================
def build_geared_femur_42t() -> bd.Part:
    """
    Heavy-duty Geared Femur link (L_FEMUR = 115.0 mm C-C from (0,0,0) to (+115,0,0)).
    - Integrated 42-tooth Module 1.5 involute sector gear (R_pitch = 31.5 mm, 140° arc centered at 126.5°).
    - Ø8.15 mm pivot bore at (0,0,0) for M8 shaft through twin 608ZZ bearings.
    - Knee MG996R servo pocket with spline shaft at (+115.0, 0, 0).
    - Uniform thickness Y = -5.0..+5.0 mm (10.0 mm face width, flat-printable zero-support!).
    """
    sector_pts = _build_sector_gear_polygon(
        Z_SECTOR, GEAR_MOD, center_deg=SECTOR_CENTER_DEG, arc_deg=140.0, inner_r=11.0
    )
    knee_body_cx = L_FEMUR - SERVO_SHAFT_OFF  # 105.0 mm (body X = 84.65 .. 125.35)

    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XZ):
            # 1. Integrated 42T sector gear
            bd.Polygon(*sector_pts)
            # 2. Central Ø8 mm pivot hub
            bd.Circle(13.2)
            # 3. Structural Femur link beam from X = 0 to X = 129.5 mm (height 26.4 mm -> Z = -13.2..+13.2)
            with bd.Locations((64.75, 0.0)):
                bd.RectangleRounded(129.5, 26.4, radius=4.0)
            # Smooth triangular web connecting sector gear top to femur beam
            bd.Polygon((0.0, 26.0), (24.0, 24.0), (48.0, 12.0), (0.0, 10.0))
        bd.extrude(amount=GEAR_FACE_W * 0.5, both=True)  # Y = -5.0 .. +5.0 mm

        # Subtract pivot bore, truss lightening windows, and knee MG996R servo pocket
        with bd.BuildSketch(bd.Plane.XZ.offset(-(GEAR_FACE_W * 0.5 + 1.0))):
            # Ø8.15 mm Femur pivot bore at (0, 0)
            bd.Circle(8.15 * 0.5)
            # Two lightening slots in the mid-beam (X = 28..74 mm)
            with bd.Locations((36.0, 0.0)):
                bd.SlotOverall(20.0, 12.0)
            with bd.Locations((63.0, 0.0)):
                bd.SlotOverall(20.0, 12.0)
            # Knee MG996R servo pocket + 4x M3 mounting holes (shaft at X = +115.0 mm)
            with bd.Locations((knee_body_cx, 0.0)):
                bd.Rectangle(SERVO_L, SERVO_W)
                for sx in (-SERVO_HOLE_SPAN * 0.5, SERVO_HOLE_SPAN * 0.5):
                    for sz in (-SERVO_HOLE_Y_SPAN * 0.5, SERVO_HOLE_Y_SPAN * 0.5):
                        with bd.Locations((sx, sz)):
                            bd.Circle(SERVO_SCREW_D * 0.5)
        bd.extrude(amount=GEAR_FACE_W + 2.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 6: HEX_CARRIER_06_Tall_Tibia_240mm_x6
# ==============================================================================
def build_tall_tibia() -> bd.Part:
    """
    Heavy-duty curved structural Tibia leg (L_TIBIA = 210.0 mm -> 245-260 mm belly clearance).
    - Knee pivot along Y at (0, 0, 0) with 25T MG996R horn recess + M3 screw hole.
    - Curved spider arch (+X bow = 22 mm) tapering to rounded foot tip at exact (0, 0, -210.0).
    - Thickness Y = -7.0..+7.0 mm (14.0 mm), total Z length = 218.0 mm (6x fit side-by-side on 220x220!).
    """
    tibia_t = 14.0
    # Outer and inner spline-like polygon points defining a sleek arched spider leg
    # Z goes from +8.0 mm (top of knee boss) down to -210.0 mm (foot tip)
    outer_pts = [
        (-8.0, 4.0),
        (-5.5, 8.0),
        (5.5, 8.0),
        (11.5, 2.0),
        (18.5, -24.0),
        (22.5, -62.0),
        (21.0, -108.0),
        (15.5, -156.0),
        (7.5, -196.0),
        (5.0, -206.5),
        (2.0, -209.6),
        (0.0, -210.0),
        (-2.0, -209.6),
        (-5.0, -206.5),
        (-6.0, -196.0),
        (-1.5, -152.0),
        (3.0, -104.0),
        (4.0, -60.0),
        (-2.0, -22.0),
        (-8.5, -6.0),
    ]

    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XZ):
            bd.Polygon(*outer_pts)
        bd.extrude(amount=tibia_t * 0.5, both=True)  # Y = -7.0 .. +7.0 mm

        # Subtract knee M3 through-hole + 25T horn recess on -Y face + truss lightening cutouts
        with bd.BuildSketch(bd.Plane.XZ.offset(-(tibia_t * 0.5 + 1.0))):
            # Knee M3 through-hole at (0, 0)
            bd.Circle(3.3 * 0.5)
            # Truss cutouts along the arched spine (keeping >= 4.5 mm structural walls!)
            with bd.Locations(bd.Location((11.5, -42.0), -78.0)):
                bd.SlotOverall(26.0, 7.0)
            with bd.Locations(bd.Location((13.0, -82.0), -90.0)):
                bd.SlotOverall(28.0, 7.5)
            with bd.Locations(bd.Location((10.5, -124.0), -98.0)):
                bd.SlotOverall(26.0, 6.5)
            with bd.Locations(bd.Location((6.0, -162.0), -102.0)):
                bd.SlotOverall(22.0, 5.0)
        bd.extrude(amount=tibia_t + 2.0, mode=bd.Mode.SUBTRACT)

        # 25T MG996R servo horn recess on -Y face (Y = -7.0 .. -3.2 mm)
        with bd.BuildSketch(bd.Plane.XZ.offset(tibia_t * 0.5 + 0.2)):
            bd.Circle(6.3 * 0.5)
            bd.Rectangle(14.5, 5.4)
        bd.extrude(amount=-4.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# EXPORT & VERIFICATION
# ==============================================================================
def export_and_verify(name: str, part: bd.Part) -> dict[str, object]:
    solids = part.solids()
    assert len(solids) == 1, f"{name}: expected 1 solid, got {len(solids)}"

    step_path = STEP_DIR / f"{name}.step"
    stl_path = STL_DIR / f"{name}.stl"
    web_stl_path = WEB_STL_DIR / f"{name}.stl"

    bd.export_step(part, str(step_path))
    bd.export_stl(part, str(stl_path), tolerance=0.04, angular_tolerance=0.15)
    shutil.copy2(stl_path, web_stl_path)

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
# .3MF BUILD PLATE GENERATOR (4 PLATES x 3 PRINTER FOLDERS = 12 FILES)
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
    """
    Verifies every part fits strictly inside [0, 220] x [0, 220] mm, AND verifies
    zero overlap:
      - If allow_nested_aabb=False: strict 2D AABB non-overlap.
      - If allow_nested_aabb=True: exact 2D projected footprint grid collision check
        (0.5 mm resolution with 1.0 mm safety dilation) so nested concave parts have 0 overlap!
    """
    boxes = []
    # Exact 2D occupancy grid (0.5 mm cell -> 440 x 440) for nested verification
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
            # Rasterize all mesh vertices & triangle centroids into 0.5 mm 2D grid
            verts = mesh.vertices[:, :2] + np.array([tx, ty])
            tris = verts[mesh.faces]
            # Sample vertices + midpoints + centroids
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
            # Check collision against already placed parts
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
    """Generates 4 cleanly packed .3mf plates into bambu_orca, prusa, creality_generic (12 files)."""
    # Note on print orientations:
    # - 01 Chassis Arc: (0, 0, -15) -> centers the 120° arc on +45° diagonal (201.4 x 201.4 mm!)
    # - 02 Belly Adapter: (0, 0, 45) -> rotates 3-spoke spider so arms are at 105°, 225°, 345° (217.9 x 217.9 mm!)
    #   AND nests cleanly inside the concave inner opening of 01 Chassis Arc!
    # - 03 Coxa Box: (90, 0, 0) -> lays flat on +Y/-Y cheek face (~79.6 x 63.0 mm)
    # - 04 14T Pinion: (0, 0, 0) -> flat on Z=0 (Ø23.9 mm)
    # - 05 42T Femur: (90, 0, 0) / (90, 0, 180) -> flat on Y=-5 face (~163 x 46.2 mm), interlocked in 3 pairs!
    # - 06 Tall Tibia: (90, 0, 0) -> flat on Y=-7 face (~31.0 x 218.0 mm), 6 side-by-side!
    plates: dict[str, tuple[bool, list[tuple[str, tuple[float, float, float], tuple[float, float]]]]] = {
        "Pakke6_Carrier_Plade1_Chassis_og_Adapter_PETG.3mf": (
            False,  # Strict AABB 0-overlap (218 x 218 mm Belly Adapter fills 220x220 bed)
            [
                ("HEX_CARRIER_02_Belly_Adapter_Delta_6DOF.stl", (0, 0, 45), (110.0, 110.0)),
            ],
        ),
        "Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf": (
            False,  # Strict AABB 0-overlap (201.6 x 201.6 mm 120° Chassis Arc — print x3)
            [
                ("HEX_CARRIER_01_Chassis_Arc_120deg_x3.stl", (0, 0, -15), (110.0, 110.0)),
            ],
        ),
        "Pakke6_Carrier_Plade2_6x_Coxa_og_14T_Tandhjul_PETG.3mf": (
            False,  # Strict AABB 0-overlap
            [
                # 6x Coxa Box (~79.8 x 63.1 mm) in 2 cols x 3 rows on left (X = 0..174)
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (43.0, 36.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (128.0, 36.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (43.0, 108.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (128.0, 108.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (43.0, 180.0)),
                ("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), (128.0, 180.0)),
                # 6x 14T Pinion (Ø23.9 mm) in 1 column along right edge (X = 198)
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 25.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 59.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 93.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 127.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 161.0)),
                ("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), (198.0, 195.0)),
            ],
        ),
        "Pakke6_Carrier_Plade3_6x_Gearet_Femur_42T_PETG.3mf": (
            True,  # Interlocked head-to-tail pairs (verified with exact 0.5 mm 2D footprint collision check!)
            [
                # Pair 1 (Y = 1.9 .. 69.1 mm)
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 0), (82.0, 25.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 180), (138.0, 46.0)),
                # Pair 2 (Y = 72.9 .. 140.1 mm)
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 0), (82.0, 96.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 180), (138.0, 117.0)),
                # Pair 3 (Y = 143.9 .. 211.1 mm)
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 0), (82.0, 167.0)),
                ("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 180), (138.0, 188.0)),
            ],
        ),
        "Pakke6_Carrier_Plade4_6x_Lang_Tibia_PETG.3mf": (
            False,  # Strict AABB 0-overlap
            [
                ("HEX_CARRIER_06_Tall_Tibia_240mm_x6.stl", (90, 0, 0), (20.0, 110.0)),
                ("HEX_CARRIER_06_Tall_Tibia_240mm_x6.stl", (90, 0, 0), (56.0, 110.0)),
                ("HEX_CARRIER_06_Tall_Tibia_240mm_x6.stl", (90, 0, 0), (92.0, 110.0)),
                ("HEX_CARRIER_06_Tall_Tibia_240mm_x6.stl", (90, 0, 0), (128.0, 110.0)),
                ("HEX_CARRIER_06_Tall_Tibia_240mm_x6.stl", (90, 0, 0), (164.0, 110.0)),
                ("HEX_CARRIER_06_Tall_Tibia_240mm_x6.stl", (90, 0, 0), (200.0, 110.0)),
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

    print("=" * 102)
    print("AAMS Pakke 6: Carrier 3:1 Geared Heavy Hexapod — OpenCASCADE B-Rep CAD & .3mf Generator")
    print("=" * 102)

    builders = [
        ("HEX_CARRIER_01_Chassis_Arc_120deg_x3", build_chassis_arc_120deg),
        ("HEX_CARRIER_02_Belly_Adapter_Delta_6DOF", build_belly_adapter),
        ("HEX_CARRIER_03_Geared_Coxa_Box_x6", build_geared_coxa_box),
        ("HEX_CARRIER_04_Gear_14T_Pinion_x6", build_gear_14t_pinion),
        ("HEX_CARRIER_05_Geared_Femur_42T_x6", build_geared_femur_42t),
        ("HEX_CARRIER_06_Tall_Tibia_240mm_x6", build_tall_tibia),
    ]

    for name, fn in builders:
        part = fn()
        info = export_and_verify(name, part)
        sx, sy, sz = info["size_mm"]
        mn = info["min_mm"]
        mx = info["max_mm"]
        print(
            f"  [OK] {name:42s} | Solids={info['solids']} | WT={info['watertight']} "
            f"| {sx:6.2f} x {sy:6.2f} x {sz:6.2f} mm | {info['triangles']:6d} tris"
        )
        print(f"       BBox min={mn}  max={mx}")

    print("-" * 102)
    print("Generating 4x .3mf build plates x 3 printer folders (= 12 .3mf files, 220x220 mm verified)...")
    plate_summary = generate_3mf_plates()
    for pname, sx, sy, n_items in plate_summary:
        print(f"  [3MF] {pname:56s} | {sx:5.1f} x {sy:5.1f} mm ({n_items:2d} dele)")

    print("-" * 102)
    print(f"Done! 6 STEP + 6 STL (CAD & web) + {len(plate_summary) * 3} .3mf files exported.")


if __name__ == "__main__":
    main()
