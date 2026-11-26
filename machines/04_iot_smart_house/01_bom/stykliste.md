# Stykliste & EU-Sourcingguide — AAMS CTS/BMS 6-Rums IoT Smart House (Rev C, AAMS-IOT-340)

Komplet pris- og leverandørliste ligger i [`bom_priser_dkk.csv`](./bom_priser_dkk.csv) *(Klassesæt 10+ stk. pr. hus: **396,00 kr. ekskl. moms / 495,00 kr. inkl. moms**; Enkelt-enhed 1 stk.: **672,00 kr. ekskl. moms / 840,00 kr. inkl. moms**)*.

## 1. 3D-Printede dele (24 unikke printdele, ~890 g total: ~280 g PETG + ~610 g PLA+)

Modulær 2-halvdel skandinavisk villa (`340×180 mm`, boltet ved `X = 0` med `M3×12`), hvor **alle 24 printdele er `≤ 185×185 mm`** (passer direkte på Prusa MINI/MK4, Bambu A1 mini/P1S og Creality Ender-3). Huset rummer **6 uafhængige rum** (Stue, Køkken, Toilet, Gang på stueetagen + Værelse 1 & Værelse 2 på 1. sal), **4 bageste `16×16 mm` kabelskakter** (én i hvert stuerum) og et aftageligt **`37°` sadeltag** i 4 moduler. `HOUSE_12` er splittet i to separate PETG-dele (`HOUSE_12a_Heater_Mount` og `HOUSE_12b_Roof_Damper`).

