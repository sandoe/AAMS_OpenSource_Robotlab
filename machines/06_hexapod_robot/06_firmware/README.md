# Pakke 6: AAMS 18-DOF Hexapod Robot — ESP32 Firmware & Python Master

Komplet modulær firmware til **ESP32-WROOM-32 DevKit V1** samt tilhørende Python-klient, offline kinematik-verifikation og 3D swept-volume kollisionskontrol for alle 4 AAMS Hexapod-udgaver:

| Variant | `#define HEXAPOD_VARIANT` | Aktuatorer | $R$ (mm) | $L_c$ (mm) | $L_f$ (mm) | $L_t$ (mm) | $R_{\text{stand}}$ (mm) | $Z_{\text{stand}}$ (mm) |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Kompakt Lab-Hexapod** | `0` (`MINI`) | `18× MG90S` | `68` | `32` | `62` | `95` | `158` | `68` |
| **Stor Heavy Hexapod** | `1` (`HEAVY`) | `18× MG996R` | `93,5` | `48` | `96` | `148` | `255` | `105` |
| **Carrier v2 3:1 Gearet** | `2` (`CARRIER_3TO1`) | `DS3218 270°` + `3:1` Femur (`2× PCA9685`) | `158` | `52` | `115` | `275` | `320` | `330` |
| **Tank T8 Leadscrew** | `3` (`TANK_T8`) | `6× TMC2209 T8×2` (`1600 µstep/mm`, `24 V PSU`) + `6×` swing-servoer (`1× PCA9685 @ 0x40`) | `158` | `105` *(swing)* | `26` *(offset)* | `275` | `289` | `330` |

### Valgfri Industri- & Under-Belly Payload-konfiguration
- `#define UNDER_PAYLOAD` (`0=NONE`, `1=DELTA`, `2=DOF6`, `3=STEWART`): Sync-handshake over GPIO (`GPIO25`/`GPIO26` på roterende udgaver; **ren I2C** `0x51`/`0x52`/`0x53` på `TANK_T8`, da `GPIO25`/`GPIO26` er dedikeret til Tank T8 STEP-signaler), som parkerer og låser Carrier i Wave/T8-stance før under-belly robotten aktiveres.
  - **Pakke 3 Delta (`0x51`)**: `L_forearm = 225 mm`, `Z_DELTA_TOP = 282 mm` (`3× 48 mm` afstandsstykker), servo `[-5°, +82°]`, frikørt arbejdsrum `Z_tcp ∈ [0, 35] mm` ved `R ∈ [0, 65] mm` (`360°`) + centerkuppel til `Z_tcp = 70 mm` (`min_clr = 32.27 mm` til ring `R_outer = 172 mm`, `67.71 mm` til ben).
  - **Pakke 7 Stewart 6-UPS (`0x53`)**: boltes **opret ovenpå** `HEX_CARRIER_02` med monteringsplan **Z = 330 mm** (STEW_01 forsænket 14 mm i Ø264-ringen, chassis-flige i STEW_01-scallops, 4,50 mm frigang). `--test-carrier` CHECK 2 (Carrier) og CHECK 3 (Tank) verificerer boltcirkel (6× M5 PCD Ø197, 0,000 mm afvigelse), monteringsplan, bevægelseskonvolut (13/13 akse-ekstremer, min. 32,7 mm frigang til ring/ben) og CoG/væltestabilitet (Carrier 20,3° / Tank 15,9° væltevinkel). Delta under chassiset er fortsat sin egen test (CHECK 1).
- `#define USE_W5500_LAN 1`: W5500 SPI Ethernet med Modbus TCP Server (port `502`, Holding Registers `40001..40010`).
- `#define USE_PLC_24V_PC817 1`: 24 V PLC optokoblet I/O (E-Stop NC, Start/Permit, Payload-request, Ready & Parked-and-Locked status).

---

## 1. Pinout-tabel (ESP32-WROOM-32 DevKit V1)

