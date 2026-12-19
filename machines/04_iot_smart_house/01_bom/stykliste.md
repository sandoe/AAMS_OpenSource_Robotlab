# Stykliste & Dansk Sourcingguide — AAMS CTS/BMS 6-Rums IoT Smart House (Rev D, AAMS-IOT-340)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(Klassesæt 10+ stk. pr. hus, genbrug af elektronik: **570,40 kr. ekskl. moms / 713,00 kr. inkl. moms**; Enkelt-enhed 1 stk.: **872,80 kr. ekskl. moms / 1.091,00 kr. inkl. moms**)*. Priserne er vejledende DKK-estimater (ikke live-tilbud); filamentlinjen er beregnet ud fra de **slicede** vægte (`1628 g`) med en antagelse på `200 kr/kg`. **Alle leverandører er danske:** `bitbyg.dk`, `3deksperten.dk`, `dk.rs-online.com`, `let-elektronik.dk`.

## 1. 3D-Printede dele (24 unikke printdele på 18 plader, `1628 g` slicet: `460 g` PETG + `1168 g` PLA+ inkl. support)

Modulær 2-halvdel skandinavisk villa (`340×180 mm`, boltet ved `X = 0` med `M3×12`), hvor **alle 24 printdele er `≤ 185×185 mm`** (passer direkte på Prusa MINI/MK4, Bambu A1 mini/P1S og Creality Ender-3). Huset rummer **6 uafhængige rum** (Stue, Køkken, Toilet, Gang på stueetagen + Værelse 1 & Værelse 2 på 1. sal), **4 bageste `16×16 mm` kabelskakter** (én i hvert stuerum) og et aftageligt **`37°` sadeltag** i 4 moduler. `HOUSE_12` er splittet i to separate PETG-dele (`HOUSE_12a_Heater_Mount` og `HOUSE_12b_Roof_Damper`). **Rev D:** ikke alle dele er support-frie — se `02_print_files/README.md` for de 9 af 18 plader der printes med *snug* support (kun fra byggeplade).

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| `01L` | `HOUSE_01L_Basement_Power` | `1` | **PETG** | Venstre CTS-teknikkælder (`170×180×45 mm`, Power-zone) m. standoffs til `LM2596S`, `2-Ch AOD4184 MOSFET`, `INA219`, `3× separate WAGO 221-415` (`+12 V`, `+5,00 V`, `Power-GND`) & `12 V` DC-jack |
| `01R` | `HOUSE_01R_Basement_Logic` | `1` | **PETG** | Højre CTS-teknikkælder (`170×180×45 mm`, Logik-zone) m. standoffs til `ESP32 DevKit V1`, fri `W5500` Ethernet-zone, USB-udskæring & `X = 0` `M3`-flange |
| `02L` | `HOUSE_02L_CTS_Front_L` | `1` | **PETG** | Aftagelig ventileret venstre frontplade til Power-kælder m. køleriller & `2× M3` fingerskruer |
| `02R` | `HOUSE_02R_CTS_Front_R` | `1` | **PETG** | Aftagelig ventileret højre frontplade til Logik-kælder m. status-vindue & `2× M3` fingerskruer |
| `03L` | `HOUSE_03L_Ground_Floor_L` | `1` | PLA+ | Venstre stueetage-dæk (Stue & Køkken) m. 2 bageste `16×16 mm` kabelskakter & udskæring til `HOUSE_12a` varmeholder |
| `03R` | `HOUSE_03R_Ground_Floor_R` | `1` | PLA+ | Højre stueetage-dæk (Toilet & Gang) m. 2 bageste `16×16 mm` kabelskakter & forsænket vandlækage-brønd i Toilet |
| `04L` | `HOUSE_04L_Upper_Floor_L` | `1` | PLA+ | Venstre 1. sals dæk (Værelse 1) m. `Ø38 mm` HVAC-udsugningskanal (`4010` blæser), kabelskakter & loft-LED-skinner (vægge `≥ 1,69 mm`; **kræver support**) |
| `04R` | `HOUSE_04R_Upper_Floor_R` | `1` | PLA+ | Højre 1. sals dæk (Værelse 2) m. kabelskakter, `X = 0` samleflange & loft-LED-skinner (vægge `≥ 1,69 mm`; **kræver support**) |
| `05L` | `HOUSE_05L_Wall_Back_L` | `1` | PLA+ | Venstre bagvæg (Stue, Køkken & Værelse 1) m. snap-in `DHT22`-holder (vægge `≥ 1,69 mm`; måler kun rumluft), `AM312` PIR-hul, LED-kanal (`≥ 1,69 mm`) & kabelstrips-øjer — printes med rumsiden opad, support-fri |
| `05R` | `HOUSE_05R_Wall_Back_R` | `1` | PLA+ | Højre bagvæg (Toilet, Gang & Værelse 2) m. kabelskakt-føring, udvidelsesplads, LED-kanal (`≥ 1,69 mm`) & kabelstrips-øjer — printes med rumsiden opad, support-fri |
| `06` | `HOUSE_06_Wall_Left` | `1` | PLA+ | Venstre gavl (`37°` taggavl) m. stuevindue, `SG90` vindues-servokonsol (`GPIO 14`, lomme `23,0×12,4 mm` + `2× M2`-pilothuller), kabelrille & `M3` samleflanger (**kræver support**) |
| `07` | `HOUSE_07_Wall_Right` | `1` | PLA+ | Højre gavl (`37°` taggavl) m. døråbning i Gang, `SG90` dør-servokonsol (`GPIO 33`, lomme `23,0×12,4 mm` + `2× M2`-pilothuller) & magnetisk Reed-holder (`GPIO 27`) (**kræver support**) |
| `08a` | `HOUSE_08a_Divider_Stue_Koekken` | `1` | PLA+ | Indvendig skillevæg (`3 mm`) mellem Stue (`100 mm`) og Køkken (`61 mm`) m. termisk overføringsåbning |
| `08b` | `HOUSE_08b_Divider_Center_X0` | `1` | PLA+ | Modul-skillevæg ved `X = 0` mellem Køkken og Toilet m. `M3×12` modulsamlingshuller |
| `08c` | `HOUSE_08c_Divider_Toilet_Gang` | `1` | PLA+ | Indvendig skillevæg (`3 mm`) mellem Toilet (`86 mm`) og Gang (`75 mm`) |
| `08d` | `HOUSE_08d_Divider_Upper_Rooms` | `1` | PLA+ | Indvendig 1. sals skillevæg (`3 mm`) mellem Værelse 1 og Værelse 2 (`37°` gavlprofil) |
| `09L` | `HOUSE_09L_Roof_Front_L` | `1` | PLA+ | Aftagelig venstre front-tagflade (`37°`) over Værelse 1 m. forsænket `BH1750` Lux-tagvindue (`I2C 0x23`) |
| `09R` | `HOUSE_09R_Roof_Front_R` | `1` | PLA+ | Aftagelig højre front-tagflade (`37°`) over Værelse 2 m. `M3` klemflange |
| `10L` | `HOUSE_10L_Roof_Back_L` | `1` | PLA+ | Aftagelig venstre bag-tagflade (`37°`) over Værelse 1 m. `40×40 mm` skorstenskanal med `Ø3,4 mm` lejehuller til spjældakslen, koaksial `SG90`-servoplade (`GPIO 32`, `2× M2`) & endstop-beslag (`GPIO 13`) (**kræver support**) |
| `10R` | `HOUSE_10R_Roof_Back_R` | `1` | PLA+ | Aftagelig højre bag-tagflade (`37°`) over Værelse 2 m. monteringshul til aktiv `3,3 V` piezo-buzzer (`GPIO 17`) |
| `11` | `HOUSE_11_Motorized_Door` | `1` | PLA+ | Motoriseret hoveddør i Gang m. printet `Ø3,0 mm` hængseltap i `Ø3,4 mm` hul (ingen metalstift), `SG90` hornslids-tap (vægge `≥ 2,5 mm`) & `Ø6×2 mm` magnetlomme |
| `12a` | `HOUSE_12a_Heater_Mount` | `1` | **PETG** | PETG-holder i Stue med **2 hævede endekappe-støtter**: modstanden hviler kun på 2 puder (`2,88 mm²`), `10,6 mm` luft til gulv, `8,6 mm` til holderens skinner, sadelvægge `2,0 mm` — til `27 Ω / 10 W` keramisk varmemodstand (`5,33 W @ 12 V`, legeme `≤ 50×10,4×10 mm`) |
| `12b` | `HOUSE_12b_Roof_Damper` | `1` | **PETG** | Proportionalt skorstens-spjæld (`37,6×37,6×3 mm`) med `Ø3,0 mm` drejeaksel (lejer i `HOUSE_10L`), `Ø11 mm` hornnav m. `Ø7,4 mm` SG90-hublomme (klip hornets arm af) & endstop-anslag (**kræver support**) |
| `13` | `HOUSE_13_Motorized_Window` | `1` | PLA+ | Oplukkeligt sprosse-vindue i Stue (`HOUSE_06`) m. `Ø3,0 mm` hængselstappe i `Ø3,4 mm` huller & `SG90` vindues-servokobling (`0–65°`, slids-vægge `≥ 1,9 mm`) |

