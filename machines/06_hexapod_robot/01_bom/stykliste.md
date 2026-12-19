# Stykliste (BOM) - AAMS Pakke 6: 18-DOF Hexapod Robot (Mini, Heavy, Carrier, Tank)

> Autogenereret af `_generator/generate_hexapod_bom.py` fra `bom_priser_dkk.csv`-data og `02_print_files/prusa_slice_report.json`.
> **Priser er estimerede listepriser inkl. 25 % moms og er ikke live-verificeret mod butikkerne** - tjek lagerstatus og pris foer bestilling.
> Alle leverandoerer er danske: `bitbyg.dk`, `3deksperten.dk`, `dk.rs-online.com`, `modelhobbyshop.dk`, `let-elektronik.dk` (0 udenlandske).

| Variant | Printkoersler | PETG (slicet) | Printtid (MK4, ialt) | Total inkl. moms | Total ekskl. moms |
|---|---:|---:|---:|---:|---:|
| **Kompakt Lab-Hexapod (18x MG90S)** | 4 | 348.8 g | 27 t 8 m | **852,31 kr.** | 681,85 kr. |
| **Stor Heavy Hexapod (18x MG996R)** | 5 | 795.8 g | 58 t 38 m | **1.715,24 kr.** | 1.372,19 kr. |
| **Carrier v2 3:1 Gearet (18x DS3218 270 grader)** | 9 | 1276.3 g | 95 t 29 m | **2.985,63 kr.** | 2.388,50 kr. |
| **Tank T8 Spindel (6x NEMA 17 + 6x swing-servo)** | 7 | 1731.5 g | 128 t 6 m | **2.980,08 kr.** | 2.384,06 kr. |

Printkoersler: Mini 4 / Heavy 5 / Carrier 9 (6 plader + 2 ekstra Chassis Arc + 1 ekstra Tibia) / Tank 7 (3x Chassis Arc + Belly Adapter A og B + 2 Tank-plader). De 17 unikke plader og vaegt pr. plade staar i `02_print_files/README.md`.

Alle varianter bruger `ESP32` + `PCA9685` (`0x40` = hoejre ben 0-2, `0x41` = venstre ben 3-5; Tank: kun `0x40`), `MPU6050` og `HC-SR04P` (indregnet).

Fuld linjeliste pr. variant (9 kolonner, `;`-separeret, `csv.DictReader`-kompatibel): `bom_priser_dkk.csv`.
