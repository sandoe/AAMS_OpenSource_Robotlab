# AAMS Modulært Kæde-Transportbånd — Open-Source (Rev K1)

> **300 / 450 / 600 mm Modulært Kæde-Transportbånd & Farvesorterings-Station**
> 100 % parametrisk OpenCASCADE 8.0 B-Rep design · `0,000 mm³` CAD-kollision · 31 ISO 128 A3-arbejdstegninger · Klar til Prusa, Bambu Lab & Creality
>
> **Status (`Rev K1`):** `CAD- & styrkeverificeret` · `Afventer 1. fysiske bordtest` — se [Prototype-testprotokol](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).

![AAMS Modular Conveyor Belt](05_assembly_guide/images/conveyor_assembled_hero.png)

## Quickstart — Følg rækkefølgen `01` → `06`

| Trin | Mappe | Indhold | Direkte adgang |
| :---: | :--- | :--- | :--- |
| **1** | `01_bom/` | Stykliste, EU-sourcingguide & dansk prisliste (300/450/600 mm) | [stykliste.md](01_bom/stykliste.md) · [bom_priser_dkk.csv](01_bom/bom_priser_dkk.csv) |
| **2** | `02_print_files/` | Klar-til-print `.3mf` til **Prusa**, **Bambu/Orca**, **Creality** + universelle `.stl` | [Printguide](02_print_files/README.md) · [prusa/](02_print_files/prusa/) · [bambu_orca/](02_print_files/bambu_orca/) · [creality_generic/](02_print_files/creality_generic/) |
| **3** | `03_cad_and_drawings/` | 24 stk. 3D `.step` + komplet 31-arks ISO 128 A3 tegningssæt | [Komplet 31-arks PDF](03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf) · [step/](03_cad_and_drawings/step/) |
| **4** | `04_calculations/` | Analytisk styrke- & dimensioneringsrapport (PLA+/PETG, aksler, lejer, ramme) | [styrkeberegning.pdf](04_calculations/styrkeberegning.pdf) |
| **5** | `05_assembly_guide/` | 10-trins IKEA-samleguide (m. 1:1 skrueskabelon) & prototype-testprotokol | [samleguide.pdf](05_assembly_guide/samleguide.pdf) · [PROTOTYPE_TEST_PROTOCOL.md](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md) |
| **6** | `06_firmware/` | ESP32-firmware, bring-up, sikkerhedskredsløb & Python serial master | [Firmware-guide](06_firmware/README.md) · [esp32/](06_firmware/esp32/) · [python/](06_firmware/python/) |

## Modulære længdevarianter (`300 / 450 / 600 mm`)

| Version | Vangelængde (m. sliske) | Akselafstand `C` | Midtermoduler (`01M`+`02M`) | Kædeled & stifter | `2020 V-Slot` | Skruer / møtr. / T-møtr. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ver. S (300 mm)** | `300,0` (`348,7 mm`) | `240,0 mm` | `0 sæt` | `44` (`660 mm`) | `2× 188 mm` | `58` / `19` / `20` |
| **Ver. M (450 mm)** | `450,0` (`498,7 mm`) | `390,0 mm` | `1 sæt` (+150 mm) | `64` (`960 mm`) | `2× 338 mm` | `66` / `23` / `24` |
| **Ver. L (600 mm)** | `600,0` (`648,7 mm`) | `540,0 mm` | `2 sæt` (+300 mm) | `84` (`1260 mm`) | `2× 488 mm` | `74` / `27` / `28` |

*(Ønskes **1,2 m** samlet længde anbefales **2× 600 mm moduler i serie** for uafhængig 2-zone styring og fuld mekanisk sikkerhedsmargin.)*

## Licens & Udviklerfiler
- **Open-Source Licens:** Se [LICENSE](LICENSE) (MIT for firmware/kode · CERN-OHL-S v2 / CC BY-SA 4.0 for hardware og tegninger).
- **For udviklere:** Parametrisk CAD-kildekode (`conveyor_params.yaml`, OpenCASCADE/build123d-generator, 2D-tegningsmotor og 5-Gate verifikationsscripts) ligger samlet i [`_generator/`](_generator/).

---

## English Summary (International Open-Source Quick Reference)
- **What it is:** Modular 3D-printable industrial-style tabletop chain conveyor (`300 / 450 / 600 mm`, expandable to `1.2 m` via `2× 600 mm` in series) with color (`TCS34725`) + inductive metal (`LJ12A3-4-Z/BX`) sorting and optical closed-loop encoder (`FC-03` + 20-slot wheel, `9.0 mm/pulse`).
- **Key specs:** `12–24 V DC SELV`, `NEMA 17` (`17HS4401`) + `TMC2209` (`16×` microstepping), `ESP32 DevKit V1` (`921600 baud` CRC-16 protocol, `200 Hz` loop, `W5500` SPI-LAN bay reserved for v1.1), `2020 V-Slot` frame, `4× 608ZZ` bearings, `15.0 mm` pitch 12T chain (`~€53 ex. VAT / ~€66 incl. VAT` BOM share per 300 mm kit).
- **Validation status (`Rev K1`):** 100 % parametric OpenCASCADE B-Rep (`0.000 mm³` interference), 31 ISO 128 A3 drawings, analytical strength report, 10-step IKEA assembly guide, and print plates for Prusa / Bambu / Creality. First physical bench validation checklist: [`PROTOTYPE_TEST_PROTOCOL.md`](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).
