#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6: 18-DOF Hexapod Robot (Kompakt 18x MG90S + Stor Heavy 18x MG996R)
100% Ren OpenCASCADE B-Rep (build123d) CAD-Generator — 14 Vandtætte Dele
==============================================================================
Genererer 14 single-solid (Solids=1), vandtætte (trimesh.is_watertight=True),
zero-support 3D-printbare .step og binære .stl filer:
  - 7x MINI (18x MG90S): HEX_MINI_01 .. HEX_MINI_07
  - 7x HEAVY (18x MG996R + 625ZZ): HEX_HEAVY_01 .. HEX_HEAVY_07

Eksportstier:
  - machines/06_hexapod_robot/03_cad_and_drawings/step/   (14 .step)
  - machines/06_hexapod_robot/03_cad_and_drawings/stl/    (14 binære .stl)
  - web/public/models/hexapod/                            (14 binære .stl)

LOKALE KOORDINATKONVENTIONER (100% synkroniseret med Blender & Three.js IK):
  - 01_Chassis_Bottom : Center (0,0), Z = 0..t_plate (4 mm Mini / 5 mm Heavy).
                        6x radiale coxa-pivoter i vinkler [45, 0, -45, 135, 180, -135] deg
                        ved r_pivot = 68.0 mm (Mini) / 93.5 mm (Heavy, Ø_max = 211 mm <= 212 mm).
                        Front sensor-head beslag ved +Y (90°, midt mellem forbenene ved 45° og 135° = 90° frit synsfelt!).
  - 02_Chassis_Top    : Center (0,0), Z = 0..t_plate (+ lokale leje-/pivotbosser).
                        Matcher 01_Chassis_Bottom 1:1. Heavy har 6x 625ZZ (Ø16.15 mm) lejesæder.
  - 03_Standoff_x6    : Center (0,0), Z = 0..26.0 mm (Mini) / 0..42.0 mm (Heavy).
  - 04_Coxa_Bracket_x6: Vertikal coxa-pivot langs Z i (0, 0, 0).
                        Horisontal femur-pivot langs Y i (+L_COXA, 0, 0).
  - 05_Femur_Link_x6  : Femur-pivot langs Y i (0, 0, 0).
                        Knæ/tibia-pivot langs Y i (+L_FEMUR, 0, 0).
  - 06_Tibia_Leg_x6   : Knæ-pivot langs Y i (0, 0, 0).
                        Buet spider-ben langs -Z til fodspids i (0, 0, -L_TIBIA).
  - 07_Front_Sensor_Head: Bagflange i X = 0, visir vender fremad mod +X, Z >= 0.
