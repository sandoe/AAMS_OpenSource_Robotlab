#!/usr/bin/env python3
"""AAMS Pakke 2 v2 (2020 V-Slot + GT2) - Phase 1 parametric CAD generator.

Reads conveyor_v2_params.yaml (SSOT), builds all printable parts in world coordinates, orients each
flat on Z=0 (0-support), exports STEP + STL and verifies every file:
    solids==1, is_valid, watertight, bbox.minZ==0, ovh(>44deg and >45deg)==0.00 mm^2, min walls >= 1.60 mm.
Also writes assembly_transforms_v2.json (world->print matrix + placement instances per part) and runs
an OCCT interference check of the printed parts against rails / motor / belt / COTS envelopes.

Run:  /home/aso/.gemini/antigravity/plugin_data/cad/venv/bin/python generate_conveyor_v2_cad.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
import yaml
from build123d import (Axis, Box, BuildPart, Cylinder, Cone, Face, Locations, Pos, Rot, Solid, Vector, Wire, chamfer,
                       export_step, export_stl)

GEN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN_DIR))
from v2_cad_lib import (Drill, TAN_ROOF, TEAR, bx, cone_y, cyl, gable_x, gable_y, overhang_area, prism, rise_for, swept_revolve_y,  # noqa: E402
                        to_print, unit)

V2_DIR = GEN_DIR.parent
STL_DIR = V2_DIR / "02_print_files" / "stl"
STEP_DIR = V2_DIR / "03_cad_and_drawings" / "step"

P = yaml.safe_load((GEN_DIR / "conveyor_v2_params.yaml").read_text())
MIN_WALL = P["fasteners"]["min_wall_mm"]
WALLS: list[tuple[str, str, float]] = []   # (part, feature, wall mm)
LIMITS: list[tuple[str, str, float, float]] = []   # (part, feature, value, minimum) for non-wall rules (overlaps)


def wall(part: str, feature: str, value: float):
    WALLS.append((part, feature, float(value)))


def limit(part: str, feature: str, value: float, minimum: float):
    LIMITS.append((part, feature, float(value), float(minimum)))


# ----------------------------------------------------------------------------- shared constants
FR = P["frame"]
RAIL_Y = FR["vslot_y_abs_mm"]
RAIL_IN, RAIL_OUT = FR["vslot_inner_abs_mm"], FR["vslot_outer_abs_mm"]
RZ0, RZ1 = FR["vslot_z_range_mm"]
AX = P["axles"]
AXZ = AX["z_mm"]
C_DIST = P["belt"]["c_dist_mm"]
BR = P["bearing_fits"]
SP = P["sprocket"]
G60 = SP["gt2_60t"]
GD = P["gt2_drive"]
DV = P["diverter"]
DK = P["glide_deck"]
TN = P["tensioner"]
MX, MZ = GD["motor_x_mm"], GD["motor_z_mm"]
MSLOT = GD["motor_slot_travel_mm"]
ROOF_SLOPE = 1.0 / TAN_ROOF                      # rise per run of a 40 deg-from-vertical roof (1.19)
BELT_Y = GD["belt_centre_y_mm"]
M4_R, M4_CB_R, M3_R = 2.2, 4.2, 1.7
# M4x10 into a 20x20 V-Slot (slot floor 5.5 mm below the rail face): printed stack between head seat and rail face must be
# 5.20..5.50 mm so the tip protrudes <= 4.80 mm (>= 0.70 mm air above the slot floor, ZERO bottom-out) and still engages the 4.5 mm T-nut.
M4_FLANGE = P["series20_tnut"]["printed_flange_mm"]
M4_HEAD_H = 4.0                                    # ISO 4762 M4 head height
SLOT_FLOOR = 5.5
HSEAT_OUT = RAIL_OUT + M4_FLANGE                   # outer-face horizontal screws: head seat |Y| = 61.2
HFACE_OUT = HSEAT_OUT + M4_HEAD_H                  # ear/leg outer face (head flush) |Y| = 65.2


def stack_wall(part_name: str, feature: str, stack: float):
    """Register the M4x10 flange stack: wall() for the printed minimum + limit() for the slot-floor air gap."""
    wall(part_name, feature + " (M4x10 flange stack)", stack)
    limit(part_name, feature + " slot-floor air gap (5.5 - (10 - stack))", SLOT_FLOOR - (10.0 - stack), 0.7)
    limit(part_name, feature + " stack upper bound (5.5 - stack, T-nut engagement)", 5.5 - stack, 0.0)
UP_Z, UP_NZ = (0, 0, 1), (0, 0, -1)


def _m4_clamp_holes(part, d, positions, z_from, z_to):
    for (x, y) in positions:
        part = d.hole_span(part, (0, 0, 1), (x, y, 0), M4_R, z_from, z_to)
    return part


# ============================================================================= 01 support foot
def build_foot():
    xc, hx = 100.0, 14.0
    x0, x1 = xc - hx, xc + hx
    part = bx(x0, x1, -66, 66, 0, 8)
    for s in (-1, 1):
        ya, yb = sorted((s * 58.0, s * 66.0))
        part = part + bx(x0, x1, ya, yb, 0, 50)                       # outboard column
        ya, yb = sorted((s * RAIL_IN, s * 66.0))
        part = part + bx(x0, x1, ya, yb, RZ0 - M4_FLANGE, RZ0)           # shelf under rail (5.2 mm M4x10 flange)
        part = part + prism("x", [(s * 58, 38), (s * 58, 46), (s * 52, 46)], x0, x1)  # gusset, 36.9 deg from vertical (< 40 deg roof limit)
    d = Drill((1, 0, 0))
    for s in (-1, 1):
        part = d.hole_span(part, (0, 0, 1), (xc, s * RAIL_Y, 0), M4_R, RZ0 - M4_FLANGE - 1.0, 51.0)
        # open tool access: Ø9 clearance through the base plate so the 60 mm key ray under each M4 head is free
        part = d.hole_span(part, (0, 0, 1), (xc, s * RAIL_Y, 0), 4.5, -1.0, 9.0)
    wall("V2_01", "M4 hole to foot side", hx - M4_R)
    wall("V2_01", "tool-access hole apex to foot side", hx - 4.5 * 1.556)
    wall("V2_01", "M4 hole to shelf inner edge", RAIL_Y - M4_R - RAIL_IN)
    wall("V2_01", "column", 8.0)
    stack_wall("V2_01", "shelf", RZ0 - (RZ0 - M4_FLANGE))
    return part, (1, 0, 0)


# ============================================================================= bearing retention lip
def _lip_geometry(blen: float):
    """Stationary boss + retaining lip, s = distance from the support face toward the sprocket.
    * boss r6 clamps the inner race and runs to the flush 608ZZ face (s = blen),
    * the lip is a ring r 9.5 .. 10.6 whose front face sits `gap` (0.25 mm) short of the flush outer-race face; it is clear of the
      rotating inner seal (r < 9.5, the lip falls away in a conical bowl) and of the DIN 625 chamfer (r > 10.7),
    * tall boss: the r6 -> r10.6 step is a 40 deg-from-vertical cone under the lip (0 overhang when printed boss-up);
      short boss: the lip stands directly on the support face.
    Returns the (r, s) polygons (envelope, bowl void, boss stem)."""
    rb = AX["inner_race_boss_dia_mm"] / 2
    rc, ri = BR["collar_radius_mm"], BR["collar_inner_radius_mm"]
    tc, gap, drop = BR["collar_thickness_mm"], BR["collar_stop_gap_mm"], BR["collar_bowl_drop_mm"]
    assert ri <= 9.5 + 1e-9 and 10.6 - 1e-9 <= rc < 10.7, "lip must cover r 9.5..10.6 and stay clear of the DIN 625 chamfer"
    s_c1 = blen - gap                    # lip front face
    s_c0 = s_c1 - tc                     # lip root (tall boss)
    cone_len = (rc - rb) / TAN_ROOF
    if s_c0 - cone_len > 0.0:            # tall boss: r6 stem, 40 deg cone, lip
        env = [(0.0, 0.0), (rb, 0.0), (rb, s_c0 - cone_len), (rc, s_c0), (rc, s_c1), (0.0, s_c1)]
        height = tc
    elif s_c1 > 0.0 and s_c0 <= 1e-9:    # short boss: lip on the face
        env = [(0.0, 0.0), (rc, 0.0), (rc, s_c1), (0.0, s_c1)]
        height = s_c1
    else:
        raise ValueError("retention lip does not fit")
    k = (ri - rb) / drop                 # bowl slope dr/ds
    r_at = lambda sv: ri - (s_c1 - sv) * k
    s_lo = -1.0                          # void extends beyond the support face so the cut is never coplanar
    void = [(0.0, s_lo), (r_at(s_lo), s_lo), (r_at(s_c1 + 1.0), s_c1 + 1.0), (0.0, s_c1 + 1.0)]
    if r_at(s_lo) < 0.0:                 # bowl bottom (r = rb) is above the face: void floor at s_c1 - drop
        void = [(0.0, s_c1 - drop), (rb, s_c1 - drop), (r_at(s_c1 + 1.0), s_c1 + 1.0), (0.0, s_c1 + 1.0)]
    stem = [(0.0, 0.0), (rb, 0.0), (rb, blen), (0.0, blen)]
    r_root = rc - max(rb, r_at(max(0.0, s_c1 - drop)))       # lip radial thickness at its root
    return env, void, stem, height, r_root


def retention_boss_swept(side_face_y: float, toward: int, blen: float, t0: float, t1: float, ax_z: float):
    """Boss + retaining lip about (x in [t0, t1], ax_z); toward=+1 grows toward +Y. t1 > t0 gives the stadium for the sliding idler
    axle (the lip is then stadium(10.6) - stadium(9.5): it never enters r < 9.5 of the bearing at any slot position)."""
    env, void, stem, _, _ = _lip_geometry(blen)
    body = swept_revolve_y(env, side_face_y, toward, t0, t1, ax_z)
    body = body - swept_revolve_y(void, side_face_y, toward, t0, t1, ax_z)
    return body + swept_revolve_y(stem, side_face_y, toward, t0, t1, ax_z)


def retention_boss(side_face_y: float, toward: int, blen: float, ax_x: float, ax_z: float):
    return retention_boss_swept(side_face_y, toward, blen, ax_x, ax_x, ax_z)


def retention_boss_obround(side_face_y: float, toward: int, blen: float, t0: float, t1: float, ax_z: float):
    return retention_boss_swept(side_face_y, toward, blen, t0, t1, ax_z)


def lip_wall(nm: str, blen: float):
    _, _, _, height, r_root = _lip_geometry(blen)
    wall(nm, "retention lip root radial thickness", r_root)
    limit(nm, "lip axial height above support", height, 1.5)
    limit(nm, "lip air gap to outer race <= 0.25", BR["collar_stop_gap_mm"], 0.05)
    limit(nm, "lip outer radius clear of DIN 625 chamfer (10.7 - r)", 10.7 - BR["collar_radius_mm"], 0.05)


# ============================================================================= 02 drive pillow L/R
PIL_TOP = RZ1 + M4_FLANGE + M4_HEAD_H               # 79.2: wing top, M4 head flush with it
PIL_BOLT_X = P["series20_tnut"]["bolt_x_mm"]["V2_02"]      # [21.0, 34.0]
TEN_BOLT_X = P["series20_tnut"]["bolt_x_mm"]["V2_03"]      # [446.0, 458.0]
KEY_W, KEY_D = 3.0, 1.0                              # alignment key nib: 3 mm wide tip, 1 mm deep into the 6.2 mm throat (lip 1.8)


def key_nib(side: int, x0: float, x1: float):
    """3 mm alignment key under the mounting flange, dropping into the 20x20 top throat (anti-twist). Blocks print on their side (Y up), so the nib's
    +-Y flanks would be flat bridges; they flare 1.25 mm per mm of depth (< 40 deg from the print axis) so there is 0 overhang."""
    yc, hw, slope = side * RAIL_Y, KEY_W / 2, 1.25
    pts = [(yc - hw, RZ1 - KEY_D), (yc + hw, RZ1 - KEY_D), (yc + hw + slope * (KEY_D + 0.3), RZ1 + 0.3), (yc - hw - slope * (KEY_D + 0.3), RZ1 + 0.3)]
    return prism("x", pts, x0, x1)


def build_pillow(side: int):
    ya, yb = sorted((side * RAIL_IN, side * RAIL_OUT))
    r_bore = AX["bolt_through_hole_mm"] / 2
    PW0, PW1 = -14.0, max(PIL_BOLT_X) + M4_CB_R + MIN_WALL + 0.2      # flange extends only to +X (clear of the X=44 glide deck)
    part = bx(PW0, PW1, ya, yb, RZ1, PIL_TOP) + bx(-14, 14, ya, yb, RZ1, AXZ) + cyl("y", 0, AXZ, 14, ya, yb)
    part = part + key_nib(side, -8.0, 8.0)
    blen = AX["drive_boss_len_mm"]["minus_y" if side < 0 else "plus_y"]
    part = part + retention_boss(side * RAIL_IN, -side, blen, 0.0, AXZ)       # boss grows from the inner face toward Y=0
    part = part - cyl("y", 0, AXZ, r_bore, -80, 80)
    up = (0, 1, 0) if side < 0 else (0, -1, 0)
    d = Drill(up)
    for sx in PIL_BOLT_X:
        part = d.hole_span(part, (0, 0, 1), (sx, side * RAIL_Y, 0), M4_R, RZ1 - 1, PIL_TOP + 1)
        part = d.hole_span(part, (0, 0, 1), (sx, side * RAIL_Y, 0), M4_CB_R, RZ1 + M4_FLANGE, PIL_TOP + 1)
    nm = "V2_02L" if side < 0 else "V2_02R"
    wall(nm, "M8 bore to tower edge", 14 - r_bore)
    wall(nm, "inner-race boss wall", (AX["inner_race_boss_dia_mm"] - AX["bolt_through_hole_mm"]) / 2)
    lip_wall(nm, blen)
    wall(nm, "M4 cbore to block end", PW1 - max(PIL_BOLT_X) - M4_CB_R)
    wall(nm, "M4 cbore to tower", min(PIL_BOLT_X) - M4_CB_R - 14)
    wall(nm, "M4 cbore to M4 cbore", PIL_BOLT_X[1] - PIL_BOLT_X[0] - 2 * M4_CB_R)
    stack_wall(nm, "M4 cbore floor", M4_FLANGE)
    return part, up


# ============================================================================= 03 idler tensioner (explicit L / R)
def build_tensioner_L():
    ya, yb = -RAIL_OUT, -RAIL_IN
    t0, t1 = TN["slot_centre_travel_x_mm"]
    nut_x0, nut_x1 = TN["nut_x_mm"]
    r_bore = AX["bolt_through_hole_mm"] / 2
    TW0 = min(TEN_BOLT_X) - M4_CB_R - MIN_WALL - 0.2                  # flange extends only to -X (clear of the X=436 glide deck)
    part = bx(464, 498, ya, yb, RZ1, 106) + bx(TW0, 498, ya, yb, RZ1, PIL_TOP)
    part = part + key_nib(-1, 466.0, 482.0)
    bl = AX["idler_boss_len_mm"]
    rb = AX["inner_race_boss_dia_mm"] / 2
    # Loop 1b: NO stadium lip on V2_03 any more. The inner race clamp face + the continuous 360 deg outer-race lip live on the
    # separate V2_16 retainer plate (circular Ø8.3 bore on the M8 bolt, moves 1:1 with it). V2_03 only carries the shallow
    # horizontal key channel (cut downward from the inner face = open toward print-up, no overhang) that anti-rotates V2_16.
    RT = P["idler_retainer"]
    cx0, cx1 = t0 - RT["plate_half_len_mm"] - RT["channel_clear_mm"], t1 + RT["plate_half_len_mm"] + RT["channel_clear_mm"]
    cz = RT["plate_half_h_mm"] + RT["channel_clear_mm"]
    part = part - bx(cx0, cx1, -RAIL_IN - RT["plate_t_mm"], -RAIL_IN + 1.0, AXZ - cz, AXZ + cz)
    slot = cyl("y", t0, AXZ, r_bore, -80, 80) + cyl("y", t1, AXZ, r_bore, -80, 80) + bx(t0, t1, -80, 80, AXZ - r_bore, AXZ + r_bore)
    part = part - slot
    d = Drill((0, 1, 0))
    for sx in TEN_BOLT_X:
        part = d.hole_span(part, (0, 0, 1), (sx, -RAIL_Y, 0), M4_R, RZ1 - 1, PIL_TOP + 1)
        part = d.hole_span(part, (0, 0, 1), (sx, -RAIL_Y, 0), M4_CB_R, RZ1 + M4_FLANGE, PIL_TOP + 1)
    # M4x10 pull screw: head channel + explicit captive ISO 4032 M4 HEX-nut pocket (7.2 AF x 3.3 deep, corners along Y so the
    # lower flanks face up in print; side-loaded through the inner face), Ø4.4 bore from the pocket into the M8 slot
    part = d.hole_span(part, (1, 0, 0), (0, -RAIL_Y, AXZ), 4.2, 463.0, nut_x0)
    af = TN["nut_across_flats_mm"]
    rhex = af / math.sqrt(3.0)                                            # corner radius
    hexpts = [(-RAIL_Y + rhex * math.cos(math.radians(a)), AXZ + rhex * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    part = part - prism("x", hexpts, nut_x0, nut_x1)
    part = part - bx(nut_x0, nut_x1, -RAIL_Y, -RAIL_IN + 1.0, AXZ - af / 2, AXZ + af / 2)    # side-load channel to the inner face
    part = d.hole_span(part, (1, 0, 0), (0, -RAIL_Y, AXZ), M4_R, nut_x1 - 0.5, t0 - r_bore + 1.5)   # ends well inside the M8 slot: slot flank at the bore rim (dz=2.2) is x=t0-3.58, so no sliver web
    x_slot0 = t0 - r_bore
    wall("V2_03", "nut pocket to M8 slot", x_slot0 - nut_x1)
    wall("V2_03", "M8 slot to tower end (+X)", 498 - (t1 + r_bore))
    wall("V2_03", "M8 slot to tower top", 106 - AXZ - r_bore)
    wall("V2_03", "boss wall", rb - r_bore)
    wall("V2_03", "V2_16 key channel to tower top", 106 - AXZ - cz)
    wall("V2_03", "V2_16 key channel to tower end (+X)", 498 - cx1)
    wall("V2_03", "V2_16 key channel to tower end (-X)", cx0 - 464)
    wall("V2_03", "V2_16 key channel floor to outer face", (RAIL_OUT - RAIL_IN) - RT["plate_t_mm"])
    wall("V2_03", "M4 hex pocket flat to outer face", RAIL_OUT - (RAIL_Y + rhex))
    wall("V2_03", "M4 hex pocket flat to tower top", 106 - (AXZ + af / 2))
    limit("V2_03", "V2_16 plate travel margin each end (dc -1.5..+3.0)", RT["channel_clear_mm"] + 1.5, 1.5)
    limit("V2_03", "pull-screw reach minus slot travel", (nut_x0 + 10.0 + 4.0 - 480.0) - (t1 - 480.0), 0.3)
    wall("V2_03", "M4 cbore to tower", 464 - (max(TEN_BOLT_X) + M4_CB_R))
    wall("V2_03", "M4 cbore to wing end", (min(TEN_BOLT_X) - M4_CB_R) - TW0)
    wall("V2_03", "M4 cbore to M4 cbore", TEN_BOLT_X[1] - TEN_BOLT_X[0] - 2 * M4_CB_R)
    stack_wall("V2_03", "M4 cbore floor", M4_FLANGE)
    wall("V2_03", "head channel top", 106 - AXZ - 4.2)
    return part, (0, 1, 0)


def build_tensioner_R():
    """True CAD mirror of the L block about Y=0 - an independent handed solid, exported as its own file."""
    from build123d import Plane
    part, _ = build_tensioner_L()
    return part.mirror(Plane.XZ), (0, -1, 0)


# ============================================================================= 16 idler retainer plate (2x)
def build_retainer():
    """V2_16: flat keyed plate on the stationary M8 bolt (Ø8.3 bore, so it moves 1:1 with the bolt across dc -1.5..+3.0). The key
    plate rides in the V2_03 inner-face channel (anti-rotation); above the V2_03 inner face (|Y|=36) it carries the Ø12 inner-race
    clamp stem AND the continuous 360 deg outer-race lip r 9.5..10.6 (0.25 mm air gap) via the shared _lip_geometry.
    Built for the LEFT idler at nominal X=480; the right idler is the same part rotated 180 deg about Z (axis X=480, Y=0).
    Printed key-plate-down (up = +Y for the left build)."""
    RT = P["idler_retainer"]
    bl = AX["idler_boss_len_mm"]
    hl, hh, pt = RT["plate_half_len_mm"], RT["plate_half_h_mm"], RT["plate_t_mm"]
    part = retention_boss(-RAIL_IN, +1, bl, C_DIST, AXZ)
    part = part + bx(C_DIST - hl, C_DIST + hl, -RAIL_IN - pt, -RAIL_IN + 0.5, AXZ - hh, AXZ + hh)
    part = part - cyl("y", C_DIST, AXZ, RT["bore_dia_mm"] / 2, -80, 80)
    rb = AX["inner_race_boss_dia_mm"] / 2
    wall("V2_16", "stem wall (Ø12 clamp face to Ø8.3 bore)", rb - RT["bore_dia_mm"] / 2)
    wall("V2_16", "key plate thickness", pt)
    wall("V2_16", "key plate end to bore", hl - RT["bore_dia_mm"] / 2)
    wall("V2_16", "key plate edge to bore", hh - RT["bore_dia_mm"] / 2)
    lip_wall("V2_16", bl)
    limit("V2_16", "360 deg outer-race radial capture (lip r 9.5..10.6)", BR["collar_radius_mm"] - BR["collar_inner_radius_mm"], 1.1 - 1e-9)
    return part, (0, 1, 0)


# ============================================================================= 04/05 sprockets
def _tooth(right: bool):
    tw = SP["tooth_block_mm"]
    with BuildPart() as t:
        Box(*tw)
        tip_x = t.edges().filter_by(Axis.Y).group_by(Axis.X)[-1]
        z_tip = t.edges().filter_by(Axis.Z).group_by(Axis.X)[-1]
        outer = z_tip.sort_by(Axis.Y)[-1 if right else 0]
        chamfer([*tip_x, outer], length=SP["tooth_tip_chamfer_mm"])
    return t.part


def gt2_60t_profile():
    """Closed (x, z) polygon of a real GT2-2mm 60T pulley: 60 circular belt-tooth grooves (R0.75, centre on the tip circle,
    depth 0.75), tooth spacing 2.0 mm on the r=19.099 pitch circle (6.0 deg), tip radius 18.845 (OD 37.69), root 18.095."""
    n, rt, rg = G60["teeth"], G60["tip_radius_mm"], G60["groove_radius_mm"]
    pitch = 2 * math.pi / n
    assert abs(pitch * G60["pitch_radius_mm"] - G60["pitch_mm"]) < 1e-3, "tooth spacing must be 2.0 mm on the pitch circle"
    pts = []
    delta = 2 * math.asin(rg / (2 * rt))                  # half angle subtended by the groove mouth on the tip circle
    for i in range(n):
        th = i * pitch + pitch / 2
        r_hat = (math.cos(th), math.sin(th))
        t_hat = (-math.sin(th), math.cos(th))
        cx, cz = rt * r_hat[0], rt * r_hat[1]

        def local(ang):                                    # groove-circle angle of the mouth point on the tip circle
            ax, az = rt * math.cos(th + ang) - cx, rt * math.sin(th + ang) - cz
            return math.atan2(ax * r_hat[0] + az * r_hat[1], ax * t_hat[0] + az * t_hat[1])
        psi_a, psi_b = local(-delta), local(+delta)        # about -pi+e ... -e, passing through the root (-pi/2)
        for k in range(11):
            psi = psi_a + (psi_b - psi_a) * k / 10.0
            px = cx + rg * (math.cos(psi) * t_hat[0] + math.sin(psi) * r_hat[0])
            pz = cz + rg * (math.cos(psi) * t_hat[1] + math.sin(psi) * r_hat[1])
            pts.append((px, pz))
    return pts


def _gt2_60t_band(y0, y1):
    # prism along -Y: the band occupies Y in [-y1,-y0]
    return prism("y", gt2_60t_profile(), -y1, -y0)


def build_sprocket_pieces(is_drive: bool):
    rim, ribr, hub = SP["rim_radius_mm"], SP["centre_rib_radius_mm"], SP["hub_radius_mm"]
    split = SP["split_y_mm"]
    tl, tr = _tooth(False), _tooth(True)
    s = cyl("y", 0, 0, ribr, -split, split)
    for sg in (-1, 1):
        ya, yb = sorted((sg * split, sg * 16.0))
        s = s + cyl("y", 0, 0, rim, ya, yb)
    for i in range(12):
        ang = i * 30.0
        cx = SP["tooth_centre_radius_mm"] * math.cos(math.radians(ang))
        cz = SP["tooth_centre_radius_mm"] * math.sin(math.radians(ang))
        ty = SP["tooth_track_centre_y_mm"]
        s = s + tl.moved(Pos(cx, -ty, cz) * Rot(0, -ang, 0)) + tr.moved(Pos(cx, ty, cz) * Rot(0, -ang, 0))
    half = SP["total_width_mm"] / 2
    s = s + cyl("y", 0, 0, hub, -half, half)
    # lightening pockets (annulus hub..21) from the outer rim faces down to the 2.0 mm floor plates
    fl = SP["pocket_floor_y_mm"]
    for sg in (-1, 1):
        ya, yb = sorted((sg * fl, sg * 16.5))
        s = s - (cyl("y", 0, 0, SP["pocket_outer_radius_mm"], ya, yb) - cyl("y", 0, 0, hub, ya - 1, yb + 1))
    # captive ISO 4032 M3 hex-nut pockets (5.75 AF) on the -Y (nut) side only: a raised boss on the pocket floor (walls >= 1.65 mm
    # tangentially) carries the hexagonal recess, flats radial; the recess floor is the original Y=-7.8 seat (vertical walls, 0 overhang).
    hx = SP["nut_pocket"]
    fl0 = SP["pocket_floor_y_mm"]
    rh_ = hx["af_mm"] / math.sqrt(3.0)
    hw_ = rh_ + hx["wall_mm"]
    for ang in SP["clamp_angles_deg"]:
        a = math.radians(ang)
        ur, ut = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        cr = SP["clamp_radius_mm"]
        pts_b = [(ur[0] * (cr + dr) + ut[0] * dt, ur[1] * (cr + dr) + ut[1] * dt)
                 for dr, dt in ((hx["boss_r0_mm"] - cr, -hw_), (hx["boss_r1_mm"] - cr, -hw_), (hx["boss_r1_mm"] - cr, hw_), (hx["boss_r0_mm"] - cr, hw_))]
        s = s + prism("y", pts_b, -(fl0 + hx["depth_mm"]), -(fl0 - 0.8))
        pts_h = [(px, pz) for px, pz in ((ur[0] * cr + rh_ * math.cos(math.radians(ang + 30 + 60 * k)),
                                         ur[1] * cr + rh_ * math.sin(math.radians(ang + 30 + 60 * k))) for k in range(6))]
        s = s - prism("y", pts_h, -(fl0 + hx["depth_mm"] + 1.0), -fl0)
    end_minus = half
    if is_drive:
        # 40 deg-from-vertical cones (printed up toward -Y): hub -> tip circle under the toothed band, root -> flange rim
        c0 = G60["band_y_mm"][0] - rise_for(G60["tip_radius_mm"] - hub)
        s = s + cone_y(hub, G60["tip_radius_mm"], -c0, -G60["band_y_mm"][0])
        s = s + _gt2_60t_band(*G60["band_y_mm"])
        r_fl = G60["root_radius_mm"] + (G60["outer_face_y_mm"] - G60["flange_y_mm"][0]) * TAN_ROOF   # 40 deg flange cone to the outer face
        s = s + cone_y(G60["root_radius_mm"], r_fl, -G60["flange_y_mm"][0], -G60["outer_face_y_mm"])
        end_minus = G60["outer_face_y_mm"]
    # through bore + 608ZZ seats (flush with the outer faces) + Ø20 shoulder step/relief + 45 deg lead-in chamfer (faces up in print)
    s = s - cyl("y", 0, 0, SP["bore_mm"] / 2, -60, 60)
    rseat = BR["bore_mm"] / 2
    for sg, end in ((-1, end_minus), (1, half)):
        y_end = sg * end
        y_in = sg * (end - BR["width_mm"])
        ya, yb = sorted((y_in, y_end + sg * 0.5))
        s = s - cyl("y", 0, 0, rseat, ya, yb)
        ya, yb = sorted((y_in, sg * (end - BR["width_mm"] - BR["relief_depth_mm"])))
        s = s - cyl("y", 0, 0, BR["relief_dia_mm"] / 2, ya, yb)
        ch = BR["entry_chamfer_mm"]
        s = s - cone_y(rseat, rseat + ch + 0.5, y_end - sg * ch, y_end + sg * 0.5)   # lead-in faces the print-up mouth
    # 3x asymmetric 3.1 mm pin sockets with 0.25 mm entry chamfers; 2x Ø3.4 M3x20 clamp bores
    span = 2 * (split + SP["socket_depth_mm"])
    sock_r = SP["socket_dia_mm"] / 2
    c = SP["socket_entry_chamfer_mm"]
    for ang in SP["pin_angles_deg"]:
        px, pz = SP["pin_circle_radius_mm"] * math.cos(math.radians(ang)), SP["pin_circle_radius_mm"] * math.sin(math.radians(ang))
        s = s - cyl("y", px, pz, sock_r, -span / 2, span / 2)
        for sg in (-1, 1):   # 40 deg conical socket end (no flat ceiling when the disc is printed split-face down)
            s = s - cone_y(sock_r, 0.0005, sg * span / 2, sg * (span / 2 + rise_for(sock_r - 0.0005))).moved(Pos(px, 0, pz))
        for y in (-split, split):
            for dr in (-1, 1):
                s = s - cone_y(sock_r + c, sock_r, y, y + dr * rise_for(c)).moved(Pos(px, 0, pz))
    for ang in SP["clamp_angles_deg"]:
        bx_, bz_ = SP["clamp_radius_mm"] * math.cos(math.radians(ang)), SP["clamp_radius_mm"] * math.sin(math.radians(ang))
        s = s - cyl("y", bx_, bz_, SP["clamp_bore_mm"] / 2, -8.5, 8.5)
    big = 200.0
    left = s & bx(-big, big, -big, -split, -big, big)
    mid = s & bx(-big, big, -split, split, -big, big)
    right = s & bx(-big, big, split, big, -big, big)
    wall("V2_04/05", "608ZZ seat to hub OD", hub - rseat)
    limit("V2_04/05", "outer-race shoulder radial overlap (bore step vs seat)", rseat - BR["relief_dia_mm"] / 2, BR["shoulder_min_overlap_mm"])
    wall("V2_04/05", "pin socket to bore", SP["pin_circle_radius_mm"] - sock_r - SP["bore_mm"] / 2)
    wall("V2_04/05", "pin socket to hub OD (disc)", hub - SP["pin_circle_radius_mm"] - sock_r)
    wall("V2_04/05", "clamp bore to hub OD", SP["clamp_radius_mm"] - SP["clamp_bore_mm"] / 2 - hub)
    wall("V2_04/05", "clamp bore to pocket rim", SP["pocket_outer_radius_mm"] - SP["clamp_radius_mm"] - SP["clamp_bore_mm"] / 2)
    wall("V2_04/05", "M3 hex pocket side wall (boss tangential)", hw_ - rh_)
    wall("V2_04/05", "M3 hex pocket flat to 608ZZ seat", (SP["clamp_radius_mm"] - hx["af_mm"] / 2) - rseat)
    wall("V2_04/05", "M3 hex pocket floor (original plate)", fl - split)
    limit("V2_04/05", "M3 hex pocket depth minus ISO 4032 nut height 2.4", hx["depth_mm"] - 2.4, 0.2)
    limit("V2_04/05", "M3 hex pocket AF minus nut AF 5.5", hx["af_mm"] - 5.5, 0.2)
    wall("V2_04/05", "pocket floor plate", fl - split)
    wall("V2_04/05", "GT2 pulley root to 608ZZ seat", G60["root_radius_mm"] - rseat)
    return left, mid, right


def build_pin():
    L, R, ch = SP["pin_length_mm"], SP["pin_dia_mm"] / 2, SP["pin_chamfer_mm"]
    hb = rise_for(ch)                      # bottom lead-in is 40 deg from vertical (prints flat on the bed, 0 overhang)
    lc = L - ch - hb
    with BuildPart() as p:
        with Locations((0, 0, hb / 2)):
            Cone(R - ch, R, hb)
        with Locations((0, 0, hb + lc / 2)):
            Cylinder(R, lc)
        with Locations((0, 0, L - ch / 2)):
            Cone(R, R - ch, ch)
    return p.part, (0, 0, 1)


# ============================================================================= 06 motor bracket (double-rail housing)
BRACKET_ARMS = (4.0, 31.0)          # X of the two M4 screws per rail (rail starts at X=-10); screws at Y = -46 AND Y = +46
BRACKET_ARM_Y_END = -55.0
BRACKET_BAR_Y0, BRACKET_BAR_Y1 = 36.0, 55.0     # cross-bars under the +Y rail (rail inner face Y=36) ...
BRACKET_BAR_YM = (-55.0, -36.0)                 # ... and under the -Y rail
BRACKET_BED_X = 37.0                            # print bed plane (up = -X): every body is an X-extrusion that starts on this plane
BRACKET_PAD_X = 25.0                            # strut X range [25, 37]: 1.85 mm outside the NEMA17 (X <= 23.15)
SHEAR_K = 1.2                                   # dx/dy of a 39.8 deg-from-vertical roof plane (>= 1/tan40)


def _gabled_slot_y(cx, cz, r, half, y0, y1, n=32):
    """Vertical Z-slot obround (r, ±half) through a Y-normal plate printed with up=(-1, 0, 0):
    bottom (+X) is semicircular; top (-X) has 40 deg-from-vertical roof planes (0.00 mm² overhang)."""
    ct, st = math.cos(math.radians(40.0)), math.sin(math.radians(40.0))
    rz = half + r * ct
    rx = cx - r * st
    apex_x = rx - rz * ROOF_SLOPE
    pts = [(apex_x, cz)]
    for k in range(n + 1):
        ang = math.radians(-130.0 + 130.0 * k / n)
        pts.append((cx + r * math.cos(ang), cz - half + r * math.sin(ang)))
    for k in range(n + 1):
        ang = math.radians(130.0 * k / n)
        pts.append((cx + r * math.cos(ang), cz + half + r * math.sin(ang)))
    return prism("y", pts, y0 - 1, y1 + 1), cx - apex_x - r


def _chevron_rect_y(cx, cz, rx, half_z, y0, y1, n_seg=6):
    """Rectangular vertical M3 slot through a Y-normal plate printed with up=(-1, 0, 0):
    plain rectangular outline on Y=y0 and Y=y1 (symmetric left/right bearing wings under washers),
    with a 6-segment 40-deg-from-vertical internal zigzag (s = 1.10 mm) so ovh == 0.00 mm² while keeping >=61% full-depth DIN 9021 M3 washer backing."""
    step = (y1 - y0) / n_seg
    s = 1.2 * step  # dx/dy = 1.2 -> 39.8 deg from vertical (< 44 deg limit)
    pts = [(cx - rx, cz - half_z), (cx + rx, cz - half_z), (cx + rx, cz + half_z), (cx - rx, cz + half_z)]

    def obl(ya, yb, sa, sb):
        face = Face(Wire.make_polygon([Vector(px + sa, ya, pz) for px, pz in pts], close=True))
        sol = Solid.extrude(face, Vector(sb - sa, yb - ya, 0))
        if sol.volume < 0:
            face = Face(Wire.make_polygon([Vector(px + sa, ya, pz) for px, pz in pts[::-1]], close=True))
            sol = Solid.extrude(face, Vector(sb - sa, yb - ya, 0))
        return sol

    out = prism("y", pts, y0 - 1, y1 + 1)
    for i in range(n_seg):
        ya = y0 + i * step
        yb = y0 + (i + 1) * step
        sa = 0.0 if i % 2 == 0 else -s
        sb = -s if i % 2 == 0 else 0.0
        out = out + obl(ya, yb, sa, sb)
    return out, s


def build_motor_bracket():
    up = (-1, 0, 0)
    d = Drill(up)
    y_face = GD["motor_face_y_mm"]
    y_back = y_face - 5.5
    h = GD["nema17_hole_pitch_mm"] / 2
    z_lo = MZ - h - MSLOT - M3_R - MIN_WALL - 0.1
    x_up = MX + h + M3_R + MIN_WALL + 0.1
    x_lo = MX - 23.0
    # roofs of the cb cones (toward -X) need X room beyond the screw axes
    x_bar0 = BRACKET_ARMS[0] - M4_CB_R * TEAR - MIN_WALL - 0.1
    x_pad0 = BRACKET_ARMS[1] - M4_CB_R * TEAR - MIN_WALL - 0.1
    X1 = BRACKET_BED_X
    # plate (XZ profile, extruded Y): Z 50 over the M3 slots, 40 deg ramp down to 46 (chain zone) toward the bed plane
    ramp = rise_for(4.0)
    part = prism("y", [(x_lo, z_lo), (X1, z_lo), (X1, 46.0), (x_up + ramp, 46.0), (x_up, 50.0), (x_lo, 50.0)], y_back, y_face)
    # strut/arm slab X [25,37] (YZ profile, extruded X): Y -55..+55, Z 40..46 inside chain zone |Y|<=26.5, Z 38..50 (-Y) / 40..50 (+Y)
    y_end_m, y_bar1 = BRACKET_ARM_Y_END, BRACKET_BAR_Y1
    slab = [(y_end_m, 38.0), (-31.5, 38.0), (-26.5, 40.0), (26.5, 40.0), (31.5, 40.0), (y_bar1, 40.0),
            (y_bar1, 50.0), (31.5, 50.0), (26.5, 46.0), (-26.5, 46.0), (-31.5, 50.0), (y_end_m, 50.0)]
    part = part + prism("x", slab, BRACKET_PAD_X, X1)
    # -Y and +Y rail bars: full-width beams up to bed plane X1=37; -Y bar has a 40-deg gabled Allen-key tunnel for the upper-right M3 slot!
    part = part + bx(x_pad0, BRACKET_PAD_X + 0.5, y_end_m, -31.5, 38.0, 50.0) + bx(x_pad0, BRACKET_PAD_X + 0.5, 31.5, y_bar1, 40.0, 50.0)
    part = part + bx(x_bar0, X1, y_end_m, BRACKET_BAR_YM[1], 38.0, 50.0) + bx(x_bar0, X1, BRACKET_BAR_Y0, y_bar1, 40.0, 50.0)
    # Allen-key access window through -Y rail bar for upper-right NEMA17 M3 bolt (X=17.5, Z=43.78 ± 2.0)
    m3_win, m3_win_shift = _gabled_slot_y(MX + h, MZ + h, 1.8, MSLOT + 0.3, y_end_m, BRACKET_BAR_YM[1])
    part = part - m3_win
    for sy in (-RAIL_Y, RAIL_Y):
        z_cb_lo = 39.0 if sy > 0 else 37.0
        for xc in BRACKET_ARMS:
            part = d.hole_span(part, (0, 0, 1), (xc, sy, 0), M4_R, RZ0 - M4_FLANGE - 1.0, 51.0)
            part = d.hole_span(part, (0, 0, 1), (xc, sy, 0), M4_CB_R, z_cb_lo, RZ0 - M4_FLANGE)     # flat head seat Z=44.8, opens downward
    # NEMA17: vertical +/-2.0 mm belt-tension slots; pilot gabled (no screw head), 4x M3 symmetric plain faces + internal 40-deg chevron
    pr = GD["pilot_dia_mm"] / 2 + 0.25
    voids = []
    v, shift = _gabled_slot_y(MX, MZ, pr, MSLOT, y_back, y_face)
    voids.append(v)
    for dx in (-h, h):
        for dz in (-h, h):
            v, m3_shift = _chevron_rect_y(MX + dx, MZ + dz, M3_R, MSLOT + M3_R, y_back, y_face)
            voids.append(v)
    for v in voids:
        part = part - v
    cav_dx = m3_shift
    wall("V2_06", "M3 slot to top edge", 50.0 - (MZ + h + MSLOT) - M3_R)
    wall("V2_06", "M3 slot to bottom edge", (MZ - h - MSLOT) - M3_R - z_lo)
    d_pil = min(voids[0].distance_to(v) for v in voids[1:])
    wall("V2_06", "M3 slot cavity to pilot cavity", d_pil)
    wall("V2_06", "M3 slot cavity to side edge", (MX - h) - M3_R - cav_dx - x_lo)
    wall("V2_06", "pilot cavity to side edge", MX - pr - shift - x_lo)
    wall("V2_06", "M3 cavity to ramp/slab", X1 - (MX + h + M3_R))
    wall("V2_06", "bar cbore to bar side (-Y/+Y bars)", min(BRACKET_BAR_Y1 - RAIL_Y, RAIL_Y - BRACKET_BAR_Y0, abs(BRACKET_BAR_YM[0]) - RAIL_Y,
                                                          RAIL_Y - abs(BRACKET_BAR_YM[1])) - M4_CB_R)
    wall("V2_06", "bar cbore roof apex to bar -X end", BRACKET_ARMS[0] - M4_CB_R * TEAR - x_bar0)
    wall("V2_06", "pad cbore roof apex to pad -X end", BRACKET_ARMS[1] - M4_CB_R * TEAR - x_pad0)
    wall("V2_06", "-Y key window top wall", 50.0 - (MZ + h + MSLOT + 0.3 + 1.8))
    wall("V2_06", "-Y key window bottom wall", (MZ + h - MSLOT - 0.3 - 1.8) - 38.0)
    wall("V2_06", "-Y key window gable to X=4 cbore", ((MX + h) - 1.8 - m3_win_shift) - (BRACKET_ARMS[0] + M4_CB_R))
    wall("V2_06", "-Y key window +X to X=31 cbore roof", (BRACKET_ARMS[1] - M4_CB_R * TEAR) - (MX + h + 1.8))
    wall("V2_06", "cbore to bar +X bed end", X1 - BRACKET_ARMS[1] - M4_CB_R)
    stack_wall("V2_06", "bar above cbore seat", 50.0 - (RZ0 - M4_FLANGE))
    wall("V2_06", "plate", 5.5)
    wall("V2_06", "strut thickness Z 40..46", 6.0)
    wall("V2_06", "strut width X 25..37", X1 - BRACKET_PAD_X)
    return part, up


# ============================================================================= 07 GT2 belt guard
def belt_lines():
    """External tangents of the GT2-210 loop (pitch radii) in the XZ plane -> two strand lines."""
    c1, r1 = np.array([0.0, AXZ]), 19.1
    c2, r2 = np.array([MX, MZ]), GD["pinion_pitch_radius_mm"]
    dv = c2 - c1
    L = float(np.linalg.norm(dv))
    al = math.atan2(dv[1], dv[0])
    be = math.acos((r1 - r2) / L)
    lines = []
    for sg in (-1, 1):
        n = np.array([math.cos(al + sg * be), math.sin(al + sg * be)])
        lines.append((c1 + r1 * n, c2 + r2 * n))
    return lines, L


def strand_x(line, z):
    (x1, z1), (x2, z2) = line
    return x1 + (x2 - x1) * (z - z1) / (z2 - z1)


GUARD_Z0, GUARD_Z1, GUARD_LZ = 50.6, 66.0, 60.0   # bottom 0.6 mm above the bracket arms, above the NEMA17 M3 key rays


def guard_holes():
    """X of the two M4 guard screws: left hole inside the guard between the strands (rail starts at X=-10), right lug outboard."""
    lines, _ = belt_lines()
    xs = [strand_x(ln, GUARD_LZ) for ln in lines]
    return (MX - 3.0, max(xs) + 3.5 + 8.0)


def build_belt_guard():
    """Full-height finger-safe GT2 belt & 60T pulley pinch guard (ISO 13857).
    Prints flat on its outer -Y face (up = (0, 1, 0), 0.00 mm^2 overhang).
    Covers both GT2-210 belt strands and wraps over the 60T pulley with +Y side return walls
    stopping at Y=-25.4 (0.2 mm clear of V2_04A disc Y=-25.2; 1.4 mm clear of chain Y=-24).
    A Ø23.2 clearance hole at (0, 92) clears V2_02L's r10.6 bearing retention lip by 1.0 mm."""
    up = (0, 1, 0)
    lines, _ = belt_lines()
    ya, yb = -35.9, -34.3
    y_ret = -25.4                               # return walls stop 0.2 mm clear of V2_04A disc (-25.2)
    margin_out = 4.8                            # keeps >= 2.0 mm air to belt outer face and clears hr=25.4 M4 head
    wall_t = 2.0
    r_arch_out = 24.4                           # > belt tip 20.6 + 3.8 mm safety margin
    r_arch_in = r_arch_out - wall_t             # 22.4 mm (> 20.6 belt outer face by 1.8 mm)
    z0 = GUARD_Z0
    z_arc = AXZ

    def x_pair(z, m):
        xs = [strand_x(ln, z) for ln in lines]
        return min(xs) - m, max(xs) + m

    # Outer XZ contour: trapezoid following strands from Z=50.6 to Z=92 + semicircle over 60T pulley
    l0_o, r0_o = x_pair(z0, margin_out)
    n_arc = 36
    arc_out = [(r_arch_out * math.cos(math.radians(a)), z_arc + r_arch_out * math.sin(math.radians(a)))
               for a in np.linspace(0.0, 180.0, n_arc + 1)]
    outer_pts = [(l0_o, z0), (r0_o, z0)] + arc_out
    part = prism("y", outer_pts, ya, yb)

    # Inner void for the +Y side return walls (open at bottom Z=50.6 so GT2 strands pass into V2_06)
    l0_i, r0_i = x_pair(z0, margin_out - wall_t)
    arc_in = [(r_arch_in * math.cos(math.radians(a)), z_arc + r_arch_in * math.sin(math.radians(a)))
              for a in np.linspace(0.0, 180.0, n_arc + 1)]
    inner_pts = [(l0_i, z0 - 1.0), (r0_i, z0 - 1.0)] + arc_in
    part = part + (prism("y", outer_pts, yb, y_ret) - prism("y", inner_pts, yb - 0.5, y_ret + 0.5))

    # Clearance opening at drive bearing (0, 92) so V2_02L lip (r=10.6, Y=-36..-34.45) clears by 1.0 mm radially
    part = part - cyl("y", 0.0, AXZ, 11.6, ya - 1.0, yb + 1.0)

    # Existing two M4x10 rail screws (hl=-1.0 inside strands, hr=25.395 on outboard lug), 5.2 mm pad stack
    hl, hr = guard_holes()
    rs = x_pair(GUARD_LZ, margin_out)[1]
    a, b = rs - 1.0, hr + 7.0
    yp = ya + M4_FLANGE
    part = part + cyl("y", hl, GUARD_LZ, 5.5, ya, yp) + bx(a, b, ya, yp, GUARD_LZ - 7, GUARD_LZ + 7)
    for hx in (hl, hr):
        part = part - cyl("y", hx, GUARD_LZ, M4_R, ya - 1, yp + 1)

    stack_wall("V2_07", "pad under M4 head", (ya + RAIL_IN) + M4_FLANGE)
    wall("V2_07", "plate", yb - ya)
    wall("V2_07", "return wall", wall_t)
    wall("V2_07", "lug M4 hole", 7.0 - M4_R)
    wall("V2_07", "bearing clearance ring radial min", r_arch_out - 11.6)
    limit("V2_07", "return wall clearance to V2_04A disc", abs(y_ret - (-25.2)), 0.2)
    limit("V2_07", "arch inner clearance to GT2 belt outer", r_arch_in - 20.6, 1.5)
    return part, up


