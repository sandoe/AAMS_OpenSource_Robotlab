# AAMS Modulært Kæde-Transportbånd — Open-Source (Rev L1)

> **300 / 450 / 600 mm Modulært Kæde-Transportbånd & Farvesorterings-Station**
> 100 % parametrisk OpenCASCADE 8.0 B-Rep design · `0,000 mm³` CAD-kollision · 42 ISO 128 A3-arbejdstegninger · Klar til Prusa, Bambu Lab & Creality (`X ∈ [5, 215] × Y ∈ [5, 205] mm`)
>
> **Status (`Rev L1`):** `CAD-, tolerance-, fastener- & styrkeverificeret` · `Afventer 1. fysiske bordtest` — se [Prototype-testprotokol](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).

![AAMS Modular Conveyor Belt](05_assembly_guide/images/conveyor_assembled_hero.png)

## Quickstart — Følg rækkefølgen `01` → `06`

| Trin | Mappe | Indhold | Direkte adgang |
| :---: | :--- | :--- | :--- |
| **1** | `01_bom/` | Stykliste, EU-sourcingguide & dansk prisliste (`329,60 / 412,00 kr.`) | [stykliste.md](01_bom/stykliste.md) · [bom_priser_dkk.csv](01_bom/bom_priser_dkk.csv) |
| **2** | `02_print_files/` | Klar-til-print `.3mf` til **Prusa**, **Bambu/Orca**, **Creality** + universelle `.stl` | [Printguide](02_print_files/README.md) · [prusa/](02_print_files/prusa/) · [bambu_orca/](02_print_files/bambu_orca/) · [creality_generic/](02_print_files/creality_generic/) |
| **3** | `03_cad_and_drawings/` | 25+9 stk. 3D `.step` + komplet 42-arks ISO 128 A3 tegningssæt | [Komplet 42-arks PDF](03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf) · [step/](03_cad_and_drawings/step/) · [heavy_duty/](03_cad_and_drawings/heavy_duty/) |
| **4** | `04_calculations/` | Analytisk styrke- & dimensioneringsrapport (`PETG`, aksler, lejer, ramme, lukket `17T:51T` HD 3:1) | [styrkeberegning.pdf](04_calculations/styrkeberegning.pdf) |
| **5** | `05_assembly_guide/` | 10-trins standard samleguide + selvstændig 12-trins Heavy-Duty 3:1 & Diverter guide | [samleguide.pdf](05_assembly_guide/samleguide.pdf) · [**samleguide_heavy_duty.pdf**](05_assembly_guide/samleguide_heavy_duty.pdf) · [PROTOTYPE_TEST_PROTOCOL.md](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md) |
| **6** | `06_firmware/` | ESP32-firmware (`TMC2209 UART2 + StallGuard4`), sikkerhedskredsløb & Python master | [Firmware-guide](06_firmware/README.md) · [esp32/](06_firmware/esp32/) · [python/](06_firmware/python/) |
| **7** | `07_laser_cut_edition/` | **6 mm Birkekrydsfiner Laser-Edition** (`600×400` & `400×300` DXF/SVG plader, 100 % COTS/kæde-kompatibel) | [Laser-guide](07_laser_cut_edition/README.md) · [**samleguide_laser_cut.pdf**](07_laser_cut_edition/samleguide_laser_cut.pdf) · [sheets/](07_laser_cut_edition/sheets/) |

## Modulære længdevarianter (`300 / 450 / 600 mm`)

| Version | Vangelængde (m. sliske) | Akselafstand `C` | Midtermoduler (`01M`+`02M`) | Kædeled & `Ø2×45 mm` stifter | `2020 V-Slot` | Skruer / møtr. / T-møtr. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ver. S (300 mm)** | `300,0` (`348,7 mm`) | `240,0 mm` | `0 sæt` | `44` (`660 mm`) | `2× 188 mm` | `59` / `20` / `20` |
| **Ver. M (450 mm)** | `450,0` (`498,7 mm`) | `390,0 mm` | `1 sæt` (+150 mm) | `64` (`960 mm`) | `2× 338 mm` | `67` / `24` / `24` |
| **Ver. L (600 mm)** | `600,0` (`648,7 mm`) | `540,0 mm` | `2 sæt` (+300 mm) | `84` (`1260 mm`) | `2× 488 mm` | `75` / `28` / `28` |

*(Standard 300 mm befæstelse: `20× M4×10` + `20× T-møtrik`, `8× M4×12` + `8× M4 møtrik`, `2× M3×16` trækstrammer `[-1,0, +2,5] mm`, `4× M3×10`, `5× M3×8`, `13× M3×6`, `2× M2,5×6`, `4× DIN 916 M3×8` + `1× DIN 916 M3×6` med indstøbte `ISO 4032 M3` møtrikker, `4× 608ZZ`, `2× DIN 705 A8`, `2× Ø8×11×1,5 mm` shims, `1× Ø12×0,8 mm` + `2× Ø20×1,25 mm` fender-skiver, `44 (+2) × Ø2,0×45,0 mm` stifter. Ønskes **1,2 m** anbefales **2× 600 mm moduler i serie**.)*

## Licens & Udviklerfiler
- **Open-Source Licens:** Se [LICENSE](LICENSE) (MIT for firmware/kode · CERN-OHL-S v2 / CC BY-SA 4.0 for hardware og tegninger).
- **For udviklere:** Parametrisk CAD-kildekode (`conveyor_params.yaml`, OpenCASCADE/build123d-generatorer, 3MF-pladegenerator, 2D-tegningsmotor og verifikationsscripts) ligger samlet i [`_generator/`](_generator/).

---

## English Summary (International Open-Source Quick Reference)
- **What it is:** Modular 3D-printable industrial-style tabletop chain conveyor (`300 / 450 / 600 mm`, expandable to `1.2 m` via `2× 600 mm` in series, optional enclosed 2-part **3:1 Heavy-Duty** gearbox kit [`17T:51T`, `CONV_HD_01..06`, `5× 608ZZ`, `Ø8×125 mm` D-flat shaft] & **MG996R** 25T alu disc diverter) with color (`TCS34725`) + inductive metal (`LJ12A3-4-Z/BX`) sorting and optical closed-loop encoder (`FC-03` + 20-slot wheel, `9.0 mm/pulse`).
- **Key specs (`Rev L1`):** `12–24 V DC SELV`, `NEMA 17` (`17HS4401`) + `TMC2209` (`UART2` `GPIO 16/17` + `StallGuard4 DIAG GPIO 14`), `ESP32 DevKit V1`, `2020 V-Slot` frame, `4× 608ZZ` bearings (`5×` in HD), `2× DIN 705 A8` collars, `59` screws (`300 mm`), `15.0 mm` pitch chain with `Ø2.0 × 45.0 mm` stainless pins (`Ø3.0 × 45.0 mm` in HD; `~€44 ex. VAT / ~€55 incl. VAT` / `329.60 / 412.00 DKK` per 300 mm kit), `M601 Z=17.20 mm` weighted pucks.
- **Validation status (`Rev L1`):** 100 % parametric OpenCASCADE B-Rep (`0.000 mm³` interference), 42 ISO 128 A3 drawings, analytical strength report, 10-step standard IKEA assembly guide + standalone 12-step Heavy-Duty & Diverter manual ([`samleguide_heavy_duty.pdf`](05_assembly_guide/samleguide_heavy_duty.pdf)), and 16 print plates (`X ∈ [5, 215] × Y ∈ [5, 205] mm`) for Prusa / Bambu / Creality. First physical bench validation checklist: [`PROTOTYPE_TEST_PROTOCOL.md`](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).
