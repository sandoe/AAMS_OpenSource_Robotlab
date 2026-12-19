# AAMS Pakke 6 — Hexapod `.3mf` byggeplader

> Autogenereret af `_generator/generate_hexapod_3mf_plates.py` — rediger ikke manuelt.

## Prusa MK4 250 × 210 mm gate (issue #17)

- Sikker konvolut inkl. ≥ 5 mm PETG-brim-margin: **X ∈ [5.0, 245.0] mm, Y ∈ [5.0, 205.0] mm** (maks. span 240 × 200 mm).
- Parvis 3D boolean-overlap mellem alle dele på en plade = **0.000 mm³** (`manifold3d`).
- Parvis 2D fodaftryks-frigang ≥ **2.0 mm**; alle dele vandtætte og fladt på Z = 0.
- `prusa/*.3mf` indeholder en indlejret Prusa MK4 PETG-profil (`Metadata/Slic3r_PE.config`: `bed_shape 250x210`, 0.2 mm lag, 4 perimetre, 30 % gyroid, 240/250 °C, 85/90 °C seng, 5 mm brim, auto **snug buildplate-only support** kun hvor overhæng > 44° fra lodret = PrusaSlicer `support_material_threshold = 46`; hver linje har `; `-præfiks så PrusaSlicer læser dem).
- `bambu_orca/` og `creality_generic/` indeholder identisk geometri uden Prusa-profil.
- **Creality 220 × 220:** plader med span > 210 mm (markeret ✗ nedenfor) passer ikke med 5 mm brim på en 220 × 220 mm seng — brug MK4 / Bambu (256 × 256) eller del pladen manuelt i sliceren.

## Kompakt Mini (18x MG90S)

| Plade (`.3mf`) | Dele | Span X × Y × Z [mm] | X-område [mm] | Y-område [mm] | Maks. 3D overlap | Min. 2D frigang | Creality 220 |
|---|---:|---|---|---|---:|---:|:---:|
| `Pakke6_Mini_Plade1_Chassis_og_Hoved_PETG.3mf` | 8 | 155.0 × 182.3 × 29.0 | 47.5 – 202.5 | 13.9 – 196.1 | 0.000 mm³ | 6.52 mm | ✓ |
| `Pakke6_Mini_Plade1b_Chassis_Top_PETG.3mf` | 1 | 155.0 × 136.5 × 6.0 | 47.5 – 202.5 | 36.7 – 173.3 | 0.000 mm³ | — | ✓ |
| `Pakke6_Mini_Plade2_6x_Coxa_og_Femur_PETG.3mf` | 12 | 177.5 × 155.0 × 18.0 | 36.2 – 213.8 | 27.5 – 182.5 | 0.000 mm³ | 6.00 mm | ✓ |
| `Pakke6_Mini_Plade3_6x_Tibia_Ben_PETG.3mf` | 6 | 173.7 × 104.0 × 10.0 | 38.2 – 211.8 | 53.0 – 157.0 | 0.000 mm³ | 10.00 mm | ✓ |

## Heavy (18x MG996R)

| Plade (`.3mf`) | Dele | Span X × Y × Z [mm] | X-område [mm] | Y-område [mm] | Maks. 3D overlap | Min. 2D frigang | Creality 220 |
|---|---:|---|---|---|---:|---:|:---:|
| `Pakke6_Heavy_Plade1_Chassis_Bund_og_Standoffs_PETG.3mf` | 7 | 231.2 × 189.3 × 42.0 | 9.4 – 240.6 | 10.3 – 199.7 | 0.000 mm³ | 4.00 mm | ✗ |
| `Pakke6_Heavy_Plade2_Chassis_Top_PETG.3mf` | 1 | 211.0 × 189.3 × 7.5 | 19.5 – 230.5 | 10.3 – 199.7 | 0.000 mm³ | — | ✗ |
| `Pakke6_Heavy_Plade3a_6x_Coxa_og_Hoved_PETG.3mf` | 7 | 213.4 × 155.0 × 33.0 | 18.3 – 231.7 | 27.5 – 182.5 | 0.000 mm³ | 8.00 mm | ✗ |
| `Pakke6_Heavy_Plade3b_6x_Femur_PETG.3mf` | 6 | 124.5 × 198.0 × 14.0 | 62.7 – 187.3 | 6.0 – 204.0 | 0.000 mm³ | 6.00 mm | ✓ |
| `Pakke6_Heavy_Plade4_6x_Tibia_Ben_PETG.3mf` | 6 | 234.6 × 161.5 × 14.0 | 7.7 – 242.3 | 24.3 – 185.7 | 0.000 mm³ | 10.00 mm | ✗ |

