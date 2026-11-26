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
1. **`Pakke1_Testplade0_Tolerance_Lejer_og_Bajonet.3mf`** *(~30 g / ~1,5 t)* — Test Quarter-Turn bajonetten (`J6_QUICK_CHANGE` $\leftrightarrow$ `G1` + radial `M3×6`), kæbegang (`G3`) og bøsning (`NS1`). Justér *XY Hole Compensation* (`±0,05 mm`) i sliceren ved behov.
2. **`Plade 1`** (`MB1`, `MB1R`, `MB2`, `MB3`, `MB4` — base & universal elektronikskuffe)
3. **`Plade 2`** (`B1`, `B2`, `M1`, `M2`, `S1/S2`, `NS1/NS2` — **PETG** anbefalet til tårn & overarm!)
4. **`Plade 3`** (`F1/F2`, `J4/J5/J6` Rinnegan-håndled & `G1..G4` griber)
5. **`Plade 4`** (`POT_B`, `POT_RB`, `POT_MA_2`, `POT_FA`, `POT_G` — 4-DOF Mimic Master-Robot)
