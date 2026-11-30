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
