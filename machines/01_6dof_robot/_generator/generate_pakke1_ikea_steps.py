#!/usr/bin/env python3
"""
AAMS Pakke 1: Generator for 10 IKEA-Stil Isometriske Samletrin-Illustrationer (Rev I)
=====================================================================================
Genererer 10 knivskarpe OpenCASCADE 8.0 B-Rep HLR isometriske eksploderede samletrin
(pakke1_ikea_step_01.png .. pakke1_ikea_step_10.png i 300 DPI) for 01_6dof_robot (Rev I):
  - Dæmpet teknisk grå kontekst-geometri for allerede monterede dele
  - Fremhævet marineblå/cyan/orange geometri med hvid kontur-glorie for nye dele i hvert trin
  - 100 % tandhjulsfrit Size-S Rinnegan 3-akse håndled (J4_RINNEGAN_ROLL, J5_RINNEGAN_WRIST,
    J6_QUICK_CHANGE Quarter-Turn bajonet + radial M3x6) samt 6704ZZ/625ZZ stålkuglelejer
  - Dedikeret IKEA Detalje-Lup + RIGTIGT (✓) vs. FORKERT (✗) infoboks i højre side af hvert panel
"""

from __future__ import annotations
import math
from pathlib import Path
import shutil
import sys

import build123d as bd
from build123d import BuildPart, BuildSketch, Plane, Box, Cylinder, RegularPolygon, Locations, Pos, Rot, Mode, extrude
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle as MplCircle, FancyBboxPatch, FancyArrowPatch, Rectangle, Wedge
import numpy as np

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
OUT_DIR = ROOT_DIR / "05_assembly_guide" / "images" / "ikea_steps"
ART_DIR = Path("/home/aso/.gemini/antigravity/brain/7dbc3cd6-dfb5-4ebc-b9fe-7a35a8026d3a")

sys.path.insert(0, str(GEN_DIR))
from generate_pakke1_occt_cad import generate_all_pakke1_occt  # noqa: E402
from verify_pakke1_interferences import _rotate_solid_around, _make_shcs_solid  # noqa: E402


