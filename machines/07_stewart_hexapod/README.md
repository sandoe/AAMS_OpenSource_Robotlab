# AAMS Pakke 7 — 6-DOF Stewart Platform (Industriel Hexapod, Rev A)

**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · **6-DOF Parallel Kinematik (`X, Y, Z, Roll, Pitch, Yaw`)** med lukket analytisk invers kinematik og **aktiv maritim bølgekompensering (`MPU6050`)**.

## To Industrikonfigurationer i Samme Pakke
1. **`6-RUS` Servo-Stewart (`6× MG996R` + `12× POS3` kugleled):** Lynhurtig 6-akset parallelplatform til dynamisk bølgekompensering, bold-balancering og reguleringsteknik.
2. **`6-UPS` Industriel Lineær-Stewart (6 teleskopiske lineære aktuatorer):** Klassisk PI-type Hexapod med centralt gennemføringshul ($\varnothing\,50\text{ mm}$) i topbordet, kardanophæng i top og bund og høj bæreevne (3–5 kg).

## Mappestruktur
- `01_bom/` — Dansk stykliste (`bom_priser_dkk.csv`, `stykliste.md`)
- `02_print_files/` — Færdige `.3mf`-byggeplader til både `6-RUS` og `6-UPS` (`bambu_orca`, `prusa`, `creality_generic`)
- `03_cad_and_drawings/` — 8 OpenCASCADE `.step`/`.stl`-dele (`STEW_01`..`STEW_08`) + 9 ISO A3 2D-tegninger
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`)
- `06_firmware/` — 6-DOF ESP32 firmware (analytisk Stewart IK + MPU6050 bølgekompensering + Modbus TCP + Web-UI) & Python-klient


6-UPS datum: delta_Z = 155,0 mm mellem pivotplanerne (Z = 34 og 189 mm), L_neutral = 163,77 mm; toppladens underside er Z = 202 mm. Aktuatorinterval 130–195 mm, midtpunkt 162,5 mm. YAML neutral_height_mm er geometrisk autoritet.

6-RUS kræver 6 separate 25T aluminium-skivehorn: Ø25 mm fladt sæde, 4 M3 gevindhuller på Ø16 mm BCD ved 45/135/225/315°, samt servoskrue. STEW_03 har 4× Ø3,2 mm gennemgående huller og Ø7,4 mm centerfrigang; ingen printet spline. Indkøbsmønsteret skal passe præcist; 25T alene specificerer kun servointerfacet. Brug 24 M3 bolte med længde tilpasset hornets gevinddybde. Horn og bolte er ikke prissat i de tidligere totaler.
