#!/usr/bin/env python3
"""
Genererer 2 knivskarpe 300-DPI visuelle komponent-plancher (12 individuelle kort)
til AAMS Pakke 4 IoT Smart House (Rev B) samleguide.tex:
  1. comp_atlas_controllers_actuators.png (ESP32, LM2596S+WAGO, MOSFET, Varmer+4010, 3x SG90, WS2812B+Buzzer)
  2. comp_atlas_sensors.png (INA219, DHT22, BH1750, AM312 PIR, Reed+Endestop, Vandlækage)
"""

from __future__ import annotations

import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

OUT_DIR = Path(__file__).resolve().parent.parent / "05_assembly_guide" / "images"


def _card_frame(ax: plt.Axes, num: int, title: str, subtitle: str, accent: str) -> None:
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((1.5, 1.5), 97, 97, boxstyle="round,pad=0.3,rounding_size=3.5",
                                facecolor="#FFFFFF", edgecolor="#CBD5E1", lw=1.3))
    ax.add_patch(FancyBboxPatch((3.5, 81), 93, 15, boxstyle="round,pad=0.2,rounding_size=2.2",
                                facecolor="#0F172A", edgecolor="#0F172A"))
    ax.add_patch(FancyBboxPatch((5.5, 83.5), 11, 10, boxstyle="round,pad=0.1,rounding_size=1.8",
                                facecolor=accent, edgecolor="white", lw=0.9))
    ax.text(11.0, 88.5, f"{num:02d}", fontsize=8.5, fontweight="bold", color="white", ha="center", va="center")
    ax.text(19.5, 90.8, title, fontsize=8.0, fontweight="bold", color="white", ha="left", va="center")
    ax.text(19.5, 84.8, subtitle, fontsize=6.2, color="#CBD5E1", ha="left", va="center")


def _footer(ax: plt.Axes, lines: list[str], bg: str = "#F8FAFC", edge: str = "#CBD5E1") -> None:
    ax.add_patch(FancyBboxPatch((4, 4), 92, 24, boxstyle="round,pad=0.2,rounding_size=2",
                                facecolor=bg, edgecolor=edge, lw=0.9))
    for i, ln in enumerate(lines[:3]):
        ax.text(7, 23.0 - i * 7.2, ln, fontsize=6.2, color="#0F172A", va="center", ha="left",
                fontweight="bold" if i == 0 else "normal")


