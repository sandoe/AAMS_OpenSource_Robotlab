#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 5: 4-Akset SCARA Robot (RRPR, Rev A) — Heavy Duty (1,5–2,0 kg) Upgrade
OpenCASCADE B-Rep Solid CAD Generator (build123d) -> .STEP, binary .STL & .3MF
==============================================================================
Generates 4 single-solid (Solids=1), watertight, zero-support, 3D-printable
Heavy Duty drop-in replacement parts with 100% exact coordinate compatibility
with the Standard SCARA (X_T8 = +32 mm, X_J1 = +62 mm, L1 = 150 mm, L2 = 130 mm):

  1. SCARA_HD_03_Z_Carriage_MGN12H   (PETG) — Z = 0..64 mm, MGN12H + DS3218
  2. SCARA_HD_04_Upper_Arm_L1_Heavy  (PETG) — Z = 0..42 mm, W=44 mm, truss + DS3218
  3. SCARA_HD_05_Forearm_L2_Heavy    (PETG) — Z = 0..36 mm, W=40 mm, truss + MG996R
  4. SCARA_HD_07_Heavy_Gripper_MG996R (PETG) — 56x36x34 mm, MG996R + 32x18 flange

The 4 parts are packed onto a Prusa MK4 250x210 mm .3mf plate by generate_scara_3mf_plates.py:
  Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf
across bambu_orca/, prusa/, and creality_generic/.
"""

from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh
import yaml
from build123d import (
    BuildPart,
    BuildSketch,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    RectangleRounded,
    chamfer,
    export_step,
    export_stl,
    extrude,
)

import sys

GEN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN_DIR))
from scara_joints import horn_recess, servo_pocket_down, servo_pocket_up  # noqa: E402

ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent
PARAMS_PATH = GEN_DIR / "scara_params.yaml"

HD_STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "heavy_duty_2kg" / "step"
HD_STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "heavy_duty_2kg" / "stl"
WEB_STL_DIR = REPO_ROOT / "web" / "public" / "models" / "scara"
PRINT_DIR = ROOT_DIR / "02_print_files"

with open(PARAMS_PATH, "r", encoding="utf-8") as fh:
    PARAMS = yaml.safe_load(fh)

KIN = PARAMS["kinematics"]
TOL = PARAMS["tolerances"]
SERVOS = PARAMS["servos"]
HORNS = PARAMS["horns"]

# Key SSOT dimensions (mm) — 100% synchronized with Standard SCARA
L1 = float(KIN["l1_upper_arm_mm"])            # 150.0
L2 = float(KIN["l2_forearm_mm"])              # 130.0
LS_X = float(KIN["leadscrew_offset_x_mm"])    # 32.0
J1_X = float(KIN["j1_pivot_offset_x_mm"])     # 62.0

B608_OD = float(TOL["bearing_608zz_od_mm"])   # 22.15
M3_CLR = float(TOL["m3_clearance_mm"])        # 3.30
MG_X, MG_Y, MG_Z = [float(v) for v in TOL["mg996r_body_mm"]]  # 40.7, 20.4, 38.0 (identical for DS3218)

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


# =============================================================================
# 1. SCARA_HD_03_Z_Carriage_MGN12H (PETG) — Z = 0..64 mm
# =============================================================================
def build_scara_hd_03_z_carriage_mgn12h():
    """
    Heavy Duty Z-Carriage (Local Z = 0..64 mm, taller & stiffer than Standard 54 mm).
    - Wrap-around rigid C-frame housing the 2020 V-Slot column at (0, 0) + MGN12H linear
      rail carriage block on the -X face (MGN12H mounting face at X = -23.0 mm) with
      flat 8 mm rear mounting plate & 4x M3 counterbored bolt holes on 20x20 mm pattern
      (Y = ±10.0 mm, Z = 22.0 & 42.0 mm).
    - Thick 10 mm structural side walls & tapered gussets bridging forward to:
      - T8x8 flanged brass leadscrew nut seat at (X=+32.0, Y=0.0)
      - J1 Shoulder Pivot at (X=+62.0, Y=0.0) with 2x 608ZZ bearings (Ø22.15 mm)
    - DS3218 (20 kg, 40.7x20.4 mm) side-mounted servo pocket at (X=+50.0, Y=+32.0).
    """
    h = 64.0
    with BuildPart() as p:
        # 1. Main wrap-around chassis: X in [-31, +62] (93 mm), Y in [-24, +24] (48 mm), Z = 0..64
        _rbox(15.5, 0.0, 0.0, 93.0, 48.0, h, r=5.0)

        # 2. Heavy J1 DIREKTE servohus (koaksialt, DS3218 spline OP): X in [40, 104], Y in [-18, +18]
        #    Kropstop Z = 62.5, spline-bosse 2.0 -> horn-bund 64.5 (= HD overarm-underside)
        _rbox(72.0, 0.0, 0.0, 64.0, 36.0, h - 1.5, r=5.0)

        # 3. Thick 10 mm structural gusset ribs on -Y side (Z = 0..56 mm) & +Y rear flank
        # -Y external gusset flange reinforcing MGN12H -> T8 -> J1 bridge
        with BuildSketch(Plane.XY) as g_neg:
            Polygon(
                [(-29.0, -23.0), (62.0, -20.0), (54.0, -28.0), (-26.0, -28.0)],
                align=None,
            )
        extrude(g_neg.sketch, amount=58.0)

        # 4. (servohus er nu koaksialt på J1-aksen, se pkt. 2)

        # --- SUBTRACTIONS ---
        # 5. Open-clearance through-channel for 2020 V-Slot ([-10,+10]) + MGN12H block ([-23,-10])
        # Spans X in [-23.0, +12.0] (35.0 mm), Y in [-14.2, +14.2] (28.4 mm — clears 27 mm MGN12H)
        # Leaves 8.0 mm flat rear mounting plate (X in [-31, -23]) and ~9.8 mm thick side walls!
        _rbox(-5.5, 0.0, -1.0, 35.0, 28.4, h + 2.0, r=1.0, mode=Mode.SUBTRACT)

        # 6. 4x M3 MGN12H bolt pattern (20 x 20 mm) through rear mounting plate (X = -31..-23)
        # Centered at Y = ±10.0 mm, Z = 32 ± 10.0 mm (22.0 & 42.0 mm), with Ø6.2 mm counterbores
        for my in (-10.0, 10.0):
            for mz in (22.0, 42.0):
                _cyl_x(-32.0, my, mz, M3_CLR / 2.0, 12.0, mode=Mode.SUBTRACT)
                _cyl_x(-32.0, my, mz, 6.2 / 2.0, 4.5, mode=Mode.SUBTRACT)

        # 7. T8x8 flanged brass leadscrew nut seat at (X=+32, Y=0)
        _cyl_z(LS_X, 0.0, -1.0, 10.2 / 2.0, h + 2.0, mode=Mode.SUBTRACT)
        # Top recess Ø22.4 x 6.0 mm for T8 brass flange nut (Z = 58..64)
        _cyl_z(LS_X, 0.0, h - 6.0, 22.2 / 2.0, 7.0, mode=Mode.SUBTRACT)
        # 4x M3 mounting holes on Ø16.0 mm bolt circle (45°, 135°, 225°, 315°)
        for deg in (45.0, 135.0, 225.0, 315.0):
            rad = math.radians(deg)
            hx = LS_X + 8.0 * math.cos(rad)
            hy = 8.0 * math.sin(rad)
            _cyl_z(hx, hy, h - 24.0, 2.4 / 2.0, 25.0, mode=Mode.SUBTRACT)

        # 8. J1 DS3218 servopocket — udgangsaksel PRÆCIS på (J1_X, 0), spline op, kropstop Z = h - 1.5
        servo_pocket_up(J1_X, 0.0, h - 1.5, SERVOS["mg996r"], direction=+1)

    return p.part


# =============================================================================
# 2. SCARA_HD_04_Upper_Arm_L1_Heavy (PETG) — Z = 0..42 mm, W = 44 mm
# =============================================================================
def build_scara_hd_04_upper_arm_l1_heavy():
    """
    Heavy Duty Upper Arm L1 (Local Z = 0..42 mm, width 44 mm -> >2.6x bending stiffness).
    - J1 pivot bore (Ø8.1 mm + 25T horn recess + 4x M3) at (X=0, Y=0).
    - Warren triangular truss ribs + internal cable tunnel (zero-support solid 6 mm floor).
    - DS3218 (20 kg, 40.7x20.4 mm) inline elbow servo pocket at (X=+106, Y=0).
    - J2 elbow pivot at (X=+150.0, Y=0) with 2x 608ZZ bearings (Ø22.15 mm).
    """
    h = 42.0
    w = 44.0
    with BuildPart() as p:
        # 1. Main boxed structural beam from X=0 to X=150, width 44 mm, Z = 0..42
        _rbox(L1 / 2.0, 0.0, 0.0, L1, w, h, r=4.0)
        # Heavy cylindrical end boss at J1 (0,0), Ø44 mm + J2 servo block (koaksialt), Z = 0..46
        _cyl_z(0.0, 0.0, 0.0, w / 2.0, h)
        _rbox(142.0, 0.0, 0.0, 64.0, w, h + 4.0, r=6.0)
        _cyl_z(L1, 0.0, 0.0, w / 2.0, h + 4.0)

        # --- SUBTRACTIONS ---
        # 2. J1 horn-interface (underside): Ø25.4 x 3.2 recess + 4x M3 + Ø8.1 skrueadgang
        horn_recess(0.0, 0.0, 0.0, HORNS["alu25t"], facing="bottom")

        # 3. Structural Warren triangular truss pockets (cut from top down to Z=6.0 mm solid floor)
        # Leaves 6.5 mm outer walls and ~7 mm thick diagonal truss ribs!
        truss_tris = [
            [(21.0, -15.5), (44.0, -15.5), (32.5, 10.5)],
            [(39.0, 15.5), (60.0, 15.5), (49.5, -10.5)],
            [(55.0, -15.5), (77.0, -15.5), (66.0, 10.5)],
        ]
        for pts in truss_tris:
            with BuildSketch(Plane.XY.offset(6.0)) as tsk:
                Polygon(pts, align=None)
            extrude(tsk.sketch, amount=h - 5.0, mode=Mode.SUBTRACT)

        # Internal cable tunnel (Z=7..21, W=12) til J2-servoen
        _rbox(78.0, 0.0, 7.0, 120.0, 12.0, 14.0, r=2.0, mode=Mode.SUBTRACT)

        # 4. J2 DS3218 pocket — spline NED, udgangsaksel PRÆCIS på (L1, 0), udgangsflade Z=0
        servo_pocket_down(L1, 0.0, 0.0, SERVOS["mg996r"], direction=-1)

    return p.part


# =============================================================================
# 3. SCARA_HD_05_Forearm_L2_Heavy (PETG) — Z = 0..36 mm, W = 40 mm
# =============================================================================
def build_scara_hd_05_forearm_l2_heavy():
    """
    Heavy Duty Forearm L2 (Local Z = 0..36 mm, width 40 mm).
    - J2 pivot bore (Ø8.1 mm + 25T horn recess + 4x M3) at (X=0, Y=0).
    - Reinforced triangular truss ribs + internal cable tunnel (solid 5.5 mm floor).
    - Upgraded MG996R wrist-roll servo pocket (40.7x20.4 mm) at (X=+86.0, Y=0.0).
    - J4 wrist pivot at (X=+130.0, Y=0.0) with 2x 608ZZ bearing seats (Ø22.15 mm).
    """
    h = 36.0
    w = 40.0
    with BuildPart() as p:
        # 1. Heavy boxed beam from X=0 to X=130, width 40 mm, Z = 0..36
        _rbox(L2 / 2.0, 0.0, 0.0, L2, w, h, r=4.0)
        # End bosses: Ø40 mm at J2 (0,0); J4 MG996R-blok (koaksialt) X in [94, 160]
        _cyl_z(0.0, 0.0, 0.0, w / 2.0, h)
        _rbox(127.0, 0.0, 0.0, 66.0, w, h + 6.0, r=6.0)
        _cyl_z(L2, 0.0, 0.0, w / 2.0, h + 6.0)

        # --- SUBTRACTIONS ---
        # 2. J2 horn-interface på OVERSIDEN (Z=h): recess + 4x M3 + Ø8.1 adgang
        horn_recess(0.0, 0.0, h, HORNS["alu25t"], facing="top")

        # 3. Reinforced triangular truss pockets (cut from top down to Z=5.5 mm solid floor)
        # Leaves 6.5 mm outer walls and ~6.5 mm thick diagonal truss rib!
        truss_tris = [
            [(19.0, -13.5), (40.0, -13.5), (29.5, 9.5)],
            [(36.0, 13.5), (56.0, 13.5), (46.0, -9.5)],
        ]
        for pts in truss_tris:
            with BuildSketch(Plane.XY.offset(5.5)) as tsk:
                Polygon(pts, align=None)
            extrude(tsk.sketch, amount=h - 4.5, mode=Mode.SUBTRACT)

        # Internal cable tunnel (Z=6.5..18.5, W=10) til J4 MG996R
        _rbox(74.0, 0.0, 6.5, 100.0, 10.0, 12.0, r=2.0, mode=Mode.SUBTRACT)

        # 4. J4 MG996R pocket — spline NED, udgangsaksel PRÆCIS på (L2, 0), udgangsflade Z=0
        #    MG996R-krop X in [100.8, 141.5]: forstærket J4-blok
        servo_pocket_down(L2, 0.0, 0.0, SERVOS["mg996r"], direction=-1)

    return p.part


# =============================================================================
# 4. SCARA_HD_07_Heavy_Gripper_MG996R (PETG) — 56 x 36 x 34 mm
# =============================================================================
def build_scara_hd_07_heavy_gripper_mg996r():
    """
    Heavy Duty MG996R Parallel Gripper Housing (57.2 x 36 x 34 mm, Z = 0..34 mm).
    - Top 6 mm solid universal flange deck (Z = 28..34 mm) with 32 x 18 mm (4x M3)
      bolt pattern — 100% compatible with SCARA_06_Wrist_Tool_Flange & Delta Robot!
    - Bottom-entry MG996R metal-gear servo pocket (40.7 x 20.4 mm, Z = 0..28 mm) +
      4x M3 ear holes (49.5 x 10.0 mm) for 5x clamping force vs SG90.
    - Wide reinforced parallel jaw guide channels (Z = 1.5..9.5 mm, 24 mm wide stepped
      guide rails with 6 mm solid outer walls) + bottom drive linkage clearance slot.
    - Print inverted (rot X=180°) on the 3MF plate (flat top deck on the bed).
    """
    with BuildPart() as p:
        # 1. Outer heavy-duty gripper housing: 56 x 36 x 34 mm
        _rbox(0.0, 0.0, 0.0, 57.2, 36.0, 34.0, r=4.0)

        # Chamfer top outer edge for clean industrial finish
        top_edges = p.edges().filter_by(lambda e: abs(e.center().Z - 34.0) < 0.1)
        chamfer(top_edges, length=1.2)

        # 2. Top 32 x 18 mm (4x M3) universal tool flange pattern through solid top deck (Z=27..35)
        for sx in (-16.0, 16.0):
            for sy in (-9.0, 9.0):
                _cyl_z(sx, sy, 27.0, M3_CLR / 2.0, 8.5, mode=Mode.SUBTRACT)

        # 3. Bottom-entry MG996R metal-gear servo pocket (40.7 x 20.4 mm, Z = -1..28.0 mm)
        _rbox(0.0, 0.0, -1.0, MG_X, MG_Y, 29.0, r=1.0, mode=Mode.SUBTRACT)
        # 4x M3 MG996R mounting ear holes (49.5 x 10.0 mm pattern) from bottom Z = -1..18
        for sx in (-24.75, 24.75):
            for sy in (-5.0, 5.0):
                _cyl_z(sx, sy, -1.0, M3_CLR / 2.0, 19.0, mode=Mode.SUBTRACT)

        # 4. Wide reinforced parallel jaw guide channels along X (Z = 1.5..9.5 mm, Y in [-12, +12])
        # Leaves 6.0 mm thick reinforced outer guide walls on ±Y and 1.5 mm lower retaining lip
        _rbox(0.0, 0.0, 1.7, 58.0, 24.0, 8.0, r=0.6, mode=Mode.SUBTRACT)

        # 5. Bottom drive linkage & jaw-pin clearance slot (Z = -1..3.0 mm)
        _rbox(0.0, 0.0, -1.0, 40.0, 14.0, 4.0, r=1.0, mode=Mode.SUBTRACT)

    return p.part


BUILDERS = [
    ("SCARA_HD_03_Z_Carriage_MGN12H", "PETG", build_scara_hd_03_z_carriage_mgn12h),
    ("SCARA_HD_04_Upper_Arm_L1_Heavy", "PETG", build_scara_hd_04_upper_arm_l1_heavy),
    ("SCARA_HD_05_Forearm_L2_Heavy", "PETG", build_scara_hd_05_forearm_l2_heavy),
    ("SCARA_HD_07_Heavy_Gripper_MG996R", "PETG", build_scara_hd_07_heavy_gripper_mg996r),
]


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




def main() -> None:
    HD_STEP_DIR.mkdir(parents=True, exist_ok=True)
    HD_STL_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 102)
    print("AAMS Pakke 5: SCARA Robot — Heavy Duty (1,5–2,0 kg) OpenCASCADE B-Rep CAD Generator")
    print("=" * 102)
    print(f"{'Part ID':36s} | {'Mat':4s} | {'Solids':6s} | {'Watertight':10s} | {'BBox (X x Y x Z mm)':24s} | {'Mass (g)':8s}")
    print("-" * 102)

    total_mass_g = 0.0
    for part_id, mat, fn in BUILDERS:
        part = fn()
        solids = part.solids()
        assert len(solids) == 1, f"{part_id} expected 1 solid, got {len(solids)}"

        bb = part.bounding_box()
        dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z

        # Solid volume (mm^3 -> cm^3) & estimated printed mass (Heavy Duty: 40% infill + 5 walls ~ 0.68 effective fill)
        vol_cm3 = part.volume / 1000.0
        density = 1.27  # PETG
        mass_g = vol_cm3 * density * 0.68
        total_mass_g += mass_g

        step_path = HD_STEP_DIR / f"{part_id}.step"
        stl_path = HD_STL_DIR / f"{part_id}.stl"
        web_stl_path = WEB_STL_DIR / f"{part_id}.stl"

        export_step(part, str(step_path))
        export_stl(part, str(stl_path), tolerance=0.05, angular_tolerance=0.1, ascii_format=False)

        mesh = trimesh.load(str(stl_path), force="mesh")
        assert mesh.is_watertight, f"{part_id} mesh is NOT watertight!"

        print(
            f"{part_id:36s} | {mat:4s} | {len(solids):6d} | {'True':10s} | "
            f"{dx:6.1f} x {dy:6.1f} x {dz:5.1f} mm | {mass_g:7.1f} g"
        )

    print("-" * 102)
    print(f"Total estimated Heavy Duty PETG mass (4 parts, 40% gyroid + 5 walls): {total_mass_g:.1f} g")
    print(f"Exported 4 .step -> {HD_STEP_DIR}")
    print(f"Exported 4 binary .stl -> {HD_STL_DIR}")

    print("HD-pladen (.3mf) genereres af generate_scara_3mf_plates.py (MK4 250x210 mm).")

if __name__ == "__main__":
    main()