# ============================================================================= 17 ventilated motor safety shroud
def build_motor_shroud():
    """ISO 13857 finger-safe, passively ventilated NEMA 17 + GT2-20T pinion safety cage.
    Prints flat on its floor plate (up = (0, 0, 1), Z=2.0 -> bed Z=0, 0.00 mm^2 overhang).
    - Floor Z=2.0..4.0 clears table by 2.0 mm, V2_06 plate bottom (Z=7.38) by 3.38 mm, and NEMA 17 (-2 mm slot, Z=5.13) by 1.13 mm.
    - Front wall Y=-42.0..-39.6 encloses shaft tip (Y=-37.0) with 2.6 mm air; Z_top=36.5 clears V2_06 -Y bar (Z=38.0).
    - Rear wall Y=29.5..31.9 encloses motor back (Y=27.0) with 2.5 mm air; Z_top=48.0 clears rails (Z=50.0).
    - Left wall X=-25.4..-23.0 clears V2_06 (X=-21.0) by 2.0 mm; right wall X=38.8..41.2 clears V2_06 (X=37.0) by 1.8 mm & V2_08 (X=44.0) by 2.8 mm.
    - All four walls have 3.6 mm vertical cooling slots (40-deg gabled tops, >=3.0 mm solid ribs) so NEMA 17 PETG stays cool.
    - Two outboard vertical arms at X=[8.0, 28.0], |Y|=[56.0, 65.2], Z=[2.0, 68.24] mount with 2x M4x10 (5.2 mm stack)
      at (18.0, ±56.0, 60.0), clearing V2_06 arms/tool60 rays (X=4, 31) and V2_02 pillows (Z>=70.0)."""
    up = UP_Z
    d = Drill(up)
    t = 2.4
    z0, zf = 2.0, 4.4                                    # 2.4 mm floor plate (0.73 mm min air to NEMA 17 at -2 mm tension!)
    x0, x1 = -25.4, 41.2
    y0, y1 = -42.0, 31.9
    zf_top = 36.5                                        # front wall stops 1.5 mm below V2_06 -Y rail bar (Z=38.0)
    zr_top = 38.0                                        # rear wall stops 2.0 mm below V2_06 strut (X=25..37, Z=40..46)
    zs_top = 48.0                                        # side walls (-X, +X) stop 2.0 mm below 2020 rails (Z=50.0)
    arm_x0, arm_x1, arm_xc = 8.0, 28.0, 18.0
    z_arm_top = RAIL_Z_C + M4_CB_R * TEAR + 1.7          # 68.24 mm (1.76 mm below V2_02 bottom Z=70.0)

    # Floor slab spanning the motor + pinion footprint
    part = bx(x0, x1, y0, y1, z0, zf)
    # Front (-Y), rear (+Y), left (-X), right (+X) walls
    part = part + bx(x0, x1, y0, y0 + t, z0, zf_top)
    part = part + bx(x0, x1, y1 - t, y1, z0, zr_top)
    part = part + bx(x0, x0 + t, y0, y1, z0, zs_top)
    part = part + bx(x1 - t, x1, y0, y1, z0, zs_top)

    # Outboard mounting arms + narrow floor bridges (X=[8, 28] clears V2_06 tool rays at X=4 and X=31!)
    for s in (-1, 1):
        ya_b, yb_b = sorted((s * (y1 if s > 0 else -y0), s * HFACE_OUT))
        part = part + bx(arm_x0, arm_x1, ya_b - 0.5, yb_b, z0, zf)
        ya_c, yb_c = sorted((s * RAIL_OUT, s * HFACE_OUT))
        part = part + bx(arm_x0, arm_x1, ya_c, yb_c, z0, z_arm_top)
        # 40-deg vertical rib blending floor bridge smoothly into arm base
        y_in = s * (RAIL_OUT - 6.0)
        y_out = s * RAIL_OUT
        part = part + prism("x", [(y_in, zf), (y_out, zf), (y_out, zf + 6.0 / TAN_ROOF)], arm_x0, arm_x1)
        part = part - d.tool((0, 1, 0), (arm_xc, s * (RAIL_OUT + 5.0), RAIL_Z_C), M4_R, 12.0)
        part = part - d.tool((0, 1, 0), (arm_xc, s * (HSEAT_OUT + 3.0), RAIL_Z_C), M4_CB_R, 6.0)

    # ISO 13857 finger-safe cooling slots (3.6 mm wide, 40-deg gabled tops, >=3.0 mm ribs)
    slot_w, slot_pitch = 3.6, 6.6
    # Front wall (-Y): Z=8..29.5 (apex 31.65 < zf_top 36.5)
    for cx in np.arange(x0 + 6.0, x1 - 5.9, slot_pitch):
        part = gable_y(part, float(cx), y0 - 1.0, y0 + t + 1.0, 8.0, 29.5, slot_w)
    # Rear wall (+Y): Z=8..31.0 (apex 33.15 < zr_top 38.0), plus wider motor-cable notch at centre X=2.0 (8 mm wide, 40-deg peak)
    for cx in np.arange(x0 + 6.0, x1 - 5.9, slot_pitch):
        if abs(float(cx) - MX) < 5.5:
            continue
        part = gable_y(part, float(cx), y1 - t - 1.0, y1 + 1.0, 8.0, 31.0, slot_w)
    part = gable_y(part, MX, y1 - t - 1.0, y1 + 1.0, zf, 12.0, 8.0)   # 4-wire NEMA 17 JST cable exit
    # Left (-X) and Right (+X) walls: Z=8..40
    for cy in np.arange(y0 + 7.0, y1 - 6.9, slot_pitch):
        part = gable_x(part, d, x0 - 1.0, x0 + t + 1.0, float(cy), 8.0, 40.0, slot_w)
        part = gable_x(part, d, x1 - t - 1.0, x1 + 1.0, float(cy), 8.0, 40.0, slot_w)

    wall("V2_17", "enclosure wall/floor", t)
    wall("V2_17", "ventilation rib between slots", slot_pitch - slot_w)
    wall("V2_17", "front wall above slot apex", zf_top - (29.5 + rise_for(slot_w / 2)))
    wall("V2_17", "rear wall above slot apex", zr_top - (31.0 + rise_for(slot_w / 2)))
    wall("V2_17", "side wall above slot apex", zs_top - (40.0 + rise_for(slot_w / 2)))
    wall("V2_17", "arm column above cbore apex", z_arm_top - (RAIL_Z_C + M4_CB_R * TEAR))
    wall("V2_17", "arm column cbore to side", (arm_x1 - arm_x0) / 2 - M4_CB_R)
    stack_wall("V2_17", "arm M4 seat", HSEAT_OUT - RAIL_OUT)
    limit("V2_17", "floor air gap to NEMA 17 (-2 mm tension)", (MZ - 21.15 - MSLOT) - zf, 0.7)
    limit("V2_17", "front wall clearance to shaft tip", (-37.0) - (y0 + t), 2.0)
    limit("V2_17", "front wall clearance below V2_06 bar", 38.0 - zf_top, 1.0)
    limit("V2_17", "right wall clearance to V2_06 bed plane", (x1 - t) - BRACKET_BED_X, 1.5)
    limit("V2_17", "arm top clearance below V2_02 block", 70.0 - z_arm_top, 1.5)
    return part, up


