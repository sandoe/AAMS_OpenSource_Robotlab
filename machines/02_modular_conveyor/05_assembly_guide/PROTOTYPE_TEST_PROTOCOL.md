# Prototype- & Bordtest-Protokol (Rev L1 — Første Fysiske Validering)

> **Status:** Rev L1 er 100 % CAD-verificeret (`0,000 mm³` kollision i OpenCASCADE 8.0), 59-skruers auditeret og analytisk styrkeberegnet ([`styrkeberegning.pdf`](../04_calculations/styrkeberegning.pdf)). Denne protokol bruges ved **første fysiske print og bordtest** for at lukke valideringen før v1.0-release.

---

## Fase 1: `Testplade0` — Printtolerance & Pasning (Go / No-Go)

Print [`Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf`](../02_print_files/prusa/standard/Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf) *før* de øvrige plader (PETG anbefales: `240/245 °C`, `4` vægge, `25 %` gyroid).

| Kontrolpunkt | Nominelt CAD-mål | Acceptkriterium (fysisk pasning) | Hvis for stramt / løst (justér i slicer — fil IKKE i STL!) | Målt / OK? |
| :--- | :---: | :--- | :--- | :---: |
| **`608ZZ` lejesæde** (`CONV_14`) | `Ø22,15 ±0,10 mm` | Fast tommelfingerpres uden revner; sidder plant mod stopskulder | Justér *XY Hole Compensation* i trin på `±0,05 mm` | `[ ]` |
| **Akselboring** (`CONV_04/05/08`) | `Ø8,16 +0,15/-0,05` | `Ø8,0 mm` rundaksel glider let igennem uden slør før pinol spændes | Justér *XY Hole Compensation* `±0,05 mm` | `[ ]` |
| **Kædestift indre øjer** (`CONV_06`) | `Ø2,36 mm` (3 øjer) | `Ø2,0×45,0 mm` stift roterer helt frit ved egenvægt (nul binding) | Tjek elefantfod / flow rate (`0,98–1,00`) | `[ ]` |
| **Kædestift yderøjer** (`CONV_06`) | `Ø1,95 mm` (4 øjer) + `+Y` endestop | Fast håndpres ind fra `-Y` mod `0,80 mm` blindvæg i `+Y` (**udtræk `≥ 20 N`**) | Brug spids tang el. let varmet stift; alm. rundboring uden støtte! | `[ ]` |
| **M3 / M4 møtriklommer** | ISO 4032 (`5,65 / 5,76 / 7,15 mm` AF) | Møtrik klikkes koaksialt i `CONV_04/05/08/14` & `01A/02A` uden at dreje med | Rens evt. 1. lags elefantfod; orientér sekskant parallelt | `[ ]` |
| **Plade 5 `M601` pause** (`CONV_12`) | `Z = 17,20 mm` | `DIN 9021 M6` kulstofstål-skive ligger under dysehøjde før genoptag | Bekræft `0,80 mm` topdækning i mat PLA uden metalglans | `[ ]` |

---

## Fase 2: Mekanisk Tørkørsel (Spændingsløs)

| Test | Fremgangsmåde | Acceptkriterium | Målt / OK? |
| :--- | :--- | :--- | :---: |
| **Rammeplanhed & tværstivere** | Stil samlet 2020-ramme + `2× CONV_11` + `2× CONV_15` på plan bordplade | `0 mm` vipning; nedre Z-lap `M4`-møtrikker i `|Y| ≥ 24,65 mm` klar af kæde | `[ ]` |
| **Koblings-luftspalte** | Mål i `5×8 mm` kobling gennem `CONV_03` sidevindue | `11 + 3,0 + 11 = 25 mm` (aksler rører ikke hinanden) | `[ ]` |
| **Kædespænding & friløb** | Drej drivakslen 2 hele omgange med hånden efter justering med `2× M3×16` (`[-1,0, +2,5] mm`) | Jævn gang, `2–3 mm` bund-nedbøjning, `0` skrab; `2× Ø20` fender-skiver fanger `608ZZ` | `[ ]` |
| **Encoder-centrering** | Drej båndet mens `CONV_08` (sikret m. `DIN 916 M3×6` + møtrik) passerer i `FC-03` | Skive løber midt i gaflen over hele `360°` uden berøring | `[ ]` |
| **Puck-gennemløb** | Skub `Ø35×18 mm` puck gennem `CONV_07` og ud ad `CONV_10` | Fri passage i `37,5 mm` styr; `1,5–2,0 mm` spalte under M12 | `[ ]` |

