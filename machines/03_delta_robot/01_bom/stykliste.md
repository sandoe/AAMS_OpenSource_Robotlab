# Stykliste & EU-Sourcingguide — AAMS Clavel Delta Pick & Place Robot (Rev H)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(Lab-Standard: 2020 alu + `3× DS3218` + separat `5 V / 8–10 A` PSU + `W5500` + 100 % PETG-print: **795,37 kr. ekskl. moms / 994,21 kr. inkl. moms**; Studenter-Budget m. printede demo-søjler (`≤ 50 g`): **785,87 kr. ekskl. moms / 982,34 kr. inkl. moms**. Priser er **vejledende estimater** — verificér ved bestilling.)*

> **100 % dansk sourcing:** kun `bitbyg.dk`, `3deksperten.dk`, `dk.rs-online.com` og `let-elektronik.dk`. Standard-skulderservo er **`3× DS3218`** (`20 kg·cm`); `MG996R` er kun en budget-note (ikke standard, uegnet til 1 kg-hook).

## 1. 3D-Printede dele (11 unikke modeller / 21 printdele, **100 % PETG**, 856,03 g Prusa-slicet inkl. Testplade0)

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| `01` | `DELTA_01_Top_Motor_Plate` (`01A`+`01B`) | `1` | **PETG** | Sekskantet topplade m. `3× DS3218` lommer & `3× 625ZZ` kontralejesæder |
| `02` | `DELTA_02_Base_Sorting_Tray` (`02A`+`02B`) | `1` | **PETG** | Bundramme m. `3× Ø36 mm` sorteringsbakker (Rød, Grøn, Blå) |
| `03` | `DELTA_03_Frame_Pillar_x3` *(kun letvægts-demo `≤ 50 g`)* | `3` | **PETG** | Printbar `20×20×350 mm` søjle (Plade 6). **`2020` alu-profiler er strukturel standard** — printet søjle har stivhed SF `0,89` ved høj last |
| `04` | `DELTA_04_Bicep_Arm_x3` | `3` | **PETG** | Clavel overarm (`L = 90,0 mm`, `13×12 mm`, `Ø4,90 mm` `625ZZ`-tap) |
| `05` | `DELTA_05_Forearm_Rod_x6` | `6` | **PETG** | Parallelstang (`193,0 mm` printstang → `225,0 mm` C-C med `2× 16 mm` POS3; `Ø4,0×5,0 mm` lommer til `M3×5×4` smelteindsats) |
| `06` | `DELTA_06_End_Effector_Platform` | `1` | **PETG** | TCP-platform (`R_EFF = 32,0 mm`, `6× Ø12 mm` POS3-gafler) |
| `07` | `DELTA_07_Mini_Parallel_Gripper_Body` | `1` | **PETG** | `SG90` parallelgriber-hus m. T-not banelæber |
| `08` | `DELTA_08_Gripper_Fingers_L_R` | `2` | **PETG** | T-slot griberfingre m. Scotch-Yoke kulisse (`Ø35 mm` pucks) |
| `09` | `DELTA_09_Calibration_Jig` | `1` | **PETG** | 3-armet `0,00°` kalibreringslære (`R = 101,0 mm`) |
| `10` | `DELTA_10_Control_Box_Base` | `1` | **PETG** | Lukket 4-zone styreboks bag søjlen ved 180° (godstykkelse under header-riller `1,90 mm`) (`ESP32`/`W5500`/`PCA9685`/`LM2596S`) |
| `11` | `DELTA_11_Control_Box_Lid` | `1` | **PETG** | Ventileret styreboks-låg m. `48×16 mm` `PCA9685`-vindue |

## 2. Standard-befæstelse (77 skruer · 42 møtrikker · 13 T-møtrikker · 12 smelteindsatse)

