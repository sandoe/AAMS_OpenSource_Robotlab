# AAMS Pakke 5 — 4-Akset SCARA Robot (`RRPR`, Rev A)
 
> **Prototype: printstop for det fulde sæt.** Læs [designgennemgangen](05_assembly_guide/REV_A_PRINT_HOLD.md) og [printnoterne](02_print_files/README.md) før print, indkøb eller opstart. Rev A-tegningerne er ikke frigivet til motoriseret samling.


**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · Kompatibel med **Pakke 2 Transportbånd Rev K2** og **Pakke 3 Delta-værktøjer**.

## Nøglespecifikationer
- **Kinematik:** 4-akset industriel SCARA (`RRPR`: $\theta_1, \theta_2, Z, \theta_4$) med analytisk invers kinematik (albue-venstre / albue-højre)
- **Rækkevidde:** $L_1 = 150\text{ mm}$, $L_2 = 130\text{ mm}$ → **$R_{\max} = 280\text{ mm}$**
- **Z-akse (lineær løft):** NEMA 17 + T8×8 trapezspindel (250 mm) + TMC2209 UART/StallGuard4 (`Z_tcp = 15–175 mm`, når både bord-pucks og transportbånd!)
- **Værktøjsflange:** `32 × 18 mm` (4× M3) — **100 % kompatibel** med alle Delta-værktøjer (Parallelgriber, Sugekop, Elektromagnet, Pen/Plotter)
- **Nyttelast:** Standard 250–500 g er et oprindeligt designmål, ikke verificeret · **Heavy Duty-opgradering (`MGN12H` + 2× `DS3218` + `MG996R` griber): 1,5–2,0 kg!** (`Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf`)
- **Styring:** ESP32 + PCA9685 + TMC2209 + valgfrit W5500 Ethernet (Modbus TCP) + indbygget Web-UI

## Mappestruktur
- `01_bom/` — Dansk stykliste og budget (`bom_priser_dkk.csv`, `stykliste.md`)
- `02_print_files/` — Geometri og `.3mf` layoutprøver til Bambu/Orca, Prusa MK4 og Creality
- `03_cad_and_drawings/` — 11 OpenCASCADE `.step` / `.stl` filer + 2D ISO A3 tegningssæt
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`) med fotorealistiske Cycles-billeder
- `06_firmware/` — ESP32 firmware (analytisk IK + TMC2209 + Modbus TCP) & Python-klient