---

## Fase 3: Elektrisk Bring-Up & Sikkerhedstest (`< 24 V DC SELV`)

> **STOP-REGEL:** Monter **IKKE** `ESP32` eller `W5500`, før punkt 1 og 2 er målt og bestået!

| Trin | Test | Forventet måling / acceptkriterium | Målt / OK? |
| :---: | :--- | :--- | :---: |
| **1** | **Spændingsløs kontinuitet** | Ingen kortslutning mellem `+12–24 V` og `GND`; fælles stjerne-`GND` verificeret | `[ ]` |
| **2** | **`LM2596S` 5,00 V kalibrering** | Multimeter på `OUT+/OUT-`: **`5,00 V ± 0,05 V DC`** (sluk strøm før ESP32 isættes!) | `[ ]` |
| **3** | **`TMC2209` UART2 & `EN` pull-up** | Kontrollér ekstern `10 kΩ` pull-up på `GPIO 27 (EN)` (motor slukket v. reset) & `1 kΩ` på `UART2 (GPIO 16/17)`; send `'?'` $\rightarrow$ `tmc_uart: true`, `StealthChop2` lydløs, `I_RUN ≈ 750 mA` | `[ ]` |
| **4** | **`GPIO 35` M12-beskyttelse** | Multimeter `GPIO 35 -> GND`: **`≈ 3,3 V`** uden metal, **`< 0,7 V`** med puck (**aldrig `> 3,6 V`!**) | `[ ]` |
| **5** | **`GPIO 33` NC-nødstop & `StallGuard4`** | Tryk nødstop / afbryd NC-ledning eller blokér bånd (`DIAG -> GPIO 14`) $\rightarrow$ øjeblikkelig `EN=HIGH`, stopvej `< 10 mm`, kræver aktiv reset (`R`/`CMD_HOME`) | `[ ]` |
| **6** | **Kommunikationstab (watchdog)** | Afbryd seriel master under kørsel $\rightarrow$ `STATE_HOLD_TIMEOUT` efter `50 ms`, kontrolleret bremserampe til `0 mm/s` (`~82 mm` / `1,05 s` ved `150 mm/s`) | `[ ]` |
| **7** | **Encoder & slip-lås (`GPIO 34`)** | 1 kædehjul-omgang (`180 mm`) = eksakt **`20 pulser`** (`9,0 mm/spalte`); blokér bånd $\rightarrow$ `ERR_BELT_SLIP` ved `> 27 mm` | `[ ]` |
| **8** | **RGB + M12 korrelation** | `TCS34725` (`0x29`) skelner alle 5 farver; `25,0 mm` senere udløser kulstofstål-puck M12 | `[ ]` |
| **9** | **30 min. udholdenhed & temp.** | Kør kontinuerligt med 5 pucks i 30 min.: `T_NEMA17 < 65 °C`, `T_TMC2209 < 70 °C`, nul deformation i PETG | `[ ]` |

---

## Prototype-log (udfyldes ved bordtest)
- **Dato / Bygger:** `____-__-__` / `________________`
- **Printer & Filament:** `________________` (PETG struktur / Mat PLA pucks)
- **Målt `LM2596S`:** `____ V` · **Målt `GPIO 35` (fri/metal):** `____ V` / `____ V` · **Max motortemp (30 min):** `____ °C`
- **Noter / evt. afvigelser:** `____________________________________________________________`
