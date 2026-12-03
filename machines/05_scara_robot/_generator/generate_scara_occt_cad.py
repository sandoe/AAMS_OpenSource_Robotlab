#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 5: 4-Akset SCARA Robot (RRPR, Rev A)
OpenCASCADE B-Rep Solid CAD Generator (build123d) -> .STEP (AP214) & binary .STL
==============================================================================
Generates all 11 single-solid (Solids=1), zero-support, 3D-printable parts
with exact local coordinate conventions synchronized across CAD, Blender,
Three.js, .3mf plates, and ISO A3 2D technical drawings.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import trimesh
import yaml
from build123d import (
    Align,
    Axis,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    CenterArc,
    Circle,
    Cylinder,
    Line,
    Locations,
    Mode,
    Plane,
    Polygon,
    Rectangle,
    RectangleRounded,
    Rot,
    SlotOverall,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
    make_face,
)

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent
PARAMS_PATH = GEN_DIR / "scara_params.yaml"

STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "stl"
WEB_STL_DIR = REPO_ROOT / "web" / "public" / "models" / "scara"

with open(PARAMS_PATH, "r", encoding="utf-8") as fh:
    PARAMS = yaml.safe_load(fh)

KIN = PARAMS["kinematics"]
TOL = PARAMS["tolerances"]

# Key SSOT dimensions (mm)
L1 = float(KIN["l1_upper_arm_mm"])            # 150.0
L2 = float(KIN["l2_forearm_mm"])              # 130.0
LS_X = float(KIN["leadscrew_offset_x_mm"])    # 32.0
J1_X = float(KIN["j1_pivot_offset_x_mm"])     # 62.0

B608_OD = float(TOL["bearing_608zz_od_mm"])   # 22.15
B608_H = float(TOL["bearing_608zz_h_mm"])     # 7.00
VSLOT_SQ = float(TOL["vslot_2020_pocket_mm"]) # 20.40
M3_CLR = float(TOL["m3_clearance_mm"])        # 3.30
M3_INS = float(TOL["m3_heatset_bore_mm"])     # 4.55
M4_CLR = float(TOL["m4_clearance_mm"])        # 4.35
M5_CLR = float(TOL["m5_clearance_mm"])        # 5.40
MG_X, MG_Y, MG_Z = [float(v) for v in TOL["mg996r_body_mm"]]  # 40.7, 20.4, 38.0
SG_X, SG_Y, SG_Z = [float(v) for v in TOL["sg90_body_mm"]]    # 23.2, 12.6, 22.5


def _rbox(
    cx: float,
    cy: float,
    z0: float,
    dx: float,
    dy: float,
    dz: float,
    r: float = 3.0,
    mode: Mode = Mode.ADD,
):
    """Vertical rounded box from z0 to z0+dz centered at (cx, cy)."""
    rr = min(r, 0.45 * min(dx, dy))
    with BuildSketch(Plane.XY.offset(z0)) as sk:
        with Locations((cx, cy)):
            RectangleRounded(dx, dy, rr)
    return extrude(sk.sketch, amount=dz, mode=mode)


def _cyl_z(cx: float, cy: float, z0: float, r: float, h: float, mode: Mode = Mode.ADD):
    """Vertical cylinder from z0 to z0+h centered at (cx, cy)."""
    with Locations((cx, cy, z0 + 0.5 * h)):
        return Cylinder(radius=r, height=h, mode=mode)


def _cyl_x(x0: float, cy: float, cz: float, r: float, length: float, mode: Mode = Mode.ADD):
    """Horizontal cylinder along +X from x0 to x0+length."""
    with Locations((x0 + 0.5 * length, cy, cz)):
        return Cylinder(radius=r, height=length, rotation=(0, 90, 0), mode=mode)


def _cyl_y(cx: float, y0: float, cz: float, r: float, length: float, mode: Mode = Mode.ADD):
    """Horizontal cylinder along +Y from y0 to y0+length."""
    with Locations((cx, y0 + 0.5 * length, cz)):
        return Cylinder(radius=r, height=length, rotation=(90, 0, 0), mode=mode)


