# Firmware & Styring — AAMS Clavel Delta Pick & Place Robot (Rev H)

## Indhold
- **`esp32/aams_delta_esp32_firmware.ino`** — ESP32 Dual-Core FreeRTOS firmware (`921600 baud`, 16-byte CRC-16 protokol, 200 Hz eksakt Clavel Delta IK, `PCA9685` I²C `0x40` + LEDC-fallback, `W5500` VSPI reserveret, auto-armeret firmwarebaseret NC-stop og `DELTA_09` `0,00°` kalibreringstilstand).
- **`python/delta_serial_master.py`** — Python seriel master og indbygget Clavel IK-/CRC-16-test (`--test`).
- **`python/requirements.txt`** — Python-afhængigheder (`pyserial`).

---

## 1. Flash-opskrift (Arduino IDE / PlatformIO)

1. Installér **ESP32 Board Package** (Espressif Systems `v2.0.14+` eller `v3.x`).
2. Installér biblioteket **`Adafruit PWM Servo Driver Library`** (`v3.0.x`) via Library Manager (eneste eksterne bibliotek).
3. Vælg board: **`ESP32 Dev Module`** (`Upload Speed: 921600`), åbn [`esp32/aams_delta_esp32_firmware.ino`](esp32/aams_delta_esp32_firmware.ino) og upload via USB-C (**uden** 5–6 V servo-forsyning tilsluttet!).

---

## 2. ESP32 Pinout & Sikkerhedskredsløb (`< 24 V DC SELV`)

| Funktion | ESP32 GPIO | Tilslutning & beskyttelse |
| :--- | :---: | :--- |
| **PCA9685 PWM Driver (I²C)** | `21` (SDA) / `22` (SCL) | I²C adresse `0x40`, `3,3 V` logik + separat `5 V / 8–10 A` PSU direkte på servo-`V+` (aldrig via `LM2596S`) |
| **Servo LEDC-fallback** | `16 / 17 / 27 / 14` | Arm 1–3 (`DS3218`) + Griber (`SG90`), hvis `PCA9685` ikke detekteres |
| **SAFE_01 Firmwarebaseret NC-stop** | `26` | Auto-armeret NC-kontakt til `GND` — armeres så snart lukket kreds (`LOW`) detekteres; derefter udløser åben kreds / kabelbrud (`HIGH`) øjeblikkeligt `STATE_ESTOP` |
| **Kalibrerings- / Jog-knap** | `25` | Aktiv LAV til `GND` (`>= 2000 ms` tryk nulstiller `STATE_ESTOP`) |
| **Status-LED** | `2` | Onboard ESP32 status-LED |
| **W5500 SPI-LAN (3. sem.)** | `18/19/23/5/4` | Hardware VSPI (`SCLK / MISO / MOSI / CS / RST`) |

> **Sikkerhedsnote:** `SAFE_01` på `GPIO 26` er et **auto-armeret firmwarebaseret NC-stop til laboratorieundervisning (< 24 V DC SELV)** og er **ikke** et hardware fail-safe sikkerhedskredsløb eller certificeret maskinsikkerhedsrelæ efter ISO 13849-1.

---

## 3. Sikker Bring-Up & `0,00°` Kalibrering (`DELTA_09`)

1. **`LM2596S` kalibrering (UDEN ESP32/W5500!):** Indstil `OUT+/OUT-` til **`5,00 V ± 0,05 V DC`** med multimeter, og sluk strømmen.
2. **Testbænk-note om `GPIO 26` (firmwarebaseret NC-stop):** Indgangen er auto-armeret (`g_hw_estop_armed`): uden tilsluttet NC-kontakt er indgangen uarmeret, så bordtest uden kontakt ikke blokerer opstart. Så snart en lukket NC-kontakt til `GND` (`LOW`) detekteres ved opstart eller under drift, armeres overvågningen — og når den er armeret, udløser åben kreds eller kabelbrud (`HIGH`) øjeblikkeligt låst `STATE_ESTOP` (kræver lukket kreds + aktiv frigivelse via `CMD_HOME` (`0x04`), ASCII `'R'` eller `>= 2000 ms` tryk på `GPIO 25`).
3. **`DELTA_09` nulpunktskalibrering:** Send `CMD_SWITCH_CALIB` (`0x03`) **FØR** `25T` servohornene skrues på armene! Alle 3 servoer låses til `1500 µs` (`0,00°`). Sæt `DELTA_09`-jiggen i toppladen, læg alle 3 biceps vandret på stifterne (`R = 101,0 mm`), og spænd de 3 `M3`-centerbolte gennem `Ø2,6 mm` unbrakohullet.

---

## 4. PC-verifikation
```bash
cd 06_firmware
pip install -r python/requirements.txt
python3 python/delta_serial_master.py --test
```

## Demo-sekvens: IK-verificerede waypoints (SSOT `L_FOREARM = 225 mm`, `Z_TOP = 350 mm`)

Alle skuldervinkler ligger strengt i `[-5°, +82°]` (kontrolleret af `python/delta_serial_master.py --test`, FK-fejl `0,000 mm`).
`Z_PICK = 62 mm` (`Z_tcp = 24 mm`): fingerspidser ligger i `z = 15,2 mm`, 2,2 mm over skålkanten (`13 mm`). `Z_eff = 55 mm` er IK-gyldigt, men fingerspidserne (`z = 8,2 mm`) kolliderer med skålkanten og bruges derfor ikke.

| Waypoint | (X, Y, Z_eff) mm | θ1 / θ2 / θ3 [°] |
| :--- | :--- | :--- |
| Rød pick / tilflyvning | (−28, −8, 62) / (−28, −8, 120) | 72,3 / 61,6 / 57,0 · 38,1 / 26,2 / 21,2 |
| Grøn pick / tilflyvning | (6, −23, 62) / (6, −23, 120) | 61,4 / 70,3 / 57,8 · 26,2 / 36,0 / 22,3 |
| Blå pick / tilflyvning | (40, −8, 62) / (40, −8, 120) | 52,0 / 73,8 / 69,6 · 15,4 / 38,9 / 34,3 |
| Centrum-løft | (0, 0, 120) | 27,5 / 27,5 / 27,5 |
| Home / `DELTA_09` nulpunkt | (0, 0, 168,517) | 0,0 / 0,0 / 0,0 |
