# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL (`Rev C`)

Alle **24 konstruktionsdele** til **AAMS 6-Rums CTS/BMS IoT Smart House (`Rev C`, `340 × 180 × 228 mm`)** er pakket på **18 klar-til-print byggeplader** (**4 PETG** + **14 PLA+**) — **alle verificeret `≤ 192 × 184 mm`** med **0 parvise 3D mesh-kollisioner**, så hver eneste plade passer direkte på **Prusa MK4 (`250×210 mm`)**, **Bambu Lab A1/P1S/X1C (`256×256 mm`)** og **Creality (`220×220 mm`)**. Ingen plade blander PETG og PLA+. Alle individuelle `.stl`-filer ligger i [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / PrusaSlicer** | 18 `.3mf`-byggeplader (`Plate_00` – `Plate_17`) centreret på MK4-pladen (`125, 105`) **med indlejret Prusa MK4-profil** (`Metadata/Slic3r_PE.config`: `Original Prusa MK4 0.4 nozzle`, `0.20mm QUALITY`, `Prusament PLA` hhv. `Prusament PETG`) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 18 rene plade-`.3mf`-filer centreret på `256×256` (vælg blot egen printer- og filamentprofil iht. tabellen nedenfor) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 18 generiske plade-`.3mf`-filer centreret på `220×220` (Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 24 individuelle `.stl`-filer (`HOUSE_01L` – `HOUSE_13`) — alle vandtætte, 1 krop, 0 non-manifold kanter |

## Pladeoversigt & materiale (18 plader)

| Plade | Materiale | Dele | Pladeareal |
| :--- | :---: | :--- | :--- |
| `Plate_00_Tolerance_Test.3mf` | **PETG** | `HOUSE_11`, `HOUSE_13`, `HOUSE_12a`, `HOUSE_12b` | `159 × 78 mm` |
| `Plate_01_PETG_Basement_Power_L.3mf` | **PETG** | `HOUSE_01L_Basement_Power` | `170 × 180 mm` |
| `Plate_02_PETG_Basement_Logic_R.3mf` | **PETG** | `HOUSE_01R_Basement_Logic` | `170 × 180 mm` |
| `Plate_03_PLA_Floors_Left.3mf` | PLA+ | `HOUSE_03L_Ground_Floor_L` | `173 × 184 mm` |
| `Plate_04_PLA_Floors_Right.3mf` | PLA+ | `HOUSE_03R_Ground_Floor_R` | `173 × 184 mm` |
| `Plate_05_PLA_Upper_Floor_L.3mf` | PLA+ | `HOUSE_04L_Upper_Floor_L` | `166 × 176 mm` |
| `Plate_06_PLA_Upper_Floor_R.3mf` | PLA+ | `HOUSE_04R_Upper_Floor_R` | `166 × 176 mm` |
| `Plate_07_PLA_BackWall_L.3mf` | PLA+ | `HOUSE_05L_Wall_Back_L` | `170 × 115 mm` |
| `Plate_08_PLA_BackWall_R.3mf` | PLA+ | `HOUSE_05R_Wall_Back_R` | `170 × 115 mm` |
| `Plate_09_PLA_Dividers_Ground.3mf` | PLA+ | `HOUSE_08a`, `HOUSE_08b` | `167 × 174 mm` |
| `Plate_10_PLA_Gable_Left.3mf` | PLA+ | `HOUSE_06_Wall_Left` | `183 × 176 mm` |
| `Plate_11_PLA_Gable_Right.3mf` | PLA+ | `HOUSE_07_Wall_Right` | `183 × 176 mm` |
| `Plate_12_PLA_Roof_Front_L.3mf` | PLA+ | `HOUSE_09L_Roof_Front_L` | `180 × 127 mm` |
| `Plate_13_PLA_Roof_Back_L.3mf` | PLA+ | `HOUSE_10L_Roof_Back_L` | `180 × 127 mm` |
| `Plate_14_PLA_Roof_Front_R.3mf` | PLA+ | `HOUSE_09R_Roof_Front_R` | `180 × 127 mm` |
| `Plate_15_PLA_Roof_Back_R.3mf` | PLA+ | `HOUSE_10R_Roof_Back_R` | `180 × 127 mm` |
| `Plate_16_PLA_Dividers_Gang_and_Upper.3mf` | PLA+ | `HOUSE_08c`, `HOUSE_08d` | `192 × 174 mm` |
| `Plate_17_PETG_CTS_Fronts.3mf` | **PETG** | `HOUSE_02L_CTS_Front_L`, `HOUSE_02R_CTS_Front_R` | `161 × 88 mm` |

> **Bemærk (issue #12a):** Den tidligere blandede `Plate_07_PLA_BackWall_L_and_Fronts.3mf` er udgået. De varmebelastede kælderfronter `HOUSE_02L/02R` printes nu på den dedikerede PETG-plade **`Plate_17_PETG_CTS_Fronts.3mf`**, og bagvæggen `HOUSE_05L` på **`Plate_07_PLA_BackWall_L.3mf`** (PLA+).

## Fælles slicer-indstillinger (~890 g total: ~280 g PETG + ~610 g PLA+)

- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm` · **Vægge (Perimeters):** `3` (PLA+) / `4` (PETG) · **Top/Bund:** `5/4` lag · **Infill:** `25 % Gyroid`
- **Varmekrav — PETG (`240 °C` dyse / `80 °C` plade, blæser `30–50 %`):**
  - **`Plate_00`** (`HOUSE_12a` varmeholder, `HOUSE_12b` tagspjæld + `HOUSE_11/13` testdele), **`Plate_01`** (`HOUSE_01L` Power-kælder), **`Plate_02`** (`HOUSE_01R` Logik-kælder) og **`Plate_17`** (frontpladerne `HOUSE_02L/02R`) **SKAL** printes i **PETG** pga. varmeudvikling fra den `27 Ω / 10 W` keramiske varmemodstand (`5,33 W`) samt `LM2596S` / `AOD4184`.
- **Strukturdele — PLA+ (`215 °C` dyse / `60 °C` plade, blæser `100 %`):**
  - **`Plate_03` – `Plate_16`** printes i **PLA+** (eller PETG) for høj stivhed og skarpe finger-tapper.
- **Prusa MK4:** Åbn `.3mf` i PrusaSlicer → profilen (printer, print og filament) indlæses automatisk fra den indlejrede `Slic3r_PE.config`. Kontrollér blot at den viste filamentprofil (`Prusament PLA` / `Prusament PETG`) matcher spolen i printeren.
- **Støttemateriale:** **Ingen støtte nødvendig** på nogen af de 18 byggeplader.

## Anbefalet printrækkefølge & Go/No-Go på `Plate_00`

1. **`Plate_00_Tolerance_Test.3mf`** (`159 × 78 mm`) — **PETG** — **Print denne FØRST!**
   - Indeholder: `HOUSE_11_Motorized_Door`, `HOUSE_13_Motorized_Window`, `HOUSE_12a_Heater_Mount`, `HOUSE_12b_Roof_Damper`.
   - **Go/No-Go kontrol:**
     - `27 Ω / 10 W` varmemodstand passer i `HOUSE_12a` med fri luftspalte.
     - `SG90`-horn passer i dørens top-slids (`HOUSE_11`), vinduets skubbeslids (`HOUSE_13`) og tagspjældet (`HOUSE_12b`).
     - `Ø6×2 mm` neodymmagnet trykkes rent i `HOUSE_11`.
     - *For stram/løs?* Justér **`XY Hole Compensation`** (`±0,05 mm`) i sliceren — **ændr ikke STL-filerne**.
2. **`Plate_01`, `Plate_02` & `Plate_17`** — **PETG** (kælder `HOUSE_01L/01R` à `170 × 180 mm` + frontplader `HOUSE_02L/02R`, `161 × 88 mm`). Print alle PETG-plader i én serie, så filamentet kun skiftes én gang.
3. **`Plate_03` – `Plate_06`** (`166–173 × 176–184 mm`) — **PLA+** (stuegulv `03L/03R` & 1. sals dæk `04L/04R`).
4. **`Plate_07` – `Plate_11`** (`≤ 183 × 176 mm`) — **PLA+** (bagvægge `05L/05R`, skillevægge `08a/08b`, gavle `06/07`).
5. **`Plate_12` – `Plate_16`** (`≤ 192 × 174 mm`) — **PLA+** (4 tagmoduler `09L/R`, `10L/R` samt skillevægge `08c/08d`).

## Verifikation

Kør `_generator/verify_issues_11_12_12a.py` (efter `_generator/generate_house_occt_cad.py`) for at kontrollere solid-/skal-optælling, vandtæthed, non-manifold kanter, MK4-pladegrænser, parvise mesh-kollisioner og indlejrede PLA/PETG-profiler på alle plader.
