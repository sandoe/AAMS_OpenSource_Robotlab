# Stykliste & Komponentoversigt — AAMS Modulært Kæde-Transportbånd (Rev K1)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(300 mm basis-kit klassesæt-andel: **392,00 kr. ekskl. moms / 490,00 kr. inkl. moms**; studenter-genbrug: **158,00 kr. ekskl. moms / 197,50 kr. inkl. moms**)*.

## 1. 3D-Printede dele (`300 mm` MK4 basis-kit)

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| `01A/B` | `CONV_01A` + `CONV_01B_Frame_Side_L` | `1 + 1` | PLA+ | Venstre for-/bagvange m. Z-halvlaske & M4-lommer |
| `02A/B` | `CONV_02A` + `CONV_02B_Frame_Side_R` | `1 + 1` | PLA+ | Højre for-/bagvange m. `FC-03` konsol & lejeholdere |
| `01M/02M` | `CONV_01M` + `CONV_02M_Mid_150mm` | `0 / 1 / 2 sæt` | PLA+ | +150 mm forlængermoduler til 450 / 600 mm |
| `03` | `CONV_03_Motor_Mount` | `1` | **PETG** | NEMA 17 hus (`6,5 mm` flange, `608ZZ`-rand) |
| `04` | `CONV_04_Drive_Sprocket_12T` | `1` | **PETG** | 12T drivhjul (`Ø8,16 +0,15/-0,05`, `2× DIN 916 M3×8`) |
| `05` | `CONV_05_Idler_Sprocket_12T` | `1` | **PETG** | 12T medløberhjul (`1× DIN 916 M3×8`) |
| `06` | `CONV_06_Chain_Link` | `44 (+2)` | PLA+ / PETG | Kædeled (`p = 15,0 mm`, `64` v. 450 mm / `84` v. 600 mm) |
| `07` | `CONV_07_Sensor_Gantry` | `1` | PLA+ | Støtteløs sensorportal (`25,0 mm C-C`, `37,5 mm` styr) |
| `08` | `CONV_08_Encoder_Wheel_20Slot` | `1` | PLA+ | 20-slids encoderskive (`9,0 mm/spalte`) |
| `09` | `CONV_09_Electronics_Box_ESP32` | `1` | **PETG** | 4-zone styreboks under `2020 V-Slot` |
| `10` | `CONV_10_Sorting_Chute_End` | `1` | PLA+ | `22°` udløbssliske (`45,6 mm` lysning) |
| `11` | `CONV_11_Support_Leg_x2` | `2` | PLA+ | Støtteben (`VSLOT_Z = 56,0`, `DECK_Z = 82,0`) |
| `12` | `CONV_12_Workpiece_Puck_35mm` | `5` | **Mat PLA** | Ø35×18 mm puck m. `M601 Z=17,20` kulstofstål-skive |
| `13` | `CONV_13_Electronics_Box_Lid` | `1` | PLA+ | Ventileret styreboks-låg |
| `14` | `CONV_14_Tensioner_Slider_x2` | `2` | **PETG** | `608ZZ` strammerslæder (`Ø22,15 ±0,10`, `2,325 mm` vægge — PETG mod krybning) |

## 2. Standard-befæstelse (300 mm basis-kit: `58` skruer · `19` møtrikker · `20` T-møtrikker)

- **V-Slot:** `20× ISO 4762 M4×10` + `20× Series-20 M4 T-møtrikker`
- **Struktur / Halvlasker / Motor / Sliske:** `8× ISO 4762 M4×12` + `8× ISO 4032 M4` møtrikker
- **Strammere:** `2× ISO 4762 M3×16` + `2× ISO 4032 M3` møtrikker
- **NEMA 17:** `4× ISO 4762 M3×10`
- **FC-03 & Låg:** `5× ISO 4762 M3×8` + `5× ISO 4032 M3` møtrikker
- **PCB-boringer & 608ZZ-sikring:** `13× ISO 4762 M3×6` + `3× Ø12×0,8 mm` skiver
- **Pinolskruer:** `3× DIN 916 M3×8` + `1× DIN 916 M3×6` + `4× ISO 4032 M3` møtrikker
- **RGB-sensor:** `2× ISO 4762 M2,5×6`
- **Aksler, lejer & stifter:** `2× Ø8,0×95,0 mm` AISI 304 aksler, `44 (+2) × Ø2,0×47,6 mm` AISI 304 stifter, `4× 608ZZ`, `2× DIN 705 A8`, `2× Ø8×11×1,5 mm` shims, `5× DIN 9021 M6` kulstofstål-skiver.

*(Ved **450 mm** tilføjes `+4× M4×12`, `+4× M4 møt.`, `+4× M4×10`, `+4× M4 T-møt.` -> **66 skruer / 23 møt. / 24 T**; ved **600 mm** det dobbelte -> **74 skruer / 27 møt. / 28 T**. Angivelsen `44 (+2)` betyder **44 monterede** + **2 reservedele**.)*

## 3. Samlet Indkøbsstrategi (1–2 pakker — minimal fragt!)

Alle priser i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) er opgjort som proportional klassesæt-andel ved 10+ sæt (verificeret `2026-11-24`). For at minimere fragtomkostninger anbefales én af disse to samlede kurve:

