# AAMS Open-Source Robotlab (CERN-OHL-S v2 / MIT)

Komplet, **100 % AAMS eget parametrisk OpenCASCADE 8.0 B-Rep design** til **Aarhus Maskinmesterskole (AAMS) — Automationsteknolog 3. semester (Industrielt Netværk)** drevet på **`< 24 V DC SELV`** med firmwarebaseret NC-stop og software-sikkerhedsbeskyttelse.

- **Interaktiv 3D-konfigurator & stykliste:** https://aams-robotlab.web.app
- **Offentligt studenter-repository:** https://github.com/sandoe/AAMS_OpenSource_Robotlab

Alle syv maskiner følger én fælles open-source mappestruktur (`01_bom` → `06_firmware`) med fælles LaTeX-typografi (`_shared/latex/aams_engineering.sty`), færdige `.3mf`-printplader (Prusa MK4, Bambu X1C/P1S, Creality K1), **129 ISO 128 A3-arbejdstegninger** (`7 + 42 + 18 + 25 + 12 + 16 + 9`), **124 unikke STEP-parter (`128 STL`)**, styrkeberegninger og fotorealistiske IKEA-samleguides.

---

## De 7 Komplette Open-Source Maskinpakker (`machines/`)

| Maskine | Rev | 3D CAD | 2D A3 Tegninger | Printplader | BOM (ekskl. / inkl. moms) & Nøglekomponenter | Dokumentation |
| :--- | :---: | :---: | :--- | :---: | :--- | :--- |
| **1. [6-DOF Rinnegan Robotarm](machines/01_6dof_robot/)** | **Rev I** | 27 STEP/STL | [7 A3-ark PDF](machines/01_6dof_robot/03_cad_and_drawings/2d_pdf/AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf) | 3×5 `.3mf` | **`683,20 / 854,00 kr.`** (Model 2: `182,40 / 228,00 kr.`) | [samleguide.pdf](machines/01_6dof_robot/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/01_6dof_robot/04_calculations/styrkeberegning.pdf) |
| **2. [Modulært Kæde-Transportbånd](machines/02_modular_conveyor/)** | **Rev L1** | 25+9 STEP/STL | [42 A3-ark PDF](machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf) | 3×16 `.3mf` | **`329,60 / 412,00 kr.`** (genbrug: `136,00 / 170,00 kr.`) · `TMC2209` + `2× WAGO 221-415` + `BAT85` + lukket `17T:51T` HD 3:1 | [samleguide.pdf](machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf) · [samleguide_heavy_duty.pdf](machines/02_modular_conveyor/05_assembly_guide/samleguide_heavy_duty.pdf) · [styrkeberegning.pdf](machines/02_modular_conveyor/04_calculations/styrkeberegning.pdf) |
| **3. [3-Armet Clavel Delta Robot](machines/03_delta_robot/)** | **Rev H** | 11 STEP + 15 STL | [18 A3-ark PDF](machines/03_delta_robot/03_cad_and_drawings/2d_pdf/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf) | 3×10 `.3mf` | **`419,20 / 524,00 kr.`** (genbrug: `174,40 / 218,00 kr.`) · `12× POS3` + `225 mm` underarme + `4×` værktøjer | [samleguide.pdf](machines/03_delta_robot/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/03_delta_robot/04_calculations/styrkeberegning.pdf) |
| **4. [CTS/BMS IoT Smart House](machines/04_iot_smart_house/)** | **Rev C (6-rum)** | 24 STEP/STL | [25 A3-ark PDF](machines/04_iot_smart_house/03_cad_and_drawings/2d_pdf/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf) | 3×18 `.3mf` | **`396,00 / 495,00 kr.`** klassesæt (enkeltstk.: `672,00 / 840,00 kr.`) · `3× WAGO 221-415` | [samleguide.pdf](machines/04_iot_smart_house/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/04_iot_smart_house/04_calculations/styrkeberegning.pdf) |
| **5. [4-Akset SCARA Robot (RRPR)](machines/05_scara_robot/)** | **Rev A** | 15 STEP/STL | [12 A3-ark PDF](machines/05_scara_robot/03_cad_and_drawings/2d_pdf/AAMS_SCARA_Robot_Tegningssaet_Komplet.pdf) | 3×5 `.3mf` | **`472,00 / 590,00 kr.`** klassesæt + **Heavy Duty `MGN12H` (2 kg)** | [samleguide.pdf](machines/05_scara_robot/05_assembly_guide/samleguide.pdf) |
| **6. [18-DOF Gående Hexapod](machines/06_hexapod_robot/)** | **Rev A** | 14 STEP/STL | [16 A3-ark PDF](machines/06_hexapod_robot/03_cad_and_drawings/2d_pdf/AAMS_Hexapod_18DOF_Tegningssaet_Komplet.pdf) | 3×17 `.3mf` | **`636,00 / 795,00 kr.`** Kompakt (`18× MG90S`) · **`1.192 / 1.490 kr.`** Stor Heavy (`18× MG996R`) | [samleguide.pdf](machines/06_hexapod_robot/05_assembly_guide/samleguide.pdf) |
| **7. [6-DOF Stewart Platform (Hexapod)](machines/07_stewart_hexapod/)** | **Rev A** | 8 STEP/STL | [9 A3-ark PDF](machines/07_stewart_hexapod/03_cad_and_drawings/2d_pdf/AAMS_Stewart_Hexapod_6DOF_Tegningssaet_Komplet.pdf) | 3×5 `.3mf` | **`652,00 / 815,00 kr.`** `6-RUS` Servo · **`1.092 / 1.365 kr.`** `6-UPS` Lineær PI-type + `MPU6050` bølgekomp. | [samleguide.pdf](machines/07_stewart_hexapod/05_assembly_guide/samleguide.pdf) |

