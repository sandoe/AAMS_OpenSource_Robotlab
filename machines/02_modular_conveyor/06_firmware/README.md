# Firmware & Styring — AAMS Modulært Kæde-Transportbånd (Rev L1)

## Indhold
- **`esp32/aams_conveyor_esp32_firmware.ino`** — ESP32 Dual-Core firmware (`921600 baud`, 16-byte CRC-16 protokol, `200 Hz` styresløjfe, TMC2209 UART2 + StallGuard4, NC-nødstop, RGB $\rightarrow$ M12 `25 mm` pipeline-korrelation og encoder slip-overvågning).
- **`python/conveyor_serial_master.py`** — Python seriel master og indbygget kinematik-/protokoltest (`--test`).
- **`python/requirements.txt`** — Python-afhængigheder (`pyserial`).
- **`esp32/aams_conveyor_benchtwin_sim.ino`** — Simuleringsvariant til BenchTwin.

---

## 1. Flash-opskrift (Arduino IDE / PlatformIO)

Firmwaren bruger **0 eksterne tredjeparts-biblioteker** (kun standard ESP32-core `Wire.h`, `SPI.h` og FreeRTOS).

1. Installér **ESP32 Board Package** (Espressif Systems `v2.0.14+` eller `v3.x`) i Arduino IDE.
2. Vælg board: **`ESP32 Dev Module`** (`Upload Speed: 921600`, `Flash Mode: QIO`, `Partition Scheme: Default`).
3. Åbn [`esp32/aams_conveyor_esp32_firmware.ino`](esp32/aams_conveyor_esp32_firmware.ino) og vælg konfiguration øverst i filen (eller kopiér `#define`-blokken direkte fra web-konfiguratoren):
   ```cpp
   #define CONVEYOR_LENGTH_MM       300   // 300, 450 eller 600 (sætter CONVEYOR_VERSION_MM)
   #define CONVEYOR_HEAVY_DUTY_3TO1 0     // 0 = Standard 1:1 (1 kg) | 1 = Heavy-Duty 3:1 (3-5 kg)
   #define GEAR_RATIO               (CONVEYOR_HEAVY_DUTY_3TO1 ? 3.0f : 1.0f) // 17.7778 (1:1) vs. 53.3333 (3:1) steps/mm
   #define USE_MG996R_DIVERTER      0     // 1 = Aktiv CONV_OPT_05 sorteringsarm på GPIO 13 (50 Hz PWM)
   #define TMC2209_UART_NATIVE      1     // 1 = 1-tråds UART2 (StealthChop2 + StallGuard4)
   ```
4. Upload via USB-C (mens **12–24 V motorforsyning er SLUKKET**).

---

## 2. ESP32 Pinout & Sikkerhedskredsløb (`< 24 V DC SELV`)

| Funktion | ESP32 GPIO | Tilslutning & beskyttelse |
| :--- | :---: | :--- |
| **TMC2209 STEP / DIR / EN** | `25` / `26` / `27` | Stepper-driver (`16×` microstep, `12–24 V` via WAGO 221; **`10 kΩ` pull-up på `GPIO 27 (EN)` til `3,3 V`**!) |
| **TMC2209 UART2 (PDN_UART)** | `16` (RX) / `17` (TX) | 1-tråds halv-duplex UART via **`1 kΩ`** serie-modstand mellem TX (`GPIO 17`) og RX/PDN (`GPIO 16`); `StealthChop2` + `I_RUN` styring |
| **TMC2209 DIAG (StallGuard4)** | `14` | Aktiv HØJ motorblokering / jam-detektion (`StallGuard4` $\rightarrow$ øjeblikkelig stop) |
| **FC-03 Optisk Encoder** | `34` | `DO -> GPIO 34`, `3,3 V` (`20` spalter = `9,0 mm/spalte`) |
| **LJ12A3 M12 Induktiv (NPN)** | `35` | **`10 kΩ` pull-up til `3,3 V` + Schottky-spærrediode `BAT85`/`1N5819` (`V_F ≈ 0,25 V`, anode v. `GPIO 35`, katode mod M12 sort) + fælles `GND`** |
| **TCS34725 RGB (I²C)** | `21` (SDA) / `22` (SCL) | I²C adresse `0x29`, `3,3 V` |
| **SAFE_01 Nødstop (NC)** | `33` | NC-kontakt til `GND` — åben kreds / kabelbrud $\Rightarrow$ øjeblikkelig `STATE_ESTOP` (`EN=HIGH`) |
| **Override-knap / Status-LED** | `32` / `2` | Lokal jog-/reset-knap (aktiv LAV til `GND`) / onboard status-LED |
| **MG996R Diverter *(Tilvalg)*** | `13` (`50 Hz` PWM) | Valgfri aktiv 65° skrå afvisningsport (`USE_MG996R_DIVERTER=1`, `0° = 1000 µs` hvile, `65° = 1722 µs` lukket, `6 V` separat reg. + fælles `GND`, ikke i v1.0 basis-kit) |
| **W5500 SPI-LAN (v1.1 roadmap)** | `18/19/23/5/4` | Reserveret til 3. sem. Ethernet / Modbus TCP (**ikke implementeret i v1.0**) |

