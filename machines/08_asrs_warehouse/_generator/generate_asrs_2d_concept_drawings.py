#!/usr/bin/env python3
"""
AAMS Machine #8 — 08_asrs_warehouse (Rev E)
Generates A3 Technical Concept Drawing PDF via Typst directly from asrs_params.yaml
and reve_verification_report.json.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import yaml

GEN_DIR = Path(__file__).resolve().parent
ROOT = GEN_DIR.parent
PARAMS_PATH = GEN_DIR / "asrs_params.yaml"
GATE_PATH = GEN_DIR / "reve_verification_report.json"
PDF_DIR = ROOT / "03_cad_and_drawings" / "2d_pdf"
TYP_PATH = GEN_DIR / "asrs_reve_2d_drawing.typ"
OUT_PDF = PDF_DIR / "AAMS_ASRS_Warehouse_2D_Koncepttegninger_RevE.pdf"


def main() -> None:
    p = yaml.safe_load(PARAMS_PATH.read_text(encoding="utf-8"))
    g = json.loads(GATE_PATH.read_text(encoding="utf-8"))
    assert g["all_passed"], "Refusing to build 2D PDF: Rev E verification gate did NOT pass!"

    PDF_DIR.mkdir(parents=True, exist_ok=True)
    typ_content = f"""
#set page(paper: "a3", flipped: true, margin: 14mm)
#set text(font: "Liberation Sans", size: 9.5pt, fill: rgb("#111827"))

#rect(width: 100%, stroke: 1.4pt + rgb("#0f172a"), inset: 8pt)[
  #grid(
    columns: (1fr, auto),
    align: (left + horizon, right + horizon),
    [
      #text(size: 16pt, weight: "bold", fill: rgb("#0f172a"))[AAMS Pakke 8 — 3×3 Automatiseret Højlager (AS/RS) · Rev E] \\
      #text(size: 10pt, fill: rgb("#334155"))[100 % 3D-printet modulær reol & base (0 mm 2020-alu) · Hybrid Ø8 mm stålstænger/LM8UU · Lukket GT2-rem gaffelslæde · 849 kr. inkl. moms]
    ],
    [
      #rect(fill: rgb("#dcfce7"), stroke: 0.8pt + rgb("#16a34a"), radius: 3pt, inset: 6pt)[
        #text(weight: "bold", fill: rgb("#166534"))[3-LAGS VERIFIKATION: PASS] \\
        #text(size: 8.5pt, fill: rgb("#166534"))[Svævende: 0 · Gennemboringer: 0 · Sweep-hits: 0]
      ]
    ]
  )
]

#v(8pt)

