# AAMS Pakke 5 — 4-Akset SCARA Robot (`RRPR`, Rev A)

**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · Kompatibel med **Pakke 2 Transportbånd Rev K2** og **Pakke 3 Delta-værktøjer**.

## Nøglespecifikationer
- **Kinematik:** 4-akset industriel SCARA (`RRPR`: $\theta_1, \theta_2, Z, \theta_4$) med analytisk invers kinematik (albue-venstre / albue-højre)
- **Rækkevidde:** $L_1 = 150\text{ mm}$, $L_2 = 130\text{ mm}$ → **$R_{\max} = 280\text{ mm}$**
- **Z-akse (lineær løft):** NEMA 17 + T8×8 trapezspindel (300 mm) + TMC2209 UART/StallGuard4 (`Z_tcp = 15–175 mm`, når både bord-pucks og transportbånd!)
- **Værktøjsflange:** `32 × 18 mm` (4× M3) — **100 % kompatibel** med alle Delta-værktøjer (Parallelgriber, Sugekop, Elektromagnet, Pen/Plotter)
- **Nyttelast:** Standard **250–500 g** (maks. 1 kg) · **Heavy Duty-opgradering (`MGN12H` + 2× `DS3218` + `MG996R` griber): 1,5–2,0 kg!** (`Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf`)
- **Styring:** ESP32 + PCA9685 + TMC2209 + valgfrit W5500 Ethernet (Modbus TCP) + indbygget Web-UI

## Mappestruktur
- `01_bom/` — Dansk stykliste og budget (`bom_priser_dkk.csv`, `stykliste.md`)
- `02_print_files/` — Færdige `.3mf` byggeplader til Bambu/Orca, Prusa MK4 og Creality
- `03_cad_and_drawings/` — 11 OpenCASCADE `.step` / `.stl` filer + 2D ISO A3 tegningssæt
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`) med fotorealistiske Cycles-billeder
- `06_firmware/` — ESP32 firmware (analytisk IK + TMC2209 + Modbus TCP) & Python-klient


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
