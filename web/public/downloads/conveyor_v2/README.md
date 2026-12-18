# AAMS Pakke 2 v2 — Modulært Kæde-Transportbånd (`20×20 V-Slot 500 mm` + `GT2 3:1` Paralleldrev)

Dette er den komplette, isolerede **v2-revision** af AAMS Pakke 2 transportbåndet, baseret på standard **500 mm `20×20` V-Slot** aluminiumsprofiler (uden savning), gennemgående **stationære `M8×130` akselbolte** med indbyggede `608ZZ`-lejer i tandhjulene og en parallelt ophængt **NEMA 17** med **GT2 20T → 60T (`3,00 : 1`)** remtræk.

Alle eksisterende **Rev N**-filer uden for `08_v2_2020_gt2/` er helt urørte.

---

## Arkitektur og Vigtige Ændringer fra Rev N

1. **Genbrugt Kædebånd:** Samme `CONV_06_Chain_Link_0Support` (`48,0 mm` bred, `15,0 mm` deling), skaleret til `76` aktive led (+ `2` reserve = `78` i alt) ved `C_DIST = 480,0 mm`.
2. **2× Standard `500 mm` V-Slot:** Placeret ved `X ∈ [-10, 490] mm`, `|Y| = 46 mm`, `Z ∈ [50, 70] mm`. Alle `36` Series-20 M4 T-møtrikker sidder helt inde i sporet (`X ∈ [-6, 463] mm`, min. `4,0 mm` fri endeafstand ved `V2_07` remskærm; hovedleje- og strammerblokke ligger ved `X ∈ [16, 463] mm`) + styre-nibs i top-sporet mod vridning.
3. **Ingen Ø8 akselstænger eller stopringe:** Erstattet af `2× ISO 4014 M8×130 mm` 8.8 sekskantbolte (`112 mm` blokspænd + `2× M8` skiver + `M8` nyloc = `123,2 mm` stak med `6,8 mm` udhæng). Hvert `12T`-tandhjul drejer om `2× 608ZZ` indeni navet, holdt aksialt på drevenden af `V2_02L/R` cirkulære lejelæber og på strammerenden af `2× V2_16_Idler_Retainer_Plate`.
4. **Parallel GT2 `3,00 : 1` Drivlinje:** NEMA 17 sidder beskyttet under `-Y` vangen (`X = 2,0, Z = 28,28 mm`) i `V2_06` m. `±2,0 mm` vertikal remstrammer-slids (`C = 63,75 mm`, `GT2-210` lukket 6 mm rem, `156,96°` omslutning) ind på den direkte printede `60T` GT2-krans på `V2_04A` (`Ø37,69 mm`). Dermed udgår `5×8 mm` akselkobling og ekstern gearkasse helt.
5. **Fast Integreret Elektronik, Sensorer & Diverter:**
   - `V2_09` elektronikboks under båndet (`Z_bund = 8,0 mm`, `≥ 3,15 mm` frigang under returkæde) med plads til ESP32 + W5500 + TMC2209 + LM2596S + 2× WAGO 221-415 og aftageligt låg (`V2_10`).
   - `V2_11` sensorportal med `TCS34725` RGB (`X = 198,0`) og `LJ12A3-4-Z/BX` NPN (`X = 222,0`) over pucks (`Ø35×18 mm`).
   - `V2_12/13/14` MG996R diverter-arm (`0°..-65°`) + `22°` udløbssliske (`V2_14` kanalcenter `X = 368,0 mm`).

---

## Mappestruktur

- [`01_bom/stykliste_v2.md`](./01_bom/stykliste_v2.md) & [`bom_v2_dkk.csv`](./01_bom/bom_v2_dkk.csv) — Komplet stykliste med 100 % danske butikker og priser.
- [`02_print_files/`](./02_print_files/) — `22` printklare `.stl`-dele (`0 support`), `9` plader til Prusa / Bambu-Orca / Creality (`.3mf`), samt `9` PrusaSlicer `.bgcode`-filer (`879,16 g PETG`, `41 t 05 min 40 s` i alt) og [`plates_manifest_v2.json`](./02_print_files/plates_manifest_v2.json).
- [`03_cad_and_drawings/`](./03_cad_and_drawings/) — `22` `.step`-filer, fuldt dimensionssat samlet PDF ([`AAMS_Pakke2_v2_Tekniske_Tegninger.pdf`](./03_cad_and_drawings/2d_pdf/AAMS_Pakke2_v2_Tekniske_Tegninger.pdf)) samt `SVG`/`DXF` vektorer for alle 22 dele + samling.
- [`04_calculations/styrkeberegning_v2.md`](./04_calculations/styrkeberegning_v2.md) & [`calc_v2_strength.py`](./04_calculations/calc_v2_strength.py) — 43 kontroller (`SF_min = 3,37`, alle `≥ 2,0`, beregnet masse `3,01 kg`).
- [`_generator/`](./_generator/) — Parametrisk SSOT ([`conveyor_v2_params.yaml`](./_generator/conveyor_v2_params.yaml)), CAD-generator, uafhængig OCCT B-Rep verifikator (`verify_conveyor_v2.py` + `v2_final_audit.py` — **387 PASS / 0 FAIL / EXIT 0**), printplade- og 2D-tegningsskripts.

---

## Reproducér Alt Fra Bund

```bash
PY=/home/aso/.gemini/antigravity/plugin_data/cad/venv/bin/python
$PY _generator/generate_conveyor_v2_cad.py
$PY _generator/verify_conveyor_v2.py
$PY _generator/generate_conveyor_v2_plates.py
$PY _generator/generate_conveyor_v2_drawings.py
$PY 04_calculations/calc_v2_strength.py
```