> **Vigtigt om materialevalg:** `HOUSE_01L`, `HOUSE_01R`, `HOUSE_02L`, `HOUSE_02R`, `HOUSE_12a_Heater_Mount` og `HOUSE_12b_Roof_Damper` (`460 g` PETG) **SKAL** printes i **PETG**; øvrige bygningsdele (`1168 g`) printes i **PLA+**. **PETG-støtten under varmemodstanden når `≈ 69 °C` ved 100 % PWM (HDT `75 °C`)**: firmwaren begrænser derfor varmer-PWM til `60 %` (`≈ 50 °C`), og en **uafhængig termosikring (`~60 °C`, pos. 15 i BOM) er PÅKRÆVET før ubemandet drift** — `DHT22` måler kun rumluft og ser ikke holderens temperatur.

## 2. Standard-befæstelse & forbrugsmaterialer

- **2-modul samling ved `X = 0`:** `ISO 4762 M3×12` + `ISO 4032 M3` møtrikker (samler venstre og højre hushalvdel ved `HOUSE_01L/01R`, `03L/03R`, `04L/04R` og `08b`)
- **Konstruktion (vægge, dæk, tag & skillevægge):** `ISO 4762 M3×10` & `M3×12` + `ISO 4032 M3` møtrikker
- **Frontplader (`HOUSE_02L` & `HOUSE_02R`):** `4× M3×10` fingerskruer (værktøjsfri adgang til både Power- og Logik-kælder)
- **PCB-standoffs & blæser (`HOUSE_01L/R`, `HOUSE_04L`):** `M3×6` (PCB-moduler) + `4× M3×16` (`4010` blæser)
- **Servoer, hængsler & mikroswitch:** `M2×6` selvskærende skruer (`2× pr. SG90` i servo-ørerne; `Ø1,6 mm` pilothuller) — hængslerne er printede `Ø3,0 mm` tappe i `Ø3,4 mm` huller (**ingen `M2×10` stift**)
- **El-forbindelser:** `3× separate WAGO 221-415` (5-polede samlemuffer — **ALDRIG `+12 V` og `+5 V` i samme klemme!**: **WAGO #1** KUN `+12 V`, **WAGO #2** KUN `+5,00 V` (logik-skinne **Buck A**: `ESP32 VIN`, `WS2812B 5V`), **WAGO #3** KUN `0 V / Power-GND`; de 3 servoer forsynes fra en **separat `Buck B`** (stall `1,95 A`) med fælles GND i WAGO #3), `0,5 mm²` silikoneledning til varme/blæser, DuPont jumperkabler (`F-F` og `M-F`, `20–30 cm`), krympeflex samt **`30×` kabelstrips** (`2,5×100 mm`) til de 4 bageste kabelskakter

## 3. Indkøb — kun danske leverandører

Alle komponenter kan skaffes hos danske forhandlere med EAN-/skolefakturering; ingen udenlandske webshops er nødvendige:

- **Elektronik, sensorer, servoer, LEDs & moduler:** [**bitbyg.dk**](https://bitbyg.dk) og [**let-elektronik.dk**](https://www.let-elektronik.dk) (`ESP32`, `DHT22`, `BH1750`, `INA219`, `AM312`, `AOD4184`, `SG90/MG90S`, `WS2812B`, buzzer, `LM2596S`, DuPont-kabler, `NTC`).
- **12 V-PSU, effektmodstand, WAGO, termosikring, blæser, ledning & skruer:** [**dk.rs-online.com**](https://dk.rs-online.com) (direkte AAMS EAN-fakturering).
- **Filament (PETG & PLA+):** [**3deksperten.dk**](https://www.3deksperten.dk).

Brug butikkernes egen søgefunktion med de præcise søgebetegnelser i tabellen nedenfor (produktlinks ændrer sig; styklisten angiver derfor søgetermer, ikke deep-links).

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Leverandør (DK) |
| :--- | :--- | :--- | :--- |
| **ESP32 MCU** | `ESP32-WROOM-32D DevKit V1` (`30-pin`) | Standard `30-pin` bredde (passer til `HOUSE_01R` standoffs); `VSPI` (`5/18/19/23`) holdes fri til en *valgfri* `W5500` (ikke implementeret i firmware v1) | bitbyg.dk · let-elektronik.dk |
| **12 V SELV Strømforsyning** | `12 V DC 2,0 A` (24 W) vægadapter + `5,5×2,1 mm` DC-jack hun | Dobbeltisoleret SELV. Normal peak `1,41 A`, worst-case (3× SG90 i stall) `2,00 A` = **0 % margin** — firmware slukker varmeren ved `INA219 > 1,9 A`; `12 V / 3 A` anbefales | dk.rs-online.com · let-elektronik.dk |
| **Buck ×2 & WAGO** | `2× LM2596S` DC-DC Buck (`12 V → 5,00 V`, `3 A`) + `1000 µF / 16 V` + `3× WAGO 221-415` | **KRITISK:** to *separate* regulatorer — **Buck A** logik (`1,02 A`, 34 %) og **Buck B** servoer (stall `1,95 A`, 65 %). Én regulator ville ligge på `2,97 A` (99 % af `3 A`). Justér begge til **`5,00 V`** FØR belastning. **ALDRIG `+12 V` og `+5 V` i samme WAGO** | let-elektronik.dk · dk.rs-online.com |
| **2-Ch MOSFET PWM** | `AOD4184` / `D4184` `2-Kanal` N-MOSFET PWM-modul (`3,3 V` logik) + `10 kΩ` gate-pulldown | Åbner fuldt ved `3,3 V` gate; pulldown holder varmeren slukket ved reset/boot. `Ch1` (`GPIO 25`) blæser, `Ch2` (`GPIO 26`) varme | bitbyg.dk · let-elektronik.dk |
| **DHT22 Klimasensor (opt. BME280)** | `DHT22` (`AM2302`) `3,3 V` m. `4,7 kΩ` pull-up *(opt. `BME280` I2C `0x76`)* | Snap-in holder på `HOUSE_05L` i Stue (`GPIO 4`). **Måler kun rumluft** — ikke modstand/holder | bitbyg.dk · let-elektronik.dk |
| **BH1750 Lyssensor** | `BH1750` / `GY-302` digital Lux-sensor I2C (`0x23`) | `3,3 V` I2C; forsænket tagvindue på `HOUSE_09L` | bitbyg.dk · let-elektronik.dk |
| **INA219 Energimåler** | `INA219` I2C (`0x40`) strøm-/effektmåler (`R100` / `0,1 Ω` shunt) | Serie på `12 V` hovedskinne (high-side); bruges til overstrøms-load-shedding | bitbyg.dk · let-elektronik.dk |
| **AM312 PIR-sensor** | `AM312` mini PIR (`3,3 V` digital udgang) | `Ø10 mm` linse; monteres i `HOUSE_05L` (Stue) på `GPIO 35` | bitbyg.dk · let-elektronik.dk |
| **Reed-kontakt & Magnet** | Magnetisk Reed-kontakt (`NO`) + `Ø6×2 mm` neodymmagnet | Magnet i `HOUSE_11`; Reed i `HOUSE_07` (`GPIO 27`, `INPUT_PULLUP`) | let-elektronik.dk · dk.rs-online.com |
| **Spjæld-endstop** | Mini mikroswitch (`KW11-3Z` / `SS-5GL` m. rulle/arm) | Lukket tagspjæld / manuel override i `HOUSE_10L` (`GPIO 13`, `INPUT_PULLUP`) | let-elektronik.dk · dk.rs-online.com |
| **Vandlækagesensor** | Analog vand-/regnsensor modul (`3,3 V`, gaffel-PCB) | `GPIO 34` (`ADC1_CH6`, Wi-Fi-sikker); lækage-brønd i Toilet (`HOUSE_03R`) | bitbyg.dk · let-elektronik.dk |
| **Varmeelement (`5,33 W`)** | `27 Ω` `10 W` keramisk cementmodstand (`SQP`, `5 %`) | `P = 12² / 27 = 5,33 W`; legeme **`≤ 50×10,4×10 mm`** — mål FØR print og test pasning på `Plate_00` (`HOUSE_12a`). Legemet når `≈ 153 °C` ved 100 % PWM (`≈ 101 °C` ved 60 %) | dk.rs-online.com · let-elektronik.dk |
| **Termosikring (påkrævet)** | `KSD9700` `60 °C` NC bimetal (`5 A`) + `10 kΩ NTC (B3950)` | I serie med varmerens `+12 V`; monteres på `HOUSE_12a`-støtten, **ikke** på modstandslegemet (`> 100 °C` i normal drift). Uafhængig af firmwaren | dk.rs-online.com · let-elektronik.dk |
| **HVAC Udsugningsblæser** | `4010` (`40×40×10 mm`) `12 V DC` aksialblæser (`~0,10 A`, `1,2 W`) | `Ø38 mm` udsugningskanal på `HOUSE_04L`; PWM via `AOD4184 Ch1` (`GPIO 25`) | dk.rs-online.com · let-elektronik.dk |
| **Servoer (`3 stk.`)** | `3× SG90` eller `MG90S` `9g` mikro-servo (`180°`) + `6× M2×6` selvskærende | `2× M2` pr. servo (`Ø1,6 mm` pilothul, væg `1,45 mm`). Fra **Buck B**; stall `0,65 A` hver | bitbyg.dk · let-elektronik.dk |
| **WS2812B LEDs (6 zoner) & Buzzer** | `20× WS2812B` `5 V` RGB LED-strip (`60 LED/m`) + `330 Ω` + `470 µF` + aktiv `3,3 V` piezo-buzzer | 6 zoner på `GPIO 16` via `330 Ω` fra **Buck A** (60 % firmware-cap `≤ 0,72 A`); buzzer `GPIO 17` i `HOUSE_10R` | bitbyg.dk · let-elektronik.dk |
| **Kabler & M3/M2 Skruer** | DuPont jumperkabler, `0,5 mm²` silikoneledning, `30×` kabelstrips, `ISO 4762 M3×6/10/12/16` + `4× M3` fingerskruer | `0,5 mm²` silikoneledning til `12 V` varme/blæser (ikke tynde DuPont-kabler); `M3×12` til `X = 0` samling | dk.rs-online.com · let-elektronik.dk |
| **3D-Print Filament** | `460 g` **PETG** + `1168 g` **PLA+** (`1,75 mm`, `1628 g` slicet pr. hus, ~`167` printtimer) | PETG til kælder, frontplader, varmeholder & spjæld; PLA+ til vægge, dæk, tag, dør & vindue | 3deksperten.dk |
