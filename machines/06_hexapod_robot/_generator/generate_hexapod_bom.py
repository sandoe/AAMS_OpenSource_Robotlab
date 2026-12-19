#!/usr/bin/env python3
"""Genererer 01_bom/bom_priser_dkk.csv + stykliste.md for alle 4 hexapod-varianter.

PETG-forbrug og printtid kommer fra 02_print_files/prusa_slice_report.json (PrusaSlicer 2.9.6).
Priserne er ESTIMEREDE listepriser inkl. 25 % moms (ikke live-verificeret mod webshops).
Alle leverandoerer er danske: bitbyg.dk, 3deksperten.dk, dk.rs-online.com, modelhobbyshop.dk, let-elektronik.dk.
"""
from __future__ import annotations

import csv
import io
import json
import math
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOM = ROOT / "01_bom"
REPORT = ROOT / "02_print_files" / "prusa_slice_report.json"
PETG_KR_PR_KG = Decimal("190")

BIT, DEK, RS, MHS, LET = "bitbyg.dk", "3deksperten.dk", "dk.rs-online.com", "modelhobbyshop.dk", "let-elektronik.dk"

# Print-koersler pr. variant: (plade-prefix, antal gange pladen printes)
RUNS = {
    "MINI": [("Pakke6_Mini_", 1)],
    "HEAVY": [("Pakke6_Heavy_", 1)],
    "CARRIER": [("Pakke6_Carrier_", 1), ("Pakke6_Carrier_Plade1b", 2), ("Pakke6_Carrier_Plade4", 1)],  # Arc x3, Tibia x2
    "TANK": [("Pakke6_Tank_", 1), ("Pakke6_Carrier_Plade1a", 1), ("Pakke6_Carrier_Plade1b", 3), ("Pakke6_Carrier_Plade1c", 1)],
}
NAMES = {
    "MINI": "Kompakt Lab-Hexapod (18x MG90S)",
    "HEAVY": "Stor Heavy Hexapod (18x MG996R)",
    "CARRIER": "Carrier v2 3:1 Gearet (18x DS3218 270 grader)",
    "TANK": "Tank T8 Spindel (6x NEMA 17 + 6x swing-servo)",
}
# (kategori, tekst, antal, enhedspris, leverandoer, note)
COMMON_CTRL = [
    ("Styring", "ESP32-WROOM-32 DevKit V1 (30-pin)", 1, "69", BIT, "Firmware: 06_firmware/esp32"),
    ("Styring", "MPU6050 6-DOF IMU (valgfri men medregnet)", 1, "25", BIT, "I2C 0x68 - selv-nivellering"),
    ("Styring", "HC-SR04P ultralyd 3,3 V (front-hoved)", 1, "19", BIT, "Forhindringsundvigelse"),
]
PCA2 = ("Styring", "PCA9685 16-kanals I2C PWM-driver", 2, "39", BIT, "Adresse 0x40 hoejre ben 0-2 og 0x41 venstre ben 3-5")
PCA1 = ("Styring", "PCA9685 16-kanals I2C PWM-driver", 1, "39", BIT, "Adresse 0x40 - 6x swing-servo kanal 0-5")
ITEMS: dict[str, list] = {
    "MINI": [
        ("Servoer", "MG90S metal-gear mikroservo", 18, "24", BIT, "6 ben x 3 akser"),
        *COMMON_CTRL, PCA2,
        ("Stroem", "5 V / 10 A switch-stroemforsyning + WAGO 221 fordeler", 1, "115", BIT, "Separat 5 V skinne pr. PCA9685"),
        ("Befaestigelse", "M3 skruesaet + M3 smelteindsatse + nylon-laasemoetrikker + strips", 1, "48", DEK, "ISO 4762"),
    ],
    "HEAVY": [
        ("Servoer", "MG996R metal-gear standardservo", 18, "62", MHS, "6 ben x 3 akser"),
        ("Lejer", "625ZZ kuglelejer 5x16x5 mm (modhold coxa og femur)", 12, "7", RS, "Heavy: 2 lejer pr. ben"),
        *COMMON_CTRL, PCA2,
        ("Stroem", "5 V / 10 A switch-stroemforsyning + WAGO 221 fordeler", 1, "115", BIT, "Separat 5 V skinne pr. PCA9685"),
        ("Befaestigelse", "M3 skruesaet + M3 smelteindsatse + nylon-laasemoetrikker + strips", 1, "58", DEK, "ISO 4762"),
    ],
    "CARRIER": [
        ("Servoer", "DS3218 20 kg digital servo 270 grader", 18, "119", MHS, "3:1 gear paa femur"),
        ("Lejer", "608ZZ kuglelejer 8x22x7 mm (gear og coxa)", 12, "6", RS, "2 lejer pr. ben"),
        *COMMON_CTRL, PCA2,
        ("Stroem", "6 V / 20 A switch-stroemforsyning + WAGO 221 fordeler", 1, "249", LET, "Separat skinne pr. PCA9685"),
        ("Befaestigelse", "M3/M4/M5 skruesaet + M3 smelteindsatse + nylon-laasemoetrikker + strips", 1, "89", DEK, "Belly-adapter 8x M4x16"),
    ],
    "TANK": [
        ("Aktuator", "NEMA 17 stepper 1,7 A", 6, "119", LET, "1 pr. ben - vertikal Z"),
        ("Aktuator", "TMC2209 stepper-driver (UART)", 6, "49", BIT, "1600 mikrotrin/mm"),
        ("Aktuator", "T8x2 trapezspindel 300 mm + messingmoetrik", 6, "74", DEK, "Selvlaasende"),
        ("Aktuator", "2020 V-Slot aluprofil 350 mm", 6, "35", DEK, "Z-taarn"),
        ("Servoer", "MG996R metal-gear standardservo (horisontal swing)", 6, "62", MHS, "1 pr. ben"),
        ("Lejer", "608ZZ kuglelejer 8x22x7 mm", 18, "6", RS, "3 pr. ben"),
        *COMMON_CTRL, PCA1,
        ("Stroem", "24 V / 5 A switch-stroemforsyning (motor)", 1, "189", RS, "TMC2209 motorforsyning"),
        ("Stroem", "5 V / 5 A UBEC + WAGO 221 fordeler", 1, "69", LET, "Servo og logik"),
        ("Befaestigelse", "M3/M4/M5 skruesaet + M3 smelteindsatse + nylon-laasemoetrikker + strips", 1, "99", DEK, "Z-taarn og swing-arme"),
    ],
}


