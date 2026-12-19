#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 7: 6-DOF Stewart Platform (Industriel Hexapod — 6-RUS & 6-UPS)
100% Ren OpenCASCADE B-Rep (build123d) CAD-Generator
==============================================================================
Genererer 8 vandtætte enkelt-solid (Solids=1) .step og binære .stl-dele
inspireret af klassisk Physik Instrumente (PI) scalloped industriel hexapod:

  1. STEW_01_Base_Plate                (PETG, Ø212 x 24 mm, R_BASE=92 mm)
  2. STEW_02_Top_Platform              (PETG, Ø176 x 16 mm, Ø50 hul, R_PLAT=72 mm)
  3. STEW_03_Servo_Crank_Arm_x6        (PETG, L_CRANK=30,0 mm C-C, bolted metal horn seat)
  4. STEW_04_RUS_Strut_Rod_x6          (PETG, L=116,0 mm langs +Z -> 148 mm C-C)
  5. STEW_05_UPS_Actuator_Cylinder_x6  (PETG, Ø26 x 92 mm langs +Z, side-gland)
  6. STEW_06_UPS_Actuator_Piston_x6    (PETG, Ø18 x 82 mm langs +Z, clevis-øje)
  7. STEW_07_Universal_Joint_Clevis_x12(PETG, 22 x 18 x 20 mm, M3 krydspind)
  8. STEW_08_Base_Electronics_Cover    (PLA+, Ø126 x 6 mm, ventileret dæksel)

Eksporterer til:
  - machines/07_stewart_hexapod/03_cad_and_drawings/step/
  - machines/07_stewart_hexapod/03_cad_and_drawings/stl/
  - web/public/models/stewart/
