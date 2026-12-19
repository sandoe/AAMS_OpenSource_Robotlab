#!/usr/bin/env python3
"""
AAMS Machine #8 — 08_asrs_warehouse (Rev E)
100% 3D-Printed Modular 3x3 AS/RS + Hybrid Ø8 mm Steel Rods (X/Z) + Closed GT2 Fork Slide.
Single Source of Truth: asrs_params.yaml

Generates:
  - Individual printable & hardware STL + STEP files
  - Full assembly STEP + JSON part manifest for Blender & 3-layer verification gate
  - Strict bed-fit check (all printed parts <= 210 x 200 mm)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import yaml
from build123d import (
    Align,
    Axis,
    Box,
    Compound,
    Cylinder,
    Location,
    Part,
    Plane,
    export_step,
    export_stl,
)

ROOT = Path(__file__).resolve().parent.parent
GEN_DIR = Path(__file__).resolve().parent
PARAMS_PATH = GEN_DIR / "asrs_params.yaml"
STEP_DIR = ROOT / "03_cad_and_drawings" / "step"
STL_DIR = ROOT / "02_print_files" / "stl"
MANIFEST_PATH = GEN_DIR / "reve_assembly_manifest.json"


def load_params() -> dict:
    with open(PARAMS_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def box_at(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    """Axis-aligned box spanning exact world coordinates [x0,x1] x [y0,y1] x [z0,z1]."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if dx <= 0 or dy <= 0 or dz <= 0:
        raise ValueError(f"Invalid box dimensions: dx={dx}, dy={dy}, dz={dz}")
    return Location(((x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0)) * Box(dx, dy, dz)


def cyl_x(x0: float, x1: float, yc: float, zc: float, radius: float) -> Part:
    """Cylinder along X-axis spanning [x0, x1] centered at (yc, zc)."""
    length = x1 - x0
    xc = (x0 + x1) / 2.0
    return Location((xc, yc, zc), (0, 90, 0)) * Cylinder(radius=radius, height=length)


def cyl_z(xc: float, yc: float, z0: float, z1: float, radius: float) -> Part:
    """Cylinder along Z-axis spanning [z0, z1] centered at (xc, yc)."""
    length = z1 - z0
    zc = (z0 + z1) / 2.0
    return Location((xc, yc, zc)) * Cylinder(radius=radius, height=length)


def build_base_tile(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    """3D-printed ribbed base tile (solid rim + weight-saving pockets on underside)."""
    p = box_at(x0, x1, y0, y1, z0, z1)
    # Recessed underside pockets (keep 10 mm perimeter rim and 6 mm top deck)
    margin = 14.0
    mid_x = (x0 + x1) / 2.0
    mid_y = (y0 + y1) / 2.0
    rib = 6.0
    pockets = [
        (x0 + margin, mid_x - rib / 2, y0 + margin, mid_y - rib / 2),
        (mid_x + rib / 2, x1 - margin, y0 + margin, mid_y - rib / 2),
        (x0 + margin, mid_x - rib / 2, mid_y + rib / 2, y1 - margin),
        (mid_x + rib / 2, x1 - margin, mid_y + rib / 2, y1 - margin),
    ]
    for px0, px1, py0, py1 in pockets:
        p = p - box_at(px0, px1, py0, py1, z0, z1 - 6.0)
    return p


def build_rack_module(
    x0: float,
    x1: float,
    y_front: float,
    y_back: float,
    z0: float,
    z1: float,
    shelf_rest_zs: List[float],
    shelf_t: float,
    wall_t: float,
    finger_half_gap: float,
    add_top_tie: bool = False,
) -> Part:
    """100% 3D-printed modular rack bay with left/right finger ledges and open 38 mm central fork slot."""
    xc = (x0 + x1) / 2.0
    y_back_wall0 = y_back - 8.0

    # Left & right side walls + rear spine wall
    left_wall = box_at(x0, x0 + wall_t, y_front, y_back, z0, z1)
    right_wall = box_at(x1 - wall_t, x1, y_front, y_back, z0, z1)
    back_wall = box_at(x0, x1, y_back_wall0, y_back, z0, z1)
    mod = left_wall + right_wall + back_wall

    # Weight-saving side windows (between shelf levels)
    for wz0, wz1 in [(z0 + 14.0, z0 + 50.0), (z0 + 82.0, z1 - 14.0)]:
        if wz1 - wz0 >= 18.0:
            # Make sure window does not cut any shelf level
            conflict = any(not (wz1 <= sz - shelf_t - 4.0 or wz0 >= sz + 4.0) for sz in shelf_rest_zs)
            if not conflict:
                mod = mod - box_at(x0 - 1.0, x0 + wall_t + 1.0, y_front + 14.0, y_back_wall0 - 10.0, wz0, wz1)
                mod = mod - box_at(x1 - wall_t - 1.0, x1 + 1.0, y_front + 14.0, y_back_wall0 - 10.0, wz0, wz1)

    # Shelf finger rails (left & right ledges protruding inward, leaving 2*finger_half_gap = 38 mm clear slot)
    for sz in shelf_rest_zs:
        f_left = box_at(x0 + wall_t, xc - finger_half_gap, y_front, y_back_wall0, sz - shelf_t, sz)
        f_right = box_at(xc + finger_half_gap, x1 - wall_t, y_front, y_back_wall0, sz - shelf_t, sz)
        mod = mod + f_left + f_right

    if add_top_tie:
        # Top rear stiffening beam across bay
        mod = mod + box_at(x0, x1, y_back_wall0 - 8.0, y_back, z1 - 8.0, z1)

    return mod


def build_io_station(p: dict) -> Part:
    """3D-printed I/O transfer station at X=340, pallet rest Z=114.2 mm (matches 02_modular_conveyor Rev L1)."""
    io = p["io_station"]
    rk = p["rack"]
    x0, x1 = io["x_span_mm"]
    xc = io["center_x_mm"]
    y_front, y_back = io["y_span_mm"]
    z0 = p["base_tiles_mm"]["z_span_mm"][1]
    z_rest = io["pallet_rest_z_mm"]
    wall_t = rk["side_wall_t_mm"]
    shelf_t = rk["shelf_thickness_z_mm"]
    gap = rk["finger_inner_half_gap_mm"]
    y_back_wall0 = y_back - 8.0

    left_wall = box_at(x0, x0 + wall_t, y_front, y_back, z0, z_rest)
    right_wall = box_at(x1 - wall_t, x1, y_front, y_back, z0, z_rest)
    back_wall = box_at(x0, x1, y_back_wall0, y_back, z0, z_rest)
    f_left = box_at(x0 + wall_t, xc - gap, y_front, y_back_wall0, z_rest - shelf_t, z_rest)
    f_right = box_at(xc + gap, x1 - wall_t, y_front, y_back_wall0, z_rest - shelf_t, z_rest)
    # Lower stiffening cross-brace (well below fork entry Z=109.2 mm)
    lower_brace = box_at(x0 + wall_t, x1 - wall_t, y_front + 6.0, y_back_wall0, z0, z0 + 12.0)

    part = left_wall + right_wall + back_wall + f_left + f_right + lower_brace
    return part


def build_mini_pallet(xc: float, y0: float, z0: float, p: dict) -> Part:
    """ASRS_E10 Mini Pallet (56x56x15 mm) with 30x9 mm bottom fork tunnel & Ø36x4 mm top puck pocket."""
    pal = p["pallet"]
    w = pal["width_x_mm"]
    d = pal["depth_y_mm"]
    h = pal["height_z_mm"]
    tw = pal["fork_tunnel_w_mm"]
    th = pal["fork_tunnel_h_mm"]
    pdia = pal["puck_pocket_dia_mm"] + 0.04  # 0.02 mm radial clearance to Ø35 puck -> zero overlap
    pdep = pal["puck_pocket_depth_mm"]

    body = box_at(xc - w / 2.0, xc + w / 2.0, y0, y0 + d, z0, z0 + h)
    # Bottom fork tunnel
    tunnel = box_at(xc - tw / 2.0, xc + tw / 2.0, y0 - 1.0, y0 + d + 1.0, z0 - 0.5, z0 + th)
    # Top puck pocket
    pocket = cyl_z(xc, y0 + d / 2.0, z0 + h - pdep, z0 + h + 1.0, pdia / 2.0)
    return body - tunnel - pocket


def build_conv12_puck(xc: float, yc: float, z_bottom: float) -> Part:
    """Standard AAMS CONV_12 workpiece puck (Ø35.0 x 18.0 mm)."""
    return cyl_z(xc, yc, z_bottom, z_bottom + 18.0, 17.5)


# ---------------------------------------------------------------------------
# Hardware constants (mm) used for pockets / clearances
# ---------------------------------------------------------------------------
LM8UU_POCKET_R = 7.6        # LM8UU Ø15 x 24 -> Ø15.2 press-fit pocket
LM8UU_LEN = 24.0
M3_TAP_R = 1.3              # Ø2.6 self-tapping hole in PETG
M3_CLR_R = 1.7              # Ø3.4 clearance hole
BELT_Y = 43.8               # X-belt plane (flat belt, pulley axis along Y)
BELT_ZC = 34.5              # X pulley/idler axis height
BELT_R = 6.37               # GT2 20T pitch radius
X_BELT_Z_UP = BELT_ZC + BELT_R   # 40.87 upper run (clamped at carriage ends)
X_BELT_Z_LO = BELT_ZC - BELT_R   # 28.13 lower run (free through carriage slot)
X_MOTOR_CX = -21.0


def cyl_y(xc: float, y0: float, y1: float, zc: float, radius: float) -> Part:
    """Cylinder along Y-axis spanning [y0, y1] centered at (xc, zc)."""
    return Location((xc, (y0 + y1) / 2.0, zc), (90, 0, 0)) * Cylinder(radius=radius, height=y1 - y0)


def build_x_motor_mount(p: dict) -> Part:
    """E07: X motor end block. Rods enter 12 mm (x=6..18). Motor wall at x<0 carries
    the NEMA17 with shaft along -Y (4x M3 31 mm pattern + Ø22.4 pilot), GT2 20T pulley
    sits in free air in front of the wall, belt enters the block through a belt slot."""
    rods = p["steel_rods_mm"]["x_rods"]
    z0 = p["base_tiles_mm"]["z_span_mm"][1]
    block = box_at(0.0, 18.0, 8.0, 76.0, z0, 74.0)
    wall = box_at(-44.0, 0.0, 52.0, 56.0, 12.0, 58.5)   # shares the x=0 face with the block (no tile overlap)
    block = block + wall
    for ry in rods["y_positions_mm"]:
        block = block - cyl_x(rods["x_span_mm"][0] - 0.02, 19.0, ry, rods["z_mm"], 4.01)
    # belt slot (both belt runs, +0.8 mm clearance each side)
    block = block - box_at(-1.0, 19.0, BELT_Y - 3.9, BELT_Y + 3.9, X_BELT_Z_LO - 2.7, X_BELT_Z_UP + 2.7)
    # NEMA17 pilot + 4x M3 (counterbored from the pulley side, free air)
    block = block - cyl_y(X_MOTOR_CX, 51.0, 57.0, BELT_ZC, 11.2)
    for sx in (-15.5, 15.5):
        for sz in (-15.5, 15.5):
            block = block - cyl_y(X_MOTOR_CX + sx, 51.0, 57.0, BELT_ZC + sz, M3_CLR_R)
            block = block - cyl_y(X_MOTOR_CX + sx, 51.0, 54.0, BELT_ZC + sz, 3.2)
    return block


def build_x_idler_mount(p: dict) -> Part:
    """E08: X idler end block (x=380..420). Rods end at x=400 (20 mm embedment).
    Idler axle = M3x45 along Y in a slotted hole (x=401.3..408.7) with a sliding
    M3 nut track in the front wall -> belt tension by sliding the idler in +X."""
    rods = p["steel_rods_mm"]["x_rods"]
    z0 = p["base_tiles_mm"]["z_span_mm"][1]
    block = box_at(380.0, 420.0, 8.0, 76.0, z0, 74.0)
    for ry in rods["y_positions_mm"]:
        block = block - cyl_x(379.0, rods["x_span_mm"][1] + 0.02, ry, rods["z_mm"], 4.01)
    block = block - box_at(379.0, 401.0, BELT_Y - 3.9, BELT_Y + 3.9, X_BELT_Z_LO - 2.7, X_BELT_Z_UP + 2.7)
    block = block - box_at(399.0, 416.0, 35.0, 52.5, 24.0, 45.0)               # idler cavity
    block = block - box_at(401.3, 408.7, 52.0, 77.0, BELT_ZC - 1.7, BELT_ZC + 1.7)  # axle slot (back wall)
    block = block - box_at(399.8, 410.2, 32.0, 35.5, BELT_ZC - 2.85, BELT_ZC + 2.85)  # M3 nut track (front wall)
    return block


def build_x_belt_clamp(xc: float, side: int) -> Part:
    """E24: X belt end clamp block bolted (2x M3x20) to the carriage end face.
    Belt passes through a 6.4x3.4 slot and is locked by two M3 set screws."""
    if side < 0:
        x0, x1 = xc - 40.0, xc - 30.0
    else:
        x0, x1 = xc + 30.0, xc + 40.0
    blk = box_at(x0, x1, BELT_Y - 9.0, BELT_Y + 9.0, X_BELT_Z_UP - 6.0, X_BELT_Z_UP + 6.0)
    blk = blk - box_at(x0 - 1.0, x1 + 1.0, BELT_Y - 3.2, BELT_Y + 3.2, X_BELT_Z_UP - 1.7, X_BELT_Z_UP + 1.7)
    for fx in (0.25, 0.75):
        xs = x0 + (x1 - x0) * fx
        blk = blk - cyl_z(xs, BELT_Y, X_BELT_Z_UP, X_BELT_Z_UP + 7.0, M3_TAP_R)
    for dy in (-6.5, 6.5):
        blk = blk - cyl_x(x0 - 1.0, x1 + 1.0, BELT_Y + dy, X_BELT_Z_UP, M3_CLR_R)
    return blk


def build_x_carriage(xc: float, p: dict) -> Part:
    """E09: X-carriage 60 x 64 x 36 on 2x Ø8 X-rods. 4x LM8UU (Ø15x24) pockets with
    M3 retention screws, 608ZZ pocket for T8 bottom bearing, Z-rod sockets, lower belt slot,
    M3 holes for the two belt-end clamp blocks."""
    x_rods = p["steel_rods_mm"]["x_rods"]
    z_rods = p["steel_rods_mm"]["z_rods"]
    z0, z1 = 20.0, 56.0
    block = box_at(xc - 30.0, xc + 30.0, 10.0, 74.0, z0, z1)
    for ry in x_rods["y_positions_mm"]:
        block = block - cyl_x(xc - 31.0, xc + 31.0, ry, x_rods["z_mm"], 4.5)   # Ø9 through-bore in web
        for side in (-1, 1):
            xa, xb = sorted((xc + side * 6.0, xc + side * 31.0))
            block = block - cyl_x(xa, xb, ry, x_rods["z_mm"], LM8UU_POCKET_R)   # LM8UU pocket, open outward
            block = block - cyl_z(xc + side * 18.0, ry, x_rods["z_mm"], z1 + 1.0, M3_TAP_R)  # M3 retention screw
    for dx in z_rods["x_offsets_mm"]:
        block = block - cyl_z(xc + dx, z_rods["y_mm"], z_rods["z_span_mm"][0], z1 + 1.0, 4.01)
    # 608ZZ (Ø22x7) pocket open to the top for the T8 bottom bearing
    block = block - cyl_z(xc, z_rods["y_mm"], z1 - 7.2, z1 + 1.0, 11.05)
    # lower belt run passes through the carriage
    block = block - box_at(xc - 31.0, xc + 31.0, BELT_Y - 3.9, BELT_Y + 3.9, X_BELT_Z_LO - 2.7, X_BELT_Z_LO + 2.7)
    # tapped holes for the belt clamp blocks (both end faces)
    for dy in (-6.5, 6.5):
        block = block - cyl_x(xc - 31.0, xc - 20.0, BELT_Y + dy, X_BELT_Z_UP, M3_TAP_R)
        block = block - cyl_x(xc + 20.0, xc + 31.0, BELT_Y + dy, X_BELT_Z_UP, M3_TAP_R)
    return block


def build_z_top_cap(xc: float, p: dict) -> Part:
    """E11: Z-mast top cap. Rod sockets, Ø24 coupler cavity (open downwards), Ø22.4 NEMA17 pilot,
    4x M3 (31 mm pattern) counterbored from below."""
    z_rods = p["steel_rods_mm"]["z_rods"]
    yc = z_rods["y_mm"]
    cap = box_at(xc - 30.0, xc + 30.0, 20.0, 64.0, 304.0, 324.0)
    for dx in z_rods["x_offsets_mm"]:
        cap = cap - cyl_z(xc + dx, yc, 303.0, 312.02, 4.01)
    cap = cap - cyl_z(xc, yc, 303.0, 321.0, 12.0)       # 5->8 coupler Ø19x25 cavity
    cap = cap - cyl_z(xc, yc, 320.0, 325.0, 11.2)       # NEMA17 Ø22 boss pilot
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            cap = cap - cyl_z(xc + sx, yc + sy, 303.0, 325.0, M3_CLR_R)
            cap = cap - cyl_z(xc + sx, yc + sy, 303.0, 307.0, 3.2)
    return cap


Z_CAR_BELOW = 14.0
Z_CAR_ABOVE = 42.0


def build_z_carriage(xc: float, z_fork_top: float, p: dict) -> Part:
    """E12: Z-carriage 68 x 30 x 56 on 2x Ø8 Z-rods: 4x LM8UU pockets (2 per rod, 8 mm web),
    M3 retention screws, T8 brass flange-nut pocket (Ø22.4x3.6) with 4x M3 on Ø16 PCD."""
    z_rods = p["steel_rods_mm"]["z_rods"]
    yc = z_rods["y_mm"]
    z0 = z_fork_top - Z_CAR_BELOW
    z1 = z_fork_top + Z_CAR_ABOVE
    car = box_at(xc - 34.0, xc + 34.0, 28.0, 58.0, z0, z1)
    for dx in z_rods["x_offsets_mm"]:
        xr = xc + dx
        car = car - cyl_z(xr, yc, z0 - 1.0, z1 + 1.0, 4.5)                       # Ø9 web bore
        car = car - cyl_z(xr, yc, z0 - 1.0, z0 + LM8UU_LEN, LM8UU_POCKET_R)      # lower LM8UU
        car = car - cyl_z(xr, yc, z1 - LM8UU_LEN, z1 + 1.0, LM8UU_POCKET_R)      # upper LM8UU
        car = car - cyl_y(xr, 27.0, yc, z0 + LM8UU_LEN / 2.0, M3_TAP_R)          # retention screws
        car = car - cyl_y(xr, 27.0, yc, z1 - LM8UU_LEN / 2.0, M3_TAP_R)
    car = car - cyl_z(xc, yc, z0 - 1.0, z1 + 1.0, 5.25)                          # T8 nut body Ø10.5
    car = car - cyl_z(xc, yc, z1 - 3.6, z1 + 1.0, 11.2)                          # flange recess
    for ox, oy in ((8, 0), (-8, 0), (0, 8), (0, -8)):
        car = car - cyl_z(xc + ox, yc + oy, z1 - 13.6, z1 - 3.6, M3_TAP_R)
    return car


def build_fork_tray(xc: float, z_fork_top: float, p: dict) -> Part:
    """E15: fork tray 44 x 110 x 22 mm. Underside cavity holds GT2 20T drive pulley (y=147)
    and slotted idler (y=70..74, M3 nut track in roof). Roof slot lets the blade belt-tab pass.
    NEMA17 pancake bolts to the tray underside with 4x M3x30 (counterbored in the rails)."""
    yf = p["axes"]["y_fork"]
    ty0, ty1 = yf["tray_y_span_mm"]
    tray_top = z_fork_top - 4.02
    tray_bot = z_fork_top + yf["tray_bottom_offset_mm"]
    tray = box_at(xc - 22.0, xc + 22.0, ty0, ty1, tray_bot, tray_top)
    tray = tray + box_at(xc - 22.0, xc - 11.05, ty0, ty1, tray_top - 0.01, z_fork_top - 0.5)
    tray = tray + box_at(xc + 11.05, xc + 22.0, ty0, ty1, tray_top - 0.01, z_fork_top - 0.5)
    roof_bot = z_fork_top - 8.5
    tray = tray - box_at(xc - 12.5, xc + 12.5, 59.0, 158.0, tray_bot - 0.1, roof_bot)       # belt cavity
    tray = tray - box_at(xc + 1.2, xc + 11.3, 82.7, 137.3, roof_bot - 0.1, tray_top + 0.1)  # tab slot
    ys = yf["idler_slot_y_mm"]
    tray = tray - box_at(xc - 2.85, xc + 2.85, ys[0] - 3.2, ys[1] + 3.2, roof_bot - 0.1, roof_bot + 2.4)  # nut track
    ym = yf["drive_pulley_y_mm"]
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            tray = tray - cyl_z(xc + sx, ym + sy, tray_bot - 1.0, z_fork_top, M3_CLR_R)
            tray = tray - cyl_z(xc + sx, ym + sy, z_fork_top - 2.5, z_fork_top + 0.1, 3.1)
    return tray


def build_fork_blade(xc: float, z_fork_top: float, y_fork: float, p: dict) -> Part:
    """E16: fork blade 22 x 96 x 4 mm + belt tab (10 mm) hanging through the tray roof slot.
    Tab has two blind belt pockets (one per belt end) locked by M3 set screws."""
    yf = p["axes"]["y_fork"]
    w = yf["fork_blade_w_mm"]
    h = yf["fork_blade_h_mm"]
    y0 = yf["fork_retracted_y_span_mm"][0] + y_fork
    y1 = yf["fork_retracted_y_span_mm"][1] + y_fork
    blade = box_at(xc - w / 2.0, xc + w / 2.0, y0, y1, z_fork_top - h, z_fork_top)
    ta, tb = 83.0 + y_fork, 93.0 + y_fork
    tab = box_at(xc + 1.5, xc + 11.0, ta, tb, z_fork_top - 20.0, z_fork_top - h + 0.5)
    zb = z_fork_top - 13.8
    tab = tab - box_at(xc + 4.8, xc + 8.2, ta - 1.0, ta + 4.0, zb - 3.5, zb + 3.5)
    tab = tab - box_at(xc + 4.8, xc + 8.2, tb - 4.0, tb + 1.0, zb - 3.5, zb + 3.5)
    for yy in (ta + 2.0, tb - 2.0):
        tab = tab - cyl_x(xc + 8.0, xc + 12.0, yy, zb, M3_TAP_R)
    return blade + tab


def build_ebox(p: dict) -> Tuple[Part, Part]:
    """Electronics enclosure body & lid mounted flush on rack rear wall (Y=240..282)."""
    eb = p["electronics_box"]
    x0, x1 = eb["x_span_mm"]
    by0, by1 = eb["body_y_span_mm"]
    ly0, ly1 = eb["lid_y_span_mm"]
    z0, z1 = eb["z_span_mm"]
    wall = 3.0
    body = box_at(x0, x1, by0, by1, z0, z1) - box_at(
        x0 + wall, x1 - wall, by0 + wall, by1 + 1.0, z0 + wall, z1 - wall
    )
    lid = box_at(x0, x1, ly0, ly1, z0, z1)
    return body, lid


def chain_points(start, end, length, radius, vertical=False):
    """Constant centreline length: two straight runs and a semicircle."""
    a, b = start, end
    crown = (length + a + b - math.pi * radius) / 2
    points = []
    def run(u0, u1, v):
        n = max(1, math.ceil(abs(u1-u0)/8))
        return [(u0+(u1-u0)*i/n, v) for i in range(n+1)]
    points += run(a, crown, radius)
    points += [(crown+radius*math.sin(math.pi*i/16), radius*math.cos(math.pi*i/16)) for i in range(1,17)]
    points += run(crown, b, -radius)[1:]
    return points


def chain_link(length):
    # 10 x 10 clear bore, 2 mm PETG walls, visible separate crossbars.
    return (box_at(0,length,-7,-5,-7,7) + box_at(0,length,5,7,-7,7)
            + box_at(0,min(2,length),-5,5,-7,-5)
            + box_at(0,min(2,length),-5,5,5,7))


def folded_chain(points, vertical=False, xc=0, fuse=False):
    links=[]
    for (u,v),(u1,v1) in zip(points,points[1:]):
        d=math.hypot(u1-u,v1-v)
        origin=(xc-22,v,u) if vertical else (u,v+99,23)
        tangent=(0,(v1-v)/d,(u1-u)/d) if vertical else ((u1-u)/d,(v1-v)/d,0)
        normal=(1,0,0) if vertical else (0,0,1)
        links.append(Plane(origin=origin,x_dir=tangent,z_dir=normal).location * chain_link(d))
    if fuse:
        # single watertight solid for STL export (links overlap at bends)
        return links[0].fuse(*links[1:]).clean()
    return Compound(children=links)


def build_rev_e_assembly(
    p: dict, xc: float = 140.0, z_fork_top: float = 150.0, y_fork: float = 0.0,
    carry: str = "", carry_dz: float = 0.0,
) -> Dict[str, Tuple[Part, str, bool]]:
    """
    Build complete Rev E assembly at pose (xc, z_fork_top, y_fork).
    Returns dict: part_name -> (Part, category, is_printed)
      categories: base, rack, io, ebox, crane_printed, steel_rod, motor, fork, pallet, puck
    """
    parts: Dict[str, Tuple[Part, str, bool]] = {}
    bt = p["base_tiles_mm"]
    z0, z1 = bt["z_span_mm"]
    sx, sy = bt["split_x_mm"], bt["split_y_mm"]
    tx, ty = bt["total_x_mm"], bt["total_y_mm"]

    # 1. 4 Modular 3D-Printed Base Tiles (each 210 x 120 x 16 mm <= 210x200 bed)
    parts["ASRS_E01_Crane_Base_L"] = (build_base_tile(0.0, sx, 0.0, sy, z0, z1), "base", True)
    parts["ASRS_E02_Crane_Base_R"] = (build_base_tile(sx, tx, 0.0, sy, z0, z1), "base", True)
    parts["ASRS_E03_Rack_Base_L"] = (build_base_tile(0.0, sx, sy, ty, z0, z1), "base", True)
    parts["ASRS_E04_Rack_Base_R"] = (build_base_tile(sx, tx, sy, ty, z0, z1), "base", True)

    # 2. 6 Modular 3D-Printed Rack Modules (3 columns x 2 tiers, each 80 x 70 x <=130 mm)
    rk = p["rack"]
    rz0, rz1 = rk["rack_z_span_mm"]
    z_split = rk["tier_split_z_mm"]
    yf_rk, yb_rk = rk["rack_front_y_mm"], rk["rack_back_y_mm"]
    st = rk["shelf_thickness_z_mm"]
    wt = rk["side_wall_t_mm"]
    gap = rk["finger_inner_half_gap_mm"]
    levels = rk["level_rest_z_mm"]

    for idx, col_x in enumerate(rk["col_centers_x_mm"], start=1):
        cx0 = col_x - rk["module_width_x_mm"] / 2.0
        cx1 = col_x + rk["module_width_x_mm"] / 2.0
        lower = build_rack_module(cx0, cx1, yf_rk, yb_rk, rz0, z_split, [levels[0]], st, wt, gap, False)
        upper = build_rack_module(cx0, cx1, yf_rk, yb_rk, z_split, rz1, [levels[1], levels[2]], st, wt, gap, True)
        parts[f"ASRS_E05L_Rack_Col{idx}"] = (lower, "rack", True)
        parts[f"ASRS_E05U_Rack_Col{idx}"] = (upper, "rack", True)

    # 3. 3D-Printed I/O Transfer Station (Z=114.2 mm = 02_modular_conveyor Rev L1)
    parts["ASRS_E06_IO_Station"] = (build_io_station(p), "io", True)

    # 4. Electronics Enclosure on Rack Back Wall (Y=240..282 mm)
    eb_body, eb_lid = build_ebox(p)
    parts["ASRS_E13_EBox_Body"] = (eb_body, "ebox", True)
    parts["ASRS_E14_EBox_Lid"] = (eb_lid, "ebox", True)

    # 5. X-Axis End Mounts, Steel Smooth Rods & External NEMA 17 X-Motor
    xr = p["steel_rods_mm"]["x_rods"]
    parts["ASRS_E07_X_Motor_Mount"] = (build_x_motor_mount(p), "crane_printed", True)
    parts["ASRS_E08_X_Idler_Mount"] = (build_x_idler_mount(p), "crane_printed", True)
    parts["NEMA17_X"] = (box_at(-42.0, 0.0, 56.0, 98.0, BELT_ZC - 21.0, BELT_ZC + 21.0), "motor", False)
    parts["X_Rod_Front"] = (
        cyl_x(xr["x_span_mm"][0], xr["x_span_mm"][1], xr["y_positions_mm"][0], xr["z_mm"], 4.0),
        "steel_rod",
        False,
    )
    parts["X_Rod_Back"] = (
        cyl_x(xr["x_span_mm"][0], xr["x_span_mm"][1], xr["y_positions_mm"][1], xr["z_mm"], 4.0),
        "steel_rod",
        False,
    )

    # 6. X-Carriage, Vertical Z-Rods, T8x2 Leadscrew, Z-Top Cap & Top-Mounted NEMA 17 Z-Motor
    zr = p["steel_rods_mm"]["z_rods"]
    zl = p["steel_rods_mm"]["z_leadscrew"]
    parts["ASRS_E09_X_Carriage"] = (build_x_carriage(xc, p), "crane_printed", True)
    parts["ASRS_E24L_X_Belt_Clamp"] = (build_x_belt_clamp(xc, -1), "crane_printed", True)
    parts["ASRS_E24R_X_Belt_Clamp"] = (build_x_belt_clamp(xc, +1), "crane_printed", True)
    parts["Z_Rod_Left"] = (
        cyl_z(xc + zr["x_offsets_mm"][0], zr["y_mm"], zr["z_span_mm"][0], zr["z_span_mm"][1], 4.0),
        "steel_rod",
        False,
    )
    parts["Z_Rod_Right"] = (
        cyl_z(xc + zr["x_offsets_mm"][1], zr["y_mm"], zr["z_span_mm"][0], zr["z_span_mm"][1], 4.0),
        "steel_rod",
        False,
    )
    # 608ZZ (Ø22x7, bore Ø8.08) seated on the pocket floor of the X carriage: carries the T8 screw bottom
    parts["Bearing_608ZZ"] = (
        cyl_z(xc, zl["y_mm"], 48.8, 55.8, 11.0) - cyl_z(xc, zl["y_mm"], 48.0, 57.0, 4.04),
        "steel_rod",
        False,
    )
    parts["Z_Leadscrew_T8x2"] = (
        cyl_z(xc, zl["y_mm"], zl["z_span_mm"][0], zl["z_span_mm"][1], 4.0),
        "steel_rod",
        False,
    )
    parts["ASRS_E11_Z_Top_Cap"] = (build_z_top_cap(xc, p), "crane_printed", True)
    parts["NEMA17_Z"] = (box_at(xc - 21.0, xc + 21.0, 21.0, 63.0, 324.0, 366.0), "motor", False)

    # 7. Z-Carriage, Closed-Footprint Fork Guide Tray, Pancake NEMA 17 Motor & Sliding Fork Blade
    parts["ASRS_E12_Z_Carriage"] = (build_z_carriage(xc, z_fork_top, p), "crane_printed", True)
    parts["ASRS_E15_Fork_Tray"] = (build_fork_tray(xc, z_fork_top, p), "crane_printed", True)
    yfk = p["axes"]["y_fork"]
    parts["NEMA17_Y_Fork"] = (
        box_at(xc-21, xc+21, yfk["motor_y_span_mm"][0], yfk["motor_y_span_mm"][1],
               z_fork_top + yfk["motor_z_offsets_mm"][0], z_fork_top + yfk["motor_z_offsets_mm"][1]),
        "motor",
        False,
    )
    parts["ASRS_E16_Fork_Blade"] = (build_fork_blade(xc, z_fork_top, y_fork, p), "fork", True)

    # PETG chain brackets touch their mounting faces without solid overlap.
    parts["ASRS_E17_XChain_Fixed_Anchor"] = (box_at(36,52,108,124,16,30), "base", True)
    parts["ASRS_E18_XChain_Moving_Anchor"] = (box_at(xc-16,xc,74,90,20,30), "crane_printed", True)
    parts["ASRS_E19_ZChain_Fixed_Anchor"] = (box_at(xc-29,xc-15,10,24,56,62), "crane_printed", True)
    # Offset dogleg avoids crossing the fixed vertical chain run.
    za = box_at(xc-15,xc+7,-24,-10,z_fork_top-10,z_fork_top-6)
    za += box_at(xc-7,xc+7,-10,28,z_fork_top-10,z_fork_top-6)
    parts["ASRS_E20_ZChain_Moving_Anchor"] = (za, "crane_printed", True)
    parts["ASRS_E21_X_Cable_Chain"] = (folded_chain(chain_points(52,xc,p["cable_chain"]["x_centerline_length_mm"],p["cable_chain"]["bend_radius_mm"])), "crane_printed", True)
    parts["ASRS_E22_Z_Cable_Chain"] = (folded_chain(chain_points(62,z_fork_top-10,p["cable_chain"]["z_centerline_length_mm"],p["cable_chain"]["bend_radius_mm"]),True,xc), "crane_printed", True)

    # 8. Demo Pallets & CONV_12 Pucks in 6 Rack Slots + 1 on I/O Station
    pal_y0 = rk["pallet_in_rack_y0_mm"]
    pal_yc = pal_y0 + p["pallet"]["depth_y_mm"] / 2.0
    puck_dz = p["pallet"]["height_z_mm"] - p["pallet"]["puck_pocket_depth_mm"]  # 11.0 mm

    demo_slots = [
        ("C1L1", rk["col_centers_x_mm"][0], levels[0]),
        ("C2L1", rk["col_centers_x_mm"][1], levels[0]),
        ("C3L1", rk["col_centers_x_mm"][2], levels[0]),
        ("C1L2", rk["col_centers_x_mm"][0], levels[1]),
        ("C3L2", rk["col_centers_x_mm"][2], levels[1]),
        ("C2L3", rk["col_centers_x_mm"][1], levels[2]),
    ]
    for tag, sx_c, sz_rest in demo_slots:
        dz = carry_dz if carry == tag else 0.0
        parts[f"Pallet_{tag}"] = (build_mini_pallet(sx_c, pal_y0, sz_rest + dz, p), "pallet", True)
        parts[f"Puck_{tag}"] = (build_conv12_puck(sx_c, pal_yc, sz_rest + puck_dz + dz), "puck", True)

    io_x = p["io_station"]["center_x_mm"]
    io_z = p["io_station"]["pallet_rest_z_mm"]
    dz = carry_dz if carry == "IO" else 0.0
    parts["Pallet_IO"] = (build_mini_pallet(io_x, pal_y0, io_z + dz, p), "pallet", True)
    parts["Puck_IO"] = (build_conv12_puck(io_x, pal_yc, io_z + puck_dz + dz), "puck", True)

    return parts


def check_print_bed_envelope(parts: Dict[str, Tuple[Part, str, bool]], p: dict) -> List[str]:
    """Verify every printable part fits inside <= 210 x 200 mm printer bed (best horizontal orientation)."""
    max_x = p["envelope_mm"]["print_bed_max_x"]
    max_y = p["envelope_mm"]["print_bed_max_y"]
    violations: List[str] = []
    for name, (solid, _cat, is_printed) in parts.items():
        if not is_printed:
            continue
        bb = solid.bounding_box()
        dims = sorted([bb.size.X, bb.size.Y, bb.size.Z])
        # Can be oriented on bed using any 2 of its 3 dims; check if smallest 2 dims fit (max_y, max_x)
        # or if natural XY footprint fits (max_x, max_y)
        xy_ok = (bb.size.X <= max_x + 0.1 and bb.size.Y <= max_y + 0.1) or (
            bb.size.Y <= max_x + 0.1 and bb.size.X <= max_y + 0.1
        )
        best2_ok = dims[0] <= max_y + 0.1 and dims[1] <= max_x + 0.1
        if not (xy_ok or best2_ok):
            violations.append(
                f"{name}: {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm exceeds {max_x}x{max_y} bed"
            )
    return violations


def main() -> None:
    p = load_params()
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)

    # Build nominal demo pose: Crane at Col 2 (X=140), Z_fork_top=150 (entering Level 2!), Y_fork=28 (half-extended)
    parts = build_rev_e_assembly(p, xc=140.0, z_fork_top=150.0, y_fork=22.0)

    violations = check_print_bed_envelope(parts, p)
    if violations:
        raise RuntimeError("Print bed violations:\n" + "\n".join(violations))

    manifest = {
        "revision": p["meta"]["revision"],
        "pose": {"xc": 140.0, "z_fork_top": 150.0, "y_fork": 22.0},
        "parts": [],
    }

    solids_for_asm: List[Part] = []
    for name, (solid, cat, is_printed) in parts.items():
        stl_path = STL_DIR / f"{name}.stl"
        if name in ("ASRS_E21_X_Cable_Chain", "ASRS_E22_Z_Cable_Chain"):
            cc = p["cable_chain"]
            if name.startswith("ASRS_E21"):
                export_solid = folded_chain(chain_points(52, 140.0, cc["x_centerline_length_mm"], cc["bend_radius_mm"]), fuse=True)
            else:
                export_solid = folded_chain(chain_points(62, 140.0, cc["z_centerline_length_mm"], cc["bend_radius_mm"]), True, 140.0, fuse=True)
            export_stl(export_solid, str(stl_path))
        else:
            export_stl(solid, str(stl_path))
        solids_for_asm.append(solid)
        bb = solid.bounding_box()
        manifest["parts"].append(
            {
                "name": name,
                "category": cat,
                "is_printed": is_printed,
                "stl": str(stl_path),
                "bbox_min": [round(bb.min.X, 3), round(bb.min.Y, 3), round(bb.min.Z, 3)],
                "bbox_max": [round(bb.max.X, 3), round(bb.max.Y, 3), round(bb.max.Z, 3)],
                "size": [round(bb.size.X, 3), round(bb.size.Y, 3), round(bb.size.Z, 3)],
            }
        )

    export_stl(chain_link(8), str(STL_DIR / "ASRS_E23_Chain_Sample_Link.stl"))

    # Export full Rev E assembly STEP
    asm_step = STEP_DIR / "ASRS_00_Full_Assembly_RevE.step"
    export_step(Compound(children=solids_for_asm), str(asm_step))

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"[Rev E CAD] Exported {len(parts)} parts (STL) + {asm_step.name} + manifest. All printed parts <= 210x200 mm.")


if __name__ == "__main__":
    main()
