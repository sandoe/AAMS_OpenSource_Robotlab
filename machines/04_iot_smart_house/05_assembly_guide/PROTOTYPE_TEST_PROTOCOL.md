# Prototype- & Bordtest-Protokol — AAMS Pakke 4 6-Rums IoT Smart House (`Rev D`)

> **Status:** `Rev D` (`AAMS-IOT-340`) er 100 % OpenCASCADE 8.0 B-Rep CAD-verificeret (**24 unikke dele**, **`0,0 mm³` kollision**, `340 × 180 × 228 mm`, alle 18 `.3mf`-plader `≤ 206 × 192 mm`) og 12 V DC SELV effekt-/termisk budgetteret. Denne protokol bruges som **laboratorie-sign-off ved første print, samling og bordtest (FAT)**.

**Hold / Studerende:** ___________________________ &nbsp;&nbsp; **Dato:** ____________ &nbsp;&nbsp; **Godkendt (Underviser):** ___________________________

---

## Fase 1: `Plate_00_Tolerance_Test.3mf` — Pasnings- & Materialekontrol (Go / No-Go)

| Kontrolpunkt | CAD-mål / Krav | Acceptkriterium | Målt / OK? |
| :--- | :---: | :--- | :---: |
| **M3-møtriklommer & gennemgangshuller** | `NV 5,5 mm` / `Ø3,4 mm` | M3-møtrik presses fast uden revner; `M3×10/12` glider frit gennem huller | `[ ]` |
| **Reed-magnetlomme (`HOUSE_11`)** | `Ø6,0 × 2,0 mm` | Neodym-magnet sidder plant (let håndpres / 1 dråbe sekundlim) | `[ ]` |
| **3× SG90 koblinger & 4 kabelskakter** | `16 × 16 mm` skakter | `SG90`-horn passer i `HOUSE_11` (dør), `HOUSE_13` (vindue) & `HOUSE_12b` (spjæld) | `[ ]` |
| **PETG-materialekrav (`Plate_00–02`)** | `01L/R`, `02L/R`, `12a/b` | Bekræftet printet i **PETG** (ikke PLA!) af hensyn til `27 Ω / 10 W` varme | `[ ]` |

---

## Fase 2: Elektrisk Bring-Up & Effektverifikation (`12 V DC SELV`)

| Trin | Test | Forventet måling / Acceptkriterium | Målt værdi | OK? |
| :---: | :--- | :--- | :---: | :---: |
| **1** | **`LM2596S` 5,00 V kalibrering (FØR ESP32!)** | Eksakt **`5,00 V DC ± 0,05 V`** målt med multimeter uden belastning | `______ V` | `[ ]` |
| **2** | **12 V SELV & stjerne-GND (`WAGO 221-415`)** | `12,0 V DC ± 0,5 V`, nul kortslutning, gennemgang på fælles GND | `______ V` | `[ ]` |
| **3** | **Sensor-scan (`DHT22 GPIO 4` + `I²C 21/22`)** | `DHT22` læser gyldig Temp/RH; I²C finder `0x23` (`BH1750`) & `0x40` (`INA219`) | `OK / 0x__` | `[ ]` |
| **4** | **`INA219` hvileeffekt (idle)** | `ESP32` + sensorer aktive, varme/blæser/LED slukket: ca. `1,0–2,0 W` | `______ W` | `[ ]` |
| **5** | **`INA219` spidseffekt (peak)** | Varme `60 %` firmware-cap (`3,20 W`) + blæser `100 %` (`1,20 W`) + 20 LEDs (`60 %` cap) + 3 servoer i bevægelse: **`≤ 14,82 W`** (`≤ 1,24 A`) *(teoretisk 100 %-grænse uden cap: `≤ 16,95 W` / `1,41 A`)* | `______ W` | `[ ]` |

---

## Fase 3: CTS/BMS Regulering, 6 Rum, Sikkerhed & Industrielle Protokoller

| Trin | Test | Fremgangsmåde & Acceptkriterium | Målt / Noter | OK? |
| :---: | :--- | :--- | :---: | :---: |
| **6** | **PID trinrespons (`ΔT`) i Stue — `27 Ω / 10 W`** | Hæv temp.-sætpunkt `+4,0 °C` (`GPIO 26` Ch2). Verificér stabil stigning (`τ ≈ 98,8 s`), ingen deformation af `HOUSE_12a` (PETG) | `ΔT = ____ °C` | `[ ]` |
| **7** | **VAV-blæser & 3× SG90 (Spjæld, Dør, Vindue)** | Test `4010` blæser (`GPIO 25`), spjæld `0–90°` (`GPIO 32` + endstop `GPIO 13`), dør `0–95°` (`GPIO 33`), vindue `0–65°` (`GPIO 14`) | `3×SG90 OK` | `[ ]` |
| **8** | **BH1750 & 6-Zoners `WS2812B` (20 LEDs)** | Dæk `BH1750` i `HOUSE_09L` $\Rightarrow$ lysstyrke øges; test alle 6 rum-zoner individuelt (`Stue, Køkken, Toilet, Gang, Værelse 1 & 2`) | `6/6 rum OK` | `[ ]` |
| **9** | **Sikkerhed: Reed (Gang), PIR (Stue) & Vandlækage (Toilet)** | Åbn dør $\Rightarrow$ Reed (`GPIO 27`) skifter; bevægelse $\Rightarrow$ `AM312` (`GPIO 35`); fugtig finger i Toilet (`GPIO 34`) $\Rightarrow$ failsafe + buzzer (`GPIO 17`) | `Reed/PIR/Vand` | `[ ]` |
| **10** | **MQTT (`aams/house/#`) & Modbus TCP (`:502`)** | Live JSON-telemetri (2 s) i Node-RED + læsning af `IR 0–9` (`FC04`) og skrivning af `HR 0–12` (`FC06`). `VSPI (5/18/19/23)` bekræftet fri | `IP: ________` | `[ ]` |
| **11** | **Termisk sikkerhed `HOUSE_12a` (termoelement + 60 °C sikring)** | Fastgør termoelement på stolpen ved modstandens endekappe; kør varme `60 %` (firmware-cap) til ligevægt: stolpe `≤ 55 °C` (model **`50,1 °C`**; modstandslegeme `≈ 101 °C`; DHT22 viser kun rumluft `≈ 33,7 °C`, **ikke** `41,5 °C` som ved 100 %). Verificér at den uafhængige `60 °C` NC termosikring monteret på **PETG-støtten** (ikke legemet) afbryder varmen ved test. Mål modstandslængde `≤ 50 mm` før print | `T_stolpe = ____ °C` | `[ ]` |
| **12** | **3× SG90 samtidig stall/PSU** | Blokér alle 3 servoer kortvarigt: `INA219` ≤ `2,0 A`, firmware load-shedding ved `1,9 A`; Buck B (servo) adskilt fra Buck A (logik); ingen brown-out/reset | `I = ____ A` | `[ ]` |
