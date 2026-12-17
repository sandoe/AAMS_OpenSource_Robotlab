# Stykliste & Komponentoversigt — AAMS Modulært Kæde-Transportbånd (Rev N)

Det tidligere Rev L1-budget uden særskilt pris på nylon og ekstra tandhjulsbefæstelse ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(300 mm basis-kit klassesæt-andel: **329,60 kr. ekskl. moms / 412,00 kr. inkl. moms**; studenter-genbrug: **136,00 kr. ekskl. moms / 170,00 kr. inkl. moms**)*.

## 1. 3D-Printede dele (`300 mm` MK4/Bambu/Creality basis-kit)

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| 01/02 | Frame Side Flat A/B, VSlot Shelf | 4 + 4 | PETG | To vanger med puslesamlinger og limede hylder. Fjern museørerne efter print. |
| 01/02 | Drive Bearing Retainer, Idler Tensioner Retainer, Lap Splice Plate, FC03 Bracket, Frame Dowel Pin | 2 + 2 + 2 + 1 + 10 | PETG | Indvendige holdere, samleplader, konsol og styrestifter |
| 01M/02M | Mid 150mm Flat og tilbehør | 0 / 1 / 2 sæt | PETG | Plade 6 til 300 / 450 / 600 mm |
| 03 | Motor Mount 0Support | 1 | PETG | Kun standard |
| 04/05 | ToothDisc L, CenterHub, ToothDisc R | 2 af hver | PETG | Tre dele pr. tandhjul |
| 04/05 | Sprocket Alignment Pin | 6 | PETG | Ø3,00 × 16,60 mm i Ø3,10 med 0,25 mm fas |
| 06 | Chain Link 0Support eller Nylon175 | 44 + 2 | PETG | Vælg led efter stifttype. 64 eller 84 monteret ved forlængelse |
| 07/09 | Sensor Gantry og Electronics Box | 1 + 1 | PETG | Portal og styreboks |
| 08 | Encoder Disc og Clamping Collar | 1 + 1 | PETG | 20 slidser |
| 10 | Chute Body og Mount Bracket L/R | 1 + 2 | PETG | Udløbssliske |
| 10/13 | DFM Dowel Pin | 4 + 4 | PETG | Sliske og låg |
| 11 | Support Leg | 2 | PETG | Støtteben |
| 12 | Puck Body og Puck Cap | 5 par + 1 prøvepar | PLA / PETG | Plade 5 giver fem par. Plade B giver ét ekstra prøvepar. Læg stålskiven i før lukning. |
| 13 | Lid Plate og Glide Runner | 1 + 2 | PETG | Låg med glideskinner |
| 14 | Tensioner Slider 0Support | 2 | PETG | Før 608ZZ ind fra siden med fas, printets overside |
| 15 | Cross Brace | 2 | PETG | Tværstivere |

### Printvalg for 300 mm

Brug én af hver angivet plade i `02_print_files/prusa`. Filnavnene nedenfor er uden `.3mf`. Se [produktionsmanifestet](../_generator/conveyor_rev_n_manifest.yaml) for Rev N-filer, printervalg og inputmodeller.

- Begge udgaver bruger `Pakke2_RammeSider_Venstre_0Support_PETG`, `Pakke2_RammeSider_Hoejre_0Support_PETG`, `Pakke2_Split_Kaedehjul_3del_0Support_PETG`, `Pakke2_0Support_PladeA_Portal_Boks_Laag_PETG` og `Pakke2_Plade5_5x_Pucks_M601_Z17_2mm`. Brug eventuelt `Pakke2_2x_2020_Profil_188mm_PETG` i stedet for købte profiler.
- Standard bruger `Pakke2_0Support_PladeB_Motor_Sliske_Ben_Strammer_Encoder_PETG`. `Pakke2_Motorhus_1del_0Support_PETG` er en reservedelsplade.
- HD bruger `Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG` samt HeavyDuty Plade 1 og 2. Brug kun to tværstivere i maskinen.
- Metal bruger standard Plade 4A/4B (26 + 20) eller HeavyDuty Plade 3A–3D (12 + 12 + 11 + 11).
- Nylon erstatter metalstifterne og de tilhørende led. Vælg Nylon175 Plade 4A/4B eller Nylon175 HD Plade 3A/3B (31 + 15 på MK4, 26 + 20 eller HD 24 + 22 på de mindre plader).
- Print først `Pakke2_0Support_RevN_Pasningstest_PETG` og den relevante Nylon175-testplade med to led og afkortningslære. Testplade 0 er den udvidede funktionstest med metalstiftled. Værktøjerne indgår ikke i maskinen.