def money(d: Decimal) -> str:
    q = d.quantize(Decimal("0.01"), ROUND_HALF_UP)
    return f"{q:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mat_stats(variant: str) -> tuple[float, int]:
    rep = json.loads(REPORT.read_text())
    plates = {p["plate"]: p for p in rep["plates"]}
    g = s = 0.0
    for prefix, mult in RUNS[variant]:
        for name, p in plates.items():
            if name.startswith(prefix):
                g += p["filament_g"] * mult
                s += p["time_s"] * mult
    return g, int(s)


def runs_count(variant: str) -> int:
    rep = json.loads(REPORT.read_text())
    return sum(mult * sum(1 for p in rep["plates"] if p["plate"].startswith(prefix)) for prefix, mult in RUNS[variant])


def build() -> dict:
    rows = []
    summary = {}
    for v, items in ITEMS.items():
        g, secs = mat_stats(v)
        kg = Decimal(math.ceil(g)) / 1000
        full = list(items) + [("3D-print", f"PETG filament - {math.ceil(g)} g slicet (PrusaSlicer 2.9.6, {runs_count(v)} printkoersler)", kg, str(PETG_KR_PR_KG), DEK, "Antal i kg")]
        total = Decimal(0)
        for i, (cat, txt, qty, unit, sup, note) in enumerate(full, 1):
            q, u = Decimal(str(qty)), Decimal(unit)
            line = (q * u).quantize(Decimal("0.01"), ROUND_HALF_UP)
            total += line
            qs = f"{q:.3f}".replace(".", ",") if isinstance(qty, Decimal) else str(qty)
            rows.append([v, str(i), cat, txt, qs, money(u), money(line), sup, note])
        ex = (total / Decimal("1.25")).quantize(Decimal("0.01"), ROUND_HALF_UP)
        rows.append([v, "TOTAL", "SUM", f"SAMLET PRIS INKL. MOMS - {NAMES[v]}", "1", "-", money(total), "-", "Estimeret listepris"])
        rows.append([v, "TOTAL_EKSKL_MOMS", "SUM", f"SAMLET PRIS EKSKL. MOMS - {NAMES[v]}", "1", "-", money(ex), "-", "Total / 1,25"])
        summary[v] = dict(total=total, ex=ex, g=g, secs=secs, runs=runs_count(v))
    hdr = ["Variant", "Pos", "Kategori", "Varenavn_Specifikation", "Antal", "Enhedspris_DKK_inkl_moms",
           "Linjetotal_DKK_inkl_moms", "Leverandoer", "Noter"]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(hdr)
    w.writerows(rows)
    (BOM / "bom_priser_dkk.csv").write_text(buf.getvalue(), encoding="utf-8")
    return summary


