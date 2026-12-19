# 02_print_files — Færdige byggeplader (Pakke 5 SCARA)

Printer: **Prusa MK4, byggeplade 250 × 210 mm** (Plade 4 og Heavy Duty passer også på 250 × 210 mm — *ikke* 220 × 220 mm).
Prusa-filerne (`prusa/`) indeholder en komplet PrusaSlicer-profil (0,20 mm QUALITY, 0,4 mm dyse, 4 perimeters, 30 % gyroid).
`bambu_orca/` og `creality_generic/` har samme geometri (positioner inden for 250 × 210 mm); læg profilen på selv.

Alle plader er test-sliced med `prusa-slicer --export-gcode`:

| Plade | Fil | Materiale | Filament (g) | Printtid | Support |
|---|---|---|---:|---:|---|
| 1 | `Pakke5_Plade1_Base_og_Z_Vogn_PETG.3mf` | PETG | 365,51 | 1 d 4 t 56 min 9 s | snug, kun byggeplade |
| 2 | `Pakke5_Plade2_Overarm_og_Underarm_PETG.3mf` | PETG | 198,69 | 15 t 56 min 27 s | ingen |
| 3 | `Pakke5_Plade3_Elektronikboks_og_Griber_PETG.3mf` | PETG | 135,34 | 10 t 56 min 6 s | snug, kun byggeplade |
| 4 | `Pakke5_Plade4_Sorteringsbakke_PLA.3mf` | PLA | 89,33 | 6 t 51 min 5 s | ingen |
| HD | `Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf` | PETG | 542,61 | 1 d 19 t 32 min 59 s | snug, kun byggeplade |

Standard (plade 1–4): **788,87 g, 62 t 39 min 47 s**.

**Support:** Der er *ikke* "zero-support". Skrå flader med overhæng > 44° fra lodret (plade 1: 471,7 mm², plade 3: 178,1 mm², HD: 388,1 mm²) får snug support (`support_material_buildplate_only=1`, tærskel 46°). Plane lofter (broer) printes uden support.
Mindste vægtykkelse er kontrolleret med ray-cast på alle 15 STL-filer (`_generator/check_wall_thickness.py`, krav ≥ 1,60 mm).
Regenerér: `python _generator/generate_scara_3mf_plates.py`.
