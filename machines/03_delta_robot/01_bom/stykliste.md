# Stykliste & EU-Sourcingguide — AAMS Clavel Delta Pick & Place Robot (Rev H)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(Lab-Standard inkl. 2020 alu + klassesæt-/MG996R-servoandel + `W5500`: **419,20 kr. ekskl. moms / 524,00 kr. inkl. moms**; Studenter-Budget m. printede søjler & genbrug: **174,40 kr. ekskl. moms / 218,00 kr. inkl. moms** — ved DK/EU-løssalg af `3× DS3218` ved ca. `115 kr./stk.` tillægges ca. `+210 kr.`)*.

## 1. 3D-Printede dele (11 unikke modeller / 21 printdele, ~465 g)

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| `01` | `DELTA_01_Top_Motor_Plate` (`01A`+`01B`) | `1` | PLA+ / PETG | Sekskantet topplade m. `3× MG996R` lommer & `3× 625ZZ` kontralejesæder |
| `02` | `DELTA_02_Base_Sorting_Tray` (`02A`+`02B`) | `1` | PLA+ | Bundramme m. `3× Ø36 mm` sorteringsbakker (Rød, Grøn, Blå) |
| `03` | `DELTA_03_Frame_Pillar_x3` *(valgfri)* | `3` | PLA+ | Printbar `20×20×350 mm` V-Slot søjle (anbefal `2020` alu-profiler til 350 mm højde!) |
| `04` | `DELTA_04_Bicep_Arm_x3` | `3` | **PETG** | Clavel overarm (`L = 90,0 mm`, `13×12 mm`, `Ø4,90 mm` `625ZZ`-tap) |
| `05` | `DELTA_05_Forearm_Rod_x6` | `6` | **PETG** / PLA+ | Parallelstang (`148,0 mm`, `Ø4,0×5,0 mm` lommer til `M3×5×4` smelteindsats) |
| `06` | `DELTA_06_End_Effector_Platform` | `1` | PLA+ | TCP-platform (`R_EFF = 32,0 mm`, `6× Ø12 mm` POS3-gafler) |
| `07` | `DELTA_07_Mini_Parallel_Gripper_Body` | `1` | PLA+ | `SG90` parallelgriber-hus m. T-not banelæber |
| `08` | `DELTA_08_Gripper_Fingers_L_R` | `2` | PLA+ | T-slot griberfingre m. Scotch-Yoke kulisse (`Ø35 mm` pucks) |
| `09` | `DELTA_09_Calibration_Jig` | `1` | PLA+ | 3-armet `0,00°` kalibreringslære (`R = 101,0 mm`) |
| `10` | `DELTA_10_Control_Box_Base` | `1` | **PETG** | Lukket 4-zone styreboks bag Søjle 1 (`ESP32`/`W5500`/`PCA9685`/`LM2596S`) |
| `11` | `DELTA_11_Control_Box_Lid` | `1` | PLA+ | Ventileret styreboks-låg m. `48×16 mm` `PCA9685`-vindue |

## 2. Standard-befæstelse (77 skruer · 42 møtrikker · 13 T-møtrikker · 12 smelteindsatse)

- **V-Slot søjler & boks (`DELTA_01/02/10`):** `19× ISO 4762 M4×10` + `13× Series-20 M4 T-møtrikker` + `6× ISO 4032 M4` møtrikker
- **POS3 kugleled i albuer & håndled:** `12× ISO 4762 M3×16` + `12× DIN 985 M3 Nyloc` + `12× ISO 4032 M3` kontramøtrikker + `12× M3×5×4 mm` messing smelteindsatse
- **MG996R skulderservoer:** `12× ISO 4762 M3×12` + `12× ISO 4032 M3` møtrikker + `3× M3` servo-centerbolte + `12× M2×6` hornskruer
- **Griber & elektronikboks-låg:** `8× ISO 4762 M3×10` (`4× DELTA_07` + `4× DELTA_11`) + `2× M2×6` (`SG90` ører) + `2× M2×8` (Scotch-Yoke stifter)
- **PCB-montering & kabelføring i `DELTA_10` / Søjle 1:** `10× ISO 4762 M3×6` + `20×` kabelstrips (`2,5×100 mm` til indbyggede `4,5×2,4 mm` øjer) + **`5×` kabelstrips (`2,5×150 mm` rundt om `2020`-søjlen)** + **`4×` 22 AWG JR/Futaba servo-forlængerkabler** (`2× 30 cm` til Arm 1/2, `1× 50 cm` til Arm 3, `1× 60 cm` til `SG90` via Arm 2)