- **V-Slot søjler & boks (`DELTA_01/02/10`):** `19× ISO 4762 M4×10` + `13× Series-20 M4 T-møtrikker` + `6× ISO 4032 M4` møtrikker
- **POS3 kugleled i albuer & håndled:** `12× ISO 4762 M3×16` + `12× DIN 985 M3 Nyloc` + `12× ISO 4032 M3` kontramøtrikker + `12× M3×5×4 mm` messing smelteindsatse
- **DS3218 skulderservoer:** `12× ISO 4762 M3×12` + `12× ISO 4032 M3` møtrikker + `3× M3` servo-centerbolte + `12× M2×6` hornskruer
- **Griber & elektronikboks-låg:** `8× ISO 4762 M3×10` (`4× DELTA_07` + `4× DELTA_11`) + `2× M2×6` (`SG90` ører) + `2× M2×8` (Scotch-Yoke stifter)
- **PCB-montering & kabelføring i `DELTA_10` / Søjle 1:** `10× ISO 4762 M3×6` + `20×` kabelstrips (`2,5×100 mm` til indbyggede `4,5×2,4 mm` øjer) + **`5×` kabelstrips (`2,5×150 mm` rundt om `2020`-søjlen)** + **`4×` 22 AWG JR/Futaba servo-forlængerkabler** (`2× 30 cm` til Arm 1/2, `1× 50 cm` til Arm 3, `1× 60 cm` til `SG90` via Arm 2)

## 3. Indkøbsstrategi — kun danske leverandører

