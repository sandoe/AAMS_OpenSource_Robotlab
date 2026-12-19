# Stykliste & dansk sourcing — AAMS 6-DOF Rinnegan Robotarm & Mimic Master (Rev J)

Komplet prisliste: [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(vejledende, DKK inkl. moms: Model 1 Lab-Standard **1515 kr.** / Model 2 Budget **1039 kr.**; priser skal verificeres hos leverandør)*.

## 1. 3D-printede dele (27 STL + 2 valgfri add-ons · **PETG** · 674,69 g slicet inkl. snug support)

| Gruppe | Dele (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :--- | :--- | :---: | :--- | :--- |
| **Base & Skuffe** | `MB1`, `MB1R`, `MB2`, `MB3`, `MB4` | `5` | PLA+ (**PETG** `MB2`) | Basechassis, Ø60 drejekrans, universal elektronikskuffe & frontgitter |
| **Drejetårn & Fødder** | `B1`, `B2`, `S1`, `S2`, `NS1`, `NS2` | `6` | **PETG** (`B1/B2`) / PLA+ | Skuldertårn m. Size-L Rinnegan, `6704ZZ`/`625ZZ` & udsvingbare støttefødder |
| **Overarm (L1=90 mm)** | `M1`, `M2` | `2` | **PETG** | Overarms-links m. `2× Size-L` Rinnegan, `625ZZ`/`6704ZZ` & `20×20` V-Slot huller |
| **Underarm & Håndled** | `F1`, `F2`, `J4_RINNEGAN_ROLL`, `J5_RINNEGAN_WRIST`, `J6_QUICK_CHANGE` | `5` | PLA+ / PETG | Gearløs underarm, Size-S J4/J5/J6 håndled & Quarter-Turn bajonetflange |
| **Quick-Change Griber** | `G1`, `G2`, `G3`, `G4` | `4` | PETG | Bajonet-griberhus m. captive M3-møtrik, `M3×10` lås (≥ 2,0 mm indgreb) & Scotch-Yoke kæber |
| **4-DOF Mimic Master** | `POT_B`, `POT_RB`, `POT_MA_2`, `POT_FA`, `POT_G` | `5` | PLA+ | Fysisk 4-DOF potentiometer master-robot + griber-trykknap |

## 2. Samlet Indkøbsstrategi (1–2 pakker — minimal fragt!)

Kun danske leverandører: **bitbyg.dk** (skruer/mekanik), **3deksperten.dk** (servoer, lejer, filament), **dk.rs-online.com** (elektronik, lejer, stålkugler).


| Komponent | Standard | Krav | Leverandør |
| :--- | :--- | :--- | :--- |
| **Servo `J1/J2/J3`** | `3× DS3218` 20 kg·cm | Dimensioneret i `calc_strength.py` (70 % kapacitet) | [3deksperten.dk](https://3deksperten.dk/) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=DS3218) |
| **Servo `J4/J5`** | `2× TowerPro MG92B` digital metalgear 13,8 g (116 kr/stk. = **232 kr**) | 3,5 kg·cm @ **6,0 V** (3,1 @ 5,0 V); SF J4 1,99 / J5 1,68 ved 6,0 V — **J5 = 1,49 ved 5,0 V (< 1,50) ⇒ 6,0 V servo-skinne er et krav** | [modelhobbyshop.dk](https://www.modelhobbyshop.dk/products/mg92b-digital-servo-13-8-gram-med-metalgear) |
| **Servo `J6/G1`** | `2× MG90S` metalgear (1,8 kg·cm) | SF J6 8,06 / G1 7,24 (se 04_calculations) | [3deksperten.dk](https://3deksperten.dk/) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=MG90S) |
| **Lejer** | `2× 6704ZZ` (B2/F2) + `2× 625ZZ` (M1) | 625ZZ bæres af stålbolt | [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=6704ZZ) · [3deksperten.dk](https://3deksperten.dk/) |
| **J2/J3 momentkobling** | `2× M5×16 ISO 4762 8.8` + `2× ISO 4032 M5` møtrik | Ø5,1 hul + sekskantlomme AF 8,3 mm | [bitbyg.dk](https://www.bitbyg.dk/) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=ISO+4762+M5) |
| **G1 bajonetlås** | `M3×10 ISO 4762` + `M3` møtrik | Captive lomme 5,75 AF × 2,8 mm | [bitbyg.dk](https://www.bitbyg.dk/) |
| **Øvrige skruer** | `M4×12`, `M3×6/8/12/20`, `M2×8/M2×10` selvskærende, `ISO 7091` | M2×10 i G2/retainer, M2×8 horn-skruer J4/J6; M3×8 horn-skruer J2/J3 (Ø3,0 gevindhul i M2) | [bitbyg.dk](https://www.bitbyg.dk/) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=ISO+4762+M3) |
| **Stålkugler** | `Ø2,8` / `Ø3,0 mm` G10 | 12 pr. Size-S led | [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=steel+ball+3mm) |
| **Elektronik** | `ESP32-DevKitC`, `PCA9685`, **6,0 V / 8 A PSU**, `1000 µF`, `4× WH148` | **6,0 V direkte til PCA9685 V+** (ikke gennem 3 A LM2596S). ESP32 forsynes separat via 5,0 V USB-C m. fælles GND | [dk.rs-online.com](https://dk.rs-online.com/) |
| **Filament** | PETG, 674,69 g slicet (210,21/171,04/194,96/53,90/44,58 g) | Inkl. snug support | [3deksperten.dk](https://3deksperten.dk/) |