> **Sikkerhedsnote:** `SAFE_01` på `GPIO 33` er et **funktionelt software-/NC-nødstop til laboratorieundervisning (< 24 V DC SELV)** og erstatter ikke et certificeret maskinsikkerhedsrelæ efter ISO 13849-1 (PL d/e).

---

## 3. Sikker Bring-Up Rækkefølge (før første opstart!)

1. **`LM2596S` 5,00 V kalibrering (UDEN ESP32/W5500!):** Tilslut `12–24 V DC`, mål `OUT+/OUT-` med multimeter og justér trimmer til **`5,00 V ± 0,05 V DC`**. Sluk for strømmen.
2. **`TMC2209` UART2 & `EN` pull-up:** Sæt køleprofil på driverchippen, kontrollér `10 kΩ` pull-up på `GPIO 27` og `1 kΩ` på `UART2 (GPIO 16/17)`. Send `'?'` på UART-konsol (`115200/921600` iht. sketch) og bekræft `tmc_uart: true` og `I_RUN ≈ 750 mA` (evt. analog backup `V_ref ≈ 0,95–1,05 V`).
3. **Verificér `GPIO 35` beskyttelse:** Mål spænding mellem `GPIO 35` og `GND` med M12 tilsluttet: **`≈ 3,3 V`** uden metal og **`< 0,7 V`** med kulstofstål-puck (aldrig `> 3,6 V`!).
4. **Testbænk-note om `GPIO 33` (NC-nødstop):** Hvis du tester på skrivebordet *uden* fysisk nødstop monteret, vil firmwaren starte låst i `STATE_ESTOP` fra tick 0. Forbind midlertidigt **`GPIO 33` til `GND`** under test, og nulstil `STATE_ESTOP` med aktiv reset-kommando (`CMD_HOME` / `R` eller 2 s hold på jog-knap).
5. **Heavy-Duty 3:1 udveksling *(Tilvalg)*:** Ved opgradering til `17T -> 51T` lukket 2-delt gearkasse (`CONV_HD_01..06`, `m = 1,25`, `C = 42,50 mm`) sættes `#define CONVEYOR_HEAVY_DUTY_3TO1 1` (eller `#define GEAR_RATIO 3.0f`), hvorved `STEPS_PER_MM` automatisk skaleres med **`3,0`** (`53,3333 steps/mm` ved `16×` microstepping), mens `MM_PER_ENC_SLOT` forbliver `9,00 mm/spalte` på medløberakslen (`CONV_08`), så båndhastighed (`mm/s`) og RGB $\rightarrow$ M12 korrelationsafstand (`25,0 mm`) forbliver nøjagtige. Se den dedikerede manual [`samleguide_heavy_duty.pdf`](../05_assembly_guide/samleguide_heavy_duty.pdf).
6. **Første bevægelse & sensortest:** Se fuld måletabel i [`PROTOTYPE_TEST_PROTOCOL.md`](../05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).

---

## 4. PC-verifikation & Python Serial Master

```bash
# Installér Python-afhængighed (kun til live USB-kommunikation)
pip install -r python/requirements.txt

# Kør indbygget kinematik-, CRC-16- og protokoltest (kræver ingen hardware)
python3 python/conveyor_serial_master.py --test
```

Forventet resultat: alle enhedstests printer `PASS` og afslutter med exit-kode `0`.