| Modul / Funktion | ESP32 Pin | I2C-adresse / Signal | Bemærkning |
| :--- | :---: | :---: | :--- |
| **I2C Bus SDA** | `GPIO21` | SDA (400 kHz) | Fælles bus til begge `PCA9685`, `MPU6050` og evt. `VL53L0X` |
| **I2C Bus SCL** | `GPIO22` | SCL (400 kHz) | Fælles bus (intern/ekstern pull-up til `3.3 V`) |
| **PCA9685 #1 (Højre / Tank)** | `GPIO21/22` | `0x40` | Roterende: Ben 0–2 (`CH 0..8`). **Tank T8:** alle **6× horisontale swing-servoer** (`CH 0..5`, `1× PCA9685` i alt) |
| **PCA9685 #2 (Venstre)** | `GPIO21/22` | `0x41` | Loddebro `A0` lukket. Roterende: Ben 3–5 (`CH 0..8`). *(Ikke nødvendig på Tank T8)* |
| **TMC2209 Stepper-drivere** *(Tank T8)* | `UART2` (`GPIO16/17`) + `STEP/DIR/DIAG` | `24 V DC` PSU | `6× NEMA 17 + T8×2` (`1600 µstep/mm`), UART init (`IHOLD_IRUN`, `CHOPCONF` 16×, `SGTHRS`), `CYCLE_MS=6000`, `STEP_H=12 mm` (`6.28 mm/s ≤ 10 mm/s`). `GPIO25/26` er Tank STEP-pins (payload sync kører ren I2C). |
| **MPU6050 6-DOF IMU** *(valgfri)* | `GPIO21/22` | `0x68` | Auto-detekteres ved boot til real-time body self-leveling |
| **HC-SR04P Trigger** *(valgfri)* | `GPIO18` | `TRIG` (`3.3 V` logik) | Brug **HC-SR04P** (3.3 V-kompatibel) eller spændingsdeler på `ECHO` |
| **HC-SR04P Echo** *(valgfri)* | `GPIO19` | `ECHO` (`3.3 V` max!) | Aktiv i `AUTO`-mode (drejer væk ved afstand `< 200 mm`) |
| **VL53L0X Laser ToF** *(alternativ)* | `GPIO21/22` | `0x29` | Aktivér med `#define USE_VL53L0X 1` i firmwaren |
| **Status LED** | `GPIO2` | On-board LED | Fast lys = aktiv, hurtigt blink = `ESTOP` |
| **Strømforsyning (Lab)** | `V+` på PCA | `5 V / 10 A` PSU | Fælles `GND` mellem ESP32 og begge `PCA9685`! |
| **Strømforsyning (Trådløs)** | `V+` på PCA | `2S 7.4 V LiPo + 2× 5 V/5 A UBEC` | Én UBEC pr. `PCA9685`-kort (undgår brownout på ESP32) |

> **VIGTIGT:** Forsyn **aldrig** de 18 servoer fra ESP32'ens `5V`/`VIN`-pin. Servo-strømmen skal direkte ind på `PCA9685`-kortenes `V+` skrueterminaler med fælles stel (`GND`).

---

## 2. Dual PCA9685 Kanal-kortlægning (Alle 18 Servoer)

Koordinatsystem i body-frame: **`+X` = Højre**, **`+Y` = Frem**, **`+Z` = Op**.

| Ben-ID | Navn | Monteringsvinkel $\alpha_i$ | PCA9685 I2C | Coxa (hofte) | Femur (lår) | Tibia (skinneben) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **0** | `FR` (Front-Right) | `+45°` | `0x40` | `CH 0` | `CH 1` | `CH 2` |
| **1** | `MR` (Mid-Right) | `0°` | `0x40` | `CH 3` | `CH 4` | `CH 5` |
| **2** | `RR` (Rear-Right) | `-45°` | `0x40` | `CH 6` | `CH 7` | `CH 8` |
| **3** | `FL` (Front-Left) | `+135°` | `0x41` | `CH 0` | `CH 1` | `CH 2` |
| **4** | `ML` (Mid-Left) | `180°` | `0x41` | `CH 3` | `CH 4` | `CH 5` |
| **5** | `RL` (Rear-Left) | `-135°` | `0x41` | `CH 6` | `CH 7` | `CH 8` |

