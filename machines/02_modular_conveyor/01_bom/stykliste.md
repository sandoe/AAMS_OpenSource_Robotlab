# Stykliste & Komponentoversigt — AAMS Modulært Kæde-Transportbånd (Rev L1)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(300 mm basis-kit klassesæt-andel: **329,60 kr. ekskl. moms / 412,00 kr. inkl. moms**; studenter-genbrug: **136,00 kr. ekskl. moms / 170,00 kr. inkl. moms**)*.

## 1. 3D-Printede dele (`300 mm` MK4/Bambu/Creality basis-kit)

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| `01A/B` | `CONV_01A` + `CONV_01B_Frame_Side_L` | `1 + 1` | **PETG** | Venstre for-/bagvange m. dyb Z-halvlaske (`|Y| ≥ 24,65 mm`) & M4-lommer |
| `02A/B` | `CONV_02A` + `CONV_02B_Frame_Side_R` | `1 + 1` | **PETG** | Højre for-/bagvange m. `FC-03` konsol & ydre lejeholdere |
| `01M/02M` | `CONV_01M` + `CONV_02M_Mid_150mm` | `0 / 1 / 2 sæt` | **PETG** | +150 mm forlængermoduler til `450` / `600 mm` (`Plade 6`) |
| `03` | `CONV_03_Motor_Mount` | `1` | **PETG** | NEMA 17 hus (`6,5 mm` flange, `608ZZ`-rand, `41,0 mm` standoff) |
| `04` | `CONV_04_Drive_Sprocket_12T` | `1` | **PETG** | 12T drivhjul (`Ø8,16`, `2× DIN 916 M3×8` + koaksiale indstøbte `M3` møtrikker) |
| `05` | `CONV_05_Idler_Sprocket_12T` | `1` | **PETG** | 12T medløberhjul (`2× DIN 916 M3×8` + koaksiale indstøbte `M3` møtrikker) |
| `06` | `CONV_06_Chain_Link` | `44 (+2)` | **PETG** | Kædeled (`p = 15,0 mm`, `Ø6,06` øje, `Ø1,95`/`Ø2,36` rund boring, `+Y` endestop; `64` v. 450 / `84` v. 600) |
| `07` | `CONV_07_Sensor_Gantry` | `1` | **PETG** | Støtteløs sensorportal (`Z ∈ [-43,5, +64,0]`, tvillinge side-ribber, `25,0 mm C-C`, `37,5 mm` styr) |
| `08` | `CONV_08_Encoder_Wheel_20Slot` | `1` | **PETG** | 20-slids encoderskive (`9,0 mm/spalte`, `1× DIN 916 M3×6` + indstøbt `M3` møtrik) |
| `09` | `CONV_09_Electronics_Box_ESP32` | `1` | **PETG** | 4-zone styreboks under `2020 V-Slot` (ESP32, W5500, LM2596S, TMC2209) |
| `10` | `CONV_10_Sorting_Chute_End` | `1` | **PETG** | `22°` udløbssliske (`45,6 mm` lysning, `>1,45 mm` fri af kæde) |
| `11` | `CONV_11_Support_Leg_x2` | `2` | **PETG** | Støtteben (`VSLOT_Z = 56,0`, `DECK_Z = 82,0`, `4× M4` bordhuller) |
| `12` | `CONV_12_Workpiece_Puck_35mm` | `5` | **Mat PLA** | Ø35×18 mm puck m. `M601 Z=17,20` kulstofstål-skive |
| `13` | `CONV_13_Electronics_Box_Lid` | `1` | **PETG** | Ventileret styreboks-låg m. integrerede returkæde-glideskinner |
| `14` | `CONV_14_Tensioner_Slider_x2` | `2` | **PETG** | `608ZZ` trækslæder (`Ø22,15`, `3,425 mm` væg, `M3×16` trækskrue `[-1,0, +2,5] mm`) |
| `15` | `CONV_15_Cross_Brace_x2` | `2` | **PETG** | Hex-låsende tværstivere mellem sidevanger `CONV_01/02` (`X = 65 & 176 mm`, `Z = 82,0 mm`, `14,0 × 63,6 × 9,8 mm`, `0` skruer i std.-kit; `2× M4`-lommer til `HD_05`) |

## 2. Standard-befæstelse (`300 mm` basis-kit: `59` skruer · `20` møtrikker · `20` T-møtrikker)

