#!/usr/bin/env python3
"""
AAMS Pakke 3: 100% Ren OpenCASCADE 8.0 B-Rep Vektor-CAD Tegningsgenerator (Rev H)
=================================================================================
Følger Second Brain Runbook:
  - Ingen Matplotlib PNG-rasterbilleder og ingen manuelle LaTeX/TikZ-overlays!
  - Bruger udelukkende build123d Native Vector Drafting:
      * OpenCASCADE HLRBRep_Algo (project_to_viewport med look_at=(0,0,0))
      * Eksakte B-Rep mållinjer (bd.ExtensionLine & bd.Draft) knyttet direkte til CAD-geometrien
      * Standard ISO A3 tegningsramme, titelblok, ISO 5455 skala, ISO-A projektionssymbol
        og teknisk specifikationsboks
      * Eksport til 100% vektor-SVG (2d_vector/svg/*.svg), AutoCAD DXF (2d_vector/dxf/*.dxf)
        og vektor-PDF (2d_pdf/*.pdf + AAMS_Delta_Robot_Tegningssaet_Komplet.pdf via Typst)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import math
import shutil
import subprocess
import sys

import numpy as np
import build123d as bd

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT_DIR = ROOT_DIR.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
DRAWINGS_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_pdf"
SVG_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "svg"
DXF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "dxf"
ART_DIR = Path("/home/aso/.gemini/antigravity/brain/7dbc3cd6-dfb5-4ebc-b9fe-7a35a8026d3a")

TOTAL_SHEETS = 18
DESIGN_DATE = date(2026, 11, 27)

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
    """Formaterer decimaltal med dansk decimalkomma."""
    return f"{val:.{dec}f}".replace(".", ",")

sys.path.insert(0, str(GEN_DIR))
import verify_delta_interferences as vdi  # noqa: E402


@dataclass
class SheetSpec:
    sheet_num: int
    code: str
    filename_stem: str
    title: str
    sub_title: str
    step_name: str | None
    material: str
    custom_builder: str | None = None
    rotate_90_y: bool = False
    extra_top_dims: list[tuple[float, float, float, float, float, str]] = field(default_factory=list)
    extra_front_dims: list[tuple[float, float, float, float, float, str]] = field(default_factory=list)
    cad_notes: list[str] = field(default_factory=list)


def build_cots_or_asm_shape(builder_name: str) -> bd.Shape:
    """Bygger eksakte OpenCASCADE B-Rep 3D-modeller for samling og COTS-enheder i Pakke 3 (Delta Robot)."""
    base_parts = {
        name: bd.import_step(str(STEP_DIR / f"{name}.step"))
        for name in [
            "DELTA_01_Top_Motor_Plate",
            "DELTA_02_Base_Sorting_Tray",
            "DELTA_03_Frame_Pillar_x3",
            "DELTA_04_Bicep_Arm_x3",
            "DELTA_05_Forearm_Rod_x6",
            "DELTA_06_End_Effector_Platform",
            "DELTA_07_Mini_Parallel_Gripper_Body",
            "DELTA_08_Gripper_Fingers_L_R",
            "DELTA_09_Calibration_Jig",
            "DELTA_10_Control_Box_Base",
            "DELTA_11_Control_Box_Lid",
        ]
    }
    posed_home, thetas_home, elbows_home, wrists_home = vdi.build_posed_delta_assembly(
        base_parts, 0.0, 0.0, 168.52, grip_open_mm=16.0
    )

    # COTS MG996R/DS3218 Servos + 25T Horns + 625ZZ Counter-Bearings
    servos_3d = []
    bearings_625_3d = []
    for i in range(3):
        ang_deg = i * 120.0
        with bd.BuildPart() as srv_bp:
            with bd.Locations(bd.Rot(0, 0, ang_deg)):
                with bd.Locations((64.75, 34.0, vdi.Z_TOP)):
                    bd.Box(40.5, 36.0, 20.0)
                with bd.Locations((64.75, 18.8, vdi.Z_TOP)):
                    bd.Box(54.5, 2.5, 20.0)
                with bd.Locations(bd.Pos(vdi.R_BASE, 11.5, vdi.Z_TOP) * bd.Rot(90, 0, 0)):
                    bd.Cylinder(radius=10.0, height=5.0)
        servos_3d.append(srv_bp.part)

        with bd.BuildPart() as brg_bp:
            with bd.Locations(bd.Rot(0, 0, ang_deg)):
                with bd.Locations(bd.Pos(vdi.R_BASE, -14.9, vdi.Z_TOP) * bd.Rot(90, 0, 0)):
                    bd.Cylinder(radius=8.0, height=5.0)
                    bd.Cylinder(radius=2.5, height=6.0, mode=bd.Mode.SUBTRACT)
        bearings_625_3d.append(brg_bp.part)

    # COTS POS3 (SA3T/K, M3 han-gevind) Ball Joints (12x)
    pos3_3d = []
    for i in range(3):
        ang = math.radians(i * 120.0)
        e_t = np.array([-math.sin(ang), math.cos(ang), 0.0])
        for sgn in (-1.0, 1.0):
            p_top = elbows_home[i] + e_t * (0.5 * vdi.D_YOKE * sgn)
            p_bot = wrists_home[i] + e_t * (0.5 * vdi.D_YOKE * sgn)
            for pt in (p_top, p_bot):
                with bd.BuildPart() as pos_bp:
                    with bd.Locations((float(pt[0]), float(pt[1]), float(pt[2]))):
                        bd.Sphere(radius=5.5)
                pos3_3d.append(pos_bp.part)

    # COTS SG90 Micro Servo + 2-Arm Horn at Home/Calib Z_eff = 168.52 mm
    with bd.BuildPart() as sg90_bp:
        with bd.Locations((0.0, 5.4, 168.52 - 8.5)):
            bd.Box(12.2, 22.8, 22.5)
        with bd.Locations((0.0, 5.4, 168.52 - 10.3)):
            bd.Box(12.2, 32.2, 2.5)
        with bd.Locations((0.0, 0.0, 168.52 - 21.8)):
            bd.Box(32.0, 7.0, 3.0)

    # COTS 4-Zone Electronics inside DELTA_10_Control_Box_Base at Pos(0, 170, 0) (ESP32, PCA9685, W5500, LM2596S)
    with bd.BuildPart() as elec_bp:
        # Zone 1: ESP32 DevKit V1 at (-36.0, +148.0, Z=10.6..15.3)
        with bd.Locations((-36.0, 148.0, 11.4)):
            bd.Box(51.5, 28.3, 1.6)
        with bd.Locations((-34.0, 148.0, 13.8)):
            bd.Box(38.0, 18.0, 3.2)
        # Zone 2: PCA9685 16-Ch PWM at (+32.0, +148.0, Z=9.0..19.0)
        with bd.Locations((32.0, 148.0, 9.8)):
            bd.Box(62.5, 25.4, 1.6)
        with bd.Locations((32.0, 141.0, 14.5)):
            bd.Box(42.0, 8.0, 8.0)
        # Zone 3: W5500 SPI Ethernet (50x28 mm) at (-36.0, +190.0, Z=10.6..26.0)
        with bd.Locations((-36.0, 190.0, 11.4)):
            bd.Box(50.0, 28.0, 1.6)
        with bd.Locations((-50.0, 190.0, 19.0)):
            bd.Box(21.5, 16.0, 13.6)
        # Zone 4: LM2596S Buck Converter at (+32.0, +190.0, Z=8.6..20.0)
        with bd.Locations((32.0, 190.0, 9.4)):
            bd.Box(43.2, 21.0, 1.6)
        with bd.Locations((32.0, 190.0, 14.5)):
            bd.Cylinder(radius=6.0, height=9.0)

    with bd.BuildPart() as pucks_bp:
        for bx, by in ((-28.0, -8.0), (6.0, -23.0), (40.0, -8.0)):
            with bd.Locations((bx, by, 15.1)):
                bd.Cylinder(radius=17.5, height=18.0)

    if builder_name == "ASM_00":
        return bd.Compound(
            list(posed_home.values()) + servos_3d + bearings_625_3d + pos3_3d + [sg90_bp.part, elec_bp.part, pucks_bp.part]
        )
    if builder_name == "COTS_01":
        return bd.Compound([
            posed_home["DELTA_01_TopPlate"],
            posed_home["Bicep_1"], posed_home["Bicep_2"], posed_home["Bicep_3"],
        ] + servos_3d)
    if builder_name == "COTS_02":
        return bd.Compound([
            posed_home["DELTA_01_TopPlate"],
            posed_home["Bicep_1"], posed_home["Bicep_2"], posed_home["Bicep_3"],
        ] + bearings_625_3d)
    if builder_name == "COTS_03":
        brackets_3d = []
        for i in range(3):
            pang_deg = i * 120.0 + 60.0
            for z_cb in (16.0, vdi.Z_TOP - 14.5):
                with bd.BuildPart() as cb_bp:
                    with bd.Locations(bd.Rot(0, 0, pang_deg)):
                        with bd.Locations((80.0, 0.0, z_cb)):
                            bd.Box(20.0, 20.0, 20.0)
                brackets_3d.append(cb_bp.part)
        return bd.Compound([
            posed_home["DELTA_01_TopPlate"],
            posed_home["DELTA_02_BaseTray"],
            posed_home["Pillar_1"], posed_home["Pillar_2"], posed_home["Pillar_3"],
        ] + brackets_3d)
    if builder_name == "COTS_04":
        return bd.Compound([
            posed_home["Bicep_1"], posed_home["Bicep_2"], posed_home["Bicep_3"],
            posed_home["Rod_1"], posed_home["Rod_2"], posed_home["Rod_3"],
            posed_home["Rod_4"], posed_home["Rod_5"], posed_home["Rod_6"],
            posed_home["DELTA_06_Effector"],
        ] + pos3_3d)
    if builder_name == "COTS_05":
        return bd.Compound([
            posed_home["DELTA_06_Effector"],
            posed_home["DELTA_07_GripBody"],
            posed_home["DELTA_08_Finger_L"],
            posed_home["DELTA_08_Finger_R"],
            sg90_bp.part,
        ])
    if builder_name == "COTS_06":
        return bd.Compound([
            posed_home["DELTA_10_ControlBoxBase"],
            elec_bp.part,
        ])
    raise ValueError(f"Ukendt builder: {builder_name}")


SHEETS: list[SheetSpec] = [
    SheetSpec(
        1, "AAMS-DLT-ASM-00", "AAMS-DLT-ASM-00_Assembly",
        "ASM_00: Komplet 3-Armet Clavel Delta Pick & Place Robot",
        "R_BASE=75 | R_EFF=32 | L_BICEP=90 | L_FOREARM=225 mm | Rev H",
        None,
        material="PETG (DELTA_04/05/07/08/10) + PLA+ (øvrige) + COTS | ISO 2768-m (FDM ±0,20 mm)",
        custom_builder="ASM_00",
        extra_top_dims=[(-108.25, -158.1, 108.25, -158.1, 8.5, "216,5 mm")],
        cad_notes=[
            "SAMLET 3-ARMET CLAVEL DELTA PICK & PLACE ROBOT MED LUKKET ELEKTRONIKBOKS (REV H):",
            "1. Kinematik: R_BASE=75,0 mm (0/120/240°), R_EFF=32,0 mm, L_BICEP=90,0 mm, L_FOREARM=225,0 mm (12× POS3 SA3T/K)",
            "2. Ramme & Lejer: 3× 2020 V-Slot alu-søjler L=350 mm (60/180/300°, R=125 mm) + 3× 625ZZ kontralejer (SF=12,0 dyn./6,6 MG996R/3,11 DS3218)",
            "3. Aktuatorer: Std. 3× MG996R (200 g) | 1,0 kg-udgave: 3× DS3218 (20 kg·cm, 1:1, a≤3 m/s²)",
            "4. Kabler & Sikkerhed: 4× 22 AWG JR servo-forlængere (2×50 + 60 + 70 cm) + 5× 150 mm strips; firmwarebaseret NC-stop (GPIO 26, ikke ISO 13849-1)",
            "5. Elektronikboks (DELTA_10/11, Y=+170 mm): ESP32 + PCA9685 + LM2596S + W5500 (hw-res. til 3. sem.)",
        ],
    ),
    SheetSpec(
        2, "AAMS-DLT-UNIT-01", "AAMS-DLT-UNIT-01_Top_Motor_Plate",
        "DELTA_01: 3-Armet Top-Motorplade & 625ZZ Lejebukke",
        "BBox: 244,5 x 259,1 x 30,0 mm | R_BASE=75,0 & R_PILLAR=125,0 mm | Rev I",
        "DELTA_01_Top_Motor_Plate",
        material="PLA+ | Printretning: Fladt i XY (MK4/P1S: split DELTA_01A/B ved Y=-22 mm)",
        extra_top_dims=[(-75.0, -129.55, 75.0, -129.55, 16.0, "150,0 mm C-C")],
        cad_notes=[
            "3-ARMET TOP-MOTORPLADE MED ÅBNE SKULDERSLIDSER & 625ZZ KONTRALEJESÆDER (REV I, Z_TOP=350 MM):",
            "1. Servolommer (+y_t): 3× 40,9×20,2 mm udskæringer ved 0/120/240° m. 4× Ø3,4 mm M3 huller (48,7×10,0 mm C-C)",
            "2. 625ZZ Kontralejesæde (-y_t): Åbent udefra (y_t ∈ [-18,0; -12,2] mm, Ø16,2 ±0,1 mm) + 2,60 mm indv. stopskulder",
            "3. 2020 V-Slot Sokler: 3× 20,0 mm dybe C-kraver ved 60/180/300° (R_PILLAR=125 mm, 216,5 mm fri åbning over bånd)",
            "4. Hjørnebeslag-Lås: Lodret Ø4,4 mm M4 gennemgående hul ved u_p = 105,0 mm + styrerille til Corner_Bracket_2020",
        ],
    ),
    SheetSpec(
        3, "AAMS-DLT-UNIT-02", "AAMS-DLT-UNIT-02_Base_Sorting_Tray",
        "DELTA_02: 3-Armet Sorteringsbakke & 3x 2020 V-Slot Sokler",
        "BBox: 245,0 x 259,1 x 21,0 mm | 3x Ø36 mm Skåle & R_PILLAR=125,0 mm | Rev I",
        "DELTA_02_Base_Sorting_Tray",
        material="PLA+ | Printretning: Fladt i XY (MK4/P1S: split DELTA_02A/B ved Y=-22 mm)",
        extra_top_dims=[(-28.0, -129.55, 40.0, -129.55, 8.5, "68,0 mm")],
        cad_notes=[
            "3-ARMET BUNDPLADE MED 3 SORTERINGSSKÅLE & 216,5 MM FRI TRANSPORTBÅNDSKORRIDOR (REV I):",
            "1. Sorteringsskåle: 3× Ø36,0 mm skåle ved (-28,-8), (+6,-23) og (+40,-8) mm (Z_gulv = 6,0 mm til Ø35 mm pucks)",
            "2. Beskyttet Elektronik: Al styreelektronik er flyttet ud af arbejdsområdet og ind i den lukkede boks DELTA_10/11",
            "3. 2020 V-Slot Sokler: 3× 21,0 mm høje C-kraver ved 60/180/300° (R_PILLAR = 125,0 mm) + M4 klemskruer",
            "4. Pakke 4 Korridor: 216,5 mm fri åbning mellem søjlerne sikrer 0,000 mm³ kollision med Pakke 2 båndet",
        ],
    ),
    SheetSpec(
        4, "AAMS-DLT-UNIT-03", "AAMS-DLT-UNIT-03_Frame_Pillar_x3",
        "DELTA_03: 20x20x350 mm V-Slot / Hex-Truss Bæresøjle (Demo — Brug 2020 Alu!)",
        "BBox: 350,0 x 20,0 x 20,0 mm (Roteret 90° vandret) | 4x V-Spor | Rev I",
        "DELTA_03_Frame_Pillar_x3",
        material="OBLIGATORISK COTS 2020 Alu (SF_stiv=24,9) | Printet PETG kun demo (SF_stiv=0,89)",
        rotate_90_y=True,
        cad_notes=[
            "20×20×350 MM V-SLOT / HEX-TRUSS BÆRESØJLE (3 STK. VED R_PILLAR = 125,0 MM — ROTERET 90°):",
            "1. Profil-kompatibilitet: 20,0×20,0 mm tværsnit m. 4 gennemgående 6,4×2,8 mm V-spor til Corner_Bracket_2020",
            "2. Rammestivhed (H=350 mm): COTS 2020 Alu (SF_knæk=4925, SF_stiv=24,9) — OBLIGATORISK! Printet PETG har SF_stiv=0,89",
            "3. Letvægts-Fagværk: 10 gennemgående Ø9,6 mm Hex-Truss vinduer i både X- og Y-retningen (c/c 28,5 mm)",
            "4. Endebefæstelse: Gennemgående Ø4,2 mm kernehul til M4 gevindtapning i top og bund (Plade 6: 6× 175 mm demo-halvdele)",
        ],
    ),
    SheetSpec(
        5, "AAMS-DLT-UNIT-04", "AAMS-DLT-UNIT-04_Bicep_Arm_x3",
        "DELTA_04: Forstærket 13x12 mm Clavel Overarm L=90 mm (3 stk.)",
        "BBox: 109,5 x 48,8 x 27,0 mm | L_BICEP=90,0 & D_YOKE=36,0 mm | Rev H",
        "DELTA_04_Bicep_Arm_x3",
        material="PETG | Printretning: Fladt i XY (sideflade på plade, bøjning i XY)",
        extra_top_dims=[(0.0, -24.4, 90.0, -24.4, 10.0, "L_BICEP = 90,0 mm (Skulder til Albue C-C)")],
        cad_notes=[
            "FORSTÆRKET CLAVEL OVERARM (3 STK. — L_BICEP = 90,0 MM, D_YOKE = 36,0 MM — REV H):",
            "1. Bjælke-Styrke: 13,0×12,0 mm massiv flange → SF = 12,8 dyn. / 7,0 (MG996R) / 3,30 (DS3218)",
            "2. Kontratap (-Y): Ø4,90 ±0,05 × 7,6 mm (SF = 12,0 dyn. / 6,6 MG996R / 3,11 DS3218) + Ø2,60 mm unbrako-hul",
            "3. Futaba-Lomme (+Y): Ø22,0×6,1 mm lomme til 25T horn + 4× Ø2,4 mm skruehuller (r=7,0 mm) + Ø6,2 mm centerlomme",
            "4. Albue-Gafler: 4× Ø12,0 mm ører (8,00 +0,2/-0,0 mm gab, ⫽ 0,2 parallelitet) til POS3 (SA3T/K, M3 han) + ISO 4032 M3",
        ],
    ),
    SheetSpec(
        6, "AAMS-DLT-UNIT-05", "AAMS-DLT-UNIT-05_Forearm_Rod_x6",
        "DELTA_05: Parallel-Underarmsstang L=225 mm m. M3x5x4 (6 stk.)",
        "BBox: L=193,0 x Ø9,0 mm (Roteret 90° vandret) | L_FOREARM=225,0 mm | Rev H",
        "DELTA_05_Forearm_Rod_x6",
        material="PETG | Printretning: Liggende i XY m. brim (fiber langs stang)",
        rotate_90_y=True,
        cad_notes=[
            "PARALLEL-UNDERARMSSTANG MED M3×5×4 MESSING-SMELTEINDSATSE (6 STK. — ROTERET 90° — REV H):",
            "1. Kinematisk Længde: Printet stang 193,0 mm + 2× 16,0 mm POS3 (SA3T/K, M3 han-gevind) + 12× ISO 4032 M3 kontramøtrikker = 225,0 mm C-C",
            "2. Smelteindsats: Ø9,0×13,0 mm ferruler om Ø4,0×5,0 mm M3×5×4 → 282,7 N (SF = 53,5 dyn. / 29,5 MG996R)",
            "3. Knæk-Stabilitet: Ø7,0 mm PETG-skaft (I = 117,9 mm^4) → Euler F_cr = 48,3 N (SF = 9,1 dyn. / 5,0 MG996R)",
            "4. Fri Bevægelighed: Separate enkeltstænger uden tværbro sikrer 100% fri parallelogram-vinkling i hele arbejdsrummet",
        ],
    ),
    SheetSpec(
        7, "AAMS-DLT-UNIT-06", "AAMS-DLT-UNIT-06_End_Effector_Platform",
        "DELTA_06: Bevægelig TCP Håndledsplatform R_EFF=32,0 mm",
        "BBox: 78,1 x 90,2 x 12,0 mm | R_EFF=32,0 & D_YOKE=36,0 mm | Rev H",
        "DELTA_06_End_Effector_Platform",
        material="PLA+ | Printretning: Fladt i XY (bund på plade, lag ⊥ Z)",
        extra_top_dims=[(-16.0, -45.1, 16.0, -45.1, 9.5, "32,0 mm")],
        cad_notes=[
            "BEVÆGELIG SEKSKANTET TCP HÅNDLEDSPLATFORM (R_EFF = 32,0 MM, D_YOKE = 36,0 MM — REV H):",
            "1. Håndleds-Gafler: 3 par Ø12,0 mm clevis-ører (8,00 +0,2/-0,0 mm gab, ⫽ 0,2 parallelitet, 0/120/240°, Y_t = ±18,0 mm)",
            "2. Kugleleds-Frigang: Tværåk tilbagetrukket til x_r ≤ 24,6 mm (7,4 mm fri bag POS3 SA3T/K M3 han + ISO 4032 M3 kontramøtrik)",
            "3. SG90 Gennemføring: Centralt 13,6×25,0 mm + Ø16,0 mm vindue til top af SG90/MG90S mikro-servoen",
            "4. Griber-Montering: 4× Ø3,4 mm M3 huller ved (±16,0; ±9,0) mm (32,0×18,0 mm C-C) + 2× 4,5×2,4 mm kabel-øjer",
        ],
    ),
    SheetSpec(
        8, "AAMS-DLT-UNIT-07", "AAMS-DLT-UNIT-07_Mini_Parallel_Gripper_Body",
        "DELTA_07: SG90 Parallelgriber-Hus m. Ægte T-Not Bærelæber",
        "BBox: 44,0 x 36,5 x 25,5 mm | Indv. 16,6/12,4 mm T-Spor | Rev H",
        "DELTA_07_Mini_Parallel_Gripper_Body",
        material="PETG | Printretning: Topflange ned i XY (T-not bærelæber i Z-lag)",
        extra_top_dims=[(-16.0, -18.2, 16.0, -18.2, 9.5, "32,0 mm C-C")],
        cad_notes=[
            "PRÆCISIONS SG90/MG90S PARALLELGRIBER-HUS MED BÆRENDE T-NOT FØRING (REV H):",
            "1. Ægte T-Not Spor: Indv. bredde 16,60 mm (|y_g| ≤ 8,30 mm) m. 2× 2,10×1,80 mm bundlæber (|y_g| ∈ [6,2; 8,3])",
            "2. Vertikal Fastholdelse: Låser begge DELTA_08 griberfingre 100% mod tyngdekraft og vippemoment (SF = 11,5 (PETG Z-lag))",
            "3. SG90 Øre-Bro: Udvidet bagerste støttebro (y_g til +22,5 mm) m. 2× Ø2,2 mm M2/M2,5 skruehuller ved Y=-8,5 og +19,0 mm",
            "4. Topflange: 44,0×28,0×4,5 mm m. 4× Ø3,4 mm M3 huller ved (±16,0; ±9,0) mm mod DELTA_06 TCP-platformen",
        ],
    ),
    SheetSpec(
        9, "AAMS-DLT-UNIT-08", "AAMS-DLT-UNIT-08_Gripper_Fingers_L_R",
        "DELTA_08: T-Not Griberfingre m. Scotch-Yoke Kulisse (2 stk.)",
        "BBox: 14,0 x 16,0 x 22,0 mm | 16,0/11,8 mm T-Profil & Kulisse | Rev H",
        "DELTA_08_Gripper_Fingers_L_R",
        material="PETG | Printretning: Fladt på side i XY (T-profil & kulisse i XY)",
        cad_notes=[
            "T-NOT FASTHOLDTE PARALLEL-GRIBERFINGRE MED SCOTCH-YOKE KULISSE (2 STK. — REV H):",
            "1. Trindelt T-Slæde: Øvre T-vinge 16,00×2,20 mm + nedre T-hals 11,80×2,80 mm (0,30 mm print-frigang i alle retninger)",
            "2. Scotch-Yoke Kulisse: Tværgående 2,8×11,6 mm slids ved X=-4,5 mm omsætter SG90_2Arm_Horn rotation til lineært X-slag",
            "3. Kæbe-Styrke: 5,5×11,8 mm lodret kæbe m. 3 tværgående gribetænder (p_kulisse = 1,49 MPa, SF = 21,5)",
            "4. Samling: Skubbes aksialt ind fra ±X i DELTA_07's T-spor og låses af de 2 medbringerskruer i SG90-hornet",
        ],
    ),
    SheetSpec(
        10, "AAMS-DLT-UNIT-09", "AAMS-DLT-UNIT-09_Calibration_Jig",
        "DELTA_09: 3-Armet 0,00° Nulpunkts-Kalibreringslære R=101 mm",
        "BBox: 170,2 x 196,6 x 23,0 mm | R_hex=24,8/28,5 & R_pin=101,0 mm | Rev H",
        "DELTA_09_Calibration_Jig",
        material="PLA+ | Printretning: Fladt i XY (stopflange på plade, lag ⊥ Z)",
        cad_notes=[
            "TRINDELT 3-ARMET 0,00° KINEMATISK KALIBRERINGSLÆRE (STATE_CALIB_ZERO_JIG — REV H):",
            "1. Trindelt Sekskant-Nav: Nedre R=24,80 mm styreprop passer med 0,20 mm frigang i DELTA_01's R=25,00 mm centerhul",
            "2. Stopflange: Øvre R=28,50 mm sekskantflange hviler fladt på DELTA_01's topflade (Z_local = +4,50 mm)",
            "3. Overarms-Gafler: 3× arme (0/120/240°) m. 13,40 mm sidekæber ved R=101,0 mm (styrer DELTA_04's 13,00 mm bjælke)",
            "4. Låsestifter: 3× Ø6,80×4,0 mm tappe ved R=101,0 mm klikker ned i DELTA_04's Ø7,20 mm hul (x_bicep=26 mm) ved 0,00°",
        ],
    ),
    SheetSpec(
        11, "AAMS-DLT-UNIT-10", "AAMS-DLT-UNIT-10_Control_Box_Base",
        "DELTA_10: Lukket 4-Zoners Elektronikboks Bund (Monteret på Bagsøjle)",
        "BBox: 148,0 x 107,8 x 36,0 mm | Monteret ved Pos(0, +170, 0) mm | Rev H",
        "DELTA_10_Control_Box_Base",
        material="PETG | Printretning: Fladt i XY (bund nedad, termisk stabil)",
        extra_top_dims=[(-67.0, -59.8, 67.0, -59.8, 8.5, "134,0 mm C-C (M3 Låg-Bolte)")],
        cad_notes=[
            "DEDIKERET LUKKET 4-ZONERS ELEKTRONIKBOKS BUND MONTERET BAG BAGSØJLE PILLAR 1 (REV H):",
            "1. Søjle-Befæstelse (-Y): Integreret V-Slot beslag (y_b til -59,8 mm) boltes direkte i Pillar 1 (90°) med M4×10 + T-Nut",
            "2. Z1 (ESP32, (-36,-22)) & Z3 (W5500, (-36,+20)): M3 standoffs + bund-fræseriller + USB-C & RJ45 udskæringer",
            "3. Z2 (PCA9685, (+32,-22)) & Z4 (LM2596S, (+32,+20)): M2,5/M3 standoffs + Ø10 mm DC-indgang i +X væg",
            "4. Kabelføring: 2× 14×14 mm servokabel-tunneler i forvæggen (-Y mod Pillar 1) + 4× M3 hjørne-standoffs til låget DELTA_11",
        ],
    ),
    SheetSpec(
        12, "AAMS-DLT-UNIT-11", "AAMS-DLT-UNIT-11_Control_Box_Lid",
        "DELTA_11: Ventileret Top-Låg til Elektronikboks m. Servo-Vindue",
        "BBox: 148,0 x 96,0 x 4,5 mm | 4x Ø3,4 mm M3 Hjørnehuller | Rev H",
        "DELTA_11_Control_Box_Lid",
        material="PLA+ | Printretning: Fladt i XY (overside på plade, lag ⊥ Z)",
        extra_top_dims=[(-67.0, -41.0, 67.0, -41.0, 10.0, "134,0 mm C-C (M3 Låg-Bolte)")],
        cad_notes=[
            "BESKYTTENDE VENTILERET TOP-LÅG TIL ELEKTRONIKBOKS (MONTERET VED Z = 36,2 MM — REV H):",
            "1. Beskyttelse: Lukker de 4 printplader (ESP32, W5500, PCA9685, LM2596S) 100% inde mod tabte emner og berøring",
            "2. Centreringskant: Indvendige 2,0×1,5 mm styrelister langs for- og bagvæg + 4× Ø3,4 mm M3 hjørnehuller (±67, ±41 mm)",
            "3. Køling & Ventilation: 9 gennemgående 3,0 mm ventilationsriller direkte over ESP32, W5500 og LM2596S spændingsregulatoren",
            "4. Service-Adgang: 48,0×16,0 mm topvindue ved (+32, -22) mm giver direkte adgang til PCA9685 servostik uden at fjerne låget",
        ],
    ),
    SheetSpec(
        13, "AAMS-DLT-COTS-01", "AAMS-DLT-COTS-01_MG996R_Servo_and_Horn",
        "COTS_01: 3x MG996R/DS3218 Skulderservoer & 25T Alu-Horn",
        "Std. MG996R | 1,0 kg-udgave: 3x DS3218 (20 kg·cm, 1:1, a≤3 m/s²) | Rev H",
        None,
        material="COTS Metalgear-Servo + 25T Alu-Horn + PETG (DELTA_04) / PLA+ (DELTA_01)",
        custom_builder="COTS_01",
        cad_notes=[
            "COTS INSTALLATION 01 — SKULDERSERVOER (MG996R / DS3218) & 25T FUTABA-HORN:",
            "1. Placering: 3× servoer i DELTA_01 (+y_t, 0/120/240°, R_BASE=75,0 mm); 25T horn skrues FØRST i DELTA_04 (4× M2×6)",
            "2. 1,0 kg-udgave: 3× DS3218 (20 kg·cm, 1:1, a≤3 m/s²) som direkte drop-in (std. 200 g: 3× MG996R, 9,4 kg·cm)",
            "3. Indskydning & Centerbolt: Lås DELTA_04 i 0,00° m. DELTA_09; spænd M3 centerbolt m. 2,0 mm unbrako gennem Ø2,60 mm hul",
            "4. Kabelføring: 4× 22 AWG JR servo-forlængere (2×30 + 50 + 60 cm) + 5× 150 mm strips til DELTA_10 styreboks",
            "5. Nødstop: Firmwarebaseret NC-stop (GPIO 26, ikke ISO 13849-1) afbryder PWM-udgang på PCA9685 ved aktivering",
        ],
    ),
    SheetSpec(
        14, "AAMS-DLT-COTS-02", "AAMS-DLT-COTS-02_625ZZ_Counter_Bearings",
        "COTS_02: 3x 625ZZ (5x16x5 mm) Udefra-Indskudte Kontralejer",
        "3x 625ZZ Kuglelejer i Ø16,2 ±0,1 mm Sæde mod 2,6 mm Skulder | Rev H",
        None,
        material="COTS 625ZZ Stål-Kuglelejer (5×16×5) + PETG (DELTA_04) / PLA+ (DELTA_01)",
        custom_builder="COTS_02",
        cad_notes=[
            "COTS INSTALLATION 02 — UDEFRA-INDSKUDTE 625ZZ KONTRALEJER (5×16×5 MM):",
            "1. Dobbelt Lejring: Optager radial- og vippemoment direkte i DELTA_01's lejebuk (C_0 = 380 N, S_0 = 29,1)",
            "2. Udefra-Montering: Ø16,2 ±0,1 mm lejesæde åbent fra -y_t (y_t ∈ [-18,0; -12,2] mm) m. 2,60 mm indv. stopskulder",
            "3. Kontratap: DELTA_04's Ø4,90 ±0,05 × 7,6 mm tap (SF = 12,0 dyn. / 6,6 MG996R / 3,11 DS3218)",
            "4. Værktøjsadgang: 2,0 mm unbrakonøgle føres frit gennem 625ZZ-lejet og Ø2,60 mm centerhullet til servo-centerbolten",
        ],
    ),
    SheetSpec(
        15, "AAMS-DLT-COTS-03", "AAMS-DLT-COTS-03_VSlot_2020_and_Brackets",
        "COTS_03: 3x 2020 V-Slot Alu-Søjler (350 mm) & 6x Hjørnebeslag",
        "R_PILLAR=125 mm (60/180/300°) | 19x M4x10, 13x T-Nut, 6x M4 | Rev I",
        None,
        material="COTS 2020 V-Slot Alu (6063-T5, obligatorisk) + Hjørnebeslag + PLA+ (DELTA_01/02)",
        custom_builder="COTS_03",
        cad_notes=[
            "COTS INSTALLATION 03 — 2020 V-SLOT BÆRESØJLER & HJØRNEBESLAG (PAKKE 3 & PAKKE 4):",
            "1. Søjle-Geometri: 3× 20×20×350 mm V-Slot alu-profiler ved 60/180/300° i R_PILLAR = 125,0 mm (obligatorisk, SF_stiv=24,9)",
            "2. C-Sokler: 20,0 mm dybe sokler i DELTA_01 og 21,0 mm i DELTA_02 m. udvendige M4×10 klemskruer ved u_p = 138,0 mm",
            "3. Hjørnebeslag: 6× Corner_Bracket_2020 (3 i top, 3 i bund) boltes gennem de lodrette Ø4,4 mm M4 huller ved u_p = 105,0 mm",
            "4. Pakke 4 Frigang: 216,5 mm fri åbning mellem søjlerne ved 60°/180°/300° sikrer 0,000 mm³ overlap over Pakke 2 båndet",
        ],
    ),
    SheetSpec(
        16, "AAMS-DLT-COTS-04", "AAMS-DLT-COTS-04_POS3_Ball_Joints_and_Rods",
        "COTS_04: 12x POS3 (SA3T/K) M3 Kugleled, 12x ISO 4032 M3 & M3x5x4",
        "6x DELTA_05 (L=225 mm) + 12x POS3 (SA3T/K, M3 han) + 12x ISO 4032 M3 | Rev H",
        None,
        material="COTS POS3 (SA3T/K, M3 han) + 12× ISO 4032 M3 + M3×5×4 Messing + PETG",
        custom_builder="COTS_04",
        cad_notes=[
            "COTS INSTALLATION 04 — 12× POS3 (SA3T/K, M3 HAN-GEVIND) KUGLELED & PARALLELLOGRAM-LED:",
            "1. Stænger: 12× M3×5×4 indsatse i DELTA_05 (220 °C) + 12× POS3 (SA3T/K, M3 han) + 12× ISO 4032 M3 kontramøtrikker = 225,0 mm C-C",
            "2. Gaffel-Indbygning: 8,00 +0,2/-0,0 mm gab (⫽ 0,2 parallelitet) i DELTA_04 og DELTA_06 passer til POS3 kuglering",
            "3. Bolte & Låsemøtrikker: 12× ISO 4762 M3×16 SHCS udefra + 12× DIN 985 M3 Nyloc indvendigt (23,2 mm fri nøgleafstand)",
            "4. Styrke: Smelteindsats 282,7 N (SF = 53,5 dyn. / 29,5 MG996R); Euler F_cr = 48,3 N (SF = 9,1 dyn. / 5,0 MG996R)",
        ],
    ),
    SheetSpec(
        17, "AAMS-DLT-COTS-05", "AAMS-DLT-COTS-05_SG90_Parallel_Gripper_Asm",
        "COTS_05: SG90/MG90S Mikro-Servo & 2-Arms Scotch-Yoke Griber",
        "DELTA_06 + DELTA_07 + 2x DELTA_08 + SG90 + 2-Arms Horn | Rev H",
        None,
        material="COTS SG90/MG90S Mikro-Servo + PETG (DELTA_07/08) + PLA+ (DELTA_06)",
        custom_builder="COTS_05",
        cad_notes=[
            "COTS INSTALLATION 05 — SG90/MG90S PARALLELGRIBER MED T-NOT & SCOTCH-YOKE DREV:",
            "1. Servo-Montering: SG90 sættes op nedefra i DELTA_07 og fastgøres i øre-broen med 2× M2/M2,5×6 skruer (Y=-8,5 og +19,0)",
            "2. T-Not Indskydning: Finger_L (180°) og Finger_R (0°) skubbes ind fra ±X i DELTA_07's bærende T-not (SF = 11,5 PETG Z-lag)",
            "3. Scotch-Yoke Kobling: 2× M2×8 medbringerskruer gennem SG90_2Arm_Horn (R=13,5 mm) går ned i fingrenes tværslidser",
            "4. Gribe-Kapacitet: Klemmer Ø35×18 mm pucks (25–50 g) med op til 5,23 N eff. klem ved Z_tcp = Z_eff - 38,0 mm",
        ],
    ),
    SheetSpec(
        18, "AAMS-DLT-COTS-06", "AAMS-DLT-COTS-06_Electronics_W5500_PCA9685_ESP32",
        "COTS_06: 4-Zone Elektronik i DELTA_10 Styreboks (ESP32/PCA9685/W5500)",
        "4-Zone Layout i DELTA_10 | W5500 hw-res. til 3. sem. | Rev H",
        None,
        material="COTS PCB (ESP32, PCA9685, W5500, LM2596S) + PETG (DELTA_10)",
        custom_builder="COTS_06",
        cad_notes=[
            "COTS INSTALLATION 06 — 4-ZONERS STYRING I LUKKET ELEKTRONIKBOKS DELTA_10 BAG PILLAR 1 (REV H):",
            "1. Z1 (ESP32 DevKit V1) & Z2 (PCA9685 0x40): 200 Hz IK + 12-bit PWM; 1,0 kg-udgave: 3× DS3218 (20 kg·cm, 1:1, a≤3 m/s²)",
            "2. Z3 (W5500 SPI): W5500 SPI hardware-reserveret til 3. sem. Ethernet / Modbus TCP (ikke aktiv i v1.0 firmware)",
            "3. Z4 (LM2596S Buck): Kalibrér til 5,00 V DC (3 A) FØR ESP32/W5500! (Ø10 mm DC-indgang i +X væg)",
            "4. Kabler & Strips: 4× 22 AWG JR servo-forlængere (2×30 + 50 + 60 cm) + 5× 150 mm strips i -Y kabeltunneler",
            "5. Sikkerhed: Firmwarebaseret NC-stop (GPIO 26, ikke ISO 13849-1) — nødstopknap bryder til GND ved aktivering",
        ],
    ),
]


def compute_optimal_scales(dx: float, dy: float, dz: float) -> tuple[float, float, str]:
    """Beregner ensartet ISO 5455 standard-visningsskala for alle 3 ortografiske views på A3 uden overflow."""
    s_ortho = min(150.0 / max(dx, 1.0), 68.0 / max(dy, 1.0), 58.0 / max(dz, 1.0))
    chosen_scale, scale_str = ISO_5455_SCALES[0]
    for ns, lbl in ISO_5455_SCALES:
        if ns <= s_ortho:
            chosen_scale, scale_str = ns, lbl
    s_side = chosen_scale
    return chosen_scale, s_side, scale_str


def _dim_label(val_mm: float, span_paper_mm: float) -> str:
    """Viser altid dansk decimalkomma + 'mm' når der er plads mellem pilene (>= NARROW_DIM_SPAN_MM)."""
    if span_paper_mm >= NARROW_DIM_SPAN_MM:
        return f"{fmt_dk(val_mm)} mm"
    return " "  # Smalle spænd (< NARROW_DIM_SPAN_MM på papir) sættes rent uden for pilen med 'mm' (ISO 129-1)


def build_a3_title_block(
    spec: SheetSpec,
    scale_str: str,
    design_date: date = DESIGN_DATE,
    nominal_text_size: float = 3.8,
    line_width: float = 0.35,
) -> bd.Compound:
    """Bygger ISO A3 tegningsramme, koordinatgitter, titelblok med ISO 5455 skala, materiale, ARK X/18 og ISO-A projektionssymbol."""
    page_w, page_h = 420.0, 297.0
    margin = 5.0
    frame_w = page_w - 2.0 * margin - 2.0 * nominal_text_size  # 402.4 mm
    frame_h = 2.0 * frame_w / 3.0  # 268.267 mm

    frame_wire = bd.Wire.make_polygon([
        (-frame_w / 2, frame_h / 2),
        (frame_w / 2, frame_h / 2),
        (frame_w / 2, -frame_h / 2),
        (-frame_w / 2, -frame_h / 2),
    ])
    frame = bd.trace(frame_wire, line_width, mode=bd.Mode.PRIVATE)

    # Ticks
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

    # Grid numbers & letters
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

    # Title block geometry (bottom-right quadrant: x in [0, frame_w/2], y in [-frame_h/2, -frame_h/4])
    x0 = 0.0
    x1 = frame_w / 6.0          # 67.07
    x2 = 2.0 * frame_w / 6.0    # 134.13
    x3 = frame_w / 2.0          # 201.20
    y0 = -frame_h / 2.0         # -134.13
    y3 = -frame_h / 4.0         # -67.07
    row_h = (y3 - y0) / 3.0     # 22.36
    y1 = y0 + row_h             # -111.78
    y2 = y0 + 2.0 * row_h       # -89.42
    x_proj_div = 33.5           # Splits Col 1 Row 2 into DATE | ISO-A symbol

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

    # Third-Angle (ISO-A / 3. kvadrant) Projection Symbol in Col 1 Row 2 right half (x in [33.5, 67.07], y in [y1, y2])
    # Circles on LEFT, truncated cone on RIGHT (narrow end facing left toward circles)
    sym_cy = y1 + 8.5
    sym_cx = 43.0
    r_out = 4.2
    r_in = 2.1
    cone_x1 = 51.5
    cone_x2 = 62.5
    sym_edges = [
        bd.Edge.make_circle(r_out, bd.Plane.XY.offset(0).move(bd.Location((sym_cx, sym_cy, 0)))),
        bd.Edge.make_circle(r_in, bd.Plane.XY.offset(0).move(bd.Location((sym_cx, sym_cy, 0)))),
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

    # Title block text
    pad = 1.8
    tb_texts: list[bd.Shape] = [
        # Col 1 Row 3: Designed by
        bd.Pos(x0 + pad, y2 + 17.5) * bd.Text("DESIGNED BY:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y2 + 8.5) * bd.Text("AAMS OpenSource Robotlab (OCCT 8.0)", 2.25, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 1 Row 2 Left: Date
        bd.Pos(x0 + pad, y1 + 17.5) * bd.Text("DATE:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y1 + 8.5) * bd.Text(design_date.isoformat(), 2.6, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 1 Row 2 Right: Projection symbol label
        bd.Pos(x_proj_div + pad, y1 + 17.5) * bd.Text("PROJECTION (ISO-A):", 1.35, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 1 Row 1: Scale (ISO 5455)
        bd.Pos(x0 + pad, y0 + 17.5) * bd.Text("SCALE (ISO 5455):", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x0 + pad, y0 + 8.5) * bd.Text(scale_str, 3.2, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 2+3 Row 3: Title
        bd.Pos(x1 + pad, y2 + 11.2) * bd.Text(spec.title, 3.45, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 2+3 Row 2: Subtitle + Material/Print
        bd.Pos(x1 + pad, y1 + 15.8) * bd.Text(spec.sub_title, 2.85, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y1 + 6.5) * bd.Text(f"MATERIALE: {spec.material}", 2.25, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 2 Row 1: Drawing number
        bd.Pos(x1 + pad, y0 + 17.5) * bd.Text("DRAWING NUMBER:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x1 + pad, y0 + 8.5) * bd.Text(spec.code, 2.7, align=(bd.Align.MIN, bd.Align.CENTER)),
        # Col 3 Row 1: Sheet number (ARK X / 18)
        bd.Pos(x2 + pad, y0 + 17.5) * bd.Text("SHEET:", 1.5, align=(bd.Align.MIN, bd.Align.CENTER)),
        bd.Pos(x2 + pad, y0 + 8.5) * bd.Text(f"ARK {spec.sheet_num} / {TOTAL_SHEETS}", 2.9, align=(bd.Align.MIN, bd.Align.CENTER)),
    ]

    return bd.Compound([frame, ticks, box_frame, proj_symbol] + grid_shapes + tb_texts)


def _make_callout(
    target_xy: tuple[float, float],
    bubble_xy: tuple[float, float],
    tag: str,
    desc: str,
    text_side: str = "right",
    bubble_r: float = 3.2,
) -> tuple[list[bd.Shape], list[bd.Shape]]:
    """Opretter en ISO positionsboble med lederstreg, punktmarkering og tekst."""
    tx, ty = target_xy
    bx, by = bubble_xy
    dx_v, dy_v = bx - tx, by - ty
    dist = math.hypot(dx_v, dy_v)
    if dist > bubble_r + 0.5:
        ux, uy = dx_v / dist, dy_v / dist
        end_x, end_y = bx - ux * bubble_r, by - uy * bubble_r
        leader = bd.Edge.make_line((tx, ty, 0), (end_x, end_y, 0))
    else:
        leader = bd.Edge.make_line((tx, ty, 0), (bx, by, 0))

    dot = bd.Pos(tx, ty, 0) * bd.Circle(0.65)
    circle = bd.Edge.make_circle(bubble_r, bd.Plane.XY.move(bd.Location((bx, by, 0))))
    tag_txt = bd.Pos(bx, by, 0) * bd.Text(tag, font_size=2.3, align=(bd.Align.CENTER, bd.Align.CENTER))

    if text_side == "right":
        desc_txt = bd.Pos(bx + bubble_r + 1.8, by, 0) * bd.Text(desc, font_size=2.45, align=(bd.Align.MIN, bd.Align.CENTER))
    else:
        desc_txt = bd.Pos(bx - bubble_r - 1.8, by, 0) * bd.Text(desc, font_size=2.45, align=(bd.Align.MAX, bd.Align.CENTER))

    return [leader, circle], [dot, tag_txt, desc_txt]


def generate_single_sheet(spec: SheetSpec) -> Path:
    """Genererer 100% vektor-baseret .svg, .dxf og .pdf for et enkelt A3 CAD-ark."""
    if spec.step_name is not None:
        raw_shape = bd.import_step(str(STEP_DIR / f"{spec.step_name}.step"))
    else:
        raw_shape = build_cots_or_asm_shape(spec.custom_builder or "ASM_00")

    if spec.rotate_90_y:
        raw_shape = bd.Rot(0, 90, 0) * raw_shape

    bb = raw_shape.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z
    centered = bd.Pos(-bb.center().X, -bb.center().Y, -bb.center().Z) * raw_shape

    s_ortho, s_side, scale_str = compute_optimal_scales(dx, dy, dz)

    td = build_a3_title_block(spec, scale_str=scale_str)
    draft = bd.Draft(font_size=3.2, decimal_precision=1, display_units=False)

    # 4 eksakte OpenCASCADE HLRBRep_Algo projektioner med look_at=(0,0,0) (100% ortografisk, ISO-A 3. kvadrant)
    v_top, h_top = centered.project_to_viewport((0, 0, 1000), viewport_up=(0, 1, 0), look_at=(0, 0, 0))
    v_frt, h_frt = centered.project_to_viewport((0, -1000, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_sid, h_sid = centered.project_to_viewport((1000, 0, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_iso, _ = centered.project_to_viewport((800, -800, 620), viewport_up=(0, 0, 1), look_at=(0, 0, 0))

    # Tilpas isometrisk visning uafhængigt til sit eget højre ISO-felt [Ikke i skala]
    iso_comp = bd.Compound(v_iso)
    iso_bb = iso_comp.bounding_box()
    iso_dx = max(iso_bb.size.X, 1.0)
    iso_dy = max(iso_bb.size.Y, 1.0)
    iso_w, iso_h = 148.0, 74.0
    s_iso = min(iso_w / iso_dx, iso_h / iso_dy)
    iso_centered = bd.Pos(-iso_bb.center().X, -iso_bb.center().Y, 0) * iso_comp

    cx_left = -98.0
    cy_top = 68.0
    cy_frt = -26.0
    cx_sid = 98.0
    cy_sid = -18.0
    cx_iso = 98.0
    cy_iso = 68.0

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

    hx = (dx * s_ortho) / 2.0
    hy = (dy * s_ortho) / 2.0
    hz = (dz * s_ortho) / 2.0
    hy_s = (dy * s_side) / 2.0
    hz_s = (dz * s_side) / 2.0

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
    has_upper_front_dim = False
    for x1, z1, x2, z2, off, lbl in spec.extra_front_dims:
        if off < 0:
            has_upper_front_dim = True
        ox1 = (x1 - bb.center().X) * s_ortho
        oz1 = (z1 - bb.center().Z) * s_ortho
        ox2 = (x2 - bb.center().X) * s_ortho
        oz2 = (z2 - bb.center().Z) * s_ortho
        dims.append(
            bd.ExtensionLine(
                border=[(cx_left + ox1, cy_frt + oz1, 0), (cx_left + ox2, cy_frt + oz2, 0)],
                offset=off, draft=draft, label=lbl,
            )
        )

    # ISO 129-1 udvendige måltal for smalle spænd (< NARROW_DIM_SPAN_MM på papir) placeret rent UDEN FOR pilspidserne (>= +9,5 mm)
    frt_title_offset = 17.5 if has_upper_front_dim else (15.5 if 2.0 * hz < NARROW_DIM_SPAN_MM else 8.5)
    sid_title_offset = 15.5 if 2.0 * hz_s < NARROW_DIM_SPAN_MM else 8.5
    top_title_offset = 18.5 if 2.0 * hy < NARROW_DIM_SPAN_MM else 16.5

    labels: list[bd.Shape] = [
        bd.Pos(cx_left, cy_top + hy + top_title_offset, 0) * bd.Text(f"PLANBILLEDE (TOP X-Y)  [Skala {scale_str} | Alle mål i mm]", font_size=3.4),
        bd.Pos(cx_left, cy_frt + hz + frt_title_offset, 0) * bd.Text(f"OPSTALT (FRONT X-Z)  [Skala {scale_str} | ISO 2768-m (FDM ±0,20 mm)]", font_size=3.4),
        bd.Pos(cx_sid, cy_sid + hz_s + sid_title_offset, 0) * bd.Text(f"SIDEBILLEDE (Y-Z)  [Skala {scale_str}]", font_size=3.4),
        bd.Pos(cx_iso, cy_iso + 44.0, 0) * bd.Text("ISOMETRISK 3D B-REP HLR VISNING [Ikke i skala]", font_size=3.4),
    ]

    if 2.0 * hx < NARROW_DIM_SPAN_MM:
        labels.append(
            bd.Pos(cx_left + hx + 10.0, cy_top + hy + 9.5, 0)
            * bd.Text(f"{fmt_dk(dx)} mm", font_size=2.8, align=(bd.Align.MIN, bd.Align.CENTER))
        )
        labels.append(
            bd.Pos(cx_left + hx + 10.0, cy_frt - hz - 9.5, 0)
            * bd.Text(f"{fmt_dk(dx)} mm", font_size=2.8, align=(bd.Align.MIN, bd.Align.CENTER))
        )
    if 2.0 * hy < NARROW_DIM_SPAN_MM:
        labels.append(
            bd.Pos(cx_left - hx - 11.5, cy_top + hy + 9.5, 0)
            * bd.Text(f"{fmt_dk(dy)} mm", font_size=2.8, align=(bd.Align.CENTER, bd.Align.MIN))
        )
    if 2.0 * hz < NARROW_DIM_SPAN_MM:
        labels.append(
            bd.Pos(cx_left - hx - 11.5, cy_frt + hz + 9.5, 0)
            * bd.Text(f"{fmt_dk(dz)} mm", font_size=2.8, align=(bd.Align.CENTER, bd.Align.MIN))
        )
    if 2.0 * hy_s < NARROW_DIM_SPAN_MM:
        labels.append(
            bd.Pos(cx_sid + hy_s + 10.0, cy_sid - hz_s - 9.5, 0)
            * bd.Text(f"{fmt_dk(dy)} mm", font_size=2.8, align=(bd.Align.MIN, bd.Align.CENTER))
        )
    if 2.0 * hz_s < NARROW_DIM_SPAN_MM:
        labels.append(
            bd.Pos(cx_sid + hy_s + 9.5, cy_sid + hz_s + 9.5, 0)
            * bd.Text(f"{fmt_dk(dz)} mm", font_size=2.8, align=(bd.Align.CENTER, bd.Align.MIN))
        )

    # Tydelige positionsbobler på COTS-06 (Z1..Z4) og ASM-00 (hovedkomponenter)
    callout_lines: list[bd.Shape] = []
    if spec.custom_builder == "COTS_06":
        c_x, c_y = bb.center().X, bb.center().Y
        cots06_callouts = [
            ((-36.0, 148.0), (cx_left - hx - 22.0, cy_top - 12.0), "Z1", "ESP32", "left"),
            ((32.0, 148.0), (cx_left + hx + 14.0, cy_top - 12.0), "Z2", "PCA9685", "right"),
            ((-36.0, 190.0), (cx_left - hx - 22.0, cy_top + 16.0), "Z3", "W5500 (Res.)", "left"),
            ((32.0, 190.0), (cx_left + hx + 14.0, cy_top + 16.0), "Z4", "LM2596S", "right"),
        ]
        for (mx, my), bxy, tag, desc, side in cots06_callouts:
            px = cx_left + (mx - c_x) * s_ortho
            py = cy_top + (my - c_y) * s_ortho
            cl, ct = _make_callout((px, py), bxy, tag, desc, text_side=side)
            callout_lines.extend(cl)
            labels.extend(ct)

    if spec.custom_builder == "ASM_00":
        c_x, c_y, c_z = bb.center().X, bb.center().Y, bb.center().Z
        # Opstalt (Front X-Z) hoved-bobler
        asm_front_callouts = [
            ((55.0, 350.0), (cx_left + hx + 16.0, cy_frt + 14.0), "1", "DELTA_01 + 3x Servo"),
            ((105.0, 333.0), (cx_left + hx + 16.0, cy_frt + 6.0), "2", "DELTA_04 Overarm (3x)"),
            ((75.0, 270.0), (cx_left + hx + 16.0, cy_frt - 2.0), "3", "DELTA_05 + 12x POS3"),
            ((15.0, 200.0), (cx_left + hx + 16.0, cy_frt - 10.0), "4", "DELTA_06/07/08 TCP"),
            ((65.0, 12.0), (cx_left + hx + 16.0, cy_frt - 18.0), "5", "DELTA_02 Bundbakke"),
        ]
        for (mx, mz), bxy, tag, desc in asm_front_callouts:
            px = cx_left + (mx - c_x) * s_ortho
            pz = cy_frt + (mz - c_z) * s_ortho
            cl, ct = _make_callout((px, pz), bxy, tag, desc, text_side="right", bubble_r=2.9)
            callout_lines.extend(cl)
            labels.extend(ct)
        # Planbillede (Top X-Y) hoved-bobler
        asm_top_callouts = [
            ((-195.0, 0.0), (cx_left - hx - 16.0, cy_top + 10.0), "6", "DELTA_10/11 Styreboks (180°)"),
            ((62.5, -108.3), (cx_left + hx + 16.0, cy_top - 8.0), "7", "3x 2020 V-Slot Søjler"),
        ]
        for (mx, my), bxy, tag, desc in asm_top_callouts:
            px = cx_left + (mx - c_x) * s_ortho
            py = cy_top + (my - c_y) * s_ortho
            cl, ct = _make_callout((px, py), bxy, tag, desc, text_side="right", bubble_r=2.9)
            callout_lines.extend(cl)
            labels.extend(ct)

    # Tekniske noter i specifikationsboksen
    if n_notes >= 6:
        y_start, y_step = -88.0, 7.2
        hdr_sz, body_sz = 2.95, 2.50
    else:
        y_start, y_step = -92.5, 8.0
        hdr_sz, body_sz = 3.1, 2.70

    for idx, note_line in enumerate(spec.cad_notes):
        y_note = y_start - idx * y_step
        f_sz = hdr_sz if idx == 0 else body_sz
        labels.append(
            bd.Pos(-191.5, y_note, 0) * bd.Text(note_line, font_size=f_sz, align=(bd.Align.MIN, bd.Align.CENTER))
        )

    svg_path = SVG_DIR / f"{spec.filename_stem}.svg"
    dxf_path = DXF_DIR / f"{spec.filename_stem}.dxf"
    pdf_path = DRAWINGS_DIR / f"{spec.filename_stem}.pdf"

    svg = bd.ExportSVG(unit=bd.Unit.MM, scale=1.0, margin=2.0)
    svg.add_layer("Frame", line_color=(0.08, 0.12, 0.18), fill_color=(0.08, 0.12, 0.18), line_weight=0.18)
    svg.add_layer("Hidden", line_color=(0.53, 0.58, 0.66), line_weight=0.13, line_type=bd.LineType.HIDDEN)
    svg.add_layer("Visible", line_color=(0.06, 0.09, 0.16), line_weight=0.30)
    svg.add_layer("Dimensions", line_color=(0.06, 0.31, 0.61), fill_color=(0.06, 0.31, 0.61), line_weight=0.14)
    svg.add_layer("Callouts", line_color=(0.06, 0.31, 0.61), fill_color=None, line_weight=0.22)
    svg.add_layer("Labels", line_color=(0.06, 0.09, 0.16), fill_color=(0.06, 0.09, 0.16), line_weight=0.04)

    svg.add_shape(td, layer="Frame")
    if hid_shapes:
        svg.add_shape(hid_shapes, layer="Hidden")
    svg.add_shape(vis_shapes, layer="Visible")
    svg.add_shape(dims, layer="Dimensions")
    if callout_lines:
        svg.add_shape(callout_lines, layer="Callouts")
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
    dxf.add_shape(bd.Compound(dims + callout_lines).edges(), layer="DIMENSIONS")
    dxf.write(str(dxf_path))

    typ_path = SVG_DIR / f"{spec.filename_stem}.typ"
    typ_content = (
        '#set page(paper: "a3", flipped: true, margin: 3mm)\n'
        f'#align(center + horizon, image("{svg_path.name}", width: 100%, height: 100%, fit: "contain"))\n'
    )
    typ_path.write_text(typ_content, encoding="utf-8")
    subprocess.run(["typst", "compile", str(typ_path), str(pdf_path)], check=True)
    typ_path.unlink(missing_ok=True)

    local_png_base = DRAWINGS_DIR / spec.filename_stem
    subprocess.run(["pdftoppm", "-png", "-r", "150", "-singlefile", str(pdf_path), str(local_png_base)], check=True)
    if ART_DIR.is_dir():
        shutil.copy2(local_png_base.with_suffix(".png"), ART_DIR / f"{spec.filename_stem}.png")

    print(
        f"  [OK] Ark {spec.sheet_num:02d}/{TOTAL_SHEETS}: {pdf_path.name} "
        f"[Skala {scale_str} | {fmt_dk(dx)} × {fmt_dk(dy)} × {fmt_dk(dz)} mm]"
    )
    return pdf_path


def main() -> None:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    DXF_DIR.mkdir(parents=True, exist_ok=True)
    DRAWINGS_DIR.mkdir(parents=True, exist_ok=True)

    # Slet gamle PHS3 output-filer hvis de findes (erstattet af POS3)
    for old_file in [
        DRAWINGS_DIR / "AAMS-DLT-COTS-04_PHS3_Ball_Joints_and_Rods.pdf",
        DRAWINGS_DIR / "AAMS-DLT-COTS-04_PHS3_Ball_Joints_and_Rods.png",
        SVG_DIR / "AAMS-DLT-COTS-04_PHS3_Ball_Joints_and_Rods.svg",
        DXF_DIR / "AAMS-DLT-COTS-04_PHS3_Ball_Joints_and_Rods.dxf",
    ]:
        old_file.unlink(missing_ok=True)

    print("Genererer 18 rene OpenCASCADE 8.0 B-Rep Vektor-CAD A3-tegninger for Delta Robot (SVG + DXF + PDF)...")

    svg_names: list[str] = []
    for spec in SHEETS:
        generate_single_sheet(spec)
        svg_names.append(f"{spec.filename_stem}.svg")

    combined_typ = SVG_DIR / "combined_18_sheets.typ"
    pages = [
        '#set page(paper: "a3", flipped: true, margin: 3mm)\n',
    ]
    for idx, s_name in enumerate(svg_names):
        if idx > 0:
            pages.append("#pagebreak()\n")
        pages.append(f'#align(center + horizon, image("{s_name}", width: 100%, height: 100%, fit: "contain"))\n')
    combined_typ.write_text("".join(pages), encoding="utf-8")
    combined_pdf = DRAWINGS_DIR / "AAMS_Delta_Robot_Tegningssaet_Komplet.pdf"
    subprocess.run(["typst", "compile", str(combined_typ), str(combined_pdf)], check=True)
    combined_typ.unlink(missing_ok=True)

    if ART_DIR.is_dir():
        shutil.copy2(combined_pdf, ART_DIR / "AAMS_Delta_Robot_Tegningssaet_Komplet.pdf")

    print(f"Færdig! Samlet 18-arks vektor-CAD PDF gemt i: {combined_pdf}")


if __name__ == "__main__":
    main()