*Alle servoer centreres mekanisk ved `90°` før påmontering af servohorn. Finjustering sker i `servoTrimDeg[6][3]`.*

---

## 3. 3-DOF Analytisk Ben-IK & 6-DOF Body Pose

### 6-DOF Body Pose Transform
For et fodpunkt $\mathbf{p}_{\text{world}} = (w_x, w_y, w_z)^T$ og kropsforskydning $\mathbf{b} = (x, y, z)^T$ med Euler-rotation $R_{\text{body}} = R_z(\psi)\,R_y(\phi)\,R_x(\theta)$ (Yaw, Roll, Pitch) beregnes fodpunktet i kroppens koordinatsystem som:

$$\mathbf{p}_{\text{body}} = R_{\text{body}}^T (\mathbf{p}_{\text{world}} - \mathbf{b})$$

### 3-DOF Analytisk Invers Kinematik (`solveLegIK`)
For ben $i$ med hofteplacering $H_i = (R\cos\alpha_i,\ R\sin\alpha_i,\ 0)$ transformeres fodvektoren $\Delta\mathbf{p} = \mathbf{p}_{\text{body}} - H_i$ først ind i benets lokale plan $(u, v, w)$:

$$u = \Delta x \cos\alpha_i + \Delta y \sin\alpha_i, \qquad v = -\Delta x \sin\alpha_i + \Delta y \cos\alpha_i, \qquad w = \Delta z$$

1. **Coxa-vinkel** ($\theta_c = 0^\circ$ peger radialt udad):
   $$\theta_c = \operatorname{atan2}(v, u)$$
2. **Plan afstand fra Femur-led til fodspids:**
   $$r = \sqrt{u^2 + v^2} - L_c, \qquad D = \sqrt{r^2 + w^2}$$
3. **Femur- og Tibia-vinkler** (knæ-op / insektoid konfiguration via cosinusrelationen):
   $$\beta = \operatorname{atan2}(w, r), \qquad \gamma_1 = \arccos\!\left(\frac{L_f^2 + D^2 - L_t^2}{2 L_f D}\right), \qquad \theta_f = \beta + \gamma_1$$
   $$\gamma_2 = \arccos\!\left(\frac{L_f^2 + L_t^2 - D^2}{2 L_f L_t}\right), \qquad \theta_t = \gamma_2 - \pi$$

Her svarer $\theta_t = -90^\circ$ til vinkelret nedadrettet tibia (`90°` servocenter).

---

## 4. Gangarter (Gait-diagrammer)

Alle tre gangarter benytter en blød **sinusformet løftebue** ($z_{\text{lift}} = H_{\text{step}}\sin(\pi s)$) i svingfasen og konstant jordhastighed i støttefasen.

### 1. Tripod Gait (Hurtig — 3 ben i sving / 3 i støtte, duty factor $\beta = 0.50$)
```text
Cyklus:  | 0.0 -------- 0.5 | 0.5 -------- 1.0 |
FR (0):  [=== SVING ===]    [--- STØTTE ---]
MR (1):  [--- STØTTE ---]   [=== SVING ===]
RR (2):  [=== SVING ===]    [--- STØTTE ---]
FL (3):  [--- STØTTE ---]   [=== SVING ===]
ML (4):  [=== SVING ===]    [--- STØTTE ---]
RL (5):  [--- STØTTE ---]   [=== SVING ===]
```