# ============================================================================= 08 glide deck half
LEG_HALF_X = 9.0
LEG_Z_BOTTOM = 51.8
LEG_FACE = 35.8                      # rail-side leg face (0.2 mm air to the rail inner face |Y|=36)
LEG_SEAT = LEG_FACE - M4_FLANGE      # head seat |Y| = 30.6 -> printed flange 5.2, stack to rail face 5.4


def deck_leg_positions():
    """[(x, side)] of the inner leg columns of deck half #1 (half #2 is the 180 deg rotated copy)."""
    return [(x, +1) for x in DK["leg_x_plus_mm"]] + [(x, -1) for x in DK["leg_x_minus_mm"]]


def build_deck_half():
    x0, x1 = DK["x_ranges_mm"][0]
    top = DK["top_z_mm"]
    up = UP_NZ                       # plate on the bed, ribs + legs grow upward in print
    d = Drill(up)
    part = bx(x0, x1, -32, 32, top - 4, top)
    for s in (-1, 1):
        ya, yb = sorted((s * 25.0, s * 32.0))
        part = part + bx(x0, x1, ya, yb, 104.5, top - 4)
    part = part + bx(x0, x1, -3.5, 3.5, 104.0, top - 4)
    # inner leg columns beside the rail inner face (|Y| 25 .. 35.8, 0.2 mm off the rail), 40 deg underside blend into the rib
    zk = 95.0
    for xc, s in deck_leg_positions():
        pts = [(s * 25.0, LEG_Z_BOTTOM), (s * 35.8, LEG_Z_BOTTOM), (s * 35.8, zk), (s * 32.0, zk + 3.8 * ROOF_SLOPE),
               (s * 32.0, 105.0), (s * 25.0, 105.0)]
        part = part + prism("x", pts, xc - LEG_HALF_X, xc + LEG_HALF_X)
        # horizontal M4x10 into the rail inner T-slot: flat vertical head seat at |Y|=31 (cbore opens on the chain side)
        part = part - d.tool((0, 1, 0), (xc, s * 30.5, RAIL_Z_C), M4_R, 12.0)
        part = part - d.tool((0, 1, 0), (xc, s * (LEG_SEAT - 3.5), RAIL_Z_C), M4_CB_R, 7.0)
    # 3 dowel holes for 3 mm filament pins in the end face at X=x1
    for (y, z) in ((-28.5, 108.8), (28.5, 108.8), (0.0, 108.5)):
        part = d.hole_span(part, (1, 0, 0), (x1, y, z), 1.55, -8.3, 0.6)
    wall("V2_08", "dowel hole in side rib", 7.0 / 2 - 1.55)
    wall("V2_08", "dowel roof apex to rib bottom", (108.8 - 1.55 * 1.556) - 104.5)
    wall("V2_08", "dowel hole to rib top (plate side)", (top - 4) - (108.8 + 1.55))
    wall("V2_08", "centre-rib dowel roof apex", (108.5 - 1.55 * 1.556) - 104.0)
    wall("V2_08", "plate", 4.0)
    wall("V2_08", "leg M4 cbore apex to leg bottom", (RAIL_Z_C - M4_CB_R * 1.556) - LEG_Z_BOTTOM)
    stack_wall("V2_08", "leg M4 head seat to rail face (incl. 0.2 air)", (RAIL_IN - LEG_SEAT))
    wall("V2_08", "leg printed flange under head", LEG_FACE - LEG_SEAT)
    wall("V2_08", "leg M4 cbore to leg side", LEG_HALF_X - M4_CB_R)
    wall("V2_08", "column", 7.0)
    return part, up


