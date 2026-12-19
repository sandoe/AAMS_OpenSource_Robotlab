# Stykliste (BOM) — AAMS Pakke 7: 6-DOF Stewart Platform (6-RUS, Rev A)

Designet til præcisionspositionering (X, Y, Z, Roll, Pitch, Yaw) og **aktiv maritim bølgekompensering** (`MPU6050` IMU) på Aarhus Maskinmesterskole (AAMS).
Kun danske leverandører: `bitbyg.dk`, `3deksperten.dk`, `dk.rs-online.com`, `let-elektronik.dk`. Priser er **vejledende, inkl. 25 % moms** — verificér ved bestilling (horn, bolte, nødstop og ledning er estimater).

## 6-RUS Servo-Stewart (færdigdesignet variant) — klassesæt (10+)

| Pos | Del | Antal | Enhedspris | Total | Leverandør |
|---:|---|---:|---:|---:|---|
| 1 | `MG996R` metal-gear servo | 6 | 58,00 | 348,00 | bitbyg.dk |
| 2 | `POS3` M3 kugleled (12 stk.) + M3x12 bolte | 1 sæt | 145,00 | 145,00 | 3deksperten.dk |
| 3 | ESP32 + PCA9685 + MPU6050 | 1 sæt | 145,00 | 145,00 | bitbyg.dk |
| 4 | 5 V / 10 A PSU + WAGO 221 | 1 | 115,00 | 115,00 | bitbyg.dk |
| 5 | PETG filament, plade 1+2a+2b+3 (målt **656,84 g**, 190 kr/kg) | 1 | 125,00 | 125,00 | 3deksperten.dk |
| 6 | **Ø25 mm 25T aluminium-servohorn (4× M3 på Ø16 mm BCD, 45/135/225/315°)** | 6 | 34,00 | 204,00 | bitbyg.dk |
| 7 | **M3 hornbolte (A2, 8–10 mm)** | 24 | 1,25 | 30,00 | let-elektronik.dk |
| 8 | **Nødstopknap NC, rød svamp Ø22 mm** (GPIO 32 → GND) | 1 | 149,00 | 149,00 | dk.rs-online.com |
| 9 | Ledning 1,5 mm²/0,75 mm², 10 A træg sikring + holder, 1000 µF elko | 1 | 89,00 | 89,00 | let-elektronik.dk |
| | **TOTAL inkl. moms (Komplet kit)** | | | **1.350,00 kr.** | |
| | TOTAL ekskl. moms | | | 1.080,00 kr. | |
| | Genbrugs-kit (studerende genbruger servoer/led/elektronik/PSU/filamentrester) inkl. / ekskl. moms | | | 849,00 / 679,20 kr. | |

CSV-totalerne i `bom_priser_dkk.csv` er lig summen af linjerne (kontrolleres af `04_calculations/verify_stewart.py`).
Den tidligere total (815 kr.) manglede horn, bolte, nødstop og ledning og byggede på et filamentestimat; **den er erstattet**.

### Filament — målt, ikke gættet (PrusaSlicer 2.9.6, MK4, PETG, 5 perimetre, 30 % gyroid)
| Plade | Gram | Tid |
|---|---:|---:|
| 1 Base plate | 319,29 | 31,3 t |
| 2a Topplatform | 195,75 | 20,5 t |
| 2b Elektronikdæksel | 53,60 | 5,5 t |
| 3 6-RUS servoarme + stænger | 88,20 | 10,2 t |
| **6-RUS i alt (1+2a+2b+3)** | **656,84** | **67,4 t** |
| 4 6-UPS aktuatorhuse (valgfri, koncept) | 343,77 | 34,6 t |
| Alle 5 plader | 1.000,61 | 102,0 t |

Dermed er de tidligere modstridende estimater erstattet af: **0,657 kg for 6-RUS, 1,0 kg inkl. UPS-plade**.

## 6-UPS Lineær-Stewart — VALGFRI / AVANCERET (KONCEPT, ikke i total)
STEW_05/06/07 (plade 4) er kun printede **aktuatorhuse, stempler og kardanled**. Selve lineærdrevet (motor + spindel/encoder, 12 V) er **ikke designet, ikke prissat og ikke testet**; firmwaren har en kompileringsvariant (`STEWART_MODE_LINEAR_UPS 1`) men den er ikke verificeret på hardware. Tidligere påstande om "3–5 kg bæreevne" og ~1.365 kr. er fjernet, da de ikke var dokumenteret.

## Datum og horn
`z_home_mm` = 155,0 mm mellem pivotplanerne (Z = 34 og 189 mm), L_neutral = 163,77 mm; toppladens underside er Z = 202 mm. Neutral krankvinkel 25,19° (servo 64,81°/115,19°). YAML `z_home_mm` er geometrisk autoritet.

6-RUS kræver 6 separate 25T aluminium-skivehorn: Ø25 mm fladt sæde, 4 M3 gevindhuller på Ø16 mm BCD ved 45/135/225/315°, samt servoskrue. STEW_03 har 4× Ø3,2 mm gennemgående huller og Ø7,4 mm centerfrigang; ingen printet spline. 25T alene specificerer kun servointerfacet — bestil med præcist hulmønster.
