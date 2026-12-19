# 02_print_files — AAMS Pakke 7 Stewart (5 plader, alle PETG)

Genereres af `_generator/generate_stewart_3mf_plates.py` fra `03_cad_and_drawings/stl/` (Original Prusa MK4: 250 × 210 mm bed).
Mapperne `prusa/`, `bambu_orca/` og `creality_generic/` indeholder **identiske** `.3mf` (geometri + PrusaSlicer-konfiguration i `Metadata/Slic3r_PE.config`); kun `prusa/` er slice-testet. Bambu/Orca/Creality læser geometrien og kræver eget printerprofil-valg.

## Fælles profil (alle plader — materiale PETG, også elektronikdækslet)
`PETG` 240/85 °C · 0,20 mm lag · **5 perimetre** · 30 % gyroid · brim 3 mm · **snug support, kun fra byggeplade** (`support_material_style = snug`, `support_material_buildplate_only = 1`, overhængstærskel `support_material_threshold = 44`).
Tidligere `Plade2b ... PLAplus` er omdøbt til `Plade2b_Elektronikdaeksel_PETG.3mf` og bruger samme PETG-profil (ingen PLA+-plade længere).

## Slice-test (PrusaSlicer 2.9.6, `--export-gcode`, MK4)
Resultat for alle 5 plader: **rc = 0, 0 path conflicts, 0 crashes, 0 advarsler**. Rådata: `prusaslicer_test_results.json`. Test-G-code er slettet efter måling (`/tmp/prusa_stewart_test/`).

| Plade | Indhold | Filament | Printtid | Support |
|---|---|---:|---:|---|
| 1 `Plade1_Base_Plate_PETG` | STEW_01 | **319,29 g** | 1 d 7 t 16 m 52 s | ingen nødvendig |
| 2a `Plade2a_Topplatform_PETG` | STEW_02 | **195,75 g** | 20 t 30 m 4 s | ingen nødvendig |
| 2b `Plade2b_Elektronikdaeksel_PETG` | STEW_08 | **53,60 g** | 5 t 28 m 8 s | ingen nødvendig |
| 3 `Plade3_6RUS_Servoarme_og_Staenger_PETG` | 6× STEW_03 + 6× STEW_04 | **88,20 g** | 10 t 8 m 43 s | ingen nødvendig |
| 4 `Plade4_6UPS_Lineaer_Aktuatorer_PETG` (valgfri UPS-koncept) | 6× STEW_05, 6× STEW_06, 12× STEW_07 | **343,77 g** | 1 d 10 t 34 m 15 s | snug, kun fra byggeplade (549 support-sektioner) |

| Sum | Filament | Printtid |
|---|---:|---:|
| **6-RUS (plade 1 + 2a + 2b + 3)** | **656,84 g (0,657 kg)** | ≈ 67,4 t |
| Alle 5 plader (inkl. UPS-koncept) | 1.000,61 g (1,0 kg) | ≈ 102,0 t |

Dermed er de tidligere modstridende estimater erstattet af målte tal: **0,657 kg til 6-RUS, 1,0 kg inkl. UPS-plade**. Gram er PrusaSlicer-estimater ved `filament_density = 1,27 g/cm³`; reel forbrug afviger typisk få %.

## Vægtykkelse
Alle 8 STL er ray-cast-målt (`local_thickness`) til ≥ 1,65 mm (se `04_calculations/verify_stewart.py`). Rettet i generatoren: STEW_01 (r_main 102 → 105,5 mm, afløbsslids 12 → 11,3 mm, fas 1,0 mm), STEW_03 (gennemgående lysningsslids), STEW_05 (kegle-top Ø21,6 → Ø22,4 mm).