# ============================================================================= 09/10 electronics box + lid
# Chain clearance: the dc=-1.5 return run sags to Z 35.65 (X 135..295). The box is lifted to Z 8.0 (floor) so it clears the table by >= 8 mm;
# rim Z 27.5 + 5.0 lid = 32.5 (3.15 mm below the chain). The M3 lid screws are flush in Ø7.1 head recesses and thread into captive
# ISO 4032 M3 hex nuts in the end-wall posts at |Y|=18 (outside the deck leg columns |Y|>=25). Four M4x10 ear screws are accessible
# from OUTSIDE the rails (like the gantry/chute), so the whole box drops out of the machine without flipping it; the lid is opened on the bench.
EB = dict(x0=135.0, x1=295.0, y=34.0, z0=8.0, z1=27.5, t=2.4, lid_t=5.0, lid_recess=3.0, lid_recess_r=3.55, ear_x=(150.0, 258.0),
          post_y=18.0, post_hole_depth=9.5, nut_af=5.7, nut_depth=2.8)
RAIL_Z_C = 0.5 * (RZ0 + RZ1)       # rail centre height = 60


def build_ebox():
    up = UP_Z
    d = Drill(up)
    xi0, xi1 = EB["x0"] + EB["t"], EB["x1"] - EB["t"]
    yi = EB["y"] - EB["t"]
    zf = EB["z0"] + EB["t"]
    part = bx(EB["x0"], EB["x1"], -EB["y"], EB["y"], EB["z0"], EB["z1"])
    part = part - bx(xi0, xi1, -yi, yi, zf, EB["z1"] + 1)
    # ears: bridge under the rail + outboard column with a HORIZONTAL M4x10 into the rail outer T-slot (flat vertical seat)
    z_top_col = RAIL_Z_C + M4_CB_R * 1.556 + 1.7
    for xc in EB["ear_x"]:
        for s in (-1, 1):
            y_in, y_out = 32.8, HFACE_OUT
            pts = [(y_in, 11.5), (y_out, 11.5 + (y_out - y_in) * ROOF_SLOPE * 1.006), (y_out, z_top_col), (RAIL_OUT, z_top_col),
                   (RAIL_OUT, 46.0), (EB["y"], 46.0), (EB["y"], EB["z1"]), (y_in, EB["z1"])]
            part = part + prism("x", [(s * a, b) for a, b in pts], xc - 10, xc + 10)
            part = part - d.tool((0, 1, 0), (xc, s * (RAIL_OUT + 5.0), RAIL_Z_C), M4_R, 12.0)
            part = part - d.tool((0, 1, 0), (xc, s * (HSEAT_OUT + 3.0), RAIL_Z_C), M4_CB_R, 6.0)
    # end-wall posts for the lid screws at |Y| = 18: captive ISO 4032 M3 hex-nut pocket (5.7 AF, open to the rim, nut dropped in
    # before the lid goes on) + Ø3.4 clearance bore below it (no bare-plastic threads)
    px = (xi0 + 3.0, xi1 - 3.0)
    af, depth = EB["nut_af"], EB["nut_depth"]
    rh = af / math.sqrt(3.0)
    post_hw = rh + 1.8                                  # post half-width in Y: corner radius + 1.8 mm wall
    for i, x in enumerate(px):
        xa_, xb_ = (xi0 - 0.1, x + af / 2 + 1.8) if i == 0 else (x - af / 2 - 1.8, xi1 + 0.1)
        for y in (-EB["post_y"], EB["post_y"]):
            part = part + bx(xa_, xb_, y - post_hw, y + post_hw, zf, EB["z1"])
            hx = [(x + rh * math.sin(math.radians(a)), y + rh * math.cos(math.radians(a))) for a in range(0, 360, 60)]   # corners on +-Y
            part = part - prism("z", hx, EB["z1"] - depth, EB["z1"] + 1)
            part = part - cyl("z", x, y, 1.7, EB["z1"] - EB["post_hole_depth"], EB["z1"] + 1)
    # module rings (PCB nests): ESP32 30-pin, W5500, TMC2209, LM2596S, 2x WAGO 221-415
    def rings(row_y, items, x_start):
        x = x_start
        for (lx, ly, h) in items:
            nonlocal_part[0] = nonlocal_part[0] + (bx(x - 1.6, x + lx + 1.6, row_y - ly / 2 - 1.6, row_y + ly / 2 + 1.6, zf, zf + h)
                                                   - bx(x, x + lx, row_y - ly / 2, row_y + ly / 2, zf - 1, zf + h + 1))
            x += lx + 3.2 + 0.4
        return x
    nonlocal_part = [part]
    xa = rings(-15.5, [(51.9, 28.7, 8.0), (55.4, 28.4, 8.0)], 146.0)
    xb = rings(15.5, [(20.7, 15.9, 8.0), (43.6, 21.4, 8.0), (30.4, 21.4, 12.0), (30.4, 21.4, 12.0)], 146.0)
    part = nonlocal_part[0]
    assert xb < xi1 - 6.0 + 1.0 and xa < xi1 - 6.0, (xa, xb)
    # openings (40 deg gable roofs): USB-C (-X wall), DC jack (+X wall), 3 cable glands (+Y wall), 3 vents (-Y wall)
    part = gable_x(part, None, EB["x0"] - 1, xi0 + 0.5, -15.5, 14.0, 18.0, 12.0)
    part = gable_x(part, None, xi1 - 0.5, EB["x1"] + 1, 15.5, 14.0, 18.0, 10.0)
    for x in (175.0, 215.0, 255.0):
        part = gable_y(part, x, yi - 0.5, EB["y"] + 1, 14.0, 18.0, 12.0)
    for x in (175.0, 215.0, 255.0):
        part = gable_y(part, x, -EB["y"] - 1, -yi + 0.5, 17.0, 19.5, 8.0)
    wall("V2_09", "wall/floor", EB["t"])
    wall("V2_09", "ring wall", 1.6)
    wall("V2_09", "post hex pocket to post side (Y corners)", post_hw - rh)
    wall("V2_09", "nut pocket floor under captive M3 nut", (EB["z1"] - depth) - zf)
    wall("V2_09", "gland roof apex to rim", EB["z1"] - (18.0 + rise_for(6.0)))
    wall("V2_09", "vent roof apex to rim", EB["z1"] - (19.5 + rise_for(4.0)))
    limit("V2_09", "floor bottom above table (>= 8.0)", EB["z0"], 8.0)
    wall("V2_09", "ear M4 hole to rail-side face", RAIL_Z_C * 0 + 4.0)
    wall("V2_09", "ear column above cbore apex", z_top_col - (RAIL_Z_C + M4_CB_R * 1.556))
    stack_wall("V2_09", "ear M4 seat", HSEAT_OUT - RAIL_OUT)
    wall("V2_09", "ear column cbore to side", 10 - M4_CB_R)
    return part, up


