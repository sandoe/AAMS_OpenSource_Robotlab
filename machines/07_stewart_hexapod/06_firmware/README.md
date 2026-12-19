# AAMS Pakke 7 — 6-DOF Stewart Platform Firmware & Python-klient

Komplet produktionsklar ESP32-firmware og Python-styringsklient til **AAMS Pakke 7: 6-DOF Stewart Platform (Industriel Hexapod, Rev A)** med understøttelse af både **`6-RUS` Servo** (`6× MG996R` / `DS3218`) og **`6-UPS` Lineær Aktuator**, lukket analytisk 6-DOF invers kinematik, **aktiv maritim bølgekompensering (`MPU6050`)**, **Modbus TCP (`W5500`)**, **USB Serial CLI** og indbygget **WiFi Web-UI**.

---

## 1. Filstruktur

- [aams_stewart_esp32_firmware.ino](esp32/aams_stewart_esp32_firmware.ino) — ESP32-firmware med compile-time switch (`STEWART_MODE_LINEAR_UPS`), 50 Hz realtidsløkke, MPU6050-komplementærfilter, Modbus TCP-server og Web-UI.
- [stewart_master.py](python/stewart_master.py) — Python-klient (`StewartClient` til Serial + Modbus TCP), eksakt 6-DOF IK-løser (`solve_stewart_ik`) og `--test`-verifikationssuite.
- [requirements.txt](python/requirements.txt) — Python-afhængigheder (`pyserial>=3.5`, `pymodbus>=3.6.0`).

---

## 2. Pinout — ESP32-WROOM-32 DevKit V1 (30-pin)

| Funktion / Modul | ESP32 GPIO | Modul-pin | Bemærkning |
| :--- | :---: | :---: | :--- |
| **I2C SDA** (`PCA9685` + `MPU6050`) | `GPIO 21` | `SDA` | Fælles 400 kHz I2C-bus (`0x40` & `0x68`) |
| **I2C SCL** (`PCA9685` + `MPU6050`) | `GPIO 22` | `SCL` | Ekstern 4,7 kΩ pull-up anbefales ved lange kabler |
| **W5500 SPI SCK** | `GPIO 18` | `SCLK` | VSPI-bus til industriel Ethernet (Modbus TCP) |
| **W5500 SPI MISO** | `GPIO 19` | `MISO` | VSPI-bus |
| **W5500 SPI MOSI** | `GPIO 23` | `MOSI` | VSPI-bus |
| **W5500 SPI CS** | `GPIO 5` | `SCS` | Chip Select |
| **W5500 Reset** | `GPIO 4` | `RST` | Hardware-reset ved opstart |
| **Nødstop (E-STOP, NC)** | `GPIO 32` | `NC → GND` | `INPUT_PULLUP` (åben kreds = `HIGH` = øjeblikkelig stop) |
| **Status-LED** | `GPIO 2` | Onboard | Fast lys = klar, langsomt blink = IK-fejl, hurtigt blink = E-STOP |

### Strømforsyning & Kanaler (`PCA9685`, adresse `0x40`)
- **`CH0..CH5`**: Ben 1 til 6 (mod uret fra par 0 ved $0^\circ$: $-11^\circ, +11^\circ, 109^\circ, 131^\circ, 229^\circ, 251^\circ$).
- **`6-RUS` Servo-variant (`#define STEWART_MODE_LINEAR_UPS 0`)**: Ekstern **5 V / 10 A (50 W)** strømforsyning til `PCA9685 V+` (fælles `GND` med ESP32).
- **`6-UPS` Lineær-variant (`#define STEWART_MODE_LINEAR_UPS 1`)**: Ekstern **12 V** strømforsyning til lineære aktuatorer (styret via 1000–2000 µs RC-PWM på `CH0..CH5`).

---

## 3. Eksakt 6-DOF Stewart Invers Kinematik (Lukket Form)

Geometri fra `_generator/stewart_params.yaml`:
- Base-radius $R_B = 92{,}0\text{ mm}$ (par-halvvinkel $\gamma_B = 11^\circ$)
- Platform-radius $R_P = 72{,}0\text{ mm}$ (par-halvvinkel $\gamma_P = 14^\circ$)
- Neutral højde $Z_0 = 155{,}0\text{ mm}$
- `6-RUS`: krumtaplængde $a = L_{\text{crank}} = 30{,}0\text{ mm}$, plejlstang $s = L_{\text{rod}} = 148{,}0\text{ mm}$
- `6-UPS`: slaglængde $L \in [130{,}0;\; 195{,}0]\text{ mm}$

