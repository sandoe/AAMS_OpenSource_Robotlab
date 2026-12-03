# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL

Der er **10 byggeplader pr. printermappe**: 8 produktionsplader (1A, 1B, 2A, 2B, 3, 4, 5, 7), testplade 0 og valgfri plade 6. Alle passer på **Prusa MK4 `250×210 mm`** og **Bambu Lab `256×256 mm`**. Plade 1B/2B passer ikke på en `220×220 mm` Creality-plade i den leverede orientering; kontrollér printerens arbejdsområde før slicing. Storformat-printere (`≥ 260×240 mm`) kan printe 1-styk `DELTA_01` og `DELTA_02` direkte fra [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 10 `.3mf`-byggeplader + 2 `.ini`-profiler (`0,20 mm` strukturel & uden støtte) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 10 plade-`.3mf`-filer (vælg blot egen printer/filamentprofil) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 10 plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 15 individuelle `.stl`-filer (inkl. både hele og split `01A/01B` & `02A/02B`) |

## Fælles slicer-indstillinger
- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm` · **Vægge:** `4` · **Top/Bund:** `5` lag · **Infill:** `25–30 % Gyroid`
- **Varmekrav (PETG `240 °C / 80 °C`):** Print **`DELTA_04` (overarme)** og **`DELTA_10` (styreboks)** i **PETG** pga. varme fra `MG996R`/`DS3218` og `LM2596S`. `DELTA_05` (parallelstænger) kan printes i **PETG** eller **PLA+** (højere E-modul).
- **Støttemateriale:** **Ingen** på Plade 1A/B, 2A/B, 4, 5, 6 og 7. Let **organisk støtte fra byggeplade** under gaffelørerne på `DELTA_04` (Testplade 0 og Plade 3).

## Anbefalet printrækkefølge & Go/No-Go på `Testplade0`

1. **`Pakke3_Testplade0_Tolerance_Indsats_og_Leje.3mf`** *(~40 g / ~2,5 t)* — **Print denne FØRST!** Verificér:
   - `625ZZ` (`Ø5 mm` inderring): Fast glidning over `DELTA_04`'s `Ø4,90 mm` lejetap.
   - `M3×5×4 mm` smelteindsats: Smeltes plant i `DELTA_05` (`Ø4,0×5,0 mm`) med `220–240 °C` loddekolbe uden udbuling.
   - `POS3 (SA3T/K)` kugleled: Passer rent i `8,00 mm` clevis-gaflen på `DELTA_04` med `M3×16` + Nyloc.
   - `DELTA_08` griberfinger: Glider let i T-noten på `DELTA_07` uden slør.
   - *For stram/løs?* Justér **`XY Hole Compensation`** i sliceren (`±0,05 mm`) — **ændr ikke STL-filerne**.
2. **`Plade 1A` + `Plade 1B`** (`DELTA_01A` + `01B` topplade — PLA+/PETG, ~105 g, `1A: 203,2928 × 116,5470 mm; 1B: 244,5182 × 151,5470 mm`)
3. **`Plade 2A` + `Plade 2B`** (`DELTA_02A` + `02B` bundbakke m. 3× Ø36 mm skåle — PLA+, ~95 g, `2A: 203,2928 × 116,5470 mm; 2B: 244,9772 × 151,5470 mm`)
4. **`Plade 3`** (`3× DELTA_04` biceps + `6× DELTA_05` parallelstænger — **PETG**, ~110 g)
5. **`Plade 4`** (`DELTA_06` effektor, `DELTA_07/08` griber — PLA+, masse afhænger af slicing)
6. **`Plade 5`** (`DELTA_10` elektronikboks **PETG** + `DELTA_11` låg — ~80 g)
7. **`Plade 7`** (`DELTA_09` kalibreringsjig på egen plade, 196,5614 × 170,2272 mm).
8. **`Plade 6` *(valgfri)*** (6 × 175 mm halvsøjler til 3 demosøjler; 175 × 160 mm). Produktion kræver alu-søjler.

Plade 4 beholder det eksisterende filnavn med `Kalibreringsjig`, men indeholder nu kun effektor og griberdele; jiggen ligger på plade 7.

Alle 30 3MF-filer indeholder `Metadata/Slic3r_PE.config` med MK4-profil.
Bambu/Creality-brugere skal vælge deres egen maskinprofil før slicing.
Testplade 0, plade 3, 5 og 6 bruger PETG; øvrige bruger PLA.
Testplade 0 og plade 3 har organisk støtte fra byggepladen aktiveret.
Maksimalt X-spænd er **244,9772 mm** (2B); maksimalt Y-spænd er **203,9000 mm** (5).
Splitfugens mål og montering findes i **DLT-SPLIT-01** og samleguiden.