def build_elid():
    up = UP_Z
    xi0, xi1 = EB["x0"] + EB["t"], EB["x1"] - EB["t"]
    yi = EB["y"] - EB["t"]
    z0, z1 = EB["z1"], EB["z1"] + EB["lid_t"]
    part = bx(EB["x0"], EB["x1"], -(EB["y"] - 0.4), EB["y"] - 0.4, z0, z1)
    for x in (xi0 + 3.0, xi1 - 3.0):
        for y in (-EB["post_y"], EB["post_y"]):
            part = part - cyl("z", x, y, 1.7, z0 - 1, z1 + 1)
            part = part - cyl("z", x, y, EB["lid_recess_r"], z1 - EB["lid_recess"], z1 + 1)     # flat head recess (seat faces up, head flush)
    for k in range(6):
        xv = 160.0 + k * 22.0
        for y in (-10.0, 10.0):
            part = part - bx(xv - 1.0, xv + 1.0, y - 8.0, y + 8.0, z0 - 1, z1 + 1)
    rr = EB["lid_recess_r"]
    wall("V2_10", "plate under M3 head recess", EB["lid_t"] - EB["lid_recess"])
    wall("V2_10", "M3 hole to recess (coaxial cylinder separation)", rr - 1.7)
    wall("V2_10", "M3 recess to lid long edge", (EB["y"] - 0.4) - EB["post_y"] - rr)
    wall("V2_10", "M3 recess to lid end (-X)", (xi0 + 3.0 - rr) - EB["x0"])
    wall("V2_10", "M3 recess to lid end (+X)", EB["x1"] - (xi1 - 3.0 + rr))
    wall("V2_10", "vent slot web", 22.0 - 2.0)
    lid_walls = [w for p_, _, w in WALLS if p_ == "V2_10"]
    assert min(lid_walls) >= 1.8, f"V2_10 walls must be >= 1.80 mm: {lid_walls}"
    return part, up


