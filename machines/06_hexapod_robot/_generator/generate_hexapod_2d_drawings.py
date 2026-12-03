#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6: 18-DOF Hexapod Robot (Kompakt 18x MG90S + Heavy 18x MG996R)
100% Ren OpenCASCADE B-Rep Vektor-CAD ISO A3 Tegningsgenerator
==============================================================================
Genererer 16 ISO A3 landskabs-tekniske tegninger (vektor-SVG, AutoCAD DXF og
vektor-PDF via Typst) + samlet 16-siders PDF:
  - AAMS-HEX-ASM-00_Kompakt_vs_Heavy_Kinematik (Ark 1/16)
  - AAMS-HEX-MINI-01 .. AAMS-HEX-MINI-04       (Ark 2..5/16)
  - AAMS-HEX-HEAVY-01 .. AAMS-HEX-HEAVY-05     (Ark 6..10/16)
  - AAMS-HEX-CAR-01 .. AAMS-HEX-CAR-04         (Ark 11..14/16) Carrier 3:1 variantark (issue #18)
  - AAMS-HEX-TANK-01 .. AAMS-HEX-TANK-02       (Ark 15..16/16) Tank T8 variantark (issue #18)
  - AAMS_Hexapod_18DOF_Tegningssaet_Komplet.pdf (16 sider, ISO A3)

Variantarkene bruger et ISO 128 "detail"-layout: stort planbillede, opstalt, sidebillede og
isometri af de eksakte OpenCASCADE HLR-projektioner + funktionsmål placeret fra model-
koordinater (lejer, aksler, tandhjulscentre, T8, chassis, monteringsmønstre, delte tibiae),
ISO 128-20 linjetyper (04.1 lang-streg-prik centerlinjer, 02.1 skjulte kanter).
"""

from __future__ import annotations

import math
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import build123d as bd

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
CAD_DIR = ROOT_DIR / "03_cad_and_drawings"
STEP_DIR = CAD_DIR / "step"
PDF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_pdf"
SVG_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "svg"
DXF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "dxf"

TOTAL_SHEETS = 16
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
class Ann:
    """Feature annotation placed from MODEL coordinates (mm) onto one projected view.

    kind:
      "dim"   : linear/aligned dimension between pts[0] and pts[1] (offset = paper mm)
      "cl"    : ISO 128 04.1 centre line between pts[0] and pts[1] (extended 3 mm)
      "pcd"   : centre-line circle/arc, centre pts[0], radius r, in plane normal to `axis`
      "cross" : centre mark at pts[0] (half-size r paper mm)
      "lead"  : leader with arrowhead from pts[0] to text at paper offset `txt` (dx, dy)
    """

    kind: str
    view: str  # "top" | "front" | "side"
    pts: tuple[tuple[float, float, float], ...]
    label: str = ""
    offset: float = 8.0
    r: float = 0.0
    axis: str = "z"
    a0: float = 0.0
    a1: float = 360.0
    txt: tuple[float, float] = (12.0, 8.0)
    place: object = None  # optional bd.Location of the part inside the sheet compound


def P(x: float, y: float, z: float = 0.0) -> tuple[float, float, float]:
    return (x, y, z)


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
    layout: str = "standard"  # "standard" (Ark 1-10) | "detail" (Carrier/Tank variant sheets)
    sheet_rot: object = None  # optional bd.Location applied to the whole compound before projection
    annotations: list[Ann] = field(default_factory=list)
    tech_data: list[str] = field(default_factory=list)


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
            "5. Printbarhed: Alle 14 dele er 100% vandtætte B-Rep, 0% support, og passer på Prusa MK4 250x210 mm (X[5,245] Y[5,205])",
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
            "1. Maks. ydre diameter 211,0 mm (<= 212 mm) — printes fladt i ét stykke på Prusa MK4 250x210 mm (5 mm brim)!",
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



# ==============================================================================
# ISSUE #18: CARRIER 3:1 & TANK T8 VARIANT SHEETS (Ark 11..16)
# ==============================================================================
# Shared placements (used by BOTH the sheet compounds and the feature annotations)
C_PINION = (27.0, 0.0, 33.749074)  # MG996R 14T pinion axis in Coxa-Box frame (C = 42.000 mm to femur pivot)
C_FEMUR = (52.0, 0.0, 0.0)  # 42T femur pivot (2x 608ZZ, Ø8 shaft) in Coxa-Box frame
LOC_PINION = bd.Pos(*C_PINION) * bd.Rot(90, 0, 0) * bd.Pos(0, 0, -5.0)
LOC_FEMUR = bd.Pos(*C_FEMUR)
ROT_XZ_TO_TOP = bd.Rot(-90, 0, 0)  # model X-Z plane -> drawing plan view (X, Y)
LOC_TIB_06A = bd.Pos(0.0, 0.0, 0.0)
LOC_TIB_06B = bd.Pos(60.0, 0.0, 0.0)
LOC_TIB_275 = bd.Pos(120.0, 0.0, 0.0)
ROT_TIBIA = bd.Rot(0, 0, -90) * bd.Rot(-90, 0, 0)  # (x, y, z) -> (z, -x, -y): tibia length horizontal
LOC_TANK_ENDCAP = bd.Pos(0.0, -50.0, 0.0)
LOC_TANK_ARM = bd.Pos(0.0, 70.0, 0.0)
LOC_TANK_SLIDER = bd.Pos(0.0, -40.0, 0.0) * bd.Rot(-90, 0, 0)  # slider X-Z (T8 axis) -> plan view


def _polar(r: float, deg: float, z: float = 0.0) -> tuple[float, float, float]:
    return (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)), z)


_SEAM_U = (math.cos(math.radians(105.0)), math.sin(math.radians(105.0)))
_SEAM_N = (-_SEAM_U[1], _SEAM_U[0])

SHEETS += [
    SheetSpec(
        sheet_num=11,
        code="AAMS-HEX-CAR-01",
        filename_stem="AAMS-HEX-CAR-01_Carrier_Chassis_Arc_120deg",
        title="HEX_CARRIER_01: CHASSIS ARC 120° (CARRIER 3:1)",
        sub_title="Åben Ø344 mm Chassisring (3x 120° buer) · Coxa-pivoter R158 · Delta/Belly M5-mønster",
        step_name="carrier_3to1/step/HEX_CARRIER_01_Chassis_Arc_120deg_x3",
        material="PETG (30% Gyroid, 4 vægge, 0% support, print x3 · MK4 roteret 68°)",
        layout="detail",
        annotations=[
            *[Ann("cl", "top", (P(0, 0, 14), _polar(184.0, a, 14))) for a in (0.0, 30.0, 60.0, 90.0, 120.0)],
            Ann("pcd", "top", (P(0, 0, 14),), r=132.0, a0=0.0, a1=120.0),
            Ann("pcd", "top", (P(0, 0, 14),), r=158.0, a0=-4.0, a1=124.0),
            Ann("pcd", "top", (P(0, 0, 14),), r=125.0, a0=50.0, a1=70.0),
            Ann("pcd", "top", (P(0, 0, 14),), r=98.5, a0=52.0, a1=68.0),
            Ann("cross", "top", (P(0, 0, 14),), r=3.0),
            Ann("dim", "top", (P(0, 0, 14), _polar(132.0, 105.0, 14)), "R 132,0 (R_inner)", offset=0.0),
            Ann("dim", "top", (P(0, 0, 14), _polar(172.0, 15.0, 14)), "R 172,0 (R_outer)", offset=0.0),
            Ann("lead", "top", (_polar(158.0, 30.0, 14),), "Coxa-pivot 1 · R 158,0 @ 30° · MG996R 40,7x20,4 + 4x Ø3,2", txt=(14.0, 18.0)),
            Ann("lead", "top", (_polar(158.0, 90.0, 14),), "Coxa-pivot 2 · R 158,0 @ 90°", txt=(-16.0, 12.0)),
            Ann("lead", "top", (_polar(125.0, 60.0, 14),), "M5 Ø5,4 Delta drop-standoff · R 125,0 @ 60° (Ø24 pude)", txt=(26.0, 34.0)),
            Ann("lead", "top", (_polar(98.5, 60.0, 14),), "M5 Ø5,4 Belly-Adapter · R 98,5 @ 60° (Ø16 pude)", txt=(-12.0, -26.0)),
            Ann("lead", "top", (_polar(152.0, 4.0, 14),), "M4 Ø4,4 stropplade · R 152 @ 4°/116°", txt=(18.0, -8.0)),
            Ann("lead", "front", (P(124.0, 0, 7.0),), "M4 Ø4,4 vandret samlebolt i sømøre (0°/120°)", txt=(20.0, -10.0)),
        ],
        cad_notes=[
            "HEX_CARRIER_01 — CHASSIS ARC 120° (CARRIER 3:1 v2, PRINT x3):",
            "1. Ringgeometri: R_inner = 132,0 · R_pivot = 158,0 · R_outer = 172,0 mm · H = 14,0 mm · 3 buer -> Ø344 mm ring",
            "2. 2x tangentielle MG996R coxa-lommer pr. bue ved 30° og 90° (R_pivot = 158,0) -> 6 ben @ 30/90/150/210/270/330°",
            "3. Indadgående flig ved 60°: M5 Delta drop-standoff (R 125,0) + M5 Belly-Adapter (R 98,5) -> Z_CHASSIS = 330 mm",
            "4. Sømme 0°/120°: M4 vandrette ørebolte (R 124) + M4 lodrette stropplade-huller (R 152 @ 4°/116°)",
        ],
        tech_data=[
            "TEKNISKE DATA — CHASSIS (CARRIER 3:1):",
            "Ring: Ø264 åben centerring / Ø344 ydre · H 14,0 mm · 3x 120° buer",
            "Coxa-pivot PCD Ø316,0 (R 158,0) · 6 ben @ 30°+60°·k",
            "Monteringsmønster: 3x M5 R 125,0 (Delta) + 3x M5 R 98,5 (Belly)",
            "Stående højde Z_CHASSIS = 330 mm (Lc 52 / Lf 115 / Lt 275)",
            "MK4: 236,4 x 195,9 mm @ 68° inden for X[5,245] Y[5,205]",
        ],
    ),
    SheetSpec(
        sheet_num=12,
        code="AAMS-HEX-CAR-02",
        filename_stem="AAMS-HEX-CAR-02_Carrier_Belly_Adapter_Split",
        title="HEX_CARRIER_02/02a-c: BELLY ADAPTER Ø212 + MK4 SPLIT",
        sub_title="Stewart/6-DOF Monteringsmønster (6x M5 R98,5) · Delt Langs 105°/285° · 4x M4 Splejsebånd",
        step_name="carrier_3to1/step/HEX_CARRIER_02_Belly_Adapter_Delta_6DOF",
        material="PETG (30% Gyroid, 4 vægge, 0% support · 2 halvdele + 4x strop 26x10x4)",
        layout="detail",
        annotations=[
            Ann("pcd", "top", (P(0, 0, 12),), r=98.5),
            Ann("cross", "top", (P(0, 0, 12),), r=3.0),
            Ann("cl", "top", ((-118.0 * _SEAM_U[0], -118.0 * _SEAM_U[1], 12.0), (118.0 * _SEAM_U[0], 118.0 * _SEAM_U[1], 12.0))),
            Ann("lead", "top", ((112.0 * _SEAM_U[0], 112.0 * _SEAM_U[1], 12.0),), "SNIT A|B 105°/285° (MK4 #17: 2x 212x106 mm)", txt=(-10.0, 10.0)),
            Ann("lead", "top", (_polar(98.5, 29.0, 12),), "6x M5 Ø5,4 Stewart STEW_01 · PCD Ø197,0 @ ±29/91/149/211/269°", txt=(14.0, 26.0)),
            Ann("lead", "top", (_polar(98.5, 180.0, 12),), "3x M5 Ø5,4 Chassis-Arc @ 60/180/300°", txt=(-14.0, -30.0)),
            Ann("lead", "top", ((99.0 * _SEAM_U[0] + 7.5 * _SEAM_N[0], 99.0 * _SEAM_U[1] + 7.5 * _SEAM_N[1], 12.0),),
                "8x M4 Ø4,4 splejsning (R 99 / R 26, ±7,5 fra søm)", txt=(-34.0, 16.0)),
            Ann("lead", "top", (P(24.0, 24.0, 12),), "4x M4 Ø4,4 universal □48,0", txt=(46.0, 14.0)),
            Ann("lead", "top", (P(65.5, 33.0, 12),), "10x M3 Ø3,2 Pakke 1 6-DOF MB2/MB3", txt=(30.0, 2.0)),
            Ann("lead", "top", (P(0.0, -18.0, 12),), "Ø36,0 kabelport", txt=(36.0, -36.0)),
            Ann("dim", "top", (P(-24.0, -24.0, 12), P(24.0, -24.0, 12)), "48,0", offset=-5.0),
            Ann("dim", "front", (P(106.0, 0, 0), P(106.0, 0, 8.0)), "8,0", offset=-6.0),
        ],
        cad_notes=[
            "HEX_CARRIER_02 — UNIVERSAL BELLY / STEWART ADAPTER Ø212 mm (TOP-MONTERET STEWART, Z = 330 mm):",
            "1. 6x M5 Ø5,4 Stewart STEW_01 på PCD Ø197,0 (R 98,5) @ -29/29/91/149/211/269° · 3x M5 chassis @ 60/180/300°",
            "2. 10x M3 Ø3,2 Pakke 1 6-DOF MB2/MB3 bosser + 4x M4 □48,0 + Ø36 central kabelport · 8,0 base + 4,0 ribber",
            "3. MK4-split (#17): Ø212 passer ikke 240x200 i nogen rotation -> 02a/02b halvskiver langs 105°/285°",
            "4. 4x HEX_CARRIER_02c splejsebånd 26x10x4 (Z 8..12, flugter med ribber) + 8x M4x16 + M4 nyloc",
        ],
        tech_data=[
            "TEKNISKE DATA — MONTERINGSMØNSTER:",
            "Stewart bolt circle: 6x M5 · PCD Ø197,0 · 60° parvis ±29°",
            "Søm-frigang: M5 Stewart 24-27 mm · M3 boss 10,3 mm · M4 17,0 mm",
            "02a/02b: 212,0 x 106,0 x 12,0 mm · ΣV = 195 293 mm³ (fuld: 195 281)",
            "02c: 26 x 10 x 4 mm, 2x Ø4,4 c/c 15,0 · 0,000 mm³ kollision",
            "Monteringsplan: Z = 330 mm (top af chassis) · H_Stewart_max 201 mm",
        ],
    ),
    SheetSpec(
        sheet_num=13,
        code="AAMS-HEX-CAR-03",
        filename_stem="AAMS-HEX-CAR-03_Carrier_3to1_Gear_Train_608ZZ",
        title="HEX_CARRIER_03/04/05: 3:1 GEARTRÆK & 608ZZ LEJER",
        sub_title="Coxa-Boks + 14T Pinion (m1,5) + 42T Femur-Sektor · C = 42,000 mm · 2x 608ZZ / Ø8 Aksel",
        step_name=None,
        material="PETG (40% Gyroid, 4 vægge, 0% support, print x6 hver) + 2x 608ZZ pr. ben",
        compound_kind="carrier_gear_train",
        layout="detail",
        sheet_rot=ROT_XZ_TO_TOP,
        annotations=[
            Ann("cl", "top", (P(0, 0, -18.0), P(0, 0, 52.0))),
            Ann("cl", "top", (P(-16.0, 0, 0), P(178.0, 0, 0))),
            Ann("cross", "top", (C_FEMUR,), r=4.0),
            Ann("cross", "top", (C_PINION,), r=3.0),
            Ann("cross", "top", (P(167.0, 0, 0),), r=3.0),
            Ann("pcd", "top", (C_FEMUR,), r=31.5, axis="y", a0=56.5, a1=196.5),
            Ann("pcd", "top", (C_PINION,), r=10.5, axis="y"),
            Ann("dim", "top", (C_PINION, C_FEMUR), "C = 42,000", offset=-7.0),
            Ann("dim", "top", (P(0, 0, -14.8), P(52.0, 0, -14.8)), "L_coxa 52,0", offset=7.0),
            Ann("dim", "top", (P(52.0, 0, -13.2), P(167.0, 0, -13.2)), "L_femur 115,0", offset=7.0),
            Ann("lead", "top", (C_PINION,), "14T m1,5 · Ø21,0 PCD · MG996R 25T", txt=(-26.0, 14.0)),
            Ann("lead", "top", ((52.0 + 31.5 * math.cos(math.radians(150.0)), 0.0, 31.5 * math.sin(math.radians(150.0))),),
                "42T sektor 140° · Ø63,0 PCD · i = 3:1", txt=(-40.0, 6.0)),
            Ann("lead", "top", (C_FEMUR,), "Femur-pivot Ø8 aksel · 2x 608ZZ Ø22,15x7", txt=(34.0, 20.0)),
            Ann("lead", "top", (P(0, 0, 40.0),), "Coxa-akse (Z) · M3 + 25T horn", txt=(-22.0, 8.0)),
            Ann("lead", "top", (P(167.0, 0, 0),), "Knæ-pivot (MG996R)", txt=(4.0, 18.0)),
            Ann("dim", "side", (P(52.0, 16.2, -11.075), P(52.0, 16.2, 11.075)), "Ø22,15", offset=-7.0),
            Ann("dim", "side", (P(52.0, 9.0, 11.075), P(52.0, 16.2, 11.075)), "7,2", offset=-6.0),
        ],
        cad_notes=[
            "HEX_CARRIER_03/04/05 — 3:1 GEARET FEMUR-DRIVLINJE (CARRIER 3:1 v2, PRINT x6 HVER):",
            "1. Evolvent m = 1,5 · α = 20° · Z1 = 14T (Ø21,0) / Z2 = 42T sektor 140° (Ø63,0) · i = 3,000 · b = 10,0 mm",
            "2. Akseafstand C = m·(Z1+Z2)/2 = 42,000 mm: pinion (27,0 / 33,749) -> femur-pivot (52,0 / 0) i coxa-ramme",
            "3. Femur-pivot: Ø8 stålaksel i 2x 608ZZ (Ø22,15 x 7,2 sæder i begge kinder, Ø12 frigang) · backlash 0,24 mm",
            "4. Coxa-akse Z i (0,0,0) · L_coxa = 52,0 · L_femur = 115,0 mm (knæ MG996R ved +115,0)",
        ],
        tech_data=[
            "TEKNISKE DATA — GEAR & LEJER:",
            "Pinion 14T: d = 21,0 · da = 24,0 · bore Ø3,3 + 25T horn-lomme",
            "Sektor 42T: d = 63,0 · centrum 126,53° mod pinion · 140° bue",
            "C = 42,000 mm (dx -25,000 / dz 33,749) · i = 3:1",
            "Lejer: 2x 608ZZ (8x22x7) pr. femur-pivot · sæde Ø22,15 H7",
            "Moment: 3 x MG996R 1,08 Nm = 3,24 Nm ved femur (før η)",
        ],
    ),
    SheetSpec(
        sheet_num=14,
        code="AAMS-HEX-CAR-04",
        filename_stem="AAMS-HEX-CAR-04_Carrier_Split_Tibia_275",
        title="HEX_CARRIER_06a/06b: DELT TIBIA L = 275 MM",
        sub_title="Øvre 06a (153 mm) + Nedre 06b (150 mm) · 20 mm Overlapssamling · 2x M4 c/c 10,0",
        step_name=None,
        material="PETG (40% Gyroid, 5 vægge, 0% support, print 6x 06a + 6x 06b)",
        compound_kind="carrier_split_tibia",
        layout="detail",
        sheet_rot=ROT_TIBIA,
        annotations=[
            Ann("dim", "top", (P(142.5, 0, 0), P(142.5, 0, -275.0)), "L_tibia 275,0 (knæ -> fodspids)", offset=-8.0),
            Ann("dim", "top", (P(22.5, 0, 8.0), P(22.5, 0, -145.0)), "06a: 153,0", offset=-6.0),
            Ann("dim", "top", (P(82.4, 0, -125.0), P(82.4, 0, -275.0)), "06b: 150,0", offset=-6.0),
            Ann("dim", "top", (P(122.0, 0, -125.0), P(122.0, 0, -145.0)), "20,0", offset=5.0),
            Ann("cl", "top", (P(120.0, 0, 6.0), P(120.0, 0, -279.0))),
            Ann("cross", "top", (P(120.0, 0, 0),), r=3.0),
            Ann("cross", "top", (P(132.25, 0, -130.0),), r=2.0),
            Ann("cross", "top", (P(132.25, 0, -140.0),), r=2.0),
            Ann("cross", "top", (P(12.25, 0, -130.0),), r=2.0),
            Ann("cross", "top", (P(72.25, 0, -140.0),), r=2.0),
            Ann("lead", "top", (P(132.25, 0, -135.0),), "2x M4 Ø4,3 c/c 10,0 (Z -130 / -140) + M4 nyloc"),
            Ann("lead", "top", (P(120.0, 0, 0),), "Knæ-pivot M3 + 25T horn (0,0,0)"),
            Ann("lead", "top", (P(120.0, 0, -275.0),), "Fodspids Z = -275,0"),
            Ann("lead", "top", (P(10.0, 0, -135.0),), "06a overlap: Y -7..0 (flad -Y på pladen)"),
            Ann("lead", "top", (P(70.0, 0, -135.0),), "06b overlap: Y 0..+7 (flad +Y på pladen)"),
            Ann("lead", "side", (P(120.0, 7.0, -135.0),), "t = 14,0 = 2 x 7,0 i overlap", txt=(8.0, -14.0)),
        ],
        cad_notes=[
            "HEX_CARRIER_06a / 06b — DELT 275 mm TIBIA (CARRIER 3:1 v2):",
            "1. Samlet L_tibia = 275,0 mm fra knæ-pivot (0,0,0) til fodspids (0,0,-275,0) · tykkelse 14,0 mm (Y ±7,0)",
            "2. 06a øvre: Z +8,0..-145,0 (153,0 mm) · beholder Y -7..0 i overlap · flad -Y side på pladen",
            "3. 06b nedre: Z -125,0..-275,0 (150,0 mm) · beholder Y 0..+7 i overlap · flad +Y side på pladen",
            "4. Overlap Z -125..-145 (20,0 mm, 0,15 mm samlingsspalte) · 2x M4 Ø4,3 c/c 10,0 ved X = 12,25",
        ],
        tech_data=[
            "TEKNISKE DATA — DELT TIBIA:",
            "Del: 06a 31,0 x 153,0 x 14 · 06b 28,4 x 150,0 x 14 mm",
            "Samling: 20 mm lap-joint, 2x M4x16 + nyloc, 7+7 mm",
            "MK4 Plade 4: 3x 06a + 3x 06b (print 2x) · 198,2 x 153,0 mm",
            "Kinematik: Lc 52 / Lf 115 / Lt 275 -> Z_CHASSIS 330 mm",
            "Fodspids: afrundet R 2 · ingen support",
        ],
    ),
    SheetSpec(
        sheet_num=15,
        code="AAMS-HEX-TANK-01",
        filename_stem="AAMS-HEX-TANK-01_Z_Tower_T8_608ZZ_EndCap",
        title="HEX_TANK_01/01b: Z-TÅRN NEMA 17 & 608ZZ ENDEKAPPE",
        sub_title="T8x2 Leadscrew-Akse X = +26,0 · NEMA 17 □31,0 · 2020 V-Slot · 608ZZ Bundleje",
        step_name=None,
        material="PETG (40% Gyroid, 5 vægge, 0% support, print x6 hver)",
        compound_kind="tank_tower_endcap",
        layout="detail",
        annotations=[
            Ann("cl", "top", (P(26.0, 26.0, 44), P(26.0, -68.0, 44)), ),
            Ann("cl", "top", (P(0.0, 26.0, 44), P(0.0, -68.0, 44))),
            Ann("dim", "top", (P(0.0, 22.0, 44), P(26.0, 22.0, 44)), "26,0", offset=-7.0),
            Ann("dim", "top", (P(10.5, -15.5, 44), P(41.5, -15.5, 44)), "□31,0", offset=9.0),
            Ann("lead", "top", (P(41.5, 15.5, 44),), "4x M3 Ø3,4 NEMA 17 □31,0", txt=(14.0, 14.0)),
            Ann("lead", "top", (P(26.0 + 11.5 * 0.7071, 11.5 * 0.7071, 44),), "Ø23,0 NEMA 17 pilot · T8x2 akse", txt=(22.0, 2.0)),
            Ann("lead", "top", (P(-5.0, 5.0, 44),), "2020 V-Slot □20,4 + M5 Ø5,4", txt=(-26.0, 18.0)),
            Ann("lead", "top", (P(26.0 + 11.075 * 0.7071, -50.0 - 11.075 * 0.7071, 18),), "608ZZ sæde Ø22,15 x 7 + Ø12 frigang", txt=(18.0, -10.0)),
            Ann("lead", "top", (P(-5.0, -55.0, 18),), "2020 bundsokkel □20,4", txt=(-26.0, -12.0)),
            Ann("dim", "front", (P(47.0, 0, 36.0), P(47.0, 0, 44.0)), "8,0", offset=-6.0),
            Ann("lead", "front", (P(-15.0, 0, 22.0),), "4x M4 Ø4,3 flange (Y ±16, Z 6/22)", txt=(-12.0, 10.0)),
            Ann("cl", "front", (P(26.0, 0, -4.0), P(26.0, 0, 48.0))),
        ],
        cad_notes=[
            "HEX_TANK_01 (Z-TÅRN) & HEX_TANK_01b (608ZZ ENDEKAPPE) — TANK T8x2 Z-BEN (PRINT x6 HVER):",
            "1. 2020 V-Slot søjle i (0,0) · T8x2 leadscrew / NEMA 17 akse i (+26,0 / 0) i begge dele (koaksial)",
            "2. Top: NEMA 17 dæk Z 36..44 (8,0 mm) · Ø23,0 pilot · 4x M3 Ø3,4 på □31,0 · 4x M4 flange mod -X (Y ±16, Z 6/22)",
            "3. Bund: 608ZZ sæde Ø22,15 x 7,0 + Ø12 frigang i (+26, 0) · 2020 sokkel □20,4 + M4 sideklemme",
            "4. Printes på hovedet (tårn) / fladt (endekappe) · 0% support",
        ],
        tech_data=[
            "TEKNISKE DATA — T8 Z-BEN:",
            "T8x2: Ø8 · stigning 2 mm/omdr. · selvlåsende (η < 50 %)",
            "NEMA 17 + TMC2209 @ 24 V · 1600 µstep/mm",
            "Leje: 608ZZ (8x22x7) nederst · NEMA-aksel øverst",
            "Akseafstand V-Slot <-> T8 = 26,0 mm (R_swing 131,0)",
            "Z-tårn 62 x 44 x 44 · endekappe 54 x 28 x 18 mm",
        ],
    ),
    SheetSpec(
        sheet_num=16,
        code="AAMS-HEX-TANK-02",
        filename_stem="AAMS-HEX-TANK-02_Foot_Slider_og_Swing_Arm",
        title="HEX_TANK_02/03: T8 FODSLÆDE & SVINGARM",
        sub_title="T8x2 Flangemøtrik · 2020 Vogn · Gummifod Z = -65 · Svingarm C-C 105,0 · 2x 608ZZ",
        step_name=None,
        material="PETG (40% Gyroid, 5 vægge, 0% support, print x6 hver)",
        compound_kind="tank_slider_arm",
        layout="detail",
        annotations=[
            Ann("dim", "top", (P(0, -21.0, 28), P(105.0, -21.0, 28)), "C-C 105,0", offset=-6.0, place=LOC_TANK_ARM),
            Ann("cross", "top", (P(0, 0, 28),), r=4.0, place=LOC_TANK_ARM),
            Ann("pcd", "top", (P(0, 0, 28),), r=7.0, place=LOC_TANK_ARM),
            Ann("lead", "top", (P(11.075 * 0.7071, 11.075 * 0.7071, 28),), "2x 608ZZ Ø22,15 (top+bund) · Ø8,6 aksel", txt=(-34.0, 16.0), place=LOC_TANK_ARM),
            Ann("lead", "top", (P(7.0 * 0.7071, -7.0 * 0.7071, 28),), "25T horn: 4x M3 Ø3,2 · PCD Ø14,0", txt=(-40.0, -18.0), place=LOC_TANK_ARM),
            Ann("lead", "top", (P(105.0, 16.0, 28),), "4x M4 Ø4,3 Y ±16 · Z 6/22 -> HEX_TANK_01", txt=(-10.0, 16.0), place=LOC_TANK_ARM),
            Ann("cl", "top", (P(26.0, 0, -68.0), P(26.0, 0, 60.0)), place=LOC_TANK_SLIDER),
            Ann("cl", "top", (P(0.0, 0, -4.0), P(0.0, 0, 60.0)), place=LOC_TANK_SLIDER),
            Ann("dim", "top", (P(-16.0, 0, 56.0), P(-16.0, 0, -65.0)), "121,0", offset=10.0, place=LOC_TANK_SLIDER),
            Ann("dim", "top", (P(0.0, 0, 56.0), P(26.0, 0, 56.0)), "26,0", offset=6.0, place=LOC_TANK_SLIDER),
            Ann("lead", "top", (P(26.0, 0, 50.0),), "T8x2 flangemøtrik Ø10,6 + 4x M3 PCD Ø16 · Ø22,4 lomme", txt=(40.0, 4.0), place=LOC_TANK_SLIDER),
            Ann("lead", "top", (P(0.0, 0, 20.0),), "2020 V-Slot glidekanal □20,6", txt=(-30.0, 6.0), place=LOC_TANK_SLIDER),
            Ann("lead", "top", (P(36.0, 0, -65.0),), "Gummifod Ø20 @ X +36,0 · Z -65,0", txt=(28.0, -6.0), place=LOC_TANK_SLIDER),
        ],
        cad_notes=[
            "HEX_TANK_02 (FODSLÆDE) & HEX_TANK_03 (SVINGARM) — TANK T8 BEN (PRINT x6 HVER):",
            "1. Slæde: 2020 V-Slot vogn □20,6 i (0,0) · T8x2 flangemøtrik i (+26,0) (Ø10,6 + 4x M3 PCD Ø16, Ø22,4 lomme)",
            "2. Fodforlængelse langs +X kind (X 32..42) til gummifod Ø20 ved (X +36, Z -65) — fri af V-Slot og T8",
            "3. Svingarm: coxa-pivot (0,0) m. 2x 608ZZ Ø22,15 + Ø8,6 aksel · 25T horn 4x M3 PCD Ø14 · C-C 105,0 mm",
            "4. Tårnflange X 95..105 · 4x M4 Ø4,3 (Y ±16, Z 6/22) flugter med HEX_TANK_01 · H = 28,0 mm",
        ],
        tech_data=[
            "TEKNISKE DATA — SLÆDE & SVINGARM:",
            "Slæde 64,5 x 38 x 121 mm (vogn 58 x 38 x 56 + fod 65)",
            "Svingarm 120,5 x 42 x 28 mm · R_swing = 105 + 26 = 131,0",
            "Lejer: 2x 608ZZ pr. coxa-pivot (Z 0..7 / 21..28)",
            "T8x2: F_axial > 100 N/ben · selvlåsende ved strømsvigt",
            "MK4 Tank Plade 1/2: 233,5 x 176,0 / 236,5 x 184,5 mm",
        ],
    ),
]


def _load_step(name: str) -> bd.Shape:
    """Loads `name`.step from 03_cad_and_drawings/step/, or a sub-path like 'carrier_3to1/step/HEX_...'."""
    path = (CAD_DIR / f"{name}.step") if "/" in name else (STEP_DIR / f"{name}.step")
    return bd.import_step(str(path))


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
    if spec.compound_kind == "carrier_gear_train":
        coxa = _load_step("carrier_3to1/step/HEX_CARRIER_03_Geared_Coxa_Box_x6")
        pinion = _load_step("carrier_3to1/step/HEX_CARRIER_04_Gear_14T_Pinion_x6")
        femur = _load_step("carrier_3to1/step/HEX_CARRIER_05_Geared_Femur_42T_x6")
        return bd.Compound([coxa, LOC_PINION * pinion, LOC_FEMUR * femur])
    if spec.compound_kind == "carrier_split_tibia":
        t_a = _load_step("carrier_3to1/step/HEX_CARRIER_06a_Tibia_Upper_x6")
        t_b = _load_step("carrier_3to1/step/HEX_CARRIER_06b_Tibia_Lower_x6")
        t_full = _load_step("carrier_3to1/step/HEX_CARRIER_06_Tall_Tibia_275mm_x6")
        return bd.Compound([LOC_TIB_06A * t_a, LOC_TIB_06B * t_b, LOC_TIB_275 * t_full])
    if spec.compound_kind == "tank_tower_endcap":
        tower = _load_step("tank_t8/step/HEX_TANK_01_Vertical_Z_Tower_x6")
        cap = _load_step("tank_t8/step/HEX_TANK_01b_Lower_608ZZ_EndCap_x6")
        return bd.Compound([tower, LOC_TANK_ENDCAP * cap])
    if spec.compound_kind == "tank_slider_arm":
        slider = _load_step("tank_t8/step/HEX_TANK_02_Leadscrew_Foot_Slider_x6")
        arm = _load_step("tank_t8/step/HEX_TANK_03_Horizontal_Swing_Arm_x6")
        return bd.Compound([LOC_TANK_SLIDER * slider, LOC_TANK_ARM * arm])
    assert spec.step_name is not None
    return _load_step(spec.step_name)


def compute_detail_scale(dx: float, dy: float, dz: float) -> tuple[float, str]:
    """ISO 5455 scale for the variant-sheet 'detail' layout (big plan view + front + side)."""
    s_max = min(185.0 / max(dx, 1.0), 135.0 / max(dy + dz, 1.0), 130.0 / max(dy, 1.0), 46.0 / max(dz, 1.0))
    chosen, label = ISO_5455_SCALES[0]
    for ns, lbl in ISO_5455_SCALES:
        if ns <= s_max:
            chosen, label = ns, lbl
    return chosen, label


def _arrow(tip: tuple[float, float], frm: tuple[float, float], size: float = 2.4) -> bd.Shape:
    ang = math.degrees(math.atan2(tip[1] - frm[1], tip[0] - frm[0]))
    return bd.Pos(tip[0], tip[1], 0) * bd.Rot(0, 0, ang) * bd.ArrowHead(size)


CALLOUT_PITCH = 6.2


def render_annotations(
    spec: SheetSpec, to_paper, draft: bd.Draft, col_x: float = 0.0, y_hi: float = 110.0, y_lo: float = -10.0
) -> tuple[list[bd.Shape], list[bd.Shape], list[bd.Shape]]:
    """Returns (centre-line shapes, dimension shapes, label shapes) for all spec.annotations.

    Plan-view ("top") leaders are auto-stacked in an ISO 128 callout column at x = col_x, sorted by
    tip height so leader lines never cross; front/side leaders use their manual paper offset `txt`.
    """
    centre: list[bd.Shape] = []
    dims: list[bd.Shape] = []
    labels: list[bd.Shape] = []

    col = sorted(
        ((to_paper(a.view, a.pts[0], a.place), a) for a in spec.annotations if a.kind == "lead" and a.view == "top"),
        key=lambda t: -t[0][1],
    )
    slots: list[float] = []
    for tip, _a in col:
        y = min(tip[1], y_hi) if not slots else min(tip[1], slots[-1] - CALLOUT_PITCH)
        slots.append(y)
    if slots and slots[-1] < y_lo:  # shift the stack up if it runs below the allowed band
        shift = y_lo - slots[-1]
        slots = [y + shift for y in slots]
    for (tip, a), y in zip(col, slots):
        elbow = (col_x - 4.0, y)
        dims.append(bd.Edge.make_line(tip, elbow))
        dims.append(bd.Edge.make_line(elbow, (col_x, y)))
        dims.append(_arrow(tip, elbow))
        labels.append(bd.Pos(col_x + 1.0, y, 0) * bd.Text(a.label, font_size=2.5, align=(bd.Align.MIN, bd.Align.CENTER)))

    for a in spec.annotations:
        if a.kind == "lead" and a.view == "top":
            continue
        if a.kind == "dim":
            p1, p2 = to_paper(a.view, a.pts[0], a.place), to_paper(a.view, a.pts[1], a.place)
            if abs(a.offset) < 1e-9:  # radial / in-place dimension (e.g. R from a ring centre)
                dims.append(bd.DimensionLine(path=[(*p1, 0), (*p2, 0)], draft=draft, label=a.label, arrows=(False, True)))
            else:
                dims.append(bd.ExtensionLine(border=[(*p1, 0), (*p2, 0)], offset=a.offset, draft=draft, label=a.label))
        elif a.kind == "cl":
            p1, p2 = to_paper(a.view, a.pts[0], a.place), to_paper(a.view, a.pts[1], a.place)
            L = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            if L > 1e-6:
                ux, uy = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
                centre.append(bd.Edge.make_line((p1[0] - 3 * ux, p1[1] - 3 * uy), (p2[0] + 3 * ux, p2[1] + 3 * uy)))
        elif a.kind == "pcd":
            cx, cy, cz = a.pts[0]
            n = max(24, int(abs(a.a1 - a.a0) / 2.0))
            pts2 = []
            for i in range(n + 1):
                t = math.radians(a.a0 + (a.a1 - a.a0) * i / n)
                c, s_ = a.r * math.cos(t), a.r * math.sin(t)
                q = {"z": (cx + c, cy + s_, cz), "y": (cx + c, cy, cz + s_), "x": (cx, cy + c, cz + s_)}[a.axis]
                pts2.append(to_paper(a.view, q, a.place))
            centre.append(bd.Wire.make_polygon([(x, y, 0.0) for x, y in pts2], close=False))
        elif a.kind == "cross":
            c = to_paper(a.view, a.pts[0], a.place)
            h = a.r + 2.0
            centre.append(bd.Edge.make_line((c[0] - h, c[1]), (c[0] + h, c[1])))
            centre.append(bd.Edge.make_line((c[0], c[1] - h), (c[0], c[1] + h)))
        elif a.kind == "lead":
            tip = to_paper(a.view, a.pts[0], a.place)
            knee = (tip[0] + a.txt[0], tip[1] + a.txt[1])
            shelf = 4.0 if a.txt[0] >= 0 else -4.0
            end = (knee[0] + shelf, knee[1])
            dims.append(bd.Edge.make_line(tip, knee))
            dims.append(bd.Edge.make_line(knee, end))
            dims.append(_arrow(tip, knee))
            align = (bd.Align.MIN, bd.Align.CENTER) if shelf > 0 else (bd.Align.MAX, bd.Align.CENTER)
            labels.append(bd.Pos(end[0] + (1.0 if shelf > 0 else -1.0), end[1], 0) * bd.Text(a.label, font_size=2.5, align=align))
        else:
            raise ValueError(f"unknown annotation kind {a.kind}")
    return centre, dims, labels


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
    if spec.sheet_rot is not None:
        raw_shape = spec.sheet_rot * raw_shape
    bb = raw_shape.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z
    bb_c = bb.center()
    centered = bd.Pos(-bb_c.X, -bb_c.Y, -bb_c.Z) * raw_shape
    detail = spec.layout == "detail"

    if detail:
        s_ortho, scale_str = compute_detail_scale(dx, dy, dz)
        s_side = s_ortho
    else:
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
    iso_w, iso_h = (132.0, 50.0) if detail else (148.0, 74.0)
    s_iso = min(iso_w / max(iso_bb.size.X, 1.0), iso_h / max(iso_bb.size.Y, 1.0))
    iso_centered = bd.Pos(-iso_bb.center().X, -iso_bb.center().Y, 0) * iso_comp

    if detail:
        top_edge = 107.5
        cx_left = -100.0
        cy_top = top_edge - s_ortho * dy / 2.0
        cy_frt = top_edge - s_ortho * dy - 34.0 - s_ortho * dz / 2.0
        cx_sid, cy_sid = 128.0, 10.0
        cx_iso, cy_iso = 128.0, 80.0
        iso_title_y = cy_iso + s_iso * iso_bb.size.Y / 2.0 + 7.0
    else:
        cx_left, cy_top, cy_frt = -98.0, 68.0, -26.0
        cx_sid, cy_sid = 98.0, -18.0
        cx_iso, cy_iso = 98.0, 68.0
        iso_title_y = cy_iso + 44.0

    def to_paper(view: str, p: tuple[float, float, float], place=None) -> tuple[float, float]:
        """Maps a MODEL point (part frame, optional part placement) onto a paper view (mm)."""
        loc = bd.Location(p)
        if place is not None:
            loc = place * loc
        if spec.sheet_rot is not None:
            loc = spec.sheet_rot * loc
        v = loc.position - bb_c
        if view == "top":
            return (cx_left + s_ortho * v.X, cy_top + s_ortho * v.Y)
        if view == "front":
            return (cx_left + s_ortho * v.X, cy_frt + s_ortho * v.Z)
        if view == "side":
            return (cx_sid + s_side * v.Y, cy_sid + s_side * v.Z)
        raise ValueError(view)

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

    def _ext(border, offset: float, label: str):
        span = math.dist(border[0][:2], border[1][:2])
        if span < 8.0:  # too short for arrows: the narrow-span text label below carries the value
            return None
        return bd.ExtensionLine(border=border, offset=offset, draft=draft, label=label)

    dims: list[bd.Shape] = [
        _ext([(cx_left - hx, cy_top + hy, 0), (cx_left + hx, cy_top + hy, 0)], -9.5, _dim_label(dx, 2.0 * hx)),
        _ext([(cx_left - hx, cy_top - hy, 0), (cx_left - hx, cy_top + hy, 0)], -11.5, _dim_label(dy, 2.0 * hy)),
        _ext([(cx_left - hx, cy_frt - hz, 0), (cx_left + hx, cy_frt - hz, 0)], 9.5, _dim_label(dx, 2.0 * hx)),
        _ext([(cx_left - hx, cy_frt - hz, 0), (cx_left - hx, cy_frt + hz, 0)], -11.5, _dim_label(dz, 2.0 * hz)),
        _ext([(cx_sid - hy_s, cy_sid - hz_s, 0), (cx_sid + hy_s, cy_sid - hz_s, 0)], 9.5, _dim_label(dy, 2.0 * hy_s)),
        _ext([(cx_sid + hy_s, cy_sid - hz_s, 0), (cx_sid + hy_s, cy_sid + hz_s, 0)], 9.5, _dim_label(dz, 2.0 * hz_s)),
    ]
    dims = [d for d in dims if d is not None]

    frt_title_offset = 15.5 if 2.0 * hz < NARROW_DIM_SPAN_MM else 8.5
    sid_title_offset = 15.5 if 2.0 * hz_s < NARROW_DIM_SPAN_MM else 8.5
    top_title_offset = 18.5 if 2.0 * hy < NARROW_DIM_SPAN_MM else 16.5

    labels: list[bd.Shape] = [
        bd.Pos(cx_left, cy_top + hy + top_title_offset, 0) * bd.Text(f"PLANBILLEDE (TOP X-Y)  [Skala {scale_str} | Alle mål i mm]", font_size=3.4),
        bd.Pos(cx_left, cy_frt + hz + frt_title_offset, 0) * bd.Text(f"OPSTALT (FRONT X-Z)  [Skala {scale_str} | ISO 2768-m (FDM ±0,20 mm)]", font_size=3.4),
        bd.Pos(cx_sid, cy_sid + hz_s + sid_title_offset, 0) * bd.Text(f"SIDEBILLEDE (Y-Z)  [Skala {scale_str}]", font_size=3.4),
        bd.Pos(cx_iso, iso_title_y, 0) * bd.Text("ISOMETRISK 3D B-REP HLR VISNING [Ikke i skala]", font_size=3.4),
    ]

    centre_shapes: list[bd.Shape] = []
    if spec.annotations:
        col_x = cx_left + s_ortho * dx / 2.0 + 9.0
        c_sh, d_sh, l_sh = render_annotations(
            spec, to_paper, draft, col_x=col_x, y_hi=cy_top + s_ortho * dy / 2.0, y_lo=cy_top - s_ortho * dy / 2.0 - 4.0
        )
        centre_shapes += c_sh
        dims += d_sh
        labels += l_sh
    if detail and spec.tech_data:
        vis_shapes.append(bd.Pos(100.0, -45.5, 0) * bd.Rectangle(190.0, 38.0))
        for idx, line in enumerate(spec.tech_data):
            labels.append(
                bd.Pos(8.0, -31.0 - idx * 5.9, 0)
                * bd.Text(line, font_size=2.85 if idx == 0 else 2.45, align=(bd.Align.MIN, bd.Align.CENTER))
            )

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
    svg.add_layer("Centre", line_color=(0.62, 0.12, 0.12), line_weight=0.13, line_type=bd.LineType.ISO_LONG_DASH_DOT)
    svg.add_layer("Dimensions", line_color=(0.06, 0.31, 0.61), fill_color=(0.06, 0.31, 0.61), line_weight=0.14)
    svg.add_layer("Labels", line_color=(0.06, 0.09, 0.16), fill_color=(0.06, 0.09, 0.16), line_weight=0.04)

    svg.add_shape(td, layer="Frame")
    if hid_shapes:
        svg.add_shape(hid_shapes, layer="Hidden")
    svg.add_shape(vis_shapes, layer="Visible")
    if centre_shapes:
        svg.add_shape(centre_shapes, layer="Centre")
    svg.add_shape(dims, layer="Dimensions")
    svg.add_shape(labels, layer="Labels")
    svg.write(str(svg_path))

    dxf = bd.ExportDXF(unit=bd.Unit.MM)
    dxf.add_layer("FRAME", color=bd.ColorIndex.BLACK, line_weight=0.25)
    dxf.add_layer("HIDDEN", color=bd.ColorIndex.GRAY, line_weight=0.13, line_type=bd.LineType.HIDDEN)
    dxf.add_layer("VISIBLE", color=bd.ColorIndex.BLACK, line_weight=0.30)
    dxf.add_layer("DIMENSIONS", color=bd.ColorIndex.BLUE, line_weight=0.18)
    dxf.add_layer("CENTER", color=bd.ColorIndex.RED, line_weight=0.13, line_type=bd.LineType.CENTER)
    dxf.add_shape(td.edges(), layer="FRAME")
    if hid_shapes:
        dxf.add_shape(bd.Compound(hid_shapes).edges(), layer="HIDDEN")
    dxf.add_shape(bd.Compound(vis_shapes).edges(), layer="VISIBLE")
    dxf.add_shape(bd.Compound(dims).edges(), layer="DIMENSIONS")
    if centre_shapes:
        dxf.add_shape(bd.Compound(centre_shapes).edges(), layer="CENTER")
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
    print(f"AAMS Pakke 6: 18-DOF Hexapod Robot — ISO A3 Vektor-CAD Tegningsgenerator ({TOTAL_SHEETS} ark)")
    print("=" * 98)

    assert len(SHEETS) == TOTAL_SHEETS and [sp.sheet_num for sp in SHEETS] == list(range(1, TOTAL_SHEETS + 1))

    # Optional: `python generate_hexapod_2d_drawings.py AAMS-HEX-CAR-01 ...` regenerates only those sheets
    only = set(sys.argv[1:])
    if only:
        for spec in SHEETS:
            if spec.code in only:
                generate_single_sheet(spec)
        print("Kun udvalgte ark regenereret — samlet PDF ikke opdateret.")
        return

    svg_names: list[str] = []
    for spec in SHEETS:
        generate_single_sheet(spec)
        svg_names.append(f"{spec.filename_stem}.svg")

    combined_typ = SVG_DIR / f"combined_{TOTAL_SHEETS}_sheets.typ"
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
