# Stykliste (BOM) — AAMS Pakke 2 v2 (20×20 V-Slot 500 mm + GT2 3:1 Paralleldrev)

> **100 % danske leverandører** (`3DEksperten.dk`, `BitByg.dk`, `RS Components DK`, `Matronics.eu`). Ingen udenlandske webshops (ingen Amazon.de, BerryBase, Motedis eller Electrokit).  
> Alle antal stemmer 1:1 overens med [`conveyor_v2_params.yaml`](../_generator/conveyor_v2_params.yaml) og bestod fuld OCCT B-Rep verifikation (`verify_conveyor_v2.py` -> `EXIT 0`).

## Hovedafvigelser ift. Rev N (forrige revision)

- **Udgår helt (0 stk.):** `5×8 mm` akselkobling, `FC-03` optisk speed-gaffel, tilskårne `Ø8×95/125 mm` aksler, `DIN 705 A8` stopringe, aksel-shims og oversavning af `20×20` profiler.
- **Erstattet af (nyt i v2):** `2×` usavede **500 mm `20×20 V-Slot`** profiler, `2× ISO 4014 M8×130` gennemgående stationære akselbolte + nyloc, **parallel NEMA 17** (`X=2,0 mm, Z=28,28 mm`) med `GT2-20T → GT2-210` til integreret **60T GT2-krans** på `V2_04A` (`3,00 : 1`), samt fast monteret **MG996R diverter + 22° sidesliske**.

---

## 1. 3D-Printede Dele (AAMS MK4 2026 PETG · `0 %` Support · 9 Plader)

Alle filer ligger færdig-nestet til Prusa MK4 (`.3mf` + `.bgcode` i [`02_print_files/prusa/`](../02_print_files/prusa/)), Bambu Lab / Orca og Creality (`.3mf`).  
**Samlet slicet forbrug (`PrusaSlicer`):** **879,16 g PETG** (**41 t 05 min 40 s** normal-hastighed inkl. 78 kædeled).

| Plade | Indhold & Eksakt Antal | Filament | Est. Printtid (Normal) |
|---|---|---:|---:|
| `Plate_01_Frame_And_Mounts` | `2× V2_01_Support_Foot`, `1× V2_02L/R`, `1× V2_03L/R`, `1× V2_06`, `1× V2_07`, `2× V2_16_Idler_Retainer_Plate` (`10` emner) | 134,05 g | 5 t 40 m |
| `Plate_02_Drive_Sprockets_GT2` | `1× V2_04A/B/C` (drev m. 60T GT2) + `1× V2_05A/B/C` (strammer) (`6` emner) | 81,98 g | 3 t 48 m |
| `Plate_03_Sprocket_Pins_Brim` | `6× V2_15_Sprocket_Pin_3mm` *(3 mm brim, opretstående Ø3×16,6 mm)* | 0,94 g | 12 m |
| `Plate_04_Glide_Deck` | `2× V2_08_Glide_Deck_Half` *(X 44..240 & 240..436 mm)* | 155,80 g | 6 t 14 m |
| `Plate_05_Electronics_Sensors_Diverter` | `1× V2_09_Electronics_Box`, `1× V2_10_Electronics_Lid`, `1× V2_13_Diverter_Arm` (`3` emner) | 133,76 g | 5 t 29 m |
| `Plate_06_Electronics_Sensors_Diverter_Del2` | `1× V2_11_Sensor_Gantry`, `1× V2_12_Diverter_Mount_MG996R`, `1× V2_14_Side_Chute` (`3` emner) | 134,76 g | 5 t 04 m |
| `Plate_07..09_Chain_Links_x26_Batch1..3` | `3 × 26 = 78× CONV_06_Chain_Link_0Support` *(`76` monterede + `2` reserve)* | 3 × 79,29 g | 3 × 4 t 53 m |

**Samlede v2 STL/STEP-emner:** 22 unikke `V2_*`-filer $\rightarrow$ **30 v2-printemner** + **78 genbrugte kædeled** = **108 printemner** i alt.

---

## 2. Standard-Befæstelse (`62` skruer/bolte · `12` standardmøtrikker · `38` T-møtrikker · `12` skiver)

Alle antal matcher `fastener_totals` og `fastener_schedule` i [`conveyor_v2_params.yaml`](../_generator/conveyor_v2_params.yaml):

