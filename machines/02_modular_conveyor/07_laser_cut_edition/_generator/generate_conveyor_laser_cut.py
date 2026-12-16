#!/usr/bin/env python3
"""
AAMS Pakke 2: Modular Conveyor (Standard 300 mm, Rev L2 — 100% Glue-Free Edition)
6.0 mm Birch Plywood Laser-Cutter Edition — Parametric 2D DXF/SVG/Sheet Generator

100% GLUE-FREE ASSEMBLY:
  - Every 90-degree wooden joint uses kerf-tuned press-fit tab-and-slot + captive
    M3/M4 cross-nut T-slot bolt locks (disassemblable, zero adhesive required).
  - Includes LASER_00_Kerf_Test_Comb (5.70 / 5.85 / 6.00 / 6.15 mm) on the sheet.

Reads ../../_generator/conveyor_params.yaml as Single Source of Truth (SSOT).
Generates individual part DXF + SVG files and ready-to-cut nested laser sheets:
  - sheets/Pakke2_Laser_6mm_Birk_600x400.{dxf,svg,png}
  - sheets/Pakke2_Laser_6mm_Birk_400x300_Plade*.{dxf,svg}

Standard laser layers:
  - CUT     : Red  (#FF0000, DXF ACI 1) — closed LWPOLYLINE / CIRCLE through-cuts
  - ENGRAVE : Blue (#0000FF, DXF ACI 5) — part IDs, assembly marks, bed frame
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

import ezdxf
from ezdxf.enums import TextEntityAlignment
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle as MplCircle, Polygon as MplPolygon
import svgwrite
import yaml


Point = Tuple[float, float]


@dataclass
class Part2D:
    """2D laser-cut part in local coordinates (origin at bottom-left of bbox)."""
    name: str
    group: str
    qty: int
    outer: List[Point]  # Closed CCW polygon (without repeating first point)
    cutouts: List[List[Point]] = field(default_factory=list)  # Closed polygons
    circles: List[Tuple[float, float, float]] = field(default_factory=list)  # (cx, cy, r)
    engrave_lines: List[Tuple[Point, Point]] = field(default_factory=list)
    engrave_text: List[Tuple[str, float, float, float]] = field(default_factory=list)  # (text, x, y, h)

    def bbox(self) -> Tuple[float, float, float, float]:
        xs = [p[0] for p in self.outer]
        ys = [p[1] for p in self.outer]
        return min(xs), min(ys), max(xs), max(ys)

    def width(self) -> float:
        x0, _, x1, _ = self.bbox()
        return x1 - x0

    def height(self) -> float:
        _, y0, _, y1 = self.bbox()
        return y1 - y0

    def normalized(self) -> "Part2D":
        x0, y0, _, _ = self.bbox()
        if abs(x0) < 1e-9 and abs(y0) < 1e-9:
            return self
        return self.transformed(dx=-x0, dy=-y0)

    def transformed(self, dx: float = 0.0, dy: float = 0.0, rot90: bool = False) -> "Part2D":
        def xf(p: Point) -> Point:
            x, y = p
            if rot90:
                x, y = -y, x
            return (round(x + dx, 4), round(y + dy, 4))

        outer = [xf(p) for p in self.outer]
        cutouts = [[xf(p) for p in c] for c in self.cutouts]
        circles = []
        for cx, cy, r in self.circles:
            nx, ny = xf((cx, cy))
            circles.append((nx, ny, round(r, 4)))
        engrave_lines = [(xf(a), xf(b)) for a, b in self.engrave_lines]
        engrave_text = []
        for txt, tx, ty, h in self.engrave_text:
            nx, ny = xf((tx, ty))
            engrave_text.append((txt, nx, ny, h))
        return Part2D(
            name=self.name,
            group=self.group,
            qty=self.qty,
            outer=outer,
            cutouts=cutouts,
            circles=circles,
            engrave_lines=engrave_lines,
            engrave_text=engrave_text,
        )


def rect_poly(x0: float, y0: float, x1: float, y1: float) -> List[Point]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def slot_poly(cx: float, cy: float, w: float, h: float) -> List[Point]:
    return rect_poly(cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def tslot_notch_h(
    edge_x: float,
    cy: float,
    inward_dir: float,
    along_y_dir: float,
    bolt_w: float = 3.2,
    nut_w: float = 5.6,
    nut_t: float = 2.6,
    nut_offset: float = 4.0,
    total_depth: float = 10.5,
) -> List[Point]:
    """Open-entry captive-nut T-slot notch (0.0 mm web) along a vertical edge at edge_x."""
    s = inward_dir
    d = along_y_dir
    hb = bolt_w / 2.0
    hn = nut_w / 2.0
    x0 = edge_x
    x1 = edge_x + s * nut_offset
    x2 = edge_x + s * (nut_offset + nut_t)
    x3 = edge_x + s * total_depth
    return [
        (x0, cy - d * hb),
        (x1, cy - d * hb),
        (x1, cy - d * hn),
        (x2, cy - d * hn),
        (x2, cy - d * hb),
        (x3, cy - d * hb),
        (x3, cy + d * hb),
        (x2, cy + d * hb),
        (x2, cy + d * hn),
        (x1, cy + d * hn),
        (x1, cy + d * hb),
        (x0, cy + d * hb),
    ]


def tslot_notch_v(
    cx: float,
    edge_y: float,
    inward_dir: float,
    along_x_dir: float,
    bolt_w: float = 3.2,
    nut_w: float = 5.6,
    nut_t: float = 2.6,
    nut_offset: float = 4.0,
    total_depth: float = 10.5,
) -> List[Point]:
    """Open-entry captive-nut T-slot notch (0.0 mm web) along a horizontal edge at edge_y."""
    s = inward_dir
    d = along_x_dir
    hb = bolt_w / 2.0
    hn = nut_w / 2.0
    y0 = edge_y
    y1 = edge_y + s * nut_offset
    y2 = edge_y + s * (nut_offset + nut_t)
    y3 = edge_y + s * total_depth
    return [
        (cx - d * hb, y0),
        (cx - d * hb, y1),
        (cx - d * hn, y1),
        (cx - d * hn, y2),
        (cx - d * hb, y2),
        (cx - d * hb, y3),
        (cx + d * hb, y3),
        (cx + d * hb, y2),
        (cx + d * hn, y2),
        (cx + d * hn, y1),
        (cx + d * hb, y1),
        (cx + d * hb, y0),
    ]


def finger_edge(
    p0: Point,
    p1: Point,
    t: float,
    kerf: float,
    n_tabs: int,
    outward: bool,
    inset: float = 0.0,
) -> List[Point]:
    """
    Generate finger-joint vertices along edge p0 -> p1 (excluding p1).
    Normal points to the right of p0->p1 (outward for CCW polygon).
    """
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = uy, -ux
    sign = 1.0 if outward else -1.0

    usable = L - 2.0 * inset
    seg = usable / (2 * n_tabs + 1)
    dk = (kerf / 2.0) if outward else (-kerf / 2.0)
    depth = t

    pts: List[Point] = [p0]
    for i in range(n_tabs):
        s_start = inset + (2 * i + 1) * seg - dk
        s_end = inset + (2 * i + 2) * seg + dk
        a = (p0[0] + ux * s_start, p0[1] + uy * s_start)
        b = (a[0] + nx * sign * depth, a[1] + ny * sign * depth)
        c = (p0[0] + ux * s_end + nx * sign * depth, p0[1] + uy * s_end + ny * sign * depth)
        d = (p0[0] + ux * s_end, p0[1] + uy * s_end)
        pts.extend([a, b, c, d])
    return pts


def build_parts(params: dict, t: float, kerf: float) -> List[Part2D]:
    """Build all 100% glue-free laser-cut parts from SSOT conveyor_params.yaml."""
    kin = params["kinematics_and_dimensions"]
    C = float(kin["shaft_center_distance_mm"])           # 240.0
    DECK_Z = float(kin["shaft_centerline_height_z_mm"])  # 82.0
    VSLOT_Z = float(kin["vslot_centerline_height_z_mm"]) # 56.0
    vslot_bolts_x = [float(x) for x in kin["vslot_rail_bolt_x_mm"]]  # [64, 96, 144, 176]
    cross_x = [float(x) for x in params["rev_l_reinforcements"]["cross_brace_x_mm"]]  # [65, 176]

    # Kerf-compensated press-fit slot width
    slot_t = round(t - kerf, 4)              # 5.85 mm cut -> 6.00 mm after 0.15 mm kerf
    r_608zz = round((22.0 - kerf) / 2.0, 4)  # 10.925 mm -> 22.00 mm after kerf
    r_m4 = 2.15                              # M4 clearance hole (Ø4.3 mm)
    r_m3 = 1.65                              # M3 clearance hole (Ø3.3 mm)
    r_m3_tens = 1.70                         # M3x16 tensioning screw Ø3.4 mm
    r_m25 = 1.35                             # M2.5 clearance hole (Ø2.7 mm)

    parts: List[Part2D] = []

    # ------------------------------------------------------------------
    # 0. LASER_00_Kerf_Test_Comb (5.70 / 5.85 / 6.00 / 6.15 mm slots)
    # ------------------------------------------------------------------
    comb_slots = [5.70, 5.85, 6.00, 6.15]
    comb_h = 24.0
    slot_depth = 12.0
    pitch = 14.0
    comb_w = 10.0 + len(comb_slots) * pitch
    comb_pts: List[Point] = [(0.0, 0.0), (comb_w, 0.0), (comb_w, comb_h)]
    comb_texts: List[Tuple[str, float, float, float]] = [("KERF COMB", comb_w / 2.0, 4.5, 3.0)]
    for i in range(len(comb_slots) - 1, -1, -1):
        sw = comb_slots[i]
        cx = 10.0 + i * pitch + 2.0
        comb_pts.extend([
            (cx + sw / 2.0, comb_h),
            (cx + sw / 2.0, comb_h - slot_depth),
            (cx - sw / 2.0, comb_h - slot_depth),
            (cx - sw / 2.0, comb_h),
        ])
        comb_texts.append((f"{sw:.2f}", cx, 9.5, 2.5))
    comb_pts.append((0.0, comb_h))
    parts.append(Part2D(
        name="LASER_00_Kerf_Test_Comb",
        group="LASER_00_Kerf_Test_Comb",
        qty=1,
        outer=comb_pts,
        engrave_text=comb_texts,
    ))

    # ------------------------------------------------------------------
    # 1 & 2. LASER_01_Frame_Side_L & LASER_02_Frame_Side_R (310 x 44 mm)
    # World X in [-30, +280] -> local x = X + 30 (0..310)
    # World Z in [66, 110]   -> local y = Z - 66 (0..44)
    # Drive shaft at X=0, Z=82 -> local (30.0, 16.0)
    # Idler tensioner at X=240, Z=82 -> local (270.0, 16.0)
    # ------------------------------------------------------------------
    L_rail = 330.0   # Rev L3: +20 mm so rear-end hardware keeps >= 3.5 mm wood walls
    rail_h = 45.0    # Rev L3: +1 mm so glide-deck mortise keeps >= 3.5 mm top web (Z top = 111)
    shaft_ly = DECK_Z - (VSLOT_Z + 10.0)  # 82 - 66 = 16.0 mm
    nb = 5.925       # open bottom-edge notch height (tab 6.0 mm - 0.075 mm press-fit)
    nw = 16.0 - kerf

    for side_name in ["LASER_01_Frame_Side_L", "LASER_02_Frame_Side_R"]:
        # Outer boundary with OPEN bottom-edge notches (no closed 0.075 mm web):
        #  - 4x V-Slot flange tab notches at X = 64, 96, 144, 176 (local 94, 126, 174, 206)
        #  - CONV_14 tensioner pocket opened to the bottom edge (X 224..263, Z up to 96.7)
        # Fix 4: CONV_14 tensioner pocket (open-bottom notch above, local x 254..293, Z 66.0..96.7)
        # Connected via 3.5 mm X-axis M3 pull-screw channel (Z=82.0 +- 1.75) to LASER_20 mortise at X=281.5 (local 311.5)
        outer = [(0.0, 0.0)]
        for fx in (64.0, 96.0, 144.0, 176.0):
            cx = fx + 30.0
            outer += [(cx - nw / 2.0, 0.0), (cx - nw / 2.0, nb), (cx + nw / 2.0, nb), (cx + nw / 2.0, 0.0)]
        mh = (16.0 - kerf) / 2.0
        mx0 = 311.5 - slot_t / 2.0
        mx1 = 311.5 + slot_t / 2.0
        outer += [
            (254.0, 0.0),
            (254.0, 30.7),
            (293.0, 30.7),
            (293.0, shaft_ly + 1.75),
            (mx0, shaft_ly + 1.75),
            (mx0, shaft_ly + mh),
            (mx1, shaft_ly + mh),
            (mx1, shaft_ly - mh),
            (mx0, shaft_ly - mh),
            (mx0, shaft_ly - 1.75),
            (293.0, shaft_ly - 1.75),
            (293.0, 0.0),
        ]
        outer += [(L_rail, 0.0), (L_rail, rail_h), (0.0, rail_h)]
        circles: List[Tuple[float, float, float]] = [
            # 608ZZ drive bearing pocket at X=0 -> local (30.0, 16.0)
            (30.0, shaft_ly, r_608zz),
            # Fix 3: 2x M3 holes for bolted 608ZZ bearing retainer (upper side only, >= 3.5 mm wall to pocket)
            (30.0 - 9.0, shaft_ly + 13.5, r_m3),
            (30.0 + 9.0, shaft_ly + 13.5, r_m3),
        ]
        cutouts: List[List[Point]] = []

        # Fix 1: Upper belt glide deck mortise slots (top at Z=107.15 -> center Z=104.15 -> ly=38.15)
        for gx in (50.0, 120.0, 190.0):
            cutouts.append(slot_poly(gx + 30.0, 38.15, 16.0 - kerf, slot_t))
        # Captive-nut M3 T-slot bolt holes for glide deck at X=85, 155
        for gx in (85.0, 155.0):
            circles.append((gx + 30.0, 38.15, r_m3))

        # Fix 5a: V-Slot flange tabs sit in the open bottom notches above; flange is clamped by 4x M4 into V-Slot.

        # Cross-brace mortise slots at X=65, 176 (Z=82 -> ly=16.0) + M3 T-slot bolt holes
        for cx in cross_x:
            cutouts.append(slot_poly(cx + 30.0, shaft_ly, 14.0 - kerf, slot_t))
            circles.append((cx + 30.0, shaft_ly + 10.0, r_m3))

        # Fix 4: CONV_14 tensioner pocket (open-bottom notch above, local x 254..293, Z 66.0..96.7)
        # 2x M3 bolt holes for bolted tensioner cheek retention plates at X=218.0, Z=84.0 & 96.5 (clears LASER_24 & wrapping chain)
        for tz in (84.0, 96.5):
            circles.append((218.0 + 30.0, tz - 66.0, r_m3))
        # M3 T-slot bolt hole for perpendicular tensioner end-block at X=281.5 (local 311.5), Z=104.0 (ly=38.0)
        circles.append((311.5, 38.0, r_m3))

        # Fix 9: Exit chute (LASER_10) 2x M4 bolt holes at X=286, Z=97 and X=294, Z=93.77 (22 deg)
        circles.append((316.0, 97.0 - 66.0, r_m4))
        circles.append((324.0, 93.77 - 66.0, r_m4))

        if side_name.endswith("_L"):
            # Fix 6: Motor mount gusset mortise slots at X = +-23.0 (local 7.0, 53.0), Z=82 (ly=16.0)
            cutouts.append(slot_poly(30.0 - 23.0, shaft_ly, slot_t, 16.0 - kerf))
            cutouts.append(slot_poly(30.0 + 23.0, shaft_ly, slot_t, 16.0 - kerf))
            # Captive M3 T-slot bolt holes for gussets at X = +-23.0, Z=96.0 (ly=30.0)
            circles.append((30.0 - 23.0, 30.0, r_m3))
            circles.append((30.0 + 23.0, 30.0, r_m3))
        else:
            # Fix 7: Outboard FC-03 encoder shelf mortise slot at X=204.2 (local 234.2), Z=74.5 (ly=8.5)
            cutouts.append(slot_poly(234.2, 8.5, 16.0 - kerf, slot_t))
            # Captive M3 T-slot bolt hole for encoder shelf (offset -13.5 mm from slot centre)
            circles.append((234.2 - 13.5, 8.5, r_m3))

        engrave_text = [(side_name, 140.0, 26.0, 4.0)]
        parts.append(Part2D(
            name=side_name,
            group=side_name,
            qty=1,
            outer=outer,
            cutouts=cutouts,
            circles=circles,
            engrave_text=engrave_text,
        ))

    # ------------------------------------------------------------------
    # 3. LASER_03_Motor_Mount (Fix 6: 0 mm gap, exact Y=-73.5 mm flange)
    # ------------------------------------------------------------------
    # 3a. NEMA 17 Plate (48 x 48 mm)
    # Outer face at Y=-73.5, inner face at Y=-67.5 -> 3.0 mm shaft gap!
    mp_w, mp_h = 60.0, 48.0   # Rev L3: gussets at X=+-23 (local 7, 53)
    mp_circles = [
        (mp_w / 2.0, mp_h / 2.0, 11.1),  # Ø22.2 mm NEMA 17 pilot
    ]
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            mp_circles.append((mp_w / 2.0 + sx, mp_h / 2.0 + sy, r_m3))
    # Captive M3 T-slot bolt holes for gussets at X=+-23 -> local x=7.0, 53.0, y=38.0 (Z=96)
    mp_circles.append((7.0, 38.0, r_m3))
    mp_circles.append((mp_w - 7.0, 38.0, r_m3))
    mp_cutouts = [
        # 2x gusset tab slots at X=±18 -> local x=6.0, 42.0, y=24.0 (Z=82)
        slot_poly(7.0, mp_h / 2.0, slot_t, 16.0 - kerf),
        slot_poly(mp_w - 7.0, mp_h / 2.0, slot_t, 16.0 - kerf),
    ]
    parts.append(Part2D(
        name="LASER_03_Motor_Mount_Plate",
        group="LASER_03_Motor_Mount",
        qty=1,
        outer=rect_poly(0.0, 0.0, mp_w, mp_h),
        cutouts=mp_cutouts,
        circles=mp_circles,
        engrave_text=[("LASER_03_PLATE", 24.0, 4.5, 3.2)],
    ))

    # 3b. Motor Mount Gussets x2 (47.5 x 36 mm: 6 mm rail tab + 35.5 mm span + 6 mm plate tab)
    # Spans Y=-26.0..-73.5 mm (0 mm gap to LASER_01 at Y=-32.0 and plate at Y=-67.5)
    gw = 6.0 + 35.5 + 6.0  # 47.5 mm
    gh = 40.0              # Z in [62, 102], center Z=82 -> ly=20.0
    tab_h = 16.0 + kerf
    ty0 = (gh - tab_h) / 2.0
    ty1 = ty0 + tab_h
    gusset_outer = [
        (t, 0.0),
        (gw - t, 0.0),
        (gw - t, ty0),
        (gw, ty0),
        (gw, ty1),
        (gw - t, ty1),
        *tslot_notch_h(gw - t, 34.0, inward_dir=-1.0, along_y_dir=+1.0),
        (gw - t, gh),
        (t, gh),
        *tslot_notch_h(t, 34.0, inward_dir=+1.0, along_y_dir=-1.0),
        (t, ty1),
        (0.0, ty1),
        (0.0, ty0),
        (t, ty0),
    ]
    gusset_cutouts = []
    parts.append(Part2D(
        name="LASER_03_Motor_Mount_Gusset",
        group="LASER_03_Motor_Mount",
        qty=2,
        outer=gusset_outer,
        cutouts=gusset_cutouts,
        engrave_text=[("LASER_03_GUS", gw / 2.0, 6.0, 3.0)],
    ))

    # ------------------------------------------------------------------
    # 4. LASER_07_Sensor_Gantry (Fix 5c & Fix 8)
    # Legs outboard at |Y| in [46, 52] (center |Y|=49), Z in [46, 152]
    # Bridge Y in [-55, +55] (110 mm), X in [97, 143] (46 mm, center X=120)
    # TCS34725 @ X=110 (ly=13.0) with Ø10 mm optical aperture + 2x M2.5x12
    # LJ12A3 M12 @ X=135 (ly=38.0) with Ø12.3 mm bore
    # ------------------------------------------------------------------
    gb_w, gb_h = 118.0, 50.0  # local x = Y + 59, local y = X - 97
    gb_circles = [
        # LJ12A3 M12 inductive sensor Ø12.3 mm at X=135 -> ly=38.0
        (gb_w / 2.0, 38.0, 6.15),
        # TCS34725 optical aperture Ø10.0 mm at X=110 -> ly=13.0
        (gb_w / 2.0, 13.0, 5.0),
        # TCS34725 2x M2.5x12 mounting holes on standard 20.32x20.32 PCB at (±7.62, -7.62) from sensor center -> ly=5.38
        (gb_w / 2.0 - 7.62, 13.0 - 7.62, r_m25),
        (gb_w / 2.0 + 7.62, 13.0 - 7.62, r_m25),
        # Captive M3 T-slot bolt holes for legs at Y=±49 (lx=6.0, 104.0), X=132 (ly=35.0)
        (10.0, 38.0, r_m3),
        (gb_w - 10.0, 38.0, r_m3),
    ]
    gb_cutouts = [
        # Leg tenon slots at Y=±49 -> lx=6.0, 104.0, centered at X=120 (ly=23.0)
        slot_poly(10.0, 23.0, slot_t, 16.0 - kerf),
        slot_poly(gb_w - 10.0, 23.0, slot_t, 16.0 - kerf),
    ]
    parts.append(Part2D(
        name="LASER_07_Gantry_Bridge",
        group="LASER_07_Sensor_Gantry",
        qty=1,
        outer=rect_poly(0.0, 0.0, gb_w, gb_h),
        cutouts=gb_cutouts,
        circles=gb_circles,
        engrave_text=[("LASER_07_BRIDGE", 59.0, 4.0, 3.2)],
    ))

    # 4b. Gantry Side Legs x2 (34 x 106 mm; Z from 46 to 152, V-Slot side bolts at Z=56 -> ly=10.0)
    gl_w, gl_h = 40.0, 106.0
    gl_tab_w = 16.0 + kerf
    gl_x0 = (gl_w - gl_tab_w) / 2.0
    gl_x1 = gl_x0 + gl_tab_w
    gantry_leg_outer = [
        (0.0, 0.0),
        (gl_w, 0.0),
        (gl_w, gl_h - t),
        *tslot_notch_v(35.0, gl_h - t, inward_dir=-1.0, along_x_dir=-1.0),
        (gl_x1, gl_h - t),
        (gl_x1, gl_h),
        (gl_x0, gl_h),
        (gl_x0, gl_h - t),
        (0.0, gl_h - t),
    ]
    gantry_leg_circles = [
        # 2x Y-axis M4 holes at Z=56.0 (ly=10.0), X=111, 129 (lx=8.0, 26.0)
        (gl_w / 2.0 - 9.0, 10.0, r_m4),
        (gl_w / 2.0 + 9.0, 10.0, r_m4),
    ]
    gantry_leg_cutouts = []
    parts.append(Part2D(
        name="LASER_07_Gantry_Leg",
        group="LASER_07_Sensor_Gantry",
        qty=2,
        outer=gantry_leg_outer,
        cutouts=gantry_leg_cutouts,
        circles=gantry_leg_circles,
        engrave_text=[("LASER_07_LEG", 20.0, 50.0, 3.2)],
    ))

    # ------------------------------------------------------------------
    # 5 & 6. LASER_09_Electronics_Box + LASER_13_Lid + Return Guides + V-Slot Ears
    # Outer dims: 144 x 66 x 34 mm (X in [48, 192], Y in [-33, +33], Z in [0, 34])
    # Lid sits at Z in [28, 34]; 4x outboard V-Slot mounting ears at X=55, 185, Y=±36, Z in [40, 46]
    # ------------------------------------------------------------------
    eb_L, eb_W, eb_H = 144.0, 66.0, 34.0

    # 5a. Bottom panel (144 x 66 mm)
    bot_pts = []
    bot_pts.extend(finger_edge((t, t), (eb_L - t, t), t, kerf, 3, outward=True, inset=6.0))
    bot_pts.extend(finger_edge((eb_L - t, t), (eb_L - t, eb_W - t), t, kerf, 1, outward=True, inset=6.0))
    bot_pts.extend(finger_edge((eb_L - t, eb_W - t), (t, eb_W - t), t, kerf, 3, outward=True, inset=6.0))
    bot_pts.extend(finger_edge((t, eb_W - t), (t, t), t, kerf, 1, outward=True, inset=6.0))
    eb_circles = [
        (16.0, 18.0, r_m3), (16.0, 48.0, r_m3),
        (45.0, 18.0, r_m3), (65.0, 18.0, r_m3), (45.0, 48.0, r_m3), (65.0, 48.0, r_m3),
        (78.0, 23.0, r_m3), (90.0, 43.0, r_m3),
        (96.5, 15.25, r_m3), (132.0, 15.25, r_m3), (96.5, 50.75, r_m3), (132.0, 50.75, r_m3),
    ]
    parts.append(Part2D(
        name="LASER_09_EBox_Bottom",
        group="LASER_09_Electronics_Box",
        qty=1,
        outer=bot_pts,
        circles=eb_circles,
        engrave_text=[("LASER_09_BOTTOM", eb_L / 2.0, eb_W / 2.0, 3.8)],
    ).normalized())

    # 5b. Long sides x2 (144 x 46 mm with stepped riser ears at X=55, 185 reaching Z=46!)
    # Base wall height = 34 mm; at local x=7 (X=55) and x=137 (X=185) riser tabs reach Z=46
    # with mortise slots for LASER_09_VSlot_Ear at Z in [40, 46] (ly=40..46)!
    long_pts = []
    long_pts.extend(finger_edge((0.0, 0.0), (eb_L, 0.0), t, kerf, 3, outward=False, inset=12.0))
    long_pts.extend(finger_edge((eb_L, 0.0), (eb_L, eb_H), t, kerf, 1, outward=False, inset=4.0))
    # Rev L3: risers 18 mm wide with OPEN-TOP ear notches (9.85 x 5.925 mm) -> no closed 0.075 mm web
    ear_nw = 10.0 - kerf
    ear_nb = 46.0 - 5.925
    long_pts.extend([
        (eb_L, 46.0),
        (eb_L - 9.0 + ear_nw / 2.0, 46.0), (eb_L - 9.0 + ear_nw / 2.0, ear_nb),
        (eb_L - 9.0 - ear_nw / 2.0, ear_nb), (eb_L - 9.0 - ear_nw / 2.0, 46.0),
        (eb_L - 18.0, 46.0),
        (eb_L - 18.0, eb_H),
        (18.0, eb_H),
        (18.0, 46.0),
        (9.0 + ear_nw / 2.0, 46.0), (9.0 + ear_nw / 2.0, ear_nb),
        (9.0 - ear_nw / 2.0, ear_nb), (9.0 - ear_nw / 2.0, 46.0),
        (0.0, 46.0),
        (0.0, eb_H),
    ])
    long_pts.extend(finger_edge((0.0, eb_H), (0.0, 0.0), t, kerf, 1, outward=False, inset=4.0))
    long_cutouts = [
        slot_poly(eb_L / 2.0, eb_H / 2.0 + 2.0, 12.0, 10.0),
    ]
    # Rev L3: the old Y-axis M3 ear-lock holes at (16.5/127.5, 43) were 1.15 mm OUTSIDE the riser and could never
    # keep >= 3.5 mm wood under the 46 mm V-Slot ceiling -> removed; each ear is clamped by its Z-axis M4 into the V-Slot.
    long_circles: List[Tuple[float, float, float]] = []
    parts.append(Part2D(
        name="LASER_09_EBox_Side_Long",
        group="LASER_09_Electronics_Box",
        qty=2,
        outer=long_pts,
        cutouts=long_cutouts,
        circles=long_circles,
        engrave_text=[("LASER_09_LONG", 38.0, 17.0, 3.2)],
    ).normalized())

    # 5c. Short sides x2 (66 x 34 mm) with captive M3 T-slot locks for glue-free assembly
    short_pts = []
    short_pts.extend(finger_edge((0.0, 0.0), (eb_W, 0.0), t, kerf, 1, outward=False, inset=12.0))
    short_pts.extend(finger_edge((eb_W, 0.0), (eb_W, eb_H), t, kerf, 1, outward=True, inset=4.0))
    short_pts.append((eb_W, eb_H))
    short_pts.append((0.0, eb_H))
    short_pts.extend(finger_edge((0.0, eb_H), (0.0, 0.0), t, kerf, 1, outward=True, inset=4.0))
    parts.append(Part2D(
        name="LASER_09_EBox_Side_Short",
        group="LASER_09_Electronics_Box",
        qty=2,
        outer=short_pts,
        engrave_text=[("LASER_09_SHORT", eb_W / 2.0, eb_H / 2.0, 3.2)],
    ).normalized())

    # 5d. Fix 5d: Outboard V-Slot Mounting Ears x4 (18 x 22 mm, Z in [40, 46])
    # Tabs into LASER_09_EBox_Side_Long at |Y|=30..33 and extends out to |Y|=44,
    # with Z-axis Ø4.3 mm bolt hole at |Y|=36.0 mm (X=55, 185)!
    ear_w, ear_h = 26.0, 22.0  # local y = |Y| - 27 (0..22 -> |Y| in [27, 49])
    ear_tab = 10.0 + kerf
    ex0 = 4.0
    ex1 = ex0 + ear_tab
    ear_outer = [
        (ex0, 0.0), (ex1, 0.0), (ex1, t),
        (ear_w, t), (ear_w, ear_h), (0.0, ear_h), (0.0, t), (ex0, t),
    ]
    parts.append(Part2D(
        name="LASER_09_VSlot_Ear",
        group="LASER_09_Electronics_Box",
        qty=4,
        outer=ear_outer,
        circles=[(9.0, 9.0, r_m4)],  # |Y| = 27 + 9 = 36.0 mm!
        engrave_text=[("L09_EAR", 13.0, 18.0, 2.2)],
    ))

    # 6. LASER_13_Lid (144 x 66 mm) + Fix 2: Return-run guide rail mortise slots at Y=±18.8 mm
    # Local y=33.0 is Y=0 -> Y=±18.8 mm is local y=14.2 and y=51.8
    lid_cutouts = []
    for i in range(5):
        vx = 34.0 + i * 19.0
        lid_cutouts.append(slot_poly(vx, eb_W / 2.0, 4.0, 22.0))
    # Return-run guide rail mortise slots at Y=±18.8 (ly=14.2, 51.8), X_rel=36, 108
    for ry in (14.2, 51.8):
        for rx in (36.0, 108.0):
            lid_cutouts.append(slot_poly(rx, ry, 16.0 - kerf, slot_t))
    lid_circles = [
        (10.0, 10.0, r_m3),
        (eb_L - 10.0, 10.0, r_m3),
        (eb_L - 10.0, eb_W - 10.0, r_m3),
        (10.0, eb_W - 10.0, r_m3),
        # Captive M3 T-slot bolt holes for return guides at X_rel=72, ly=14.2, 51.8
        (72.0, 14.2, r_m3),
        (72.0, 51.8, r_m3),
    ]
    parts.append(Part2D(
        name="LASER_13_Lid",
        group="LASER_13_Lid",
        qty=1,
        outer=rect_poly(0.0, 0.0, eb_L, eb_W),
        cutouts=lid_cutouts,
        circles=lid_circles,
        engrave_text=[("LASER_13_LID", eb_L / 2.0, 6.0, 3.2)],
    ))

    # ------------------------------------------------------------------
    # 7. LASER_10_Sorting_Chute_End (Fix 9: bolted directly into LASER_01/02, 0 mm gap, 22 deg)
    # ------------------------------------------------------------------
    cf_L, cf_W = 56.0, 68.0
    chute_floor_cutouts = [
        slot_poly(cf_L / 2.0, 7.0, 18.0 - kerf, slot_t),
        slot_poly(cf_L / 2.0, cf_W - 7.0, 18.0 - kerf, slot_t),
    ]
    chute_floor_circles = [
        (12.0, 7.0, r_m3),
        (12.0, cf_W - 7.0, r_m3),
    ]
    parts.append(Part2D(
        name="LASER_10_Chute_Floor",
        group="LASER_10_Sorting_Chute_End",
        qty=1,
        outer=rect_poly(0.0, 0.0, cf_L, cf_W),
        cutouts=chute_floor_cutouts,
        circles=chute_floor_circles,
        engrave_text=[("LASER_10_FLOOR", cf_L / 2.0, cf_W / 2.0, 3.2)],
    ))

    # Extended cheek: 74 x 28 mm (extends 18 mm forward over LASER_01/02 for 2x M4 bolts at 22 deg!)
    cc_L, cc_H = 74.0, 28.0
    cc_tab = 18.0 + kerf
    cc_x0 = 18.0 + (56.0 - cc_tab) / 2.0
    cc_x1 = cc_x0 + cc_tab
    chute_cheek_outer = [
        (0.0, t),
        *tslot_notch_v(30.0, t, inward_dir=+1.0, along_x_dir=+1.0),
        (cc_x0, t),
        (cc_x0, 0.0),
        (cc_x1, 0.0),
        (cc_x1, t),
        (cc_L, t),
        (cc_L, cc_H),
        (0.0, cc_H),
    ]
    # 2x M4 holes at local (5.0, 18.0) and (13.63, 18.0) -> 8.63 mm apart along 22 deg slope
    # Matches world (268.0, 97.0) and (276.0, 93.77) in LASER_01/02!
    chute_cheek_cutouts = []
    parts.append(Part2D(
        name="LASER_10_Chute_Cheek",
        group="LASER_10_Sorting_Chute_End",
        qty=2,
        outer=chute_cheek_outer,
        cutouts=chute_cheek_cutouts,
        circles=[(6.0, 18.0, r_m4), (14.63, 18.0, r_m4)],
        engrave_text=[("LASER_10_CHEEK", 46.0, 16.0, 3.0)],
    ))

    # ------------------------------------------------------------------
    # 8. LASER_11_Support_Leg_x2 (Fix 5b: horizontal V-Slot flanges + table feet + open return-chain bay!)
    # Total width: 128 mm (Y in [-64, +64]), height: 66 mm (Z in [0, 66])
    # Central crossbeam at Z in [24, 38], open return-chain bay Z in [38, 66] for |Y| <= 26 (clears Z in [44, 62] + sag!)
    # Strong 13 mm vertical outer leg posts at |Y| in [46, 59] (lx in [5, 18] and [110, 123])
    # ------------------------------------------------------------------
    leg_w, leg_h = 128.0, 66.0
    arm_h = 16.0   # Rev L3: foot arms 16 mm tall -> >= 5.0 mm wood above the raised foot slots
    fn_w = 12.0 - kerf            # open-top V-Slot flange notch width
    fn_b = 46.0 - 5.925           # notch bottom (flange Z 40.075..46)
    leg_outer = [
        (0.0, 0.0),
        (38.0, 0.0),
        (38.0, 24.0),
        (90.0, 24.0),
        (90.0, 0.0),
        (leg_w, 0.0),
        (leg_w, arm_h),
        (123.0, arm_h),
        (123.0, leg_h),
        (110.0, leg_h),
        (110.0, 46.0),
        (100.0 + fn_w / 2.0, 46.0), (100.0 + fn_w / 2.0, fn_b),   # OPEN-TOP flange notch (no closed 0.075 mm web)
        (100.0 - fn_w / 2.0, fn_b), (100.0 - fn_w / 2.0, 46.0),
        (90.0, 46.0),
        (90.0, 38.0),
        (38.0, 38.0),
        (38.0, 46.0),
        (28.0 + fn_w / 2.0, 46.0), (28.0 + fn_w / 2.0, fn_b),
        (28.0 - fn_w / 2.0, fn_b), (28.0 - fn_w / 2.0, 46.0),
        (18.0, 46.0),
        (18.0, leg_h),
        (5.0, leg_h),
        (5.0, arm_h),
        (0.0, arm_h),
    ]
    # Table-mount foot joint RAISED to Z=5..11 (slot centre ly=8.0): 5.075 mm solid birch below the slot, foot slot
    # closed but >= 5.0 mm from every edge. Leg bottom edge stays at Z = 0.0 mm.
    leg_cutouts = [
        slot_poly(10.0, 8.0, 10.0 - kerf, slot_t),
        slot_poly(leg_w - 10.0, 8.0, 10.0 - kerf, slot_t),
    ]
    leg_circles = [
        # M3 T-slot bolt holes: LASER_22 flange locks OUTBOARD at |Y|=52 (lx=12 / 116, ly=43.0 inside 13 mm leg post!)
        # and LASER_23 foot locks at x=22 / 106 (ly=8.0, 6.35 mm above Z=0) -> all >= 5.0 mm edge margins!
        (12.0, 43.0, r_m3),
        (leg_w - 12.0, 43.0, r_m3),
        (22.0, 8.0, r_m3),
        (leg_w - 22.0, 8.0, r_m3),
    ]
    parts.append(Part2D(
        name="LASER_11_Support_Leg",
        group="LASER_11_Support_Leg_x2",
        qty=2,
        outer=leg_outer,
        cutouts=leg_cutouts,
        circles=leg_circles,
        engrave_text=[("LASER_11_LEG", 64.0, 31.0, 3.8)],
    ))

    # ------------------------------------------------------------------
    # 9. LASER_15_Cross_Brace_x2 (64 x 16 mm with captive M3 T-slot locks)
    # ------------------------------------------------------------------
    cb_inner = 52.0
    cb_total = cb_inner + 2.0 * t  # 64.0 mm
    cb_h = 28.0
    cb_tenon = 14.0 + kerf
    cb_y0 = 1.0
    cb_y1 = cb_y0 + cb_tenon
    cb_outer = [
        (0.0, cb_y0), (t, cb_y0), (t, 0.0), (cb_total - t, 0.0),
        (cb_total - t, cb_y0), (cb_total, cb_y0), (cb_total, cb_y1),
        (cb_total - t, cb_y1),
        *tslot_notch_h(cb_total - t, 22.0, inward_dir=-1.0, along_y_dir=+1.0),
        (cb_total - t, cb_h), (t, cb_h),
        *tslot_notch_h(t, 22.0, inward_dir=+1.0, along_y_dir=-1.0),
        (t, cb_y1), (0.0, cb_y1),
    ]
    parts.append(Part2D(
        name="LASER_15_Cross_Brace",
        group="LASER_15_Cross_Brace_x2",
        qty=2,
        outer=cb_outer,
        engrave_text=[("LASER_15", cb_total / 2.0, cb_h / 2.0, 2.8)],
    ))

    # ------------------------------------------------------------------
    # 10. Fix 1: LASER_16_Belt_Glide_Deck (172 x 64 mm, top at Z=107.15 mm)
    # X in [34, 206] (clears Ø58 sprockets at X=0 and X=240), Y in [-32, +32]
    # ------------------------------------------------------------------
    gd_L = 172.0  # local x = X - 34 (0..172)
    gd_W = 64.0   # local y = Y + 32 (0..64; inner rails at y=6..58)
    gd_tabs = [16.0, 86.0, 156.0]  # X = 50, 120, 190
    gd_tw = 16.0 + kerf
    gd_pts: List[Point] = [(0.0, t)]
    # Bottom edge (y=t) with tabs at 16, 86, 156 and open-entry T-slots at 51, 121
    gd_pts.extend([(16.0 - gd_tw / 2.0, t), (16.0 - gd_tw / 2.0, 0.0), (16.0 + gd_tw / 2.0, 0.0), (16.0 + gd_tw / 2.0, t)])
    gd_pts.extend(tslot_notch_v(51.0, t, inward_dir=+1.0, along_x_dir=+1.0))
    gd_pts.extend([(86.0 - gd_tw / 2.0, t), (86.0 - gd_tw / 2.0, 0.0), (86.0 + gd_tw / 2.0, 0.0), (86.0 + gd_tw / 2.0, t)])
    gd_pts.extend(tslot_notch_v(121.0, t, inward_dir=+1.0, along_x_dir=+1.0))
    gd_pts.extend([(156.0 - gd_tw / 2.0, t), (156.0 - gd_tw / 2.0, 0.0), (156.0 + gd_tw / 2.0, 0.0), (156.0 + gd_tw / 2.0, t)])
    gd_pts.extend([(gd_L, t), (gd_L, gd_W - t)])
    # Top edge (y=gd_W-t) reversed
    gd_pts.extend([(156.0 + gd_tw / 2.0, gd_W - t), (156.0 + gd_tw / 2.0, gd_W), (156.0 - gd_tw / 2.0, gd_W), (156.0 - gd_tw / 2.0, gd_W - t)])
    gd_pts.extend(tslot_notch_v(121.0, gd_W - t, inward_dir=-1.0, along_x_dir=-1.0))
    gd_pts.extend([(86.0 + gd_tw / 2.0, gd_W - t), (86.0 + gd_tw / 2.0, gd_W), (86.0 - gd_tw / 2.0, gd_W), (86.0 - gd_tw / 2.0, gd_W - t)])
    gd_pts.extend(tslot_notch_v(51.0, gd_W - t, inward_dir=-1.0, along_x_dir=-1.0))
    gd_pts.extend([(16.0 + gd_tw / 2.0, gd_W - t), (16.0 + gd_tw / 2.0, gd_W), (16.0 - gd_tw / 2.0, gd_W), (16.0 - gd_tw / 2.0, gd_W - t)])
    gd_pts.append((0.0, gd_W - t))
    gd_cutouts = []
    parts.append(Part2D(
        name="LASER_16_Belt_Glide_Deck",
        group="LASER_16_Belt_Glide_Deck",
        qty=1,
        outer=gd_pts,
        cutouts=gd_cutouts,
        engrave_text=[("LASER_16_GLIDE_DECK", gd_L / 2.0, gd_W / 2.0, 4.0)],
    ))

    # ------------------------------------------------------------------
    # 11. Fix 2: LASER_17_Return_Guide_Rail x2 (120 x 9.5 mm)
    # Tabs into LASER_13_Lid at Y=±18.8 mm, rises 3.5 mm above lid (Z=34 -> 37.5 mm)
    # ------------------------------------------------------------------
    rg_L = 120.0
    rg_H = 9.5  # 6.0 mm tab + 3.5 mm guide rail above lid
    rg_tw = 16.0 + kerf
    # Tabs at local x=24, 96 (matching X_rel=36, 108 on 144 mm lid)
    rg_pts: List[Point] = [
        (0.0, t),
        (24.0 - rg_tw / 2.0, t), (24.0 - rg_tw / 2.0, 0.0), (24.0 + rg_tw / 2.0, 0.0), (24.0 + rg_tw / 2.0, t),
        (52.0, t), (52.0, 0.0),
        *tslot_notch_v(60.0, 0.0, inward_dir=+1.0, along_x_dir=+1.0, nut_offset=3.0, total_depth=7.5),
        (68.0, 0.0), (68.0, t),
        (96.0 - rg_tw / 2.0, t), (96.0 - rg_tw / 2.0, 0.0), (96.0 + rg_tw / 2.0, 0.0), (96.0 + rg_tw / 2.0, t),
        (rg_L, t), (rg_L, rg_H), (0.0, rg_H),
    ]
    parts.append(Part2D(
        name="LASER_17_Return_Guide_Rail",
        group="LASER_17_Return_Guide_Rail_x2",
        qty=2,
        outer=rg_pts,
        engrave_text=[("L17_RET", rg_L / 2.0, 7.6, 2.2)],
    ))

    # ------------------------------------------------------------------
    # 12. Fix 3: LASER_18_Bearing_Retainer x4 (26 x 34 mm, Ø16 mm bore, 2x M3)
    # Sandwiches 7.0 mm 608ZZ outer race in LASER_01/02 at X=0, Z=82
    # ------------------------------------------------------------------
    br_w, br_h = 30.0, 38.0
    parts.append(Part2D(
        name="LASER_18_Bearing_Retainer",
        group="LASER_18_Bearing_Retainer_x4",
        qty=4,
        outer=rect_poly(0.0, 0.0, br_w, br_h),
        circles=[
            (br_w / 2.0, br_h / 2.0, 8.0),                # Ø16.0 mm bore (retains Ø22 outer race)
            (br_w / 2.0 - 9.0, br_h / 2.0 + 13.5, r_m3),  # M3 bolt (upper-left)
            (br_w / 2.0 + 9.0, br_h / 2.0 + 13.5, r_m3),  # M3 bolt (upper-right)
        ],
        engrave_text=[("L18", br_w / 2.0, 3.0, 2.2)],
    ))

    # ------------------------------------------------------------------
    # 13. Fix 4a: LASER_19_Tensioner_Cheek x4 (42 x 38 mm C-bracket)
    # Bolted side retention plates capturing 7.0 mm CONV_14 slider axially:
    #   - X in [212.0, 254.0] (lx = X - 212.0), Z in [64.0, 102.0] (ly = Z - 64.0)
    #   - Front-bottom notch (lx < 11.7, ly < 14.5 -> X < 223.7, Z < 78.5) clears LASER_24_Encoder_Shelf
    #   - Rear edge stops at X=254.0 (chamfered to X=245.0 at Z=102.0) -> >= 2.0 mm clear of wrapping idler chain
    #   - Open-back 22.4 mm tall collar/shaft relief slot (Z in [70.8, 93.2], X >= 227.5) clears Ø19.4/Ø21.6 CONV_08B & Ø16 DIN 705
    # ------------------------------------------------------------------
    tc_w, tc_h = 42.0, 38.0
    tc_outer = [
        (11.7, 0.0),
        (tc_w, 0.0),
        (tc_w, 6.8),
        (15.5, 6.8),
        (15.5, 29.2),
        (tc_w, 29.2),
        (tc_w, 32.0),
        (33.0, tc_h),
        (0.0, tc_h),
        (0.0, 14.5),
        (11.7, 14.5),
    ]
    parts.append(Part2D(
        name="LASER_19_Tensioner_Cheek",
        group="LASER_19_Tensioner_Cheek_x4",
        qty=4,
        outer=tc_outer,
        cutouts=[],
        circles=[
            (6.0, 20.0, r_m3),   # X=218.0, Z=84.0
            (6.0, 32.5, r_m3),   # X=218.0, Z=96.5
        ],
        engrave_text=[("L19_CHEEK", 22.0, 33.0, 2.5)],
    ))

    # ------------------------------------------------------------------
    # 14. Fix 4b: LASER_20_Tensioner_EndBlock x2 (23.0 x 42.5 mm)
    # Perpendicular end-block at X=281.5 (X in [278.5, 284.5]) with:
    #   - Inner tenon nose (|Y| in [23.5, 32.0], Z in [73.925, 90.075] = 16.15 mm -> 16.00 mm after kerf)
    #     matching LASER_01/02's 15.85 mm mortise (16.00 mm after kerf) cleanly
    #   - True X-axis Ø3.4 mm pull-screw bore at (|Y|=29.0, Z=82.0) for M3x30 tensioning screw
    #   - Captive M3 nut T-slot at (|Y|=32.0, Z=104.0) locked with M3x16 through LASER_01/02
    # ------------------------------------------------------------------
    # local x = |Y| - 23.5 (0..23.0 -> |Y| in [23.5, 46.5])
    # local y = Z - 68.0   (0..42.5 -> Z in [68.0, 110.5])
    eblk_w, eblk_h = 23.0, 42.5
    eb_tenon_h = 16.0 + kerf
    eb_ty0 = 14.0 - eb_tenon_h / 2.0  # Z=82.0 is ly=14.0 -> [5.925, 22.075]
    eb_ty1 = 14.0 + eb_tenon_h / 2.0
    eblk_outer = [
        (8.5, 0.0),
        (eblk_w, 0.0),
        (eblk_w, eblk_h),
        (8.5, eblk_h),
        *tslot_notch_h(8.5, 36.0, inward_dir=+1.0, along_y_dir=-1.0),
        (8.5, eb_ty1),
        (0.0, eb_ty1),
        (0.0, eb_ty0),
        (8.5, eb_ty0),
    ]
    parts.append(Part2D(
        name="LASER_20_Tensioner_EndBlock",
        group="LASER_20_Tensioner_EndBlock_x2",
        qty=2,
        outer=eblk_outer,
        circles=[(5.5, 14.0, r_m3_tens)],  # True X-axis Ø3.4 mm hole at exact |Y|=29.0, Z=82.0!
        engrave_text=[("L20", 15.0, 14.0, 2.4)],
    ))

    # ------------------------------------------------------------------
    # 15. Fix 5a: LASER_21_Rail_VSlot_Flange x2 (132 x 26 mm)
    # Horizontal flange at Z in [66, 72], |Y| in [26, 46] + 6 mm tabs into LASER_01/02
    # 4x Z-axis Ø4.3 mm holes at X = 64, 96, 144, 176 mm, Y = ±36.0 mm!
    # ------------------------------------------------------------------
    rf_L = 132.0  # X in [54, 186] -> local x = X - 54
    rf_W = 20.0   # |Y| in [26, 46] -> local y = |Y| - 26 (rail at y=0..6, V-Slot center at y=10.0 -> |Y|=36!)
    rf_tw = 16.0 + kerf
    # Rev L3: 4 tabs, one centred on each M4 V-Slot bolt (X = 64, 96, 144, 176 -> local 10, 42, 90, 122) so every
    # M4 hole sits in a full-width tab column (>= 5.9 mm wall) and the old M3 side-locks (1.35 mm web) are dropped.
    rf_pts: List[Point] = [(0.0, t)]
    for bx in vslot_bolts_x:
        c = bx - 54.0
        rf_pts += [(c - rf_tw / 2.0, t), (c - rf_tw / 2.0, 0.0), (c + rf_tw / 2.0, 0.0), (c + rf_tw / 2.0, t)]
    rf_pts += [(rf_L, t), (rf_L, rf_W), (0.0, rf_W)]
    rf_circles = [(bx - 54.0, 10.0, r_m4) for bx in vslot_bolts_x]  # Z-axis M4 at |Y|=36!
    rf_cutouts = []
    parts.append(Part2D(
        name="LASER_21_Rail_VSlot_Flange",
        group="LASER_21_Rail_VSlot_Flange_x2",
        qty=2,
        outer=rf_pts,
        cutouts=rf_cutouts,
        circles=rf_circles,
        engrave_text=[("LASER_21_VSLOT", rf_L / 2.0, 15.5, 2.8)],
    ))

    # ------------------------------------------------------------------
    # 16. Fix 5b: LASER_22_Leg_VSlot_Flange x4 (32 x 22 mm)
    # Horizontal flange tabbed into LASER_11 at Z in [40, 46], |Y|=36 -> Z-axis Ø4.3 mm!
    # T-slot lock points OUTWARD to |Y|=52 (16 mm from tab center) inside LASER_11's 13 mm leg post.
    # ------------------------------------------------------------------
    lf_w, lf_h = 32.0, 22.0
    lf_tw = 12.0 + kerf
    lx0 = 8.0 - lf_tw / 2.0
    lx1 = 8.0 + lf_tw / 2.0
    lf_pts = [
        (lx0, 0.0), (lx1, 0.0), (lx1, t),
        *tslot_notch_v(24.0, t, inward_dir=+1.0, along_x_dir=+1.0, total_depth=9.5),
        (lf_w, t), (lf_w, lf_h), (0.0, lf_h), (0.0, t), (lx0, t),
    ]
    parts.append(Part2D(
        name="LASER_22_Leg_VSlot_Flange",
        group="LASER_22_Leg_VSlot_Flange_x4",
        qty=4,
        outer=lf_pts,
        circles=[(8.0, 14.0, r_m4)],  # Z-axis M4 into V-Slot bottom T-slot!
        engrave_text=[("L22", 14.0, 18.5, 2.2)],
    ))

    # ------------------------------------------------------------------
    # 17. Fix 5b: LASER_23_Leg_Table_Foot x4 (26 x 22 mm)
    # Horizontal table-mount foot tabbed + T-slot locked into LASER_11 at Z in [0, 6] -> Z-axis Ø4.3 mm!
    # ------------------------------------------------------------------
    tf_w, tf_h = 26.0, 22.0
    tf_tw = 10.0 + kerf
    tx0 = 2.0
    tx1 = tx0 + tf_tw
    tf_pts = [
        (tx0, 0.0), (tx1, 0.0), (tx1, t),
        *tslot_notch_v(19.075, t, inward_dir=+1.0, along_x_dir=+1.0, total_depth=9.5),
        (tf_w, t), (tf_w, tf_h), (0.0, tf_h), (0.0, t), (tx0, t),
    ]
    parts.append(Part2D(
        name="LASER_23_Leg_Table_Foot",
        group="LASER_23_Leg_Table_Foot_x4",
        qty=4,
        outer=tf_pts,
        circles=[(7.0, 14.0, r_m4)],  # Z-axis M4 into workbench!
        engrave_text=[("L23", 13.0, 18.5, 2.2)],
    ))

    # ------------------------------------------------------------------
    # 18. Fix 7: LASER_24_Encoder_Shelf x1 (34 x 34 mm)
    # Horizontal shelf at Z in [70.6, 76.6] extending from LASER_02 (Y=26..32) to Y=60.0
    # Z-axis adjustment slot covering Y=45..55 mm at X=209.2 mm!
    # ------------------------------------------------------------------
    es_w, es_h = 38.0, 36.0  # local x = X - 192.2 (X=209.2 -> lx=17.0), local y = Y - 26 (0..34 -> Y=26..60)
    es_tw = 16.0 + kerf
    es_x0 = (es_w - es_tw) / 2.0
    es_x1 = es_x0 + es_tw
    es_pts = [
        (es_x0, 0.0), (es_x1, 0.0), (es_x1, t), (es_w, t), (es_w, es_h), (0.0, es_h), (0.0, t),
        *tslot_notch_v(5.5, t, inward_dir=+1.0, along_x_dir=+1.0),
        (es_x0, t),
    ]
    es_cutouts = [
        # X-directed Z-axis FC-03 adjustment slots (X=204.2..214.2 -> lx=12..22, len=10.0) at Y=45 (ly=19.0) & Y=55 (ly=29.0)
        slot_poly(19.0, 19.0, 10.0, 3.3),
        slot_poly(19.0, 29.0, 10.0, 3.3),
    ]
    parts.append(Part2D(
        name="LASER_24_Encoder_Shelf",
        group="LASER_24_Encoder_Shelf",
        qty=1,
        outer=es_pts,
        cutouts=es_cutouts,
        engrave_text=[("L24_ENC", 19.0, 11.0, 2.5)],
    ))

    return [p.normalized() for p in parts]


def write_dxf(path: Path, placed_parts: List[Part2D], bed_size: Tuple[float, float] | None = None) -> None:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.layers.add("CUT", color=1)      # Red
    doc.layers.add("ENGRAVE", color=5)  # Blue
    msp = doc.modelspace()

    if bed_size is not None:
        bw, bh = bed_size
        msp.add_lwpolyline(
            [(0.0, 0.0), (bw, 0.0), (bw, bh), (0.0, bh)],
            close=True,
            dxfattribs={"layer": "ENGRAVE"},
        )

    for p in placed_parts:
        # CAM ordering: Inner shapes (cutouts & holes) MUST be emitted BEFORE outer outlines
        for cut in p.cutouts:
            msp.add_lwpolyline(cut, close=True, dxfattribs={"layer": "CUT"})
        for cx, cy, r in p.circles:
            msp.add_circle((cx, cy), r, dxfattribs={"layer": "CUT"})
        msp.add_lwpolyline(p.outer, close=True, dxfattribs={"layer": "CUT"})
        for a, b in p.engrave_lines:
            msp.add_line(a, b, dxfattribs={"layer": "ENGRAVE"})
        for txt, tx, ty, h in p.engrave_text:
            t_ent = msp.add_text(txt, dxfattribs={"layer": "ENGRAVE", "height": h})
            t_ent.set_placement((tx, ty), align=TextEntityAlignment.MIDDLE_CENTER)

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(path))


def write_svg(path: Path, placed_parts: List[Part2D], bed_size: Tuple[float, float] | None = None) -> None:
    if bed_size is not None:
        bw, bh = bed_size
        ox, oy = 0.0, 0.0
    else:
        xs = [pt[0] for p in placed_parts for pt in p.outer]
        ys = [pt[1] for p in placed_parts for pt in p.outer]
        pad = 2.0
        ox, oy = min(xs) - pad, min(ys) - pad
        bw, bh = (max(xs) - min(xs)) + 2 * pad, (max(ys) - min(ys)) + 2 * pad

    dwg = svgwrite.Drawing(
        str(path),
        size=(f"{bw:.2f}mm", f"{bh:.2f}mm"),
        viewBox=f"0 0 {bw:.2f} {bh:.2f}",
    )

    def flip(pt: Point) -> Point:
        return (round(pt[0] - ox, 3), round(bh - (pt[1] - oy), 3))

    g_engrave = dwg.g(id="ENGRAVE", stroke="#0000FF", fill="none", stroke_width="0.2")
    g_cut = dwg.g(id="CUT", stroke="#FF0000", fill="none", stroke_width="0.2")

    if bed_size is not None:
        g_engrave.add(dwg.rect(insert=(0, 0), size=(bw, bh)))

    for p in placed_parts:
        # CAM ordering: Inner shapes (cutouts & holes) MUST be emitted BEFORE outer outlines
        for cut in p.cutouts:
            g_cut.add(dwg.polygon([flip(pt) for pt in cut]))
        for cx, cy, r in p.circles:
            fx, fy = flip((cx, cy))
            g_cut.add(dwg.circle(center=(fx, fy), r=round(r, 3)))
        g_cut.add(dwg.polygon([flip(pt) for pt in p.outer]))
        for a, b in p.engrave_lines:
            g_engrave.add(dwg.line(start=flip(a), end=flip(b)))
        for txt, tx, ty, h in p.engrave_text:
            fx, fy = flip((tx, ty))
            g_engrave.add(dwg.text(
                txt,
                insert=(fx, fy),
                font_size=f"{h:.2f}",
                fill="#0000FF",
                stroke="none",
                text_anchor="middle",
                dominant_baseline="middle",
                font_family="monospace",
            ))

    dwg.add(g_engrave)
    dwg.add(g_cut)
    path.parent.mkdir(parents=True, exist_ok=True)
    dwg.save()


def write_sheet_png(path: Path, placed_parts: List[Part2D], bed_size: Tuple[float, float], title: str) -> None:
    bw, bh = bed_size
    fig, ax = plt.subplots(figsize=(12, 12 * bh / bw), dpi=150)
    ax.set_xlim(-5, bw + 5)
    ax.set_ylim(-5, bh + 5)
    ax.set_aspect("equal")
    ax.set_facecolor("#F7F3E9")

    ax.add_patch(MplPolygon(
        [(0, 0), (bw, 0), (bw, bh), (0, bh)],
        closed=True, fill=True, facecolor="#EBD9B4", edgecolor="#0000FF", linewidth=1.2,
    ))

    for p in placed_parts:
        ax.add_patch(MplPolygon(p.outer, closed=True, fill=True, facecolor="#F5E6C8", edgecolor="#FF0000", linewidth=0.9))
        for cut in p.cutouts:
            ax.add_patch(MplPolygon(cut, closed=True, fill=True, facecolor="#EBD9B4", edgecolor="#FF0000", linewidth=0.7))
        for cx, cy, r in p.circles:
            ax.add_patch(MplCircle((cx, cy), r, fill=True, facecolor="#EBD9B4", edgecolor="#FF0000", linewidth=0.7))
        for txt, tx, ty, _ in p.engrave_text:
            ax.text(tx, ty, txt, color="#0000FF", fontsize=5.0, ha="center", va="center", family="monospace")

    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_xlabel("X [mm]")
    ax.set_ylabel("Y [mm]")
    ax.grid(True, linestyle=":", alpha=0.35)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(path), dpi=150)
    plt.close(fig)


def nest_shelf(
    instances: List[Part2D],
    bed_w: float,
    bed_h: float,
    margin: float = 5.0,
    gap: float = 5.0,
) -> List[List[Part2D]]:
    """Deterministic shelf-packing with >= margin from bed edges and >= gap between parts."""
    oriented = []
    for p in instances:
        p0 = p.normalized()
        if p0.height() > p0.width() and p0.height() <= bed_w - 2 * margin:
            p0 = p0.transformed(rot90=True).normalized()
        oriented.append(p0)
    oriented.sort(key=lambda p: (-p.height(), -p.width()))

    sheets: List[List[Part2D]] = []
    remaining = list(oriented)

    while remaining:
        placed: List[Part2D] = []
        next_rem: List[Part2D] = []
        cursor_x = margin
        cursor_y = margin
        row_h = 0.0

        for p in remaining:
            pw, ph = p.width(), p.height()
            if cursor_x + pw > bed_w - margin + 1e-6:
                cursor_x = margin
                cursor_y += row_h + gap
                row_h = 0.0
            if cursor_y + ph <= bed_h - margin + 1e-6 and cursor_x + pw <= bed_w - margin + 1e-6:
                placed.append(p.transformed(dx=cursor_x, dy=cursor_y))
                cursor_x += pw + gap
                row_h = max(row_h, ph)
            else:
                next_rem.append(p)

        if not placed:
            raise RuntimeError(f"Part {remaining[0].name} does not fit on {bed_w}x{bed_h} mm bed!")
        sheets.append(placed)
        remaining = next_rem

    return sheets


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate AAMS Pakke 2 Glue-Free Laser-Cut Edition DXF/SVG/Sheets")
    parser.add_argument("--thickness", type=float, default=6.0, help="Birch plywood thickness [mm] (default: 6.0)")
    parser.add_argument("--kerf", type=float, default=0.15, help="Laser kerf width [mm] (default: 0.15)")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    edition_dir = script_dir.parent
    params_path = edition_dir.parent / "_generator" / "conveyor_params.yaml"

    with open(params_path, "r", encoding="utf-8") as f:
        params = yaml.safe_load(f)

    parts = build_parts(params, t=args.thickness, kerf=args.kerf)

    # Clean old files first so no stale DXFs/SVGs remain
    dxf_dir = edition_dir / "dxf"
    svg_dir = edition_dir / "svg"
    sheets_dir = edition_dir / "sheets"
    for d in (dxf_dir, svg_dir, sheets_dir):
        if d.exists():
            for old in d.iterdir():
                if old.is_file():
                    old.unlink()

    for p in parts:
        write_dxf(dxf_dir / f"{p.name}.dxf", [p])
        write_svg(svg_dir / f"{p.name}.svg", [p])

    all_instances: List[Part2D] = []
    for p in parts:
        for _ in range(p.qty):
            all_instances.append(p)

    # 1. Single 600x400 mm school laser bed
    sheets_600 = nest_shelf(all_instances, bed_w=600.0, bed_h=400.0, margin=5.0, gap=4.5)
    if len(sheets_600) != 1:
        raise RuntimeError(f"Expected 1 sheet for 600x400 mm, got {len(sheets_600)}")
    s600_base = sheets_dir / "Pakke2_Laser_6mm_Birk_600x400"
    write_dxf(s600_base.with_suffix(".dxf"), sheets_600[0], bed_size=(600.0, 400.0))
    write_svg(s600_base.with_suffix(".svg"), sheets_600[0], bed_size=(600.0, 400.0))
    write_sheet_png(
        s600_base.with_suffix(".png"),
        sheets_600[0],
        bed_size=(600.0, 400.0),
        title=f"AAMS Pakke 2 Glue-Free Laser Edition — 600x400 mm (t={args.thickness} mm, kerf={args.kerf} mm, {len(all_instances)} parts)",
    )

    # 2. Compact 400x300 mm K40/xTool beds
    sheets_400 = nest_shelf(all_instances, bed_w=400.0, bed_h=300.0, margin=5.0, gap=4.5)
    for idx, sh in enumerate(sheets_400, start=1):
        s400_base = sheets_dir / f"Pakke2_Laser_6mm_Birk_400x300_Plade{idx}"
        write_dxf(s400_base.with_suffix(".dxf"), sh, bed_size=(400.0, 300.0))
        write_svg(s400_base.with_suffix(".svg"), sh, bed_size=(400.0, 300.0))

    print(
        f"Generated {len(parts)} unique laser parts ({len(all_instances)} total instances) "
        f"at t={args.thickness:.2f} mm, kerf={args.kerf:.2f} mm (100% glue-free)."
    )
    print(f"  - 600x400 sheet: 1 sheet ({len(sheets_600[0])} parts) -> {s600_base.name}.{{dxf,svg,png}}")
    print(
        f"  - 400x300 sheets: {len(sheets_400)} sheets ("
        + ", ".join(f"Plade{i}={len(s)}" for i, s in enumerate(sheets_400, 1))
        + ")"
    )


if __name__ == "__main__":
    main()