## Carrier 3:1 (geared, Z_CHASSIS = 330 mm)

| Plade (`.3mf`) | Dele | Span X × Y × Z [mm] | X-område [mm] | Y-område [mm] | Maks. 3D overlap | Min. 2D frigang | Creality 220 |
|---|---:|---|---|---|---:|---:|:---:|
| `Pakke6_Carrier_Plade1a_Belly_Adapter_Halvdel_A_og_3x_Standoffs_PETG.3mf` | 4 | 212.0 × 132.0 × 48.0 | 19.0 – 231.0 | 39.0 – 171.0 | 0.000 mm³ | 4.00 mm | ✗ |
| `Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf` | 1 | 236.4 × 195.9 × 14.0 | 6.8 – 243.2 | 7.0 – 203.0 | 0.000 mm³ | — | ✗ |
| `Pakke6_Carrier_Plade1c_Belly_Adapter_Halvdel_B_og_4x_Splejsning_PETG.3mf` | 5 | 212.0 × 120.0 × 12.0 | 19.0 – 231.0 | 45.0 – 165.0 | 0.000 mm³ | 4.00 mm | ✗ |
| `Pakke6_Carrier_Plade2_6x_Coxa_og_14T_Tandhjul_PETG.3mf` | 12 | 219.2 × 196.6 × 32.4 | 15.4 – 234.6 | 6.7 – 203.3 | 0.000 mm³ | 3.45 mm | ✗ |
| `Pakke6_Carrier_Plade3_6x_Gearet_Femur_42T_PETG.3mf` | 6 | 232.9 × 162.4 × 10.0 | 8.6 – 241.4 | 23.8 – 186.2 | 0.000 mm³ | 3.00 mm | ✗ |
| `Pakke6_Carrier_Plade4_6x_Lang_Tibia_PETG.3mf` | 6 | 198.2 × 153.0 × 14.0 | 25.9 – 224.1 | 28.5 – 181.5 | 0.000 mm³ | 9.94 mm | ✓ |

## Tank T8x2 (NEMA 17 leadscrew)

| Plade (`.3mf`) | Dele | Span X × Y × Z [mm] | X-område [mm] | Y-område [mm] | Maks. 3D overlap | Min. 2D frigang | Creality 220 |
|---|---:|---|---|---|---:|---:|:---:|
| `Pakke6_Tank_Plade1_6x_ZTower_og_Sliders_PETG.3mf` | 15 | 233.5 × 176.0 × 121.0 | 8.2 – 241.8 | 17.0 – 193.0 | 0.000 mm³ | 4.00 mm | ✗ |
| `Pakke6_Tank_Plade2_6x_SwingArme_PETG.3mf` | 9 | 236.5 × 184.5 × 28.0 | 6.8 – 243.2 | 12.8 – 197.2 | 0.000 mm³ | 3.00 mm | ✗ |

## Slicet PETG-vægt og printtid (PrusaSlicer 2.9.6, `--export-gcode`, Prusa MK4-profil fra `.3mf`)

Målt ved at slice alle 17 `prusa/*.3mf` med den indlejrede profil (Prusament PETG, densitet 1,27 g/cm³, 0,2 mm lag). Resultatet er ekskl. purge/skirt-spild; printtid er PrusaSlicers *normal mode*-estimat. Rå data: `prusa_slice_report.json` (genereres af `_generator/slice_prusa_all.py`).

