# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL

Alle 5 byggeplader er pakket til standard-printere (**Prusa MK4 `250×210 mm`**, **Bambu Lab `256×256 mm`** og **Creality `220×220 mm`**). Alle 27 individuelle `.stl`-filer ligger desuden i [`stl/`](./stl/).

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 5 `.3mf`-byggeplader + 2 `.ini`-profiler (`0,20 mm` strukturel & uden støtte) |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 5 rene plade-`.3mf`-filer (vælg blot egen printer/filamentprofil) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 5 generiske `220×220 mm` plade-`.3mf`-filer |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 27 individuelle `.stl`-filer (`MB1..MB4`, `B1/B2`, `M1/M2`, `F1/F2`, `J4/J5/J6`, `G1..G4`, `S1/S2`, `NS1/NS2`, `POT_*`) |

## Fælles slicer-indstillinger
- **Laghøjde:** `0,20 mm` (`0,15 mm` anbefales til `J4/J5/J6` og `G1..G4` for silkeblød bajonet/kæbegang)
- **Vægge:** `4` perimeters · **Top/Bund:** `5` lag · **Infill:** `25–30 % Gyroid`
- **Varmekrav (PETG):** Print **`B1/B2`**, **`M1/M2`** og **`MB2`** i **PETG** pga. varme fra `DS3218`/`MG996R` og `LM2596S`.

## Anbefalet printrækkefølge & Go/No-Go på `Testplade0`
1. **`Pakke1_Testplade0_Tolerance_Lejer_og_Bajonet.3mf`** *(44,58 g slicet / 3 t 44 m)* — Test Quarter-Turn bajonetten (`J6_QUICK_CHANGE` $\leftrightarrow$ `G1` + `M3×10` bajonetlås), kæbegang (`G3`) og bøsning (`NS1`). Justér *XY Hole Compensation* (`±0,05 mm`) i sliceren ved behov.
2. **`Plade 1`** (`MB1`, `MB1R`, `MB2`, `MB3`, `MB4` — base & universal elektronikskuffe)
3. **`Plade 2`** (`B1`, `B2`, `M1`, `M2`, `S1/S2`, `NS1/NS2` — **PETG** anbefalet til tårn & overarm!)
4. **`Plade 3`** (`F1/F2`, `J4/J5/J6` Rinnegan-håndled & `G1..G4` griber)
5. **`Plade 4`** (`POT_B`, `POT_RB`, `POT_MA_2`, `POT_FA`, `POT_G` — 4-DOF Mimic Master-Robot)

## Support, PETG og slicet filamentvægt (Rev J — ærlig status)

- **Alle plader er PETG** (`Pakke1_Plade1_Base_og_Daeksler_PETG.3mf` — omdøbt fra `_PLA`).
- **Alle 5 plader kræver support.** Overhængsanalyse (`_generator/analyze_overhangs.py`, grænse 44° fra lodret, trimesh, `_generator/overhang_report.json`) viser, at næsten alle dele har overhæng på 100–12.000 mm² selv i bedste orientering (f.eks. `MB1` 12.063 mm², `M1` 4.022, `J5` 2.872, `F1` 1.894, `G1` 1.606). Kun `MB1R`, `NS1`, `NS2`, `G2`, `S1`, `S2` er (næsten) support-frie. Orientering/vendinger (B2, F2, G3 vendt 180°) er optimeret, men support kan ikke undgås.
- Prusa-profilen `prusa/prusa_mk4_020mm_petg_support.ini`: **snug support (`support_material_style = snug`), overalt (ikke kun fra byggeplade), tærskel 46°**. Bambu/Creality-plader indeholder ingen printerprofil: slå selv support til (snug eller træ, 46°).
- **Slicet filamentvægt (PrusaSlicer 2.9.6 CLI `--export-gcode`, 0,20 mm, PETG, snug support, inkl. support):** Plade 1 **210,21 g** (16 t 01 m) · Plade 2 **171,04 g** (12 t 49 m) · Plade 3 **194,96 g** (15 t 01 m) · Plade 4 **53,90 g** (4 t 23 m) · Testplade0 **44,58 g** (3 t 43 m) · **I alt 674,69 g, 52 t 00 m**.
- Slicer-status (Round 2): alle 5 plader slicet med **rc = 0, 0 "gcode path conflicts", 0 crashes** (`PLATE_GAP_MM = 10`, layout centreret på MK4-bedet 250×210; verificeret af `verify_prusa_plates.py`). Gcode i `/tmp/prusa_test/` (ikke i repo).
- Vægtykkelse: **alle 29 dele** (22 strukturelle + `POT_*` + `DOF6_OPT_*`) er ray-cast-verificeret ≥ 1,60 mm med 60 000 punkter/del og 0 undtagelser (`audit_pakke1_fasteners.py` [03]); ingen åbne poster.
