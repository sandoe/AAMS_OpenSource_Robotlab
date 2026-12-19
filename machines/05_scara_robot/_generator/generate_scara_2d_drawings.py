#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 5: 4-Akset SCARA Robot (RRPR, Rev A)
100% Ren OpenCASCADE B-Rep Vektor-CAD ISO A3 Tegningsgenerator
==============================================================================
Genererer 12 ISO A3 landskabs-tekniske tegninger (vektor-SVG, AutoCAD DXF og
vektor-PDF via Typst) + samlet 12-siders PDF:
  - AAMS-SCR-ASM-00  : Samling & RRPR Kinematik-oversigt (Ark 1/12)
  - AAMS-SCR-UNIT-01 .. AAMS-SCR-UNIT-11 : Alle 11 3D-printbare dele (Ark 2..12/12)
  - AAMS_SCARA_Robot_Tegningssaet_Komplet.pdf (12 sider, ISO A3)
"""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import build123d as bd

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
PDF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_pdf"
SVG_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "svg"
DXF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "dxf"

TOTAL_SHEETS = 12
DESIGN_DATE = date(2026, 11, 30)

ISO_5455_SCALES: list[tuple[float, str]] = [
    (0.1, "1:10"),
    (0.2, "1:5"),
    (0.25, "1:4"),
    (0.4, "1:2,5"),
    (0.5, "1:2"),
    (1.0, "1:1"),
    (2.0, "2:1"),
]

NARROW_DIM_SPAN_MM = 18.0


def fmt_dk(val: float, dec: int = 1) -> str:
    return f"{val:.{dec}f}".replace(".", ",")


@dataclass
class SheetSpec:
    sheet_num: int
    code: str
    filename_stem: str
    title: str
    sub_title: str
    step_name: str | None
    material: str
    is_assembly: bool = False
    extra_top_dims: list[tuple[float, float, float, float, float, str]] = field(default_factory=list)
    extra_front_dims: list[tuple[float, float, float, float, float, str]] = field(default_factory=list)
    cad_notes: list[str] = field(default_factory=list)


SHEETS: list[SheetSpec] = [
    SheetSpec(
        sheet_num=1,
        code="AAMS-SCR-ASM-00",
        filename_stem="AAMS-SCR-ASM-00_Kinematik_og_Samling",
        title="AAMS PAKKE 5: 4-AKSET SCARA ROBOT (RRPR)",
        sub_title="Komplet Samling, Arbejdsrum & Kinematik (L1=150, L2=130, Z=160 mm)",
        step_name=None,
        material="PETG / PLA / 2020 V-Slot Alu / T8x8 / 608ZZ (kun T8-top)",
        is_assembly=True,
        cad_notes=[
            "AAMS PAKKE 5 — 4-AKSET SCARA ROBOT (RRPR, REV A) — KINEMATIK & SAMLING:",
            "1. Akser: J1 Skulder (±90°, MG996R direkte-drev), J2 Albue (−135..+30°, albue-højre, MG996R direkte-drev), J3 Z-Akse (160 mm, NEMA17 + T8x8), J4 Håndled (±90°, SG90 direkte-drev)",
            "2. Rækkevidde: R_min = 108.7 mm, R_max = 280 mm (L1 = 150,0 mm + L2 = 130,0 mm); Z_TCP = 15..175 mm (rydder Conveyor Rev K2 Z=136)",
            "3. Søjle & Føring: 300 mm 2020 V-Slot (X=0, Y=0) + 300 mm T8x8 føringsskrue (X=+32 mm) + J1 pivot (X=+62 mm)",
            "4. Værktøjsflange: Universal 32×18 mm (4× M3) på SCARA_06 — 100% kompatibel med Delta Robot (Pakke 3) værktøjer",
            "5. Styring: ESP32 + TMC2209 (StallGuard4 Z-homing) + PCA9685 + valgfri W5500 SPI (Modbus TCP 502) + opt. PC817 24 V PLC-interface",
        ],
    ),
    SheetSpec(
        sheet_num=2,
        code="AAMS-SCR-UNIT-01",
        filename_stem="AAMS-SCR-UNIT-01_Base_Pedestal",
        title="SCARA_01: BASE PEDESTAL (BUNDPLADE)",
        sub_title="2020 Søjlefod, NEMA 17 Motorlomme & Bagbeslag til SCARA_09",
        step_name="SCARA_01_Base_Pedestal",
        material="PETG (30% Gyroid, 4 vægge, 0% support)",
        extra_top_dims=[
            (0.0, 0.0, 32.0, 0.0, 22.0, "32,0 mm (T8)"),
        ],
        cad_notes=[
            "SCARA_01 — BASE PEDESTAL (REV A):",
            "1. 2020 V-Slot gennemgående sokkel (20,4×20,4 mm) i (X=0, Y=0) med 4× M5 sidemonterede spændebolte (Z=20 & Z=36 mm)",
            "2. Integreret NEMA 17 motorlomme nedefra i (X=+32, Y=0): 42,4×42,4×40 mm, 31×31 mm M3 mønster, Ø23,0 mm styreboring",
            "3. Bundflange 156×130 mm med 4× Ø5,5 mm hjørnehuller til bordmontering + bagbeslag i X=-68 mm (Y=±28 mm) til SCARA_09",
        ],
    ),
    SheetSpec(
        sheet_num=3,
        code="AAMS-SCR-UNIT-02",
        filename_stem="AAMS-SCR-UNIT-02_Column_Top_Cap",
        title="SCARA_02: COLUMN TOP CAP (SØJLETOP)",
        sub_title="2020 Endekappe & Øvre 608ZZ Lejesæde for T8x8 Føringsskrue",
        step_name="SCARA_02_Column_Top_Cap",
        material="PETG (30% Gyroid, 4 vægge, 0% support)",
        extra_top_dims=[
            (0.0, 0.0, 32.0, 0.0, 14.0, "32,0 mm"),
        ],
        cad_notes=[
            "SCARA_02 — COLUMN TOP CAP (REV A):",
            "1. 2020 V-Slot sokkel (20,4×20,4×16 mm) i (X=0, Y=0) med M5 top- og sidebolte",
            "2. 608ZZ øvre lejesæde (Ø22,15×7,2 mm) i (X=+32, Y=0) med Ø10,0 mm gennemgående akselfrigang til T8x8",
            "3. Printes fladt på Z=0 uden supportmateriale (1,8 mm affasning på topkant)",
        ],
    ),
    SheetSpec(
        sheet_num=4,
        code="AAMS-SCR-UNIT-03",
        filename_stem="AAMS-SCR-UNIT-03_Z_Carriage_Shoulder",
        title="SCARA_03: Z-CARRIAGE & J1 SHOULDER",
        sub_title="2020 Lineær Slæde, T8 Messingmøtrik-Sæde, J1 direkte-drev MG996R (koaksial)",
        step_name="SCARA_03_Z_Carriage_Shoulder",
        material="PETG (35% Gyroid, 4 vægge, 0% support)",
        extra_top_dims=[
            (0.0, 0.0, 62.0, 0.0, 18.0, "62,0 mm (J1)"),
        ],
        cad_notes=[
            "SCARA_03 — Z-CARRIAGE & J1 SHOULDER (REV A):",
            "1. 2020 V-Slot føringsbøsning (20,45×20,45 mm) i (0,0) med 4× M4 justeringsskruer og fleks-slids",
            "2. T8 messingmøtrik-sæde i (X=+32, Y=0): Ø10,4 mm boring, Ø22,4×6 mm forsænkning + 4× M3 på Ø16 mm hulcirkel",
            "3. J1 skulderaksel i (X=+62, Y=0): MG996R servolomme (40,7×20,4 mm) med udgangsaksel koaksial med J1 (ingen 608ZZ/stift)",
        ],
    ),
    SheetSpec(
        sheet_num=5,
        code="AAMS-SCR-UNIT-04",
        filename_stem="AAMS-SCR-UNIT-04_Upper_Arm_L1",
        title="SCARA_04: UPPER ARM L1 (150 MM OVERARM)",
        sub_title="J1 Nav (0,0) -> J2 Albue (X=150,0 mm), direkte-drev MG996R-lomme (koaksial)",
        step_name="SCARA_04_Upper_Arm_L1",
        material="PETG (35% Gyroid, 4 vægge, 0% support)",
        extra_top_dims=[
            (0.0, 0.0, 150.0, 0.0, 16.0, "L1 = 150,0 mm"),
        ],
        cad_notes=[
            "SCARA_04 — UPPER ARM L1 (REV A):",
            "1. J1 nav i (X=0, Y=0): Ø6,2 centeradgang + Ø25,4×3,2 horn-lomme + 4× Ø3,3 M3 gennemgang (Ø14), gevind i alu-horn",
            "2. Kasseprofil 190×36×42 mm (X=−18..172; 32 mm ved J1, 42 mm ved J2), 2 letvægtslommer, kabeltunnel 12×12 mm",
            "3. J2 albue i (X=+150,0, Y=0): MG996R direkte-drev koaksial lomme (spline nedad); ingen 608ZZ/stift",
        ],
    ),
    SheetSpec(
        sheet_num=6,
        code="AAMS-SCR-UNIT-05",
        filename_stem="AAMS-SCR-UNIT-05_Forearm_L2",
        title="SCARA_05: FOREARM L2 (130 MM UNDERARM)",
        sub_title="J2 Nav (0,0) -> J4 Håndled (X=130,0 mm), direkte-drev SG90-lomme (koaksial)",
        step_name="SCARA_05_Forearm_L2",
        material="PETG (30% Gyroid, 4 vægge, 0% support)",
        extra_top_dims=[
            (0.0, 0.0, 130.0, 0.0, 16.0, "L2 = 130,0 mm"),
        ],
        cad_notes=[
            "SCARA_05 — FOREARM L2 (REV A):",
            "1. J2 nav i (X=0, Y=0): Ø6,2 centeradgang + Ø25,4×3,2 horn-lomme + 4× Ø3,3 M3 gennemgang, gevind i alu-horn",
            "2. Konisk letvægtsprofil (34->30 mm bredde) med 2 letvægtslommer og intern kabelkanal langs underarmen",
            "3. J4 håndledsaksel i (X=+130,0, Y=0): SG90 servolomme (22,8×12,6 mm, spline nedad) koaksial med J4 (ingen 608ZZ)",
        ],
    ),
    SheetSpec(
        sheet_num=7,
        code="AAMS-SCR-UNIT-06",
        filename_stem="AAMS-SCR-UNIT-06_Wrist_Tool_Flange",
        title="SCARA_06: WRIST TOOL FLANGE (VÆRKTØJSFLANGE)",
        sub_title="SG90-hornlomme + Universal 32×18 mm (4× M3) Flange",
        step_name="SCARA_06_Wrist_Tool_Flange",
        material="PETG (40% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "SCARA_06 — WRIST TOOL FLANGE (REV A):",
            "1. Nedre værktøjsflange (42×28×8 mm) med 32×18 mm (4× M3, Ø3,3 mm) standardmønster — 100% Delta Robot kompatibel",
            "2. SG90 hornlomme Ø20,4 mm, 4× Ø1,9 pilot (BCD14), Ø4,2 centeradgang; ingen aksel/leje",
            "3. Printes med flangen nedad på Z=0 uden support",
        ],
    ),
    SheetSpec(
        sheet_num=8,
        code="AAMS-SCR-UNIT-07",
        filename_stem="AAMS-SCR-UNIT-07_Mini_Parallel_Gripper_Body",
        title="SCARA_07: MINI PARALLEL GRIPPER BODY",
        sub_title="Kompakt SG90 Parallelgriberhus (44×26×22 mm) m. 32×18 Flange",
        step_name="SCARA_07_Mini_Parallel_Gripper_Body",
        material="PETG (30% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "SCARA_07 — MINI PARALLEL GRIPPER BODY (REV A):",
            "1. Topmontering 32×18 mm (4× M3) direkte på SCARA_06 værktøjsflange",
            "2. Central SG90 servolomme (23,2×12,6 mm) med 2× M2,5 ørehuller (C-C 28,0 mm)",
            "3. Dobbelte horisontale styrespor til parallel føring af 2× SCARA_08 griberfingre",
        ],
    ),
    SheetSpec(
        sheet_num=9,
        code="AAMS-SCR-UNIT-08",
        filename_stem="AAMS-SCR-UNIT-08_Gripper_Fingers_L_R",
        title="SCARA_08: GRIPPER FINGERS L/R (PRINT ×2)",
        sub_title="Fortandet Parallelgriberfinger (36×12×18 mm) m. Føringsskinne",
        step_name="SCARA_08_Gripper_Fingers_L_R",
        material="PETG (30% Gyroid, 4 vægge, snug support kun fra byggeplade ved overhæng >44° — PRINT 2 STK.)",
        cad_notes=[
            "SCARA_08 — GRIPPER FINGERS L/R (REV A — PRINT 2 STK.):",
            "1. Præcisions-føringsskinne (5,6 mm tyk) til glidende pasning i SCARA_07",
            "2. Tværgående Scotch-Yoke drivslids (7,5×3,2 mm) til SG90 servohorn-stifter",
            "3. 4× V-fortandede gribekæber på inderside til sikkert greb om Ø36 mm emnepucke",
        ],
    ),
    SheetSpec(
        sheet_num=10,
        code="AAMS-SCR-UNIT-09",
        filename_stem="AAMS-SCR-UNIT-09_Electronics_Box_Base",
        title="SCARA_09: ELECTRONICS BOX BASE (STYREBOKS)",
        sub_title="4-Zoners Kabinet (116×86×36 mm) m. PC817 24 V PLC-Interface",
        step_name="SCARA_09_Electronics_Box_Base",
        material="PETG (25% Gyroid, 3 vægge, 0% support)",
        cad_notes=[
            "SCARA_09 — ELECTRONICS BOX BASE (REV A):",
            "1. 4 interne printzoner med 6 mm afstandsstykker: ESP32 DevKit V1, TMC2209, PCA9685 & valgfri W5500 SPI Ethernet",
            "2. 4× hjørnetårne med Ø4,55 mm M3 smelteindsats-boringer til SCARA_10 låg + kabelgennemføringer for USB, RJ45 og 12 V DC",
            "3. +Y sidevæg: 2× M3 (40 mm C-C) til valgfri PC817 24 V PLC-optokobler | +X væg: 2× M3 (56 mm C-C) til SCARA_01",
        ],
    ),
    SheetSpec(
        sheet_num=11,
        code="AAMS-SCR-UNIT-10",
        filename_stem="AAMS-SCR-UNIT-10_Electronics_Box_Lid",
        title="SCARA_10: ELECTRONICS BOX LID (LÅG)",
        sub_title="Ventileret Låg (116×86×5 mm) m. Køleriller & 4× M3 Forsænkning",
        step_name="SCARA_10_Electronics_Box_Lid",
        material="PETG (30% Gyroid, 4 vægge, snug support kun fra byggeplade ved overhæng >44°)",
        cad_notes=[
            "SCARA_10 — ELECTRONICS BOX LID (REV A):",
            "1. 116×86×5 mm låg med 2 mm indvendig styrekant til præcis centrering i SCARA_09",
            "2. 16× køleslidser (2 rækker af 8) over TMC2209 og ESP32 for passiv konvektionskøling",
            "3. 4× M3 forsænkede skruehuller i hjørner (102×72 mm hulmønster)",
        ],
    ),
    SheetSpec(
        sheet_num=12,
        code="AAMS-SCR-UNIT-11",
        filename_stem="AAMS-SCR-UNIT-11_Workpiece_Sorting_Base",
        title="SCARA_11: WORKPIECE SORTING BASE (SORTERINGSBAKKE)",
        sub_title="Buet Arbejdsbakke (R=195 mm, -32°/0°/+32°) m. 3× Ø36 mm Lommer",
        step_name="SCARA_11_Workpiece_Sorting_Base",
        material="PLA (30% Gyroid, 4 vægge, ingen support — 45° på MK4 250×210 bed)",
        cad_notes=[
            "SCARA_11 — WORKPIECE SORTING BASE (REV A):",
            "1. Buet sorteringsbakke (R_in=171 mm, R_out=219 mm, H=14 mm) centreret under J1 skulderaksel (X=+62, Y=0)",
            "2. 3× Ø36,6 mm puck-lommer (8 mm dybe) langs bue R=195,0 mm ved -32°, 0° og +32° + 3× forsænkede indeksslidser",
            "3. 2× Ø4,4 mm M4 fikseringshuller ved ±16°; roteres 45° på byggeplade (194×194 mm -> passer på MK4 250×210 mm byggeplade)",
        ],
    ),
]


def build_posed_scara_assembly() -> bd.Compound:
    """Bygger en eksakt 3D B-Rep samling af SCARA-robotten i arbejdsposition (J1=+20°, J2=-35°, Z_carr=135 mm)."""
    parts = {
        f"SCARA_{i:02d}": bd.import_step(str(STEP_DIR / f"{name}.step"))
        for i, name in enumerate(
            [
                "SCARA_01_Base_Pedestal",
                "SCARA_02_Column_Top_Cap",
                "SCARA_03_Z_Carriage_Shoulder",
                "SCARA_04_Upper_Arm_L1",
                "SCARA_05_Forearm_L2",
                "SCARA_06_Wrist_Tool_Flange",
                "SCARA_07_Mini_Parallel_Gripper_Body",
                "SCARA_08_Gripper_Fingers_L_R",
                "SCARA_09_Electronics_Box_Base",
                "SCARA_10_Electronics_Box_Lid",
                "SCARA_11_Workpiece_Sorting_Base",
            ],
            start=1,
        )
    }

    z_carr = 135.0
    j1_deg = 20.0
    j2_deg = -35.0
    j1_rad = math.radians(j1_deg)
    j12_rad = math.radians(j1_deg + j2_deg)

    # J1 pivot world pos: (62, 0, z_carr + 54)
    j1_x, j1_y = 62.0, 0.0
    z_l1 = z_carr + 54.0
    # J2 elbow world pos
    j2_x = j1_x + 150.0 * math.cos(j1_rad)
    j2_y = j1_y + 150.0 * math.sin(j1_rad)
    z_l2 = z_l1 - 28.0  # Forearm mounted cleanly under Upper Arm L1
    # J4 wrist world pos
    j4_x = j2_x + 130.0 * math.cos(j12_rad)
    j4_y = j2_y + 130.0 * math.sin(j12_rad)

    # COTS reference hardware: 2020 V-Slot 300 mm column + T8x8 300 mm leadscrew
    col_2020 = bd.Pos(0, 0, 150.0) * bd.Box(20.0, 20.0, 300.0)
    t8_rod = bd.Pos(32.0, 0, 195.0) * bd.Cylinder(radius=4.0, height=300.0)

    shapes = [
        parts["SCARA_01"],
        col_2020,
        t8_rod,
        bd.Pos(0, 0, 284.0) * parts["SCARA_02"],
        bd.Pos(0, 0, z_carr) * parts["SCARA_03"],
        bd.Pos(j1_x, j1_y, z_l1) * bd.Rot(0, 0, j1_deg) * parts["SCARA_04"],
        bd.Pos(j2_x, j2_y, z_l2) * bd.Rot(0, 0, j1_deg + j2_deg) * parts["SCARA_05"],
        bd.Pos(j4_x, j4_y, z_l2 - 14.0) * parts["SCARA_06"],
        bd.Pos(j4_x, j4_y, z_l2 - 36.0) * parts["SCARA_07"],
        bd.Pos(j4_x - 10.0, j4_y, z_l2 - 52.0) * parts["SCARA_08"],
        bd.Pos(j4_x + 10.0, j4_y, z_l2 - 52.0) * bd.Rot(0, 0, 180.0) * parts["SCARA_08"],
        bd.Pos(-128.0, 0.0, 10.0) * parts["SCARA_09"],
        bd.Pos(-128.0, 0.0, 46.0) * parts["SCARA_10"],
        bd.Pos(j1_x, j1_y, 0.0) * parts["SCARA_11"],
    ]
    return bd.Compound(shapes)


def compute_optimal_scales(dx: float, dy: float, dz: float) -> tuple[float, float, str]:
    s_ortho = min(150.0 / max(dx, 1.0), 68.0 / max(dy, 1.0), 58.0 / max(dz, 1.0))
    chosen_scale, scale_str = ISO_5455_SCALES[0]
    for ns, lbl in ISO_5455_SCALES:
        if ns <= s_ortho:
            chosen_scale, scale_str = ns, lbl
    return chosen_scale, chosen_scale, scale_str


def _dim_label(val_mm: float, span_paper_mm: float) -> str:
    if span_paper_mm >= NARROW_DIM_SPAN_MM:
        return f"{fmt_dk(val_mm)} mm"
    return " "


def build_a3_title_block(spec: SheetSpec, scale_str: str) -> bd.Compound:
    page_w, page_h = 420.0, 297.0
    margin = 5.0
    nominal_text_size = 3.8
    line_width = 0.35
    frame_w = page_w - 2.0 * margin - 2.0 * nominal_text_size
    frame_h = 2.0 * frame_w / 3.0

    frame_wire = bd.Wire.make_polygon([
        (-frame_w / 2, frame_h / 2),
        (frame_w / 2, frame_h / 2),
        (frame_w / 2, -frame_h / 2),
        (-frame_w / 2, -frame_h / 2),
    ])
    frame = bd.trace(frame_wire, line_width, mode=bd.Mode.PRIVATE)

    tick_lines = []
    for i in range(20):
        if i in (0, 6, 10, 16):
            continue
        u_val = i / 20.0
        pos = frame_wire.position_at(u_val)
        tick_lines.append(
            bd.Edge.make_line(
                pos,
                pos + bd.Vector(nominal_text_size, 0).rotate(bd.Axis.Z, frame_wire.tangent_angle_at(u_val) + 90),
            )
        )
    ticks = bd.trace(tick_lines, line_width, mode=bd.Mode.PRIVATE)

    grid_shapes: list[bd.Shape] = []
    y_centers = {0: -3 / 8, 1: -1 / 8, 2: 1 / 8, 3: 3 / 8}
    for idx in range(4):
        for x_idx in (-0.5, 0.5):
            grid_shapes.append(
                bd.Pos(x_idx * (frame_w + 1.5 * nominal_text_size), y_centers[idx] * frame_h)
                * bd.Text(str(idx + 1), nominal_text_size)
            )
    x_centers = [-5 / 12, -3 / 12, -1 / 12, 1 / 12, 3 / 12, 5 / 12]
    for i, ch in enumerate(["F", "E", "D", "C", "B", "A"]):
        for y_idx in (-0.5, 0.5):
            grid_shapes.append(
                bd.Pos(x_centers[i] * frame_w, y_idx * (frame_h + 1.5 * nominal_text_size))
                * bd.Text(ch, nominal_text_size)
            )

    x0 = 0.0
    x1 = frame_w / 6.0
    x2 = 2.0 * frame_w / 6.0
    x3 = frame_w / 2.0
    y0 = -frame_h / 2.0
    y3 = -frame_h / 4.0
    row_h = (y3 - y0) / 3.0
    y1 = y0 + row_h
    y2 = y0 + 2.0 * row_h
    x_proj_div = 33.5

    tb_lines = [
        bd.Edge.make_line((x0, y0), (x0, y3)),
        bd.Edge.make_line((x0, y3), (x3, y3)),
        bd.Edge.make_line((x0, y2), (x3, y2)),
        bd.Edge.make_line((x0, y1), (x3, y1)),
        bd.Edge.make_line((x1, y0), (x1, y3)),
        bd.Edge.make_line((x2, y0), (x2, y1)),
        bd.Edge.make_line((x_proj_div, y1), (x_proj_div, y2)),
    ]
    box_frame = bd.trace(tb_lines, line_width, mode=bd.Mode.PRIVATE)

    # ISO-A Third-Angle Projection Symbol
    sym_cy = y1 + 8.5
    sym_cx = 43.0
    r_out, r_in = 4.2, 2.1
    cone_x1, cone_x2 = 51.5, 62.5
    sym_edges = [
        bd.Edge.make_circle(r_out, bd.Plane.XY.move(bd.Location((sym_cx, sym_cy, 0)))),
        bd.Edge.make_circle(r_in, bd.Plane.XY.move(bd.Location((sym_cx, sym_cy, 0)))),
        bd.Wire.make_polygon([
            (cone_x1, sym_cy - r_in),
            (cone_x2, sym_cy - r_out),
            (cone_x2, sym_cy + r_out),
            (cone_x1, sym_cy + r_in),
        ]),
    ]
    sym_centerlines = [
        bd.Edge.make_line((sym_cx - r_out - 2.0, sym_cy), (cone_x2 + 2.0, sym_cy)),
        bd.Edge.make_line((sym_cx, sym_cy - r_out - 1.5), (sym_cx, sym_cy + r_out + 1.5)),
    ]
    proj_symbol = bd.Compound([
        bd.trace(sym_edges, 0.25, mode=bd.Mode.PRIVATE),
        bd.trace(sym_centerlines, 0.12, mode=bd.Mode.PRIVATE),
    ])

    pad = 1.8
    tb_texts: list[bd.Shape] = [
        bd.Pos(x0 + pad, y2 + 17.5) * bd.Text("DESIGNED BY:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y2 + 8.5) * bd.Text("AAMS OpenSource Robotlab (OCCT)", 2.25, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y1 + 17.5) * bd.Text("DATE:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y1 + 8.5) * bd.Text(DESIGN_DATE.isoformat(), 2.6, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x_proj_div + pad, y1 + 17.5) * bd.Text("PROJECTION (ISO-A):", 1.35, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y0 + 17.5) * bd.Text("SCALE (ISO 5455):", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y0 + 8.5) * bd.Text(scale_str, 3.2, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y2 + 11.2) * bd.Text(spec.title, 3.3, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y1 + 15.8) * bd.Text(spec.sub_title, 2.7, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y1 + 6.5) * bd.Text(f"MATERIALE: {spec.material}", 2.2, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y0 + 17.5) * bd.Text("DRAWING NUMBER:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y0 + 8.5) * bd.Text(spec.code, 2.7, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x2 + pad, y0 + 17.5) * bd.Text("SHEET:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x2 + pad, y0 + 8.5) * bd.Text(f"ARK {spec.sheet_num} / {TOTAL_SHEETS}", 2.9, align=(bd.Align.MIN, bd.Align.CENTER)),
    ]

    return bd.Compound([frame, ticks, box_frame, proj_symbol] + grid_shapes + tb_texts)


def generate_single_sheet(spec: SheetSpec) -> Path:
    if spec.is_assembly:
        raw_shape = build_posed_scara_assembly()
    else:
        raw_shape = bd.import_step(str(STEP_DIR / f"{spec.step_name}.step"))

    bb = raw_shape.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z
    centered = bd.Pos(-bb.center().X, -bb.center().Y, -bb.center().Z) * raw_shape

    s_ortho, s_side, scale_str = compute_optimal_scales(dx, dy, dz)
    td = build_a3_title_block(spec, scale_str=scale_str)
    draft = bd.Draft(font_size=3.2, decimal_precision=1, display_units=False)

    # 4 exact OpenCASCADE HLRBRep_Algo orthographic + isometric projections
    v_top, h_top = centered.project_to_viewport((0, 0, 1000), viewport_up=(0, 1, 0), look_at=(0, 0, 0))
    v_frt, h_frt = centered.project_to_viewport((0, -1000, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_sid, h_sid = centered.project_to_viewport((1000, 0, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_iso, _ = centered.project_to_viewport((800, -800, 620), viewport_up=(0, 0, 1), look_at=(0, 0, 0))

    iso_comp = bd.Compound(v_iso)
    iso_bb = iso_comp.bounding_box()
    s_iso = min(148.0 / max(iso_bb.size.X, 1.0), 74.0 / max(iso_bb.size.Y, 1.0))
    iso_centered = bd.Pos(-iso_bb.center().X, -iso_bb.center().Y, 0) * iso_comp

    cx_left, cy_top, cy_frt = -98.0, 68.0, -26.0
    cx_sid, cy_sid = 98.0, -18.0
    cx_iso, cy_iso = 98.0, 68.0

    n_notes = len(spec.cad_notes)
    notes_box_h = 50.0 if n_notes >= 6 else 45.0
    notes_box_cy = -107.0 if n_notes >= 6 else -109.0
    notes_box = bd.Pos(-100.0, notes_box_cy, 0) * bd.Rectangle(190.0, notes_box_h)

    vis_shapes = [
        bd.Pos(cx_left, cy_top, 0) * bd.scale(bd.Compound(v_top), s_ortho),
        bd.Pos(cx_left, cy_frt, 0) * bd.scale(bd.Compound(v_frt), s_ortho),
        bd.Pos(cx_sid, cy_sid, 0) * bd.scale(bd.Compound(v_sid), s_side),
        bd.Pos(cx_iso, cy_iso, 0) * bd.scale(iso_centered, s_iso),
        notes_box,
    ]
    hid_shapes = []
    if len(h_top) > 0:
        hid_shapes.append(bd.Pos(cx_left, cy_top, 0) * bd.scale(bd.Compound(h_top), s_ortho))
    if len(h_frt) > 0:
        hid_shapes.append(bd.Pos(cx_left, cy_frt, 0) * bd.scale(bd.Compound(h_frt), s_ortho))
    if len(h_sid) > 0:
        hid_shapes.append(bd.Pos(cx_sid, cy_sid, 0) * bd.scale(bd.Compound(h_sid), s_side))

    hx, hy, hz = (dx * s_ortho) / 2.0, (dy * s_ortho) / 2.0, (dz * s_ortho) / 2.0
    hy_s, hz_s = (dy * s_side) / 2.0, (dz * s_side) / 2.0

    dims: list[bd.Shape] = [
        bd.ExtensionLine(
            border=[(cx_left - hx, cy_top + hy, 0), (cx_left + hx, cy_top + hy, 0)],
            offset=-9.5, draft=draft, label=_dim_label(dx, 2.0 * hx),
        ),
        bd.ExtensionLine(
            border=[(cx_left - hx, cy_top - hy, 0), (cx_left - hx, cy_top + hy, 0)],
            offset=-11.5, draft=draft, label=_dim_label(dy, 2.0 * hy),
        ),
        bd.ExtensionLine(
            border=[(cx_left - hx, cy_frt - hz, 0), (cx_left + hx, cy_frt - hz, 0)],
            offset=9.5, draft=draft, label=_dim_label(dx, 2.0 * hx),
        ),
        bd.ExtensionLine(
            border=[(cx_left - hx, cy_frt - hz, 0), (cx_left - hx, cy_frt + hz, 0)],
            offset=-11.5, draft=draft, label=_dim_label(dz, 2.0 * hz),
        ),
        bd.ExtensionLine(
            border=[(cx_sid - hy_s, cy_sid - hz_s, 0), (cx_sid + hy_s, cy_sid - hz_s, 0)],
            offset=9.5, draft=draft, label=_dim_label(dy, 2.0 * hy_s),
        ),
        bd.ExtensionLine(
            border=[(cx_sid + hy_s, cy_sid - hz_s, 0), (cx_sid + hy_s, cy_sid + hz_s, 0)],
            offset=9.5, draft=draft, label=_dim_label(dz, 2.0 * hz_s),
        ),
    ]

    for x1, y1, x2, y2, off, lbl in spec.extra_top_dims:
        ox1 = (x1 - bb.center().X) * s_ortho
        oy1 = (y1 - bb.center().Y) * s_ortho
        ox2 = (x2 - bb.center().X) * s_ortho
        oy2 = (y2 - bb.center().Y) * s_ortho
        dims.append(
            bd.ExtensionLine(
                border=[(cx_left + ox1, cy_top + oy1, 0), (cx_left + ox2, cy_top + oy2, 0)],
                offset=off, draft=draft, label=lbl,
            )
        )

    frt_title_offset = 15.5 if 2.0 * hz < NARROW_DIM_SPAN_MM else 8.5
    sid_title_offset = 15.5 if 2.0 * hz_s < NARROW_DIM_SPAN_MM else 8.5
    top_title_offset = 18.5 if 2.0 * hy < NARROW_DIM_SPAN_MM else 16.5

    labels: list[bd.Shape] = [
        bd.Pos(cx_left, cy_top + hy + top_title_offset, 0) * bd.Text(f"PLANBILLEDE (TOP X-Y)  [Skala {scale_str} | Alle mål i mm]", font_size=3.4),
        bd.Pos(cx_left, cy_frt + hz + frt_title_offset, 0) * bd.Text(f"OPSTALT (FRONT X-Z)  [Skala {scale_str} | ISO 2768-m (FDM ±0,20 mm)]", font_size=3.4),
        bd.Pos(cx_sid, cy_sid + hz_s + sid_title_offset, 0) * bd.Text(f"SIDEBILLEDE (Y-Z)  [Skala {scale_str}]", font_size=3.4),
        bd.Pos(cx_iso, cy_iso + 44.0, 0) * bd.Text("ISOMETRISK 3D B-REP HLR VISNING [Ikke i skala]", font_size=3.4),
    ]

    if 2.0 * hx < NARROW_DIM_SPAN_MM:
        labels.append(bd.Pos(cx_left + hx + 10.0, cy_top + hy + 9.5, 0) * bd.Text(f"{fmt_dk(dx)} mm", font_size=2.8, align=(bd.Align.MIN, bd.Align.CENTER)))
        labels.append(bd.Pos(cx_left + hx + 10.0, cy_frt - hz - 9.5, 0) * bd.Text(f"{fmt_dk(dx)} mm", font_size=2.8, align=(bd.Align.MIN, bd.Align.CENTER)))
    if 2.0 * hy < NARROW_DIM_SPAN_MM:
        labels.append(bd.Pos(cx_left - hx - 11.5, cy_top + hy + 9.5, 0) * bd.Text(f"{fmt_dk(dy)} mm", font_size=2.8, align=(bd.Align.CENTER, bd.Align.MIN)))
    if 2.0 * hz < NARROW_DIM_SPAN_MM:
        labels.append(bd.Pos(cx_left - hx - 11.5, cy_frt + hz + 9.5, 0) * bd.Text(f"{fmt_dk(dz)} mm", font_size=2.8, align=(bd.Align.CENTER, bd.Align.MIN)))
    if 2.0 * hy_s < NARROW_DIM_SPAN_MM:
        labels.append(bd.Pos(cx_sid + hy_s + 10.0, cy_sid - hz_s - 9.5, 0) * bd.Text(f"{fmt_dk(dy)} mm", font_size=2.8, align=(bd.Align.MIN, bd.Align.CENTER)))
    if 2.0 * hz_s < NARROW_DIM_SPAN_MM:
        labels.append(bd.Pos(cx_sid + hy_s + 9.5, cy_sid + hz_s + 9.5, 0) * bd.Text(f"{fmt_dk(dz)} mm", font_size=2.8, align=(bd.Align.CENTER, bd.Align.MIN)))

    if n_notes >= 6:
        y_start, y_step, hdr_sz, body_sz = -88.0, 7.2, 2.95, 2.45
    else:
        y_start, y_step, hdr_sz, body_sz = -92.5, 8.2, 3.1, 2.65

    for idx, note_line in enumerate(spec.cad_notes):
        y_note = y_start - idx * y_step
        f_sz = hdr_sz if idx == 0 else body_sz
        labels.append(bd.Pos(-191.5, y_note, 0) * bd.Text(note_line, font_size=f_sz, align=(bd.Align.MIN, bd.Align.CENTER)))

    svg_path = SVG_DIR / f"{spec.filename_stem}.svg"
    dxf_path = DXF_DIR / f"{spec.filename_stem}.dxf"
    pdf_path = PDF_DIR / f"{spec.filename_stem}.pdf"

    svg = bd.ExportSVG(unit=bd.Unit.MM, scale=1.0, margin=2.0)
    svg.add_layer("Frame", line_color=(0.08, 0.12, 0.18), fill_color=(0.08, 0.12, 0.18), line_weight=0.18)
    svg.add_layer("Hidden", line_color=(0.53, 0.58, 0.66), line_weight=0.13, line_type=bd.LineType.HIDDEN)
    svg.add_layer("Visible", line_color=(0.06, 0.09, 0.16), line_weight=0.30)
    svg.add_layer("Dimensions", line_color=(0.06, 0.31, 0.61), fill_color=(0.06, 0.31, 0.61), line_weight=0.14)
    svg.add_layer("Labels", line_color=(0.06, 0.09, 0.16), fill_color=(0.06, 0.09, 0.16), line_weight=0.04)

    svg.add_shape(td, layer="Frame")
    if hid_shapes:
        svg.add_shape(hid_shapes, layer="Hidden")
    svg.add_shape(vis_shapes, layer="Visible")
    svg.add_shape(dims, layer="Dimensions")
    svg.add_shape(labels, layer="Labels")
    svg.write(str(svg_path))

    dxf = bd.ExportDXF(unit=bd.Unit.MM)
    dxf.add_layer("FRAME", color=bd.ColorIndex.BLACK, line_weight=0.25)
    dxf.add_layer("HIDDEN", color=bd.ColorIndex.GRAY, line_weight=0.13, line_type=bd.LineType.HIDDEN)
    dxf.add_layer("VISIBLE", color=bd.ColorIndex.BLACK, line_weight=0.30)
    dxf.add_layer("DIMENSIONS", color=bd.ColorIndex.BLUE, line_weight=0.18)
    dxf.add_shape(td.edges(), layer="FRAME")
    if hid_shapes:
        dxf.add_shape(bd.Compound(hid_shapes).edges(), layer="HIDDEN")
    dxf.add_shape(bd.Compound(vis_shapes).edges(), layer="VISIBLE")
    dxf.add_shape(bd.Compound(dims).edges(), layer="DIMENSIONS")
    dxf.write(str(dxf_path))

    typ_path = SVG_DIR / f"{spec.filename_stem}.typ"
    typ_content = (
        '#set page(paper: "a3", flipped: true, margin: 3mm)\n'
        f'#align(center + horizon, image("{svg_path.name}", width: 100%, height: 100%, fit: "contain"))\n'
    )
    typ_path.write_text(typ_content, encoding="utf-8")
    subprocess.run(["typst", "compile", str(typ_path), str(pdf_path)], check=True)
    typ_path.unlink(missing_ok=True)

    print(
        f"  [OK] Ark {spec.sheet_num:02d}/{TOTAL_SHEETS}: {pdf_path.name:48s} "
        f"[Skala {scale_str:5s} | {fmt_dk(dx)} x {fmt_dk(dy)} x {fmt_dk(dz)} mm]"
    )
    return pdf_path


def main() -> None:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    DXF_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 96)
    print("AAMS Pakke 5: 4-Akset SCARA Robot — ISO A3 Vektor-CAD Tegningsgenerator (12 ark)")
    print("=" * 96)

    svg_names: list[str] = []
    for spec in SHEETS:
        generate_single_sheet(spec)
        svg_names.append(f"{spec.filename_stem}.svg")

    combined_typ = SVG_DIR / "combined_12_sheets.typ"
    pages = ['#set page(paper: "a3", flipped: true, margin: 3mm)\n']
    for idx, s_name in enumerate(svg_names):
        if idx > 0:
            pages.append("#pagebreak()\n")
        pages.append(f'#align(center + horizon, image("{s_name}", width: 100%, height: 100%, fit: "contain"))\n')
    combined_typ.write_text("".join(pages), encoding="utf-8")

    combined_pdf = PDF_DIR / "AAMS_SCARA_Robot_Tegningssaet_Komplet.pdf"
    subprocess.run(["typst", "compile", str(combined_typ), str(combined_pdf)], check=True)
    combined_typ.unlink(missing_ok=True)

    print("-" * 96)
    print(f"Færdig! Samlet {TOTAL_SHEETS}-arks ISO A3 vektor-CAD PDF gemt i: {combined_pdf}")


if __name__ == "__main__":
    main()
