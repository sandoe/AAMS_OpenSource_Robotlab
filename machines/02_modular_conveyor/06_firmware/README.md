# Firmware & Styring — AAMS Modulært Kæde-Transportbånd (Rev K1)

## Indhold
- **`esp32/aams_conveyor_esp32_firmware.ino`** — ESP32 Dual-Core firmware (`921600 baud`, 16-byte CRC-16 protokol, 200 Hz styresløjfe, firmwarebaseret NC-stop, RGB → M12 25 mm pipeline-korrelation og encoder slip-overvågning).
- **`python/conveyor_serial_master.py`** — Python seriel master og indbygget kinematik-/protokoltest (`--test`).
- **`python/requirements.txt`** — Python-afhængigheder (`pyserial`).
- **`esp32/aams_conveyor_benchtwin_sim.ino`** — Simuleringsvariant til BenchTwin.

---

## 1. Flash-opskrift (Arduino IDE / PlatformIO)

Firmwaren bruger **0 eksterne tredjeparts-biblioteker** (kun standard ESP32-core `Wire.h`, `SPI.h` og FreeRTOS).

1. Installér **ESP32 Board Package** (Espressif Systems `v2.0.14+` eller `v3.x`) i Arduino IDE.
2. Vælg board: **`ESP32 Dev Module`** (`Upload Speed: 921600`, `Flash Mode: QIO`, `Partition Scheme: Default`).
3. Åbn [`esp32/aams_conveyor_esp32_firmware.ino`](esp32/aams_conveyor_esp32_firmware.ino) og sæt længdevariant øverst i filen:
   ```cpp
   #define CONVEYOR_VERSION_MM 300   // 300, 450 eller 600
   ```
4. Upload via USB-C (mens **12–24 V motorforsyning er SLUKKET**).

---

## 2. ESP32 Pinout & Sikkerhedskredsløb (`< 24 V DC SELV`)

| Funktion | ESP32 GPIO | Tilslutning & beskyttelse |
| :--- | :---: | :--- |
| **TMC2209 STEP / DIR / EN** | `25` / `26` / `27` | Stepper-driver (`16×` microstep, `12–24 V` via WAGO 221) |
| **FC-03 Optisk Encoder** | `34` | `DO -> GPIO 34`, `3,3 V` (`20` spalter = `9,0 mm/spalte`) |
| **LJ12A3 M12 Induktiv (NPN)** | `35` | **`10 kΩ` pull-up til `3,3 V` + Schottky-spærrediode `BAT85`/`1N5819` (`V_F ≈ 0,25 V`, anode v. GPIO 35, katode mod M12 sort) + fælles GND** |
| **TCS34725 RGB (I²C)** | `21` (SDA) / `22` (SCL) | I²C adresse `0x29`, `3,3 V` |
| **SAFE_01 Nødstop (NC)** | `33` | NC-kontakt til `GND` — åben kreds / kabelbrud $\Rightarrow$ øjeblikkelig `STATE_ESTOP` (`EN=HIGH`) |
| **Override-knap / Status-LED** | `32` / `2` | Lokal jog-/reset-knap (aktiv LAV til `GND`) / onboard status-LED |
| **W5500 SPI-LAN (v1.1 roadmap)** | `18/19/23/5/4` | Reserveret til 3. sem. Ethernet / Modbus TCP (**ikke implementeret i v1.0**) |

> **Sikkerhedsnote:** `SAFE_01` på `GPIO 33` er et **funktionelt software-/NC-nødstop til laboratorieundervisning (< 24 V DC SELV)** og erstatter ikke et certificeret maskinsikkerhedsrelæ efter ISO 13849-1 (PL d/e).

---

## 3. Sikker Bring-Up Rækkefølge (før første opstart!)

1. **`LM2596S` 5,00 V kalibrering (UDEN ESP32/W5500!):** Tilslut `12–24 V DC`, mål `OUT+/OUT-` med multimeter og justér trimmer til **`5,00 V ± 0,05 V DC`**. Sluk for strømmen.
2. **`TMC2209` `V_ref`:** Sæt køleprofil på driverchippen, konfigurer `16×` microstepping (`MS1=HIGH, MS2=HIGH`) og justér `V_ref ≈ 0,95–1,05 V` (`0,7–0,8 A RMS`).
3. **Verificér `GPIO 35` beskyttelse:** Mål spænding mellem `GPIO 35` og `GND` med M12 tilsluttet: **`≈ 3,3 V`** uden metal og **`< 0,7 V`** med kulstofstål-puck (aldrig `> 3,6 V`!).
4. **Stop og genstart:** Tilslut den foreskrevne fysiske NC-stopkontakt. Omgå ikke stopkredsen; brug selvtesten nedenfor til kontrol uden fysisk rig. Frigivelse og reset må ikke give bevægelse uden separat start.
5. **Første bevægelse & sensortest:** Se fuld måletabel i [`PROTOTYPE_TEST_PROTOCOL.md`](../05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md).

---

## 4. PC-verifikation & Python Serial Master

```bash
# Installér Python-afhængighed (kun til live USB-kommunikation)
pip install -r python/requirements.txt

# Kør indbygget kinematik-, CRC-16- og protokoltest (kræver ingen hardware)
python3 python/conveyor_serial_master.py --test
```

`--test` uden `--port` kører offline for 300, 450 og 600 mm. Den kontrollerer beregninger og syntetiske datapakker, ikke live USB, stabil 200 Hz telemetri, motor eller stop. Forventet resultat er exit-kode `0` og teksten `Alle Pakke 2 Rev K tests bestået!` for hver længde.

**Live-test er en separat kontrol:** Registrér faktisk port, baudrate (921600), antal gyldige svar og CRC-fejl. Foretag kun motordrevne tests under opsyn, efter at afskærmning og stop/genstart er kontrolleret. Bekræft, at TMC2209 UART og DIAG er forbundet efter det validerede kredsløbsdiagram, før StallGuard anvendes som et dokumenteret detektionssignal. Dette erstatter ikke maskinens stopfunktion.