| Leverandør | Dækker |
| :--- | :--- |
| [**let-elektronik.dk**](https://www.let-elektronik.dk) | `DS3218`/`SG90`/`MG90S` servoer, `ESP32`, `PCA9685`, `W5500`, `LM2596S`, `5 V / 8–10 A` PSU |
| [**dk.rs-online.com**](https://dk.rs-online.com) | `POS3` (`SA3T/K`) kugleled, `ISO 4762`/`DIN 985` skruer, PSU, elektronik (EAN-faktura) |
| [**3deksperten.dk**](https://3deksperten.dk) | `2020 V-Slot`, T-møtrikker, `M3×5×4` smelteindsatse, `625ZZ`, PETG-filament |
| [**bitbyg.dk**](https://bitbyg.dk) | `2020`-profiler/hjørnebeslag, `625ZZ`, filament, småparter |

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Søg hos (DK) |
| :--- | :--- | :--- | :--- |
| **Skulderservoer (standard)** | `3× DS3218` (`20 kg·cm`, `180°` PWM, metalgear, `25T` alu-horn) | **Standard.** Beregnet SF: `5,96` (100 g @ `6 m/s²`), `2,22` (1 kg hook @ `≤ 2 m/s²`), `3,11–3,30` ved stall. *`MG996R` (`9,4 kg·cm`) kun budget-note: SF `1,04` ved 1 kg hook — ikke anbefalet.* `~115 kr./stk.` | [let-elektronik.dk](https://www.let-elektronik.dk/?s=DS3218) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=DS3218+servo) |
| **Kontralejer** | `625ZZ` (`Ø5 × Ø16 × 5 mm`, dobbeltskærmet) | `3 stk.` — skubbes ind udefra i `DELTA_01` mod `2,20 mm` stopskulder | [3deksperten.dk](https://3deksperten.dk/search?q=625ZZ) · [bitbyg.dk](https://bitbyg.dk/search?q=625ZZ) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=625ZZ) |
| **Kugleled (`12 stk.`)** | `POS3` / `SA3T/K` (`M3` højre udv./han-gevind, `DIN ISO 12240-4`) | **`12 stk.`** (`M3` m. messingkugle + `12× ISO 4032 M3` kontramøtrikker — **`L = 225 mm` C-C** med `193 mm` printstang). **Advarsel:** SKAL være POS3 (udvendigt/han M3-gevind) — IKKE PHS3 (indvendigt/hun), medmindre der indsættes 12× M3 gevindstifter. | [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=rod+end+M3+male) |
| **Smelteindsatse** | `M3 × 5 × 4 mm` brass heat-set inserts | **`12 stk.`** til `Ø4,0 × 5,0 mm` sæder i `DELTA_05` (`220–240 °C`) | [3deksperten.dk](https://3deksperten.dk/search?q=gevindindsats+M3) · [bitbyg.dk](https://bitbyg.dk/search?q=gevindindsats+M3) |
| **Alu-profiler (strukturel standard)** | `2020 V-Slot` (`3× L = 350,0 mm`) + `6×` 2020 hjørnebeslag | `R_PILLAR = 125 mm` ved `60°, 180°, 300°`. Printede søjler (Plade 6) kun som demo `≤ 50 g`. | [3deksperten.dk](https://3deksperten.dk/search?q=2020+V-slot) · [bitbyg.dk](https://bitbyg.dk/search?q=2020+profil) |
| **Griber / 1 kg-værktøj** | `SG90` / `MG90S` `9g` mikro-servo (nominelt `100 g` @ `6 m/s²`, SF `3,31`) · **1,0 kg:** printet `DELTA_12` heavy-hook | `SG90` giver kun `5,2 N` klemkraft — 1 kg løftes **kun** med formsluttende krog ved `a ≤ 2 m/s²` | [let-elektronik.dk](https://www.let-elektronik.dk/?s=MG90S) |
| **Servo-forlængere & strips** | `4×` 22 AWG JR/Futaba han-hun (`2× 30 cm`, `1× 50 cm`, `1× 60 cm`) + `20× 100 mm` & `5× 150 mm` strips | **PÅKRÆVET** — standardkabler (`250–300 mm`) når ikke fra `DELTA_01` (`Z = 350 mm`) ned til `DELTA_10`. Ca. `+40–55 kr.` | [let-elektronik.dk](https://www.let-elektronik.dk/?s=servo+forl%C3%A6nger) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=servo+extension) |
| **Styring & LAN** | `ESP32 DevKit V1` + `W5500` + `PCA9685` *(indbygget `1000 µF` kondensator + skrueterminal)* + `LM2596S` | `LM2596S` (`2–3 A`) forsyner **kun ESP32/logik**. `W5500` bevares til 3. sem. Ethernet / Modbus TCP. | [let-elektronik.dk](https://www.let-elektronik.dk/?s=PCA9685) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=ESP32+DevKit) |
| **Servo-strøm: `5 V / 8–10 A` PSU (`129 kr.`)** | `1×` stabiliseret `5 V / 8–10 A` (`40–50 W`) PSU, kapslet m. skrueterminaler | **Separat post i BOM.** Servo-skinnen (`+5 V`) går **direkte på `PCA9685 V+`** — **ALDRIG gennem `LM2596S`** (`2–3 A`). Fælles GND med `ESP32`. Uden dette brownout/reset af `ESP32` ved 3× `DS3218` spidsstrøm. | [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=5V+10A+power+supply) · [let-elektronik.dk](https://www.let-elektronik.dk/?s=5V+10A+str%C3%B8mforsyning) |
| **Tilvalg: 24 V PLC I/O (`~55 kr.`)** | `1× PC817` 4-kanals `24 V → 3,3 V` optokobler-modul + `1×` 4-kanals `3,3 V` relæ/opto-outputmodul | **Valgfrit** til 1.–2. sem. 24 V PLC-styring (`#define ENABLE_24V_PLC_IO 1`). Standard (`0`) kører over USB-C / `W5500`. | [let-elektronik.dk](https://www.let-elektronik.dk/?s=optokobler) · [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=optocoupler+module) |
| **Skruer & Nyloc** | `ISO 4762 M3×6/10/12/16` + `M4×10` + `DIN 985 M3 Nyloc` + `ISO 4032 M3` | `12× M3×16 + Nyloc + 12× M3 kontramøtrikker` til POS3; `19× M4×10` til 2020 | [dk.rs-online.com](https://dk.rs-online.com/web/c/?searchTerm=ISO+4762+M3) · [3deksperten.dk](https://3deksperten.dk/search?q=M3+skruer) |
| **PETG-filament** | `1,75 mm PETG` (`~857 g` Lab-Standard inkl. Testplade0; `~1,12 kg` m. Plade 6) | Prusa-slicet vægt pr. plade i [`02_print_files/README.md`](../02_print_files/README.md); `200 kr./kg` er en antagelse | [3deksperten.dk](https://3deksperten.dk/search?q=PETG+filament) · [bitbyg.dk](https://bitbyg.dk/search?q=PETG) |
