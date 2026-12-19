# Firmware & Styring — AAMS 6-DOF Rinnegan Robotarm & Mimic Master (Rev I)

## Indhold
- **`esp32/aams_6dof_esp32_firmware.ino`** — ESP32 Dual-Core FreeRTOS firmware (`921600 baud`, 20-byte CRC-16 protokol, 200 Hz sløjfe, 16-bit LEDC PWM + `PCA9685` fallback, 4-DOF Mimic $\leftrightarrow$ Serial RT bumpless transfer, 50 ms deadman-watchdog og firmwarebaseret NC-stop (ikke ISO 13849-1 hardware fail-safe)).
- **`python/deterministic_serial_master.py`** — Python seriel master med kinematik-, sikkerheds- og protokoltest (`--test`).
- **`python/requirements.txt`** — Python-afhængigheder (`pyserial`).
- **`nodered/aams_robot_nodered_flow.json`** — Node-RED dashboard og seriel bridge.

---

## 1. Flash-opskrift (Arduino IDE / PlatformIO)
1. Installér **ESP32 Board Package** (`v2.0.14+` / `v3.x`) og biblioteket **`Adafruit PWM Servo Driver Library`** (`v3.0.x`).
2. Vælg **`ESP32 Dev Module`** (`Upload Speed: 921600`), åbn [`esp32/aams_6dof_esp32_firmware.ino`](esp32/aams_6dof_esp32_firmware.ino) og upload via USB-C (**uden** 5–6 V servo-PSU tilsluttet!).

## 2. ESP32 Pinout & Sikkerhed (`< 24 V DC SELV`)

| Funktion | ESP32 GPIO | PCA9685 CH | Bemærkning |
| :--- | :---: | :---: | :--- |
| **PCA9685 I²C (SDA / SCL)** | `21 / 22` | `0x40` | `400 kHz` Fast-Mode I²C (`3,3 V` logik + separat `5–6 V / 6–8 A` servo-`V+`) |
| **J1–J3 (Base / Skulder / Albue)** | `16 / 17 / 18` | `CH 0 / 1 / 2` | `MG996R` / `DS3218` / `MG996R` (16-bit LEDC + PCA9685) |
| **J4–J6 (Roll / Pitch / Tool-Roll)** | `19 / 27 / 14` | `CH 3 / 4 / 5` | `3× MG90S / SG90` i Size-S Rinnegan håndled |
| **G1 (Scotch-Yoke Griber)** | `23` | `CH 6` | `MG90S / SG90` (`65,2°` åben $\rightarrow$ `39,0°` lukket) |
| **Mimic Potentiometre (J1–J4)** | `32 / 33 / 34 / 35` | — | `4× WH148 B10K` til `3,3 V` (`ADC1`) |
| **Mimic Griber-knap** | `25` | — | `12×12 mm` taktil knap til `GND` (`INPUT_PULLUP`) |
| **SAFE_01 Nødstop (NC)** | `26` | — | Firmwarebaseret NC-stop til `GND` — åben kreds $\Rightarrow$ `STATE_ESTOP` (ikke ISO 13849-1 hardware fail-safe) |
| **Status-LED** | `2` | — | Indbygget / ekstern blå status-LED (aktiv ved drift) |

> **Sikkerhedsnote:** Tilslut **`6,0 V / 8 A` servo-PSU direkte til `PCA9685 V+`** (med `1000 µF` bufferkondensator og fælles `GND`) — send **aldrig** servo-strømmen gennem en 3 A `LM2596S`. Forsyn `ESP32-DevKitC` separat via **`5,0 V` USB-C** (eller separat `5,00 V ± 0,05 V` logikforsyning ved `> 7 V` indgang). Standardfirmwaren begrænser alle led til **`120 °/s`** for at matche `LC4`-styrkeberegningen. `SAFE_01` (`GPIO 26`) er et **firmwarebaseret NC-stop** til laboratorieundervisning (`< 24 V DC SELV`), **ikke** en certificeret ISO 13849-1 hardware fail-safe kreds (`6,0 V` servo-`V+` forbliver forsynet).

## 3. PC-verifikation
```bash
pip install -r python/requirements.txt
python3 python/deterministic_serial_master.py --test
```