- **V-Slot:** `20× ISO 4762 M4×10` (`8×` vange-skinner + `4×` el-boks + `4×` ben + `4×` sensorportal `CONV_07`) + `20× Series-20 M4 T-møtrikker`
- **Struktur / Halvlasker / Motor / Sliske:** `8× ISO 4762 M4×12` + `8× ISO 4032 M4` møtrikker
- **Strammere:** `2× ISO 4762 M3×16` + `2× ISO 4032 M3` møtrikker *(vandring `[-1,0, +2,5] mm`, ingen fjedre)*
- **NEMA 17:** `4× ISO 4762 M3×10`
- **FC-03 & Låg:** `5× ISO 4762 M3×8` + `5× ISO 4032 M3` møtrikker
- **PCB-boringer & 608ZZ-sikring:** `13× ISO 4762 M3×6` + `1× Ø12×0,8 mm` skive *(Drive R)* + `2× M4 fender-skiver (4,3×20×1,25 mm)` *(Idler L/R v. `z=+18,0 mm`)*
- **Pinolskruer (metal-gevind):** `4× DIN 916 M3×8` (`2× CONV_04` + `2× CONV_05`) + `1× DIN 916 M3×6` (`CONV_08`) + `5× ISO 4032 M3` indstøbte møtrikker
- **RGB-sensor:** `2× ISO 4762 M2,5×6`
- **Aksler, lejer & stifter:** `2× Ø8,0×95,0 mm` AISI 304 aksler, `44 (+2) × Ø2,0×45,0 mm` AISI 304 stifter, `4× 608ZZ`, `2× DIN 705 A8`, `2× Ø8×11×1,5 mm` shims, `5× DIN 9021 M6` kulstofstål-skiver.

*(Ved **450 mm** tilføjes `+4× M4×12`, `+4× M4 møt.`, `+4× M4×10`, `+4× M4 T-møt.` $\rightarrow$ **67 skruer / 24 møt. / 24 T**; ved **600 mm** det dobbelte $\rightarrow$ **75 skruer / 28 møt. / 28 T**. Angivelsen `44 (+2)` betyder **44 monterede** + **2 reservedele**.)*

## 3. Valgfrie Udvidelser (`Heavy-Duty 3:1` · `MG996R Diverter` · `W5500 LAN`)

- **Heavy-Duty 3:1 Geared Kit (`3–5 kg`, nettotillæg `+145,00 kr.` komplet / `+99,00 kr.` studenter inkl. moms):** `CONV_HD_01..06` (PETG, `Pakke2_HeavyDuty_Plade1/2/3A/3B`, 100 % lukket 2-delt gearkasse ved `X = 0`: `HD_01` inderskal + `HD_06` yderskal/motorplade, `m = 1,25`, `17T : 51T = 3,00 : 1`, `C = 42,50 mm`, `Bull OD = 66,25 mm` under båndhøjde), `1× Ø8,0×125,0 mm` AISI 304 drivaksel (med **`0,50 mm` filet D-flade / `7,50 mm` tværmål** over `Y ∈ [-56, -44] mm` under `HD_03`), `1× ekstra 608ZZ` yderleje (i `HD_06` — dobbelt-lejret drivaksel på begge sider af `51T`-hjulet!), `44 (+2) × Ø3,0×45,0 mm` AISI 304 kædestifter (`64+2` v. 450 / `84+2` v. 600; `+1/2× HD Plade 3B`, FDM-kompenseret `Ø3,04 mm` CAD yderøje $\rightarrow$ ca. `Ø2,95 mm` printet klemgreb + `0,80 mm` blindt `+Y` endestop), `2× ISO 4762 M4×20` (`HD_01` $\rightarrow$ `CONV_01` vange), `4× ISO 4762 M3×10` (`HD_06` `6,0 mm` flange $\rightarrow$ NEMA 17, genbruger standard M3×10!), `4× ISO 4762 M3×16` + `4× ISO 4032 M3` møtrikker (`HD_06` $\rightarrow$ `HD_01` lukket gearkassehus), `1× DIN 916 M3×6` + `1× ISO 4032 M3` møtrik (`HD_02` 17T pinion midt på `15,0 mm` NEMA 17 D-flade), `2× DIN 916 M3×8` + `2× ISO 4032 M3` møtrikker (`HD_03` 51T bull gear mod `0,50 mm` D-flade), `4× ISO 4762 M4×20` + `4× ISO 4032 M4` møtrikker (`HD_05` $\rightarrow$ `CONV_15`). *(Bemærk: ved HD monteres standard `CONV_03 + 2× M4×12`, `5×8 mm` kobling, `1× Ø8×95 mm` foraksel, `44× CONV_06` og `Ø2×45 mm` stifter **ikke** — se `samleguide_heavy_duty.pdf`.)*
- **MG996R Aktiv Sorterings-Diverter (`CONV_OPT_05a/b/c`, `+109,00 kr.` komplet / `+85,00 kr.` studenter inkl. moms):** `MG996R` metalgears-servo (forsynet fra **separat `6,0 V / 3 A` DC-DC buck converter** m. fælles `GND` + `2× ekstra WAGO 221-415` klemmer ved HD+Diverter) + standard **25T aluminium skivehorn (`Ø25 × 3,0 mm`, BCD `r = 7,0 mm`)** boltet gennem armens top med `2× ISO 4762 M3×20`, `4× ISO 4762 M3×12` + `4× ISO 4032 M3` møtrikker (`MG996R` $\rightarrow$ `OPT_05a`, møtrikker på undersiden af servoørerne holdes m. `5,5 mm` nøgle), `2× ISO 4762 M4×8` (`05a`, forsænket bag servo) + `2× ISO 4762 M4×10` (`05c`) + `4× M4 T-nuts` (til `2020 V-Slot`).
- **W5500 SPI-LAN (v1.1 / 3. sem. Ethernet):** Valgfrit modul (`+49,00 kr.` komplet / `+35,00 kr.` studenter inkl. moms) monteret i `Zone 2` med `4× M3×6`.

