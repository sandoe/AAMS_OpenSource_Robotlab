#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6: 18-DOF Hexapod Robot (Kompakt 18x MG90S + Heavy 18x MG996R)
100% Ren OpenCASCADE B-Rep Vektor-CAD ISO A3 Tegningsgenerator
==============================================================================
Genererer 10 ISO A3 landskabs-tekniske tegninger (vektor-SVG, AutoCAD DXF og
vektor-PDF via Typst) + samlet 10-siders PDF:
  - AAMS-HEX-ASM-00_Kompakt_vs_Heavy_Kinematik (Ark 1/10)
  - AAMS-HEX-MINI-01 .. AAMS-HEX-MINI-04       (Ark 2..5/10)
  - AAMS-HEX-HEAVY-01 .. AAMS-HEX-HEAVY-05     (Ark 6..10/10)
  - AAMS_Hexapod_18DOF_Tegningssaet_Komplet.pdf (10 sider, ISO A3)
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

TOTAL_SHEETS = 10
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
    compound_kind: str | None = None
    extra_top_dims: list[tuple[float, float, float, float, float, str]] = field(default_factory=list)
    cad_notes: list[str] = field(default_factory=list)


SHEETS: list[SheetSpec] = [
    SheetSpec(
        sheet_num=1,
        code="AAMS-HEX-ASM-00",
        filename_stem="AAMS-HEX-ASM-00_Kompakt_vs_Heavy_Kinematik",
        title="AAMS PAKKE 6: 18-DOF HEXAPOD ROBOT",
        sub_title="Komplet 6-Benet Samling & Kompakt (MG90S) vs. Heavy (MG996R) Kinematik",
        step_name=None,
        material="PETG / PLA+ / 18x MG90S el. 18x MG996R + 625ZZ",
        compound_kind="assembly_mini",
        cad_notes=[
            "AAMS PAKKE 6 — 18-DOF HEXAPOD ROBOT (REV A) — KOMPAKT vs. HEAVY KINEMATIK:",
            "1. KOMPAKT (18x MG90S): R_pivot=68,0 mm, L_coxa=32,0 mm, L_femur=62,0 mm, L_tibia=95,0 mm, H_body=34,0 mm (Stand R=158 mm)",
            "2. HEAVY (18x MG996R): R_pivot=93,5 mm (Ø_max=211 mm <= 212 mm), L_coxa=48,0, L_femur=96,0, L_tibia=148,0, H_body=52,0 mm",
            "3. Benvinkler (begge): [45°, 0°, -45°, 135°, 180°, -135°] · 3 DOF/ben (Coxa Z, Femur Y, Tibia Y) · 625ZZ på Heavy",
            "4. Styring: ESP32-WROOM-32 + 2x PCA9685 I2C PWM (0x40/0x41) + MPU6050 6-DOF IMU + front HC-SR04P / VL53L0X",
            "5. Printbarhed: Alle 14 dele er 100% vandtætte B-Rep, 0% support, og passer på standard 220x220 mm byggeplade",
        ],
    ),
    SheetSpec(
        sheet_num=2,
        code="AAMS-HEX-MINI-01",
        filename_stem="AAMS-HEX-MINI-01_Chassis_Bottom",
        title="HEX_MINI_01: CHASSIS BOTTOM (MG90S)",
        sub_title="Kompakt Bundplade med 6x Tangentielle MG90S Lommer & Elektronik-Bosser",
        step_name="HEX_MINI_01_Chassis_Bottom",
        material="PETG (30% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "HEX_MINI_01 — KOMPAKT CHASSIS BUNDPLADE (REV A):",
            "1. 6x MG90S servolommer (23,2x12,6 mm + 2x Ø2,2 mm) placeret tangentielt med akse i R_pivot = 68,0 mm",
            "2. Vinkler: [45°, 0°, -45°, 135°, 180°, -135°] · Pladetykkelse 4,0 mm + 3,0 mm forhøjede elektronikbosser",
            "3. Integrerede M2,5 bosser til ESP32 DevKit V1, 2x PCA9685 PWM-moduler og MPU6050 IMU + front +X M3 visirbeslag",
        ],
    ),
    SheetSpec(
        sheet_num=3,
        code="AAMS-HEX-MINI-02",
        filename_stem="AAMS-HEX-MINI-02_Chassis_Top",
        title="HEX_MINI_02: CHASSIS TOP DECK (MG90S)",
        sub_title="Ventileret Topplade med Modsatte Coxa-Pivoter & AAMS Payload-Grid",
        step_name="HEX_MINI_02_Chassis_Top",
        material="PETG (30% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "HEX_MINI_02 — KOMPAKT CHASSIS TOPPLADE (REV A):",
            "1. Matcher bundpladens profil (155,0x133,6 mm) med 6x M3 gennemgående standoff-huller og front +X sensorbeslag",
            "2. 6x forstærkede Ø11 mm coxa-modlejebosser (Ø3,2 mm boring) i R_pivot = 68,0 mm, 0% support ved fladt print på Z=0",
            "3. 6x sekskantede køleslidser samt universal AAMS top payload-grid (4x M3 på 32x18 mm + central kabelgennemføring)",
        ],
    ),
    SheetSpec(
        sheet_num=4,
        code="AAMS-HEX-MINI-03",
        filename_stem="AAMS-HEX-MINI-03_Coxa_og_Femur",
        title="HEX_MINI_04 & 05: COXA & FEMUR (MG90S)",
        sub_title="Hoftebeslag (L_coxa=32 mm) & Ribbeforstærket Lårled (L_femur=62 mm)",
        step_name=None,
        material="PETG (35% Gyroid, 4 vægge, 0% support, print x6 hver)",
        compound_kind="mini_coxa_femur",
        cad_notes=[
            "HEX_MINI_04 (COXA) & HEX_MINI_05 (FEMUR) — KOMPAKT BENLED (PRINT x6 HVER):",
            "1. Coxa (L=32,0 mm): Vertikal coxa-pivot langs Z i (0,0,0) -> horisontal femur MG90S-pivot langs Y i (+32,0, 0, 0)",
            "2. Femur (L=62,0 mm): Femur-pivot i (0,0,0) med servohorn-forsænkning -> knæ MG90S-pivot i (+62,0, 0, 0)",
            "3. Integreret letvægtslomme og langsgående servokabelkanal; flad -Y side printes direkte på byggepladen uden support",
        ],
    ),
    SheetSpec(
        sheet_num=5,
        code="AAMS-HEX-MINI-04",
        filename_stem="AAMS-HEX-MINI-04_Tibia_Standoff_og_Hoved",
        title="HEX_MINI_03, 06 & 07: TIBIA, STANDOFF & HOVED",
        sub_title="Buet Spider-Ben (L=95 mm), 26 mm Standoff & Front Sensor-Visir",
        step_name=None,
        material="PETG (03/06) & PLA+ (07 Front Sensor Head), 0% support",
        compound_kind="mini_tibia_head",
        cad_notes=[
            "HEX_MINI_06 (TIBIA x6), HEX_MINI_03 (STANDOFF x6) & HEX_MINI_07 (FRONT HOVED):",
            "1. Tibia (L=95,0 mm): Knæ-pivot i (0,0,0), buet spider-profil langs -Z til fodspids i (0,0,-95,0) med O-rings rille",
            "2. Standoff (H=26,0 mm): Sekskantet afstandssøjle (NV10) med Ø3,3 mm M3 gennemføring (giver total H_body = 34,0 mm)",
            "3. Front Sensor-Visir (PLA+): 2x Ø16,4 mm HC-SR04P ultralydsøjne (c/c 26,0 mm) + centralt 10x6 mm VL53L0X laservindue",
        ],
    ),
    SheetSpec(
        sheet_num=6,
        code="AAMS-HEX-HEAVY-01",
        filename_stem="AAMS-HEX-HEAVY-01_Chassis_Bottom",
        title="HEX_HEAVY_01: CHASSIS BOTTOM (MG996R)",
        sub_title="Stor Heavy Bundplade (211x189 mm) med 6x MG996R Lommer & Elektronik",
        step_name="HEX_HEAVY_01_Chassis_Bottom",
        material="PETG (35% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "HEX_HEAVY_01 — STOR HEAVY CHASSIS BUNDPLADE (REV A):",
            "1. Maks. ydre diameter 211,0 mm (<= 212 mm) — printes fladt i ét stykke på standard 220x220 mm byggeplade!",
            "2. 6x MG996R servolommer (40,7x20,4 mm + 4x Ø3,2 mm) tangentielt monteret med akse i R_pivot = 93,5 mm",
            "3. Pladetykkelse 5,0 mm + 3,0 mm forhøjede M2,5 bosser til ESP32, 2x PCA9685 og MPU6050 + front +X visirbeslag",
        ],
    ),
    SheetSpec(
        sheet_num=7,
        code="AAMS-HEX-HEAVY-02",
        filename_stem="AAMS-HEX-HEAVY-02_Chassis_Top_625ZZ",
        title="HEX_HEAVY_02: CHASSIS TOP DECK (625ZZ)",
        sub_title="Heavy Topplade med 6x 625ZZ Kuglelejesæder & Universal Payload-Grid",
        step_name="HEX_HEAVY_02_Chassis_Top",
        material="PETG (35% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "HEX_HEAVY_02 — STOR HEAVY CHASSIS TOPPLADE MED 625ZZ LEJER (REV A):",
            "1. 6x integrerede 625ZZ kuglelejesæder (Ø16,15x5,1 mm i Ø21,6 mm bosser) + Ø5,4 mm akselboring i R_pivot = 93,5 mm",
            "2. 211,0 x 188,7 mm udvendigt mål, 5,0 mm pladetykkelse, 6x M3 perimeter standoff-huller og front +X sensorbeslag",
            "3. 6x store sekskantede køleslidser samt universal AAMS top payload-grid (4x M3 på 32x18 mm + kabelslids)",
        ],
    ),
    SheetSpec(
        sheet_num=8,
        code="AAMS-HEX-HEAVY-03",
        filename_stem="AAMS-HEX-HEAVY-03_Coxa_Bracket",
        title="HEX_HEAVY_04: COXA BRACKET (MG996R)",
        sub_title="Heavy Hoftebeslag (L_coxa=48,0 mm, H=42,0 mm) til MG996R Femur-Servo",
        step_name="HEX_HEAVY_04_Coxa_Bracket_x6",
        material="PETG (40% Gyroid, 4 vægge, 0% support, print x6)",
        cad_notes=[
            "HEX_HEAVY_04 — STOR HEAVY COXA BRACKET (REV A, PRINT x6):",
            "1. Vertikal coxa-pivot langs Z i (0,0,0) med Ø5,4 mm gennemføring til 625ZZ lejeaksel og 25T alu-servohorn sæde",
            "2. Horisontal MG996R femur-servolomme (40,7x20,4 mm + 4x Ø3,2 mm) med udgangsaksel i exact (X=+48,0, Y=0, Z=0)",
            "3. Printes fladt på -Y siden (69,4x42,0 mm fodaftryk) med 0% supportmateriale",
        ],
    ),
    SheetSpec(
        sheet_num=9,
        code="AAMS-HEX-HEAVY-04",
        filename_stem="AAMS-HEX-HEAVY-04_Femur_Link",
        title="HEX_HEAVY_05: FEMUR LINK (L=96,0 MM)",
        sub_title="Heavy Ribbeforstærket Lårled med Knæ MG996R Lomme & Kabelkanal",
        step_name="HEX_HEAVY_05_Femur_Link_x6",
        material="PETG (40% Gyroid, 4 vægge, 0% support, print x6)",
        cad_notes=[
            "HEX_HEAVY_05 — STOR HEAVY FEMUR LINK (REV A, PRINT x6):",
            "1. Centerafstand L_femur = 96,0 mm fra femur-pivot (0,0,0) til knæ tibia-servo pivot (+96,0, 0, 0)",
            "2. 25T servohorn-forsænkning + 4x M3 huller ved X=0; integreret MG996R servolomme (40,7x20,4 mm) ved knæleddet",
            "3. Vægtreducerende ribbelomme og intern langsgående servokabelkanal; flad -Y bagside for 0% support print",
        ],
    ),
    SheetSpec(
        sheet_num=10,
        code="AAMS-HEX-HEAVY-05",
        filename_stem="AAMS-HEX-HEAVY-05_Tibia_Leg_og_Hoved",
        title="HEX_HEAVY_03, 06 & 07: TIBIA, STANDOFF & HOVED",
        sub_title="Heavy Spider-Ben (L=148 mm), 42 mm Standoff & Front Sensor-Visir",
        step_name=None,
        material="PETG (03/06) & PLA+ (07 Front Sensor Head), 0% support",
        compound_kind="heavy_tibia_head",
        cad_notes=[
            "HEX_HEAVY_06 (TIBIA x6), HEX_HEAVY_03 (STANDOFF x6) & HEX_HEAVY_07 (FRONT HOVED):",
            "1. Tibia (L=148,0 mm): Knæ-pivot i (0,0,0), buet spider-ben langs -Z til fodspids i (0,0,-148,0) med gummigreb-rille",
            "2. Standoff (H=42,0 mm): Sekskantet afstandssøjle (NV14) med M3 boring (giver total H_body = 52,0 mm med 5+5 mm plader)",
            "3. Front Sensor-Visir (PLA+): 2x Ø16,4 mm HC-SR04P ultralydsøjne (c/c 26,0 mm) + 10x6 mm VL53L0X laservindue",
        ],
    ),
]


