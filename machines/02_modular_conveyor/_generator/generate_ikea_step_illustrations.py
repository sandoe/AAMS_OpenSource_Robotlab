#!/usr/bin/env python3
"""
AAMS Pakke 2: Generator for 10 IKEA-Stil Isometriske Samletrin-Illustrationer (Rev L1)
======================================================================================
Genererer 10 knivskarpe OpenCASCADE 8.0 B-Rep HLR isometriske eksploderede samletrin
(ikea_step_01.png .. ikea_step_10.png i 300 DPI) i fuld overensstemmelse med Rev L1:
  - Dæmpet teknisk grå kontekst-geometri for allerede monterede dele
  - Fremhævet marineblå/cyan geometri med hvid kontur-glorie for nye dele i hvert trin
  - Eksakte 3D->2D projekterede eksplosionslinjer, orange monteringspile og nummererede
    IKEA-callout-bobler
  - Dedikeret IKEA Detalje-Lup / RIGTIGT (✓) vs. FORKERT (✗) infoboks i højre side af hvert panel
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import build123d as bd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
HD_STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "heavy_duty" / "step"
TRANSFORMS_JSON = GEN_DIR / "hd_assembly_transforms.json"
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


_QA_ISSUES: list[str] = []


def save_step_fig(fig: plt.Figure, filename: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    fig_bb = fig.bbox
    if fig.axes:
        ax_m = fig.axes[0]
        callout_bbs = []
        for txt in ax_m.texts:
            patch = txt.get_bbox_patch()
            if patch is None:
                continue
            bb = patch.get_window_extent(renderer)
            fx0 = (bb.x0 - fig_bb.x0) / fig_bb.width
            fx1 = (bb.x1 - fig_bb.x0) / fig_bb.width
            fy0 = (bb.y0 - fig_bb.y0) / fig_bb.height
            fy1 = (bb.y1 - fig_bb.y0) / fig_bb.height
            lbl_short = txt.get_text().splitlines()[0]
            if fx0 < 0.003 or fx1 > 0.650 or fy0 < 0.004 or fy1 > 0.912:
                msg = (
                    f"[CLIP] {filename}: callout '{lbl_short}' out of bounds "
                    f"(fx=[{fx0:.3f}, {fx1:.3f}], fy=[{fy0:.3f}, {fy1:.3f}])"
                )
                print(f"  !! {msg}")
                _QA_ISSUES.append(msg)
            for prev_lbl, prev_bb, pfx0, pfx1, pfy0, pfy1 in callout_bbs:
                if bb.overlaps(prev_bb):
                    msg = (
                        f"[OVERLAP] {filename}: '{lbl_short}' ({fx0:.2f}..{fx1:.2f},{fy0:.2f}..{fy1:.2f}) "
                        f"overlaps '{prev_lbl}' ({pfx0:.2f}..{pfx1:.2f},{pfy0:.2f}..{pfy1:.2f})"
                    )
                    print(f"  !! {msg}")
                    _QA_ISSUES.append(msg)
            callout_bbs.append((lbl_short, bb, fx0, fx1, fy0, fy1))

    out_png = OUT_DIR / f"{filename}.png"
    fig.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"  [OK] Genereret IKEA-trin (Rev L1): {out_png.name}")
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
    print("Indlæser OpenCASCADE 8.0 B-Rep STEP-emner (Rev L1) til de 10 IKEA-samletrin...")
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
    draw_callout_3d(ax_m, (0.0, -68.0, Z_D), (12.0, -24.0), "4x 608ZZ + 2x CONV_14 Slæder\n+ 1x Ø12 & 2x Ø20 M4 skiver", p_t1, u1, v1, bg_color="#0284C7")
    draw_callout_3d(ax_m, (C + 52.0, -29.0, Z_D), (-22.0, -25.0), "2x M3x16 Træk-Strammer\n([-1,0, +2,5] mm i CONV_14)", p_t1, u1, v1, bg_color="#EA580C")

    ax_m.set_xlim(-185, 195)
    ax_m.set_ylim(-76, 74)
    draw_step_badge(ax_m, 1, "Sidevanger (CONV_01/02), 2x CONV_14 Slæder, 4x 608ZZ & M3x16 Strammere", -185, 74)

    draw_info_header(ax_i, "DETALJE-LUP: LEJESÆDER, SKIVER & M4-LOMMER", "Pres 608ZZ i udefra + ilæg 8x M4-møtrikker FØR kæden!")
    ax_i.add_patch(Rectangle((10, 52), 26, 26, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((10, 72), 14, 6, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.0, zorder=4))
    ax_i.add_patch(Rectangle((44, 55), 14, 20, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.4, zorder=4))
    ax_i.add_patch(FancyArrowPatch((43, 65), (26, 65), arrowstyle="-|>,head_length=5,head_width=3", color="#EA580C", lw=1.8, zorder=5))
    ax_i.text(23, 47.5, "Stopskulder (Ø17,6 mm)\nved |Y|=25,5 mm", fontsize=6.1, fontweight="bold", color="#1E3A8A", ha="center", zorder=5)
    ax_i.text(74, 65, "608ZZ presses i\nudefra + sikres med\nØ12 (Driv) / 2x Ø20!", fontsize=6.4, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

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

    draw_callout_3d(ax_m, (120.0, -36.0, Z_VS), (-24.0, -16.0), "2x 2020 V-Slot (188 mm)\nved Z = 56,0 mm", p_t2, u2, v2, bg_color="#0284C7")
    draw_callout_3d(ax_m, (35.0, -45.0, -18.0), (22.0, -18.0), "2x CONV_11 Ben (4x M4x10 v. X=35, 205)\n+ 2x CONV_15 hex-låst i vanger (0 skr., X=65, 176)", p_t2, u2, v2)
    draw_callout_3d(ax_m, (96.0, -36.0, Z_D + 18.0), (-24.0, 20.0), "8x M4x10 SHCS oppefra\n(X=64, 96, 144, 176 mm)", p_t2, u2, v2, bg_color="#EA580C")

    ax_m.set_xlim(-205, 190)
    ax_m.set_ylim(-102, 78)
    draw_step_badge(ax_m, 2, "2020 V-Slot, 20x M4 T-Nuts, 2x CONV_11 Ben & 2x CONV_15 Tværstivere", -205, 78)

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
        ["Kun sat 4 T-møtrikker i profilen", "Må løsne støtteben igen i Trin 8", "Overspændt M4 (>2,0 Nm i PETG)"],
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

    draw_callout_3d(ax_m, (C, 0.0, Z_D - 16.0), (54.0, -28.0), "CONV_05 (12T Medløber — PETG)\n2x DIN 916 M3x8 + M3 møtrik!", p_t5, u5, v5)
    draw_callout_3d(ax_m, (C, -85.0, Z_D), (-20.0, -22.0), "2. Ens Ø8x95 mm Rundaksel\n+ DIN 705 A8 (Y=-38) & shim (-33,25)", p_t5, u5, v5, bg_color="#0284C7")
    draw_callout_3d(ax_m, (C, 82.0, Z_D + 12.0), (30.0, 14.0), "CONV_08 (20-Slids Ø35,6 mm)\nVed Y=+52,5 m. DIN 916 M3x6 + M3!", p_t5, u5, v5, bg_color="#EA580C")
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
    ax_i.text(68, 54, "DIN 705 A8 ved Y=-38,0 mm\n+ 2x Ø20 M4 skiver (Idler z=+18)", fontsize=6.1, fontweight="bold", color="#0369A1", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Medrotation af Aksel",
        ["CONV_05 låst m. 2x DIN 916 M3x8", "CONV_08 løber frit midt i FC-03", "20 spalter = 9,00 mm pr. puls"],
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
    pin_exp = bd.Pos(112.5, -52.0, z_top_chain + 26.0) * bd.Rot(90, 0, 0) * bd.Cylinder(1.0, 45.0)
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
    draw_callout_3d(ax_m, (112.5, -52.0, z_top_chain + 26.0), (-34.0, -14.0), "44x Ø2,0 x 45,0 mm Stift\n(Isættes -Y -> +Y blindstop!)", p_t6, u6, v6, bg_color="#EA580C")
    draw_callout_3d(ax_m, (175.0, -23.5, Z_D + 25.15), (12.0, -28.0), "Øvre Kæde-Glideskinne\n(Z = 107,15 mm bærer kæden)", p_t6, u6, v6, bg_color="#0284C7")

    ax_m.set_xlim(-175, 185)
    ax_m.set_ylim(-84, 92)
    draw_step_badge(ax_m, 6, "Samling af 44/64/84 Kædeled (CONV_06) & Synkron M3-Kædestramning", -175, 92)

    draw_info_header(ax_i, "DETALJE-LUP: HÆNGSEL-PASNING & M3 TRÆK-STRAMMER", "3 indre øjer (Ø2,36 fri) + 4 yderøjer (Ø1,95 rund prespasning)")
    for idx_k in range(7):
        col_k = "#93C5FD" if idx_k in (0, 6) else ("#DBEAFE" if idx_k % 2 == 0 else "#FDE68A")
        ax_i.add_patch(Rectangle((12 + idx_k * 10, 56), 8.5, 16, facecolor=col_k, edgecolor="#0F172A", lw=1.0, zorder=3))
    ax_i.plot([8, 84], [64, 64], color="#EA580C", lw=2.6, zorder=5)
    ax_i.text(50, 77.0, "Yderøjer (Ø1,95 rund): fast håndpres fra -Y mod 0,80 mm +Y blindstop", fontsize=5.8, fontweight="bold", color="#1E3A8A", ha="center", zorder=5)
    ax_i.text(50, 49.0, "Indre øjer (Ø2,36 rund): helt fri rotation; stift Y ∈ [-22,9; +22,1]", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "45,0 mm Stift mod +Y Stop",
        ["Isat -Y -> +Y (Y_max +22,1 < 22,5)", "2-3 mm finger-nedbøjning i bundløb", "Synkron M3x16 ([-1,0; +2,5] mm)"],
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

    draw_info_header(ax_i, "DETALJE-LUP: FRI KÆDEFRIGANG SELV VED SAMLESLÆK!", "Rev L1: DECK_Z=82,0 mm sikrer 0,000 mm³ kollision mod CONV_13!")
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


# ==============================================================================
# 5. BYG ALLE 12 HEAVY-DUTY 3:1 + DIVERTER IKEA-SAMLETRIN (REV L2)
# ==============================================================================
def _build_hd_drive_shaft_parts(y_offset: float = 0.0) -> tuple[bd.Part, bd.Part]:
    """Ø8,0 x 125,0 mm AISI 304 HD drivaksel (Y in [-78,5, +46,5]) + fremhævet 0,50 mm -X D-flade."""
    z_d = vci.DECK_Z
    y_mid = 0.5 * (-78.5 + 46.5) + y_offset  # -16.0 + y_offset
    with bd.BuildPart() as bp_sh:
        with bd.Locations(bd.Pos(0.0, y_mid, z_d) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=4.0, height=125.0)
        with bd.Locations((-4.5, -50.0 + y_offset, z_d)):
            bd.Box(2.0, 12.0, 10.0, mode=bd.Mode.SUBTRACT)
    # Tynd visuel markering af selve den 12,0 mm lange -X D-flade (Y in [-56, -44])
    with bd.BuildPart() as bp_flat:
        with bd.Locations((-3.55, -50.0 + y_offset, z_d)):
            bd.Box(0.35, 12.0, 5.2)
    return bp_sh.part, bp_flat.part


def _build_hd_nema17(y_offset: float = 0.0) -> bd.Part:
    """NEMA 17 ved (X=0, Y=-80,5, Z=39,5) med indadvendt (+Y) Ø5x24 mm D-aksel til Y=-56,5."""
    y0 = -80.5 + y_offset
    z0 = 39.5
    with bd.BuildPart() as bp:
        with bd.Locations((0.0, y0 - 20.0, z0)):
            bd.Box(42.0, 40.0, 42.0)
        with bd.Locations(bd.Pos(0.0, y0 + 1.0, z0) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=11.0, height=2.0)
        with bd.Locations(bd.Pos(0.0, y0 + 12.0, z0) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=2.5, height=24.0)
        with bd.Locations((-3.0, y0 + 16.5, z0)):
            bd.Box(2.0, 15.0, 6.0, mode=bd.Mode.SUBTRACT)
    return bp.part


def _build_cots_mg996r(z_offset: float = 0.0) -> bd.Part:
    """MG996R servo ved (165,0, -62,5, 82,0) med messing-spline ved (175,0, -62,5)."""
    with bd.BuildPart() as bp:
        with bd.Locations((165.0, -62.5, 76.95 + z_offset)):
            bd.Box(40.7, 19.7, 42.9)
        with bd.Locations((165.0, -62.5, 83.25 + z_offset)):
            bd.Box(54.0, 19.7, 2.5)
        with bd.Locations((175.0, -62.5, 101.2 + z_offset)):
            bd.Cylinder(radius=3.0, height=5.6)
    return bp.part


def _build_cots_25t_alu_horn(z_offset: float = 0.0) -> bd.Part:
    """25T aluminium skivehorn Ø25 x 3,0 mm ved (175,0, -62,5, Z in [104, 107])."""
    with bd.BuildPart() as bp, bd.Locations((175.0, -62.5, 105.5 + z_offset)):
        bd.Cylinder(radius=12.5, height=3.0)
    return bp.part


def _place_ssot(part: bd.Shape, tf: dict, key: str, delta: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> bd.Shape:
    e = tf[key]
    rx, ry, rz = e["rot_xyz_deg"]
    px, py, pz = e["pos_mm"]
    return part.moved(bd.Rot(rx, ry, rz)).moved(bd.Pos(px + delta[0], py + delta[1], pz + delta[2]))


def generate_hd_ikea_steps() -> None:
    print("Indlæser OpenCASCADE 8.0 B-Rep STEP-emner (Rev L1) til de 12 Heavy-Duty IKEA-trin...")
    tf = json.loads(TRANSFORMS_JSON.read_text(encoding="utf-8"))

    # Modulære MK4 sidevanger + standardkomponenter
    s_01a = bd.import_step(str(STEP_DIR / "CONV_01A_Frame_Side_L_Front.step"))
    s_01b = bd.import_step(str(STEP_DIR / "CONV_01B_Frame_Side_L_Rear.step"))
    s_02a = bd.import_step(str(STEP_DIR / "CONV_02A_Frame_Side_R_Front.step"))
    s_02b = bd.import_step(str(STEP_DIR / "CONV_02B_Frame_Side_R_Rear.step"))
    s_04 = bd.import_step(str(STEP_DIR / "CONV_04_Drive_Sprocket_12T.step"))
    s_05 = bd.import_step(str(STEP_DIR / "CONV_05_Idler_Sprocket_12T.step"))
    s_07 = bd.import_step(str(STEP_DIR / "CONV_07_Sensor_Gantry.step"))
    s_08 = bd.import_step(str(STEP_DIR / "CONV_08_Encoder_Wheel_20Slot.step"))
    s_09 = bd.import_step(str(STEP_DIR / "CONV_09_Electronics_Box_ESP32.step"))
    s_10 = bd.import_step(str(STEP_DIR / "CONV_10_Sorting_Chute_End.step"))
    s_11 = bd.import_step(str(STEP_DIR / "CONV_11_Support_Leg_x2.step"))
    s_12 = bd.import_step(str(STEP_DIR / "CONV_12_Workpiece_Puck_35mm.step"))
    s_13 = bd.import_step(str(STEP_DIR / "CONV_13_Electronics_Box_Lid.step"))
    s_14 = bd.import_step(str(STEP_DIR / "CONV_14_Tensioner_Slider_x2.step"))
    s_15 = bd.import_step(str(HD_STEP_DIR / "CONV_15_Cross_Brace_x2.step"))

    # Heavy-Duty 3:1 + Diverter STEP-filer
    s_hd01 = bd.import_step(str(HD_STEP_DIR / "CONV_HD_01_Geared_Motor_Housing.step"))
    s_hd02 = bd.import_step(str(HD_STEP_DIR / "CONV_HD_02_Pinion_17T.step"))
    s_hd03 = bd.import_step(str(HD_STEP_DIR / "CONV_HD_03_Bull_Gear_51T.step"))
    s_hd04 = bd.import_step(str(HD_STEP_DIR / "CONV_HD_04_Heavy_Chain_Link.step"))
    s_hd05 = bd.import_step(str(HD_STEP_DIR / "CONV_HD_05_Full_Slide_Bed.step"))
    s_hd06 = bd.import_step(str(HD_STEP_DIR / "CONV_HD_06_Gearbox_Cover.step"))
    s_opt5a = bd.import_step(str(HD_STEP_DIR / "CONV_OPT_05a_Diverter_Base_MG996R.step"))
    s_opt5b = bd.import_step(str(HD_STEP_DIR / "CONV_OPT_05b_Diverter_Arm.step"))
    s_opt5c = bd.import_step(str(HD_STEP_DIR / "CONV_OPT_05c_Side_Exit_Chute.step"))

    C = vci.CENTER_DIST
    Z_D = vci.DECK_Z    # 82.0 mm
    Z_VS = vci.VSLOT_Z  # 56.0 mm

    # Placerede basis-solids i verdenskoordinater
    vslot_l = build_cots_vslot_2020(188.0, -36.0)
    vslot_r = build_cots_vslot_2020(188.0,  36.0)
    leg_1 = bd.Pos(35.0, 0.0, 0.0) * s_11
    leg_2 = bd.Pos(C - 35.0, 0.0, 0.0) * s_11
    ebox = bd.Pos(vci.GANTRY_X, 0.0, 0.0) * s_09
    elid = bd.Pos(vci.GANTRY_X, 0.0, 32.75) * s_13

    rail_01a = bd.Pos(0.0, -29.0, Z_D) * s_01a
    rail_01b = bd.Pos(0.0, -29.0, Z_D) * s_01b
    rail_02a = bd.Pos(0.0,  29.0, Z_D) * s_02a
    rail_02b = bd.Pos(0.0,  29.0, Z_D) * s_02b
    rails_4 = [rail_01a, rail_01b, rail_02a, rail_02b]

    brace_f = _place_ssot(s_15, tf, "CONV_15_Cross_Brace_Front")
    brace_r = _place_ssot(s_15, tf, "CONV_15_Cross_Brace_Rear")
    hd05_bed = _place_ssot(s_hd05, tf, "CONV_HD_05_Full_Slide_Bed")

    b608_dr_l = build_cots_608zz(0.0, -29.0)
    b608_dr_r = build_cots_608zz(0.0,  29.0)
    b608_id_l = build_cots_608zz(C,   -29.0)
    b608_id_r = build_cots_608zz(C,    29.0)
    b608_hd_out = build_cots_608zz(0.0, -75.3)

    sprocket_dr = bd.Pos(0.0, 0.0, Z_D) * s_04
    sprocket_id = bd.Pos(C,   0.0, Z_D) * s_05
    hd_shaft, _ = _build_hd_drive_shaft_parts(0.0)
    col_dr = build_cots_din705_a8(0.0, 38.0)
    shim_dr = build_cots_shim(0.0, 33.25)
    ret_dr = build_cots_ret_washer(0.0, 32.5, Z_D + 15.2, 1.0)

    hd01 = _place_ssot(s_hd01, tf, "CONV_HD_01_Geared_Motor_Housing")
    hd02 = _place_ssot(s_hd02, tf, "CONV_HD_02_Pinion_17T")
    hd03 = _place_ssot(s_hd03, tf, "CONV_HD_03_Bull_Gear_51T")
    hd06 = _place_ssot(s_hd06, tf, "CONV_HD_06_Gearbox_Cover")
    nema17_hd = _build_hd_nema17(0.0)

    slider_l = bd.Pos(C, -29.0, Z_D) * bd.Rot(180, 0, 0) * s_14
    slider_r = bd.Pos(C,  29.0, Z_D) * s_14
    shaft_id = bd.Pos(C, 5.5, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(4.0, 95.0)
    col_id = build_cots_din705_a8(C, -38.0)
    shim_id = build_cots_shim(C, -33.25)
    ret_id_l = build_cots_ret_washer(C, -32.5, Z_D + 16.2, -1.0)
    ret_id_r = build_cots_ret_washer(C,  32.5, Z_D + 16.2,  1.0)
    enc_wheel = bd.Pos(C, 52.5, Z_D) * s_08
    fc03 = build_cots_fc03()
    chute_end = bd.Pos(C + 36.5, 0.0, Z_D + 12.0) * s_10

    pins_44, _ = vci.solve_closed_chain_pins(vci.N_LINKS, C, dc_mm=0.0)
    hd_chain_solids, _, _ = vci.place_chain_links_from_pins(s_hd04, pins_44)
    puck_hd_z = 115.60  # Z_top for CONV_HD_04

    gantry = bd.Pos(vci.GANTRY_X, 0.0, Z_D + 7.5) * s_07
    m12_s = build_cots_m12()
    rgb_s = build_cots_tcs34725()

    opt5a = _place_ssot(s_opt5a, tf, "CONV_OPT_05a_Diverter_Base_MG996R")
    opt5b_rest = _place_ssot(s_opt5b, tf, "CONV_OPT_05b_Diverter_Arm_Rest")
    opt5c = _place_ssot(s_opt5c, tf, "CONV_OPT_05c_Side_Exit_Chute")
    mg996r = _build_cots_mg996r(0.0)
    horn_25t = _build_cots_25t_alu_horn(0.0)
    esp_pcb, w55_pcb, lm_pcb, tmc_pcb = build_cots_pcbs()

    # --------------------------------------------------------------------------
    # HD TRIN 1: Alu-Bundramme (2x 2020 V-Slot 188 mm, 2x CONV_11, CONV_09 & 24x T-Nuts)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (360.0, -470.0, 320.0)
    tgt = (120.0, 0.0, 42.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    leg1_e = bd.Pos(35.0, 0.0, -24.0) * s_11
    leg2_e = bd.Pos(C - 35.0, 0.0, -24.0) * s_11
    ebox_e = bd.Pos(vci.GANTRY_X, 0.0, -22.0) * s_09
    bolts_1 = [
        bd.Pos(xv, yv, 30.0) * bd.Cylinder(2.0, 10.0)
        for xv in (55.0, 185.0)
        for yv in (-36.0, 36.0)
    ]

    poly_vs = extract_hlr_polylines(bd.Compound([vslot_l, vslot_r]), cam, tgt)
    poly_act = extract_hlr_polylines(bd.Compound([leg1_e, leg2_e, ebox_e] + bolts_1), cam, tgt)
    plot_polylines(ax_m, poly_vs, "#1E3A8A", 1.20, zorder=12)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.40, zorder=20, halo_lw=2.7)

    draw_explosion_arrow_3d(ax_m, (35.0, -48.0, 10.0), (35.0, -48.0, 46.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (C - 35.0, -48.0, 10.0), (C - 35.0, -48.0, 46.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (55.0, -36.0, 22.0), (55.0, -36.0, 46.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (185.0, -36.0, 22.0), (185.0, -36.0, 46.0), p_t, u, v)

    draw_callout_3d(ax_m, (120.0, -36.0, Z_VS + 8.0), (-26.0, 24.0), "2x 2020 V-Slot (188 mm)\nFor-indfør 24x M4 T-møtrikker!", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (35.0, -52.0, -10.0), (-20.0, -20.0), "2x CONV_11 Støtteben (PETG)\n4x M4x10 i yderspor (X=35 & 205)", p_t, u, v)
    draw_callout_3d(ax_m, (150.0, -36.0, -10.0), (30.0, -22.0), "CONV_09 4-Zone Boks (PETG)\n4x bund-T-nuts nu; skrues op i Trin 11!", p_t, u, v, bg_color="#0284C7")

    ax_m.set_xlim(-195, 195)
    ax_m.set_ylim(-95, 80)
    draw_step_badge(ax_m, 1, "Alu-Bundramme: 2x 2020 V-Slot, 24x T-Nuts, 2x CONV_11 & CONV_09 Prøvepasning", -195, 80)

    draw_info_header(ax_i, "FOR-INDFØR ALLE 24x M4 T-MØTRIKKER FØR SAMLING!", "12 T-nuts pr. profil (inkl. 4 ekstra til MG996R Diverter OPT_05a/c)")
    ax_i.add_patch(Rectangle((14, 51), 24, 24, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.5, zorder=3))
    ax_i.add_patch(Rectangle((22, 71), 8, 4, facecolor="#EA580C", edgecolor="#0F172A", lw=0.9, zorder=4))
    ax_i.add_patch(Rectangle((14, 59), 4, 8, facecolor="#0284C7", edgecolor="#0F172A", lw=0.9, zorder=4))
    ax_i.add_patch(Rectangle((22, 51), 8, 4, facecolor="#10B981", edgecolor="#0F172A", lw=0.9, zorder=4))
    ax_i.text(26, 78.5, "1. TOP-SPOR: 4 stk./side (Vanger)", fontsize=5.9, fontweight="bold", color="#C2410C", ha="center", zorder=5)
    ax_i.text(46, 66.0, "2. YDERSIDE: 6 stk./side!\n2x Ben + 2x Portal (108,5/127,5)\n+ 2x Diverter (05a -Y / 05c +Y)", fontsize=5.6, fontweight="bold", color="#0369A1", ha="left", va="center", zorder=5)
    ax_i.text(46, 53.0, "3. BUND-SPOR: 2 stk./side\nCONV_09 (X=55 & 185 · Trin 11)", fontsize=5.6, fontweight="bold", color="#047857", ha="left", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "24x T-Nuts & Plan Ramme",
        ["12 T-møtrikker i hvert V-Slot!", "8x M4x10 spændt på plan plade", "152 mm frit spænd til CONV_09"],
        "Glemte T-Nuts til Diverter",
        ["Kun 20 T-nuts -> mangler til 05a/c", "T-møtrik ej drejet 90° i spor", "Skævt spændte CONV_11 fødder"],
    )
    save_step_fig(fig, "ikea_hd_step_01")

    # --------------------------------------------------------------------------
    # HD TRIN 2: Sidevanger Z-Halvlaske (CONV_01A/B, 02A/B, 4x M4x12 & 8x M4x10)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (375.0, -490.0, 350.0)
    tgt = (120.0, 0.0, Z_D - 8.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    r01a_e = bd.Pos(-10.0, -29.0, Z_D + 18.0) * s_01a
    r01b_e = bd.Pos( 10.0, -29.0, Z_D + 18.0) * s_01b
    r02a_e = bd.Pos(-10.0,  29.0, Z_D + 18.0) * s_02a
    r02b_e = bd.Pos( 10.0,  29.0, Z_D + 18.0) * s_02b
    m4_top = [bd.Pos(xv, -36.0, Z_D + 38.0) * bd.Cylinder(2.0, 10.0) for xv in (54.0, 86.0, 154.0, 186.0)]

    poly_ctx = extract_hlr_polylines(bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox]), cam, tgt)
    poly_act = extract_hlr_polylines(bd.Compound([r01a_e, r01b_e, r02a_e, r02b_e] + m4_top), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.72, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.40, zorder=20, halo_lw=2.7)

    draw_explosion_arrow_3d(ax_m, (95.0, -29.0, Z_D + 18.0), (118.0, -29.0, Z_D + 18.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (145.0, -29.0, Z_D + 18.0), (122.0, -29.0, Z_D + 18.0), p_t, u, v)
    for xv in (64.0, 176.0):
        draw_explosion_arrow_3d(ax_m, (xv, -36.0, Z_D + 12.0), (xv, -36.0, Z_VS + 12.0), p_t, u, v)

    draw_callout_3d(ax_m, (120.0, -29.0, Z_D + 34.0), (-36.0, 20.0), "Z-Halvlaske v. X=120,0 mm\n4x M4x12 + 4x M4 møtrikker!", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (20.0, -29.0, Z_D + 18.0), (-26.0, -24.0), "CONV_01A/B (V) & 02A/B (H)\nIlæg M4-møtrikker v. X=±25 & sliske!", p_t, u, v)
    draw_callout_3d(ax_m, (186.0, -36.0, Z_D + 40.0), (36.0, 14.0), "8x M4x10 i V-Slot topspor\n(X=64, 96, 144, 176 mm)", p_t, u, v, bg_color="#0284C7")

    ax_m.set_xlim(-195, 200)
    ax_m.set_ylim(-88, 92)
    draw_step_badge(ax_m, 2, "Sidevanger Z-Halvlaske: CONV_01A/B, 02A/B, 4x M4x12 & 8x M4x10", -195, 92)

    draw_info_header(ax_i, "DETALJE-LUP: Z-HALVLASKE & INDVENDIGE M4-MØTRIKLOMMER", "Saml først A+B vanger plant, ilæg alle M4-møtrikker, og bolt i V-Slot!")
    ax_i.add_patch(Rectangle((12, 54), 34, 22, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.3, zorder=3))
    ax_i.add_patch(Rectangle((46, 54), 34, 22, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.3, zorder=3))
    ax_i.plot([46, 46], [54, 76], color="#EA580C", lw=2.2, zorder=4)
    ax_i.text(46, 80, "Z-Halvlaske (0,20 mm pasning)\n2x M4x12 + 2x M4 pr. vange", fontsize=6.0, fontweight="bold", color="#C2410C", ha="center", zorder=5)
    ax_i.text(46, 47.5, "HUSK: 2x M4-møtrikker v. X=±25 i CONV_01A (til HD_01!)", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Glideskinne INDAD & M4",
        ["Glideskinner (Z=107,15) mod midten", "FC-03 konsol bagerst højre (+Y)", "2x M4 i CONV_01A + 2x ved sliske"],
        "Ombyttet V/H el. Glemt M4",
        ["Vanger vendt med skinne udad", "Glemte M4-møtrikker v. X=±25", "Halvlaske spændt med spring i Z"],
    )
    save_step_fig(fig, "ikea_hd_step_02")

    # --------------------------------------------------------------------------
    # HD TRIN 3: Tværstivere (2x CONV_15) & Fuld Glidebund (CONV_HD_05, 4x M4x20)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (365.0, -470.0, 365.0)
    tgt = (120.0, 0.0, Z_D + 16.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    br_f_e = _place_ssot(s_15, tf, "CONV_15_Cross_Brace_Front", (0.0, 0.0, 14.0))
    br_r_e = _place_ssot(s_15, tf, "CONV_15_Cross_Brace_Rear",  (0.0, 0.0, 14.0))
    hd05_e = _place_ssot(s_hd05, tf, "CONV_HD_05_Full_Slide_Bed", (0.0, 0.0, 40.0))
    m4_20_bed = [
        bd.Pos(xv, yv, 107.15 + 62.0) * bd.Cylinder(2.0, 20.0)
        for xv in (65.0, 176.0)
        for yv in (-12.0, 12.0)
    ]

    poly_ctx = extract_hlr_polylines(bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox] + rails_4), cam, tgt)
    poly_act = extract_hlr_polylines(bd.Compound([br_f_e, br_r_e, hd05_e] + m4_20_bed), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.70, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.42, zorder=20, halo_lw=2.8)

    for xv in (65.0, 176.0):
        draw_explosion_arrow_3d(ax_m, (xv, -12.0, 162.0), (xv, -12.0, 86.0), p_t, u, v)

    draw_callout_3d(ax_m, (65.0, -20.0, Z_D + 14.0), (-42.0, -18.0), "2x CONV_15 Tværstivere (X=65 & 176)\nIlæg 4x M4 møtrikker i bundlommer!", p_t, u, v)
    draw_callout_3d(ax_m, (120.5, 0.0, 147.0), (-34.0, 22.0), "CONV_HD_05 Fuld Glidebund (170x42)\nGlat PEI-side OPAD ved Z=107,15 mm!", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (176.0, 12.0, 169.0), (38.0, 10.0), "4x ISO 4762 M4x20 forsænket\n(Hoveder dybt under kædebanen!)", p_t, u, v, bg_color="#EA580C")

    ax_m.set_xlim(-195, 195)
    ax_m.set_ylim(-85, 108)
    draw_step_badge(ax_m, 3, "Tværstivere (2x CONV_15) & Fuld Glidebund (CONV_HD_05 m. 4x M4x20)", -195, 108)

    draw_info_header(ax_i, "DETALJE-LUP: 3-5 KG LASTFORDELING PÅ CONV_HD_05", "Glat PEI-flade flugter eksakt med vangernes glideskinner i Z=107,15 mm!")
    ax_i.add_patch(Rectangle((14, 65), 72, 6, facecolor="#38BDF8", edgecolor="#0369A1", lw=1.3, zorder=4))
    ax_i.add_patch(Rectangle((24, 53), 12, 12, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.1, zorder=3))
    ax_i.add_patch(Rectangle((64, 53), 12, 12, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.1, zorder=3))
    ax_i.add_patch(Rectangle((20, 47), 20, 6, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.1, zorder=3))
    ax_i.add_patch(Rectangle((60, 47), 20, 6, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.1, zorder=3))
    ax_i.text(50, 76.5, "4x M4x20 i Ø8,2 mm forsænkning + 15° indløbsramper", fontsize=5.9, fontweight="bold", color="#C2410C", ha="center", zorder=5)
    ax_i.text(50, 43.2, "CONV_15 hex-låst i vanger v. X=65 & 176 (4x M4 møt. nedefra)", fontsize=5.7, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 36.5,
        "PEI-Top & Forsænket M4x20",
        ["Glat PEI-top flugter ved Z=107,15", "4x M4 møtrikker i CONV_15 bund", "1,5 mm spalte til vangehylder"],
        "Vendt på Hovedet / Høj Skrue",
        ["Ribber vendt opad mod kæden!", "Glemte M4-møtrikker i CONV_15", "Skiver under M4x20 hæver hovedet"],
    )
    save_step_fig(fig, "ikea_hd_step_03")

    # --------------------------------------------------------------------------
    # HD TRIN 4: HD Drivaksel (Ø8x125 m. 0,50 mm D-Flade), Indre 608ZZ & CONV_04
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (-370.0, -445.0, 320.0)
    tgt = (45.0, -10.0, Z_D - 2.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    sh_exp, dflat_exp = _build_hd_drive_shaft_parts(y_offset=-62.0)
    b_l_e = build_cots_608zz(0.0, -52.0)
    b_r_e = build_cots_608zz(0.0,  52.0)
    shim_e = build_cots_shim(0.0, 62.0)
    col_e = build_cots_din705_a8(0.0, 74.0)

    poly_ctx = extract_hlr_polylines(bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox, brace_f, brace_r, hd05_bed] + rails_4), cam, tgt)
    poly_act = extract_hlr_polylines(bd.Compound([sprocket_dr, sh_exp, b_l_e, b_r_e, shim_e, col_e, ret_dr]), cam, tgt)
    poly_flat = extract_hlr_polylines(dflat_exp, cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.70, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.40, zorder=20, halo_lw=2.8)
    plot_polylines(ax_m, poly_flat, "#EA580C", 2.10, zorder=24, halo_lw=3.4)

    draw_explosion_arrow_3d(ax_m, (0.0, -78.0, Z_D), (0.0, -30.0, Z_D), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (0.0,  72.0, Z_D), (0.0,  34.0, Z_D), p_t, u, v)

    draw_callout_3d(ax_m, (-3.5, -112.0, Z_D), (12.0, -28.0), "Ø8,0x125,0 mm HD-Aksel m. 0,50 mm D-Flade!\n(7,50 mm tværmål · 22,5-34,5 mm fra -Y ende)", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (0.0, -52.0, Z_D + 11.0), (42.0, 22.0), "2x Indre 608ZZ Lejer (Y=±29,0)\nPres i CONV_01A & 02A udefra", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (0.0, 0.0, Z_D + 26.0), (-34.0, 26.0), "CONV_04 12T Drivhjul (Y=0)\n2x 90° DIN 916 M3x8 + M3 møtrik", p_t, u, v)
    draw_callout_3d(ax_m, (0.0, 74.0, Z_D + 8.0), (-34.0, -24.0), "DIN 705 A8 (Y=+38,0) + 1,5 mm Shim\n+ M3x6 m. Ø12 skive på CONV_02A", p_t, u, v)

    ax_m.set_xlim(-200, 200)
    ax_m.set_ylim(-94, 88)
    draw_step_badge(ax_m, 4, "HD Drivaksel (Ø8x125 m. 0,50 mm D-Flade), 2x 608ZZ & CONV_04 12T", -200, 88)

    draw_info_header(ax_i, "FIL 0,50 MM D-FLADE PÅ Ø8x125 MM DRIVAKSEL!", "Formsluttende momentoverførsel (1,20 Nm) under 51T hjulets pinolskrue!")
    # Proportional 125 mm shaft from x=8 to x=92 (width=84 -> 22.5 mm = x=23.1, 34.5 mm = x=31.2) with recessed 0,50 mm notch!
    ax_i.add_patch(
        Polygon(
            [(8, 59), (92, 59), (92, 70), (31.2, 70), (31.2, 67.3), (23.1, 67.3), (23.1, 70), (8, 70)],
            closed=True,
            facecolor="#CBD5E1",
            edgecolor="#0F172A",
            lw=1.3,
            zorder=3,
        )
    )
    ax_i.plot([23.1, 31.2], [67.3, 67.3], color="#EA580C", lw=2.5, zorder=5)
    ax_i.text(50, 76.5, "-Y ende (Y=-78,5) -> Nedfil 0,50 mm hak v. 22,5..34,5 mm (12 mm)!", fontsize=5.7, fontweight="bold", color="#C2410C", ha="center", zorder=5)
    ax_i.text(50, 51.0, "Fil 0,50 mm IND i akslen -> Mål 7,50 mm m. skydelære & afgrat!\n(Akslen glider stadig let gennem alle 3x 608ZZ lejer!)", fontsize=5.7, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "7,50 mm Tværmål & Afgratet",
        ["D-flade ved Y in [-56, -44] mm", "Afgratet -> glider frit i 608ZZ", "Aksel Y in [-78,5; +46,5] mm"],
        "Grater el. Vendt Aksel",
        ["Grater ridser/låser i 608ZZ leje", "D-flade vendt mod +Y (forkert ende!)", "Glemte 1,5 mm shim før DIN 705"],
    )
    save_step_fig(fig, "ikea_hd_step_04")

    # --------------------------------------------------------------------------
    # HD TRIN 5: Indre Gearkasseskal (CONV_HD_01) & 51T Bull Gear (CONV_HD_03)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (-355.0, -430.0, 285.0)
    tgt = (18.0, -42.0, Z_D - 8.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    hd01_e = _place_ssot(s_hd01, tf, "CONV_HD_01_Geared_Motor_Housing", (0.0, -26.0, 0.0))
    hd03_e = _place_ssot(s_hd03, tf, "CONV_HD_03_Bull_Gear_51T", (0.0, -56.0, 0.0))
    m4_hd01 = [
        bd.Pos(ex, -72.0, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(2.0, 20.0)
        for ex in (-25.0, 25.0)
    ]
    _, dflat_in_place = _build_hd_drive_shaft_parts(0.0)

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_1, hd05_bed, sprocket_dr, hd_shaft, b608_dr_l, b608_dr_r, col_dr, shim_dr] + rails_4),
        cam, tgt
    )
    poly_act = extract_hlr_polylines(bd.Compound([hd01_e, hd03_e] + m4_hd01), cam, tgt)
    poly_fl5 = extract_hlr_polylines(dflat_in_place, cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.70, zorder=10)
    plot_polylines(ax_m, poly_fl5, "#EA580C", 2.00, zorder=16)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.42, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (-25.0, -68.0, Z_D), (-25.0, -34.0, Z_D), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (0.0, -120.0, Z_D), (0.0, -55.0, Z_D), p_t, u, v)

    draw_callout_3d(ax_m, (25.0, -58.0, Z_D - 10.0), (-58.0, -28.0), "CONV_HD_01 Inderskal (PETG)\n2x M4x20 i CONV_01A + 4x M3 møtrikker!", p_t, u, v)
    draw_callout_3d(ax_m, (0.0, -126.0, Z_D - 18.0), (26.0, -28.0), "CONV_HD_03 51T Hjul (m=1,25, OD=66,25)\nZ_top=115,1 mm (UNDER båndhøjde!)", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (0.0, -96.0, Z_D + 32.0), (34.0, 22.0), "2x 90° DIN 916 M3x8 + M3 møtrik\n(Spænd BEGGE oppefra via Ø4,5 port!)", p_t, u, v, bg_color="#EA580C")

    ax_m.set_xlim(-195, 200)
    ax_m.set_ylim(-96, 88)
    draw_step_badge(ax_m, 5, "Indre Gearkasseskal (CONV_HD_01) & 51T Stort Tandhjul (CONV_HD_03)", -195, 88)

    draw_info_header(ax_i, "DETALJE-LUP: SPÆND BEGGE PINOLER VIA Ø4,5 PORT!", "Drej akslen under Ø4,5 top-porten: spænd #1, drej 90°, spænd #2!")
    ax_i.add_patch(Circle((26, 62), 15, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.4, zorder=3))
    ax_i.add_patch(Circle((26, 62), 5.5, facecolor="white", edgecolor="#0F172A", lw=1.3, zorder=4))
    ax_i.plot([22.0, 30.0], [66.6, 66.6], color="#EA580C", lw=2.2, zorder=5)
    ax_i.add_patch(FancyArrowPatch((26, 83), (26, 68), arrowstyle="-|>,head_length=5,head_width=3", color="#EA580C", lw=1.8, zorder=6))
    ax_i.text(68, 71, "1. Drej D-flade OP (+Z) under Ø4,5 port:\n    spænd M3x8 #1 vinkelret mod D-flade!", fontsize=5.7, fontweight="bold", color="#C2410C", ha="center", va="center", zorder=5)
    ax_i.text(68, 54, "2. Drej aksel + 51T 90° rundt:\n    spænd M3x8 #2 gennem SAMME topport!", fontsize=5.7, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Nav Indad (+Y) & 4x M3",
        ["Ø26 nav vender INDAD (+Y) i HD_01", "Alle 4x M3 møtrikker lagt i HD_01", "Begge 90° M3x8 spændt v. Y=-50,5"],
        "51T Vendt Omvendt",
        ["Nav vendt udad (-Y) -> rammer HD_06", "Glemte de 4x M3 møtrikker i HD_01", "Pinol spændt ved siden af D-flade"],
    )
    save_step_fig(fig, "ikea_hd_step_05")

    # --------------------------------------------------------------------------
    # HD TRIN 6: Yderskal (CONV_HD_06), 5. 608ZZ Leje, NEMA 17 & 17T Pinion
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (290.0, 340.0, 230.0)
    tgt = (0.0, -78.0, 60.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    hd06_sub = _place_ssot(s_hd06, tf, "CONV_HD_06_Gearbox_Cover", (0.0, 0.0, 0.0))
    nema_e = _build_hd_nema17(y_offset=-36.0)
    b5_e = build_cots_608zz(0.0, -46.0)
    hd02_e = _place_ssot(s_hd02, tf, "CONV_HD_02_Pinion_17T", (0.0, 34.0, 0.0))
    m3_mot = [
        bd.Pos(dx, -50.0, 39.5 + dz) * bd.Rot(90, 0, 0) * bd.Cylinder(1.5, 10.0)
        for dx in (-15.5, 15.5)
        for dz in (-15.5, 15.5)
    ]

    poly_cov = extract_hlr_polylines(hd06_sub, cam, tgt)
    poly_act = extract_hlr_polylines(bd.Compound([nema_e, b5_e, hd02_e] + m3_mot), cam, tgt)
    plot_polylines(ax_m, poly_cov, "#1E3A8A", 1.25, zorder=14)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.45, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (0.0, -108.0, 39.5), (0.0, -82.0, 39.5), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (0.0, -48.0, 82.0), (0.0, -73.0, 82.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (0.0, -36.0, 39.5), (0.0, -68.0, 39.5), p_t, u, v)

    draw_callout_3d(ax_m, (0.0, -136.0, 39.5), (-26.0, -22.0), "NEMA 17 (Ø5x24 Aksel PEGER INDAD +Y!)\n4x M3x10 gennem 6,0 mm massiv flange", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (0.0, -46.0, 82.0), (38.0, 22.0), "5. 608ZZ Yderleje (Ø22,15x7,2 sæde)\nPresses ind i lukket lomme ved Z=82!", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (0.0, -32.0, 39.5), (38.0, -22.0), "CONV_HD_02 17T Pinion (m=1,25, OD=23,75)\nDIN 916 M3x6 MIDT på 15 mm D-flade!", p_t, u, v)
    draw_callout_3d(ax_m, (32.0, -75.0, 92.0), (-34.0, 20.0), "CONV_HD_06 Yderskal (PETG)\n3,8x10 vindue + Ø4,5 unbrako-hul", p_t, u, v)

    ax_m.set_xlim(-165, 165)
    ax_m.set_ylim(-78, 82)
    draw_step_badge(ax_m, 6, "For-Samling af CONV_HD_06 Yderskal, 5. 608ZZ, NEMA 17 & 17T Pinion", -165, 82)

    draw_info_header(ax_i, "100 % AKSELINDGREB: M3x6 MIDT PÅ 15 MM D-FLADE!", " Ø5,20 rod-frigang lader 17T glide helt i bund over 9 mm rund akselrod!")
    ax_i.add_patch(Rectangle((10, 56), 16, 16, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.3, zorder=3))
    ax_i.add_patch(Rectangle((26, 60), 20, 8, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.1, zorder=4))
    ax_i.add_patch(Rectangle((46, 61.5), 34, 6.5, facecolor="#FDBA74", edgecolor="#EA580C", lw=1.2, zorder=4))
    ax_i.add_patch(Rectangle((41, 54), 39, 20, facecolor="#DBEAFE", edgecolor="#0284C7", lw=1.2, alpha=0.65, zorder=5))
    ax_i.scatter([63], [65], s=32, color="#DC2626", zorder=6)
    ax_i.text(63, 77.5, "M3x6 v. Y=-64,0 (7,5 mm fra BEGGE ender af D-fladen!)", fontsize=5.7, fontweight="bold", color="#B91C1C", ha="center", zorder=6)
    ax_i.text(50, 48.0, "Akselspids flugter 100 % med 17T top (Y=-56,5) -> 0 tomt hul!", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", zorder=6)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Ø5,20 Rod-Side mod Motor",
        ["Tandside (z=0, Ø5,20) mod motor!", "5. 608ZZ presset helt i bund", "4x M3x10 fra indersiden (+Y)"],
        "17T Vendt Omvendt",
        ["Glat Ø18 krave vendt mod motor", "M3x6 spændt før 17T er helt inde", "Glemte M3 møtrik i 17T lomme"],
    )
    save_step_fig(fig, "ikea_hd_step_06")

    # --------------------------------------------------------------------------
    # HD TRIN 7: Lukning af 3:1 Gearkasse (4x M3x16) & Papirstrimmel-Slørtjek
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (-375.0, -455.0, 295.0)
    tgt = (18.0, -52.0, 68.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    dy_close = -38.0
    hd06_c = _place_ssot(s_hd06, tf, "CONV_HD_06_Gearbox_Cover", (0.0, dy_close, 0.0))
    hd02_c = _place_ssot(s_hd02, tf, "CONV_HD_02_Pinion_17T", (0.0, dy_close, 0.0))
    nema_c = _build_hd_nema17(y_offset=dy_close)
    b5_c = build_cots_608zz(0.0, -75.3 + dy_close)
    m3_16_cov = [
        bd.Pos(bx, -86.0 + dy_close, 82.0 + bz) * bd.Rot(90, 0, 0) * bd.Cylinder(1.5, 16.0)
        for bx, bz in ((-36.0, 16.0), (36.0, 16.0), (-15.0, -68.0), (15.0, -68.0))
    ]

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_1, hd05_bed, sprocket_dr, hd_shaft, hd01, hd03, b608_dr_l, b608_dr_r] + rails_4),
        cam, tgt
    )
    poly_act = extract_hlr_polylines(bd.Compound([hd06_c, hd02_c, nema_c, b5_c] + m3_16_cov), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.70, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.42, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (0.0, -75.3 + dy_close, 82.0), (0.0, -78.5, 82.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (-36.0, -80.0 + dy_close, 98.0), (-36.0, -55.5, 98.0), p_t, u, v)

    draw_callout_3d(ax_m, (0.0, -80.5 + dy_close, 112.0), (42.0, 22.0), "Skub HD_06 + NEMA 17 + 17T ind (+Y)\n5. 608ZZ griber Ø8 akselspids (0 udhæng!)", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (-36.0, -55.5, 98.0), (-52.0, 20.0), "4x ISO 4762 M3x16 lukkebolte\nspændes krydsvis i HD_01 (0,8 Nm)", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (-36.0, -64.5 + dy_close, 50.1), (-24.0, -32.0), "3,8x10 mm Inspektionsvindue (-X)\nTjek tandindgreb & papirstrimmel-slør!", p_t, u, v)

    ax_m.set_xlim(-200, 195)
    ax_m.set_ylim(-98, 92)
    draw_step_badge(ax_m, 7, "Lukning af 3:1 Gearkasse (4x M3x16), Dobbelt Lejring & Slørtjek", -200, 92)

    draw_info_header(ax_i, "DOBBELT-LEJRET AKSEL & FINGERSIKRET 3,8x10 MM VINDUE", "Hold 80 g/m² papirstrimmel i hånden: 5 mm ind i vinduet -> bak straks ud igen!")
    ax_i.add_patch(FancyBboxPatch((10, 50), 80, 30, boxstyle="round,pad=0.3,rounding_size=2.0", facecolor="#EFF6FF", edgecolor="#1D4ED8", lw=1.3, zorder=3))
    ax_i.add_patch(FancyBboxPatch((26, 60), 48, 10, boxstyle="round,pad=0.2,rounding_size=4.0", facecolor="#FEF3C7", edgecolor="#D97706", lw=1.3, zorder=4))
    ax_i.text(50, 65, "0,10-0,15 mm slør (bak papir ud!)", fontsize=6.0, fontweight="bold", color="#92400E", ha="center", va="center", zorder=5)
    ax_i.text(50, 53.5, "3,8 mm spalte (<5 mm = 100 % berøringssikker!)", fontsize=5.8, fontweight="bold", color="#1E3A8A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "100 % Lukket & Letløbende",
        ["0,0 mm gab i skilleplan Y=-55,5", "Let klik-slør gennem 3,8x10 vindue", "ALDRIG tænd strøm uden HD_06 på!"],
        "Klemt Tandhjul / Åbent Hus",
        ["Tvunget M3x16 uden tand-indgreb", "Kørsel med åbent gearkassedæksel", "Glemt 5. 608ZZ yderleje i HD_06"],
    )
    save_step_fig(fig, "ikea_hd_step_07")

    # --------------------------------------------------------------------------
    # HD TRIN 8: Bageste Medløberaksel (Ø8x95), CONV_14, CONV_05, CONV_08 & CONV_10
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (535.0, -395.0, 320.0)
    tgt = (205.0, 5.0, Z_D + 2.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    sh_id_e = bd.Pos(C, -82.0, Z_D) * bd.Rot(90, 0, 0) * bd.Cylinder(4.0, 95.0)
    sl_l_e = bd.Pos(C, -48.0, Z_D) * bd.Rot(180, 0, 0) * s_14
    sl_r_e = bd.Pos(C,  48.0, Z_D) * s_14
    b_il_e = build_cots_608zz(C, -64.0)
    b_ir_e = build_cots_608zz(C,  64.0)
    enc_e = bd.Pos(C, 84.0, Z_D) * s_08
    fc_e = bd.Pos(0.0, 22.0, 16.0) * fc03
    ch_e = bd.Pos(C + 78.0, 0.0, Z_D + 12.0) * s_10

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox, hd05_bed, hd01, hd06, nema17_hd] + rails_4),
        cam, tgt
    )
    poly_act = extract_hlr_polylines(
        bd.Compound([sprocket_id, sh_id_e, sl_l_e, sl_r_e, b_il_e, b_ir_e, col_id, shim_id, enc_e, fc_e, ch_e]),
        cam, tgt
    )
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.68, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.40, zorder=20, halo_lw=2.7)

    draw_explosion_arrow_3d(ax_m, (C, -60.0, Z_D), (C, -30.0, Z_D), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (C,  80.0, Z_D), (C,  54.0, Z_D), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (C + 68.0, -34.6, Z_D + 15.0), (C + 26.0, -34.6, Z_D + 15.0), p_t, u, v)

    draw_callout_3d(ax_m, (C, -86.0, Z_D), (-24.0, -24.0), "Ø8,0x95,0 mm Medløberaksel\n+ 2x CONV_14 Slæder (2x 608ZZ & M3x16)", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (C, 0.0, Z_D + 28.0), (-64.0, 22.0), "CONV_05 12T Medløber (PETG)\n2x 90° DIN 916 M3x8 + DIN 705 (Y=-38)", p_t, u, v)
    draw_callout_3d(ax_m, (C, 84.0, Z_D + 14.0), (24.0, 22.0), "CONV_08 20-Slids + FC-03 (Y=+52,5)\n9,00 mm/puls closed-loop feedback!", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (C + 90.0, 0.0, Z_D + 4.0), (24.0, -24.0), "CONV_10 22° Endesliske\n2x M4x12 + M4 møtrik (X=263,5)", p_t, u, v)

    ax_m.set_xlim(-185, 195)
    ax_m.set_ylim(-88, 86)
    draw_step_badge(ax_m, 8, "Bageste Medløber (Ø8x95), CONV_14 Strammere, CONV_08/FC-03 & CONV_10", -185, 86)

    draw_info_header(ax_i, "DETALJE-LUP: KÆDESTRAMMER-SLÆDER & OPTISK ENCODER", "Skru M3x16 slæder helt FREM (-1,0 mm) så HD-kæden let kan samles i Trin 9!")
    ax_i.add_patch(Rectangle((12, 55), 34, 18, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.3, zorder=3))
    ax_i.add_patch(Circle((26, 64), 6.5, facecolor="white", edgecolor="#0F172A", lw=1.2, zorder=4))
    ax_i.add_patch(FancyArrowPatch((58, 64), (40, 64), arrowstyle="<->,head_length=4.5,head_width=2.8", color="#EA580C", lw=1.6, zorder=5))
    ax_i.text(74, 70, "Vandring [-1,0; +2,5] mm\nmed 2x M3x16 + 2x M3 møtrik", fontsize=5.9, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(74, 54, "2x Ø20 M4 skiver sikrer\n608ZZ + CONV_08 i FC-03!", fontsize=5.9, fontweight="bold", color="#0369A1", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Slæder Frem & Låst CONV_05",
        ["CONV_05 låst fast på Ø8x95 aksel", "CONV_08 centreret midt i FC-03", "CONV_10 arme udvendigt (Y=±34,6)"],
        "Løst Hjul -> 0 Encoderpuls",
        ["CONV_05 ikke spændt på akslen!", "Slæder trukket bagud før kæde", "FC-03 forsynet med 5V i st. f. 3,3V"],
    )
    save_step_fig(fig, "ikea_hd_step_08")

    # --------------------------------------------------------------------------
    # HD TRIN 9: Heavy-Duty 8 mm Kædesamling (44x CONV_HD_04 & Ø3,0x45,0 Stifter)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (380.0, -485.0, 355.0)
    tgt = (120.0, 0.0, Z_D + 6.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    hd_ch_ctx, hd_ch_act = [], []
    for idx, lk in enumerate(hd_chain_solids):
        if idx in (13, 14):
            hd_ch_act.append(bd.Pos(0.0, 0.0, 28.0) * lk)
        else:
            hd_ch_ctx.append(lk)
    pin3_exp = bd.Pos(112.5, -54.0, puck_hd_z + 25.0) * bd.Rot(90, 0, 0) * bd.Cylinder(1.5, 45.0)
    hd_ch_act.append(pin3_exp)

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox, hd05_bed, hd01, hd06, nema17_hd, sprocket_dr, sprocket_id, slider_l, slider_r, enc_wheel, fc03, chute_end] + rails_4),
        cam, tgt
    )
    poly_loop = extract_hlr_polylines(bd.Compound(hd_ch_ctx), cam, tgt)
    poly_act = extract_hlr_polylines(bd.Compound(hd_ch_act), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#94A3B8", 0.65, zorder=10)
    plot_polylines(ax_m, poly_loop, "#1E3A8A", 1.02, zorder=15)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.45, zorder=22, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (112.5, 0.0, puck_hd_z + 22.0), (112.5, 0.0, puck_hd_z + 4.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (112.5, -50.0, puck_hd_z + 25.0), (112.5, -18.0, puck_hd_z + 25.0), p_t, u, v)

    draw_callout_3d(ax_m, (112.5, 0.0, puck_hd_z + 32.0), (-18.0, 20.0), "44x CONV_HD_04 Kædeled (8,0 mm tyk!)\nØ6,8 mm forstærkede øjer (64/84 v. M/L)", p_t, u, v)
    draw_callout_3d(ax_m, (112.5, -54.0, puck_hd_z + 25.0), (-38.0, -16.0), "44x Ø3,0 x 45,0 mm Rustfri Stifter!\nIsættes -Y -> +Y mod 0,80 mm blindstop", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (C + 25.0, -29.0, Z_D), (-12.0, -28.0), "Synkron M3x16 Stramning (V = H)\n1-2 mm slæk i returløb over CONV_13!", p_t, u, v, bg_color="#0284C7")

    ax_m.set_xlim(-190, 195)
    ax_m.set_ylim(-86, 96)
    draw_step_badge(ax_m, 9, "Heavy-Duty 8 mm Kæde: 44x CONV_HD_04, Ø3,0x45 Stifter & Stramning", -190, 96)

    draw_info_header(ax_i, "Ø3,0x45,0 MM STIFTER (2,25x TVÆRSNIT!) & +Y BLINDSTOP", "Brug KUN de tykke Ø3,0 mm stifter i CONV_HD_04 — ALDRIG Ø2,0 mm!")
    for idx_k in range(7):
        col_k = "#93C5FD" if idx_k in (0, 6) else ("#DBEAFE" if idx_k % 2 == 0 else "#FDE68A")
        ax_i.add_patch(Rectangle((12 + idx_k * 10, 55), 8.5, 18, facecolor=col_k, edgecolor="#0F172A", lw=1.0, zorder=3))
    # +Y blind-stop wall at right side of 7th eye (x = 78.5..80.5) so pin visibly stops INSIDE +Y eye!
    ax_i.add_patch(Rectangle((78.5, 55), 2.0, 18, facecolor="#1E3A8A", edgecolor="#0F172A", lw=1.0, zorder=6))
    ax_i.plot([8, 78.2], [64, 64], color="#EA580C", lw=3.6, zorder=5)
    ax_i.text(50, 77.5, "4x Ø3,04 klemøjer + 3x Ø3,35 friløb + 0,80 mm +Y blindstop", fontsize=5.8, fontweight="bold", color="#1E3A8A", ha="center", zorder=5)
    ax_i.text(50, 48.5, "Båndtop Z = 115,60 mm -> 100 % fri over 51T gearkasse (115,1 mm)!", fontsize=5.7, fontweight="bold", color="#0F172A", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Ø3,0 Stift & 1-2 mm Slæk",
        ["Ø3,0x45,0 mm isat -Y -> +Y stop", "Glat 3,8 mm dæk glider på HD_05", "Ens M3x16 afstand på V & H slæde"],
        "Ø2,0 Stift el. Overspændt",
        ["Ø2,0 mm stift falder ud af Ø3,04!", "Stift presset gennem +Y blindstop", "Nul slæk overbelaster lejer/motor"],
    )
    save_step_fig(fig, "ikea_hd_step_09")

    # --------------------------------------------------------------------------
    # HD TRIN 10: Sensorportal (CONV_07), LJ12A3 M12 (2,0 mm Spalte) & TCS34725
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (360.0, -475.0, 365.0)
    tgt = (120.0, 0.0, Z_D + 28.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    gantry_e = bd.Pos(vci.GANTRY_X, 0.0, Z_D + 7.5 + 22.0) * s_07
    m12_e = bd.Pos(0.0, 0.0, 36.0) * m12_s
    rgb_e = bd.Pos(0.0, 0.0, 34.0) * rgb_s
    puck_hd = bd.Pos(vci.GANTRY_X + 15.0, 0.0, puck_hd_z) * s_12

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox, hd05_bed, hd01, hd06, nema17_hd, chute_end] + rails_4 + hd_chain_solids[:22]),
        cam, tgt
    )
    poly_act = extract_hlr_polylines(bd.Compound([gantry_e, m12_e, rgb_e, puck_hd]), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.66, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.42, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X, -48.0, Z_VS + 24.0), (vci.GANTRY_X, -48.0, Z_VS + 2.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (vci.GANTRY_X + 15.0, 0.0, 198.0), (vci.GANTRY_X + 15.0, 0.0, 174.0), p_t, u, v)

    draw_callout_3d(ax_m, (vci.GANTRY_X - 15.0, -48.0, Z_D + 26.0), (-42.0, -12.0), "CONV_07 Sensorportal (X=120,0)\n4x M4x10 i for-indførte T-nuts", p_t, u, v)
    draw_callout_3d(ax_m, (vci.GANTRY_X + 15.0, 0.0, 206.0), (56.0, -2.0), "LJ12A3-4-Z/BX M12 (X=135,0)\n2,0 mm spalte over HD-puck (Z=135,6)!", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (vci.GANTRY_X - 10.0, 0.0, 186.0), (-60.0, 14.0), "TCS34725 RGB (X=110,0 · I2C 0x29)\n2x ISO 4762 M2,5x6!", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (vci.GANTRY_X + 15.0, 0.0, puck_hd_z + 9.0), (48.0, -26.0), "HD Puck-Top Z=133,6 mm\n(M6 kulstofstålskive v. Z=132,8)", p_t, u, v)

    ax_m.set_xlim(-185, 195)
    ax_m.set_ylim(-82, 110)
    draw_step_badge(ax_m, 10, "Sensorportal (CONV_07), M12 Induktiv (2,0 mm HD-Spalte) & TCS34725", -185, 110)

    draw_info_header(ax_i, "JUSTÉR M12 HØJDE TIL 2,0 MM OVER HD-PUCK (Z_BÅND = 115,6)!", "HD-kæden er +1,4 mm højere end std. -> justér M12 møtrikker til Z_spids = 135,6!")
    ax_i.add_patch(Rectangle((16, 48), 32, 13, facecolor="#FCA5A5", edgecolor="#991B1B", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((22, 57), 20, 2.5, facecolor="#64748B", edgecolor="#0F172A", lw=1.0, zorder=4))
    ax_i.add_patch(Rectangle((27, 66), 10, 18, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.2, zorder=4))
    ax_i.add_patch(Rectangle((27, 66), 10, 4, facecolor="#38BDF8", edgecolor="#0284C7", lw=1.0, zorder=5))
    ax_i.text(72, 74, "M12 spids Z = 135,6 mm:\n2,0 mm luft over puck-top\n(2,8 mm < 4,0 mm Sn til stål!)", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(72, 55, "Brug KUN forzinket DIN 9021 M6\nkulstofstål + BAT85 Schottky!", fontsize=5.8, fontweight="bold", color="#EA580C", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "2,0 mm Spalte & BAT85",
        ["2,0 mm fri luft over Ø35x18 puck", "Rød LED på M12 tænder sikkert", "10kΩ + BAT85 på GPIO 35!"],
        "M12 Skraber mod HD-Puck",
        ["M12 sat for lavt -> rammer puck", "Spalte > 3,2 mm -> ustabil puls", "A2/A4 rustfri skive i puck"],
    )
    save_step_fig(fig, "ikea_hd_step_10")

    # --------------------------------------------------------------------------
    # HD TRIN 11: Elektronikzoner, Dual-Buck Kalibrering (5,00 V + 6,00 V) & Kabelføring
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (340.0, -455.0, 315.0)
    tgt = (120.0, -5.0, 58.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    pcbs_e = [bd.Pos(0.0, 0.0, 14.0) * p for p in (esp_pcb, w55_pcb, lm_pcb, tmc_pcb)]
    lid_e = bd.Pos(vci.GANTRY_X, 0.0, 44.0) * s_13
    # Separat 6,0 V / 3 A DC-DC Buck til MG996R vist tydeligt ved siden af CONV_09
    with bd.BuildPart() as buck6_bp:
        with bd.Locations((168.0, -78.0, 14.0)):
            bd.Box(43.0, 21.0, 14.0)

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_1, leg_2, ebox, hd05_bed, hd01, hd06, nema17_hd, gantry, m12_s, rgb_s, chute_end] + rails_4 + hd_chain_solids),
        cam, tgt
    )
    poly_act = extract_hlr_polylines(bd.Compound(pcbs_e + [lid_e, buck6_bp.part]), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.62, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.42, zorder=22, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (120.0, 0.0, 42.0), (120.0, 0.0, 32.75), p_t, u, v)

    draw_callout_3d(ax_m, (140.5, 0.0, 26.0), (-58.0, -22.0), "CONV_09: ESP32 (klik-spor) + TMC2209 (4x M3x6)\n+ LM2596S #1 (2x M3x6 · Kalibrér til 5,00 V!)", p_t, u, v, bg_color="#DC2626")
    draw_callout_3d(ax_m, (168.0, -78.0, 14.0), (62.0, -10.0), "Separat 6,0 V / 3 A Servo-Buck (#2)!\nKalibrér 6,00 V ubelastet + fælles GND", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (75.0, -22.0, 46.0), (-42.0, 16.0), "CONV_13 Låg + 4x M3 møt. i lommer\n(Skru CONV_09 op m. 4x M4x10 nedefra!)", p_t, u, v)
    draw_callout_3d(ax_m, (103.0, 20.0, 26.0), (62.0, 68.0), "Valgfri W5500 LAN (4x M3x6 i Zone 2)\n+ Flash HD-firmware (GPIO 13 = 0° klar!)", p_t, u, v, bg_color="#0284C7")

    ax_m.set_xlim(-205, 205)
    ax_m.set_ylim(-106, 118)
    draw_step_badge(ax_m, 11, "Elektronik (5,00 V + Separat 6,0 V Servo-Buck), Firmware & Kabelføring", -205, 118)

    draw_info_header(ax_i, "KRITISK: SEPARAT 6,0 V / 3 A BUCK TIL MG996R SERVO!", "Kalibrér 5,00 V & 6,00 V NU, så GPIO 13 kan nulstille MG996R til 0° i Trin 12!")
    ax_i.add_patch(FancyBboxPatch((6, 50), 41, 30, boxstyle="round,pad=0.2,rounding_size=2.0", facecolor="#ECFDF5", edgecolor="#059669", lw=1.2, zorder=3))
    ax_i.add_patch(FancyBboxPatch((53, 50), 41, 30, boxstyle="round,pad=0.2,rounding_size=2.0", facecolor="#FFF7ED", edgecolor="#EA580C", lw=1.2, zorder=3))
    ax_i.text(26.5, 65, "Buck #1 (LM2596S)\nIndstil: 5,00 V DC\nKUN ESP32 VIN!", fontsize=5.8, fontweight="bold", color="#065F46", ha="center", va="center", zorder=4)
    ax_i.text(73.5, 65, "Buck #2 (6V / 3A)\nIndstil: 6,00 V DC\nMG996R + Fælles GND!", fontsize=5.8, fontweight="bold", color="#9A3412", ha="center", va="center", zorder=4)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "2 Adskilte Bucks + GND",
        ["5,00 V til ESP32 + 6,0 V til Servo", "Fælles 0V/GND mellem alle moduler", "Flash HD-firmware før Trin 12!"],
        "Servo på ESP32 5V-Pin",
        ["MG996R på ESP32 5V -> brownout!", "Glemte fælles GND -> vild servo", "Kørsel uden CONV_HD_06 skærm"],
    )
    save_step_fig(fig, "ikea_hd_step_11")

    # --------------------------------------------------------------------------
    # HD TRIN 12: Valgfri MG996R Sorterings-Diverter (OPT_05a/b/c, 0° Homing & 25T Alu-Horn)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam = (435.0, -455.0, 355.0)
    tgt = (172.0, -5.0, 88.0)
    p_t, u, v, _ = compute_camera_basis(cam, tgt)

    opt5a_e = _place_ssot(s_opt5a, tf, "CONV_OPT_05a_Diverter_Base_MG996R", (0.0, -24.0, 0.0))
    mg_e = _build_cots_mg996r(z_offset=22.0).moved(bd.Pos(0.0, -24.0, 0.0))
    horn_e = _build_cots_25t_alu_horn(z_offset=38.0).moved(bd.Pos(0.0, -24.0, 0.0))
    opt5b_e = _place_ssot(s_opt5b, tf, "CONV_OPT_05b_Diverter_Arm_Rest", (0.0, -24.0, 52.0))
    opt5c_e = _place_ssot(s_opt5c, tf, "CONV_OPT_05c_Side_Exit_Chute", (0.0, 28.0, 0.0))
    m3_20_arm = [
        bd.Pos(175.0 + hx, -62.5 - 24.0, 134.0 + 62.0) * bd.Cylinder(1.5, 20.0)
        for hx in (-7.0, 7.0)
    ]

    poly_ctx = extract_hlr_polylines(
        bd.Compound([vslot_l, vslot_r, leg_2, ebox, hd05_bed, gantry, chute_end] + rails_4 + hd_chain_solids[10:28]),
        cam, tgt
    )
    poly_act = extract_hlr_polylines(bd.Compound([opt5a_e, mg_e, horn_e, opt5b_e, opt5c_e] + m3_20_arm), cam, tgt)
    plot_polylines(ax_m, poly_ctx, "#64748B", 0.66, zorder=10)
    plot_polylines(ax_m, poly_act, "#0284C7", 1.42, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (175.0, -70.0, 56.0), (175.0, -46.0, 56.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (175.0, -86.5, 192.0), (175.0, -86.5, 118.0), p_t, u, v)
    draw_explosion_arrow_3d(ax_m, (175.0,  74.0, 56.0), (175.0,  46.0, 56.0), p_t, u, v)

    draw_callout_3d(ax_m, (160.0, -70.0, 62.0), (-42.0, -24.0), "CONV_OPT_05a (-Y V-Slot: 2x M4x8 forsænket!)\nSå MG996R (4x M3x12 + M3 m. 5,5 nøgle)", p_t, u, v)
    draw_callout_3d(ax_m, (175.0, -86.5, 143.5), (-48.0, 6.0), "25T Alu-Skivehorn (Ø25x3 · M3 langs ±X!)\nSend ? / R -> STATE_IDLE (0°) FØR horn!", p_t, u, v, bg_color="#EA580C")
    draw_callout_3d(ax_m, (215.0, -86.5, 186.0), (34.0, 14.0), "CONV_OPT_05b 98 mm Port-Arm\n2x M3x20 (BCD r=7,0) langs +X ved 0°!", p_t, u, v, bg_color="#0284C7")
    draw_callout_3d(ax_m, (175.0, 96.0, 92.0), (34.0, -18.0), "CONV_OPT_05c 22° Sidesliske\n+Y V-Slot m. 2x M4x10 + T-nuts", p_t, u, v)

    ax_m.set_xlim(-185, 195)
    ax_m.set_ylim(-86, 118)
    draw_step_badge(ax_m, 12, "Valgfri MG996R Sorterings-Diverter: OPT_05a/b/c, 0° Homing & 25T Horn", -185, 118)

    draw_info_header(ax_i, "RÆKKEFØLGE: M4x8 -> MG996R -> 0° (1000 µs) -> 25T HORN (±X)", "Ø25,2 mm armnav dækker hele 25T hornet — vend de 2x M3 huller langs ±X!")
    ax_i.add_patch(FancyBboxPatch((15.5, 59.5), 59.0, 9.0, boxstyle="round,pad=0.0,rounding_size=4.5", facecolor="#DBEAFE", edgecolor="#0284C7", lw=1.2, alpha=0.85, zorder=3))
    ax_i.add_patch(Circle((26, 64), 10.5, facecolor="#E2E8F0", edgecolor="#0F172A", lw=1.3, alpha=0.75, zorder=4))
    ax_i.add_patch(Circle((26, 64), 3.2, facecolor="#FDE68A", edgecolor="#B45309", lw=1.1, zorder=5))
    ax_i.scatter([19.5, 32.5], [64, 64], s=22, color="#0284C7", zorder=6)
    ax_i.text(52, 78.0, "0° Hjemmestilling: M3-huller langs ±X (X=168 & 182), arm mod +X!", fontsize=5.5, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(52, 48.0, "65° lukket port: båndet fører pucken langs armen ned i OPT_05c!", fontsize=5.6, fontweight="bold", color="#0369A1", ha="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "M4x8 Først & Elektrisk 0°",
        ["2x M4x8 forsænket før MG996R", "Servo på Buck #2 til 0° (1000 µs)", "2x M3x20 langs ±X (BCD r=7,0)"],
        "M4x10 Rammer Servo / Skæv 0°",
        ["M4x10 i 05a rager ud i MG996R!", "Horn sat på uden 0°-nulstilling", "Brugt plastikhorn i st. f. 25T alu"],
    )
    save_step_fig(fig, "ikea_hd_step_12")


if __name__ == "__main__":
    if "--hd-only" not in sys.argv:
        generate_all_ikea_steps()
    if "--std-only" not in sys.argv:
        generate_hd_ikea_steps()
    if _QA_ISSUES:
        raise SystemExit("QA FEJL I IKEA-TRIN:\n  " + "\n  ".join(_QA_ISSUES))
    print("ALLE IKEA-TRIN BESTÅET QA (0 CLIP, 0 OVERLAP)!")