def build_planche_a() -> None:
    fig, axes = plt.subplots(2, 3, figsize=(13.2, 8.2), dpi=280, facecolor="#F8FAFC")
    axes = axes.flatten()

    # 01: ESP32 DevKit V1
    ax = axes[0]
    _card_frame(ax, 1, "ESP32 DevKit V1 (30-pin)", "Hovedcontroller • HOUSE_01", "#0284C7")
    ax.add_patch(FancyBboxPatch((18, 36), 64, 36, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#0F766E", edgecolor="#0F172A", lw=1.3))
    ax.add_patch(Rectangle((20, 44), 22, 20, facecolor="#CBD5E1", edgecolor="#334155", lw=1.1))
    ax.text(31, 54, "ESP32\nWROOM", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", va="center")
    ax.add_patch(Rectangle((76, 48), 9, 12, facecolor="#94A3B8", edgecolor="#0F172A", lw=1.0))
    ax.text(80.5, 54, "USB", fontsize=5.2, fontweight="bold", color="white", ha="center", va="center")
    for px in range(24, 75, 4):
        ax.add_patch(Circle((px, 38.5), 1.0, facecolor="#FACC15", edgecolor="#713F12", lw=0.4))
        ax.add_patch(Circle((px, 69.5), 1.0, facecolor="#FACC15", edgecolor="#713F12", lw=0.4))
    ax.text(58, 54, "VIN=5,00V\n3V3 • GND\nVSPI FRI!", fontsize=5.8, fontweight="bold", color="white", ha="center", va="center")
    _footer(ax, [
        "Montage: 4x M3x6 på standoffs i HOUSE_01 (USB ud bagud)",
        "Strøm: VIN = 5,00 V fra LM2596S • Fælles GND i WAGO",
        "Bus: SDA=21, SCL=22 • VSPI (18/19/23/5) fri til W5500",
    ])

    # 02: LM2596S + WAGO 221-415
    ax = axes[1]
    _card_frame(ax, 2, "LM2596S Buck + 2× WAGO", "5,00 V Regulator • HOUSE_01", "#DC2626")
    ax.add_patch(FancyBboxPatch((8, 40), 48, 30, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#1D4ED8", edgecolor="#0F172A", lw=1.2))
    ax.add_patch(Rectangle((24, 52), 11, 11, facecolor="#0284C7", edgecolor="white", lw=0.9))
    ax.add_patch(Circle((29.5, 57.5), 2.3, facecolor="#FDE047", edgecolor="#713F12", lw=0.7))
    ax.text(29.5, 45.5, "TRIM = 5,00V!", fontsize=5.6, fontweight="bold", color="#FEF08A", ha="center")
    ax.text(13, 55, "IN\n12V", fontsize=5.4, fontweight="bold", color="white", ha="center", va="center")
    ax.text(51, 55, "OUT\n5,0V", fontsize=5.4, fontweight="bold", color="#BBF7D0", ha="center", va="center")
    # WAGO 221
    ax.add_patch(FancyBboxPatch((64, 42), 28, 26, boxstyle="round,pad=0.2,rounding_size=1.5", facecolor="#E2E8F0", edgecolor="#334155", lw=1.1))
    for i in range(5):
        ax.add_patch(Rectangle((66.5 + i * 4.8, 54), 3.6, 11, facecolor="#EA580C", edgecolor="#7C2D12", lw=0.6))
    ax.text(78, 47, "WAGO 221", fontsize=5.8, fontweight="bold", color="#0F172A", ha="center")
    _footer(ax, [
        "STOP! Mål OUT+/OUT- = 5,00 V ±0,05 V FØR ESP32!",
        "Montage: 2x M3x6 (diagonalt) i HOUSE_01 (PETG)",
        "WAGO: 1x til 12V-skinne (efter INA219), 1x til stjerne-GND",
    ], bg="#FEF2F2", edge="#EF4444")

    # 03: 2-Ch AOD4184 MOSFET
    ax = axes[2]
    _card_frame(ax, 3, "2-Ch AOD4184 MOSFET", "12 V PWM Driver • HOUSE_01", "#EA580C")
    ax.add_patch(FancyBboxPatch((16, 36), 68, 36, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#1E293B", edgecolor="#0F172A", lw=1.2))
    for cy, lbl, gpio in [(60, "Ch1: 4010 Blæser", "GPIO 25"), (45, "Ch2: 27 Ω Varmer", "GPIO 26")]:
        ax.add_patch(Rectangle((20, cy - 4.5), 14, 9, facecolor="#16A34A", edgecolor="white", lw=0.7))
        ax.text(27, cy, gpio, fontsize=5.2, fontweight="bold", color="white", ha="center", va="center")
        ax.add_patch(Rectangle((40, cy - 5), 14, 10, facecolor="#334155", edgecolor="#94A3B8", lw=0.8))
        ax.text(47, cy, "FET", fontsize=5.2, fontweight="bold", color="#FDE047", ha="center", va="center")
        ax.add_patch(Rectangle((60, cy - 4.5), 20, 9, facecolor="#0284C7", edgecolor="white", lw=0.7))
        ax.text(70, cy, lbl, fontsize=4.8, fontweight="bold", color="white", ha="center", va="center")
    _footer(ax, [
        "Montage: 4x M3x6 på standoffs i midten af HOUSE_01",
        "Indgang: 3,3 V PWM fra GPIO 25 (blæser) & GPIO 26 (varme)",
        "Udgang: 12 V DC (0,5 mm² silikoneledning) — 0 køleplade",
    ])

    # 04: 27 Ohm Varmer + 4010 Blæser
    ax = axes[3]
    _card_frame(ax, 4, "27 Ω Varmer + 4010 Blæser", "PID Varme & VAV • HOUSE_12/04", "#D97706")
    # 27 Ohm ceramic resistor
    ax.add_patch(Rectangle((8, 46), 36, 13, facecolor="#F8FAFC", edgecolor="#475569", lw=1.3))
    ax.text(26, 52.5, "27 Ω 10W\n5,33 W @ 12V", fontsize=5.6, fontweight="bold", color="#0F172A", ha="center", va="center")
    ax.add_patch(Rectangle((6, 42), 40, 4, facecolor="#EA580C", edgecolor="#7C2D12", lw=0.8))
    ax.text(26, 37.5, "PETG holder + Ø6 hul ned", fontsize=5.2, fontweight="bold", color="#9A3412", ha="center")
    # 4010 Fan
    ax.add_patch(FancyBboxPatch((56, 38), 34, 34, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#1E293B", edgecolor="#0F172A", lw=1.2))
    ax.add_patch(Circle((73, 55), 13.5, facecolor="#334155", edgecolor="#94A3B8", lw=1.0))
    ax.add_patch(Circle((73, 55), 5.0, facecolor="#0F172A", edgecolor="#CBD5E1", lw=0.8))
    for a in range(0, 360, 60):
        r = math.radians(a)
        ax.plot([73 + 5 * math.cos(r), 73 + 12.5 * math.cos(r)], [55 + 5 * math.sin(r), 55 + 12.5 * math.sin(r)], color="#94A3B8", lw=2.2)
    ax.text(73, 33.5, "4010: Luft OPAD!", fontsize=5.4, fontweight="bold", color="#0369A1", ha="center")
    _footer(ax, [
        "Varmer: 2x M3x8 i PETG HOUSE_12 • Kabel gennem Ø6 hul",
        "Blæser: 4x M3x16 i HOUSE_04 krave (blæser OP mod skorsten)",
        "Sikkerhed: FW cutoff ved 55 °C • Kun PETG ved varmer!",
    ])

    # 05: 3x SG90 Servoer
    ax = axes[4]
    _card_frame(ax, 5, "3× SG90 Mikro-Servoer", "Dør (33) • Vindue (14) • Spjæld (32)", "#2563EB")
    for idx_s, (sx, lbl, pin) in enumerate([(20, "Dør\nHOUSE_07", "GPIO 33"), (50, "Vindue\nHOUSE_06", "GPIO 14"), (80, "Spjæld\nHOUSE_10", "GPIO 32")]):
        ax.add_patch(Rectangle((sx - 9, 41), 18, 22, facecolor="#2563EB", edgecolor="#0F172A", lw=1.1))
        ax.add_patch(Rectangle((sx - 12, 57), 24, 3, facecolor="#1D4ED8", edgecolor="#0F172A", lw=0.8))
        ax.add_patch(Circle((sx - 3, 66), 3.8, facecolor="white", edgecolor="#0F172A", lw=0.9))
        ax.plot([sx - 3, sx + 7], [66, 66], color="white", lw=3.0)
        ax.text(sx, 50, pin, fontsize=5.4, fontweight="bold", color="white", ha="center", va="center")
        ax.text(sx, 35.5, lbl, fontsize=5.2, fontweight="bold", color="#0F172A", ha="center", va="center")
    _footer(ax, [
        "Nulstil alle 3 til 0° (lukket) FØR horn monteres!",
        "Dør: Koaksial i top-slids • Vindue: M2x10 stift i slids",
        "Kabel: Brun=GND, Rød=5,00 V, Orange=Signal (via gavl-riller)",
    ])

    # 06: WS2812B LED + Piezo Buzzer
    ax = axes[5]
    _card_frame(ax, 6, "WS2812B LED + Buzzer", "Loftskinner (16) & Alarm (17)", "#16A34A")
    # LED strip
    ax.add_patch(Rectangle((8, 56), 56, 12, facecolor="#F8FAFC", edgecolor="#0F172A", lw=1.1))
    for i in range(4):
        ax.add_patch(Rectangle((12 + i * 13, 58.5), 7, 7, facecolor="#FDE047", edgecolor="#CA8A04", lw=0.9))
    ax.text(36, 51, "DIN (pil ->) via 330 Ω til GPIO 16", fontsize=5.4, fontweight="bold", color="#166534", ha="center")
    # Piezo buzzer
    ax.add_patch(Circle((80, 56), 11, facecolor="#0F172A", edgecolor="#475569", lw=1.2))
    ax.add_patch(Circle((80, 56), 3.5, facecolor="#CBD5E1", edgecolor="#0F172A", lw=0.8))
    ax.text(80, 41, "Buzzer (+17/-GND)", fontsize=5.2, fontweight="bold", color="#0F172A", ha="center")
    _footer(ax, [
        "LED: Zone 1 (0..3) under HOUSE_04 • Zone 2 (4..7) på HOUSE_05",
        "KRITISK: 330 Ω seriemodstand på DATA + 5,00 V fra LM2596S",
        "Buzzer: Klikkes i Ø12,5 mm hul i HOUSE_10 (3,3 V aktiv)",
    ])

    fig.suptitle("AAMS IoT Smart House (Rev B) — Komponent-for-Komponent Montageguide: Controller, Strøm & Aktuatorer",
                 fontsize=11.5, fontweight="bold", color="#0F172A", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(OUT_DIR / "comp_atlas_controllers_actuators.png", dpi=280, facecolor="#F8FAFC")
    plt.close(fig)


def build_planche_b() -> None:
    fig, axes = plt.subplots(2, 3, figsize=(13.2, 8.2), dpi=280, facecolor="#F8FAFC")
    axes = axes.flatten()

    # 07: INA219 Energimåler
    ax = axes[0]
    _card_frame(ax, 7, "INA219 Energimåler", "I²C 0x40 (Højside 12 V) • HOUSE_01", "#0284C7")
    ax.add_patch(FancyBboxPatch((22, 39), 56, 32, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#1D4ED8", edgecolor="#0F172A", lw=1.2))
    ax.add_patch(Rectangle((40, 54), 18, 9, facecolor="#0F172A", edgecolor="#CBD5E1", lw=0.9))
    ax.text(49, 58.5, "R100", fontsize=5.8, fontweight="bold", color="#FDE047", ha="center", va="center")
    ax.add_patch(Rectangle((25, 62), 12, 7, facecolor="#16A34A", edgecolor="white", lw=0.8))
    ax.text(31, 65.5, "VIN+", fontsize=5.2, fontweight="bold", color="white", ha="center", va="center")
    ax.add_patch(Rectangle((63, 62), 12, 7, facecolor="#EA580C", edgecolor="white", lw=0.8))
    ax.text(69, 65.5, "VIN-", fontsize=5.2, fontweight="bold", color="white", ha="center", va="center")
    ax.text(50, 44, "VCC(3,3V) • GND • SCL(22) • SDA(21)", fontsize=5.0, fontweight="bold", color="white", ha="center")
    _footer(ax, [
        "Montage: 2x M3x6 på standoffs i HOUSE_01 (ved DC-jack)",
        "Højside-serie: 12V PSU+ -> VIN+ | VIN- -> WAGO 12V!",
        "Måler hele husets spænding, strøm og effekt i realtid",
    ])

    # 08: DHT22 Temp & Fugt
    ax = axes[1]
    _card_frame(ax, 8, "DHT22 Temp & Fugtighed", "1-Wire GPIO 4 • HOUSE_05 Stue", "#16A34A")
    ax.add_patch(FancyBboxPatch((34, 42), 32, 32, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#F8FAFC", edgecolor="#334155", lw=1.3))
    for gy in (50, 56, 62, 68):
        for gx in (40, 47, 54, 60):
            ax.add_patch(Rectangle((gx - 2, gy - 1.5), 4, 3, facecolor="#CBD5E1", edgecolor="#64748B", lw=0.5))
    for idx_p, (px, pl) in enumerate([(39, "3,3V"), (46, "DATA\nGP4"), (54, "NC"), (61, "GND")]):
        ax.plot([px, px], [42, 35], color="#94A3B8", lw=1.8)
        ax.text(px, 32.5, pl, fontsize=4.8, fontweight="bold", color="#0F172A", ha="center", va="center")
    _footer(ax, [
        "Montage: Klikkes i snap-in holder på HOUSE_05 (væk fra varme)",
        "Tilslutning: Pin 1=3,3V, Pin 2=GPIO 4 (+4,7kΩ til 3,3V), Pin 4=GND",
        "Føringsvej: Direkte ned i midterste 6x2 mm bagvægsrille",
    ])

    # 09: BH1750 Lux-sensor
    ax = axes[2]
    _card_frame(ax, 9, "BH1750 Dagslyssensor", "I²C 0x23 • HOUSE_09 Tagvindue", "#D97706")
    ax.add_patch(FancyBboxPatch((26, 40), 48, 32, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#0369A1", edgecolor="#0F172A", lw=1.2))
    ax.add_patch(Circle((50, 59), 7.5, facecolor="#FEF08A", edgecolor="#CA8A04", lw=1.2))
    ax.text(50, 59, "LUX", fontsize=6.0, fontweight="bold", color="#713F12", ha="center", va="center")
    ax.text(50, 45, "VCC(3,3V) • GND • SCL(22) • SDA(21)", fontsize=5.0, fontweight="bold", color="white", ha="center")
    _footer(ax, [
        "Montage: 2x M3x8 opadvendt i tagvinduet på HOUSE_09",
        "Tilslutning: Deles på 3,3 V I²C-bus (ADDR til GND -> 0x23)",
        "Føringsvej: Tag-stripøjer -> venstre 16x16 skakt til kælder",
    ])

    # 10: AM312 Mini-PIR
    ax = axes[3]
    _card_frame(ax, 10, "AM312 Mini-PIR Sensor", "Tilstedeværelse GPIO 35 • HOUSE_05", "#7C3AED")
    ax.add_patch(Circle((50, 57), 14, facecolor="#F8FAFC", edgecolor="#475569", lw=1.3))
    ax.add_patch(Circle((50, 57), 10, facecolor="#E2E8F0", edgecolor="#94A3B8", lw=0.8, ls="--"))
    ax.text(50, 57, "PIR\nØ12mm", fontsize=6.0, fontweight="bold", color="#0F172A", ha="center", va="center")
    for px, pl, col in [(36, "VCC 3,3V", "#DC2626"), (50, "OUT GP35", "#16A34A"), (64, "GND", "#0F172A")]:
        ax.plot([px, px], [43, 36], color=col, lw=2.0)
        ax.text(px, 33.5, pl, fontsize=5.0, fontweight="bold", color=col, ha="center")
    _footer(ax, [
        "Montage: Klikkes i Ø12,5 mm hul i HOUSE_05 (peger mod stuen)",
        "Tilslutning: 3,3 V push-pull direkte til GPIO 35 (input-only)",
        "Føringsvej: Midterste 6x2 mm rille på bagvæg -> kælder",
    ])

    # 11: Reed-kontakt + Spjæld-endestop
    ax = axes[4]
    _card_frame(ax, 11, "Reed-Kontakt + Endestop", "Dør (27) & Spjæld (13) • PULLUP", "#0F766E")
    # Reed + magnet
    ax.add_patch(Rectangle((10, 54), 32, 8, facecolor="#E0F2FE", edgecolor="#0284C7", lw=1.1))
    ax.text(26, 58, "REED (NO)", fontsize=5.4, fontweight="bold", color="#0369A1", ha="center", va="center")
    ax.add_patch(Circle((26, 44), 4.5, facecolor="#64748B", edgecolor="#0F172A", lw=1.0))
    ax.text(26, 36.5, "Ø6x2 Magnet i dør", fontsize=5.0, fontweight="bold", color="#0F172A", ha="center")
    # Microswitch
    ax.add_patch(Rectangle((58, 44), 30, 18, facecolor="#1E293B", edgecolor="#0F172A", lw=1.1))
    ax.plot([60, 86], [64, 68], color="#CBD5E1", lw=2.2)
    ax.text(73, 53, "ENDSTOP\nCOM+NO", fontsize=5.2, fontweight="bold", color="white", ha="center", va="center")
    ax.text(73, 38.5, "GPIO 13 -> GND", fontsize=5.0, fontweight="bold", color="#0F766E", ha="center")
    _footer(ax, [
        "Reed: Rille i HOUSE_07 dørkarm • Magnet limet i HOUSE_11",
        "Endestop: Ved skorstens-spjæld (HOUSE_10) -> GPIO 13 + GND",
        "Begge bruger intern INPUT_PULLUP (lukket = LOW, ingen modst.)",
    ])

    # 12: Vandlækage-sensor
    ax = axes[5]
    _card_frame(ax, 12, "Vandlækage-Sensor", "ADC1 GPIO 34 (Kun 3,3 V!) • HOUSE_03", "#DC2626")
    ax.add_patch(FancyBboxPatch((22, 40), 56, 30, boxstyle="round,pad=0.2,rounding_size=2", facecolor="#B91C1C", edgecolor="#0F172A", lw=1.2))
    for gx in range(28, 73, 6):
        ax.plot([gx, gx], [44, 65], color="#FACC15", lw=2.2)
    ax.text(50, 35, "3,3 V -> S (GPIO 34 / ADC1_CH6) -> GND", fontsize=5.2, fontweight="bold", color="#991B1B", ha="center")
    _footer(ax, [
        "Montage: Lægges i fordybningen i entré-hjørnet på HOUSE_03",
        "KRITISK: KUN 3,3 V forsyning! (5 V ødelægger ESP32 ADC1)",
        "Føringsvej: Direkte ned gennem Ø6 mm hul til kælder",
    ], bg="#FEF2F2", edge="#EF4444")

    fig.suptitle("AAMS IoT Smart House (Rev B) — Komponent-for-Komponent Montageguide: Alle 6 CTS/BMS Sensorer",
                 fontsize=11.5, fontweight="bold", color="#0F172A", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(OUT_DIR / "comp_atlas_sensors.png", dpi=280, facecolor="#F8FAFC")
    plt.close(fig)


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_planche_a()
    build_planche_b()
    print("[OK] Genereret comp_atlas_controllers_actuators.png & comp_atlas_sensors.png")