- **Spor A — 1 Samlet Pakke (Fri fragt til DK > €39):** [**Amazon.de**](https://www.amazon.de) — dækker motor, kobling, lejer, sensorer, ESP32, TMC2209, LM2596S, 2020-profiler, T-møtrikker, stifter og skruer i én ordre.
- **Spor B — 2 Samlede Pakker (Nordisk / AAMS EAN-faktura):**
  1. **Elektronik, motor & sensorer:** [**Electrokit.com**](https://www.electrokit.com) eller [**BerryBase.de**](https://www.berrybase.de).
  2. **2020 V-Slot, aksler, lejer & skruer:** [**3DEksperten.dk**](https://3deksperten.dk) (2020/T-møtrikker/608ZZ) + [**RS Online DK**](https://dk.rs-online.com) (EAN-faktura på aksler, `DIN 705`, stifter & skruer).

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Direkte links (1–2 samlede butikker) |
| :--- | :--- | :--- | :--- |
| **Stepper-motor** | `NEMA 17 17HS4401` (`40 mm` hus, `1,7 A`, `Ø5×24 mm`) | Skal have `40 mm` længde og `24 mm` aksel | [Amazon.de](https://www.amazon.de/s?k=17HS4401+NEMA+17) · [Electrokit](https://www.electrokit.com/en/search?s=NEMA+17) · [3DEksperten](https://3deksperten.dk/search?q=NEMA+17) |
| **Akselkobling** | `5x8 mm flexible shaft coupler OD19 L25` (alu) | Skal være `Ø19 × 25 mm` (passer i `CONV_03`) | [Amazon.de](https://www.amazon.de/s?k=5x8mm+Wellenkupplung+19x25) · [3DEksperten](https://3deksperten.dk/search?q=kobling+5mm+8mm) |
| **Alu-profiler & T-møt.** | `2020 V-Slot` (`L = 188/338/488 mm`) + `Series-20 M4 T-nuts` | **V-Slot** (ikke B-type 6 mm) | [Amazon.de](https://www.amazon.de/s?k=2020+V-Slot+Aluminium+Profil+M4+Nutenstein) · [Motedis](https://www.motedis.com) · [3DEksperten](https://3deksperten.dk/search?q=2020+T-nut) |
| **Kuglelejer** | `608ZZ` (`8 × 22 × 7 mm`, stålskjold) | Standard skate-leje, `4 stk.` pr. maskine | [Amazon.de](https://www.amazon.de/s?k=608ZZ+Kugellager) · [3DEksperten](https://3deksperten.dk/search?q=608ZZ) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=608ZZ) |
| **Stopringe & shims** | `DIN 705 A8` (`Ø8×16×8 mm`) + `Ø8×11×1,5 mm` shim | `2×` stopring + `2×` afstandsshim mod `608ZZ` | [Amazon.de](https://www.amazon.de/s?k=DIN+705+A8+Stellring+8mm) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=DIN+705+8mm) |
| **Aksler & stifter** | `Ø8,0×95 mm AISI 304` + `DIN 7 Ø2,0×47,6 mm` (`44+2`) | Runde `Ø8` aksler (ingen D-slibning krævet) | [Amazon.de (Ø8)](https://www.amazon.de/s?k=8mm+Edelstahl+Rundstahl+100mm) · [Amazon.de (Ø2 stifter)](https://www.amazon.de/s?k=2mm+Zylinderstifte+50mm+Edelstahl) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=dowel+pin+2mm) |
| **Induktiv sensor** | `LJ12A3-4-Z/BX` (`M12`, `4 mm Sn`, **NPN NO**, `6–36 V`) | **SKAL være `BX` (NPN NO)** + `10 kΩ` + **Schottky `BAT85`/`1N5819`** | [Amazon.de](https://www.amazon.de/s?k=LJ12A3-4-Z%2FBX) · [Electrokit](https://www.electrokit.com/en/search?s=LJ12A3) |
| **Farvesensor** | `TCS34725` breakout (`20,32×20,32 mm`, I²C `0x29`) | Standard Adafruit-footprint (`2× M2,5×6`) | [Amazon.de](https://www.amazon.de/s?k=TCS34725+RGB+Sensor) · [BerryBase](https://www.berrybase.de/search?search=TCS34725) · [Electrokit](https://www.electrokit.com/en/search?s=TCS34725) |
| **Optisk gaffel** | `FC-03` / `LM393` optisk speed-sensor (`3,3–5 V`) | Forsyn fra **`3,3 V`** (så `DO` er `3,3 V`-sikker) | [Amazon.de](https://www.amazon.de/s?k=FC-03+LM393+speed+sensor) · [Electrokit](https://www.electrokit.com/en/search?s=LM393+optical) |
| **Styring & driver** | `ESP32 DevKit V1` + `TMC2209 v1.2` + `LM2596S` | Køleprofil på `TMC2209`; kalibrér `LM2596S` til `5,00 V`! | [Amazon.de (TMC2209)](https://www.amazon.de/s?k=TMC2209+v1.2+ESP32+LM2596S) · [BerryBase](https://www.berrybase.de/search?search=TMC2209) · [Electrokit](https://www.electrokit.com/en/search?s=TMC2209) |
| **Puck-skiver** | `DIN 9021 M6` (`Ø18 × 1,6 mm`) **forzinket kulstofstål** | **IKKE A2/A4 rustfri stål** (halverer M12-rækkevidde!) | [Amazon.de](https://www.amazon.de/s?k=DIN+9021+M6+verzinkt+Stahl) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=DIN+9021+M6+zinc) |
| **Forbrugsdele & skruer** | `2× WAGO 221-415` (5-polet), `BAT85`/`1N5819` Schottky, `10 kΩ`, `ISO 4762 M3/M4` | `22 AWG` (motor/power) + `26 AWG` (sensorer/I²C) | [Amazon.de (M3/M4 sæt)](https://www.amazon.de/s?k=M3+M4+Zylinderschrauben+DIN+912+Set) · [Electrokit](https://www.electrokit.com/en/search?s=WAGO+221-415) |