**Samlede nøgletal:** **124 unikke STEP-parter** (**128 STL**) · **129 A3-ark** (`7 + 42 + 18 + 25 + 12 + 16 + 9`) · **3×76 `.3mf`-printplader** pr. slicer-familie.

---

## Rodstruktur

- `machines/` — De **7 komplette open-source maskinpakker** (`01_bom`..`06_firmware` + `_generator/`).
- `_shared/` — Fælles LaTeX-design (`aams_engineering.sty`, `build_pdf.sh`) og automatisk strukturvalidering (`check_structure.py`).
- `common_cots_hardware_stls/` — 53 COTS 3D-modeller (ESP32, PCA9685, LM2596S, servoer, NEMA 17, kuglelejer, 2020 V-Slot, skruer m.m.).
- `photoreal_cots_helper.py` & `generate_all_occt_cad.py` — Fælles OpenCASCADE/render hjælpeværktøjer.
- `verify_all_packages_consistency.py` — Automatisk krydsverifikation af BOM-priser, **87 unikke STEP-parter (`91 STL` inkl. 4 MK4 split)**, **92 A3-ark**, `.3mf`-plader, PDF'er og dokumentations-regressionstests på tværs af alle 4 maskiner.

---

## Verifikation

```bash
python3 _shared/tools/check_structure.py && python3 verify_all_packages_consistency.py
```

---

## Sikkerhed & Lovgivning (`< 24 V DC SELV`)

- **LVD-fritagelse (`< 24 V DC SELV`):** Alle fire maskiner drives af **5 V / 12 V DC** fra ekstern CE-mærket SELV-strømforsyning og ligger **100 % under Lavspændingsdirektivets nedre grænse** (`50 V AC / 75 V DC`).
- **Firmwarebaseret NC-stop (6-DOF, Conveyor, Delta):** Maskinerne anvender en **firmwarebaseret NC-stopindgang** på ESP32 (`PIN_ESTOP_NC`, som deaktiverer motor-/servostyring i software og sætter fejltilstand). Løsningen er **ikke** et ISO 13849-1 hardware fail-safe sikkerhedskredsløb; ved klassedrift anbefales **3 A sikring** på 12 V DC-forsyningen samt en **fysisk hovedafbryder** i forsyningsledningen.
- **Software-termisk og vandlækage-nedlukning (IoT Smart House):** Smart House overvåger temperatur (DHT22), effektforbrug (INA219) og vandlækage (ADC1) i ESP32-firmwaren og afbryder automatisk varmelegeme (MOSFET PWM = 0 %) og udløser lokal alarm ved overskridelse af grænseværdier.
