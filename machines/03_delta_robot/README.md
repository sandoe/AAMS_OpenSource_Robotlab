# AAMS Clavel Delta Pick & Place Robot — Open-Source (Rev H)

> **3-Armet Parallel-Kinematisk Clavel Pick & Place Robot**
> 100 % parametrisk OpenCASCADE 8.0 B-Rep design · `0,000 mm³` CAD-kollision (190 par & 6 IK-positurer) · 18 ISO 128 A3-arbejdstegninger · Klar til Prusa, Bambu Lab & Creality
>
> **Status (`Rev H`):** `CAD- & styrkeverificeret` · `Afventer 1. fysiske bordtest` — se [Prototype-testprotokol](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).

![AAMS Delta Pick and Place Robot](05_assembly_guide/images/delta_assembled_hero.png)

## Quickstart — Følg rækkefølgen `01` → `06`

| Trin | Mappe | Indhold | Direkte adgang |
| :---: | :--- | :--- | :--- |
| **1** | `01_bom/` | Stykliste, EU-sourcingguide & dansk prisliste (`795,37 / 994,21 kr.`, kun danske leverandører) | [stykliste.md](01_bom/stykliste.md) · [bom_priser_dkk.csv](01_bom/bom_priser_dkk.csv) |
| **2** | `02_print_files/` | Klar-til-print `.3mf` til **Prusa**, **Bambu/Orca**, **Creality** + 15 `.stl` | [Printguide](02_print_files/README.md) · [prusa/](02_print_files/prusa/) · [bambu_orca/](02_print_files/bambu_orca/) · [creality_generic/](02_print_files/creality_generic/) |
| **3** | `03_cad_and_drawings/` | 11 unikke 3D `.step` + komplet 18-arks ISO 128 A3 tegningssæt | [Komplet 18-arks PDF](03_cad_and_drawings/2d_pdf/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf) · [step/](03_cad_and_drawings/step/) |
| **4** | `04_calculations/` | Analytisk styrke- & dimensioneringsrapport (biceps, stænger, indsatse, griber) | [styrkeberegning.pdf](04_calculations/styrkeberegning.pdf) |
| **5** | `05_assembly_guide/` | 8-trins IKEA-samleguide (m. 1:1 skrueskabelon) & prototype-testprotokol | [samleguide.pdf](05_assembly_guide/samleguide.pdf) · [PROTOTYPE_TEST_PROTOCOL.md](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md) |
| **6** | `06_firmware/` | ESP32 Dual-Core Clavel IK firmware, bring-up & Python serial master | [Firmware-guide](06_firmware/README.md) · [esp32/](06_firmware/esp32/) · [python/](06_firmware/python/) |

## Nøglespecifikationer (`Rev H`)

