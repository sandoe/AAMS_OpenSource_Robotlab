# AAMS Pakke 6 — 18-DOF Hexapod Robot (Mini `MG90S`, Heavy `MG996R`, Carrier 3:1, Tank T8)

**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · **6 ben × 3 frihedsgrader (Coxa, Femur, Tibia) = 18-DOF** (Tank: 6 × spindel-Z + 6 × swing).

## Fire Komplette Varianter i Samme Pakke
Alle PETG-vægte og printtider er **slicet med PrusaSlicer 2.9.6** (Prusa MK4-profil, 4 perimetre, 30 % gyroid, snug buildplate-only support) — se `02_print_files/README.md`.

| Variant | Plader (unikke `.3mf`) | Printkørsler | PETG (slicet) | Printtid (MK4) | Stykliste (est., inkl. moms) |
|---|---:|---:|---:|---:|---:|
| **Kompakt Lab-Hexapod** (`18× MG90S`, Ø 320 mm) | 4 | 4 | 343,2 g | 26 t 42 m | ~851 kr. |
| **Stor Heavy Hexapod** (`18× MG996R`, Ø 520 mm, `625ZZ`) | 5 | 5 | 792,0 g | 58 t 19 m | ~1.714 kr. |
| **Carrier 3:1** (`18× DS3218 270°`, `Z = 330 mm`) | 6 | 9 (2 ekstra Chassis Arc + 1 ekstra Tibia) | 1.276,3 g | 95 t 29 m | ~2.986 kr. |
| **Tank T8** (`6× NEMA 17 + T8×2` + 6 swing-servoer) | 2 | 7 (2 Tank-plader + 3× Chassis Arc + Belly Adapter A/B) | 1.743,4 g | 129 t 28 m | ~2.982 kr. |

**I alt 4 + 5 + 6 + 2 = 17 unikke `.3mf`-plader** (Prusa MK4 `250 × 210 mm`, alle verificeret indenfor `X ∈ [5, 245]`, `Y ∈ [5, 205]` mm inkl. 5 mm brim). Carrier printes i 9 kørsler, Tank i 7.
Mini/Heavy-tabellen ovenfor erstatter de tidligere cirka-tal (0,45 / 1,1 kg).

## Fælles Styring & Funktioner
- **Controller:** `ESP32-WROOM-32` + **`2× PCA9685`** (`0x40` = **højre** 3 ben (0–2: `+45°`, `0°`, `−45°`), `0x41` = **venstre** 3 ben (3–5: `+135°`, `180°`, `−135°`); Tank T8: kun `0x40`, 6 swing-servoer på kanal 0–5)
- **Gangarter (Gaits):** Tripod (hurtig), Wave (ekstra stabil) og Ripple — styret via indbygget WiFi Web-UI joystick, USB Serial eller Modbus TCP
- **Valgfrie sensorer:** `MPU6050` 6-DOF IMU (live selv-nivellering af krop) + `HC-SR04P` / `VL53L0X` forhindringsundvigelse i front-hovedet
- **Tank T8 gang-/hastighedsspecifikation:** svingtid `6,0 s` (`12 s` Tripod, `36 s` Wave, `18 s` Ripple), fodløft `12 mm` ⇒ maks. Z-hastighed `π·12/6,0 = 6,28 mm/s ≤ 10 mm/s` (selvlåsende `T8×2`, `1600 µtrin/mm`, Z-vandring `0–140 mm`); horisontal sving `±35°` om `90°`-servocentrum (`55°–125°`) ved `R_sving = 105 + 26 = 131 mm`; stående radius `158 + 131 = 289 mm`, `Z = 330 mm`.
- **Delta under Carrier/Tank:** verificeret kollisionsfri Z-vandring `Z_tcp = 0–35 mm` (ved `R ≤ 65 mm`, 360°) + centerkuppel til `70 mm` — **ikke** `95–125 mm`.

## Hofte-geometri (CAD = YAML = firmware)
`_generator/hexapod_params.yaml` er SSOT for alle 4 varianter (hofte-radius, X/Y-offsets, vinkler, benlængder, arbejdsrum). `python _generator/verify_hexapod.py` kontrollerer 1:1-match mod CAD-generatorerne, `hexapod_master.py` og ESP32-firmwaren. Heavy-hoften er `R = 93,5 mm` (CAD `r_pivot`, Ø 211 mm chassis) — tidligere stod der fejlagtigt `105 mm` i YAML/firmware (11,5 mm afvigelse).

## Verifikation (alle `EXIT 0`)
- `python 06_firmware/python/hexapod_master.py --test` og `--test-carrier` (IK/FK, gangarter, swept-volume, kraft/moment).
- `python _generator/verify_hexapod.py`: hofte-match, 31/31 STL watertight, vægtykkelse ≥ 1,60 mm, 17/17 plader på MK4 `250 × 210 mm` + profil, BOM-totaler, dokumentationsfejl.
- **Ærlige undtagelser (vægtykkelse):** 25/31 STL har lokalt ≥ 1,60 mm; 6 har tyndere områder (`HEX_HEAVY_05_Femur_Link` ≈ 0,15 mm membran under servolommen — reelt CAD-problem der bør rettes før print; `HEX_MINI_04/05`, `HEX_MINI_01`, `HEX_TANK_02` 1,0–1,3 mm; `HEX_CARRIER_04` 14T-tandhjul, tandgeometri). Måling: `03_cad_and_drawings/wall_thickness_report.json` (ray-prøver, 6000 pr. del).

## Mappestruktur
- `01_bom/` — Dansk stykliste for alle 4 varianter (`bom_priser_dkk.csv`, 9 kolonner `;`-separeret, `stykliste.md`)
- `02_print_files/` — `.3mf`-byggeplader (`bambu_orca`, `prusa` med indlejret Slic3r_PE-profil, `creality_generic`) + `prusa_slice_report.json`
- `03_cad_and_drawings/` — 31 OpenCASCADE `.step`/`.stl`-dele (Mini, Heavy, Carrier, Tank) + 2D ISO A3 tegningssæt
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`)
- `06_firmware/` — 18-DOF ESP32 firmware (analytisk IK + 3 gaits + IMU + Web-UI) & Python-klient (`--test`, `--test-carrier`)
- `_generator/` — CAD-/3MF-/BOM-generatorer, `slice_prusa_all.py` og `verify_hexapod.py`
