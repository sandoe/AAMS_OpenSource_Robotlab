# Stykliste (BOM) — AAMS Pakke 5: 4-Akset SCARA Robot (Rev A)

Alle komponenter er udvalgt fra de samme to danske leverandører (**BitByg.dk** og **3DEksperten.dk**) som resten af AAMS Open-Source Robotlab.

| Pos | Komponent | Antal | Klassesæt (10+ inkl. moms) | Enkeltstk. DK (inkl. moms) | Leverandør |
|---:|---|---:|---:|---:|---|
| 1 | NEMA 17 (`17HS4401`) + BTT TMC2209 V1.3 + 5×8 mm Flex Coupler | 1 sæt | 148 kr. | 277 kr. | 3DEksperten.dk |
| 2 | 2020 V-Slot (300 mm) + T8×8 Spindel (300 mm) m. møtrik + 7× 608ZZ | 1 sæt | 95 kr. | 175 kr. | 3DEksperten.dk |
| 3 | 2× MG996R Metal-Gear (J1/J2) + 2× SG90 (J4 Roll + Griber) | 1 sæt | 145 kr. | 220 kr. | BitByg.dk |
| 4 | ESP32 DevKit + PCA9685 16-ch PWM + LM2596S 5 V Buck + WAGO 221 | 1 sæt | 95 kr. | 155 kr. | BitByg.dk |
| 5 | M3/M4/M5 Skruer, M3 smelteindsatse, T-møtrikker & Ø8 mm aksler | 1 sæt | 42 kr. | 69 kr. | 3DEksperten.dk |
| 6 | PETG / PLA+ Filament (~0,55 kg, 11 unikke STL-dele) | 0,55 kg | 65 kr. | 99 kr. | 3DEksperten.dk |
| | **SAMLET (uden lab-PSU & W5500)** | | **590 kr.** *(472 kr. ekskl.)* | **995 kr.** *(796 kr. ekskl.)* | |

> **Universal værktøjsflange (32 × 18 mm, 4× M3):** SCARA-robottens J4-håndled bruger nøjagtig samme værktøjsflange som **Pakke 3 Delta Robot**, så Parallelgriber, Sugekop (`DELTA_12`), Elektromagnet (`DELTA_15`) og Pen/Plotter (`DELTA_16`) passer direkte på!


Mekaniske revisionsmål (#14–#16): Indre TCP-radius 108.7 mm
(sqrt(150²+130²-2·150·130·cos(45°)) = 108.733 mm).
T8/NEMA17-akse X=32.0 mm; nominelt 42 mm motorhus har 1.0 mm luft til 2020-søjlen.
300 mm T8 monteres fra global Z=45 til 345 mm; topkappe ved Z=284 mm,
øvre 608ZZ fra Z=298.8 til 305.8 mm: 7.0 mm aksialt indgreb.
Lejer: J1=2, J2=2, J4=2, T8-top=1, i alt 7 stk. 608ZZ.
J1/J2/J4 bruger boltet 25T aluminiumskive OD25 x 3.0 mm,
4x M3 på BCD14, Ø3.3 frigang og Ø25.4 x 3.2 sæde; ingen PETG-spline.
Servoens udgang skal være koaksial med lejeaksen eller forbindes med en særskilt
metaltransmission. De eksisterende offset-servolommer modellerer ikke denne
transmission og er derfor endnu ikke en verificeret samlet momentvej.
J4 SG90 har ikke specificeret 25T-kompatibilitet og skal erstattes eller forbindes
via en specificeret adapter før fremstilling.
