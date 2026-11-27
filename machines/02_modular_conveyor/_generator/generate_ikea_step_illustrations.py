#!/usr/bin/env python3
"""
AAMS Pakke 2: Generator for 10 IKEA-Stil Isometriske Samletrin-Illustrationer (Rev K1)
======================================================================================
Genererer 10 knivskarpe OpenCASCADE 8.0 B-Rep HLR isometriske eksploderede samletrin
(ikea_step_01.png .. ikea_step_10.png i 300 DPI) i fuld overensstemmelse med Rev K1:
  - Dæmpet teknisk grå kontekst-geometri for allerede monterede dele
  - Fremhævet marineblå/cyan geometri med hvid kontur-glorie for nye dele i hvert trin
  - Eksakte 3D->2D projekterede eksplosionslinjer, orange monteringspile og nummererede
    IKEA-callout-bobler
  - Dedikeret IKEA Detalje-Lup / RIGTIGT (✓) vs. FORKERT (✗) infoboks i højre side af hvert panel
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import build123d as bd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
OUT_DIR = ROOT_DIR / "05_assembly_guide" / "images" / "ikea_steps"

sys.path.insert(0, str(GEN_DIR))
import verify_conveyor_interferences as vci


# ==============================================================================
# 1. 3D -> 2D PROJEKTIONS-MATEMATIK & OPENCASCADE HLR TIL MATPLOTLIB
# ==============================================================================
def compute_camera_basis(
    cam_origin: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up_vec: tuple[float, float, float] = (0.0, 0.0, 1.0),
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
    sample_step_mm: float = 0.9,
) -> list[np.ndarray]:
    vis_edges, _ = shape.project_to_viewport(
        cam_origin, viewport_up=(0.0, 0.0, 1.0), look_at=look_at
    )
    polylines: list[np.ndarray] = []
    for edge in vis_edges:
        length = edge.length
        if length < 1e-3:
            continue
        n_pts = max(2, min(80, math.ceil(length / sample_step_mm) + 1))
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


# ==============================================================================
# 2. HJÆLPEFUNKTIONER TIL IKEA-PILE, CALLOUT-BOBLER & DETALJE-BOKSE
# ==============================================================================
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
    arrow = FancyArrowPatch(
        (x0, y0),
        (x1, y1),
        arrowstyle="-|>,head_length=5.5,head_width=3.2",
        color=color,
        lw=lw,
        linestyle="solid" if not dashed else "none",
        zorder=zorder,
    )
    ax.add_patch(arrow)
    if dashed:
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
        bbox={
            "boxstyle": "round,pad=0.28,rounding_size=0.45",
            "facecolor": bg_color,
            "edgecolor": border_color,
            "linewidth": 1.3,
        },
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


def draw_step_badge(ax_main: plt.Axes, step_num: int, title_short: str, x_min: float, y_max: float) -> None:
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
        bbox={
            "boxstyle": "round,pad=0.30,rounding_size=0.35",
            "facecolor": "#0F172A",
            "edgecolor": "#0284C7",
            "linewidth": 1.5,
        },
    )
    x_title = 0.095 if step_num < 10 else 0.104
    fig.text(
        x_title,
        0.945,
        title_short,
        fontsize=9.1,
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
    fs_title = 6.5 if len(title) > 46 else 7.0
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
            fontsize=6.0,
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
        linewidth=1.2,
        zorder=2,
    )
    ax_info.add_patch(ok_box)
    ax_info.text(
        26.0,
        y_bottom + height - 3.3,
        "✓ RIGTIGT (OK)",
        fontsize=6.7,
        fontweight="bold",
        color="#047857",
        ha="center",
        va="center",
        zorder=3,
    )
    ax_info.text(
        26.0,
        y_bottom + height - 7.3,
        ok_title,
        fontsize=6.0,
        fontweight="bold",
        color="#065F46",
        ha="center",
        va="center",
        zorder=3,
    )
    ax_info.plot([5.5, 46.5], [y_bottom + height - 9.8, y_bottom + height - 9.8], color="#A7F3D0", lw=0.8, zorder=3)
    for i, ln in enumerate(ok_lines):
        ax_info.text(
            5.2,
            y_bottom + height - 13.5 - i * 6.8,
            f"✓ {ln}",
            fontsize=5.45,
            color="#064E3B",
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
        linewidth=1.2,
        zorder=2,
    )
    ax_info.add_patch(bad_box)
    ax_info.text(
        74.0,
        y_bottom + height - 3.3,
        "✗ FORKERT (UNDGÅ)",
        fontsize=6.7,
        fontweight="bold",
        color="#B91C1C",
        ha="center",
        va="center",
        zorder=3,
    )
    ax_info.text(
        74.0,
        y_bottom + height - 7.3,
        bad_title,
        fontsize=6.0,
        fontweight="bold",
        color="#991B1B",
        ha="center",
        va="center",
        zorder=3,
    )
    ax_info.plot([53.5, 94.5], [y_bottom + height - 9.8, y_bottom + height - 9.8], color="#FECACA", lw=0.8, zorder=3)
    for i, ln in enumerate(bad_lines):
        ax_info.text(
            53.2,
            y_bottom + height - 13.5 - i * 6.8,
            f"✗ {ln}",
            fontsize=5.45,
            color="#7F1D1D",
            ha="left",
            va="center",
            zorder=3,
        )


def save_step_fig(fig: plt.Figure, filename: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_png = OUT_DIR / f"{filename}.png"
    fig.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"  [OK] Genereret IKEA-trin (Rev K1): {out_png.name}")
    return out_png


# ==============================================================================
# 3. COTS 3D-MODELBYGGERE (100% REV K1 KOORDINATER)
# ==============================================================================
def build_cots_608zz(x_pos: float, y_pos: float) -> bd.Part:
    with bd.BuildPart() as bp, bd.Locations(bd.Pos(x_pos, y_pos, vci.DECK_Z) * bd.Rot(90, 0, 0)):
        bd.Cylinder(radius=11.0, height=7.0)
        bd.Cylinder(radius=4.0, height=9.0, mode=bd.Mode.SUBTRACT)
    return bp.part


def build_cots_din705_a8(x_pos: float, y_pos: float) -> bd.Part:
    with bd.BuildPart() as bp, bd.Locations(bd.Pos(x_pos, y_pos, vci.DECK_Z) * bd.Rot(90, 0, 0)):
        bd.Cylinder(radius=8.0, height=8.0)   # DIN 705 A8: OD=16 mm, B=8 mm
        bd.Cylinder(radius=4.0, height=9.5, mode=bd.Mode.SUBTRACT)
    return bp.part


def build_cots_shim(x_pos: float, y_pos: float) -> bd.Part:
    with bd.BuildPart() as bp, bd.Locations(bd.Pos(x_pos, y_pos, vci.DECK_Z) * bd.Rot(90, 0, 0)):
        bd.Cylinder(radius=5.5, height=1.5)   # Ø8 x Ø11 x 1,5 mm afstandsshim
        bd.Cylinder(radius=4.0, height=2.5, mode=bd.Mode.SUBTRACT)
    return bp.part


def build_cots_ret_washer(x_pos: float, y_pos: float, z_pos: float, side_sgn: float) -> bd.Part:
    with bd.BuildPart() as bp:
        with bd.Locations(bd.Pos(0.0, side_sgn * 0.4, 0.0) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=6.0, height=0.8)   # Ø12 x 0,8 mm skive
        with bd.Locations(bd.Pos(0.0, side_sgn * 1.8, 0.0) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=2.75, height=2.0)  # M3x6 hoved
    return bp.part.moved(bd.Pos(x_pos, y_pos, z_pos))


def build_cots_vslot_2020(length_mm: float, y_pos: float) -> bd.Part:
    with bd.BuildPart() as bp:
        bd.Box(length_mm, 20.0, 20.0)
        for sz in (-9.0, 9.0):
            with bd.Locations((0.0, 0.0, sz)):
                bd.Box(length_mm + 2.0, 6.0, 2.2, mode=bd.Mode.SUBTRACT)
        for sy_slot in (-9.0, 9.0):
            with bd.Locations((0.0, sy_slot, 0.0)):
                bd.Box(length_mm + 2.0, 2.2, 6.0, mode=bd.Mode.SUBTRACT)
    return bp.part.moved(bd.Pos(0.5 * vci.CENTER_DIST, y_pos, vci.VSLOT_Z))


def build_cots_coupler() -> bd.Part:
    with bd.BuildPart() as bp, bd.Locations(bd.Pos(0.0, -48.0, vci.DECK_Z) * bd.Rot(90, 0, 0)):
        bd.Cylinder(radius=9.5, height=25.0)
    return bp.part


def build_cots_nema17() -> bd.Part:
    with bd.BuildPart() as bp:
        with bd.Locations((0.0, -93.5, vci.DECK_Z)):
            bd.Box(42.3, 40.0, 42.3)
        with bd.Locations((0.0, -108.0, vci.DECK_Z - 26.0)):
            bd.Box(12.0, 10.0, 12.0)  # Nedadvendt (-Z) JST-stik!
        with bd.Locations(bd.Pos(0.0, -72.5, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=11.0, height=2.0)
    return bp.part


def build_cots_m12() -> bd.Part:
    gantry_z0 = vci.DECK_Z + 7.5  # 89.5 mm
    m12_tip_z = 133.59
    with bd.BuildPart() as bp:
        with bd.Locations((vci.GANTRY_X + 15.0, 0.0, m12_tip_z + 31.0)):
            bd.Cylinder(radius=5.9, height=62.0)
        with bd.Locations((vci.GANTRY_X + 15.0, 0.0, gantry_z0 + 51.0)):
            bd.Cylinder(radius=9.8, height=4.0)
        with bd.Locations((vci.GANTRY_X + 15.0, 0.0, gantry_z0 + 66.0)):
            bd.Cylinder(radius=9.8, height=4.0)
    return bp.part


def build_cots_tcs34725() -> bd.Part:
    gantry_z0 = vci.DECK_Z + 7.5  # 89.5 mm
    z_rgb = gantry_z0 + 60.92     # 150.42 mm
    with bd.BuildPart() as bp:
        with bd.Locations((vci.GANTRY_X - 10.0, 0.0, z_rgb + 0.8)):
            bd.Box(20.32, 20.32, 1.6)
        for mx in (-7.62, 7.62):
            with bd.Locations((vci.GANTRY_X - 10.0 + mx, 7.62, z_rgb + 0.8)):
                bd.Cylinder(radius=1.25, height=3.0, mode=bd.Mode.SUBTRACT)
        with bd.Locations((vci.GANTRY_X - 10.0, -8.5, z_rgb + 2.7)):
            bd.Box(17.8, 2.4, 2.2)
    return bp.part


def build_cots_fc03() -> bd.Part:
    with bd.BuildPart() as bp:
        with bd.Locations((-5.0, 0.0, 0.8)):
            bd.Box(14.0, 15.0, 1.6)
        with bd.Locations((17.5, -5.15, 0.8)):
            bd.Box(12.0, 4.7, 1.6)
        with bd.Locations((17.5, 5.15, 0.8)):
            bd.Box(12.0, 4.7, 1.6)
        with bd.Locations((10.25, 0.0, 3.5)):
            bd.Box(2.5, 5.6, 3.8)
        with bd.Locations((16.1, -4.7, 5.4)):
            bd.Box(14.2, 3.8, 7.6)
        with bd.Locations((16.1, 4.7, 5.4)):
            bd.Box(14.2, 3.8, 7.6)
    return bp.part.moved(bd.Pos(vci.CENTER_DIST - 30.8, 52.5, vci.DECK_Z - 5.4))


def build_cots_pcbs() -> list[bd.Part]:
    with bd.BuildPart() as p1:
        with bd.Locations((vci.GANTRY_X - 46.0, 0.0, 7.85)):
            bd.Box(28.3, 51.5, 1.6)
        with bd.Locations((vci.GANTRY_X - 46.0, 2.0, 10.65)):
            bd.Box(18.0, 38.0, 4.0)
    with bd.BuildPart() as p2:
        with bd.Locations((vci.GANTRY_X - 9.5, 0.0, 4.40)):
            bd.Box(28.0, 50.0, 1.6)
        with bd.Locations((vci.GANTRY_X - 9.5, -18.5, 11.95)):
            bd.Box(16.0, 21.0, 13.5)
    with bd.BuildPart() as p3, bd.Locations((vci.GANTRY_X + 20.5, 0.0, 11.1)):
        bd.Box(21.0, 43.2, 11.0)
    with bd.BuildPart() as p4:
        with bd.Locations((vci.GANTRY_X + 50.0, 0.0, 6.35)):
            bd.Box(30.0, 42.0, 1.6)
        with bd.Locations((vci.GANTRY_X + 50.0, 0.0, 14.0)):
            bd.Box(15.2, 20.3, 6.0)
    return [p1.part, p2.part, p3.part, p4.part]


# ==============================================================================
# 4. BYG ALLE 10 IKEA-SAMLETRIN (STEP 01 .. STEP 10 — REV K1)
# ==============================================================================
def generate_all_ikea_steps() -> None:
    print("Indlæser OpenCASCADE 8.0 B-Rep STEP-emner (Rev K1) til de 10 IKEA-samletrin...")
    s_l_raw = bd.import_step(str(STEP_DIR / "CONV_01_Frame_Side_L.step"))
    s_r_raw = bd.import_step(str(STEP_DIR / "CONV_02_Frame_Side_R.step"))
    s_m_raw = bd.import_step(str(STEP_DIR / "CONV_03_Motor_Mount.step"))
    s_d_raw = bd.import_step(str(STEP_DIR / "CONV_04_Drive_Sprocket_12T.step"))
    s_i_raw = bd.import_step(str(STEP_DIR / "CONV_05_Idler_Sprocket_12T.step"))
    s_c_raw = bd.import_step(str(STEP_DIR / "CONV_06_Chain_Link.step"))
    s_g_raw = bd.import_step(str(STEP_DIR / "CONV_07_Sensor_Gantry.step"))
    s_e_raw = bd.import_step(str(STEP_DIR / "CONV_08_Encoder_Wheel_20Slot.step"))
    s_b_raw = bd.import_step(str(STEP_DIR / "CONV_09_Electronics_Box_ESP32.step"))
    s_ch_raw = bd.import_step(str(STEP_DIR / "CONV_10_Sorting_Chute_End.step"))
    s_lg_raw = bd.import_step(str(STEP_DIR / "CONV_11_Support_Leg_x2.step"))
    s_pk_raw = bd.import_step(str(STEP_DIR / "CONV_12_Workpiece_Puck_35mm.step"))
    s_lid_raw = bd.import_step(str(STEP_DIR / "CONV_13_Electronics_Box_Lid.step"))
    s_sl_raw = bd.import_step(str(STEP_DIR / "CONV_14_Tensioner_Slider_x2.step"))

    C = vci.CENTER_DIST
    Z_D = vci.DECK_Z    # 82.0 mm
    Z_VS = vci.VSLOT_Z  # 56.0 mm

    # Placerede basis-solids i 1:1 verdenskoordinater (Rev K1)
    rail_l = bd.Pos(0, -29.0, Z_D) * s_l_raw
    rail_r = bd.Pos(0,  29.0, Z_D) * s_r_raw
    slider_l = bd.Pos(C, -29.0, Z_D) * bd.Rot(180, 0, 0) * s_sl_raw
    slider_r = bd.Pos(C,  29.0, Z_D) * s_sl_raw
    vslot_l = build_cots_vslot_2020(188.0, -36.0)
    vslot_r = build_cots_vslot_2020(188.0,  36.0)
    leg_1 = bd.Pos(35.0, 0, 0) * s_lg_raw
    leg_2 = bd.Pos(C - 35.0, 0, 0) * s_lg_raw
    bearings_4 = [
        build_cots_608zz(0.0, -29.0),
        build_cots_608zz(0.0,  29.0),
        build_cots_608zz(C,   -29.0),
        build_cots_608zz(C,    29.0),
    ]
    sprocket_dr = bd.Pos(0.0, 0.0, Z_D) * s_d_raw
    sprocket_id = bd.Pos(C,   0.0, Z_D) * s_i_raw
    shaft_dr = bd.Pos(0.0, 1.0, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(4.0, 95.0)
    shaft_id = bd.Pos(C,   5.5, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(4.0, 95.0)
    col_dr = build_cots_din705_a8(0.0, 38.0)
    shim_dr = build_cots_shim(0.0, 33.25)
    ret_dr = build_cots_ret_washer(0.0, 32.5, Z_D + 15.2, 1.0)
    col_id = build_cots_din705_a8(C, -38.0)
    ret_id_l = build_cots_ret_washer(C, -32.5, Z_D + 16.2, -1.0)
    ret_id_r = build_cots_ret_washer(C,  32.5, Z_D + 16.2,  1.0)

    mot_mount = bd.Pos(0.0, -53.0, Z_D) * s_m_raw
    nema17 = build_cots_nema17()
    coupler = build_cots_coupler()
    enc_wheel = bd.Pos(C, 52.5, Z_D) * s_e_raw
    fc03 = build_cots_fc03()
    chute = bd.Pos(C + 36.5, 0.0, Z_D + 12.0) * s_ch_raw
    gantry = bd.Pos(vci.GANTRY_X, 0.0, Z_D + 7.5) * s_g_raw
    m12_s = build_cots_m12()
    rgb_s = build_cots_tcs34725()
    ebox = bd.Pos(vci.GANTRY_X, 0.0, 0.0) * s_b_raw
    elid = bd.Pos(vci.GANTRY_X, 0.0, 32.75) * s_lid_raw
    esp_pcb, w55_pcb, lm_pcb, tmc_pcb = build_cots_pcbs()

    # Forudberegn eksakt lukket 44-leds kædeløb via Rev K1 delt-hængsel solver
    pins_44, _ = vci.solve_closed_chain_pins(vci.N_LINKS, C, dc_mm=0.0)
    chain_all_solids, _, _ = vci.place_chain_links_from_pins(s_c_raw, pins_44)
    r_poly = vci.PITCH_MM / (2.0 * math.sin(math.pi / vci.Z_TEETH))
    r_poly_origin = r_poly * math.cos(math.pi / vci.Z_TEETH) + 1.20
    puck_z = Z_D + r_poly_origin + 3.0  # 114.19 mm

    # --------------------------------------------------------------------------
    # TRIN 1: Sidevanger (CONV_01/02), 2x CONV_14 Slæder, 4x 608ZZ & M3x16 Strammere
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam1 = (380.0, -480.0, 360.0)
    tgt1 = (120.0, 0.0, Z_D)
    p_t1, u1, v1, _ = compute_camera_basis(cam1, tgt1)

    sl_exp_l = bd.Pos(C, -52.0, Z_D) * bd.Rot(180, 0, 0) * s_sl_raw
    sl_exp_r = bd.Pos(C,  52.0, Z_D) * s_sl_raw
    br_exp = [
        build_cots_608zz(0.0, -68.0),
        build_cots_608zz(0.0,  68.0),
        build_cots_608zz(C,   -76.0),
        build_cots_608zz(C,    76.0),
    ]
    m3_tens_l = bd.Pos(C + 52.0, -29.0, Z_D) * bd.Rot(0, 90, 0) * bd.Cylinder(1.5, 16.0)
    m3_tens_r = bd.Pos(C + 52.0,  29.0, Z_D) * bd.Rot(0, 90, 0) * bd.Cylinder(1.5, 16.0)

    poly_rails = extract_hlr_polylines(bd.Compound([rail_l, rail_r]), cam1, tgt1)
    poly_act1 = extract_hlr_polylines(bd.Compound(br_exp + [sl_exp_l, sl_exp_r, m3_tens_l, m3_tens_r]), cam1, tgt1)
    plot_polylines(ax_m, poly_rails, "#1E3A8A", 1.15, zorder=10)
    plot_polylines(ax_m, poly_act1, "#0284C7", 1.40, zorder=20, halo_lw=2.8)

    for bx in (0.0, C):
        draw_explosion_arrow_3d(ax_m, (bx, -72.0, Z_D), (bx, -33.0, Z_D), p_t1, u1, v1)
        draw_explosion_arrow_3d(ax_m, (bx,  72.0, Z_D), (bx,  33.0, Z_D), p_t1, u1, v1)
    draw_explosion_arrow_3d(ax_m, (C + 48.0, -29.0, Z_D), (C + 30.0, -29.0, Z_D), p_t1, u1, v1)
    draw_explosion_arrow_3d(ax_m, (C + 48.0,  29.0, Z_D), (C + 30.0,  29.0, Z_D), p_t1, u1, v1)

    draw_callout_3d(ax_m, (80.0, -29.0, Z_D - 15.0), (26.0, -32.0), "CONV_01 (Venstre)\n+ indvendige M4-møtrikker!", p_t1, u1, v1)
    draw_callout_3d(ax_m, (80.0,  29.0, Z_D + 18.0), (-20.0,  24.0), "CONV_02 (Højre m. FC-03 hylde)", p_t1, u1, v1)
    draw_callout_3d(ax_m, (0.0, -68.0, Z_D), (12.0, -24.0), "4x 608ZZ + 2x CONV_14 Slæder\n+ 3x M3x6 & Ø12x0,8 skive", p_t1, u1, v1, bg_color="#0284C7")
    draw_callout_3d(ax_m, (C + 52.0, -29.0, Z_D), (-22.0, -25.0), "2x M3x16 Træk-Strammer\n(fra X=C+30 ind i CONV_14!)", p_t1, u1, v1, bg_color="#EA580C")

    ax_m.set_xlim(-185, 195)
    ax_m.set_ylim(-76, 74)
    draw_step_badge(ax_m, 1, "Sidevanger (CONV_01/02), 2x CONV_14 Slæder, 4x 608ZZ & M3x16 Strammere", -185, 74)

    draw_info_header(ax_i, "DETALJE-LUP: LEJESÆDER, SKIVER & M4-LOMMER", "Pres 608ZZ i udefra + ilæg 8x M4-møtrikker FØR kæden!")
    ax_i.add_patch(Rectangle((10, 52), 26, 26, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((10, 72), 14, 6, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.0, zorder=4))
    ax_i.add_patch(Rectangle((44, 55), 14, 20, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.4, zorder=4))
    ax_i.add_patch(FancyArrowPatch((43, 65), (26, 65), arrowstyle="-|>,head_length=5,head_width=3", color="#EA580C", lw=1.8, zorder=5))
    ax_i.text(23, 47.5, "Stopskulder (Ø17,6 mm)\nved |Y|=25,5 mm", fontsize=6.1, fontweight="bold", color="#1E3A8A", ha="center", zorder=5)
    ax_i.text(74, 65, "608ZZ presses i\nudefra + sikres med\n3x M3x6 & Ø12 skive!", fontsize=6.4, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "M4-Lommer & Glideskinne",
        ["Glideskinne (Z=107,15) INDAD", "Alle 8x M4-møtrikker i vanger!", "M3-møtrik i CONV_14 slæder"],
        "Byttet V/H el. Glemt M4",
        ["Glideskinne vendt udad", "Glemte M4-møtrikker før kæde", "608ZZ presset skævt i sædet"],
    )
    save_step_fig(fig, "ikea_step_01")

    # --------------------------------------------------------------------------
    # TRIN 2: 2020 V-Slot Underramme, For-Indføring af 20x M4 T-Møtrikker & 2x CONV_11
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam2 = (370.0, -490.0, 340.0)
    tgt2 = (120.0, 0.0, Z_VS)
    p_t2, u2, v2, _ = compute_camera_basis(cam2, tgt2)

    leg1_exp = bd.Pos(35.0, 0.0, -28.0) * s_lg_raw
    leg2_exp = bd.Pos(C - 35.0, 0.0, -28.0) * s_lg_raw
    m4_rail_bolts = [
        bd.Pos(xv, yv, Z_D + 16.0) * bd.Cylinder(2.0, 10.0)
        for xv in (64.0, 96.0, 144.0, 176.0)
        for yv in (-36.0, 36.0)
    ]

    poly_ctx2 = extract_hlr_polylines(bd.Compound([rail_l, rail_r, slider_l, slider_r] + bearings_4), cam2, tgt2)
    poly_act2 = extract_hlr_polylines(bd.Compound([vslot_l, vslot_r, leg1_exp, leg2_exp] + m4_rail_bolts), cam2, tgt2)
    plot_polylines(ax_m, poly_ctx2, "#64748B", 0.75, zorder=10)
    plot_polylines(ax_m, poly_act2, "#0284C7", 1.35, zorder=20, halo_lw=2.6)

    for xv in (64.0, 96.0, 144.0, 176.0):
        draw_explosion_arrow_3d(ax_m, (xv, -36.0, Z_D + 14.0), (xv, -36.0, Z_VS + 12.0), p_t2, u2, v2)
    draw_explosion_arrow_3d(ax_m, (35.0, -48.0, -10.0), (35.0, -48.0, 22.0), p_t2, u2, v2)
    draw_explosion_arrow_3d(ax_m, (C - 35.0, -48.0, -10.0), (C - 35.0, -48.0, 22.0), p_t2, u2, v2)

    draw_callout_3d(ax_m, (120.0, -36.0, Z_VS), (-28.0, -18.0), "2x 2020 V-Slot (188 mm)\nved Z = 56,0 mm", p_t2, u2, v2, bg_color="#0284C7")
    draw_callout_3d(ax_m, (35.0, -45.0, -18.0), (-24.0, -14.0), "2x CONV_11 Støtteben\n+ 4x M4x10 (X=35 & 205 mm)", p_t2, u2, v2)
    draw_callout_3d(ax_m, (96.0, -36.0, Z_D + 18.0), (-24.0, 20.0), "8x M4x10 SHCS oppefra\n(X=64, 96, 144, 176 mm)", p_t2, u2, v2, bg_color="#EA580C")

    ax_m.set_xlim(-175, 185)
    ax_m.set_ylim(-92, 76)
    draw_step_badge(ax_m, 2, "2020 V-Slot Alu-Profiler, T-Møtrik-Plan (20 stk.) & 2x CONV_11 Støtteben", -175, 76)

    draw_info_header(ax_i, "VIGTIGT: FOR-INDFØRING AF 20x M4 T-MØTRIKKER!", "Skub alle 10 T-møtrikker i HVERT V-Slot profil FØR du spænder!")
    ax_i.add_patch(Rectangle((16, 51), 24, 24, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.5, zorder=3))
    ax_i.add_patch(Rectangle((24, 71), 8, 4, facecolor="#EA580C", edgecolor="#0F172A", lw=0.9, zorder=4))
    ax_i.add_patch(Rectangle((16, 59), 4, 8, facecolor="#0284C7", edgecolor="#0F172A", lw=0.9, zorder=4))
    ax_i.add_patch(Rectangle((24, 51), 8, 4, facecolor="#10B981", edgecolor="#0F172A", lw=0.9, zorder=4))
    ax_i.text(28, 78.5, "1. TOP-SPOR (4 stk./profil):\nCONV_01/02 vange (4x M4x10)", fontsize=6.0, fontweight="bold", color="#C2410C", ha="center", zorder=5)
    ax_i.text(50, 66.0, "2. YDERSIDE (4 stk./profil):\n2x CONV_11 ben (X=35, 205)\n+ 2x GEMT til CONV_07 (X=120)!", fontsize=5.7, fontweight="bold", color="#0369A1", ha="left", va="center", zorder=5)
    ax_i.text(50, 53.0, "3. BUND-SPOR (2 stk./profil):\n2x GEMT v. X=55/185 (CONV_09)!", fontsize=5.7, fontweight="bold", color="#047857", ha="left", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Alle 10 T-Nuts i pr. side",
        ["4x Top + 4x Yderside + 2x Bundspor", "T-møtrik drejer 90° og låser i spor", "Plan bordplade — 0 vipning"],
        "Glemte T-Nuts til Trin 8/10",
        ["Kun sat 4 T-møtrikker i profilen", "Må løsne støtteben igen i Trin 8", "Overspændt M4 (>2,0 Nm i PLA)"],
    )
    save_step_fig(fig, "ikea_step_02")

    # --------------------------------------------------------------------------
    # TRIN 3: Drivstation ved Punkt A (X=0) — CONV_04, Ø8x95 Aksel, Shim & DIN 705 A8
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam3 = (-360.0, -440.0, 330.0)
    tgt3 = (55.0, 5.0, Z_D - 4.0)
    p_t3, u3, v3, _ = compute_camera_basis(cam3, tgt3)

    shaft_dr_exp = bd.Pos(0.0, -85.0, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(4.0, 95.0)
    shim_dr_exp = build_cots_shim(0.0, 52.0)
    col_dr_exp = build_cots_din705_a8(0.0, 66.0)

    poly_ctx3 = extract_hlr_polylines(bd.Compound([rail_l, rail_r, vslot_l, vslot_r, leg_1, leg_2] + bearings_4), cam3, tgt3)
    poly_act3 = extract_hlr_polylines(bd.Compound([sprocket_dr, shaft_dr_exp, shim_dr_exp, col_dr_exp, ret_dr]), cam3, tgt3)
    plot_polylines(ax_m, poly_ctx3, "#64748B", 0.72, zorder=10)
    plot_polylines(ax_m, poly_act3, "#0284C7", 1.40, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (0.0, -52.0, Z_D), (0.0, -18.0, Z_D), p_t3, u3, v3)
    draw_explosion_arrow_3d(ax_m, (0.0,  64.0, Z_D), (0.0,  36.0, Z_D), p_t3, u3, v3)

    draw_callout_3d(ax_m, (0.0, 0.0, Z_D + 26.0), (42.0, 24.0), "CONV_04 (12T Drivhjul — PETG)\n2x 90°-forskudte DIN 916 M3x8", p_t3, u3, v3)
    draw_callout_3d(ax_m, (0.0, -90.0, Z_D), (-16.0, -24.0), "1x Ø8,0 x 95,0 mm Drivaksel\n(Y in [-46,5, +48,5] mm)", p_t3, u3, v3, bg_color="#0284C7")
    draw_callout_3d(ax_m, (0.0, 66.0, Z_D + 10.0), (-36.0, 20.0), "DIN 705 A8 Stopring (Y=+38,0)\n+ Ø8x11x1,5 shim + M3x6/Ø12", p_t3, u3, v3, bg_color="#EA580C")

    ax_m.set_xlim(-175, 175)
    ax_m.set_ylim(-82, 76)
    draw_step_badge(ax_m, 3, "Drivstation ved X=0: CONV_04 Drivhjul, Ø8x95 Aksel, Shim & DIN 705 A8", -175, 76)

    draw_info_header(ax_i, "DETALJE-LUP: 2x 90°-FORSKUDT DIN 916 M3x8 I CONV_04", "Passer på standard Ø8x95 mm rundaksler uden D-slibning!")
    ax_i.add_patch(Circle((28, 63), 16, facecolor="#FEF3C7", edgecolor="#B45309", lw=1.4, zorder=3))
    ax_i.add_patch(Circle((28, 63), 6, facecolor="white", edgecolor="#0F172A", lw=1.3, zorder=4))
    # To 90-graders pinolskruer (top og højre)
    ax_i.add_patch(Rectangle((24, 70), 8, 3.5, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.0, zorder=5))
    ax_i.add_patch(Rectangle((35, 59), 3.5, 8, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.0, zorder=5))
    ax_i.add_patch(FancyArrowPatch((28, 84), (28, 69), arrowstyle="-|>,head_length=5,head_width=3", color="#EA580C", lw=1.6, zorder=6))
    ax_i.add_patch(FancyArrowPatch((49, 63), (34, 63), arrowstyle="-|>,head_length=5,head_width=3", color="#EA580C", lw=1.6, zorder=6))
    ax_i.text(72, 72, "1. Skyd 2x M3-møtrikker ind\n    i de 90°-forskudte lommer.", fontsize=6.2, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
    ax_i.text(72, 56, "2. Spænd 2x DIN 916 M3x8 +\n    DIN 705 A8 stopring ved\n    Y=+38,0 mod Ø8x11x1,5 shim!", fontsize=6.1, fontweight="bold", color="#B45309", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "90° Pinoler & Stopring",
        ["Begge 90° DIN 916 M3x8 spændt", "Shim mod 608ZZ inderring (+33,25)", "M3x6 + Ø12 låser ydre 608ZZ-side"],
        "Aksialt Slør / Mangl. Shim",
        ["Glemte Ø8x11x1,5 afstandsshim", "Stopring gnider mod lejeskjold", "CONV_04 sat skævt ud fra Y=0"],
    )
    save_step_fig(fig, "ikea_step_03")

    # --------------------------------------------------------------------------
    # TRIN 4: Montering af NEMA 17 Motor, 5x8 mm Akselkobling & CONV_03 Koblingshus
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam4 = (-390.0, -430.0, 310.0)
    tgt4 = (20.0, -35.0, Z_D - 4.0)
    p_t4, u4, v4, _ = compute_camera_basis(cam4, tgt4)

    mnt_exp = bd.Pos(0.0, -75.0, Z_D) * s_m_raw
    cpl_exp = bd.Pos(0.0, -60.0, 0.0) * coupler
    nema_exp = bd.Pos(0.0, -90.0, 0.0) * nema17

    poly_ctx4 = extract_hlr_polylines(
        bd.Compound([rail_l, rail_r, vslot_l, vslot_r, leg_1, leg_2, sprocket_dr, shaft_dr, col_dr, shim_dr, ret_dr] + bearings_4),
        cam4, tgt4
    )
    poly_act4 = extract_hlr_polylines(bd.Compound([mnt_exp, cpl_exp, nema_exp]), cam4, tgt4)
    plot_polylines(ax_m, poly_ctx4, "#64748B", 0.72, zorder=10)
    plot_polylines(ax_m, poly_act4, "#0284C7", 1.40, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (0.0, -145.0, Z_D), (0.0, -32.0, Z_D), p_t4, u4, v4)
    draw_explosion_arrow_3d(ax_m, (-25.0, -65.0, Z_D), (-25.0, -29.0, Z_D), p_t4, u4, v4)

    draw_callout_3d(ax_m, (0.0, -75.0, Z_D + 22.0), (-24.0, 24.0), "CONV_03 (PETG, 6,5 mm flange)\n2x M4x12 ved X=±25,0 + 608ZZ-rand", p_t4, u4, v4)
    draw_callout_3d(ax_m, (0.0, -108.0, Z_D - 10.0), (-48.0, -18.0), "Ø19x25 mm 5x8 Kobling\n(11 + 3,0 mm spalte + 11 = 25 mm!)", p_t4, u4, v4, bg_color="#EA580C")
    draw_callout_3d(ax_m, (0.0, -177.0, Z_D), (18.0, -24.0), "NEMA 17 (JST-stik NEDAD -Z!)\n4x M3x10 (3,5 mm gevindindgreb)", p_t4, u4, v4, bg_color="#0284C7")

    ax_m.set_xlim(-155, 195)
    ax_m.set_ylim(-92, 76)
    draw_step_badge(ax_m, 4, "NEMA 17 Stepper (JST Nedad), Ø19x25 Kobling & CONV_03 Motorhus (PETG)", -155, 76)

    draw_info_header(ax_i, "DETALJE-LUP: 3,0 MM LUFTSPALTE & JST-STIK NEDAD (-Z)", "Fuld 24 mm NEMA 17 aksel passer direkte uden afkortning!")
    ax_i.add_patch(Rectangle((20, 54), 56, 20, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.4, zorder=3))
    ax_i.add_patch(Rectangle((8, 60), 34, 8, facecolor="#64748B", edgecolor="#0F172A", lw=1.1, zorder=4))
    ax_i.add_patch(Rectangle((50, 58), 38, 12, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.1, zorder=4))
    ax_i.add_patch(Rectangle((42, 56), 8, 16, facecolor="#FEF08A", edgecolor="#CA8A04", lw=1.0, linestyle="--", zorder=5))
    ax_i.text(25, 48.5, "NEMA 17 Ø5x24 mm\n(11,0 mm indgreb)", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(46, 77.5, "3,0 mm Luftspalte!", fontsize=6.6, fontweight="bold", color="#B45309", ha="center", zorder=5)
    ax_i.text(72, 48.5, "Rundaksel Ø8x95 mm\n(11,0 mm indgreb)", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "3,0 mm Spalte & PETG",
        ["11 + 3 + 11 mm i 5x8 kobling", "JST-stik peger nedad (-Z) mod boks", "CONV_03 lukker 4. 608ZZ-leje"],
        "Aksler støder / PLA-hus",
        ["0 mm spalte låser fleks-kobling", "CONV_03 i PLA blødgøres v. 60°C", "Glemte M4-møtrik ved X=±25 mm"],
    )
    save_step_fig(fig, "ikea_step_04")

    # --------------------------------------------------------------------------
    # TRIN 5: Medløberstation ved X=C — CONV_05, Ø8x95 Aksel, DIN 705 A8, FC-03 & CONV_08
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam5 = (520.0, -380.0, 310.0)
    tgt5 = (195.0, 5.0, Z_D)
    p_t5, u5, v5, _ = compute_camera_basis(cam5, tgt5)

    shaft_id_exp = bd.Pos(C, -82.0, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(4.0, 95.0)
    col_id_exp = build_cots_din705_a8(C, -64.0)
    shim_id_exp = build_cots_shim(C, -52.0)
    enc_exp = bd.Pos(C, 82.0, Z_D) * s_e_raw
    fc03_exp = bd.Pos(0.0, 25.0, 18.0) * fc03

    poly_ctx5 = extract_hlr_polylines(
        bd.Compound([rail_l, rail_r, slider_l, slider_r, vslot_l, vslot_r, leg_1, leg_2, sprocket_dr, shaft_dr, col_dr, shim_dr, ret_dr, mot_mount, nema17, coupler] + bearings_4),
        cam5, tgt5
    )
    poly_act5 = extract_hlr_polylines(
        bd.Compound([sprocket_id, shaft_id_exp, col_id_exp, shim_id_exp, ret_id_l, ret_id_r, enc_exp, fc03_exp]),
        cam5, tgt5
    )
    plot_polylines(ax_m, poly_ctx5, "#64748B", 0.70, zorder=10)
    plot_polylines(ax_m, poly_act5, "#0284C7", 1.40, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (C, -58.0, Z_D), (C, -32.0, Z_D), p_t5, u5, v5)
    draw_explosion_arrow_3d(ax_m, (C,  80.0, Z_D), (C,  54.0, Z_D), p_t5, u5, v5)
    draw_explosion_arrow_3d(ax_m, (C - 30.8, 77.5, Z_D + 12.6), (C - 30.8, 52.5, Z_D - 5.4), p_t5, u5, v5)

    draw_callout_3d(ax_m, (C, 0.0, Z_D - 16.0), (54.0, -28.0), "CONV_05 (12T Medløber — PETG)\nLåses til aksel m. DIN 916 M3x8!", p_t5, u5, v5)
    draw_callout_3d(ax_m, (C, -85.0, Z_D), (-20.0, -22.0), "2. Ens Ø8x95 mm Rundaksel\n+ DIN 705 A8 (Y=-38) & shim (-33,25)", p_t5, u5, v5, bg_color="#0284C7")
    draw_callout_3d(ax_m, (C, 82.0, Z_D + 12.0), (30.0, 14.0), "CONV_08 (20-Slids Ø35,6 mm)\nVed Y=+52,5 m. DIN 916 M3x6!", p_t5, u5, v5, bg_color="#EA580C")
    draw_callout_3d(ax_m, (C - 30.8, 77.5, Z_D + 15.0), (-52.0, 18.0), "FC-03 Optisk Gaffel\n(M3x8 ved Y=+52,5 mm)", p_t5, u5, v5)

    ax_m.set_xlim(-175, 175)
    ax_m.set_ylim(-84, 78)
    draw_step_badge(ax_m, 5, "Medløberstation ved X=C: CONV_05, DIN 705 A8, FC-03 & CONV_08 Encoder", -175, 78)

    draw_info_header(ax_i, "DETALJE-LUP: CLOSED-LOOP OPTISK ENCODER (9,00 MM/PULS)", "Både CONV_05 og CONV_08 SKAL låses fast til medløberakslen!")
    ax_i.add_patch(Circle((30, 62), 16, facecolor="#FEF3C7", edgecolor="#B45309", lw=1.3, zorder=3))
    ax_i.add_patch(Circle((30, 62), 7, facecolor="#FDE68A", edgecolor="#B45309", lw=1.1, zorder=4))
    ax_i.add_patch(Rectangle((10, 58), 14, 8, facecolor="#1E293B", edgecolor="#0F172A", lw=1.2, zorder=5))
    ax_i.scatter([18], [62], s=28, color="#EF4444", zorder=6)
    ax_i.text(68, 70, "20 spalter = 9,00 mm/puls\nSkive centreret i FC-03 (Y=+52,5)", fontsize=6.1, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(68, 54, "DIN 705 A8 ved Y=-38,0 mm\n+ 2x M3x6/Ø12 ydre lejeholdere", fontsize=6.1, fontweight="bold", color="#0369A1", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Medrotation af Aksel",
        ["CONV_05 låst m. DIN 916 M3x8", "CONV_08 løber frit midt i FC-03", "20 spalter = 9,00 mm pr. puls"],
        "Løst Medløberhjul",
        ["CONV_05 kører løst -> 0 pulser!", "Skive skraber mod FC-03 gaffel", "Glemte Ø8x11x1,5 afstandsshim"],
    )
    save_step_fig(fig, "ikea_step_05")

    # --------------------------------------------------------------------------
    # TRIN 6: Samling af de 44 / 64 / 84 Kædeled (CONV_06) & Synkron Kædestramning
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam6 = (380.0, -480.0, 355.0)
    tgt6 = (120.0, 0.0, Z_D + 6.0)
    p_t6, u6, v6, _ = compute_camera_basis(cam6, tgt6)

    chain_ctx = []
    chain_act = []
    for idx, lk_solid in enumerate(chain_all_solids):
        if idx in (13, 14):
            chain_act.append(bd.Pos(0.0, 0.0, 26.0) * lk_solid)
        else:
            chain_ctx.append(lk_solid)
    z_top_chain = Z_D + r_poly_origin + 2.0  # ~113.2 mm
    pin_exp = bd.Pos(112.5, -52.0, z_top_chain + 26.0) * bd.Rot(90, 0, 0) * bd.Cylinder(1.0, 47.6)
    chain_act.append(pin_exp)

    poly_ctx6 = extract_hlr_polylines(
        bd.Compound([rail_l, rail_r, vslot_l, vslot_r, leg_1, leg_2, sprocket_dr, sprocket_id, shaft_dr, shaft_id, col_dr, col_id, mot_mount, nema17, coupler, enc_wheel, fc03]),
        cam6, tgt6
    )
    poly_chain_loop = extract_hlr_polylines(bd.Compound(chain_ctx), cam6, tgt6)
    poly_act6 = extract_hlr_polylines(bd.Compound(chain_act), cam6, tgt6)
    plot_polylines(ax_m, poly_ctx6, "#94A3B8", 0.65, zorder=10)
    plot_polylines(ax_m, poly_chain_loop, "#1E3A8A", 1.00, zorder=15)
    plot_polylines(ax_m, poly_act6, "#0284C7", 1.45, zorder=22, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (112.5, 0.0, z_top_chain + 22.0), (112.5, 0.0, z_top_chain + 4.0), p_t6, u6, v6)
    draw_explosion_arrow_3d(ax_m, (112.5, -48.0, z_top_chain + 26.0), (112.5, -18.0, z_top_chain + 26.0), p_t6, u6, v6)

    draw_callout_3d(ax_m, (112.5, 0.0, z_top_chain + 30.0), (-15.0, 20.0), "44x CONV_06 Kædeled\n(p=15,0 mm -> 660 mm loop)", p_t6, u6, v6)
    draw_callout_3d(ax_m, (112.5, -52.0, z_top_chain + 26.0), (-34.0, -14.0), "44x Ø2,0 x 47,6 mm Stift\n(Let håndpres i Ø2,06 yderøjer)", p_t6, u6, v6, bg_color="#EA580C")
    draw_callout_3d(ax_m, (175.0, -23.5, Z_D + 25.15), (12.0, -28.0), "Øvre Kæde-Glideskinne\n(Z = 107,15 mm bærer kæden)", p_t6, u6, v6, bg_color="#0284C7")

    ax_m.set_xlim(-175, 185)
    ax_m.set_ylim(-84, 92)
    draw_step_badge(ax_m, 6, "Samling af 44/64/84 Kædeled (CONV_06) & Synkron M3-Kædestramning", -175, 92)

    draw_info_header(ax_i, "DETALJE-LUP: HÆNGSEL-PASNING & M3 TRÆK-STRAMMER", "5 indre øjer (Ø2,36 fri) + 2 yderøjer (Ø2,06 FDM-undermål)")
    for idx_k in range(7):
        col_k = "#93C5FD" if idx_k in (0, 6) else ("#DBEAFE" if idx_k % 2 == 0 else "#FDE68A")
        ax_i.add_patch(Rectangle((12 + idx_k * 10, 56), 8.5, 16, facecolor=col_k, edgecolor="#0F172A", lw=1.0, zorder=3))
    ax_i.plot([8, 84], [64, 64], color="#EA580C", lw=2.6, zorder=5)
    ax_i.text(50, 77.0, "Yderøjer (1 & 7): Ø2,06 mm let håndpres (evt. 1 dråbe CA-lim; >=15 N)", fontsize=5.8, fontweight="bold", color="#1E3A8A", ha="center", zorder=5)
    ax_i.text(50, 49.0, "Indre øjer (2..6): Ø2,36 mm fri rotation (0,2 mm forsænket stift)", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "47,6 mm Stift Plan/Forsænket",
        ["Stift 0,2 mm inden for 48 mm bredde", "2-3 mm finger-nedbøjning i bundløb", "Synkron M3x16 stramning V = H"],
        "Stift stikker ud (>48 mm)",
        ["Stift skraber på sidevange", "Skæv stramning (V != H)", "Overspændt kæde bremser NEMA 17"],
    )
    save_step_fig(fig, "ikea_step_06")

    # --------------------------------------------------------------------------
    # TRIN 7: Montering af 22° Udløbssliske (CONV_10) ved Punkt B (X = C + 36,5 mm)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam7 = (540.0, -390.0, 315.0)
    tgt7 = (225.0, 0.0, Z_D + 4.0)
    p_t7, u7, v7, _ = compute_camera_basis(cam7, tgt7)

    chute_exp = bd.Pos(C + 78.0, 0.0, Z_D + 12.0) * s_ch_raw
    m4_chute_l = bd.Pos(C + 65.0, -48.0, Z_D + 15.0) * bd.Rot(90, 0, 0) * bd.Cylinder(2.0, 12.0)
    m4_chute_r = bd.Pos(C + 65.0,  48.0, Z_D + 15.0) * bd.Rot(-90, 0, 0) * bd.Cylinder(2.0, 12.0)

    poly_ctx7 = extract_hlr_polylines(
        bd.Compound([rail_l, rail_r, vslot_l, vslot_r, leg_2, sprocket_id, shaft_id, col_id, enc_wheel, fc03] + chain_all_solids[16:34]),
        cam7, tgt7
    )
    poly_act7 = extract_hlr_polylines(bd.Compound([chute_exp, m4_chute_l, m4_chute_r]), cam7, tgt7)
    plot_polylines(ax_m, poly_ctx7, "#64748B", 0.72, zorder=10)
    plot_polylines(ax_m, poly_act7, "#0284C7", 1.45, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (C + 65.0, -34.6, Z_D + 15.0), (C + 26.0, -34.6, Z_D + 15.0), p_t7, u7, v7)
    draw_explosion_arrow_3d(ax_m, (C + 65.0,  34.6, Z_D + 15.0), (C + 26.0,  34.6, Z_D + 15.0), p_t7, u7, v7)

    draw_callout_3d(ax_m, (C + 92.0, 0.0, Z_D + 6.0), (26.0, -22.0), "CONV_10 (22° Udløbssliske)\n45,6 mm indvendig lysning", p_t7, u7, v7)
    draw_callout_3d(ax_m, (C + 65.0, -34.6, Z_D + 15.0), (-48.0, -24.0), "2x M4x12 SHCS + M4-møtrik\nved X = C + 23,5 mm", p_t7, u7, v7, bg_color="#EA580C")

    ax_m.set_xlim(-150, 185)
    ax_m.set_ylim(-82, 72)
    draw_step_badge(ax_m, 7, "Montering af 22° Udløbssliske (CONV_10) ved Punkt B (X = C + 36,5 mm)", -150, 72)

    draw_info_header(ax_i, "DETALJE-LUP: FRIGANG VED MEDLØBERHJUL & ENCODER", ">1,45 mm radial kædefrigang & fri sidefrigang til CONV_08!")
    ax_i.add_patch(Circle((28, 60), 14, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.3, zorder=3))
    ax_i.plot([45, 82], [66, 51], color="#0284C7", lw=4.0, solid_capstyle="round", zorder=4)
    ax_i.annotate("", xy=(42, 65), xytext=(46, 66), arrowprops={"arrowstyle": "<->", "color": "#EA580C", "lw": 1.4})
    ax_i.text(64, 73, "Indløbslæbe ved X = C + 35,7 mm\n(0,000 mm³ kollision v. +1,5 mm stram!)", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(64, 47, "Udvendige arme (Y = ±34,6 mm)\nfri af CONV_08 ved Y = +52,5 mm!", fontsize=6.0, fontweight="bold", color="#0369A1", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Arme Udvendigt (Y=±34,6)",
        ["Arme griber udvendigt om vanger", "M4-møtrik forud-ilagt på indersiden", ">1,45 mm fri luft til kædeled"],
        "Arme klemmer Encoder",
        ["Højre arm presset mod CONV_08", "Glemte M4-møtrik før kæde", "Sliske monteret skævt i Z"],
    )
    save_step_fig(fig, "ikea_step_07")

    # --------------------------------------------------------------------------
    # TRIN 8: Sensorportal (CONV_07), LJ12A3 M12, TCS34725 RGB & M601 Pucks (CONV_12)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam8 = (360.0, -470.0, 360.0)
    tgt8 = (120.0, 0.0, Z_D + 26.0)
    p_t8, u8, v8, _ = compute_camera_basis(cam8, tgt8)

    gantry_exp = bd.Pos(vci.GANTRY_X, 0.0, Z_D + 7.5 + 22.0) * s_g_raw
    m12_exp = bd.Pos(0.0, 0.0, 36.0) * m12_s
    rgb_exp = bd.Pos(0.0, 0.0, 34.0) * rgb_s
    puck_1 = bd.Pos(vci.GANTRY_X + 15.0, 0.0, puck_z) * s_pk_raw

    poly_ctx8 = extract_hlr_polylines(
        bd.Compound([rail_l, rail_r, vslot_l, vslot_r, leg_1, leg_2, sprocket_dr, sprocket_id, chute] + chain_all_solids[:22]),
        cam8, tgt8
    )
    poly_act8 = extract_hlr_polylines(bd.Compound([gantry_exp, m12_exp, rgb_exp, puck_1]), cam8, tgt8)
    plot_polylines(ax_m, poly_ctx8, "#64748B", 0.68, zorder=10)
    plot_polylines(ax_m, poly_act8, "#0284C7", 1.40, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X, -48.0, Z_VS + 24.0), (vci.GANTRY_X, -48.0, Z_VS + 2.0), p_t8, u8, v8)
    draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X + 15.0, 0.0, 198.0), (vci.GANTRY_X + 15.0, 0.0, 174.0), p_t8, u8, v8)

    draw_callout_3d(ax_m, (vci.GANTRY_X - 15.0, -48.0, Z_D + 24.0), (-42.0, -10.0), "CONV_07 Sensorportal\n(4x M4x10 + 37,5 mm emnestyr)", p_t8, u8, v8)
    draw_callout_3d(ax_m, (vci.GANTRY_X + 15.0, 0.0, 206.0), (44.0, -6.0), "LJ12A3 M12 (X=135,0; 25 mm C-C)\n1,5-2,0 mm spalte over puck!", p_t8, u8, v8, bg_color="#EA580C")
    draw_callout_3d(ax_m, (vci.GANTRY_X - 10.0, 0.0, 186.0), (-46.0, 12.0), "TCS34725 RGB (X=110,0)\n2x ISO 4762 M2,5x6!", p_t8, u8, v8, bg_color="#0284C7")
    draw_callout_3d(ax_m, (vci.GANTRY_X + 15.0, 0.0, puck_z + 10.0), (48.0, -24.0), "5x CONV_12 Puck (Ø35x18)\nM601 Z=17,20 mm DIN 9021 M6!", p_t8, u8, v8)

    ax_m.set_xlim(-168, 188)
    ax_m.set_ylim(-80, 108)
    draw_step_badge(ax_m, 8, "Sensorportal (CONV_07), M12 Induktiv, TCS34725 (M2,5) & M601 Pucks", -168, 108)

    draw_info_header(ax_i, "DETALJE-LUP: 25,0 MM C-C & KULSTOFSTÅL DIN 9021 M6", "Indkapslet kulstofstål-skive ved M601 Z=17,20 mm — IKKE rustfri!")
    ax_i.add_patch(Rectangle((16, 48), 32, 13, facecolor="#FCA5A5", edgecolor="#991B1B", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((22, 57), 20, 2.5, facecolor="#64748B", edgecolor="#0F172A", lw=1.0, zorder=4))  # Indkapslet skive
    ax_i.add_patch(Rectangle((27, 66), 10, 18, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.2, zorder=4))
    ax_i.add_patch(Rectangle((27, 66), 10, 4, facecolor="#38BDF8", edgecolor="#0284C7", lw=1.0, zorder=5))
    ax_i.text(72, 74, "M12 Blå Spids:\n1,5-2,0 mm over puck\n(25,0 mm C-C fra RGB!)", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(72, 56, "DIN 9021 M6 kulstofstål\nindkapslet v. M601 Z=17,20\n(0 metalglans for RGB!)", fontsize=6.0, fontweight="bold", color="#EA580C", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Kulstofstål & M2,5x6",
        ["1,5-2,0 mm spalte (< 4,0 mm Sn)", "Forzinket/kulstofstål DIN 9021 M6", "TCS34725 med 2x M2,5x6"],
        "Rustfri A2/A4 el. >4 mm",
        ["A2/A4 rustfri halverer Sn!", "Spalte > 4,0 mm -> 0 detektion", "M3 tvunget i Ø2,5 mm PCB-hul"],
    )
    save_step_fig(fig, "ikea_step_08")

    # --------------------------------------------------------------------------
    # TRIN 9: 4-Zone Styreboks (CONV_09), 5,00 V Kalibrering & Skruelåg (CONV_13)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam9 = (280.0, -340.0, 260.0)
    tgt9 = (120.0, 0.0, 26.0)
    p_t9, u9, v9, _ = compute_camera_basis(cam9, tgt9)

    pcbs_exp = [
        bd.Pos(0.0, 0.0, 24.0) * esp_pcb,
        bd.Pos(0.0, 0.0, 24.0) * w55_pcb,
        bd.Pos(0.0, 0.0, 24.0) * lm_pcb,
        bd.Pos(0.0, 0.0, 24.0) * tmc_pcb,
    ]
    lid_exp = bd.Pos(vci.GANTRY_X, 0.0, 62.0) * s_lid_raw

    poly_box9 = extract_hlr_polylines(ebox, cam9, tgt9)
    poly_pcbs9 = extract_hlr_polylines(bd.Compound(pcbs_exp), cam9, tgt9)
    poly_lid9 = extract_hlr_polylines(lid_exp, cam9, tgt9)
    plot_polylines(ax_m, poly_box9, "#334155", 1.05, zorder=10)
    plot_polylines(ax_m, poly_pcbs9, "#0284C7", 1.35, zorder=20, halo_lw=2.6)
    plot_polylines(ax_m, poly_lid9, "#0F172A", 1.35, zorder=25, halo_lw=2.6)

    for zx in (-46.0, -9.5, 20.5, 50.0):
        draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X + zx, 0.0, 28.0), (vci.GANTRY_X + zx, 0.0, 8.0), p_t9, u9, v9)
    draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X - 55.0, 0.0, 58.0), (vci.GANTRY_X - 55.0, 0.0, 32.0), p_t9, u9, v9)
    draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X + 55.0, 0.0, 58.0), (vci.GANTRY_X + 55.0, 0.0, 32.0), p_t9, u9, v9)

    draw_callout_3d(ax_m, (vci.GANTRY_X - 46.0, -18.0, 32.0), (-34.0, -8.0), "Zone 1: ESP32 DevKit V1\n(USB-C frem + GPIO 35 diode!)", p_t9, u9, v9, bg_color="#0284C7")
    draw_callout_3d(ax_m, (vci.GANTRY_X - 9.5, -18.0, 34.0), (-16.0, -24.0), "Zone 2: W5500 RJ45 LAN\n(Reserveret 3. sem. Ethernet)", p_t9, u9, v9, bg_color="#0284C7")
    draw_callout_3d(ax_m, (vci.GANTRY_X + 20.5, 15.0, 32.0), (26.0, -16.0), "Zone 3: LM2596S Buck\n(INDSTIL TIL 5,00V FØRST!)", p_t9, u9, v9, bg_color="#DC2626")
    draw_callout_3d(ax_m, (vci.GANTRY_X + 50.0, 10.0, 34.0), (34.0, 6.0), "Zone 4: TMC2209 + Køler\n(10x M3x6 PCB i alt)", p_t9, u9, v9, bg_color="#0284C7")
    draw_callout_3d(ax_m, (vci.GANTRY_X, 0.0, 64.0), (0.0, 16.0), "CONV_13 Skruelåg (PETG)\n4x M3x8 + 4x M3-møtrik efter FAT!", p_t9, u9, v9)

    ax_m.set_xlim(-134, 134)
    ax_m.set_ylim(-54, 78)
    draw_step_badge(ax_m, 9, "4-Zone Styreboks (CONV_09 PETG), 5,00 V Kalibrering & Skruelåg (CONV_13)", -134, 78)

    draw_info_header(ax_i, "KRITISK TRIN 9A: INDSTIL LM2596S TIL EKSAKT 5,00 V DC!", "Fabriksnye LM2596S står ofte til 12-20 V -> brænder ESP32 af!")
    ax_i.add_patch(FancyBboxPatch((8, 50), 84, 32, boxstyle="round,pad=0.3,rounding_size=2.0", facecolor="#FEF2F2", edgecolor="#DC2626", lw=1.4, zorder=3))
    ax_i.text(50, 74, "1. Monter KUN LM2596S i Zone 3 (uden ESP32/W5500!).", fontsize=6.4, fontweight="bold", color="#991B1B", ha="center", zorder=4)
    ax_i.text(50, 65, "2. Tilslut 12-24 V DC til 2× WAGO 221-415 og mål OUT+/OUT-.", fontsize=6.4, fontweight="bold", color="#0F172A", ha="center", zorder=4)
    ax_i.text(50, 56, "3. Drej trimmer til 5,00 V DC (±0,05 V) -> sluk strøm!", fontsize=6.5, fontweight="bold", color="#047857", ha="center", zorder=4)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "5,00 V + GPIO 35 Diode",
        ["LM2596S målt til 5,00 V før ESP32", "10kΩ + Schottky BAT85/1N5819", "CONV_13 skruet med 4x M3x8"],
        "Ukalibreret LM2596S",
        ["ESP32 tilsluttet før 5,00 V tjek", "M12 direkte på GPIO 35 (>3,6 V!)", "Mangler køleprofil på TMC2209"],
    )
    save_step_fig(fig, "ikea_step_09")

    # --------------------------------------------------------------------------
    # TRIN 10: Montering af Lukket Styreboks (CONV_09 + CONV_13) under V-Slot & Strips
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam10 = (350.0, -480.0, 290.0)
    tgt10 = (120.0, 0.0, 60.0)
    p_t10, u10, v10, _ = compute_camera_basis(cam10, tgt10)

    m4_ebox = [
        bd.Pos(xv, yv, 28.0) * bd.Cylinder(2.0, 10.0)
        for xv in (55.0, 185.0)
        for yv in (-36.0, 36.0)
    ]

    poly_ctx10 = extract_hlr_polylines(
        bd.Compound([rail_l, rail_r, slider_l, slider_r, vslot_l, vslot_r, leg_1, leg_2, sprocket_dr, sprocket_id, mot_mount, nema17, gantry, m12_s, rgb_s, chute] + chain_all_solids),
        cam10, tgt10
    )
    poly_act10 = extract_hlr_polylines(bd.Compound([ebox, elid, esp_pcb, w55_pcb, lm_pcb, tmc_pcb] + m4_ebox), cam10, tgt10)
    plot_polylines(ax_m, poly_ctx10, "#64748B", 0.65, zorder=10)
    plot_polylines(ax_m, poly_act10, "#0284C7", 1.45, zorder=22, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (55.0, -36.0, 22.0), (55.0, -36.0, 46.0), p_t10, u10, v10)
    draw_explosion_arrow_3d(ax_m, (185.0, -36.0, 22.0), (185.0, -36.0, 46.0), p_t10, u10, v10)

    draw_callout_3d(ax_m, (120.0, -31.0, 16.0), (-26.0, -24.0), "CONV_09 + CONV_13 Skruelåg\n(Z in [0,0, 32,75] mm)", p_t10, u10, v10)
    draw_callout_3d(ax_m, (55.0, -36.0, 34.0), (-42.0, -6.0), "4x M4x10 SHCS nedefra (X=55 & 185)\ni V-Slot bundspor ved Z=46,0 mm!", p_t10, u10, v10, bg_color="#EA580C")
    draw_callout_3d(ax_m, (120.0, 48.0, 90.0), (38.0, 12.0), "15x Kabelstrips på CONV_07\nog langs 2020 V-Slot", p_t10, u10, v10, bg_color="#0284C7")

    ax_m.set_xlim(-185, 190)
    ax_m.set_ylim(-84, 102)
    draw_step_badge(ax_m, 10, "Montering af Styreboks (CONV_09/13) under V-Slot & Kabelføring", -185, 102)

    draw_info_header(ax_i, "DETALJE-LUP: FRI KÆDEFRIGANG SELV VED SAMLESLÆK!", "Rev K1: DECK_Z=82,0 mm sikrer 0,000 mm³ kollision mod CONV_13!")
    ax_i.add_patch(Rectangle((18, 48), 64, 14, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.3, zorder=3))
    ax_i.add_patch(Rectangle((18, 62), 64, 4, facecolor="#38BDF8", edgecolor="#0369A1", lw=1.3, zorder=4))
    ax_i.add_patch(Rectangle((24, 75), 52, 6, facecolor="#1E3A8A", edgecolor="#0F172A", lw=1.2, zorder=4))
    ax_i.annotate("", xy=(50, 66), xytext=(50, 75), arrowprops={"arrowstyle": "<->", "color": "#EA580C", "lw": 1.6})
    ax_i.text(50, 70.5, "Fri over Z=32,75 mm!", fontsize=6.2, fontweight="bold", color="#EA580C", ha="center", va="center", bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": "none"}, zorder=5)
    ax_i.text(50, 54, "CONV_09 + CONV_13 Skruelåg (Z in [0, 32,75] mm)", fontsize=5.9, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Låg Skruet & Strips",
        ["CONV_13 skruet med 4x M3x8", "Kæde fri over låg selv v. slæk", "Alle kabler stripset væk fra bånd"],
        "Løse Kabler under Kæde",
        ["Kørsel uden CONV_13 skruelåg", "Løse DuPont-ledninger nær kæde", "Kabler hænger ind i CONV_08"],
    )
    save_step_fig(fig, "ikea_step_10")


if __name__ == "__main__":
    generate_all_ikea_steps()