def _load_step(name: str) -> bd.Shape:
    return bd.import_step(str(STEP_DIR / f"{name}.step"))


def build_posed_mini_assembly() -> bd.Compound:
    """Posed 18-DOF Mini Hexapod standing assembly for Sheet 1."""
    bot = _load_step("HEX_MINI_01_Chassis_Bottom")
    top = _load_step("HEX_MINI_02_Chassis_Top")
    so = _load_step("HEX_MINI_03_Chassis_Standoff_x6")
    coxa = _load_step("HEX_MINI_04_Coxa_Bracket_x6")
    femur = _load_step("HEX_MINI_05_Femur_Link_x6")
    tibia = _load_step("HEX_MINI_06_Tibia_Leg_x6")
    head = _load_step("HEX_MINI_07_Front_Sensor_Head")

    z_body = 68.0
    shapes: list[bd.Shape] = [
        bd.Pos(0, 0, z_body) * bot,
        bd.Pos(0, 0, z_body + 30.0) * top,
        bd.Pos(77.5, 0, z_body + 3.0) * head,
    ]
    # 6 perimeter standoffs
    r_so = 68.0 - 6.3 - 7.0
    for a in (22.5, -22.5, 90.0, -90.0, 157.5, -157.5):
        r_use = r_so + (6.0 if abs(a) == 90.0 else 0.0)
        sx = r_use * math.cos(math.radians(a))
        sy = r_use * math.sin(math.radians(a))
        shapes.append(bd.Pos(sx, sy, z_body + 4.0) * so)

    # 6 legs at [45, 0, -45, 135, 180, -135] deg in clean standing pose
    r_piv = 68.0
    l_c, l_f = 32.0, 62.0
    femur_pitch = -14.0  # slight upward pitch in local XZ
    tibia_pitch = 16.0   # slight outward splay
    z_mid = z_body + 17.0
    for ang in (45.0, 0.0, -45.0, 135.0, 180.0, -135.0):
        rad = math.radians(ang)
        px = r_piv * math.cos(rad)
        py = r_piv * math.sin(rad)
        leg_base = bd.Pos(px, py, z_mid) * bd.Rot(0, 0, ang)
        shapes.append(leg_base * coxa)
        femur_pose = leg_base * bd.Pos(l_c, 0, 0) * bd.Rot(0, femur_pitch, 0)
        shapes.append(femur_pose * femur)
        tibia_pose = femur_pose * bd.Pos(l_f, 0, 0) * bd.Rot(0, tibia_pitch, 0)
        shapes.append(tibia_pose * tibia)

    return bd.Compound(shapes)