"""

from __future__ import annotations

import math
from pathlib import Path

import build123d as bd
import numpy as np
import trimesh
import yaml

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent
PARAMS_PATH = GEN_DIR / "stewart_params.yaml"

STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "stl"
# Package-local exports only.
DELTA_Z = float(yaml.safe_load(PARAMS_PATH.read_text())["kinematics"]["z_home_mm"])
LOWER_PIVOT_Z = 34.0
TOP_UNDERSIDE_Z = LOWER_PIVOT_Z + DELTA_Z + 13.0

# Load parameters
with PARAMS_PATH.open("r", encoding="utf-8") as fh:
    PARAMS = yaml.safe_load(fh)

KIN = PARAMS["kinematics"]
R_BASE = float(KIN["base_radius_mm"])                # 92.0 mm
R_PLAT = float(KIN["platform_radius_mm"])            # 72.0 mm
BASE_HALF_ANG = float(KIN["base_pair_half_angle_deg"])      # 11.0 deg
PLAT_HALF_ANG = float(KIN["platform_pair_half_angle_deg"])  # 14.0 deg
CENTER_APERTURE_DIA = float(KIN["center_aperture_dia_mm"])  # 50.0 mm
L_CRANK = float(KIN["rus_crank_length_mm"])          # 30.0 mm

# Anchor angles (exact for Blender & Three.js 6-DOF Stewart IK)
BASE_ANGLES_DEG = [
    c + s * BASE_HALF_ANG
    for c in (0.0, 120.0, 240.0)
    for s in (-1.0, 1.0)
]  # [-11, +11, 109, 131, 229, 251]

PLAT_ANGLES_DEG = [
    c + s * PLAT_HALF_ANG
    for c in (60.0, 180.0, 300.0)
    for s in (-1.0, 1.0)
]  # [46, 74, 166, 194, 286, 314]


def _pt(r: float, deg: float) -> tuple[float, float]:
    rad = math.radians(deg)
    return (r * math.cos(rad), r * math.sin(rad))


def _bevel_cutter(r_outer: float, bevel: float, z_top: float) -> bd.Shape:
    """Hollow conical bevel cutter that chamfers the outer top rim at z_top."""
    z0 = z_top - bevel
    outer = bd.Pos(0, 0, z0) * bd.Solid.make_cylinder(r_outer + 12.0, bevel + 1.0)
    inner = bd.Pos(0, 0, z0) * bd.Solid.make_cone(
        r_outer + 0.05, r_outer - bevel - 0.95, bevel + 1.0
    )
    return outer - inner


def _ensure_single_solid(part: bd.Part | bd.Solid, name: str) -> bd.Part:
    solids = part.solids()
    assert len(solids) == 1, f"{name}: expected 1 solid, got {len(solids)}"
    return part


# =============================================================================
# 1. STEW_01_Base_Plate (PETG, Ø212 x 24 mm, R_BASE = 92 mm)
# =============================================================================
def build_stew_01_base_plate() -> bd.Part:
    """
    Local frame:
      Origin (0, 0, 0) at center of bottom face (Z = 0 sits flat on print bed).
      Top deck at Z = 24.0 mm.
      6x base anchor pockets at R_BASE = 92.0 mm, angles [-11, 11, 109, 131, 229, 251] deg.
      Central recessed electronics bay (Ø118 mm, Z = 4..18 mm) + Ø127 mm cover rebate (Z = 18..24 mm).
    """
    h_base = 24.0
    r_main = 105.5  # Main circular body Ø211 mm (>=2,1 mm væg uden for 18,6 mm klevis-lommer) før ører & scallops

    with bd.BuildPart() as bp:
        # Main stepped cylindrical body (Z = 0..24 mm)
        bd.Cylinder(
            radius=r_main,
            height=h_base,
            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
        )

        # 6x outer M5 table-mounting ears (Z = 0..8.0 mm) at lobe shoulders
        # Ear centers at R = 98.5 mm with R_ear = 7.5 mm -> max radius 106.0 mm (Ø212.0 mm <= 220 mm)
        ear_angles = [c + s * 29.0 for c in (0.0, 120.0, 240.0) for s in (-1.0, 1.0)]
        for ang in ear_angles:
            ex, ey = _pt(98.5, ang)
            with bd.Locations((ex, ey, 0.0)):
                bd.Cylinder(
                    radius=7.5,
                    height=8.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                )
            # Blending neck into main cylinder
            nx, ny = _pt(93.0, ang)
            with bd.Locations(bd.Location((nx, ny, 0.0), (0, 0, ang))):
                bd.Box(
                    12.0,
                    15.0,
                    8.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                )

        # 3 graceful concave side scallops at 60, 180, 300 deg (PI Hexapod silhouette)
        for sc_ang in (60.0, 180.0, 300.0):
            sx, sy = _pt(136.0, sc_ang)
            with bd.Locations((sx, sy, -1.0)):
                bd.Cylinder(
                    radius=50.0,
                    height=h_base + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Top outer bevel ring (clean machined industrial chamfer)
        bd.insert(_bevel_cutter(r_main, 1.0, h_base), mode=bd.Mode.SUBTRACT)

        # 6x M5 table mounting through-holes in ears
        for ang in ear_angles:
            ex, ey = _pt(98.5, ang)
            with bd.Locations((ex, ey, -1.0)):
                bd.Cylinder(
                    radius=2.7,
                    height=12.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Central recessed electronics bay (Z = 4.0..24.0 mm, Ø118.0 mm)
        with bd.Locations((0.0, 0.0, 4.0)):
            bd.Cylinder(
                radius=59.0,
                height=h_base,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # Stepped cover rebate for STEW_08 (Ø127.0 mm, Z = 18.0..24.0 mm)
        with bd.Locations((0.0, 0.0, 18.0)):
            bd.Cylinder(
                radius=63.5,
                height=8.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # 6x internal M3 cover-screw bosses at R = 59.0 mm (30, 90, 150, 210, 270, 330 deg)
        for c_ang in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0):
            bx, by = _pt(59.0, c_ang)
            with bd.Locations((bx, by, 3.0)):
                bd.Cylinder(
                    radius=4.5,
                    height=15.0,  # embedded 1 mm into floor, top at Z = 18.0 mm
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                )

        # Subtract M3 pilot bores in the 6 cover screw bosses
        for c_ang in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0):
            bx, by = _pt(59.0, c_ang)
            with bd.Locations((bx, by, 8.0)):
                bd.Cylinder(
                    radius=1.55,
                    height=12.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Internal elevated PCB mounting bosses (Z = 3..7 mm, embedded 1 mm into floor)
        pcb_bosses = [
            # ESP32 DevKit V1 (48 x 24 mm) centered at (0, +24)
            (-24.0, 12.0), (24.0, 12.0), (-24.0, 36.0), (24.0, 36.0),
            # PCA9685 (56 x 19 mm) centered at (0, -22)
            (-28.0, -31.5), (28.0, -31.5), (-28.0, -12.5), (28.0, -12.5),
            # MPU6050 IMU centered at (0, 0) (15.5 mm spacing)
            (-7.75, 0.0), (7.75, 0.0),
        ]
        for px, py in pcb_bosses:
            with bd.Locations((px, py, 3.0)):
                bd.Cylinder(
                    radius=3.2,
                    height=4.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                )
        for px, py in pcb_bosses:
            with bd.Locations((px, py, 2.5)):
                bd.Cylinder(
                    radius=1.25,
                    height=6.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Rear cable exit slot at 180 deg (through scalloped wall into bay, Z = 5..17 mm)
        # Højde 11,3 mm (Z = 5,0..16,3) => 1,7 mm bro under dæksel-falsen (Z = 18) — min. vægtykkelse >= 1,65 mm
        with bd.Locations((-74.0, 0.0, 5.0)):
            bd.Box(
                36.0,
                22.0,
                11.3,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # 6x precision clevis / servo anchor pockets at R_BASE = 92.0 mm
        # Angles: [-11, +11, 109, 131, 229, 251] deg
        for ang in BASE_ANGLES_DEG:
            ax, ay = _pt(R_BASE, ang)
            # Top precision clevis seating pocket (22.6 x 18.6 mm, depth 3.0 mm -> seat at Z = 21.0 mm)
            with bd.Locations(bd.Location((ax, ay, 21.0), (0, 0, ang))):
                bd.Box(
                    18.6,
                    22.6,
                    4.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )
            # Central M4 through-bore at exact (ax, ay)
            with bd.Locations((ax, ay, -1.0)):
                bd.Cylinder(
                    radius=2.15,
                    height=h_base + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )
            # 2x flanking M3 mounting holes (tangential ±7.0 mm) for clevis / servo bracket
            for dt in (-7.0, 7.0):
                rad = math.radians(ang)
                tx = ax - dt * math.sin(rad)
                ty = ay + dt * math.cos(rad)
                with bd.Locations((tx, ty, -1.0)):
                    bd.Cylinder(
                        radius=1.65,
                        height=h_base + 2.0,
                        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                        mode=bd.Mode.SUBTRACT,
                    )
            # Radial servo wire channel from pocket into central electronics bay (Z = 11..18 mm)
            cx_ch, cy_ch = _pt(75.0, ang)
            with bd.Locations(bd.Location((cx_ch, cy_ch, 11.0), (0, 0, ang))):
                bd.Box(
                    34.0,
                    7.0,
                    7.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

    return _ensure_single_solid(bp.part, "STEW_01_Base_Plate")


# =============================================================================
# 2. STEW_02_Top_Platform (PETG, Ø176 x 16 mm, Ø50 aperture, R_PLAT = 72 mm)
# =============================================================================
def build_stew_02_top_platform() -> bd.Part:
    """
    Local frame:
      Origin (0, 0, 0) at center of flat bottom face (Z = 0 sits flat on print bed).
      Top optical breadboard surface at Z = 16.0 mm.
      Central through-aperture Ø50.0 mm.
      6x underside clevis/ball-joint anchor bosses at R_PLAT = 72.0 mm,
      angles [46, 74, 166, 194, 286, 314] deg.
    """
    h_plat = 16.0
    r_outer = 88.0  # Ø176.0 mm

    with bd.BuildPart() as bp:
        # Main circular platform body (Z = 0..16.0 mm)
        bd.Cylinder(
            radius=r_outer,
            height=h_plat,
            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
        )

        # 3 graceful concave side scallops at 0, 120, 240 deg (60 deg offset from base!)
        for sc_ang in (0.0, 120.0, 240.0):
            sx, sy = _pt(114.0, sc_ang)
            with bd.Locations((sx, sy, -1.0)):
                bd.Cylinder(
                    radius=40.0,
                    height=h_plat + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Subtle top perimeter bevel (Z = 14.5..16.0 mm)
        bd.insert(_bevel_cutter(r_outer, 1.5, h_plat), mode=bd.Mode.SUBTRACT)

        # Central Ø50.0 mm through-aperture
        with bd.Locations((0.0, 0.0, -1.0)):
            bd.Cylinder(
                radius=CENTER_APERTURE_DIA / 2.0,
                height=h_plat + 2.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # Optical breadboard inner ring: 8x M4 (Ø4.3 mm) at R = 36.0 mm
        for i in range(8):
            hx, hy = _pt(36.0, i * 45.0)
            with bd.Locations((hx, hy, -1.0)):
                bd.Cylinder(
                    radius=2.15,
                    height=h_plat + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Optical breadboard outer ring: 12x M3 (Ø3.3 mm) at R = 52.0 mm
        for i in range(12):
            hx, hy = _pt(52.0, i * 30.0)
            with bd.Locations((hx, hy, -1.0)):
                bd.Cylinder(
                    radius=1.65,
                    height=h_plat + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # 3x aerospace CNC-style top lightening pockets at 0, 120, 240 deg (Z = 10..16 mm)
        for p_ang in (0.0, 120.0, 240.0):
            px, py = _pt(63.0, p_ang)
            with bd.Locations(bd.Location((px, py, 10.0), (0, 0, p_ang))):
                bd.Box(
                    12.0,
                    22.0,
                    8.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # 6x underside ball-joint / Cardan clevis mounting bores at R_PLAT = 72.0 mm
        # Angles: [46, 74, 166, 194, 286, 314] deg
        for ang in PLAT_ANGLES_DEG:
            ax, ay = _pt(R_PLAT, ang)
            # Central M4 through-bore + top counterbore (Ø7.4 mm, Z = 11.5..16.0 mm)
            with bd.Locations((ax, ay, -1.0)):
                bd.Cylinder(
                    radius=2.15,
                    height=h_plat + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )
            with bd.Locations((ax, ay, 11.5)):
                bd.Cylinder(
                    radius=3.7,
                    height=6.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )
            # 2x flanking M3 anti-rotation / clevis mounting holes (tangential ±7.0 mm)
            rad = math.radians(ang)
            for dt in (-7.0, 7.0):
                tx = ax - dt * math.sin(rad)
                ty = ay + dt * math.cos(rad)
                with bd.Locations((tx, ty, -1.0)):
                    bd.Cylinder(
                        radius=1.65,
                        height=h_plat + 2.0,
                        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                        mode=bd.Mode.SUBTRACT,
                    )

    return _ensure_single_solid(bp.part, "STEW_02_Top_Platform")


# =============================================================================
# 3. STEW_03_Servo_Crank_Arm_x6 (PETG, L_CRANK = 30.0 mm C-C)
# =============================================================================
def build_stew_03_servo_crank_arm() -> bd.Part:
    """
    Local frame:
      Origin (0, 0, 0) at metal horn rotation center, bottom face on Z = 0.
      Arm extends along +X to M3 ball-joint ear at (+30.0, 0, 0).
      Height Z = 0..8.0 mm. Prints flat on Z = 0 with 0% support.
    """
    h_hub = 8.0
    h_arm = 6.0

    with bd.BuildPart() as bp:
        # Flat Ø25 mm seat for a separate 25T aluminium disc horn
        bd.Cylinder(
            radius=12.5,
            height=h_hub,
            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
        )

        # M3 ball-joint ear at (+L_CRANK, 0)
        with bd.Locations((L_CRANK, 0.0, 0.0)):
            bd.Cylinder(
                radius=5.2,
                height=h_hub,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )

        # Tapered crank beam connecting (0,0) to (+30,0)
        with bd.BuildSketch(bd.Plane.XY) as sk:
            pts = [
                (0.0, 6.8),
                (L_CRANK, 4.8),
                (L_CRANK, -4.8),
                (0.0, -6.8),
            ]
            bd.Polygon(*pts, align=None)
        bd.extrude(sk.sketch, amount=h_arm)

        # Central lightening slot
        with bd.Locations((15.5, 0.0, -1.0)):
            bd.Box(
                11.0,
                3.8,
                h_hub + 2.0,  # gennemgående (ingen 1,0 mm hud over navet)
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # Four M3 clearance holes on Ø16 mm BCD, at 45/135/225/315 deg.
        # Specify this exact pattern when purchasing the Ø25 mm 25T aluminium horn.
        for angle in (45.0, 135.0, 225.0, 315.0):
            x, y = _pt(8.0, angle)
            with bd.Locations((x, y, -1.0)):
                bd.Cylinder(radius=1.6, height=10.0,
                            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                            mode=bd.Mode.SUBTRACT)
        # Ø7.4 through clearance for the servo retaining screw/tool; no printed spline.
        with bd.Locations((0.0, 0.0, -1.0)):
            bd.Cylinder(radius=3.7, height=10.0,
                        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                        mode=bd.Mode.SUBTRACT)

        # M3 ball-joint ear bore (Ø3.2 mm) at (+30.0, 0)
        with bd.Locations((L_CRANK, 0.0, -1.0)):
            bd.Cylinder(
                radius=1.6,
                height=h_hub + 2.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

    return _ensure_single_solid(bp.part, "STEW_03_Servo_Crank_Arm_x6")


# =============================================================================
# 4. STEW_04_RUS_Strut_Rod_x6 (PETG, L = 116.0 mm along +Z -> 148 mm C-C)
# =============================================================================
def build_stew_04_rus_strut_rod() -> bd.Part:
    """
    Local frame:
      Kinematic axis along +Z from Z = 0.0 to Z = 116.0 mm (centered at X = 0, Y = 0).
      M3 heat-set insert bores (Ø4.2 x 9.0 mm) at both ends (Z = 0 and Z = 116.0 mm).
      With 2x POS3 M3 rod ends (+16 mm each end) -> exact 148.0 mm C-C strut length!
      Octagonal cross-section (NV 9.0 mm) so it prints completely flat on bed when
      rotated RY = 90 deg in .3mf (0% support, maximum axial strength).
    """
    length = 116.0
    r_oct = 4.85  # Across flats ~9.0 mm

    with bd.BuildPart() as bp:
        # Main octagonal rod body along +Z
        with bd.BuildSketch(bd.Plane.XY) as sk:
            bd.RegularPolygon(radius=r_oct, side_count=8, rotation=22.5)
        bd.extrude(sk.sketch, amount=length)

        # Reinforced end collars (Z = 0..12 mm and Z = 104..116 mm)
        for z0 in (0.0, length - 12.0):
            with bd.BuildSketch(bd.Plane.XY.offset(z0)) as sk_end:
                bd.RegularPolygon(radius=5.4, side_count=8, rotation=22.5)
            bd.extrude(sk_end.sketch, amount=12.0)

        # Central turnbuckle wrench hex collar (Z = 52..64 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(52.0)) as sk_mid:
            bd.RegularPolygon(radius=5.6, side_count=8, rotation=22.5)
        bd.extrude(sk_mid.sketch, amount=12.0)

        # M3 heat-set insert bores (Ø4.2 mm, depth 10.0 mm) at both ends
        with bd.Locations((0.0, 0.0, -0.5)):
            bd.Cylinder(
                radius=2.1,
                height=10.5,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )
        with bd.Locations((0.0, 0.0, length - 10.0)):
            bd.Cylinder(
                radius=2.1,
                height=10.5,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

    return _ensure_single_solid(bp.part, "STEW_04_RUS_Strut_Rod_x6")


# =============================================================================
# 5. STEW_05_UPS_Actuator_Cylinder_x6 (PETG, Ø26 x 92 mm along +Z)
# =============================================================================
def build_stew_05_ups_actuator_cylinder() -> bd.Part:
    """
    Local frame:
      Kinematic axis along +Z from Z = 0.0 to Z = 92.0 mm (centered at X = 0, Y = 0).
      Lower universal-joint clevis mounting face at Z = 0.0 (mating with STEW_07).
      Ø26.0 mm stepped PI-style cylindrical outer barrel, internal Ø18.6 mm bore for STEW_06.
      Side cable gland boss on +X at Z = 18.0 mm with 45-deg self-supporting gusset.
      Prints upright on Z = 0 with 0% support!
    """
    length = 92.0

    with bd.BuildPart() as bp:
        # Lower clevis mounting base (Z = 0..14 mm, Ø24.0 mm)
        bd.Cylinder(
            radius=12.0,
            height=14.0,
            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
        )
        # Main stepped barrel (Z = 14..78 mm, Ø26.0 mm)
        with bd.Locations((0.0, 0.0, 14.0)):
            bd.Cylinder(
                radius=13.0,
                height=64.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )
        # Upper guide/wiper collar (Z = 78..92 mm, Ø24.0 mm tapering slightly at top)
        with bd.Locations((0.0, 0.0, 78.0)):
            bd.Cylinder(
                radius=12.0,
                height=11.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )
        with bd.Locations((0.0, 0.0, 89.0)):
            bd.Cone(
                bottom_radius=12.0,
                top_radius=11.2,  # væg mod Ø18,6 boring = 1,9 mm (>= 1,65)
                height=3.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )

        # 3x PI-style circumferential grip/cooling grooves on main barrel
        for z_gr in (30.0, 46.0, 62.0):
            with bd.Locations((0.0, 0.0, z_gr)):
                outer_ring = bd.Cylinder(
                    radius=13.5,
                    height=2.2,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.PRIVATE,
                )
                inner_ring = bd.Cylinder(
                    radius=12.2,
                    height=2.4,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.PRIVATE,
                )
                bd.insert(outer_ring - inner_ring, mode=bd.Mode.SUBTRACT)

        # Side cable gland boss at +X, Z = 18.0 mm with 45-deg self-supporting gusset below
        with bd.Locations(bd.Location((11.0, 0.0, 18.0), (0, 90, 0))):
            bd.Cylinder(
                radius=5.0,
                height=7.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )
        # 45-deg gusset under cable gland boss (from Z = 8 to Z = 18 mm)
        with bd.BuildSketch(bd.Plane.XZ) as sk_gus:
            bd.Polygon(
                (11.0, 8.0),
                (18.0, 15.0),
                (18.0, 18.0),
                (11.0, 18.0),
                align=None,
            )
        bd.extrude(sk_gus.sketch, amount=7.0, both=True)

        # Internal telescopic bore (Ø18.6 mm, Z = 14..93 mm) for Ø18.0 mm piston
        with bd.Locations((0.0, 0.0, 14.0)):
            bd.Cylinder(
                radius=9.3,
                height=length - 12.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # Lower M4 mounting bore at (0, 0, 0) + 2x M3 anti-rotation holes
        with bd.Locations((0.0, 0.0, -1.0)):
            bd.Cylinder(
                radius=2.15,
                height=16.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )
        for dx_h in (-7.0, 7.0):
            with bd.Locations((dx_h, 0.0, -1.0)):
                bd.Cylinder(
                    radius=1.6,
                    height=12.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # Side cable pass-through bore (Ø5.0 mm along +X at Z = 18.0 mm)
        with bd.Locations(bd.Location((7.0, 0.0, 18.0), (0, 90, 0))):
            bd.Cylinder(
                radius=2.5,
                height=14.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

    return _ensure_single_solid(bp.part, "STEW_05_UPS_Actuator_Cylinder_x6")


# =============================================================================
# 6. STEW_06_UPS_Actuator_Piston_x6 (PETG, Ø18 x 82 mm along +Z)
# =============================================================================
def build_stew_06_ups_actuator_piston() -> bd.Part:
    """
    Local frame:
      Kinematic axis along +Z from Z = 0.0 to Z = 82.0 mm (centered at X = 0, Y = 0).
      Ø18.0 mm telescopic sleeve (Z = 0..56 mm), conical taper (Z = 56..66 mm),
      upper clevis tongue/eye (Z = 66..82 mm) with M3 cross-pin bore along Y at Z = 76.0 mm.
      Prints upright on Z = 0 with 0% support!
    """
    with bd.BuildPart() as bp:
        # Telescopic piston sleeve (Ø18.0 mm, Z = 0..56 mm)
        bd.Cylinder(
            radius=9.0,
            height=56.0,
            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
        )
        # Conical transition (Z = 56..66 mm, Ø18 -> Ø12 mm, ~73 deg from horizontal -> 0% support)
        with bd.Locations((0.0, 0.0, 56.0)):
            bd.Cone(
                bottom_radius=9.0,
                top_radius=6.0,
                height=10.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )
        # Upper clevis tongue neck (12.0 x 7.6 mm, Z = 65..76 mm)
        with bd.Locations((0.0, 0.0, 65.0)):
            bd.Box(
                12.0,
                7.6,
                11.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
            )
        # Rounded upper clevis eye centered at Z = 76.0 mm (top at Z = 82.0 mm)
        with bd.Locations(bd.Location((0.0, 0.0, 76.0), (90, 0, 0))):
            bd.Cylinder(
                radius=6.0,
                height=7.6,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.CENTER),
            )

        # Internal leadscrew/rod bore from bottom (Ø10.4 mm, Z = 0..52 mm)
        with bd.Locations((0.0, 0.0, -1.0)):
            bd.Cylinder(
                radius=5.2,
                height=53.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # Upper M3 cross-pin bore along Y-axis at Z = 76.0 mm
        with bd.Locations(bd.Location((0.0, 0.0, 76.0), (90, 0, 0))):
            bd.Cylinder(
                radius=1.65,
                height=12.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.CENTER),
                mode=bd.Mode.SUBTRACT,
            )

    return _ensure_single_solid(bp.part, "STEW_06_UPS_Actuator_Piston_x6")


# =============================================================================
# 7. STEW_07_Universal_Joint_Clevis_x12 (PETG, 22 x 18 x 20 mm)
# =============================================================================
def build_stew_07_universal_joint_clevis() -> bd.Part:
    """
    Local frame:
      Origin (0, 0, 0) at center of bottom mounting face (Z = 0).
      Outer envelope: 22.0 (X) x 18.0 (Y) x 20.0 (Z) mm.
      Twin clevis ears along Y = ±6.5 mm with 8.2 mm center slot (mates STEW_06 7.6 mm tongue).
      M3 cross-pin bore along Y at Z = 13.0 mm.
      Prints upright on Z = 0 with 0% support!
    """
    with bd.BuildPart() as bp:
        # Base block (22 x 18 x 7 mm) with rounded vertical corners
        with bd.BuildSketch(bd.Plane.XY) as sk_base:
            bd.RectangleRounded(22.0, 18.0, radius=2.5)
        bd.extrude(sk_base.sketch, amount=7.0)

        # Twin clevis ears (each 14.0 mm wide in X, 4.9 mm thick in Y, Z = 7..13 mm + R7 top -> Z = 20 mm)
        for sy in (-6.55, 6.55):
            with bd.Locations((0.0, sy, 6.0)):
                bd.Box(
                    14.0,
                    4.9,
                    7.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                )
            with bd.Locations(bd.Location((0.0, sy, 13.0), (90, 0, 0))):
                bd.Cylinder(
                    radius=7.0,
                    height=4.9,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.CENTER),
                )

        # Central M4 vertical mounting bore
        with bd.Locations((0.0, 0.0, -1.0)):
            bd.Cylinder(
                radius=2.15,
                height=10.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # 2x flanking M3 anti-rotation holes at X = ±7.0 mm
        for dx_h in (-7.0, 7.0):
            with bd.Locations((dx_h, 0.0, -1.0)):
                bd.Cylinder(
                    radius=1.6,
                    height=10.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # M3 cross-pin bore along Y-axis at Z = 13.0 mm
        with bd.Locations(bd.Location((0.0, 0.0, 13.0), (90, 0, 0))):
            bd.Cylinder(
                radius=1.65,
                height=24.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.CENTER),
                mode=bd.Mode.SUBTRACT,
            )

    return _ensure_single_solid(bp.part, "STEW_07_Universal_Joint_Clevis_x12")


# =============================================================================
# 8. STEW_08_Base_Electronics_Cover (PLA+, Ø126 x 6 mm)
# =============================================================================
def build_stew_08_base_electronics_cover() -> bd.Part:
    """
    Local frame:
      Origin (0, 0, 0) at center of bottom face (Z = 0), top face at Z = 6.0 mm.
      Outer diameter Ø126.0 mm (drops flush into STEW_01 Ø127 mm cover rebate at Z = 18..24 mm).
      6x M3 screw holes at R = 59.0 mm (30, 90, 150, 210, 270, 330 deg),
      12x radial cooling vents + central Ø16 mm cable grommet hole.
      Prints flat on Z = 0 with 0% support!
    """
    h_cov = 6.0
    r_cov = 63.0  # Ø126.0 mm

    with bd.BuildPart() as bp:
        # Main circular cover plate (Z = 0..6.0 mm)
        bd.Cylinder(
            radius=r_cov,
            height=h_cov,
            align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
        )

        # Subtle top outer bevel
        bd.insert(_bevel_cutter(r_cov, 0.8, h_cov), mode=bd.Mode.SUBTRACT)

        # Central Ø16.0 mm cable grommet hole
        with bd.Locations((0.0, 0.0, -1.0)):
            bd.Cylinder(
                radius=8.0,
                height=h_cov + 2.0,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT,
            )

        # 6x perimeter M3 mounting holes at R = 59.0 mm (matching STEW_01 bosses)
        for c_ang in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0):
            bx, by = _pt(59.0, c_ang)
            with bd.Locations((bx, by, -1.0)):
                bd.Cylinder(
                    radius=1.7,
                    height=h_cov + 2.0,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT,
                )

        # 12x radial ventilation slots (between R = 22 mm and R = 48 mm)
        for i in range(12):
            ang = i * 30.0
            vx, vy = _pt(35.0, ang)
            with bd.Locations(bd.Location((vx, vy, -1.0), (0, 0, ang))):
                with bd.BuildSketch(bd.Plane.XY) as sk_v:
                    bd.SlotOverall(24.0, 4.8)
                bd.extrude(sk_v.sketch, amount=h_cov + 2.0, mode=bd.Mode.SUBTRACT)

    return _ensure_single_solid(bp.part, "STEW_08_Base_Electronics_Cover")


# =============================================================================
# EXPORT & VERIFICATION
# =============================================================================
BUILDERS = [
    ("STEW_01_Base_Plate", build_stew_01_base_plate),
    ("STEW_02_Top_Platform", build_stew_02_top_platform),
    ("STEW_03_Servo_Crank_Arm_x6", build_stew_03_servo_crank_arm),
    ("STEW_04_RUS_Strut_Rod_x6", build_stew_04_rus_strut_rod),
    ("STEW_05_UPS_Actuator_Cylinder_x6", build_stew_05_ups_actuator_cylinder),
    ("STEW_06_UPS_Actuator_Piston_x6", build_stew_06_ups_actuator_piston),
    ("STEW_07_Universal_Joint_Clevis_x12", build_stew_07_universal_joint_clevis),
    ("STEW_08_Base_Electronics_Cover", build_stew_08_base_electronics_cover),
]


def main() -> None:
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 98)
    print("AAMS Pakke 7: 6-DOF Stewart Platform (Industriel Hexapod) — OpenCASCADE B-Rep CAD Generator")
    print("=" * 98)
    print(f"Base anchors (R={R_BASE:.1f} mm):     {BASE_ANGLES_DEG}")
    print(f"Platform anchors (R={R_PLAT:.1f} mm): {PLAT_ANGLES_DEG}")
    print("-" * 98)

    for name, fn in BUILDERS:
        part = fn()
        solids_n = len(part.solids())
        assert solids_n == 1, f"{name}: Solids={solids_n} != 1"

        step_path = STEP_DIR / f"{name}.step"
        stl_path = STL_DIR / f"{name}.stl"

        bd.export_step(part, str(step_path))
        bd.export_stl(part, str(stl_path), tolerance=0.05, angular_tolerance=0.1, ascii_format=False)

        mesh = trimesh.load(str(stl_path), force="mesh")
        assert mesh.is_watertight, f"{name}: STL mesh is NOT watertight!"
        bb = part.bounding_box()
        print(
            f"  [OK] {name:34s} | Solids={solids_n} | Watertight={str(mesh.is_watertight):5s} | "
            f"BBox=({bb.size.X:6.2f} x {bb.size.Y:6.2f} x {bb.size.Z:6.2f}) mm | "
            f"Z=[{bb.min.Z:5.1f}, {bb.max.Z:5.1f}] | Tris={len(mesh.faces):5d}"
        )

    print("-" * 98)
    print(f"Alle {len(BUILDERS)} OpenCASCADE B-Rep dele eksporteret til:")
    print(f"  STEP:    {STEP_DIR}")
    print(f"  STL:     {STL_DIR}")


if __name__ == "__main__":
    main()