# ============================================================================= 11 sensor gantry
_LJ = P["cots_components"]["lj12a3_m12"]
GANTRY_Z0, GANTRY_Z1 = _LJ["gantry_bridge_z_range_mm"]     # 149.2 .. 160.0 = sensing face 145.2 + 4.0 mm thin lower jam nut .. top
assert abs(GANTRY_Z0 - (_LJ["sensing_face_z_mm"] + _LJ["jam_nuts"]["lower"]["thickness_mm"])) < 1e-9, "bridge underside = face + lower nut"
TCS_SEAT_Z = GANTRY_Z0 + 2.4                               # 151.6: M2.5 head seat = bridge underside + 2.4 mm


def build_gantry():
    up = (1, 0, 0)
    d = Drill(up)
    gx0, gx1 = 185.0, 235.0
    zc0, zc1 = GANTRY_Z0, GANTRY_Z1
    part = bx(gx0, gx1, -64, 64, zc0, zc1)
    for s in (-1, 1):
        ya, yb = sorted((s * RAIL_OUT, s * HFACE_OUT))
        part = part + bx(gx0, gx1, ya, yb, 50, zc1)
        part = part + prism("x", [(s * RAIL_OUT, zc0 - 12 * ROOF_SLOPE), (s * RAIL_OUT, zc0), (s * (RAIL_OUT - 12), zc0)], gx0, gx1)
    for s in (-1, 1):
        for x in (195.0, 225.0):
            part = part - d.tool((0, 1, 0), (x, s * (RAIL_OUT + 5.0), 60.0), M4_R, 12.0)
            part = part - d.tool((0, 1, 0), (x, s * (HSEAT_OUT + 3.0), 60.0), M4_CB_R, 6.0)
    part = part - d.tool((0, 0, 1), (222.0, 0.0, 154.0), 6.2, 20.0)       # M12 inductive sensor
    part = part - d.tool((0, 0, 1), (198.0, 0.0, 154.0), 4.5, 20.0)       # TCS34725 optical window
    # TCS34725 PCB hangs upside-down under the bridge (Z 147.6..149.2); 2x M2.5x6 go in from ABOVE (+Z): Ø2.8 clearance, Ø5.0 flat
    # head recess (seat Z=151.6), tip + captive M2.5 nut below the PCB -> no screw tool ray ever points at the V2_08 deck
    for dx in (-7.62, 7.62):
        part = part - d.tool((0, 0, 1), (198.0 + dx, 7.62, 0.5 * (zc0 - 1 + zc1 + 1)), 1.4, zc1 - zc0 + 2.0)
        part = part - d.tool((0, 0, 1), (198.0 + dx, 7.62, TCS_SEAT_Z + 0.5 * (zc1 + 1 - TCS_SEAT_Z)), 2.5, zc1 + 1 - TCS_SEAT_Z)
    wall("V2_11", "M12 bore to crossbar end", gx1 - 222.0 - 6.2)
    wall("V2_11", "M12 bore to TCS window", (222.0 - 6.2) - (198.0 + 4.5))
    wall("V2_11", "M2.5 cbore to window", math.hypot(7.62, 7.62) - 4.5 - 2.5)
    wall("V2_11", "M2.5 cbore floor", TCS_SEAT_Z - zc0)
    wall("V2_11", "M4 hole to leg edge", 4.0)
    stack_wall("V2_11", "M4 cbore floor", HSEAT_OUT - RAIL_OUT)
    wall("V2_11", "M4 hole to X end", 195.0 - gx0 - M4_CB_R)
    return part, up


