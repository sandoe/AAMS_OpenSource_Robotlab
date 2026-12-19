# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL (`Rev D`)

Alle **24 konstruktionsdele** til **AAMS 6-Rums CTS/BMS IoT Smart House (`Rev D`, `340 × 180 × 228 mm`)** er pakket på **18 klar-til-print byggeplader** (**4 PETG** + **14 PLA+**) — **alle verificeret `≤ 192 × 184 mm`** med **0 parvise 3D mesh-kollisioner**, så hver eneste plade passer direkte på **Prusa MK4 (`250×210 mm`)**, **Bambu Lab A1/P1S/X1C (`256×256 mm`)** og **Creality (`220×220 mm`)**. Ingen plade blander PETG og PLA+. Alle individuelle `.stl`-filer ligger i [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / PrusaSlicer** | 18 `.3mf`-byggeplader (`Plate_00` – `Plate_17`) centreret på MK4-pladen (`125, 105`) **med indlejret Prusa MK4-profil** (`Metadata/Slic3r_PE.config`: `Original Prusa MK4 0.4 nozzle`, `0.20mm QUALITY`, `Prusament PLA` hhv. `Prusament PETG`) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 18 rene plade-`.3mf`-filer centreret på `256×256` (vælg blot egen printer- og filamentprofil iht. tabellen nedenfor) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 18 generiske plade-`.3mf`-filer centreret på `220×220` (Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 24 individuelle `.stl`-filer (`HOUSE_01L` – `HOUSE_13`) — alle vandtætte, 1 krop, 0 non-manifold kanter |

## Pladeoversigt, support & PrusaSlicer-målinger (18 plader)

Alle tal er målt med `prusa-slicer --export-gcode` på **de indlejrede Prusa MK4-profiler** (`0,20 mm`, `0,40 mm` dyse, `25 % gyroid`, `3` perimeters PLA+ / `4` perimeters PETG, `5/4` top/bund) af `_generator/slice_test_prusa.py` — **18/18 plader: `rc = 0`, `0` path conflicts, `0` crashes**. Vægt er PrusaSlicers `filament used [g]` inkl. support/skirt (PETG `1,27 g/cm³`, PLA+ `1,24 g/cm³`); tider er PrusaSlicers `estimated printing time (normal mode)`. Rå rapport: [`prusa_slice_report.json`](./prusa_slice_report.json).

| Plade | Materiale | Dele | Pladeareal | Support | Slicet vægt | Printtid |
| :--- | :---: | :--- | :--- | :---: | ---: | ---: |
| `Plate_00_Tolerance_Test.3mf` | **PETG** | `HOUSE_11`, `HOUSE_13`, `HOUSE_12b`, `HOUSE_12a` | `164 × 79 mm` | **snug** | `29,7 g` | `2h 44m 51s` |
| `Plate_01_PETG_Basement_Power_L.3mf` | **PETG** | `HOUSE_01L_Basement_Power` | `170 × 180 mm` | nej | `197,1 g` | `17h 57m 20s` |
| `Plate_02_PETG_Basement_Logic_R.3mf` | **PETG** | `HOUSE_01R_Basement_Logic` | `170 × 180 mm` | nej | `195,9 g` | `17h 54m 28s` |
| `Plate_03_PLA_Floors_Left.3mf` | PLA+ | `HOUSE_03L_Ground_Floor_L` | `173 × 184 mm` | nej | `95,4 g` | `10h 50m 33s` |
| `Plate_04_PLA_Floors_Right.3mf` | PLA+ | `HOUSE_03R_Ground_Floor_R` | `173 × 184 mm` | nej | `95,3 g` | `10h 48m 8s` |
| `Plate_05_PLA_Upper_Floor_L.3mf` | PLA+ | `HOUSE_04L_Upper_Floor_L` | `166 × 176 mm` | **snug** | `107,4 g` | `10h 38m 43s` |
| `Plate_06_PLA_Upper_Floor_R.3mf` | PLA+ | `HOUSE_04R_Upper_Floor_R` | `166 × 176 mm` | **snug** | `103,3 g` | `10h 20m 33s` |
| `Plate_07_PLA_BackWall_L.3mf` | PLA+ | `HOUSE_05L_Wall_Back_L` | `170 × 115 mm` | nej | `69,3 g` | `8h 1m 39s` |
| `Plate_08_PLA_BackWall_R.3mf` | PLA+ | `HOUSE_05R_Wall_Back_R` | `170 × 115 mm` | nej | `67,0 g` | `7h 49m 8s` |
| `Plate_09_PLA_Dividers_Ground.3mf` | PLA+ | `HOUSE_08a`, `HOUSE_08b` | `167 × 174 mm` | nej | `69,3 g` | `7h 51m 39s` |
| `Plate_10_PLA_Gable_Left.3mf` | PLA+ | `HOUSE_06_Wall_Left` | `183 × 176 mm` | **snug** | `89,0 g` | `9h 5m 12s` |
| `Plate_11_PLA_Gable_Right.3mf` | PLA+ | `HOUSE_07_Wall_Right` | `183 × 176 mm` | **snug** | `89,1 g` | `9h 8m 1s` |
| `Plate_12_PLA_Roof_Front_L.3mf` | PLA+ | `HOUSE_09L_Roof_Front_L` | `180 × 127 mm` | **snug** | `76,9 g` | `7h 52m 35s` |
| `Plate_13_PLA_Roof_Back_L.3mf` | PLA+ | `HOUSE_10L_Roof_Back_L` | `180 × 127 mm` | **snug** | `92,4 g` | `9h 0m 10s` |
| `Plate_14_PLA_Roof_Front_R.3mf` | PLA+ | `HOUSE_09R_Roof_Front_R` | `180 × 127 mm` | **snug** | `75,8 g` | `7h 48m 29s` |
| `Plate_15_PLA_Roof_Back_R.3mf` | PLA+ | `HOUSE_10R_Roof_Back_R` | `180 × 127 mm` | **snug** | `75,8 g` | `7h 48m 43s` |
| `Plate_16_PLA_Dividers_Gang_and_Upper.3mf` | PLA+ | `HOUSE_08c`, `HOUSE_08d` | `192 × 174 mm` | nej | `62,3 g` | `7h 13m 21s` |
| `Plate_17_PETG_CTS_Fronts.3mf` | **PETG** | `HOUSE_02L`, `HOUSE_02R` | `161 × 88 mm` | nej | `37,3 g` | `3h 44m 50s` |
| **I alt (18 plader)** | | | | **9 m. support** | **`1628,2 g`** (`460,0 g` PETG + `1168,2 g` PLA+) | **`166,6 h`** |

> **Bemærk (issue #12a):** Den tidligere blandede `Plate_07_PLA_BackWall_L_and_Fronts.3mf` er udgået. De varmebelastede kælderfronter `HOUSE_02L/02R` printes på den dedikerede PETG-plade **`Plate_17_PETG_CTS_Fronts.3mf`**, og bagvæggen `HOUSE_05L` på **`Plate_07_PLA_BackWall_L.3mf`** (PLA+).
>
> **Mindste afstand mellem objekter på en plade er `8 mm`:** PrusaSlicer melder *gcode path conflict* (og kan crashe) ved ca. `< 5 mm`; `Plate_00` er derfor lagt om, så alle fire dele har `≥ 8 mm` luft.

## Ærlig support-status (Rev D)

Rev C påstod "ingen støtte nødvendig". Det var **ikke korrekt** — PrusaSlicers auto-support-probe viser, at følgende dele har overhæng, der ikke kan lægges fladt uden support (`snug`, **kun fra byggeplade**, `support_material_threshold = 0` (auto), `0,2 mm` kontaktafstand — aktiveret i pladens indlejrede profil):

| Plade | Del | Hvorfor support? |
| :--- | :--- | :--- |
| `Plate_00` | `HOUSE_12b` spjæld | Pladen svæver over aksel/hornnav (`Ø3,0` aksel + `Ø11` nav) når den printes liggende |
| `Plate_05` / `Plate_06` | `HOUSE_04L` / `HOUSE_04R` | Loft-LED-skinner (`7 mm`) hænger under dækket; `04L` også blæserkrave |
| `Plate_10` / `Plate_11` | `HOUSE_06` / `HOUSE_07` | Udvendig vindues-/dørramme (`4 mm`) og indvendig servokonsol/bærelister |
| `Plate_12` – `Plate_15` | `HOUSE_09L/R`, `HOUSE_10L/R` | Anslags-stopklods (`2 mm`) under tagpladen; `10L` desuden skorsten/servoplade |

**Support-frie plader (målt):** `Plate_01–04`, `Plate_07–09`, `Plate_16–17`. `HOUSE_05L/R` (bagvægge) er i Rev D vendt, så rumsiden (LED-kanal, `DHT22`-lomme, `M3`-klodser) vender **opad** → ingen support. Scriptet fejler (`EXIT 1`) hvis en plade uden support i profilen alligevel kræver support, eller omvendt.

**Bambu/Orca og Creality:** `.3mf`-filerne indeholder kun geometri; aktivér selv *Tree/Snug support, kun fra byggeplade* på de 9 plader ovenfor.

## Fælles slicer-indstillinger (`1628 g` total: `460 g` PETG + `1168 g` PLA+)

- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm` · **Vægge (Perimeters):** `3` (PLA+) / `4` (PETG) · **Top/Bund:** `5/4` lag · **Infill:** `25 % Gyroid`
- **Varmekrav — PETG (`240 °C` dyse / `80 °C` plade, blæser `30–50 %`):** `Plate_00` (`HOUSE_12a` varmeholder, `HOUSE_12b` spjæld + `HOUSE_11/13` testdele), `Plate_01`, `Plate_02` og `Plate_17` **SKAL** printes i **PETG**.
- **Strukturdele — PLA+ (`215 °C` dyse / `60 °C` plade, blæser `100 %`):** `Plate_03` – `Plate_16`.
- **Prusa MK4:** Åbn `.3mf` i PrusaSlicer → printer-, print- og filamentprofil (inkl. support, hvor krævet) indlæses automatisk fra den indlejrede `Slic3r_PE.config`.
- **Printtid:** `166.6 timer` for hele huset på én MK4 (summen af de 18 plader).

## Anbefalet printrækkefølge & Go/No-Go på `Plate_00`

1. **`Plate_00_Tolerance_Test.3mf`** (`164 × 79 mm`) — **PETG** — **Print denne FØRST!**
   - Indeholder: `HOUSE_11_Motorized_Door`, `HOUSE_13_Motorized_Window`, `HOUSE_12a_Heater_Mount`, `HOUSE_12b_Roof_Damper`.
   - **Go/No-Go kontrol:**
     - `27 Ω / 10 W` varmemodstand (legeme `≤ 50 × 10,4 × 10 mm`) lægges i de 2 endekappe-sadler i `HOUSE_12a`: kun de 2 `1,2 × 1,2 mm` puder rører; `10,6 mm` luft til gulv, `8,6 mm` til skinnerne. **Mål legemet FØR print — er det længere end `50 mm`, passer sadlerne ikke.**
     - `SG90`-horn passer i dørens hornslids-tap (`HOUSE_11`) og vinduets skubbeslids (`HOUSE_13`); `SG90`-hubben (`Ø7,4 mm`, arm klippet af) trykkes i spjældets hornnav (`HOUSE_12b`), som drejer frit i `HOUSE_10L`s `Ø3,4 mm` lejehuller (`Ø3,0 mm` aksel).
     - `Ø6×2 mm` neodymmagnet trykkes rent i `HOUSE_11`.
     - *For stram/løs?* Justér **`XY Hole Compensation`** (`±0,05 mm`) i sliceren — **ændr ikke STL-filerne**.
2. **`Plate_01`, `Plate_02` & `Plate_17`** — **PETG** (kælder `HOUSE_01L/01R` à `170 × 180 mm` + frontplader `HOUSE_02L/02R`, `161 × 88 mm`). Print alle PETG-plader i én serie, så filamentet kun skiftes én gang.
3. **`Plate_03` – `Plate_06`** (`166–173 × 176–184 mm`) — **PLA+** (stuegulv `03L/03R` & 1. sals dæk `04L/04R`).
4. **`Plate_07` – `Plate_11`** (`≤ 183 × 176 mm`) — **PLA+** (bagvægge `05L/05R`, skillevægge `08a/08b`, gavle `06/07`).
5. **`Plate_12` – `Plate_16`** (`≤ 192 × 174 mm`) — **PLA+** (4 tagmoduler `09L/R`, `10L/R` samt skillevægge `08c/08d`).

## Verifikation

Kør `_generator/generate_house_occt_cad.py`, derefter `_generator/verify_issues_11_12_12a.py`, `_generator/verify_rev_f.py` (varmeholder-luftspalte/vægge ≥ 1,65 mm/spjæld-rotation/BOM) og `_generator/slice_test_prusa.py` (alle 18 plader i PrusaSlicer, sletter `/tmp/prusa_house_test/` bagefter) for at kontrollere solid-/skal-optælling, vandtæthed, non-manifold kanter, MK4-pladegrænser, parvise mesh-kollisioner og indlejrede PLA/PETG-profiler på alle plader.

> Bemærk: PrusaSlicer-vægt/tid varierer ca. ±0,2 g / ±1 min mellem kørsler (multitråds-nondeterminisme); tallene er fra seneste kørsel i `prusa_slice_report.json`. Én enkelt support-ekstrusion i auto-probe på Plate_03 optræder sporadisk (0–1 linje) og betragtes som slicer-støj.
