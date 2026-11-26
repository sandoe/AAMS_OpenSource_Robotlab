#!/usr/bin/env python3
"""
Genererer 10 kronologiske 260-DPI IKEA-samletrin (house_ikea_step_01..10.png)
til AAMS Pakke 4 IoT Smart House (Rev B), hvor HVERT trin kombinerer:
  - Venstre (63%): OpenCASCADE 3D HLR-tegning af præcis dét trin i huset + COTS
  - Højre top (35%): Dedikeret nærbillede & pinout af controller/sensor/aktuator i trinnet
  - Højre bund (35%): RIGTIGT (OK) tjekliste m. skruer, føringsvej og sikkerhedskrav
"""

from __future__ import annotations

import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
from build123d import Pos, Rot

from generate_house_occt_cad import (
    build_all_house_parts,
    make_cots_dht22,
    make_cots_fan4010,
    make_cots_led_strip,
    make_cots_pcb,
    make_cots_sg90,
    _extract_hlr,
    _plot_hlr,
    D,
    IKEA_DIR,
    ROOF_ANG,
    T,
    W,
    W_HALF,
    Z2,
    Z3,
    Z_RIDGE,
)


def _draw_closeup(ax: plt.Axes, step: int) -> None:
    """Tegner det dedikerede komponent-nærbillede i detaljeluppen (y in [42..79])."""
    ax.add_patch(FancyBboxPatch((5, 42), 90, 38, boxstyle="round,pad=0.2,rounding_size=2",
                                facecolor="white", edgecolor="#CBD5E1", lw=1.0))
    if step == 1:
        # LM2596S + INA219 + WAGO
        ax.add_patch(FancyBboxPatch((8, 50), 34, 22, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#1D4ED8", edgecolor="#0F172A", lw=1.0))
        ax.add_patch(Rectangle((19, 57), 8, 8, facecolor="#0284C7", edgecolor="white", lw=0.7))
        ax.add_patch(Circle((23, 61), 1.8, facecolor="#FDE047", edgecolor="#713F12", lw=0.6))
        ax.text(25, 53, "LM2596S=5,00V!", fontsize=4.8, fontweight="bold", color="#FEF08A", ha="center")
        ax.add_patch(FancyBboxPatch((46, 50), 22, 22, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#0369A1", edgecolor="#0F172A", lw=1.0))
        ax.text(57, 63, "INA219\n0x40", fontsize=5.0, fontweight="bold", color="white", ha="center", va="center")
        ax.text(57, 53.5, "VIN+->VIN-", fontsize=4.4, fontweight="bold", color="#FEF08A", ha="center")
        ax.add_patch(FancyBboxPatch((72, 52), 20, 18, boxstyle="round,pad=0.1,rounding_size=1.2", facecolor="#E2E8F0", edgecolor="#334155", lw=0.9))
        for i in range(5):
            ax.add_patch(Rectangle((73.5 + i * 3.4, 60), 2.5, 8, facecolor="#EA580C", edgecolor="#7C2D12", lw=0.5))
        ax.text(82, 55, "WAGO 221", fontsize=4.6, fontweight="bold", color="#0F172A", ha="center")
        ax.text(50, 44.5, "Serie på +12V: PSU+ -> INA219 VIN+ | VIN- -> WAGO 12V", fontsize=4.7, fontweight="bold", color="#991B1B", ha="center")
    elif step == 2:
        # ESP32 + 2-Ch AOD4184 MOSFET
        ax.add_patch(FancyBboxPatch((8, 49), 42, 24, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#0F766E", edgecolor="#0F172A", lw=1.0))
        ax.add_patch(Rectangle((10, 54), 13, 14, facecolor="#CBD5E1", edgecolor="#334155", lw=0.9))
        ax.text(16.5, 61, "ESP32", fontsize=4.8, fontweight="bold", color="#0F172A", ha="center", va="center")
        ax.text(36, 61, "VIN=5,00V\nSDA21/SCL22\nVSPI FRI!", fontsize=4.6, fontweight="bold", color="white", ha="center", va="center")
        ax.add_patch(FancyBboxPatch((54, 49), 38, 24, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#1E293B", edgecolor="#0F172A", lw=1.0))
        ax.text(73, 66, "AOD4184 2-Ch FET", fontsize=4.8, fontweight="bold", color="#FDE047", ha="center")
        ax.text(73, 59, "Ch1 (GP25): 4010 Blæser", fontsize=4.5, color="white", ha="center")
        ax.text(73, 53, "Ch2 (GP26): 27 Ω Varmer", fontsize=4.5, color="#38BDF8", ha="center")
        ax.text(50, 44.5, "4x M3x6 på ESP32 & 4x M3x6 på MOSFET • USB ud bagud", fontsize=4.7, fontweight="bold", color="#0369A1", ha="center")
    elif step == 3:
        # 27 Ohm Varmer + Vandlækage
        ax.add_patch(Rectangle((10, 56), 34, 12, facecolor="#F8FAFC", edgecolor="#475569", lw=1.2))
        ax.text(27, 62, "27 Ω 10W (5,33W)", fontsize=4.9, fontweight="bold", color="#0F172A", ha="center", va="center")
        ax.add_patch(Rectangle((8, 52), 38, 4, facecolor="#EA580C", edgecolor="#7C2D12", lw=0.7))
        ax.text(27, 46.5, "PETG holder + Ø6 hul ned", fontsize=4.6, fontweight="bold", color="#9A3412", ha="center")
        ax.add_patch(FancyBboxPatch((56, 52), 34, 19, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#B91C1C", edgecolor="#0F172A", lw=1.0))
        for gx in range(60, 88, 5):
            ax.plot([gx, gx], [55, 68], color="#FACC15", lw=1.8)
        ax.text(73, 46.5, "Vandlækage: KUN 3,3V (GP34)", fontsize=4.6, fontweight="bold", color="#991B1B", ha="center")
    elif step == 4:
        # DHT22 + AM312 PIR
        ax.add_patch(FancyBboxPatch((14, 52), 24, 23, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#F8FAFC", edgecolor="#334155", lw=1.1))
        for gy in (58, 64, 70):
            for gx in (19, 26, 33):
                ax.add_patch(Rectangle((gx - 1.8, gy - 1.2), 3.6, 2.4, facecolor="#CBD5E1", edgecolor="#64748B", lw=0.4))
        ax.text(26, 46.5, "DHT22: 3,3V | GP4 (+4,7kΩ) | GND", fontsize=4.5, fontweight="bold", color="#166534", ha="center")
        ax.add_patch(Circle((73, 63), 10, facecolor="#F8FAFC", edgecolor="#475569", lw=1.2))
        ax.text(73, 63, "AM312\nPIR", fontsize=5.0, fontweight="bold", color="#0F172A", ha="center", va="center")
        ax.text(73, 46.5, "PIR: 3,3V | OUT=GP35 | GND", fontsize=4.6, fontweight="bold", color="#7C3AED", ha="center")
    elif step == 5:
        # Vindue snit + SG90 (GPIO 14)
        ax.plot([42, 42], [47, 75], color="#475569", lw=2.6)
        ax.add_patch(Rectangle((46, 65), 14, 7, facecolor="#2563EB", edgecolor="#0F172A", lw=0.9))
        ax.text(53, 68.5, "SG90", fontsize=4.6, fontweight="bold", color="white", ha="center", va="center")
        ax.plot([42, 22], [67, 49], color="#EA580C", lw=3.2)
        ax.add_patch(Circle((42, 67), 2.0, facecolor="#0F172A", zorder=6))
        ax.plot([51, 33], [67, 60], color="#16A34A", lw=2.2)
        ax.add_patch(Circle((33, 60), 1.8, facecolor="#F59E0B", edgecolor="#0F172A", lw=0.8, zorder=7))
        ax.text(76, 63, "VINDUE (GP14)\nM2x10 stift i\nslids-øre\n0°->45° kip", fontsize=5.0, fontweight="bold", color="#9A3412", ha="center", va="center")
        ax.text(50, 44.5, "Kabel: Brun=GND, Rød=5,0V, Orange=GP14 (via gavl-rille)", fontsize=4.6, fontweight="bold", color="#0F172A", ha="center")
    elif step == 6:
        # Dør set oppefra (koaksial SG90 GPIO 33) + Reed (GPIO 27)
        ax.plot([18, 18], [48, 74], color="#475569", lw=2.6)
        ax.add_patch(Circle((18, 55), 3.4, facecolor="#2563EB", edgecolor="#0F172A", lw=1.0, zorder=5))
        ax.plot([18, 18], [55, 72], color="#94A3B8", lw=2.2, ls="--")
        ax.plot([18, 44], [55, 62], color="#0284C7", lw=3.2)
        ax.annotate("", xy=(38, 64), xytext=(21, 70), arrowprops=dict(arrowstyle="->", color="#EA580C", lw=1.4, connectionstyle="arc3,rad=-0.3"))
        ax.add_patch(Rectangle((56, 61), 32, 8, facecolor="#E0F2FE", edgecolor="#0284C7", lw=1.0))
        ax.text(72, 65, "REED GP27 (NO)", fontsize=4.8, fontweight="bold", color="#0369A1", ha="center", va="center")
        ax.add_patch(Circle((72, 53), 3.8, facecolor="#64748B", edgecolor="#0F172A", lw=0.9))
        ax.text(72, 46.5, "Ø6x2 magnet i dør", fontsize=4.5, fontweight="bold", color="#0F172A", ha="center")
        ax.text(28, 46.5, "SG90 koaksial (GP33)\n0°->95° i top-slids", fontsize=4.5, fontweight="bold", color="#0369A1", ha="center")
    elif step == 7:
        # 4010 Blæser + WS2812B LED-skinner
        ax.add_patch(FancyBboxPatch((10, 49), 26, 26, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor="#1E293B", edgecolor="#0F172A", lw=1.0))
        ax.add_patch(Circle((23, 62), 10, facecolor="#334155", edgecolor="#94A3B8", lw=0.9))
        ax.add_patch(Circle((23, 62), 3.8, facecolor="#0F172A", edgecolor="#CBD5E1", lw=0.7))
        ax.text(23, 45, "4010: Luft OPAD!", fontsize=4.7, fontweight="bold", color="#0369A1", ha="center")
        ax.add_patch(Rectangle((44, 58), 46, 11, facecolor="#F8FAFC", edgecolor="#0F172A", lw=1.0))
        for i in range(4):
            ax.add_patch(Rectangle((48 + i * 10.5, 60.5), 6, 6, facecolor="#FDE047", edgecolor="#CA8A04", lw=0.8))
        ax.text(67, 52.5, "WS2812B (6 Rum / 20 LEDs)", fontsize=4.8, fontweight="bold", color="#166534", ha="center")
        ax.text(67, 45, "DIN -> 330 Ω -> GP16 (5,0V + 470µF)", fontsize=4.5, fontweight="bold", color="#0F172A", ha="center")
    elif step == 8:
        # BH1750 Lux-sensor i tagvindue
        ax.add_patch(FancyBboxPatch((24, 50), 52, 24, boxstyle="round,pad=0.1,rounding_size=1.8", facecolor="#0369A1", edgecolor="#0F172A", lw=1.1))
        ax.add_patch(Circle((50, 64), 6.5, facecolor="#FEF08A", edgecolor="#CA8A04", lw=1.1))
        ax.text(50, 64, "LUX", fontsize=5.4, fontweight="bold", color="#713F12", ha="center", va="center")
        ax.text(50, 53.5, "VCC(3,3V) • GND • SCL(22) • SDA(21)", fontsize=4.6, fontweight="bold", color="white", ha="center")
        ax.text(50, 44.5, "2x M3x8 opadvendt i tagvindue • ADDR=GND (0x23)", fontsize=4.6, fontweight="bold", color="#9A3412", ha="center")
    elif step == 9:
        # Skorstens-SG90 + Endestop + Buzzer
        ax.add_patch(Rectangle((10, 52), 18, 20, facecolor="#2563EB", edgecolor="#0F172A", lw=1.0))
        ax.text(19, 62, "SG90\nGP32", fontsize=4.8, fontweight="bold", color="white", ha="center", va="center")
        ax.text(19, 46.5, "Spjæld 0-90°", fontsize=4.5, fontweight="bold", color="#0369A1", ha="center")
        ax.add_patch(Rectangle((36, 53), 24, 16, facecolor="#1E293B", edgecolor="#0F172A", lw=1.0))
        ax.plot([38, 58], [71, 74], color="#CBD5E1", lw=2.0)
        ax.text(48, 61, "ENDSTOP\nGP13", fontsize=4.6, fontweight="bold", color="white", ha="center", va="center")
        ax.text(48, 46.5, "COM+NO->GND", fontsize=4.5, fontweight="bold", color="#0F766E", ha="center")
        ax.add_patch(Circle((78, 62), 9.5, facecolor="#0F172A", edgecolor="#475569", lw=1.1))
        ax.add_patch(Circle((78, 62), 3.0, facecolor="#CBD5E1", edgecolor="#0F172A", lw=0.7))
        ax.text(78, 46.5, "Buzzer GP17", fontsize=4.6, fontweight="bold", color="#991B1B", ha="center")
    else:
        # Step 10: FAT & 12V SELV Check
        ax.add_patch(FancyBboxPatch((10, 50), 80, 24, boxstyle="round,pad=0.1,rounding_size=1.8", facecolor="#EFF6FF", edgecolor="#2563EB", lw=1.1))
        ax.text(50, 68, "12 V DC SELV + MQTT + MODBUS TCP (:502)", fontsize=5.2, fontweight="bold", color="#1E3A8A", ha="center")
        ax.text(50, 60, "Hvileeffekt: ~1,5 W | Peak: <= 14,3 W (INA219)", fontsize=4.8, color="#0F172A", ha="center")
        ax.text(50, 53.5, "Test: 3x SG90 + 4010 + PID Varme + DHT22 + BH1750 + Alarmer", fontsize=4.6, fontweight="bold", color="#047857", ha="center")
        ax.text(50, 44.5, "Luk HOUSE_02 frontplade m. 2x M3 fingerskruer!", fontsize=4.7, fontweight="bold", color="#0369A1", ha="center")


def main() -> None:
    IKEA_DIR.mkdir(parents=True, exist_ok=True)
    parts = build_all_house_parts()
    cots = {
        "SG90_Door": make_cots_sg90().moved(Rot(180, 0, 90)).moved(Pos(W_HALF - 13.0, 50.0, 112.0)),
        "SG90_Window": make_cots_sg90().moved(Rot(180, 0, -90)).moved(Pos(-W_HALF + 13.0, 78.0, 111.5)),
        "SG90_Damper": make_cots_sg90().moved(Rot(-ROOF_ANG, 0, 0)).moved(Pos(-80.0, 3.0 * D / 4.0 + 4.0, (Z3 + Z_RIDGE) / 2.0 + 4.0)),
        "FAN_4010": make_cots_fan4010().moved(Pos(-115.0, 88.0, Z2 + T + 6.0)),
        "DHT22": make_cots_dht22().moved(Pos(-88.0, D - T - 5.0, 95.0)),
        "LED_Stue": make_cots_led_strip(80.0).moved(Pos(-116.0, 26.0, Z2 - 3.0)),
        "LED_Koekken": make_cots_led_strip(46.0).moved(Pos(-33.0, 26.0, Z2 - 3.0)),
        "LED_Toilet": make_cots_led_strip(66.0).moved(Pos(45.0, 26.0, Z2 - 3.0)),
        "LED_Gang": make_cots_led_strip(58.0).moved(Pos(128.0, 26.0, Z2 - 3.0)),
        "LED_V1": make_cots_led_strip(100.0).moved(Pos(-85.0, D - T - 5.5, 148.0)),
        "LED_V2": make_cots_led_strip(100.0).moved(Pos(85.0, D - T - 5.5, 148.0)),
        "ESP32": make_cots_pcb(52.5, 28.3, 11.0).moved(Pos(65.0, 81.0, T + 6.0)),
        "LM2596S": make_cots_pcb(43.2, 21.0, 12.0).moved(Pos(-117.0, 103.0, T + 6.0)),
        "MOSFET": make_cots_pcb(34.0, 26.0, 10.0).moved(Pos(-50.0, 103.0, T + 6.0)),
        "INA219": make_cots_pcb(25.0, 22.0, 8.0).moved(Pos(-115.0, 42.0, T + 6.0)),
    }

    cam_iso = (390.0, -390.0, 275.0)
    tgt_iso = (0.0, 90.0, 110.0)

    steps = [
        (1, "Kælder (01L+01R PETG): Bolt ved X=0, LM2596S (5,00 V!), INA219 & WAGO",
         [], ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic"], ["LM2596S", "INA219"],
         "1. Bolt 01L + 01R sammen ved X=0 (2x M3x12)\n2. Mål LM2596S = 5,00 V ±0,05 V FØR ESP32!\n3. Kobl INA219 i serie på +12 V før WAGO"),
        (2, "Kælder Logik (01R) & Power (01L): ESP32 DevKit V1 & 2-Ch AOD4184 MOSFET",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic"], [], ["ESP32", "MOSFET"],
         "1. Skru ESP32 i 01R (USB bagud) m. 4x M3x6\n2. Skru AOD4184 i 01L (GP25 & GP26)\n3. Hold VSPI (18/19/23/5) fri til W5500!"),
        (3, "Stueetage-Dæk (03L+03R) & 3 Skillevægge: Stue, Køkken, Toilet & Gang",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic"],
         ["HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_08a_Divider_Stue_Koekken", "HOUSE_08b_Divider_Center_X0", "HOUSE_08c_Divider_Toilet_Gang", "HOUSE_12a_Heater_Mount"], [],
         "1. Skru 03L+03R i 12x M3 kælderklodser\n2. 27 Ω varmer i STUE (12a) -> Ø6 hul ned\n3. Vandlækage (3,3V GP34) i TOILET -> Ø6 ned"),
        (4, "Bagvæg (05L+05R) i Finger-Tapper: DHT22 (GP4) & AM312 PIR (GP35) i Stue",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_08a_Divider_Stue_Koekken", "HOUSE_08b_Divider_Center_X0", "HOUSE_08c_Divider_Toilet_Gang"],
         ["HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R"], ["DHT22"],
         "1. Klik 05L+05R tapper i 03L+03R slidser\n2. Klik DHT22 & PIR i Stue-bagvæg (05L)\n3. Brug 4 bageste kabelskakter (1 pr. rum!)"),
        (5, "Venstre Gavl (HOUSE_06) & Vindue (HOUSE_13) i Stue: SG90 Servo (GPIO 14)",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R"],
         ["HOUSE_06_Wall_Left", "HOUSE_13_Motorized_Window"], ["SG90_Window"],
         "1. Klik gavl i tapper + 2x M3 i bagvæg 05L\n2. Nulstil SG90 (0°) + M2x10 stift i slids\n3. Før kabel bagud i gavl-rille -> Stue-skakt"),
        (6, "Højre Gavl (HOUSE_07) & Hoveddør (HOUSE_11) i Gang: SG90 (33) & Reed (27)",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R", "HOUSE_06_Wall_Left"],
         ["HOUSE_07_Wall_Right", "HOUSE_11_Motorized_Door"], ["SG90_Door"],
         "1. Klik gavl i tapper + 2x M3 i bagvæg 05R\n2. Lim Ø6x2 magnet i dør + Reed i Gang-karm\n3. Nulstil SG90 (0°) koaksialt i dør-slids"),
        (7, "1. Sal (04L+04R) & Skillevæg (08d): Værelse 1+2, 4010 Blæser & 6× LED-Zoner",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R", "HOUSE_06_Wall_Left", "HOUSE_07_Wall_Right"],
         ["HOUSE_04L_Upper_Floor_L", "HOUSE_04R_Upper_Floor_R", "HOUSE_08d_Divider_Upper_Rooms"],
         ["FAN_4010", "LED_Stue", "LED_Koekken", "LED_Toilet", "LED_Gang", "LED_V1", "LED_V2"],
         "1. Skru 4010 blæser i Værelse 1 (luft OPAD!)\n2. Klik 20x WS2812B i alle 6 rum (+ 330 Ω!)\n3. Sæt 08d mellem Værelse 1 & Værelse 2"),
        (8, "Forreste Tag (09L+09R): BH1750 Dagslyssensor (I²C 0x23) over Værelse 1",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_04L_Upper_Floor_L", "HOUSE_04R_Upper_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R", "HOUSE_06_Wall_Left", "HOUSE_07_Wall_Right", "HOUSE_08d_Divider_Upper_Rooms"],
         ["HOUSE_09L_Roof_Front_L", "HOUSE_09R_Roof_Front_R"], [],
         "1. Skru BH1750 opadvendt i 09L (2x M3x8)\n2. Forbind til 3,3V I²C (SDA=21, SCL=22)\n3. Strip kabel under tag -> venstre skakt"),
        (9, "Bageste Tag & Skorsten (10L+10R): SG90 Spjæld (32), Endestop (13) & Buzzer",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_04L_Upper_Floor_L", "HOUSE_04R_Upper_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R", "HOUSE_06_Wall_Left", "HOUSE_07_Wall_Right", "HOUSE_09L_Roof_Front_L", "HOUSE_09R_Roof_Front_R"],
         ["HOUSE_10L_Roof_Back_L", "HOUSE_10R_Roof_Back_R", "HOUSE_12b_Roof_Damper"], ["SG90_Damper"],
         "1. Nulstil SG90 (0°) + PETG-spjæld (12b) i 10L\n2. Montér endestop (GP13) & buzzer i 10R\n3. Strip kabler under tag -> bageste skakter"),
        (10, "Luk Teknikkælder (02L+02R), 12 V SELV Tjek & 6-Rums MQTT / Modbus FAT",
         ["HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic", "HOUSE_03L_Ground_Floor_L", "HOUSE_03R_Ground_Floor_R", "HOUSE_04L_Upper_Floor_L", "HOUSE_04R_Upper_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R", "HOUSE_06_Wall_Left", "HOUSE_07_Wall_Right", "HOUSE_08a_Divider_Stue_Koekken", "HOUSE_08b_Divider_Center_X0", "HOUSE_08c_Divider_Toilet_Gang", "HOUSE_08d_Divider_Upper_Rooms", "HOUSE_09L_Roof_Front_L", "HOUSE_09R_Roof_Front_R", "HOUSE_10L_Roof_Back_L", "HOUSE_10R_Roof_Back_R"],
         ["HOUSE_02L_CTS_Front_L", "HOUSE_02R_CTS_Front_R", "HOUSE_11_Motorized_Door", "HOUSE_13_Motorized_Window"],
         ["SG90_Door", "SG90_Window", "FAN_4010", "DHT22"],
         "1. Tjek 12V SELV + INA219 hvileeffekt (~1,6 W)\n2. Luk 02L+02R front m. 4x M3 fingerskruer\n3. Test alle 6 rum-LEDs, 3x SG90, PID & FAT"),
    ]

    for snum, stitle, ctx_keys, hi_keys, cots_keys, notes in steps:
        fig = plt.figure(figsize=(11.5, 4.4), dpi=260, facecolor="white")
        ax = fig.add_axes([0.01, 0.04, 0.62, 0.84])
        ax_i = fig.add_axes([0.64, 0.04, 0.35, 0.90])
        ax.set_aspect("equal"); ax.axis("off")
        ax_i.set_xlim(0, 100); ax_i.set_ylim(0, 100); ax_i.axis("off")

        for k in ctx_keys:
            _plot_hlr(ax, _extract_hlr(parts[k], cam_iso, tgt_iso), "#94A3B8", lw=0.65, zo=8, alpha=0.45)
        for idx_h, k in enumerate(hi_keys):
            shp = parts[k]
            if k.startswith(("HOUSE_09", "HOUSE_10")) and snum in (8, 9):
                shp = shp.moved(Pos(0, 0, 18))
            elif k.startswith("HOUSE_02"):
                shp = shp.moved(Pos(0, -14, 0))
            col = "#0284C7" if idx_h % 2 == 0 else "#EA580C"
            _plot_hlr(ax, _extract_hlr(shp, cam_iso, tgt_iso), col, lw=1.1, zo=18 + idx_h)
        for ck in cots_keys:
            _plot_hlr(ax, _extract_hlr(cots[ck], cam_iso, tgt_iso), "#16A34A", lw=1.2, zo=28)

        fig.text(0.02, 0.93, f" TRIN {snum} ", fontsize=9.8, fontweight="bold", color="white",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="#0F172A", edgecolor="#EA580C", lw=1.4))
        fig.text(0.115, 0.93, stitle, fontsize=8.7, fontweight="bold", color="#0F172A")

        ax_i.add_patch(FancyBboxPatch((2, 2), 96, 96, boxstyle="round,pad=0.3,rounding_size=3",
                                      facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.2))
        ax_i.add_patch(FancyBboxPatch((5, 83), 90, 11, boxstyle="round,pad=0.2,rounding_size=2",
                                      facecolor="#0F172A", edgecolor="#0F172A"))
        ax_i.text(50, 88.5, f"KOMPONENT-NÆRBILLEDE — TRIN {snum}", fontsize=7.2, fontweight="bold", color="white", ha="center", va="center")
        _draw_closeup(ax_i, snum)
        ax_i.add_patch(FancyBboxPatch((5, 5), 90, 34, boxstyle="round,pad=0.2,rounding_size=2",
                                      facecolor="#ECFDF5", edgecolor="#10B981", lw=1.1))
        ax_i.text(8, 35, "RIGTIGT (OK):\n" + notes, fontsize=6.1, color="#065F46", va="top")

        fig.savefig(IKEA_DIR / f"house_ikea_step_{snum:02d}.png", dpi=260, facecolor="white")
        plt.close(fig)
        print(f"  [OK] Genereret Rev C house_ikea_step_{snum:02d}.png")


if __name__ == "__main__":
    main()