def build_compound_for_spec(spec: SheetSpec) -> bd.Shape:
    if spec.compound_kind == "assembly_mini":
        return build_posed_mini_assembly()
    if spec.compound_kind == "mini_coxa_femur":
        c = _load_step("HEX_MINI_04_Coxa_Bracket_x6")
        f = _load_step("HEX_MINI_05_Femur_Link_x6")
        return bd.Compound([c, bd.Pos(48.0, 0, 0) * f])
    if spec.compound_kind == "mini_tibia_head":
        t = _load_step("HEX_MINI_06_Tibia_Leg_x6")
        so = _load_step("HEX_MINI_03_Chassis_Standoff_x6")
        h = _load_step("HEX_MINI_07_Front_Sensor_Head")
        # Lay tibia along X for clean wide orthographic layout
        t_flat = bd.Rot(0, -90, 0) * t
        return bd.Compound([t_flat, bd.Pos(118.0, 0, 0) * so, bd.Pos(148.0, 0, -14.0) * h])
    if spec.compound_kind == "heavy_tibia_head":
        t = _load_step("HEX_HEAVY_06_Tibia_Leg_x6")
        so = _load_step("HEX_HEAVY_03_Chassis_Standoff_x6")
        h = _load_step("HEX_HEAVY_07_Front_Sensor_Head")
        t_flat = bd.Rot(0, -90, 0) * t
        return bd.Compound([t_flat, bd.Pos(178.0, 0, 0) * so, bd.Pos(214.0, 0, -18.0) * h])
    assert spec.step_name is not None
    return _load_step(spec.step_name)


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
        bd.Pos(x1 + pad, y2 + 11.2) * bd.Text(spec.title, 3.2, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y1 + 15.8) * bd.Text(spec.sub_title, 2.55, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y1 + 6.5) * bd.Text(f"MATERIALE: {spec.material}", 2.15, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y0 + 17.5) * bd.Text("DRAWING NUMBER:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y0 + 8.5) * bd.Text(spec.code, 2.7, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x2 + pad, y0 + 17.5) * bd.Text("SHEET:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x2 + pad, y0 + 8.5) * bd.Text(f"ARK {spec.sheet_num} / {TOTAL_SHEETS}", 2.9, align=(bd.Align.MIN, bd.Align.CENTER)),
    ]

    return bd.Compound([frame, ticks, box_frame, proj_symbol] + grid_shapes + tb_texts)