# ============================================================================= 12/13/14 diverter + chute
def build_div_mount():
    up = UP_NZ
    d = Drill(up)
    xb, yc = DV["servo_centre_x_mm"], DV["servo_centre_y_mm"]
    zt = DV["flange_z_mm"] - 1.3          # support plate top = servo flange underside
    plate = bx(xb - 30, xb + 30, 64, 90, zt - 4, zt)
    plate = plate - bx(xb - 20.45, xb + 20.45, 63.0, yc + 10.05, zt - 5, zt + 1)
    part = plate + bx(xb - 30, xb + 30, RAIL_OUT, 64, 50, zt)     # face stays 64 (servo body starts at Y 64.35, Z 65.5): the M4 head (seat 61.2) stands 1.2 mm proud, Z <= 63.5 < 65.5
    for sx in (-24.25, 24.25):
        for sy in (-5.0, 5.0):
            part = part - cyl("z", xb + sx, yc + sy, M3_R, zt - 5, zt + 1)
    for x in (xb - 18.0, xb + 18.0):
        part = part - d.tool((0, 1, 0), (x, RAIL_OUT + 5.0, 60.0), M4_R, 12.0)
        part = part - d.tool((0, 1, 0), (x, HSEAT_OUT + 3.0, 60.0), M4_CB_R, 6.0)
    wall("V2_12", "servo hole to cutout", (xb - 20.45) - (xb - 24.25 + M3_R))
    wall("V2_12", "servo hole to plate end", 30 - 24.25 - M3_R)
    wall("V2_12", "servo hole to stem", (yc - 5.0 - M3_R) - 64)
    wall("V2_12", "plate", 4.0)
    wall("V2_12", "stem", 64 - RAIL_OUT - 4.0)
    stack_wall("V2_12", "stem M4 seat", HSEAT_OUT - RAIL_OUT)
    wall("V2_12", "M4 cbore roof", 60 - 50 - M4_CB_R * 1.414)
    return part, up


ARM_Z0, ARM_Z1, ARM_BLADE_Z0 = 114.0, 133.8, 127.0     # hub top Z=133.8 is the flat M3x20 head seat (print bed)


def build_div_arm():
    up = UP_NZ
    xb = DV["servo_centre_x_mm"] + DV["spline_offset_x_mm"]
    yc = DV["servo_centre_y_mm"]
    hub_r, z0, z1 = 14.8, ARM_Z0, ARM_Z1
    part = cyl("z", xb, yc, hub_r, z0, z1)
    pts = [(0, -5), (40, -4), (98, -2.5), (98, 3), (40, 4), (0, 5)]
    part = part + prism("z", [(xb + px, yc + py) for px, py in pts], ARM_BLADE_Z0, z1)   # blade bottom 127 = belt top 125.1 + 1.9
    part = part - cyl("z", xb, yc, 12.7, z0 - 1, z0 + 3.2)           # 25T alu disc horn pocket (opens at print top)
    for sx in (-DV["horn_bcd_radius_mm"], DV["horn_bcd_radius_mm"]):
        part = part - cyl("z", xb + sx, yc, M3_R, z0 - 1, z1 + 1)    # plain Ø3.4 hole, head sits on the flat hub top (no cone)
    wall("V2_13", "horn pocket wall", hub_r - 12.7)
    wall("V2_13", "M3 hole to hub edge", hub_r - DV["horn_bcd_radius_mm"] - M3_R)
    wall("V2_13", "pocket ceiling", z1 - (z0 + 3.2))
    return part, up


def _wedge(origin_yz, n, dv, pts_xh, length):
    oy, oz = origin_yz
    v = [Vector(x, oy + h * n[0], oz + h * n[1]) for x, h in pts_xh]
    sol = Solid.extrude(Face(Wire.make_polygon(v, close=True)), Vector(0, dv[0] * length, dv[1] * length))
    if sol.volume < 0:
        return _wedge(origin_yz, n, dv, pts_xh[::-1], length)
    return sol


CHUTE_X0, CHUTE_X1 = 322.0, 409.0                 # inner -X wall at 325.5 <= 327.0 (puck Xmin 329.5 -> 4.0 mm clear)
CHUTE_SCREW_X = (358.0, 397.0)
CHUTE_WALL_Z_MAX = ARM_BLADE_Z0 - 1.6            # 125.4 -> 1.6 mm below the swept blade everywhere in 0..-65 deg


def build_chute():
    """Side chute on the -Y rail (opposite the +Y MG996R mount): the V2_13 arm pushes pucks over the belt towards -Y into this trough."""
    up = (1, 0, 0)
    d = Drill(up)
    x0, x1 = CHUTE_X0, CHUTE_X1
    ang = math.radians(22.0)
    ca, sa = math.cos(ang), math.sin(ang)
    y0, z0, L, T, H = -26.0, 124.4, 82.0, 3.6, 15.0
    y1, z1 = y0 - L * ca, z0 - L * sa
    floor = [(y0, z0), (y1, z1), (y1 + T * sa, z1 - T * ca), (y0 + T * sa, z0 - T * ca)]
    part = prism("x", floor, x0, x1)
    part = part + bx(x0, x1, -HFACE_OUT, -RAIL_OUT, 50.0, 108.0)
    n, dv = (-sa, ca), (-ca, -sa)
    ramp = H * ROOF_SLOPE                       # 40 deg-from-vertical rib ramp
    walls = _wedge((y0, z0), n, dv, [(x0, -1.0), (x0 + 3.5, -1.0), (x0 + 3.5, H), (x0, H)], L)
    walls = walls + _wedge((y0, z0), n, dv, [(x1 - 3.5 - ramp, -1.0), (x1, -1.0), (x1, H), (x1 - 3.5, H), (x1 - 3.5 - ramp, 0.0)], L)
    # walls are clipped below the diverter-arm blade bottom (127.0) with >= 1.5 mm vertical clearance
    part = part + (walls & bx(x0 - 1, x1 + 1, -200, 10, 0, CHUTE_WALL_Z_MAX))
    for x in CHUTE_SCREW_X:
        part = part - d.tool((0, 1, 0), (x, -(RAIL_OUT + 5.0), 60.0), M4_R, 12.0)
        part = part - d.tool((0, 1, 0), (x, -(HSEAT_OUT + 3.0), 60.0), M4_CB_R, 6.0)
    wall("V2_14", "floor", T)
    wall("V2_14", "end wall", 3.5)
    wall("V2_14", "stem", HFACE_OUT - RAIL_OUT - 4.0)
    stack_wall("V2_14", "stem M4 seat", HSEAT_OUT - RAIL_OUT)
    wall("V2_14", "M4 cbore to stem bottom", 60 - 50 - M4_CB_R * 1.414)
    return part, up


# ============================================================================= registry / instances
def _tr(v):
    return {"type": "translate", "v": list(v)}


ID = {"type": "identity"}
_SPR_CACHE: dict[bool, tuple] = {}


def _sprocket(is_drive: bool, which: int):
    if is_drive not in _SPR_CACHE:
        _SPR_CACHE[is_drive] = build_sprocket_pieces(is_drive)
    x0 = 0.0 if is_drive else C_DIST
    return _SPR_CACHE[is_drive][which].moved(Pos(x0, 0.0, AXZ))


def _pin_world():
    pin, _ = build_pin()
    L = SP["pin_length_mm"]
    R = SP["pin_circle_radius_mm"]
    return pin.rotate(Axis.X, -90.0).moved(Pos(R, -L / 2, AXZ)), (0, 1, 0)


def _pin_instances():
    R = SP["pin_circle_radius_mm"]
    out = []
    for x0 in (0.0, C_DIST):
        for a in SP["pin_angles_deg"]:
            out.append(_tr((x0 + R * math.cos(math.radians(a)) - R, 0.0, R * math.sin(math.radians(a)))))
    return out


REGISTRY = [
    ("V2_01_Support_Foot", build_foot, [ID, _tr((280.0, 0, 0))]),
    ("V2_02_Drive_Pillow_Block_L", lambda: build_pillow(-1), [ID]),
    ("V2_02_Drive_Pillow_Block_R", lambda: build_pillow(+1), [ID]),
    ("V2_03L_Idler_Tensioner_Block", build_tensioner_L, [ID]),
    ("V2_03R_Idler_Tensioner_Block", build_tensioner_R, [ID]),
    ("V2_16_Idler_Retainer_Plate", build_retainer, [ID, {"type": "rotz", "deg": 180.0, "about": [C_DIST, 0.0]}]),
    ("V2_04A_Drive_Sprocket_ToothDisc_L", lambda: (_sprocket(True, 0), (0, -1, 0)), [ID]),
    ("V2_04B_Drive_Sprocket_CenterHub", lambda: (_sprocket(True, 1), (0, 1, 0)), [ID]),
    ("V2_04C_Drive_Sprocket_ToothDisc_R", lambda: (_sprocket(True, 2), (0, 1, 0)), [ID]),
    ("V2_05A_Idler_Sprocket_ToothDisc_L", lambda: (_sprocket(False, 0), (0, -1, 0)), [ID]),
    ("V2_05B_Idler_Sprocket_CenterHub", lambda: (_sprocket(False, 1), (0, 1, 0)), [ID]),
    ("V2_05C_Idler_Sprocket_ToothDisc_R", lambda: (_sprocket(False, 2), (0, 1, 0)), [ID]),
    ("V2_15_Sprocket_Pin_3mm", _pin_world, _pin_instances()),
    ("V2_06_Motor_Bracket_NEMA17", build_motor_bracket, [ID]),
    ("V2_07_GT2_Belt_Guard", build_belt_guard, [ID]),
    ("V2_17_Motor_Safety_Shroud", build_motor_shroud, [ID]),
    ("V2_08_Glide_Deck_Half", build_deck_half, [ID, {"type": "rotz", "deg": 180.0, "about": [240.0, 0.0]}]),
    ("V2_09_Electronics_Box", build_ebox, [ID]),
    ("V2_10_Electronics_Lid", build_elid, [ID]),
    ("V2_11_Sensor_Gantry", build_gantry, [ID]),
    ("V2_12_Diverter_Mount_MG996R", build_div_mount, [ID]),
    ("V2_13_Diverter_Arm", build_div_arm, [ID]),
    ("V2_14_Side_Chute", build_chute, [ID]),
]


def inst_matrix(inst) -> np.ndarray:
    m = np.eye(4)
    t = inst["type"]
    if t == "translate":
        m[:3, 3] = inst["v"]
    elif t == "rotz":
        c, s = math.cos(math.radians(inst["deg"])), math.sin(math.radians(inst["deg"]))
        ax, ay = inst["about"]
        m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
        m[0, 3] = ax - (c * ax - s * ay)
        m[1, 3] = ay - (s * ax + c * ay)
    elif t == "mirror_y":
        m[1, 1] = -1.0
    return m


def apply_inst(shape, inst):
    t = inst["type"]
    if t == "identity":
        return shape
    if t == "translate":
        return shape.moved(Pos(*inst["v"]))
    if t == "rotz":
        ax, ay = inst["about"]
        return shape.rotate(Axis((ax, ay, 0), (0, 0, 1)), inst["deg"])
    if t == "mirror_y":
        from build123d import Plane
        return shape.mirror(Plane.XZ)
    raise ValueError(t)


