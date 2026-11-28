# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL

Alle 7 byggeplader er pakket til standard-printere (**Prusa MK4 `250×210 mm`**, **Bambu Lab `256×256 mm`** og **Creality `220×220 mm`**). Storformat-printere (`≥ 260×240 mm`) kan printe 1-styk `DELTA_01` og `DELTA_02` direkte fra [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 7 `.3mf`-byggeplader + 2 `.ini`-profiler (`0,20 mm` strukturel & uden støtte) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 7 rene plade-`.3mf`-filer (vælg blot egen printer/filamentprofil) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 7 generiske plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 15 individuelle `.stl`-filer (inkl. både hele og split `01A/01B` & `02A/02B`) |

## Fælles slicer-indstillinger
- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm` · **Vægge:** `4` · **Top/Bund:** `5` lag · **Infill:** `25–30 % Gyroid`
- **Varmekrav (PETG `240 °C / 80 °C`):** Print **`DELTA_04` (overarme)** og **`DELTA_10` (styreboks)** i **PETG** pga. varme fra `MG996R`/`DS3218` og `LM2596S`. `DELTA_05` (parallelstænger) kan printes i **PETG** eller **PLA+** (højere E-modul).
- **Støttemateriale:** **Ingen** på Plade 0, 1, 2, 4, 5 og 6. Kun let **organisk støtte fra byggeplade** under gaffelørerne på `DELTA_04` (Plade 3), hvis din printer ikke brobygger `8,0 mm` rent.

## Anbefalet printrækkefølge & Go/No-Go på `Testplade0`

1. **`Pakke3_Testplade0_Tolerance_Indsats_og_Leje.3mf`** *(~40 g / ~2,5 t)* — **Print denne FØRST!** Verificér:
   - `625ZZ` (`Ø5 mm` inderring): Fast glidning over `DELTA_04`'s `Ø4,90 mm` lejetap.
   - `M3×5×4 mm` smelteindsats: Smeltes plant i `DELTA_05` (`Ø4,0×5,0 mm`) med `220–240 °C` loddekolbe uden udbuling.
   - `POS3 (SA3T/K)` kugleled: Passer rent i `8,00 mm` clevis-gaflen på `DELTA_04` med `M3×16` + Nyloc.
   - `DELTA_08` griberfinger: Glider let i T-noten på `DELTA_07` uden slør.
   - *For stram/løs?* Justér **`XY Hole Compensation`** i sliceren (`±0,05 mm`) — **ændr ikke STL-filerne**.
2. **`Plade 1A` + `Plade 1B`** (`DELTA_01A` + `01B` topplade — PLA+/PETG, ~105 g, `≤ 228 × 148 mm`)
3. **`Plade 2A` + `Plade 2B`** (`DELTA_02A` + `02B` bundbakke m. 3× Ø36 mm skåle — PLA+, ~95 g, `≤ 225 × 148 mm`)
4. **`Plade 3`** (`3× DELTA_04` biceps + `6× DELTA_05` parallelstænger — **PETG**, ~110 g)
5. **`Plade 4`** (`DELTA_06` effektor, `DELTA_07/08` griber & `DELTA_09` kalibreringsjig — PLA+, ~75 g)
6. **`Plade 5`** (`DELTA_10` elektronikboks **PETG** + `DELTA_11` låg — ~80 g)
7. **`Plade 6` *(valgfri)*** (`3× DELTA_03` printede V-Slot søjler på diagonal — til `256×256` eller print 1 ad gangen fra `stl/` på `220×220`!)