def generate_single_sheet(spec: SheetSpec) -> Path:
    raw_shape = build_compound_for_spec(spec)
    bb = raw_shape.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z
    centered = bd.Pos(-bb.center().X, -bb.center().Y, -bb.center().Z) * raw_shape

    s_ortho, s_side, scale_str = compute_optimal_scales(dx, dy, dz)
    td = build_a3_title_block(spec, scale_str=scale_str)
    draft = bd.Draft(font_size=3.2, decimal_precision=1, display_units=False)

    # 4 exact OpenCASCADE HLRBRep_Algo projections
    v_top, h_top = centered.project_to_viewport((0, 0, 1000), viewport_up=(0, 1, 0), look_at=(0, 0, 0))
    v_frt, h_frt = centered.project_to_viewport((0, -1000, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_sid, h_sid = centered.project_to_viewport((1000, 0, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_iso, _ = centered.project_to_viewport((820, -760, 620), viewport_up=(0, 0, 1), look_at=(0, 0, 0))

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

    print("=" * 98)
    print("AAMS Pakke 6: 18-DOF Hexapod Robot — ISO A3 Vektor-CAD Tegningsgenerator (10 ark)")
    print("=" * 98)

    svg_names: list[str] = []
    for spec in SHEETS:
        generate_single_sheet(spec)
        svg_names.append(f"{spec.filename_stem}.svg")

    combined_typ = SVG_DIR / "combined_10_sheets.typ"
    pages = ['#set page(paper: "a3", flipped: true, margin: 3mm)\n']
    for idx, s_name in enumerate(svg_names):
        if idx > 0:
            pages.append("#pagebreak()\n")
        pages.append(f'#align(center + horizon, image("{s_name}", width: 100%, height: 100%, fit: "contain"))\n')
    combined_typ.write_text("".join(pages), encoding="utf-8")

    combined_pdf = PDF_DIR / "AAMS_Hexapod_18DOF_Tegningssaet_Komplet.pdf"
    subprocess.run(["typst", "compile", str(combined_typ), str(combined_pdf)], check=True)
    combined_typ.unlink(missing_ok=True)

    print("-" * 98)
    print(f"Færdig! Samlet {TOTAL_SHEETS}-arks ISO A3 vektor-CAD PDF gemt i: {combined_pdf}")


if __name__ == "__main__":
    main()