For et ønsket 6-DOF pose $(x, y, z, \phi, \theta, \psi)$ (hvor $z$ er heave-offset fra $Z_0$) beregnes rotationsmatricen $R = R_z(\psi)\,R_y(\theta)\,R_x(\phi)$ og de 6 benvektorer:

$$L_i = T + R(\phi, \theta, \psi)\,p_i - b_i, \qquad T = \begin{bmatrix} x \\ y \\ Z_0 + z \end{bmatrix}, \quad i \in \{1,\dots,6\}$$

### `6-UPS` Lineær løsning
Hver aktuators påkrævede længde er direkte normen $\|L_i\|$, som valideres mod $[130{,}0;\; 195{,}0]\text{ mm}$.

### `6-RUS` Servo-krumtapvinkel ($\alpha_i$)
Med servo-hornet monteret i vertikalplan med azimut $\beta_i \in \{-90^\circ, 90^\circ, 30^\circ, 210^\circ, 150^\circ, 330^\circ\}$ er krumtappens spids $h_i(\alpha_i) = a\,[\cos\alpha_i\cos\beta_i,\; \cos\alpha_i\sin\beta_i,\; \sin\alpha_i]^T$. Lukkebetingelsen $\|L_i - h_i(\alpha_i)\|^2 = s^2$ giver den eksakte lukkede løsning:

$$e_i = 2 a L_{i,z}, \qquad f_i = 2 a (L_{i,x}\cos\beta_i + L_{i,y}\sin\beta_i), \qquad g_i = \|L_i\|^2 - (s^2 - a^2)$$

$$\alpha_i = \arcsin\!\left(\frac{g_i}{\sqrt{e_i^2 + f_i^2}}\right) - \operatorname{atan2}(f_i, e_i)$$

### Arbejdsområde- og singularitetsbeskyttelse
Firmware og Python-klient afviser automatisk enhver pose, hvor:
1. $|x|,|y| > 32\text{ mm}$, $|z| > 30\text{ mm}$, $|\text{Roll}|,|\text{Pitch}| > 20^\circ$ eller $|\text{Yaw}| > 28^\circ$,
2. $\left|\frac{g_i}{\sqrt{e_i^2 + f_i^2}}\right| > 0{,}985$ (beskytter mod knæk-/stræksingularitet i krumtap-plejlstang),
3. $\alpha_i \notin [-65^\circ, +65^\circ]$ (mekanisk servogrænse) eller $\|L_i\| \notin [130, 195]\text{ mm}$ (`6-UPS`).

---

## 4. Modbus TCP Registerkort (`W5500`, Port `502`)

Standard IP: **`192.168.1.107:502`** (understøtter FC03 Read Holding Registers, FC06 Write Single Register, FC16 Write Multiple Registers).

| Modbus Reg. | Offset | Navn | Datatype | Enhed / Beskrivelse |
| :---: | :---: | :--- | :--- | :--- |
| `40001` | `0` | `CMD_MODE` | `uint16` | `0`=IDLE, `1`=POSE, `2`=HOME, `3`=WAVE DEMO, `99`=E-STOP RESET |
| `40002` | `1` | `X` | `int16` | `0,1 mm` (f.eks. `100` = `+10,0 mm`) |
| `40003` | `2` | `Y` | `int16` | `0,1 mm` |
| `40004` | `3` | `Z` | `int16` | `0,1 mm` (heave-offset fra $155{,}0\text{ mm}$) |
| `40005` | `4` | `ROLL` | `int16` | `0,1°` |
| `40006` | `5` | `PITCH` | `int16` | `0,1°` |
| `40007` | `6` | `YAW` | `int16` | `0,1°` |
| `40008` | `7` | `WAVE_COMP_EN` | `uint16` | `0`=OFF, `1`=ON (aktiv MPU6050 bølgekompensering) |
| `40009` | `8` | `STATUS_FLAGS` | `uint16` | Bitmaske (RO): `b0`=READY, `b1`=IK_OK, `b2`=WAVE_ON, `b3`=DEMO, `b4`=ESTOP, `b5`=IMU_OK, `b6`=MODE_UPS |
| `40010` | `9` | `ERROR_CODE` | `uint16` | Seneste IK-fejlkode (RO): `0`=OK, `1`=Workspace, `2`=UPS-stroke, `3`=RUS-singularitet, `4`=RUS-vinkel |

