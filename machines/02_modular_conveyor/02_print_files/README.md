# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL (`Rev L1`)

Alle **14 byggeplader** (9 standard/sensor + 4 Heavy-Duty 3:1 + 1 Diverter) ligger strengt inden for fælles sikkerhedskuvert **`X ∈ [5, 215] mm × Y ∈ [5, 205] mm`** (`≥ 4,0 mm` indbyrdes luftspalte) og passer derfor direkte på **Prusa (`250×210 mm`)**, **Bambu Lab (`256×256 mm`)** og **Creality (`220×220 mm`)**!

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 14 komplette `.3mf`-projektfiler (inkl. `Slic3r_PE.config` & `M601 Z=17,20 mm` XML på Plade 5) + 2 `.ini`-profiler |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 14 plade-`.3mf`-filer (identisk orientering og antal pr. plade — tjek blot filamenttype!) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 14 generiske `220×220 mm` plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |

Hver slicer-mappe indeholder **`standard/` (9 plader)** til standardbånd, forlængelser og sensorbeslag samt **`heavy_duty/` (5 plader)** til Heavy-Duty og MG996R-diverter. Der ligger ingen løse `.3mf`-filer i slicer-mapperne; Prusa `.ini`-profiler bliver i `prusa/`.
| [`stl/`](./stl/) | **Alle 3D-printere** | 25 individuelle `.stl`-filer + [`optional_addons/`](./stl/optional_addons/) (`OPT_01..04`) + [`heavy_duty/`](../03_cad_and_drawings/heavy_duty/stl/) (`HD_01..05`, `OPT_05a..c`) |

## Fælles slicer-indstillinger (anbefalet på alle printere)
- **Materiale (Struktur & Kæde — Testplade0, Core 1..3, Plade 4A..4B, 6, Heavy-Duty, Diverter):** **PETG (`240/245 °C` dyse, `80 °C` plade)** — sikrer varmefasthed mod NEMA 17 (`55–65 °C`) og TMC2209/LM2596S samt høj krybemodstand i `CONV_04`, `05`, `06` og `14`.
- **Materiale (`Plade 5` — `5× CONV_12` Pucks):** **Mat PLA (`215/220 °C` dyse, `60 °C` plade)** + **`M601` pause ved `Z = 17,20 mm` (lag 86)** for ilægning af `5× DIN 9021 M6` kulstofstål-skiver (**IKKE A2/A4 rustfri!**).
- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm`
- **Vægge (Perimeters):** **`4`** · **Top/Bund:** **`5` lag** · **Infill:** **`25 % Gyroid`**
- **Støttemateriale:** **Organisk / tree-støtte kun fra byggeplade (`support_material_buildplate_only = 1`)** på `Core 1..3` og `Diverter`. `Core 1` har indlejret **`brim_width = 6`** (`6 mm` brim) pga. slank spacer-fod (`46,2 mm²`) på stående `CONV_04`/`05`.

## Komplet Pladeoversigt (Standard 300 mm + Forlænger + Tilvalg)

1. **`standard/Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf`** — **Print denne FØRST!** `2× CONV_06`, `1× CONV_08`, `1× CONV_14`.
   - `608ZZ` (`Ø22 mm`): Fast tommelfingerpres i `CONV_14`-sædet (`Ø22,15 mm`).
   - `Ø8,0 mm` aksel: Glider let i `CONV_08` (`Ø8,16 mm`) før pinol spændes.
   - `Ø2,0×45,0 mm` stift: Fri i indre øjer (`Ø2,36 mm`) og fast pres i yderøjer (`Ø1,95 mm`, bundstop i `+Y`).
   - *Justér evt. `XY Hole Compensation ±0,05 mm` — ændr ikke STL.*
2. **`standard/Pakke2_Core1_Structural_PETG.3mf`** — CONV_10_Sorting_Chute_End, CONV_02B_Frame_Side_R_Rear, CONV_11_Support_Leg_1, CONV_14_Tensioner_Slider_2, CONV_15_Cross_Brace_2, CONV_08_Encoder_Wheel_20Slot, CONV_14_Tensioner_Slider_1, CONV_05_Idler_Sprocket_12T, CONV_04_Drive_Sprocket_12T, CONV_15_Cross_Brace_1.
3. **`standard/Pakke2_Core2_Structural_PETG.3mf`** — CONV_13_Electronics_Box_Lid, CONV_11_Support_Leg_2, CONV_07_Sensor_Gantry, CONV_03_Motor_Mount.
4. **`standard/Pakke2_Core3_Structural_PETG.3mf`** — CONV_01A_Frame_Side_L_Front, CONV_02A_Frame_Side_R_Front, CONV_01B_Frame_Side_L_Rear, CONV_09_Electronics_Box_ESP32.
7. **`standard/Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf`** + **`standard/Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf`** — `26 + 20 = 46× CONV_06` kædeled (`44` + `2` res.).
8. **`standard/Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf`** — `5× CONV_12` pucks i Mat PLA m. indlejret `M601 Z=17,20 mm` pause.
9. **`standard/Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf`** *(450/600 mm)* — `CONV_01M` + `CONV_02M` (+20 kædeled pr. +150 mm).
10. **`standard/Pakke2_Opt_Plade_Sensorbeslag_OPT01-04.3mf`** *(Tilvalg)* — Sensorbeslag `CONV_OPT_01..04`.
11. **Heavy-Duty 3:1 (`3–5 kg`) & Diverter *(Tilvalg)*:** `heavy_duty/Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf`, `heavy_duty/Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf`, `heavy_duty/Pakke2_HeavyDuty_Plade3A_24x_HD_Kaedeled_PETG.3mf`, `heavy_duty/Pakke2_HeavyDuty_Plade3B_22x_HD_Kaedeled_PETG.3mf`, `heavy_duty/Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf`.

Konsolidering: 11 → 9 Standard-plader; Heavy Duty fortsat 5. Mindst 4 mm XY-afstand. Se `packing_geometry.json` for delnavne, bounding boxes og manifold3d-paroverlap samt `packing_slicer_results.json` for PrusaSlicer 2.9.6-resultater.

46 standardkædeled kræver fortsat to plader i den uændrede 48 × 21,1 mm orientering (4 kolonner × 8 rækker højst 32 pr. plade). HD 1+2 blev forsøgt pakket samlet med uændrede orienteringer; ingen ren enkeltplade blev fundet. De oprindelige to plader bevares.

Aktuel samlet verifikationsrapport: [PACKING_VERIFICATION.md](PACKING_VERIFICATION.md).