| Pos | Filnavn (`STL` / `STEP`) | Antal | Materiale | Funktion |
| :---: | :--- | :---: | :--- | :--- |
| `01L` | `HOUSE_01L_Basement_Power` | `1` | **PETG** | Venstre CTS-teknikkælder (`170×180×45 mm`, Power-zone) m. standoffs til `LM2596S`, `2-Ch AOD4184 MOSFET`, `INA219`, `2× WAGO 221-415` & `12 V` DC-jack |
| `01R` | `HOUSE_01R_Basement_Logic` | `1` | **PETG** | Højre CTS-teknikkælder (`170×180×45 mm`, Logik-zone) m. standoffs til `ESP32 DevKit V1`, fri `W5500` Ethernet-zone, USB-udskæring & `X = 0` `M3`-flange |
| `02L` | `HOUSE_02L_CTS_Front_L` | `1` | **PETG** | Aftagelig ventileret venstre frontplade til Power-kælder m. køleriller & `2× M3` fingerskruer |
| `02R` | `HOUSE_02R_CTS_Front_R` | `1` | **PETG** | Aftagelig ventileret højre frontplade til Logik-kælder m. status-vindue & `2× M3` fingerskruer |
| `03L` | `HOUSE_03L_Ground_Floor_L` | `1` | PLA+ | Venstre stueetage-dæk (Stue & Køkken) m. 2 bageste `16×16 mm` kabelskakter & udskæring til `HOUSE_12a` varmeholder |
| `03R` | `HOUSE_03R_Ground_Floor_R` | `1` | PLA+ | Højre stueetage-dæk (Toilet & Gang) m. 2 bageste `16×16 mm` kabelskakter & forsænket vandlækage-brønd i Toilet |
| `04L` | `HOUSE_04L_Upper_Floor_L` | `1` | PLA+ | Venstre 1. sals dæk (Værelse 1) m. `Ø38 mm` HVAC-udsugningskanal (`4010` blæser), kabelskakter & LED-skinne |
| `04R` | `HOUSE_04R_Upper_Floor_R` | `1` | PLA+ | Højre 1. sals dæk (Værelse 2) m. kabelskakter, `X = 0` samleflange & LED-skinne |
| `05L` | `HOUSE_05L_Wall_Back_L` | `1` | PLA+ | Venstre bagvæg (Stue, Køkken & Værelse 1) m. snap-in `DHT22`-holder (skærmet fra varme), `AM312` PIR-hul & kabelstrips-øjer |
| `05R` | `HOUSE_05R_Wall_Back_R` | `1` | PLA+ | Højre bagvæg (Toilet, Gang & Værelse 2) m. kabelskakt-føring, udvidelsesplads & kabelstrips-øjer |
| `06` | `HOUSE_06_Wall_Left` | `1` | PLA+ | Venstre gavl (`37°` taggavl) m. stuevindue, `SG90` vindues-servolomme (`GPIO 14`), kabelrille & `M3` samleflanger |
| `07` | `HOUSE_07_Wall_Right` | `1` | PLA+ | Højre gavl (`37°` taggavl) m. døråbning i Gang, `SG90` dør-servolomme (`GPIO 33`) & magnetisk Reed-holder (`GPIO 27`) |
| `08a` | `HOUSE_08a_Divider_Stue_Koekken` | `1` | PLA+ | Indvendig skillevæg (`3 mm`) mellem Stue (`100 mm`) og Køkken (`61 mm`) m. termisk overføringsåbning |
| `08b` | `HOUSE_08b_Divider_Center_X0` | `1` | PLA+ | Modul-skillevæg ved `X = 0` mellem Køkken og Toilet m. `M3×12` modulsamlingshuller |
| `08c` | `HOUSE_08c_Divider_Toilet_Gang` | `1` | PLA+ | Indvendig skillevæg (`3 mm`) mellem Toilet (`86 mm`) og Gang (`75 mm`) |
| `08d` | `HOUSE_08d_Divider_Upper_Rooms` | `1` | PLA+ | Indvendig 1. sals skillevæg (`3 mm`) mellem Værelse 1 og Værelse 2 (`37°` gavlprofil) |
| `09L` | `HOUSE_09L_Roof_Front_L` | `1` | PLA+ | Aftagelig venstre front-tagflade (`37°`) over Værelse 1 m. forsænket `BH1750` Lux-tagvindue (`I2C 0x23`) |
| `09R` | `HOUSE_09R_Roof_Front_R` | `1` | PLA+ | Aftagelig højre front-tagflade (`37°`) over Værelse 2 m. `M3` klemflange |
| `10L` | `HOUSE_10L_Roof_Back_L` | `1` | PLA+ | Aftagelig venstre bag-tagflade (`37°`) over Værelse 1 m. `40×40 mm` skorstenskanal, `SG90` spjæld-sæde (`GPIO 32`) & endstop-beslag (`GPIO 13`) |
| `10R` | `HOUSE_10R_Roof_Back_R` | `1` | PLA+ | Aftagelig højre bag-tagflade (`37°`) over Værelse 2 m. monteringshul til aktiv `3,3 V` piezo-buzzer (`GPIO 17`) |
| `11` | `HOUSE_11_Motorized_Door` | `1` | PLA+ | Motoriseret hoveddør i Gang m. `Ø3 mm` hængselstappe (`M2×10` stift), `SG90` horn-kobling & `Ø6×2 mm` magnetlomme |
| `12a` | `HOUSE_12a_Heater_Mount` | `1` | **PETG** | Termisk isoleret PETG-holder i Stue til `27 Ω / 10 W` keramisk varmemodstand (`5,33 W @ 12 V`) |
| `12b` | `HOUSE_12b_Roof_Damper` | `1` | **PETG** | Proportionalt skorstens-spjæld (`38×38×3 mm`) i `HOUSE_10L` m. `SG90` kobling & endstop-anslag |
| `13` | `HOUSE_13_Motorized_Window` | `1` | PLA+ | Oplukkeligt sprosse-vindue i Stue (`HOUSE_06`) m. hængselstappe & `SG90` vindues-servokobling (`0–65°`) |

> **Vigtigt om materialevalg:** `HOUSE_01L`, `HOUSE_01R`, `HOUSE_02L`, `HOUSE_02R`, `HOUSE_12a_Heater_Mount` og `HOUSE_12b_Roof_Damper` (~280 g total) **SKAL** printes i **PETG** (varmebestandig op til `~80 °C`), fordi teknikkælderen huser `LM2596S`/`AOD4184`, og `HOUSE_12a` holder den `27 Ω / 10 W` keramiske varmemodstand (`5,33 W @ 12 V`). Øvrige 18 bygningsdele (~610 g) printes i **PLA+**.

## 2. Standard-befæstelse & forbrugsmaterialer

