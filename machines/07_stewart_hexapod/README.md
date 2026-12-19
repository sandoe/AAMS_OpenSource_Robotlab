# AAMS Pakke 7 — 6-DOF Stewart Platform (Industriel Hexapod, Rev A)

**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · **6-DOF Parallel Kinematik (`X, Y, Z, Roll, Pitch, Yaw`)** med lukket analytisk invers kinematik og **aktiv maritim bølgekompensering (`MPU6050`)**.

## To Industrikonfigurationer i Samme Pakke
1. **`6-RUS` Servo-Stewart (`6× MG996R` + `12× POS3` kugleled):** Lynhurtig 6-akset parallelplatform til dynamisk bølgekompensering, bold-balancering og reguleringsteknik.
2. **`6-UPS` Lineær-Stewart (valgfri/avanceret KONCEPT):** Centralt gennemføringshul ($\varnothing\,50\text{ mm}$) i topbordet og kardanled; lineærdrevet er endnu ikke designet.

## Mappestruktur
- `01_bom/` — Dansk stykliste (`bom_priser_dkk.csv`, `stykliste.md`)
- `02_print_files/` — Færdige `.3mf`-byggeplader til både `6-RUS` og `6-UPS` (`bambu_orca`, `prusa`, `creality_generic`) — alle PETG
- `03_cad_and_drawings/` — 8 OpenCASCADE `.step`/`.stl`-dele (`STEW_01`..`STEW_08`) + 9 ISO A3 2D-tegninger
- `04_calculations/` — `calc_strength.py` (SF ≥ 1,50, strøm, ledningsdimensionering) og `verify_stewart.py` (18 kontroller)
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`)
- `06_firmware/` — 6-DOF ESP32 firmware (analytisk Stewart IK + MPU6050 bølgekompensering + Modbus TCP + Web-UI) & Python-klient


## Status (verificeret)
- **6-RUS** (6× `MG996R`) er den færdigdesignede, verificerede variant. **6-UPS** (lineære aktuatorer) er **valgfri/avanceret koncept**: kun printede huse/led, intet designet lineærdrev. Bæreevne-påstanden "3–5 kg" er fjernet.
- Neutral: `z_home_mm` = 155,0 mm (SSOT `_generator/stewart_params.yaml` = firmware `Z_HOME_MM`), krankvinkel 25,19°, servo 64,81°/115,19° (ikke 90°).
- Min. vægtykkelse alle 8 STL ≥ 1,65 mm (ray-cast), `04_calculations/calc_strength.py` SF ≥ 1,50 (EXIT 0), `04_calculations/verify_stewart.py` 18/18.
- Filament (PrusaSlicer-målt): 6-RUS 656,84 g (plader 1, 2a, 2b, 3); inkl. UPS-plade 1.000,61 g. BOM 6-RUS: 1.350,00 kr. inkl. moms.