## 3. Samlet Indkøbsstrategi (1–2 pakker — minimal fragt!)

For at undgå fragt fra mange forskellige webshops anbefales én af disse to samlede kurve:

- **Spor A — 1 Samlet Pakke (Billigst / Fri fragt til DK > €39):** [**Amazon.de**](https://www.amazon.de) — dækker **100 % af delene** (`MG996R`/`DS3218`, `SG90`/`MG90S`, `625ZZ`, `12× POS3`, `M3×5×4` smelteindsatse, `2020 V-Slot`, `ESP32`, `PCA9685`, `W5500`, `LM2596S` og `M3/M4`-skruer) i én ordre.
- **Spor B — 2 Samlede Pakker (Nordisk / AAMS EAN-faktura):**
  1. **Elektronik, servoer & W5500:** [**BerryBase.de**](https://www.berrybase.de) eller [**Electrokit.com**](https://www.electrokit.com).
  2. **2020 V-Slot, smelteindsatse, 625ZZ & POS3:** [**3DEksperten.dk**](https://3deksperten.dk) (2020/T-møtrikker/smelteindsatse/625ZZ) + [**RS Online DK**](https://dk.rs-online.com) (`POS3` & `ISO 4762` på EAN-faktura).

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Direkte links (1–2 samlede butikker) |
| :--- | :--- | :--- | :--- |
| **Skulderservoer (1 kg-udgave)** | `DS3218` (`20 kg·cm`, `180°` PWM, metalgear, `25T` alu-horn) *(el. `MG996R` til 200 g pucks)* | **Anbefalet til 1,0 kg-udgaven (`3× DS3218` + `2020` alu-søjler + rolig acceleration `a ≤ 3 m/s²`, `S_F ≈ 2,6`).** BOM-basis (`45 kr./stk.` = `135 kr.`) dækker `MG996R`/bulk-andel; DK/EU-løssalg af `3× DS3218` (`~115 kr./stk.`) tillægger ca. `+120–210 kr.` | [Amazon.de (DS3218)](https://www.amazon.de/s?k=DS3218+20kg+servo+180) · [Amazon.de (MG996R)](https://www.amazon.de/s?k=MG996R+servo+25T) · [Electrokit](https://www.electrokit.com/en/search?s=MG996R) |
| **Kontralejer** | `625ZZ` (`Ø5 × Ø16 × 5 mm`, dobbeltskærmet) | `3 stk.` — skubbes ind udefra i `DELTA_01` mod `2,60 mm` skulder | [Amazon.de](https://www.amazon.de/s?k=625ZZ+5x16x5) · [3DEksperten](https://3deksperten.dk/search?q=625ZZ) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=625ZZ) |
| **Kugleled (`12 stk.`)** | `POS3` / `SA3T/K` (`M3` højre udv./han-gevind, `DIN ISO 12240-4`) | **`12 stk.`** (`M3` m. messingkugle + `12× ISO 4032 M3` kontramøtrikker — `L = 180 mm` C-C). **Advarsel:** SKAL være POS3 (udvendigt/han M3-gevind) til smelteindsatsen — IKKE PHS3 (indvendigt/hun-gevind), medmindre der indsættes 12× M3 gevindstifter. | [Amazon.de](https://www.amazon.de/s?k=POS3+SA3T+M3+Gelenkkopf) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=rod+end+M3+male) |
| **Smelteindsatse** | `M3 × 5 × 4 mm` brass heat-set inserts (Ruthex / CNC Kitchen) | **`12 stk.`** til `Ø4,0 × 5,0 mm` sæder i `DELTA_05` (`220–240 °C`) | [Amazon.de](https://www.amazon.de/s?k=Ruthex+M3+Einschmelzmuttern) · [3DEksperten](https://3deksperten.dk/search?q=gevindindsats+M3) |
| **Alu-profiler** | `2020 V-Slot` (`3× L = 350,0 mm` standard til Conveyor-samspil) + `6×` 2020 hjørnebeslag | Anbefales ved 350 mm højde (`R_PILLAR = 125 mm` ved `60°, 180°, 300°`, `216,5 mm` fri åbning over bånd) | [Amazon.de](https://www.amazon.de/s?k=2020+V-Slot+Profil+Winkel+M4+Nutenstein) · [Motedis](https://www.motedis.com) · [3DEksperten](https://3deksperten.dk/search?q=2020+T-nut) |
| **Griber / 1 kg-værktøj** | `SG90` / `MG90S` `9g` mikro-servo (til `≤ 200 g` pucks) · **Til 1,0 kg:** printet løftekrog/gaffel (`0 kr.`) eller `12/24 V` elektromagnet | `MG90S` (metalgear) anbefales til pucks; **`SG90` leverer kun `5,2 N` klemkraft** — brug formsluttende krog/gaffel eller elektromagnet ved `0,5–1,0 kg` last! | [Amazon.de (MG90S)](https://www.amazon.de/s?k=MG90S+micro+servo) · [Electrokit](https://www.electrokit.com/en/search?s=MG90S) |
| **Servo-forlængere & strips** | `4×` 22 AWG JR/Futaba han-hun (`2× 50 cm`, `1× 60 cm`, `1× 70 cm`) + `20× 100 mm` & `5× 150 mm` strips | **PÅKRÆVET!** Standardkabler (`250–300 mm`) kan ikke nå fra `DELTA_01` (`Z = 350 mm`) ned langs Søjle 1 til `DELTA_10` (`Z = 0–36 mm`, min. `395 mm` lodret+tunnel). Ca. `+40–55 kr.` inkl. moms. | [Amazon.de (JR 22AWG)](https://www.amazon.de/s?k=servo+verlaengerungskabel+22awg+50cm+60cm) · [Electrokit](https://www.electrokit.com/en/search?s=servo+extension) |
| **Styring, LAN & Strøm (0 løse dele)** | `ESP32 DevKit V1` + `W5500` + `PCA9685` *(har indbygget `1000 µF` kondensator + skrueterminal!)* + **`5 V / 8–10 A` PSU** *(el. fast indkapslet `24 V → 5 V / 10 A` DC-DC modul)* | **0 løse modstande/kondensatorer!** Brug **IKKE** én `LM2596S` (2 A) til alle 3× `MG996R/DS3218` servoer (risiko for ESP32-brownout). Forsyn `PCA9685 V+` fra `5 V / 8–10 A` (el. `24V→5V 10A` skrueterminal-modul) og `ESP32` via USB-C eller separat `5 V`! `W5500` bevares til 3. sem. Ethernet / Modbus TCP. | [Amazon.de (W5500)](https://www.amazon.de/s?k=W5500+Ethernet+ESP32+PCA9685) · [BerryBase (W5500)](https://www.berrybase.de/search?search=W5500) · [Electrokit](https://www.electrokit.com/en/search?s=PCA9685) |
| **Tilvalg: 24 V PLC I/O (`~55 kr.`)** | `1× PC817` 4-kanals `24 V → 3,3 V` optokobler-modul + `1×` 4-kanals `3,3 V` relæ/opto-outputmodul *(skrueterminaler, 0 løse modstande)* | **Valgfrit tilvalg** til 1.–2. sem. Siemens/Beckhoff 24 V PLC-styring (`#define ENABLE_24V_PLC_IO 1` på `GPIO 32/33/34/35` & `12/13`). Standard (`0`) kører direkte over USB-C / `W5500` netværk uden PLC! | [Amazon.de (PC817 24V)](https://www.amazon.de/s?k=PC817+4+channel+24V+optocoupler+module) |
| **Skruer & Nyloc** | `ISO 4762 M3×6/10/12/16` + `M4×10` + `DIN 985 M3 Nyloc` + `ISO 4032 M3` | `12× M3×16 + Nyloc + 12× M3 kontramøtrikker` til POS3; `19× M4×10` til 2020 | [Amazon.de (M3/M4 sæt)](https://www.amazon.de/s?k=M3+M4+Zylinderschrauben+DIN+912+Set) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=ISO+4762+M3) |
