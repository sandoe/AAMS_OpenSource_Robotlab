# Stykliste & EU-Sourcingguide — AAMS 6-DOF Rinnegan Robotarm & Mimic Master (Rev I)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(Model 1 Lab-Standard m. `DS3218` + `PCA9685` + `6704ZZ`: **683,20 kr. ekskl. moms / 854,00 kr. inkl. moms**; Model 2 Studenter-Budget: **182,40 kr. ekskl. moms / 228,00 kr. inkl. moms**)*.

## 1. 3D-Printede dele (27 unikke modeller / ~362 g PLA+ & PETG)

| Gruppe | Dele (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :--- | :--- | :---: | :--- | :--- |
| **Base & Skuffe** | `MB1`, `MB1R`, `MB2`, `MB3`, `MB4` | `5` | PLA+ (**PETG** `MB2`) | Basechassis, Ø60 drejekrans, universal elektronikskuffe & frontgitter |
| **Drejetårn & Fødder** | `B1`, `B2`, `S1`, `S2`, `NS1`, `NS2` | `6` | **PETG** (`B1/B2`) / PLA+ | Skuldertårn m. Size-L Rinnegan, `6704ZZ`/`625ZZ` & udsvingbare støttefødder |
| **Overarm (L1=90 mm)** | `M1`, `M2` | `2` | **PETG** | Overarms-links m. `2× Size-L` Rinnegan, `625ZZ`/`6704ZZ` & `20×20` V-Slot huller |
| **Underarm & Håndled** | `F1`, `F2`, `J4_RINNEGAN_ROLL`, `J5_RINNEGAN_WRIST`, `J6_QUICK_CHANGE` | `5` | PLA+ / PETG | Gearløs underarm, Size-S J4/J5/J6 håndled & Quarter-Turn bajonetflange |
| **Quick-Change Griber** | `G1`, `G2`, `G3`, `G4` | `4` | PLA+ | Bajonet-griberhus m. `M3×6` radial sikring & Scotch-Yoke parallelkæber |
| **4-DOF Mimic Master** | `POT_B`, `POT_RB`, `POT_MA_2`, `POT_FA`, `POT_G` | `5` | PLA+ | Fysisk 4-DOF potentiometer master-robot + griber-trykknap |

## 2. Samlet Indkøbsstrategi (1–2 pakker — minimal fragt!)

For at undgå fragt fra 6–7 forskellige webshops anbefales én af disse to samlede kurve:

- **Spor A — 1 Samlet Pakke (Billigst / Fri fragt til DK > €39):** [**Amazon.de**](https://www.amazon.de) — dækker **100 % af delene** (servoer, ESP32, PCA9685, PSU, 6704ZZ/625ZZ, stålkugler, WH148 og M3/M4-skruesæt) i én samlet forsendelse.
- **Spor B — 2 Samlede Pakker (Nordisk / AAMS EAN-faktura):**
  1. **Elektronik, servoer & potmetre:** [**Electrokit.com**](https://www.electrokit.com) (SE, 1–2 dages levering til Aarhus) eller [**BerryBase.de**](https://www.berrybase.de).
  2. **Lejer, kromstålkugler & skruer:** [**RS Online DK**](https://dk.rs-online.com) (EAN-faktura, samlet mekanikpakke).

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Direkte links (1–2 samlede butikker) |
| :--- | :--- | :--- | :--- |
| **Skulderservo (`J2`)** | `DS3218` `20 kg·cm` Digital Metal-Gear (`180°`, `25T`) | Anbefales til `J2` pga. løftemoment (Model 2 bruger `MG996R`) | [Amazon.de](https://www.amazon.de/s?k=DS3218+20kg+servo+180) · [BerryBase](https://www.berrybase.de/search?search=DS3218) |
| **Standard-servoer (`J1/J3`)** | `MG996R` Metal-Gear (`180°`, `25T` alu-horn) | `2 stk.` (+1 reserve i Model 1; `4-pack` i Model 2) | [Amazon.de](https://www.amazon.de/s?k=MG996R+metal+gear+servo+25T) · [Electrokit](https://www.electrokit.com/en/search?s=MG996R) |
| **Mikro-servoer (`J4/J5/J6/G1`)** | `MG90S` (metalgear) / `SG90` `9–14 g` mikro-servo | **`4 stk.`** — `MG90S` anbefales i håndled & griber | [Amazon.de](https://www.amazon.de/s?k=MG90S+micro+servo+metal+gear) · [Electrokit](https://www.electrokit.com/en/search?s=MG90S) |
| **Tyndrings-lejer (`J2/J3`)** | `2× 6704ZZ` (`20×27×4 mm`) + `2× 625ZZ` (`5×16×5 mm`) | `6704ZZ` i `B2/F2` (`-Z`), `625ZZ` i `M1` (`+Z`) | [Amazon.de (6704ZZ)](https://www.amazon.de/s?k=6704ZZ+20x27x4) · [Amazon.de (625ZZ)](https://www.amazon.de/s?k=625ZZ+5x16x5) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=6704ZZ) |
| **Rinnegan stålkugler** | `Ø2,8 mm` & `Ø3,0 mm` kromstålkugler (`G10`, AISI 52100) | `12× Ø2,8 mm` pr. Size-S håndled; `Ø3,0 mm` til Size-L | [Amazon.de](https://www.amazon.de/s?k=3mm+stahlkugeln+G10) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=steel+ball+3mm) |
| **ESP32 & PCA9685** | `ESP32-WROOM-32D DevKitC` + `PCA9685` (`I²C 0x40`) | Separat `5–6 V / 6–8 A` servo-PSU + `1000 µF` + fælles `GND` | [Amazon.de](https://www.amazon.de/s?k=ESP32+DevKit+PCA9685) · [Electrokit](https://www.electrokit.com/en/search?s=PCA9685) · [BerryBase](https://www.berrybase.de/search?search=PCA9685) |
| **Buck & Servo-PSU** | `LM2596S` DC-DC buck + `5 V 8 A` (el. `6 V 6 A`) SELV PSU | Kalibrér `LM2596S` til **`5,00 V DC`** FØR ESP32 tilsluttes! | [Amazon.de (PSU)](https://www.amazon.de/s?k=5V+8A+Netzteil+DC) · [Amazon.de (LM2596S)](https://www.amazon.de/s?k=LM2596S+Buck) · [Elektronik-Lavpris](https://elektronik-lavpris.dk/catalogsearch/result/?q=LM2596) |
| **Mimic Master** | `4× WH148 B10K` lineære potmetre + `12×12×7,3 mm` knap | **Kun `3,3 V`** på `WH148` (`ADC1 GPIO 32–35` & `GPIO 25`) | [Amazon.de](https://www.amazon.de/s?k=WH148+B10K+potentiometer) · [Electrokit](https://www.electrokit.com/en/search?s=WH148+10k) |
| **Skruer, stifter & skiver** | `ISO 4762 M3×6/8/10/12/20` + `M4×10` + `M2,5×6` + `ISO 7091` | Radial `M3×6` i `G1` låser `J6` Quarter-Turn bajonetten | [Amazon.de (M3 sæt)](https://www.amazon.de/s?k=M3+Zylinderschrauben+DIN+912+Set) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=ISO+4762+M3) |
