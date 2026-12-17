#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Rev M 0-Support Modular Conveyor (300 mm)
3D Animated Step-by-Step Assembly Video Generator (1280x720, 30 fps, 28 s)
==============================================================================
Renders an IKEA-style 6-step animated assembly video using PyVista (offscreen EGL),
Pillow HUD overlays (Danish), and FFmpeg (H.264 yuv420p +faststart).

All STL transforms map the actual 0-support printable STLs (in their Z=0 print
orientations) directly into exact OpenCASCADE-verified world coordinates matching
`verify_conveyor_interferences.py` and `solve_closed_chain_pins()`.

Outputs:
  - web/public/videos/conveyor_assembly.mp4
  - machines/02_modular_conveyor/05_assembly_guide/conveyor_samling_0support.mp4
  - web/public/renders/conveyor_assembly_poster.png

Run with GemCAD Python:
  VTK_DEFAULT_OPENGL_WINDOW=vtkEGLRenderWindow LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a \\
    /home/aso/.gemini/antigravity/plugin_data/cad/venv/bin/python \\
    machines/02_modular_conveyor/_generator/generate_conveyor_assembly_video.py
==============================================================================
"""
from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont

# ------------------------------------------------------------------------------
# PATHS & CONSTANTS
# ------------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
REPO_ROOT = PKG_DIR.parent.parent
STL_DIR = PKG_DIR / "02_print_files" / "stl"

OUT_WEB_MP4 = REPO_ROOT / "web" / "public" / "videos" / "conveyor_assembly.mp4"
OUT_GUIDE_MP4 = PKG_DIR / "05_assembly_guide" / "conveyor_samling_0support.mp4"
OUT_POSTER_PNG = REPO_ROOT / "web" / "public" / "renders" / "conveyor_assembly_poster.png"
FFMPEG_BIN = "/usr/bin/ffmpeg"

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

WIDTH, HEIGHT = 1280, 720
FPS = 30
DURATION_S = 28.0
TOTAL_FRAMES = int(round(DURATION_S * FPS))  # 840 frames

# Kinematic constants (mm, Z-up, matching verify_conveyor_interferences.py)
PITCH_MM = 15.0
Z_TEETH = 12
CENTER_DIST = 240.0
N_LINKS = 44
DECK_Z = 82.0
VSLOT_Z = 56.0
RAIL_Y = 29.0
VSLOT_Y = 36.0
GANTRY_X = 120.0

# ------------------------------------------------------------------------------
# COLOR PALETTE (Industrial Engineering / AAMS Dark Slate + Emerald/Cyan/Amber)
# ------------------------------------------------------------------------------
BG_HEX = "#0b1120"
C_2020 = "#475569"        # Brushed dark anodized aluminum 2020 extrusion
C_LEG = "#64748b"         # Matte slate PETG (CONV_11)
C_FRAME = "#94a3b8"       # Light industrial slate PETG (CONV_01/02)
C_SHELF = "#64748b"       # V-Slot shelves & retainers
C_SPLICE = "#10b981"      # AAMS Emerald accent (lap splices, chute, runners)
C_BRACE = "#14b8a6"       # AAMS Teal accent (CONV_15 cross braces)
C_MOTOR_MT = "#38bdf8"    # AAMS Sky/Cyan (CONV_03 motor mount)
C_SPROCKET = "#f97316"    # Industrial safety orange (CONV_04/05 3-pc sprockets)
C_TENSIONER = "#fbbf24"   # Amber (CONV_14 tensioner sliders)
C_ENCODER = "#06b6d4"     # Cyan (CONV_08A/B encoder)
C_CHAIN = "#f59e0b"       # Amber/Gold PETG chain links
C_CHAIN_ALT = "#fb923c"   # Subtle alternating link orange
C_NYLON_PIN = "#f1f5f9"   # Translucent natural 1.75 mm nylon filament pins
C_EBOX = "#334155"        # Dark slate electronics box (CONV_09)
C_LID = "#475569"         # Lid plate (CONV_13A)
C_GANTRY = "#0ea5e9"      # AAMS Blue/Cyan sensor gantry (CONV_07)
C_CHUTE = "#10b981"       # AAMS Emerald sorting chute (CONV_10A/B/C)
C_STEEL = "#e2e8f0"       # Hardened Ø8 shafts, 608ZZ rings, washers
C_DARK_METAL = "#1e293b"  # NEMA 17 laminated body
C_ALU = "#cbd5e1"         # Coupler, collars, bolt heads
PUCK_COLORS = ["#10b981", "#06b6d4", "#f59e0b", "#38bdf8", "#ec4899"]


# ------------------------------------------------------------------------------
# 3D RIGID TRANSFORM HELPERS
# ------------------------------------------------------------------------------
def rx(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=float)


def ry(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=float)


def rz(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=float)


def make_tf(R: np.ndarray, t: tuple[float, float, float] | np.ndarray) -> np.ndarray:
    M = np.eye(4, dtype=float)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(t, dtype=float)
    return M


def ease_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 - (1.0 - u) ** 3


def ease_in_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    if u < 0.5:
        return 4.0 * u * u * u
    return 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


# ------------------------------------------------------------------------------
# EXACT CONTINUOUS CLOSED-LOOP CHAIN SOLVER (from verify_conveyor_interferences.py)
# ------------------------------------------------------------------------------
def solve_closed_chain_pins_base(
    n_links: int = N_LINKS,
    c_nom: float = CENTER_DIST,
    dc_mm: float = 0.0,
    phase_mod_deg: float = 0.0,
    eye_radius_mm: float = 3.03,
) -> tuple[list[tuple[float, float]], float]:
    """
    Exact shared-hinge closed-loop polygonal chain solver for Z = 12 sprockets
    (pitch = 15.0 mm) evaluated at ph_mod in (-15, +15] deg without label jump.
    """
    m_span = (n_links - Z_TEETH) // 2
    r_poly = PITCH_MM / (2.0 * math.sin(math.pi / Z_TEETH))
    c_act = c_nom + dc_mm
    p_top = PITCH_MM if dc_mm <= 0.0 else (PITCH_MM + dc_mm / m_span)
    target_top_len = m_span * p_top

    step_deg = 360.0 / Z_TEETH
    ph_rad = math.radians(phase_mod_deg)
    ang_drv_top = 0.5 * math.pi - ph_rad
    p6 = (r_poly * math.cos(ang_drv_top), DECK_Z + r_poly * math.sin(ang_drv_top))

    def top_dist_err(d_rad: float) -> float:
        ang = ang_drv_top - d_rad
        px = c_act + r_poly * math.cos(ang)
        pz = DECK_Z + r_poly * math.sin(ang)
        return math.hypot(px - p6[0], pz - p6[1]) - target_top_len

    if abs(top_dist_err(0.0)) < 1e-11:
        d_rad = 0.0
    else:
        lo, hi = -0.35, 0.35
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            if top_dist_err(mid) < 0.0:
                lo = mid
            else:
                hi = mid
        d_rad = 0.5 * (lo + hi)

    pins: list[tuple[float, float]] = []
    for k in range(7):
        ang = math.radians(-90.0 - phase_mod_deg - step_deg * k)
        pins.append((r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    ang_idl_top = ang_drv_top - d_rad
    p_top_end = (c_act + r_poly * math.cos(ang_idl_top), DECK_Z + r_poly * math.sin(ang_idl_top))
    z_rail_pin_min = 107.15 + eye_radius_mm
    for j in range(1, m_span):
        t = j / m_span
        px = p6[0] + t * (p_top_end[0] - p6[0])
        pz = p6[1] + t * (p_top_end[1] - p6[1])
        if 32.0 <= px <= c_act - 32.0 and pz < z_rail_pin_min:
            pz = z_rail_pin_min
        pins.append((px, pz))

    for k in range(7):
        ang = ang_idl_top - math.radians(step_deg * k)
        pins.append((c_act + r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    p_bot_start = pins[-1]
    p_bot_end = pins[0]
    vx = p_bot_end[0] - p_bot_start[0]
    vz = p_bot_end[1] - p_bot_start[1]
    chord_len = math.hypot(vx, vz)
    p_ret = max(PITCH_MM, chord_len / m_span)

    if m_span * p_ret <= chord_len + 1e-10:
        for j in range(1, m_span):
            t = j / m_span
            pins.append((p_bot_start[0] + t * vx, p_bot_start[1] + t * vz))
    else:
        ratio = chord_len / p_ret
        lo_a, hi_a = 1e-9, math.pi / m_span - 1e-6
        for _ in range(80):
            mid_a = 0.5 * (lo_a + hi_a)
            if math.sin(m_span * mid_a) / math.sin(mid_a) > ratio:
                lo_a = mid_a
            else:
                hi_a = mid_a
        alpha = 0.5 * (lo_a + hi_a)
        r_arc = p_ret / (2.0 * math.sin(alpha))
        ux, uz = vx / chord_len, vz / chord_len
        nx_up, nz_up = uz, -ux
        mid_chord_x = 0.5 * (p_bot_start[0] + p_bot_end[0])
        mid_chord_z = 0.5 * (p_bot_start[1] + p_bot_end[1])
        h_center = r_arc * math.cos(m_span * alpha)
        cx_arc = mid_chord_x + h_center * nx_up
        cz_arc = mid_chord_z + h_center * nz_up
        th0 = math.atan2(p_bot_start[1] - cz_arc, p_bot_start[0] - cx_arc)
        th_end = math.atan2(p_bot_end[1] - cz_arc, p_bot_end[0] - cx_arc)
        dth = (th_end - th0 + math.pi) % (2.0 * math.pi) - math.pi
        step_th = dth / m_span
        for j in range(1, m_span):
            th = th0 + j * step_th
            pins.append((cx_arc + r_arc * math.cos(th), cz_arc + r_arc * math.sin(th)))

    return pins, math.degrees(d_rad)


def solve_chain_loop_continuous(phase_deg: float, dc_mm: float = 0.0) -> tuple[list[tuple[float, float]], float]:
    """
    Continuous relabeled pin list over arbitrary phase_deg >= 0 (no 2-link handoff jump).
    """
    step_deg = 360.0 / Z_TEETH  # 30.0 deg
    k_tooth = int(math.floor((phase_deg + 0.5 * step_deg - 1e-9) / step_deg))
    ph_mod = phase_deg - k_tooth * step_deg
    base_pins, d_deg = solve_closed_chain_pins_base(N_LINKS, CENTER_DIST, dc_mm=dc_mm, phase_mod_deg=ph_mod)
    s = k_tooth % len(base_pins)
    if s != 0:
        base_pins = base_pins[s:] + base_pins[:s]
    return base_pins, d_deg


# STL export rotation of CONV_06_Chain_Link_Nylon175: Rot(180, 0, 90) -> S = Rx(180)@Rz(90) = [0,-1,0; -1,0,0; 0,0,-1]
S_CHAIN_STL_INV = np.array([[0.0, -1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, -1.0]], dtype=float)


def chain_link_pose(pins: list[tuple[float, float]], idx: int) -> tuple[np.ndarray, tuple[float, float]]:
    """Return (M_4x4_stl_to_world, outward_normal_xz) for chain link idx."""
    n = len(pins)
    x0, z0 = pins[idx]
    x1, z1 = pins[(idx + 1) % n]
    dx, dz = x1 - x0, z1 - z0
    seg = math.hypot(dx, dz)
    ux, uz = dx / seg, dz / seg
    nx, nz = -uz, ux
    shift_fwd = 0.5 * (seg - PITCH_MM)
    mx = 0.5 * (x0 + x1) + shift_fwd * ux + 1.2 * nx
    mz = 0.5 * (z0 + z1) + shift_fwd * uz + 1.2 * nz
    rot_y_deg = -math.degrees(math.atan2(uz, ux))
    R = ry(rot_y_deg) @ S_CHAIN_STL_INV
    return make_tf(R, (mx, 0.0, mz)), (nx, nz)


# ------------------------------------------------------------------------------
# PROCEDURAL HARDWARE MESHES (All in local origin, millimeters)
# ------------------------------------------------------------------------------
def make_cylinder_y(radius: float, height: float, resolution: int = 36) -> pv.PolyData:
    return pv.Cylinder(center=(0.0, 0.0, 0.0), direction=(0.0, 1.0, 0.0), radius=radius, height=height, resolution=resolution)


def make_tube_y(r_outer: float, r_inner: float, height: float, resolution: int = 40) -> pv.PolyData:
    disc = pv.Disc(center=(0.0, 0.0, 0.0), inner=r_inner, outer=r_outer, normal=(0.0, 1.0, 0.0), r_res=1, c_res=resolution)
    return disc.extrude((0.0, height, 0.0), capping=True).translate((0.0, -0.5 * height, 0.0))


def make_box(sx: float, sy: float, sz: float) -> pv.PolyData:
    return pv.Box(bounds=(-0.5 * sx, 0.5 * sx, -0.5 * sy, 0.5 * sy, -0.5 * sz, 0.5 * sz))


def make_bolt_mesh(r_shank: float, length: float, r_head: float, h_head: float, axis: str = "Y") -> pv.PolyData:
    """Simple SHCS bolt oriented with shank along +axis from 0..length and head at -h_head..0."""
    if axis == "Y":
        d = (0.0, 1.0, 0.0)
        c_sh = (0.0, 0.5 * length, 0.0)
        c_hd = (0.0, -0.5 * h_head, 0.0)
    elif axis == "Z":
        d = (0.0, 0.0, 1.0)
        c_sh = (0.0, 0.0, 0.5 * length)
        c_hd = (0.0, 0.0, -0.5 * h_head)
    else:
        d = (1.0, 0.0, 0.0)
        c_sh = (0.5 * length, 0.0, 0.0)
        c_hd = (-0.5 * h_head, 0.0, 0.0)
    shank = pv.Cylinder(center=c_sh, direction=d, radius=r_shank, height=length, resolution=20)
    head = pv.Cylinder(center=c_hd, direction=d, radius=r_head, height=h_head, resolution=24)
    return shank.merge(head)


def make_nema17_mesh() -> pv.PolyData:
    """NEMA 17 body + downward JST plug + pilot boss + Ø5x24 shaft in world-aligned local coords (centered at body center)."""
    # Body centered at (0,0,0), Y in [-20, +20]; pilot at Y=+21, shaft at Y=+32, JST at (0, -14.5, -26)
    body = make_box(42.3, 40.0, 42.3)
    jst = pv.Box(bounds=(-7.0, 7.0, -20.5, -8.5, -33.0, -19.0))
    pilot = pv.Cylinder(center=(0.0, 21.0, 0.0), direction=(0.0, 1.0, 0.0), radius=11.0, height=2.0, resolution=32)
    shaft = pv.Cylinder(center=(0.0, 32.0, 0.0), direction=(0.0, 1.0, 0.0), radius=2.5, height=24.0, resolution=24)
    return body.merge(jst).merge(pilot).merge(shaft)


# ------------------------------------------------------------------------------
# ANIMATED PART SPECIFICATION
# ------------------------------------------------------------------------------
@dataclass
class AnimPart:
    name: str
    mesh: pv.PolyData
    color: str
    base_tf: np.ndarray
    t_start: int
    t_end: int
    delta: tuple[float, float, float] = (0.0, 0.0, 0.0)
    metallic: float = 0.08
    roughness: float = 0.48
    specular: float = 0.35
    dynamic_fn: Callable[[int], np.ndarray] | None = None
    seated_mesh: pv.PolyData | None = None
    actor: object = field(default=None, repr=False)


# ------------------------------------------------------------------------------
# BUILD SCENE INVENTORY (6 STEPS)
# ------------------------------------------------------------------------------
def build_parts() -> list[AnimPart]:
    stl_cache: dict[str, pv.PolyData] = {}

    def load_stl(rel_path: str) -> pv.PolyData:
        if rel_path not in stl_cache:
            m = pv.read(str(STL_DIR / rel_path))
            stl_cache[rel_path] = m
        return stl_cache[rel_path]

    parts: list[AnimPart] = []

    def add_stl(
        name: str,
        rel_path: str,
        color: str,
        M: np.ndarray,
        t0: int,
        t1: int,
        delta: tuple[float, float, float],
        metallic: float = 0.05,
        roughness: float = 0.48,
        dynamic_fn: Callable[[int], np.ndarray] | None = None,
    ):
        parts.append(
            AnimPart(
                name=name,
                mesh=load_stl(rel_path),
                color=color,
                base_tf=M,
                t_start=t0,
                t_end=t1,
                delta=delta,
                metallic=metallic,
                roughness=roughness,
                dynamic_fn=dynamic_fn,
            )
        )

    def add_mesh(
        name: str,
        mesh: pv.PolyData,
        color: str,
        M: np.ndarray,
        t0: int,
        t1: int,
        delta: tuple[float, float, float],
        metallic: float = 0.65,
        roughness: float = 0.28,
        dynamic_fn: Callable[[int], np.ndarray] | None = None,
    ):
        parts.append(
            AnimPart(
                name=name,
                mesh=mesh,
                color=color,
                base_tf=M,
                t_start=t0,
                t_end=t1,
                delta=delta,
                metallic=metallic,
                roughness=roughness,
                dynamic_fn=dynamic_fn,
            )
        )

    # ==========================================================================
    # TRIN 1 (frames 0-120): 2x 2020-profiler (188 mm) + 2x CONV_11 + 8x M4x10
    # ==========================================================================
    add_stl("Leg_Front", "dfm_0support/CONV_11_Support_Leg_0Support.stl", C_LEG, make_tf(ry(90), (35.0, 0.0, 0.0)), 8, 38, (0, 0, 160))
    add_stl("Leg_Rear", "dfm_0support/CONV_11_Support_Leg_0Support.stl", C_LEG, make_tf(ry(90), (205.0, 0.0, 0.0)), 16, 46, (0, 0, 160))
    add_stl("Profile_2020_L", "profiles_2020/CONV_2020_Profile_188mm.stl", C_2020, make_tf(ry(90), (26.0, -VSLOT_Y, VSLOT_Z)), 42, 74, (-200, 0, 0), metallic=0.45, roughness=0.35)
    add_stl("Profile_2020_R", "profiles_2020/CONV_2020_Profile_188mm.stl", C_2020, make_tf(ry(90), (26.0, VSLOT_Y, VSLOT_Z)), 52, 84, (200, 0, 0), metallic=0.45, roughness=0.35)

    m4_10_y_pos = make_bolt_mesh(2.0, 10.0, 3.5, 4.0, axis="Y")
    m4_10_z_neg = make_bolt_mesh(2.0, 10.0, 3.5, 4.0, axis="Z")
    # 4x V-slot clamp M4x10 bolts on CONV_11 outer columns (Y=+-50.8 inward)
    for idx_l, lx in enumerate((35.0, 205.0)):
        add_mesh(f"LegClamp_L_{idx_l}", m4_10_y_pos, C_ALU, make_tf(np.eye(3), (lx, -50.8, VSLOT_Z)), 82 + idx_l * 4, 98 + idx_l * 4, (0, -35, 0))
        add_mesh(f"LegClamp_R_{idx_l}", m4_10_y_pos, C_ALU, make_tf(rz(180), (lx, 50.8, VSLOT_Z)), 82 + idx_l * 4, 98 + idx_l * 4, (0, 35, 0))
    # 4x Bench-mount M4x10 bolts on outer leg flanges (Y=+-58)
    for idx_l, lx in enumerate((35.0, 205.0)):
        for idx_s, sy in enumerate((-58.0, 58.0)):
            add_mesh(f"BenchBolt_{idx_l}_{idx_s}", m4_10_z_neg, C_ALU, make_tf(rx(180), (lx, sy, 10.0)), 90 + idx_l * 4, 106 + idx_l * 4, (0, 0, 45))

    # ==========================================================================
    # TRIN 2 (frames 120-270): Sidevanger (svalehale), lasker, VSlot_Shelf & CONV_15
    # ==========================================================================
    add_stl("Rail_01A", "flat_frames_0support/CONV_01A_Frame_Side_L_Front_Flat.stl", C_FRAME, make_tf(rx(-90), (0.0, -32.5, DECK_Z)), 124, 152, (0, -130, 0))
    add_stl("Rail_01B", "flat_frames_0support/CONV_01B_Frame_Side_L_Rear_Flat.stl", C_FRAME, make_tf(rx(-90), (0.0, -32.5, DECK_Z)), 134, 162, (35, -130, 0))
    add_stl("Brace_F", "dfm_0support/CONV_15_Cross_Brace.stl", C_BRACE, make_tf(rx(180), (65.0, 0.0, DECK_Z)), 156, 178, (0, 35, 70))
    add_stl("Brace_R", "dfm_0support/CONV_15_Cross_Brace.stl", C_BRACE, make_tf(rx(180), (176.0, 0.0, DECK_Z)), 162, 184, (0, 35, 70))
    add_stl("Rail_02A", "flat_frames_0support/CONV_02A_Frame_Side_R_Front_Flat.stl", C_FRAME, make_tf(rx(90), (0.0, 32.5, DECK_Z)), 176, 204, (0, 130, 0))
    add_stl("Rail_02B", "flat_frames_0support/CONV_02B_Frame_Side_R_Rear_Flat.stl", C_FRAME, make_tf(rx(90), (0.0, 32.5, DECK_Z)), 184, 212, (35, 130, 0))

    # Lap splice plates (x2) + 8x M4x12 splice bolts
    add_stl("Splice_L", "flat_frames_0support/CONV_Lap_Splice_Plate.stl", C_SPLICE, make_tf(rx(90), (120.0, -21.0, 86.5)), 208, 224, (0, 45, 0))
    add_stl("Splice_R", "flat_frames_0support/CONV_Lap_Splice_Plate.stl", C_SPLICE, make_tf(rz(180) @ rx(90), (120.0, 21.0, 86.5)), 208, 224, (0, -45, 0))
    m4_12_y = make_bolt_mesh(2.0, 12.0, 3.5, 4.0, axis="Y")
    for sx in (110.0, 130.0):
        for sz in (80.0, 93.5):
            add_mesh(f"SpliceBolt_L_{int(sx)}_{int(sz)}", m4_12_y, C_ALU, make_tf(np.eye(3), (sx, -32.5, sz)), 218, 232, (0, -35, 0))
            add_mesh(f"SpliceBolt_R_{int(sx)}_{int(sz)}", m4_12_y, C_ALU, make_tf(rz(180), (sx, 32.5, sz)), 218, 232, (0, 35, 0))

    # 4x VSlot_Shelf + FC03 bracket + 4x bearing/tensioner retainers + 8x M4x10 V-slot bolts
    add_stl("Shelf_01A", "flat_frames_0support/CONV_01A_VSlot_Shelf.stl", C_SHELF, make_tf(rx(180), (0.0, -RAIL_Y, 74.0)), 222, 242, (0, -45, -18))
    add_stl("Shelf_01B", "flat_frames_0support/CONV_01B_VSlot_Shelf.stl", C_SHELF, make_tf(rx(180), (0.0, -RAIL_Y, 74.0)), 226, 246, (0, -45, -18))
    add_stl("Shelf_02A", "flat_frames_0support/CONV_02A_VSlot_Shelf.stl", C_SHELF, make_tf(rx(180), (0.0, RAIL_Y, 74.0)), 222, 242, (0, 45, -18))
    add_stl("Shelf_02B", "flat_frames_0support/CONV_02B_VSlot_Shelf.stl", C_SHELF, make_tf(rx(180), (0.0, RAIL_Y, 74.0)), 226, 246, (0, 45, -18))
    add_stl("FC03_Bracket", "flat_frames_0support/CONV_02B_FC03_Bracket.stl", C_SHELF, make_tf(rx(180), (0.0, RAIL_Y, 76.6)), 234, 252, (0, 55, 0))

    for vx in (64.0, 96.0, 144.0, 176.0):
        add_mesh(f"ShelfBolt_L_{int(vx)}", m4_10_z_neg, C_ALU, make_tf(rx(180), (vx, -VSLOT_Y, 74.0)), 240, 254, (0, 0, 35))
        add_mesh(f"ShelfBolt_R_{int(vx)}", m4_10_z_neg, C_ALU, make_tf(rx(180), (vx, VSLOT_Y, 74.0)), 240, 254, (0, 0, 35))

    add_stl("Ret_Drv_L", "flat_frames_0support/CONV_Drive_Bearing_Retainer.stl", C_SHELF, make_tf(rx(-90), (0.0, -25.5, DECK_Z)), 246, 264, (0, 40, 0))
    add_stl("Ret_Drv_R", "flat_frames_0support/CONV_Drive_Bearing_Retainer.stl", C_SHELF, make_tf(rx(90), (0.0, 25.5, DECK_Z)), 246, 264, (0, -40, 0))
    add_stl("Ret_Idl_L", "flat_frames_0support/CONV_Idler_Tensioner_Retainer.stl", C_SHELF, make_tf(rx(-90), (242.25, -25.5, DECK_Z)), 248, 266, (0, 40, 0))
    add_stl("Ret_Idl_R", "flat_frames_0support/CONV_Idler_Tensioner_Retainer.stl", C_SHELF, make_tf(rx(90), (242.25, 25.5, DECK_Z)), 248, 266, (0, -40, 0))

    # ==========================================================================
    # TRIN 3 (frames 270-420): Drivlinje (CONV_03 + NEMA17, 3-dels CONV_04/05,
    #                           Ø8x95 aksler, 4x 608ZZ, CONV_14, CONV_08A/B)
    # ==========================================================================
    bearing_608 = make_tube_y(11.0, 4.0, 7.0)
    shim_mesh = make_tube_y(5.5, 4.0, 1.5)
    collar_mesh = make_tube_y(8.0, 4.0, 8.0)
    shaft_mesh = make_cylinder_y(4.0, 95.0)
    coupler_mesh = make_cylinder_y(9.5, 25.0)
    nema17_mesh = make_nema17_mesh()
    m3_20_y = make_bolt_mesh(1.5, 20.0, 2.75, 3.0, axis="Y")
    m3_10_y = make_bolt_mesh(1.5, 10.0, 2.75, 3.0, axis="Y")

    # 4x 608ZZ bearings & 2x CONV_14 tensioners
    add_mesh("Bearing_Drv_L", bearing_608, C_STEEL, make_tf(np.eye(3), (0.0, -RAIL_Y, DECK_Z)), 272, 286, (0, -35, 0))
    add_mesh("Bearing_Drv_R", bearing_608, C_STEEL, make_tf(np.eye(3), (0.0, RAIL_Y, DECK_Z)), 272, 286, (0, 35, 0))
    add_stl("Slider_L", "dfm_0support/CONV_14_Tensioner_Slider_0Support.stl", C_TENSIONER, make_tf(rx(90), (CENTER_DIST, -25.5, DECK_Z)), 276, 290, (0, -40, 0))
    add_stl("Slider_R", "dfm_0support/CONV_14_Tensioner_Slider_0Support.stl", C_TENSIONER, make_tf(rx(-90), (CENTER_DIST, 25.5, DECK_Z)), 276, 290, (0, 40, 0))
    add_mesh("Bearing_Idl_L", bearing_608, C_STEEL, make_tf(np.eye(3), (CENTER_DIST, -RAIL_Y, DECK_Z)), 282, 296, (0, -35, 0))
    add_mesh("Bearing_Idl_R", bearing_608, C_STEEL, make_tf(np.eye(3), (CENTER_DIST, RAIL_Y, DECK_Z)), 282, 296, (0, 35, 0))

    # Helper for dynamic sprocket rotation during Trin 4 pulse & Trin 6 orbit
    def sprocket_phase_deg(frame: int) -> float:
        if 530 <= frame <= 570:
            return 15.0 * ease_in_out_cubic((frame - 530) / 40.0)
        if 570 < frame < 690:
            return 15.0
        if frame >= 690:
            # Start smoothly from 15 deg -> +60 deg (75 deg total = 2 full pitches) over Trin 6
            return 15.0 + 60.0 * ((frame - 690) / (TOTAL_FRAMES - 1 - 690))
        return 0.0

    # 3-piece Drive Sprocket CONV_04 (at X=0)
    def make_spr_dyn(x0: float, R_static: np.ndarray, y_off: float):
        def _fn(frame: int) -> np.ndarray:
            phi = sprocket_phase_deg(frame)
            return make_tf(ry(15.0 + phi) @ R_static, (x0, y_off, DECK_Z))
        return _fn

    add_stl("Sprocket_Drv_Hub", "split_sprockets_2pc/CONV_04_Drive_Sprocket_12T_CenterHub.stl", C_SPROCKET, make_tf(ry(15) @ rx(-90), (0.0, -5.8, DECK_Z)), 288, 308, (0, 0, 75), dynamic_fn=make_spr_dyn(0.0, rx(-90), -5.8))
    add_stl("Sprocket_Drv_L", "split_sprockets_2pc/CONV_04_Drive_Sprocket_12T_ToothDisc_L.stl", C_SPROCKET, make_tf(ry(15) @ rx(90), (0.0, -5.8, DECK_Z)), 294, 314, (0, -45, 50), dynamic_fn=make_spr_dyn(0.0, rx(90), -5.8))
    add_stl("Sprocket_Drv_R", "split_sprockets_2pc/CONV_04_Drive_Sprocket_12T_ToothDisc_R.stl", C_SPROCKET, make_tf(ry(15) @ rx(-90), (0.0, 5.8, DECK_Z)), 294, 314, (0, 45, 50), dynamic_fn=make_spr_dyn(0.0, rx(-90), 5.8))
    # 2x M3x20 clamp bolts on CONV_04 (R=16.2 at 45 & 225 deg)
    for b_idx, ang_b in enumerate((45.0, 225.0)):
        def make_clamp_dyn(x0: float, ang_deg: float):
            def _fn(frame: int) -> np.ndarray:
                phi = 15.0 + sprocket_phase_deg(frame)
                a = math.radians(ang_deg - phi)
                bx = x0 + 16.2 * math.cos(a)
                bz = DECK_Z + 16.2 * math.sin(a)
                return make_tf(np.eye(3), (bx, -8.0, bz))
            return _fn
        add_mesh(f"ClampBolt_Drv_{b_idx}", m3_20_y, C_ALU, make_tf(np.eye(3), (0.0, -8.0, DECK_Z)), 308, 322, (0, -35, 0), dynamic_fn=make_clamp_dyn(0.0, ang_b))

    # Drive shaft Ø8x95 + shim + DIN 705 A8 collar + coupler + CONV_03 + NEMA 17
    add_mesh("Shaft_Drive", shaft_mesh, C_STEEL, make_tf(np.eye(3), (0.0, 1.0, DECK_Z)), 314, 332, (0, 110, 0), metallic=0.85, roughness=0.2)
    add_mesh("Shim_Drive_R", shim_mesh, C_STEEL, make_tf(np.eye(3), (0.0, 33.25, DECK_Z)), 326, 338, (0, 40, 0))
    add_mesh("Collar_Drive_R", collar_mesh, C_ALU, make_tf(np.eye(3), (0.0, 38.0, DECK_Z)), 330, 342, (0, 55, 0))
    add_mesh("Coupler_Drive", coupler_mesh, C_ALU, make_tf(np.eye(3), (0.0, -48.0, DECK_Z)), 332, 346, (0, -55, 0), metallic=0.8, roughness=0.25)
    add_stl("Motor_Mount_03", "motor_mount_1pc/CONV_03_Motor_Mount_0Support.stl", C_MOTOR_MT, make_tf(rx(-90), (0.0, -73.5, DECK_Z)), 338, 356, (0, -90, 0))
    add_mesh("NEMA17_Stepper", nema17_mesh, C_DARK_METAL, make_tf(np.eye(3), (0.0, -93.5, DECK_Z)), 346, 366, (0, -110, 0), metallic=0.45, roughness=0.42)
    for mx in (-15.5, 15.5):
        for mz in (-15.5, 15.5):
            add_mesh(f"MotorM3_{int(mx)}_{int(mz)}", m3_10_y, C_ALU, make_tf(rz(180), (mx, -67.0, DECK_Z + mz)), 356, 368, (0, 35, 0))

    # 3-piece Idler Sprocket CONV_05 (at X=240) + Idler shaft + shim + collar + CONV_08A/B
    add_stl("Sprocket_Idl_Hub", "split_sprockets_2pc/CONV_05_Idler_Sprocket_12T_CenterHub.stl", C_SPROCKET, make_tf(ry(15) @ rx(-90), (CENTER_DIST, -5.8, DECK_Z)), 358, 376, (0, 0, 75), dynamic_fn=make_spr_dyn(CENTER_DIST, rx(-90), -5.8))
    add_stl("Sprocket_Idl_L", "split_sprockets_2pc/CONV_05_Idler_Sprocket_12T_ToothDisc_L.stl", C_SPROCKET, make_tf(ry(15) @ rx(90), (CENTER_DIST, -5.8, DECK_Z)), 362, 380, (0, -45, 50), dynamic_fn=make_spr_dyn(CENTER_DIST, rx(90), -5.8))
    add_stl("Sprocket_Idl_R", "split_sprockets_2pc/CONV_05_Idler_Sprocket_12T_ToothDisc_R.stl", C_SPROCKET, make_tf(ry(15) @ rx(-90), (CENTER_DIST, 5.8, DECK_Z)), 362, 380, (0, 45, 50), dynamic_fn=make_spr_dyn(CENTER_DIST, rx(-90), 5.8))
    for b_idx, ang_b in enumerate((45.0, 225.0)):
        add_mesh(f"ClampBolt_Idl_{b_idx}", m3_20_y, C_ALU, make_tf(np.eye(3), (CENTER_DIST, -8.0, DECK_Z)), 374, 386, (0, -35, 0), dynamic_fn=make_clamp_dyn(CENTER_DIST, ang_b))

    add_mesh("Shaft_Idler", shaft_mesh, C_STEEL, make_tf(np.eye(3), (CENTER_DIST, 5.5, DECK_Z)), 376, 392, (0, -110, 0), metallic=0.85, roughness=0.2)
    add_mesh("Shim_Idl_L", shim_mesh, C_STEEL, make_tf(np.eye(3), (CENTER_DIST, -33.25, DECK_Z)), 384, 396, (0, -40, 0))
    add_mesh("Collar_Idl_L", collar_mesh, C_ALU, make_tf(np.eye(3), (CENTER_DIST, -38.0, DECK_Z)), 388, 400, (0, -55, 0))

    def enc_dyn_disc(frame: int) -> np.ndarray:
        phi = sprocket_phase_deg(frame)
        return make_tf(ry(phi) @ rx(90), (CENTER_DIST, 54.0, DECK_Z))

    def enc_dyn_col(frame: int) -> np.ndarray:
        phi = sprocket_phase_deg(frame)
        return make_tf(ry(phi) @ rx(90), (CENTER_DIST, 44.5, DECK_Z))

    add_stl("Encoder_Collar_08B", "dfm_0support/CONV_08B_Clamping_Collar.stl", C_MOTOR_MT, make_tf(rx(90), (CENTER_DIST, 44.5, DECK_Z)), 394, 410, (0, 50, 0), dynamic_fn=enc_dyn_col)
    add_stl("Encoder_Disc_08A", "dfm_0support/CONV_08A_Encoder_Disc.stl", C_ENCODER, make_tf(rx(90), (CENTER_DIST, 54.0, DECK_Z)), 400, 418, (0, 65, 0), dynamic_fn=enc_dyn_disc)

    # ==========================================================================
    # TRIN 4 (frames 420-570): 44x CONV_06_Chain_Link_Nylon175 + 44x Ø1.75 mm pins
    # ==========================================================================
    pins_t0, _ = solve_chain_loop_continuous(0.0)
    # Raw pin spans Y = -24.8..21.8 before one-sided staking at -Y.
    nylon_pin_mesh = make_cylinder_y(0.875, 46.6, resolution=16)
    # Use the same nominal formed head as the OCCT assembly check. Keep the
    # raw-stock origin so the stop stays fixed when the mesh is exchanged.
    from conveyor_rev_n_check import nylon_pin
    vertices, faces = nylon_pin().tessellate(.02, .15)
    seated_pin = pv.PolyData(
        np.array([tuple(v) for v in vertices]) + [0, 1.5, 0],
        np.column_stack((np.full(len(faces), 3), faces)),
    )

    # Precompute continuous chain trajectory cache for frames >= 530
    chain_cache: dict[int, list[tuple[float, float]]] = {}

    def get_pins(frame: int) -> list[tuple[float, float]]:
        phi = sprocket_phase_deg(frame)
        key = round(phi * 1000)
        if key not in chain_cache:
            chain_cache[key], _ = solve_chain_loop_continuous(phi)
        return chain_cache[key]

    for i in range(N_LINKS):
        M_link0, (nx0, nz0) = chain_link_pose(pins_t0, i)
        t_lk0 = 424 + i * 2
        t_lk1 = t_lk0 + 12

        def make_link_dyn(idx: int):
            def _fn(frame: int) -> np.ndarray:
                pins_now = get_pins(frame)
                M_now, _ = chain_link_pose(pins_now, idx)
                return M_now
            return _fn

        link_col = C_CHAIN if (i % 2 == 0) else "#fb923c"
        add_stl(
            f"ChainLink_{i:02d}",
            "nylon_175_belt/CONV_06_Chain_Link_Nylon175.stl",
            link_col,
            M_link0,
            t_lk0,
            t_lk1,
            (55.0 * nx0, 0.0, 55.0 * nz0),
            dynamic_fn=make_link_dyn(i),
        )

        px0, pz0 = pins_t0[i]
        t_pn0 = t_lk0 + 6
        t_pn1 = t_pn0 + 10

        def make_pin_dyn(idx: int):
            def _fn(frame: int) -> np.ndarray:
                pins_now = get_pins(frame)
                px, pz = pins_now[idx]
                return make_tf(np.eye(3), (px, -1.5, pz))
            return _fn

        add_mesh(
            f"NylonPin_{i:02d}",
            nylon_pin_mesh,
            C_NYLON_PIN,
            make_tf(np.eye(3), (px0, -1.5, pz0)),
            t_pn0,
            t_pn1,
            (0.0, -55.0, 0.0),
            metallic=0.05,
            roughness=0.55,
            dynamic_fn=make_pin_dyn(i),
        )
        parts[-1].seated_mesh = seated_pin

    # ==========================================================================
    # TRIN 5 (frames 570-690): EBox (CONV_09 + CONV_13A/B), Gantry (CONV_07),
    #                           Chute (CONV_10A/B/C) & 5x Pucks (CONV_12A/B + M6)
    # ==========================================================================
    # EBox rises from -100mm after lid+runners drop onto it (avoids clipping return chain!)
    def ebox_rise_z(frame: int) -> float:
        if frame < 596:
            return -100.0
        if frame < 618:
            return -100.0 * (1.0 - ease_out_cubic((frame - 596) / 22.0))
        return 0.0

    def ebox_dyn(frame: int) -> np.ndarray:
        return make_tf(np.eye(3), (GANTRY_X, 0.0, ebox_rise_z(frame)))

    def lid_dyn(frame: int) -> np.ndarray:
        dz_rel = 0.0
        if frame < 598:
            dz_rel = 45.0 * (1.0 - ease_out_cubic((frame - 582) / 16.0))
        return make_tf(ry(180), (GANTRY_X, 0.0, 34.0 + ebox_rise_z(frame) + dz_rel))

    def make_runner_dyn(y_val: float):
        def _fn(frame: int) -> np.ndarray:
            dz_rel = 0.0
            if frame < 602:
                dz_rel = 35.0 * (1.0 - ease_out_cubic((frame - 588) / 14.0))
            return make_tf(rz(180), (GANTRY_X, y_val, 34.0 + ebox_rise_z(frame) + dz_rel))
        return _fn

    add_stl("EBox_09", "dfm_0support/CONV_09_Electronics_Box_0Support.stl", C_EBOX, make_tf(np.eye(3), (GANTRY_X, 0.0, 0.0)), 572, 586, (0, -70, 0), dynamic_fn=ebox_dyn)
    add_stl("Lid_13A", "dfm_0support/CONV_13A_Lid_Plate.stl", C_LID, make_tf(ry(180), (GANTRY_X, 0.0, 34.0)), 582, 598, (0, 0, 0), dynamic_fn=lid_dyn)
    add_stl("Runner_L", "dfm_0support/CONV_13B_Glide_Runner.stl", C_SPLICE, make_tf(rz(180), (GANTRY_X, -18.8, 34.0)), 588, 602, (0, 0, 0), dynamic_fn=make_runner_dyn(-18.8))
    add_stl("Runner_R", "dfm_0support/CONV_13B_Glide_Runner.stl", C_SPLICE, make_tf(rz(180), (GANTRY_X, 18.8, 34.0)), 588, 602, (0, 0, 0), dynamic_fn=make_runner_dyn(18.8))

    # Sensor Gantry CONV_07
    add_stl("Sensor_Gantry_07", "dfm_0support/CONV_07_Sensor_Gantry_0Support.stl", C_GANTRY, make_tf(ry(90), (GANTRY_X, 0.0, DECK_Z + 7.5)), 608, 634, (0, 0, 140))

    # Sorting Chute CONV_10A/B/C
    add_stl("Chute_Bracket_L", "dfm_0support/CONV_10B_Mount_Bracket_L.stl", C_SHELF, make_tf(rx(90), (271.5, -32.5, 97.0)), 626, 642, (0, -45, 0))
    add_stl("Chute_Bracket_R", "dfm_0support/CONV_10C_Mount_Bracket_R.stl", C_SHELF, make_tf(rx(-90), (271.5, 32.5, 97.0)), 626, 642, (0, 45, 0))
    add_stl("Chute_Body_10A", "dfm_0support/CONV_10A_Chute_Body.stl", C_CHUTE, make_tf(ry(22), (293.951, 0.0, 85.346)), 634, 654, (75, 0, 35))

    # 5x 2-Piece Pucks (CONV_12A + DIN 9021 M6 washer + CONV_12B cap) advancing smoothly in Trin 6!
    puck_x0 = [25.0, 65.0, 105.0, 145.0, 185.0]
    washer_m6 = make_tube_y(9.0, 3.2, 1.6)
    # Rotate washer tube from Y-normal to Z-normal (cylinder along Z)
    washer_m6.rotate_x(90.0, inplace=True)

    ref_pin_x0 = pins_t0[10][0]  # Upper-span reference pin at t=0 (X = 60.0 mm)

    def eval_puck_xz(x_start: float, frame: int) -> tuple[float, float]:
        """Track exact polygonal belt travel & slat surface elevation under each puck."""
        pins_now = get_pins(frame)
        dx_belt = pins_now[10][0] - ref_pin_x0
        xp = x_start + dx_belt
        # Find top-span link under xp (upper span has ux > 0.5 and mz > DECK_Z + 15)
        best_z = 115.178
        best_d = 1e9
        for idx_l in range(N_LINKS):
            x0, z0 = pins_now[idx_l]
            x1, z1 = pins_now[(idx_l + 1) % N_LINKS]
            if x1 > x0 and z0 > DECK_Z + 15.0 and z1 > DECK_Z + 15.0:
                mx_l = 0.5 * (x0 + x1)
                d = abs(xp - mx_l)
                if d < best_d:
                    best_d = d
                    seg = math.hypot(x1 - x0, z1 - z0)
                    ux, uz = (x1 - x0) / seg, (z1 - z0) / seg
                    nz = ux
                    # Slat top is at local z = +3.0 above link origin (origin is +1.2*n above chord)
                    best_z = 0.5 * (z0 + z1) + (1.2 + 3.0) * nz
        return xp, best_z

    for k, xk in enumerate(puck_x0):
        col_p = PUCK_COLORS[k % len(PUCK_COLORS)]
        tp0 = 644 + k * 5

        def make_puck_dyn(x_start: float, R_p: np.ndarray, dz_p: float):
            def _fn(frame: int) -> np.ndarray:
                xp, zp = eval_puck_xz(x_start, frame)
                return make_tf(R_p, (xp, 0.0, zp + dz_p))
            return _fn

        _, zp0 = eval_puck_xz(xk, 0)
        add_stl(
            f"Puck_Body_{k}",
            "dfm_0support/CONV_12A_Puck_Body.stl",
            col_p,
            make_tf(np.eye(3), (xk, 0.0, zp0)),
            tp0,
            tp0 + 12,
            (0, 0, 90),
            dynamic_fn=make_puck_dyn(xk, np.eye(3), 0.0),
        )
        add_mesh(
            f"Puck_Washer_{k}",
            washer_m6,
            C_STEEL,
            make_tf(np.eye(3), (xk, 0.0, zp0 + 11.8)),
            tp0 + 6,
            tp0 + 16,
            (0, 0, 60),
            dynamic_fn=make_puck_dyn(xk, np.eye(3), 11.8),
        )
        add_stl(
            f"Puck_Cap_{k}",
            "dfm_0support/CONV_12B_Puck_Cap.stl",
            col_p,
            make_tf(rx(180), (xk, 0.0, zp0 + 18.0)),
            tp0 + 11,
            tp0 + 21,
            (0, 0, 60),
            dynamic_fn=make_puck_dyn(xk, rx(180), 18.0),
        )

    return parts


# ------------------------------------------------------------------------------
# CAMERA CHOREOGRAPHY (Smooth keyframes across 0..840)
# ------------------------------------------------------------------------------
CAMERA_KEYS = [
    # (frame, az_deg, el_deg, dist_mm, target_xyz) — continuous across all transitions
    (0,    -55.0, 24.0, 520.0, (120.0, 0.0, 36.0)),
    (119,  -40.0, 26.0, 500.0, (120.0, 0.0, 50.0)),
    (260,  -35.0, 27.0, 510.0, (120.0, 0.0, 74.0)),
    (285,  -125.0, 21.0, 390.0, (20.0, -35.0, 82.0)),   # Smooth pan to Drive + CONV_03 close-up
    (355,  -118.0, 22.0, 390.0, (15.0, -35.0, 82.0)),
    (385,   42.0, 22.0, 370.0, (230.0, 15.0, 82.0)),    # Smooth pan to Idler + CONV_08 encoder close-up
    (412,   45.0, 22.0, 370.0, (235.0, 15.0, 82.0)),
    (434,  -84.0, 14.0, 500.0, (120.0, 0.0, 82.0)),     # Smooth pan to side view for 44-link chain wrap
    (560,  -66.0, 20.0, 510.0, (120.0, 0.0, 82.0)),
    (582,  -48.0, 24.0, 530.0, (135.0, 0.0, 72.0)),     # Smooth transition to EBox, Gantry, Chute & Pucks
    (690,  -42.0, 26.0, 540.0, (135.0, 0.0, 76.0)),     # 360 deg orbit start
    (839,  318.0, 26.0, 540.0, (135.0, 0.0, 76.0)),     # 360 deg orbit end
]


def eval_camera(frame: int) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    seg_idx = len(CAMERA_KEYS) - 2
    for i in range(len(CAMERA_KEYS) - 1):
        if CAMERA_KEYS[i][0] <= frame <= CAMERA_KEYS[i + 1][0]:
            seg_idx = i
            break
    f0, az0, el0, d0, t0 = CAMERA_KEYS[seg_idx]
    f1, az1, el1, d1, t1 = CAMERA_KEYS[seg_idx + 1]
    u = (frame - f0) / max(1, (f1 - f0))
    # Linear azimuth in Trin 6 so 360° orbit has constant angular speed; smooth elsewhere
    s = u if f0 >= 690 else ease_in_out_cubic(u)
    az = lerp(az0, az1, s)
    el = lerp(el0, el1, s)
    dist = lerp(d0, d1, s)
    tgt = (lerp(t0[0], t1[0], s), lerp(t0[1], t1[1], s), lerp(t0[2], t1[2], s))
    az_r, el_r = math.radians(az), math.radians(el)
    pos = (
        tgt[0] + dist * math.cos(el_r) * math.cos(az_r),
        tgt[1] + dist * math.cos(el_r) * math.sin(az_r),
        tgt[2] + dist * math.sin(el_r),
    )
    return pos, tgt


# ------------------------------------------------------------------------------
# DANISH HUD OVERLAY (Pillow)
# ------------------------------------------------------------------------------
STEPS_HUD = [
    (0,   120, 1, "1. Bundramme",       "Trin 1 · Bundramme (2020-profiler & ben)",
     "2× 2020-profil (188 mm) + 2× CONV_11 støtteben + 8× M4×10"),
    (120, 270, 2, "2. Sidevanger",      "Trin 2 · Sidevanger, lasker & tværstivere",
     "CONV_01A/B & 02A/B (svalehale) · 2× laske (4× M4) · 4× VSlot_Shelf · 2× CONV_15"),
    (270, 420, 3, "3. Drivlinje",       "Trin 3 · Drivlinje, 3-delte kædehjul & encoder",
     "CONV_03 + NEMA 17 · CONV_04/05 (M3×20) · Ø8×95 aksler · 4× 608ZZ · CONV_14 · CONV_08A/B"),
    (420, 570, 4, "4. Kædebånd",        "Trin 4 · Kædebånd & 1,75 mm nylontråd",
     "44× CONV_06 kædeled langs solve_chain_loop() · Ø1,75 × 46,60 mm til stop · varmenit kun ved −Y"),
    (570, 690, 5, "5. Moduler & Pucks", "Trin 5 · Elektronikboks, portal, sliske & pucks",
     "CONV_09 + CONV_13A/B låg · CONV_07 sensorportal · CONV_10A/B/C · 5× CONV_12A/B pucks"),
    (690, 840, 6, "6. 360° Orbit",      "Trin 6 · Komplet samlet transportbånd (360° orbit)",
     "Rev M 0-Support · 300 mm modulært kædetransportbånd i fuld drift"),
]


class HudRenderer:
    def __init__(self) -> None:
        self.f_badge = ImageFont.truetype(FONT_BOLD, 13)
        self.f_title = ImageFont.truetype(FONT_BOLD, 24)
        self.f_sub = ImageFont.truetype(FONT_REG, 15)
        self.f_pill = ImageFont.truetype(FONT_BOLD, 13)
        self.f_time = ImageFont.truetype(FONT_BOLD, 14)

    def apply(self, rgb_arr: np.ndarray, frame: int) -> Image.Image:
        img = Image.fromarray(rgb_arr).convert("RGBA")
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        cur = STEPS_HUD[-1]
        for st in STEPS_HUD:
            if st[0] <= frame < st[1]:
                cur = st
                break
        f0, f1, step_num, _, title, subtitle = cur

        badge_txt = "AAMS PAKKE 2 · REV M 0-SUPPORT"
        bb_badge = draw.textbbox((0, 0), badge_txt, font=self.f_badge)
        bb_title = draw.textbbox((0, 0), title, font=self.f_title)
        bb_sub = draw.textbbox((0, 0), subtitle, font=self.f_sub)
        badge_w = (bb_badge[2] - bb_badge[0]) + 22
        card_w = max(680, (bb_title[2] - bb_title[0]) + 36, (bb_sub[2] - bb_sub[0]) + 36, badge_w + 36)
        card_w = min(card_w, WIDTH - 48)

        # Top-left HUD card (dynamically sized to never clip text)
        card_x0, card_y0, card_x1, card_y1 = 24, 20, 24 + card_w, 126
        draw.rounded_rectangle((card_x0, card_y0, card_x1, card_y1), radius=12, fill=(11, 17, 32, 210), outline=(16, 185, 129, 140), width=2)
        draw.rounded_rectangle((card_x0 + 16, card_y0 + 12, card_x0 + 16 + badge_w, card_y0 + 34), radius=6, fill=(16, 185, 129, 45), outline=(16, 185, 129, 180), width=1)
        draw.text((card_x0 + 27, card_y0 + 15), badge_txt, font=self.f_badge, fill=(52, 211, 153, 255))
        draw.text((card_x0 + 16, card_y0 + 42), title, font=self.f_title, fill=(248, 250, 252, 255))
        draw.text((card_x0 + 16, card_y0 + 76), subtitle, font=self.f_sub, fill=(148, 163, 184, 255))

        # Bottom timeline bar
        bar_x0, bar_y0, bar_x1, bar_y1 = 24, HEIGHT - 66, WIDTH - 24, HEIGHT - 18
        draw.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=10, fill=(11, 17, 32, 215), outline=(51, 65, 85, 180), width=1)

        n_steps = len(STEPS_HUD)
        pills_w = (bar_x1 - bar_x0 - 110)
        seg_w = pills_w / n_steps
        for idx, (_, _, s_num, short_lbl, _, _) in enumerate(STEPS_HUD):
            sx0 = bar_x0 + 10 + idx * seg_w
            sx1 = sx0 + seg_w - 8
            sy0, sy1 = bar_y0 + 8, bar_y0 + 32
            if s_num < step_num:
                fill_c = (16, 185, 129, 75)
                out_c = (16, 185, 129, 180)
                txt_c = (167, 243, 208, 255)
            elif s_num == step_num:
                fill_c = (6, 182, 212, 195)
                out_c = (103, 232, 249, 255)
                txt_c = (11, 17, 32, 255)
            else:
                fill_c = (30, 41, 59, 170)
                out_c = (71, 85, 105, 160)
                txt_c = (148, 163, 184, 255)
            draw.rounded_rectangle((sx0, sy0, sx1, sy1), radius=6, fill=fill_c, outline=out_c, width=1)
            draw.text((sx0 + 10, sy0 + 4), short_lbl, font=self.f_pill, fill=txt_c)

        # Progress track & timecode
        prog_x0, prog_x1 = bar_x0 + 12, bar_x1 - 98
        prog_y0, prog_y1 = bar_y1 - 10, bar_y1 - 5
        draw.rounded_rectangle((prog_x0, prog_y0, prog_x1, prog_y1), radius=2, fill=(51, 65, 85, 220))
        frac = frame / max(1, TOTAL_FRAMES - 1)
        draw.rounded_rectangle((prog_x0, prog_y0, prog_x0 + max(4, (prog_x1 - prog_x0) * frac), prog_y1), radius=2, fill=(16, 185, 129, 255))

        sec_cur = frame / FPS
        sec_tot = TOTAL_FRAMES / FPS
        draw.text((bar_x1 - 86, bar_y0 + 15), f"{sec_cur:04.1f}s / {sec_tot:02.0f}s", font=self.f_time, fill=(203, 213, 225, 255))

        return Image.alpha_composite(img, overlay).convert("RGB")


# ------------------------------------------------------------------------------
# RENDER & ENCODE PIPELINE
# ------------------------------------------------------------------------------
def build_floor_grid() -> pv.PolyData:
    lines = []
    for x in range(-60, 381, 30):
        lines.append(pv.Line((x, -160, -0.3), (x, 160, -0.3)))
    for y in range(-150, 151, 30):
        lines.append(pv.Line((-60, y, -0.3), (380, y, -0.3)))
    grid = lines[0]
    for ln in lines[1:]:
        grid = grid.merge(ln)
    return grid


def render_video(out_web: Path, out_guide: Path, out_poster: Path) -> None:
    t_begin = time.time()
    parts = build_parts()
    hud = HudRenderer()

    pl = pv.Plotter(off_screen=True, window_size=(WIDTH, HEIGHT))
    pl.set_background(BG_HEX)
    pl.enable_lightkit()
    pl.add_light(pv.Light(position=(350.0, -450.0, 480.0), focal_point=(120.0, 0.0, 75.0), intensity=0.55, color="#ffffff"))
    pl.add_light(pv.Light(position=(-220.0, 380.0, 320.0), focal_point=(120.0, 0.0, 75.0), intensity=0.35, color="#bae6fd"))
    pl.camera.view_angle = 35.0
    pl.camera.clipping_range = (20.0, 3000.0)

    # Subtle engineering reference floor grid
    pl.add_mesh(build_floor_grid(), color="#1e293b", line_width=1.0, opacity=0.7)

    out_web.parent.mkdir(parents=True, exist_ok=True)
    out_guide.parent.mkdir(parents=True, exist_ok=True)
    out_poster.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="p2_asm_frames_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        poster_frame = 725  # Clean hero angle inside Trin 6
        for frame in range(TOTAL_FRAMES):
            for p in parts:
                if frame < p.t_start:
                    continue
                if p.seated_mesh is not None and frame == p.t_end + 2:
                    pl.remove_actor(p.actor, render=False)
                    p.actor = None
                    p.mesh = p.seated_mesh
                if p.actor is None:
                    p.actor = pl.add_mesh(
                        p.mesh,
                        color=p.color,
                        smooth_shading=True,
                        split_sharp_edges=True,
                        feature_angle=35.0,
                        ambient=0.18,
                        diffuse=0.82,
                        specular=p.specular,
                        specular_power=24.0,
                    )
                M_target = p.dynamic_fn(frame) if p.dynamic_fn is not None else p.base_tf
                if frame < p.t_end:
                    u = ease_out_cubic((frame - p.t_start) / max(1, p.t_end - p.t_start))
                    M_cur = M_target.copy()
                    M_cur[:3, 3] = M_target[:3, 3] + (1.0 - u) * np.asarray(p.delta, dtype=float)
                else:
                    M_cur = M_target
                p.actor.user_matrix = M_cur

            cam_pos, cam_tgt = eval_camera(frame)
            pl.camera.position = cam_pos
            pl.camera.focal_point = cam_tgt
            pl.camera.up = (0.0, 0.0, 1.0)
            pl.camera.clipping_range = (20.0, 3000.0)
            pl.render()

            rgb = pl.screenshot(return_img=True)
            final_img = hud.apply(rgb, frame)
            frame_png = tmp_path / f"frame_{frame:04d}.png"
            final_img.save(frame_png)
            if frame == poster_frame:
                final_img.save(out_poster)

            if (frame + 1) % 120 == 0 or frame == TOTAL_FRAMES - 1:
                print(f"  Rendered frame {frame + 1}/{TOTAL_FRAMES} ({time.time() - t_begin:.1f}s)")

        pl.close()

        cmd = [
            FFMPEG_BIN,
            "-y",
            "-framerate", str(FPS),
            "-i", str(tmp_path / "frame_%04d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "20",
            "-movflags", "+faststart",
            str(out_web),
        ]
        print("Encoding MP4 via FFmpeg...")
        subprocess.run(cmd, check=True)
        shutil.copy2(out_web, out_guide)

    dt = time.time() - t_begin
    print(f"Done in {dt:.1f}s -> {out_web} ({out_web.stat().st_size / 1024:.1f} KB)")
    print(f"Copied -> {out_guide}")
    print(f"Poster -> {out_poster} ({out_poster.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate AAMS Pakke 2 Rev M 0-Support 3D assembly video.")
    parser.add_argument("--web-out", type=Path, default=OUT_WEB_MP4)
    parser.add_argument("--guide-out", type=Path, default=OUT_GUIDE_MP4)
    parser.add_argument("--poster-out", type=Path, default=OUT_POSTER_PNG)
    args = parser.parse_args()
    render_video(args.web_out, args.guide_out, args.poster_out)


if __name__ == "__main__":
    main()
