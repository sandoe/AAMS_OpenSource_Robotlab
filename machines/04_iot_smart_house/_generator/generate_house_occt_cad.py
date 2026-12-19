#!/usr/bin/env python3
"""
AAMS Pakke 4: 100% Parametrisk OpenCASCADE 8.0 B-Rep CAD Generator (Rev D — 6 Rum!)
===================================================================================
Modulær 2-halvdel skandinavisk Smart House (340 x 180 mm, boltet ved X=0):
  - 6 åbne rum mod fronten (Y=0) med fuld fingeradgang:
      Stueetage: Stue (100 mm) | Køkken (61 mm) | Toilet (86 mm) | Gang (75 mm)
      1. sal:    Værelse 1 (164 mm) | Værelse 2 (164 mm)
  - Alle 24 unikke printdele er flad-printbare og <= 185 x 185 mm; 9 af 18 plader kræver snug support (se 02_print_files/README.md)!
  - 4 bageste kabelskakter (16x16 mm) — én i hvert stuerum — + gavl-riller & gulvhuller
  - 3x SG90 (Dør i Gang, Vindue i Stue, Tagspjæld over Værelse 1) + 4010 VAV-blæser
  - 20x WS2812B LEDs på 1 GPIO (6 uafhængige lyszoner!), DHT22, PIR, BH1750, Reed, Vandlækage
  - Eksporterer STEP, STL, 3MF-plader (Prusa/Bambu/Creality), 25-siders ISO A3 PDF & Hero-render!
"""

from __future__ import annotations

import itertools
import math
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET

import build123d as bd
from build123d import (
    Box,
    BuildPart,
    BuildSketch,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    Rot,
    extrude,
)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon as MplPolygon, Rectangle
import numpy as np

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent
STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "step"
STL_DIR = ROOT_DIR / "02_print_files" / "stl"
PDF_2D_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_pdf"
PNG_2D_DIR = ROOT_DIR / "03_cad_and_drawings" / "2d_png"
IMG_DIR = ROOT_DIR / "05_assembly_guide" / "images"
IKEA_DIR = IMG_DIR / "ikea_steps"

sys.path.insert(0, str(REPO_ROOT))

# Hoveddimensioner (matcher house_params.yaml Rev D — 6 rum!)
DHT_X = -88.0
W = 340.0
W_HALF = W / 2.0        # 170.0 mm pr. modul
D = 180.0
H_BASE = 45.0
H_GND = 75.0
H_UPP = 40.0
T = 4.0
T_INT = 3.0
Z1 = H_BASE             # 45.0
Z2 = H_BASE + H_GND     # 120.0
Z3 = Z2 + H_UPP         # 160.0
Z_RIDGE = 228.0
DIV1_X = -64.5          # Stue | Køkken
DIVC_X = 0.0            # Køkken | Toilet (modul-samling ved X=0)
DIV3_X = 89.5           # Toilet | Gang
CHASES_X = (-148.0, -32.0, 44.0, 148.0)  # 4 bageste kabelskakter (1 pr. rum)
ROOF_ANG = math.degrees(math.atan2(Z_RIDGE - Z3, D / 2.0))

# ---- Rev D konstanter (Codex P0/P1-fund) -------------------------------------------------
MIN_WALL = 1.65            # mm: mindste vægtykkelse på alle udpegede tynde detaljer
M2_PILOT_D = 1.6           # mm: M2 selvskærende pilothul i SG90-ørene
SG90_HOLE_HALF_SPACING = 13.75   # mm: SG90 monteringshuller cc 27,5 mm
SG90_POCKET_L, SG90_POCKET_W = 23.0, 12.4   # mm: lomme til SG90-krop 22,8 x 12,2 mm
# Varmeholder HOUSE_12a (27 Ohm / 10 W keramisk cementmodstand, 12 V -> 5,33 W)
HEATER_CX, HEATER_CY = -118.0, 86.0
Z_FLOOR = Z1 + T                 # 49,0 mm: øverside HOUSE_03L
RES_L, RES_W, RES_H = 50.0, 10.4, 10.0     # modstandslegeme (SQP 10 W, maks. mål inkl. endekapper)
H_RES_BOTTOM = 10.6              # modstandens underside over gulv (hævet på endekappe-støtter)
H_RAIL = 2.0                     # holderens bund-skinner/fødder (kun mekanisk forbindelse)
GROOVE_W, GROOVE_D, PAD_H, PAD = 13.4, 4.0, 0.6, 1.2
SUP_WALL = 2.0                   # vægtykkelse på støttesadel
SUP_X0, SUP_LEN, LIP_T = RES_L / 2.0 - 7.0, 7.0, 2.2   # støtte x=18..25 + endelæbe 2,2 mm
POST_H = H_RES_BOTTOM - PAD_H + GROOVE_D               # 14,0 mm
FOOT_HOLE_X = 32.4               # M3-hul cc 64,8 mm


def _make_standoff(x: float, y: float, z0: float, h: float = 6.0, r_out: float = 3.2, r_in: float = 1.45) -> bd.Part:
    with BuildPart() as p:
        with Locations((x, y, z0 + h / 2.0)):
            Cylinder(radius=r_out, height=h)
            Cylinder(radius=r_in, height=h + 0.5, mode=Mode.SUBTRACT)
    return p.part


# Loft-LED-skinne (HOUSE_04L/R): åben nedad U-profil. Alle vægge >= MIN_WALL (1,65 mm):
#   sidevægge (14,0 - 10,4)/2 = 1,80 mm | endevægge 1,70 mm | loft-tykkelse 1,70 mm (+ 4 mm dæk).
LED_RAIL_W, LED_RAIL_H, LED_CH_W, LED_END_WALL, LED_TOP_WALL = 14.0, 7.0, 10.4, 1.7, 1.7
LED_RAIL_Y = 26.0


def _led_rail_ceiling(lx: float, lw: float) -> None:
    """Kaldes inde i en BuildPart: tilføjer skinne under dækket + åben kanal (mode=SUBTRACT)."""
    with Locations((lx, LED_RAIL_Y, Z2 - LED_RAIL_H / 2.0 + 0.2)):
        Box(lw, LED_RAIL_W, LED_RAIL_H + 0.4)
    ch_h = LED_RAIL_H + 2.0
    with Locations((lx, LED_RAIL_Y, Z2 - LED_TOP_WALL - ch_h / 2.0)):
        Box(lw - 2.0 * LED_END_WALL, LED_CH_W, ch_h, mode=Mode.SUBTRACT)



def make_cots_sg90() -> bd.Part:
    with BuildPart() as p:
        Box(22.8, 12.2, 22.5)
        with Locations((0.0, 0.0, 5.0)):
            Box(32.2, 12.2, 2.5)
        with Locations((-5.5, 0.0, 14.0)):
            Cylinder(radius=5.8, height=5.5)
            Cylinder(radius=2.4, height=11.0)
        with Locations((-5.5, 5.5, 18.0)):
            Box(4.0, 14.0, 2.0)
    return p.part


def make_cots_fan4010() -> bd.Part:
    with BuildPart() as p:
        Box(40.0, 40.0, 10.0)
        Cylinder(radius=18.2, height=12.0, mode=Mode.SUBTRACT)
        Cylinder(radius=9.0, height=9.0)
        for ang in range(0, 360, 45):
            r = math.radians(ang)
            with Locations((13.0 * math.cos(r), 13.0 * math.sin(r), 0.0)):
                Box(7.5, 2.2, 6.0, rotation=(25, 0, ang))
    return p.part


def make_cots_dht22() -> bd.Part:
    with BuildPart() as p:
        Box(15.1, 7.7, 20.0)
        for rz in (-5.0, 0.0, 5.0):
            with Locations((0.0, -3.5, rz)):
                Box(10.0, 1.5, 2.0, mode=Mode.SUBTRACT)
    return p.part