**Nylonmontage** — Skær 46 stifter af Ø1,75 mm nylon i længden 46,60 mm (2,144 m før spild). Prøv først 46,00 / 46,60 / 47,00 mm. Før stiften ind fra −Y til det 1,50 mm blinde stop ved +21,80 mm. Ved 46,60 mm rager 1,50 mm ud. Varmenit kun indgangsenden i Ø3,50 × 1,00 mm forsænkningen før montering i rammen. Kontrollér, at hovedet ligger plant, og at leddet drejer frit. Rålængden afventer prøveprint. Montér drivlejerne udefra gennem 0,35 × 45° fasen.

## 2. Standard-befæstelse (`300 mm` basis-kit: `63` skruer · `28` møtrikker · `20` T-møtrikker)

Basisoptællingen forudsætter limede hylder med styrestifter. Eventuelle ekstra M3-klemmeskruer til hylderne, bordbefæstelse og netværksmodulet W5500 er ikke medregnet.

- **Tredelte tandhjul, begge hjul tilsammen** — 4× ISO 4762 M3×20, 8× ISO 7089 M3-skiver og 4× ISO 4032 M3-møtrikker. Læg én skive under hvert hoved og én under hver møtrik.
- **V-Slot:** `20× ISO 4762 M4×10` (`8×` vange-skinner + `4×` el-boks + `4×` ben + `4×` sensorportal `CONV_07`) + `20× Series-20 M4 T-møtrikker`
- **Struktur / Samleplader / Motor / Sliske:** `12× ISO 4762 M4×12` + `12× ISO 4032 M4` møtrikker (8 til samlepladerne, 2 til motorhuset og 2 til slisken)
- **Strammere:** `2× ISO 4762 M3×16` + `2× ISO 4032 M3` møtrikker *(vandring `[-1,0, +2,5] mm`, ingen fjedre)*
- **NEMA 17:** `4× ISO 4762 M3×10`
- **FC-03 & Låg:** `5× ISO 4762 M3×8` + `5× ISO 4032 M3` møtrikker
- **PCB-boringer & 608ZZ-sikring:** `9× ISO 4762 M3×6` (2 til LM2596S, 4 til TMC2209 og 3 til lejesikring) + `1× Ø12×0,8 mm` skive *(Drive R)* + `2× M4 fender-skiver (4,3×20×1,25 mm)` *(Idler L/R v. `z=+18,0 mm`)*
- **Pinolskruer (metal-gevind):** `4× DIN 916 M3×8` (`2× CONV_04` + `2× CONV_05`) + `1× DIN 916 M3×6` (`CONV_08`) + `5× ISO 4032 M3` indstøbte møtrikker
- **RGB-sensor:** `2× ISO 4762 M2,5×6`
- **Aksler, lejer og stifter (metaludgave)** — `2× Ø8,0×95,0 mm` AISI 304 aksler, `44 (+2) × Ø2,0×45,0 mm` AISI 304 stifter, `4× 608ZZ`, `2× DIN 705 A8`, `2× Ø8×11×1,5 mm` shims, `5× DIN 9021 M6` kulstofstål-skiver.

*(Ved **450 mm** tilføjes `+8× M4×12`, `+8× M4 møt.`, `+4× M4×10`, `+4× M4 T-møt.` $\rightarrow$ **75 skruer / 36 møt. / 24 T**; ved **600 mm** det dobbelte $\rightarrow$ **87 skruer / 44 møt. / 28 T**. Angivelsen `44 (+2)` betyder **44 monterede** + **2 reservedele**.)*