| Plade (`.3mf`) | PETG [g] | Printtid | Support genereret |
|---|---:|---:|:---:|
| `Pakke6_Carrier_Plade1a_Belly_Adapter_Halvdel_A_og_3x_Standoffs_PETG.3mf` | 107.04 | 8h 15m 31s | nej |
| `Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf` | 111.23 | 8h 20m 37s | nej |
| `Pakke6_Carrier_Plade1c_Belly_Adapter_Halvdel_B_og_4x_Splejsning_PETG.3mf` | 87.52 | 6h 32m 32s | nej |
| `Pakke6_Carrier_Plade2_6x_Coxa_og_14T_Tandhjul_PETG.3mf` | 254.09 | 19h 0m 8s | ja (snug, kun byggeplade) |
| `Pakke6_Carrier_Plade3_6x_Gearet_Femur_42T_PETG.3mf` | 176.23 | 13h 20m 51s | nej |
| `Pakke6_Carrier_Plade4_6x_Lang_Tibia_PETG.3mf` | 158.85 | 11h 39m 12s | ja (snug, kun byggeplade) |
| `Pakke6_Heavy_Plade1_Chassis_Bund_og_Standoffs_PETG.3mf` | 147.38 | 11h 4m 10s | nej |
| `Pakke6_Heavy_Plade2_Chassis_Top_PETG.3mf` | 122.60 | 8h 12m 46s | nej |
| `Pakke6_Heavy_Plade3a_6x_Coxa_og_Hoved_PETG.3mf` | 195.71 | 14h 12m 11s | ja (snug, kun byggeplade) |
| `Pakke6_Heavy_Plade3b_6x_Femur_PETG.3mf` | 160.33 | 12h 13m 19s | ja (snug, kun byggeplade) |
| `Pakke6_Heavy_Plade4_6x_Tibia_Ben_PETG.3mf` | 169.73 | 12h 56m 24s | ja (snug, kun byggeplade) |
| `Pakke6_Mini_Plade1_Chassis_og_Hoved_PETG.3mf` | 91.97 | 7h 4m 30s | ja (snug, kun byggeplade) |
| `Pakke6_Mini_Plade1b_Chassis_Top_PETG.3mf` | 58.04 | 4h 0m 33s | nej |
| `Pakke6_Mini_Plade2_6x_Coxa_og_Femur_PETG.3mf` | 128.54 | 10h 20m 10s | ja (snug, kun byggeplade) |
| `Pakke6_Mini_Plade3_6x_Tibia_Ben_PETG.3mf` | 64.65 | 5h 17m 44s | ja (snug, kun byggeplade) |
| `Pakke6_Tank_Plade1_6x_ZTower_og_Sliders_PETG.3mf` | 797.71 | 2d 10h 41m 32s | ja (snug, kun byggeplade) |
| `Pakke6_Tank_Plade2_6x_SwingArme_PETG.3mf` | 405.51 | 1d 5h 34m 58s | ja (snug, kun byggeplade) |
| **Total (17 plader, 1 koersel hver)** | **3237.13** | **240 t 47 m** | |

**Printkoersler pr. variant** (inkl. gentagne plader): Mini 4 · Heavy 5 · Carrier 9 (6 plader + 2 ekstra Chassis Arc + 1 ekstra Tibia) · Tank 7 (2 Tank-plader + 3× Chassis Arc + Belly Adapter A og B). Total pr. variant: se `01_bom/stykliste.md`.

## Bemærkninger

- **Carrier Belly Adapter (Ø212 mm)** passer ikke i 240 × 200 mm i nogen rotation og printes derfor som 2 halvskiver (`HEX_CARRIER_02a/02b`, delt langs 105°/285°) samlet med 4× PETG-splejsebånd (`HEX_CARRIER_02c`, 26 × 10 × 4 mm) og 8× M4×16 + M4 nyloc.
- **Carrier Chassis Arc** (Plade 1b) printes 3× — roteret 68° på pladen (236.4 × 195.9 mm).
- **Carrier Tibia** (Plade 4) printes 2× (3 øvre + 3 nedre pr. plade).