- **2-modul samling ved `X = 0`:** `ISO 4762 M3×12` + `ISO 4032 M3` møtrikker (samler venstre og højre hushalvdel ved `HOUSE_01L/01R`, `03L/03R`, `04L/04R` og `08b`)
- **Konstruktion (vægge, dæk, tag & skillevægge):** `ISO 4762 M3×10` & `M3×12` + `ISO 4032 M3` møtrikker
- **Frontplader (`HOUSE_02L` & `HOUSE_02R`):** `4× M3×10` fingerskruer (værktøjsfri adgang til både Power- og Logik-kælder)
- **PCB-standoffs & blæser (`HOUSE_01L/R`, `HOUSE_04L`):** `M3×6` (PCB-moduler) + `4× M3×16` (`4010` blæser)
- **Servoer, hængsler & mikroswitch:** `M2×6` skruer (medfølger ofte til `SG90`/`MG90S`) + `M2×10` hængselstift
- **El-forbindelser:** `2× WAGO 221-415` (5-polet samlemuffe til `12 V` og `GND`), `0,5 mm²` silikoneledning til varme/blæser, DuPont jumperkabler (`F-F` og `M-F`, `20–30 cm`), krympeflex samt **`30×` kabelstrips** (`2,5×100 mm`) til de 4 bageste kabelskakter

## 3. Samlet Indkøbsstrategi (1–2 pakker — minimal fragt!)

For at undgå fragt og fakturahåndtering fra mange små butikker anbefales én af disse to konsoliderede indkøbsstrategier:

- **Spor A — 1 Samlet Pakke (Billigst / Fri fragt til DK > €39):** [**Amazon.de**](https://www.amazon.de) — dækker **100 % af elektronikkomponenterne** (`ESP32`, `12 V 2 A` PSU, `LM2596S`, `WAGO 221-415`, `AOD4184`, `DHT22`, `BH1750`, `INA219`, `AM312`, `Reed`, `mikroswitch`, `vandlækage`, `27 Ω 10 W`, `4010 blæser`, `3× SG90/MG90S`, `20× WS2812B` + `330 Ω` + `470 µF`, `buzzer`, kabler og `M3`-skruer) i én samlet leverance.
- **Spor B — 2 Samlede Pakker (Nordisk / AAMS EAN-faktura til klassesæt 10+):**
  1. **Elektronik, sensorer, servoer & LEDs:** [**Electrokit.com**](https://www.electrokit.com) eller [**BerryBase.de**](https://www.berrybase.de) (hurtig EU/nordisk levering og stykpriser til klassesæt).
  2. **12 V PSU, WAGO 221-415, 27 Ω 10 W modstand, 4010 blæser & M3 skruer:** [**RS Online DK**](https://dk.rs-online.com) (direkte AAMS EAN-fakturering og dag-til-dag levering).
- **Filament (PETG & PLA+):** [**3DEksperten.dk**](https://www.3deksperten.dk) (dansk EAN-fakturering og dag-til-dag levering til AAMS printfarm).

| Komponent | Præcis søgebetegnelse / standard | Kritiske krav & faldgruber | Direkte links (1–2 samlede butikker) |
| :--- | :--- | :--- | :--- |
| **ESP32 MCU** | `ESP32-WROOM-32D DevKit V1` (`30-pin`) | Vælg standard `30-pin` bredde (passer til `HOUSE_01R` standoffs); hold `VSPI` (`5/18/19/23`) 100 % fri til valgfri `W5500` | [Amazon.de](https://www.amazon.de/s?k=ESP32+DevKit+V1+30+pin) · [Electrokit](https://www.electrokit.com/en/search?s=ESP32+DevKit) · [BerryBase](https://www.berrybase.de/search?search=ESP32+DevKit) |
| **12 V SELV Strømforsyning** | `12 V DC 2,0 A` (24 W) vægadapter + `5,5×2,1 mm` DC-jack hun | Skal være dobbeltisoleret SELV (`12 V / ≥ 2 A`); Rev C peak-forbrug er **`1,32 A` (`15,8 W`)**; monteres i `HOUSE_01L` | [Amazon.de](https://www.amazon.de/s?k=12V+2A+Netzteil+5.5x2.1mm+DC+Buchse) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=12V+2A+plug-in+power+supply+2.1mm) · [Electrokit](https://www.electrokit.com/en/search?s=12V+2A+power+supply) |
| **Buck & WAGO** | `LM2596S` DC-DC Buck (`12 V → 5,00 V`, `3 A`) + `2× WAGO 221-415` | **KRITISK:** Justér `LM2596S` til præcis **`5,00 V DC`** med multimeter FØR `ESP32`, servoer og `WS2812B` tilsluttes! | [Amazon.de (LM2596S)](https://www.amazon.de/s?k=LM2596S+DC+DC+Step+Down) · [Amazon.de (WAGO)](https://www.amazon.de/s?k=WAGO+221-415) · [RS DK (WAGO)](https://dk.rs-online.com/web/c/?searchTerm=WAGO+221-415) |
| **2-Ch MOSFET PWM** | `AOD4184` / `D4184` `2-Kanal` N-MOSFET PWM-modul (`3,3 V` logik) | Skal åbne fuldt ved `3,3 V` gate-spænding (`V_GS(th) < 2,5 V`); `Ch1` (`GPIO 25`) blæser, `Ch2` (`GPIO 26`) varme | [Amazon.de](https://www.amazon.de/s?k=AOD4184+MOSFET+PWM+Modul) · [BerryBase](https://www.berrybase.de/search?search=MOSFET+Modul) · [Electrokit](https://www.electrokit.com/en/search?s=MOSFET+module) |
| **DHT22 Klimasensor (opt. BME280)** | `DHT22` (`AM2302`) `3,3 V` m. `4,7 kΩ` pull-up *(opt. `BME280` I2C `0x76`)* | Monteres i snap-in holder på `HOUSE_05L` i Stue (`GPIO 4`). Valgfri `BME280` på I2C i Køkken (**pas på `BMP280`** som mangler `RH%`) | [Amazon.de (DHT22)](https://www.amazon.de/s?k=DHT22+AM2302+Sensor+Modul) · [Amazon.de (BME280)](https://www.amazon.de/s?k=BME280+I2C+3.3V+Sensor) · [BerryBase](https://www.berrybase.de/search?search=DHT22) · [Electrokit](https://www.electrokit.com/en/search?s=DHT22) |
| **BH1750 Lyssensor** | `BH1750` / `GY-302` digital Lux-sensor I2C (`0x23`) | `3,3 V` I2C; monteres i forsænket tagvindue på `HOUSE_09L_Roof_Front_L` over Værelse 1 | [Amazon.de](https://www.amazon.de/s?k=BH1750+GY-302+Lichtsensor) · [BerryBase](https://www.berrybase.de/search?search=BH1750) · [Electrokit](https://www.electrokit.com/en/search?s=BH1750) |
| **INA219 Energimåler** | `INA219` I2C (`0x40`) strøm-/effektmåler (`R100` / `0,1 Ω` shunt) | Indsættes i serie på `12 V` hovedskinne (high-side) i `HOUSE_01L` for live `V / mA / W` overvågning | [Amazon.de](https://www.amazon.de/s?k=INA219+I2C+Stromsensor) · [BerryBase](https://www.berrybase.de/search?search=INA219) · [Electrokit](https://www.electrokit.com/en/search?s=INA219) |
| **AM312 PIR-sensor** | `AM312` mini PIR bevægelsessensor (`3,3 V` digital udgang) | Kompakt (`Ø10 mm` linse), ingen 5 V krav; monteres i `HOUSE_05L` (Stue) på `GPIO 35` | [Amazon.de](https://www.amazon.de/s?k=AM312+Mini+PIR+Sensor) · [BerryBase](https://www.berrybase.de/search?search=AM312) · [Electrokit](https://www.electrokit.com/en/search?s=AM312) |
| **Reed-kontakt & Magnet** | Magnetisk Reed-kontakt (`NO`, `MC-38` eller glasrør) + `Ø6×2 mm` neodymmagnet | Magnet indsættes i `HOUSE_11` hoveddør; Reed i `HOUSE_07` dørkarm i Gang (`GPIO 27`, `INPUT_PULLUP`) | [Amazon.de](https://www.amazon.de/s?k=Reed+Kontakt+Magnet+6x2mm) · [Electrokit](https://www.electrokit.com/en/search?s=reed+switch) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=reed+switch+NO) |
| **Spjæld-endstop** | Mini mikroswitch (`KW11-3Z` / `SS-5GL` m. rulle/arm, `12,8 mm`) | Registrerer lukket tagspjæld / manuel override i `HOUSE_10L` (`GPIO 13`, `INPUT_PULLUP`) | [Amazon.de](https://www.amazon.de/s?k=Mikroschalter+KW11+Endschalter) · [Electrokit](https://www.electrokit.com/en/search?s=microswitch) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=microswitch+lever) |
| **Vandlækagesensor** | Analog vand-/regnsensor modul (`3,3 V`, gaffel-PCB) | Tilsluttes `GPIO 34` (`ADC1_CH6` — 100 % Wi-Fi-sikker); placeres i lækage-brønd i Toilet på `HOUSE_03R` | [Amazon.de](https://www.amazon.de/s?k=Arduino+Wasserstandssensor+Modul) · [BerryBase](https://www.berrybase.de/search?search=Wassersensor) · [Electrokit](https://www.electrokit.com/en/search?s=water+level+sensor) |
| **Varmeelement (`5,33 W`)** | `27 Ω` `10 W` keramisk cementmodstand (`5 %`) | Giver præcis `P = 12² / 27 = 5,33 W` (sikker overfladetemperatur); monteres i PETG `HOUSE_12a_Heater_Mount` i Stue | [Amazon.de](https://www.amazon.de/s?k=27+Ohm+10W+Zementwiderstand+Keramik) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=27+Ohm+10W+ceramic+resistor) · [Electrokit](https://www.electrokit.com/en/search?s=27+ohm+10W) |
| **HVAC Udsugningsblæser** | `4010` (`40×40×10 mm`) `12 V DC` aksialblæser (`~0,10 A`, `1,2 W`) | Monteres i `Ø38 mm` udsugningskanal på `HOUSE_04L` (Værelse 1); PWM-styres via `AOD4184 Ch1` (`GPIO 25`) | [Amazon.de](https://www.amazon.de/s?k=4010+12V+L%C3%BCfter+40x40x10mm) · [RS DK](https://dk.rs-online.com/web/c/?searchTerm=40x40x10mm+12V+fan) · [Electrokit](https://www.electrokit.com/en/search?s=40x40x10+12V+fan) |
| **Servoer (`3 stk.`)** | `3× SG90` eller `MG90S` `9g` mikro-servo (`180°`) | Tagspjæld (`GPIO 32`), Hoveddør i Gang (`GPIO 33`) & Vindue i Stue (`GPIO 14`); `MG90S` anbefales til lab; forsynes fra `5,00 V` `LM2596S` | [Amazon.de](https://www.amazon.de/s?k=MG90S+SG90+Micro+Servo+9g) · [BerryBase](https://www.berrybase.de/search?search=MG90S) · [Electrokit](https://www.electrokit.com/en/search?s=MG90S) |
| **WS2812B LEDs (6 zoner) & Buzzer** | `20× WS2812B` `5 V` RGB LED-strip (`60 LED/m`) + `330 Ω` + `470 µF` kondensator + Aktiv `3,3 V` piezo-buzzer | 6 zoner (Stue, Køkken, Toilet, Gang, Værelse 1 & 2) på `GPIO 16` via `330 Ω` + `470 µF` over `5 V/GND` (60 % firmware-cap `≤ 0,72 A`); Buzzer på `GPIO 17` i `HOUSE_10R` | [Amazon.de (WS2812B)](https://www.amazon.de/s?k=WS2812B+LED+Strip+5V+60+LED) · [Amazon.de (Buzzer)](https://www.amazon.de/s?k=Aktiv+Buzzer+3.3V+Piezo) · [Electrokit](https://www.electrokit.com/en/search?s=WS2812B) |
| **Kabler & M3 Skruer** | DuPont jumperkabler (`20–30 cm`), `0,5 mm²` silikoneledning, `30×` kabelstrips, `ISO 4762 M3×6/10/12/16` + `4× M3` fingerskruer | Brug `0,5 mm²` silikoneledning til `12 V` varme/blæser (ikke tynde DuPont-kabler til `5,33 W`!); `M3×12` til `X = 0` modulsamling | [Amazon.de (Kabler)](https://www.amazon.de/s?k=Dupont+Kabel+Set+Silikonkabel+20AWG) · [Amazon.de (M3)](https://www.amazon.de/s?k=M3+Zylinderschrauben+DIN+912+Set+R%C3%A4ndelschrauben) · [RS DK (M3)](https://dk.rs-online.com/web/c/?searchTerm=ISO+4762+M3) |
| **3D-Print Filament** | `~280 g` **PETG** + `~610 g` **PLA+** (`1,75 mm`, ~890 g pr. hus) | PETG til kælder, frontplader, varmeholder & tagspjæld; PLA+ til vægge, dæk, tag, dør & vindue | [3DEksperten (PETG/PLA+)](https://www.3deksperten.dk) · [Amazon.de (Filament)](https://www.amazon.de/s?k=PETG+PLA%2B+Filament+1.75mm) |