## 4. Samlet Indkøbsstrategi (1–2 pakker — minimal fragt!)

Alle priser i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) er opgjort som proportional klassesæt-andel ved 10+ sæt (verificeret `2026-11-30`). For at minimere fragtomkostninger anbefales én af disse to samlede kurve:

- **Spor A — 1 Samlet Pakke (Fri fragt til DK > €39):** [**Amazon.de**](https://www.amazon.de) — dækker motor, kobling, lejer, sensorer, ESP32, TMC2209, LM2596S, 2020-profiler, T-møtrikker, stifter og skruer i én ordre.
- **Spor B — 2 Samlede Pakker (Nordisk / AAMS EAN-faktura):**
  1. **Elektronik, motor & sensorer:** [**Electrokit.com**](https://www.electrokit.com) eller [**BerryBase.de**](https://www.berrybase.de).
  2. **2020 V-Slot, aksler, lejer & skruer:** [**3DEksperten.dk**](https://3deksperten.dk) (2020/T-møtrikker/608ZZ) + [**RS Online DK**](https://dk.rs-online.com) (EAN-faktura på aksler, `DIN 705`, stifter & skruer).

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Direkte links (1–2 samlede butikker) |
| :--- | :--- | :--- | :--- |
| **Stepper-motor** | `NEMA 17 17HS4401` (`40 mm` hus, `1,7 A`, `Ø5×24 mm`) | Skal have `40 mm` længde og `24 mm` aksel | [Amazon.de](https://www.amazon.de/s?k=17HS4401+NEMA+17) · [Electrokit](https://www.electrokit.com/en/search?s=NEMA+17) · [3DEksperten](https://3deksperten.dk/search?q=NEMA+17) |
| **Akselkobling** | `5x8 mm flexible shaft coupler OD19 L25` (alu) | Skal være `Ø19 × 25 mm` (passer i `CONV_03`) | [Amazon.de](https://www.amazon.de/s?k=5x8mm+Wellenkupplung+19x25) · [3DEksperten](https://3deksperten.dk/search?q=kobling+5mm+8mm) |
| **Alu-profiler & T-møt.** | `2020 V-Slot` (`L = 188/338/488 mm`) + `Series-20 M4 T-nuts` | **V-Slot** (ikke B-type 6 mm) | [Amazon.de](https://www.amazon.de/s?k=2020+V-Slot+Aluminium+Profil+M4+Nutenstein) · [Motedis](https://www.motedis.com) · [3DEksperten](https://3deksperten.dk/search?q=2020+T-nut) |
| **Kuglelejer** | `608ZZ` (`8 × 22 × 7 mm`, stålskjold) | Standard skate-leje, `4 stk.` (`5` v. HD) pr. maskine | [Amazon.de](https://www.amazon.de/s?k=608ZZ+Kugellager) · [3DEksperten](https://3deksperten.dk/search?q=608ZZ) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=608ZZ) |
| **Stopringe, shims & skiver** | `DIN 705 A8` (`Ø8×16×8 mm`), `Ø8×11×1,5 mm` shim, `M4 fender Ø20` | `2×` stopring + `2×` shim + `1× Ø12` + `2× Ø20×1,25 mm` | [Amazon.de](https://www.amazon.de/s?k=DIN+705+A8+Stellring+8mm) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=DIN+705+8mm) |
| **Aksler & stifter** | `Ø8,0×95 mm` (`HD: Ø8,0×125 mm`) AISI 304 + `DIN 7 Ø2,0×45,0` (`HD: Ø3,0×45,0 mm`) | Runde `Ø8` aksler (`0,5 mm` D-flade på HD `125 mm`); `45,0 mm` stifter! | [Amazon.de (Ø8)](https://www.amazon.de/s?k=8mm+Edelstahl+Rundstahl+125mm) · [Amazon.de (Ø2/Ø3 stifter)](https://www.amazon.de/s?k=3mm+Zylinderstifte+45mm+Edelstahl) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=dowel+pin+3mm+45mm) |
| **Induktiv sensor** | `LJ12A3-4-Z/BX` (`M12`, `4 mm Sn`, **NPN NO**, `6–36 V`) | **SKAL være `BX` (NPN NO)** + `10 kΩ` + **Schottky `BAT85`/`1N5819`** | [Amazon.de](https://www.amazon.de/s?k=LJ12A3-4-Z%2FBX) · [Electrokit](https://www.electrokit.com/en/search?s=LJ12A3) |
| **Farvesensor** | `TCS34725` breakout (`20,32×20,32 mm`, I²C `0x29`) | Standard Adafruit-footprint (`2× M2,5×6`) | [Amazon.de](https://www.amazon.de/s?k=TCS34725+RGB+Sensor) · [BerryBase](https://www.berrybase.de/search?search=TCS34725) · [Electrokit](https://www.electrokit.com/en/search?s=TCS34725) |
| **Optisk gaffel** | `FC-03` / `LM393` optisk speed-sensor (`3,3–5 V`) | Forsyn fra **`3,3 V`** (så `DO` er `3,3 V`-sikker) | [Amazon.de](https://www.amazon.de/s?k=FC-03+LM393+speed+sensor) · [Electrokit](https://www.electrokit.com/en/search?s=LM393+optical) |
| **Styring & driver** | `ESP32 DevKit V1` + `TMC2209 v1.2` + `LM2596S` | Køleprofil på `TMC2209`; kalibrér `LM2596S` til `5,00 V`! | [Amazon.de (TMC2209)](https://www.amazon.de/s?k=TMC2209+v1.2+ESP32+LM2596S) · [BerryBase](https://www.berrybase.de/search?search=TMC2209) · [Electrokit](https://www.electrokit.com/en/search?s=TMC2209) |
| **Puck-skiver** | `DIN 9021 M6` (`Ø18 × 1,6 mm`) **forzinket kulstofstål** | **IKKE A2/A4 rustfri stål** (halverer M12-rækkevidde!) | [Amazon.de](https://www.amazon.de/s?k=DIN+9021+M6+verzinkt+Stahl) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=DIN+9021+M6+zinc) |
| **Diverter (tilvalg)** | `MG996R` + `25T Alu Disc Horn Ø25×3 (r=7)` + `6V/3A Buck` | Separat `6,0 V / 3 A` DC-DC buck + fælles `GND` (aldrig ESP32 5V!) | [Amazon.de (MG996R+25T)](https://www.amazon.de/s?k=MG996R+25T+Aluminium+Servohorn) · [BitByg](https://bitbyg.dk/search?q=MG996R) |
| **Forbrugsdele, el & skruer** | `WAGO 221-415` (2 stk. std / 4 stk. m. Div.), `100 µF` (≥35V), `3A/5A` sikring, hovedafbryder, NC/NO knapper, `BAT85`, `10 kΩ`, `15× strips`, `ISO 4762`, `DIN 916` | `20 AWG` (hovedstrøm) + `22 AWG` (grene) + `26 AWG` (sensorer/I²C) | [Amazon.de (M3/M4 sæt)](https://www.amazon.de/s?k=M3+M4+Zylinderschrauben+DIN+912+Set) · [Electrokit](https://www.electrokit.com/en/search?s=WAGO+221-415) |
