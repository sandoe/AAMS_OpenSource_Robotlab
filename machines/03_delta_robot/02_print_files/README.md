# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL

Der er **10 byggeplader pr. printermappe**: 8 produktionsplader (1A, 1B, 2A, 2B, 3, 4, 5, 7), testplade 0 og valgfri plade 6. Alle passer på **Prusa MK4 `250×210 mm`** og **Bambu Lab `256×256 mm`**. Plade 1B/2B passer ikke på en `220×220 mm` Creality-plade i den leverede orientering; kontrollér printerens arbejdsområde før slicing. Storformat-printere (`≥ 260×240 mm`) kan printe 1-styk `DELTA_01` og `DELTA_02` direkte fra [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 10 `.3mf`-byggeplader + 2 `.ini`-profiler (`0,20 mm` PETG, `4` perimetre, `5` top/bund: `nosupport` / `structural` = snug support kun fra byggeplade) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 10 plade-`.3mf`-filer (vælg blot egen printer/filamentprofil) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 10 plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 15 individuelle `.stl`-filer (inkl. både hele og split `01A/01B` & `02A/02B`) |

## Fælles slicer-indstillinger
- **Materiale:** hele robotten i **PETG** (`240 °C / 80 °C`) · **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm` · **Vægge:** `4` · **Top/Bund:** `5` lag · **Infill:** `30 % Gyroid` (synkroniseret med `styrkeberegning.tex` krav `≥ 30 %`)
- **Støttemateriale (PrusaSlicer 2.9.6-verificeret):** `snug` support **kun fra byggeplade** på Testplade 0 og Plade 1A, 3, 4, 5 og 7 (uden support giver PrusaSlicer stabilitetsadvarsler: *floating bridge anchors / loose extrusions*, og på Plade 4 et tomt lag i `DELTA_08`). **Ingen** support på Plade 2A, 2B og 6. **Plade 1B** printes uden support på MK4, fordi snug support ville udvide printet til `X = 250,4 mm` (over `250 mm`-pladen); PrusaSlicer advarer her om *floating object part / bridge anchors* — brug en `≥ 256 mm`-printer (Bambu) med snug support, hvis det ønskes.
- **Slicet vægt/tid (PrusaSlicer 2.9.6, MK4, `.3mf`-profil):** se tabellen herunder (PETG, `1,27 g/cm³`). `rc = 0`, `0` path conflicts, `0` crashes på alle 10 plader.

| Plade | Indhold | PETG [g] | Tid | Support |
| :--- | :--- | ---: | ---: | :---: |
| Testplade 0 | Tolerance-indsats & leje | `48,85` | `3 t 33 m` | snug |
| Plade 1A | `DELTA_01A` topplade del A | `93,35` | `6 t 06 m` | snug |
| Plade 1B | `DELTA_01B` topplade del B | `122,14` | `8 t 10 m` | — |
| Plade 2A | `DELTA_02A` bundbakke del A | `65,96` | `4 t 03 m` | — |
| Plade 2B | `DELTA_02B` bundbakke del B | `112,24` | `6 t 57 m` | — |
| Plade 3 | 3× biceps + 6× underarmsstang (`193 mm`) | `136,22` | `9 t 41 m` | snug |
| Plade 4 | Effektor + griber | `45,51` | `3 t 31 m` | snug |
| Plade 5 | `DELTA_10` boks + `DELTA_11` låg (roteret 90°, side om side) | `175,31` | `11 t 04 m` | snug |
| Plade 6 | 6× 175 mm halv-søjler (kun demo `≤ 50 g`) | `265,68` | `18 t 37 m` | — |
| Plade 7 | `DELTA_09` kalibreringsjig | `56,45` | `4 t 02 m` | snug |
| **Sum produktion (1A–5, 7)** | | **`807,18`** | | |
| **Sum inkl. Testplade 0** | | **`856,03`** | | |
| **Sum inkl. Plade 6** | | **`1.121,71`** | | |

## Anbefalet printrækkefølge & Go/No-Go på `Testplade0`

1. **`Pakke3_Testplade0_Tolerance_Indsats_og_Leje.3mf`** *(48,85 g / 3 t 33 m)* — **Print denne FØRST!** Verificér:
   - `625ZZ` (`Ø5 mm` inderring): Fast glidning over `DELTA_04`'s `Ø4,90 mm` lejetap.
   - `M3×5×4 mm` smelteindsats: Smeltes plant i `DELTA_05` (`Ø4,0×5,0 mm`) med `220–240 °C` loddekolbe uden udbuling.
   - `POS3 (SA3T/K)` kugleled: Passer rent i `8,00 mm` clevis-gaflen på `DELTA_04` med `M3×16` + Nyloc.
   - `DELTA_08` griberfinger: Glider let i T-noten på `DELTA_07` uden slør.
   - *For stram/løs?* Justér **`XY Hole Compensation`** i sliceren (`±0,05 mm`) — **ændr ikke STL-filerne**.
2. **`Plade 1A` + `Plade 1B`** (`DELTA_01A` + `01B` topplade — PETG, 93,35 g (1A) / 122,14 g (1B), `1A: 203,2928 × 116,5470 mm; 1B: 244,5182 × 151,5470 mm`)
3. **`Plade 2A` + `Plade 2B`** (`DELTA_02A` + `02B` bundbakke m. 3× Ø36 mm skåle — PETG, 65,96 g (2A) / 112,24 g (2B), `2A: 203,2928 × 116,5470 mm; 2B: 244,9772 × 151,5470 mm`)
4. **`Plade 3`** (`3× DELTA_04` biceps + `6× DELTA_05` parallelstænger — **PETG**, 136,22 g)
5. **`Plade 4`** (`DELTA_06` effektor, `DELTA_07/08` griber — PETG, 45,51 g)
6. **`Plade 5`** (`DELTA_10` elektronikboks **PETG** + `DELTA_11` låg — 175,31 g)
7. **`Plade 7`** (`DELTA_09` kalibreringsjig på egen plade, 196,5614 × 170,2272 mm, 56,45 g).
8. **`Plade 6` *(valgfri)*** (6 × 175 mm halvsøjler til 3 demosøjler; 175 × 160 mm; 265,68 g). **Kun letvægts-demo `≤ 50 g`** — produktion/høj last kræver `2020` alu-søjler.

Plade 4 beholder det eksisterende filnavn med `Kalibreringsjig`, men indeholder nu kun effektor og griberdele; jiggen ligger på plade 7.

Alle 30 3MF-filer indeholder `Metadata/Slic3r_PE.config` med MK4-profil.
Bambu/Creality-brugere skal vælge deres egen maskinprofil før slicing.
Alle plader er PETG (4 perimetre, 5 top/bund). Snug support fra byggepladen er aktiveret på Testplade 0 og Plade 1A, 3, 4, 5 og 7.
Maksimalt X-spænd er **244,9772 mm** (2B); maksimalt Y-spænd er **193,0 mm** (3).
Splitfugens mål og montering findes i **DLT-SPLIT-01** og samleguiden.
