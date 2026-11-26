# AAMS 6-DOF Rinnegan Robotarm & 4-DOF Mimic Master — Open-Source (Rev I)

> **6-DOF Kompakt Industri-Robotarm m. Rinnegan Stålkugle-Lejekranse, Quarter-Turn Quick-Change Griber & 4-DOF Potentiometer Master-Robot**
> 100 % parametrisk OpenCASCADE 8.0 B-Rep design · `0,000 mm³` CAD-kollision (241 par) · 7 ISO 128 A3-arbejdstegninger · Klar til Prusa, Bambu Lab & Creality
>
> **Status (`Rev I`):** `CAD- & styrkeverificeret` · `Afventer 1. fysiske bordtest` — se [Prototype-testprotokol](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).

![AAMS 6-DOF Rinnegan Robot Arm](05_assembly_guide/images/authentic_robot_assembled_hero.png)

## Quickstart — Følg rækkefølgen `01` → `06`

| Trin | Mappe | Indhold | Direkte adgang |
| :---: | :--- | :--- | :--- |
| **1** | `01_bom/` | Stykliste, EU-sourcingguide & dansk prisliste (`683,20 / 854,00 kr.`) | [stykliste.md](01_bom/stykliste.md) · [bom_priser_dkk.csv](01_bom/bom_priser_dkk.csv) |
| **2** | `02_print_files/` | Klar-til-print `.3mf` til **Prusa**, **Bambu/Orca**, **Creality** + 27 `.stl` | [Printguide](02_print_files/README.md) · [prusa/](02_print_files/prusa/) · [bambu_orca/](02_print_files/bambu_orca/) · [creality_generic/](02_print_files/creality_generic/) |
| **3** | `03_cad_and_drawings/` | 27 unikke 3D `.step` + komplet 7-arks ISO 128 A3 tegningssæt | [Komplet 7-arks PDF](03_cad_and_drawings/2d_pdf/AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf) · [step/](03_cad_and_drawings/step/) |
| **4** | `04_calculations/` | Analytisk styrke- & dimensioneringsrapport (skulder, Rinnegan-lejer, bajonet, griber) | [styrkeberegning.pdf](04_calculations/styrkeberegning.pdf) |
| **5** | `05_assembly_guide/` | 10-trins IKEA-samleguide (m. 1:1 skrueskabelon) & prototype-testprotokol | [samleguide.pdf](05_assembly_guide/samleguide.pdf) · [PROTOTYPE_TEST_PROTOCOL.md](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md) |
| **6** | `06_firmware/` | ESP32 200 Hz realtidsfirmware, Node-RED flow & Python serial master | [Firmware-guide](06_firmware/README.md) · [esp32/](06_firmware/esp32/) · [python/](06_firmware/python/) · [nodered/](06_firmware/nodered/) |

## Nøglespecifikationer (`Rev I`)

| Parameter | Værdi | Beskrivelse |
| :--- | :---: | :--- |
| **Frihedsgrader & Aktuatorer** | **6-DOF + Parallel-griber (`7 servoer`)** | `J1/J3 MG996R`, `J2 DS3218 (20 kg·cm)`, `J4–J6 + G1 MG90S/SG90` |
| **Kinematik (rækkevidde)** | `L_base = 76 mm`, `L1 = 90 mm`, `L2 = (-52, +35,5) mm`, `L3 = 53,3 mm`, `L_tool = 74 mm` | Hult `Ø8/Ø6 mm` kabelrør gennem håndled; `J6` Quarter-Turn bajonet |
| **Lejring (Rinnegan Dual-Mode)** | `2× 6704ZZ` + `2× 625ZZ` + perimetrale `Ø2,8/3,0 mm` kromstålkugler | 1:1 direkte 180°-drift (basis) / valgfri `50:1` & `30:1` Strain-Wave |
| **Styring & Mimic Master** | `ESP32 DevKitC` + `PCA9685` + `4× WH148 B10K` Master-Robot | `921600 baud` 20-byte CRC-16, `200 Hz`, bumpless transfer & `GPIO 26` NC-nødstop |
| **Komponentpris (BOM)** | **`683,20 kr.` ekskl. moms (`854,00 kr.` inkl. moms)** | Studenter-Budget (Model 2): `182,40 kr.` ekskl. / `228,00 kr.` inkl. moms |

## Licens & Udviklerfiler
- **Open-Source Licens:** Se [LICENSE](LICENSE) (MIT for firmware/kode · CERN-OHL-S v2 / CC BY-SA 4.0 for hardware og tegninger).
- **For udviklere:** Parametrisk CAD-kildekode (`robot_params.yaml`, OpenCASCADE/build123d-generator og 5-Gate verifikation) ligger i [`_generator/`](_generator/).

---

## English Summary (International Open-Source Quick Reference)
- **What it is:** 100 % 3D-printable 6-DOF compact industrial robot arm (`27` unique OpenCASCADE B-Rep STEP/STL parts) with Rinnegan perimeter steel-ball bearing races (`6704ZZ` + `625ZZ`), Quarter-Turn quick-change bayonet tool flange (`J6`), Scotch-Yoke parallel gripper (`G1–G4`), and physical 4-DOF potentiometer Mimic Master arm (`POT_B–POT_G`).
- **Validation status (`Rev I`):** `0.000 mm³` interference across `241` pairs, 7 ISO 128 A3 drawings, analytical strength report, 10-step IKEA assembly guide, and `.3mf` print plates for Prusa / Bambu / Creality. First bench validation checklist: [`PROTOTYPE_TEST_PROTOCOL.md`](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).