"""

from __future__ import annotations

import math
import shutil
from dataclasses import dataclass
from pathlib import Path

import build123d as bd
import trimesh
import yaml

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "stl"
WEB_STL_DIR = REPO_ROOT / "web" / "public" / "models" / "hexapod"
PARAMS_PATH = GEN_DIR / "hexapod_params.yaml"


@dataclass(frozen=True)
class VariantSpec:
    tag: str  # "MINI" or "HEAVY"
    r_body_nominal: float  # 68.0 / 105.0
    r_pivot: float  # 68.0 (Mini) / 93.5 (Heavy -> outer Ø = 211 mm <= 212 mm)
    r_outer_lobe: float  # 77.0 / 105.5
    l_coxa: float  # 32.0 / 48.0
    l_femur: float  # 62.0 / 96.0
    l_tibia: float  # 95.0 / 148.0
    h_body: float  # 34.0 / 52.0
    t_plate: float  # 4.0 / 5.0
    h_standoff: float  # 26.0 / 42.0
    standoff_af: float  # 10.0 / 14.0
    # Servo pocket dims (body length x width)
    servo_l: float  # 23.2 / 40.7
    servo_w: float  # 12.6 / 20.4
    servo_hole_span: float  # 28.0 / 48.0
    servo_hole_y_span: float  # 0.0 (2 holes) / 10.0 (4 holes)
    servo_screw_d: float  # 2.2 / 3.2
    servo_shaft_offset: float  # distance from body center to spline shaft (5.8 / 10.0)
    # Bearing / pivot
    use_625zz: bool
    pivot_bore_d: float  # 3.2 / 5.4
    horn_boss_d: float  # 14.0 / 22.0
    # Link dimensions
    coxa_h: float  # 26.0 / 42.0
    coxa_w: float  # 18.0 / 28.0
    femur_w: float  # 16.0 / 24.0
    femur_t: float  # 10.0 / 14.0
    tibia_t: float  # 10.0 / 14.0
    tibia_arch_x: float  # 14.0 / 22.0
    # Front sensor head mounting Y spacing
    sensor_mount_y: float  # 16.0 / 22.0
    sensor_w: float  # 56.0 / 68.0
    sensor_h: float  # 28.0 / 36.0
    sensor_d: float  # 18.0 / 22.0
    leg_angles_deg: tuple[float, ...] = (45.0, 0.0, -45.0, 135.0, 180.0, -135.0)


MINI_SPEC = VariantSpec(
    tag="MINI",
    r_body_nominal=68.0,
    r_pivot=68.0,
    r_outer_lobe=77.5,
    l_coxa=32.0,
    l_femur=62.0,
    l_tibia=95.0,
    h_body=34.0,
    t_plate=4.0,
    h_standoff=26.0,
    standoff_af=10.0,
    servo_l=23.05,  # MG90S body 22.8 + 0.25 mm clearance (23.2 -> 23.05: pocket-to-screw-hole wall >= 1.65 mm)
    servo_w=12.6,
    servo_hole_span=28.0,
    servo_hole_y_span=0.0,
    servo_screw_d=1.6,  # M2 self-tapping pilot hole in PETG (was 2.2; wall pocket->hole now >= 1.65 mm)
    servo_shaft_offset=5.8,
    use_625zz=False,
    pivot_bore_d=3.2,
    horn_boss_d=14.0,
    coxa_h=26.0,
    coxa_w=18.0,
    femur_w=16.0,
    femur_t=10.0,
    tibia_t=10.0,
    tibia_arch_x=14.0,
    sensor_mount_y=16.0,
    sensor_w=56.0,
    sensor_h=28.0,
    sensor_d=18.0,
)

HEAVY_SPEC = VariantSpec(
    tag="HEAVY",
    r_body_nominal=105.0,
    r_pivot=93.5,
    r_outer_lobe=105.5,  # 2 * 105.5 = 211.0 mm <= 212.0 mm!
    l_coxa=48.0,
    l_femur=96.0,
    l_tibia=148.0,
    h_body=52.0,
    t_plate=5.0,
    h_standoff=42.0,
    standoff_af=14.0,
    servo_l=40.7,
    servo_w=20.4,
    servo_hole_span=48.0,
    servo_hole_y_span=10.0,
    servo_screw_d=3.2,
    servo_shaft_offset=10.0,
    use_625zz=True,
    pivot_bore_d=5.4,
    horn_boss_d=22.0,
    coxa_h=42.0,
    coxa_w=28.0,
    femur_w=24.0,
    femur_t=14.0,
    tibia_t=14.0,
    tibia_arch_x=22.0,
    sensor_mount_y=22.0,
    sensor_w=68.0,
    sensor_h=36.0,
    sensor_d=22.0,
)


def _standoff_positions(s: VariantSpec) -> list[tuple[float, float]]:
    """6 perimeter standoff positions between the legs, safely clear of servo pockets."""
    r_so = s.r_pivot - s.servo_w * 0.5 - (7.0 if s.tag == "MINI" else 9.0)
    angles = (22.5, -22.5, 90.0, -90.0, 157.5, -157.5)
    pts: list[tuple[float, float]] = []
    for a in angles:
        rad = math.radians(a)
        r_use = r_so + (6.0 if abs(a) == 90.0 else 0.0)
        pts.append((r_use * math.cos(rad), r_use * math.sin(rad)))
    return pts


def _make_chassis_outline_face(s: VariantSpec) -> bd.Face:
    """
    Sleek 12-vertex hexagonal/octagonal spider chassis silhouette.
    Encloses all 6 radial leg lobes cleanly while keeping Heavy <= 211.0 mm diameter.
    """
    r_lobe = s.r_outer_lobe
    r_mid_y = s.r_outer_lobe * 0.84  # +Y / -Y waist
    # Create smooth hull around the 6 leg lobe pads + central octagon
    with bd.BuildSketch() as sk:
        bd.RegularPolygon(radius=r_mid_y, side_count=8, rotation=22.5)
        for ang in s.leg_angles_deg:
            rad = math.radians(ang)
            cx = s.r_pivot * math.cos(rad)
            cy = s.r_pivot * math.sin(rad)
            pad_w = s.servo_w + (6.4 if s.tag == "MINI" else 3.6)
            pad_l = s.servo_hole_span + (10.0 if s.tag == "MINI" else 12.0)
            with bd.Locations(bd.Location((cx, cy), ang)):
                bd.RectangleRounded(pad_w, pad_l, radius=3.5)
        # Front +Y (90°) sensor nose shelf — centered in the 90° open corridor between front legs (45° & 135°)!
        nose_y_outer = r_lobe * 0.90
        with bd.Locations((0.0, nose_y_outer - 10.0)):
            bd.RectangleRounded(s.sensor_mount_y * 2.0 + 12.0, 20.0, radius=3.0)
    return sk.face()


def build_chassis_bottom(s: VariantSpec) -> bd.Part:
    """01: Chassis Bottom Plate (PETG) — Z = 0..t_plate (+ internal electronics bosses)."""
    t = s.t_plate
    outline = _make_chassis_outline_face(s)

    with bd.BuildPart() as bp:
        bd.add(outline)
        bd.extrude(amount=t)

        # Raised internal electronics mounting bosses (Z = t..t+3.0 mm)
        boss_h = 3.0
        # ESP32 DevKit V1 (48 x 24 mm mounting pattern) centered at (-12, 0) for Mini / (-20, 0) Heavy
        esp_cx = -10.0 if s.tag == "MINI" else -22.0
        esp_pts = [(esp_cx + dx, dy) for dx in (-22.0, 22.0) for dy in (-11.0, 11.0)]
        # 2x PCA9685 (56 x 19 mm mounting pattern) at Y = +24 / -24 (Mini) or +34 / -34 (Heavy)
        pca_y = 26.0 if s.tag == "MINI" else 36.0
        pca_x = 0.0
        pca_pts = []
        for sy in (-pca_y, pca_y):
            for dx in (-26.0, 26.0):
                for dy in (-9.5, 9.5):
                    pca_pts.append((pca_x + dx, sy + dy))
        # MPU6050 (15.5 mm spacing) at (+26, 0) Mini / (+38, 0) Heavy
        mpu_x = 24.0 if s.tag == "MINI" else 36.0
        mpu_pts = [(mpu_x, -7.75), (mpu_x, 7.75)]

        all_elec_pts = esp_pts + pca_pts + mpu_pts
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations(*all_elec_pts):
                bd.Circle(3.2)
        bd.extrude(amount=boss_h)

        # Cut M2.5 mounting holes through electronics bosses (Z = 0..t+boss_h)
        with bd.BuildSketch(bd.Plane.XY.offset(t + boss_h)):
            with bd.Locations(*all_elec_pts):
                bd.Circle(1.3)
        bd.extrude(amount=-(t + boss_h), mode=bd.Mode.SUBTRACT)

        # 6x Radial Coxa Servo Pockets (tangentially oriented, shaft at exact r_pivot!)
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            for ang in s.leg_angles_deg:
                rad = math.radians(ang)
                cx = s.r_pivot * math.cos(rad)
                cy = s.r_pivot * math.sin(rad)
                # Shift body center tangentially so the spline shaft is at exact (cx, cy)
                # Shift direction: +tangential for right/left symmetry
                tang_dir = 1.0 if ang in (45.0, 0.0, -135.0) else -1.0
                off_t = tang_dir * s.servo_shaft_offset
                with bd.Locations(bd.Location((cx, cy), ang)):
                    with bd.Locations((0.0, off_t)):
                        bd.RectangleRounded(s.servo_w, s.servo_l, radius=0.8)
                        # Servo flange mounting screw holes
                        if s.servo_hole_y_span == 0.0:
                            for sy in (-s.servo_hole_span * 0.5, s.servo_hole_span * 0.5):
                                with bd.Locations((0.0, sy)):
                                    bd.Circle(s.servo_screw_d * 0.5)
                        else:
                            for sx in (-s.servo_hole_y_span * 0.5, s.servo_hole_y_span * 0.5):
                                for sy in (-s.servo_hole_span * 0.5, s.servo_hole_span * 0.5):
                                    with bd.Locations((sx, sy)):
                                        bd.Circle(s.servo_screw_d * 0.5)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

        # 6x M3 Perimeter Standoff Through-Holes
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations(*_standoff_positions(s)):
                bd.Circle(1.7)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

        # Front +Y (90°) Sensor Head Mounting Holes (2x M3, clear of 90° standoff & front legs!)
        nose_hole_y = s.r_outer_lobe * 0.90 - 5.5
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations((-s.sensor_mount_y, nose_hole_y), (s.sensor_mount_y, nose_hole_y)):
                bd.Circle(1.7)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

        # Central Cable Routing & Ventilation Slots (avoiding electronics bosses)
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations((esp_cx, 0.0)):
                bd.SlotOverall(28.0, 10.0)
            for sy in (-13.0, 13.0) if s.tag == "MINI" else (-18.0, 18.0):
                with bd.Locations((esp_cx + 26.0 if s.tag == "MINI" else 14.0, sy)):
                    bd.SlotOverall(16.0 if s.tag == "MINI" else 24.0, 6.0 if s.tag == "MINI" else 8.0)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

    return bp.part


def build_chassis_top(s: VariantSpec) -> bd.Part:
    """02: Chassis Top Deck (PETG) — Z = 0..t_plate (+ opposing pivot / 625ZZ bearing bosses)."""
    t = s.t_plate
    outline = _make_chassis_outline_face(s)

    with bd.BuildPart() as bp:
        bd.add(outline)
        bd.extrude(amount=t)

        # Opposing Coxa Pivot Bosses on top face (zero-support flat bottom on Z=0!)
        boss_extra = 2.0 if not s.use_625zz else 2.5  # Heavy total boss height = 5.0 + 2.5 = 7.5 mm
        boss_d = 11.0 if not s.use_625zz else 21.6
        pivot_pts = [
            (s.r_pivot * math.cos(math.radians(a)), s.r_pivot * math.sin(math.radians(a)))
            for a in s.leg_angles_deg
        ]
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations(*pivot_pts):
                bd.Circle(boss_d * 0.5)
        bd.extrude(amount=boss_extra)

        # Through-bores for opposing coxa pivot shafts
        with bd.BuildSketch(bd.Plane.XY.offset(t + boss_extra)):
            with bd.Locations(*pivot_pts):
                bd.Circle(s.pivot_bore_d * 0.5)
        bd.extrude(amount=-(t + boss_extra), mode=bd.Mode.SUBTRACT)

        # Heavy: 625ZZ Bearing Seats (Ø16.15 mm, depth 5.1 mm from top of boss -> leaves 2.4 mm retention lip!)
        if s.use_625zz:
            with bd.BuildSketch(bd.Plane.XY.offset(t + boss_extra)):
                with bd.Locations(*pivot_pts):
                    bd.Circle(16.15 * 0.5)
            bd.extrude(amount=-5.1, mode=bd.Mode.SUBTRACT)

        # 6x M3 Perimeter Standoff Through-Holes
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations(*_standoff_positions(s)):
                bd.Circle(1.7)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

        # Front +Y (90°) Sensor Head Mounting Holes (2x M3, clear of 90° standoff & front legs!)
        nose_hole_y = s.r_outer_lobe * 0.90 - 5.5
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            with bd.Locations((-s.sensor_mount_y, nose_hole_y), (s.sensor_mount_y, nose_hole_y)):
                bd.Circle(1.7)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

        # Universal AAMS Top Payload Mounting Grid: 4x M3 (32 x 18 mm) + central cable slot
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            for dx in (-16.0, 16.0):
                for dy in (-9.0, 9.0):
                    with bd.Locations((dx, dy)):
                        bd.Circle(1.7)
            bd.SlotOverall(20.0, 8.0)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

        # Hexagonal Cooling Slots radiating around the payload grid
        hex_r_ring = 34.0 if s.tag == "MINI" else 48.0
        hex_size = 6.5 if s.tag == "MINI" else 9.5
        with bd.BuildSketch(bd.Plane.XY.offset(t)):
            for idx in range(6):
                ang = idx * 60.0 + 30.0
                hx = hex_r_ring * math.cos(math.radians(ang))
                hy = hex_r_ring * math.sin(math.radians(ang))
                with bd.Locations((hx, hy)):
                    bd.RegularPolygon(radius=hex_size, side_count=6, rotation=ang)
        bd.extrude(amount=-t, mode=bd.Mode.SUBTRACT)

    return bp.part


def build_chassis_standoff(s: VariantSpec) -> bd.Part:
    """03: Hexagonal Perimeter Standoff (PETG) — Z = 0..h_standoff, M3 through-bore."""
    r_circum = (s.standoff_af * 0.5) / math.cos(math.radians(30.0))
    with bd.BuildPart() as bp:
        with bd.BuildSketch():
            bd.RegularPolygon(radius=r_circum, side_count=6)
        bd.extrude(amount=s.h_standoff)
        with bd.BuildSketch(bd.Plane.XY.offset(s.h_standoff)):
            bd.Circle(1.65)
        bd.extrude(amount=-s.h_standoff, mode=bd.Mode.SUBTRACT)
        # Subtle top/bottom outer edge chamfers
        top_bot_edges = bp.edges().filter_by_position(bd.Axis.Z, -0.1, 0.1) + bp.edges().filter_by_position(
            bd.Axis.Z, s.h_standoff - 0.1, s.h_standoff + 0.1
        )
        outer_edges = [e for e in top_bot_edges if e.geom_type == bd.GeomType.LINE]
        if outer_edges:
            bd.chamfer(outer_edges, length=0.6)
    return bp.part


def build_coxa_bracket(s: VariantSpec) -> bd.Part:
    """
    04: Coxa Hip Bracket (PETG) — prints flat on Y = -W/2 with ZERO supports!
    Local frame:
      - Vertical coxa pivot axis along Z at (X=0, Y=0, Z=0)
      - Horizontal femur pivot axis along Y at (X=+L_COXA, Y=0, Z=0)
    """
    h = s.coxa_h
    w = s.coxa_w
    l_c = s.l_coxa
    wall = 4.0 if s.tag == "MINI" else 5.5
    ear_t = 4.0 if s.tag == "MINI" else 6.0

    # Build in X-Z plane extruded along Y = -w/2 .. +w/2 so the back face is 100% flat for zero-support printing!
    with bd.BuildPart() as bp:
        # 1. Main structural C-profile in X-Z plane (extruded along Y)
        with bd.BuildSketch(bd.Plane.XZ.offset(-w * 0.5)):
            # Bottom ear at X=0 (coxa servo horn mount)
            with bd.Locations((l_c * 0.42, -h * 0.5 + ear_t * 0.5)):
                bd.RectangleRounded(l_c * 0.84 + w * 0.45, ear_t, radius=1.2)
            # Top ear at X=0 (opposing coxa pivot)
            with bd.Locations((l_c * 0.42, h * 0.5 - ear_t * 0.5)):
                bd.RectangleRounded(l_c * 0.84 + w * 0.45, ear_t, radius=1.2)
            # Vertical femur-servo carrier block at X = L_COXA (centered around X = L_COXA - offset)
            carrier_w = s.servo_l + (9.0 if s.tag == "MINI" else 13.0)
            carrier_x = l_c - s.servo_shaft_offset
            with bd.Locations((carrier_x, 0.0)):
                bd.RectangleRounded(carrier_w * 0.65, h, radius=2.5)
            # Sleek outer nose around X = +L_COXA (radius grown so servo-pocket corners keep >= 1.8 mm wall)
            pocket_hx = l_c - s.servo_shaft_offset + s.servo_l * 0.5
            corner_d = math.hypot(pocket_hx - l_c, s.servo_w * 0.5)
            with bd.Locations((l_c, 0.0)):
                bd.Circle(max(h * 0.36, corner_d + 1.8))
            # Solid bosses around the servo flange screw holes (>= 1.7 mm wall to hole and to outer edge)
            boss_r = s.servo_screw_d * 0.5 + 1.7
            hole_pts = [(carrier_x + dx, dz) for dx in (s.servo_hole_span * 0.5,)  # only the nose-side holes touch the solid (inner holes sit in the relief window)
                        for dz in ((0.0,) if s.servo_hole_y_span == 0.0 else (-s.servo_hole_y_span * 0.5, s.servo_hole_y_span * 0.5))]
            for hp in hole_pts:
                with bd.Locations(hp):
                    bd.Circle(boss_r)
            if s.tag == "MINI":
                # Inner screw boss at X = carrier_x - span/2 (12.2 mm), Z = 0 + full-height web to both ears,
                # so BOTH MG90S flange ears get solid screw backing (wall >= 1.65 mm around the 1.6 mm pilot)
                inner_x = carrier_x - s.servo_hole_span * 0.5
                with bd.Locations((inner_x, 0.0)):
                    bd.Circle(boss_r)
                    bd.Rectangle(2.0 * boss_r, h)
        bd.extrude(amount=w)

        # 2. Cut vertical coxa pivot bore along Z at (X=0, Y=0)
        with bd.BuildSketch(bd.Plane.XY.offset(h * 0.5 + 1.0)):
            bd.Circle(s.pivot_bore_d * 0.5)
        bd.extrude(amount=-(h + 2.0), mode=bd.Mode.SUBTRACT)

        # Bottom ear: servo horn counterbore + 2x M2/M3 horn screw holes
        with bd.BuildSketch(bd.Plane.XY.offset(-h * 0.5)):
            bd.Circle((6.5 if s.tag == "MINI" else 10.5))
            horn_r = 5.0 if s.tag == "MINI" else 7.0
            for dx in (-horn_r, horn_r):
                with bd.Locations((dx, 0.0)):
                    bd.Circle(1.1 if s.tag == "MINI" else 1.6)
        bd.extrude(amount=1.8, mode=bd.Mode.SUBTRACT)

        # 3. Cut horizontal femur servo mounting pocket along Y (femur shaft axis at X = +L_COXA, Z = 0)
        # Servo lies along X (shifted inward by servo_shaft_offset from L_COXA)
        pocket_cx = l_c - s.servo_shaft_offset
        with bd.BuildSketch(bd.Plane.XZ.offset(-w * 0.5 - 1.0)):
            with bd.Locations((pocket_cx, 0.0)):
                bd.RectangleRounded(s.servo_l, s.servo_w, radius=0.8)
            # Femur pivot shaft clearance bore at exact (X=+L_COXA, Z=0)
            with bd.Locations((l_c, 0.0)):
                bd.Circle(s.pivot_bore_d * 0.5)
            # Servo flange screw holes
            if s.servo_hole_y_span == 0.0:
                for dx in (-s.servo_hole_span * 0.5, s.servo_hole_span * 0.5):
                    with bd.Locations((pocket_cx + dx, 0.0)):
                        bd.Circle(s.servo_screw_d * 0.5)
            else:
                for dx in (-s.servo_hole_span * 0.5, s.servo_hole_span * 0.5):
                    for dz in (-s.servo_hole_y_span * 0.5, s.servo_hole_y_span * 0.5):
                        with bd.Locations((pocket_cx + dx, dz)):
                            bd.Circle(s.servo_screw_d * 0.5)
        bd.extrude(amount=w + 2.0, mode=bd.Mode.SUBTRACT)

        # 4. Internal weight-relief opening between X=0 and the servo carrier
        relief_w = max(5.0, l_c - s.servo_shaft_offset - s.servo_l * 0.5 - 5.0)
        if s.tag == "MINI":
            # relief window must stop at the inner screw web (X = 12.2 - boss_r): keep the boss/web solid
            relief_w = (l_c - s.servo_shaft_offset - s.servo_hole_span * 0.5 - (s.servo_screw_d * 0.5 + 1.7)) - 4.0
        if relief_w > 4.0:
            with bd.BuildSketch(bd.Plane.XZ.offset(-w * 0.5 - 1.0)):
                with bd.Locations((relief_w * 0.5 + 4.0, 0.0)):
                    bd.RectangleRounded(relief_w, h - 2.0 * ear_t - 4.0, radius=1.5)
            bd.extrude(amount=w + 2.0, mode=bd.Mode.SUBTRACT)

    return bp.part


def build_femur_link(s: VariantSpec) -> bd.Part:
    """
    05: Structural Ribbed Femur Link (PETG) — prints flat on Y = -T/2 with ZERO supports!
    Local frame:
      - Femur pivot axis along Y at (X=0, Y=0, Z=0)
      - Knee (tibia servo) pivot axis along Y at (X=+L_FEMUR, Y=0, Z=0)
    """
    l_f = s.l_femur
    fw = s.femur_w
    ft = s.femur_t

    with bd.BuildPart() as bp:
        # Outer structural silhouette in X-Z plane, extruded along Y = -ft/2 .. +ft/2
        with bd.BuildSketch(bd.Plane.XZ.offset(-ft * 0.5)):
            # Rounded hubs at X=0 and X=L_FEMUR
            with bd.Locations((0.0, 0.0), (l_f, 0.0)):
                bd.Circle(fw * 0.55)
            # Tapered/waisted structural beam connecting the two hubs
            with bd.Locations((l_f * 0.5, 0.0)):
                bd.RectangleRounded(l_f, fw, radius=2.5)
            # Wider knee servo carrier zone near X = L_FEMUR - servo_shaft_offset
            knee_cx = l_f - s.servo_shaft_offset
            with bd.Locations((knee_cx, 0.0)):
                bd.RectangleRounded(s.servo_l + 10.0, max(fw + 4.0, s.servo_w + 5.5), radius=2.5)
        bd.extrude(amount=ft)

        # Through-bores at Femur pivot (0,0) and Knee pivot (L_FEMUR, 0)
        with bd.BuildSketch(bd.Plane.XZ.offset(-ft * 0.5 - 1.0)):
            with bd.Locations((0.0, 0.0), (l_f, 0.0)):
                bd.Circle(s.pivot_bore_d * 0.5)
        bd.extrude(amount=ft + 2.0, mode=bd.Mode.SUBTRACT)

        # Femur servo horn recess on +Y face at (X=0, Z=0) + 4x horn screw holes
        horn_r = 5.0 if s.tag == "MINI" else 7.5
        with bd.BuildSketch(bd.Plane.XZ.offset(ft * 0.5)):
            bd.Circle(horn_r + 2.0)
        bd.extrude(amount=-2.2, mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XZ.offset(-ft * 0.5 - 1.0)):
            for ang in (0.0, 90.0, 180.0, 270.0):
                hx = horn_r * math.cos(math.radians(ang))
                hz = horn_r * math.sin(math.radians(ang))
                with bd.Locations((hx, hz)):
                    bd.Circle(1.1 if s.tag == "MINI" else 1.6)
        bd.extrude(amount=ft + 2.0, mode=bd.Mode.SUBTRACT)

        # Knee Tibia-Servo Pocket (at X = L_FEMUR - servo_shaft_offset so tibia shaft is at X = L_FEMUR!)
        knee_cx = l_f - s.servo_shaft_offset
        with bd.BuildSketch(bd.Plane.XZ.offset(-ft * 0.5 - 1.0)):
            with bd.Locations((knee_cx, 0.0)):
                bd.RectangleRounded(s.servo_l, s.servo_w, radius=0.8)
            if s.servo_hole_y_span == 0.0:
                for dx in (-s.servo_hole_span * 0.5, s.servo_hole_span * 0.5):
                    with bd.Locations((knee_cx + dx, 0.0)):
                        bd.Circle(s.servo_screw_d * 0.5)
            else:
                for dx in (-s.servo_hole_span * 0.5, s.servo_hole_span * 0.5):
                    for dz in (-s.servo_hole_y_span * 0.5, s.servo_hole_y_span * 0.5):
                        with bd.Locations((knee_cx + dx, dz)):
                            bd.Circle(s.servo_screw_d * 0.5)
        bd.extrude(amount=ft + 2.0, mode=bd.Mode.SUBTRACT)

        # Weight-saving truss pocket on the -Y face (depth ft-4.7) and the servo cable channel on the OPPOSITE +Y face
        # (3.0 mm deep, centred on Z=0): they overlap in plan, so web under both = ft-4.7-3.0 = ft-7.7 -> 1.7 mm solid, no membrane!
        chan_d = 3.0
        pocket_start = fw * 0.72
        # truss pocket / cable channel stop 1.7 mm before the knee-servo screw holes (no thin walls to the holes)
        hole_limit = knee_cx - s.servo_hole_span * 0.5 - s.servo_screw_d * 0.5 - 1.7
        pocket_end = hole_limit
        if pocket_end - pocket_start > 8.0:
            p_len = pocket_end - pocket_start
            p_cx = 0.5 * (pocket_start + pocket_end)
            with bd.BuildSketch(bd.Plane.XZ.offset(ft * 0.5)):
                with bd.Locations((p_cx, 0.0)):
                    bd.SlotOverall(p_len, fw * 0.48)
            bd.extrude(amount=-(ft - chan_d - 1.7), mode=bd.Mode.SUBTRACT)

        # Longitudinal servo cable channel on the +Y face (stops 1.7 mm before the knee servo screw holes)
        chan_x0 = l_f * 0.13
        chan_x1 = min(l_f * 0.71, hole_limit)
        with bd.BuildSketch(bd.Plane.XZ.offset(-ft * 0.5)):
            with bd.Locations((0.5 * (chan_x0 + chan_x1), 0.0)):
                bd.SlotOverall(chan_x1 - chan_x0, 3.2 if s.tag == "MINI" else 4.5)
        bd.extrude(amount=chan_d, mode=bd.Mode.SUBTRACT)

    return bp.part


def build_tibia_leg(s: VariantSpec) -> bd.Part:
    """
    06: Curved Industrial Spider-Leg Tibia (PETG) — prints flat on Y = -T/2 with ZERO supports!
    Local frame:
      - Knee pivot axis along Y at (X=0, Y=0, Z=0)
      - Sweeps outward in +X and tapers smoothly down along -Z to rounded foot tip at (X=0, Y=0, Z=-L_TIBIA).
    """
    l_t = s.l_tibia
    tt = s.tibia_t
    arch = s.tibia_arch_x
    r_hub = 9.0 if s.tag == "MINI" else 13.5
    r_foot = 4.2 if s.tag == "MINI" else 6.0

    # Define ergonomic curved spider-leg polygon in X-Z plane (front spine & inner concave spine)
    # Note: Plane.XZ has local X = +X and local Y = +Z!
    outer_pts = [
        (-r_hub * 0.85, r_hub * 0.55),
        (r_hub * 0.60, r_hub * 0.85),
        (arch * 0.95, -l_t * 0.16),
        (arch * 1.05, -l_t * 0.38),
        (arch * 0.72, -l_t * 0.66),
        (r_foot * 0.95, -l_t + r_foot),
        (0.0, -l_t),
        (-r_foot * 0.95, -l_t + r_foot),
        (arch * 0.18, -l_t * 0.66),
        (arch * 0.32, -l_t * 0.36),
        (-r_hub * 0.25, -l_t * 0.14),
        (-r_hub * 0.95, -r_hub * 0.20),
    ]

    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XZ.offset(-tt * 0.5)):
            with bd.BuildLine():
                bd.Polyline(*outer_pts, close=True)
            bd.make_face()
            # Ensure crisp circular knee hub at (0, 0) and rounded foot tip at (0, -L_TIBIA + r_foot)
            bd.Circle(r_hub)
            with bd.Locations((0.0, -l_t + r_foot)):
                bd.Circle(r_foot)
        bd.extrude(amount=tt)

        # Knee pivot through-bore at (X=0, Z=0)
        with bd.BuildSketch(bd.Plane.XZ.offset(-tt * 0.5 - 1.0)):
            bd.Circle(s.pivot_bore_d * 0.5)
        bd.extrude(amount=tt + 2.0, mode=bd.Mode.SUBTRACT)

        # Knee servo horn recess + 4x horn screw holes on +Y face
        horn_r = 5.0 if s.tag == "MINI" else 7.5
        with bd.BuildSketch(bd.Plane.XZ.offset(tt * 0.5)):
            bd.Circle(horn_r + 1.8)
        bd.extrude(amount=-2.2, mode=bd.Mode.SUBTRACT)

        with bd.BuildSketch(bd.Plane.XZ.offset(-tt * 0.5 - 1.0)):
            for ang in (0.0, 90.0, 180.0, 270.0):
                hx = horn_r * math.cos(math.radians(ang))
                hz = horn_r * math.sin(math.radians(ang))
                with bd.Locations((hx, hz)):
                    bd.Circle(1.1 if s.tag == "MINI" else 1.6)
        bd.extrude(amount=tt + 2.0, mode=bd.Mode.SUBTRACT)

        # Weight-saving recessed structural pockets on +Y face (keeps flat -Y print face intact!)
        p1_x, p1_z = arch * 0.62, -l_t * 0.30
        p2_x, p2_z = arch * 0.48, -l_t * 0.56
        with bd.BuildSketch(bd.Plane.XZ.offset(tt * 0.5)):
            with bd.Locations(bd.Location((p1_x, p1_z), -82.0)):
                bd.SlotOverall(l_t * 0.22, 4.2 if s.tag == "MINI" else 6.2)
            with bd.Locations(bd.Location((p2_x, p2_z), -72.0)):
                bd.SlotOverall(l_t * 0.18, 3.4 if s.tag == "MINI" else 5.0)
        bd.extrude(amount=-(tt - 3.6), mode=bd.Mode.SUBTRACT)

        # Foot grip O-ring groove near tip (Z = -L_TIBIA + 2.2*r_foot)
        groove_z = -l_t + r_foot * 2.1
        with bd.BuildSketch(bd.Plane.XZ.offset(tt * 0.5)):
            with bd.Locations((0.5, groove_z)):
                bd.Rectangle(r_foot * 2.4, 1.8)
        bd.extrude(amount=-1.4, mode=bd.Mode.SUBTRACT)

    return bp.part


def build_front_sensor_head(s: VariantSpec) -> bd.Part:
    """
    07: Sleek Front Sensor Head / Visor (PLA+)
    Local frame:
      - Rear mounting flange at X = 0, facing +X forward
      - Centered in Y (Y = 0), resting at Z = 0..sensor_h
      - Twin Ø16.4 mm HC-SR04P ultrasonic eyes (26.0 mm center spacing) + center VL53L0X laser window
    """
    w = s.sensor_w
    h = s.sensor_h
    d = s.sensor_d
    wall = 3.2

    with bd.BuildPart() as bp:
        # Outer visor housing shell (X = 0..d, Y = -w/2..+w/2, Z = 0..h)
        with bd.BuildSketch(bd.Plane.YZ):
            with bd.Locations((0.0, h * 0.5)):
                bd.RectangleRounded(w, h, radius=4.5)
        bd.extrude(amount=d)

        # Hollow out from the rear (X = 0..d-wall) so front face is a clean solid visor wall
        with bd.BuildSketch(bd.Plane.YZ):
            with bd.Locations((0.0, h * 0.5)):
                bd.RectangleRounded(w - 2.0 * wall, h - 2.0 * wall, radius=2.5)
        bd.extrude(amount=d - wall, mode=bd.Mode.SUBTRACT)

        # Bottom rear mounting flange tab (X = -10..0, Z = 0..4.0) with 2x M3 holes matching chassis +X nose
        with bd.BuildSketch(bd.Plane.XY):
            with bd.Locations((-5.0, 0.0)):
                bd.RectangleRounded(12.0, s.sensor_mount_y * 2.0 + 12.0, radius=3.0)
        bd.extrude(amount=4.0)

        with bd.BuildSketch(bd.Plane.XY.offset(4.5)):
            with bd.Locations((-5.5, -s.sensor_mount_y), (-5.5, s.sensor_mount_y)):
                bd.Circle(1.7)
        bd.extrude(amount=-5.0, mode=bd.Mode.SUBTRACT)

        # Twin Ø16.4 mm HC-SR04P Ultrasonic Eyes (26.0 mm center-to-center spacing)
        eye_z = h * 0.56
        with bd.BuildSketch(bd.Plane.YZ.offset(d + 1.0)):
            with bd.Locations((-13.0, eye_z), (13.0, eye_z)):
                bd.Circle(16.4 * 0.5)
            # Center VL53L0X laser ToF window (10.0 x 6.0 mm)
            with bd.Locations((0.0, h * 0.25)):
                bd.RectangleRounded(10.0, 6.0, radius=1.2)
        bd.extrude(amount=-(wall + 2.5), mode=bd.Mode.SUBTRACT)

    return bp.part


def export_and_verify(name: str, part: bd.Part) -> dict[str, object]:
    """Exports .step + binary .stl (both CAD and web dirs) and verifies Solids=1 & watertight."""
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


def main() -> None:
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)
    WEB_STL_DIR.mkdir(parents=True, exist_ok=True)

    with open(PARAMS_PATH, "r", encoding="utf-8") as f:
        params = yaml.safe_load(f)
    print("=" * 98)
    print(f"AAMS {params['project']['package_id']}: {params['project']['name']} — OpenCASCADE B-Rep CAD Generator")
    print("=" * 98)

    builders = [
        ("01_Chassis_Bottom", build_chassis_bottom),
        ("02_Chassis_Top", build_chassis_top),
        ("03_Chassis_Standoff_x6", build_chassis_standoff),
        ("04_Coxa_Bracket_x6", build_coxa_bracket),
        ("05_Femur_Link_x6", build_femur_link),
        ("06_Tibia_Leg_x6", build_tibia_leg),
        ("07_Front_Sensor_Head", build_front_sensor_head),
    ]

    results = []
    for spec in (MINI_SPEC, HEAVY_SPEC):
        for suffix, fn in builders:
            part_name = f"HEX_{spec.tag}_{suffix}"
            part = fn(spec)
            info = export_and_verify(part_name, part)
            results.append(info)
            sx, sy, sz = info["size_mm"]
            print(
                f"  [OK] {part_name:32s} | Solids={info['solids']} | WT={info['watertight']} "
                f"| {sx:6.2f} x {sy:6.2f} x {sz:6.2f} mm | {info['triangles']:6d} tris"
            )

    # Extra assertion: Heavy chassis fits 220x220 mm bed (<= 212 mm)
    for r in results:
        if r["name"] in ("HEX_HEAVY_01_Chassis_Bottom", "HEX_HEAVY_02_Chassis_Top"):
            sx, sy, _ = r["size_mm"]
            assert sx <= 212.5 and sy <= 212.5, f"{r['name']} exceeds 212 mm limit: {sx} x {sy} mm"

    print("-" * 98)
    print(f"Færdig! {len(results)} single-solid, vandtætte .step & .stl dele eksporteret til:")
    print(f"  - {STEP_DIR}")
    print(f"  - {STL_DIR}")
    print(f"  - {WEB_STL_DIR}")


if __name__ == "__main__":
    main()