---

## 5. Aktiv Maritim Bølgekompensering (`MPU6050`)

1. **Montering:** Fastgør `MPU6050`-sensoren (I2C-adresse `0x68`) plant på **bundpladen** (skibsdækket), så sensorens $X$- og $Y$-akser flugter med platformens base-akser.
2. **Opstartskalibrering:** Hold platformen i ro i de første ~0,5 sekunder efter tænding — firmwaren måler automatisk 100 gyro-samples til nulstilling af gyro-bias.
3. **50 Hz Komplementærfilter:** Hvert 20. ms fusioneres gyroskop ($\alpha = 0{,}96$) og accelerometer ($1 - \alpha = 0{,}04$) for en stabil, driftfri måling af skibets **Roll** og **Pitch**.
4. **Aktivering:** Slå kompensering til via Web-UI (`BØLGEKOMP: ON`), Serial (`WAVE ON`) eller Modbus TCP (`40008 = 1`). Firmwaren lægger i realtid $(-\text{Roll}_{\text{IMU}}, -\text{Pitch}_{\text{IMU}})$ oven på operatørens setpoint (med $0{,}25^\circ$ dødbånd og $\pm 20^\circ$ grænse), så toppladen forbliver **vandret i horisonten** under skibets rulning og stampning.

---

## 6. USB Serial CLI, WiFi Web-UI & Python-verifikation

### WiFi Web-UI
Forbind til WiFi-netværket **`AAMS-STEWART-6DOF`** (kodeord: **`aams2026`**) og åbn **`http://192.168.4.1`** i en browser for live 6-DOF-slidere, bølgekompensering, Wave Demo og telemetri.

### USB Serial CLI (`115200 baud`)
```text
POSE 10 -8 -5 6 -7 10   # Flyt til 6-DOF pose (x y z roll pitch yaw)
WAVE ON                 # Aktivér MPU6050 maritim bølgekompensering
WAVE OFF                # Deaktivér bølgekompensering
DEMO                    # Start bølge-/Lissajous-demo
HOME                    # Returnér blødt til neutral (0 0 0 0 0 0)
ESTOP                   # Software-nødstop (frigiv aktuatorer)
RESET                   # Nulstil E-STOP (kræver lukket hardware-NC)
STATUS                  # Udskriv JSON-telemetri (IMU, pose, 6 ben)
```

### Python-verifikation & brug
```bash
cd python
pip install -r requirements.txt

# Kør fuld 6-DOF IK + FK lukkeverifikation (6-RUS & 6-UPS)
python3 stewart_master.py --test

# Beregn IK for en vilkårlig pose lokalt
python3 stewart_master.py --ik 10 -8 -8 6 -7 10 --mode 6-RUS

# Styr via USB Serial eller Modbus TCP
python3 stewart_master.py --serial /dev/ttyUSB0 --wave on --status
python3 stewart_master.py --modbus 192.168.1.107 --pose 0 0 -10 5 -5 0
```


## Nødstop, opstart og kompileringsflag (rettet)
- **GPIO 32** (NC-kontakt, `INPUT_PULLUP`; åben/ledningsbrud = HIGH = nødstop) aflæses **før** nogen PWM-udgang sættes og igen lige før opstartens HOME-bevægelse. Er nødstop aktivt, forbliver alle 6 kanaler **OFF** og HOME afbrydes; frigiv knappen og send `RESET`.
- Nødstoppet er et **softwarenødstop** (afbryder PWM). Det er ikke PL-certificeret; for reel personsikkerhed skal servo-forsyningen afbrydes hardwaremæssigt.
- `#define USE_MPU6050_WAVE_COMP` og `#define ENABLE_W5500_MODBUS` styrer nu kompileringen (`#if`): ved 0 udelades IMU-kode hhv. `Ethernet.h`/Modbus-server helt. Konfiguratorens `#define`-linjer skal stå før firmwarens `#ifndef`-standardværdier.
- Neutral: `Z_HOME_MM = 155.0`, `SERVO_NEUTRAL_CRANK_DEG = 25.19` (servo 64,81°/115,19°) = SSOT `stewart_params.yaml`.
