# AAMS Open-Source Robotlab (CERN-OHL-S v2 / MIT)

Komplet, **100 % AAMS eget parametrisk OpenCASCADE 8.0 B-Rep design** til **Aarhus Maskinmesterskole (AAMS) — Automationsteknolog 3. semester (Industrielt Netværk)** drevet på **`< 24 V DC SELV`** med firmwarebaseret NC-stop og software-sikkerhedsbeskyttelse.

- **Offentligt studenter-repository:** https://github.com/sandoe/AAMS_OpenSource_Robotlab

Alle fire maskiner følger én fælles open-source mappestruktur (`01_bom` → `06_firmware`) med fælles LaTeX-typografi (`_shared/latex/aams_engineering.sty`), færdige `.3mf`-printplader (Prusa MK4, Bambu X1C/P1S, Creality K1), **81 ISO 128 A3-arbejdstegninger** (`7 + 31 + 18 + 25`), **86 unikke STEP-parter (`90 STL` inkl. 4 MK4 split)**, styrkeberegninger og 300-DPI IKEA-samleguides.

---

## De 4 Komplette Open-Source Maskinpakker (`machines/`)

| Maskine | Rev | 3D CAD | 2D A3 Tegninger | Printplader | BOM (ekskl. / inkl. moms) & Nøglekomponenter | Dokumentation |
| :--- | :---: | :---: | :--- | :---: | :--- | :--- |
| **1. [6-DOF Rinnegan Robotarm](machines/01_6dof_robot/)** | **Rev I** | 27 STEP/STL | [7 A3-ark PDF](machines/01_6dof_robot/03_cad_and_drawings/2d_pdf/AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf) | 3×5 `.3mf` | **`683,20 / 854,00 kr.`** (Model 2: `182,40 / 228,00 kr.`) | [samleguide.pdf](machines/01_6dof_robot/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/01_6dof_robot/04_calculations/styrkeberegning.pdf) |
| **2. [Modulært Kæde-Transportbånd](machines/02_modular_conveyor/)** | **Rev K1** | 24 STEP/STL | [31 A3-ark PDF](machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf) | 3×7 `.3mf` | **`392,00 / 490,00 kr.`** (genbrug: `158,00 / 197,50 kr.`) · `2× WAGO 221-415` + Schottky `BAT85` | [samleguide.pdf](machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/02_modular_conveyor/04_calculations/styrkeberegning.pdf) |
| **3. [3-Armet Clavel Delta Robot](machines/03_delta_robot/)** | **Rev H** | 11 STEP + 15 STL | [18 A3-ark PDF](machines/03_delta_robot/03_cad_and_drawings/2d_pdf/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf) | 3×9 `.3mf` | **`419,20 / 524,00 kr.`** (genbrug: `174,40 / 218,00 kr.`) · `12× POS3` (han-gevind) + `1 kg DS3218`-udgave + `4× JR` servo-forlængere | [samleguide.pdf](machines/03_delta_robot/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/03_delta_robot/04_calculations/styrkeberegning.pdf) |
| **4. [CTS/BMS IoT Smart House](machines/04_iot_smart_house/)** | **Rev C (6-rum)** | 24 STEP/STL | [25 A3-ark PDF](machines/04_iot_smart_house/03_cad_and_drawings/2d_pdf/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf) | 3×17 `.3mf` | **`396,00 / 495,00 kr.`** klassesæt (enkeltstk.: `672,00 / 840,00 kr.`) · `3× WAGO 221-415` | [samleguide.pdf](machines/04_iot_smart_house/05_assembly_guide/samleguide.pdf) · [styrkeberegning.pdf](machines/04_iot_smart_house/04_calculations/styrkeberegning.pdf) |

**Samlede nøgletal:** **86 unikke STEP-parter** (**90 STL** inkl. 4 MK4 split) · **81 A3-ark** (`7 + 31 + 18 + 25`) · **3×38 `.3mf`-printplader** (`5 + 7 + 9 + 17` pr. slicer-familie).

---

## Rodstruktur

- `machines/` — De **4 komplette open-source maskinpakker** (`01_bom`..`06_firmware` + `_generator/`).
- `_shared/` — Fælles LaTeX-design (`aams_engineering.sty`, `build_pdf.sh`) og automatisk strukturvalidering (`check_structure.py`).
- `common_cots_hardware_stls/` — 53 COTS 3D-modeller (ESP32, PCA9685, LM2596S, servoer, NEMA 17, kuglelejer, 2020 V-Slot, skruer m.m.).
- `photoreal_cots_helper.py` & `generate_all_occt_cad.py` — Fælles OpenCASCADE/render hjælpeværktøjer.
- `verify_all_packages_consistency.py` — Automatisk krydsverifikation af BOM-priser, **86 unikke STEP-parter (`90 STL` inkl. 4 MK4 split)**, **81 A3-ark**, `.3mf`-plader, PDF'er og dokumentations-regressionstests på tværs af alle 4 maskiner.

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