### 2. Wave Gait (Maksimal stabilitet — 1 ben i sving / 5 i støtte, $\beta = 5/6$)
```text
Cyklus:  | 0/6 | 1/6 | 2/6 | 3/6 | 4/6 | 5/6 |
RR (2):  [SVG] [------------- STØTTE -------------]
MR (1):  [STØ] [SVG] [---------- STØTTE ----------]
FR (0):  [--- STØ ---] [SVG] [------ STØTTE ------]
RL (5):  [------ STØ ------] [SVG] [--- STØTTE ---]
ML (4):  [---------- STØ ----------] [SVG] [STØTTE]
FL (3):  [------------- STØTTE -------------] [SVG]
```

### 3. Ripple Gait (All-terrain — 2 ben forskudt i sving / 4 i støtte, $\beta = 2/3$)
```text
Cyklus:  | 0/6 | 1/6 | 2/6 | 3/6 | 4/6 | 5/6 |
FR (0):  [=== SVING ===] [------- STØTTE --------]
RL (5):  [STØ] [=== SVING ===] [----- STØTTE ----]
MR (1):  [--- STØ ---] [=== SVING ===] [-- STØ --]
FL (3):  [----- STØ -----] [=== SVING ===] [STØTE]
RR (2):  [------- STØ -------] [=== SVING ===]
ML (4):  [=SV=] [------- STØTTE --------] [=SV=]
```

---

## 5. Quick-Start Guide

### A. Flash ESP32-firmware
1. Åbn [`esp32/aams_hexapod_esp32_firmware.ino`](esp32/aams_hexapod_esp32_firmware.ino) i **Arduino IDE** eller **PlatformIO**.
2. Installér biblioteket **Adafruit PWM Servo Driver Library** (og **Adafruit VL53L0X** hvis `USE_VL53L0X 1`).
3. Vælg variant øverst i filen:
   - `#define HEXAPOD_VARIANT_HEAVY 0` for Kompakt `18× MG90S`
   - `#define HEXAPOD_VARIANT_HEAVY 1` for Stor Heavy `18× MG996R`
4. Vælg board **ESP32 Dev Module** og upload.

### B. Styring via WiFi Web-UI
1. Forbind PC/telefon til WiFi-netværket **`AAMS-HEXAPOD-18DOF`** (adgangskode: **`aams2026`**).
2. Åbn **`http://192.168.4.1`** i browseren for virtuelt joystick, gangartsvælger, Body Pitch/Roll/Height sliders, IMU self-leveling samt live afstandsmåling.

### C. USB Serial CLI (`115200 baud`)
```text
STAND                      # Neutral ståposition
SIT                        # Sænk kroppen til hvileposition
WALK 0.0 0.8 0.0           # Gå fremad (vx, vy, wz i [-1..+1])
GAIT tripod|wave|ripple    # Skift gangart
POSE 0 0 10 5 -5 0         # 6-DOF krop: x y z (mm) roll pitch yaw (deg)
LEVEL ON                   # Slå MPU6050 self-leveling til/fra
AUTO                       # Autonom gang med forhindringsundvigelse (< 200 mm)
ESTOP                      # Nødstop (slukker PWM til alle 18 servoer)
STATUS                     # Returnerer JSON-telemetri
```

### D. Python-klient & Offline Verifikation
```bash
cd machines/06_hexapod_robot/06_firmware/python
pip install -r requirements.txt

# 1. Kør offline 4-edition IK + 6-DOF pose + alle 3 gangarter test-suite (kræver ingen hardware)
python3 hexapod_master.py --test

# 2. Kør 3D swept-volume kollisions- & moment/kraft-verifikation: Delta under chassis (CHECK 1),
#    top-monteret Stewart @ Z=330 på Carrier (CHECK 2) & Tank (CHECK 3), T8 (CHECK 4), 3:1 femur (CHECK 5)
python3 hexapod_master.py --test-carrier

# 2. Styr robotten over WiFi AP (standard 192.168.4.1) eller USB Serial
python3 hexapod_master.py --host 192.168.4.1 stand
python3 hexapod_master.py --host 192.168.4.1 gait ripple
python3 hexapod_master.py --port /dev/ttyUSB0 walk 0.0 0.7 0.0
python3 hexapod_master.py --port /dev/ttyUSB0 status
```
