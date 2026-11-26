#!/usr/bin/env python3
"""
AAMS Pakke 3: 100% Ren OpenCASCADE 8.0 B-Rep Vektor-CAD Tegningsgenerator (Rev H)
=================================================================================
Følger Second Brain Runbook:
  - Ingen Matplotlib PNG-rasterbilleder og ingen manuelle LaTeX/TikZ-overlays!
  - Bruger udelukkende build123d Native Vector Drafting:
      * OpenCASCADE HLRBRep_Algo (project_to_viewport med look_at=(0,0,0))
      * Eksakte B-Rep mållinjer (bd.ExtensionLine & bd.Draft) knyttet direkte til CAD-geometrien
      * Standard ISO A3 tegningsramme, titelblok og teknisk specifikationsboks (bd.TechnicalDrawing, PageSize.A3)
      * Eksport til 100% vektor-SVG (drawings/svg/*.svg), AutoCAD DXF (drawings/dxf/*.dxf)
        og vektor-PDF (drawings/*.pdf + AAMS_Delta_Robot_Tegningssaet_Komplet.pdf via Typst)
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
    custom_builder: str | None = None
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
        base_parts, 0.0, 0.0, 120.0, grip_open_mm=16.0
    )

    # COTS MG996R Servos + 25T Horns + 625ZZ Counter-Bearings
    servos_3d = []
    bearings_625_3d = []
    for i in range(3):
        ang_deg = i * 120.0
        with bd.BuildPart() as srv_bp:
            with bd.Locations(bd.Rot(0, 0, ang_deg)):
                # MG996R body + ears + 25T horn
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

    # COTS PHS3 Ball Joints (12x)
    phs3_3d = []
    for i in range(3):
        ang = math.radians(i * 120.0)
        e_t = np.array([-math.sin(ang), math.cos(ang), 0.0])
        for sgn in (-1.0, 1.0):
            p_top = elbows_home[i] + e_t * (0.5 * vdi.D_YOKE * sgn)
            p_bot = wrists_home[i] + e_t * (0.5 * vdi.D_YOKE * sgn)
            for pt in (p_top, p_bot):
                with bd.BuildPart() as phs_bp:
                    with bd.Locations((float(pt[0]), float(pt[1]), float(pt[2]))):
                        bd.Sphere(radius=5.5)
                phs3_3d.append(phs_bp.part)

    # COTS SG90 Micro Servo + 2-Arm Horn at TCP (0, 0, 120)
    with bd.BuildPart() as sg90_bp:
        with bd.Locations((0.0, 5.4, 120.0 - 8.5)):
            bd.Box(12.2, 22.8, 22.5)
        with bd.Locations((0.0, 5.4, 120.0 - 10.3)):
            bd.Box(12.2, 32.2, 2.5)
        with bd.Locations((0.0, 0.0, 120.0 - 21.8)):
            bd.Box(32.0, 7.0, 3.0)

    # COTS 4-Zone Electronics inside DELTA_10_Control_Box_Base at Pos(0, 170, 0) (ESP32, PCA9685, W5500 RJ45, LM2596S) + 3x Pucks in DELTA_02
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
        # Zone 3: W5500 RJ45 Ethernet (50x28 mm) at (-36.0, +190.0, Z=10.6..26.0)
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
        return bd.Compound(list(posed_home.values()) + servos_3d + bearings_625_3d + phs3_3d + [sg90_bp.part, elec_bp.part, pucks_bp.part])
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
            pang_deg = i * 120.0 + 90.0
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
        ] + phs3_3d)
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
        "R_BASE=75 | R_EFF=32 | L_BICEP=90 | L_FOREARM=180 mm | Rev H",
        None, custom_builder="ASM_00",
        extra_top_dims=[(-86.6, -158.1, 86.6, -158.1, 8.5, "173.2 mm")],
        cad_notes=[
            "SAMLET 3-ARMET CLAVEL DELTA PICK & PLACE ROBOT MED LUKKET ELEKTRONIKBOKS (REV H):",
            "1. Kinematik: R_BASE = 75.0 mm (0/120/240 deg), R_EFF = 32.0 mm, L_BICEP = 90.0 mm, L_FOREARM = 180.0 mm",
            "2. Bærende Ramme: 3x 20x20x265 mm V-Slot søjler ved 90/210/330 deg (R_PILLAR = 100.0 mm, Z_TOP = 265.0 mm)",
            "3. Skulderled: 3x MG996R/DS3218 servoer (+y_t) + 3x udefra-indskudte 625ZZ kontralejer (-y_t, SF > 18)",
            "4. Lukket Elektronikboks (DELTA_10/11 bag Søjle 1 ved Y=+170 mm): ESP32 + W5500 RJ45 + PCA9685 + LM2596S",
        ],
    ),
    SheetSpec(
        2, "AAMS-DLT-UNIT-01", "AAMS-DLT-UNIT-01_Top_Motor_Plate",
        "DELTA_01: Sekskantet Top-Motorplade & 625ZZ Lejebukke",
        "BBox: 247.0 x 228.3 x 30.0 mm | R_BASE=75.0 & R_PILLAR=100.0 mm | Rev H",
        "DELTA_01_Top_Motor_Plate",
        extra_top_dims=[(-75.0, -114.15, 75.0, -114.15, 16.0, "150.0 mm C-C")],
        cad_notes=[
            "SEKSKANTET TOP-MOTORPLADE MED UDEFRA-INDSKUDTE 625ZZ KONTRALEJESÆDER (REV H):",
            "1. Servolommer (+y_t): 3x 40.9x20.2 mm udskæringer ved 0/120/240 deg m. 4x Ø3.4 mm M3 huller (48.7x10.0 mm C-C)",
            "2. 625ZZ Kontralejesæde (-y_t): Åbent udefra (y_t in [-18.0, -12.2] mm, Ø16.2 mm) + 2.60 mm indv. stopskulder",
            "3. 2020 V-Slot Sokler: 3x 20.0 mm dybe C-kraver ved 90/210/330 deg (R=100 mm) m. 4.80 mm bundkant under M4-hul",
            "4. Hjørnebeslag-Lås: Lodret Ø4.4 mm M4 gennemgående hul ved u_p = 80.0 mm + styrerille til Corner_Bracket_2020",
        ],
    ),
    SheetSpec(
        3, "AAMS-DLT-UNIT-02", "AAMS-DLT-UNIT-02_Base_Sorting_Tray",
        "DELTA_02: Sekskantet Sorteringsbakke & 3x 2020 V-Slot Sokler",
        "BBox: 252.0 x 225.1 x 21.0 mm | 3x Ø36 mm Skåle & 100% Fri Bund | Rev H",
        "DELTA_02_Base_Sorting_Tray",
        extra_top_dims=[(-28.0, -112.55, 40.0, -112.55, 8.5, "68.0 mm")],
        cad_notes=[
            "SEKSKANTET BUNDPLADE MED 3 SORTERINGSSKÅLE & 100% FRIT ARBEJDSOMRÅDE (REV H):",
            "1. Sorteringsskåle: 3x Ø36.0 mm skåle ved (-28,-8), (+6,-23) og (+40,-8) mm (Z_gulv = 6.0 mm til Ø35 mm pucks)",
            "2. Beskyttet Elektronik: Al styreelektronik er flyttet ud af arbejdsområdet og ind i den lukkede boks DELTA_10/11!",
            "3. 2020 V-Slot Sokler: 3x 21.0 mm høje C-kraver ved 90/210/330 deg (R_PILLAR = 100.0 mm) + M4 klemskruer",
            "4. Pakke 4 Korridor: 100% glat overflade bag skålene (Y > +13 mm) sikrer fri gennemkørsel for Pakke 2 båndet",
        ],
    ),
    SheetSpec(
        4, "AAMS-DLT-UNIT-03", "AAMS-DLT-UNIT-03_Frame_Pillar_x3",
        "DELTA_03: 20x20x265 mm V-Slot / Hex-Truss Bæresøjle (3 stk.)",
        "BBox: 20.0 x 20.0 x 265.0 mm | 4x 6.4x2.8 mm V-Spor | M4 Ender | Rev H",
        "DELTA_03_Frame_Pillar_x3",
        cad_notes=[
            "PRINTBAR 20X20X265 MM V-SLOT / HEX-TRUSS BÆRESØJLE (3 STK. VED R_PILLAR = 100.0 MM):",
            "1. Profil-kompatibilitet: 20.0x20.0 mm tværsnit m. 4 gennemgående 6.4x2.8 mm V-spor til Corner_Bracket_2020",
            "2. Rammestivhed: K_Al = 93.4 N/mm (COTS 2020 Alu, delta = 0.16 mm) / K_PLA+ = 36.8 N/mm (F_cr = 5460 N, SF > 300)",
            "3. Letvægts-Fagværk: 8 gennemgående Ø9.6 mm Hex-Truss vinduer i både X- og Y-retningen (c/c 28.5 mm)",
            "4. Endebefæstelse: Gennemgående Ø4.2 mm kernehul til M4 gevindtapning i top og bund",
        ],
    ),
    SheetSpec(
        5, "AAMS-DLT-UNIT-04", "AAMS-DLT-UNIT-04_Bicep_Arm_x3",
        "DELTA_04: Forstærket 13x12 mm Clavel Overarm L=90 mm (3 stk.)",
        "BBox: 109.5 x 48.8 x 27.0 mm | L_BICEP=90.0 & D_YOKE=36.0 mm | Rev H",
        "DELTA_04_Bicep_Arm_x3",
        extra_top_dims=[(0.0, -24.4, 90.0, -24.4, 10.0, "L_BICEP = 90.0 mm (Skulder til Albue C-C)")],
        cad_notes=[
            "FORSTÆRKET CLAVEL OVERARM (3 STK. — L_BICEP = 90.0 MM, D_YOKE = 36.0 MM — REV H):",
            "1. Bjælke-Styrke: Forstærket 13.0x12.0 mm massiv top/bund-flange (kun vandrette Ø6.0 mm Y-vinduer -> SF = 15.2)",
            "2. Kontraleje-Tap (-Y): Ø4.90x7.6 mm tap m. 7.25 mm massiv bundvæg (SF > 18) + Ø2.60 mm gennemgående unbrako-hul!",
            "3. Futaba-Lomme (+Y): Ø22.0x6.1 mm lomme til 25T horn + 4x Ø2.4 mm skruehuller (r = 7.0 mm) + Ø6.2 mm centerlomme",
            "4. Albue-Gafler: 4x Ø12.0 mm clevis-ører ved Y = ±18.0 ± 5.2 mm (8.00 mm indv. gab til PHS3) + blindt Ø7.2 mm jig-hul",
        ],
    ),
    SheetSpec(
        6, "AAMS-DLT-UNIT-05", "AAMS-DLT-UNIT-05_Forearm_Rod_x6",
        "DELTA_05: Parallel-Underarmsstang L=180 mm m. M3x5x4 (6 stk.)",
        "BBox: Ø9.0 x 148.0 mm (Z in [16, 164] mm) | L_FOREARM=180.0 mm | Rev H",
        "DELTA_05_Forearm_Rod_x6",
        cad_notes=[
            "PARALLEL-UNDERARMSSTANG MED M3X5X4 MESSING-SMELTEINDSATSE (6 STK. — REV H):",
            "1. Kinematisk Længde: Printet stang Z in [16.0, 164.0] mm (148.0 mm) + 2x 16.0 mm PHS3 kugleled = 180.0 mm C-C!",
            "2. Ende-Bøsninger: Ø9.0x13.0 mm forstærkede ferruler (2.50 mm radial væg om Ø4.0x5.0 mm M3x5x4 indsats, SF = 43.4)",
            "3. Stang-Stabilitet: Ø7.0 mm skaft (I = 117.9 mm^4, Euler F_cr = 75.4 N i PETG / 100.5 N i PLA+, SF = 5.6..7.4)",
            "4. Fri Bevægelighed: Separate enkeltstænger uden tværbro sikrer 100% fri parallelogram-vinkling i hele arbejdsrummet!",
        ],
    ),
    SheetSpec(
        7, "AAMS-DLT-UNIT-06", "AAMS-DLT-UNIT-06_End_Effector_Platform",
        "DELTA_06: Bevægelig TCP Håndledsplatform R_EFF=32.0 mm",
        "BBox: 78.1 x 90.2 x 12.0 mm | R_EFF=32.0 & D_YOKE=36.0 mm | Rev H",
        "DELTA_06_End_Effector_Platform",
        extra_top_dims=[(-16.0, -45.1, 16.0, -45.1, 9.5, "32.0")],
        cad_notes=[
            "BEVÆGELIG SEKSKANTET TCP HÅNDLEDSPLATFORM (R_EFF = 32.0 MM, D_YOKE = 36.0 MM — REV H):",
            "1. Håndleds-Gafler: 3 par forstærkede Ø12.0 mm clevis-ører ved 0/120/240 deg (R_EFF = 32.0 mm, Y_t = ±18.0 mm)",
            "2. Kugleleds-Frigang: Tværåk tilbagetrukket til x_r <= 24.6 mm (7.4 mm radial frigang bag Ø12 mm PHS3 kuglehoveder)",
            "3. SG90 Gennemføring: Centralt 13.6x25.0 mm + Ø16.0 mm vindue til top af SG90/MG90S mikro-servoen",
            "4. Griber-Montering: 4x Ø3.4 mm M3 huller ved (±16.0, ±9.0) mm (32.0x18.0 mm C-C) + 2x 4.5x2.4 mm kabel-øjer",
        ],
    ),
    SheetSpec(
        8, "AAMS-DLT-UNIT-07", "AAMS-DLT-UNIT-07_Mini_Parallel_Gripper_Body",
        "DELTA_07: SG90 Parallelgriber-Hus m. Ægte T-Not Bærelæber",
        "BBox: 44.0 x 36.5 x 25.5 mm | Indv. 16.6/12.4 mm T-Spor | Rev H",
        "DELTA_07_Mini_Parallel_Gripper_Body",
        extra_top_dims=[(-16.0, -18.2, 16.0, -18.2, 9.5, "32.0 C-C")],
        cad_notes=[
            "PRÆCISIONS SG90/MG90S PARALLELGRIBER-HUS MED BÆRENDE T-NOT FØRING (REV H):",
            "1. Ægte T-Not Spor: Indv. bredde 16.60 mm (|y_g| <= 8.30 mm) m. 2x 2.10x1.80 mm indadvendte bundlæber (|y_g| in [6.2, 8.3])",
            "2. Vertikal Fastholdelse: Låser begge DELTA_08 griberfingre 100% mod tyngdekraft og vippemoment (SF = 32.6!)",
            "3. SG90 Øre-Bro: Udvidet bagerste støttebro (y_g til +22.5 mm) m. 2x Ø2.2 mm M2/M2.5 skruehuller ved Y=-8.5 og +19.0 mm",
            "4. Topflange: 44.0x28.0x4.5 mm m. 4x Ø3.4 mm M3 huller ved (±16.0, ±9.0) mm mod DELTA_06 TCP-platformen",
        ],
    ),
    SheetSpec(
        9, "AAMS-DLT-UNIT-08", "AAMS-DLT-UNIT-08_Gripper_Fingers_L_R",
        "DELTA_08: T-Not Griberfingre m. Scotch-Yoke Kulisse (2 stk.)",
        "BBox: 14.0 x 16.0 x 22.0 mm | 16.0/11.8 mm T-Profil & Kulisse | Rev H",
        "DELTA_08_Gripper_Fingers_L_R",
        cad_notes=[
            "T-NOT FASTHOLDTE PARALLEL-GRIBERFINGRE MED SCOTCH-YOKE KULISSE (2 STK. — REV H):",
            "1. Trindelt T-Slæde: Øvre T-vinge 16.00x2.20 mm + nedre T-hals 11.80x2.80 mm (0.30 mm print-frigang i alle retninger!)",
            "2. Scotch-Yoke Kulisse: Tværgående 2.8x11.6 mm slids ved X=-4.5 mm omsætter SG90_2Arm_Horn rotation til lineært X-slag!",
            "3. Kæbe-Styrke: 5.5x11.8 mm lodret kæbe m. 3 tværgående gribetænder (sigma_b = 1.49 MPa ved 8.6 N klem, SF = 20.1)",
            "4. Samling: Skubbes aksialt ind fra ±X i DELTA_07's T-spor og låses af de 2 medbringerskruer i SG90-hornet",
        ],
    ),
    SheetSpec(
        10, "AAMS-DLT-UNIT-09", "AAMS-DLT-UNIT-09_Calibration_Jig",
        "DELTA_09: 3-Armet 0.00° Nulpunkts-Kalibreringslære R=101 mm",
        "BBox: 170.2 x 196.6 x 23.0 mm | R_hex=24.8/28.5 & R_pin=101.0 mm | Rev H",
        "DELTA_09_Calibration_Jig",
        cad_notes=[
            "TRINDELT 3-ARMET 0.00 DEG KINEMATISK KALIBRERINGSLÆRE (STATE_CALIB_ZERO_JIG — REV H):",
            "1. Trindelt Sekskant-Nav: Nedre R=24.80 mm styreprop passer med 0.20 mm frigang i DELTA_01's R=25.00 mm centerhul!",
            "2. Stopflange: Øvre R=28.50 mm sekskantflange hviler fladt på DELTA_01's topflade (Z_local = +4.50 mm)",
            "3. Overarms-Gafler: 3x arme (0/120/240 deg) m. 13.40 mm sidekæber ved R=101.0 mm (styrer DELTA_04's 13.00 mm bjælke)",
            "4. Låsestifter: 3x Ø6.80x4.0 mm tappe ved R=101.0 mm klikker ned i DELTA_04's Ø7.20 mm hul (x_bicep=26 mm) ved 0.00 deg!",
        ],
    ),
    SheetSpec(
        11, "AAMS-DLT-UNIT-10", "AAMS-DLT-UNIT-10_Control_Box_Base",
        "DELTA_10: Lukket 4-Zoners Elektronikboks Bund (Monteret på Bagsøjle)",
        "BBox: 148.0 x 107.8 x 36.0 mm | Monteret ved Pos(0, +170, 0) mm | Rev H",
        "DELTA_10_Control_Box_Base",
        extra_top_dims=[(-67.0, -59.8, 67.0, -59.8, 8.5, "134.0 mm C-C (M3 Låg-Bolte)")],
        cad_notes=[
            "DEDIKERET LUKKET 4-ZONERS ELEKTRONIKBOKS BUND MONTERET BAG BAGSØJLE PILLAR 1 (REV H):",
            "1. Søjle-Befæstelse (-Y): Integreret V-Slot beslag (y_b til -59.8 mm) boltes direkte i Pillar 1 (90 deg) med M4x10 + T-Nut",
            "2. Zone 1 (ESP32, (-36,-22)) & Zone 3 (W5500 RJ45, (-36,+20)): M3 standoffs + bund-fræseriller + USB-C & RJ45 udskæringer",
            "3. Zone 2 (PCA9685, (+32,-22)) & Zone 4 (LM2596S, (+32,+20)): Vandrette M2.5/M3 standoffs + Ø10 mm DC-indgang i +X væg",
            "4. Kabelføring: 2x 14x14 mm servokabel-tunneler i forvæggen (-Y mod Pillar 1) + 4x M3 hjørne-standoffs til låget DELTA_11",
        ],
    ),
    SheetSpec(
        12, "AAMS-DLT-UNIT-11", "AAMS-DLT-UNIT-11_Control_Box_Lid",
        "DELTA_11: Ventileret Top-Låg til Elektronikboks m. Servo-Vindue",
        "BBox: 148.0 x 96.0 x 4.5 mm | 4x Ø3.4 mm M3 Hjørnehuller | Rev H",
        "DELTA_11_Control_Box_Lid",
        extra_top_dims=[(-67.0, -41.0, 67.0, -41.0, 10.0, "134.0 mm C-C (M3 Låg-Bolte)")],
        cad_notes=[
            "BESKYTTENDE VENTILERET TOP-LÅG TIL ELEKTRONIKBOKS (MONTERET VED Z = 36.2 MM — REV H):",
            "1. Beskyttelse: Lukker de 4 printplader (ESP32, W5500, PCA9685, LM2596S) 100% inde mod tabte emner og berøring",
            "2. Centreringskant: Indvendige 2.0x1.5 mm styrelister langs for- og bagvæg + 4x Ø3.4 mm M3 hjørnehuller (±67, ±41 mm)",
            "3. Køling & Ventilation: 9 gennemgående 3.0 mm ventilationsriller direkte over ESP32, W5500 og LM2596S spændingsregulatoren",
            "4. Service-Adgang: 48.0x16.0 mm topvindue ved (+32, -22) mm giver direkte adgang til PCA9685 servostik uden at fjerne låget!",
        ],
    ),
    SheetSpec(
        13, "AAMS-DLT-COTS-01", "AAMS-DLT-COTS-01_MG996R_Servo_and_Horn",
        "COTS_01: 3x MG996R/DS3218 Skulderservoer & 25T Alu-Horn",
        "3x MG996R/DS3218 (1.1-2.0 Nm) + 3x 25T Horn + 12x M3x12 | Rev H",
        None, custom_builder="COTS_01",
        cad_notes=[
            "COTS INSTALLATION 01 — SKULDERSERVOER (MG996R / DS3218) & 25T FUTABA-HORN:",
            "1. Placering: 3x servoer monteret på +y_t konsollerne i DELTA_01 ved 0/120/240 deg (udgangsaksel i R_BASE = 75.0 mm)",
            "2. Samlingsrækkefølge: 25T horn skrues FØRST i DELTA_04's Ø22.0 mm lomme på bordet med 4x M2x6 skruer",
            "3. Indskydning: DELTA_04 sættes i DELTA_01, låses i 0.00 deg med DELTA_09, og servoen skubbes ind på 25T splinen",
            "4. Centerbolt: Futaba_Horn_Bolt (M3) spændes med 2.0 mm unbrakonøgle gennem det Ø2.60 mm hul i DELTA_04's kontratap!",
        ],
    ),
    SheetSpec(
        14, "AAMS-DLT-COTS-02", "AAMS-DLT-COTS-02_625ZZ_Counter_Bearings",
        "COTS_02: 3x 625ZZ (5x16x5 mm) Udefra-Indskudte Kontralejer",
        "3x 625ZZ Kuglelejer ved y_t in [-17.4, -12.4] mm mod 2.6 mm Skulder | Rev H",
        None, custom_builder="COTS_02",
        cad_notes=[
            "COTS INSTALLATION 02 — UDEFRA-INDSKUDTE 625ZZ KONTRALEJER (5X16X5 MM):",
            "1. Dobbelt Lejring: Optager radial- og vippemomentet (op til 24.5 N ved 2.0 Nm stall) direkte i DELTA_01's lejebuk",
            "2. Udefra-Montering: Ø16.20 mm lejesæde er åbent fra -y_t siden (y_t in [-18.0, -12.2] mm) m. 2.60 mm indv. stopskulder",
            "3. Kontratap: DELTA_04's Ø4.90x7.6 mm tap går gennem lejet med 7.25 mm massiv bundvæg (SF > 18 mod lagbrud)",
            "4. Værktøjsadgang: 2.0 mm unbrakonøgle kan føres frit gennem 625ZZ-lejet og Ø2.60 mm centerhullet til servo-centerbolten",
        ],
    ),
    SheetSpec(
        15, "AAMS-DLT-COTS-03", "AAMS-DLT-COTS-03_VSlot_2020_and_Brackets",
        "COTS_03: 3x 2020 V-Slot Alu-Søjler (265 mm) & 6x Hjørnebeslag",
        "R_PILLAR=100 mm (90/210/330°) | 19x M4x10, 13x T-Nut, 6x M4 | Rev H",
        None, custom_builder="COTS_03",
        cad_notes=[
            "COTS INSTALLATION 03 — 2020 V-SLOT BÆRESØJLER & HJØRNEBESLAG (PAKKE 3 & PAKKE 4):",
            "1. Søjle-Geometri: 3x 20x20x265 mm V-Slot alu-profiler (eller DELTA_03) ved 90/210/330 deg i R_PILLAR = 100.0 mm",
            "2. C-Sokler: 20.0 mm dybe sokler i DELTA_01 og 21.0 mm i DELTA_02 m. udvendige M4x10 klemskruer ved u_p = 113.0 mm",
            "3. Hjørnebeslag: 6x Corner_Bracket_2020 (3 i top, 3 i bund) boltes gennem de lodrette Ø4.4 mm M4 huller ved u_p = 80.0 mm",
            "4. Pakke 4 Frigang: Søjlerne ved (±86.6, -50) og (0, +100) mm skræver med 0.000 mm³ overlap over 300/450 mm båndet!",
        ],
    ),
    SheetSpec(
        16, "AAMS-DLT-COTS-04", "AAMS-DLT-COTS-04_PHS3_Ball_Joints_and_Rods",
        "COTS_04: 12x PHS3 M3 Fiskøje-Kugleled & 12x M3x5x4 Indsatse",
        "6x DELTA_05 Stænger (L=180 mm) + 12x PHS3 + 12x M3x16 + Nyloc | Rev H",
        None, custom_builder="COTS_04",
        cad_notes=[
            "COTS INSTALLATION 04 — 12X PHS3 M3 KUGLELED (DIN ISO 12240-4) & PARALLELLOGRAM-LED:",
            "1. Samling af Stænger: 12x M3x5x4 messing-smelteindsatse presses i DELTA_05's ender (220 deg C) -> L_FOREARM = 180.0 mm C-C",
            "2. Gaffel-Indbygning: 8.00 mm indv. gab i både DELTA_04 og DELTA_06 passer til 7.64 mm PHS3 kuglering med 0.36 mm frigang",
            "3. Bolte & Låsemøtrikker: 12x ISO 4762 M3x16 SHCS udefra + 12x DIN 985 M3 Nyloc på indersiden (23.2 mm fri nøgleafstand!)",
            "4. Sikkerhedsfaktor: Udtræksstyrke i Ø9.0 mm ferrule F_pullout = 589 N (SF = 43.4 ved 2.0 Nm stall-moment)",
        ],
    ),
    SheetSpec(
        17, "AAMS-DLT-COTS-05", "AAMS-DLT-COTS-05_SG90_Parallel_Gripper_Asm",
        "COTS_05: SG90/MG90S Mikro-Servo & 2-Arms Scotch-Yoke Griber",
        "DELTA_06 + DELTA_07 + 2x DELTA_08 + SG90 + 2-Arms Horn | Rev H",
        None, custom_builder="COTS_05",
        cad_notes=[
            "COTS INSTALLATION 05 — SG90/MG90S PARALLELGRIBER MED T-NOT & SCOTCH-YOKE DREV:",
            "1. Servo-Montering: SG90 sættes op nedefra i DELTA_07 og fastgøres i øre-broen med 2x M2/M2.5x6 skruer (Y=-8.5 og +19.0)",
            "2. T-Not Indskydning: Finger_L (180 deg) og Finger_R (0 deg) skubbes ind fra ±X i DELTA_07's bærende T-not",
            "3. Scotch-Yoke Kobling: 2x M2x8 medbringerskruer gennem SG90_2Arm_Horn (R=13.5 mm) går ned i fingrenes tværslidser",
            "4. Gribe-Kapacitet: Klemmer Ø35x18 mm pucks (25-50 g) med op til 8.6 N/finger ved Z_tcp = Z_eff - 38.0 mm",
        ],
    ),
    SheetSpec(
        18, "AAMS-DLT-COTS-06", "AAMS-DLT-COTS-06_Electronics_W5500_PCA9685_ESP32",
        "COTS_06: 4-Zone Elektronik i DELTA_10 Styreboks (ESP32/W5500/PCA9685)",
        "Komplet COTS Styrings-Layout i DELTA_10 m. RJ45 LAN | Rev H",
        None, custom_builder="COTS_06",
        cad_notes=[
            "COTS INSTALLATION 06 — 4-ZONERS STYRING I LUKKET ELEKTRONIKBOKS DELTA_10 BAG PILLAR 1 (REV H):",
            "1. Zone 1 (ESP32 DevKit V1, (-36,+148)): Dual-Core 200 Hz FreeRTOS IK-controller m. 2x fræseriller & USB-C port i -X væg",
            "2. Zone 2 (PCA9685 I2C 0x40, (+32,+148)): 16-kanals 12-bit hardware PWM-driver til de 3x MG996R + 1x SG90 servoer",
            "3. Zone 3 (W5500 SPI Ethernet, (-36,+190)): 100 Mbps RJ45 Modbus TCP/IP interface i -X væg til Pakke 4 PLC/ROS2",
            "4. Zone 4 (LM2596S Buck, (+32,+190)): Kalibrér til 5,00 V DC (3A) FØR ESP32/W5500! (Ø10 mm DC i +X væg)",
        ],
    ),
]


def compute_optimal_scales(dx: float, dy: float, dz: float) -> tuple[float, float, float, float]:
    """Beregner ensartet ISO 128 visningsskala for alle 3 ortografiske views + isometrisk visning på A3."""
    s_ortho = min(145.0 / max(dx, 1.0), 54.0 / max(dy, dz, 1.0), 68.0 / max(dy, 1.0), 44.0 / max(dz, 1.0))
    nice_scales = [0.12, 0.14, 0.15, 0.16, 0.18, 0.2, 0.22, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6, 0.75, 0.8, 1.0, 1.2, 1.5, 2.0]
    chosen_ortho = nice_scales[0]
    for ns in nice_scales:
        if ns <= s_ortho * 1.02:
            chosen_ortho = ns
    s_side = chosen_ortho
    s_iso = min(chosen_ortho * 0.95, 126.0 / max(math.hypot(dx, dy), 1.0), 58.0 / max(dz + 0.35 * max(dx, dy), 1.0))
    return chosen_ortho, s_side, s_iso, round(1.0 / chosen_ortho, 2)


def _dim_label(val_mm: float, span_paper_mm: float) -> str:
    """Viser kun 'mm' på mållinjen når der er plads mellem pilene på papiret (>= 20 mm)."""
    if span_paper_mm >= 20.0:
        return f"{val_mm:.1f} mm"
    if span_paper_mm >= 10.5:
        return f"{val_mm:.1f}"
    return " "  # Smalle spænd (< 10,5 mm på papir) sættes rent uden for pilen (ISO 129-1)


def generate_single_sheet(spec: SheetSpec) -> Path:
    """Genererer 100% vektor-baseret .svg, .dxf og .pdf for et enkelt A3 CAD-ark."""
    if spec.step_name is not None:
        raw_shape = bd.import_step(str(STEP_DIR / f"{spec.step_name}.step"))
    else:
        raw_shape = build_cots_or_asm_shape(spec.custom_builder or "ASM_00")

    bb = raw_shape.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z
    centered = bd.Pos(-bb.center().X, -bb.center().Y, -bb.center().Z) * raw_shape

    s_ortho, s_side, s_iso, inv_scale = compute_optimal_scales(dx, dy, dz)

    td = bd.TechnicalDrawing(
        designed_by="AAMS OpenSource Robotlab (OCCT 8.0 B-Rep)",
        design_date=date(2026, 11, 2),
        page_size=bd.PageSize.A3,
        title=spec.title,
        sub_title=spec.sub_title,
        drawing_number=spec.code,
        sheet_number=spec.sheet_num,
        drawing_scale=inv_scale,
        nominal_text_size=3.8,
        line_width=0.35,
    )

    draft = bd.Draft(font_size=3.2, decimal_precision=1, display_units=False)

    # 4 eksakte OpenCASCADE HLRBRep_Algo projektioner med look_at=(0,0,0) (100% ortografisk)
    v_top, h_top = centered.project_to_viewport((0, 0, 1000), viewport_up=(0, 1, 0), look_at=(0, 0, 0))
    v_frt, h_frt = centered.project_to_viewport((0, -1000, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_sid, h_sid = centered.project_to_viewport((1000, 0, 0), viewport_up=(0, 0, 1), look_at=(0, 0, 0))
    v_iso, _ = centered.project_to_viewport((800, -800, 620), viewport_up=(0, 0, 1), look_at=(0, 0, 0))

    cx_left = -98.0
    cy_top = 68.0
    cy_frt = -26.0
    cx_sid = 98.0
    cy_sid = -18.0
    cx_iso = 98.0
    cy_iso = 68.0

    notes_box = bd.Pos(-100.0, -109.0, 0) * bd.Rectangle(190.0, 45.0)

    vis_shapes = [
        bd.Pos(cx_left, cy_top, 0) * bd.scale(bd.Compound(v_top), s_ortho),
        bd.Pos(cx_left, cy_frt, 0) * bd.scale(bd.Compound(v_frt), s_ortho),
        bd.Pos(cx_sid, cy_sid, 0) * bd.scale(bd.Compound(v_sid), s_side),
        bd.Pos(cx_iso, cy_iso, 0) * bd.scale(bd.Compound(v_iso), s_iso),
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

    dims = [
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

    frt_title_offset = 17.5 if has_upper_front_dim else 8.5
    labels = [
        bd.Pos(cx_left, cy_top + hy + 16.5, 0) * bd.Text(f"PLANBILLEDE (TOP X-Y)  [Skala {s_ortho:.2f}x | Alle mål i mm]", font_size=3.4),
        bd.Pos(cx_left, cy_frt + hz + frt_title_offset, 0) * bd.Text(f"OPSTALT (FRONT X-Z)  [Skala {s_ortho:.2f}x | ISO 2768-mK]", font_size=3.4),
        bd.Pos(cx_sid, cy_sid + hz_s + 8.5, 0) * bd.Text(f"SIDEBILLEDE (Y-Z)  [Skala {s_side:.2f}x]", font_size=3.4),
        bd.Pos(cx_iso, cy_iso + 44.0, 0) * bd.Text("ISOMETRISK 3D B-REP HLR VISNING", font_size=3.4),
    ]
    # ISO 129-1 udvendige måltal for smalle spænd (< 10,5 mm på papir) så tekst aldrig krydser hjælpelinjer
    if 2.0 * hy < 10.5:
        labels.append(bd.Pos(cx_left - hx - 11.5, cy_top + hy + 4.0, 0) * bd.Text(f"{dy:.1f}", font_size=2.8))
    if 2.0 * hz < 10.5:
        labels.append(bd.Pos(cx_left - hx - 11.5, cy_frt + hz + 4.0, 0) * bd.Text(f"{dz:.1f}", font_size=2.8))
    if 2.0 * hy_s < 10.5:
        labels.append(bd.Pos(cx_sid + hy_s + 5.5, cy_sid - hz_s - 9.5, 0) * bd.Text(f"{dy:.1f}", font_size=2.8))
    if 2.0 * hz_s < 10.5:
        labels.append(bd.Pos(cx_sid + hy_s + 9.5, cy_sid + hz_s + 4.0, 0) * bd.Text(f"{dz:.1f}", font_size=2.8))

    for idx, note_line in enumerate(spec.cad_notes):
        y_note = -92.5 - idx * 8.0
        f_sz = 3.1 if idx == 0 else 2.75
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

    local_png_base = DRAWINGS_DIR / spec.filename_stem
    subprocess.run(["pdftoppm", "-png", "-r", "150", "-singlefile", str(pdf_path), str(local_png_base)], check=True)
    if ART_DIR.is_dir():
        shutil.copy2(local_png_base.with_suffix(".png"), ART_DIR / f"{spec.filename_stem}.png")

    print(f"  [OK] Ark {spec.sheet_num:02d}/18: {pdf_path.name} (+ .svg & .dxf) [{dx:.1f} x {dy:.1f} x {dz:.1f} mm]")
    return pdf_path


def main() -> None:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    DXF_DIR.mkdir(parents=True, exist_ok=True)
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
