#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 7: 6-DOF Stewart Platform (Industriel Hexapod — 6-RUS & 6-UPS)
100% Ren OpenCASCADE B-Rep Vektor-CAD ISO A3 Tegningsgenerator
==============================================================================
Genererer 9 ISO A3 landskabs-tekniske tegninger (vektor-SVG, AutoCAD DXF og
vektor-PDF via Typst) + samlet 9-siders PDF:
  - AAMS-STW-ASM-00_6DOF_Kinematik          (Ark 1/9)
  - AAMS-STW-UNIT-01 .. AAMS-STW-UNIT-08    (Ark 2..9/9)
  - AAMS_Stewart_Hexapod_6DOF_Tegningssaet_Komplet.pdf (9 sider, ISO A3)
"""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import build123d as bd
from generate_stewart_occt_cad import DELTA_Z, LOWER_PIVOT_Z, TOP_UNDERSIDE_Z

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
PDF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_pdf"
SVG_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "svg"
DXF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "dxf"

TOTAL_SHEETS = 9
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
    cad_notes: list[str] = field(default_factory=list)


SHEETS: list[SheetSpec] = [
    SheetSpec(
        sheet_num=1,
        code="AAMS-STW-ASM-00",
        filename_stem="AAMS-STW-ASM-00_6DOF_Kinematik",
        title="AAMS PAKKE 7: 6-DOF STEWART PLATFORM",
        sub_title="Industriel Hexapod (PI-Geometri) — 6-UPS Lineær & 6-RUS Servo Kinematik",
        step_name=None,
        material="PETG / PLA+ / 6x MG996R el. 6x Lineær Aktuator + ESP32",
        compound_kind="assembly_stewart",
        cad_notes=[
            "AAMS PAKKE 7 — 6-DOF STEWART PLATFORM (REV A) — KINEMATIK & KONFIGURATIONER:",
            "1. BASE ANKRE (R_BASE = 92,0 mm): 3 klynger (0°, 120°, 240°) ± 11,0° -> [-11°, +11°, 109°, 131°, 229°, 251°]",
            "2. PLATFORM ANKRE (R_PLAT = 72,0 mm): 3 klynger (60°, 180°, 300°) ± 14,0° -> [46°, 74°, 166°, 194°, 286°, 314°]",
            "3. NEUTRAL 6-UPS: delta_Z = 155,0 mm mellem pivotplaner; L_neutral = 163,77 mm; topunderside Z = 202,0 mm; basepivot Z = 34,0 mm",
            "4. TO VARIANTER: 6-RUS (6x MG996R, L_crank=30 mm, L_rod=148 mm C-C) & 6-UPS (teleskopisk 130..195 mm + 12x kardanled)",
            "5. STYRING: ESP32-WROOM-32 + PCA9685 + MPU6050 6-DOF IMU (maritim bølgekompensering) + W5500 Modbus TCP",
        ],
    ),
    SheetSpec(
        sheet_num=2,
        code="AAMS-STW-UNIT-01",
        filename_stem="AAMS-STW-UNIT-01_Base_Plate",
        title="STEW_01: BASE PLATE (PI SCALLOPED)",
        sub_title="Industriel Bundplade (Ø212 x 24 mm) med 6x Ankre & Elektronikbrønd",
        step_name="STEW_01_Base_Plate",
        material="PETG (35% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "STEW_01 — INDUSTRIEL BASE PLATE (REV A):",
            "1. Ydre profil Ø212,0 mm (<= 220 mm byggeplade), højde Z = 0..24,0 mm, 3 konkave side-udskæringer (60°, 180°, 300°)",
            "2. 6x ydre M5 bord-montageører (Ø5,4 mm) samt 6x præcisions-ankerlommer i R_BASE = 92,0 mm (M4 + 2x M3)",
            "3. Forsænket central elektronikbrønd (Ø118 mm) med M2,5 bosser til ESP32 + PCA9685 + MPU6050 samt Ø127 mm dækselfals",
        ],
    ),
    SheetSpec(
        sheet_num=3,
        code="AAMS-STW-UNIT-02",
        filename_stem="AAMS-STW-UNIT-02_Top_Platform",
        title="STEW_02: TOP PLATFORM (OPTICAL DECK)",
        sub_title="Scalloped Topbord (Ø176 x 16 mm) med Ø50 mm Gennemføring & M3/M4 Ring",
        step_name="STEW_02_Top_Platform",
        material="PETG (35% Gyroid, 4 vægge, 0% support)",
        cad_notes=[
            "STEW_02 — TOP PLATFORM / OPTICAL PAYLOAD DECK (REV A):",
            "1. Ydre profil Ø176,0 mm, højde Z = 0..16,0 mm, 3 konkave side-udskæringer (0°, 120°, 240° — 60° forskudt ift. base)",
            "2. Centralt Ø50,0 mm gennemgående hul + optisk breadboard-hulring (8x M4 i R=36 mm, 12x M3 i R=52 mm)",
            "3. 6x underside ankerpunkter i R_PLAT = 72,0 mm ([46°, 74°, 166°, 194°, 286°, 314°]) med forsænket M4 + 2x M3",
        ],
    ),
    SheetSpec(
        sheet_num=4,
        code="AAMS-STW-UNIT-03",
        filename_stem="AAMS-STW-UNIT-03_Servo_Crank_Arm",
        title="STEW_03: 6-RUS SERVO CRANK ARM (x6)",
        sub_title="Servo-Krumtaparm (L_CRANK = 30,0 mm C-C) med boltet 25T aluminiumhorn & M3 Kugleledsøre",
        step_name="STEW_03_Servo_Crank_Arm_x6",
        material="PETG (40% Gyroid, 4 vægge, 0% support, print x6)",
        cad_notes=[
            "STEW_03 — 6-RUS SERVO CRANK ARM (PRINT x6):",
            "1. Lokalt koordinatsystem: Metalhornets rotationsakse i (0, 0, 0), M3 kugleledsøre i (+30,0, 0, 0) langs +X (L_CRANK = 30,0 mm C-C)",
            "2. Fladt Ø25 mm sæde; 4x Ø3,2 mm M3 på Ø16 mm BCD ved 45/135/225/315°; Ø7,4 mm centerfrigang; separat 25T aluminiumhorn",
            "3. Printer helt fladt på Z = 0 med 0% support for maksimal bøjningsstivhed under dynamisk bølgekompensering",
        ],
    ),
    SheetSpec(
        sheet_num=5,
        code="AAMS-STW-UNIT-04",
        filename_stem="AAMS-STW-UNIT-04_RUS_Strut_Rod",
        title="STEW_04: 6-RUS STRUT ROD (x6)",
        sub_title="Oktogonal Forbindelsesstang (L = 116,0 mm -> 148,0 mm C-C med 2x POS3)",
        step_name="STEW_04_RUS_Strut_Rod_x6",
        material="PETG (40% Gyroid, 4 vægge, 0% support, print x6 liggende)",
        cad_notes=[
            "STEW_04 — 6-RUS FORBINDELSESSTANG (PRINT x6):",
            "1. Lokalt koordinatsystem: Kinematisk akse langs +Z fra Z = 0,0 til Z = 116,0 mm (roteres RY=90° fladt i .3mf-plade)",
            "2. Ø4,2 x 10,0 mm boringer til M3 heat-set gevindindsatser i begge ender -> giver 148,0 mm C-C med 2x POS3 kugleled",
            "3. Oktogonalt tværsnit (NV 9,0 mm) med forstærket midterkrave til finjustering og 0% support ved liggende FDM-print",
        ],
    ),
    SheetSpec(
        sheet_num=6,
        code="AAMS-STW-UNIT-05",
        filename_stem="AAMS-STW-UNIT-05_UPS_Actuator_Cylinder",
        title="STEW_05: 6-UPS ACTUATOR CYLINDER (x6)",
        sub_title="PI-Type Teleskopisk Ydercylinder (Ø26 x 92 mm) med Side-Kabelforskruning",
        step_name="STEW_05_UPS_Actuator_Cylinder_x6",
        material="PETG (35% Gyroid, 4 vægge, 0% support, print x6 stående)",
        cad_notes=[
            "STEW_05 — 6-UPS TELESKOPISK YDERCYLINDER (PRINT x6):",
            "1. Lokalt koordinatsystem: Kinematisk akse langs +Z (Z = 0..92,0 mm), nedre kardan-montageflade ved (0, 0, 0)",
            "2. Trindelt Ø26,0 mm yderkrop med 3 PI-køleriller, præcisions Ø18,6 mm indvendig føring til STEW_06 stempel",
            "3. Side-kabelboss i +X ved Z = 18,0 mm (Ø5,0 mm gennemføring) med 45° selvbærende understøtning (0% support)",
        ],
    ),
    SheetSpec(
        sheet_num=7,
        code="AAMS-STW-UNIT-06",
        filename_stem="AAMS-STW-UNIT-06_UPS_Actuator_Piston",
        title="STEW_06: 6-UPS ACTUATOR PISTON (x6)",
        sub_title="Teleskopisk Inderstempel (Ø18 x 82 mm) med Øvre Kardan-Øje (M3)",
        step_name="STEW_06_UPS_Actuator_Piston_x6",
        material="PETG (35% Gyroid, 4 vægge, 0% support, print x6 stående)",
        cad_notes=[
            "STEW_06 — 6-UPS TELESKOPISK STEMPELSTANG (PRINT x6):",
            "1. Lokalt koordinatsystem: Kinematisk akse langs +Z (Z = 0..82,0 mm), Ø18,0 mm føringsmuffe (Z = 0..56 mm)",
            "2. Konisk overgang (Z = 56..66 mm) til 7,6 mm tyk clevis-tunge med Ø3,2 mm M3 krydspind-boring i Z = 76,0 mm",
            "3. Indvendig Ø10,4 x 52 mm føringsboring til gevindspindel/lineær driver · Printer stående på Z = 0 med 0% support",
        ],
    ),
    SheetSpec(
        sheet_num=8,
        code="AAMS-STW-UNIT-07",
        filename_stem="AAMS-STW-UNIT-07_Universal_Joint_Clevis",
        title="STEW_07: UNIVERSAL JOINT CLEVIS (x12)",
        sub_title="Kompakt Kardan-Gaffel (22 x 18 x 20 mm) med M3 Krydspind (Top & Bund)",
        step_name="STEW_07_Universal_Joint_Clevis_x12",
        material="PETG (40% Gyroid, 4 vægge, 0% support, print x12)",
        cad_notes=[
            "STEW_07 — KARDANLED-GAFFEL / UNIVERSAL JOINT CLEVIS (PRINT x12):",
            "1. Ydre mål 22,0 x 18,0 x 20,0 mm, bundmontage på Z = 0 med central Ø4,3 mm (M4) + 2x Ø3,2 mm (M3) låsehuller",
            "2. 8,2 mm center-slids mellem gaflerne (passer præcist til STEW_06 7,6 mm tunge) med Ø3,3 mm M3 krydspind i Z = 13,0 mm",
            "3. Anvendes 12 stk. på 6-UPS varianten (6 nedre i STEW_01 ankerlommer + 6 øvre under STEW_02 topplatform)",
        ],
    ),
    SheetSpec(
        sheet_num=9,
        code="AAMS-STW-UNIT-08",
        filename_stem="AAMS-STW-UNIT-08_Base_Electronics_Cover",
        title="STEW_08: BASE ELECTRONICS COVER",
        sub_title="Ventileret Elektronikdæksel (Ø126 x 6 mm) til ESP32 + PCA9685 + W5500",
        step_name="STEW_08_Base_Electronics_Cover",
        material="PLA+ (25% Gyroid, 3 vægge, 0% support)",
        cad_notes=[
            "STEW_08 — VENTILERET ELEKTRONIKDÆKSEL (REV A):",
            "1. Ø126,0 x 6,0 mm dæksel der falder planforsænket ned i STEW_01 Ø127,0 mm fals (Z = 18..24 mm)",
            "2. 6x M3 skruehuller i R = 59,0 mm (30°, 90°, 150°, 210°, 270°, 330°) matcher de 6 gevindbosser i basen",
            "3. 12x radiale køleslidser for passiv køling af 5 V / 10 A strømforsyning & ESP32 + central Ø16,0 mm kabelgennemføring",
        ],
    ),
]


def _load_step(name: str) -> bd.Shape:
    return bd.import_step(str(STEP_DIR / f"{name}.step"))


def build_posed_stewart_assembly() -> bd.Compound:
    """Posed 6-DOF Stewart Platform (6-UPS neutral pose, H = 155 mm) for Sheet 1."""
    base = _load_step("STEW_01_Base_Plate")
    top = _load_step("STEW_02_Top_Platform")
    cov = _load_step("STEW_08_Base_Electronics_Cover")
    cyl = _load_step("STEW_05_UPS_Actuator_Cylinder_x6")
    pist = _load_step("STEW_06_UPS_Actuator_Piston_x6")
    clev = _load_step("STEW_07_Universal_Joint_Clevis_x12")

    h_neutral = TOP_UNDERSIDE_Z  # 202 mm; pivot delta_Z = 155 mm from YAML
    r_base = 92.0
    r_plat = 72.0
    base_angles = [-11.0, 11.0, 109.0, 131.0, 229.0, 251.0]
    plat_angles = [46.0, 74.0, 166.0, 194.0, 286.0, 314.0]
    # Exact geometric pairing: B0(-11)->P5(314), B1(11)->P0(46), B2(109)->P1(74), ...
    pair_map = [(0, 5), (1, 0), (2, 1), (3, 2), (4, 3), (5, 4)]

    shapes: list[bd.Shape] = [
        base,
        bd.Pos(0.0, 0.0, 18.0) * cov,
        bd.Pos(0.0, 0.0, h_neutral) * top,
    ]

    for b_idx, p_idx in pair_map:
        ba = base_angles[b_idx]
        pa = plat_angles[p_idx]
        bx, by = r_base * math.cos(math.radians(ba)), r_base * math.sin(math.radians(ba))
        px, py = r_plat * math.cos(math.radians(pa)), r_plat * math.sin(math.radians(pa))

        # Lower clevis seated in STEW_01 pocket (Z = 21 mm)
        shapes.append(bd.Location((bx, by, 21.0), (0, 0, ba)) * clev)
        # Upper clevis mounted upside-down under STEW_02 (Z = h_neutral)
        shapes.append(bd.Location((px, py, h_neutral), (180, 0, pa)) * clev)

        # Telescopic actuator vector between clevis pivot pins (Z = 34 mm -> Z = h_neutral - 13 mm)
        p_bot = bd.Vector(bx, by, LOWER_PIVOT_Z)
        p_top = bd.Vector(px, py, h_neutral - 13.0)
        vec = p_top - p_bot
        dist = vec.length
        u_dir = vec.normalized()

        # Cylinder starts at lower pivot along u_dir
        loc_cyl = bd.Location(bd.Plane(origin=p_bot, z_dir=u_dir))
        shapes.append(loc_cyl * cyl)

        # Piston positioned so its upper eye (Z = 76 mm) lands at p_top
        p_pist_origin = p_bot + u_dir * (dist - 76.0)
        loc_pist = bd.Location(bd.Plane(origin=p_pist_origin, z_dir=u_dir))
        shapes.append(loc_pist * pist)

    return bd.Compound(shapes)


def build_compound_for_spec(spec: SheetSpec) -> bd.Shape:
    if spec.compound_kind == "assembly_stewart":
        return build_posed_stewart_assembly()
    assert spec.step_name is not None
    shape = _load_step(spec.step_name)
    # Lay slender vertical rods/cylinders horizontally along X for spacious orthographic layout?
    # Keep true CAD orientation for parts, except STEW_04 (116 mm tall, 10.35 mm wide) -> lay along X for readability
    if spec.step_name == "STEW_04_RUS_Strut_Rod_x6":
        return bd.Rot(0, 90, 0) * shape
    return shape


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
    print("AAMS Pakke 7: 6-DOF Stewart Platform — ISO A3 Vektor-CAD Tegningsgenerator (9 ark)")
    print("=" * 98)

    svg_names: list[str] = []
    for spec in SHEETS:
        generate_single_sheet(spec)
        svg_names.append(f"{spec.filename_stem}.svg")

    combined_typ = SVG_DIR / "combined_9_sheets.typ"
    pages = ['#set page(paper: "a3", flipped: true, margin: 3mm)\n']
    for idx, s_name in enumerate(svg_names):
        if idx > 0:
            pages.append("#pagebreak()\n")
        pages.append(f'#align(center + horizon, image("{s_name}", width: 100%, height: 100%, fit: "contain"))\n')
    combined_typ.write_text("".join(pages), encoding="utf-8")

    combined_pdf = PDF_DIR / "AAMS_Stewart_Hexapod_6DOF_Tegningssaet_Komplet.pdf"
    subprocess.run(["typst", "compile", str(combined_typ), str(combined_pdf)], check=True)
    combined_typ.unlink(missing_ok=True)

    print("-" * 98)
    print(f"Færdig! Samlet {TOTAL_SHEETS}-arks ISO A3 vektor-CAD PDF gemt i: {combined_pdf}")


if __name__ == "__main__":
    main()
