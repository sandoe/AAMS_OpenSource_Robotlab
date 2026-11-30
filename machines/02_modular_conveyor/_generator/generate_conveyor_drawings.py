#!/usr/bin/env python3
"""
AAMS Pakke 2: ISO 128 1.-Vinkel A3 Vektor-CAD Tegningsgenerator (Rev L)
======================================================================
Genererer det komplette 41-arks A3 fremstillings-, kontrol- og samlingssæt
(31 Standard Rev L + 10 Heavy-Duty 3:1 & MG996R Diverter) direkte fra
OpenCASCADE 8.0 STEP-modellerne via drawing_kit.py.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

import build123d as bd

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
HD_STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "heavy_duty" / "step"
TRANSFORMS_JSON = THIS_DIR / "hd_assembly_transforms.json"
OUT_PDF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_pdf"
SVG_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "svg"
DXF_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_vector" / "dxf"

sys.path.insert(0, str(THIS_DIR))

from drawing_kit import (  # noqa: E402
    AngDim,
    Ax,
    BalloonSpec,
    DetailSpec,
    DiaDim,
    Ext,
    LinDim,
    Pl,
    Pt,
    SectionSpec,
    SheetSpec,
    TableCellSpec,
    build_sheet_canvas,
    export_canvas_to_files,
)
import verify_conveyor_interferences as vci  # noqa: E402


# ---------------------------------------------------------------------------
# Parametriske Hjælpebyggere til Sidevanger (01 / 01A / 01M / 01B / 02 / 02A / 02M / 02B)
# ---------------------------------------------------------------------------
def _full_rail_spec_data(is_right: bool) -> dict:
    """Fælles mål, snit og noter for 1-styk 300 mm vange (01 / 02)."""
    y_vslot = 7.0 if is_right else -7.0
    det_center = (0.0, 3.6 if is_right else 3.5, 0.0)
    dims = [
        LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 270.0), "H", offset=9.0),
        LinDim("Z1", Ax(0.0, 3.5, 0.0, 11.075), Ext("X", "max", 270.0), "H", offset=-8.5, label="270 (C = 240)"),
        LinDim("Z1", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
        # Z2 Plan (X, Y): V-Slot hulmål (alternerende top/bund for 1:5 læsbarhed) & totalbredde
        LinDim("Z2", Ax(64.0, y_vslot, -15.0, 2.1), Ax(96.0, y_vslot, -15.0, 2.1), "H", offset=-8.5),
        LinDim("Z2", Ax(96.0, y_vslot, -15.0, 2.1), Ax(144.0, y_vslot, -15.0, 2.1), "H", offset=8.5),
        LinDim("Z2", Ax(144.0, y_vslot, -15.0, 2.1), Ax(176.0, y_vslot, -15.0, 2.1), "H", offset=-8.5),
        LinDim("Z2", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 33.5 if is_right else 6.5), "V", offset=-8.5),
        # Z3 Side (-Y, Z)
        LinDim("Z3", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 33.5 if is_right else 6.5), "H", offset=8.0),
        # Z4 Detalje B: drivleje Ø22,15 ±0,10 + M4/M3
        DiaDim("Z4", Ax(0.0, 3.5, 0.0, 11.075), angle_deg=135.0, leader_len=12.0, shelf_dir=-1, tol_str=" (±0,10 608ZZ)"),
        # Z5 Snit A-A: V-Slot tværsnit
        LinDim("Z5", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
        LinDim("Z5", Pl("Y", -6.5 if is_right else -11.2), Pl("Y", 11.2 if is_right else 6.5), "H", offset=-8.0),
    ]
    if not is_right:
        dims.append(LinDim("Z4", Ax(-25.0, -1.7, 0.0, 2.1), Ax(25.0, -1.7, 0.0, 2.1), "H", offset=-9.5))
    else:
        dims.append(DiaDim("Z4", Ax(0.0, 0.6, 15.2, 1.38), angle_deg=45.0, leader_len=11.0, shelf_dir=1, tol_str=" (M3×6)"))

    return {
        "dims": dims,
        "sections": [
            SectionSpec(
                "Z5",
                "A",
                "Z1",
                bd.Plane(origin=(64.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)),
                title="SNIT A-A · VANGEPROFIL (SKALA 1:1)",
                scale=1.0,
                keep_side="BOTTOM",
            ),
        ],
        "details": [
            DetailSpec(
                "Z4",
                "B",
                "Z1",
                center_3d=det_center,
                box_size=(62.0 if not is_right else 40.0, 20.0, 44.0),
                view="front",
                scale=1.0,
                circle_r_parent=6.5,
                title="DETALJE B · DRIVENDE X=0 (SKALA 1:1)",
                label_offset_mm=(10.0, 12.0),
            ),
        ],
        "notes": [
            "Valgfri 1-styks 300 mm vange til storformat-printer (>= 350 mm plade); Prusa MK4 bruger A+B.",
            "4× M4×10 pr. vange (8 i alt) til topspor i 2020 V-Slot ved X = 64 / 96 / 144 / 176.",
            "Glideskinne på Z = +25,15 over akselcenter (DECK_Z = 82,0 -> skinne Z = 107,15).",
            "Printes fladt på ydre vangeflade uden støttemateriale." if not is_right else "Højre vange m. FC-03 gaffelkonsol (Y=+52,5) og 2× M3×6 Ø12 lejeholder.",
        ],
    }


def _modular_front_spec_data(is_right: bool) -> dict:
    """Fælles mål, snit og noter for modulær forvange (01A / 02A)."""
    y_vslot = 7.0 if is_right else -7.0
    y_lap_lo = -0.99 if is_right else 0.99
    y_lap_hi = -1.65 if is_right else 1.65
    dims = [
        LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 125.9), "H", offset=9.0),
        LinDim("Z1", Ax(0.0, 3.5, 0.0, 11.075), Ax(120.0, y_lap_lo, -2.0, 2.1), "H", offset=-8.5),
        LinDim("Z1", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
        LinDim("Z2", Ax(64.0, y_vslot, -15.0, 2.1), Ax(96.0, y_vslot, -15.0, 2.1), "H", offset=8.5),
        LinDim("Z2", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 11.2 if is_right else 6.5), "V", offset=-8.5),
        LinDim("Z3", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 11.2 if is_right else 6.5), "H", offset=8.0),
        # Z4 Detalje B: drivleje X=0
        DiaDim("Z4", Ax(0.0, 3.5, 0.0, 11.075), angle_deg=135.0, leader_len=12.0, shelf_dir=-1, tol_str=" (±0,10 608ZZ)"),
        # Z5 Snit A-A ved Z-halvlaske X=120
        LinDim("Z5", Ax(120.0, y_lap_lo, -2.0, 2.1), Ax(120.0, y_lap_hi, 11.5, 2.1), "V", offset=-10.0),
    ]
    if not is_right:
        dims.append(LinDim("Z4", Ax(-25.0, -1.7, 0.0, 2.1), Ax(25.0, -1.7, 0.0, 2.1), "H", offset=-9.5))
    else:
        dims.append(DiaDim("Z4", Ax(0.0, 0.6, 15.2, 1.38), angle_deg=45.0, leader_len=11.0, shelf_dir=1, tol_str=" (M3×6)"))

    return {
        "dims": dims,
        "sections": [
            SectionSpec(
                "Z5",
                "A",
                "Z1",
                bd.Plane(origin=(120.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)),
                title="SNIT A-A · HALVLASKE X=120 (SKALA 1:1)",
                scale=1.0,
                keep_side="BOTTOM",
            ),
        ],
        "details": [
            DetailSpec(
                "Z4",
                "B",
                "Z1",
                center_3d=(0.0, 0.0, 0.0),
                box_size=(62.0 if not is_right else 42.0, 20.0, 44.0),
                view="front",
                scale=1.0,
                circle_r_parent=9.0,
                title="DETALJE B · DRIVENDE X=0 (SKALA 1:1)",
                label_offset_mm=(12.0, -14.0),
            ),
        ],
        "notes": [
            "Modulær forvange til Prusa MK4 (155,9 mm <= 250 mm byggeplade).",
            "Z-halvlaske ved X = 120,0 samles med 2× M4×12 og indlagte M4 6-kantmøtrikker.",
            "4× M4×10 pr. vange (8 i alt inkl. bagvange) til 2020 V-Slot ved X = 64 og 96.",
            "Printes fladt på ydre side uden støttemateriale.",
        ],
    }


def _modular_mid_spec_data(is_right: bool) -> dict:
    """Fælles mål, snit og noter for modulært +150 mm midterstykke (01M / 02M)."""
    y_vslot = 7.0 if is_right else -7.0
    y_lap_f = 1.25 if is_right else -1.25
    y_lap_r = -0.99 if is_right else 0.99
    dims = [
        LinDim("Z1", Ext("X", "min", 114.1), Ext("X", "max", 275.9), "H", offset=9.0),
        LinDim("Z1", Ax(120.0, y_lap_f, -2.0, 2.1), Ax(270.0, y_lap_r, -2.0, 2.1), "H", offset=-8.5),
        LinDim("Z1", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
        LinDim("Z2", Ax(144.0, y_vslot, -15.0, 2.1), Ax(246.0, y_vslot, -15.0, 2.1), "H", offset=8.5),
        LinDim("Z2", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 11.2 if is_right else 6.5), "V", offset=-8.5),
        LinDim("Z3", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 11.2 if is_right else 6.5), "H", offset=8.0),
        LinDim("Z4", Ax(120.0, y_lap_f, -2.0, 2.1), Ax(120.0, y_lap_f, 11.5, 2.1), "V", offset=-10.0),
        LinDim("Z5", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
    ]
    return {
        "dims": dims,
        "sections": [
            SectionSpec(
                "Z5",
                "A",
                "Z1",
                bd.Plane(origin=(144.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)),
                title="SNIT A-A · V-SLOT HUL X=144 (SKALA 1:1)",
                scale=1.0,
                keep_side="BOTTOM",
            ),
        ],
        "details": [
            DetailSpec(
                "Z4",
                "B",
                "Z1",
                center_3d=(120.0, 0.0, 4.0),
                box_size=(20.0, 20.0, 44.0),
                view="front",
                scale=1.0,
                circle_r_parent=7.0,
                title="DETALJE B · Z-HALVLASKE (SKALA 1:1)",
                label_offset_mm=(-8.0, 12.0),
            ),
        ],
        "notes": [
            "Forlænger akselafstand C med eksakt 150,0 mm (10× kædepitch = +20 kædeled).",
            "Indskydes mellem forvange og bagvange: 1 sæt til 450 mm, 2 sæt til 600 mm.",
            "Kræver +4× M4×12, +4× M4 møtrikker og +4× M4×10 T-møtrikker pr. modulpar.",
            "Printes fladt uden støttemateriale; Z-halvlasker har 0,20 mm samlespillerum.",
        ],
    }


def _modular_rear_spec_data(is_right: bool) -> dict:
    """Fælles mål, snit og noter for modulær bagvange (01B / 02B)."""
    y_vslot = 7.0 if is_right else -7.0
    y_lap = 1.25 if is_right else -1.25
    dims = [
        LinDim("Z1", Ext("X", "min", 114.1), Ext("X", "max", 270.0), "H", offset=9.0),
        LinDim("Z1", Ax(120.0, y_lap, -2.0, 2.1), Ax(263.5, 1.7 if is_right else -1.7, 15.0, 2.1), "H", offset=-8.5),
        LinDim("Z1", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
        LinDim("Z2", Ax(144.0, y_vslot, -15.0, 2.1), Ax(176.0, y_vslot, -15.0, 2.1), "H", offset=8.5),
        LinDim("Z2", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 33.5 if is_right else 6.5), "V", offset=-8.5),
        LinDim("Z3", Ext("Y", "min", -6.5 if is_right else -11.2), Ext("Y", "max", 33.5 if is_right else 6.5), "H", offset=8.0),
        # Z4 Detalje B: strammerstyr X=240..270
        DiaDim("Z4", Ax(266.25, 0.0, 0.0, 1.7), angle_deg=35.0, leader_len=17.0, shelf_dir=1, tol_str=" (M3×16)"),
        DiaDim("Z4", Ax(263.5, 1.7 if is_right else -1.7, 15.0, 2.1), angle_deg=135.0, leader_len=10.0, shelf_dir=-1, tol_str=" (Sliske)"),
    ]
    if is_right:
        dims.append(DiaDim("Z5", Ax(207.7, 21.0, -7.4, 1.6), angle_deg=45.0, leader_len=16.0, shelf_dir=1, label="Ø3,2×6,2 slids (FC-03)"))
        z5_det = [
            DetailSpec(
                "Z5",
                "C",
                "Z2",
                center_3d=(209.2, 21.0, -14.0),
                box_size=(22.0, 28.0, 16.0),
                view="top",
                scale=1.0,
                circle_r_parent=7.0,
                title="DETALJE C · FC-03 KONSOL (SKALA 1:1)",
                label_offset_mm=(12.0, 12.0),
            )
        ]
        z5_sec = []
        extra_note = "Indbygget FC-03 gaffelkonsol ved Y = +52,5 med M3×8 + M3 møtrik."
    else:
        dims.append(Ax(240.5, 2.3, 16.2, 1.38) if False else LinDim("Z5", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"))
        z5_det = []
        z5_sec = [
            SectionSpec(
                "Z5",
                "A",
                "Z1",
                bd.Plane(origin=(240.5, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)),
                title="SNIT A-A · STRAMMERSTYR (SKALA 1:1)",
                scale=1.0,
                keep_side="BOTTOM",
            )
        ]
        extra_note = "Blind lejeholder ved X = 240,5 bruger M3×6 og Ø12 skive mod 608ZZ."

    return {
        "dims": dims,
        "sections": z5_sec,
        "details": [
            DetailSpec(
                "Z4",
                "B",
                "Z1",
                center_3d=(250.0, 0.0, 0.0),
                box_size=(42.0, 20.0, 44.0),
                view="front",
                scale=1.0,
                circle_r_parent=8.5,
                title="DETALJE B · STRAMMER & SLISKE (SKALA 1:1)",
                label_offset_mm=(10.0, 12.0),
            )
        ] + z5_det,
        "notes": [
            "Modulær bagvange til Prusa MK4 (155,9 mm) med styr til CONV_14 slæde.",
            "Sliskemøtrik M4 indsættes ved X = 263,5 før båndet samles færdigt.",
            extra_note,
            "Printes fladt uden støttemateriale; Z-halvlaske ved X = 120,0 har 2× M4×12.",
        ],
    }


def _build_sheets() -> list[SheetSpec]:
    r01 = _full_rail_spec_data(False)
    r01a = _modular_front_spec_data(False)
    r01m = _modular_mid_spec_data(False)
    r01b = _modular_rear_spec_data(False)
    r02 = _full_rail_spec_data(True)
    r02a = _modular_front_spec_data(True)
    r02m = _modular_mid_spec_data(True)
    r02b = _modular_rear_spec_data(True)

    return [
        # --- VANGER (Ark 3..10) ---
        SheetSpec(
            3, "01", "AAMS-CONV-01_Frame_Side_L_VALGFRI",
            "Sidevange venstre 300 mm (Valgfri 1-styk)",
            "CONV_01_Frame_Side_L · 300,0 × 17,7 × 42,6 mm",
            "CONV_01_Frame_Side_L",
            qty_str="0 / 0 / 0 (valgfri 1-stk.)",
            material="PLA+", print_info="Storformat >= 350 mm",
            **r01,
        ),
        SheetSpec(
            4, "01A", "AAMS-CONV-01A_Frame_Side_L_Front",
            "Forvange venstre (MK4 modul)",
            "CONV_01A_Frame_Side_L_Front · 155,9 × 17,7 × 42,6 mm",
            "CONV_01A_Frame_Side_L_Front",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+", print_info="Uden støtte · Plade 1",
            **r01a,
        ),
        SheetSpec(
            5, "01M", "AAMS-CONV-01M_Frame_Side_L_Mid_150mm",
            "Midtervange venstre +150 mm",
            "CONV_01M_Frame_Side_L_Mid_150mm · 161,8 × 17,7 × 42,6 mm",
            "CONV_01M_Frame_Side_L_Mid_150mm",
            qty_str="0 / 1 / 2 stk.",
            material="PLA+", print_info="Uden støtte · MK4 modul",
            **r01m,
        ),
        SheetSpec(
            6, "01B", "AAMS-CONV-01B_Frame_Side_L_Rear",
            "Bagvange venstre (MK4 modul)",
            "CONV_01B_Frame_Side_L_Rear · 155,9 × 17,7 × 42,6 mm",
            "CONV_01B_Frame_Side_L_Rear",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+", print_info="Uden støtte · Plade 1",
            **r01b,
        ),
        SheetSpec(
            7, "02", "AAMS-CONV-02_Frame_Side_R_VALGFRI",
            "Sidevange højre 300 mm (Valgfri 1-styk)",
            "CONV_02_Frame_Side_R · 300,0 × 40,0 × 42,6 mm",
            "CONV_02_Frame_Side_R",
            qty_str="0 / 0 / 0 (valgfri 1-stk.)",
            material="PLA+", print_info="Storformat >= 350 mm",
            **r02,
        ),
        SheetSpec(
            8, "02A", "AAMS-CONV-02A_Frame_Side_R_Front",
            "Forvange højre (MK4 modul)",
            "CONV_02A_Frame_Side_R_Front · 155,9 × 17,7 × 42,6 mm",
            "CONV_02A_Frame_Side_R_Front",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+", print_info="Uden støtte · Plade 2",
            **r02a,
        ),
        SheetSpec(
            9, "02M", "AAMS-CONV-02M_Frame_Side_R_Mid_150mm",
            "Midtervange højre +150 mm",
            "CONV_02M_Frame_Side_R_Mid_150mm · 161,8 × 17,7 × 42,6 mm",
            "CONV_02M_Frame_Side_R_Mid_150mm",
            qty_str="0 / 1 / 2 stk.",
            material="PLA+", print_info="Uden støtte · MK4 modul",
            **r02m,
        ),
        SheetSpec(
            10, "02B", "AAMS-CONV-02B_Frame_Side_R_Rear",
            "Bagvange højre m. FC-03 konsol",
            "CONV_02B_Frame_Side_R_Rear · 155,9 × 40,0 × 42,6 mm",
            "CONV_02B_Frame_Side_R_Rear",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+", print_info="Organisk støtte · Plade 2",
            **r02b,
        ),

        # --- DRIVLINJE & KÆDE (Ark 11..14) ---
        SheetSpec(
            11, "03", "AAMS-CONV-03_Motor_Mount",
            "NEMA 17 motorhus (41,0 mm standoff)",
            "CONV_03_Motor_Mount · 60,0 × 47,0 × 46,0 mm",
            "CONV_03_Motor_Mount",
            qty_str="1 / 1 / 1 stk.",
            material="PETG (varmekrav)",
            print_info="Organisk støtte · Plade 2",
            dims=[
                LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 30.0), "H", offset=15.5),
                LinDim("Z1", Ax(-25.0, 18.0, 0.0, 2.1), Ax(25.0, 18.0, 0.0, 2.1), "H", offset=8.5),
                LinDim("Z1", Ext("Z", "min", -23.0), Ext("Z", "max", 23.0), "V", offset=-8.5),
                DiaDim("Z1", Ax(0.0, -17.75, 0.0, 11.5), angle_deg=-60.0, leader_len=21.0, shelf_dir=1, tol_str=" (NEMA)"),
                DiaDim("Z1", Ax(15.5, -17.25, -15.5, 1.7), angle_deg=-25.0, leader_len=16.0, shelf_dir=1, prefix="4× "),
                # Z2 Plan
                LinDim("Z2", Ext("Y", "min", -20.5), Ext("Y", "max", 26.5), "V", offset=-8.5),
                # Z3 Side
                LinDim("Z3", Ax(-15.5, -17.25, -15.5, 1.7), Ax(-15.5, -17.25, 15.5, 1.7), "V", offset=9.0),
                # Z4 Snit A-A: 6,5 mm motorflange
                LinDim("Z4", Pl("Y", -20.5), Pl("Y", -14.0), "V", offset=-9.5, label="6,5"),
                LinDim("Z4", Ext("Y", "min", -20.5), Ext("Y", "max", 26.5), "V", offset=9.5),
                # Z5 Snit B-B: øreboring + pilot
                DiaDim("Z5", Ax(-25.0, 18.0, 0.0, 2.1), angle_deg=135.0, leader_len=11.0, shelf_dir=-1, prefix="2× "),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.XY, title="SNIT A-A · MOTORFLANGE (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
                SectionSpec("Z5", "B", "Z2", bd.Plane.XZ, title="SNIT B-B · KOBLINGSKAMMER (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            notes=[
                "SKAL printes i PETG pga. 55–65 °C temperatur fra NEMA 17 steppermotor.",
                "6,5 mm motorflange giver 3,5 mm gevindindgreb til 4× M3×10 uden bundning i motor.",
                "Monteringsører X = ±25,0 fastgøres til CONV_01A med 2× M4×12 og M4 møtrikker.",
                "Integreret løbekant støtter drivakselens venstre 608ZZ kugleleje.",
            ],
        ),
        SheetSpec(
            12, "04", "AAMS-CONV-04_Drive_Sprocket_12T",
            "12T dual-track drivkædehjul",
            "CONV_04_Drive_Sprocket_12T · 60,0 × 50,4 × 60,0 mm",
            "CONV_04_Drive_Sprocket_12T",
            qty_str="1 / 1 / 1 stk.",
            material="PETG (varmekrav)",
            print_info="Organisk støtte · Plade 2",
            dims=[
                LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 30.0), "H", offset=9.0),
                DiaDim("Z1", Ax(0.0, 0.0, 0.0, 4.08), angle_deg=-45.0, leader_len=35.0, shelf_dir=1, tol_str=" (+0,15/-0,05)"),
                DiaDim("Z1", Ax(15.65, 0.0, 4.19, 3.5), angle_deg=35.0, leader_len=15.0, shelf_dir=1, prefix="6× "),
                LinDim("Z2", Ext("Y", "min", -25.2), Ext("Y", "max", 25.2), "V", offset=-8.5),
                DiaDim("Z3", Ax(0.0, 25.2, 0.0, 5.6), angle_deg=135.0, leader_len=36.0, shelf_dir=-1),
                # Z4 Snit A-A: spor & lejenæser
                LinDim("Z4", Ext("Y", "min", -25.2), Ext("Y", "max", 25.2), "H", offset=-8.5),
                LinDim("Z4", Pt(0.0, 0.0, -4.08), Pt(0.0, 0.0, 4.08), "V", offset=9.5, prefix="Ø", tol_str=" (+0,15/-0,05)"),
                # Z5 Detalje B: Split-clamp klemnav M3x14
                DiaDim("Z5", Ax(-0.84, -13.5, 3.14, 1.6), angle_deg=45.0, leader_len=18.0, shelf_dir=1, prefix="2× ", tol_str=" (M3×14 Split-Clamp)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.YZ, title="SNIT A-A · NAV & NÆSER (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z1", center_3d=(0.0, -12.8, 12.0), box_size=(18.0, 14.0, 22.0), view="top", scale=2.0, circle_r_parent=7.0, title="DETALJE B · PINOLHUL (SKALA 2:1)", label_offset_mm=(-42.0, -20.0)),
            ],
            notes=[
                "12 tænder ved p = 15,0 mm giver 180,0 mm/omdr. og delecirkel D = 57,96 mm.",
                "Låses med 2× 90°-forskudte 360° PETG split-clamp klemnav (1,2 mm spalte + M3×14 + M3 møtrik) mod Ø8 aksel.",
                "Integrerede Ø11,2 mm lejenæser (Y = ±25,2) trykker kun på 608ZZ inderring.",
                "PETG anbefales pga. akselvarme fra NEMA 17 gennem metalkoblingen.",
            ],
        ),
        SheetSpec(
            13, "05", "AAMS-CONV-05_Idler_Sprocket_12T",
            "12T dual-track medløberkædehjul",
            "CONV_05_Idler_Sprocket_12T · 60,0 × 50,4 × 60,0 mm",
            "CONV_05_Idler_Sprocket_12T",
            qty_str="1 / 1 / 1 stk.",
            material="PETG (anbefales)",
            print_info="Organisk støtte · Plade 2",
            dims=[
                LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 30.0), "H", offset=9.0),
                DiaDim("Z1", Ax(0.0, 0.0, 0.0, 4.08), angle_deg=140.0, leader_len=32.0, shelf_dir=-1, tol_str=" (+0,15/-0,05)"),
                DiaDim("Z1", Ax(15.65, 0.0, 4.19, 3.5), angle_deg=35.0, leader_len=15.0, shelf_dir=1, prefix="6× "),
                LinDim("Z2", Ext("Y", "min", -25.2), Ext("Y", "max", 25.2), "V", offset=-8.5),
                DiaDim("Z3", Ax(0.0, 25.2, 0.0, 5.6), angle_deg=135.0, leader_len=36.0, shelf_dir=-1),
                LinDim("Z4", Ext("Y", "min", -25.2), Ext("Y", "max", 25.2), "H", offset=-8.5),
                LinDim("Z4", Pt(0.0, 0.0, -4.08), Pt(0.0, 0.0, 4.08), "V", offset=9.5, prefix="Ø", tol_str=" (+0,15/-0,05)"),
                DiaDim("Z5", Ax(-3.14, 13.5, -0.84, 1.6), angle_deg=45.0, leader_len=16.0, shelf_dir=1, prefix="1× ", tol_str=" (M3×14 Split-Clamp)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.YZ, title="SNIT A-A · NAV & NÆSER (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z1", center_3d=(0.0, 12.8, 12.0), box_size=(18.0, 14.0, 22.0), view="top", scale=2.0, circle_r_parent=7.0, title="DETALJE B · PINOLHUL (SKALA 2:1)", label_offset_mm=(-24.0, -24.0)),
            ],
            notes=[
                "Identisk tandprofil med drivhjul (12T, 180,0 mm/omdr.); overfører rotation til encoder.",
                "Låses fast på medløberaksel med 1× PETG split-clamp klemnav (M3×14 + M3 møtrik, nul akselgrater).",
                "Rund Ø8,16 mm boring kræver ingen D-slibning på Ø8 × 95 mm rustfri aksel.",
                "PETG anbefales for langvarig krybefri fastspænding af pinolskruen.",
            ],
        ),
        SheetSpec(
            14, "06", "AAMS-CONV-06_Chain_Link",
            "Kædeled (p = 15,0 mm)",
            "CONV_06_Chain_Link · 20,0 × 48,0 × 6,7 mm",
            "CONV_06_Chain_Link",
            qty_str="44 (+2 res.) / 64 / 84",
            material="PETG (4-5 vægge, støtteløs)",
            print_info="Uden støtte · Plade 4A/4B",
            cl_rmin=0.9,
            dims=[
                LinDim("Z1", Ax(-7.5, 0.0, -1.2, 1.18), Ax(7.5, 6.8, -1.2, 1.18), "H", offset=-8.0),
                LinDim("Z1", Ext("X", "min", -10.53), Ext("X", "max", 10.53), "H", offset=8.5),
                LinDim("Z1", Ext("Z", "min", -4.23), Pl("Z", 3.0), "V", offset=-9.0),
                LinDim("Z2", Ext("Y", "min", -24.0), Ext("Y", "max", 24.0), "V", offset=9.0),
                LinDim("Z3", Ext("Y", "min", -24.0), Ext("Y", "max", 24.0), "H", offset=8.0),
                LinDim("Z4", Pt(7.5, -20.4, -2.175), Pt(7.5, -20.4, -0.179), "V", offset=-9.5, label="2× 2,00 TD"),
                LinDim("Z4", Pt(7.5, -6.8, -2.38), Pt(7.5, -6.8, 0.366), "V", offset=9.5, label="2× 2,75 TD"),
                LinDim("Z5", Pt(-7.5, 0.0, -2.38), Pt(-7.5, 0.0, 0.366), "V", offset=9.5, label="3× 2,75 TD"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane(origin=(7.5, 0.0, -1.2), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · AKSE X=+7,5 (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
                SectionSpec("Z5", "B", "Z2", bd.Plane(origin=(-7.5, 0.0, -1.2), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT B-B · AKSE X=-7,5 (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            notes=[
                "Deling p = 15,0 mm mellem hængselaksler; samlet kædebredde 48,0 mm.",
                "Rev K2 (PETG): 2 yderøjer Ø1,95 (prespasning) + indre øjer Ø2,36 (frit løb) m. 45° teardrop-top til Ø2,0 × 47,6 mm stift.",
                "Test pasning på Testplade 0 før serieprint af 44 (+2 reserve) stk.",
                "Printes fladt uden støttemateriale; undgå støtte i stifthuller.",
            ],
        ),

        # --- SENSORIK, ENCODER, ELEKTRONIK, SLISKE, BEN, PUCK, LÅG, SLÆDE (Ark 15..22) ---
        SheetSpec(
            15, "07", "AAMS-CONV-07_Sensor_Gantry",
            "Sensorportal (RGB + M12)",
            "CONV_07_Sensor_Gantry · 47,5 × 103,4 × 107,5 mm",
            "CONV_07_Sensor_Gantry",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+",
            print_info="Støtteløs (-X ned) · Plade 3",
            dims=[
                LinDim("Z1", Ext("X", "min", -22.0), Ext("X", "max", 25.5), "H", offset=9.0),
                LinDim("Z1", Ext("Z", "min", -57.0), Ext("Z", "max", 64.0), "V", offset=-8.5),
                LinDim("Z1", Ax(-11.5, -48.6, -33.5, 2.1), Ax(7.5, -48.6, -33.5, 2.1), "H", offset=-8.0),
                # Z2 Plan: bredde 110,3 og M12 / RGB adskillelse 25,0
                LinDim("Z2", Ext("Y", "min", -54.7), Ext("Y", "max", 55.6), "V", offset=-9.0),
                LinDim("Z2", Ax(-10.0, 0.0, 56.95, 4.5), Ax(15.0, 0.0, 58.5, 6.1), "H", offset=8.5),
                # Z3 Side: puck-styr 37,5
                LinDim("Z3", Pl("Y", -18.75), Pl("Y", 18.75), "H", offset=-8.0),
                # Z4 Snit A-A: 25 mm C-C + M12 Ø12,2
                LinDim("Z4", Ax(-10.0, 0.0, 56.95, 4.5), Ax(15.0, 0.0, 58.5, 6.1), "H", offset=9.0),
                DiaDim("Z4", Ax(15.0, 0.0, 58.5, 6.1), angle_deg=45.0, leader_len=12.0, shelf_dir=1, tol_str=" (M12)"),
                # Z5 Detalje B: Topbjælke m. 2x Ø2,2 (15,24 C-C)
                LinDim("Z5", Pt(-17.62, 8.72, 56.95), Pt(-2.38, 8.72, 56.95), "H", offset=9.0),
                DiaDim("Z5", Ax(-0.58, 7.62, 56.95, 1.1), angle_deg=45.0, leader_len=11.0, shelf_dir=1, prefix="2× ", tol_str=" (M2,5×6)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · SENSORLOMMER (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(2.5, 0.0, 56.0), box_size=(46.0, 32.0, 20.0), view="top", scale=1.0, circle_r_parent=10.0, title="DETALJE B · TOPBJÆLKE (SKALA 1:1)", label_offset_mm=(12.0, -10.0)),
            ],
            notes=[
                "TCS34725 RGB ved X = -10,0 (2× Ø2,2 slids, 15,24 mm C-C til M2,5×6) og M12 ved X = +15,0 (25,0 mm C-C).",
                "Integrerede styrekanter (37,5 mm lysning) centrerer Ø35,0 mm puck over kæden.",
                "4× Ø4,2 huller (2 pr. ben) spændes i 2020 V-Slot ved X = 120,0; 4 kabelstrips-øjer (Z = -16/-1/15/31).",
                "Printes fladt på -X bagplan (ryggen ned) helt uden støttemateriale.",
            ],
        ),
        SheetSpec(
            16, "08", "AAMS-CONV-08_Encoder_Wheel_20Slot",
            "20-slids optisk encoderskive",
            "CONV_08_Encoder_Wheel_20Slot · Ø35,6 × 21,2 mm",
            "CONV_08_Encoder_Wheel_20Slot",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+ (støtteløs)",
            print_info="Uden støtte · Testplade 0",
            dims=[
                LinDim("Z1", Ext("X", "min", -17.8), Ext("X", "max", 17.8), "H", offset=9.0),
                DiaDim("Z1", Ax(0.0, -9.1, 0.0, 4.08), angle_deg=-42.0, leader_len=36.0, shelf_dir=1, tol_str=" (+0,15/-0,05)"),
                DiaDim("Z1", Ax(0.0, 1.5, 0.0, 17.8), angle_deg=135.0, leader_len=8.0, shelf_dir=-1),
                LinDim("Z2", Ext("Y", "min", -19.7), Ext("Y", "max", 1.5), "V", offset=-9.0),
                DiaDim("Z3", Ax(0.0, -8.0, 0.0, 9.7), angle_deg=35.0, leader_len=10.0, shelf_dir=1),
                # Z4 Snit A-A: 10,0 krave + 5,76 lomme + 1,7 spacer
                LinDim("Z4", Pl("Y", -18.0), Pl("Y", -8.0), "H", offset=9.0),
                LinDim("Z4", Pl("Y", -15.88), Pl("Y", -10.12), "H", offset=-8.5),
                # Z5 Detalje B: spalter
                DiaDim("Z5", Ax(3.5, -13.0, 6.9, 1.65), angle_deg=45.0, leader_len=18.0, shelf_dir=1, tol_str=" (M3×14 Split-Clamp)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.YZ, title="SNIT A-A · KRAVE & SPACER (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(0.0, -13.0, 3.0), box_size=(20.0, 14.0, 20.0), view="top", scale=2.0, circle_r_parent=6.5, title="DETALJE B · PINOLHUL (SKALA 2:1)", label_offset_mm=(-14.0, -16.0)),
            ],
            notes=[
                "20 optiske spalter (18° deling, R 10,7..16,4 mm) giver 9,0 mm båndvandring pr. spalte.",
                "10,0 mm bred Ø19,4 mm split-clamp klemkrave (1,2 mm spalte + M3×14 + M3 møtrik) sikrer nul akselgrater.",
                "Indbygget Ø11,2 mm spacer (1,7 mm) holder fri afstand til højre 608ZZ kugleleje.",
                "Printes fladt på skivesiden uden støttemateriale.",
            ],
        ),
        SheetSpec(
            17, "09", "AAMS-CONV-09_Electronics_Box_ESP32",
            "4-zone styreboks (ESP32 + TMC2209)",
            "CONV_09_Electronics_Box_ESP32 · 147,4 × 84,0 × 47,5 mm",
            "CONV_09_Electronics_Box_ESP32",
            qty_str="1 / 1 / 1 stk.",
            material="PETG (varmekrav)",
            print_info="Flad bund · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -73.7), Ext("X", "max", 73.7), "H", offset=9.0),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 47.5), "V", offset=-8.5),
                LinDim("Z2", Ext("Y", "min", -42.0), Ext("Y", "max", 42.0), "V", offset=-9.0),
                LinDim("Z2", Ax(-65.0, -36.0, 43.6, 2.1), Ax(65.0, -36.0, 43.6, 2.1), "H", offset=8.5),
                LinDim("Z2", Ax(-66.5, -22.0, 30.05, 1.6), Ax(-66.5, 22.0, 30.05, 1.6), "V", offset=14.0),
                DiaDim("Z3", Ax(22.0, 33.5, 15.0, 5.75), angle_deg=45.0, leader_len=22.0, shelf_dir=1, tol_str=" (DC-jack)"),
                # Z4 Snit A-A: indre højde Z=2..31,5
                LinDim("Z4", Pl("Z", 2.0), Pl("Z", 31.5), "V", offset=9.5),
                # Z5 Detalje B: TMC2209 sokkel 35,5 x 35,5
                LinDim("Z5", Ax(28.75, -17.75, 2.0, 1.38), Ax(64.25, -17.75, 2.0, 1.38), "H", offset=9.0),
                DiaDim("Z5", Ax(64.25, 17.75, 2.0, 1.38), angle_deg=45.0, leader_len=10.0, shelf_dir=1, prefix="10× ", tol_str=" (M3×6)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · PCB ZONER (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(46.5, 0.0, 6.0), box_size=(50.0, 46.0, 16.0), view="top", scale=1.0, circle_r_parent=11.0, title="DETALJE B · TMC2209 Z4 (SKALA 1:1)", label_offset_mm=(14.0, -16.0)),
            ],
            notes=[
                "SKAL printes i PETG pga. varmeudvikling fra TMC2209-køleprofil og LM2596S.",
                "4 tårne ved (±65; ±36) skrues op i V-Slot bundspor med 4× M4×10 og T-møtrikker.",
                "PCB-huller (Ø2,76×5,0): W5500 X=-28,5/-5,5 Y=-25/+17; LM2596S (+3,9;-14,95)/(+19,1;+14,2); TMC X=+28,75/+64,25 Y=±17,75.",
                "Alle 10× Ø2,76 × 5,0 blindboringer: ISO 4762 M3×6 skærer gevind direkte i PETG (maks. 0,4 Nm, 1,5 mm bundhud).",
            ],
        ),
        SheetSpec(
            19, "11", "AAMS-CONV-11_Support_Leg",
            "Tværgående støtteben (2020 V-Slot)",
            "CONV_11_Support_Leg_x2 · 18,0 × 118,0 × 64,0 mm",
            "CONV_11_Support_Leg_x2",
            qty_str="2 / 2 / 2 stk.",
            material="PLA+",
            print_info="Flad side · støtteløs",
            part_transform=bd.Rot(0.0, 0.0, 90.0),
            dims=[
                # Koordinater efter Rot(0,0,90): gammel Y -> ny -X, gammel X -> ny +Y
                LinDim("Z1", Ext("X", "min", -65.0), Ext("X", "max", 65.0), "H", offset=9.0),
                LinDim("Z1", Ax(-48.4, 0.0, 56.0, 2.1), Ax(48.4, 0.0, 56.0, 2.1), "H", offset=-8.5),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 64.0), "V", offset=-8.5),
                LinDim("Z2", Ax(-58.0, 0.0, 5.0, 2.2), Ax(58.0, 0.0, 5.0, 2.2), "H", offset=-8.5),
                LinDim("Z2", Ext("Y", "min", -9.0), Ext("Y", "max", 9.0), "V", offset=-8.5),
                LinDim("Z3", Ext("Y", "min", -9.0), Ext("Y", "max", 9.0), "H", offset=8.0),
                # Z4 Snit A-A: V-Slot støtte Z=46..64
                LinDim("Z4", Pl("Z", 46.0), Pl("Z", 64.0), "V", offset=9.5),
                DiaDim("Z4", Ax(-48.4, 0.0, 56.0, 2.1), angle_deg=135.0, leader_len=10.0, shelf_dir=-1, prefix="2× ", tol_str=" (M4×10)"),
                # Z5 Detalje B: fodflange m. valgfri bordhul
                DiaDim("Z5", Ax(-58.0, 0.0, 5.0, 2.2), angle_deg=30.0, leader_len=22.0, shelf_dir=1, prefix="2× ", tol_str=" (bord M4)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · SØJLEPROFIL (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(-58.0, 0.0, 5.0), box_size=(16.0, 18.0, 16.0), view="top", scale=2.0, circle_r_parent=5.5, title="DETALJE B · FODHUL (SKALA 2:1)", label_offset_mm=(-10.0, -10.0)),
            ],
            notes=[
                "Løfter 2020 V-Slot til centerhøjde Z = 56,0 og båndaksel til DECK_Z = 82,0 over bordplade.",
                "Monteres ved X = 35,0 og X = 205,0 med 4× M4×10 og T-møtrikker -> 152,0 mm spænd til styreboks.",
                "Fodhuller 2× Ø4,2 ved ±54,9 mm er til valgfri bordfastgørelse M4 (ikke i kit).",
                "Printes liggende på flad 18 mm sideprofil helt uden støttemateriale.",
            ],
        ),
        SheetSpec(
            20, "12", "AAMS-CONV-12_Workpiece_Puck_35mm",
            "Kalibreret emne-puck Ø35 mm",
            "CONV_12_Workpiece_Puck_35mm · Ø35,0 × 18,0 mm",
            "CONV_12_Workpiece_Puck_35mm",
            qty_str="5 / 5 / 5 stk.",
            material="Mat farve-PLA (5 farver)",
            print_info="Plade 5 · M601 Z=17,20",
            dims=[
                DiaDim("Z1", Ax(0.0, 0.0, 0.0, 17.5), angle_deg=35.0, leader_len=10.0, shelf_dir=1),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 18.0), "V", offset=-9.0),
                DiaDim("Z2", Ax(0.0, 0.0, 14.0, 12.5), angle_deg=135.0, leader_len=12.0, shelf_dir=-1),
                DiaDim("Z3", Ax(0.0, 0.0, 4.9, 15.8), angle_deg=-40.0, leader_len=10.0, shelf_dir=1),
                # Z4 Snit A-A: M601 stålskive-lomme Ø18,4 & topdække 0,80
                LinDim("Z4", Pl("Z", 15.2), Pl("Z", 17.2), "V", offset=-10.0),
                LinDim("Z4", Pl("Z", 17.2), Pl("Z", 18.0), "V", offset=10.0, label="0,8"),
                DiaDim("Z5", Ax(0.0, 0.0, 15.2, 9.2), angle_deg=45.0, leader_len=14.0, shelf_dir=1),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · M601 SKIVELOMME (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z4", center_3d=(0.0, 0.0, 16.0), box_size=(22.0, 22.0, 6.0), view="top", scale=2.0, circle_r_parent=9.0, title="DETALJE B · SKIVELOMME (SKALA 2:1)", label_offset_mm=(10.0, 10.0)),
            ],
            notes=[
                "Ydre profil med talje Ø31,6 passer direkte til Pakke 1 og Pakke 3 gribere.",
                "Indbygget Ø18,4 × 2,0 mm pause-lomme ved Z = 15,2..17,2 til DIN 9021 M6 kulstofstålskive.",
                "BRUG KUN forzinket kulstofstålskive (IKKE rustfri A2/A4); dækkes af 0,80 mm mat PLA.",
                "Plade 5 stopper automatisk ved M601 pause Z = 17,20 (lag 86) for ilægning.",
            ],
        ),
        SheetSpec(
            21, "13", "AAMS-CONV-13_Electronics_Box_Lid",
            "Ventileret låg til styreboks",
            "CONV_13_Electronics_Box_Lid · 147,4 × 62,0 × 7,2 mm (m. Returskinner)",
            "CONV_13_Electronics_Box_Lid",
            qty_str="1 / 1 / 1 stk.",
            material="PETG (anbefalet)",
            print_info="Integrerede returskinner · Plade 3",
            dims=[
                LinDim("Z1", Ext("X", "min", -73.7), Ext("X", "max", 73.7), "H", offset=9.0),
                LinDim("Z1", Ext("Z", "min", -2.45), Ext("Z", "max", 4.75), "V", offset=-9.0),
                LinDim("Z2", Ext("Y", "min", -31.0), Ext("Y", "max", 31.0), "V", offset=-9.0),
                LinDim("Z2", Ax(-66.5, -22.0, -0.3, 1.7), Ax(66.5, -22.0, -0.3, 1.7), "H", offset=8.5),
                LinDim("Z2", Ax(-66.5, -22.0, -0.3, 1.7), Ax(-66.5, 22.0, -0.3, 1.7), "V", offset=9.0),
                LinDim("Z3", Ext("Y", "min", -31.0), Ext("Y", "max", 31.0), "H", offset=8.0),
                # Z4 Detalje B: hjørneundersænkning M3x8
                DiaDim("Z4", Ax(-66.5, -22.0, -0.3, 1.7), angle_deg=135.0, leader_len=18.0, shelf_dir=-1, prefix="4× ", tol_str=" (M3×8)"),
                DiaDim("Z4", Ax(-66.5, -22.0, -0.05, 3.1), angle_deg=-45.0, leader_len=18.0, shelf_dir=1, prefix="4× "),
                # Z5 Snit A-A: skruehoved & tykkelse
                LinDim("Z5", Ext("Z", "min", -2.45), Ext("Z", "max", 4.75), "V", offset=-9.0),
            ],
            sections=[
                SectionSpec("Z5", "A", "Z2", bd.Plane(origin=(0.0, -22.0, 0.0), x_dir=(1.0, 0.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · HUL-TVÆRSNIT (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z4", "B", "Z2", center_3d=(-66.5, -22.0, -0.5), box_size=(16.0, 16.0, 6.0), view="top", scale=2.0, circle_r_parent=6.0, title="DETALJE B · FORSÆNKNING (SKALA 2:1)", label_offset_mm=(10.0, -10.0)),
            ],
            notes=[
                "Monteres oven på CONV_09 i de 4 indvendige tårne (±66,5; ±22,0) med 4× ISO 4762 M3×8.",
                "Lågoverflade ligger i Z = 34,0 og skruehoveder i Z = 35,70 -> 3,64 mm fri under slæk returkæde.",
                "Ventilationsslidser sidder direkte over TMC2209-køleprofil og LM2596S.",
                "Printes med oversiden nedad på byggepladen uden støttemateriale.",
            ],
        ),
        SheetSpec(
            22, "14", "AAMS-CONV-14_Tensioner_Slider",
            "Kædestrammer-slæde",
            "CONV_14_Tensioner_Slider_x2 · 32,6 × 7,0 × 26,8 mm",
            "CONV_14_Tensioner_Slider_x2",
            qty_str="2 / 2 / 2 stk.",
            material="PETG",
            print_info="Uden støtte · møtriklomme op",
            dims=[
                LinDim("Z1", Ext("X", "min", -14.5), Ext("X", "max", 19.8), "H", offset=9.0),
                LinDim("Z1", Ext("Z", "min", -14.5), Ext("Z", "max", 14.5), "V", offset=-8.5),
                DiaDim("Z1", Ax(0.0, 0.0, 0.0, 11.075), angle_deg=-42.0, leader_len=24.0, shelf_dir=1, tol_str=" (±0,10)"),
                LinDim("Z2", Ext("Y", "min", -3.5), Ext("Y", "max", 3.5), "V", offset=-9.0),
                DiaDim("Z3", Ax(18.76, 0.0, 0.0, 1.7), angle_deg=35.0, leader_len=8.5, shelf_dir=1, tol_str=" (M3)"),
                LinDim("Z4", Ext("Y", "min", -3.5), Ext("Y", "max", 3.5), "V", offset=-8.5),
                LinDim("Z4", Ax(12.96, 0.0, 0.0, 1.7), Ext("X", "max", 19.8), "H", offset=-8.5),
                LinDim("Z5", Pt(0.0, 0.0, 11.075), Pt(0.0, 0.0, 14.5), "V", offset=-9.5, label="3,425"),
                DiaDim("Z5", Ax(0.0, 0.0, 0.0, 11.075), angle_deg=-45.0, leader_len=24.0, shelf_dir=1, tol_str=" (±0,10)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.XY, title="SNIT A-A · M3 LOMME (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
                SectionSpec("Z5", "B", "Z2", bd.Plane.XZ, title="SNIT B-B · LEJESÆDE (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            notes=[
                "Lejesæde Ø22,15 ±0,10 mm = 608ZZ (Ø22) + 0,15 mm nominel frigang; lejet skubbes i med let håndpres.",
                "Top- og bundvæg på 2,325 mm giver fuld styrke omkring møtriklommen.",
                "Slædevandring [-0,5; +1,5] mm justeres med M3×16 trækskrue og M3 møtrik.",
                "Printes fladt uden støttemateriale med M3-møtriklomme vendt opad.",
            ],
        ),
        SheetSpec(
            18, "10", "AAMS-CONV-10_Sorting_Chute_End",
            "Udløbssliske (22° hældning)",
            "CONV_10_Sorting_Chute_End · 59,4 × 73,6 × 30,2 mm",
            "CONV_10_Sorting_Chute_End",
            qty_str="1 / 1 / 1 stk.",
            material="PLA+",
            print_info="68° lip · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -17.2), Ext("X", "max", 42.166), "H", offset=9.0),
                LinDim("Z1", Ext("Z", "min", -17.982), Ext("Z", "max", 12.193), "V", offset=-8.5),
                AngDim("Z1", Ext("X", "max", 42.166), 158.0, 180.0, radius_mm=14.0, label="22°"),
                LinDim("Z2", Pl("Y", -22.8), Pl("Y", 22.8), "V", offset=9.0),
                LinDim("Z2", Ext("Y", "min", -36.8), Ext("Y", "max", 36.8), "V", offset=-9.0),
                LinDim("Z3", Pl("Y", -26.0), Pl("Y", 26.0), "H", offset=-8.0),
                DiaDim("Z5", Ax(-13.0, -34.0, 3.0, 2.1), angle_deg=135.0, leader_len=11.0, shelf_dir=-1, prefix="2× ", tol_str=" (M4)"),
                LinDim("Z5", Ext("X", "min", -17.2), Ax(-13.0, -34.0, 3.0, 2.1), "H", offset=-8.5),
                LinDim("Z5", Ax(-13.0, -34.0, 3.0, 2.1), Ext("Z", "max", 12.193), "V", offset=9.0),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · SLISKEPROFIL (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z1", center_3d=(-13.0, -34.5, 3.0), box_size=(14.0, 14.0, 16.0), view="front", scale=2.0, circle_r_parent=6.5, title="DETALJE B · ØRE M4 (SKALA 2:1)", label_offset_mm=(-14.0, 13.0)),
            ],
            notes=[
                "Indvendig sliskebredde 45,6 mm styrer Ø35,0 mm puck sikkert ud af kæden.",
                "Ørehuller flugter med vangernes M4-hul ved X = 263,5 og Z = 97 over bordplade.",
                "For-indsæt M4 møtrikker i CONV_01B og CONV_02B før endelig båndsamling.",
                "Printes stående på flad udløbslæbe uden støttemateriale (68° selvstøttende).",
            ],
        ),
    ] + _build_asm_and_cots_sheets() + _build_hd_and_diverter_sheets()


def _make_vslot_profile(length: float) -> bd.Shape:
    with bd.BuildPart() as vs_bp:
        bd.Box(length, 20.0, 20.0)
        for sz in (-9.1, 9.1):
            with bd.Locations((0.0, 0.0, sz)):
                bd.Box(length + 2.0, 6.0, 1.8, mode=bd.Mode.SUBTRACT)
        for sy_slot in (-9.1, 9.1):
            with bd.Locations((0.0, sy_slot, 0.0)):
                bd.Box(length + 2.0, 1.8, 6.0, mode=bd.Mode.SUBTRACT)
    return vs_bp.part


def _make_asm_subcomponents(parts: dict[str, bd.Shape]) -> dict[str, Any]:
    with bd.BuildPart() as cpl_bp:
        with bd.Locations(bd.Pos(0.0, -48.0, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=9.5, height=25.0)
        with bd.Locations(bd.Pos(0.0, -54.5, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=2.55, height=13.0, mode=bd.Mode.SUBTRACT)
        with bd.Locations(bd.Pos(0.0, -42.5, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=4.05, height=15.0, mode=bd.Mode.SUBTRACT)
    with bd.BuildPart() as nema_bp:
        with bd.Locations((0.0, -93.5, vci.DECK_Z)):
            bd.Box(42.3, 40.0, 42.3)
        with bd.Locations((0.0, -108.0, vci.DECK_Z - 26.0)):
            bd.Box(14.0, 12.0, 14.0)
        with bd.Locations(bd.Pos(0.0, -72.5, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=11.0, height=2.0)
        with bd.Locations(bd.Pos(0.0, -61.5, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=2.5, height=24.0)
    with bd.BuildPart() as driven_sh:
        with bd.Locations(bd.Pos(0.0, 1.0, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=4.0, height=95.0)
    with bd.BuildPart() as idler_sh:
        with bd.Locations(bd.Pos(vci.CENTER_DIST, 5.5, vci.DECK_Z) * bd.Rot(90, 0, 0)):
            bd.Cylinder(radius=4.0, height=95.0)

    bearings = []
    for x_p in (0.0, vci.CENTER_DIST):
        for y_p in (-vci.RAIL_Y, vci.RAIL_Y):
            with bd.BuildPart() as b608:
                with bd.Locations(bd.Pos(x_p, y_p, vci.DECK_Z) * bd.Rot(90, 0, 0)):
                    bd.Cylinder(radius=11.0, height=7.0)
                    bd.Cylinder(radius=4.0, height=9.0, mode=bd.Mode.SUBTRACT)
            bearings.append(b608.part)

    collars, shims = [], []
    for cx_c, cy_c, sy_s in ((0.0, 38.0, 33.25), (vci.CENTER_DIST, -38.0, -33.25)):
        with bd.BuildPart() as col_bp:
            with bd.Locations(bd.Pos(cx_c, cy_c, vci.DECK_Z) * bd.Rot(90, 0, 0)):
                bd.Cylinder(radius=8.0, height=8.0)
                bd.Cylinder(radius=4.0, height=10.0, mode=bd.Mode.SUBTRACT)
        with bd.BuildPart() as shm_bp:
            with bd.Locations(bd.Pos(cx_c, sy_s, vci.DECK_Z) * bd.Rot(90, 0, 0)):
                bd.Cylinder(radius=5.5, height=1.5)
                bd.Cylinder(radius=4.0, height=3.0, mode=bd.Mode.SUBTRACT)
        collars.append(col_bp.part)
        shims.append(shm_bp.part)

    washers = []
    for rx, ry, rz in ((0.0, 32.9, vci.DECK_Z + 15.2), (vci.CENTER_DIST + 0.5, -32.9, vci.DECK_Z + 16.2), (vci.CENTER_DIST + 0.5, 32.9, vci.DECK_Z + 16.2)):
        with bd.BuildPart() as rw:
            with bd.Locations(bd.Pos(rx, ry, rz) * bd.Rot(90, 0, 0)):
                bd.Cylinder(radius=6.0, height=0.8)
        washers.append(rw.part)

    with bd.BuildPart() as m12_bp:
        with bd.Locations((vci.GANTRY_X + 15.0, 0.0, 164.59)):
            bd.Cylinder(radius=5.9, height=62.0)
        with bd.Locations((vci.GANTRY_X + 15.0, 0.0, vci.DECK_Z + 7.5 + 51.0)):
            bd.Cylinder(radius=9.82, height=4.0)
        with bd.Locations((vci.GANTRY_X + 15.0, 0.0, vci.DECK_Z + 7.5 + 66.0)):
            bd.Cylinder(radius=9.82, height=4.0)

    with bd.BuildPart() as rgb_bp:
        with bd.Locations((vci.GANTRY_X - 10.0, 0.0, vci.DECK_Z + 7.5 + 61.72)):
            bd.Box(20.32, 20.32, 1.56)
        with bd.Locations((vci.GANTRY_X - 10.0, -8.5, vci.DECK_Z + 7.5 + 63.60)):
            bd.Box(17.8, 2.4, 2.2)

    with bd.BuildPart() as fc03_bp:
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
    fc03_part = fc03_bp.part.moved(bd.Pos(vci.CENTER_DIST - 30.8, 52.5, vci.DECK_Z - 5.4))

    return {
        "cpl": cpl_bp.part,
        "nema": nema_bp.part,
        "driven_sh": driven_sh.part,
        "idler_sh": idler_sh.part,
        "bearings": bearings,
        "collars": collars,
        "shims": shims,
        "washers": washers,
        "m12": m12_bp.part,
        "rgb": rgb_bp.part,
        "fc03": fc03_part,
    }


def build_cots_or_asm_shape(builder_name: str, step_cache: dict[str, bd.Shape]) -> bd.Shape:
    req = [
        "CONV_01A_Frame_Side_L_Front", "CONV_01M_Frame_Side_L_Mid_150mm", "CONV_01B_Frame_Side_L_Rear",
        "CONV_02A_Frame_Side_R_Front", "CONV_02M_Frame_Side_R_Mid_150mm", "CONV_02B_Frame_Side_R_Rear",
        "CONV_03_Motor_Mount", "CONV_04_Drive_Sprocket_12T", "CONV_05_Idler_Sprocket_12T",
        "CONV_06_Chain_Link", "CONV_07_Sensor_Gantry", "CONV_08_Encoder_Wheel_20Slot",
        "CONV_09_Electronics_Box_ESP32", "CONV_10_Sorting_Chute_End", "CONV_11_Support_Leg_x2",
        "CONV_12_Workpiece_Puck_35mm", "CONV_13_Electronics_Box_Lid", "CONV_14_Tensioner_Slider_x2",
    ]
    parts = {k: load_step_cached(k, step_cache) for k in req}
    sub = _make_asm_subcomponents(parts)

    if builder_name == "ASM_00":
        # Delte Prusa MK4-vanger (01A+01B, 02A+02B) i fuld 300 mm samling + 3 af 5 pucks
        vslot = _make_vslot_profile(188.0)
        v_l = vslot.moved(bd.Pos(0.5 * vci.CENTER_DIST, -vci.VSLOT_Y, vci.VSLOT_Z))
        v_r = vslot.moved(bd.Pos(0.5 * vci.CENTER_DIST, vci.VSLOT_Y, vci.VSLOT_Z))
        r_eff = (vci.N_LINKS * vci.PITCH_MM - 2.0 * vci.CENTER_DIST) / (2.0 * math.pi)
        z_puck = vci.DECK_Z + r_eff + 3.0
        items: list[bd.Shape] = [
            parts["CONV_01A_Frame_Side_L_Front"].moved(bd.Pos(0.0, -vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_01B_Frame_Side_L_Rear"].moved(bd.Pos(0.0, -vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_02A_Frame_Side_R_Front"].moved(bd.Pos(0.0, vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_02B_Frame_Side_R_Rear"].moved(bd.Pos(0.0, vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_14_Tensioner_Slider_x2"].moved(bd.Rot(180.0, 0.0, 0.0)).moved(bd.Pos(vci.CENTER_DIST, -vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_14_Tensioner_Slider_x2"].moved(bd.Pos(vci.CENTER_DIST, vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_03_Motor_Mount"].moved(bd.Pos(0.0, -53.0, vci.DECK_Z)),
            parts["CONV_04_Drive_Sprocket_12T"].moved(bd.Rot(0, 15.0, 0)).moved(bd.Pos(0.0, 0.0, vci.DECK_Z)),
            parts["CONV_05_Idler_Sprocket_12T"].moved(bd.Rot(0, 15.0, 0)).moved(bd.Pos(vci.CENTER_DIST, 0.0, vci.DECK_Z)),
            parts["CONV_07_Sensor_Gantry"].moved(bd.Pos(vci.GANTRY_X, 0.0, vci.DECK_Z + 7.5)),
            parts["CONV_08_Encoder_Wheel_20Slot"].moved(bd.Pos(vci.CENTER_DIST, 52.5, vci.DECK_Z)),
            parts["CONV_09_Electronics_Box_ESP32"].moved(bd.Pos(vci.GANTRY_X, 0.0, 0.0)),
            parts["CONV_13_Electronics_Box_Lid"].moved(bd.Pos(vci.GANTRY_X, 0.0, 32.75)),
            parts["CONV_10_Sorting_Chute_End"].moved(bd.Pos(vci.CENTER_DIST + 36.5, 0.0, vci.DECK_Z + 12.0)),
            parts["CONV_11_Support_Leg_x2"].moved(bd.Pos(35.0, 0.0, 0.0)),
            parts["CONV_11_Support_Leg_x2"].moved(bd.Pos(vci.CENTER_DIST - 35.0, 0.0, 0.0)),
            parts["CONV_12_Workpiece_Puck_35mm"].moved(bd.Pos(35.0, 0.0, z_puck)),
            parts["CONV_12_Workpiece_Puck_35mm"].moved(bd.Pos(vci.GANTRY_X, 0.0, z_puck)),
            parts["CONV_12_Workpiece_Puck_35mm"].moved(bd.Pos(vci.CENTER_DIST - 35.0, 0.0, z_puck)),
            v_l, v_r, sub["cpl"], sub["nema"], sub["driven_sh"], sub["idler_sh"],
            sub["m12"], sub["rgb"], sub["fc03"],
        ] + sub["bearings"] + sub["collars"] + sub["shims"] + sub["washers"]
        for idx in range(vci.N_LINKS):
            cx, cz, pdeg = vci.eval_chain_stadium_pose(idx * vci.PITCH_MM)
            items.append((bd.Pos(cx, 0.0, cz) * bd.Rot(0, pdeg, 0)) * parts["CONV_06_Chain_Link"])
        return bd.Compound(items)

    if builder_name == "ASM_L":
        # Eksploderet 450 mm venstre vange (01A + 01M + 01B) m. 16 mm eksplosionsgap ved samlinger
        return bd.Compound([
            parts["CONV_01A_Frame_Side_L_Front"],
            parts["CONV_01M_Frame_Side_L_Mid_150mm"].moved(bd.Pos(20.0, 0.0, 0.0)),
            parts["CONV_01B_Frame_Side_L_Rear"].moved(bd.Pos(190.0, 0.0, 0.0)),
        ])

    if builder_name == "ASM_R":
        return bd.Compound([
            parts["CONV_02A_Frame_Side_R_Front"],
            parts["CONV_02M_Frame_Side_R_Mid_150mm"].moved(bd.Pos(20.0, 0.0, 0.0)),
            parts["CONV_02B_Frame_Side_R_Rear"].moved(bd.Pos(190.0, 0.0, 0.0)),
        ])

    if builder_name == "COTS_01":
        return bd.Compound([sub["nema"], sub["cpl"], sub["driven_sh"]]).moved(bd.Pos(0.0, 50.0, -vci.DECK_Z)).moved(bd.Rot(0.0, 0.0, 90.0))

    if builder_name == "COTS_02":
        vs = _make_vslot_profile(188.0)
        return bd.Compound([
            vs.moved(bd.Pos(0.5 * vci.CENTER_DIST, -vci.VSLOT_Y, vci.VSLOT_Z)),
            vs.moved(bd.Pos(0.5 * vci.CENTER_DIST, vci.VSLOT_Y, vci.VSLOT_Z)),
            parts["CONV_11_Support_Leg_x2"].moved(bd.Pos(35.0, 0.0, 0.0)),
            parts["CONV_11_Support_Leg_x2"].moved(bd.Pos(vci.CENTER_DIST - 35.0, 0.0, 0.0)),
        ])

    if builder_name == "COTS_03":
        # Drivaksel + Medløberaksel m. 4x 608ZZ, 2x DIN 705 A8, 2x shims, 3x skiver & hjul
        return bd.Compound([
            sub["driven_sh"],
            parts["CONV_04_Drive_Sprocket_12T"].moved(bd.Pos(0.0, 0.0, vci.DECK_Z)),
            sub["bearings"][0], sub["bearings"][1], sub["collars"][0], sub["shims"][0], sub["washers"][0],
            sub["idler_sh"].moved(bd.Pos(-140.0, 0.0, 0.0)),
            parts["CONV_05_Idler_Sprocket_12T"].moved(bd.Pos(100.0, 0.0, vci.DECK_Z)),
            parts["CONV_08_Encoder_Wheel_20Slot"].moved(bd.Pos(100.0, 52.5, vci.DECK_Z)),
            sub["bearings"][2].moved(bd.Pos(-140.0, 0.0, 0.0)),
            sub["bearings"][3].moved(bd.Pos(-140.0, 0.0, 0.0)),
            sub["collars"][1].moved(bd.Pos(-140.0, 0.0, 0.0)),
            sub["shims"][1].moved(bd.Pos(-140.0, 0.0, 0.0)),
            sub["washers"][1].moved(bd.Pos(-140.0, 0.0, 0.0)),
            sub["washers"][2].moved(bd.Pos(-140.0, 0.0, 0.0)),
        ]).moved(bd.Pos(-50.0, 0.0, -vci.DECK_Z)).moved(bd.Rot(0.0, 0.0, 90.0))

    if builder_name == "COTS_04":
        with bd.BuildPart() as sh_p:
            with bd.Locations(bd.Pos(0.0, 0.0, 12.0) * bd.Rot(0, 90, 0)):
                bd.Cylinder(radius=4.0, height=95.0)
        with bd.BuildPart() as pin_p:
            with bd.Locations(bd.Pos(0.0, 0.0, -8.0) * bd.Rot(0, 90, 0)):
                bd.Cylinder(radius=1.0, height=47.6)
        link_rot = parts["CONV_06_Chain_Link"].moved(bd.Rot(0.0, 0.0, 90.0)).moved(bd.Pos(0.0, 0.0, -24.0))
        return bd.Compound([sh_p.part, pin_p.part, link_rot])

    if builder_name == "COTS_05":
        r_eff = (vci.N_LINKS * vci.PITCH_MM - 2.0 * vci.CENTER_DIST) / (2.0 * math.pi)
        z_puck = vci.DECK_Z + r_eff + 3.0
        return bd.Compound([
            parts["CONV_07_Sensor_Gantry"].moved(bd.Pos(vci.GANTRY_X, 0.0, vci.DECK_Z + 7.5)),
            sub["m12"], sub["rgb"],
            parts["CONV_12_Workpiece_Puck_35mm"].moved(bd.Pos(vci.GANTRY_X, 0.0, z_puck)),
        ])

    if builder_name == "COTS_06":
        return bd.Compound([
            parts["CONV_08_Encoder_Wheel_20Slot"].moved(bd.Pos(vci.CENTER_DIST, 52.5, vci.DECK_Z)),
            sub["fc03"],
        ])

    if builder_name == "ASM_02":
        # Heavy-Duty 3:1 Geared Edition + Ø8x120.5 mm Shaft Stack-Up + CONV_15/HD_05 + MG996R Diverter
        tf = json.loads(TRANSFORMS_JSON.read_text(encoding="utf-8"))

        def _place_ssot(part_shape: bd.Shape, key: str) -> bd.Shape:
            e = tf[key]
            rx, ry, rz = e["rot_xyz_deg"]
            px, py, pz = e["pos_mm"]
            return part_shape.moved(bd.Rot(rx, ry, rz)).moved(bd.Pos(px, py, pz))

        hd_req = [
            "CONV_15_Cross_Brace_x2",
            "CONV_HD_01_Geared_Motor_Housing",
            "CONV_HD_02_Pinion_18T",
            "CONV_HD_03_Bull_Gear_54T",
            "CONV_HD_05_Full_Slide_Bed",
            "CONV_OPT_05a_Diverter_Base_MG996R",
            "CONV_OPT_05b_Diverter_Arm",
            "CONV_OPT_05c_Side_Exit_Chute",
        ]
        hd_parts = {k: load_step_cached(k, step_cache) for k in hd_req}

        vslot = _make_vslot_profile(188.0)
        v_l = vslot.moved(bd.Pos(0.5 * vci.CENTER_DIST, -vci.VSLOT_Y, vci.VSLOT_Z))
        v_r = vslot.moved(bd.Pos(0.5 * vci.CENTER_DIST, vci.VSLOT_Y, vci.VSLOT_Z))

        # HD Ø8 x 120.5 mm drive shaft: Y in [-72.0, +48.5] (center Y = -11.75)
        with bd.BuildPart() as hd_sh_bp:
            with bd.Locations(bd.Pos(0.0, -11.75, vci.DECK_Z) * bd.Rot(90, 0, 0)):
                bd.Cylinder(radius=4.0, height=120.5)

        # Outboard 608ZZ inside CONV_HD_01 (Y = -44.0) + Top 608ZZ inside CONV_OPT_05a (Z = 110.3)
        with bd.BuildPart() as b608_hd_bp:
            with bd.Locations(bd.Pos(0.0, -44.0, vci.DECK_Z) * bd.Rot(90, 0, 0)):
                bd.Cylinder(radius=11.0, height=7.0)
                bd.Cylinder(radius=4.0, height=9.0, mode=bd.Mode.SUBTRACT)
        with bd.BuildPart() as b608_div_bp:
            with bd.Locations(bd.Pos(175.0, -62.5, 110.3)):
                bd.Cylinder(radius=11.0, height=7.0)
                bd.Cylinder(radius=4.0, height=9.0, mode=bd.Mode.SUBTRACT)

        # COTS NEMA 17 HD at (-54.0, -43.0, 82.0): body Y in [-43, -3], shaft Y in [-67, -43]
        with bd.BuildPart() as nema_hd_bp:
            with bd.Locations((-54.0, -23.0, vci.DECK_Z)):
                bd.Box(42.0, 40.0, 42.0)
            with bd.Locations(bd.Pos(-54.0, -55.0, vci.DECK_Z) * bd.Rot(90, 0, 0)):
                bd.Cylinder(radius=2.5, height=24.0)

        # COTS MG996R servo at (165.0, -62.5, 82.0): body Z in [55.5, 98.4], flange Z in [82.0, 84.5], spline at (175, -62.5)
        with bd.BuildPart() as mg_bp:
            with bd.Locations((165.0, -62.5, 76.95)):
                bd.Box(40.7, 19.7, 42.9)
            with bd.Locations((165.0, -62.5, 83.25)):
                bd.Box(54.0, 19.7, 2.5)
            with bd.Locations((175.0, -62.5, 101.2)):
                bd.Cylinder(radius=3.0, height=5.6)

        items = [
            parts["CONV_01A_Frame_Side_L_Front"].moved(bd.Pos(0.0, -vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_01B_Frame_Side_L_Rear"].moved(bd.Pos(0.0, -vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_02A_Frame_Side_R_Front"].moved(bd.Pos(0.0, vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_02B_Frame_Side_R_Rear"].moved(bd.Pos(0.0, vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_14_Tensioner_Slider_x2"].moved(bd.Rot(180.0, 0.0, 0.0)).moved(bd.Pos(vci.CENTER_DIST, -vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_14_Tensioner_Slider_x2"].moved(bd.Pos(vci.CENTER_DIST, vci.RAIL_Y, vci.DECK_Z)),
            parts["CONV_04_Drive_Sprocket_12T"].moved(bd.Pos(0.0, 0.0, vci.DECK_Z)),
            parts["CONV_05_Idler_Sprocket_12T"].moved(bd.Pos(vci.CENTER_DIST, 0.0, vci.DECK_Z)),
            parts["CONV_11_Support_Leg_x2"].moved(bd.Pos(35.0, 0.0, 0.0)),
            parts["CONV_11_Support_Leg_x2"].moved(bd.Pos(vci.CENTER_DIST - 35.0, 0.0, 0.0)),
            _place_ssot(hd_parts["CONV_15_Cross_Brace_x2"], "CONV_15_Cross_Brace_Front"),
            _place_ssot(hd_parts["CONV_15_Cross_Brace_x2"], "CONV_15_Cross_Brace_Rear"),
            _place_ssot(hd_parts["CONV_HD_01_Geared_Motor_Housing"], "CONV_HD_01_Geared_Motor_Housing"),
            _place_ssot(hd_parts["CONV_HD_02_Pinion_18T"], "CONV_HD_02_Pinion_18T"),
            _place_ssot(hd_parts["CONV_HD_03_Bull_Gear_54T"], "CONV_HD_03_Bull_Gear_54T"),
            _place_ssot(hd_parts["CONV_HD_05_Full_Slide_Bed"], "CONV_HD_05_Full_Slide_Bed"),
            _place_ssot(hd_parts["CONV_OPT_05a_Diverter_Base_MG996R"], "CONV_OPT_05a_Diverter_Base_MG996R"),
            _place_ssot(hd_parts["CONV_OPT_05b_Diverter_Arm"], "CONV_OPT_05b_Diverter_Arm_Sweep90"),
            _place_ssot(hd_parts["CONV_OPT_05c_Side_Exit_Chute"], "CONV_OPT_05c_Side_Exit_Chute"),
            v_l, v_r, hd_sh_bp.part, sub["idler_sh"], b608_hd_bp.part, b608_div_bp.part,
            nema_hd_bp.part, mg_bp.part,
        ] + sub["bearings"] + sub["collars"] + sub["shims"]
        return bd.Compound(items)

    raise ValueError(f"Ukendt builder: {builder_name}")


def _draw_fc03_schematic(canvas) -> None:
    """Tegner teknisk blokdiagram over FC-03 optisk encoder i Z5."""
    x0, y0 = 72.0, -52.0
    canvas.add_text("OPMÅLING & ENCODER-GEOMETRI (Z5 SKEMATIK)", 125.0, 28.0, font_size=2.7, bold=True, tag="zhdr_Z5")
    canvas.rect("Frame", x0, y0, x0 + 106.0, y0 + 62.0)
    cx_w, cy_w = x0 + 24.0, y0 + 32.0
    canvas.circle("Visible", cx_w, cy_w, 17.8)
    canvas.circle("Centerline", cx_w, cy_w, 13.55)
    canvas.circle("Visible", cx_w, cy_w, 4.08)
    canvas.line("Centerline", (cx_w - 20.0, cy_w), (cx_w + 20.0, cy_w))
    canvas.line("Centerline", (cx_w, cy_w - 20.0), (cx_w, cy_w + 20.0))
    canvas.rect("Dimensions", cx_w - 16.0, cy_w + 11.0, cx_w - 10.5, cy_w + 16.5)
    canvas.add_text("IR-stråle", cx_w - 2.0, cy_w + 21.0, font_size=2.1, layer="DimLabels", tag="sch_ir")
    canvas.line("Dimensions", (cx_w - 11.5, cy_w + 15.0), (cx_w - 5.0, cy_w + 19.5))
    lines = [
        "Gaffelcenter X = C - 13,2",
        "Hjulcenter Y = +52,5",
        "20 spalter -> 18° deling",
        "Opløsning = 9,0 / spalte",
        "Lysstråle R ∈ [12,7; 14,7]",
        "Spaltebånd R = 10,7..16,4",
        "Udgang DO -> ESP32 GPIO 34",
    ]
    for i, txt in enumerate(lines):
        canvas.add_text(txt, x0 + 50.0, y0 + 53.0 - i * 7.8, font_size=2.15, align=(bd.Align.MIN, bd.Align.CENTER), tag=f"sch_ln_{i}")


def _build_asm_and_cots_sheets() -> list[SheetSpec]:
    iso4762_counts = [("M4×10", 20), ("M4×12", 8), ("M3×16", 2), ("M3×10", 4), ("M3×8", 5), ("M3×6", 13), ("M2,5×6", 2)]
    din916_counts = [("M3×8", 3), ("M3×6", 1)]
    assert sum(c for _, c in iso4762_counts) == 54
    assert sum(c for _, c in din916_counts) == 4
    assert sum(c for _, c in iso4762_counts + din916_counts) == 58
    assert 8 + 11 == 19  # 8x ISO 4032 M4 + 11x ISO 4032 M3

    return [
        # --- ARK 1: HOVEDSAMLING 300 MM ---
        SheetSpec(
            1, "ASM-00", "AAMS-CONV-ASM-00_Samling_300mm",
            "Komplet 300 mm Kæde-Transportbånd (Samling)",
            "AAMS Pakke 2 Rev L · 351,5 (300 vange / 348,7 m. sliske) × 176,5 × 195,6 mm",
            None, custom_builder="ASM_00",
            qty_str="1 komplet 300 mm enhed",
            material="PLA+ / PETG + Rustfri / Alu",
            print_info="Se stykliste Ark 2",
            show_hidden=False,
            hide_auto_cl=True,
            dims=[
                LinDim("Z1", Pt(-30.0, -32.0, 82.0), Pt(270.0, -32.0, 82.0), "H", offset=8.0),
                LinDim("Z1", Pt(-30.0, -32.0, 82.0), Ext("X", "max", 318.666), "H", offset=15.0, tol_str=" (vange+sliske)"),
                LinDim("Z1", Ext("X", "min", -32.853), Ext("X", "max", 318.666), "H", offset=22.0, label="351,5 (inkl. kædeomløb)"),
                LinDim("Z1", Ax(0.0, 0.0, 82.0, 4.0), Ax(240.0, 0.0, 82.0, 4.0), "H", offset=-8.5, prefix="C = "),
                LinDim("Z1", Ext("Z", "min", 0.0), Ax(0.0, 0.0, 82.0, 4.0), "V", offset=-8.5, prefix="DECK_Z "),
                LinDim("Z2", Pt(120.0, -36.0, 64.2), Pt(120.0, 36.0, 64.2), "V", offset=-9.5, tol_str=" (V-Slot)"),
                LinDim("Z3", Ext("Z", "min", 0.0), Pt(120.0, -27.8, 56.0), "V", offset=-13.0, prefix="Z "),
                LinDim("Z4", Ext("Z", "min", 0.0), Ax(0.0, 0.0, 82.0, 4.0), "V", offset=-9.5),
                LinDim("Z5", Ax(240.0, 0.0, 82.0, 4.0), Ext("X", "max", 318.666), "H", offset=9.0, tol_str=" (udløb)"),
            ],
            details=[
                DetailSpec("Z4", "A", "Z1", center_3d=(40.0, -10.0, 45.0), box_size=(120.0, 120.0, 105.0), view="front", scale=0.5, circle_r_parent=11.0, title="DETALJE A · DRIV & EL-BOKS (SKALA 1:2)", label_offset_mm=(-14.0, -14.0)),
                DetailSpec("Z5", "B", "Z1", center_3d=(265.0, 0.0, 80.0), box_size=(95.0, 115.0, 90.0), view="front", scale=0.5, circle_r_parent=10.0, title="DETALJE B · UDLØB & ENCODER (SKALA 1:2)", label_offset_mm=(10.0, 11.0)),
            ],
            balloons=[
                BalloonSpec("Z1", "1A", (50.0, -29.0, 102.0), (4.0, 11.0)),
                BalloonSpec("Z1", "1B", (190.0, -29.0, 102.0), (-6.0, 14.0)),
                BalloonSpec("Z1", "7", (120.0, 0.0, 150.0), (14.0, 10.0)),
                BalloonSpec("Z1", "12", (35.0, 0.0, 128.0), (-3.0, 12.0)),
                BalloonSpec("Z2", "3", (0.0, -53.0, 82.0), (-12.0, -10.0)),
                BalloonSpec("Z2", "8", (240.0, 52.5, 82.0), (10.0, 12.0)),
                BalloonSpec("Z4", "9", (80.0, 0.0, 18.0), (14.0, -8.0)),
                BalloonSpec("Z4", "11", (35.0, 0.0, 20.0), (-14.0, -8.0)),
                BalloonSpec("Z5", "10", (295.0, 0.0, 90.0), (10.0, -10.0)),
                BalloonSpec("Z5", "14", (240.0, -29.0, 82.0), (-22.0, -18.0)),
            ],
            notes=[
                "Viser standard 300 mm MK4-udgave m. delte vanger (01A/01B & 02A/02B) samt 3 af 5 pucks.",
                "Vange 300 + sliske = 348,7; kædeomløbet ved drivhjulet rager 2,85 ud foran vangen -> samlet 351,5.",
                "Komplet stykliste, skrueposen (58 skruer) og varianttabel (300/450/600) ses på Ark 2.",
                "Samlingsrækkefølge: Ben/V-Slot -> Styreboks -> Vanger -> Aksler/Kæde -> Sensorportal/Sliske.",
            ],
        ),

        # --- ARK 2: STYKLISTE, VARIANTER & KONKORDANS ---
        SheetSpec(
            2, "ASM-01", "AAMS-CONV-ASM-01_Stykliste_og_Varianter",
            "Stykliste: Standard Rev L & Heavy-Duty 3:1 + Diverter",
            "AAMS Pakke 2 Rev L · Komplet 3D-Print, COTS & Tegningsoversigt (Ark 1–41)",
            None, table_only=True,
            qty_str="Std 1 kg / HD 3–5 kg",
            material="Se tabel",
            print_info="Oversigtsskema (41 ark)",
            tables=[
                TableCellSpec(
                    "STANDARD REV L (1 KG) — 3D-PRINTEDE DELE (MK4 MODULER) & COTS (ARK 1–32)",
                    ["Pos", "Komponent / Filnavn", "Ark", "300", "450", "600", "Materiale / Bemærkning"],
                    [
                        ["01A/B", "CONV_01A + 01B For-/Bagvange V", "4, 6", "1+1", "1+1", "1+1", "PLA+ (ell. 1× CONV_01 Ark 3)"],
                        ["02A/B", "CONV_02A + 02B For-/Bagvange H", "8, 10", "1+1", "1+1", "1+1", "PLA+ (ell. 1× CONV_02 Ark 7)"],
                        ["01M/02M", "CONV_01M + 02M Midtervange +150", "5, 9", "0", "1+1", "2+2", "PLA+ (+4 M4×12+4 M4×10+4 møt+4 T)"],
                        ["03", "CONV_03_Motor_Mount (41 mm)", "11", "1", "1", "1", "PETG (erstattes af HD-01 i HD-kit)"],
                        ["04 / 05", "CONV_04 Drivhjul & CONV_05 Medløber", "12, 13", "1+1", "1+1", "1+1", "PETG (04 krav / 05 anbef.)"],
                        ["06", "CONV_06_Chain_Link (p = 15,0, Ø2)", "14", "44+2", "64+2", "84+2", "PETG (støtteløs; HD-04 i HD-kit)"],
                        ["07", "CONV_07_Sensor_Gantry (25 mm C-C)", "15", "1", "1", "1", "PLA+ (støtteløs, -X ned)"],
                        ["08", "CONV_08_Encoder_Wheel_20Slot", "16", "1", "1", "1", "PLA+ (Ø19,4 mm split-clamp krave)"],
                        ["09 / 13", "CONV_09 Styreboks + CONV_13 Låg", "17, 21", "1+1", "1+1", "1+1", "PETG boks / PETG låg m. skinner"],
                        ["10 / 11", "CONV_10 Sliske + CONV_11 Støtteben", "18, 19", "1+2", "1+2", "1+2", "PLA+ (ben løfter t. DECK_Z 82)"],
                        ["12 / 14", "CONV_12 Pucks Ø35 + CONV_14 Slæder", "20, 22", "5+2", "5+2", "5+2", "Mat PLA (M601 skiver) / PETG slæder"],
                        ["15", "CONV_15_Cross_Brace (Rev L hex-lås)", "32", "2", "2", "2", "PETG (X=65/176, 2× M4 f. HD-05)"],
                        ["C1..C7", "NEMA17, 2020 V-Slot, 608ZZ, Aksler, El", "25..31", "1 sæt", "1 sæt", "1 sæt", "2020 L=188/338/488; 58 skruer"],
                    ],
                    [16.0, 58.0, 14.0, 12.0, 12.0, 12.0, 62.0],
                    x=-185.0, y_top=124.0, row_h=4.6, font_size=1.85,
                ),
                TableCellSpec(
                    "LÆNGDEVARIANTER (VERSION S / M / L — 300 / 450 / 600 MM)",
                    ["Udgave", "Vange L", "Med sliske", "Aksel C", "Kædeled", "2020 V-Slot", "Midtermoduler"],
                    [
                        ["Ver. S (Basis)", "300", "348,7", "240", "44 (660)", "2× 188", "0 sæt (58 skr / 19 møt / 20 T)"],
                        ["Ver. M (Celle)", "450", "498,7", "390", "64 (960)", "2× 338", "1 sæt (66 skr / 23 møt / 24 T)"],
                        ["Ver. L (Inline)", "600", "648,7", "540", "84 (1260)", "2× 488", "2 sæt (74 skr / 27 møt / 28 T)"],
                    ],
                    [28.0, 18.0, 20.0, 18.0, 24.0, 24.0, 54.0],
                    x=-185.0, y_top=36.0, row_h=5.0, font_size=1.95,
                ),
                TableCellSpec(
                    "HEAVY-DUTY 3:1 (3–5 KG) & OPTIONAL MG996R DIVERTER (ARK 32–41)",
                    ["Pos", "Komponent / Filnavn", "Ark", "Antal", "Materiale & Nøglefunktion (0,000 mm³ B-Rep)"],
                    [
                        ["15", "CONV_15_Cross_Brace_x2", "32", "2", "PETG · Hex-lås Z=76,2..86,0; 2× M4 @ Y=±12"],
                        ["HD-01", "CONV_HD_01_Geared_Motor_Housing", "33", "1", "PETG · C=54,0 NEMA17 + ydre 608ZZ + frigang"],
                        ["HD-02", "CONV_HD_02_Pinion_18T (m=1,5)", "34", "1", "PETG · 18T Dp=27,0; Ø5,15 D-flade; M3 z=16,0"],
                        ["HD-03", "CONV_HD_03_Bull_Gear_54T (m=1,5)", "35", "1", "PETG · 54T Dp=81,0; Ø8,16; 2× 90° M3 z=16,5"],
                        ["HD-04", "CONV_HD_04_Heavy_Chain_Link", "36", "44+2", "PETG · p=15,0; Ø3,0 stift; Ø6,8 øje; 0,8 stop"],
                        ["HD-05", "CONV_HD_05_Full_Slide_Bed", "37", "1", "PETG · 170×42×21,1; 4× M4 ned i CONV_15"],
                        ["OPT-5a", "CONV_OPT_05a_Diverter_Base_MG996R", "38", "1", "PETG · -Y 2020; 42,9 mm servo + top 608ZZ bro"],
                        ["OPT-5b", "CONV_OPT_05b_Diverter_Arm", "39", "1", "PETG · 92 mm arm; Ø8 tap; Ø6,05 25T + M3 bolt"],
                        ["OPT-5c", "CONV_OPT_05c_Side_Exit_Chute", "40", "1", "PETG · 60 mm 22° sliske + integreret +Y 2020"],
                        ["ASM-02", "Heavy-Duty 3:1 & Diverter Samling", "41", "1", "Ø8×120,5 drivaksel + HD-01..05 + OPT-05a..c"],
                    ],
                    [15.0, 58.0, 12.0, 13.0, 88.0],
                    x=10.0, y_top=124.0, row_h=4.8, font_size=1.8,
                ),
                TableCellSpec(
                    "VARIANTSAMMENLIGNING: STANDARD REV L vs. HEAVY-DUTY 3:1 + DIVERTER",
                    ["Parameter", "Standard Rev L (1 kg)", "Heavy-Duty 3:1 (3–5 kg) + Diverter"],
                    [
                        ["Nyttelast / Drivlinje", "1 kg · 1:1 direkte (kobling 5×8)", "3–5 kg · 3:1 m=1,5 (18T/54T, C=54,0 mm)"],
                        ["Drivaksel & Lejer", "Ø8×95 mm · 4× 608ZZ", "Ø8×120,5 mm · 5× 608ZZ (+1 i OPT-05a)"],
                        ["Kæde & Stifter", "CONV_06 · Ø2,0×47,6 mm stifter", "CONV_HD_04 · Ø3,0×47,6 mm stifter"],
                        ["Båndstøtte / Ramme", "Side-glideskinner + 2× CONV_15", "CONV_HD_05 fuld glidebund på 2× CONV_15"],
                        ["Aktiv Sortering", "Kun endesliske (CONV_10)", "Tilvalg: MG996R Diverter (OPT-05a/b/c)"],
                    ],
                    [36.0, 62.0, 88.0],
                    x=10.0, y_top=46.0, row_h=5.2, font_size=1.85,
                ),
            ],
            notes=[
                "Standard Rev L (1 kg) bruger MK4-moduler (01A/B, 02A/B), 2× CONV_15 tværstivere og 58 skruer (Ark 1–32).",
                "Heavy-Duty 3:1 (3–5 kg) opgraderer med HD-01..05, Ø8×120,5 mm drivaksel og Ø3,0 mm kædestifter (Ark 33–37, 41).",
                "Optional MG996R Diverter (OPT-05a/b/c, Ark 38–40) passer direkte på 2020 V-Slot i både Standard og Heavy-Duty.",
                "Hele Rev L + HD + Diverter samlingen er 100 % B-Rep interferensverificeret (0,000 mm³ kollision).",
            ],
        ),

        # --- ARK 23: MODULÆR VENSTRE VANGE (ASM-L) ---
        SheetSpec(
            23, "ASM-L", "AAMS-CONV-ASM-L_Modulaer_Vange_L",
            "Modulær Venstre Vange (300 / 450 / 600 mm)",
            "CONV_01A + CONV_01M + CONV_01B · Eksploderet 450 mm & Halvlaske-Snit",
            None, custom_builder="ASM_L",
            qty_str="1+0+1 / 1+1+1 / 1+2+1",
            material="PLA+", print_info="Samles m. M4×12 + M4 møtr.",
            dims=[
                LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 460.0), "H", offset=16.0, label="490 (eksploderet; samlet 450)"),
                LinDim("Z1", Ext("X", "min", -30.0), Pl("X", 125.9), "H", offset=-8.5, tol_str=" (01A)"),
                LinDim("Z1", Pl("X", 304.1), Ext("X", "max", 460.0), "H", offset=-8.5, tol_str=" (01B)"),
                LinDim("Z2", Ext("Y", "min", -11.2), Ext("Y", "max", 6.5), "V", offset=-8.5),
                LinDim("Z3", Ext("Y", "min", -11.2), Ext("Y", "max", 6.5), "H", offset=8.0),
                LinDim("Z4", Ax(120.0, 0.99, -2.0, 2.1), Ax(120.0, 1.65, 11.5, 2.1), "V", offset=-10.0),
                DiaDim("Z4", Ax(120.0, 1.65, 11.5, 2.1), angle_deg=45.0, leader_len=17.0, shelf_dir=1, prefix="2× ", tol_str=" (M4×12)"),
                LinDim("Z5", Pl("Z", -17.4), Pl("Z", 25.15), "V", offset=-8.5, label="42,55"),
            ],
            sections=[
                SectionSpec("Z5", "A", "Z1", bd.Plane(origin=(120.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · Z-HALVLASKE X=120 (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z4", "B", "Z1", center_3d=(120.0, 0.0, 4.0), box_size=(26.0, 20.0, 44.0), view="front", scale=1.0, circle_r_parent=7.0, title="DETALJE B · HALVLASKE (SKALA 1:1)", label_offset_mm=(-10.0, 12.0)),
            ],
            balloons=[
                BalloonSpec("Z1", "1A", (35.0, -11.2, 15.0), (-6.0, 8.0)),
                BalloonSpec("Z1", "1M", (200.0, -11.2, 15.0), (0.0, 8.0)),
                BalloonSpec("Z1", "1B", (390.0, -11.2, 15.0), (6.0, 8.0)),
            ],
            tables=[
                TableCellSpec(
                    "MODUL-OVERSIGT VENSTRE VANGE (A / M / B)",
                    ["Variant", "01A", "01M", "01B", "Længde", "Halvlaske M4×12+møt."],
                    [
                        ["300 (S)", "1", "0", "1", "300", "2× M4×12 + 2× M4"],
                        ["450 (M)", "1", "1", "1", "450", "4× M4×12 + 4× M4"],
                        ["600 (L)", "1", "2", "1", "600", "6× M4×12 + 6× M4"],
                    ],
                    [20.0, 10.0, 10.0, 10.0, 16.0, 38.0],
                    x=70.0, y_top=-48.0, row_h=5.2, font_size=1.95,
                ),
            ],
            notes=[
                "Hver samling bruger 2× M4×12 ISO 4762 og 2× sekskantlåste M4 ISO 4032 møtrikker.",
                "300 mm samler 01A + 01B direkte (2 skruer); 450 mm og 600 mm indskyder 1 eller 2× CONV_01M.",
                "0,20 mm samlespillerum i Z-halvlasker sikrer let montering uden efterfilning.",
                "V-Slot fastgørelse bruger altid 4× M4×10 (300), 6× M4×10 (450) eller 8× M4×10 (600) pr. vange.",
            ],
        ),

        # --- ARK 24: MODULÆR HØJRE VANGE (ASM-R) ---
        SheetSpec(
            24, "ASM-R", "AAMS-CONV-ASM-R_Modulaer_Vange_R",
            "Modulær Højre Vange m. FC-03 Konsol (300 / 450 / 600 mm)",
            "CONV_02A + CONV_02M + CONV_02B · Eksploderet 450 mm & FC-03 Detalje",
            None, custom_builder="ASM_R",
            qty_str="1+0+1 / 1+1+1 / 1+2+1",
            material="PLA+", print_info="Samles m. M4×12 + M4 møtr.",
            dims=[
                LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 460.0), "H", offset=16.0, label="490 (eksploderet; samlet 450)"),
                LinDim("Z1", Ext("X", "min", -30.0), Pl("X", 125.9), "H", offset=-8.5, tol_str=" (02A)"),
                LinDim("Z1", Pl("X", 304.1), Ext("X", "max", 460.0), "H", offset=-8.5, tol_str=" (02B)"),
                LinDim("Z2", Ext("Y", "min", -6.5), Ext("Y", "max", 33.5), "V", offset=-8.5),
                LinDim("Z3", Ext("Y", "min", -6.5), Ext("Y", "max", 33.5), "H", offset=8.0),
                LinDim("Z4", Ax(120.0, -1.25, -2.0, 2.1), Ax(120.0, -1.25, 11.5, 2.1), "V", offset=-10.0),
                DiaDim("Z5", Ax(397.7, 21.0, -7.4, 1.6), angle_deg=45.0, leader_len=16.0, shelf_dir=1, label="Ø3,2×6,2 slids (FC-03)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane(origin=(120.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · Z-HALVLASKE X=120 (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(399.2, 21.0, -14.0), box_size=(22.0, 28.0, 16.0), view="top", scale=1.0, circle_r_parent=6.5, title="DETALJE B · FC-03 KONSOL (SKALA 1:1)", label_offset_mm=(-12.0, -14.0)),
            ],
            balloons=[
                BalloonSpec("Z1", "2A", (35.0, 11.2, 15.0), (-6.0, 8.0)),
                BalloonSpec("Z1", "2M", (200.0, 11.2, 15.0), (0.0, 8.0)),
                BalloonSpec("Z1", "2B", (390.0, 11.2, 15.0), (6.0, 8.0)),
            ],
            notes=[
                "Højre modulvange bærer 2× blinde Ø2,76 M3×6 lejeholdere ved X = 0 (02A) og X = C+0,5 (02B).",
                "CONV_02B indeholder integreret FC-03 gaffelsensorkonsol med twin ribber ved Y = +52,5.",
                "Samme Z-halvlaske-system som venstre vange (2× M4×12 + 2× M4 møtrik pr. samling).",
                "300 mm samler 02A+02B direkte; 450/600 mm tilføjer 1 eller 2× CONV_02M imellem.",
            ],
        ),

        # --- ARK 25..31: COTS-PAKKE ---
        SheetSpec(
            25, "COTS-01", "AAMS-CONV-COTS-01_NEMA17_Kobling",
            "COTS Drivlinje: NEMA 17 + Fleksibel Kobling 5×8 mm",
            "17HS4401 (40 mm, 1,7 A) + Ø19×25 mm Kobling + Ø8×95 mm Aksel",
            None, custom_builder="COTS_01",
            qty_str="1 + 1 sæt",
            material="COTS Alu / Stål",
            print_info="Ingen (COTS-komponent)",
            dims=[
                LinDim("Z1", Ext("X", "min", -98.5), Ext("X", "max", 64.0), "H", offset=9.0, tol_str=" (samlet tog)"),
                LinDim("Z1", Pt(43.5, 0.0, -21.15), Ext("Z", "max", 21.15), "V", offset=9.0, tol_str=" (NEMA17)"),
                LinDim("Z2", Pl("X", -14.5), Pl("X", 10.5), "H", offset=-11.5, tol_str=" (kobling)"),
                LinDim("Z3", Pt(43.5, 0.0, -21.15), Ext("Z", "max", 21.15), "V", offset=9.0),
                LinDim("Z4", Pl("X", -14.5), Pl("X", 10.5), "H", offset=9.0, tol_str=" (kobling)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane(origin=(-2.0, 0.0, 0.0), x_dir=(1.0, 0.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · KOBLINGSSPALT (SKALA 1:1)", scale=1.0, crop_radius=32.0, keep_side="BOTTOM"),
            ],
            tables=[
                TableCellSpec(
                    "SPECIFIKATION COTS-01 (DRIVLINJE)",
                    ["Komponent", "Nøgle-mål", "Montering"],
                    [
                        ["NEMA 17 (17HS4401)", "42,3 × 42,3 × 40; Ø5×24", "4× M3×10 (3,5 mm indgreb), JST ned"],
                        ["Alu-kobling Ø19×25", "Ø5->Ø8; 11+3+11 mm spalte", "Undgå stift stød mellem akselender"],
                        ["Drivaksel Ø8×95", "Rund AISI 304 (uden slibning)", "Y ∈ [-46,5; +48,5] i 2× 608ZZ"],
                    ],
                    [34.0, 42.0, 48.0],
                    x=64.0, y_top=-4.0, row_h=5.4, font_size=1.9,
                ),
            ],
            balloons=[
                BalloonSpec("Z1", "C1", (43.5, 0.0, -15.0), (-8.0, -16.0)),
                BalloonSpec("Z1", "C2", (-2.0, 0.0, -8.0), (0.0, -16.0)),
                BalloonSpec("Z1", "C3", (-60.0, 0.0, -4.0), (10.0, -16.0)),
            ],
            notes=[
                "Kobling (Ø19 × 25 mm) optager 11 mm på NEMA 17 Ø5 mm aksel + 11 mm på Ø8×95 mm aksel med 3,0 mm luftspalte.",
                "NEMA 17 monteres med JST-stik nedad (-Z) for fri kabelbøjning over bordplade (Z >= 48 mm).",
                "CONV_03 motorflange på 6,5 mm sikrer +1,0 mm bundfrigang for 4× M3×10 skruer.",
                "Koblingens 3 mm indre spalte dæmper aksial belastning på motorlejer ved varmeudvidelse.",
            ],
        ),
        SheetSpec(
            26, "COTS-02", "AAMS-CONV-COTS-02_VSlot_2020_og_Ben",
            "2020 V-Slot Profiler & Støtteben-Ramme",
            "2× 2020 V-Slot (188 / 338 / 488 mm) + 2× CONV_11 + 20× M4 T-Møtrikker",
            None, custom_builder="COTS_02",
            qty_str="2 + 2 + 20 T-nut",
            material="Elox. Aluminium / PLA+",
            print_info="V-Slot afkortes 188/338/488",
            dims=[
                LinDim("Z1", Ext("X", "min", 26.0), Ext("X", "max", 214.0), "H", offset=9.0, tol_str=" (300; 338/488)"),
                LinDim("Z1", Ext("Z", "min", 0.0), Pt(120.0, -27.8, 56.0), "V", offset=-9.0, tol_str=" (V-Slot C)"),
                LinDim("Z1", Ax(35.0, -58.0, 5.0, 2.2), Ax(205.0, -58.0, 5.0, 2.2), "H", offset=-8.5, tol_str=" (152 frit)"),
                LinDim("Z2", Pt(120.0, -36.0, 64.2), Pt(120.0, 36.0, 64.2), "V", offset=-9.5, tol_str=" C-C"),
                LinDim("Z3", Ext("Y", "min", -65.0), Ext("Y", "max", 65.0), "H", offset=-8.5),
                LinDim("Z4", Pl("Z", 46.0), Pl("Z", 66.0), "V", offset=9.5, tol_str=" (profil)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane(origin=(120.0, 0.0, 56.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · 2020 V-SLOT SPOR (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            tables=[
                TableCellSpec(
                    "FORDELING AF 20× M4 T-MØTRIKKER (SERIES 20)",
                    ["Placering i 2020 V-Slot", "Spor", "Skruer", "T-nuts"],
                    [
                        ["Sidevanger (X = 64/96/144/176)", "Top (+Z)", "8× M4×10", "8"],
                        ["Støtteben CONV_11 (X = 35/205)", "Yder (±Y)", "4× M4×10", "4"],
                        ["Sensorportal CONV_07 (X = 120)", "Yder (±Y)", "4× M4×10", "4"],
                        ["Styreboks CONV_09 (X = 55/185)", "Bund (-Z)", "4× M4×10", "4"],
                    ],
                    [50.0, 22.0, 26.0, 18.0],
                    x=64.0, y_top=-4.0, row_h=5.2, font_size=1.9,
                ),
            ],
            balloons=[
                BalloonSpec("Z1", "C4", (120.0, -36.0, 56.0), (36.0, 14.0)),
                BalloonSpec("Z1", "11", (35.0, 0.0, 25.0), (22.0, 0.0)),
            ],
            notes=[
                "2020 V-Slot centerlinjer ligger i Y = ±36,0 mm og Z = 56,0 mm -> 152,0 mm spænd mellem støtteben.",
                "Skru 4× M4 T-møtrikker i hvert spor før montering af ender; brug alle 20 M4×10 ISO 4762.",
                "4,8 mm flangetykkelse i vanger, ben og portal efterlader 0,7–0,9 mm frigang til V-Slot bund.",
                "Længde ved udvidelse: 338,0 mm (450 mm bånd) eller 488,0 mm (600 mm bånd).",
            ],
        ),
        SheetSpec(
            27, "COTS-03", "AAMS-CONV-COTS-03_Akselstakke",
            "Lejer, Stopringe, Shims & Akselstakke (Driv + Medløber)",
            "4× 608ZZ (8×22×7) + 2× Trykfjedre + 3× Ø12 Skiver (Split-Clamp Rev K2)",
            None, custom_builder="COTS_03",
            qty_str="4 + 2 + 2 + 3 stk.",
            material="Kuglelejestål / AISI 304",
            print_info="Ingen (COTS lejestak)",
            dims=[
                LinDim("Z1", Ext("X", "min", -54.0), Ext("X", "max", 46.5), "H", offset=9.0, tol_str=" (stak-konvolut)"),
                LinDim("Z1", Ext("Z", "min", -30.0), Ext("Z", "max", 30.0), "V", offset=-8.5, prefix="Ø", tol_str=" (hjul)"),
                LinDim("Z2", Ext("Y", "min", -80.0), Ext("Y", "max", 80.0), "V", offset=-8.5, tol_str=" (parvis)"),
                LinDim("Z3", Ext("Z", "min", -30.0), Ext("Z", "max", 30.0), "V", offset=9.0, prefix="Ø"),
            ],
            tables=[
                TableCellSpec(
                    "AKSELSTAK-POSITIONER LANGS Y-AKSE (DECK_Z = 82,0)",
                    ["Komponent", "Antal", "Drivaksel Y (mm)", "Medløberaksel Y (mm)"],
                    [
                        ["608ZZ Lejer (8×22×7)", "4", "-29,0 og +29,0", "-29,0 og +29,0"],
                        ["Ø8×11×1,5 Afstandsshim", "2", "+33,25", "-33,25"],
                        ["DIN 705 A8 (Ø8×16×8) Stopring", "2", "+38,0", "-38,0"],
                        ["Ø12×0,8 Skive + M3×6 sikring", "3", "+32,9 (Driv H)", "-32,9 & +32,9 (Medl. V+H)"],
                        ["CONV_08 Encoder-krave", "1", "-", "+34,5..+54,0 (nav +52,5)"],
                    ],
                    [42.0, 12.0, 34.0, 34.0],
                    x=62.0, y_top=98.0, row_h=5.2, font_size=1.85,
                ),
            ],
            balloons=[
                BalloonSpec("Z1", "C5", (29.0, -50.0, 8.0), (-18.0, -18.0)),
                BalloonSpec("Z1", "C6", (-38.0, -50.0, 8.0), (20.0, -18.0)),
                BalloonSpec("Z1", "04", (0.0, -50.0, 28.0), (26.0, 14.0)),
            ],
            notes=[
                "Ren 4× 608ZZ opstilling uden dyre flangelejer; shims sikrer fri rotation af lejets yderring.",
                "Drivaksel (Y ∈ [-46,5; +48,5]) låses mod aksial vandring med DIN 705 A8 ved Y = +38,0.",
                "Medløberaksel (Y ∈ [-42,0; +53,0]) låses med DIN 705 A8 ved Y = -38,0 og bærer CONV_08 ved Y = +52,5.",
                "De 3× Ø12 × 0,8 mm spændeskiver med M3×6 fanger både 608ZZ og CONV_14 slæder; tilladt aksialt slør 0,2–0,5 mm.",
            ],
        ),
        SheetSpec(
            28, "COTS-04", "AAMS-CONV-COTS-04_Aksler_og_Stifter",
            "Rustfri Aksler Ø8×95 mm & Kædestifter Ø2×47,6 mm",
            "2× Runde Aksler Ø8,0×95,0 (uden D-slibning) + 44(+2) Stifter Ø2,0×47,6",
            None, custom_builder="COTS_04",
            qty_str="2 + 46 / 66 / 86",
            material="Rustfri AISI 304",
            print_info="Ingen (afkortet rundstål)",
            dims=[
                LinDim("Z1", Ext("X", "min", -47.5), Ext("X", "max", 47.5), "H", offset=9.0, tol_str=" (aksel)"),
                LinDim("Z1", Pt(-23.8, 0.0, -8.0), Pt(23.8, 0.0, -8.0), "H", offset=-8.5, tol_str=" (stift)"),
                LinDim("Z2", Ext("Y", "min", -10.53), Ext("Y", "max", 10.53), "V", offset=-9.0, tol_str=" (led)"),
                DiaDim("Z3", Ax(0.0, 0.0, 12.0, 4.0), angle_deg=45.0, leader_len=12.0, shelf_dir=1, tol_str=" (AISI 304)"),
                LinDim("Z4", Pl("X", -24.0), Pl("X", 24.0), "H", offset=9.0, tol_str=" (kædebredde)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane(origin=(0.0, 7.5, -25.2), x_dir=(1.0, 0.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · STIFTPASNING (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            tables=[
                TableCellSpec(
                    "PASNING & RESERVE-STIFTER",
                    ["Emne", "Mål", "Antal (300/450/600)", "Bemærkning"],
                    [
                        ["Aksel Ø8×95", "Ø8,0 × 95,0", "2 / 2 / 2", "Fuldt rund, ingen D-slibning nødvendig"],
                        ["Kædestift Ø2×47,6", "Ø2,0 × 47,6", "44+2 / 64+2 / 84+2", "0,2 mm forsænket pr. side i 48,0 mm led"],
                    ],
                    [28.0, 22.0, 28.0, 48.0],
                    x=62.0, y_top=-4.0, row_h=5.4, font_size=1.8,
                ),
            ],
            notes=[
                "Runde Ø8,0 × 95,0 mm aksler passer direkte i Ø8,16 mm boring på hjul og encoderskive.",
                "Kædestifter afkortet til 47,6 mm ligger 0,2 mm forsænket inde i det 48,0 mm brede kædeled.",
                "Afgrat stiftender let før montage i yderøjer (Ø2,06 FDM-undermål ~Ø1,95–2,00): håndpres el. 1 dråbe CA-lim; udtræk >= 15 N.",
                "Ved +150 mm modulforlængelse tilføjes præcis +20 stifter (44 -> 64 -> 84 monterede).",
            ],
        ),
        SheetSpec(
            29, "COTS-05", "AAMS-CONV-COTS-05_Sensorstation",
            "Sensorstation: LJ12A3 M12 Induktiv + TCS34725 RGB",
            "25,0 mm Centerafstand (4,49 mm NV17 Frigang) over Ø35 mm Puck",
            None, custom_builder="COTS_05",
            qty_str="1 + 1 + 2× M2,5×6",
            material="COTS Sensor + PLA+",
            print_info="25 mm adskillelse",
            dims=[
                LinDim("Z1", Ax(110.0, 0.0, 146.45, 4.5), Ax(135.0, 0.0, 148.0, 6.1), "H", offset=-7.5, tol_str=" C-C"),
                LinDim("Z1", Ext("Z", "min", 32.5), Ext("Z", "max", 195.59), "V", offset=-8.5),
                LinDim("Z2", Ext("Y", "min", -54.7), Ext("Y", "max", 55.6), "V", offset=-9.0),
                LinDim("Z3", Pl("Y", -18.75), Pl("Y", 18.75), "H", offset=-10.0, tol_str=" (puck-styr)"),
                LinDim("Z4", Ax(110.0, 0.0, 146.45, 4.5), Ax(135.0, 0.0, 148.0, 6.1), "H", offset=-9.5, tol_str=" (4,49 fri)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane(origin=(120.0, 0.0, 130.0), x_dir=(1.0, 0.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · SENSORSTATION (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            tables=[
                TableCellSpec(
                    "SENSOR-ELEKTRIK & MEKANISK INDFANG",
                    ["Sensor", "Position X", "Mekanik / Indstik", "Elektrisk interface (ESP32)"],
                    [
                        ["TCS34725 RGB", "110,0", "~7,0 mm skørt", "I2C 0x29 (3,3 V), 2× M2,5×6"],
                        ["LJ12A3-4-Z/BX M12", "135,0", "Sn 4,0 mm (Z_tip 133,59)", "NPN -> GPIO 35 (10 kΩ + Schottky BAT85/1N5819)"],
                    ],
                    [30.0, 16.0, 30.0, 50.0],
                    x=64.0, y_top=-4.0, row_h=5.6, font_size=1.75,
                ),
            ],
            balloons=[
                BalloonSpec("Z1", "C7", (135.0, 0.0, 175.0), (18.0, 6.0)),
                BalloonSpec("Z1", "C8", (110.0, 0.0, 151.0), (-18.0, 6.0)),
                BalloonSpec("Z1", "12", (120.0, 0.0, 118.0), (18.0, -8.0)),
            ],
            notes=[
                "TCS34725 (X = 110,0) og M12 LJ12A3 (X = 135,0) holdes 25,0 mm adskilt med 4,49 mm fri mellem NV17.",
                "M12 næse (Z_tip = 133,59) -> 2,59 mm luftspalte til puck-top (3,39 mm til stålskive < Sn 4,0 mm; verificér tændt LED).",
                "TCS34725 har sænket kollimator-skørt (~7,0 mm over mat farvepuck) mod strølys.",
                "Firmwaren måler først farve ved X = 110 og udløser induktiv sortering ved X = 135 (25 mm senere).",
            ],
        ),
        SheetSpec(
            30, "COTS-06", "AAMS-CONV-COTS-06_FC03_Encoder",
            "Optisk Gaffelsensor FC-03 / LM393 & Encoder-Geometri",
            "Monteret ved Y = +52,5 · Fork X = C - 13,2 · 20 Spalter = 9,0 mm/spalte",
            None, custom_builder="COTS_06",
            qty_str="1 + 1× M3×8 + M3 møt.",
            material="COTS PCB / PLA+",
            print_info="Ingen (COTS modul)",
            dims=[
                LinDim("Z1", Ext("X", "min", 197.2), Ext("X", "max", 257.8), "H", offset=9.0, tol_str=" (samlet)"),
                LinDim("Z1", Ext("Z", "min", 64.2), Ext("Z", "max", 99.8), "V", offset=-8.5, prefix="Ø", tol_str=" (hjul)"),
                LinDim("Z2", Ext("Y", "min", 32.8), Ext("Y", "max", 60.0), "V", offset=-9.0, tol_str=" (udstik)"),
                DiaDim("Z4", Ax(240.0, 52.5, 82.0, 4.08), angle_deg=135.0, leader_len=14.0, shelf_dir=-1),
            ],
            details=[
                DetailSpec("Z4", "A", "Z1", center_3d=(226.8, 52.5, 82.0), box_size=(48.0, 26.0, 38.0), view="front", scale=1.0, circle_r_parent=12.0, title="DETALJE A · GAFFEL & SKIVE (SKALA 1:1)", label_offset_mm=(-12.0, 12.0)),
            ],
            extra_schematics=_draw_fc03_schematic,
            balloons=[
                BalloonSpec("Z1", "C9", (215.0, 52.5, 78.0), (-12.0, -10.0)),
                BalloonSpec("Z1", "08", (240.0, 52.5, 95.0), (10.0, 12.0)),
            ],
            notes=[
                "FC-03 fastgøres i CONV_02B slids (3,2 × 6,2) med 1× ISO 4762 M3×8 + ISO 4032 M3 møtrik.",
                "Gaffelens IR-stråle skærer encoderskiven ved radius R ∈ [12,7; 14,7] (X = C - 13,2) midt i spaltebåndet.",
                "20 spalter pr. omdrejning med 12T hjul (180,0 mm/omdr.) giver eksakt 9,0 mm båndvandring pr. spalte.",
                "Digital udgang (DO) tilsluttes ESP32 GPIO 34 (PIN_ENC_OPTICAL).",
            ],
        ),

        # --- ARK 31: ELEKTRONIK & KOMPLET SKRUEOVERSIGT ---
        SheetSpec(
            31, "COTS-07", "AAMS-CONV-COTS-07_Fastgoerelse",
            "Komplet Befæstelses-Master (58 Skruer) & Elektronik",
            "Rev K2: 58× ISO 4762 (Split-Clamp + 6,5 mm Fjederstrammer) · 22 Møtrikker · 20 T-Møtrikker",
            None, table_only=True,
            qty_str="58 skruer + 19 + 20",
            material="Stål 12,9 / A2 & PCB",
            print_info="Se kredsløbsnoter",
            tables=[
                TableCellSpec(
                    "KOMPLET SKRUE-, MØTRIK- & T-MØTRIK-OVERSIGT (300 MM BASIS-KIT)",
                    ["Samlingssted", "Dimension & Norm", "Skruer", "Møtrik/Skive", "Klemgods & Pasning"],
                    [
                        ["Vanger -> 2020 top", "ISO 4762 M4×10", "8", "8× T-nut", "4,8 flange -> +0,7 fri i V-Slot"],
                        ["Støtteben -> 2020 yder", "ISO 4762 M4×10", "4", "4× T-nut", "4,8 flange -> +0,9 fri i V-Slot"],
                        ["Sensorportal -> 2020 yder", "ISO 4762 M4×10", "4", "4× T-nut", "X = 120,0 (+0,7/+0,9 fri)"],
                        ["Styreboks -> 2020 bund", "ISO 4762 M4×10", "4", "4× T-nut", "4× tårne (±65; ±36)"],
                        ["Z-halvlasker (01A+B, 02A+B)", "ISO 4762 M4×12", "4", "4× M4 møt.", "6-kantlommer i vanger (+4/modul)"],
                        ["Motorhus -> CONV_01A", "ISO 4762 M4×12", "2", "2× M4 møt.", "Ører ved X = ±25,0 (11,8 stak)"],
                        ["Udløbssliske -> bagvanger", "ISO 4762 M4×12", "2", "2× M4 møt.", "X = C + 36,5 (møtrik før kæde)"],
                        ["Kædestrammer-slæder", "ISO 4762 M3×16", "2", "2× M3 møt.", "+1,50 fri før 608ZZ v. +1,5 vandr."],
                        ["NEMA 17 -> CONV_03", "ISO 4762 M3×10", "4", "-", "6,5 flange -> 3,5 greb (+1,0 fri)"],
                        ["FC-03 & CONV_13 låg", "ISO 4762 M3×8", "5", "5× M3 møt.", "1× FC-03 + 4× låg (3,64 fri u. kæde)"],
                        ["Lejesikring & PCB (10+3)", "ISO 4762 M3×6", "13", "3× Ø12 skive", "10× PCB blinde + 3× 608ZZ"],
                        ["TCS34725 -> CONV_07", "ISO 4762 M2,5×6", "2", "-", "2× Ø2,20 pilot (15,24 C-C)"],
                        ["Driv-/Medløberhjul -> aksel", "DIN 916 M3×8", "3", "3× M3 møt.", "2× i 04 (90°) + 1× i 05"],
                        ["Encoderskive -> aksel", "DIN 916 M3×6", "1", "1× M3 møt.", "I Ø19,4 mm krave m. 2,12 vægge"],
                        ["SUM (300 mm installeret)", "54× ISO 4762 + 4× DIN 916", "58", "19 møt + 20 T", "Ekskl. +15 % værkstedsreserve"],
                    ],
                    [44.0, 38.0, 14.0, 28.0, 62.0],
                    x=-185.0, y_top=124.0, row_h=4.9, font_size=1.85,
                ),
                TableCellSpec(
                    "4-ZONE ELEKTRONIK (CONV_09) & SIKKERHEDSGRÆNSEFLADE (< 24 V SELV)",
                    ["Zone / Ben", "Komponent", "Funktion & Beskyttelse"],
                    [
                        ["Zone 1 (-49; +1)", "ESP32 DevKit V1", "Snap-vugge i Z = 18,0 (5,00 V kun på VIN; sensorer på 3,3 V)"],
                        ["Zone 2 (-17; -4)", "W5500 SPI-LAN", "4× M3×6; VSPI GPIO 18/19/23/5/4 reserveret LAN (3,3 V)"],
                        ["Zone 3 (+11,5; 0)", "LM2596S HW-411", "2× M3×6; 12–24 V -> kalibreret 5,00 V (kun ESP32 VIN)"],
                        ["Zone 4 (+46,5; 0)", "TMC2209 (42×42)", "4× M3×6 + 9×9×10 køler; STEP=25, DIR=26, EN=27"],
                        ["GPIO 35 (M12 ind.)", "10 kΩ + Schottky BAT85/1N5819", "Anode v. GPIO 35 / katode mod M12 sort + fælles GND"],
                        ["GPIO 33 (SAFE_01)", "Firmwarebaseret NC-stop", "Ikke ISO 13849-1; VMOT forbliver forsynet (åben = STATE_ESTOP)"],
                        ["GPIO 21/22/32/34/2", "I2C + IO (ESP32)", "SDA/SCL=21/22 (TCS 0x29), ENC=34, OVERRIDE=32, LED=2"],
                    ],
                    [32.0, 44.0, 110.0],
                    x=-185.0, y_top=-14.0, row_h=4.9, font_size=1.75,
                ),
                TableCellSpec(
                    "STRØMFORDELING & SIKKERHEDSKRAV",
                    ["Kreds / Element", "Specifikation", "Krav & Verifikation"],
                    [
                        ["WAGO #1 (+12/24 V, 4/5)", "2× separate WAGO 221-415", "PSU +V (efter sikr./afbr.), LM2596 IN+, TMC VMOT, M12 brun (1 fri)"],
                        ["WAGO #2 (0 V/GND, 5/5)", "2× separate WAGO 221-415", "PSU 0 V, LM2596 IN-, TMC GND, M12 blå, ESP32 GND (fælles 0 V)"],
                        ["3 A sikring + hovedafbryder", "Indgang 12–24 V DC", "Monteret i serie på +V før WAGO #1; overstrøms- og frakoblingssikring"],
                        ["LM2596S 5,00 V kalibrering", "5,00 V ±0,05 V ubelastet", "Måles FØR ESP32; 5,00 V kun til ESP32 VIN (alle sensorer på 3,3 V)"],
                        ["GPIO 35 Schottky", "10 kΩ + BAT85/1N5819", "10 kΩ pull-up til 3,3 V; anode v. GPIO 35 / katode mod M12 sort"],
                        ["SAFE_01 (GPIO 33)", "Firmwarebaseret NC-stop", "Ikke ISO 13849-1; VMOT forbliver forsynet; STATE_ESTOP + genstartslås"],
                        ["TMC2209 styresignaler", "STEP=25, DIR=26, EN=27", "Aktiv-lav EN=27; 3,3 V logik fra ESP32; 9×9×10 køleprofil påkrævet"],
                    ],
                    [44.0, 40.0, 102.0],
                    x=10.0, y_top=124.0, row_h=5.6, font_size=1.75,
                ),
            ],
            notes=[
                "Skruesæt i 300 mm kit: 54× ISO 4762 + 4× DIN 916 = 58 skruer, 19 møtrikker (8× M4 + 11× M3) og 20 T-møtrikker.",
                "450 mm (+1 modulpar): 66 skruer, 23 møtr., 24 T-møtr.; 600 mm (+2 modulpar): 74 skruer, 27 møtr., 28 T-møtr. (+15 % res.).",
                "GPIO 35 beskyttes mod 12–24 V fra M12 med 10 kΩ pull-up til 3,3 V + Schottky BAT85/1N5819; 2× separate WAGO 221-415.",
                "USB-C Serial (921600 baud, CRC-16) er aktiv styrekanal; W5500 SPI er klargjort til Ethernet-lab.",
            ],
        ),
    ]


def _build_hd_and_diverter_sheets() -> list[SheetSpec]:
    """Ark 32..41: Rev L tværstiver + Heavy-Duty 3:1 (3-5 kg) + Optional MG996R Diverter."""
    return [
        # --- ARK 32: CONV_15 CROSS BRACE ---
        SheetSpec(
            32, "15", "AAMS-CONV-15_Cross_Brace",
            "Indvendig hex-låsende tværstiver (Rev L)",
            "CONV_15_Cross_Brace_x2 · 63,6 × 14,0 × 9,8 mm (Z = 76,2..86,0)",
            "CONV_15_Cross_Brace_x2",
            qty_str="2 / 2 / 2 stk.",
            material="PETG (4 vægge)",
            print_info="Flad bund · støtteløs",
            part_transform=bd.Rot(0.0, 0.0, 90.0),
            dims=[
                # Efter Rot(0,0,90): X=[-31.8, 31.8] (gl. Y), Y=[-7.0, 7.0] (gl. X), Z=[-5.8, 4.0]
                LinDim("Z1", Ext("X", "min", -31.8), Ext("X", "max", 31.8), "H", offset=9.0),
                LinDim("Z1", Pl("X", -25.3), Pl("X", 25.3), "H", offset=-8.5, tol_str=" (bjælke)"),
                LinDim("Z1", Ext("Z", "min", -5.8), Ext("Z", "max", 4.0), "V", offset=-8.5, tol_str=" (76,2..86,0)"),
                LinDim("Z2", Ax(-12.0, 0.0, -0.9, 2.2), Ax(12.0, 0.0, -0.9, 2.2), "H", offset=8.5, tol_str=" (Y=±12)"),
                LinDim("Z2", Ext("Y", "min", -7.0), Ext("Y", "max", 7.0), "V", offset=-8.5),
                DiaDim("Z2", Ax(12.0, 0.0, -0.9, 2.2), angle_deg=45.0, leader_len=12.0, shelf_dir=1, prefix="2× ", tol_str=" (M4)"),
                LinDim("Z3", Ext("Y", "min", -7.0), Ext("Y", "max", 7.0), "H", offset=8.0),
                # Z4 Snit A-A ved X=+12 (M4 gennemføring + ISO 4032 M4 6-kantlomme)
                LinDim("Z4", Ext("Z", "min", -5.8), Ext("Z", "max", 4.0), "V", offset=-9.5),
                LinDim("Z4", Pl("Z", -5.8), Pl("Z", -2.4), "V", offset=9.5, label="3,4 (M4 hex)"),
                # Z5 Snit B-B ved hex-låsetap X=+28,5
                LinDim("Z5", Ext("Z", "min", -5.8), Ext("Z", "max", 4.0), "V", offset=-9.5),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane(origin=(12.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · M4 LOMME (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
                SectionSpec("Z5", "B", "Z1", bd.Plane(origin=(28.5, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT B-B · HEX-LÅSETAP (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            notes=[
                "Monteret ved X = 65,0 og X = 176,0 i CONV_01/02's eksisterende r = 7,0 mm hex-fagværksvinduer.",
                "Afskårne sekskant-låsetapper (r = 6,75 mm) giver 0,25 mm radial frigang og 0,000 mm³ kollision.",
                "2× M4 huller ved Y = ±12,0 mm med indlagte ISO 4032 M4 møtriklommer bærer CONV_HD_05 glidebund.",
                "Plan underside (Z = 76,2) og plan topflade (Z = 86,0) printes helt uden støttemateriale.",
            ],
        ),

        # --- ARK 33: CONV_HD_01 GEARED MOTOR HOUSING ---
        SheetSpec(
            33, "HD-01", "AAMS-CONV-HD-01_Geared_Motor_Housing",
            "Heavy-Duty 3:1 Gear-Motorhus (C = 54,0 mm)",
            "CONV_HD_01_Geared_Motor_Housing · 111,0 × 16,0 × 52,0 mm",
            "CONV_HD_01_Geared_Motor_Housing",
            qty_str="1 (HD-kit)",
            material="PETG (varmekrav)",
            print_info="Plan -Y flade · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -78.0), Ext("X", "max", 33.0), "H", offset=15.0),
                LinDim("Z1", Ax(-54.0, -12.0, 0.0, 11.5), Ax(0.0, -7.6, 0.0, 11.075), "H", offset=8.5, prefix="C = "),
                LinDim("Z1", Ax(-25.0, -8.0, 0.0, 2.2), Ax(25.0, -8.0, 0.0, 2.2), "H", offset=-8.5, tol_str=" (M4 vange)"),
                LinDim("Z1", Ext("Z", "min", -26.0), Ext("Z", "max", 26.0), "V", offset=-8.5),
                DiaDim("Z1", Ax(-54.0, -12.0, 0.0, 11.5), angle_deg=135.0, leader_len=21.0, shelf_dir=-1, tol_str=" (NEMA17)"),
                # Z2 Plan
                LinDim("Z2", Ext("Y", "min", -16.0), Ext("Y", "max", 0.0), "V", offset=-8.5),
                LinDim("Z2", Pl("Y", -16.0), Pl("Y", -8.0), "V", offset=8.5, tol_str=" (plade)"),
                # Z3 Side
                LinDim("Z3", Ext("Y", "min", -16.0), Ext("Y", "max", 0.0), "H", offset=8.0),
                LinDim("Z3", Ax(-69.5, -12.0, -15.5, 1.7), Ax(-69.5, -12.0, 15.5, 1.7), "V", offset=9.0, tol_str=" (NEMA M3)"),
                # Z4 Snit A-A: 5,5 mm flange + 608ZZ lomme + M4 forsænkning
                LinDim("Z4", Pl("Y", -16.0), Pl("Y", -10.5), "V", offset=-9.5, label="5,5 (flange)"),
                LinDim("Z4", Ax(-54.0, -12.0, 0.0, 11.5), Ax(0.0, -7.6, 0.0, 11.075), "H", offset=9.0, prefix="C = "),
                # Z5 Detalje B: Ydre 608ZZ lejesæde & frigangsudskæring
                DiaDim("Z5", Ax(0.0, -7.6, 0.0, 11.075), angle_deg=135.0, leader_len=19.0, shelf_dir=-1, tol_str=" (±0,10 608ZZ)"),
                LinDim("Z5", Ax(0.0, -7.6, 0.0, 11.075), Pl("Z", -9.5), "V", offset=9.5, label="9,5 (trin-frigang)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.XY, title="SNIT A-A · MOTORFLANGE & 608ZZ (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z1", center_3d=(4.0, -8.0, -3.0), box_size=(48.0, 20.0, 44.0), view="front", scale=1.0, circle_r_parent=9.5, title="DETALJE B · 608ZZ & FRIGANG (SKALA 1:1)", label_offset_mm=(10.0, 12.0)),
            ],
            notes=[
                "Eksakt tandhjuls-centerafstand C = 54,0 mm mellem NEMA 17 (18T) og drivaksel (54T) ved m = 1,5 mm.",
                "Indbygget ydre 608ZZ kuglelejesæde (Ø22,15 × 7,2 mm) eliminerer udkraget bøjning på Ø8×120,5 mm aksel.",
                "Trinvis frigangsudskæring (x <= +25,0 ved z <= -9,5) giver >= 1,0 mm fri til vangehylde, 2020 V-Slot & CONV_11.",
                "2,5 mm forsænket motorlomme (5,5 mm flange) placerer NEMA 17 v. Y = -43,0; printes fladt på -Y uden støtte.",
            ],
        ),

        # --- ARK 34: CONV_HD_02 PINION 18T ---
        SheetSpec(
            34, "HD-02", "AAMS-CONV-HD-02_Pinion_18T",
            "Heavy-Duty 18T Drev-Pinion (m = 1,5)",
            "CONV_HD_02_Pinion_18T · Ø30,0 × 20,0 mm (Dp = 27,0, Ø5,15 D-aksel)",
            "CONV_HD_02_Pinion_18T",
            qty_str="1 (HD-kit)",
            material="PETG (5 vægge, 40 %)",
            print_info="Flad bund z=0 · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -15.0), Ext("X", "max", 15.0), "H", offset=9.0, prefix="Ø", tol_str=" (Da; Dp=27,0)"),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 20.0), "V", offset=-9.0),
                LinDim("Z1", Pl("Z", 0.0), Pl("Z", 12.0), "V", offset=9.0, tol_str=" (tandbredde)"),
                # Z2 Plan
                DiaDim("Z2", Ax(0.0, 0.0, 16.0, 9.0), angle_deg=135.0, leader_len=14.0, shelf_dir=-1, tol_str=" (nav)"),
                DiaDim("Z2", Ax(0.0, 0.0, 10.0, 2.575), angle_deg=-45.0, leader_len=18.0, shelf_dir=1, tol_str=" (D @ +2,075)"),
                # Z3 Side
                LinDim("Z3", Ext("Z", "min", 0.0), Ext("Z", "max", 20.0), "V", offset=9.0),
                # Z4 Snit A-A: koaksial M3 pinol & møtriklomme ved z = 16,0
                LinDim("Z4", Pl("Z", 0.0), Ax(7.9, 0.0, 16.0, 1.6), "V", offset=10.0, tol_str=" (M3 koaksial)"),
                DiaDim("Z4", Ax(7.9, 0.0, 16.0, 1.6), angle_deg=35.0, leader_len=14.0, shelf_dir=1, tol_str=" (M3 pinol)"),
                # Z5 Detalje B: D-boring & M3 6-kantlomme
                LinDim("Z5", Pl("X", 4.2), Pl("X", 6.8), "H", offset=9.5, label="2,60 (M3 møt.)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · M3 MØTRIKLOMME Z=16 (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(2.0, 0.0, 16.0), box_size=(18.0, 18.0, 10.0), view="top", scale=2.0, circle_r_parent=7.0, title="DETALJE B · D-AKSEL & LOMME (SKALA 2:1)", label_offset_mm=(10.0, -10.0)),
            ],
            notes=[
                "Evolvent tandhjul: modul m = 1,5 mm, z = 18 tænder, indgrebsvinkel 20°, delecirkel Dp = 27,0 mm, Da = 30,0 mm.",
                "Ø5,15 mm D-akselboring med flade ved x = +2,075 mm (4,65 mm over flade) til NEMA 17 Ø5×24 mm motoraksel.",
                "Indlagt ISO 4032 M3 sekskantlomme (5,65 × 2,60 mm) og radial M3 pinol er 100 % koaksiale ved z = 16,0 mm.",
                "0,12 mm tandspillerum sikrer glidende 3:1 indgreb med CONV_HD_03; printes i PETG uden støttemateriale.",
            ],
        ),

        # --- ARK 35: CONV_HD_03 BULL GEAR 54T ---
        SheetSpec(
            35, "HD-03", "AAMS-CONV-HD-03_Bull_Gear_54T",
            "Heavy-Duty 54T Stort Tandhjul (3:1, m = 1,5)",
            "CONV_HD_03_Bull_Gear_54T · Ø84,0 × 21,0 mm (Dp = 81,0, Ø8,16 boring)",
            "CONV_HD_03_Bull_Gear_54T",
            qty_str="1 (HD-kit)",
            material="PETG (5 vægge, 40 %)",
            print_info="Flad bund z=0 · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -42.0), Ext("X", "max", 42.0), "H", offset=9.0, prefix="Ø", tol_str=" (Da; Dp=81,0)"),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 21.0), "V", offset=-9.0),
                LinDim("Z1", Pl("Z", 0.0), Pl("Z", 12.0), "V", offset=9.0, tol_str=" (tandbredde)"),
                # Z2 Plan
                DiaDim("Z2", Ax(0.0, 0.0, 10.5, 4.08), angle_deg=-45.0, leader_len=36.0, shelf_dir=1, tol_str=" (+0,15/-0,05)"),
                DiaDim("Z2", Ax(0.0, 0.0, 10.5, 13.0), angle_deg=135.0, leader_len=24.0, shelf_dir=-1, tol_str=" (nav)"),
                DiaDim("Z2", Ax(20.35, 11.75, 3.25, 6.2), angle_deg=35.0, leader_len=16.0, shelf_dir=1, prefix="6× "),
                # Z3 Side
                LinDim("Z3", Ext("Z", "min", 0.0), Ext("Z", "max", 21.0), "V", offset=9.0),
                # Z4 Snit A-A: 6,5 mm forsænket skive + koaksial M3 ved z = 16,5
                LinDim("Z4", Pl("Z", 0.0), Ax(11.05, 0.0, 16.5, 1.6), "V", offset=9.5, tol_str=" (2× 90° M3)"),
                LinDim("Z4", Pl("Z", 0.0), Pl("Z", 6.5), "V", offset=-9.5, tol_str=" (skive)"),
                # Z5 Detalje B: Twin 90° M3 møtriklommer ved z = 16,5
                DiaDim("Z5", Ax(0.0, 0.0, 10.5, 4.08), angle_deg=-135.0, leader_len=14.0, shelf_dir=-1, tol_str=" (Ø8 aksel)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · NAV & M3 LOMMER (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(2.0, 2.0, 16.5), box_size=(28.0, 28.0, 10.0), view="top", scale=2.0, circle_r_parent=10.0, title="DETALJE B · 2× 90° M3 LOMMER (SKALA 2:1)", label_offset_mm=(12.0, -12.0)),
            ],
            notes=[
                "Evolvent tandhjul: m = 1,5 mm, z = 54 tænder (3:1 udveksling), Dp = 81,0 mm, Da = 84,0 mm, bredde 12,0 mm.",
                "Ø8,16 mm central boring med dobbelte 90°-forskudte koaksiale ISO 4032 M3 sekskantlommer ved z = 16,5 mm.",
                "6× Ø12,4 mm letningshuller ved R = 23,5 mm og plan bundflade z = 0,0 -> 100 % støtteløst print.",
                "Giver 3× højere båndmoment (3–5 kg nyttelast) og holder 0,7 mm frigang til CONV_11 forreste støtteben.",
            ],
        ),

        # --- ARK 36: CONV_HD_04 HEAVY CHAIN LINK ---
        SheetSpec(
            36, "HD-04", "AAMS-CONV-HD-04_Heavy_Chain_Link",
            "Heavy-Duty Kædeled (p = 15,0 · Ø3,0 mm stift)",
            "CONV_HD_04_Heavy_Chain_Link · 21,8 × 48,0 × 8,0 mm (3–5 kg)",
            "CONV_HD_04_Heavy_Chain_Link",
            qty_str="44 (+2 res.) / 64 / 84",
            material="PETG (5 vægge, støtteløs)",
            print_info="Flad top · Plade 3 HD",
            cl_rmin=1.2,
            dims=[
                LinDim("Z1", Ax(-7.5, 0.0, -1.2, 1.675), Ax(7.5, 6.8, -1.2, 1.675), "H", offset=-8.5, prefix="p = "),
                LinDim("Z1", Ext("X", "min", -10.9), Ext("X", "max", 10.9), "H", offset=8.5),
                LinDim("Z1", Ext("Z", "min", -4.6), Ext("Z", "max", 3.4), "V", offset=-9.0),
                DiaDim("Z1", Ax(7.5, 6.8, -1.2, 3.4), angle_deg=45.0, leader_len=14.0, shelf_dir=1, tol_str=" (øje OD)"),
                LinDim("Z2", Ext("Y", "min", -24.0), Ext("Y", "max", 24.0), "V", offset=9.0),
                LinDim("Z3", Ext("Y", "min", -24.0), Ext("Y", "max", 24.0), "H", offset=8.0),
                # Z4 Snit A-A ved X = +7,5 (yderøjer Ø3,04 + 0,8 mm blind end-stop på +Y)
                LinDim("Z4", Pt(7.5, -20.4, -2.72), Pt(7.5, -20.4, 0.95), "V", offset=-9.5, label="3,67 (Ø3,04 TD)"),
                LinDim("Z4", Pl("Y", 22.5), Pl("Y", 23.3), "H", offset=9.5, label="0,8 stop"),
                # Z5 Snit B-B ved X = -7,5 (indre frie øjer Ø3,35)
                LinDim("Z5", Pt(-7.5, 0.0, -2.875), Pt(-7.5, 0.0, 1.17), "V", offset=9.5, label="4,05 (Ø3,35 TD)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane(origin=(7.5, 0.0, -1.2), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · X=+7,5 & 0,8 STOP (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
                SectionSpec("Z5", "B", "Z2", bd.Plane(origin=(-7.5, 0.0, -1.2), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT B-B · X=-7,5 FRIE ØJER (SKALA 2:1)", scale=2.0, keep_side="BOTTOM"),
            ],
            notes=[
                "Forstærket kædeled (p = 15,0 mm, bredde 48,0 mm) opgraderet til Ø3,0 × 47,0 mm rustfri hængselstifter.",
                "Ø6,80 mm øje-ydre giver 1,88 mm væg omkring Ø3,04 mm presøjer; indre øjer er Ø3,35 mm med 45° teardrop.",
                "Integreret 0,80 mm blindt endestop på +Y yderøje (X = +7,5) forhindrer stiftvandring under 3–5 kg last.",
                "3,8 mm forstærket topplade + 3 underside-ribber glider direkte på CONV_HD_05; printes helt uden støtte.",
            ],
        ),

        # --- ARK 37: CONV_HD_05 FULL SLIDE BED ---
        SheetSpec(
            37, "HD-05", "AAMS-CONV-HD-05_Full_Slide_Bed",
            "Heavy-Duty Fuld Glidebund (3–5 kg Lastfordeling)",
            "CONV_HD_05_Full_Slide_Bed · 170,0 × 42,0 × 21,15 mm",
            "CONV_HD_05_Full_Slide_Bed",
            qty_str="1 (HD-kit)",
            material="PETG (glat PEI top)",
            print_info="Vendt z=0 ned · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -85.0), Ext("X", "max", 85.0), "H", offset=15.0),
                LinDim("Z1", Ax(-55.5, -12.0, 17.12, 2.2), Ax(55.5, -12.0, 17.12, 2.2), "H", offset=8.5, label="111 (X=65 / 176)"),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 21.15), "V", offset=-8.5),
                LinDim("Z1", Pl("Z", 0.0), Pl("Z", 8.0), "V", offset=8.5, tol_str=" (dæk)"),
                # Z2 Plan
                LinDim("Z2", Ext("Y", "min", -21.0), Ext("Y", "max", 21.0), "V", offset=-8.5),
                LinDim("Z2", Ax(55.5, -12.0, 17.12, 2.2), Ax(55.5, 12.0, 17.12, 2.2), "V", offset=8.5, tol_str=" (M4)"),
                # Z3 Side
                LinDim("Z3", Ext("Y", "min", -21.0), Ext("Y", "max", 21.0), "H", offset=8.0),
                # Z4 Snit A-A ved ben X = +55,5
                DiaDim("Z4", Ax(55.5, 12.0, 17.12, 2.2), angle_deg=45.0, leader_len=14.0, shelf_dir=1, prefix="4× ", tol_str=" (M4×20)"),
                LinDim("Z4", Ext("Z", "min", 0.0), Ext("Z", "max", 21.15), "V", offset=-9.5),
                # Z5 Detalje B: 15° indløbsrampe & indre ben
                LinDim("Z5", Pt(76.0, 0.0, 0.0), Ext("X", "max", 85.0), "H", offset=-8.5, label="9,0 (15° rampe)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane(origin=(55.5, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · STØTTEBEN X=±55,5 (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z1", center_3d=(68.0, 0.0, 10.5), box_size=(42.0, 44.0, 26.0), view="front", scale=1.0, circle_r_parent=9.0, title="DETALJE B · RAMPE & BEN (SKALA 1:1)", label_offset_mm=(-14.0, 12.0)),
            ],
            notes=[
                "42,0 mm bred central glidebund (|Y| <= 21,0) giver 1,5 mm frigang pr. side til vangehylder (|Y| = 22,5).",
                "Monteret vendt 180° (glat PEI glideflade i Z = 107,15 mm) med 15° ind-/udløbsramper mod kædeled.",
                "Indre tværben ved X = ±55,5 (verden X = 65 & 176) boltes ned i 2× CONV_15 med 4× forsænkede M4×20.",
                "29,5 mm frihøjde over returkæde; 3 langsgående ribber sikrer bøjningsstivhed ved 3–5 kg punktlast.",
            ],
        ),

        # --- ARK 38: CONV_OPT_05a DIVERTER BASE MG996R ---
        SheetSpec(
            38, "OPT-05a", "AAMS-CONV-OPT-05a_Diverter_Base_MG996R",
            "MG996R Aktiv Diverter-Base m. Koaksial 608ZZ Bro",
            "CONV_OPT_05a_Diverter_Base_MG996R · 65,0 × 29,0 × 68,0 mm",
            "CONV_OPT_05a_Diverter_Base_MG996R",
            qty_str="1 (Tilvalg)",
            material="PETG (4 vægge)",
            print_info="Plan +Y flade · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -42.5), Ext("X", "max", 22.5), "H", offset=9.0),
                LinDim("Z1", Ax(-14.0, -3.0, 0.0, 2.2), Ax(14.0, -3.0, 0.0, 2.2), "H", offset=-8.5, tol_str=" (2020 M4)"),
                LinDim("Z1", Ext("Z", "min", -10.0), Ext("Z", "max", 58.0), "V", offset=-8.5),
                LinDim("Z1", Pl("Z", 26.0), Pl("Z", 50.0), "V", offset=9.0, label="24 (7,6 fri o. servo)"),
                # Z2 Plan
                LinDim("Z2", Ext("Y", "min", -29.0), Ext("Y", "max", 0.0), "V", offset=-8.5),
                DiaDim("Z2", Ax(0.0, -16.5, 54.5, 11.075), angle_deg=45.0, leader_len=14.0, shelf_dir=1, tol_str=" (±0,10 608ZZ)"),
                # Z3 Side
                LinDim("Z3", Ext("Y", "min", -29.0), Ext("Y", "max", 0.0), "H", offset=8.0),
                # Z4 Snit A-A ved Y = -16,5 (koaksial 608ZZ bro + MG996R servohylde)
                LinDim("Z4", Pl("Z", 20.0), Pl("Z", 26.0), "V", offset=-9.5, label="6,0 (hylde)"),
                LinDim("Z4", Pl("Z", 50.0), Pl("Z", 58.0), "V", offset=9.5, label="8,0 (608ZZ bro)"),
                # Z5 Detalje B: MG996R 40,8 x 20,4 lomme & 4x M3
                LinDim("Z5", Ax(-34.5, -21.5, 23.0, 1.55), Ax(14.5, -21.5, 23.0, 1.55), "H", offset=-8.5, tol_str=" (4× M3)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane(origin=(0.0, -16.5, 0.0), x_dir=(1.0, 0.0, 0.0), y_dir=(0.0, 0.0, 1.0)), title="SNIT A-A · SERVO & 608ZZ AKSE (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z2", center_3d=(-10.0, -16.5, 23.0), box_size=(66.0, 30.0, 10.0), view="top", scale=1.0, circle_r_parent=10.0, title="DETALJE B · MG996R LOMME (SKALA 1:1)", label_offset_mm=(-12.0, -12.0)),
            ],
            notes=[
                "Spændes på -Y 2020 V-Slot (verden X = 148..194) med 2× M4×10 + T-møtrikker (10 mm fri til portal).",
                "Dimensioneret til ægte 40,7 × 19,7 × 42,9 mm MG996R servo (flange Z = 82,0; 4× M3 på 49,0 × 10,0 mm).",
                "Koaksial øvre 608ZZ lejebro (Z = 106..114, 7,6 mm fri over servo) optager alle sidekræfter fra emner.",
                "Printes fladt på +Y bagplade (Rot -90° om X) med 0 overhangs og 0 støttemateriale.",
            ],
        ),

        # --- ARK 39: CONV_OPT_05b DIVERTER ARM ---
        SheetSpec(
            39, "OPT-05b", "AAMS-CONV-OPT-05b_Diverter_Arm",
            "MG996R Diverter-Arm (92 mm · Ø8 tap · 25T spline)",
            "CONV_OPT_05b_Diverter_Arm · 100,5 × 17,0 × 35,0 mm",
            "CONV_OPT_05b_Diverter_Arm",
            qty_str="1 (Tilvalg)",
            material="PETG (5 vægge)",
            print_info="Flad top z=0 · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -8.5), Ext("X", "max", 92.0), "H", offset=15.0),
                LinDim("Z1", Ax(0.0, 0.0, 27.4, 3.95), Ext("X", "max", 92.0), "H", offset=8.5, tol_str=" (feje-radius)"),
                LinDim("Z1", Ext("Z", "min", 0.0), Ext("Z", "max", 35.0), "V", offset=-8.5),
                LinDim("Z1", Pl("Z", 0.0), Pl("Z", 17.0), "V", offset=9.0, tol_str=" (skovl)"),
                # Z2 Plan
                LinDim("Z2", Ext("Y", "min", -8.5), Ext("Y", "max", 8.5), "V", offset=-8.5, prefix="Ø"),
                DiaDim("Z2", Ax(0.0, 0.0, 12.0, 3.2), angle_deg=135.0, leader_len=12.0, shelf_dir=-1, tol_str=" (M3 adgang)"),
                # Z3 Side
                DiaDim("Z3", Ax(0.0, 0.0, 27.4, 3.95), angle_deg=35.0, leader_len=18.0, shelf_dir=1, tol_str=" (608ZZ tap)"),
                # Z4 Snit A-A: koaksial kraftstak
                LinDim("Z4", Pl("Z", 19.8), Pl("Z", 35.0), "V", offset=-9.5, label="15,2 (Ø8 tap)"),
                LinDim("Z4", Pl("Z", 28.0), Pl("Z", 35.0), "V", offset=9.5, label="7,0 (25T)"),
                # Z5 Detalje B: 25T spline-sokkel & M3 centerbolt
                DiaDim("Z5", Ax(0.0, 0.0, 31.75, 3.025), angle_deg=-45.0, leader_len=14.0, shelf_dir=1, tol_str=" (25T spline)"),
                DiaDim("Z5", Ax(0.0, 0.0, 26.05, 1.65), angle_deg=135.0, leader_len=14.0, shelf_dir=-1, tol_str=" (M3×12)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z2", bd.Plane.XZ, title="SNIT A-A · KOAKSIAL KRAFTSTAK (SKALA 1:1)", scale=1.0, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z4", center_3d=(0.0, 0.0, 27.0), box_size=(22.0, 20.0, 20.0), view="front", scale=2.0, circle_r_parent=9.0, title="DETALJE B · Ø8 TAP & 25T SPLINE (SKALA 2:1)", label_offset_mm=(16.0, 10.0)),
            ],
            notes=[
                "92,0 mm skovl (verden Z = 117..134) fejer tværs over hele båndet til Y = +29,5 ved 90° udslag.",
                "Ø7,9 mm (Ø8 nom.) tap løber direkte gennem top-608ZZ lejet (Z = 106,8..113,8) og aflaster servo-akslen.",
                "Nederste Ø6,05 mm 25T spline-sokkel (Z = 98,5..106,0) spændes direkte på MG996R messing-spline m. M3×12.",
                "Gennemgående Ø6,4 mm top-adgangshul giver direkte unbrakonøgle-adgang; printes vendt (z=0 ned) uden støtte.",
            ],
        ),

        # --- ARK 40: CONV_OPT_05c SIDE EXIT CHUTE ---
        SheetSpec(
            40, "OPT-05c", "AAMS-CONV-OPT-05c_Side_Exit_Chute",
            "Side-Udløbssliske 22° m. Integreret +Y 2020 Beslag",
            "CONV_OPT_05c_Side_Exit_Chute · 60,0 × 83,0 × 81,4 mm",
            "CONV_OPT_05c_Side_Exit_Chute",
            qty_str="1 (Tilvalg)",
            material="PETG / PLA+",
            print_info="Rot +22° (68° ben) · støtteløs",
            dims=[
                LinDim("Z1", Ext("X", "min", -30.0), Ext("X", "max", 30.0), "H", offset=9.0, tol_str=" (sliske)"),
                LinDim("Z1", Pl("X", -26.5), Pl("X", 26.5), "H", offset=-8.5, tol_str=" (indre bredde)"),
                LinDim("Z1", Ext("Z", "min", -10.0), Ext("Z", "max", 71.408), "V", offset=-8.5),
                # Z2 Plan
                LinDim("Z2", Ext("Y", "min", -21.349), Ext("Y", "max", 61.648), "V", offset=-9.0),
                # Z3 Side (-Y, Z)
                LinDim("Z3", Ext("Y", "min", -21.349), Ext("Y", "max", 61.648), "H", offset=8.5),
                # Z4 Snit A-A: 22° faldvinkel & 2020 montageben
                AngDim("Z4", Pt(0.0, 56.029, 26.782), 158.0, 180.0, radius_mm=16.0, label="22°"),
                LinDim("Z4", Pl("Y", 0.0), Pl("Y", 6.0), "H", offset=-9.5, label="6,0 (beslag)"),
                # Z5 Detalje B: +Y 2020 V-Slot beslag (2× M4, 24,0 C-C)
                LinDim("Z5", Ax(-12.0, 3.0, 0.0, 2.2), Ax(12.0, 3.0, 0.0, 2.2), "H", offset=-8.5, tol_str=" (2020 M4)"),
                DiaDim("Z5", Ax(12.0, 3.0, 0.0, 2.2), angle_deg=45.0, leader_len=12.0, shelf_dir=1, prefix="2× ", tol_str=" (M4×10)"),
            ],
            sections=[
                SectionSpec("Z4", "A", "Z1", bd.Plane.YZ, title="SNIT A-A · 22° SLISKE & BEN (SKALA 1:2)", scale=0.5, keep_side="BOTTOM"),
            ],
            details=[
                DetailSpec("Z5", "B", "Z1", center_3d=(0.0, 3.0, 0.0), box_size=(46.0, 12.0, 26.0), view="front", scale=1.0, circle_r_parent=9.0, title="DETALJE B · +Y 2020 BESLAG (SKALA 1:1)", label_offset_mm=(16.0, 12.0)),
            ],
            notes=[
                "60,0 mm bred 22° side-udløbssliske (53,0 mm lysning) opfanger Ø35 mm pucks skubbet ud af OPT-05b.",
                "Indløb ved verden Y = +26,0, Z = 113,5 giver 2,0 mm fri til kæde og 2,47 mm fri over højre vange CONV_02.",
                "Integreret nedadgående +Y 2020 V-Slot montageplade (X = 155..194) med 2× M4×10 + T-møtrikker + 2 ribber.",
                "Printes med Rot(+22°, 0, 0) fladt på sliskebund (montageben hælder 68° = selvstøttende uden støtte).",
            ],
        ),

        # --- ARK 41: ASM-02 HEAVY-DUTY 3:1 & DIVERTER SAMLING ---
        SheetSpec(
            41, "ASM-02", "AAMS-CONV-ASM-02_Heavy_Duty_3to1_og_Diverter_Samling",
            "Heavy-Duty 3:1 Geardrift & MG996R Diverter (Samling)",
            "AAMS Pakke 2 Rev L · 3:1 (18T/54T, C=54) + Ø8×120,5 Aksel + HD-05 + Diverter (0,000 mm³)",
            None, custom_builder="ASM_02",
            qty_str="1 HD + Diverter samling",
            material="PETG / PLA+ / AISI 304",
            print_info="Se stykliste Ark 2",
            show_hidden=False,
            hide_auto_cl=True,
            dims=[
                LinDim("Z1", Ext("X", "min", -78.0), Ext("X", "max", 270.0), "H", offset=15.0, tol_str=" (HD samlet)"),
                LinDim("Z1", Ax(-54.0, -55.0, 82.0, 2.5), Ax(0.0, -11.75, 82.0, 4.0), "H", offset=-8.5, prefix="C = "),
                LinDim("Z1", Ax(0.0, 0.0, 82.0, 4.0), Ax(240.0, 0.0, 82.0, 4.0), "H", offset=8.5, tol_str=" (bånd C)"),
                LinDim("Z1", Ext("Z", "min", 0.0), Ax(0.0, 0.0, 82.0, 4.0), "V", offset=-8.5, prefix="DECK_Z "),
                # Z2 Plan: HD drivaksel 120,5 & total dybde inkl. diverter + sidesliske
                LinDim("Z2", Pt(0.0, -72.0, 82.0), Pt(0.0, 48.5, 82.0), "V", offset=-9.5, label="120,5 (HD aksel)"),
                LinDim("Z2", Ext("Y", "min", -75.0), Ext("Y", "max", 107.6), "V", offset=9.5, tol_str=" (m. diverter)"),
                # Z3 Side
                LinDim("Z3", Ext("Z", "min", 0.0), Ext("Z", "max", 134.0), "V", offset=-9.0),
                # Z4 Detalje A: 3:1 Gear & Ø8×120,5 akselstak
                LinDim("Z4", Pt(0.0, -72.0, 82.0), Pt(0.0, 48.5, 82.0), "V", offset=-9.5, label="120,5 (HD aksel)"),
                # Z5 Detalje B: MG996R Diverter & Side-Sliske
                LinDim("Z5", Ax(175.0, -62.5, 110.3, 11.0), Pt(175.0, 29.5, 117.0), "V", offset=-9.5, label="92,0 (90° fejning)"),
            ],
            details=[
                DetailSpec("Z4", "A", "Z2", center_3d=(-27.0, -20.0, 82.0), box_size=(115.0, 145.0, 90.0), view="top", scale=0.5, circle_r_parent=12.0, title="DETALJE A · 3:1 GEAR & Ø8×120,5 STAK (SKALA 1:2)", label_offset_mm=(-14.0, -14.0)),
                DetailSpec("Z5", "B", "Z2", center_3d=(175.0, 10.0, 95.0), box_size=(90.0, 195.0, 95.0), view="top", scale=0.5, circle_r_parent=12.0, title="DETALJE B · MG996R DIVERTER & SLISKE (SKALA 1:2)", label_offset_mm=(12.0, 12.0)),
            ],
            balloons=[
                BalloonSpec("Z1", "HD1", (-25.0, -45.0, 105.0), (-14.0, 12.0)),
                BalloonSpec("Z1", "HD2", (-54.0, -58.0, 70.0), (10.0, -14.0)),
                BalloonSpec("Z1", "HD3", (0.0, -58.0, 118.0), (10.0, 12.0)),
                BalloonSpec("Z1", "HD5", (120.0, 0.0, 107.0), (0.0, -18.0)),
                BalloonSpec("Z1", "15", (65.0, 0.0, 82.0), (-10.0, -14.0)),
                BalloonSpec("Z1", "5a", (165.0, -62.5, 68.0), (-16.0, -14.0)),
                BalloonSpec("Z1", "5b", (175.0, -15.0, 132.0), (10.0, 14.0)),
                BalloonSpec("Z1", "5c", (175.0, 80.0, 95.0), (18.0, 8.0)),
            ],
            notes=[
                "3:1 geardrift (18T/54T, m=1,5, C=54,0) + ydre 608ZZ i HD-01 på Ø8×120,5 mm drivaksel (Y ∈ [-72,0; +48,5]).",
                "CONV_HD_05 glidebund boltes med 4× M4×20 ned på 2× CONV_15 tværstivere (X = 65 & 176) inde i rammen.",
                "MG996R Diverter (OPT-05a/b/c) vises i 90° aktiv fejestilling (Y = +29,5) over bånd ind i 22° side-sliske.",
                "Verificeret 0,000 mm³ B-Rep interferens på samtlige par inkl. både 0° hvilestilling og 90° fuld fejning.",
            ],
        ),
    ]


SHEETS: list[SheetSpec] = sorted(_build_sheets(), key=lambda s: s.sheet_num)


def load_step_cached(step_name: str, cache: dict[str, bd.Shape]) -> bd.Shape:
    if step_name not in cache:
        path = STEP_DIR / f"{step_name}.step"
        if not path.is_file():
            path = HD_STEP_DIR / f"{step_name}.step"
        if not path.is_file():
            raise FileNotFoundError(f"Mangler STEP-fil: {step_name}.step i {STEP_DIR} eller {HD_STEP_DIR}")
        cache[step_name] = bd.import_step(str(path))
    return cache[step_name]


def compile_typst_pdf_and_png(svg_path: Path, pdf_path: Path, png_stem: Path) -> None:
    typ_path = svg_path.with_suffix(".typ")
    typ_content = (
        '#set page(width: 420mm, height: 297mm, margin: 0mm)\n'
        f'#image("{svg_path.name}", width: 100%, height: 100%, fit: "contain")\n'
    )
    typ_path.write_text(typ_content, encoding="utf-8")
    subprocess.run(["typst", "compile", str(typ_path), str(pdf_path)], check=True)
    typ_path.unlink(missing_ok=True)
    subprocess.run(["pdftoppm", "-png", "-r", "150", "-singlefile", str(pdf_path), str(png_stem)], check=True)


def clean_stale_outputs(active_stems: set[str]) -> None:
    for d, ext in ((OUT_PDF_DIR, ".pdf"), (OUT_PDF_DIR, ".png"), (SVG_DIR, ".svg"), (DXF_DIR, ".dxf")):
        if not d.is_dir():
            continue
        for p in d.glob(f"AAMS-CONV-*{ext}"):
            if p.stem not in active_stems:
                p.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generér AAMS Pakke 2 ISO 128 A3 tegninger")
    parser.add_argument("--expected-sheets", type=int, default=41, help="QA Check (c): forventet antal ark")
    parser.add_argument("--clean-stale", action="store_true", help="Slet forældede AAMS-CONV-* filer")
    parser.add_argument("--qa-only", action="store_true", help="Kør kun geometri + anker + QA uden Typst/PNG eksport")
    args = parser.parse_args()

    if len(SHEETS) != args.expected_sheets:
        raise ValueError(f"QA(c) arkantal fejl: genererede {len(SHEETS)} ark, forventede {args.expected_sheets}!")
    if [s.sheet_num for s in SHEETS] != list(range(1, args.expected_sheets + 1)):
        raise ValueError("QA(c) arknummerering er ikke fortløbende 1..N!")
    if len({s.filename_stem for s in SHEETS}) != len(SHEETS) or len({s.code for s in SHEETS}) != len(SHEETS):
        raise ValueError("QA(c) dubleret filnavn eller tegningskode fundet i SHEETS!")

    OUT_PDF_DIR.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    DXF_DIR.mkdir(parents=True, exist_ok=True)
    if args.clean_stale and not args.qa_only:
        clean_stale_outputs({s.filename_stem for s in SHEETS})

    step_cache: dict[str, bd.Shape] = {}
    svg_names: list[str] = []

    for spec in SHEETS:
        raw_shape = (
            build_cots_or_asm_shape(spec.custom_builder, step_cache)
            if spec.custom_builder
            else (load_step_cached(spec.step_name, step_cache) if spec.step_name else None)
        )
        canvas = build_sheet_canvas(spec, raw_shape, len(SHEETS))
        if args.qa_only:
            print(f"  [QA-OK] Ark {spec.sheet_num:02d}/{len(SHEETS)}: {spec.code}")
            continue
        svg_path, _ = export_canvas_to_files(canvas, SVG_DIR, DXF_DIR, OUT_PDF_DIR)
        pdf_path = OUT_PDF_DIR / f"{spec.filename_stem}.pdf"
        compile_typst_pdf_and_png(svg_path, pdf_path, OUT_PDF_DIR / spec.filename_stem)
        svg_names.append(svg_path.name)
        print(f"  [OK] Ark {spec.sheet_num:02d}/{len(SHEETS)}: {pdf_path.name}")

    if args.qa_only:
        print(f"QA-ONLY BESTÅET for {len(SHEETS)} ark!")
        return

    combined_typ = SVG_DIR / "combined_all_sheets.typ"
    pages = ['#set page(width: 420mm, height: 297mm, margin: 0mm)\n']
    for idx, s_name in enumerate(svg_names):
        if idx > 0:
            pages.append("#pagebreak()\n")
        pages.append(f'#image("{s_name}", width: 100%, height: 100%, fit: "contain")\n')
    combined_typ.write_text("".join(pages), encoding="utf-8")
    combined_pdf = OUT_PDF_DIR / "AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf"
    subprocess.run(["typst", "compile", str(combined_typ), str(combined_pdf)], check=True)
    combined_typ.unlink(missing_ok=True)
    from pypdf import PdfReader
    pdf_pages = len(PdfReader(str(combined_pdf)).pages)
    if pdf_pages != args.expected_sheets:
        raise ValueError(f"QA(c) samlet PDF har {pdf_pages} sider, forventede {args.expected_sheets}!")
    print(f"Færdig! {len(SHEETS)} ark samlet i: {combined_pdf}")


if __name__ == "__main__":
    main()
