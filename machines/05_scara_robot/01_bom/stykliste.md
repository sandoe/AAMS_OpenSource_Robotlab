# Stykliste (BOM) — AAMS Pakke 5: 4-Akset SCARA Robot (Rev A, direkte-drev)

Alle komponenter købes hos fire danske leverandører: **BitByg.dk**, **3DEksperten.dk**, **dk.rs-online.com** og **let-elektronik.dk**. Alle linjer er prissat (ingen "Ikke prissat"-poster). Totalen svarer 1:1 til summen af linjerne i `bom_priser_dkk.csv`. Filamentpris er en **budgetantagelse på 200 kr./kg inkl. moms**.

> ⚠️ **Ærlig begrænsning (direkte-drev):** MG996R's interne udgangsleje bærer **hele armlasten** (ingen ekstern J-lejring), og producenten oplyser **ikke** tilladt bøjningsmoment → hold nyttelast **≤ 100 g** (undervisning). MG996R-batches varierer i mekanisk vandring mellem **~159° og 180°** — **verificér vandringen ved indkøb** (J2 kræver 165°).


| Pos | Komponent | Antal | Klassesæt (10+ inkl. moms) | Enkeltstk. DK (inkl. moms, vejl.) | Leverandør |
|---:|---|---:|---:|---:|---|
| 1 | NEMA 17 (`17HS4401`) + BTT TMC2209 V1.3 + 5×8 mm Flex Coupler | 1 sæt | 148 kr. | 277 kr. | 3DEksperten.dk |
| 2 | 2020 V-Slot (300 mm) + T8×8 Spindel (**300 mm**) m. møtrik + **1× 608ZZ** (kun T8-top) | 1 sæt | 90 kr. | 170 kr. | 3DEksperten.dk |
| 3 | 2× MG996R Metal-Gear (J1/J2) + 2× SG90 (J4 Roll + Griber) | 1 sæt | 145 kr. | 220 kr. | BitByg.dk |
| 4 | ESP32 DevKit + PCA9685 16-ch PWM + LM2596S 5 V Buck + WAGO 221 *(W5500 er valgfri, se nedenfor)* | 1 sæt | 95 kr. | 155 kr. | let-elektronik.dk |
| 5 | M2/M3/M4/M5 Skruer, M3 spændeskiver Ø7 (ISO 7089), M3 smelteindsatse, T-møtrikker (ingen akselstifter) | 1 sæt | 38 kr. | 60 kr. | dk.rs-online.com |
| 6 | PETG/PLA Filament, **788,87 g** (4 plader, PrusaSlicer) × 200 kr./kg = 157,77 kr. | 0,79 kg | 158 kr. | 239 kr. | 3DEksperten.dk |
| 7 | 2× 25T aluminium servohorn OD25 × 3,0 mm, BCD14, 4× M3-gevind (J1/J2) | 2 stk. | 44 kr. | 70 kr. | BitByg.dk |
| | **SAMLET (uden lab-PSU, uden valgfri W5500)** | | **718 kr.** *(574,40 kr. ekskl.)* | **1.191 kr.** *(952,80 kr. ekskl.)* | |

Genbrugs-kit: 347 kr. inkl. moms (277,60 kr. ekskl.).

**Valgfri SPI-udvidelse (ikke i totalen):** W5500 Ethernet-modul (let-elektronik.dk) til Modbus TCP over kabel. Uden W5500 kører styringen via WiFi og USB Serial.

## Filamentvægt og printtid (PrusaSlicer 2.x, MK4 0,4 mm, 0,20 mm QUALITY, 4 perimeters, 30 % gyroid)

| Plade | Materiale | Filament | Printtid |
|---|---|---:|---:|
| 1 Base + Z-vogn + topkappe | PETG | 365,51 g | 1 d 4 t 56 min 9 s |
| 2 Overarm + underarm + flange | PETG | 198,69 g | 15 t 56 min 27 s |
| 3 Elektronikboks + låg + griber | PETG | 135,34 g | 10 t 56 min 6 s |
| 4 Sorteringsbakke | PLA | 89,33 g | 6 t 51 min 5 s |
| **Standard i alt** | | **788,87 g** | **62 t 39 min 47 s** |
| Heavy Duty (valgfri, ikke i totalen) | PETG | 542,61 g | 1 d 19 t 32 min 59 s |

Plade 1, 3 og HD bruger snug support kun fra byggepladen (PETG). Byggeplade: Prusa MK4 **250 × 210 mm**.

> **Universal værktøjsflange (32 × 18 mm, 4× M3):** J4-håndleddet bruger samme værktøjsflange som **Pakke 3 Delta Robot**.

## Mekaniske revisionsmål
- Indre TCP-radius 108,7 mm (√(150²+130²−2·150·130·cos 45°) = 108,733 mm), L1 = 150 mm, L2 = 130 mm.
- T8/NEMA17-akse X = 32,0 mm; 300 mm T8 fra global Z = 45 til 345 mm; topkappe Z = 284 mm; 608ZZ i topkappen: 7,0 mm aksialt indgreb.
- **Direkte-drev (koaksial momentvej):** J1/J2 MG996R og J4 SG90 har udgangsaksen i leddets akse. Servohornet (25T alu, OD25 × 3,0, BCD14, 4× M3-gevind; SG90: rundhorn OD20 × 2,0) sidder i en Ø25,4 × 3,2 hhv. Ø20,4 hornlomme i den tilstødende arm/flange. **J1/J2:** 4× Ø3,3 mm M3 gennemgangshuller i PETG, bolte med Ø7 skive gevindskåret i alu-hornet, Ø6,2 mm centeradgang. **J4 (SG90):** 4× Ø1,9 mm pilothuller (BCD14) + Ø4,2 mm centeradgang, 8 mm flange. Der er derfor **ingen Ø8 mm J1-stift og ingen 608ZZ i J1/J2/J4**; lejerne er kun 1× 608ZZ i T8-topkappen.
- Ledområder (ærlige servoområder, 0–180°): J1 ±90°, J2 −135…+30° (kun albue-højre), J4 ±90°.
