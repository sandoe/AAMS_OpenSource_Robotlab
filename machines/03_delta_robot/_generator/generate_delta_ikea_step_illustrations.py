#!/usr/bin/env python3
"""
AAMS Pakke 3: Generator for 8 IKEA-Stil Isometriske Samletrin-Illustrationer (Rev H)
====================================================================================
Genererer 8 knivskarpe OpenCASCADE 8.0 B-Rep HLR isometriske eksploderede samletrin
(ikea_step_01.png .. ikea_step_08.png i 300 DPI) i fuld overensstemmelse med Rev H:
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
import verify_delta_interferences as vdi

# Eksakte Rev H kinematiske konstanter (mm)
R_BASE = float(vdi.R_BASE)        # 75.0 mm
R_EFF = float(vdi.R_EFF)          # 32.0 mm
L_BICEP = float(vdi.L_BICEP)      # 90.0 mm
L_FOREARM = float(vdi.L_FOREARM)  # 225.0 mm
D_YOKE = float(vdi.D_YOKE)        # 36.0 mm
Z_TOP = float(vdi.Z_TOP)          # 350.0 mm
R_PILLAR = float(vdi.R_PILLAR)    # 125.0 mm
Z_CALIB = 168.5172                # 350.0 - sqrt(225^2 - 133^2) ved theta = 0.00 deg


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
    pt: tuple[float, float, float] | np.ndarray,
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
    sample_step_mm: float = 1.0,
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
    p_start_3d: tuple[float, float, float] | np.ndarray,
    p_end_3d: tuple[float, float, float] | np.ndarray,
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
    anchor_3d: tuple[float, float, float] | np.ndarray,
    offset_2d: tuple[float, float],
    label: str,
    p_tgt: np.ndarray,
    u_vec: np.ndarray,
    v_vec: np.ndarray,
    bg_color: str = "#0F172A",
    text_color: str = "white",
    border_color: str = "#0284C7",
    fontsize: float = 7.6,
    zorder: int = 40,
) -> None:
    ax_x, ax_y = proj_3d(anchor_3d, p_tgt, u_vec, v_vec)
    bx = ax_x + offset_2d[0]
    by = ax_y + offset_2d[1]
    ax.plot([ax_x, bx], [ax_y, by], color="white", lw=2.4, zorder=zorder - 2)
    ax.plot([ax_x, bx], [ax_y, by], color=bg_color, lw=1.0, zorder=zorder - 1)
    ax.scatter(
        [ax_x],
        [ax_y],
        s=18,
        color=border_color,
        edgecolors="white",
        linewidths=0.8,
        zorder=zorder,
    )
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
        bbox={
            "boxstyle": "round,pad=0.30,rounding_size=0.35",
            "facecolor": "#0F172A",
            "edgecolor": "#0284C7",
            "linewidth": 1.5,
        },
    )
    fig.text(
        0.095,
        0.945,
        title_short,
        fontsize=9.0,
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
    fs_title = 6.4 if len(title) > 46 else 7.0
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
            fontsize=5.9,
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
        fontsize=5.9,
        fontweight="bold",
        color="#065F46",
        ha="center",
        va="center",
        zorder=3,
    )
    ax_info.plot(
        [5.5, 46.5],
        [y_bottom + height - 9.8, y_bottom + height - 9.8],
        color="#A7F3D0",
        lw=0.8,
        zorder=3,
    )
    for i, ln in enumerate(ok_lines):
        ax_info.text(
            5.2,
            y_bottom + height - 13.5 - i * 6.8,
            f"✓ {ln}",
            fontsize=5.4,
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
        fontsize=5.9,
        fontweight="bold",
        color="#991B1B",
        ha="center",
        va="center",
        zorder=3,
    )
    ax_info.plot(
        [53.5, 94.5],
        [y_bottom + height - 9.8, y_bottom + height - 9.8],
        color="#FECACA",
        lw=0.8,
        zorder=3,
    )
    for i, ln in enumerate(bad_lines):
        ax_info.text(
            53.2,
            y_bottom + height - 13.5 - i * 6.8,
            f"✗ {ln}",
            fontsize=5.4,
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
    print(f"  [OK] Genereret Delta IKEA-trin (Rev H): {out_png.name}")
    return out_png


# ==============================================================================
# 3. COTS 3D-MODELBYGGERE (100% REV H KOORDINATER FRA verify_delta_interferences)
# ==============================================================================
def build_cots_vslot_pillar(pillar_idx: int, z_offset: float = 0.0) -> bd.Part:
    pang = pillar_idx * 120.0 + 60.0
    prad = math.radians(pang)
    px, py = R_PILLAR * math.cos(prad), R_PILLAR * math.sin(prad)
    with bd.BuildPart() as bp, bd.Locations((0.0, 0.0, 0.5 * Z_TOP)):
        bd.Box(20.0, 20.0, Z_TOP)
        for sx in (-9.0, 9.0):
            with bd.Locations((sx, 0.0, 0.0)):
                bd.Box(2.2, 6.0, Z_TOP + 2.0, mode=bd.Mode.SUBTRACT)
        for sy in (-9.0, 9.0):
            with bd.Locations((0.0, sy, 0.0)):
                bd.Box(6.0, 2.2, Z_TOP + 2.0, mode=bd.Mode.SUBTRACT)
    return bp.part.moved(bd.Rot(0, 0, pang)).moved(bd.Pos(px, py, z_offset))


def build_cots_corner_bracket(pillar_idx: int, is_top: bool, rad_offset: float = 0.0) -> bd.Part:
    pang = pillar_idx * 120.0 + 60.0
    prad = math.radians(pang)
    r_pos = 81.0 + rad_offset
    px, py = r_pos * math.cos(prad), r_pos * math.sin(prad)
    z_pos = (Z_TOP - 14.0) if is_top else 16.0
    with bd.BuildPart() as bp:
        bd.Box(18.0, 17.0, 18.0)
        with bd.Locations((-3.0, 0.0, -3.0 if is_top else 3.0)):
            bd.Box(14.0, 19.0, 14.0, mode=bd.Mode.SUBTRACT)
    return bp.part.moved(bd.Rot(0, 0, pang)).moved(bd.Pos(px, py, z_pos))


def build_cots_mg996r(arm_idx: int, yt_explode: float = 0.0) -> bd.Part:
    ang = math.radians(arm_idx * 120.0)
    ca, sa = math.cos(ang), math.sin(ang)
    e_r = np.array([ca, sa, 0.0])
    e_t = np.array([-sa, ca, 0.0])
    e_z = np.array([0.0, 0.0, 1.0])
    s_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])

    with bd.BuildPart() as bp:
        # Hovedhus (40.7 x 19.7 x 42.9 mm) langs -Z i lokal servo-ramme
        with bd.Locations((-10.0, 0.0, -21.0)):
            bd.Box(40.7, 19.7, 36.0)
        # Montageører ved z_local = 0 (y_t = +20.0 mm)
        with bd.Locations((-10.0, 0.0, -1.25)):
            bd.Box(54.0, 19.7, 2.5)
        # 25T udgangsaksel mod -y_t (lokal +Z)
        with bd.Locations((0.0, 0.0, 3.0)):
            bd.Cylinder(radius=3.0, height=6.0)

    r_srv = np.column_stack((e_r, e_z, -e_t))
    t_vec = s_i + (20.0 + yt_explode) * e_t
    return vdi._transform_solid_matrix(bp.part, r_srv, t_vec)


def build_cots_625zz(arm_idx: int, yt_center: float = -14.9) -> bd.Part:
    ang_deg = arm_idx * 120.0
    with (
        bd.BuildPart() as bp,
        bd.Locations(bd.Rot(0, 0, ang_deg)),
        bd.Locations(bd.Pos(R_BASE, yt_center, Z_TOP) * bd.Rot(90, 0, 0)),
    ):
        bd.Cylinder(radius=8.0, height=5.0)
        bd.Cylinder(radius=2.5, height=6.0, mode=bd.Mode.SUBTRACT)
    return bp.part


def build_cots_25t_horn(arm_idx: int, yt_center: float = 9.8) -> bd.Part:
    ang_deg = arm_idx * 120.0
    with (
        bd.BuildPart() as bp,
        bd.Locations(bd.Rot(0, 0, ang_deg)),
        bd.Locations(bd.Pos(R_BASE, yt_center, Z_TOP) * bd.Rot(90, 0, 0)),
    ):
        bd.Cylinder(radius=10.0, height=4.0)
        bd.Cylinder(radius=2.0, height=5.0, mode=bd.Mode.SUBTRACT)
    return bp.part


def build_cots_phs3_local(length_shank: float = 16.0) -> bd.Part:
    """PHS3 M3 kugleled i lokal ramme: kuglecentrum ved (0,0,0), skaft langs -Z ned til -length_shank."""
    with bd.BuildPart() as bp:
        with bd.Locations(bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=6.8, height=5.0)
            bd.Cylinder(radius=1.6, height=7.0, mode=bd.Mode.SUBTRACT)
        with bd.Locations((0.0, 0.0, -0.5 * length_shank)):
            bd.Cylinder(radius=3.8, height=length_shank)
    return bp.part


def build_cots_insert_m3() -> bd.Part:
    """M3x5x4 mm messing smelteindsats langs Z."""
    with bd.BuildPart() as bp:
        bd.Cylinder(radius=2.5, height=4.0)
        bd.Cylinder(radius=1.5, height=5.0, mode=bd.Mode.SUBTRACT)
    return bp.part


def build_cots_sg90(z_tcp: float, z_explode: float = 0.0) -> bd.Part:
    z0 = z_tcp - 3.6 - 17.5 + z_explode
    with bd.BuildPart() as bp:
        with bd.Locations((0.0, 5.2, z0 + 11.0)):
            bd.Box(12.2, 22.8, 22.5)
        with bd.Locations((0.0, 5.2, z0 + 16.0)):
            bd.Box(12.2, 32.0, 2.5)
        with bd.Locations((0.0, 0.0, z0 - 2.0)):
            bd.Cylinder(radius=2.4, height=4.0)
        # 2-arms horn langs X
        with bd.Locations((0.0, 0.0, z0 - 3.5)):
            bd.Box(32.0, 5.0, 1.8)
    return bp.part


def build_cots_pcbs_delta(z_explode: float = 0.0) -> list[bd.Part]:
    """4-Zone COTS elektronik i DELTA_10_Control_Box_Base ved world (0, +170, 0)."""
    # Zone 1: ESP32 DevKit V1 ved (-36, 148)
    with bd.BuildPart() as p_esp:
        with bd.Locations((-36.0, 148.0, 11.4 + z_explode)):
            bd.Box(51.5, 28.3, 1.6)
        with bd.Locations((-46.0, 148.0, 14.0 + z_explode)):
            bd.Box(18.0, 16.0, 3.6)
    # Zone 2: PCA9685 16-Ch PWM ved (+32, 148)
    with bd.BuildPart() as p_pca:
        with bd.Locations((32.0, 148.0, 10.6 + z_explode)):
            bd.Box(62.0, 25.0, 1.6)
        with bd.Locations((32.0, 143.0, 15.0 + z_explode)):
            bd.Box(48.0, 8.0, 7.5)
    # Zone 3: W5500 RJ45 Ethernet ved (-36, 190)
    with bd.BuildPart() as p_w55:
        with bd.Locations((-36.0, 190.0, 11.4 + z_explode)):
            bd.Box(50.0, 28.0, 1.6)
        with bd.Locations((-50.0, 190.0, 18.8 + z_explode)):
            bd.Box(21.0, 16.0, 13.5)
    # Zone 4: LM2596S Buck Converter ved (+32, 190)
    with bd.BuildPart() as p_lm:
        with bd.Locations((32.0, 190.0, 9.4 + z_explode)):
            bd.Box(43.0, 21.0, 1.6)
        with bd.Locations((32.0, 190.0, 14.5 + z_explode)):
            bd.Box(12.0, 12.0, 9.0)
        with bd.Locations((42.0, 194.0, 15.0 + z_explode)):
            bd.Box(9.5, 4.5, 9.5)  # Blå multi-turn trimmer
    return [p_esp.part, p_pca.part, p_w55.part, p_lm.part]


# ==============================================================================
# 4. BYG ALLE 8 IKEA-SAMLETRIN (STEP 01 .. STEP 08 — REV H)
# ==============================================================================
def generate_all_delta_ikea_steps() -> None:
    print("Indlæser OpenCASCADE 8.0 B-Rep STEP-emner (Rev H) til de 8 Delta IKEA-samletrin...")
    base_parts = {
        "DELTA_01_Top_Motor_Plate": bd.import_step(str(STEP_DIR / "DELTA_01_Top_Motor_Plate.step")),
        "DELTA_02_Base_Sorting_Tray": bd.import_step(str(STEP_DIR / "DELTA_02_Base_Sorting_Tray.step")),
        "DELTA_03_Frame_Pillar_x3": bd.import_step(str(STEP_DIR / "DELTA_03_Frame_Pillar_x3.step")),
        "DELTA_04_Bicep_Arm_x3": bd.import_step(str(STEP_DIR / "DELTA_04_Bicep_Arm_x3.step")),
        "DELTA_05_Forearm_Rod_x6": bd.import_step(str(STEP_DIR / "DELTA_05_Forearm_Rod_x6.step")),
        "DELTA_06_End_Effector_Platform": bd.import_step(str(STEP_DIR / "DELTA_06_End_Effector_Platform.step")),
        "DELTA_07_Mini_Parallel_Gripper_Body": bd.import_step(str(STEP_DIR / "DELTA_07_Mini_Parallel_Gripper_Body.step")),
        "DELTA_08_Gripper_Fingers_L_R": bd.import_step(str(STEP_DIR / "DELTA_08_Gripper_Fingers_L_R.step")),
        "DELTA_09_Calibration_Jig": bd.import_step(str(STEP_DIR / "DELTA_09_Calibration_Jig.step")),
        "DELTA_10_Control_Box_Base": bd.import_step(str(STEP_DIR / "DELTA_10_Control_Box_Base.step")),
        "DELTA_11_Control_Box_Lid": bd.import_step(str(STEP_DIR / "DELTA_11_Control_Box_Lid.step")),
    }

    posed_home, _thetas_h, elbows_h, wrists_h = vdi.build_posed_delta_assembly(
        base_parts, 0.0, 0.0, 120.0, grip_open_mm=16.0
    )
    posed_cal, _thetas_c, _elbows_c, _wrists_c = vdi.build_posed_delta_assembly(
        base_parts, 0.0, 0.0, Z_CALIB, grip_open_mm=16.0
    )

    pillars_vslot = [build_cots_vslot_pillar(i) for i in range(3)]
    brackets_top = [build_cots_corner_bracket(i, is_top=True) for i in range(3)]
    servos_3 = [build_cots_mg996r(i) for i in range(3)]
    bearings_3 = [build_cots_625zz(i) for i in range(3)]
    phs3_local = build_cots_phs3_local()

    # --------------------------------------------------------------------------
    # TRIN 1: Bundbakke (DELTA_02) + 3x 2020 V-Slot Søjler + 6x Hjørnebeslag & T-Møtrikker
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam1 = (430.0, -520.0, 390.0)
    tgt1 = (0.0, 0.0, 130.0)
    p_t1, u1, v1, _ = compute_camera_basis(cam1, tgt1)

    pillars_exp = [build_cots_vslot_pillar(i, z_offset=38.0) for i in range(3)]
    br_bot_exp = [build_cots_corner_bracket(i, is_top=False, rad_offset=-16.0) for i in range(3)]
    m4_bolts_1 = []
    for i in range(3):
        pang = math.radians(i * 120.0 + 60.0)
        e_rp = np.array([math.cos(pang), math.sin(pang), 0.0])
        m4_bolts_1.append(vdi._make_shcs_along_vec(132.0 * e_rp + np.array([0.0, 0.0, 13.0]), e_rp, 4.0, 10.0, 7.0, 4.0))

    poly_base1 = extract_hlr_polylines(posed_home["DELTA_02_BaseTray"], cam1, tgt1)
    poly_act1 = extract_hlr_polylines(bd.Compound(pillars_exp + br_bot_exp + m4_bolts_1), cam1, tgt1)
    plot_polylines(ax_m, poly_base1, "#1E3A8A", 1.15, zorder=10)
    plot_polylines(ax_m, poly_act1, "#0284C7", 1.35, zorder=20, halo_lw=2.6)

    for i in range(3):
        pang = math.radians(i * 120.0 + 60.0)
        px, py = R_PILLAR * math.cos(pang), R_PILLAR * math.sin(pang)
        draw_explosion_arrow_3d(ax_m, (px, py, 36.0), (px, py, 6.0), p_t1, u1, v1)

    draw_callout_3d(ax_m, (60.0, -70.0, 10.0), (88.0, -8.0), "DELTA_02 Bundbakke\n(3x Ø36 mm sorteringsbakker)", p_t1, u1, v1)
    draw_callout_3d(ax_m, (-125.0, 0.0, 260.0), (54.0, 12.0), "3x 2020 V-Slot (L=350 mm)\n(60°/180°/300°, R=125 mm)", p_t1, u1, v1, bg_color="#0284C7")
    draw_callout_3d(ax_m, (-86.6, -50.0, 25.0), (-58.0, 26.0), "6x 2020 Hjørnebeslag\n+ 13x M4 T-møtrikker + M4x10", p_t1, u1, v1, bg_color="#EA580C")

    ax_m.set_xlim(-225, 235)
    ax_m.set_ylim(-165, 195)
    draw_step_badge(ax_m, 1, "Bundbakke (DELTA_02), 3x 2020 V-Slot Søjler & 6x Hjørnebeslag")

    draw_info_header(ax_i, "DETALJE-LUP: SØJLEPLACERING & T-MØTRIKKER", "Søjler ved 90°, 210°, 330° giver 128 mm fri Pakke 4-korridor!")
    ax_i.add_patch(Rectangle((12, 49), 26, 28, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.3, zorder=3))
    ax_i.add_patch(Rectangle((20, 56), 10, 21, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.2, zorder=4))
    ax_i.add_patch(Rectangle((30, 56), 12, 12, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.2, zorder=5))
    ax_i.text(69, 71, "For-indfør M4 T-møtrikker:\n• Søjle 1 (90°): 5 stk. (+DELTA_10)\n• Søjle 2 & 3: 4 stk. pr. søjle", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
    ax_i.text(69, 54, "Spænd 3x M4x10 i ydre\nC-sokler + 3x hjørnebeslag\n(13x T-møtrikker totalt!)", fontsize=5.7, fontweight="bold", color="#EA580C", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "13x T-Nuts & Plan Bund",
        ["5x T-møtr. i Søjle 1 (90° boks)", "Alle 3 søjler i bund af C-sokkel", "Søjler 90° vinkelret på DELTA_02"],
        "Glemt T-Nut / Skæv Ramme",
        ["Glemt ekstra T-møtr. til DELTA_10", "Søjle ikke skubbet helt i bund", "Overspændt M4 (>2,0 Nm i PLA)"],
    )
    save_step_fig(fig, "ikea_step_01")

    # --------------------------------------------------------------------------
    # TRIN 2: Topplade (DELTA_01) + 3x MG996R/DS3218 + 3x 625ZZ Outside-In Kontralejer
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam2 = (380.0, -450.0, 470.0)
    tgt2 = (0.0, 0.0, Z_TOP + 5.0)
    p_t2, u2, v2, _ = compute_camera_basis(cam2, tgt2)

    servos_exp = [build_cots_mg996r(i, yt_explode=32.0) for i in range(3)]
    brg_exp = [build_cots_625zz(i, yt_center=-42.0) for i in range(3)]

    poly_ctx2 = extract_hlr_polylines(bd.Compound(pillars_vslot + brackets_top), cam2, tgt2)
    poly_top2 = extract_hlr_polylines(posed_home["DELTA_01_TopPlate"], cam2, tgt2)
    poly_act2 = extract_hlr_polylines(bd.Compound(servos_exp + brg_exp), cam2, tgt2)
    plot_polylines(ax_m, poly_ctx2, "#94A3B8", 0.65, zorder=8)
    plot_polylines(ax_m, poly_top2, "#1E3A8A", 1.15, zorder=14)
    plot_polylines(ax_m, poly_act2, "#0284C7", 1.40, zorder=22, halo_lw=2.8)

    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        e_t = np.array([-sa, ca, 0.0])
        s_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])
        draw_explosion_arrow_3d(ax_m, s_i + 48.0 * e_t, s_i + 22.0 * e_t, p_t2, u2, v2)
        draw_explosion_arrow_3d(ax_m, s_i - 39.0 * e_t, s_i - 17.0 * e_t, p_t2, u2, v2)

    draw_callout_3d(ax_m, (0.0, 0.0, Z_TOP + 6.0), (-82.0, 56.0), "DELTA_01 Topplade\n(3x M4x10 + 3x hjørnebeslag)", p_t2, u2, v2)
    draw_callout_3d(ax_m, (R_BASE, 55.0, Z_TOP), (52.0, 32.0), "3x MG996R / DS3218\n(12x M3x12 + 12x M3 møtr.)", p_t2, u2, v2, bg_color="#0284C7")
    draw_callout_3d(ax_m, (R_BASE, -42.0, Z_TOP), (54.0, -34.0), "3x 625ZZ Kontraleje\n(Outside-in efter DELTA_04!)", p_t2, u2, v2, bg_color="#EA580C")

    ax_m.set_xlim(-195, 205)
    ax_m.set_ylim(-125, 130)
    draw_step_badge(ax_m, 2, "Topplade (DELTA_01), 3x Skulderservoer (MG996R) & 3x 625ZZ Kontralejer")

    draw_info_header(ax_i, "DETALJE-LUP: OUTSIDE-IN 625ZZ & 2,60 MM STOPSKULDER", "Servo i +y_t lomme (12x M3x12); 625ZZ skubbes i udefra (-y_t)!")
    ax_i.add_patch(Rectangle((8, 52), 20, 22, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((28, 56), 12, 14, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((40, 52), 8, 22, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.2, zorder=4))
    ax_i.add_patch(Rectangle((56, 55), 11, 16, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.3, zorder=5))
    ax_i.add_patch(FancyArrowPatch((55, 63), (48, 63), arrowstyle="-|>,head_length=5,head_width=3", color="#EA580C", lw=1.8, zorder=6))
    ax_i.text(18, 48, "MG996R\n(+y_t)", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(44, 78.5, "2,60 mm stop", fontsize=5.8, fontweight="bold", color="#1E40AF", ha="center", zorder=5)
    ax_i.text(80, 63, "625ZZ (Ø5x16x5)\npresses i udefra\nmod stopskulder\nEFTER DELTA_04!", fontsize=5.7, fontweight="bold", color="#C2410C", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Aksel Ud mod R_BASE",
        ["Udgangsaksel peger mod sving-slids", "4x M3x12 + M3 møtrik pr. servo", "625ZZ indsættes udefra i Trin 4"],
        "Omvendt Servo / Skævt Leje",
        ["Servo vendt 180° (aksel væk)", "625ZZ presset i før overarm", "Kabel klemt under U-vugge"],
    )
    save_step_fig(fig, "ikea_step_02")

    # --------------------------------------------------------------------------
    # TRIN 3: 6x Parallelstænger (DELTA_05) — 12x M3x5x4 Smelteindsatse & 12x PHS3 (225,0 mm C-C)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam3 = (220.0, -290.0, 192.5)
    tgt3 = (0.0, 0.0, 0.5 * L_FOREARM)
    p_t3, u3, v3, _ = compute_camera_basis(cam3, tgt3)

    rod_raw = base_parts["DELTA_05_Forearm_Rod_x6"]
    ins_raw = build_cots_insert_m3()

    # Vis 3 parallelstænger i par-opstilling (venstre = færdig 225 mm, midt = eksploderet, højre = færdig)
    rod_l = rod_raw.moved(bd.Pos(-44.0, 0.0, 0.0))
    phs_l_top = phs3_local.moved(bd.Pos(-44.0, 0.0, L_FOREARM))
    phs_l_bot = phs3_local.moved(bd.Rot(180, 0, 0)).moved(bd.Pos(-44.0, 0.0, 0.0))

    rod_mid = rod_raw.moved(bd.Pos(0.0, 0.0, 0.0))
    ins_top_exp = ins_raw.moved(bd.Pos(0.0, 0.0, L_FOREARM - 2.0))
    ins_bot_exp = ins_raw.moved(bd.Pos(0.0, 0.0, 2.0))
    phs_mid_top = phs3_local.moved(bd.Pos(0.0, 0.0, L_FOREARM + 28.0))
    phs_mid_bot = phs3_local.moved(bd.Rot(180, 0, 0)).moved(bd.Pos(0.0, 0.0, -28.0))

    rod_r = rod_raw.moved(bd.Pos(44.0, 0.0, 0.0))
    phs_r_top = phs3_local.moved(bd.Pos(44.0, 0.0, L_FOREARM))
    phs_r_bot = phs3_local.moved(bd.Rot(180, 0, 0)).moved(bd.Pos(44.0, 0.0, 0.0))

    poly_ctx3 = extract_hlr_polylines(bd.Compound([rod_l, phs_l_top, phs_l_bot, rod_r, phs_r_top, phs_r_bot]), cam3, tgt3)
    poly_act3 = extract_hlr_polylines(bd.Compound([rod_mid, ins_top_exp, ins_bot_exp, phs_mid_top, phs_mid_bot]), cam3, tgt3)
    plot_polylines(ax_m, poly_ctx3, "#64748B", 0.90, zorder=10)
    plot_polylines(ax_m, poly_act3, "#0284C7", 1.45, zorder=20, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (0.0, 0.0, L_FOREARM + 18.0), (0.0, 0.0, L_FOREARM - 14.0), p_t3, u3, v3)
    draw_explosion_arrow_3d(ax_m, (0.0, 0.0, -18.0), (0.0, 0.0, 14.0), p_t3, u3, v3)

    draw_callout_3d(ax_m, (0.0, 0.0, 0.5 * L_FOREARM), (96.0, 6.0), "6x DELTA_05 Stang\n(193,0 mm, Ø4,0x5,0 sæde)", p_t3, u3, v3)
    draw_callout_3d(ax_m, (0.0, 0.0, L_FOREARM - 2.0), (-96.0, 10.0), "12x M3x5x4 Smelteindsats\n(220–240 °C loddekolbe!)", p_t3, u3, v3, bg_color="#EA580C")
    draw_callout_3d(ax_m, (0.0, 0.0, L_FOREARM + 28.0), (96.0, 4.0), "12x POS3 M3 Kugleled (han)\n+ M3 kontramøtrik", p_t3, u3, v3, bg_color="#0284C7")
    draw_callout_3d(ax_m, (-44.0, 0.0, 0.5 * L_FOREARM), (-74.0, -28.0), "L_FOREARM = 225,0 mm C-C!\n(±0,2 mm på ALLE 6 stænger)", p_t3, u3, v3, bg_color="#047857")

    ax_m.set_xlim(-185, 195)
    ax_m.set_ylim(-160, 170)
    draw_step_badge(ax_m, 3, "6x Parallelstænger (DELTA_05): 12x M3x5x4 Smelteindsatse & 12x POS3 (225,0 mm)")

    draw_info_header(ax_i, "DETALJE-LUP: EKSAKT 225,0 MM C-C & SMELTEINDSATS", "Alle 6 stænger SKAL have identisk 225,0 mm kuglecenter-afstand!")
    ax_i.add_patch(Circle((18, 64), 6.5, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.3, zorder=4))
    ax_i.add_patch(Circle((18, 64), 2.5, facecolor="white", edgecolor="#0F172A", lw=1.0, zorder=5))
    ax_i.add_patch(Rectangle((24.5, 61.5), 51.0, 5.0, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Circle((82, 64), 6.5, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.3, zorder=4))
    ax_i.add_patch(Circle((82, 64), 2.5, facecolor="white", edgecolor="#0F172A", lw=1.0, zorder=5))
    ax_i.annotate("", xy=(18, 76), xytext=(82, 76), arrowprops={"arrowstyle": "<->", "color": "#047857", "lw": 1.6})
    ax_i.text(50, 79.5, "EKSAKT 225,0 mm C-C (±0,2 mm)", fontsize=6.4, fontweight="bold", color="#047857", ha="center", zorder=5)
    ax_i.text(50, 53.5, "M3x5x4 messing smelteindsats (220–240 °C) i begge ender\n+ POS3 M3 (han) låses med M3 kontramøtrik, øjer PARALLELLE!", fontsize=5.5, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "225,0 mm & Parallelle Øjer",
        ["Indsats plan m. endeflade (240°C)", "Alle 6 stænger = 225,0 mm C-C", "Øjer 0° parallelle + kontramøtrik"],
        "Skæv Længde / Skæv Indsats",
        ["Længdeforskel >0,5 mm (vipper TCP)", "Smelteindsats skævt el. >280 °C", "Glemte M3 kontramøtrik (løsner)"],
    )
    save_step_fig(fig, "ikea_step_03")

    # --------------------------------------------------------------------------
    # TRIN 4: 3x Overarme (DELTA_04 PETG) + 25T Servohorn (12x M2x6) & M3 Centerbolt
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam4 = (330.0, -400.0, 410.0)
    tgt4 = (25.0, 0.0, Z_TOP - 8.0)
    p_t4, u4, v4, _ = compute_camera_basis(cam4, tgt4)

    # Fokus på Arm 1 (0 deg) eksploderet + Arm 2 & 3 monteret i 0.00 deg pose
    biceps_ctx = [posed_cal["Bicep_2"], posed_cal["Bicep_3"]]
    horn_1_exp = build_cots_25t_horn(0, yt_center=14.0)
    bicep_1_exp = posed_cal["Bicep_1"].moved(bd.Pos(22.0, -18.0, 0.0))
    brg_1_exp = build_cots_625zz(0, yt_center=-46.0)
    center_bolt_exp = vdi._make_shcs_along_vec(
        np.array([R_BASE, -62.0, Z_TOP]), np.array([0.0, -1.0, 0.0]), 3.0, 12.0, 5.5, 3.0
    )

    poly_ctx4 = extract_hlr_polylines(
        bd.Compound([posed_home["DELTA_01_TopPlate"]] + pillars_vslot + servos_3 + bearings_3[1:] + biceps_ctx),
        cam4,
        tgt4,
    )
    poly_act4 = extract_hlr_polylines(
        bd.Compound([bicep_1_exp, horn_1_exp, brg_1_exp, center_bolt_exp]), cam4, tgt4
    )
    plot_polylines(ax_m, poly_ctx4, "#64748B", 0.72, zorder=10)
    plot_polylines(ax_m, poly_act4, "#0284C7", 1.45, zorder=22, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (R_BASE + 16.0, -18.0, Z_TOP), (R_BASE, 0.0, Z_TOP), p_t4, u4, v4)
    draw_explosion_arrow_3d(ax_m, (R_BASE, -58.0, Z_TOP), (R_BASE, -16.0, Z_TOP), p_t4, u4, v4)

    draw_callout_3d(ax_m, (R_BASE + 75.0, -18.0, Z_TOP + 6.0), (32.0, 26.0), "3x DELTA_04 Overarm (PETG!)\nL_BICEP = 90,0 mm", p_t4, u4, v4)
    draw_callout_3d(ax_m, (R_BASE, 14.0, Z_TOP + 12.0), (-36.0, 34.0), "3x 25T Futaba-horn\n(12x M2x6 i +Y lomme)", p_t4, u4, v4, bg_color="#0284C7")
    draw_callout_3d(ax_m, (R_BASE, -56.0, Z_TOP), (-16.0, -34.0), "625ZZ + M3 Centerbolt\ngennem Ø2,6 mm unbrakohul!", p_t4, u4, v4, bg_color="#EA580C")

    ax_m.set_xlim(-175, 195)
    ax_m.set_ylim(-115, 125)
    draw_step_badge(ax_m, 4, "3x Overarme (DELTA_04 PETG), 25T Horn (12x M2x6) & 625ZZ Kontratap")

    draw_info_header(ax_i, "DETALJE-LUP: DOBBELTLEJRET SKULDER & Ø2,6 MM HUL", "Montér horn på DELTA_04 FØRST — spænd centerbolt i Trin 8!")
    ax_i.add_patch(Rectangle((10, 52), 16, 22, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((26, 56), 6, 14, facecolor="#FDE68A", edgecolor="#B45309", lw=1.1, zorder=4))
    ax_i.add_patch(Rectangle((32, 53), 26, 20, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.3, zorder=3))
    ax_i.add_patch(Rectangle((58, 59), 12, 8, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.2, zorder=4))
    ax_i.add_patch(Rectangle((61, 55), 8, 16, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.2, zorder=5))
    ax_i.plot([30, 86], [63, 63], color="#EA580C", linestyle="--", lw=1.4, zorder=6)
    ax_i.text(18, 48, "MG996R", fontsize=5.6, fontweight="bold", color="#0F172A", ha="center", zorder=5)
    ax_i.text(45, 78, "DELTA_04 (PETG)", fontsize=5.8, fontweight="bold", color="#1E40AF", ha="center", zorder=5)
    ax_i.text(80, 53, "2,5 mm unbrako\ngennem Ø2,6 hul\ntil M3 centerbolt!", fontsize=5.4, fontweight="bold", color="#C2410C", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "PETG & Løs Centerbolt",
        ["DELTA_04 printet i PETG (SF=7,0/3,3)", "4x M2x6 spændt i 25T horn-lomme", "Vent m. M3 centerbolt til Trin 8!"],
        "Spændt Før 1500 µs",
        ["Horn låst vilkårligt før 0,00°", "DELTA_04 i PLA kryber v. 55 °C", "Glemt 625ZZ på Ø4,90 mm tap"],
    )
    save_step_fig(fig, "ikea_step_04")

    # --------------------------------------------------------------------------
    # TRIN 5: End-Effector (DELTA_06) + 6x Parallelstænger i 8,0 mm Clevis-Gafler (12x M3x16 + Nyloc)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam5 = (360.0, -450.0, 290.0)
    tgt5 = (0.0, 0.0, 145.0)
    p_t5, u5, v5, _ = compute_camera_basis(cam5, tgt5)

    rods_6 = [posed_home[f"Rod_{k}"] for k in range(1, 7)]
    # Vis 12x PHS3 kugleled i home-pose + eksploderet DELTA_06 nedad
    phs_all = []
    for i in range(3):
        ang = math.radians(i * 120.0)
        e_t = np.array([-math.sin(ang), math.cos(ang), 0.0])
        for sgn in (-1.0, 1.0):
            p_top = elbows_h[i] + e_t * (0.5 * D_YOKE * sgn)
            p_bot = wrists_h[i] + e_t * (0.5 * D_YOKE * sgn)
            u_rod = (p_top - p_bot) / np.linalg.norm(p_top - p_bot)
            x_up = np.cross(e_t, u_rod)
            x_up /= np.linalg.norm(x_up)
            y_up = np.cross(u_rod, x_up)
            r_up = np.column_stack((x_up, y_up, u_rod))
            phs_all.append(vdi._transform_solid_matrix(phs3_local, r_up, p_top))

            u_neg = -u_rod
            x_lo = np.cross(e_t, u_neg)
            x_lo /= np.linalg.norm(x_lo)
            y_lo = np.cross(u_neg, x_lo)
            r_lo = np.column_stack((x_lo, y_lo, u_neg))
            phs_all.append(vdi._transform_solid_matrix(phs3_local, r_lo, p_bot))

    eff_exp = posed_home["DELTA_06_Effector"].moved(bd.Pos(0.0, 0.0, -28.0))
    ctx_5 = [
        posed_home["DELTA_01_TopPlate"],
        posed_home["DELTA_02_BaseTray"],
        posed_home["Bicep_1"],
        posed_home["Bicep_2"],
        posed_home["Bicep_3"],
    ] + pillars_vslot + servos_3

    poly_ctx5 = extract_hlr_polylines(bd.Compound(ctx_5), cam5, tgt5)
    poly_act5 = extract_hlr_polylines(bd.Compound(rods_6 + phs_all + [eff_exp]), cam5, tgt5)
    plot_polylines(ax_m, poly_ctx5, "#94A3B8", 0.62, zorder=10)
    plot_polylines(ax_m, poly_act5, "#0284C7", 1.35, zorder=22, halo_lw=2.6)

    draw_explosion_arrow_3d(ax_m, (0.0, 0.0, 96.0), (0.0, 0.0, 120.0), p_t5, u5, v5)
    draw_explosion_arrow_3d(ax_m, elbows_h[0] + np.array([0.0, 28.0, 0.0]), elbows_h[0] + np.array([0.0, 18.0, 0.0]), p_t5, u5, v5)

    draw_callout_3d(ax_m, (0.0, 0.0, 88.0), (-72.0, -34.0), "DELTA_06 End-Effector\n(R_EFF = 32,0 mm, 6 gafler)", p_t5, u5, v5)
    draw_callout_3d(ax_m, elbows_h[0] + np.array([0.0, 18.0, 0.0]), (48.0, 22.0), "6x Øvre Albue-Gafler\n(6x M3x16 + DIN 985 Nyloc)", p_t5, u5, v5, bg_color="#EA580C")
    draw_callout_3d(ax_m, wrists_h[0] + np.array([0.0, -18.0, 0.0]), (66.0, -24.0), "6x Nedre Håndleds-Gafler\n(6x M3x16 + DIN 985 Nyloc)", p_t5, u5, v5, bg_color="#0284C7")

    ax_m.set_xlim(-210, 220)
    ax_m.set_ylim(-155, 165)
    draw_step_badge(ax_m, 5, "End-Effector (DELTA_06) & 6x Parallelstænger i Clevis-Gafler (12x M3x16)")

    draw_info_header(ax_i, "DETALJE-LUP: 8,0 MM CLEVIS-GAFFEL & NYLOC-SPÆNDING", "Spænd M3x16 + Nyloc til 0 mm slør — men kuglen SKAL dreje frit!")
    ax_i.add_patch(Rectangle((14, 52), 8, 24, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((40, 52), 8, 24, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((24, 56), 14, 16, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.3, zorder=4))
    ax_i.plot([8, 56], [64, 64], color="#0F172A", lw=2.4, zorder=5)
    ax_i.add_patch(Rectangle((52, 60), 6, 8, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.1, zorder=6))
    ax_i.text(31, 79.5, "8,0 mm gaffel / 6,0 mm POS3", fontsize=5.8, fontweight="bold", color="#1E40AF", ha="center", zorder=5)
    ax_i.text(78, 64, "M3x16 + Nyloc:\nSpænd let mod\nkuglens inderring\n(klem IKKE gaflen!)", fontsize=5.6, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Fri Kuglerotation & Nyloc",
        ["12x M3x16 + DIN 985 M3 Nyloc", "Parallelogram D_YOKE = 36,0 mm", "DELTA_06 forbliver 100% vandret"],
        "Klemt Gaffel / Alm. Møtrik",
        ["Gaffel spændt skævt sammen", "Alm. M3 møtrik ryster løs i drift", "Stænger krydset i parallelogram"],
    )
    save_step_fig(fig, "ikea_step_05")

    # --------------------------------------------------------------------------
    # TRIN 6: Parallelgriber (DELTA_07 + 2x DELTA_08 + SG90 + Scotch-Yoke) under DELTA_06
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam6 = (150.0, -185.0, 195.0)
    tgt6 = (0.0, 0.0, 96.0)
    p_t6, u6, v6, _ = compute_camera_basis(cam6, tgt6)

    eff_6 = posed_home["DELTA_06_Effector"]
    grip_body_exp = posed_home["DELTA_07_GripBody"].moved(bd.Pos(0.0, 0.0, -18.0))
    sg90_exp = build_cots_sg90(120.0, z_explode=-30.0)
    finger_l_exp = posed_home["DELTA_08_Finger_L"].moved(bd.Pos(-14.0, 0.0, -40.0))
    finger_r_exp = posed_home["DELTA_08_Finger_R"].moved(bd.Pos(14.0, 0.0, -40.0))

    poly_ctx6 = extract_hlr_polylines(eff_6, cam6, tgt6)
    poly_act6 = extract_hlr_polylines(bd.Compound([grip_body_exp, sg90_exp, finger_l_exp, finger_r_exp]), cam6, tgt6)
    plot_polylines(ax_m, poly_ctx6, "#64748B", 0.90, zorder=10)
    plot_polylines(ax_m, poly_act6, "#0284C7", 1.45, zorder=22, halo_lw=2.8)

    draw_explosion_arrow_3d(ax_m, (0.0, 0.0, 96.0), (0.0, 0.0, 114.0), p_t6, u6, v6)
    draw_explosion_arrow_3d(ax_m, (-28.0, 0.0, 56.0), (-16.0, 0.0, 74.0), p_t6, u6, v6)
    draw_explosion_arrow_3d(ax_m, (28.0, 0.0, 56.0), (16.0, 0.0, 74.0), p_t6, u6, v6)

    draw_callout_3d(ax_m, (0.0, 26.0, 122.0), (-42.0, 18.0), "DELTA_06 End-Effector\n(4x M3x10 oppefra ved ±16, ±9)", p_t6, u6, v6)
    draw_callout_3d(ax_m, (22.0, 0.0, 96.0), (46.0, 14.0), "DELTA_07 Griberhus\n(Ægte T-not bundskinner)", p_t6, u6, v6, bg_color="#0284C7")
    draw_callout_3d(ax_m, (0.0, 14.0, 78.0), (48.0, -8.0), "SG90 / MG90S + 2-arms horn\n(2x M2x6 + 2x M2x8 Scotch-Yoke)", p_t6, u6, v6, bg_color="#EA580C")
    draw_callout_3d(ax_m, (-32.0, 0.0, 56.0), (-36.0, -22.0), "2x DELTA_08 Fingre (V/H)\n(Tænder vender INDAD!)", p_t6, u6, v6)

    ax_m.set_xlim(-115, 125)
    ax_m.set_ylim(-82, 68)
    draw_step_badge(ax_m, 6, "Parallelgriber (DELTA_07 + 2x DELTA_08 + SG90 Scotch-Yoke) under DELTA_06")

    draw_info_header(ax_i, "DETALJE-LUP: T-NOT SLÆDE & SCOTCH-YOKE KULISSE", "SG90 2-arms horn driver begge kæber synkront med 2x M2x8 stifter!")
    # T-not tværsnit + Scotch-Yoke skitse
    ax_i.add_patch(Rectangle((12, 66), 34, 10, facecolor="#DBEAFE", edgecolor="#1E40AF", lw=1.2, zorder=3))
    ax_i.add_patch(Rectangle((19, 60), 20, 6, facecolor="#93C5FD", edgecolor="#1E40AF", lw=1.1, zorder=4))
    ax_i.add_patch(Rectangle((23, 50), 12, 10, facecolor="#FED7AA", edgecolor="#EA580C", lw=1.2, zorder=4))
    ax_i.text(29, 78.5, "T-not (0,30 mm fri)", fontsize=5.8, fontweight="bold", color="#1E40AF", ha="center", zorder=5)
    ax_i.text(72, 68, "1. Skub 2x DELTA_08 ind\n    fra enderne i T-noten.", fontsize=5.7, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=5)
    ax_i.text(72, 54, "2. Indsæt 2x M2x8 stifter\n    i SG90-horn -> kulisse\n    (Z_TCP_OFF = 38,0 mm!)", fontsize=5.6, fontweight="bold", color="#EA580C", ha="center", va="center", zorder=5)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "Tænder Indad & Let Glid",
        ["Begge DELTA_08 tænder peger INDAD", "Fingre glider let i T-not (0,3 mm)", "SG90 nulstillet til 90° før horn"],
        "Omvendt Finger / Binder",
        ["En finger vendt 180° (tænder ud)", "Elefantfod i T-not -> bremser SG90", "M2x8 skruet for dybt (låser slids)"],
    )
    save_step_fig(fig, "ikea_step_06")

    # --------------------------------------------------------------------------
    # TRIN 7: 4-Zone Styreboks (DELTA_10 PETG + DELTA_11 Låg) bag Søjle 1 — LM2596S 5,00 V!
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam7 = (260.0, -180.0, 240.0)
    tgt7 = (0.0, 165.0, 26.0)
    p_t7, u7, v7, _ = compute_camera_basis(cam7, tgt7)

    pcbs_exp = build_cots_pcbs_delta(z_explode=26.0)
    lid_exp = posed_home["DELTA_11_ControlBoxLid"].moved(bd.Pos(0.0, 0.0, 38.0))
    box_base = posed_home["DELTA_10_ControlBoxBase"]

    poly_ctx7 = extract_hlr_polylines(bd.Compound([posed_home["DELTA_02_BaseTray"], pillars_vslot[0]]), cam7, tgt7)
    poly_box7 = extract_hlr_polylines(box_base, cam7, tgt7)
    poly_pcbs7 = extract_hlr_polylines(bd.Compound(pcbs_exp), cam7, tgt7)
    poly_lid7 = extract_hlr_polylines(lid_exp, cam7, tgt7)
    plot_polylines(ax_m, poly_ctx7, "#94A3B8", 0.65, zorder=8)
    plot_polylines(ax_m, poly_box7, "#334155", 1.10, zorder=12)
    plot_polylines(ax_m, poly_pcbs7, "#0284C7", 1.38, zorder=20, halo_lw=2.6)
    plot_polylines(ax_m, poly_lid7, "#0F172A", 1.35, zorder=26, halo_lw=2.6)

    for zx, zy in [(-36.0, 148.0), (32.0, 148.0), (-36.0, 190.0), (32.0, 190.0)]:
        draw_explosion_arrow_3d(ax_m, (zx, zy, 34.0), (zx, zy, 12.0), p_t7, u7, v7)
    draw_explosion_arrow_3d(ax_m, (-65.0, 170.0, 72.0), (-65.0, 170.0, 38.0), p_t7, u7, v7)
    draw_explosion_arrow_3d(ax_m, (65.0, 170.0, 72.0), (65.0, 170.0, 38.0), p_t7, u7, v7)

    draw_callout_3d(ax_m, (-36.0, 148.0, 38.0), (-58.0, -14.0), "Zone 1: ESP32 DevKit V1\n(USB-C + GPIO 26 NC-nødstop)", p_t7, u7, v7, bg_color="#0284C7")
    draw_callout_3d(ax_m, (32.0, 148.0, 38.0), (48.0, -28.0), "Zone 2: PCA9685 (I2C 0x40)\n(4x servo-kanaler 0..3)", p_t7, u7, v7, bg_color="#0284C7")
    draw_callout_3d(ax_m, (-36.0, 190.0, 40.0), (-62.0, 26.0), "Zone 3: W5500 RJ45 LAN\n(Hardware VSPI 100 Mbps)", p_t7, u7, v7, bg_color="#0284C7")
    draw_callout_3d(ax_m, (32.0, 190.0, 40.0), (58.0, 12.0), "Zone 4: LM2596S Buck\n(INDSTIL 5,00 V FØRST!)", p_t7, u7, v7, bg_color="#DC2626")
    draw_callout_3d(ax_m, (0.0, 170.0, 76.0), (14.0, 24.0), "DELTA_11 Låg (4x M3x10)\n+ 1x M4x10 i Søjle 1", p_t7, u7, v7)

    ax_m.set_xlim(-165, 165)
    ax_m.set_ylim(-68, 108)
    draw_step_badge(ax_m, 7, "4-Zone Styreboks (DELTA_10 PETG + DELTA_11) bag Søjle 1 & 5,00 V Kalibrering")

    draw_info_header(ax_i, "KRITISK TRIN 7A: INDSTIL LM2596S TIL EKSAKT 5,00 V DC!", "Fabriksnye LM2596S står ofte til 12–20 V -> brænder ESP32 af!")
    ax_i.add_patch(
        FancyBboxPatch(
            (8, 50), 84, 32,
            boxstyle="round,pad=0.3,rounding_size=2.0",
            facecolor="#FEF2F2", edgecolor="#DC2626", lw=1.4, zorder=3,
        )
    )
    ax_i.text(50, 74, "1. Montér KUN LM2596S i Zone 4 (uden ESP32/PCA/W5500!).", fontsize=6.1, fontweight="bold", color="#991B1B", ha="center", zorder=4)
    ax_i.text(50, 65, "2. Tilslut 12–24 V DC SELV og mål OUT+/OUT- med multimeter.", fontsize=6.1, fontweight="bold", color="#0F172A", ha="center", zorder=4)
    ax_i.text(50, 56, "3. Drej trimmer til 5,00 V DC (±0,05 V) -> sluk strøm!", fontsize=6.3, fontweight="bold", color="#047857", ha="center", zorder=4)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "5,00 V + PETG + NC-Stop",
        ["LM2596S målt til 5,00 V før ESP32", "DELTA_10 printet i PETG (10x M3x6)", "GPIO 26 NC-nødstop sluttet til GND"],
        "Ukalibreret LM2596S",
        ["ESP32 tilsluttet før 5,00 V tjek", "Servo V+ trukket fra ESP32 5V-pin", "DELTA_11 lukket før FAT-test"],
    )
    save_step_fig(fig, "ikea_step_07")

    # --------------------------------------------------------------------------
    # TRIN 8: 0,00° Nulpunktskalibrering med DELTA_09 Calibration Jig (1500 us -> Z_eff=168,52 mm)
    # --------------------------------------------------------------------------
    fig, ax_m, ax_i = create_ikea_figure()
    cam8 = (350.0, -440.0, 470.0)
    tgt8 = (0.0, 0.0, Z_TOP - 15.0)
    p_t8, u8, v8, _ = compute_camera_basis(cam8, tgt8)

    cal_jig_exp = base_parts["DELTA_09_Calibration_Jig"].moved(bd.Pos(0.0, 0.0, Z_TOP + 34.0))
    biceps_cal = [posed_cal["Bicep_1"], posed_cal["Bicep_2"], posed_cal["Bicep_3"]]
    rods_cal = [posed_cal[f"Rod_{k}"] for k in range(1, 7)]

    ctx_8 = [
        posed_cal["DELTA_01_TopPlate"],
        posed_cal["DELTA_06_Effector"],
    ] + pillars_vslot + servos_3 + bearings_3 + rods_cal

    poly_ctx8 = extract_hlr_polylines(bd.Compound(ctx_8), cam8, tgt8)
    poly_bic8 = extract_hlr_polylines(bd.Compound(biceps_cal), cam8, tgt8)
    poly_jig8 = extract_hlr_polylines(cal_jig_exp, cam8, tgt8)
    plot_polylines(ax_m, poly_ctx8, "#94A3B8", 0.62, zorder=8)
    plot_polylines(ax_m, poly_bic8, "#1E3A8A", 1.25, zorder=15)
    plot_polylines(ax_m, poly_jig8, "#EA580C", 1.50, zorder=24, halo_lw=3.0)

    draw_explosion_arrow_3d(ax_m, (0.0, 0.0, Z_TOP + 32.0), (0.0, 0.0, Z_TOP + 5.0), p_t8, u8, v8)
    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        e_t = np.array([-sa, ca, 0.0])
        s_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])
        draw_explosion_arrow_3d(ax_m, s_i - 40.0 * e_t, s_i - 15.0 * e_t, p_t8, u8, v8, color="#0284C7")

    draw_callout_3d(ax_m, (0.0, 0.0, Z_TOP + 46.0), (-68.0, 34.0), "DELTA_09 Calibration Jig\n(Ø6,8 mm stifter ved R=101 mm)", p_t8, u8, v8, bg_color="#EA580C")
    draw_callout_3d(ax_m, (R_BASE + 55.0, 0.0, Z_TOP), (56.0, 12.0), "Alle 3 Overarme = 0,00°\n(1500 µs -> Z_eff = 168,52 mm!)", p_t8, u8, v8, bg_color="#047857")
    draw_callout_3d(ax_m, (R_BASE, -36.0, Z_TOP), (54.0, -40.0), "Spænd 3x M3 Centerbolte\ngennem Ø2,6 mm unbrakohul!", p_t8, u8, v8, bg_color="#0284C7")

    ax_m.set_xlim(-210, 215)
    ax_m.set_ylim(-145, 130)
    draw_step_badge(ax_m, 8, "0,00° Nulpunktskalibrering (DELTA_09 Jig, 1500 µs) & 3x M3 Centerbolte")

    draw_info_header(ax_i, "DETALJE-LUP: KINEMATISK 0,00° NULPUNKT (1500 µs)", "Fjern ALTID DELTA_09 jiggen FØR robotbevægelse eller demo!")
    ax_i.add_patch(FancyBboxPatch((8, 50), 84, 32, boxstyle="round,pad=0.3,rounding_size=2.0", facecolor="#ECFDF5", edgecolor="#047857", lw=1.3, zorder=3))
    ax_i.text(50, 74, "1. Tænd ESP32 -> STATE_CALIB_ZERO_JIG (1500 µs = 0,00°).", fontsize=6.0, fontweight="bold", color="#065F46", ha="center", zorder=4)
    ax_i.text(50, 65, "2. Sæt DELTA_09 i toppladen -> læg alle 3 biceps på R=101 mm.", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", zorder=4)
    ax_i.text(50, 56, "3. Spænd 3x M3 centerbolte -> FJERN JIG -> Z_eff = 168,52 mm!", fontsize=6.0, fontweight="bold", color="#EA580C", ha="center", zorder=4)

    draw_ok_not_ok_box(
        ax_i, 4.0, 38.0,
        "1500 µs & Fjernet Jig",
        ["Alle 3 servoer i 1500 µs før spænd", "DELTA_06 ligger i Z_eff=168,52 mm", "DELTA_09 fjernet før første bevæg."],
        "Jig Efterladt / Forkert 0°",
        ["Kører bevægelse med DELTA_09 på!", "Spændt uden strøm på servoer", "Uens armvinkler -> skæv TCP"],
    )
    save_step_fig(fig, "ikea_step_08")


if __name__ == "__main__":
    generate_all_delta_ikea_steps()
