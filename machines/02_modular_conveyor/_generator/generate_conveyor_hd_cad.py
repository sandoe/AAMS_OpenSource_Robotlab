#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Modular Conveyor — Heavy-Duty 3:1 Geared Edition (3-5 kg)
& Optional MG996R Active Sorting Diverter (Rev L)
OpenCASCADE 8.0 (build123d) B-Rep STEP + STL + 3MF Plate Generator
==============================================================================
Exports:
  - machines/02_modular_conveyor/03_cad_and_drawings/heavy_duty/{step,stl}/
  - web/public/models/conveyor/  (binary STLs for Three.js & Blender)
  - machines/02_modular_conveyor/02_print_files/{bambu_orca,prusa,creality_generic}/:
      * Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf
      * Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf
      * Pakke2_HeavyDuty_Plade3_24x_HD_Kaedeled_PETG.3mf
      * Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf
==============================================================================
"""

from __future__ import annotations

import math
import os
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

GEN_DIR = Path(__file__).resolve().parent
PKG_DIR = GEN_DIR.parent
REPO_DIR = PKG_DIR.parent.parent

HD_STEP_DIR = PKG_DIR / "03_cad_and_drawings" / "heavy_duty" / "step"
HD_STL_DIR = PKG_DIR / "03_cad_and_drawings" / "heavy_duty" / "stl"
STD_STL_DIR = PKG_DIR / "02_print_files" / "stl"
WEB_STL_DIR = REPO_DIR / "web" / "public" / "models" / "conveyor"
PRINT_DIR = PKG_DIR / "02_print_files"

for d in (HD_STEP_DIR, HD_STL_DIR, WEB_STL_DIR):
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
        # Root midpoint between previous tooth and current tooth
        t_root_prev = tc - math.pi / z
        pts.append((r_f * math.cos(t_root_prev), r_f * math.sin(t_root_prev)))

        # Root point at base of left flank
        if r_f < r_b:
            t_f_left = tc - half_base_ang
            pts.append((r_f * math.cos(t_f_left), r_f * math.sin(t_f_left)))

        # Ascending involute (left flank)
        for s in range(flank_steps + 1):
            r = r_start + (r_a - r_start) * (s / flank_steps)
            cos_val = min(1.0, r_b / r)
            phi = math.acos(cos_val)
            inv_r = math.tan(phi) - phi
            t = tc - half_base_ang + inv_r
            pts.append((r * math.cos(t), r * math.sin(t)))

        # Tooth tip center
        pts.append((r_a * math.cos(tc), r_a * math.sin(tc)))

        # Descending involute (right flank)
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
    CONV_HD_01_Geared_Motor_Housing:
      - Replaces CONV_03_Motor_Mount on -Y drive side (X = +-25.0 mm M4 frame mounting ears).
      - Holds NEMA 17 (31x31 mm M3 + Ø23.0 mm pilot) offset by exact C = 54.0 mm (X = -54.0, Z = 0.0)
        for m=1.5, 18T:54T (3:1) involute gear reduction.
      - Outboard 608ZZ bearing seat (Ø22.15 x 7.2 mm) at (X = 0.0, Z = 0.0) supports Ø8 mm drive shaft
        so there is ZERO cantilevered overhang load.
      - 100% flat -Y face at y = -16.0 mm -> prints flat with ZERO overhangs and ZERO supports!
    """
    with BuildPart() as p:
        # 1. Main rigid gearbox plate: y in [-16.0, -8.0] (8.0 mm thick), x in [-78.0, +33.0] (111.0 mm), z in [-26.0, +26.0] (52.0 mm)
        _rounded_box(-22.5, -12.0, 0.0, 111.0, 8.0, 52.0, r=6.0, axis="Y")
        # 2020 V-Slot corner clearance relief (rail starts at world X=26, Z<=66 -> local x>=26, z<=-16)
        with Locations((30.0, -12.0, -21.0)):
            Box(12.0, 10.0, 14.0, mode=Mode.SUBTRACT)

        # 2. Standoff mounting bridge to CONV_01 at y in [-8.0, 0.0] (bolts to CONV_01 outer face at world Y = -32.5 mm)
        #    Spans x in [-31.0, +31.0], z in [-16.0, +16.0] (clears NEMA 17 body at x <= -32.85 mm by 1.85 mm!)
        _rounded_box(0.0, -4.0, 0.0, 62.0, 8.0, 28.0, r=5.0, axis="Y")
        # Reinforced circular bosses at X = +-25.0 mm M4 frame ears
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, -4.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=7.0, height=8.0)

        # 3. Outboard 608ZZ bearing seat at (X = 0.0, Z = 0.0):
        #    Ø22.15 mm (r = 11.075 mm) x 7.2 mm deep pocket from y = -15.2 to y = -8.0 (+ clear through standoff to y = 0.0)
        #    Leaves 0.80 mm outer retaining lip at y in [-16.0, -15.2] with Ø17.0 mm bore!
        with Locations(Pos(0.0, -7.6, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.075, height=15.2, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, -12.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=8.5, height=12.0, mode=Mode.SUBTRACT)

        # 4. NEMA 17 mount at X = -54.0 mm, Z = 0.0 mm (exact C = 54.0 mm center distance!)
        #    Ø23.0 mm pilot bore + 4x M3 (31x31 mm) with -Y flush counterbores (clear of 18T pinion!)
        with Locations(Pos(-54.0, -12.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.5, height=14.0, mode=Mode.SUBTRACT)
        for dx in (-15.5, 15.5):
            for dz in (-15.5, 15.5):
                with Locations(Pos(-54.0 + dx, -12.0, dz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.7, height=14.0, mode=Mode.SUBTRACT)
                with Locations(Pos(-54.0 + dx, -14.75, dz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.2, height=2.6, mode=Mode.SUBTRACT)

        # 5. 2x M4 frame mounting holes at X = +-25.0 mm, Z = 0.0 mm + -Y flush counterbores (clear of 54T bull gear!)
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
    CONV_HD_02_Pinion_18T:
      - Involute spur gear: m = 1.5 mm, z = 18 (D_p = 27.0 mm, D_a = 30.0 mm, face width = 12.0 mm).
      - Integrated Ø18.0 mm hub (z in [12.0, 20.0]) with NEMA 17 Ø5.15 mm D-shaft bore
        + captive ISO 4032 M3 hex nut trap (5.65 mm AF x 2.60 mm) & radial M3 set-screw on D-flat!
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

        # 4. Captive ISO 4032 M3 hex nut trap (5.65 mm AF x 2.60 mm radial slot) + radial M3 set-screw pressing on D-flat (+X)
        with Locations(Pos(6.0, 0.0, 16.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.60, height=10.0, mode=Mode.SUBTRACT)
        with Locations((5.5, 0.0, 17.5)):
            Box(2.60, 5.65, 6.0, mode=Mode.SUBTRACT)

    return p.part


def build_hd_bull_gear_54t():
    """
    CONV_HD_03_Bull_Gear_54T:
      - Involute spur gear: m = 1.5 mm, z = 54 (D_p = 81.0 mm, D_a = 84.0 mm, face width = 12.0 mm).
      - Spoked weight-reduction cutouts + recessed upper web (flat bottom at z = 0.0 -> 0 supports!).
      - Ø26.0 mm hub (z in [0.0, 21.0]) with Ø8.16 mm shaft bore + twin 90°-offset captive ISO 4032 M3
        hex nut traps (5.65 mm AF x 2.60 mm) & radial M3 set-screws.
    """
    pts = _involute_gear_points(z=54, module_mm=1.5, pressure_angle_deg=20.0, backlash_mm=0.12)
    with BuildPart() as p:
        # 1. Gear body (z in [0.0, 12.0])
        with BuildSketch(Plane.XY) as sk_g:
            Polygon(pts, align=None)
        extrude(sk_g.sketch, amount=12.0)

        # 2. Recessed upper web ring (z in [6.5, 13.0], R in [14.0, 33.5]) -> flat z=0 bottom prints with 0 supports!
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

        # 5. Twin 90°-offset radial M3 set-screws + captive ISO 4032 M3 hex nut traps (5.65 mm AF x 2.60 mm)
        for ang_deg in (0.0, 90.0):
            with Locations(Rot(0, 0, ang_deg)):
                with Locations(Pos(8.5, 0.0, 16.5) * Rot(0, 90, 0)):
                    Cylinder(radius=1.60, height=10.5, mode=Mode.SUBTRACT)
                with Locations((7.8, 0.0, 18.0)):
                    Box(2.60, 5.65, 7.0, mode=Mode.SUBTRACT)

    return p.part


def build_hd_heavy_chain_link():
    """
    CONV_HD_04_Heavy_Chain_Link:
      - Reinforced p = 15.0 mm, W = 48.0 mm chain link upgraded to Ø3.0 mm stainless hinge pins:
        * Inner free eyes: Ø3.35 mm (r = 1.675 mm)
        * Outer press-fit eyes: Ø3.04 mm (r = 1.52 mm)
        * Outer eye OD: Ø6.80 mm (r = 3.40 mm -> 1.88 mm ≈ 1.9 mm wall on press-fit eyes!)
      - Integral 0.80 mm blind end-stop on +Y outer eye (xh = +7.5, y in [+22.5, +23.3]).
      - Thickened 3.8 mm top slat + 3x underside stiffening ribs for 3-5 kg payload.
    """
    with BuildPart() as p:
        # 1. Thickened top slat (3.8 mm thick: z in [-0.4, +3.4])
        with Locations((0.0, 0.0, 1.5)):
            Box(13.6, 48.0, 3.8)
        # 2. Central & side underside stiffening ribs (z in [-3.4, +0.2])
        with Locations((0.0, 0.0, -1.6)):
            Box(12.6, 10.4, 3.6)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.6)):
                Box(12.8, 3.2, 3.6)
        # 3. Dual-track sprocket tooth cutouts (preserved for exact 12T sprocket mesh!)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(7.2, 8.0, 9.0, mode=Mode.SUBTRACT)
        # 4. Interleaving clearance cutouts (r = 3.60 mm -> 0.20 mm clearance around Ø6.8 mm eyes)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.60, height=6.6, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.60, height=6.2, mode=Mode.SUBTRACT)
        # 5. Reinforced Ø6.80 mm (r = 3.40 mm) hinge eyes
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.40, height=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.40, height=6.2)

        # 6. Ø3.04 mm (r = 1.52 mm) outer press-fit bores + Ø3.35 mm (r = 1.675 mm) inner free bores + 45° teardrops
        #    + 0.80 mm integral blind end-stop lip on +Y outer eye (xh = +7.5, y in [+22.5, +23.3])!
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
    CONV_HD_05_Full_Slide_Bed:
      - Full-width low-friction central slide bed (170.0 x 50.0 x 10.0 mm main deck).
      - Built print-flat upside-down (glass-smooth PEI slide surface at z = 0.0 -> mounts at world Z = 107.15 mm!).
      - 4x V-Slot mounting legs at X = +-38.0 mm (world X = 82.0 & 158.0 mm), Y = +-36.0 mm bolting directly
        onto the 2x 2020 V-Slot rails (world Z = 66.0 mm -> local z = 41.15 mm), clearing side rails (|Y| <= 32.5)!
      - Zero overhangs, zero supports, zero chain sag under 3-5 kg payloads!
    """
    with BuildPart() as p:
        # 1. Main central slide deck: 170.0 x 50.0 x 10.0 mm (z in [0.0, 10.0]) with 15° chamfered entry/exit ramps
        with BuildSketch(Plane.XZ.offset(-25.0)) as sk_deck:
            Polygon([(-85.0, 2.5), (-76.0, 0.0), (76.0, 0.0), (85.0, 2.5), (85.0, 10.0), (-85.0, 10.0)], align=None)
        extrude(sk_deck.sketch, amount=50.0)

        # 2. Twin cross-beams at X = +-38.0 mm spanning out to |Y| = 42.5 mm (flush on z = 0.0 print bed -> 0 supports!)
        for bx in (-38.0, 38.0):
            _rounded_box(bx, 0.0, 4.0, 14.0, 85.0, 8.0, r=2.5, axis="Z")
            # 4x reinforced vertical mounting columns (|Y| in [30.5, 42.5] = 12.0 mm wide -> >= 1.9 mm wall around Ø8.2 counterbore!)
            for sy in (-1.0, 1.0):
                _rounded_box(bx, sy * 36.5, 20.575, 14.0, 12.0, 41.15, r=2.0, axis="Z")
                # Vertical M4 bolt hole at Y = +-36.0 mm + counterbore at z = 0..29 (leaves 12 mm clamping foot)
                with Locations((bx, sy * 36.0, 20.5)):
                    Cylinder(radius=2.2, height=46.0, mode=Mode.SUBTRACT)
                with Locations((bx, sy * 36.0, 14.5)):
                    Cylinder(radius=4.1, height=29.0, mode=Mode.SUBTRACT)

        # 3. Underside longitudinal stiffening ribs (z in [10.0, 14.0]) for 5 kg rigidity
        for ry in (-16.0, 0.0, 16.0):
            with Locations((0.0, ry, 12.0)):
                Box(150.0, 3.2, 4.0)

    return p.part


def build_opt_diverter_base_mg996r():
    """
    CONV_OPT_05a_Diverter_Base_MG996R:
      - Clamps onto -Y 2020 V-Slot rail (2x M4 holes at X = +-18.0 mm, Z = VSLOT_Z = 56.0 mm).
      - Holds vertical MG996R metal-gear servo (40.6 x 20.4 mm pocket + 4x M3 flange holes at +-24.5 x +-5.0 mm).
      - Integrated top 608ZZ bearing bridge (Ø22.15 x 7.2 mm pocket coaxial with MG996R output spline at X = +10.0 mm)
        so lateral puck impacts go into the 608ZZ bearing, NOT the servo gear train!
      - Flat -Y backplane at y = -28.0 mm -> prints flat with 0 supports!
    """
    with BuildPart() as p:
        # 1. Rear V-Slot clamping plate (x in [-30.0, +30.0], y in [-28.0, -22.0], z in [0.0, 56.0])
        _rounded_box(0.0, -25.0, 28.0, 60.0, 6.0, 56.0, r=4.0, axis="Y")
        # V-Slot side clamping ear extending down to z = -12.0 (2x M4 holes at x = +-18.0, z = -2.0)
        _rounded_box(0.0, -25.0, -4.0, 54.0, 6.0, 20.0, r=3.5, axis="Y")
        for mx in (-18.0, 18.0):
            with Locations(Pos(mx, -25.0, -2.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)

        # 2. MG996R horizontal servo shelf at z in [24.0, 32.0] (y in [-28.0, +2.0], x in [-30.0, +30.0])
        _rounded_box(0.0, -13.0, 28.0, 60.0, 30.0, 8.0, r=3.5, axis="Z")
        # MG996R body pocket: 40.6 x 20.4 mm centered at (x = 0.0, y = -11.0)
        with Locations((0.0, -11.0, 28.0)):
            Box(40.6, 20.4, 14.0, mode=Mode.SUBTRACT)
        # 4x M3 servo flange mounting holes (49.0 x 10.0 mm pattern -> x = +-24.5, y = -11.0 +- 5.0)
        for sx in (-24.5, 24.5):
            for sy in (-16.0, -6.0):
                with Locations((sx, sy, 28.0)):
                    Cylinder(radius=1.55, height=14.0, mode=Mode.SUBTRACT)

        # 3. Top 608ZZ bearing bridge at z in [48.0, 56.0] (y in [-28.0, +3.0], centered around spline X = +10.0, Y = -11.0)
        _rounded_box(10.0, -12.5, 52.0, 36.0, 31.0, 8.0, r=4.0, axis="Z")
        # Side stiffening gusset connecting servo shelf to top bearing bridge (flush on y = -28.0!)
        for gx in (-28.0, 28.0):
            with Locations((gx, -13.0, 40.0)):
                Box(4.0, 30.0, 24.0)

        # 608ZZ bearing pocket at (X = +10.0, Y = -11.0, z in [48.8, 56.0]): Ø22.15 mm x 7.2 mm + Ø14.0 mm through bore
        with Locations((10.0, -11.0, 52.4)):
            Cylinder(radius=11.075, height=7.4, mode=Mode.SUBTRACT)
        with Locations((10.0, -11.0, 52.0)):
            Cylinder(radius=7.0, height=14.0, mode=Mode.SUBTRACT)

    return p.part


def build_opt_diverter_arm():
    """
    CONV_OPT_05b_Diverter_Arm:
      - 62.0 mm swept pusher paddle (18.0 mm tall x 4.5 mm thick with top/bottom reinforcing ribs).
      - Integral Ø8.0 mm (r = 3.95 mm slip fit) journal hub engaging the 608ZZ bearing in CONV_OPT_05a.
      - Recessed 25T circular servo horn pocket (Ø20.5 x 2.5 mm, R = 7.0 mm BCD, 4x Ø2.2 mm M2 screw holes).
    """
    with BuildPart() as p:
        # 1. Servo horn boss at (0, 0, z in [0.0, 14.0]) + Ø8.0 mm journal stub (z in [14.0, 26.0])
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=12.5, height=14.0)
        with Locations((0.0, 0.0, 20.0)):
            Cylinder(radius=3.95, height=12.0)

        # 2. 62.0 mm swept pusher paddle (z in [0.0, 18.0], flat on z = 0.0 -> 0 supports!)
        with BuildSketch(Plane.XY) as sk_arm:
            Polygon(
                [
                    (0.0, -4.5),
                    (28.0, -3.5),
                    (62.0, 4.5),
                    (62.0, 9.5),
                    (26.0, 1.5),
                    (0.0, 4.5),
                ],
                align=None,
            )
        extrude(sk_arm.sketch, amount=18.0)

        # 3. Recessed 25T servo horn pocket on bottom (z in [0.0, 2.6], Ø20.5 mm) + 4x M2 holes on R = 7.0 mm BCD
        with Locations((0.0, 0.0, 1.3)):
            Cylinder(radius=10.25, height=2.6, mode=Mode.SUBTRACT)
        # Center M3 servo spline screw access hole (Ø6.2 mm)
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=3.1, height=16.0, mode=Mode.SUBTRACT)
        for k in range(4):
            ang = math.radians(k * 90.0 + 45.0)
            with Locations((7.0 * math.cos(ang), 7.0 * math.sin(ang), 7.0)):
                Cylinder(radius=1.1, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_opt_side_exit_chute():
    """
    CONV_OPT_05c_Side_Exit_Chute:
      - Matching 22° side exit chute (70.0 mm wide x 65.0 mm slide length, 14.0 mm tall side guide walls)
        clamping onto the +Y 2020 V-Slot rail (2x M4 holes at X = +-22.0 mm) directly opposite the diverter!
      - Printable flat on its side edge with 0 supports!
    """
    with BuildPart() as p:
        # 1. V-Slot clamping flange (70.0 x 6.0 x 26.0 mm, x in [-35, +35], y in [-3, +3], z in [-13, +13])
        _rounded_box(0.0, 0.0, 0.0, 70.0, 6.0, 26.0, r=3.0, axis="Y")
        for mx in (-22.0, 22.0):
            with Locations(Pos(mx, 0.0, -3.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)

        # 2. Angled 22° chute floor + twin 14.0 mm side walls extending in +Y
        with Locations(Pos(0.0, 32.0, -2.0) * Rot(-22.0, 0.0, 0.0)):
            Box(70.0, 65.0, 3.6)
            for sx in (-33.2, 33.2):
                with Locations((sx, 0.0, 8.8)):
                    Box(3.6, 65.0, 14.0)
            # Underside stiffening ribs
            for rx in (-18.0, 18.0):
                with Locations((rx, -4.0, -3.5)):
                    Box(3.2, 52.0, 4.0)

    return p.part


def save_part(part_solid, base_name: str) -> dict:
    step_path = HD_STEP_DIR / f"{base_name}.step"
    stl_path = HD_STL_DIR / f"{base_name}.stl"
    web_stl_path = WEB_STL_DIR / f"{base_name}.stl"

    export_step(part_solid, str(step_path))
    export_stl(part_solid, str(stl_path), tolerance=0.02, angular_tolerance=0.05)

    # Verify watertightness via trimesh and export binary STL to web/public/models/conveyor/
    mesh = trimesh.load(str(stl_path), force="mesh")
    mesh.export(str(web_stl_path), file_type="stl")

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

    # Plate 2: Full Slide Bed + 2x Cross Braces
    plate2_items = [
        ("CONV_HD_05_Full_Slide_Bed", _load_mesh(HD_STL_DIR / "CONV_HD_05_Full_Slide_Bed.stl", (0, 0, 0)), (110.0, 68.0)),
        ("CONV_15_Cross_Brace_1",     _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90)),  (110.0, 140.0)),
        ("CONV_15_Cross_Brace_2",     _load_mesh(STD_STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90)),  (110.0, 170.0)),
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
    plate4_items = [
        ("CONV_OPT_05a_Diverter_Base_MG996R", _load_mesh(HD_STL_DIR / "CONV_OPT_05a_Diverter_Base_MG996R.stl", (90, 0, 0)), (56.0, 56.0)),
        ("CONV_OPT_05b_Diverter_Arm",         _load_mesh(HD_STL_DIR / "CONV_OPT_05b_Diverter_Arm.stl", (0, 0, 0)),           (150.0, 56.0)),
        ("CONV_OPT_05c_Side_Exit_Chute",      _load_mesh(HD_STL_DIR / "CONV_OPT_05c_Side_Exit_Chute.stl", (0, 90, 0)),       (110.0, 152.0)),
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
    save_part(build_hd_geared_motor_housing(), "CONV_HD_01_Geared_Motor_Housing")
    save_part(build_hd_pinion_18t(),           "CONV_HD_02_Pinion_18T")
    save_part(build_hd_bull_gear_54t(),        "CONV_HD_03_Bull_Gear_54T")
    save_part(build_hd_heavy_chain_link(),     "CONV_HD_04_Heavy_Chain_Link")
    save_part(build_hd_full_slide_bed(),       "CONV_HD_05_Full_Slide_Bed")
    save_part(build_opt_diverter_base_mg996r(), "CONV_OPT_05a_Diverter_Base_MG996R")
    save_part(build_opt_diverter_arm(),        "CONV_OPT_05b_Diverter_Arm")
    save_part(build_opt_side_exit_chute(),     "CONV_OPT_05c_Side_Exit_Chute")
    generate_3mf_plates()
    print("=" * 86)
    print("All 8 Heavy-Duty/Diverter STEP+STL parts & 12 .3mf plates generated and verified!")


if __name__ == "__main__":
    main()
