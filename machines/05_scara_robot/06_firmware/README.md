# Firmware & Styring — AAMS Pakke 5: 4-Akset SCARA Robot (`RRPR`, Rev A)

> **Kør ikke Rev A mekanikken med motorstrøm.** Se [designgennemgangen](../05_assembly_guide/REV_A_PRINT_HOLD.md).
> Følgende hardwareeksempler er til en fremtidig, mekanisk godkendt opsætning.
> En lukket fysisk NC-stopkreds og vellykket HOME kræves før normal bevægelse.
> Kør værtsregressionen med `python3 tests/test_homing_host.py`; den bruger simuleret I/O.


## Indhold
- **`esp32/aams_scara_esp32_firmware.ino`** — ESP32 produktionsfirmware med eksakt analytisk 2-leddet SCARA Invers Kinematik (`solveScaraIK`), TMC2209 UART StealthChop2 + StallGuard4 sensorløs Z-homing, PCA9685 5.-ordens S-kurve servointerpolation, W5500 Modbus TCP Server (`40001..40010`), USB Serial CLI (`115200 baud`) og indbygget WiFi **Web-UI Teach & Play** (med NVS waypoint-lagring).
- **`python/scara_serial_master.py`** — Python-bibliotek (`ScaraClient`) og CLI til både USB Serial og Modbus TCP, inkl. 3-puck Pick & Place demo, Conveyor Rev K2 handover-hjælper og offline IK/FK-test (`--test`).
- **`python/requirements.txt`** — Python-afhængigheder (`pyserial`, `pymodbus`).

---

## 1. ESP32 Pinout & Elektrisk Tilslutning (`< 24 V DC SELV`)

| Funktion | ESP32 GPIO | Tilslutning & noter |
| :--- | :---: | :--- |
| **TMC2209 Z-Stepper `STEP / DIR / EN`** | `25 / 26 / 27` | `EN` er aktiv LAV. `T8x8` trapezspindel @ `16×` = **`400 microsteps/mm`** |
| **TMC2209 UART2 (`RX / TX`)** | `16 / 17` | Enkelttråds PDN_UART (1 kΩ modstand på TX) — StealthChop2 & `SGTHRS` |
| **TMC2209 StallGuard4 `DIAG`** | `14` | HØJ ved mekanisk stall (sensorløs Z-homing mod øvre topstop) |
| **PCA9685 I²C (`SDA / SCL`)** | `21 / 22` | I²C adresse `0x40`, `50 Hz` — separat `5,0 V / 3 A` Buck (`LM2596S`) til `V+` |
| **PCA9685 Kanaler `ch0..ch4`** | `PCA ch0–ch4` | `ch0`: J1 Skulder (`MG996R`), `ch1`: J2 Albue (`MG996R`), `ch2`: J4 Håndled (`SG90`), `ch3`: Griber (`SG90`), `ch4`: Sugekop/Elektromagnet MOSFET |
| **W5500 SPI Ethernet (VSPI)** | `18 / 19 / 23 / 5 / 4` | `SCK / MISO / MOSI / CS (GPIO5) / RST (GPIO4)` — statisk IP `192.168.10.55:502` |
| **Auto-armeret NC-stop (valgfri)** | `32` | NC-kontakt til `GND` (kun laboratorieundervisning `< 24 V DC SELV`, ikke ISO 13849-1) |
| **Status-LED** | `2` | Onboard ESP32 heartbeat (hurtig blink = E-STOP, medium = bevægelse, langsom = klar) |

---

## 2. Modbus TCP Registerkort (W5500, Port `502`, FC03 / FC06 / FC16)

| Modbus Reg. | Offset | Navn | Adgang | Type / Beskrivelse |
| :---: | :---: | :--- | :---: | :--- |
| `40001` | `0` | `CMD_MODE` | R/W | `0`=IDLE, `1`=MOVE, `2`=HOME_Z, `3`=DEMO_3PUCK, `4`=ESTOP, `5`=RESET, `6`=PLAY_WAYPOINTS (auto-clear) |
| `40002` | `1` | `TARGET_X_MM` | R/W | `int16` — Mål-X i mm (base-koordinatsystem) |
| `40003` | `2` | `TARGET_Y_MM` | R/W | `int16` — Mål-Y i mm |
| `40004` | `3` | `TARGET_Z_MM` | R/W | `int16` — Mål-Z i mm (`15..175 mm`) |
| `40005` | `4` | `TARGET_PHI_DEG` | R/W | `int16` — Ønsket global TCP-orientering $\phi$ (`-180..+180°`) |
| `40006` | `5` | `TOOL_CMD` | R/W | `uint16` — Bit `0..7`: Griber `0..100 %`, Bit `8` (`0x0100`): Sugekop/Magnet MOSFET ON/OFF |
| `40007` | `6` | `ELBOW_CFG` | R/W | `uint16` — `0` = Albue-venstre ($\theta_2 \ge 0$), `1` = Albue-højre ($\theta_2 \le 0$) |
| `40008` | `7` | `STATUS_FLAGS` | R | `uint16` bitmaske (se tabel nedenfor) |
| `40009` | `8` | `ACTUAL_X_MM` | R | `int16` — Aktuel TCP X i mm (via FK) |
| `40010` | `9` | `ACTUAL_Z_MM` | R | `int16` — Aktuel TCP Z i mm |