| Standardbetegnelse | Antal | Placering & Funktion (verificeret i `verify_conveyor_v2.py`) |
|---|---:|---|
| `ISO 4762 M4×10` Insex | **40** | `38×` i Series-20 M4 T-møtrikker (`4` fødder, `4` drevblokke `X=21/34`, `4` strammere `X=446/458`, `4` dobbelt-skinne motorhus `V2_06`, `2` remskærm, `8` glidebund, `4` e-boks ører, `4` sensorportal, `2` diverterbeslag, `2` sliske) + `2×` trækskruer i `V2_03L/R` |
| `Series-20 M4 Hammer T-nut` | **38** | Alle med `45°` bundfas inden for `500 mm` skinnen (`X ∈ [-6, 463] mm` vs `[-10, 490] mm`, min. `4,0 mm` endeafstand ved remskærm; leje-/strammerblokke ligger ved `X ∈ [16, 463] mm`) |
| `ISO 4032 M4` Sekskantmøtrik | **2** | Sideindlæst i fanglomme (`7,2 AF × 3,3 mm`) i `V2_03L/R` som modhold til trækskruer |
| `ISO 4762 M3×10` Insex | **12** | `4×` NEMA 17 flange, `4×` MG996R servo-ører, `4×` elektronikbokslåg `V2_10` |
| `ISO 4762 M3×20` Insex | **6** | `4×` samlebolte på 3-delte tandhjul (`2` pr. hjul) + `2×` gennem `V2_13` arm til `25T` alu-horn |
| `ISO 4032 M3` Sekskantmøtrik | **8** | `4×` i fanglommer (`5,75 AF × 2,8 mm` på `V2_04A/V2_05A`) + `4×` i `V2_09` lågtårne |
| `ISO 7089 M3` Skive (`Ø7×0,5`) | **4** | Kun på hovedsiden af tandhjulenes `4× M3×20` (`Y=+7,8`); møtriksiden sidder direkte i fanglomme |
| `DIN 9021 M3` Karrosseriskive (`Ø9×0,8`) | **4** | Under NEMA 17 `4× M3×10`-hoveder (`Y=-18,5`); bred lastfordeler med `>=61 %` gennemgående PETG-støtte over spændeslidser |
| `ISO 4762 M2.5×6` + `ISO 4032 M2.5` Møtrik | **2 + 2** | Monterer `TCS34725` RGB-board oppefra under `V2_11` bro |
| `ISO 4014 M8×130` (8.8) | **2** | Gennemgående stationære driv- (`X=0`) og strammeraksler (`X=480`) |
| `DIN 125-A M8` Skive (`Ø16×1,6`) | **4** | `2×` under bolthoveder (`-Y`) + `2×` under nyloc-møtrikker (`+Y`) |
| `ISO 7040 M8` Nyloc-møtrik (`h=8,0`) | **2** | På `+Y`-enden over `112 mm` blokspænd; samlet stak `123,2 mm` $\rightarrow$ `6,8 mm` gevindudhæng |

---

## 3. Indkøbsliste (100 % Danske Butikker — Mekanik, Remdrev & Elektronik)

Detaljeret regneark ligger i [`bom_v2_dkk.csv`](./bom_v2_dkk.csv).  
Prisoverslag (enkeltkøb, inkl. 25 % moms, **ekskl. filament**): **~1.007 kr.** *(med W5500 & MG996R diverter; **~1.156 kr.** inkl. 1 rulle 1 kg PETG)*.  
*(Bemærk: `RS Components DK` er markeret på industrinorm-befæstelse/lejer; deres webside blokerer automatisk `curl` via Akamai WAF, så RS-varenumre verificeres manuelt i browser eller via EAN-indkøbsliste.)*