#grid(
  columns: (1.15fr, 1fr),
  gutter: 12pt,
  [
    #text(size: 11pt, weight: "bold", fill: rgb("#0f172a"))[1. Zonelayout (Top-Down Plan, Y = 0..282 mm, X = 0..420 mm)]
    #v(4pt)
    #rect(width: 100%, stroke: 0.8pt + rgb("#94a3b8"), inset: 8pt, fill: rgb("#f8fafc"))[
      #table(
        columns: (auto, auto, 1fr),
        stroke: 0.5pt + rgb("#cbd5e1"),
        inset: 5pt,
        [*Zone*], [*Y-interval*], [*Indhold & kollisionsfri garanti*],
        [Zone 1: Kranmast & X/Z-stænger], [Y = 0..76 mm], [2× Ø8 mm X-stænger (Y=22, 62; Z=34) + 2× Ø8 mm Z-stænger (Y=42) + T8×2 spindel + topmonteret NEMA 17 Z],
        [Zone 2: Lukket gaffel & gang], [Y = 58..170 mm], [Gaffelbakke (Y=58..162) + NEMA 17 pancake under bakke + 90 mm gaffelblad (indtrukket Y=72..162, 8 mm fri af reol)],
        [Zone 3: 3×3 Printet reol + I/O], [Y = 170..240 mm], [3×2 printmoduler (X=20..260, Z=16..270) + I/O-station (X=302..378, Z=114,2 mm = Rev L1 bånd) · 38 mm central gaffelslids],
        [Zone 4: Elektronikboks], [Y = 240..282 mm], [Monteret plant på reolens bagvæg (X=40..190, Z=24..134) · 100 % uden for alle bevægelige og faste dele],
      )
    ]

    #v(8pt)
    #text(size: 11pt, weight: "bold", fill: rgb("#0f172a"))[2. Hovedmål & Grænseflader (Single Source of Truth: asrs_params.yaml)]
    #v(4pt)
    #table(
      columns: (1.2fr, 1fr, 1.4fr),
      stroke: 0.5pt + rgb("#cbd5e1"),
      inset: 5pt,
      [*Parameter*], [*Rev E Værdi*], [*Kommentar*],
      [Total ydre ramme (X × Y × Z)], [420 × 282 × 366 mm], [Passer direkte på labbord ved 02_modular_conveyor],
      [Printbed-krav (alle printemner)], [≤ 210 × 200 mm], [4 bundfliser (210×120) + 6 reolmoduler (80×70×130)],
      [Reol-kolonner (3×3 = 9 pladser)], [X = 60, 140, 220 mm], [80 mm moduldeling · 38 mm fri gaffelåbning],
      [Reol-niveauer (pallehvile)], [Z = 80, 155, 230 mm], [75 mm lodret deling · 6 mm løfteslag],
      [I/O-overlevering (Rev L1)], [X = 340 mm, Z = 114,2 mm], [1:1 højde med 02_modular_conveyor Rev L1],
      [Mini-palle & CONV_12 puck], [56×56×15 mm · Ø35×18 mm], [30×9 mm gaffeltunnel · 4 mm puck-lomme],
      [Gaffelslag (1-vejs lukket GT2)], [Y_fork = 0..66 mm], [24 mm støtte i bakke ved fuldt udtræk (Y=138..228)],
      [X/Z kabelkæder + 4 ankre], [PETG · 10×10 mm indvendigt], [Konceptled · 14 mm højde · 0 kr. ekstra; hængsler/pasning ikke valideret],
      [Alu-profil 2020 forbrug], [0 mm (0 kr.)], [100 % erstattet af 3D-printede moduler],
    )
  ],
  [
    #text(size: 11pt, weight: "bold", fill: rgb("#0f172a"))[3. Stykliste & Budget (Rev E — 849 kr. inkl. moms)]
    #v(4pt)
    #table(
      columns: (auto, 1fr, auto, auto),
      stroke: 0.5pt + rgb("#cbd5e1"),
      inset: 4.5pt,
      [*Pos*], [*Komponent*], [*Antal*], [*DKK inkl. moms*],
      [1], [PETG filament 2,0 kg (reol, bundfliser, vogn, paller, e-boks)], [1], [130,00],
      [2], [Ø8 mm hærdet stålstang (2× 400 mm X + 2× 300 mm Z)], [4], [88,00],
      [3], [LM8UU lineærlejer (4× X + 4× Z)], [8], [48,00],
      [4], [NEMA 17 (17HS4401) til X- og Z-akse], [2], [150,00],
      [5], [NEMA 17 pancake 17HS08-1004S (42×42×20 mm)], [1], [75,00],
      [6], [T8×2 300 mm selvlåsende spindel + møtrik + kobling + 608ZZ], [1], [55,00],
      [7], [GT2 6 mm rem (2 m) + 2× 20T trisser + 2× løbehjul], [1], [45,00],
      [8], [ESP32 DevKit + 3× TMC2209 + LM2596S 5V buck], [1], [131,00],
      [9], [6× mikroswitch endestop (X/Z/Y) + 2× IR pallesensor], [1], [42,00],
      [10], [12 V 3 A PSU + hovedafbryder + 3 A sikring + WAGO 221-415 + M3/M4], [1], [85,00],
      [*SUM*], [*Komplet Rev E kit (679,20 kr. ekskl. moms)*], [], [*849,00*],
    )

    #v(8pt)
    #text(size: 11pt, weight: "bold", fill: rgb("#0f172a"))[4. Elektrisk Sikkerhed & Verifikationsprotokol]
    #v(4pt)
    #rect(width: 100%, stroke: 0.8pt + rgb("#94a3b8"), inset: 8pt, fill: rgb("#f8fafc"))[
      - *Forsyning:* 12 V DC SELV / 3 A sikring · Fysisk hovedafbryder bryder motorstrømmen.
      - *Kabelføring:* PG7 → base → X-kæde → X-vogn → Z-kæde → Y-motor, Y-endestop og fork-IR. Mast → Z-motor og Z-endestop. Fast gren → X-motor, X-endestop og I/O-IR. Rød/sort: forsyning, blå/grøn: motor/signal, gul: sensor.
      - *Homing-rækkefølge:* `Y_HOME` først → `Z_MIN` → `X_MIN` (aldrig X/Z-bevægelse før gaffel er fuldt inde).
      - *OpenCASCADE 3-lags gate:*
        1. `CONNECTIVITY_GRAPH`: {g['gate_1_connectivity']['connected_count']}/{g['gate_1_connectivity']['total_parts']} emner forbundet (`0` svævende).
        2. `STATIC_SOLID_INTERFERENCE`: {g['gate_2_static_interference']['checked_aabb_pairs']} par kontrolleret (`0` gennemboringer > 0,5 mm³).
        3. `CONTINUOUS_SWEEP`: {g['gate_3_continuous_sweep']['poses_tested']} yder-/indkørselspositioner (`0` kollisioner).
    ]
  ]
)

#v(1fr)
#line(length: 100%, stroke: 0.8pt + rgb("#0f172a"))
#grid(
  columns: (1fr, auto, auto, auto),
  gutter: 16pt,
  [*Aarhus Maskinmesterskole (AAMS) — OpenSource Robotlab*],
  [Tegning: AAMS-ASRS-RevE],
  [Dato: {p['meta']['date']}],
  [Licens: CERN-OHL-S v2 / MIT]
)
"""
    TYP_PATH.write_text(typ_content, encoding="utf-8")
    subprocess.run(["/home/aso/.local/bin/typst", "compile", str(TYP_PATH), str(OUT_PDF)], check=True)
    print(f"[Rev E 2D PDF] Compiled {OUT_PDF.name}")


if __name__ == "__main__":
    main()