### `STATUS_FLAGS` (`40008`) Bitmaske
- **Bit 0 (`0x0001`):** `HOMED` — Z-aksen er nulstillet via StallGuard4
- **Bit 1 (`0x0002`):** `MOVING` — S-kurve interpolation eller Z-stepper kører
- **Bit 2 (`0x0004`):** `IN_POSITION` — Mål nået uden IK-fejl
- **Bit 3 (`0x0008`):** `IK_ERROR` — Mål uden for arbejdsområde eller ledgrænser
- **Bit 4 (`0x0010`):** `STALL_DETECTED` — StallGuard4 trigget på TMC2209
- **Bit 5 (`0x0020`):** `ESTOP_ACTIVE` — Nødstop aktivt (udgange deaktiveret)
- **Bit 6 (`0x0040`):** `TOOL_ACTIVE` — Griber `> 50 %` eller MOSFET `ON`
- **Bit 7 (`0x0080`):** `DEMO_RUNNING` — 3-puck demo eller Teach & Play sekvens kører

---

## 3. Analytisk SCARA Invers Kinematik (`RRPR`)

Geometri fra `scara_params.yaml`:
- Overarm $L_1 = 150{,}0\text{ mm}$, underarm $L_2 = 130{,}0\text{ mm}$, J1-offset $x_0 = 62{,}0\text{ mm}$
- Rækkevidde fra J1: $R_{\min} = 45{,}0\text{ mm}$, $R_{\max} = 280{,}0\text{ mm}$
- Z-arbejdsområde: $Z_{\text{TCP}} \in [15{,}0,\; 175{,}0]\text{ mm}$ (bord-pucks ved `17 mm`, Conveyor Rev K2 ved `136 mm`)
- Ledgrænser: $\theta_1 \in [-125^\circ, +125^\circ]$, $\theta_2 \in [-135^\circ, +135^\circ]$, $\theta_4 \in [-180^\circ, +180^\circ]$

For en ønsket TCP-pose $(x, y, z, \phi)$ beregnes først vektoren fra J1-drejeleddet:
$$
\Delta x = x - x_0, \qquad \Delta y = y, \qquad r = \sqrt{\Delta x^2 + \Delta y^2}
$$

Albuevinklen $\theta_2$ findes eksakt ved cosinusrelationen:
$$
\cos\theta_2 = \frac{\Delta x^2 + \Delta y^2 - L_1^2 - L_2^2}{2 L_1 L_2}, \qquad
\theta_2 = \pm \operatorname{atan2}\!\left(\sqrt{1 - \cos^2\theta_2},\; \cos\theta_2\right)
$$
hvor fortegnet `−` vælger **albue-højre** (`elbowRight = true`) og `+` vælger **albue-venstre** (`elbowRight = false`).

Skuldervinklen $\theta_1$ og den håndledskompenserede rotation $\theta_4$ (som fastholder global TCP-vinkel $\phi$) er derefter:
$$
\theta_1 = \operatorname{atan2}(\Delta y, \Delta x) - \operatorname{atan2}\!\left(L_2 \sin\theta_2,\; L_1 + L_2 \cos\theta_2\right)
$$
$$
\theta_4 = \operatorname{wrap}_{[-180^\circ, 180^\circ]}(\phi - \theta_1 - \theta_2)
$$

---

## 4. Hurtig Opstart (Quick-Start)

### A. Flash ESP32 Firmware (Arduino IDE)
1. Installér **ESP32 Board Package** (`Espressif Systems v2.0.14+` / `v3.x`).
2. Installér følgende biblioteker via **Library Manager**:
   - `Adafruit PWM Servo Driver Library`
   - `TMCStepper` (af teemuatlut)
   - `Ethernet` (til W5500)
3. Indstil `LM2596S` Buck-konverteren til **`5,00 V ± 0,05 V`** med multimeter, **før** servoer og ESP32 tilsluttes.
4. Åbn [`esp32/aams_scara_esp32_firmware.ino`](esp32/aams_scara_esp32_firmware.ino), vælg **`ESP32 Dev Module`**, og upload via USB.

### B. USB Serial CLI (`115200 baud`)
```text
HOME
MOVE 210 0 150 0 R
GRIP 85
AUX 1
DEMO
STATUS
WP ADD
WP PLAY
```

### C. Indbygget Web-UI Teach & Play
Forbind til WiFi-netværket **`AAMS-SCARA-RevA`** (kodeord: `aams2026`) og åbn **`http://192.168.4.1`** i en browser. Herfra kan du jogge alle akser, gemme op til 32 waypoints i ESP32 NVS-hukommelsen og afspille sekvenser.

### D. Python-klient & Offline Selvtest
```bash
cd machines/05_scara_robot/06_firmware
pip install -r python/requirements.txt

# 1. Offline IK/FK-verifikation (kræver ingen hardware)
python3 python/scara_serial_master.py --test

# 2. Styring via USB Serial
python3 python/scara_serial_master.py --port /dev/ttyUSB0 --home
python3 python/scara_serial_master.py --port /dev/ttyUSB0 --move 200 -70 17 45 --grip 85
python3 python/scara_serial_master.py --port /dev/ttyUSB0 --demo

# 3. Styring via W5500 Modbus TCP + Conveyor Rev K2 handover
python3 python/scara_serial_master.py --host 192.168.10.55 --conveyor-handover
```
