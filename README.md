# AAMS Open-Source Robotlab (CERN-OHL-S v2 / MIT)

Komplet, **100 % AAMS eget parametrisk OpenCASCADE 8.0 B-Rep design** til **Aarhus Maskinmesterskole (AAMS) — Automationsteknolog 3. semester (Industrielt Netværk)** med integreret **`< 24 V DC SELV`** og **Hardwired 2-Kreds Stopkategori 0 Nødstop**.

Alle tre maskiner følger én fælles open-source mappestruktur (`01_bom` → `06_firmware`) med fælles LaTeX-typografi (`_shared/latex/aams_engineering.sty`), færdige `.3mf`-printplader (Prusa MK4, Bambu X1C/P1S, Creality K1), ISO 128 A3-arbejdstegninger, styrkeberegninger og 300-DPI IKEA-samleguides.

---

## De 4 Maskiner (`machines/`)

| Maskine | Rev | 3D CAD | 2D A3 Tegninger | Samleguide | Styrkeberegning | Printplader |
| :--- | :---: | :---: | :--- | :--- | :--- | :---: |
| **1. [6-DOF Rinnegan Robotarm](machines/01_6dof_robot/)** | Rev I | 27 STEP/STL | [7 A3-ark PDF](machines/01_6dof_robot/03_cad_and_drawings/2d_pdf/AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf) | [samleguide.pdf](machines/01_6dof_robot/05_assembly_guide/samleguide.pdf) | [styrkeberegning.pdf](machines/01_6dof_robot/04_calculations/styrkeberegning.pdf) | 3×5 `.3mf` |
| **2. [Modulært Kæde-Transportbånd](machines/02_modular_conveyor/)** | Rev K1 | 24 STEP/STL | [31 A3-ark PDF](machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf) | [samleguide.pdf](machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf) | [styrkeberegning.pdf](machines/02_modular_conveyor/04_calculations/styrkeberegning.pdf) | 3×7 `.3mf` |
| **3. [3-Armet Clavel Delta Robot](machines/03_delta_robot/)** | Rev H | 11 STEP + 15 STL | [18 A3-ark PDF](machines/03_delta_robot/03_cad_and_drawings/2d_pdf/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf) | [samleguide.pdf](machines/03_delta_robot/05_assembly_guide/samleguide.pdf) | [styrkeberegning.pdf](machines/03_delta_robot/04_calculations/styrkeberegning.pdf) | 3×9 `.3mf` |
| **4. [CTS/BMS IoT Smart House](machines/04_iot_smart_house/)** | Rev A | 12 STEP/STL | [13 A3-ark PDF](machines/04_iot_smart_house/03_cad_and_drawings/2d_pdf/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf) | [samleguide.pdf](machines/04_iot_smart_house/05_assembly_guide/samleguide.pdf) | [styrkeberegning.pdf](machines/04_iot_smart_house/04_calculations/styrkeberegning.pdf) | 3×4 `.3mf` |

---

## Rodstruktur

- `machines/` — De 3 komplette open-source maskinpakker (`01_bom`..`06_firmware` + `_generator/`).
- `_shared/` — Fælles LaTeX-design (`aams_engineering.sty`, `build_pdf.sh`) og automatisk strukturvalidering (`check_structure.py`).
- `common_cots_hardware_stls/` — 53 COTS 3D-modeller (ESP32, PCA9685, LM2596S, servoer, NEMA 17, kuglelejer, 2020 V-Slot, skruer m.m.).
- `photoreal_cots_helper.py` & `generate_all_occt_cad.py` — Fælles OpenCASCADE/render hjælpeværktøjer.
- `verify_all_packages_consistency.py` — Automatisk krydsverifikation af BOM-priser, 62 unikke STEP/STL-parter, 56 A3-tegninger, `.3mf`-plader og PDF'er.

---

## Verifikation

```bash
python3 _shared/tools/check_structure.py && python3 verify_all_packages_consistency.py
```

---

## Sikkerhed & Lovgivning (`< 24 V DC SELV`)

- **LVD-fritagelse (`< 24 V DC SELV`):** Alle tre maskiner drives af **5 V / 12 V DC** fra ekstern CE-mærket SELV-strømforsyning og ligger **100 % under Lavspændingsdirektivets nedre grænse** (`50 V AC / 75 V DC`).
- **Hardwired 2-Kreds Stopkategori 0 Nødstop:** Kontakt 1 (NC) bryder motor-/servostrøm fysisk på **0 ms**, mens Kontakt 2 (NC) trækker ESP32 `PIN_ESTOP_NC` til **`STATE_ESTOP = 0x0F`** på **`< 5 ms`**.
