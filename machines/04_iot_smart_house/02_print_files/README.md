# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL (`Rev C`)

Alle **24 konstruktionsdele** til **AAMS 6-Rums CTS/BMS IoT Smart House (`Rev C`, `340 × 180 × 228 mm`)** er pakket på **17 klar-til-print byggeplader** — **alle verificeret `≤ 206 × 192 mm`**, så hver eneste plade passer direkte på **Prusa MK3/MK4 (`250×210 mm`)**, **Bambu Lab A1/P1S/X1C (`256×256 mm`)** og **Creality (`220×220 mm`)**. Alle individuelle `.stl`-filer ligger i [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK3/MK4 / Core One / PrusaSlicer** | 17 `.3mf`-byggeplader (`Plate_00` – `Plate_16`) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 17 rene plade-`.3mf`-filer (vælg blot egen printer- og filamentprofil) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 17 generiske plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 24 individuelle `.stl`-filer (`HOUSE_01L` – `HOUSE_13`) |

## Fælles slicer-indstillinger (~890 g total: ~280 g PETG + ~610 g PLA+)

- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm` · **Vægge (Perimeters):** `3–4` · **Top/Bund:** `4–5` lag · **Infill:** `20–25 % Gyroid`
- **Varmekrav — PETG (`240 °C` dyse / `80 °C` plade):**
  - **`Plate_00` (`HOUSE_12a` varmeholder & `HOUSE_12b` tagspjæld)**, **`Plate_01` (`HOUSE_01L` Power-kælder)**, **`Plate_02` (`HOUSE_01R` Logik-kælder)** og frontpladerne **`HOUSE_02L/02R`** **SKAL** printes i **PETG** pga. varmeudvikling fra den `27 Ω / 10 W` keramiske varmemodstand (`5,33 W`) samt `LM2596S` / `AOD4184`.
- **Strukturdele — PLA+ (`210–215 °C` dyse / `60 °C` plade):**
  - **`Plate_03` – `Plate_16`** printes i **PLA+** (eller PETG) for høj stivhed og skarpe finger-tapper.
- **Støttemateriale:** **Ingen støtte nødvendig** på nogen af de 17 byggeplader — alle 24 dele er orienteret fladt uden overhangs over `45°`.

## Anbefalet printrækkefølge & Go/No-Go på `Plate_00`

1. **`Plate_00_Tolerance_Test.3mf`** (`159 × 78 mm`) — **PETG** — **Print denne FØRST!**
   - Indeholder: `HOUSE_11_Motorized_Door`, `HOUSE_13_Motorized_Window`, `HOUSE_12a_Heater_Mount`, `HOUSE_12b_Roof_Damper`.
   - **Go/No-Go kontrol:**
     - `27 Ω / 10 W` varmemodstand passer i `HOUSE_12a` med fri luftspalte.
     - `SG90`-horn passer i dørens top-slids (`HOUSE_11`), vinduets skubbeslids (`HOUSE_13`) og tagspjældet (`HOUSE_12b`).
     - `Ø6×2 mm` neodymmagnet trykkes rent i `HOUSE_11`.
     - *For stram/løs?* Justér **`XY Hole Compensation`** (`±0,05 mm`) i sliceren — **ændr ikke STL-filerne**.
2. **`Plate_01` & `Plate_02`** (`170 × 180 mm` hver) — **PETG** (`HOUSE_01L_Basement_Power` & `HOUSE_01R_Basement_Logic`).
3. **`Plate_03` – `Plate_06`** (`166–173 × 176–184 mm`) — **PLA+** (stuegulv `03L/03R` & 1. sals dæk `04L/04R`).
4. **`Plate_07` – `Plate_11`** (`≤ 183 × 206 mm`) — **PLA+** (bagvægge `05L/05R`, kælderfronter `02L/02R`, skillevægge `08a/08b`, gavle `06/07`).
5. **`Plate_12` – `Plate_16`** (`≤ 192 × 180 mm`) — **PLA+** (4 tagmoduler `09L/R`, `10L/R` samt skillevægge `08c/08d`).