| Pos | Varenavn / Specifikation | Antal | Dansk Leverandør | Est. Pris (inkl. moms) | Direkte Link |
|---:|---|---:|---|---:|---|
| 1 | **NEMA 17** Steppermotor (`17HS4401` / `JK42HS40-1704`, 40 mm, `Ø5×24 mm`) | 1 stk. | BitByg | 108,00 kr. | [BitByg](https://bitbyg.dk/shop/jk42hs40-1704-stepmotor-nema-17/) |
| 2 | **GT2-20T Alu Tandremshjul** (`Ø5 mm` boring, `6 mm` rem) | 1 stk. | 3DEksperten / RS DK | ~25,00 kr. | [3DEksperten søgning](https://3deksperten.dk/search?q=20T+GT2) |
| 3 | **GT2-210 Lukket Tandrem** (`210 mm` / `105T`, `6 mm` bred) | 1 stk. | 3DEksperten / RS DK | ~35,00 kr. | [3DEksperten søgning](https://3deksperten.dk/search?q=GT2+210) |
| 4 | **20×20 V-Slot Alu-Profil (`500 mm`)** *(alt. 1 m skåret én gang til 2× 500 mm)* | 2 stk. | Matronics / RS DK (`850-8476`) | ~140,00 kr. | [Matronics V-Slot](https://www.matronics.eu/category/mechanics/profile-system/v-slot) |
| 5 | **Stationære Aksler & Skiver (`2× M8×130` ISO 4014 8.8 + `4× DIN 125 M8` + `2× M8 Nyloc`)** | 1 sæt | RS Components DK | ~42,00 kr. | [RS DK (M8×130)](https://dk.rs-online.com/web/c/?searchTerm=ISO+4014+M8+130) |
| 6 | **Kuglelejer `608ZZ`** (`8×22×7 mm`) | 4 stk. | 3DEksperten / RS DK (`618-9957`) | ~60,00 kr. | [3DEksperten søgning](https://3deksperten.dk/search?q=608ZZ) |
| 7 | **Kædestifter `Ø2,0×45,0 mm`** AISI 304 (`76 + 2` reserve) | 78 stk. | RS Components DK | ~39,00 kr. | [RS DK (2×45 pin)](https://dk.rs-online.com/web/c/?searchTerm=2mm+45mm+dowel+pin) |
| 8 | **Skruer & T-møtrikker (`40× M4×10`, `38× M4 T-nut`, `12× M3×10`, `6× M3×20`, `2× M2.5×6`, møtrikker/skiver)** | 1 sæt | 3DEksperten / RS DK | ~72,00 kr. | [3DEksperten T-nuts](https://3deksperten.dk/search?q=M4+T-nut) |
| 9 | **ESP32 DevKit V1 (30-pin) + LM2596S 5V Buck + 2× WAGO 221-415 + sikring/BAT85** | 1 sæt | BitByg / RS DK (`883-7557`) | 130,00 kr. | [BitByg ESP32](https://bitbyg.dk/shop/doit-esp32-30p-iot-mainboard-cp2102/) · [LM2596S](https://bitbyg.dk/shop/dc-step-down-adjustable-regulator-lm2596-low-ripple/) |
| 10 | **BigTreeTech TMC2209 V1.3** Stepperdriver *(UART2 + StallGuard4)* | 1 stk. | 3DEksperten | 79,00 kr. | [3DEksperten TMC2209](https://3deksperten.dk/products/bigtreetech-tmc2209-v1-3) |
| 11 | **W5500 SPI Ethernet LAN-modul** *(valgfrit -49 kr. ved WiFi)* | 1 stk. | BitByg | 49,00 kr. | [BitByg W5500](https://bitbyg.dk/shop/w5500-spi-to-lan-ethernet-network-module/) |
| 12 | **Sensorpakke:** `LJ12A3-4-Z/BX` NPN NO + `TCS34725` RGB + `5× DIN 9021 M6` kulstofstål | 1 sæt | BitByg / RS DK | 110,00 kr. | [BitByg LJ12A3](https://bitbyg.dk/shop/lj12a3-4-zbx-inductive-proximity-sensor-detection-switch-npn-dc6-36v-normally-open/) · [TCS34725](https://bitbyg.dk/shop/rgb-color-sensor-module-tcs34725/) |
| 13 | **MG996R Diverter-pakke:** `MG996R` Servo + `25T` Alu Skivehorn (`Ø25×3`) + separat `6V/3A LM2596S` Buck #2 | 1 sæt | BitByg | ~120,00 kr. | [BitByg MG996R](https://bitbyg.dk/shop/digital-servo-mg996r-180-degrees/) |
| 14 | **PETG Filament** (1 kg rulle — bruger `879 g`) | 1 kg | 3DEksperten | 149,00 kr. | [3DEksperten PETG](https://3deksperten.dk/search?q=PETG) |