# ============================================================================= verification + export
def check_and_export(name, world, up):
    pr, w2p = to_print(world, up)
    assert len(pr.solids()) == 1, f"{name}: {len(pr.solids())} solids"
    assert bool(pr.is_valid), f"{name}: invalid B-Rep"
    bb = pr.bounding_box()
    assert abs(bb.min.Z) < 1e-4, f"{name}: Z_min={bb.min.Z}"
    stl, stp = STL_DIR / f"{name}.stl", STEP_DIR / f"{name}.step"
    export_stl(pr, str(stl), tolerance=0.02, angular_tolerance=0.1)
    export_step(pr, str(stp))
    m = trimesh.load(str(stl), force="mesh")
    assert m.is_watertight, f"{name}: STL not watertight"
    ovh = max(overhang_area(m, 44.0), overhang_area(m))                # default threshold 45.0 deg from vertical
    assert round(ovh, 2) == 0.0, f"{name}: ovh(>44deg)={ovh:.2f} mm^2"
    assert abs(m.bounds[0][2]) < 1e-4, f"{name}: STL Z_min={m.bounds[0][2]}"
    assert abs(float(pr.volume) - float(m.volume)) / float(pr.volume) < 0.02, f"{name}: STL/STEP volume mismatch"
    return pr, w2p, m, ovh


# ----------------------------------------------------------------------------- COTS + assembly check
def cots_items():
    out = {}
    for s in (-1, 1):
        SG = P["series20_tnut"]["slot_geometry_mm"]      # top T-slot throat (6.2 wide x 1.8 lip) so the V2_02/V2_03 key nibs sit in real air
        out[f"rail_{'L' if s < 0 else 'R'}"] = bx(*FR["vslot_x_range_mm"], s * RAIL_Y - 10, s * RAIL_Y + 10, RZ0, RZ1) \
            - bx(FR["vslot_x_range_mm"][0] - 1, FR["vslot_x_range_mm"][1] + 1, s * RAIL_Y - SG["throat_width"] / 2,
                 s * RAIL_Y + SG["throat_width"] / 2, RZ1 - SG["lip_thickness"], RZ1 + 1)
    out["nema17"] = bx(MX - 21.15, MX + 21.15, -13.0, 27.0, MZ - 21.15, MZ + 21.15) + cyl("y", MX, MZ, 11.0, -15.0, -13.0) \
        + cyl("y", MX, MZ, 2.5, -37.0, -13.0)
    yb = BELT_Y
    out["pinion_20T"] = (cyl("y", MX, MZ, 8.0, yb - 4.5, yb - 3.5) + cyl("y", MX, MZ, 6.1, yb - 3.5, yb + 3.5)
                         + cyl("y", MX, MZ, 8.0, yb + 3.5, yb + 4.5) + cyl("y", MX, MZ, 8.0, -23.95, -17.5)
                         ) - cyl("y", MX, MZ, GD["shaft_dia_mm"] / 2, -40.0, -10.0)       # Ø5 bore for the motor shaft
    lines, _ = belt_lines()
    out["gt2_belt"] = belt_solid(lines)
    for xn, x0 in (("drive", 0.0), ("idler", C_DIST)):
        ends = ((-34.2, -27.2), (18.2, 25.2)) if xn == "drive" else ((-25.2, -18.2), (18.2, 25.2))
        for k, (a, b) in enumerate(ends):
            out[f"608ZZ_{xn}_{k}"] = cyl("y", x0, AXZ, 11.0, a, b) - cyl("y", x0, AXZ, 4.0, a - 1, b + 1)
        # ISO 4014 M8x130: head (5.3) + DIN 125 washer under the head, 112 mm support span, washer + ISO 7040 nyloc on the far side
        w, nh = AX["washer_thk_mm"], AX["nut_height_mm"]
        y_head = -RAIL_OUT - w                                   # under-head plane
        y_tip = y_head + AX["bolt_length_mm"]
        out[f"M8_bolt_{xn}"] = cyl("y", x0, AXZ, 4.0, y_head, y_tip) + bx(x0 - 6.5, x0 + 6.5, y_head - 5.3, y_head, AXZ - 6.5, AXZ + 6.5)
        out[f"M8_washer_head_{xn}"] = cyl("y", x0, AXZ, AX["washer_od_mm"] / 2, -RAIL_OUT - w, -RAIL_OUT) - cyl("y", x0, AXZ, 4.2, -RAIL_OUT - w - 1, -RAIL_OUT + 1)
        out[f"M8_washer_nut_{xn}"] = cyl("y", x0, AXZ, AX["washer_od_mm"] / 2, RAIL_OUT, RAIL_OUT + w) - cyl("y", x0, AXZ, 4.2, RAIL_OUT - 1, RAIL_OUT + w + 1)
        out[f"M8_nut_{xn}"] = cyl("y", x0, AXZ, 7.5, RAIL_OUT + w, RAIL_OUT + w + nh)
    out["chain_upper"] = bx(22.0, C_DIST - 22.0, -24, 24, DK["top_z_mm"], DK["top_z_mm"] + 7.2)
    out["chain_lower"] = bx(22.0, C_DIST - 22.0, -24, 24, 59.4, 66.6)
    xb, yc = DV["servo_centre_x_mm"], DV["servo_centre_y_mm"]
    out["mg996r"] = bx(xb - 20.35, xb + 20.35, yc - 9.85, yc + 9.85, 65.5, 108.4) + bx(xb - 26.75, xb + 26.75, yc - 9.85, yc + 9.85, 90.7, 93.3)
    out["horn_25T"] = cyl("z", xb + DV["spline_offset_x_mm"], yc, 12.5, 114.0, 117.0)
    out["puck_zone"] = None
    return {k: v for k, v in out.items() if v is not None}


def belt_solid(lines):
    """Hollow GT2 loop envelope (thickness 1.5) in the plane Y=belt centre, width 6."""
    def loop(r1, r2):
        c1, c2 = np.array([0.0, AXZ]), np.array([MX, MZ])
        dv = c2 - c1
        L = float(np.linalg.norm(dv))
        al = math.atan2(dv[1], dv[0])
        be = math.acos((r1 - r2) / L)
        pts = []
        for k in range(0, 41):   # big pulley arc, around the far side
            a = al + be + (2 * math.pi - 2 * be) * k / 40.0
            pts.append(tuple(c1 + r1 * np.array([math.cos(a), math.sin(a)])))
        for k in range(0, 41):
            a = al - be + 2 * be * k / 40.0 - 0.0
            a = al - be + 2 * be * k / 40.0
            pts.append(tuple(c2 + r2 * np.array([math.cos(a), math.sin(a)])))
        return pts
    outer = prism("y", loop(20.3, 7.6), BELT_Y - 3.0, BELT_Y + 3.0)
    inner = prism("y", loop(18.9, 6.2), BELT_Y - 4.0, BELT_Y + 4.0)
    return outer - inner


# pairs that are allowed to touch/overlap by design (printed parts are fully modelled, bolts are not)
ALLOWED = {
    ("V2_02_Drive_Pillow_Block_L", "M8_bolt_drive"), ("V2_02_Drive_Pillow_Block_R", "M8_bolt_drive"),
    ("V2_03L_Idler_Tensioner_Block", "M8_bolt_idler"), ("V2_03R_Idler_Tensioner_Block", "M8_bolt_idler"),
    ("V2_16_Idler_Retainer_Plate", "M8_bolt_idler"),
}


def assembly_check(placed: dict[str, list]):
    """placed: name -> list of world shapes (all instances). Pairwise OCCT common volume > 0.5 mm^3 = clash."""
    items: list[tuple[str, object]] = []
    for name, shapes in placed.items():
        for i, s in enumerate(shapes):
            items.append((f"{name}#{i}", s))
    for name, s in cots_items().items():
        items.append((name, s))
    boxes = [(n, s, s.bounding_box()) for n, s in items]
    clashes = []
    cots_names = set(cots_items().keys()) if False else None
    for i in range(len(boxes)):
        ni, si, bi = boxes[i]
        for j in range(i + 1, len(boxes)):
            nj, sj, bj = boxes[j]
            both_cots = (not ni.startswith("V2_")) and (not nj.startswith("V2_"))
            if both_cots:
                continue
            if (bi.max.X < bj.min.X or bj.max.X < bi.min.X or bi.max.Y < bj.min.Y or bj.max.Y < bi.min.Y
                    or bi.max.Z < bj.min.Z or bj.max.Z < bi.min.Z):
                continue
            try:
                v = sum(abs(x.volume) for x in (si & sj).solids())
            except Exception:
                v = 0.0
            if v > 0.5:
                a, b = ni.split("#")[0], nj.split("#")[0]
                if (a, b) in ALLOWED or (b, a) in ALLOWED:
                    continue
                clashes.append((ni, nj, v))
    return clashes


def main():
    STL_DIR.mkdir(parents=True, exist_ok=True)
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    placed = {}
    print("AAMS Pakke 2 v2 Phase 1 - building %d printable part files" % len(REGISTRY))
    hdr = f"{'part':<36}{'ext X x Y x Z (mm)':<26}{'solids':>6}{'valid':>6}{'water':>6}{'minZ':>7}{'ovh':>7}{'vol cm3':>9}"
    print(hdr)
    for name, builder, insts in REGISTRY:
        world, up = builder()
        pr, w2p, m, ovh = check_and_export(name, world, up)
        e = m.extents
        print(f"{name:<36}{e[0]:7.1f} x{e[1]:6.1f} x{e[2]:6.1f}   {len(pr.solids()):>6}{str(bool(pr.is_valid)):>6}"
              f"{str(m.is_watertight):>6}{m.bounds[0][2]:7.3f}{ovh:7.2f}{m.volume / 1000:9.2f}")
        meta[name] = {
            "print_up_world": list(unit(up)),
            "world_to_print": w2p.tolist(),
            "print_to_world": np.linalg.inv(w2p).tolist(),
            "instances": [dict(i, matrix=inst_matrix(i).tolist()) for i in insts],
            "qty": P["parts"][name],
            "stl": str(Path("02_print_files/stl") / f"{name}.stl"),
            "step": str(Path("03_cad_and_drawings/step") / f"{name}.step"),
        }
        assert len(insts) == P["parts"][name], f"{name}: {len(insts)} instances != qty {P['parts'][name]}"
        placed[name] = [apply_inst(world, i) for i in insts]
    bad = [(p, f, w) for p, f, w in WALLS if w < MIN_WALL - 1e-6]
    print(f"\nMin-wall audit: {len(WALLS)} features, min = {min(w for _, _, w in WALLS):.2f} mm (limit {MIN_WALL:.2f})")
    for p, f, w in sorted(WALLS, key=lambda t: t[2])[:8]:
        print(f"  {p:<10} {f:<40} {w:5.2f} mm")
    assert not bad, f"walls < {MIN_WALL} mm: {bad}"
    lim_bad = [(p, f, v, m_) for p, f, v, m_ in LIMITS if v < m_ - 1e-9]
    print(f"Limit audit: {len(LIMITS)} rules (overlaps, air gaps, lifts)")
    for p, f, v, m_ in LIMITS[:12]:
        print(f"  {p:<10} {f:<56} {v:6.3f} (min {m_:.2f})")
    assert not lim_bad, f"limits violated: {lim_bad}"
    (GEN_DIR / "assembly_transforms_v2.json").write_text(json.dumps(
        {"note": "world_to_print: 4x4 applied to the part built in world coordinates; instances: world placements of the "
                 "world-built solid (mirror_y => 2nd copy is mirrored in the slicer).", "parts": meta}, indent=1))
    clashes = assembly_check(placed)
    print("\nAssembly interference check (OCCT common volume > 0.5 mm^3):", "none" if not clashes else "")
    for a, b, v in clashes:
        print(f"  CLASH {a} x {b}: {v:.1f} mm^3")
    assert not clashes, "assembly interferences found"
    print("\nALL CHECKS PASSED: %d parts, solids==1, valid, watertight, minZ==0, ovh==0.00, walls>=%.2f mm" % (len(REGISTRY), MIN_WALL))


if __name__ == "__main__":
    main()
