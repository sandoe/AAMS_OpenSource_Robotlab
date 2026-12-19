# AAMS Pakke 5 — 4-Akset SCARA Robot (`RRPR`, Rev A)

**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · Kompatibel med **Pakke 2 Transportbånd Rev K2** og **Pakke 3 Delta-værktøjer**.

## Nøglespecifikationer
- **Kinematik:** 4-akset industriel SCARA (`RRPR`: $\theta_1, \theta_2, Z, \theta_4$) med analytisk invers kinematik (albue-venstre / albue-højre)
- **Rækkevidde:** $L_1 = 150\text{ mm}$, $L_2 = 130\text{ mm}$ → **$R_{\max} = 280\text{ mm}$**
- **Z-akse (lineær løft):** NEMA 17 + T8×8 trapezspindel (300 mm) + TMC2209 UART/StallGuard4 (`Z_tcp = 15–175 mm`, når både bord-pucks og transportbånd!)
- **Værktøjsflange:** `32 × 18 mm` (4× M3) — **100 % kompatibel** med alle Delta-værktøjer (Parallelgriber, Sugekop, Elektromagnet, Pen/Plotter)
- **Nyttelast:** Standard **100 g nominelt (verificeret SF ≥ 1,5, se `04_calculations/`)** · **Heavy Duty-opgradering (`MGN12H` + 2× `DS3218` + `MG996R` griber): 1,5–2,0 kg!** (`Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf`)
- **Styring:** ESP32 + PCA9685 + TMC2209 + valgfri W5500 SPI-udvidelse (Ethernet, ikke i basis-BOM) (Modbus TCP) + indbygget Web-UI

> ⚠️ **Ærlig begrænsning (direkte-drev):** MG996R's interne udgangsleje bærer **hele armlasten** (ingen ekstern J-lejring). Producenten oplyser **ikke** tilladt bøjningsmoment → hold nyttelast **≤ 100 g** til undervisning. MG996R-batches varierer i mekanisk vandring mellem **~159° og 180°** — **verificér vandringen ved indkøb** (J2 kræver 165°).

> Bevægelsesprofil: quintic smoothstep, **1350 ms pr. 90°** → tangentialaccel. ≈ 1,39 m/s² ved R = 280 mm (≤ 1,50 m/s²).

## Mappestruktur
- `04_calculations/` — Styrkeberegning (`calc_strength.py`)
- `01_bom/` — Dansk stykliste og budget (`bom_priser_dkk.csv`, `stykliste.md`)
- `02_print_files/` — Færdige `.3mf` byggeplader til Bambu/Orca, Prusa MK4 og Creality
- `03_cad_and_drawings/` — 11 OpenCASCADE `.step` / `.stl` filer + 2D ISO A3 tegningssæt
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`) med fotorealistiske Cycles-billeder
- `06_firmware/` — ESP32 firmware (analytisk IK + TMC2209 + Modbus TCP) & Python-klient


## Mekaniske revisionsmål
Indre TCP-radius 108,7 mm (√(150²+130²−2·150·130·cos 45°) = 108,733 mm).
T8/NEMA17-akse X = 32,0 mm; 300 mm T8 fra global Z = 45 til 345 mm; topkappe Z = 284 mm; 1× 608ZZ i topkappen (7,0 mm indgreb).
**Direkte-drev:** J1/J2 (MG996R) og J4 (SG90) har servoens udgangsaksel koaksial med leddet; 25T alu-horn (J1/J2) og SG90-rundhorn (J4) sidder i hornlommer i den tilstødende del. Ingen J-stifter/J-lejer.
Ledområder (servoer 0–180°): J1 ±90°, J2 −135…+30° (albue-højre), J4 ±90°.
Styrkeberegning: `04_calculations/calc_strength.py` (SF ≥ 1,50 ved 100 g @ 1,5 m/s²).
Printfiler (MK4 250 × 210 mm): se `02_print_files/README.md`.
