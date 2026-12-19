# Prototype- & Bordtest-Protokol — AAMS 6-DOF Rinnegan Robotarm (Rev I)

> **Status:** Rev I er 100 % CAD-verificeret (`0,000 mm³` kollision over 241 par), skrue-auditeret og analytisk styrkeberegnet ([`styrkeberegning.pdf`](../04_calculations/styrkeberegning.pdf)). Denne protokol bruges ved **første fysiske print og bordtest**.

## Fase 1: `Testplade0` — Lejer, Bajonet & Kæber (Go / No-Go)
| Kontrolpunkt | CAD-mål | Acceptkriterium | Målt / OK? |
| :--- | :---: | :--- | :---: |
| **J6 Quarter-Turn Bajonet (`J6` $\leftrightarrow$ `G1`)** | `Ø19,0 mm` / `23,6 mm` vinger | Drejer rent `90°` i lås; `M3×10` låseskrue (captive M3-møtrik) går ≥ 2,0 mm ned i J6-indeksfordybningen | `[ ]` |
| **Scotch-Yoke griberkæber (`G3/G4` i `G1/G2`)** | `4,0 mm` totalt slag | Kæber glider let uden at binde (`65,2°` åben $\rightarrow$ `39,0°` lukket) | `[ ]` |
| **`6704ZZ` (`Ø27,10 mm`) & `625ZZ` (`Ø16,30 mm`)** | Sæder i `B2/F2/M1` | Fast håndpres uden revner; nul radialt slør | `[ ]` |
| **Rinnegan stålkugler (`Ø2,8 / Ø3,0 mm`)** | 12–16 kugler pr. krans | Jævn rotation i `B1/B2`, `M1/M2`, `J4/J5/J6` uden knas | `[ ]` |

## Fase 2: Elektrisk Bring-Up & Sikkerhedstest (`< 24 V DC SELV`)
| Trin | Test | Forventet måling / acceptkriterium | Målt / OK? |
| :---: | :--- | :--- | :---: |
| **1** | **Spændingskontrol (`PSU` / `LM2596S`)** | `5,00–6,00 V DC` på servo-skinne (+ `1000 µF`), `5,00 V ± 0,05 V` til ESP32 | `[ ]` |
| **2** | **Nulstilling før horn-montering** | Kør alle 7 servoer til `90°` (`1500 µs`) **FØR** servohorn skrues fast | `[ ]` |
| **3** | **`GPIO 26` NC-nødstop & kabelbrud** | Afbryd NC-sløjfe $\Rightarrow$ øjeblikkelig `STATE_ESTOP` (PWM slukket), kræver aktiv reset | `[ ]` |
| **4** | **Mimic $\leftrightarrow$ Serial RT bumpless transfer** | Skift mellem `POT_B..POT_G` (ADC1 `GPIO 32–35`) og PC-styring uden ryk | `[ ]` |
| **5** | **50 ms deadman-watchdog & bord-sikkerhed** | Afbryd USB under bevægelse $\Rightarrow$ stop `< 50 ms`; `Z_tcp >= 5,2 mm` over bord | `[ ]` |
| **6** | **30 min. udholdenhed & temperatur** | `T_DS3218 < 60 °C`, `T_MG996R < 55 °C`, nul deformation i `B1/B2/M1/M2` (PETG) | `[ ]` |
