# AAMS 6-Rums CTS/BMS IoT Smart House — Open-Source (Rev D)

> **Modulær 2-Etagers 6-Rums CTS/BMS & IoT Testbænk (`340 × 180 × 228 mm`, boltet ved `X = 0`)**
> 100 % parametrisk OpenCASCADE 8.0 B-Rep design (**24 unikke STEP/STL-dele, alle `≤ 185 × 185 mm`**, `0,0 mm³` kollision) · `12 V DC SELV` sikkerhedsspænding · PID-klimastyring m. anti-windup · **6 uafhængige WS2812B-lyszoner** · MQTT + Home Assistant + Modbus TCP (`Port 502`) · Klar til Prusa, Bambu Lab & Creality
>
> **Status (`Rev D`):** `CAD-, kollisions- (0,0 mm³) & beregningsverificeret` · Klar til 3D-print og laboratorie-bordtest på AAMS Automationsteknolog 3. semester.

![AAMS 6-Rums CTS/BMS IoT Smart House](05_assembly_guide/images/house_photoreal_hero.png)

## Quickstart — Følg rækkefølgen `01` → `06`

| Trin | Mappe | Indhold | Direkte adgang |
| :---: | :--- | :--- | :--- |
| **1** | `01_bom/` | Stykliste, dansk sourcingguide (bitbyg, 3deksperten, RS, Let-Elektronik) & dansk prisliste (`570,40 / 713,00 kr.` klassesæt) | [stykliste.md](01_bom/stykliste.md) · [bom_priser_dkk.csv](01_bom/bom_priser_dkk.csv) |
| **2** | `02_print_files/` | Klar-til-print `.3mf` til **Prusa**, **Bambu/Orca**, **Creality** (`Plate 00–17`, alle `≤ 206×192 mm`) + 24 `.stl` | [Printguide](02_print_files/README.md) · [prusa/](02_print_files/prusa/) · [bambu_orca/](02_print_files/bambu_orca/) · [creality_generic/](02_print_files/creality_generic/) |
| **3** | `03_cad_and_drawings/` | 24 unikke 3D `.step` + komplet 25-siders ISO 128 A3 tegningssæt | [Komplet PDF](03_cad_and_drawings/2d_pdf/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf) · [step/](03_cad_and_drawings/step/) |
| **4** | `04_calculations/` | Termisk, elektrisk & reguleringsteknisk dimensioneringsrapport (5 sider A4) | [styrkeberegning.pdf](04_calculations/styrkeberegning.pdf) |
| **5** | `05_assembly_guide/` | 10-siders trin-for-trin IKEA-samleguide (m. komponent-nærbilleder) & bordtest-protokol | [samleguide.pdf](05_assembly_guide/samleguide.pdf) · [PROTOTYPE_TEST_PROTOCOL.md](05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md) |
| **6** | `06_firmware/` | ESP32 firmware (PID + 6 rum-zoner + 3× SG90 + MQTT + HA + Modbus TCP 502) & Node-RED | [Firmware-guide](06_firmware/README.md) · [esp32/](06_firmware/esp32/) · [nodered/](06_firmware/nodered/) |

## Nøglespecifikationer (`Rev D` — `AAMS-IOT-340`)

| Parameter | Værdi | Beskrivelse |
| :--- | :---: | :--- |
| **Ydre dimensioner** | `340 × 180 × 228 mm` | 2-delt modulhus (`2× 170 mm` boltet ved `X=0`): 4 stuerum (**Stue, Køkken, Toilet, Gang**) + 2 værelser (**Værelse 1 & 2**) + 4 kabelskakter (`16×16 mm`) |
| **Forsyning & Sikkerhed** | `12 V DC SELV (2 A, 24 W)` + `5,00 V` Buck | Normal-peak `1,41 A` (`16,95 W`, 29 % margin; worst-case 3× servo-stall `2,00 A` = `24 W`, ≈ 0 % margin) + 2 separate 5 V bucks; **software-sikkerhedsstop / termisk & lækage-nedlukning** ved `> 55 °C` eller vandlækage i Toilet *(uafhængig 60 °C termosikring er påkrævet før uovervåget drift)* |
| **HVAC & Termisk Zone** | `27 Ω / 10 W` (`5,33 W`) + `4010` PWM-blæser + `SG90` spjæld | Stue-volumen `1,25 L`, termisk tidskonstant `τ ≈ 98,8 s` |
| **Sensorik (I2C + IO)** | `DHT22` (`GPIO 4`), `BH1750`, `INA219`, `AM312` PIR, Reed, Endstop, Vandlækage | Vandlækage i Toilet (`GPIO 34`, Wi-Fi-sikker `ADC1`); `VSPI (5/18/19/23)` 100 % fri til `W5500` LAN |
| **Aktuatorer & Lys (6 rum)** | `20× WS2812B` (6 zoner) + `3× SG90` (Dør, Vindue, Spjæld) + Piezo-buzzer | Uafhængig lysstyring i alle 6 rum via `GPIO 16` (`330 Ω` + `470 µF`, 60 % strøm-cap) |
| **Protokoller** | **MQTT (`aams/house/#`)** + **Home Assistant** + **Modbus TCP (`502`)** | Direkte kobling til Node-RED, Home Assistant, TIA Portal / CODESYS PLC |
| **Komponentpris (BOM)** | **`570,40 kr.` ekskl. moms (`713,00 kr.` inkl. moms)** *(klassesæt 10+)* | Enkelt-enhed (1 stk.): `872,80 kr.` ekskl. moms (`1.091,00 kr.` inkl. moms) |

## Licens & Udviklerfiler
- **Open-Source Licens:** Se [LICENSE](LICENSE) (MIT for firmware/software · CERN-OHL-S v2 for hardware, CAD og tegninger).
- **For udviklere:** Single Source of Truth (`house_params.yaml`) og parametrisk OpenCASCADE/build123d-generator ligger samlet i [`_generator/`](_generator/).

---

## English Summary (International Open-Source Quick Reference)
- **What it is:** Modular 2-story, 6-room 3D-printable CTS/BMS & IoT Smart House benchtop trainer (`340 × 180 × 228 mm`, `12 V DC SELV`, `AAMS-IOT-340`) designed for Automation Engineering education at Aarhus Maskinmesterskole (AAMS). Features Living Room, Kitchen, Bathroom, Hallway, and 2 Upper Bedrooms, PID-controlled `5.33 W` ceramic heating with anti-windup, `4010` PWM exhaust fan, 3× `SG90` servos (door, top-hung window, roof damper), 6-zone `WS2812B` lighting (`20` LEDs), `DHT22`/`BH1750`/`INA219`/`AM312`/`Reed`/water-leak sensing, and dual **MQTT / Home Assistant + Modbus TCP (Port 502)** integration.
- **Safety & Manufacturing (`Rev D`):** 24 clash-free (`0.0 mm³`) parametric OpenCASCADE 8.0 B-Rep parts (all `≤ 185 × 185 mm`) packed onto 18 ready-to-print `.3mf` plates (`≤ 206 × 192 mm`), with software safety shutdown (thermal & leak cut-off in firmware on `> 55 °C` over-temperature or water leak; an independent 60 °C thermal fuse is required for unattended operation).
