# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL (`Rev L1`)

Alle **16 byggeplader** (11 standard/sensor + 4 Heavy-Duty 3:1 + 1 Diverter) ligger strengt inden for fælles sikkerhedskuvert **`X ∈ [5, 215] mm × Y ∈ [5, 205] mm`** (`≥ 2,0 mm` indbyrdes luftspalte) og passer derfor direkte på **Prusa (`250×210 mm`)**, **Bambu Lab (`256×256 mm`)** og **Creality (`220×220 mm`)**!

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 16 komplette `.3mf`-projektfiler (inkl. `Slic3r_PE.config` & `M601 Z=17,20 mm` XML på Plade 5) + 2 `.ini`-profiler |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 16 plade-`.3mf`-filer (identisk orientering og antal pr. plade — tjek blot filamenttype!) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 16 generiske `220×220 mm` plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | 25 individuelle `.stl`-filer + [`optional_addons/`](./stl/optional_addons/) (`OPT_01..04`) + [`heavy_duty/`](../03_cad_and_drawings/heavy_duty/stl/) (`HD_01..05`, `OPT_05a..c`) |

## Fælles slicer-indstillinger (anbefalet på alle printere)
- **Materiale (Struktur & Kæde — Testplade0, Plade 1A..4B, 6, Heavy-Duty, Diverter):** **PETG (`240/245 °C` dyse, `80 °C` plade)** — sikrer varmefasthed mod NEMA 17 (`55–65 °C`) og TMC2209/LM2596S samt høj krybemodstand i `CONV_04`, `05`, `06` og `14`.
- **Materiale (`Plade 5` — `5× CONV_12` Pucks):** **Mat PLA (`215/220 °C` dyse, `60 °C` plade)** + **`M601` pause ved `Z = 17,20 mm` (lag 86)** for ilægning af `5× DIN 9021 M6` kulstofstål-skiver (**IKKE A2/A4 rustfri!**).
- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm`
- **Vægge (Perimeters):** **`4`** · **Top/Bund:** **`5` lag** · **Infill:** **`25 % Gyroid`**
- **Støttemateriale:** **Organisk / tree-støtte kun fra byggeplade (`support_material_buildplate_only = 1`)** på `Plade 2` (bl.a. `CONV_02B`, `03`, `04`, `05`), `Plade 3A` og `Diverter`. `Plade 2` har indlejret **`brim_width = 6`** (`6 mm` brim) pga. slank spacer-fod (`46,2 mm²`) på stående `CONV_04`/`05`.

## Komplet Pladeoversigt (Standard 300 mm + Forlænger + Tilvalg)

1. **`Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf`** — **Print denne FØRST!** `2× CONV_06`, `1× CONV_08`, `1× CONV_14`.
   - `608ZZ` (`Ø22 mm`): Fast tommelfingerpres i `CONV_14`-sædet (`Ø22,15 mm`).
   - `Ø8,0 mm` aksel: Glider let i `CONV_08` (`Ø8,16 mm`) før pinol spændes.
   - `Ø2,0×45,0 mm` stift: Fri i indre øjer (`Ø2,36 mm`) og fast pres i yderøjer (`Ø1,95 mm`, bundstop i `+Y`).
   - *Justér evt. `XY Hole Compensation ±0,05 mm` — ændr ikke STL.*
2. **`Pakke2_Plade1A_Ramme_Venstre_og_Strammere.3mf`** — Venstre vange `01A`, `01B` + `2× CONV_14` strammerslæde.
3. **`Pakke2_Plade1B_Stoetteben_2x_PETG.3mf`** — `2× CONV_11` forhøjede støtteben.
4. **`Pakke2_Plade2_Ramme_Hoejre_Drivlinje_og_Sliske.3mf`** — Højre vange `02A`, `02B`, `CONV_03`, `04`, `05`, `08` & sliske `10` *(m. `6 mm` brim)*.
5. **`Pakke2_Plade3A_Gantry_og_Tvaerstivere_PETG.3mf`** — Sensorportal `CONV_07` + `2× CONV_15` tværstivere.
6. **`Pakke2_Plade3B_Elektronikboks_og_Laag_PETG.3mf`** — Styreboks `CONV_09` & ventileret låg `CONV_13`.
7. **`Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf`** + **`Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf`** — `26 + 20 = 46× CONV_06` kædeled (`44` + `2` res.).
8. **`Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf`** — `5× CONV_12` pucks i Mat PLA m. indlejret `M601 Z=17,20 mm` pause.
9. **`Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf`** *(450/600 mm)* — `CONV_01M` + `CONV_02M` (+20 kædeled pr. +150 mm).
10. **`Pakke2_Opt_Plade_Sensorbeslag_OPT01-04.3mf`** *(Tilvalg)* — Sensorbeslag `CONV_OPT_01..04`.
11. **Heavy-Duty 3:1 (`3–5 kg`) & Diverter *(Tilvalg)*:** `Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf`, `Plade2_Glidebund_og_Tvaerstivere_PETG.3mf`, `Plade3A_24x_HD_Kaedeled_PETG.3mf`, `Plade3B_22x_HD_Kaedeled_PETG.3mf`, `Pakke2_Opt_Plade_MG996R_Diverter_PETG.3mf`.