# =============================================================================
# 1. SCARA_01_Base_Pedestal (PETG) — Z = 0..46 mm
# =============================================================================
def build_scara_01_base_pedestal():
    """
    Base rests on Z = 0..46 mm.
    - 2020 V-Slot through-socket (20.4x20.4 mm) at (0, 0), clamped by 4x M5 side bolts.
    - Flanged footprint 156x130 mm (X in [-68, +88], Y in [-65, +65]) with 4x Ø5.5 mm corner ears.
    - Integrated NEMA 17 bottom motor pocket at (X=+32, Y=0): 42.4x42.4 pocket (Z=0..40),
      top deck Z=40..46 with 31x31 mm M3 pattern and Ø23 mm pilot bore.
    - Rear clip bosses at X = -68 mm (Y = ±28 mm) for SCARA_09 electronics box.
    """
    with BuildPart() as p:
        # 1. Main flanged base plate: X in [-68, +88] (156 mm), Y in [-65, +65] (130 mm), Z = 0..12 mm
        _rbox(10.0, 0.0, 0.0, 156.0, 130.0, 12.0, r=12.0)

        # 2. Central structural pedestal tower housing 2020 column (0,0) + NEMA 17 (+26,0): Z = 0..46 mm
        # Spans X in [-20, +58] (78 mm), Y in [-30, +30] (60 mm)
        _rbox(19.0, 0.0, 0.0, 78.0, 60.0, 46.0, r=8.0)

        # 3. Structural gusset ribs connecting tower to base flange (zero-support triangular/stepped ribs)
        for ry in (-20.0, 20.0):
            with BuildSketch(Plane.XZ.offset(-ry)) as gsk:
                Polygon([(-62.0, 11.0), (-18.0, 11.0), (-18.0, 42.0), (-26.0, 42.0)], align=None)
            extrude(gsk.sketch, amount=6.0, both=True)
            with BuildSketch(Plane.XZ.offset(-ry)) as gsk2:
                Polygon([(56.0, 11.0), (82.0, 11.0), (56.0, 38.0)], align=None)
            extrude(gsk2.sketch, amount=6.0, both=True)
        for rx in (-6.0, 26.0):
            with BuildSketch(Plane.YZ.offset(rx)) as gsk3:
                Polygon([(-58.0, 11.0), (-28.0, 11.0), (-28.0, 38.0)], align=None)
                Polygon([(58.0, 11.0), (28.0, 11.0), (28.0, 38.0)], align=None)
            extrude(gsk3.sketch, amount=6.0, both=True)

        # 4. Rear clip bosses at X = -68 mm for SCARA_09 (Y = ±28 mm, Z = 10..40 mm)
        for by in (-28.0, 28.0):
            _rbox(-63.0, by, 10.0, 10.0, 14.0, 30.0, r=2.0)

        # --- SUBTRACTIONS ---
        # 5. 2020 V-Slot through-socket at (0, 0)
        _rbox(0.0, 0.0, -1.0, VSLOT_SQ, VSLOT_SQ, 48.0, r=0.8, mode=Mode.SUBTRACT)

        # 6. 4x M5 side clamping bolts for 2020 column (±Y faces at X=0, Z=20 & Z=36)
        for cz in (20.0, 36.0):
            _cyl_y(0.0, -32.0, cz, M5_CLR / 2.0, 64.0, mode=Mode.SUBTRACT)

        # 7. NEMA 17 bottom motor pocket at (X=+32, Y=0): 42.4x42.4 mm, Z=0..40 mm
        _rbox(LS_X, 0.0, -1.0, 42.4, 42.4, 41.0, r=1.5, mode=Mode.SUBTRACT)
        # NEMA 17 Ø23.0 mm pilot bore through top deck (Z=39..47)
        _cyl_z(LS_X, 0.0, 38.0, 23.0 / 2.0, 10.0, mode=Mode.SUBTRACT)
        # NEMA 17 4x M3 mounting holes on 31x31 mm pattern
        for sx in (-15.5, 15.5):
            for sy in (-15.5, 15.5):
                _cyl_z(LS_X + sx, sy, 38.0, M3_CLR / 2.0, 10.0, mode=Mode.SUBTRACT)
        # NEMA 17 rear/side motor cable pass-through channel (+X side of motor pocket, Z=0..14)
        _rbox(LS_X + 26.0, 0.0, -1.0, 16.0, 14.0, 14.0, r=2.0, mode=Mode.SUBTRACT)

        # 8. 4x Ø5.5 mm corner workbench mounting holes
        for cx in (-56.0, 76.0):
            for cy in (-53.0, 53.0):
                _cyl_z(cx, cy, -1.0, 5.5 / 2.0, 15.0, mode=Mode.SUBTRACT)

        # 9. Rear clip boss M3 mounting holes along X at X=-68..-56, Y=±28, Z=28
        for by in (-28.0, 28.0):
            _cyl_x(-70.0, by, 28.0, M3_CLR / 2.0, 16.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 2. SCARA_02_Column_Top_Cap (PETG) — Z = 0..22 mm
# =============================================================================
def build_scara_02_column_top_cap():
    """
    Local Z = 0..22 mm.
    - 2020 V-Slot socket (20.4x20.4 mm, Z=0..16) at (0, 0) + M5 top & side bolts.
    - Top 608ZZ leadscrew bearing seat (Ø22.15x7.2 mm) at (X=+32, Y=0) with Ø10 mm shaft clearance.
    - Sleek rounded industrial outline with top chamfer.
    """
    with BuildPart() as p:
        # Sleek rounded body: X in [-16, +44] (60 mm), Y in [-18, +18] (36 mm), Z = 0..22 mm
        _rbox(17.0, 0.0, 0.0, 66.0, 36.0, 22.0, r=14.0)

        # Top edge chamfer for industrial finish
        top_edges = p.edges().filter_by(lambda e: abs(e.center().Z - 22.0) < 0.1)
        chamfer(top_edges, length=1.8)

        # 2020 V-Slot pocket at (0, 0), Z = 0..16 mm (leaves 6 mm solid cap on top)
        _rbox(0.0, 0.0, -1.0, VSLOT_SQ, VSLOT_SQ, 17.0, r=0.8, mode=Mode.SUBTRACT)
        # M5 center tap bolt through top cap at (0, 0)
        _cyl_z(0.0, 0.0, 15.0, M5_CLR / 2.0, 9.0, mode=Mode.SUBTRACT)
        # 2x M5 side clamp bolts along Y at Z = 8 mm
        _cyl_y(0.0, -20.0, 8.0, M5_CLR / 2.0, 40.0, mode=Mode.SUBTRACT)

        # 608ZZ bearing seat at (X=+32, Y=0): Ø22.15 x 7.2 mm from top (Z=14.8..22.0)
        _cyl_z(LS_X, 0.0, 14.8, B608_OD / 2.0, 8.2, mode=Mode.SUBTRACT)
        # Ø10.0 mm through shaft clearance bore
        _cyl_z(LS_X, 0.0, -1.0, 10.0 / 2.0, 24.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 3. SCARA_03_Z_Carriage_Shoulder (PETG) — Z = 0..54 mm
# =============================================================================
def build_scara_03_z_carriage_shoulder():
    """
    Local Z = 0..54 mm.
    - Wrap-around 2020 V-Slot linear carriage sleeve at (0, 0) (20.45 mm + 4x M4 tension slots).
    - Flanged T8 brass leadscrew nut seat at (X=+32, Y=0) (Ø10.4 bore + 4x M3 on Ø16 circle).
    - J1 Shoulder Pivot at (X=+62, Y=0) with 2x 608ZZ bearing seats (Ø22.15 top & bottom).
    - MG996R servo pocket (40.7x20.4 mm) offset cleanly beside J1 shaft at (X=+50, Y=+29).
    """
    with BuildPart() as p:
        # 1. Main wrap-around 2020 sleeve + T8 bridge: X in [-18, +62], Y in [-19, +19], Z = 0..54
        _rbox(22.0, 0.0, 0.0, 80.0, 38.0, 54.0, r=6.0)

        # 2. J1 Shoulder Pivot cylindrical boss at (X=+62, Y=0): Ø38 mm, Z = 0..54
        _cyl_z(J1_X, 0.0, 0.0, 19.0, 54.0)

        # 3. MG996R side-mounted servo housing cleanly offset at (X=+50, Y=+29), Z = 0..42
        # Servo body 40.7x20.4 spans X in [29.65, 70.35], Y in [18.8, 39.2]
        # Housing spans X in [22, 78] (56 mm), Y in [14, 44] (30 mm)
        _rbox(50.0, 29.0, 0.0, 56.0, 30.0, 42.0, r=5.0)

        # --- SUBTRACTIONS ---
        # 4. 2020 V-Slot linear carriage through-sleeve (20.45x20.45 mm) at (0, 0)
        _rbox(0.0, 0.0, -1.0, 20.45, 20.45, 56.0, r=0.6, mode=Mode.SUBTRACT)
        # 4x M4 tension bolt holes + side relief slots on ±Y faces (Z=12 and Z=42)
        for cz in (12.0, 42.0):
            _cyl_y(0.0, -22.0, cz, M4_CLR / 2.0, 44.0, mode=Mode.SUBTRACT)
        # Vertical flexure/tension slot on -X wall (2.0 mm wide)
        _rbox(-14.0, 0.0, 8.0, 10.0, 2.0, 38.0, r=0.5, mode=Mode.SUBTRACT)

        # 5. T8 flanged brass leadscrew nut seat at (X=+32, Y=0)
        # Center bore Ø10.4 mm all the way through
        _cyl_z(LS_X, 0.0, -1.0, 10.4 / 2.0, 56.0, mode=Mode.SUBTRACT)
        # Top recess Ø22.4 x 6.0 mm for T8 brass flange nut (Z=48..54)
        _cyl_z(LS_X, 0.0, 48.0, 22.4 / 2.0, 7.0, mode=Mode.SUBTRACT)
        # 4x M3 mounting holes on Ø16.0 mm bolt circle (45°, 135°, 225°, 315°)
        for deg in (45.0, 135.0, 225.0, 315.0):
            rad = math.radians(deg)
            hx = LS_X + 8.0 * math.cos(rad)
            hy = 8.0 * math.sin(rad)
            _cyl_z(hx, hy, 30.0, M3_CLR / 2.0, 25.0, mode=Mode.SUBTRACT)

        # 6. J1 Shoulder Pivot at (X=+62, Y=0): 2x 608ZZ bearing seats + Ø12 mm through-bore
        _cyl_z(J1_X, 0.0, -0.5, B608_OD / 2.0, 7.7, mode=Mode.SUBTRACT)       # Bottom seat Z=0..7.2
        _cyl_z(J1_X, 0.0, 46.8, B608_OD / 2.0, 7.7, mode=Mode.SUBTRACT)       # Top seat Z=46.8..54
        _cyl_z(J1_X, 0.0, -1.0, 12.0 / 2.0, 56.0, mode=Mode.SUBTRACT)         # Shaft clearance bore

        # 7. MG996R servo pocket (40.7x20.4 mm) at (X=+50, Y=+29)
        _rbox(50.0, 29.0, 4.0, MG_X, MG_Y, 40.0, r=1.0, mode=Mode.SUBTRACT)
        # Bottom ventilation / cable exit slot under servo pocket
        _rbox(50.0, 29.0, -1.0, 28.0, 12.0, 6.0, r=2.0, mode=Mode.SUBTRACT)
        # 4x M3 MG996R ear holes (49.5 x 10.0 mm pattern) from top of servo housing (Z=26..43)
        for sx in (-24.75, 24.75):
            for sy in (-5.0, 5.0):
                _cyl_z(50.0 + sx, 29.0 + sy, 24.0, M3_CLR / 2.0, 20.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 4. SCARA_04_Upper_Arm_L1 (PETG) — Z = 0..32 mm
# =============================================================================
def build_scara_04_upper_arm_l1():
    """
    Local Z = 0..32 mm.
    - J1 pivot bore (Ø8.1 mm + 25T horn recess) at (X=0, Y=0).
    - Rigid hollow-ribbed boxed structural arm with lightening pockets & internal cable tunnel
      extending along +X to J2 Elbow Pivot at (X=+150.0, Y=0).
    - 2x 608ZZ bearing seats (Ø22.15 mm) at J2 (X=150, Y=0) + inline MG996R elbow servo pocket.
    """
    with BuildPart() as p:
        # 1. Main boxed structural beam from X=0 to X=150, width 36 mm, Z=0..32
        _rbox(L1 / 2.0, 0.0, 0.0, L1, 36.0, 32.0, r=4.0)
        # Cylindrical end bosses at J1 (0,0) and J2 (150,0), Ø36 mm
        _cyl_z(0.0, 0.0, 0.0, 18.0, 32.0)
        _cyl_z(L1, 0.0, 0.0, 18.0, 32.0)

        # --- SUBTRACTIONS ---
        # 2. J1 Pivot at (0, 0): Ø8.1 mm through-bore + Ø25.4 x 3.2 mm 25T horn recess on underside
        _cyl_z(0.0, 0.0, -1.0, 8.1 / 2.0, 34.0, mode=Mode.SUBTRACT)
        _cyl_z(0.0, 0.0, -0.5, 25.4 / 2.0, 3.7, mode=Mode.SUBTRACT)
        # 4x M3 horn retention holes on Ø14.0 mm bolt circle
        for deg in (0.0, 90.0, 180.0, 270.0):
            rad = math.radians(deg)
            _cyl_z(7.0 * math.cos(rad), 7.0 * math.sin(rad), -1.0, M3_CLR / 2.0, 70.0, mode=Mode.SUBTRACT)

        # 3. Lightening pockets (cut from top down to Z=5.0 mm solid floor -> zero-support!)
        # 2 pockets between X=22 and X=78 (separated by 6 mm structural cross-rib at X=50)
        _rbox(34.5, 0.0, 5.0, 25.0, 24.0, 28.0, r=4.0, mode=Mode.SUBTRACT)
        _rbox(65.5, 0.0, 5.0, 25.0, 24.0, 28.0, r=4.0, mode=Mode.SUBTRACT)
        # Internal cable tunnel slot through the cross-rib & toward servo pocket (Z=6..18, width 12 mm)
        _rbox(50.0, 0.0, 6.0, 72.0, 12.0, 12.0, r=2.0, mode=Mode.SUBTRACT)

        # 4. Inline MG996R elbow servo pocket centered at (X=108.0, Y=0.0)
        # Spans X in [87.65, 128.35], ear holes at X = 108 ± 24.75 = [83.25, 132.75] (6.15 mm clear of J2 bore!)
        _rbox(108.0, 0.0, 4.0, MG_X, MG_Y, 29.0, r=1.0, mode=Mode.SUBTRACT)
        # Bottom cable/airflow slot under servo
        _rbox(108.0, 0.0, -1.0, 26.0, 12.0, 6.0, r=2.0, mode=Mode.SUBTRACT)
        # 4x M3 MG996R ear holes
        for sx in (-24.75, 24.75):
            for sy in (-5.0, 5.0):
                _cyl_z(108.0 + sx, sy, 12.0, M3_CLR / 2.0, 22.0, mode=Mode.SUBTRACT)

        # 5. J2 Elbow Pivot at (X=150.0, Y=0): 2x 608ZZ bearing seats + Ø12 mm through-bore
        _cyl_z(L1, 0.0, -0.5, B608_OD / 2.0, 7.7, mode=Mode.SUBTRACT)         # Bottom seat Z=0..7.2
        _cyl_z(L1, 0.0, 24.8, B608_OD / 2.0, 7.7, mode=Mode.SUBTRACT)         # Top seat Z=24.8..32
        _cyl_z(L1, 0.0, -1.0, 12.0 / 2.0, 34.0, mode=Mode.SUBTRACT)           # Center bore

    return p.part


# =============================================================================
# 5. SCARA_05_Forearm_L2 (PETG) — Z = 0..28 mm
# =============================================================================
def build_scara_05_forearm_l2():
    """
    Local Z = 0..28 mm.
    - J2 pivot bore (Ø8.1 mm + 25T horn recess) at (X=0, Y=0).
    - Sleek tapered hollow structural forearm extending along +X to J4 Wrist Pivot at (X=+130.0, Y=0).
    - 608ZZ bearing seat (Ø22.15 mm) at J4 + inline SG90 wrist-roll servo pocket (23.2x12.6 mm).
    """
    with BuildPart() as p:
        # 1. Tapered structural hull from J2 (width 34 mm) to J4 (width 30 mm), Z = 0..28 mm
        with BuildSketch(Plane.XY) as sk:
            Polygon([(0.0, -17.0), (L2, -15.0), (L2, 15.0), (0.0, 17.0)], align=None)
        extrude(sk.sketch, amount=28.0)
        # End bosses: Ø34 mm at J2 (0,0), Ø30 mm at J4 (130,0)
        _cyl_z(0.0, 0.0, 0.0, 17.0, 28.0)
        _cyl_z(L2, 0.0, 0.0, 15.0, 28.0)

        # --- SUBTRACTIONS ---
        # 2. J2 Pivot at (0, 0): Ø8.1 mm through-bore + Ø25.4 x 3.2 mm 25T horn recess on underside
        _cyl_z(0.0, 0.0, -1.0, 8.1 / 2.0, 30.0, mode=Mode.SUBTRACT)
        _cyl_z(0.0, 0.0, -0.5, 25.4 / 2.0, 3.7, mode=Mode.SUBTRACT)
        for deg in (0.0, 90.0, 180.0, 270.0):
            rad = math.radians(deg)
            _cyl_z(7.0 * math.cos(rad), 7.0 * math.sin(rad), -1.0, M3_CLR / 2.0, 70.0, mode=Mode.SUBTRACT)

        # 3. Two lightening pockets + cable channel (solid 4.5 mm bottom floor -> zero-support!)
        _rbox(34.0, 0.0, 4.5, 26.0, 20.0, 24.5, r=4.0, mode=Mode.SUBTRACT)
        _rbox(66.0, 0.0, 4.5, 26.0, 18.0, 24.5, r=4.0, mode=Mode.SUBTRACT)
        # Cable pass-through channel through cross-rib toward SG90 pocket
        _rbox(56.0, 0.0, 5.5, 68.0, 10.0, 10.0, r=2.0, mode=Mode.SUBTRACT)

        # 4. Inline SG90 wrist-roll servo pocket centered at (X=100.0, Y=0.0)
        # SG90 body 23.2x12.6 spans X in [88.4, 111.6], ear holes at X = 100 ± 14.0 = [86.0, 114.0]
        _rbox(100.0, 0.0, 4.0, SG_X, SG_Y, 25.0, r=0.8, mode=Mode.SUBTRACT)
        _rbox(100.0, 0.0, -1.0, 14.0, 8.0, 6.0, r=1.5, mode=Mode.SUBTRACT)
        for sx in (-14.0, 14.0):
            _cyl_z(100.0 + sx, 0.0, 10.0, 2.4 / 2.0, 20.0, mode=Mode.SUBTRACT)

        # 5. J4 Wrist Pivot at (X=130.0, Y=0): 608ZZ bearing seats (top & bottom) + Ø12 mm bore
        _cyl_z(L2, 0.0, -0.5, B608_OD / 2.0, 7.7, mode=Mode.SUBTRACT)
        _cyl_z(L2, 0.0, 20.8, B608_OD / 2.0, 7.7, mode=Mode.SUBTRACT)
        _cyl_z(L2, 0.0, -1.0, 12.0 / 2.0, 30.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 6. SCARA_06_Wrist_Tool_Flange (PETG) — Z = 0..22 mm
# =============================================================================
def build_scara_06_wrist_tool_flange():
    """
    Local Z = 0..22 mm, centered at (0, 0).
    - Lower universal tool flange (42x28x6 mm, 32x18 mm 4x M3 hole pattern — 100% Delta Robot compatible!).
    - Stepped collar (Ø16 mm, Z=6..11 mm) + upper Ø8 mm shaft hub (Ø7.95 mm slip fit into 608ZZ, Z=11..22 mm).
    """
    with BuildPart() as p:
        # Lower universal tool flange Z = 0..6 mm
        _rbox(0.0, 0.0, 0.0, 42.0, 28.0, 6.0, r=5.0)
        # Transition collar Z = 6..11 mm (bearing inner race seat)
        _cyl_z(0.0, 0.0, 6.0, 7.5, 5.0)
        # Upper Ø8 mm shaft hub Z = 11..22 mm (7.95 mm for smooth 608ZZ ID=8.00 fit)
        _cyl_z(0.0, 0.0, 11.0, 7.95 / 2.0, 28.0)

        # 4x M3 tool flange holes on 32 x 18 mm pattern
        for sx in (-16.0, 16.0):
            for sy in (-9.0, 9.0):
                _cyl_z(sx, sy, -1.0, M3_CLR / 2.0, 8.0, mode=Mode.SUBTRACT)
        # Bolted metal 25T disc horn: OD25 x3, BCD14, M3 clearance.
        _cyl_z(0, 0, -0.5, 25.4 / 2, 3.7, mode=Mode.SUBTRACT)
        for deg in (0, 90, 180, 270):
            a = math.radians(deg)
            _cyl_z(7*math.cos(a), 7*math.sin(a), -1, M3_CLR/2, 12, mode=Mode.SUBTRACT)
        # Central M3 axial retention bolt hole all the way through
        _cyl_z(0.0, 0.0, -1.0, M3_CLR / 2.0, 24.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 7. SCARA_07_Mini_Parallel_Gripper_Body (PETG) — 44x26x22 mm
# =============================================================================
def build_scara_07_mini_parallel_gripper_body():
    """
    Compact SG90 parallel gripper housing (44x26x22 mm, Z = 0..22 mm).
    - Top 32x18 mm (4x M3) universal tool flange pattern.
    - Central SG90 servo pocket (23.2x12.6 mm) + 2x M2.5 mounting ear holes.
    - Twin horizontal finger guide slots along X for SCARA_08 fingers.
    """
    with BuildPart() as p:
        # Outer body 44 x 26 x 22 mm
        _rbox(0.0, 0.0, 0.0, 44.0, 26.0, 22.0, r=3.0)

        # Top 32 x 18 mm (4x M3) mounting holes (from top Z=12..23)
        for sx in (-16.0, 16.0):
            for sy in (-9.0, 9.0):
                _cyl_z(sx, sy, 12.0, M3_CLR / 2.0, 11.0, mode=Mode.SUBTRACT)

        # Central SG90 servo pocket (23.2 x 12.6 mm) cut from Z=6..23
        _rbox(0.0, 0.0, 6.0, SG_X, SG_Y, 17.0, r=0.8, mode=Mode.SUBTRACT)
        # 2x M2.5 SG90 ear holes at X = ±14.0 mm
        for sx in (-14.0, 14.0):
            _cyl_z(sx, 0.0, 10.0, 2.5 / 2.0, 13.0, mode=Mode.SUBTRACT)

        # Twin horizontal finger guide slots along X (front/back rails at Z=1.5..7.5, Y=±7.0)
        _rbox(0.0, 0.0, 1.5, 46.0, 12.4, 6.0, r=0.5, mode=Mode.SUBTRACT)
        # Bottom drive linkage clearance slot
        _rbox(0.0, 0.0, -1.0, 34.0, 6.0, 4.0, r=1.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 8. SCARA_08_Gripper_Fingers_L_R (PLA+) — 36x12x18 mm (print x2)
# =============================================================================
def build_scara_08_gripper_fingers():
    """
    Precision toothed parallel gripper finger (36x12x18 mm, Z = 0..18 mm, print x2).
    - Upper guide rail (X in [-18, +2], Y in [-6, +6], Z in [0, 5.6]) sliding in SCARA_07.
    - Vertical jaw blade (X in [+2, +18], Z in [0, 18]) with 4 serrated grip teeth on +X face.
    - Transverse drive pin slot for SG90 linkage horn.
    """
    with BuildPart() as p:
        # 1. Guide rail slider block: X in [-18, +18] (36 mm), Y in [-6, +6] (12 mm), Z = 0..5.6
        _rbox(0.0, 0.0, 0.0, 36.0, 12.0, 5.6, r=1.2)
        # 2. Vertical gripping jaw: X in [+8, +18] (10 mm), Y in [-6, +6] (12 mm), Z = 0..18
        _rbox(13.0, 0.0, 0.0, 10.0, 12.0, 18.0, r=1.2)
        # Stiffening fillet gusset between rail and jaw
        with BuildSketch(Plane.XZ) as gsk:
            Polygon([(2.0, 5.0), (9.0, 5.0), (9.0, 14.0)], align=None)
        extrude(gsk.sketch, amount=4.0, both=True)

        # 3. Transverse Scotch-yoke drive slot in slider (X=-6, Y in [-3.5, +3.5])
        with BuildSketch(Plane.XY.offset(-1.0)) as ssk:
            with Locations((-6.0, 0.0)):
                SlotOverall(7.5, 3.2, rotation=90)
        extrude(ssk.sketch, amount=8.0, mode=Mode.SUBTRACT)

        # 4. 4x serrated grip V-grooves on inner jaw face (X = +18, Z = 8, 10.5, 13, 15.5)
        for gz in (8.0, 10.5, 13.0, 15.5):
            with BuildSketch(Plane.XZ) as tsk:
                Polygon([(18.2, gz - 0.9), (16.8, gz), (18.2, gz + 0.9)], align=None)
            extrude(tsk.sketch, amount=7.0, both=True, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 9. SCARA_09_Electronics_Box_Base (PETG) — 116x86x36 mm
# =============================================================================
def build_scara_09_electronics_box_base():
    """
    Clean industrial control box (116x86x36 mm, Z = 0..36 mm, centered at (0,0)).
    - 3.0 mm walls & floor, 4x corner M3 heat-set lid bosses.
    - Internal M2.5/M3 PCB standoffs (h = 6 mm) for ESP32, TMC2209, PCA9685, W5500.
    - Side cable grommets (USB, Ethernet, 12 V DC, motor/servo harness).
    - 2x M3 (40 mm C-C) side-interface holes on +Y wall for optional PC817 24 V PLC module.
    - 2x M3 rear-mount holes (56 mm C-C) on +X wall matching SCARA_01 rear bosses.
    """
    with BuildPart() as p:
        # 1. Outer enclosure shell: 116 x 86 x 36 mm
        _rbox(0.0, 0.0, 0.0, 116.0, 86.0, 36.0, r=5.0)
        # Hollow interior: 110 x 80 x 34 mm starting at Z=3.0 mm
        _rbox(0.0, 0.0, 3.0, 110.0, 80.0, 34.0, r=3.0, mode=Mode.SUBTRACT)

        # 2. 4x Corner lid screw bosses (Z = 3..35 mm) with Ø4.55 mm M3 heat-set bores
        for cx in (-51.0, 51.0):
            for cy in (-36.0, 36.0):
                _cyl_z(cx, cy, 3.0, 4.5, 32.0)
                _cyl_z(cx, cy, 25.0, M3_INS / 2.0, 12.0, mode=Mode.SUBTRACT)

        # 3. Internal PCB standoffs (Z = 3..9 mm, OD 5.5 mm, ID 2.5 mm)
        # Zone 1: ESP32 DevKit V1 (top-left), Zone 2: TMC2209 (bottom-left),
        # Zone 3: PCA9685 (top-right), Zone 4: W5500 (bottom-right)
        standoffs = [
            # ESP32 (48 x 23 mm pattern)
            (-46.0, 12.0), (-46.0, 31.0), (-4.0, 12.0), (-4.0, 31.0),
            # TMC2209 carrier (22 x 16 mm)
            (-42.0, -28.0), (-42.0, -10.0), (-18.0, -28.0), (-18.0, -10.0),
            # PCA9685 (56 x 19 mm -> compact 44 x 19 mm inside box)
            (10.0, 12.0), (10.0, 31.0), (46.0, 12.0), (46.0, 31.0),
            # W5500 SPI Ethernet (36 x 22 mm)
            (12.0, -30.0), (12.0, -10.0), (44.0, -30.0), (44.0, -10.0),
        ]
        for sx, sy in standoffs:
            _cyl_z(sx, sy, 3.0, 2.75, 6.0)
            _cyl_z(sx, sy, 3.5, 2.4 / 2.0, 6.5, mode=Mode.SUBTRACT)

        # --- SIDE CUTOUTS & INTERFACES ---
        # 4. -X wall: USB-C/Micro-USB slot (Y=+22, Z=15) & 12V DC barrel grommet (Y=-20, Z=16)
        _rbox(-58.0, 22.0, 11.0, 8.0, 13.0, 9.0, r=1.5, mode=Mode.SUBTRACT)
        _cyl_x(-62.0, -20.0, 16.0, 5.5, 10.0, mode=Mode.SUBTRACT)

        # 5. -Y wall: RJ45 W5500 Ethernet cutout (X=+28, Z=12..26) & motor/servo cable grommet (X=-24, Z=14..26)
        _rbox(28.0, -43.0, 12.0, 17.0, 8.0, 14.0, r=1.5, mode=Mode.SUBTRACT)
        _rbox(-24.0, -43.0, 14.0, 22.0, 8.0, 12.0, r=2.0, mode=Mode.SUBTRACT)

        # 6. +Y wall: 2x M3 (40 mm C-C) side-interface for optional PC817 24 V PLC module + wire slot
        for sx in (-20.0, 20.0):
            _cyl_y(sx, 38.0, 20.0, M3_CLR / 2.0, 10.0, mode=Mode.SUBTRACT)
        _rbox(0.0, 43.0, 16.0, 18.0, 8.0, 8.0, r=1.5, mode=Mode.SUBTRACT)

        # 7. +X wall: 2x M3 mounting holes (Y = ±28 mm, Z = 18 mm) matching SCARA_01 rear bosses
        for sy in (-28.0, 28.0):
            _cyl_x(52.0, sy, 18.0, M3_CLR / 2.0, 10.0, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 10. SCARA_10_Electronics_Box_Lid (PLA+) — 116x86x5 mm
# =============================================================================
def build_scara_10_electronics_box_lid():
    """
    Vented snap/screw lid (116x86x5 mm, Z = 0..5 mm, centered at (0,0)).
    - Outer plate 116x86x3 mm + inner alignment lip (109.2x79.2x2 mm, Z=3..5 mm) for clean seating.
    - Cooling louver ventilation slots across the center.
    - 4x M3 corner countersunk holes matching SCARA_09 bosses.
    """
    with BuildPart() as p:
        # 1. Outer lid plate Z = 0..3.0 mm
        _rbox(0.0, 0.0, 0.0, 116.0, 86.0, 3.0, r=5.0)
        # 2. Inner perimeter alignment lip Z = 3.0..5.0 mm (ring, cut out center & corners)
        _rbox(0.0, 0.0, 3.0, 109.0, 79.0, 2.0, r=3.0)
        _rbox(0.0, 0.0, 2.8, 103.0, 73.0, 2.5, r=2.0, mode=Mode.SUBTRACT)
        # Clear corner boss areas in lip
        for cx in (-51.0, 51.0):
            for cy in (-36.0, 36.0):
                _cyl_z(cx, cy, 2.8, 6.2, 2.6, mode=Mode.SUBTRACT)

        # 3. Cooling louver slots (2 banks of 8 slots)
        for bank_y in (-18.0, 18.0):
            for i in range(8):
                sx = -35.0 + i * 10.0
                _rbox(sx, bank_y, -1.0, 4.0, 26.0, 5.0, r=1.8, mode=Mode.SUBTRACT)

        # 4. 4x M3 corner countersunk screw holes
        for cx in (-51.0, 51.0):
            for cy in (-36.0, 36.0):
                _cyl_z(cx, cy, -1.0, M3_CLR / 2.0, 7.0, mode=Mode.SUBTRACT)
                _cyl_z(cx, cy, -0.2, 6.2 / 2.0, 1.8, mode=Mode.SUBTRACT)

    return p.part


# =============================================================================
# 11. SCARA_11_Workpiece_Sorting_Base (PLA+) — Z = 0..14 mm
# =============================================================================
def build_scara_11_workpiece_sorting_base():
    """
    Curved arc sorting tray (Z = 0..14 mm) with:
    - 3x Ø36 mm puck pockets (Ø36.6 mm clearance, 8 mm deep) along arc R = 195 mm
      at angles -32°, 0°, +32° in local coords (centered cleanly to sit under SCARA J1 workspace).
    - 3x recessed rectangular sorting/index slots radially inside each puck pocket.
    - Fits 220x220 mm print bed when rotated 45° (~192x192 mm footprint)!
    """
    r_arc = 195.0
    r_in = 171.0
    r_out = 219.0
    a_deg = 32.0
    a_rad = math.radians(a_deg)

    p_in_neg = (r_in * math.cos(-a_rad), r_in * math.sin(-a_rad))
    p_in_pos = (r_in * math.cos(a_rad), r_in * math.sin(a_rad))
    p_out_neg = (r_out * math.cos(-a_rad), r_out * math.sin(-a_rad))
    p_out_pos = (r_out * math.cos(a_rad), r_out * math.sin(a_rad))

    with BuildPart() as p:
        # 1. Smooth annular arc body from -32° to +32°, R in [171, 219], Z = 0..14 mm
        with BuildSketch(Plane.XY) as sk:
            with BuildLine():
                CenterArc((0.0, 0.0), r_in, -a_deg, 2.0 * a_deg)
                Line(p_in_pos, p_out_pos)
                CenterArc((0.0, 0.0), r_out, a_deg, -2.0 * a_deg)
                Line(p_out_neg, p_in_neg)
            make_face()
        extrude(sk.sketch, amount=14.0)
        # Tangent circular end caps around the ±32° puck pockets (radius 24.0 mm)
        for deg in (-a_deg, a_deg):
            rad = math.radians(deg)
            _cyl_z(r_arc * math.cos(rad), r_arc * math.sin(rad), 0.0, (r_out - r_in) / 2.0, 14.0)

        # 2. 3x Ø36 mm puck pockets (Ø36.6 mm clearance, Z = 6..14.5 mm) at -32°, 0°, +32°
        for deg in (-32.0, 0.0, 32.0):
            rad = math.radians(deg)
            px = r_arc * math.cos(rad)
            py = r_arc * math.sin(rad)
            _cyl_z(px, py, 6.0, 36.6 / 2.0, 9.0, mode=Mode.SUBTRACT)

            # Recessed index/sorting slot radially inside each puck pocket (Z = 10..14.5 mm)
            sx = (r_in + 5.0) * math.cos(rad)
            sy = (r_in + 5.0) * math.sin(rad)
            with BuildSketch(Plane.XY.offset(10.0)) as slsk:
                with Locations((sx, sy)):
                    SlotOverall(18.0, 4.5, rotation=deg + 90.0)
            extrude(slsk.sketch, amount=5.0, mode=Mode.SUBTRACT)

        # 3. 2x Ø4.4 mm workbench alignment/fixing holes midway between pockets (-16°, +16°)
        for deg in (-16.0, 16.0):
            rad = math.radians(deg)
            _cyl_z(r_arc * math.cos(rad), r_arc * math.sin(rad), -1.0, M4_CLR / 2.0, 16.0, mode=Mode.SUBTRACT)

    return p.part


BUILDERS = [
    ("SCARA_01_Base_Pedestal", "PETG", build_scara_01_base_pedestal),
    ("SCARA_02_Column_Top_Cap", "PETG", build_scara_02_column_top_cap),
    ("SCARA_03_Z_Carriage_Shoulder", "PETG", build_scara_03_z_carriage_shoulder),
    ("SCARA_04_Upper_Arm_L1", "PETG", build_scara_04_upper_arm_l1),
    ("SCARA_05_Forearm_L2", "PETG", build_scara_05_forearm_l2),
    ("SCARA_06_Wrist_Tool_Flange", "PETG", build_scara_06_wrist_tool_flange),
    ("SCARA_07_Mini_Parallel_Gripper_Body", "PETG", build_scara_07_mini_parallel_gripper_body),
    ("SCARA_08_Gripper_Fingers_L_R", "PLA+", build_scara_08_gripper_fingers),
    ("SCARA_09_Electronics_Box_Base", "PETG", build_scara_09_electronics_box_base),
    ("SCARA_10_Electronics_Box_Lid", "PLA+", build_scara_10_electronics_box_lid),
    ("SCARA_11_Workpiece_Sorting_Base", "PLA+", build_scara_11_workpiece_sorting_base),
]


def main() -> None:
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 98)
    print("AAMS Pakke 5: 4-Akset SCARA Robot (RRPR, Rev A) — OpenCASCADE B-Rep CAD Generator")
    print("=" * 98)
    print(f"{'Part ID':38s} | {'Mat':4s} | {'Solids':6s} | {'BBox (X x Y x Z mm)':24s} | {'Mass (g)':8s}")
    print("-" * 98)

    total_mass_g = 0.0
    for part_id, mat, fn in BUILDERS:
        part = fn()
        solids = part.solids()
        assert len(solids) == 1, f"{part_id} expected 1 solid, got {len(solids)}"

        bb = part.bounding_box()
        dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z

        # Solid volume (mm^3 -> cm^3) & estimated printed mass (30% infill + 4 walls ~ 0.60 effective fill)
        vol_cm3 = part.volume / 1000.0
        density = 1.27 if mat == "PETG" else 1.24
        mass_g = vol_cm3 * density * 0.60
        total_mass_g += mass_g * (2 if part_id == "SCARA_08_Gripper_Fingers_L_R" else 1)

        step_path = STEP_DIR / f"{part_id}.step"
        stl_path = STL_DIR / f"{part_id}.stl"
        web_stl_path = WEB_STL_DIR / f"{part_id}.stl"

        export_step(part, str(step_path))
        export_stl(part, str(stl_path), tolerance=0.05, angular_tolerance=0.1, ascii_format=False)

        # Quick watertightness verification via trimesh
        mesh = trimesh.load(str(stl_path), force="mesh")
        wt = "OK" if mesh.is_watertight else "WARN"
        print(
            f"{part_id:38s} | {mat:4s} | {len(solids):3d} {wt:2s} | "
            f"{dx:6.1f} x {dy:6.1f} x {dz:5.1f} mm | {mass_g:7.1f} g"
        )

    print("-" * 98)
    print(f"Total estimated printed filament mass (12 parts incl. 2x SCARA_08): {total_mass_g:.1f} g")
    print(f"Exported 11 .step -> {STEP_DIR}")
    print(f"Exported 11 binary .stl -> {STL_DIR}")


if __name__ == "__main__":
    main()