| Parameter | Værdi | Beskrivelse |
| :--- | :---: | :--- |
| **Geometri (Clavel)** | `R_BASE = 75 mm`, `R_EFF = 32 mm`, `L_BICEP = 90 mm`, `L_FOREARM = 225 mm` (193 mm printstang + 2×16 mm POS3) | `D_YOKE = 36 mm`, `Z_TOP = 350 mm` (`R_PILLAR = 125 mm` @ `60°/180°/300°`), `Z_TCP_OFF = 38 mm` |
| **Drivlinje & 1 kg-udgave** | `3× DS3218` (`20 kg·cm`, standard) + `3× 625ZZ` + separat `5 V / 8–10 A` PSU direkte på `PCA9685 V+` (ikke via `LM2596S`) | **Nominelt:** `100 g` @ `a = 6 m/s²` (SF ≥ 2,2; laveste `5,96` servo). **1,0 kg heavy-hook (`DELTA_12`):** `a ≤ 2 m/s²`, DS3218 SF `2,22` + `2020` alu-søjler. `MG996R` kun budget-note (SF `1,04` ved hook). `2020` alu = strukturel standard; printede søjler (Plade 6) kun demo `≤ 50 g`. `12× POS3` (`SA3T/K`, han-gevind) + `12× M3` kontramøtrikker + `12× M3×5×4` smelteindsatse |
| **Griber & Kabelføring** | `SG90/MG90S` T-not griber (nominelt `100 g`, SF `3,31`) + `4×` 22 AWG JR forlængere | `2× 50 cm + 1× 60 cm + 1× 70 cm` servo-forlængere + `5× 150 mm` strips fra `DELTA_01` (`Z=350`) ned i `+X`-rillen på Søjle 1 til `DELTA_10` |
| **Styring & Netværk** | `ESP32 DevKit V1` + `PCA9685` + `W5500` RJ45 + `LM2596S` | Lukket 4-zone styreboks (`DELTA_10/11`) bag søjlen ved 180° (`Rz 90°`, `X = −195 mm`; `< 24 V SELV`); `W5500` er SPI hardware-reserveret til 3. sem. Ethernet / Modbus TCP (ikke aktiv i v1.0 firmware) |
| **Komponentpris (BOM)** | **`419,20 kr.` ekskl. moms (`524,00 kr.` inkl. moms)** | `3× DS3218` + `5 V / 8–10 A` PSU + 856 g PETG; Studenter-budget m. printede demo-søjler: `785,87 / 982,34 kr.` (vejledende estimater) |

## Printplader og splitfuger

**10 plader pr. printermappe (30 3MF-filer), 100 % PETG:** 8 produktionsplader
(1A, 1B, 2A, 2B, 3, 4, 5, 7), testplade 0 og valgfri søjleplade 6.
Kalibreringsjiggen har egen plade 7. Alle filer indeholder MK4-slicerprofil.
1B måler **244,5182 × 151,5470 mm**, 2B **244,9772 × 151,5470 mm**.
Maksimalt X/Y-spænd på tværs af sættet er **244,9772 / 203,9000 mm**;
alle leverede plader ligger inden for MK4 **250 × 210 mm**.
1B/2B passer ikke på 220 × 220 mm i leveret orientering.
Se [printguiden](02_print_files/README.md) og
[splitfugens 2D-detalje](03_cad_and_drawings/2d_vector/DLT-SPLIT-01.pdf):
01A/01B og 02A/02B samles ved Y = −22 mm med låsetapper ved X = ±45 mm.

## Licens & Udviklerfiler
- **Open-Source Licens:** Se [LICENSE](LICENSE) (MIT for firmware/kode · CERN-OHL-S v2 / CC BY-SA 4.0 for hardware og tegninger).
- **For udviklere:** Parametrisk CAD-kildekode (`delta_params.yaml`, OpenCASCADE/build123d-generator, 2D-tegningsmotor og 5-Gate verifikationsscripts) ligger samlet i [`_generator/`](_generator/).

---

## English Summary (International Open-Source Quick Reference)
- **What it is:** 3D-printable 3-arm Clavel Delta Pick & Place robot (`R_BASE = 75 mm`, `L_BICEP = 90 mm`, `L_FOREARM = 225 mm` (193 mm printstang + 2×16 mm POS3), `128 mm` pass-through corridor for modular conveyor integration) with T-slot parallel gripper, `0.00°` kinematic calibration jig (`DELTA_09`), and enclosed 4-zone electronics box (`ESP32` + `PCA9685` + `W5500` Ethernet [SPI hardware-reserved for 3rd-sem. Modbus TCP, inactive in v1.0 firmware] + `LM2596S`).
- **Validation status (`Rev H`):** 100 % parametric OpenCASCADE B-Rep (`0.000 mm³` interference across 190 pairs and 6 IK poses), 18 ISO 128 A3 drawings, analytical strength report, 8-step IKEA assembly guide, and `.3mf` plates for Prusa / Bambu / Creality. First physical bench validation checklist: [`PROTOTYPE_TEST_PROTOCOL.md`](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).