def fmt_t(s: int) -> str:
    return f"{s // 3600} t {(s % 3600) // 60} m"


def write_md(sm: dict) -> None:
    L = ["# Stykliste (BOM) - AAMS Pakke 6: 18-DOF Hexapod Robot (Mini, Heavy, Carrier, Tank)", "",
         "> Autogenereret af `_generator/generate_hexapod_bom.py` fra `bom_priser_dkk.csv`-data og `02_print_files/prusa_slice_report.json`.",
         "> **Priser er estimerede listepriser inkl. 25 % moms og er ikke live-verificeret mod butikkerne** - tjek lagerstatus og pris foer bestilling.",
         "> Alle leverandoerer er danske: `bitbyg.dk`, `3deksperten.dk`, `dk.rs-online.com`, `modelhobbyshop.dk`, `let-elektronik.dk` (0 udenlandske).", "",
         "| Variant | Printkoersler | PETG (slicet) | Printtid (MK4, ialt) | Total inkl. moms | Total ekskl. moms |", "|---|---:|---:|---:|---:|---:|"]
    for v, s in sm.items():
        L.append(f"| **{NAMES[v]}** | {s['runs']} | {s['g']:.1f} g | {fmt_t(s['secs'])} | **{money(s['total'])} kr.** | {money(s['ex'])} kr. |")
    L += ["",
          "Printkoersler: Mini 4 / Heavy 5 / Carrier 9 (6 plader + 2 ekstra Chassis Arc + 1 ekstra Tibia) / Tank 7 (3x Chassis Arc + Belly Adapter A og B + 2 Tank-plader). "
          "De 17 unikke plader og vaegt pr. plade staar i `02_print_files/README.md`.", "",
          "Alle varianter bruger `ESP32` + `PCA9685` (`0x40` = hoejre ben 0-2, `0x41` = venstre ben 3-5; Tank: kun `0x40`), `MPU6050` og `HC-SR04P` (indregnet).", "",
          "Fuld linjeliste pr. variant (9 kolonner, `;`-separeret, `csv.DictReader`-kompatibel): `bom_priser_dkk.csv`.", ""]
    (BOM / "stykliste.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    sm = build()
    write_md(sm)
    for v, s in sm.items():
        print(f"{v:8s} runs={s['runs']} PETG={s['g']:.2f} g time={fmt_t(s['secs'])} incl={money(s['total'])} excl={money(s['ex'])}")