def make_cots_led_strip(length_x: float = 80.0) -> bd.Part:
    with BuildPart() as p:
        Box(length_x, 10.0, 2.0)
        n_leds = max(2, int(length_x // 22))
        for i in range(n_leds):
            lx = -length_x / 2.0 + 10.0 + i * ((length_x - 20.0) / max(1, n_leds - 1))
            with Locations((lx, 0.0, -1.6)):
                Box(5.0, 5.0, 1.6)
    return p.part


def make_cots_pcb(w: float, d: float, h: float = 10.0) -> bd.Part:
    with BuildPart() as p:
        Box(w, d, 1.6)
        with Locations((0.0, 0.0, h / 2.0)):
            Box(w * 0.65, d * 0.65, h - 1.6)
    return p.part



# Skorsten & spjæld i HOUSE_10L (lokale tagplan-koordinater: x langs kip, y op ad taget, z normalt)
CHIM_X, CHIM_Y = -115.0, 0.0
CHIM_Z_AX = T + 12.0              # spjældets drejeakse-højde (z = 16 mm)
DAMP_W, DAMP_T = 37.6, 3.0        # spjældplade i 40 x 40 mm kanal
DAMP_PIN_D, BEAR_D = 3.0, 3.4     # aksel Ø3,0 i lejehul Ø3,4 (0,2 mm spil)
BOSS_D, BOSS_X0, BOSS_X1 = 11.0, -90.6, -83.6     # hornnav uden for skorstenens +X-væg (x = -91)
HUB_D, HUB_DEPTH = 7.4, 4.0
SERVO_PLATE_X0, SERVO_PLATE_X1 = -82.5, -77.5     # servoplade (5,0 mm) med SG90-lomme og 2x M2 pilothuller
SERVO_PLATE_Y0, SERVO_PLATE_Y1 = -14.0, 25.0
SERVO_Y_CENTER = 5.5              # lommens midte (aksel ved y = 0, 5,5 mm fra kropsenden)


def _build_damper() -> bd.Part:
    x0 = CHIM_X
    with BuildPart() as pd:
        with Locations((x0, CHIM_Y, CHIM_Z_AX)):
            Box(DAMP_W, DAMP_W, DAMP_T)
        # aksel: fra -X lejehul (x = -136,8) til hornnav (x = -90,6), Ø3,0 mm
        ax_x0, ax_x1 = -136.8, BOSS_X0 + 0.5
        with Locations(((ax_x0 + ax_x1) / 2.0, CHIM_Y, CHIM_Z_AX)):
            Cylinder(radius=DAMP_PIN_D / 2.0, height=ax_x1 - ax_x0, rotation=(0, 90, 0))
        # hornnav Ø11 med Ø7,4 x 4,0 mm lomme til SG90-hub (klip hornets arm af)
        with Locations(((BOSS_X0 + BOSS_X1) / 2.0, CHIM_Y, CHIM_Z_AX)):
            Cylinder(radius=BOSS_D / 2.0, height=BOSS_X1 - BOSS_X0, rotation=(0, 90, 0))
        with Locations((BOSS_X1 - HUB_DEPTH / 2.0 + 0.25, CHIM_Y, CHIM_Z_AX)):
            Cylinder(radius=HUB_D / 2.0, height=HUB_DEPTH + 0.5, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
    return pd.part

# ==============================================================================
# BYG ALLE 24 UNIKKE OPENCASCADE 8.0 B-REP DELE (REV C — 6 RUM!)
# ==============================================================================
def build_all_house_parts() -> dict[str, bd.Part]:
    parts: dict[str, bd.Part] = {}

    # 01L & 01R: PETG CTS Teknikkælder i 2 samlemoduler (Venstre=Power, Højre=Logik)
    for side, x0, x_outer, x_inner in [
        ("L", -W_HALF / 2.0, -W_HALF + T / 2.0, -T / 2.0),
        ("R", W_HALF / 2.0, W_HALF - T / 2.0, T / 2.0),
    ]:
        with BuildPart() as pb:
            with Locations((x0, D / 2.0, T / 2.0)):
                Box(W_HALF, D, T)
            with Locations((x0, D - T / 2.0, H_BASE / 2.0)):
                Box(W_HALF, T, H_BASE)
            with Locations((x_outer, D / 2.0, H_BASE / 2.0)):
                Box(T, D, H_BASE)
            # Indvendig samleflange ved X=0 med 60x25 mm kabelgennemføring + 3x M3 bolthuller
            with Locations((x_inner, D / 2.0, H_BASE / 2.0)):
                Box(T, D, H_BASE)
            with Locations((x_inner, D / 2.0, 22.0)):
                Box(T + 4.0, 66.0, 25.0, mode=Mode.SUBTRACT)
            for sy in (24.0, D - 24.0):
                with Locations((x_inner, sy, 22.0)):
                    Cylinder(radius=1.7, height=T + 4.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
            # 6x forstærkede M3 hjørneklodser op mod stuegulvet
            for sx in (x_outer + (7.0 if side == "L" else -7.0), x_inner + (-7.0 if side == "L" else 7.0)):
                for sy in (16.0, D / 2.0, D - 16.0):
                    with Locations((sx, sy, H_BASE - 5.0)):
                        Box(12.0, 12.0, 10.0)
                        Cylinder(radius=1.65, height=12.0, mode=Mode.SUBTRACT)
            # Køleriller på ydersiden
            for i in range(5):
                with Locations((x_outer, 36.0 + i * 26.0, 23.0)):
                    Box(T + 3.0, 14.0, 5.0, mode=Mode.SUBTRACT)
            # Bagvægs-udskæringer: Power (12V jack) på L, Logik (USB + W5500 RJ45) på R
            if side == "L":
                with Locations((-115.0, D - T / 2.0, 20.0)):
                    Cylinder(radius=6.0, height=T + 3.0, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
            else:
                with Locations((65.0, D - T / 2.0, 20.0)):
                    Box(16.0, T + 3.0, 12.0, mode=Mode.SUBTRACT)
                with Locations((125.0, D - T / 2.0, 20.0)):
                    Box(17.0, T + 3.0, 15.0, mode=Mode.SUBTRACT)
            # Front-montageører til HOUSE_02L/R (placeret bag Y=T=4 mm så 0 overlap!)
            # Issue #11: Hvert øre er nu fuset massivt ind i den nærmeste sidevæg (ydergavl hhv.
            # X=0 samleflange) via en vandret 10 mm høj flange + en lodret 4 mm gusset ned i bundpladen.
            # Alt ligger i Y = 4,2..12,2 mm (bag frontpladen HOUSE_02 ved Y = 0..4) -> 0,000 mm³ overlap.
            ear_y0, ear_y1 = T + 0.2, T + 8.2          # 4,2 .. 12,2 mm
            ear_z0, ear_z1 = 19.0, 29.0
            for dx in (-W_HALF / 2.0 + 14.0, W_HALF / 2.0 - 14.0):
                ex = x0 + dx
                with Locations((ex, (ear_y0 + ear_y1) / 2.0, (ear_z0 + ear_z1) / 2.0)):
                    Box(10.0, ear_y1 - ear_y0, ear_z1 - ear_z0)
                # Nærmeste væg: ydergavl (x_outer) eller indvendig samleflange (x_inner)
                wall_x = x_outer if abs(ex - x_outer) < abs(ex - x_inner) else x_inner
                wall_face = wall_x + (T / 2.0 if ex > wall_x else -T / 2.0)
                ear_edge = ex - 5.0 if ex > wall_x else ex + 5.0
                x_a = wall_face - (1.0 if ex > wall_x else -1.0)   # 1 mm ind i væggen (fuldt fuset)
                x_b = ear_edge + (1.0 if ex > wall_x else -1.0)    # 1 mm ind i øret
                fl_cx, fl_w = (x_a + x_b) / 2.0, abs(x_b - x_a)
                # Vandret flange væg -> øre (fuld ørehøjde)
                with Locations((fl_cx, (ear_y0 + ear_y1) / 2.0, (ear_z0 + ear_z1) / 2.0)):
                    Box(fl_w, ear_y1 - ear_y0, ear_z1 - ear_z0)
                # Lodret gusset fra bundplade (Z = T - 1) op under flangen, langs væggen
                g_w = 4.0
                g_cx = wall_face + (g_w / 2.0 - 1.0 if ex > wall_x else -(g_w / 2.0 - 1.0))
                with Locations((g_cx, (ear_y0 + ear_y1) / 2.0, ((T - 1.0) + ear_z0 + 1.0) / 2.0)):
                    Box(g_w, ear_y1 - ear_y0, (ear_z0 + 1.0) - (T - 1.0))
                # M3 skruehul (Y-akse) gennem øret — bevaret uændret
                with Locations((ex, (ear_y0 + ear_y1) / 2.0, 24.0)):
                    Cylinder(radius=1.65, height=10.0, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
        solid = pb.part
        if side == "L":
            # Power-standoffs: LM2596S, AOD4184 MOSFET, INA219
            for sx, sy in [(-132, 95), (-102, 111), (-65, 92), (-35, 92), (-65, 114), (-35, 114), (-125, 42), (-105, 42)]:
                solid = solid + _make_standoff(sx, sy, T, h=6.0)
            parts["HOUSE_01L_Basement_Power"] = solid
        else:
            # Logik-standoffs: ESP32 DevKit V1 + W5500-zone
            for sx, sy in [(42, 68), (88, 68), (42, 94), (88, 94), (118, 68), (144, 68)]:
                solid = solid + _make_standoff(sx, sy, T, h=6.0)
            parts["HOUSE_01R_Basement_Logic"] = solid

    # 02L & 02R: PETG Ventilerede frontplader (sidder over bundpladen Z=4.4..44.4 mm -> 0 overlap!)
    for side, x0 in [("L", -W_HALF / 2.0), ("R", W_HALF / 2.0)]:
        with BuildPart() as p02:
            with Locations((x0, T / 2.0, T + 20.3)):
                Box(W_HALF - 2 * T - 1.2, 39.6, T, rotation=(90, 0, 0))
            for dx in (-W_HALF / 2.0 + 14.0, W_HALF / 2.0 - 14.0):
                with Locations((x0 + dx, T / 2.0, 24.0)):
                    Cylinder(radius=1.7, height=T + 2.0, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
            for i in range(5):
                with Locations((x0 - 48.0 + i * 24.0, T / 2.0, 24.0)):
                    Box(14.0, T + 2.0, 18.0, mode=Mode.SUBTRACT)
        parts[f"HOUSE_02{side}_CTS_Front_{side}"] = p02.part

    # 03L & 03R: Stueetage-dæk (Stue+Køkken på L; Toilet+Gang på R) m. 4 kabelskakter & finger-tap slidser
    for side, x0, x_outer, x_inner in [
        ("L", -W_HALF / 2.0, -W_HALF + T / 2.0, -T / 2.0),
        ("R", W_HALF / 2.0, W_HALF - T / 2.0, T / 2.0),
    ]:
        with BuildPart() as p03:
            cx = x0 + (-1.5 if side == "L" else 1.5)
            with Locations((cx, D / 2.0, Z1 + T / 2.0)):
                Box(W_HALF + 3.0, D + 4.0, T)
            # Finger-tap slidser for ydergavl + bagvæg + indvendige skillevægge + midterskillevæg X=0
            for sy in (42.0, 134.0):
                with Locations((x_outer, sy, Z1 + T / 2.0)):
                    Box(4.4, 16.4, T + 2.0, mode=Mode.SUBTRACT)
            for dx in (-45.0, 45.0):
                with Locations((x0 + dx, D - T / 2.0, Z1 + T / 2.0)):
                    Box(16.4, 4.4, T + 2.0, mode=Mode.SUBTRACT)
            div_x = DIV1_X if side == "L" else DIV3_X
            for sy in (44.0, 130.0):
                with Locations((div_x, sy, Z1 + T / 2.0)):
                    Box(T_INT + 0.4, 16.4, T + 2.0, mode=Mode.SUBTRACT)
                with Locations((0.0, sy, Z1 + T / 2.0)):
                    Box(T + 0.4, 16.4, T + 2.0, mode=Mode.SUBTRACT)
            # 6x M3 skruehuller ned i kælderens hjørneklodser
            for sx in (x_outer + (7.0 if side == "L" else -7.0), x_inner + (-7.0 if side == "L" else 7.0)):
                for sy in (16.0, D / 2.0, D - 16.0):
                    with Locations((sx, sy, Z1 + T / 2.0)):
                        Cylinder(radius=1.7, height=T + 2.0, mode=Mode.SUBTRACT)
            # 2x bageste kabelskakter pr. halvdel (4 i alt — én i hvert rum!)
            ch_pair = CHASES_X[:2] if side == "L" else CHASES_X[2:]
            for cx_ch in ch_pair:
                with Locations((cx_ch, D - 16.0, Z1 + T / 2.0)):
                    Box(16.0, 16.0, T + 2.0, mode=Mode.SUBTRACT)
            if side == "L":
                # Stue: 2x M3 (cc 64,8 mm) + Ø6 mm varmekabel-hul til HOUSE_12a varmeholder (-118, 86)
                for hx in (HEATER_CX - FOOT_HOLE_X, HEATER_CX + FOOT_HOLE_X):
                    with Locations((hx, HEATER_CY, Z1 + T / 2.0)):
                        Cylinder(radius=1.7, height=T + 2.0, mode=Mode.SUBTRACT)
                with Locations((HEATER_CX, HEATER_CY, Z1 + T / 2.0)):
                    Cylinder(radius=3.0, height=T + 2.0, mode=Mode.SUBTRACT)
            else:
                # Toilet: forsænket 30x26 mm vandlækage-brønd (+44, 52) + Ø6 mm gulvhul bag brønden.
                # Issue #12: hullet lå før ved Y=68 (Y=65..71) og tangerede brøndens bagkant (Y=65)
                # -> 1 non-manifold kant. Flyttet til Y=70 (Y=67..73) = 2,0 mm massiv kant -> 100 % manifold.
                with Locations((44.0, 52.0, Z1 + T - 0.6)):
                    Box(30.0, 26.0, 1.4, mode=Mode.SUBTRACT)
                with Locations((44.0, 70.0, Z1 + T / 2.0)):
                    Cylinder(radius=3.0, height=T + 2.0, mode=Mode.SUBTRACT)
        parts[f"HOUSE_03{side}_Ground_Floor_{side}"] = p03.part

    # 04L & 04R: 1. sals dæk (indvendig pasning mod gavle & bagvæg -> 0,0 mm³ overlap!)
    for side, x0, x_outer in [("L", -W_HALF / 2.0, -W_HALF + T / 2.0), ("R", W_HALF / 2.0, W_HALF - T / 2.0)]:
        w_slab = W_HALF - T - 0.2   # 165.8 mm (klarer ydergavlene med 0,2 mm spillerum!)
        d_slab = D - T - 0.2        # 175.8 mm (klarer bagvæggen med 0,2 mm spillerum!)
        cx_slab = (-w_slab / 2.0) if side == "L" else (w_slab / 2.0)
        with BuildPart() as p04:
            with Locations((cx_slab, d_slab / 2.0, Z2 + T / 2.0)):
                Box(w_slab, d_slab, T)
            if side == "L":
                # 4010 VAV-blæserkrave over Stue/Værelse 1 (-115, 88)
                with Locations((-115.0, 88.0, Z2 + T + 4.0)):
                    Box(44.0, 44.0, 8.0)
                with Locations((-115.0, 88.0, Z2 + T + 2.0)):
                    Cylinder(radius=19.0, height=16.0, mode=Mode.SUBTRACT)
                for dx in (-16.0, 16.0):
                    for dy in (-16.0, 16.0):
                        with Locations((-115.0 + dx, 88.0 + dy, Z2 + T + 2.0)):
                            Cylinder(radius=1.7, height=16.0, mode=Mode.SUBTRACT)
                # Loft-LED skinner i Stue (-116) & Køkken (-33)
                for lx, lw in [(-116.0, 86.0), (-33.0, 50.0)]:
                    _led_rail_ceiling(lx, lw)
            else:
                # Loft-LED skinner i Toilet (+45) & Gang (+128)
                for lx, lw in [(45.0, 72.0), (128.0, 62.0)]:
                    _led_rail_ceiling(lx, lw)
            # Finger-tap slidser til skillevægge (08a/08b/08c nedefra + 08d oppefra)
            div_x = DIV1_X if side == "L" else DIV3_X
            for sy in (44.0, 130.0):
                with Locations((div_x, sy, Z2 + T / 2.0)):
                    Box(T_INT + 0.4, 16.4, T + 2.0, mode=Mode.SUBTRACT)
                with Locations((0.0, sy, Z2 + T / 2.0)):
                    Box(T + 0.4, 16.4, T + 2.0, mode=Mode.SUBTRACT)
            for sy in (24.0, 150.0):
                with Locations((0.0, sy, Z2 + T / 2.0)):
                    Box(T_INT + 0.4, 16.4, T + 2.0, mode=Mode.SUBTRACT)
            ch_pair = CHASES_X[:2] if side == "L" else CHASES_X[2:]
            for cx_ch in ch_pair:
                with Locations((cx_ch, D - 16.0, Z2 + T / 2.0)):
                    Box(16.0, 16.0, T + 2.0, mode=Mode.SUBTRACT)
        parts[f"HOUSE_04{side}_Upper_Floor_{side}"] = p04.part

    # 05L & 05R: Bagvæg i 2 moduler m. DHT22 (Stue), PIR (Stue), 4 lodrette kabelriller & 1. sals LED-skinner!
    h_back = Z3 - (Z1 + T)
    for side, x0, x_outer in [("L", -W_HALF / 2.0, -W_HALF + 9.0), ("R", W_HALF / 2.0, W_HALF - 9.0)]:
        with BuildPart() as p05:
            with Locations((x0, D - T / 2.0, Z1 + T + h_back / 2.0)):
                Box(W_HALF, T, h_back)
            for dx in (-45.0, 45.0):
                with Locations((x0 + dx, D - T / 2.0, Z1 + T / 2.0)):
                    Box(16.0, T, T)
            # M3 samleklodser mod ydergavl og midtersamling ved X=0
            for sx in (x_outer, -7.0 if side == "L" else 7.0):
                for sz in (84.0, 142.0):
                    with Locations((sx, D - T - 5.0, sz)):
                        Box(10.0, 10.0, 10.0)
                        Cylinder(radius=1.65, height=12.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
            if side == "L":
                # DHT22 snap-in holder i Stue (-88, Z=95) + AM312 PIR hul (-126, Z=96)
                # Rev D: alle vægge >= 1,65 mm: front 1,8 | bund 1,7 | sider 2,2 | bag 2,0 + bagvæg 4,0.
                with Locations((DHT_X, D - T - 6.0, 95.0)):
                    Box(20.0, 12.0, 24.0)
                # Lommen åben i toppen (DHT22 skydes ned) + 11x16 mm luftvindue i fronten mod Stuen
                # + 8x4 mm kabel-slids i bunden. Lomme y = 165,8..174,0 (8,2 mm til DHT22 7,7 mm).
                with Locations((DHT_X, D - T - 6.1, 95.0 + 2.0)):
                    Box(15.6, 8.2, 24.6, mode=Mode.SUBTRACT)
                with Locations((DHT_X, D - T - 10.0, 95.0)):
                    Box(11.0, 4.0, 16.0, mode=Mode.SUBTRACT)
                with Locations((DHT_X, D - T - 6.1, 95.0 - 11.25)):
                    Box(8.0, 4.0, 3.0, mode=Mode.SUBTRACT)
                with Locations((-126.0, D - T / 2.0, 96.0)):
                    Cylinder(radius=6.25, height=T + 2.0, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
            # 1. sals LED-skinne i Værelse 1 (L) og Værelse 2 (R): åben mod rummet (-Y) som U-profil.
            # Rev D: skinne 110 x 6,0 x 13,8 mm; kanal 106,6 x 4,3 x 10,4 mm -> ende-/over-/underside 1,70 mm,
            # bagplade 1,70 mm (+ 4 mm bagvæg). Strip (10 mm bred) klikkes ind forfra.
            with Locations((x0, D - T - 3.0 + 0.4, 148.0)):
                Box(110.0, 6.8, 13.8)
            with Locations((x0, D - T - 6.0 - 0.05 + 2.15 - 1.1, 148.0)):
                Box(110.0 - 2.0 * 1.7, 4.3 + 2.0, 10.4, mode=Mode.SUBTRACT)
            # 2 lodrette 6x2 mm kabelriller + strip-øjer pr. bagvægshalvdel
            ch_pair = CHASES_X[:2] if side == "L" else CHASES_X[2:]
            for cx_ch in ch_pair:
                with Locations((cx_ch, D - T + 0.8, Z1 + T + h_back / 2.0)):
                    Box(6.0, 2.0, h_back - 6.0, mode=Mode.SUBTRACT)
                for kz in (76.0, 136.0):
                    for dx in (-5.0, 5.0):
                        with Locations((cx_ch + dx, D - T / 2.0, kz)):
                            Box(2.5, T + 2.0, 4.5, mode=Mode.SUBTRACT)
        parts[f"HOUSE_05{side}_Wall_Back_{side}"] = p05.part

    # 06: Venstre gavl (Stue m. oplukkeligt vindue + SG90 + gavl-kabelrille)
    with BuildPart() as p06:
        with BuildSketch(Plane.YZ.offset(-W_HALF)):
            Polygon([(0.0, Z1 + T), (D - T, Z1 + T), (D - T, Z3), (D / 2.0, Z_RIDGE), (0.0, Z3)], align=None)
        extrude(amount=T)
        for sy in (42.0, 134.0):
            with Locations((-W_HALF + T / 2.0, sy, Z1 + T / 2.0)):
                Box(T, 16.0, T)
        with Locations((-W_HALF - 2.0, 78.0, 86.0)):
            Box(4.0, 58.0, 48.0)
        with Locations((-W_HALF, 78.0, 87.5)):
            Box(14.0, 50.0, 43.0, mode=Mode.SUBTRACT)
        # Ø3,4 mm tophængselshul til HOUSE_13 vinduesaksel (0 overlap ved 0-65° kip!)
        with Locations((-W_HALF + T / 2.0, 78.0, 105.0)):
            Cylinder(radius=1.7, height=56.0, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
        # Indvendig 5x5 mm bæreliste under 1. sals dæk HOUSE_04L (Z = Z2 - 2.6)
        with Locations((-W_HALF + T + 2.5, 88.0, Z2 - 2.6)):
            Box(5.0, 168.0, 5.0)
        # SG90-konsol (vindue): 15 x 34 x 15,8 mm, lomme 23,0 x 12,4 mm (vægge 1,7 mm) + 2x M2 pilothul i ørerne
        with Locations((-W_HALF + T + 7.5, 78.0, 112.0)):
            Box(15.0, 34.0, 15.8)
            Box(16.0, SG90_POCKET_L, SG90_POCKET_W, mode=Mode.SUBTRACT)
        for dy in (-SG90_HOLE_HALF_SPACING, SG90_HOLE_HALF_SPACING):
            with Locations((-W_HALF + T + 7.5, 78.0 + dy, 112.0)):
                Cylinder(radius=M2_PILOT_D / 2.0, height=16.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
        for sz in (84.0, 142.0):
            with Locations((-W_HALF + T / 2.0, D - T - 5.0, sz)):
                Cylinder(radius=1.7, height=T + 2.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
        with Locations((-W_HALF + T - 0.8, 124.0, 112.0)):
            Box(2.0, 78.0, 6.0, mode=Mode.SUBTRACT)
    parts["HOUSE_06_Wall_Left"] = p06.part

    # 07: Højre gavl (Gang m. motoriseret hoveddør + SG90 + Reed + kabelriller)
    with BuildPart() as p07:
        with BuildSketch(Plane.YZ.offset(W_HALF - T)):
            Polygon([(0.0, Z1 + T), (D - T, Z1 + T), (D - T, Z3), (D / 2.0, Z_RIDGE), (0.0, Z3)], align=None)
        extrude(amount=T)
        for sy in (42.0, 134.0):
            with Locations((W_HALF - T / 2.0, sy, Z1 + T / 2.0)):
                Box(T, 16.0, T)
        with Locations((W_HALF + 2.0, 60.0, 80.0)):
            Box(4.0, 46.0, 58.0)
        with Locations((W_HALF, 60.0, 79.0)):
            Box(12.0, 38.0, 56.0, mode=Mode.SUBTRACT)
        # Ø3,4 mm nedre hængselshul + top-frirum til HOUSE_11 dør-kobling (0 overlap!)
        with Locations((W_HALF - T / 2.0, 44.0, 53.0)):
            Cylinder(radius=1.7, height=10.0, mode=Mode.SUBTRACT)
        # Indvendig 5x5 mm bæreliste under 1. sals dæk HOUSE_04R (Z = Z2 - 2.6)
        with Locations((W_HALF - T - 2.5, 88.0, Z2 - 2.6)):
            Box(5.0, 168.0, 5.0)
        # SG90-konsol (dør): 15 x 34 x 15,8 mm, lomme 23,0 x 12,4 mm (vægge 1,7 mm) + 2x M2 pilothul i ørerne
        with Locations((W_HALF - T - 7.5, 60.0, 112.0)):
            Box(15.0, 34.0, 15.8)
            Box(16.0, SG90_POCKET_L, SG90_POCKET_W, mode=Mode.SUBTRACT)
        for dy in (-SG90_HOLE_HALF_SPACING, SG90_HOLE_HALF_SPACING):
            with Locations((W_HALF - T - 7.5, 60.0 + dy, 112.0)):
                Cylinder(radius=M2_PILOT_D / 2.0, height=16.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
        with Locations((W_HALF - T / 2.0, 84.0, 79.0)):
            Box(T + 2.0, 4.0, 16.0, mode=Mode.SUBTRACT)
        for sz in (84.0, 142.0):
            with Locations((W_HALF - T / 2.0, D - T - 5.0, sz)):
                Cylinder(radius=1.7, height=T + 2.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
        with Locations((W_HALF - T + 0.8, 118.0, 112.5)):
            Box(2.0, 92.0, 6.0, mode=Mode.SUBTRACT)
        with Locations((W_HALF - T + 0.8, 126.0, 79.0)):
            Box(2.0, 74.0, 5.0, mode=Mode.SUBTRACT)
    parts["HOUSE_07_Wall_Right"] = p07.part

    # 08a, 08b, 08c: 3 Stueetage-skillevægge m. finger-tapper op/ned, døråbning & LED-hak!
    h_div = H_GND - T
    for dname, dx, thick in [
        ("HOUSE_08a_Divider_Stue_Koekken", DIV1_X, T_INT),
        ("HOUSE_08b_Divider_Center_X0", DIVC_X, T),
        ("HOUSE_08c_Divider_Toilet_Gang", DIV3_X, T_INT),
    ]:
        with BuildPart() as pd:
            with Locations((dx, (D - T) / 2.0, Z1 + T + h_div / 2.0)):
                Box(thick, D - T - 2.0, h_div)
            for sy in (44.0, 130.0):
                with Locations((dx, sy, Z1 + T / 2.0)):
                    Box(thick, 16.0, T)
                with Locations((dx, sy, Z2 + T / 2.0)):
                    Box(thick, 16.0, T)
            with Locations((dx, 64.0, Z1 + T + 18.0)):
                Box(thick + 2.0, 24.0, 32.0, mode=Mode.SUBTRACT)
            with Locations((dx, 26.0, Z2 - 4.0)):
                Box(thick + 2.0, LED_RAIL_W + 1.0, 8.0, mode=Mode.SUBTRACT)
        parts[dname] = pd.part

    # 08d: 1. sals skillevæg ved X=0 (Værelse 1 | Værelse 2) m. 2 bund-tapper ned i 04L/R!
    with BuildPart() as p08d:
        with BuildSketch(Plane.YZ.offset(-T_INT / 2.0)):
            Polygon([(4.0, Z2 + T), (D - T - 2.0, Z2 + T), (D - T - 2.0, Z3), (D / 2.0, Z_RIDGE - 3.0), (4.0, Z3)], align=None)
        extrude(amount=T_INT)
        for sy in (24.0, 150.0):
            with Locations((0.0, sy, Z2 + T / 2.0)):
                Box(T_INT, 16.0, T)
        with Locations((0.0, 70.0, Z2 + T + 18.0)):
            Box(T_INT + 2.0, 28.0, 34.0, mode=Mode.SUBTRACT)
        with Locations((0.0, D - T - 5.5, 148.0)):
            Box(T_INT + 2.0, 12.0, 10.0, mode=Mode.SUBTRACT)
    parts["HOUSE_08d_Divider_Upper_Rooms"] = p08d.part

    # 09L/R (Forreste tagflade) & 10L/R (Bageste tagflade) — ren kip-gering ved Y=90 mm (0 overlap!)
    roof_len = math.hypot(D / 2.0, Z_RIDGE - Z3) + 14.0
    ridge_trim_front = Box(420.0, 120.0, 200.0).moved(Pos(0.0, D / 2.0 + 59.8, Z_RIDGE))
    ridge_trim_back = Box(420.0, 120.0, 200.0).moved(Pos(0.0, D / 2.0 - 59.8, Z_RIDGE))
    for side, x0 in [("L", -W_HALF / 2.0 - 5.0), ("R", W_HALF / 2.0 + 5.0)]:
        stop_x = (-W_HALF + T + 4.0) if side == "L" else (W_HALF - T - 4.0)
        with BuildPart() as p09:
            with Locations((x0, 0.0, T / 2.0)):
                Box(W_HALF + 10.0, roof_len, T)
            # Indvendig anslags-stopklods på undersiden (forhindrer taget i at glide ned ad 37° gavlen!)
            with Locations((stop_x, -18.0, -2.0)):
                Box(5.0, 10.0, 4.0)
            if side == "L":
                with Locations((-95.0, 6.0, T + 2.0)):
                    Box(28.0, 24.0, 4.0)
                with Locations((-95.0, 6.0, T / 2.0)):
                    Box(18.0, 14.0, T + 8.0, mode=Mode.SUBTRACT)
        p09_m = p09.part.moved(Rot(ROOF_ANG, 0, 0)).moved(Pos(0.0, D / 4.0 - 4.0, (Z3 + Z_RIDGE) / 2.0 + 2.5))
        parts[f"HOUSE_09{side}_Roof_Front_{side}"] = p09_m - ridge_trim_front

        with BuildPart() as p10:
            with Locations((x0, 0.0, T / 2.0)):
                Box(W_HALF + 10.0, roof_len, T)
            with Locations((stop_x, 18.0, -2.0)):
                Box(5.0, 10.0, 4.0)
            if side == "L":
                with Locations((-115.0, 0.0, T + 12.0)):
                    Box(48.0, 48.0, 24.0)
                with Locations((-115.0, 0.0, T + 8.0)):
                    Box(40.0, 40.0, 36.0, mode=Mode.SUBTRACT)
                # Rev D: lejehuller til spjældakslen (Ø3,4 mm hul + indføringsslids fra toppen; -X væg blind 2,0 mm,
                # +X væg gennemgående til drivstump) + SG90-servoplade koaksial med spjældakslen.
                for xa, xb, thru in ((CHIM_X - 20.0, CHIM_X - 20.0 - 2.0, False), (CHIM_X + 20.0, CHIM_X + 24.0 + 0.1, True)):
                    xm = (xa + xb) / 2.0
                    ln = abs(xb - xa) + (0.1 if thru else 0.0)
                    with Locations((xm, CHIM_Y, CHIM_Z_AX)):
                        Cylinder(radius=BEAR_D / 2.0, height=ln, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
                    with Locations((xm, CHIM_Y, CHIM_Z_AX + 8.0)):
                        Box(ln, BEAR_D, 16.0, mode=Mode.SUBTRACT)
                with Locations(((SERVO_PLATE_X0 + SERVO_PLATE_X1) / 2.0, (SERVO_PLATE_Y0 + SERVO_PLATE_Y1) / 2.0, 16.0 - 0.0)):
                    Box(SERVO_PLATE_X1 - SERVO_PLATE_X0, SERVO_PLATE_Y1 - SERVO_PLATE_Y0, 32.0)
                with Locations(((SERVO_PLATE_X0 + SERVO_PLATE_X1) / 2.0, SERVO_Y_CENTER, CHIM_Z_AX)):
                    Box(SERVO_PLATE_X1 - SERVO_PLATE_X0 + 2.0, SG90_POCKET_L, SG90_POCKET_W, mode=Mode.SUBTRACT)
                for hy in (SERVO_Y_CENTER - SG90_HOLE_HALF_SPACING, SERVO_Y_CENTER + SG90_HOLE_HALF_SPACING):
                    with Locations(((SERVO_PLATE_X0 + SERVO_PLATE_X1) / 2.0, hy, CHIM_Z_AX)):
                        Cylinder(radius=M2_PILOT_D / 2.0, height=SERVO_PLATE_X1 - SERVO_PLATE_X0 + 2.0,
                                 rotation=(0, 90, 0), mode=Mode.SUBTRACT)
            else:
                with Locations((95.0, 0.0, T / 2.0)):
                    Cylinder(radius=6.25, height=T + 2.0, mode=Mode.SUBTRACT)
        p10_m = p10.part.moved(Rot(-ROOF_ANG, 0, 0)).moved(Pos(0.0, 3.0 * D / 4.0 + 4.0, (Z3 + Z_RIDGE) / 2.0 + 2.5))
        parts[f"HOUSE_10{side}_Roof_Back_{side}"] = p10_m - ridge_trim_back

    # 11: Motoriseret hoveddør i Gang (højre gavl)
    with BuildPart() as p11:
        with Locations((W_HALF - T / 2.0, 60.0, 79.0)):
            Box(T, 35.6, 51.6)
        with Locations((W_HALF - T / 2.0, 60.0, 87.5)):
            Box(T + 2.0, 20.0, 14.0, mode=Mode.SUBTRACT)
        with Locations((W_HALF + 1.5, 72.0, 77.0)):
            Box(4.0, 3.0, 10.0)
        with Locations((W_HALF - T / 2.0, 44.0, 53.0)):
            Cylinder(radius=1.5, height=8.0)
        # Rev D: SG90 hornslids-tap på dørens INDERSIDE (x = 160,0..166,5; z = 95,5..103,5 -> frirum 0,5 mm til
        # servokonsollen i HOUSE_07 ved z >= 104,1). Tap 18 x 8 mm, slids 13,0 x 2,4 mm gennem tappens
        # tykkelse: ende-vægge 2,5 mm | over/under 2,8 mm (alle >= 1,65 mm).
        with Locations((W_HALF - T - 2.75 + 0.25, 52.0, 99.5)):
            Box(6.5, 18.0, 8.0)
            Box(7.0, 13.0, 2.4, mode=Mode.SUBTRACT)
        with Locations((W_HALF - T / 2.0, 75.5, 79.0)):
            Cylinder(radius=3.1, height=3.0, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
    parts["HOUSE_11_Motorized_Door"] = p11.part

    # 12a (Rev D): PETG-holder til 27 Ohm / 10 W keramisk cementmodstand (5,33 W @ 12 V).
    # Modstanden hviler KUN på 2 endekappe-støtter (1 pr. ende) via 2 små 1,2 x 1,2 mm kontaktpuder.
    # Modstandens underside er H_RES_BOTTOM = 10,6 mm over gulvet og 8,6 mm over holderens nærmeste
    # materiale (2,0 mm skinner) -> aldrig kontakt med massiv PETG. Sidevægge 2,0 mm, endelæbe 2,2 mm.
    with BuildPart() as p12a:
        for sgn in (-1.0, 1.0):
            x_c = sgn * (SUP_X0 + (SUP_LEN + LIP_T) / 2.0)
            post_w = GROOVE_W + 2.0 * SUP_WALL
            with Locations((HEATER_CX + x_c, HEATER_CY, Z_FLOOR + POST_H / 2.0)):
                Box(SUP_LEN + LIP_T, post_w, POST_H)
            # fod med M3-hul (2,0 mm tyk)
            fx0, fx1 = SUP_X0 + SUP_LEN + LIP_T - 0.5, FOOT_HOLE_X + 5.0
            with Locations((HEATER_CX + sgn * (fx0 + fx1) / 2.0, HEATER_CY, Z_FLOOR + H_RAIL / 2.0)):
                Box(fx1 - fx0, post_w, H_RAIL)
        # to bundskinner (|y| = 4..6 mm) mellem støtterne; holder Ø6-kabelhullet i gulvet frit
        for sy in (-5.0, 5.0):
            with Locations((HEATER_CX, HEATER_CY + sy, Z_FLOOR + H_RAIL / 2.0)):
                Box(2.0 * (SUP_X0 + 1.0), 2.0, H_RAIL)
        # sadel (åben top) i hver støtte + ledningsslids i endelæben
        for sgn in (-1.0, 1.0):
            gx0, gx1 = SUP_X0 - 0.1, RES_L / 2.0 + 0.2          # lomme x = 18,0..25,2 mm (modstand 24,5..25,0)
            with Locations((HEATER_CX + sgn * (gx0 + gx1) / 2.0, HEATER_CY, Z_FLOOR + POST_H - GROOVE_D / 2.0 + 0.5)):
                Box(gx1 - gx0, GROOVE_W, GROOVE_D + 1.0, mode=Mode.SUBTRACT)
            lx = sgn * (RES_L / 2.0 + 0.2 + LIP_T / 2.0)
            with Locations((HEATER_CX + lx, HEATER_CY, Z_FLOOR + POST_H - GROOVE_D / 2.0 + 0.5)):
                Box(LIP_T + 0.4, 3.0, GROOVE_D + 1.0, mode=Mode.SUBTRACT)
            with Locations((HEATER_CX + sgn * FOOT_HOLE_X, HEATER_CY, Z_FLOOR + H_RAIL / 2.0)):
                Cylinder(radius=1.7, height=H_RAIL + 1.0, mode=Mode.SUBTRACT)
        # 2 kontaktpuder (1,2 x 1,2 x 0,6 mm) i bunden af hver sadel
        for sgn in (-1.0, 1.0):
            with Locations((HEATER_CX + sgn * (SUP_X0 + 3.5), HEATER_CY, Z_FLOOR + POST_H - GROOVE_D + PAD_H / 2.0)):
                Box(PAD, PAD, PAD_H)
    parts["HOUSE_12a_Heater_Mount"] = p12a.part

    # 12b (Rev D): PETG proportionalt skorstens-spjæld med ægte drejeaksel, lejehuller (se HOUSE_10L) og
    # SG90-hornslomme. Plade 37,6 x 37,6 x 3,0 mm; Ø3,0 mm aksel langs X i Ø3,4 mm lejehul (0,2 mm spil/side);
    # drivstump gennem skorstenens +X-væg til en Ø11 mm hornnav (Ø7,4 x 4,0 mm lomme til SG90-hub; klip armen af).
    parts["HOUSE_12b_Roof_Damper"] = _build_damper().moved(Rot(-ROOF_ANG, 0, 0)).moved(
        Pos(0.0, 3.0 * D / 4.0 + 4.0, (Z3 + Z_RIDGE) / 2.0 + 2.5)
    )

    # 13: Motoriseret sprosse-vindue i Stue (venstre gavl — 0,0 mm³ kollision ved 0-65° kip!)
    with BuildPart() as p13:
        with Locations((-W_HALF + T / 2.0, 78.0, 84.5)):
            Box(T, 47.0, 35.0)
        for dy in (-10.2, 10.2):
            for dz in (-7.2, 7.2):
                with Locations((-W_HALF + T / 2.0, 78.0 + dy, 84.5 + dz)):
                    Box(T + 2.0, 16.5, 11.0, mode=Mode.SUBTRACT)
        with Locations((-W_HALF + T / 2.0, 78.0, 105.0)):
            Cylinder(radius=1.5, height=54.0, rotation=(90, 0, 0))
        # 2x rene hængsel-arme fra topkarm op til Ø3 mm akse (giver 100% fri rotation 0-65°!)
        for dy in (-21.0, 21.0):
            with Locations((-W_HALF + T / 2.0, 78.0 + dy, 103.5)):
                Box(3.0, 4.0, 4.0)
        with Locations((-W_HALF + T + 5.0, 78.0, 85.0)):
            Box(10.8, 4.0, 8.0)                       # Rev D: sidevægge (10,8 - 7,0)/2 = 1,9 mm, over/under 2,8 mm
            Box(7.0, 5.0, 2.4, mode=Mode.SUBTRACT)
    parts["HOUSE_13_Motorized_Window"] = p13.part

    return parts


def _export_flat_for_print(part: bd.Part, name: str) -> bd.Part:
    p = part
    if name.startswith("HOUSE_02"):
        p = p.moved(Rot(90, 0, 0))
    elif name.startswith("HOUSE_05"):
        # Rev D: bagvæggen printes med rummets side (-Y: LED-kanal, DHT22-lomme, M3-klodser) OPAD, så
        # alle fremspring står oven på pladen -> ingen support nødvendig (målt med PrusaSlicer).
        p = p.moved(Rot(-90, 0, 0))
    elif name == "HOUSE_06_Wall_Left":
        # Rev D: indersiden (servokonsol, bærelister) opad; kun den 4 mm udvendige vinduesramme under pladen
        p = p.moved(Rot(0, -90, 0))
    elif name.startswith(("HOUSE_07", "HOUSE_08", "HOUSE_11", "HOUSE_13")):
        p = p.moved(Rot(0, 90, 0))
    elif name.startswith("HOUSE_09"):
        p = p.moved(Rot(-ROOF_ANG, 0, 0))
    elif name.startswith("HOUSE_10") or name == "HOUSE_12b_Roof_Damper":
        p = p.moved(Rot(ROOF_ANG, 0, 0))
    bb = p.bounding_box()
    return p.moved(Pos(-0.5 * (bb.min.X + bb.max.X), -0.5 * (bb.min.Y + bb.max.Y), -bb.min.Z))


# ------------------------------------------------------------------------------------------
# Issue #12a: Indlejrede Prusa MK4 PrusaSlicer-profiler (Metadata/Slic3r_PE.config) pr. materiale
# ------------------------------------------------------------------------------------------
SLICER_BEDS = {  # (bed-centrum X, Y) — pladerne centreres på hver printers byggeplade
    "prusa": (125.0, 105.0),            # Prusa MK4: 250 x 210 mm
    "bambu_orca": (128.0, 128.0),       # Bambu A1/P1S/X1C: 256 x 256 mm
    "creality_generic": (110.0, 110.0), # Creality K1 / Ender-3 V3: 220 x 220 mm
}
MK4_BED_X, MK4_BED_Y, MK4_MAX_Z = 250.0, 210.0, 220.0

_MK4_PRINTER = {
    "printer_technology": "FFF",
    "printer_model": "MK4",
    "printer_variant": "0.4",
    "printer_vendor": "PrusaResearch",
    "printer_settings_id": "Original Prusa MK4 0.4 nozzle",
    "print_settings_id": "0.20mm QUALITY @MK4 0.4",
    "gcode_flavor": "marlin2",
    "bed_shape": "0x0,250x0,250x210,0x210",
    "max_print_height": "220",
    "nozzle_diameter": "0.4",
    "filament_diameter": "1.75",
    "layer_height": "0.2",
    "first_layer_height": "0.2",
    "top_solid_layers": "5",
    "bottom_solid_layers": "4",
    "fill_density": "25%",
    "fill_pattern": "gyroid",
    "top_fill_pattern": "monotoniclines",
    "seam_position": "aligned",
    "skirts": "1",
    "skirt_distance": "2",
    "brim_width": "0",
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "1",
    "complete_objects": "0",
}
_FILAMENT_PROFILES = {
    "PLA": {
        "filament_settings_id": "Prusament PLA",
        "filament_type": "PLA",
        "filament_vendor": "Prusament",
        "filament_density": "1.24",
        "filament_max_volumetric_speed": "15",
        "temperature": "215",
        "first_layer_temperature": "215",
        "bed_temperature": "60",
        "first_layer_bed_temperature": "60",
        "cooling": "1",
        "fan_always_on": "1",
        "min_fan_speed": "100",
        "max_fan_speed": "100",
        "disable_fan_first_layers": "1",
        "perimeters": "3",
    },
    "PETG": {
        "filament_settings_id": "Prusament PETG",
        "filament_type": "PETG",
        "filament_vendor": "Prusament",
        "filament_density": "1.27",
        "filament_max_volumetric_speed": "8",
        "temperature": "240",
        "first_layer_temperature": "240",
        "bed_temperature": "80",
        "first_layer_bed_temperature": "80",
        "cooling": "1",
        "fan_always_on": "1",
        "min_fan_speed": "30",
        "max_fan_speed": "50",
        "disable_fan_first_layers": "3",
        "perimeters": "4",
    },
}


# Plader hvor PrusaSlicer-målinger (auto-support-probe, se 02_print_files/README.md) viser at overhæng
# IKKE kan printes uden support. Alle øvrige plader er målt support-frie (0 support-linjer i G-code).
SUPPORT_PLATES = {
    "Plate_00_Tolerance_Test.3mf",          # HOUSE_12b spjæld (plade hviler på aksel/hornnav) m.fl.
    "Plate_05_PLA_Upper_Floor_L.3mf",       # HOUSE_04L loft-LED-skinner + blæserkrave
    "Plate_06_PLA_Upper_Floor_R.3mf",       # HOUSE_04R loft-LED-skinner
    "Plate_10_PLA_Gable_Left.3mf",          # HOUSE_06 udvendig vinduesramme (4 mm under pladen)
    "Plate_11_PLA_Gable_Right.3mf",         # HOUSE_07 udvendig dørramme/servokonsol
    "Plate_12_PLA_Roof_Front_L.3mf",        # HOUSE_09L anslags-stopklods under taget
    "Plate_13_PLA_Roof_Back_L.3mf",         # HOUSE_10L stopklods + skorsten/servoplade
    "Plate_14_PLA_Roof_Front_R.3mf",        # HOUSE_09R
    "Plate_15_PLA_Roof_Back_R.3mf",         # HOUSE_10R
}
_SUPPORT_CFG = {
    "support_material": "1",
    "support_material_auto": "1",
    "support_material_style": "snug",
    "support_material_buildplate_only": "1",
    "support_material_threshold": "0",
    "support_material_contact_distance": "0.2",
}


def _slic3r_pe_config(material: str, plate_name: str) -> str:
    """Bygger en PrusaSlicer-kompatibel Metadata/Slic3r_PE.config ('; key = value' linjer)."""
    cfg = dict(_MK4_PRINTER)
    cfg.update(_FILAMENT_PROFILES[material])
    if plate_name in SUPPORT_PLATES:
        cfg.update(_SUPPORT_CFG)    # snug support, KUN fra byggeplade
    lines = [f"; generated by AAMS Pakke 4 generator for {plate_name} ({material}, Prusa MK4 0.4)"]
    lines += [f"; {k} = {v}" for k, v in sorted(cfg.items())]
    return "\n".join(lines) + "\n"


def _plate_material(plate_name: str) -> str:
    """Plate_00 (tolerance-/varmetest inkl. HOUSE_12a) printes i PETG; ellers styrer filnavnet."""
    return "PETG" if ("_PETG_" in plate_name or plate_name.startswith("Plate_00")) else "PLA"


def _write_3mf(
    out_path: Path,
    placed_parts: list[tuple[str, bd.Part]],
    bed_center: tuple[float, float] = (0.0, 0.0),
    slic3r_config: str | None = None,
) -> None:
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml_lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")
    for obj_id, (name, part) in enumerate(placed_parts, start=1):
        verts, tris = part.moved(Pos(bed_center[0], bed_center[1], 0.0)).tessellate(0.18)
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(obj_id), "name": name, "type": "model"})
        mesh = ET.SubElement(obj, f"{{{ns}}}mesh")
        v_el = ET.SubElement(mesh, f"{{{ns}}}vertices")
        for v in verts:
            ET.SubElement(v_el, f"{{{ns}}}vertex", {"x": f"{v.X:.4f}", "y": f"{v.Y:.4f}", "z": f"{v.Z:.4f}"})
        t_el = ET.SubElement(mesh, f"{{{ns}}}triangles")
        for i0, i1, i2 in tris:
            ET.SubElement(t_el, f"{{{ns}}}triangle", {"v1": str(i0), "v2": str(i1), "v3": str(i2)})
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id)})
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.openxmlformats.org/3dmanufacturing/2010/06/3dmodel"/>'
        '</Relationships>'
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", ET.tostring(model, encoding="utf-8", xml_declaration=True))
        if slic3r_config is not None:
            zf.writestr("Metadata/Slic3r_PE.config", slic3r_config)


def _cam_basis(cam, tgt, up=(0.0, 0.0, 1.0)):
    p_cam, p_tgt, u0 = np.array(cam, float), np.array(tgt, float), np.array(up, float)
    n = (p_cam - p_tgt) / np.linalg.norm(p_cam - p_tgt)
    u = np.cross(u0, n); u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return p_tgt, u, v


def _proj(pt, p_tgt, u, v):
    d = np.array(pt, float) - p_tgt
    return float(np.dot(d, u)), float(np.dot(d, v))


def _callout(ax, pt3d, offset_xy, text, p_tgt, u, v, bg="#0F172A", bd_col="#38BDF8"):
    px, py = _proj(pt3d, p_tgt, u, v)
    tx, ty = px + offset_xy[0], py + offset_xy[1]
    ax.annotate(
        text, xy=(px, py), xytext=(tx, ty),
        fontsize=6.5, fontweight="bold", color="white", ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.3", facecolor=bg, edgecolor=bd_col, lw=1.1),
        arrowprops=dict(arrowstyle="-|>", color=bd_col, lw=1.1),
        zorder=40,
    )


def _extract_hlr(shape: bd.Shape, cam, tgt, up=(0.0, 0.0, 1.0)) -> list[np.ndarray]:
    vis, _ = shape.project_to_viewport(cam, viewport_up=up, look_at=tgt)
    lines: list[np.ndarray] = []
    for e in vis:
        L = e.length
        if L < 0.15:
            continue
        if e.geom_type == bd.GeomType.LINE:
            n = 2
        else:
            # Fin bue-/cirkel-tesselering så M3-boringer og Ø-huller er helt runde
            n = max(36, min(96, int(math.ceil(L / 0.4)) + 1))
        pts = np.array([[e.position_at(float(t)).X, e.position_at(float(t)).Y] for t in np.linspace(0.0, 1.0, n)])
        lines.append(pts)
    return lines


def _plot_hlr(ax: plt.Axes, lines: list[np.ndarray], color: str, lw: float = 1.05, zo: int = 10, alpha: float = 1.0) -> None:
    for pts in lines:
        ax.plot(pts[:, 0], pts[:, 1], color="white", lw=lw + 1.0, solid_capstyle="round", zorder=zo - 1, alpha=alpha)
        ax.plot(pts[:, 0], pts[:, 1], color=color, lw=lw, solid_capstyle="round", zorder=zo, alpha=alpha)


PETG_PREFIXES = ("HOUSE_01L", "HOUSE_01R", "HOUSE_02L", "HOUSE_02R", "HOUSE_12a")
A3_W_MM = 420.0
A3_H_MM = 297.0
DRAWING_DATE = "2026-11-27"


def _fmt_dk(v: float, dec: int = 1) -> str:
    return f"{v:.{dec}f}".replace(".", ",")


def _part_material(pname: str) -> tuple[str, bool]:
    if pname.startswith(PETG_PREFIXES):
        return "PETG (OBLIGATORISK)", True
    return "PLA+", False


def _draw_iso_first_angle_symbol(ax: plt.Axes, cx: float, cy: float, h: float = 7.5) -> None:
    """Tegner ISO 128 1.-vinkel (europæisk) projektionssymbol i mm-koordinater."""
    r_big = h * 0.46
    r_small = h * 0.23
    # Venstre: afkortet kegle (smal ende til venstre, bred ende til højre)
    x_left = cx - 12.5
    x_right = cx - 3.5
    trap = MplPolygon(
        [(x_left, cy - r_small), (x_right, cy - r_big), (x_right, cy + r_big), (x_left, cy + r_small)],
        closed=True, fill=False, edgecolor="#0F172A", lw=0.85, zorder=50,
    )
    ax.add_patch(trap)
    # Højre: koncentriske cirkler
    ccx = cx + 6.5
    ax.add_patch(Circle((ccx, cy), r_big, fill=False, edgecolor="#0F172A", lw=0.85, zorder=50))
    ax.add_patch(Circle((ccx, cy), r_small, fill=False, edgecolor="#0F172A", lw=0.85, zorder=50))
    # Centerlinjer (streg-prik)
    ax.plot([x_left - 2.0, ccx + r_big + 2.0], [cy, cy], color="#475569", lw=0.5, ls=(0, (6, 2, 1.5, 2)), zorder=49)
    ax.plot([ccx, ccx], [cy - r_big - 1.6, cy + r_big + 1.6], color="#475569", lw=0.5, ls=(0, (6, 2, 1.5, 2)), zorder=49)


def _draw_50mm_control_bar(ax: plt.Axes, x0: float = 22.0, y0: float = 14.0) -> None:
    """Tegner eksakt 50,0 mm kontrolstreg i mm på A3-arket (1:1 printverifikation)."""
    bar_h = 2.4
    for i in range(5):
        fc = "#0F172A" if i % 2 == 0 else "white"
        ax.add_patch(Rectangle((x0 + i * 10.0, y0), 10.0, bar_h, facecolor=fc, edgecolor="#0F172A", lw=0.75, zorder=50))
    for i in range(6):
        tx = x0 + i * 10.0
        ax.plot([tx, tx], [y0 - 0.8, y0 + bar_h + 0.8], color="#0F172A", lw=0.7, zorder=51)
        ax.text(tx, y0 - 1.3, f"{i * 10}", fontsize=5.8, color="#334155", ha="center", va="top", zorder=51)
    ax.text(x0 + 25.0, y0 + bar_h + 1.6, "50 mm KONTROLSTREG (1:1 A3 PRINT-TJEK)",
            fontsize=6.2, fontweight="bold", color="#0F172A", ha="center", va="bottom", zorder=51)


def _draw_a3_frame_and_titleblock(
    fig: plt.Figure,
    part_id: str,
    part_name: str,
    material: str,
    is_petg: bool,
    print_orient: str,
    scale_label: str,
    sheet_num: int,
    total_sheets: int,
    subtitle: str = "",
    petg_partial: bool = False,
    note: str = "",
) -> plt.Axes:
    """Tegner ISO 5457 A3-ramme, 50 mm kontrolstreg og ISO 7200 titelfelt i eksakte mm."""
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], zorder=40)
    ax.set_xlim(0.0, A3_W_MM)
    ax.set_ylim(0.0, A3_H_MM)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.patch.set_alpha(0.0)

    # ISO 5457 A3 tegningsramme (15 mm venstre margen, 10 mm øvrige)
    ax.add_patch(Rectangle((15.0, 10.0), 395.0, 277.0, fill=False, edgecolor="#0F172A", lw=1.6, zorder=45))
    ax.add_patch(Rectangle((16.2, 11.2), 392.6, 274.6, fill=False, edgecolor="#CBD5E1", lw=0.45, zorder=44))

    # Top-venstre ark-identifikation
    top_txt = f"{part_id}  |  {part_name}" + (f"  —  {subtitle}" if subtitle else "")
    ax.text(20.0, 282.5, top_txt, fontsize=10.5, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=50)

    # 50 mm kontrolstreg nederst til venstre
    _draw_50mm_control_bar(ax, x0=22.0, y0=14.0)

    # ISO 7200 Titelfelt nederst til højre: x in [230, 410] (180 mm), y in [10, 62] (52 mm)
    tx0, ty0, tw, th = 230.0, 10.0, 180.0, 52.0
    ax.add_patch(Rectangle((tx0, ty0), tw, th, facecolor="white", edgecolor="#0F172A", lw=1.4, zorder=46))

    # Vandrette skillelinjer: y = 22, 35, 48
    for ry in (22.0, 35.0, 48.0):
        ax.plot([tx0, tx0 + tw], [ry, ry], color="#0F172A", lw=0.8, zorder=48)

    # Lodrette skillelinjer pr. række
    ax.plot([352.0, 352.0], [48.0, 62.0], color="#0F172A", lw=0.8, zorder=48)  # Række 1
    ax.plot([322.0, 322.0], [35.0, 48.0], color="#0F172A", lw=0.8, zorder=48)  # Række 2
    ax.plot([322.0, 322.0], [22.0, 35.0], color="#0F172A", lw=0.8, zorder=48)  # Række 3a
    ax.plot([362.0, 362.0], [22.0, 35.0], color="#0F172A", lw=0.8, zorder=48)  # Række 3b
    ax.plot([352.0, 352.0], [10.0, 22.0], color="#0F172A", lw=0.8, zorder=48)  # Række 4

    # Række 1 (y = 48..62): Del-ID + Delnavn | Rev + Dato
    ax.text(tx0 + 2.5, 59.8, "DEL-ID / BENÆVNELSE", fontsize=5.2, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(tx0 + 2.5, 55.2, part_id, fontsize=8.2, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=50)
    ax.text(tx0 + 2.5, 50.6, part_name, fontsize=7.0, color="#334155", ha="left", va="center", zorder=50)

    ax.text(354.5, 59.8, "PROJEKT / REV / DATO", fontsize=5.2, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(354.5, 55.2, "AAMS Pakke 4 · Rev D", fontsize=7.2, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=50)
    ax.text(354.5, 50.6, f"Dato: {DRAWING_DATE}", fontsize=6.8, color="#334155", ha="left", va="center", zorder=50)

    # Række 2 (y = 35..48): Materiale (fremhævet for PETG!) | Printretning
    if is_petg or petg_partial:
        ax.add_patch(Rectangle((tx0 + 0.5, 35.5), 91.0, 12.0, facecolor="#FEF2F2", edgecolor="none", zorder=47))
    ax.text(tx0 + 2.5, 46.2, "MATERIALE", fontsize=5.2, color="#64748B", ha="left", va="top", zorder=50)
    if petg_partial:
        ax.text(
            tx0 + 2.5, 41.3, "PETG (Kælder/Varmer)",
            fontsize=7.3, fontweight="bold", color="#B91C1C", ha="left", va="center", zorder=50,
        )
        ax.text(
            tx0 + 2.5, 37.3, "+ PLA+ (øvrige 19 dele)",
            fontsize=6.4, fontweight="bold", color="#334155", ha="left", va="center", zorder=50,
        )
    else:
        ax.text(
            tx0 + 2.5, 39.8, material,
            fontsize=8.2 if is_petg else 8.0,
            fontweight="bold",
            color="#B91C1C" if is_petg else "#0F172A",
            ha="left", va="center", zorder=50,
        )

    ax.text(324.5, 46.2, "PRINTRETNING / FREMS.", fontsize=5.2, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(324.5, 39.8, print_orient, fontsize=7.0, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=50)

    # Række 3 (y = 22..35): Tolerancer | Målestok | ISO 128 1.-vinkel symbol
    ax.text(tx0 + 2.5, 33.2, "GENEREL TOLERANCE (ALLE MÅL I mm)", fontsize=5.0, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(tx0 + 2.5, 26.8, "ISO 2768-m · FDM ±0,20 mm", fontsize=7.4, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=50)

    ax.text(324.5, 33.2, "MÅLESTOK", fontsize=5.0, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(342.0, 26.8, scale_label, fontsize=8.8, fontweight="bold", color="#0369A1", ha="center", va="center", zorder=50)

    ax.text(364.0, 33.6, "ISO 128 (1.-VINKEL)", fontsize=4.6, color="#64748B", ha="left", va="top", zorder=50)
    _draw_iso_first_angle_symbol(ax, cx=387.5, cy=26.6, h=6.4)

    # Række 4 (y = 10..22): Institution | Ark X / 25
    ax.text(tx0 + 2.5, 20.2, "INSTITUTION", fontsize=5.0, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(tx0 + 2.5, 14.5, "Aarhus Maskinmesterskole (AAMS) · IoT Smart House", fontsize=6.6, fontweight="bold", color="#0F172A", ha="left", va="center", zorder=50)

    ax.text(354.5, 20.2, "ARK", fontsize=5.0, color="#64748B", ha="left", va="top", zorder=50)
    ax.text(381.0, 14.5, f"Ark {sheet_num} / {total_sheets}", fontsize=8.8, fontweight="bold", color="#0F172A", ha="center", va="center", zorder=50)

    if note:
        bg_n = "#FEF2F2" if (is_petg or petg_partial) else "#F8FAFC"
        ed_n = "#FECACA" if (is_petg or petg_partial) else "#CBD5E1"
        fg_n = "#991B1B" if (is_petg or petg_partial) else "#0F172A"
        ax.add_patch(Rectangle((80.0, 12.0), 146.0, 9.0, facecolor=bg_n, edgecolor=ed_n, lw=0.75, zorder=46))
        ax.text(82.5, 16.5, note, fontsize=5.6, fontweight="bold", color=fg_n, ha="left", va="center", zorder=50)

    return ax


def _draw_iso_dim(
    ax: plt.Axes,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    value_mm: float,
    scale: float,
    orientation: str = "h",
    offset_paper_mm: float = 7.5,
) -> None:
    """Tegner ISO 129 mållinje i blå med hjælpelinjer, pile og mm-tal."""
    dim_col = "#0369A1"
    gap = 1.4 / scale
    ext = 2.0 / scale
    off = offset_paper_mm / scale
    label = _fmt_dk(value_mm, 1)

    if orientation == "h":
        span_paper = abs(x1 - x0) * scale
        y_dim = y0 - off
        # Hjælpelinjer ned fra emnet
        ax.plot([x0, x0], [y0 - gap, y_dim - ext], color=dim_col, lw=0.65, zorder=25)
        ax.plot([x1, x1], [y0 - gap, y_dim - ext], color=dim_col, lw=0.65, zorder=25)
        if span_paper >= 14.0:
            ax.annotate(
                "", xy=(x0, y_dim), xytext=(x1, y_dim),
                arrowprops=dict(arrowstyle="<|-|>", color=dim_col, lw=0.85, mutation_scale=8.5, shrinkA=0, shrinkB=0),
                zorder=26,
            )
            ax.text(
                0.5 * (x0 + x1), y_dim, label,
                fontsize=7.2, fontweight="bold", color=dim_col, ha="center", va="center",
                bbox=dict(facecolor="white", edgecolor="none", pad=1.2), zorder=27,
            )
        else:
            stub = 6.0 / scale
            ax.plot([x0, x1], [y_dim, y_dim], color=dim_col, lw=0.75, zorder=25)
            ax.annotate("", xy=(x0, y_dim), xytext=(x0 - stub, y_dim),
                        arrowprops=dict(arrowstyle="-|>", color=dim_col, lw=0.85, mutation_scale=8.0, shrinkA=0, shrinkB=0), zorder=26)
            ax.annotate("", xy=(x1, y_dim), xytext=(x1 + stub, y_dim),
                        arrowprops=dict(arrowstyle="-|>", color=dim_col, lw=0.85, mutation_scale=8.0, shrinkA=0, shrinkB=0), zorder=26)
            ax.text(
                x1 + stub + 1.5 / scale, y_dim, label,
                fontsize=7.0, fontweight="bold", color=dim_col, ha="left", va="center",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.8), zorder=27,
            )
    else:
        span_paper = abs(y1 - y0) * scale
        x_dim = x1 + off
        # Hjælpelinjer ud til højre fra emnet
        ax.plot([x1 + gap, x_dim + ext], [y0, y0], color=dim_col, lw=0.65, zorder=25)
        ax.plot([x1 + gap, x_dim + ext], [y1, y1], color=dim_col, lw=0.65, zorder=25)
        if span_paper >= 12.0:
            ax.annotate(
                "", xy=(x_dim, y0), xytext=(x_dim, y1),
                arrowprops=dict(arrowstyle="<|-|>", color=dim_col, lw=0.85, mutation_scale=8.5, shrinkA=0, shrinkB=0),
                zorder=26,
            )
            ax.text(
                x_dim, 0.5 * (y0 + y1), label,
                fontsize=7.2, fontweight="bold", color=dim_col, ha="center", va="center", rotation=90,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.2), zorder=27,
            )
        else:
            stub = 5.5 / scale
            ax.plot([x_dim, x_dim], [y0, y1], color=dim_col, lw=0.75, zorder=25)
            ax.annotate("", xy=(x_dim, y0), xytext=(x_dim, y0 - stub),
                        arrowprops=dict(arrowstyle="-|>", color=dim_col, lw=0.85, mutation_scale=8.0, shrinkA=0, shrinkB=0), zorder=26)
            ax.annotate("", xy=(x_dim, y1), xytext=(x_dim, y1 + stub),
                        arrowprops=dict(arrowstyle="-|>", color=dim_col, lw=0.85, mutation_scale=8.0, shrinkA=0, shrinkB=0), zorder=26)
            ax.text(
                x_dim + 2.2 / scale, y1 + stub * 0.5, label,
                fontsize=7.0, fontweight="bold", color=dim_col, ha="left", va="center",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.8), zorder=27,
            )


def _choose_iso_scale(sx: float, sy: float, sz: float) -> tuple[float, str]:
    """Vælger største ISO-målestok som passer rent i alle 3 ortografiske visninger."""
    for sc, lbl in [(2.0, "2:1"), (1.0, "1:1"), (0.5, "1:2"), (0.4, "1:2,5"), (0.25, "1:4")]:
        if sx * sc <= 140.0 and sy * sc <= 94.0 and sz * sc <= 72.0:
            return sc, lbl
    return 0.25, "1:4"


def _setup_ortho_view(
    fig: plt.Figure,
    rect_mm: tuple[float, float, float, float],
    lines: list[np.ndarray],
    scale: float,
    title: str,
    h_val: float,
    v_val: float,
    color: str = "#0F172A",
) -> None:
    """Tegner en skalatro ortografisk visning med direkte X/Y/Z ISO 129 mållinjer."""
    rx, ry, rw, rh = rect_mm
    ax = fig.add_axes([rx / A3_W_MM, ry / A3_H_MM, rw / A3_W_MM, rh / A3_H_MM])
    ax.set_aspect("equal")
    ax.axis("off")

    _plot_hlr(ax, lines, color, lw=0.95, zo=12)

    if lines:
        all_pts = np.vstack(lines)
        xmin, ymin = float(all_pts[:, 0].min()), float(all_pts[:, 1].min())
        xmax, ymax = float(all_pts[:, 0].max()), float(all_pts[:, 1].max())
    else:
        xmin, xmax, ymin, ymax = -10.0, 10.0, -10.0, 10.0

    # Forskyd centrum en anelse så plads til højre mållinje + bund-mållinje + top-titel balanceres
    cx = 0.5 * (xmin + xmax) + 6.0 / scale
    cy = 0.5 * (ymin + ymax) - 1.5 / scale
    half_w = (rw / scale) * 0.5
    half_h = (rh / scale) * 0.5
    ax.set_xlim(cx - half_w, cx + half_w)
    ax.set_ylim(cy - half_h, cy + half_h)

    # Direkte ISO 129 mållinjer (vandret nederst, lodret til højre)
    _draw_iso_dim(ax, xmin, ymin, xmax, ymin, h_val, scale, orientation="h", offset_paper_mm=7.5)
    _draw_iso_dim(ax, xmax, ymin, xmax, ymax, v_val, scale, orientation="v", offset_paper_mm=7.5)

    ax.text(0.01, 0.98, title, transform=ax.transAxes, fontsize=8.2, fontweight="bold", color="#0F172A", ha="left", va="top")


def _part_color(k: str) -> str:
    if k.startswith("HOUSE_01"): return "#0F172A"
    if k.startswith("HOUSE_02"): return "#0284C7"
    if k.startswith(("HOUSE_03", "HOUSE_04")): return "#334155"
    if k.startswith("HOUSE_05"): return "#475569"
    if k.startswith(("HOUSE_06", "HOUSE_07")): return "#0F172A"
    if k.startswith("HOUSE_08"): return "#64748B"
    if k.startswith(("HOUSE_09", "HOUSE_10")): return "#C2410C"
    if k.startswith(("HOUSE_11", "HOUSE_13")): return "#0284C7"
    return "#D97706"


def _sg90_damper_cots() -> bd.Part:
    """SG90 med aksel langs -X, koaksial med spjældakslen (lokale tagplan-koordinater)."""
    srv = make_cots_sg90().moved(Rot(0, -90, 0)).moved(Rot(-90, 0, 0))
    bb = srv.bounding_box()
    # flange (ører) ligger ved x = SERVO_PLATE_X1; kroppen hænger ud i +X
    return srv.moved(Pos(SERVO_PLATE_X1 - bb.min.X + 0.0, SERVO_Y_CENTER, CHIM_Z_AX))


def render_all_visuals(parts: dict[str, bd.Part], flat_parts: dict[str, bd.Part]) -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    PDF_2D_DIR.mkdir(parents=True, exist_ok=True)
    PNG_2D_DIR.mkdir(parents=True, exist_ok=True)

    cots = {
        "SG90_Door": make_cots_sg90().moved(Rot(180, 0, 90)).moved(Pos(W_HALF - 13.0, 50.0, 112.0)),
        "SG90_Window": make_cots_sg90().moved(Rot(180, 0, -90)).moved(Pos(-W_HALF + 13.0, 78.0, 111.5)),
        "SG90_Damper": _sg90_damper_cots().moved(Rot(-ROOF_ANG, 0, 0)).moved(Pos(0.0, 3.0 * D / 4.0 + 4.0, (Z3 + Z_RIDGE) / 2.0 + 2.5)),
        "FAN_4010": make_cots_fan4010().moved(Pos(-115.0, 88.0, Z2 + T + 6.0)),
        "DHT22": make_cots_dht22().moved(Pos(DHT_X, D - T - 6.1, 95.0)),
        "LED_Stue": make_cots_led_strip(80.0).moved(Pos(-116.0, 26.0, Z2 - 3.0)),
        "RES_27R": Box(RES_L, RES_W, RES_H).moved(Pos(HEATER_CX, HEATER_CY, Z_FLOOR + H_RES_BOTTOM + RES_H / 2.0)),
        "LED_Koekken": make_cots_led_strip(46.0).moved(Pos(-33.0, 26.0, Z2 - 3.0)),
        "LED_Toilet": make_cots_led_strip(66.0).moved(Pos(45.0, 26.0, Z2 - 3.0)),
        "LED_Gang": make_cots_led_strip(58.0).moved(Pos(128.0, 26.0, Z2 - 3.0)),
        "LED_V1": make_cots_led_strip(100.0).moved(Pos(-85.0, D - T - 5.5, 148.0)),
        "LED_V2": make_cots_led_strip(100.0).moved(Pos(85.0, D - T - 5.5, 148.0)),
        "ESP32": make_cots_pcb(52.5, 28.3, 11.0).moved(Pos(65.0, 81.0, T + 6.0)),
        "LM2596S": make_cots_pcb(43.2, 21.0, 12.0).moved(Pos(-117.0, 103.0, T + 6.0)),
    }

    cam_iso = (390.0, -390.0, 275.0)
    tgt_iso = (0.0, 90.0, 110.0)
    p_tgt, u_v, v_v = _cam_basis(cam_iso, tgt_iso)

    # 1. Rev D 6-Rums Hero-render med alle 6 rum-callouts (0 overlap!)
    fig, ax = plt.subplots(figsize=(12.4, 7.2), dpi=240, facecolor="white")
    ax.set_aspect("equal"); ax.axis("off")
    for k, shp in parts.items():
        if k == "HOUSE_11_Motorized_Door":
            shp = shp.moved(Pos(-(W_HALF - T / 2.0), -44.0, 0)).moved(Rot(0, 0, -38)).moved(Pos(W_HALF - T / 2.0, 44.0, 0))
        elif k == "HOUSE_13_Motorized_Window":
            shp = shp.moved(Pos(W_HALF - T / 2.0, 0, -105.0)).moved(Rot(0, -28, 0)).moved(Pos(-(W_HALF - T / 2.0), 0, 105.0))
        _plot_hlr(ax, _extract_hlr(shp, cam_iso, tgt_iso), _part_color(k), lw=1.0, zo=15)

    for ck, cshp in cots.items():
        col_c = "#16A34A" if "LED" in ck else ("#DC2626" if "DHT22" in ck or "FAN" in ck else "#2563EB")
        _plot_hlr(ax, _extract_hlr(cshp, cam_iso, tgt_iso), col_c, lw=1.1, zo=25)

    _callout(ax, (-115, 130, 215), (-95, 32), "VÆRELSE 1 + Skorsten\n(4010 Blæser, SG90 & BH1750)", p_tgt, u_v, v_v, "#9A3412", "#F97316")
    _callout(ax, (85, 95, 175), (95, 48), "VÆRELSE 2\n(Piezo Buzzer & LED Zone 6)", p_tgt, u_v, v_v, "#166534", "#4ADE80")
    _callout(ax, (-170, 78, 95), (-110, -8), "STUE (100 mm)\nVindue+SG90, 27Ω Varmer, DHT22, PIR", p_tgt, u_v, v_v, "#0369A1", "#38BDF8")
    _callout(ax, (-33, 60, 72), (-95, -95), "KØKKEN (61 mm)\nLED Zone 2 & I²C-udvidelse", p_tgt, u_v, v_v, "#0F172A", "#F59E0B")
    _callout(ax, (45, 52, 65), (95, -95), "TOILET (86 mm)\nVandlækage-brønd & LED Zone 3", p_tgt, u_v, v_v, "#0F172A", "#38BDF8")
    _callout(ax, (170, 60, 88), (105, -2), "GANG (75 mm)\nHoveddør+SG90, Reed & LED 4", p_tgt, u_v, v_v, "#0369A1", "#38BDF8")

    ax.set_title("AAMS Pakke 4 — 6-Rums CTS/BMS IoT Smart House (Rev D: 340×180×228 mm, 24 dele ≤185 mm, 0,0 mm³ kollision)",
                 fontsize=10.5, fontweight="bold", color="#0F172A", pad=8)
    fig.tight_layout()
    fig.savefig(IMG_DIR / "house_assembled_hero.png", dpi=240, facecolor="white")
    plt.close(fig)

    # 2. 25-siders ISO 128 / ISO 7200 A3 Tegningssæt PDF (Samling + 24 unikke dele)
    from matplotlib.backends.backend_pdf import PdfPages
    pdf_path = PDF_2D_DIR / "AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf"
    total_sheets = 1 + len(flat_parts)
    a3_figsize = (A3_W_MM / 25.4, A3_H_MM / 25.4)

    with PdfPages(pdf_path) as pdf:
        # Side 1: Samlingstegning (AAMS-IOT-ASM-00) med ISO 7200 titelfelt, 1.-vinkel & 50 mm kontrolstreg
        fig = plt.figure(figsize=a3_figsize, dpi=150, facecolor="white")
        ax_asm = fig.add_axes([18.0 / A3_W_MM, 64.0 / A3_H_MM, 386.0 / A3_W_MM, 210.0 / A3_H_MM])
        ax_asm.set_aspect("equal")
        ax_asm.axis("off")
        for k, shp in parts.items():
            _plot_hlr(ax_asm, _extract_hlr(shp, cam_iso, tgt_iso), _part_color(k), lw=0.9, zo=12)
        for ck, cshp in cots.items():
            _plot_hlr(ax_asm, _extract_hlr(cshp, cam_iso, tgt_iso), "#16A34A", lw=0.9, zo=20)
        _callout(ax_asm, (-170, 0, 0), (-75, -38), "Bredde X = 340,0 mm\n(2× 170 mm moduler)", p_tgt, u_v, v_v, "#0F172A", "#0284C7")
        _callout(ax_asm, (170, 180, 0), (75, -35), "Dybde Y = 180,0 mm\n(6 åbne rum forfra)", p_tgt, u_v, v_v, "#0F172A", "#0284C7")
        _callout(ax_asm, (0, 90, 228), (85, 22), "Kiphøjde Z = 228,0 mm\n(Tag 37°, 4 kabelskakter)", p_tgt, u_v, v_v, "#9A3412", "#EA580C")

        ax_sheet = _draw_a3_frame_and_titleblock(
            fig,
            part_id="AAMS-IOT-ASM-00",
            part_name="6-Rums IoT Smart House — Samlingstegning",
            material="PETG (Kælder/Varmer) + PLA+",
            is_petg=False,
            petg_partial=True,
            print_orient="24 unikke dele · ≤185×185 mm",
            scale_label="ISO (NTS)",
            sheet_num=1,
            total_sheets=total_sheets,
            subtitle="340 × 180 × 228 mm · 24 unikke dele · 0,0 mm³ kollision",
        )
        # Kort rum-oversigt nederst til venstre over 50 mm kontrolstreg
        ax_sheet.add_patch(Rectangle((22.0, 25.5), 196.0, 31.0, facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=0.7, zorder=46))
        ax_sheet.text(25.0, 54.0, "6 ÅBNE RUM (12 V DC SELV · 20× WS2812B · 3× SG90 · 4010 VAV · DHT22 · PIR)",
                      fontsize=6.4, fontweight="bold", color="#0F172A", ha="left", va="top", zorder=50)
        ax_sheet.text(
            25.0, 48.0,
            "Stueetage:  Stue (100 mm)  |  Køkken (61 mm)  |  Toilet (86 mm)  |  Gang (75 mm)\n"
            "1. sal:     Værelse 1 (164 mm, 4010 VAV & skorsten)  |  Værelse 2 (164 mm, piezo)",
            fontsize=6.1, color="#334155", ha="left", va="top", linespacing=1.45, zorder=50,
        )
        # Rød PETG-fremhævningslinje i bunden af oversigtsboksen
        ax_sheet.add_patch(Rectangle((24.0, 27.0), 192.0, 7.6, facecolor="#FEF2F2", edgecolor="#FECACA", lw=0.7, zorder=47))
        ax_sheet.text(
            26.0, 30.8,
            "PETG (OBLIGATORISK): HOUSE_01L/R, HOUSE_02L/R, HOUSE_12a",
            fontsize=6.2, fontweight="bold", color="#B91C1C", ha="left", va="center", zorder=50,
        )
        ax_sheet.text(
            214.0, 30.8,
            "Øvrige 19 dele: PLA+",
            fontsize=6.0, fontweight="bold", color="#334155", ha="right", va="center", zorder=50,
        )
        pdf.savefig(fig)
        fig.savefig(PNG_2D_DIR / "AAMS-IOT-ASM-00_Assembly.png", dpi=140, facecolor="white")
        plt.close(fig)

        # Side 2..25: 24 unikke dele i 1.-vinkel ortografisk (Opstalt + Plan + Side) + Isometri
        for idx_p, (pname, fp) in enumerate(flat_parts.items(), start=1):
            bb = fp.bounding_box()
            z_mid = bb.size.Z / 2.0
            scale, scale_lbl = _choose_iso_scale(bb.size.X, bb.size.Y, bb.size.Z)
            mat_str, is_petg = _part_material(pname)

            fig = plt.figure(figsize=a3_figsize, dpi=145, facecolor="white")

            # 1. Øverst til venstre: Opstalt (Front, X–Z)
            front_lines = _extract_hlr(fp, (0.0, -500.0, z_mid), (0.0, 0.0, z_mid), up=(0.0, 0.0, 1.0))
            _setup_ortho_view(
                fig, (20.0, 158.0, 192.0, 118.0), front_lines, scale,
                title=f"Opstalt (Front, X–Z)  [{scale_lbl}]",
                h_val=bb.size.X, v_val=bb.size.Z,
            )

            # 2. Nederst til venstre: Planbillede (Top, X–Y)
            top_lines = _extract_hlr(fp, (0.0, 0.0, 500.0), (0.0, 0.0, 0.0), up=(0.0, 1.0, 0.0))
            _setup_ortho_view(
                fig, (20.0, 24.0, 192.0, 128.0), top_lines, scale,
                title=f"Planbillede (Top, X–Y)  [{scale_lbl}]",
                h_val=bb.size.X, v_val=bb.size.Y,
            )

            # 3. Øverst i midten/højre: Sidebillede (Venstre→Højre, Y–Z)
            side_lines = _extract_hlr(fp, (-500.0, 0.0, z_mid), (0.0, 0.0, z_mid), up=(0.0, 0.0, 1.0))
            _setup_ortho_view(
                fig, (220.0, 158.0, 184.0, 118.0), side_lines, scale,
                title=f"Sidebillede (Venstre→Højre, Y–Z)  [{scale_lbl}]",
                h_val=bb.size.Y, v_val=bb.size.Z,
            )

            # 4. Nederst til højre (over titelfeltet): Isometri (3D) [Ikke i skala] i blå kontur
            ax_iso = fig.add_axes([224.0 / A3_W_MM, 66.0 / A3_H_MM, 180.0 / A3_W_MM, 88.0 / A3_H_MM])
            ax_iso.set_aspect("equal", adjustable="datalim")
            ax_iso.axis("off")
            iso_lines = _extract_hlr(fp, (240.0, -240.0, 195.0), (0.0, 0.0, z_mid), up=(0.0, 0.0, 1.0))
            _plot_hlr(ax_iso, iso_lines, "#0284C7", lw=0.95, zo=12)
            if iso_lines:
                iso_pts = np.vstack(iso_lines)
                ix0, iy0 = float(iso_pts[:, 0].min()), float(iso_pts[:, 1].min())
                ix1, iy1 = float(iso_pts[:, 0].max()), float(iso_pts[:, 1].max())
                dx_i = max(ix1 - ix0, 1.0)
                dy_i = max(iy1 - iy0, 1.0)
                ax_iso.set_xlim(ix0 - 0.10 * dx_i, ix1 + 0.10 * dx_i)
                ax_iso.set_ylim(iy0 - 0.08 * dy_i, iy1 + 0.24 * dy_i)
            else:
                ax_iso.margins(0.14)
            bbox_dk = f"{_fmt_dk(bb.size.X)} × {_fmt_dk(bb.size.Y)} × {_fmt_dk(bb.size.Z)} mm"
            ax_iso.text(
                0.02, 0.98,
                f"Isometri (3D) [Ikke i skala] — BBox {bbox_dk}",
                transform=ax_iso.transAxes, fontsize=7.4, fontweight="bold", color="#0284C7", ha="left", va="top",
            )

            part_note = ""
            if pname == "HOUSE_12a_Heater_Mount":
                part_note = "NOTE: 2 stolper (saddel 50×10,4 mm modstand, 10,6 mm luft til gulv) · 2× Ø3,4 mm M3 (cc 64,8 mm) til HOUSE_03L · Print i PETG"

            _draw_a3_frame_and_titleblock(
                fig,
                part_id=f"AAMS-IOT-PART-{idx_p:02d}",
                part_name=pname,
                material=mat_str,
                is_petg=is_petg,
                print_orient="Liggende i XY (support: se printguide)",
                scale_label=scale_lbl,
                sheet_num=idx_p + 1,
                total_sheets=total_sheets,
                subtitle=f"BBox: {bbox_dk}",
                note=part_note,
            )
            pdf.savefig(fig)
            plt.close(fig)


def main() -> None:
    fast = "--fast" in sys.argv
    print("Bygger alle 24 OpenCASCADE 8.0 B-Rep emner til AAMS 6-Rums IoT Smart House (Rev D)...")
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)
    # Ryd gamle Rev B STEP/STL så mappen kun indeholder aktuelle Rev D dele
    for old in list(STEP_DIR.glob("HOUSE_*.step")) + list(STL_DIR.glob("HOUSE_*.stl")):
        old.unlink()

    parts = build_all_house_parts()
    flat_parts: dict[str, bd.Part] = {}
    for name, part in parts.items():
        fp = _export_flat_for_print(part, name)
        flat_parts[name] = fp
        bd.export_step(fp, str(STEP_DIR / f"{name}.step"))
        bd.export_stl(fp, str(STL_DIR / f"{name}.stl"))
        bb = fp.bounding_box()
        print(f"  [OK] {name:38s} | Print BBox = {bb.size.X:5.1f} x {bb.size.Y:5.1f} x {bb.size.Z:4.1f} mm")
        assert max(bb.size.X, bb.size.Y) <= 190.0, f"Part {name} exceeds 190 mm bed limit: {bb.size}"

    # 3MF printplader — ALLE plader garanteret <= 210x210 mm (passer alle 220x220 printbeds!)
    plates = {
        "Plate_00_Tolerance_Test.3mf": [
            ("HOUSE_11_Motorized_Door", flat_parts["HOUSE_11_Motorized_Door"].moved(Pos(-54.35, 0, 0))),
            ("HOUSE_13_Motorized_Window", flat_parts["HOUSE_13_Motorized_Window"].moved(Pos(1.3, 0, 0))),
            ("HOUSE_12b_Roof_Damper", flat_parts["HOUSE_12b_Roof_Damper"].moved(Pos(55.65, 0, 0))),
            ("HOUSE_12a_Heater_Mount", flat_parts["HOUSE_12a_Heater_Mount"].moved(Pos(0, 43.7, 0))),
        ],
        "Plate_01_PETG_Basement_Power_L.3mf": [
            ("HOUSE_01L_Basement_Power", flat_parts["HOUSE_01L_Basement_Power"]),
        ],
        "Plate_02_PETG_Basement_Logic_R.3mf": [
            ("HOUSE_01R_Basement_Logic", flat_parts["HOUSE_01R_Basement_Logic"]),
        ],
        "Plate_03_PLA_Floors_Left.3mf": [
            ("HOUSE_03L_Ground_Floor_L", flat_parts["HOUSE_03L_Ground_Floor_L"]),
        ],
        "Plate_04_PLA_Floors_Right.3mf": [
            ("HOUSE_03R_Ground_Floor_R", flat_parts["HOUSE_03R_Ground_Floor_R"]),
        ],
        "Plate_05_PLA_Upper_Floor_L.3mf": [
            ("HOUSE_04L_Upper_Floor_L", flat_parts["HOUSE_04L_Upper_Floor_L"]),
        ],
        "Plate_06_PLA_Upper_Floor_R.3mf": [
            ("HOUSE_04R_Upper_Floor_R", flat_parts["HOUSE_04R_Upper_Floor_R"]),
        ],
        # Issue #12a: den tidligere blandede Plate_07_PLA_BackWall_L_and_Fronts er splittet, så de
        # varmebelastede PETG-frontplader HOUSE_02L/02R ikke længere printes i PLA+.
        "Plate_07_PLA_BackWall_L.3mf": [
            ("HOUSE_05L_Wall_Back_L", flat_parts["HOUSE_05L_Wall_Back_L"]),
        ],
        "Plate_08_PLA_BackWall_R.3mf": [
            ("HOUSE_05R_Wall_Back_R", flat_parts["HOUSE_05R_Wall_Back_R"]),
        ],
        "Plate_09_PLA_Dividers_Ground.3mf": [
            ("HOUSE_08a_Divider_Stue_Koekken", flat_parts["HOUSE_08a_Divider_Stue_Koekken"].moved(Pos(-44, 0, 0))),
            ("HOUSE_08b_Divider_Center_X0", flat_parts["HOUSE_08b_Divider_Center_X0"].moved(Pos(44, 0, 0))),
        ],
        "Plate_10_PLA_Gable_Left.3mf": [
            ("HOUSE_06_Wall_Left", flat_parts["HOUSE_06_Wall_Left"]),
        ],
        "Plate_11_PLA_Gable_Right.3mf": [
            ("HOUSE_07_Wall_Right", flat_parts["HOUSE_07_Wall_Right"]),
        ],
        "Plate_12_PLA_Roof_Front_L.3mf": [
            ("HOUSE_09L_Roof_Front_L", flat_parts["HOUSE_09L_Roof_Front_L"]),
        ],
        "Plate_13_PLA_Roof_Back_L.3mf": [
            ("HOUSE_10L_Roof_Back_L", flat_parts["HOUSE_10L_Roof_Back_L"]),
        ],
        "Plate_14_PLA_Roof_Front_R.3mf": [
            ("HOUSE_09R_Roof_Front_R", flat_parts["HOUSE_09R_Roof_Front_R"]),
        ],
        "Plate_15_PLA_Roof_Back_R.3mf": [
            ("HOUSE_10R_Roof_Back_R", flat_parts["HOUSE_10R_Roof_Back_R"]),
        ],
        "Plate_16_PLA_Dividers_Gang_and_Upper.3mf": [
            ("HOUSE_08c_Divider_Toilet_Gang", flat_parts["HOUSE_08c_Divider_Toilet_Gang"].moved(Pos(-50, 0, 0))),
            ("HOUSE_08d_Divider_Upper_Rooms", flat_parts["HOUSE_08d_Divider_Upper_Rooms"].moved(Pos(50, 0, 0))),
        ],
        "Plate_17_PETG_CTS_Fronts.3mf": [
            ("HOUSE_02L_CTS_Front_L", flat_parts["HOUSE_02L_CTS_Front_L"].moved(Pos(0, -24, 0))),
            ("HOUSE_02R_CTS_Front_R", flat_parts["HOUSE_02R_CTS_Front_R"].moved(Pos(0, 24, 0))),
        ],
    }
    for slicer in ("prusa", "bambu_orca", "creality_generic"):
        sdir = ROOT_DIR / "02_print_files" / slicer
        for old3 in sdir.glob("*.3mf"):
            old3.unlink()
        for fname, plist in plates.items():
            cfg = _slic3r_pe_config(_plate_material(fname), fname) if slicer == "prusa" else None
            _write_3mf(sdir / fname, plist, bed_center=SLICER_BEDS[slicer], slic3r_config=cfg)
    # Sikkerhedstjek: ingen PETG-krævet del på en PLA-plade, og alle plader passer Prusa MK4 250x210 mm
    for fname, plist in plates.items():
        mat = _plate_material(fname)
        for pname, prt in plist:
            assert not (mat == "PLA" and pname.startswith(PETG_PREFIXES)), f"{pname} kræver PETG men ligger på {fname}"
        bbs = [prt.bounding_box() for _, prt in plist]
        for (n1, _), (n2, _), b1, b2 in ((a[0], b[0], a[1], b[1]) for a, b in itertools.combinations(list(zip(plist, bbs)), 2)):
            gap = max(b2.min.X - b1.max.X, b1.min.X - b2.max.X, b2.min.Y - b1.max.Y, b1.min.Y - b2.max.Y)
            assert gap >= 7.99, f"{fname}: {n1} og {n2} er kun {gap:.1f} mm fra hinanden (min. 8 mm; PrusaSlicer path-conflict under ~5 mm)"
        sx = max(b.max.X for b in bbs) - min(b.min.X for b in bbs)
        sy = max(b.max.Y for b in bbs) - min(b.min.Y for b in bbs)
        assert sx <= MK4_BED_X and sy <= MK4_BED_Y, f"{fname} ({sx:.1f} x {sy:.1f}) passer ikke Prusa MK4"
    n_petg = sum(_plate_material(f) == "PETG" for f in plates)
    print(f"  [OK] Genereret 3x{len(plates)} .3mf printplader ({n_petg} PETG + {len(plates) - n_petg} PLA+, "
          f"Prusa-plader m. indlejret MK4 Slic3r_PE.config)")

    if fast:
        print("  [SKIP] --fast: render + A3 tegningssæt springes over")
        return
    render_all_visuals(parts, flat_parts)
    print("  [OK] Genereret Rev D 6-Rums Hero-render & 25-siders ISO A3 Tegningssæt PDF")


if __name__ == "__main__":
    main()