## 3. Valgfrie Udvidelser (`Heavy-Duty 3:1` · `MG996R Diverter` · `W5500 LAN`)

- **Heavy-Duty 3:1 Geared Kit (`3–5 kg`, nettotillæg `+145,00 kr.` komplet / `+99,00 kr.` studenter inkl. moms):** `CONV_HD_01..06` (PETG, `Pakke2_HeavyDuty_Plade1/2/3A–3D`, 100 % lukket 2-delt gearkasse ved `X = 0`: `HD_01` inderskal + `HD_06` yderskal/motorplade, `m = 1,25`, `17T : 51T = 3,00 : 1`, `C = 42,50 mm`, `Bull OD = 66,25 mm` under båndhøjde), `1× Ø8,0×125,0 mm` AISI 304 drivaksel (med **`0,50 mm` filet D-flade / `7,50 mm` tværmål** over `Y ∈ [-56, -44] mm` under `HD_03`), `1× ekstra 608ZZ` yderleje (i `HD_06` — dobbelt-lejret drivaksel på begge sider af `51T`-hjulet!), `44 (+2) × Ø3,0×45,0 mm` AISI 304 kædestifter (`64+2` v. 450 / `84+2` v. 600; `tilføj 20/40 led`, FDM-kompenseret `Ø3,04 mm` CAD yderøje $\rightarrow$ ca. `Ø2,95 mm` printet klemgreb + `0,80 mm` blindt `+Y` endestop), `2× ISO 4762 M4×20` (`HD_01` $\rightarrow$ `CONV_01` vange), `4× ISO 4762 M3×10` (`HD_06` `6,0 mm` flange $\rightarrow$ NEMA 17, genbruger standard M3×10!), `4× ISO 4762 M3×16` + `4× ISO 4032 M3` møtrikker (`HD_06` $\rightarrow$ `HD_01` lukket gearkassehus), `1× DIN 916 M3×6` + `1× ISO 4032 M3` møtrik (`HD_02` 17T pinion midt på `15,0 mm` NEMA 17 D-flade), `2× DIN 916 M3×8` + `2× ISO 4032 M3` møtrikker (`HD_03` 51T bull gear mod `0,50 mm` D-flade), `4× ISO 4762 M4×20` + `4× ISO 4032 M4` møtrikker (`HD_05` $\rightarrow$ `CONV_15`). *(Bemærk: ved HD monteres standard `CONV_03 + 2× M4×12`, `5×8 mm` kobling, `1× Ø8×95 mm` foraksel, `44× CONV_06` og `Ø2×45 mm` stifter **ikke** — se `samleguide_heavy_duty.pdf`.)*
- **MG996R Aktiv Sorterings-Diverter (`CONV_OPT_05a/b/c`, `+109,00 kr.` komplet / `+85,00 kr.` studenter inkl. moms):** `MG996R` metalgears-servo (forsynet fra **separat `6,0 V / 3 A` DC-DC buck converter** m. fælles `GND` + `2× ekstra WAGO 221-415` klemmer ved HD+Diverter) + standard **25T aluminium skivehorn (`Ø25 × 3,0 mm`, BCD `r = 7,0 mm`)** boltet gennem armens top med `2× ISO 4762 M3×20`, `4× ISO 4762 M3×12` + `4× ISO 4032 M3` møtrikker (`MG996R` $\rightarrow$ `OPT_05a`, møtrikker på undersiden af servoørerne holdes m. `5,5 mm` nøgle), `2× ISO 4762 M4×8` (`05a`, forsænket bag servo) + `2× ISO 4762 M4×10` (`05c`) + `4× M4 T-nuts` (til `2020 V-Slot`).
- **W5500 SPI-LAN (v1.1 / 3. sem. Ethernet):** Valgfrit modul (`+49,00 kr.` komplet / `+35,00 kr.` studenter inkl. moms) monteret i `Zone 2` med `4× M3×6`. Det giver 67 skruer ved 300 mm.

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