# ==============================================================================
# 1. 3D -> 2D PROJEKTIONS-MATEMATIK & OPENCASCADE HLR TIL MATPLOTLIB
# ==============================================================================
def compute_camera_basis(
    cam_origin: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up_vec: tuple[float, float, float] = (0.0, 1.0, 0.0),
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    p_cam = np.array(cam_origin, dtype=float)
    p_tgt = np.array(look_at, dtype=float)
    up = np.array(up_vec, dtype=float)
    n_vec = p_cam - p_tgt
    n_vec = n_vec / np.linalg.norm(n_vec)
    u_vec = np.cross(up, n_vec)
    u_vec = u_vec / np.linalg.norm(u_vec)
    v_vec = np.cross(n_vec, u_vec)
    return p_tgt, u_vec, v_vec, n_vec


def proj_3d(
    pt: tuple[float, float, float],
    p_tgt: np.ndarray,
    u_vec: np.ndarray,
    v_vec: np.ndarray,
) -> tuple[float, float]:
    d = np.array(pt, dtype=float) - p_tgt
    return float(np.dot(d, u_vec)), float(np.dot(d, v_vec))


def extract_hlr_polylines(
    shape: bd.Shape,
    cam_origin: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up_vec: tuple[float, float, float] = (0.0, 1.0, 0.0),
    sample_step_mm: float = 0.8,
) -> list[np.ndarray]:
    vis_edges, _ = shape.project_to_viewport(
        cam_origin, viewport_up=up_vec, look_at=look_at
    )
    polylines: list[np.ndarray] = []
    for edge in vis_edges:
        length = edge.length
        if length < 1e-3:
            continue
        n_pts = max(2, min(80, int(math.ceil(length / sample_step_mm)) + 1))
        ts = np.linspace(0.0, 1.0, n_pts)
        pts = np.array([[edge.position_at(float(t)).X, edge.position_at(float(t)).Y] for t in ts])
        polylines.append(pts)
    return polylines


def plot_polylines(
    ax: plt.Axes,
    polylines: list[np.ndarray],
    color: str,
    lw: float,
    zorder: int,
    halo_lw: float | None = None,
    alpha: float = 1.0,
) -> None:
    if halo_lw is not None and polylines:
        for pts in polylines:
            ax.plot(
                pts[:, 0],
                pts[:, 1],
                color="white",
                lw=halo_lw,
                solid_capstyle="round",
                solid_joinstyle="round",
                zorder=zorder - 1,
            )
    for pts in polylines:
        ax.plot(
            pts[:, 0],
            pts[:, 1],
            color=color,
            lw=lw,
            alpha=alpha,
            solid_capstyle="round",
            solid_joinstyle="round",
            zorder=zorder,
        )


def draw_explosion_arrow_3d(
    ax: plt.Axes,
    p_start_3d: tuple[float, float, float],
    p_end_3d: tuple[float, float, float],
    p_tgt: np.ndarray,
    u_vec: np.ndarray,
    v_vec: np.ndarray,
    color: str = "#EA580C",
    dashed: bool = True,
    lw: float = 1.4,
    zorder: int = 25,
) -> None:
    x0, y0 = proj_3d(p_start_3d, p_tgt, u_vec, v_vec)
    x1, y1 = proj_3d(p_end_3d, p_tgt, u_vec, v_vec)
    if dashed:
        ax.plot(
            [x0, x1],
            [y0, y1],
            linestyle=(0, (3, 2)),
            color=color,
            lw=lw * 0.85,
            zorder=zorder - 1,
        )
        xm = x0 + 0.65 * (x1 - x0)
        ym = y0 + 0.65 * (y1 - y0)
        arrow_tip = FancyArrowPatch(
            (xm, ym),
            (x1, y1),
            arrowstyle="-|>,head_length=6.0,head_width=3.5",
            color=color,
            lw=lw * 1.15,
            zorder=zorder + 1,
        )
        ax.add_patch(arrow_tip)
    else:
        arrow = FancyArrowPatch(
            (x0, y0),
            (x1, y1),
            arrowstyle="-|>,head_length=5.5,head_width=3.2",
            color=color,
            lw=lw,
            zorder=zorder,
        )
        ax.add_patch(arrow)


def draw_callout_3d(
    ax: plt.Axes,
    anchor_3d: tuple[float, float, float],
    offset_2d: tuple[float, float],
    label: str,
    p_tgt: np.ndarray,
    u_vec: np.ndarray,
    v_vec: np.ndarray,
    bg_color: str = "#0F172A",
    text_color: str = "white",
    border_color: str = "#0284C7",
    fontsize: float = 7.8,
    zorder: int = 40,
) -> None:
    ax_x, ax_y = proj_3d(anchor_3d, p_tgt, u_vec, v_vec)
    bx = ax_x + offset_2d[0]
    by = ax_y + offset_2d[1]
    ax.plot([ax_x, bx], [ax_y, by], color="white", lw=2.4, zorder=zorder - 2)
    ax.plot([ax_x, bx], [ax_y, by], color=bg_color, lw=1.0, zorder=zorder - 1)
    ax.scatter([ax_x], [ax_y], s=18, color=border_color, edgecolors="white", linewidths=0.8, zorder=zorder)
    ax.text(
        bx,
        by,
        label,
        fontsize=fontsize,
        fontweight="bold",
        color=text_color,
        ha="center",
        va="center",
        zorder=zorder + 1,
        bbox=dict(
            boxstyle="round,pad=0.26,rounding_size=0.42",
            facecolor=bg_color,
            edgecolor=border_color,
            linewidth=1.3,
        ),
    )


def create_ikea_figure() -> tuple[plt.Figure, plt.Axes, plt.Axes]:
    fig = plt.figure(figsize=(11.2, 4.45), dpi=300, facecolor="white")
    ax_main = fig.add_axes([0.008, 0.015, 0.635, 0.880], facecolor="white")
    ax_info = fig.add_axes([0.652, 0.025, 0.340, 0.950], facecolor="#F8FAFC")
    ax_main.set_aspect("equal")
    ax_main.axis("off")
    ax_info.set_xlim(0, 100)
    ax_info.set_ylim(0, 100)
    ax_info.axis("off")
    rect = FancyBboxPatch(
        (1.0, 1.0),
        98.0,
        98.0,
        boxstyle="round,pad=0.3,rounding_size=3.0",
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        linewidth=1.3,
        zorder=1,
    )
    ax_info.add_patch(rect)
    return fig, ax_main, ax_info


def draw_step_badge(ax_main: plt.Axes, step_num: int, title_short: str) -> None:
    fig = ax_main.figure
    fig.text(
        0.012,
        0.945,
        f"TRIN {step_num}",
        fontsize=11.8,
        fontweight="bold",
        color="white",
        ha="left",
        va="center",
        zorder=60,
        bbox=dict(
            boxstyle="round,pad=0.30,rounding_size=0.35",
            facecolor="#0F172A",
            edgecolor="#EA580C",
            linewidth=1.5,
        ),
    )
    x_title = 0.095 if step_num < 10 else 0.104
    fig.text(
        x_title,
        0.945,
        title_short,
        fontsize=9.2,
        fontweight="bold",
        color="#0F172A",
        ha="left",
        va="center",
        zorder=60,
    )


def draw_info_header(ax_info: plt.Axes, title: str, subtitle: str = "") -> None:
    hdr = FancyBboxPatch(
        (3.0, 86.5),
        94.0,
        10.5,
        boxstyle="round,pad=0.2,rounding_size=2.0",
        facecolor="#0F172A",
        edgecolor="none",
        zorder=2,
    )
    ax_info.add_patch(hdr)
    fs_title = 6.6 if len(title) > 45 else 7.0
    ax_info.text(
        50.0,
        93.0 if subtitle else 91.7,
        title,
        fontsize=fs_title,
        fontweight="bold",
        color="white",
        ha="center",
        va="center",
        zorder=3,
    )
    if subtitle:
        ax_info.text(
            50.0,
            88.8,
            subtitle,
            fontsize=6.1,
            color="#93C5FD",
            ha="center",
            va="center",
            zorder=3,
        )


def draw_ok_not_ok_box(
    ax_info: plt.Axes,
    y_bottom: float,
    height: float,
    ok_title: str,
    ok_lines: list[str],
    bad_title: str,
    bad_lines: list[str],
) -> None:
    ok_box = FancyBboxPatch(
        (3.5, y_bottom),
        45.0,
        height,
        boxstyle="round,pad=0.2,rounding_size=2.0",
        facecolor="#ECFDF5",
        edgecolor="#10B981",
        linewidth=1.3,
        zorder=2,
    )
    ax_info.add_patch(ok_box)
    ax_info.text(
        26.0,
        y_bottom + height - 4.2,
        f"✓ {ok_title}",
        fontsize=6.8,
        fontweight="bold",
        color="#047857",
        ha="center",
        va="center",
        zorder=3,
    )
    for i, line in enumerate(ok_lines):
        ax_info.text(
            5.5,
            y_bottom + height - 9.8 - i * 5.2,
            line,
            fontsize=5.8,
            color="#065F46",
            ha="left",
            va="center",
            zorder=3,
        )

    bad_box = FancyBboxPatch(
        (51.5, y_bottom),
        45.0,
        height,
        boxstyle="round,pad=0.2,rounding_size=2.0",
        facecolor="#FEF2F2",
        edgecolor="#EF4444",
        linewidth=1.3,
        zorder=2,
    )
    ax_info.add_patch(bad_box)
    ax_info.text(
        74.0,
        y_bottom + height - 4.2,
        f"✗ {bad_title}",
        fontsize=6.8,
        fontweight="bold",
        color="#B91C1C",
        ha="center",
        va="center",
        zorder=3,
    )
    for i, line in enumerate(bad_lines):
        ax_info.text(
            53.5,
            y_bottom + height - 9.8 - i * 5.2,
            line,
            fontsize=5.8,
            color="#7F1D1D",
            ha="left",
            va="center",
            zorder=3,
        )


def save_ikea_step(fig: plt.Figure, step_num: int) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"pakke1_ikea_step_{step_num:02d}.png"
    out_path = OUT_DIR / fname
    fig.savefig(out_path, dpi=300, facecolor="white")
    plt.close(fig)
    if ART_DIR.exists():
        shutil.copy2(out_path, ART_DIR / fname)
    print(f"  [OK] Genereret Pakke 1 IKEA Trin {step_num:02d}: {out_path}")


# ==============================================================================
# 2. COTS B-REP HJÆLPEMODELLER (SERVOER, 625ZZ, WH148, PCB'ER, HORN)
# ==============================================================================
def make_servo_brep(is_micro: bool = False) -> bd.Part:
    with BuildPart() as p:
        if not is_micro:
            # Standard MG996R / DS3218 (40.5 x 20.0 x 38.0 mm + ears + output boss + 25T spline)
            with Locations((10.0, 0.0, -19.0)):
                Box(40.5, 20.0, 38.0)
            with Locations((10.0, 0.0, -12.0)):
                Box(54.5, 20.0, 2.5)
            with Locations((0.0, 0.0, 1.5)):
                Cylinder(radius=6.0, height=3.0)
            with Locations((0.0, 0.0, 4.5)):
                Cylinder(radius=3.0, height=4.0)
        else:
            # Micro SG90 / MG90S (22.5 x 12.0 x 22.5 mm + ears + spline)
            with Locations((5.5, 0.0, -11.25)):
                Box(22.5, 12.0, 22.5)
            with Locations((5.5, 0.0, -5.0)):
                Box(32.2, 12.0, 2.5)
            with Locations((0.0, 0.0, 2.0)):
                Cylinder(radius=2.5, height=4.0)
    return p.part


def make_25t_round_horn_brep() -> bd.Part:
    with BuildPart() as p:
        Cylinder(radius=10.0, height=2.2)
        with Locations((0.0, 0.0, -1.5)):
            Cylinder(radius=4.2, height=3.0)
        Cylinder(radius=1.5, height=8.0, mode=Mode.SUBTRACT)
        for dx, dy in [(-7.25, 0.0), (7.25, 0.0), (0.0, -7.25), (0.0, 7.25)]:
            with Locations((dx, dy, 0.0)):
                Cylinder(radius=1.1, height=6.0, mode=Mode.SUBTRACT)
    return p.part


def make_625zz_brep(pos_xyz: tuple[float, float, float]) -> bd.Part:
    with BuildPart() as p:
        with Locations(pos_xyz):
            Cylinder(radius=8.0, height=5.0)
            Cylinder(radius=2.5, height=6.0, mode=Mode.SUBTRACT)
    return p.part


def make_6704zz_brep(pos_xyz: tuple[float, float, float]) -> bd.Part:
    with BuildPart() as p:
        with Locations(pos_xyz):
            Cylinder(radius=13.50, height=4.0)
            Cylinder(radius=10.00, height=5.0, mode=Mode.SUBTRACT)
    return p.part


def make_wh148_brep() -> bd.Part:
    with BuildPart() as p:
        with Locations((0.0, -0.46, 3.0)):
            Cylinder(radius=7.0, height=8.0)
        with Locations((0.0, 0.0, 9.5)):
            Cylinder(radius=3.4, height=5.0)
        with Locations((0.0, 0.0, 17.5)):
            Cylinder(radius=2.95, height=11.0)
    return p.part


def make_m7_nut_brep() -> bd.Part:
    with BuildPart() as p:
        with BuildSketch(Plane.XY):
            RegularPolygon(radius=6.35, side_count=6)
        extrude(amount=5.5)
        with Locations((0.0, 0.0, 2.75)):
            Cylinder(radius=3.5, height=8.0, mode=Mode.SUBTRACT)
    return p.part


# ==============================================================================
# 3. BYG ALLE 10 IKEA SAMLETRIN FOR PAKKE 1 (6DOF_IoT_Robot)
# ==============================================================================
def generate_all_10_pakke1_steps() -> None:
    print("Bygger alle 27 OpenCASCADE 8.0 B-Rep emner (Rev I Rinnegan) i hukommelsen til IKEA-trin...")
    solids = generate_all_pakke1_occt(export_files=False)

    # --------------------------------------------------------------------------
    # TRIN 1: Elektronisk Home-Kalibrering (CMD_HOME = 0x04) af alle 7 Servoer
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-60.0, 120.0, 110.0)
    tgt = (-60.0, 0.0, 0.0)
    up_z = (0.0, 0.0, 1.0)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_z)

    servo_std = make_servo_brep(False)
    servo_mic = make_servo_brep(True)
    horn_25t = make_25t_round_horn_brep()

    # 3x Standard Servoer (J1 MG996R, J2 DS3218 20kg, J3 MG996R)
    xs = [-158.0, -122.0, -86.0]
    labels_s = [
        "J1: MG996R\n(1470 µs = 90°)",
        "J2: DS3218 20kg\n(1167 µs = 90°)",
        "J3: MG996R\n(1470 µs = 90°)",
    ]
    for idx, x_pos in enumerate(xs):
        s_moved = servo_std.moved(Rot(0, 0, 90)).moved(Pos(x_pos, 0.0, 0.0))
        h_moved = horn_25t.moved(Pos(x_pos, 0.0, 22.0))
        col = "#D97706" if idx == 1 else "#0F172A"
        plot_polylines(ax, extract_hlr_polylines(s_moved, cam, tgt, up_z), col, 1.15, 15, halo_lw=2.5)
        plot_polylines(ax, extract_hlr_polylines(h_moved, cam, tgt, up_z), "#0284C7", 1.25, 22, halo_lw=2.6)
        draw_explosion_arrow_3d(ax, (x_pos, 0.0, 20.0), (x_pos, 0.0, 5.0), p_tgt, u_vec, v_vec)
        y_off = -13.0 if idx % 2 == 0 else -24.0
        draw_callout_3d(ax, (x_pos, 10.0, -18.0), (0.0, y_off), labels_s[idx], p_tgt, u_vec, v_vec,
                        bg_color="#9A3412" if idx == 1 else "#0F172A", border_color="#F97316" if idx == 1 else "#0284C7", fontsize=6.2)

    # 4x MG90S/SG90 Micro Servoer til højre (J4 Rinnegan Roll, J5 Pitch, J6 Roll, G1 Griber)
    sg_xs = [-48.0, -20.0, 8.0, 36.0]
    sg_labels = [
        "J4: MG90S/SG90\n(1450 µs = 90°)",
        "J5: MG90S/SG90\n(1450 µs = 90°)",
        "J6: MG90S/SG90\n(1450 µs = 90°)",
        "G1: MG90S/SG90\n(978 µs = 40°)",
    ]
    for s_idx, sg_x in enumerate(sg_xs):
        sg_moved = servo_mic.moved(Rot(0, 0, 90)).moved(Pos(sg_x, 0.0, -5.0))
        plot_polylines(ax, extract_hlr_polylines(sg_moved, cam, tgt, up_z), "#0284C7", 1.15, 16, halo_lw=2.5)
        with BuildPart() as sg_horn:
            with Locations((sg_x, 0.0, 16.0)):
                Box(4.5, 16.0, 1.8)
                Cylinder(radius=2.8, height=3.0)
        plot_polylines(ax, extract_hlr_polylines(sg_horn.part, cam, tgt, up_z), "#EA580C", 1.25, 22, halo_lw=2.6)
        draw_explosion_arrow_3d(ax, (sg_x, 0.0, 14.5), (sg_x, 0.0, -1.0), p_tgt, u_vec, v_vec)
        sg_y_off = -12.0 if s_idx % 2 == 0 else -23.0
        draw_callout_3d(ax, (sg_x, 6.0, -16.0), (2.0, sg_y_off), sg_labels[s_idx], p_tgt, u_vec, v_vec,
                        bg_color="#0369A1", border_color="#38BDF8", fontsize=6.2)
    draw_callout_3d(ax, (-122.0, 0.0, 22.0), (0.0, 16.0), "3x 25T Alu-Horn (J1-J3) + 4x MG90S-Horn (J4-G1)", p_tgt, u_vec, v_vec,
                    bg_color="#0F172A", border_color="#38BDF8", fontsize=6.8)

    ax.set_xlim(-130, 118)
    ax.set_ylim(-54, 42)
    draw_step_badge(ax, 1, "Elektronisk Home-Kalibrering (CMD_HOME = 0x04) af Alle 7 Servoer Før Samling")

    draw_info_header(ax_info, "DETALJE-LUP: OBLIGATORISK ELEKTRISK NULSTILLING", "Pulsbredder ved CMD_HOME (0x04) på ESP32 / PCA9685")
    # Tegn 3 ur-skiver i luppen (J1/J3 = 1470 µs, J2 DS3218 = 1167 µs, J4..J6 & G1)
    for idx_c, (cx_i, title_c, us_c, deg_c, col_c) in enumerate([
        (20.0, "J1 / J3\n(180° MG996R)", "1470 µs", "90,0°", "#0284C7"),
        (50.0, "J2 Skulder\n(270° DS3218)", "1167 µs", "90,0°", "#EA580C"),
        (80.0, "J4-J6 / G1\n(MG90S/SG90)", "1450 / 978 µs", "90° / 40°", "#10B981"),
    ]):
        ax_info.add_patch(MplCircle((cx_i, 62.0), 11.5, facecolor="white", edgecolor=col_c, lw=1.8, zorder=3))
        ax_info.plot([cx_i - 9, cx_i + 9], [62.0, 62.0], color="#CBD5E1", lw=0.9, ls="--", zorder=4)
        ax_info.plot([cx_i, cx_i], [62.0 - 9, 62.0 + 9], color="#CBD5E1", lw=0.9, ls="--", zorder=4)
        ang_rad = math.radians(90.0 if idx_c < 2 else 40.0)
        ax_info.plot([cx_i, cx_i + 8.5 * math.cos(ang_rad)], [62.0, 62.0 + 8.5 * math.sin(ang_rad)], color=col_c, lw=2.4, zorder=5)
        ax_info.add_patch(MplCircle((cx_i, 62.0), 2.2, facecolor=col_c, edgecolor="white", lw=0.8, zorder=6))
        ax_info.text(cx_i, 78.5, title_c, fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
        ax_info.text(cx_i, 46.5, f"{us_c} ({deg_c})", fontsize=6.1, fontweight="bold", color=col_c, ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_info, 4.0, 37.5,
        "RIGTIGT (OK)",
        [
            "1. Tilslut servoer til PCA9685",
            "   og tænd 5-6V ved CMD_HOME",
            "2. Tryk 25T alu-horn lodret",
            "   ned i elektrisk 90° stilling",
            "3. DS3218 (270°) = 1167 µs!",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Monter ALDRIG servohorn",
            "   uden elektrisk Home-puls!",
            "2. Drej aldrig DS3218/MG996R",
            "   med magt uden strøm",
            "3. Byt ikke rundt på 180°/270°",
        ],
    )
    save_ikea_step(fig, 1)

    # --------------------------------------------------------------------------
    # TRIN 2: Base-Chassis (MB1), J1-Servo, Drejekrans (MB1R), MB3 & Støttefødder (S1/S2)
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-310.0, 55.0, -65.0)
    tgt = (-175.0, -55.0, -182.5)
    up_y = (0.0, 1.0, 0.0)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    plot_polylines(ax, extract_hlr_polylines(solids["MB1"], cam, tgt, up_y), "#475569", 1.0, 10, halo_lw=2.0)

    # Eksploder MB1R opad (+Y), J1-servo opad, MB3 nedad (-Y), og S1/S2 + NS1/NS2 nedad
    mb1r_exp = solids["MB1R"].moved(Pos(0.0, 32.0, 0.0))
    j1_servo = servo_std.moved(Rot(-90, 0, 0)).moved(Pos(-190.0, -96.0, -182.5))
    mb3_exp = solids["MB3"].moved(Pos(0.0, -26.0, 0.0))
    s1_exp = solids["S1"].moved(Pos(0.0, -22.0, 0.0))
    s2_exp = solids["S2"].moved(Pos(0.0, -22.0, 0.0))
    ns1_exp = solids["NS1"].moved(Pos(0.0, -12.0, 0.0))
    ns2_exp = solids["NS2"].moved(Pos(0.0, -12.0, 0.0))

    plot_polylines(ax, extract_hlr_polylines(j1_servo, cam, tgt, up_y), "#EA580C", 1.15, 18, halo_lw=2.4)
    plot_polylines(ax, extract_hlr_polylines(mb1r_exp, cam, tgt, up_y), "#0284C7", 1.30, 22, halo_lw=2.7)
    plot_polylines(ax, extract_hlr_polylines(mb3_exp, cam, tgt, up_y), "#0F172A", 1.10, 16, halo_lw=2.3)
    for sp in (s1_exp, s2_exp, ns1_exp, ns2_exp):
        plot_polylines(ax, extract_hlr_polylines(sp, cam, tgt, up_y), "#0369A1", 1.15, 19, halo_lw=2.3)

    draw_explosion_arrow_3d(ax, (-190.0, -76.0, -182.5), (-190.0, -45.0, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-220.5, -98.0, -152.0), (-220.5, -76.0, -152.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-220.5, -98.0, -212.9), (-220.5, -76.0, -212.9), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-205.0, -100.0, -182.5), (-205.0, -75.8, -182.5), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-190.0, 2.0, -152.5), (26.0, 16.0), "MB1R Koaksial Drejekrans\n(Ø60/Ø44 mm + 6x M3x8)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-190.0, -96.0, -182.5), (-42.0, 18.0), "J1: MG996R Servo\n(4x M3x10 + Ø7 skiver)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-120.0, -45.0, -145.0), (14.0, 14.0), "MB1 Base-Chassis\n(m. 8x26x52 mm kabelport)", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-235.0, -104.0, -135.0), (34.0, 12.0), "S1/S2 + NS1/NS2 Fødder\n(2x M3x20 + M3 møtrik)", p_tgt, u_vec, v_vec, bg_color="#0F172A", border_color="#38BDF8")
    draw_callout_3d(ax, (-222.0, -100.0, -198.0), (-34.0, -4.0), "MB3 Bunddæksel\n(4x M3x10)", p_tgt, u_vec, v_vec)

    ax.set_xlim(-142, 142)
    ax.set_ylim(-94, 82)
    draw_step_badge(ax, 2, "Samling af Base-Chassis (MB1), J1-Servo, Koaksial Drejekrans (MB1R) & Fødder")

    draw_info_header(ax_info, "DETALJE-LUP: J1 KOAKSIAL DREJEKRANS (MB1R)", "Ø60,0 mm Yder-Krans & Planforsænkede M3x8 Hoveder")
    # Snittegning af MB1 top + MB1R + B1/B2 drejekrans-not i luppen
    ax_info.add_patch(Rectangle((12, 49), 76, 8, facecolor="#CBD5E1", edgecolor="#334155", lw=1.2, zorder=3))
    ax_info.text(50, 53, "MB1 Top-Dæk (Y = -33,0 mm)", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=4)
    # MB1R ring
    ax_info.add_patch(Rectangle((20, 57), 16, 9, facecolor="#38BDF8", edgecolor="#0369A1", lw=1.4, zorder=4))
    ax_info.add_patch(Rectangle((64, 57), 16, 9, facecolor="#38BDF8", edgecolor="#0369A1", lw=1.4, zorder=4))
    ax_info.text(28, 61.5, "MB1R", fontsize=5.6, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
    ax_info.text(72, 61.5, "MB1R", fontsize=5.6, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
    # B1/B2 yderkrave over MB1R
    ax_info.add_patch(Rectangle((14, 67.5), 72, 11, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.2, ls="--", zorder=3))
    ax_info.text(50, 73.0, "B1/B2 Tårn-Krave (Ø61,0 mm spor, 0,5 mm svæv!)", fontsize=5.6, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=4)
    ax_info.text(50, 44.5, "6x M3x8 hoveder 100% forsænket under Y = -29,0 mm!", fontsize=5.8, fontweight="bold", color="#EA580C", ha="center", va="center", zorder=4)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Før J1-servokabel gennem",
            "   8x26 mm porten i skillevæg",
            "2. Brug M3x8 (ikke M3x12) i",
            "   MB1R så hoveder er forsænket",
            "3. Husk NS1/NS2 over S1/S2!",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Klem ikke servokablet",
            "   mellem MB1 og bunddæksel MB3",
            "2. Hvis skruehoveder i MB1R",
            "   stikker op, skraber B1/B2!",
            "3. Glem ikke Ø7 mm M3-skiver",
        ],
    )
    save_ikea_step(fig, 2)

    # --------------------------------------------------------------------------
    # TRIN 3: Universal Elektronikskuffe (MB2: ESP32, PCA9685, LM2596S) & MB4
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-25.0, 45.0, -90.0)
    tgt = (-120.0, -62.0, -182.5)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    plot_polylines(ax, extract_hlr_polylines(solids["MB1"], cam, tgt, up_y), "#94A3B8", 0.85, 8, halo_lw=1.8, alpha=0.65)
    mb2_exp = solids["MB2"].moved(Pos(0.0, -28.0, 0.0))
    mb4_exp = solids["MB4"].moved(Pos(28.0, 0.0, 0.0))
    plot_polylines(ax, extract_hlr_polylines(mb2_exp, cam, tgt, up_y), "#0F172A", 1.25, 18, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(mb4_exp, cam, tgt, up_y), "#0284C7", 1.25, 20, halo_lw=2.5)

    # 3 PCB B-Rep bokse eksploderet over MB2_exp
    with BuildPart() as pca_b:
        with Locations((-140.0, -66.0 - 14.0, -198.0)):
            Box(62.0, 2.0, 25.0)
    with BuildPart() as esp_b:
        with Locations((-142.0, -61.0 - 14.0, -170.0)):
            Box(51.5, 3.5, 28.3)
    with BuildPart() as buck_b:
        with Locations((-97.5, -62.0 - 14.0, -187.5)):
            Box(21.0, 11.0, 43.2)

    plot_polylines(ax, extract_hlr_polylines(pca_b.part, cam, tgt, up_y), "#0369A1", 1.15, 22, halo_lw=2.3)
    plot_polylines(ax, extract_hlr_polylines(esp_b.part, cam, tgt, up_y), "#15803D", 1.15, 23, halo_lw=2.3)
    plot_polylines(ax, extract_hlr_polylines(buck_b.part, cam, tgt, up_y), "#EA580C", 1.15, 24, halo_lw=2.3)

    draw_explosion_arrow_3d(ax, (-122.0, -102.0, -149.5), (-122.0, -75.0, -149.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-56.0, -53.0, -182.5), (-84.0, -53.0, -182.5), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-142.0, -75.0, -162.0), (-24.0, 26.0), "ESP32 i 15-Pin Sokkelskinner\n(m. hule ben-render i MB2)", p_tgt, u_vec, v_vec, bg_color="#14532D", border_color="#22C55E")
    draw_callout_3d(ax, (-148.0, -80.0, -206.0), (-34.0, -10.0), "PCA9685 16-Ch PWM\n(4x M2.5x6 + møtrik)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-97.5, -76.0, -187.5), (30.0, 20.0), "LM2596S (5,00V Logik)\n(2x M3x6 diagonalt)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-121.0, -103.0, -155.0), (14.0, -22.0), "MB2 Universal-Skuffe\n(6x M3x10 planforsænket i bund)", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-56.0, -53.0, -165.0), (26.0, -6.0), "MB4 45° Frontgrill\n(4x M4x12 + Ø9 skiver & M4-møtrik)", p_tgt, u_vec, v_vec, bg_color="#0284C7", border_color="#38BDF8")

    ax.set_xlim(-126, 122)
    ax.set_ylim(-72, 62)
    draw_step_badge(ax, 3, "Universal Elektronikskuffe (MB2: ESP32, PCA9685, LM2596S) & 45° Frontgrill (MB4)")

    draw_info_header(ax_info, "DETALJE-LUP: ADSKILT STRØM & 5,00 V KALIBRERING", "PCA9685 V+ (Servostrøm) vs. VCC (3,3V Logik)")
    # Diagram af strømadskillelse i luppen
    ax_info.add_patch(FancyBboxPatch((6, 62), 40, 18, boxstyle="round,pad=0.2,rounding_size=1.8", facecolor="#FFF7ED", edgecolor="#EA580C", lw=1.4, zorder=3))
    ax_info.text(26, 74, "5V-6V 6A-8A PSU", fontsize=6.2, fontweight="bold", color="#9A3412", ha="center", va="center", zorder=4)
    ax_info.text(26, 67, "Kun til PCA9685 V+\n(Trækker 7 servoer!)", fontsize=5.5, color="#7C2D12", ha="center", va="center", zorder=4)

    ax_info.add_patch(FancyBboxPatch((54, 62), 40, 18, boxstyle="round,pad=0.2,rounding_size=1.8", facecolor="#ECFDF5", edgecolor="#10B981", lw=1.4, zorder=3))
    ax_info.text(74, 74, "LM2596S -> 5,00 V", fontsize=6.2, fontweight="bold", color="#047857", ha="center", va="center", zorder=4)
    ax_info.text(74, 67, "Kun til ESP32 5V/VIN\n(Mål 5,00V FØR isætning!)", fontsize=5.5, color="#065F46", ha="center", va="center", zorder=4)

    ax_info.add_patch(FancyBboxPatch((6, 44.5), 88, 13, boxstyle="round,pad=0.2,rounding_size=1.5", facecolor="#EFF6FF", edgecolor="#0284C7", lw=1.2, zorder=3))
    ax_info.text(50, 51.0, "Fælles GND mellem PSU, PCA9685 og ESP32!\n6x M3x10 i MB2-bund sidder 100% planforsænket (Y = -76,0 mm)", fontsize=5.6, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=4)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Justér LM2596S til 5,00V DC",
            "   med multimeter før ESP32!",
            "2. Forbind PCA9685 VCC til 3,3V",
            "   og V+ til 6A-8A servostrøm",
            "3. Sæt 4x M4-møtrik i MB4-lommer",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Træk ALDRIG alle 7 servoer",
            "   fra en 3A LM2596S modul!",
            "2. Sæt aldrig 6V på ESP32 3.3V",
            "   eller WH148 ADC-indgange!",
            "3. Brug ingen skiver under MB2",
        ],
    )
    save_ikea_step(fig, 3)

    # --------------------------------------------------------------------------
    # TRIN 4: Delt Skuldertårn (B1 + B2), J2 DS3218 & 6704ZZ Tyndrings-Kugleleje
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-285.0, 68.0, -85.0)
    tgt = (-190.0, -14.0, -182.5)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    # Kontekst: MB1 + MB1R nedefra
    plot_polylines(ax, extract_hlr_polylines(solids["MB1"], cam, tgt, up_y), "#94A3B8", 0.80, 6, halo_lw=1.6, alpha=0.55)
    plot_polylines(ax, extract_hlr_polylines(solids["MB1R"], cam, tgt, up_y), "#64748B", 0.95, 8, halo_lw=1.8)

    b1_exp = solids["B1"].moved(Pos(0.0, 14.0, 22.0))
    b2_exp = solids["B2"].moved(Pos(0.0, 14.0, -24.0))
    j2_srv = servo_std.moved(Rot(0, 180, -42)).moved(Pos(-190.0, 14.0, -196.0))
    brg_6704_j2 = make_6704zz_brep((-190.0, 14.0, -207.30 - 38.0))

    plot_polylines(ax, extract_hlr_polylines(b1_exp, cam, tgt, up_y), "#0F172A", 1.25, 20, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(j2_srv, cam, tgt, up_y), "#EA580C", 1.20, 22, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(b2_exp, cam, tgt, up_y), "#0284C7", 1.30, 24, halo_lw=2.7)
    plot_polylines(ax, extract_hlr_polylines(brg_6704_j2, cam, tgt, up_y), "#D97706", 1.35, 26, halo_lw=2.7)

    draw_explosion_arrow_3d(ax, (-190.0, 14.0, -160.0), (-190.0, 14.0, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-190.0, 14.0, -242.0), (-190.0, 14.0, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-190.0, -18.0, -182.5), (-190.0, -32.5, -182.5), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-190.0, 14.0, -131.0), (24.0, 18.0), "B1 (+Z Skal): Ø21,0 mm Inder-Led\n+ Ø4,90 mm 625ZZ-Tap", p_tgt, u_vec, v_vec, bg_color="#0F172A", border_color="#38BDF8")
    draw_callout_3d(ax, (-190.0, 14.0, -230.0), (-26.0, 12.0), "B2 (-Z Skal): Ø27,10 mm Sæde\ntil 6704ZZ Stålkugleleje!", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-190.0, 26.0, -245.3), (-24.0, -16.0), "1x 6704ZZ Stålkugleleje\n(Ø20xØ27x4 mm i B2 Yder-Led)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F59E0B")
    draw_callout_3d(ax, (-156.0, -13.0, -160.0), (14.0, -18.0), "2x M3x20 Clamshell-Bolte\n(+ Ø7 mm skiver & M3-møtrik i B1)", p_tgt, u_vec, v_vec)

    ax.set_xlim(-128, 125)
    ax.set_ylim(-68, 66)
    draw_step_badge(ax, 4, "Delt Skuldertårn (B1 + B2), J2 DS3218 & 6704ZZ (Ø20xØ27x4) Tyndrings-Kugleleje")

    draw_info_header(ax_info, "DETALJE-LUP: DOBBELT STÅLKUGLELEJE-LED VED J2", "6704ZZ (Ø20xØ27x4 mm) på -Z Drivside + 625ZZ (Ø5xØ16x5 mm) på +Z!")
    # Tværsnit af J2 (-Z til venstre, +Z til højre)
    # B2 Yder-Led til venstre + 6704ZZ + M2 Inder-Led (Ø19,90 mm)
    ax_info.add_patch(Rectangle((5, 68), 23, 7, facecolor="#38BDF8", edgecolor="#0369A1", lw=1.3, zorder=4))
    ax_info.add_patch(Rectangle((5, 45), 23, 7, facecolor="#38BDF8", edgecolor="#0369A1", lw=1.3, zorder=4))
    ax_info.add_patch(Rectangle((7, 61.5), 14, 6.5, facecolor="#FDE047", edgecolor="#CA8A04", lw=1.3, zorder=6))
    ax_info.add_patch(Rectangle((7, 52.0), 14, 6.5, facecolor="#FDE047", edgecolor="#CA8A04", lw=1.3, zorder=6))
    ax_info.text(14, 64.7, "6704ZZ", fontsize=4.5, fontweight="bold", color="#713F12", ha="center", va="center", zorder=7)
    ax_info.text(16.5, 79.5, "B2 Yder-Led (Ø27,10)\n+ 6704ZZ (Ø20xØ27x4)", fontsize=5.1, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=5)
    ax_info.add_patch(Rectangle((3, 58.2), 23, 3.6, facecolor="#FDBA74", edgecolor="#EA580C", lw=1.2, zorder=5))
    ax_info.text(14.5, 60.0, "M2 Inder (Ø19,90)", fontsize=4.3, fontweight="bold", color="#7C2D12", ha="center", va="center", zorder=7)

    # Midte: DS3218 Servo
    ax_info.add_patch(Rectangle((29, 49), 30, 23, facecolor="#334155", edgecolor="#0F172A", lw=1.2, zorder=3))
    ax_info.text(44, 60.5, "J2 DS3218\nServo (20 kg·cm)", fontsize=5.6, fontweight="bold", color="white", ha="center", va="center", zorder=4)

    # Højre (+Z): B1 Inder-Led (Ø21,0) + 625ZZ + M1 Yder-Led (Ø21,5 / Ø38)
    ax_info.add_patch(Rectangle((60, 54), 18, 13, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.3, zorder=4))
    ax_info.text(69, 60.5, "B1 Inder\n(Ø21,0)", fontsize=5.1, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
    ax_info.add_patch(Rectangle((62, 68), 30, 8, facecolor="#0284C7", edgecolor="#0F172A", lw=1.3, zorder=5))
    ax_info.add_patch(Rectangle((62, 45), 30, 8, facecolor="#0284C7", edgecolor="#0F172A", lw=1.3, zorder=5))
    ax_info.add_patch(Rectangle((79, 55), 11, 11, facecolor="#FDE047", edgecolor="#CA8A04", lw=1.3, zorder=6))
    ax_info.text(84.5, 60.5, "625ZZ", fontsize=5.0, fontweight="bold", color="#713F12", ha="center", va="center", zorder=7)
    ax_info.text(78, 80, "M1 Yder-Led (Ø21,5/Ø38) + 625ZZ", fontsize=5.2, fontweight="bold", color="#0284C7", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Pres 1x 6704ZZ (Ø20xØ27x4)",
            "   helt i bund i B2's Ø27,10 sæde",
            "2. Polér Ø4,90 mm tap på B1 let",
            "   med korn 400 til 625ZZ-lejet",
            "3. Spænd B1/B2 på J1 25T-hornet",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Pres ikke 6704ZZ skævt ind",
            "   i B2 (brug fladt bord/klods)",
            "2. Glem ikke de 2x M3x8 skruer",
            "   ned i J1's 25T alu-servohorn",
            "3. Klem ikke J2-Dupont-stikket",
        ],
    )
    save_ikea_step(fig, 4)

    # --------------------------------------------------------------------------
    # TRIN 5: Kassedrager-Overarm (M1 + M2, L1=90 mm) m. 2x 6704ZZ & 2x 625ZZ
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-245.0, 62.0, -75.0)
    tgt = (-145.0, -5.0, -182.5)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    plot_polylines(ax, extract_hlr_polylines(solids["B1"], cam, tgt, up_y), "#94A3B8", 0.90, 8, halo_lw=1.8, alpha=0.75)
    plot_polylines(ax, extract_hlr_polylines(solids["B2"], cam, tgt, up_y), "#94A3B8", 0.90, 8, halo_lw=1.8, alpha=0.75)

    m1_exp = solids["M1"].moved(Pos(0.0, 0.0, 18.0))
    m2_exp = solids["M2"].moved(Pos(0.0, 0.0, -22.0))
    brg_j2 = make_625zz_brep((-190.0, 0.0, -152.5 + 36.0))
    brg_j3 = make_625zz_brep((-100.0, 0.0, -152.5 + 36.0))
    brg6704_j2 = make_6704zz_brep((-190.0, 0.0, -207.30 - 11.0))
    brg6704_j3 = make_6704zz_brep((-100.0, 0.0, -207.30 - 11.0))

    plot_polylines(ax, extract_hlr_polylines(m1_exp, cam, tgt, up_y), "#0F172A", 1.25, 20, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(m2_exp, cam, tgt, up_y), "#0284C7", 1.25, 22, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(brg_j2, cam, tgt, up_y), "#EA580C", 1.30, 25, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(brg_j3, cam, tgt, up_y), "#EA580C", 1.30, 25, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(brg6704_j2, cam, tgt, up_y), "#D97706", 1.35, 26, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(brg6704_j3, cam, tgt, up_y), "#D97706", 1.35, 26, halo_lw=2.6)

    draw_explosion_arrow_3d(ax, (-190.0, 0.0, -116.5), (-190.0, 0.0, -150.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-100.0, 0.0, -116.5), (-100.0, 0.0, -150.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-190.0, 0.0, -230.0), (-190.0, 0.0, -205.0), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-190.0, 6.0, -114.0), (16.0, 18.0), "2x 625ZZ Kuglelejer (+Z)\n(Ø5xØ16x5 mm i M1 Yder-Led)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-145.0, 16.0, -138.0), (-14.0, 22.0), "M1 (+Z Skal, L1 = 90,0 mm)\nØ21,5 mm Koaksialt Yder-Led", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-190.0, 14.0, -233.0), (-10.0, 18.0), "M2 (-Z Skal): Ø19,90 mm Inder-Nav\ni 2x 6704ZZ (Ø20xØ27x4 mm)!", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-131.0, -14.0, -206.0), (-20.0, -18.0), "Tværgående Kassedrager-Bro\n(2x M3x20 + Ø7 skiver & M3-møtrik)", p_tgt, u_vec, v_vec, bg_color="#0F172A", border_color="#38BDF8")

    ax.set_xlim(-125, 118)
    ax.set_ylim(-62, 60)
    draw_step_badge(ax, 5, "Kassedrager-Overarm (M1 + M2, L1 = 90,0 mm) m. 2x 6704ZZ & 2x 625ZZ Stållejer")

    draw_info_header(ax_info, "DETALJE-LUP: ÆGTE STÅLKUGLELEJER PÅ BEGGE SIDER!", "2x 6704ZZ (Ø20xØ27x4 mm, -Z) + 2x 625ZZ (Ø5xØ16x5 mm, +Z)")
    ax_info.add_patch(FancyBboxPatch((5, 62), 90, 21, boxstyle="round,pad=0.2,rounding_size=2.0", facecolor="#EFF6FF", edgecolor="#0284C7", lw=1.3, zorder=3))
    ax_info.text(50, 76.5, "1. 6704ZZ Tyndrings-Stålkugleleje (Ø20xØ27x4 mm) på Drivsiden (-Z)", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=4)
    ax_info.text(50, 68.5, "M2's Ø19,90 mm Inder-Nav kører direkte i 6704ZZ's Ø20,00 mm inderring,\nmens B2/F2's Ø27,10 mm Yder-Krave holder yderringen -> 0,0 mm plastfriktion!", fontsize=5.3, color="#0369A1", ha="center", va="center", zorder=4)

    ax_info.add_patch(FancyBboxPatch((5, 43.5), 90, 15.5, boxstyle="round,pad=0.2,rounding_size=2.0", facecolor="#FFF7ED", edgecolor="#EA580C", lw=1.3, zorder=3))
    ax_info.text(50, 54.0, "2. Gennemgående Kassedrager-Bro ved X = -136..-126 mm", fontsize=5.9, fontweight="bold", color="#9A3412", ha="center", va="center", zorder=4)
    ax_info.text(50, 47.5, "Forbinder M1 og M2 til en vridningsstiv lukket boks-profil", fontsize=5.5, color="#7C2D12", ha="center", va="center", zorder=4)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Pres 2x 625ZZ helt i bund",
            "   i M1's Ø16,3 mm lejesæder",
            "2. Skub M2's Ø19,90 mm Inder-Nav",
            "   ind i 6704ZZ-lejet i B2",
            "3. Lad M3x20 tværbolte være løse",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Spænd ikke de 2x M3x20",
            "   tværbolte helt før Trin 6!",
            "2. Pres ikke 625ZZ/6704ZZ skævt",
            "   (brug fladt bord som presse)",
            "3. Glem ikke 4x M3x8 i J2-horn",
        ],
    )
    save_ikea_step(fig, 5)

    # --------------------------------------------------------------------------
    # TRIN 6: Kompakt Tandhjulsfri Underarm (F1 + F2), J3/J4 Servoer & 6704ZZ
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-205.0, 82.0, -75.0)
    tgt = (-125.0, 18.0, -182.5)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    plot_polylines(ax, extract_hlr_polylines(solids["M1"], cam, tgt, up_y), "#94A3B8", 0.85, 8, halo_lw=1.7, alpha=0.65)
    plot_polylines(ax, extract_hlr_polylines(solids["M2"], cam, tgt, up_y), "#94A3B8", 0.85, 8, halo_lw=1.7, alpha=0.65)

    f1_exp = solids["F1"].moved(Pos(0.0, 0.0, 20.0))
    f2_exp = solids["F2"].moved(Pos(0.0, 0.0, -22.0))
    j3_srv = servo_std.moved(Rot(0, 180, 82)).moved(Pos(-100.0, 0.0, -195.0))
    j4_srv = servo_mic.moved(Rot(0, -90, 0)).moved(Pos(-140.0, 35.5, -182.5))
    brg_6704_j3 = make_6704zz_brep((-100.0, 0.0, -207.30 - 11.0))

    plot_polylines(ax, extract_hlr_polylines(f1_exp, cam, tgt, up_y), "#0F172A", 1.25, 20, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(j3_srv, cam, tgt, up_y), "#EA580C", 1.15, 21, halo_lw=2.3)
    plot_polylines(ax, extract_hlr_polylines(j4_srv, cam, tgt, up_y), "#0284C7", 1.15, 22, halo_lw=2.3)
    plot_polylines(ax, extract_hlr_polylines(f2_exp, cam, tgt, up_y), "#0284C7", 1.25, 24, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(brg_6704_j3, cam, tgt, up_y), "#D97706", 1.35, 26, halo_lw=2.6)

    draw_explosion_arrow_3d(ax, (-100.0, 0.0, -140.0), (-100.0, 0.0, -163.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-100.0, 0.0, -225.0), (-100.0, 0.0, -203.0), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-100.0, 0.0, -133.0), (10.0, -22.0), "F1 (+Z Skal): Ø21,0 mm Inder-Led\n+ Ø4,90 mm J3-Tap i M1's 625ZZ", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-100.0, -12.0, -225.0), (-22.0, -18.0), "F2 (-Z Skal) + 1x 6704ZZ\n(Ø20xØ27x4 mm Stålleje om M2!)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-105.0, 12.0, -195.0), (-42.0, 4.0), "J3 Albue: 1x MG996R\n(4x M3x8 i M2's 25T-horn)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-148.0, 42.0, -182.5), (-14.0, 20.0), "J4 Roll: 1x MG90S/SG90\n+ Size-S Ø36 mm Rinnegan-Flange", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-122.0, 48.0, -150.0), (22.0, 12.0), "2x M3x20 Clamshell-Bolte\n+ Forsænkede +Z Strip-Øjer", p_tgt, u_vec, v_vec)

    ax.set_xlim(-115, 115)
    ax.set_ylim(-60, 62)
    draw_step_badge(ax, 6, "Tandhjulsfri Underarm (F1 + F2), J3/J4 Servoer & 6704ZZ Albue-Stålleje (J3)")

    draw_info_header(ax_info, "DETALJE-LUP: 6704ZZ + 625ZZ ALBUE & J4 STATOR", "Kompakt L-Underarm (ΔX = -52,0 mm, ΔY = +35,5 mm) — 0 Tandhjul!")
    ax_info.add_patch(FancyBboxPatch((5, 58), 90, 25, boxstyle="round,pad=0.2,rounding_size=2.0", facecolor="#F0F9FF", edgecolor="#0284C7", lw=1.3, zorder=3))
    ax_info.text(50, 77, "Dobbelt Kugleleje-Albue (J3 ved X = -100,0, Y = 0,0)", fontsize=6.1, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=4)
    ax_info.text(50, 67, "• -Z Drivside: M2's Ø19,90 mm Inder-Nav roterer i F2's 6704ZZ\n  tyndrings-stålkugleleje (Ø20xØ27x4 mm i Ø27,10 mm sæde)\n• +Z Støtteside: F1's Ø4,90 mm tap i M1's 625ZZ + J4 Ø36 mm flange", fontsize=5.2, color="#0369A1", ha="center", va="center", zorder=4)

    ax_info.add_patch(FancyBboxPatch((5, 43.5), 90, 12, boxstyle="round,pad=0.2,rounding_size=1.8", facecolor="#ECFDF5", edgecolor="#10B981", lw=1.2, zorder=3))
    ax_info.text(50, 49.5, "Rev I: J4 MG90S sidder koaksialt i F1/F2 (uden 3-tandhjuls-tog!)", fontsize=5.5, fontweight="bold", color="#047857", ha="center", va="center", zorder=4)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Pres 1x 6704ZZ (Ø20xØ27x4)",
            "   i F2's Ø27,10 mm lejesæde",
            "2. Læg J3 (MG996R) + J4 (MG90S)",
            "   i F1/F2 og saml på M1/M2",
            "3. Spænd nu M1/M2's 2x M3x20!",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Klem ikke J4-servokablet",
            "   mellem F1 og F2 ved lukning",
            "2. Glem ikke de 4x M3x8 skruer",
            "   fra M2 ind i J3's 25T horn!",
            "3. Brug Ø7 mm skiver under M3x20",
        ],
    )
    save_ikea_step(fig, 6)

    # --------------------------------------------------------------------------
    # TRIN 7: Size-S Rinnegan 3-Akse Håndled (J4_RINNEGAN_ROLL, J5_RINNEGAN_WRIST, J6_QUICK_CHANGE)
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-290.0, 88.0, -95.0)
    tgt = (-210.0, 36.0, -182.5)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    plot_polylines(ax, extract_hlr_polylines(solids["F1"], cam, tgt, up_y), "#94A3B8", 0.85, 6, halo_lw=1.6, alpha=0.6)
    plot_polylines(ax, extract_hlr_polylines(solids["F2"], cam, tgt, up_y), "#475569", 0.95, 8, halo_lw=1.9, alpha=0.75)

    j4_exp = solids["J4_RINNEGAN_ROLL"].moved(Pos(-16.0, 0.0, 0.0))
    j5_exp = solids["J5_RINNEGAN_WRIST"].moved(Pos(-38.0, 0.0, 0.0))
    j6_exp = solids["J6_QUICK_CHANGE"].moved(Pos(-60.0, 0.0, 0.0))
    j5_srv = servo_mic.moved(Rot(0, 0, 90)).moved(Pos(-225.0, 62.0, -182.5))
    j6_srv = servo_mic.moved(Rot(0, -90, 0)).moved(Pos(-262.0, 62.0, -182.5))

    plot_polylines(ax, extract_hlr_polylines(j4_exp, cam, tgt, up_y), "#0284C7", 1.25, 18, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(j5_exp, cam, tgt, up_y), "#EA580C", 1.25, 20, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(j6_exp, cam, tgt, up_y), "#0F172A", 1.30, 24, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(j5_srv, cam, tgt, up_y), "#D97706", 1.15, 22, halo_lw=2.3)
    plot_polylines(ax, extract_hlr_polylines(j6_srv, cam, tgt, up_y), "#0369A1", 1.15, 22, halo_lw=2.3)

    # Eksplosionspile langs -X aksen (koaksial Rinnegan-stak)
    draw_explosion_arrow_3d(ax, (-163.0, 35.5, -182.5), (-152.0, 35.5, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-210.0, 35.5, -182.5), (-198.0, 35.5, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-292.0, 35.5, -182.5), (-276.0, 35.5, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-225.0, 56.0, -182.5), (-225.0, 44.0, -182.5), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-262.0, 56.0, -182.5), (-262.0, 44.0, -182.5), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-176.0, 22.0, -182.5), (16.0, -18.0), "J4_RINNEGAN_ROLL\n(Size-S Ø36 mm + 12x Ø2,8 mm kugler)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-238.0, 24.0, -182.5), (-14.0, -22.0), "J5_RINNEGAN_WRIST\n(Pitch-gaffel + Ø8/Ø6 mm hul kabelkanal)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-296.0, 42.0, -182.5), (14.0, 24.0), "J6_QUICK_CHANGE\n(Quarter-Turn bajonet + 12x Ø2,8 mm)", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-242.0, 66.0, -182.5), (16.0, 14.0), "J5 (Pitch) & J6 (Roll)\n2x MG90S/SG90 (Home 90° = 1450 µs)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")

    ax.set_xlim(-126, 108)
    ax.set_ylim(-58, 60)
    draw_step_badge(ax, 7, "Tandhjulsfrit Size-S Rinnegan 3-Akse Håndled (J4 Roll, J5 Pitch, J6 Quick-Change)")

    draw_info_header(ax_info, "DETALJE-LUP: SIZE-S RINNEGAN KUGLELEJE-HÅNDLED", "Ø36 mm Yderdiameter • 12x Ø2,8 mm Kromstålkugler • Hult Ø8/Ø6 mm Rør")
    # Tegn Rinnegan-tværsnit i luppen (kuglekrans + hult kabelrør)
    ax_info.add_patch(MplCircle((50.0, 64.0), 17.0, facecolor="#F0F9FF", edgecolor="#0284C7", lw=1.8, zorder=3))
    ax_info.add_patch(MplCircle((50.0, 64.0), 11.2, facecolor="white", edgecolor="#0F172A", lw=1.3, zorder=4))
    ax_info.add_patch(MplCircle((50.0, 64.0), 5.5, facecolor="#FEF3C7", edgecolor="#D97706", lw=1.4, ls="--", zorder=5))
    for k_b in range(12):
        ang_b = math.radians(k_b * 30.0)
        bx_b = 50.0 + 14.1 * math.cos(ang_b)
        by_b = 64.0 + 14.1 * math.sin(ang_b)
        ax_info.add_patch(MplCircle((bx_b, by_b), 2.1, facecolor="#EA580C", edgecolor="#0F172A", lw=0.7, zorder=6))
    ax_info.text(17.0, 74.0, "12x Ø2,8 mm\nkromstålkugler\n(G10 periferi)", fontsize=5.3, fontweight="bold", color="#9A3412", ha="center", va="center", zorder=6)
    ax_info.text(83.0, 74.0, "Hult Ø8/Ø6 mm\ncenter-kabelrør\n(J5/J6/G1 ledn.)", fontsize=5.3, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=6)
    ax_info.text(50.0, 43.5, "100 % Tandhjulsfrit Rev I-håndled — direkte 1:1 (eller 30:1 Rinnegan opgrad.)", fontsize=5.1, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Læg 12x Ø2,8 mm stålkugler",
            "   i fedt i J4 & J6 kuglebanen",
            "2. Før J5/J6/G1-kabler gennem",
            "   det hule Ø8/Ø6 mm kabelrør",
            "3. Kontrollér slørfri 360° roll",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Saml aldrig uden alle 12 kugler",
            "   i både J4 og J6 kuglebanen!",
            "2. Klem ikke kabler i J5-gaffel",
            "   ved ±75° håndleds-pitch",
            "3. Brug kun PTFE-/silikonefedt",
        ],
    )
    save_ikea_step(fig, 7)

    # --------------------------------------------------------------------------
    # TRIN 8: Quarter-Turn Bajonet (J6) & Scotch-Yoke Parallel-Griber (G1..G4)
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-345.0, 82.0, -120.0)
    tgt = (-272.0, 35.6, -182.4)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    plot_polylines(ax, extract_hlr_polylines(solids["J5_RINNEGAN_WRIST"], cam, tgt, up_y), "#94A3B8", 0.85, 6, halo_lw=1.6, alpha=0.55)
    plot_polylines(ax, extract_hlr_polylines(solids["J6_QUICK_CHANGE"], cam, tgt, up_y), "#475569", 1.05, 10, halo_lw=2.0, alpha=0.85)

    g1_exp = solids["G1"].moved(Pos(-16.0, 0.0, 0.0))
    g3_exp = solids["G3"].moved(Pos(-36.0, 0.0, 14.0))
    g4_exp = solids["G4"].moved(Pos(-36.0, 0.0, -14.0))
    g2_exp = solids["G2"].moved(Pos(-56.0, 0.0, 0.0))
    sg_exp = servo_mic.moved(Rot(0, -90, -90)).moved(Pos(-282.0, 58.0, -182.4))

    plot_polylines(ax, extract_hlr_polylines(g1_exp, cam, tgt, up_y), "#0F172A", 1.25, 18, halo_lw=2.6)
    plot_polylines(ax, extract_hlr_polylines(sg_exp, cam, tgt, up_y), "#EA580C", 1.15, 20, halo_lw=2.4)
    plot_polylines(ax, extract_hlr_polylines(g3_exp, cam, tgt, up_y), "#0284C7", 1.25, 22, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(g4_exp, cam, tgt, up_y), "#0284C7", 1.25, 22, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(g2_exp, cam, tgt, up_y), "#0369A1", 1.30, 25, halo_lw=2.6)

    draw_explosion_arrow_3d(ax, (-262.0, 35.6, -182.4), (-248.0, 35.6, -182.4), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-282.0, 54.0, -182.4), (-282.0, 44.0, -182.4), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-314.0, 35.6, -158.0), (-302.0, 35.6, -170.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-314.0, 35.6, -206.0), (-302.0, 35.6, -193.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-342.0, 35.6, -182.4), (-304.0, 35.6, -182.4), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (-248.0, 26.0, -182.4), (22.0, -14.0), "J6 Quarter-Turn Bajonet (90°)\n+ 1x Radial M3x6 Låseskrue", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-282.0, 62.0, -182.4), (6.0, 12.0), "G1 Griber-Servo (MG90S/SG90)\nHome = 40° (978 µs), 39°..65,2°", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-326.0, 26.0, -152.0), (14.0, -14.0), "G3 & G4 Svalehale-Kæber\n(45° V-styr + Scotch-Yoke slids)", p_tgt, u_vec, v_vec, bg_color="#0284C7", border_color="#38BDF8")
    draw_callout_3d(ax, (-344.0, 44.6, -182.4), (-14.0, 10.0), "G2 Frontdæksel (2x M3x10)\nL_tool = 74,0 mm til TCP", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")

    ax.set_xlim(-100, 96)
    ax.set_ylim(-50, 50)
    draw_step_badge(ax, 8, "Quarter-Turn Bajonet (J6) & Scotch-Yoke Parallel-Griber (G1..G4, L_tool = 74 mm)")

    draw_info_header(ax_info, "DETALJE-LUP: SCOTCH-YOKE KULISSE & 45° SVALEHALE", "65,22° (Åben) -> 38,95° (Lukket) = 2,00 mm Slag pr. Kæbe")
    # Tegn Scotch-Yoke mekanisme i luppen
    ax_info.add_patch(MplCircle((50, 62), 4.0, facecolor="#EA580C", edgecolor="#0F172A", lw=1.2, zorder=5))
    ax_info.plot([34, 66], [70, 54], color="#EA580C", lw=3.2, solid_capstyle="round", zorder=4)
    ax_info.add_patch(MplCircle((34, 70), 2.2, facecolor="white", edgecolor="#0F172A", lw=1.2, zorder=6))
    ax_info.add_patch(MplCircle((66, 54), 2.2, facecolor="white", edgecolor="#0F172A", lw=1.2, zorder=6))
    # G3 og G4 kulissespor
    ax_info.add_patch(Rectangle((12, 66.5), 30, 7, facecolor="#E0F2FE", edgecolor="#0284C7", lw=1.3, zorder=3))
    ax_info.add_patch(Rectangle((58, 50.5), 30, 7, facecolor="#E0F2FE", edgecolor="#0284C7", lw=1.3, zorder=3))
    ax_info.text(22, 77, "G3 Kæbe (+Z)\n5,2x2,2 mm slids", fontsize=5.4, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=5)
    ax_info.text(78, 46, "G4 Kæbe (-Z)\n0,20 mm V-styr", fontsize=5.4, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Sæt Ø1,90 mm drivstifter",
            "   i SG90-hornets yderhuller",
            "2. Smør 45° V-spor og slids",
            "   med en dråbe PTFE-fedt",
            "3. Brug kun 39,0°..65,2° område!",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Send ALDRIG 0° eller 180°",
            "   til SG90 (låser kulissen!)",
            "2. Spænd ikke G2-skruerne så",
            "   G3/G4 klemmer i V-sporet",
            "3. Glem ikke O-ring i rillen",
        ],
    )
    save_ikea_step(fig, 8)

    # --------------------------------------------------------------------------
    # TRIN 9: Teleop Master-Arm (6-DOF System) (POT_B, POT_RB, POT_MA_2, POT_FA, POT_G)
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-95.0, -95.0, 95.0)
    tgt = (-4.0, -10.0, 48.0)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_z)

    pot_b = solids["POT_B"]
    pot_rb = solids["POT_RB"].moved(Pos(0.0, 0.0, 12.0))
    pot_ma = solids["POT_MA_2"].moved(Pos(-16.0, 0.0, 12.0))
    pot_fa = solids["POT_FA"].moved(Pos(-28.0, 0.0, 18.0))
    pot_g = solids["POT_G"].moved(Pos(-40.0, 6.0, 24.0))

    plot_polylines(ax, extract_hlr_polylines(pot_b, cam, tgt, up_z), "#0F172A", 1.20, 15, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(pot_rb, cam, tgt, up_z), "#0284C7", 1.20, 18, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(pot_ma, cam, tgt, up_z), "#0F172A", 1.20, 20, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(pot_fa, cam, tgt, up_z), "#0284C7", 1.20, 22, halo_lw=2.5)
    plot_polylines(ax, extract_hlr_polylines(pot_g, cam, tgt, up_z), "#EA580C", 1.30, 25, halo_lw=2.6)

    wh = make_wh148_brep()
    wh1 = wh.moved(Pos(0.0, 0.0, -14.0))
    plot_polylines(ax, extract_hlr_polylines(wh1, cam, tgt, up_z), "#EA580C", 1.15, 14, halo_lw=2.3)

    draw_explosion_arrow_3d(ax, (0.0, 0.0, -6.0), (0.0, 0.0, 8.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (0.0, 0.0, 32.0), (0.0, 0.0, 21.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-30.0, 0.0, 49.0), (-14.0, 0.0, 49.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-42.0, -45.0, 55.0), (-16.0, -45.0, 49.0), p_tgt, u_vec, v_vec)
    draw_explosion_arrow_3d(ax, (-54.0, 18.0, 108.0), (-28.0, 12.0, 102.0), p_tgt, u_vec, v_vec)

    draw_callout_3d(ax, (12.0, 12.0, 2.0), (24.0, -14.0), "POT_B Base + WH148 J1\n(Indføres nedefra + 5,5 mm M7-møtrik)", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (8.0, 8.0, 48.0), (28.0, 4.0), "POT_RB Skuldertårn\n(M3 klemnav + J2 WH148 kop)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-16.0, -35.0, 49.0), (-26.0, -14.0), "POT_MA_2 Z-Trindelt Overarm\n(Frigang for fuld 5,5 mm M7-møtrik!)", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-44.0, -25.0, 102.0), (-26.0, 10.0), "POT_FA L-Underarm\n(±45° fri vandring på alle 4 led)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-42.0, 38.0, 112.0), (30.0, 2.0), "POT_G Hoved + 12x12 Knap\n(GPIO 25 Griber Toggle)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")

    ax.set_xlim(-98, 98)
    ax.set_ylim(-72, 80)
    draw_step_badge(ax, 9, "Samling af Teleop Master-Arm (6-DOF System: POT_B..G, 4x WH148 B10K & M7)")

    draw_info_header(ax_info, "DETALJE-LUP: 1:1 WH148 & FULD 5,5 MM M7-MØTRIK", "Bund-Indføring i POT_B + Split-Clamp Klemnav på Ø6,0 mm Aksel")
    # Snit af WH148 + M7 møtrik + klemnav i luppen
    ax_info.add_patch(Rectangle((8, 52), 26, 22, facecolor="#FDBA74", edgecolor="#EA580C", lw=1.3, zorder=3))
    ax_info.text(21, 63, "1:1 WH148\nB10K Hus", fontsize=5.5, fontweight="bold", color="#7C2D12", ha="center", va="center", zorder=4)
    ax_info.add_patch(Rectangle((34, 50), 8, 26, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.3, zorder=4))
    ax_info.add_patch(Rectangle((42, 55), 14, 16, facecolor="#FDE047", edgecolor="#CA8A04", lw=1.3, zorder=5))
    ax_info.text(49, 63, "DIN 934\nM7 (5,5mm)", fontsize=5.1, fontweight="bold", color="#713F12", ha="center", va="center", zorder=6)
    ax_info.add_patch(Rectangle((56, 59.5), 32, 7, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.2, zorder=4))
    ax_info.add_patch(Rectangle((60, 52), 26, 22, facecolor="#E0F2FE", edgecolor="#0284C7", lw=1.4, zorder=5))
    ax_info.text(73, 63, "Split-Clamp\nNav (M3 bolt)", fontsize=5.3, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=6)
    ax_info.text(50, 44.5, "0,60 mm aksial luft mellem M7-møtrik og klemnav ved J1..J4!", fontsize=5.5, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "RIGTIGT (OK)",
        [
            "1. Stik J1 WH148 op nedefra i",
            "   POT_B så antirotations-tap låser",
            "2. Spænd de 5,5 mm M7-møtrikker",
            "   og centrér potmetre i 50% (5kΩ)",
            "3. Forbind kun WH148 til 3,3V!",
        ],
        "FORKERT (UNDGÅ)",
        [
            "1. Forbind ALDRIG WH148 til 5V",
            "   eller 6V (ESP32 ADC max 3,3V!)",
            "2. Spænd ikke klemnav før både",
            "   potmeter og arm står i 90° midt",
            "3. Glem ikke 12x12 knap i POT_G",
        ],
    )
    save_ikea_step(fig, 9)

    # --------------------------------------------------------------------------
    # TRIN 10: Komplet Samlet Pakke 1 (Hoved-Robot i Hero-Pose + Master-Arm & FAT)
    # --------------------------------------------------------------------------
    fig, ax, ax_info = create_ikea_figure()
    cam = (-310.0, 95.0, -45.0)
    tgt = (-155.0, -5.0, -182.5)
    p_tgt, u_vec, v_vec, _ = compute_camera_basis(cam, tgt, up_y)

    # Sæt Hoved-Robotten i en flot repræsentativ positur (J2=+18°, J3=-18°, J5=+8°)
    posed = {}
    for n in ("MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2", "NS1", "NS2", "B1", "B2"):
        posed[n] = solids[n]
    for n in ("M1", "M2"):
        posed[n] = _rotate_solid_around(solids[n], (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
    for n in ("F1", "F2", "J4_RINNEGAN_ROLL"):
        s1 = _rotate_solid_around(solids[n], (-100.0, 0.0, -182.5), (0, 0, 1), -18.0)
        posed[n] = _rotate_solid_around(s1, (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
    for n in ("J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE", "G1", "G2", "G3", "G4"):
        s0 = _rotate_solid_around(solids[n], (-182.703, 35.5, -182.5), (0, 0, 1), 8.0)
        s1 = _rotate_solid_around(s0, (-100.0, 0.0, -182.5), (0, 0, 1), -18.0)
        posed[n] = _rotate_solid_around(s1, (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)

    for n in ("MB1", "MB2", "MB3", "MB4", "S1", "S2", "NS1", "NS2"):
        plot_polylines(ax, extract_hlr_polylines(posed[n], cam, tgt, up_y), "#334155", 0.95, 10, halo_lw=1.9)
    for n in ("MB1R", "B2", "M2", "F2", "J4_RINNEGAN_ROLL", "G2"):
        plot_polylines(ax, extract_hlr_polylines(posed[n], cam, tgt, up_y), "#0284C7", 1.15, 18, halo_lw=2.3)
    for n in ("B1", "M1", "F1", "J6_QUICK_CHANGE", "G1"):
        plot_polylines(ax, extract_hlr_polylines(posed[n], cam, tgt, up_y), "#0F172A", 1.15, 16, halo_lw=2.3)
    for n in ("J5_RINNEGAN_WRIST", "G3", "G4"):
        plot_polylines(ax, extract_hlr_polylines(posed[n], cam, tgt, up_y), "#EA580C", 1.15, 22, halo_lw=2.3)

    # Placér den samlede Master-Arm foran på skrivebordet (drejet så Z-op bliver Y-op i robot-koordinater)
    for pn, pcol in [("POT_B", "#0F172A"), ("POT_RB", "#0284C7"), ("POT_MA_2", "#0F172A"), ("POT_FA", "#0284C7"), ("POT_G", "#EA580C")]:
        pm = solids[pn].moved(Rot(-90, 0, 0)).moved(Pos(-85.0, -76.0, -125.0))
        plot_polylines(ax, extract_hlr_polylines(pm, cam, tgt, up_y), pcol, 1.10, 24, halo_lw=2.2)

    draw_callout_3d(ax, (-190.0, 0.0, -150.0), (-32.0, -14.0), "J2 & J3 Dobbelt Stålkugleleje-Led\n(2x 6704ZZ Ø20xØ27x4 + 2x 625ZZ)", p_tgt, u_vec, v_vec, bg_color="#0369A1", border_color="#38BDF8")
    draw_callout_3d(ax, (-135.0, 12.0, -150.0), (30.0, 16.0), "L1 = 90,0 mm Kassedrager-Overarm\n+ Tandhjulsfri F1/F2 Underarm", p_tgt, u_vec, v_vec)
    draw_callout_3d(ax, (-235.0, 52.0, -182.5), (-18.0, 14.0), "Size-S Rinnegan 3-Akse Håndled\n(J4/J5/J6 Bajonet + G1..G4 Griber)", p_tgt, u_vec, v_vec, bg_color="#9A3412", border_color="#F97316")
    draw_callout_3d(ax, (-85.0, -25.0, -125.0), (18.0, -18.0), "Teleop Master-Arm (6-DOF System)\n(GPIO 32..35 ADC1 + GPIO 25 Knap)", p_tgt, u_vec, v_vec, bg_color="#0F172A", border_color="#38BDF8")

    ax.set_xlim(-168, 158)
    ax.set_ylim(-98, 96)
    draw_step_badge(ax, 10, "Komplet Samlet Pakke 1 (Hoved-Robot + Master-Arm), Kabelføring & FAT-Kontrol")

    draw_info_header(ax_info, "DETALJE-LUP: PINOUT & 4-PUNKTS FAT-KONTROL", "200 Hz Deterministisk CRC-16/CCITT @ 921600 Baud")
    ax_info.add_patch(FancyBboxPatch((4, 43.5), 92, 40, boxstyle="round,pad=0.2,rounding_size=2.0", facecolor="#F8FAFC", edgecolor="#0284C7", lw=1.3, zorder=3))
    rows_pin = [
        ("J1 Base (MG996R)", "PCA CH0 / GPIO 16", "Home 90° = 1470 µs"),
        ("J2 Skulder (DS3218)", "PCA CH1 / GPIO 17", "Home 90° = 1167 µs"),
        ("J3 Albue (MG996R)", "PCA CH2 / GPIO 18", "Home 90° = 1470 µs"),
        ("J4 Rinnegan (MG90S)", "PCA CH3 / GPIO 19", "Home 90° = 1450 µs"),
        ("J5 Wrist-Pitch (MG90S)", "PCA CH4 / GPIO 27", "Home 90° = 1450 µs"),
        ("J6 Tool-Roll (MG90S)", "PCA CH5 / GPIO 14", "Home 90° = 1450 µs"),
        ("G1 Griber (MG90S)", "PCA CH6 / GPIO 23", "39°..65,2° (978 µs)"),
        ("Master Pot 1..4 + Knap", "GPIO 32..35 + 25", "3,3V ADC1 + Pullup"),
    ]
    for r_i, (c1, c2, c3) in enumerate(rows_pin):
        y_r = 80.5 - r_i * 4.9
        ax_info.text(6.5, y_r, c1, fontsize=5.3, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=4)
        ax_info.text(44.0, y_r, c2, fontsize=5.2, color="#0369A1", ha="left", va="center", zorder=4)
        ax_info.text(94.0, y_r, c3, fontsize=5.2, fontweight="bold", color="#EA580C", ha="right", va="center", zorder=4)

    draw_ok_not_ok_box(
        ax_info, 4.0, 36.5,
        "FAT GODKENDT (OK)",
        [
            "1. Fæstn kabler i de forsænkede",
            "   +Z strip-øjer med Ø15 mm sløjfe",
            "2. Kør deterministic_serial_master",
            "   --test -> ALL 4 TESTS PASSED!",
            "3. Verificér Live Teleop Override",
        ],
        "FAT AFVIST (STOP)",
        [
            "1. Stramme servokabler der",
            "   hænger i J2/J3/J4 ved ±30°",
            "2. Manglende fælles GND mellem",
            "   6A PSU og ESP32 (giver jitter)",
            "3. Slør i koaksiale led / M3x20",
        ],
    )
    save_ikea_step(fig, 10)


if __name__ == "__main__":
    generate_all_10_pakke1_steps()
