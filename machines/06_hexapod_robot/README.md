# AAMS Pakke 6 — 18-DOF Hexapod Robot (Kompakt `MG90S` + Stor Heavy `MG996R`)

**100 % AAMS Eget Design** · OpenCASCADE B-Rep (`build123d`) · **6 ben × 3 frihedsgrader (Coxa, Femur, Tibia) = 18-DOF**.

## To Komplette Størrelser i Samme Pakke
1. **Kompakt Lab-Hexapod (`18× MG90S`, Ø 320 mm):** ~0,45 kg PETG (3 `.3mf`-plader), perfekt til skrivebordet og undervisning i gangarter & invers kinematik.
2. **Stor Heavy Hexapod (`18× MG996R`, Ø 520 mm):** ~1,1 kg PETG (4 `.3mf`-plader) med `625ZZ` modhold-kuglelejer og top-payload-dæk til kamera/LiDAR/moduler.

## Fælles Styring & Funktioner
- **Controller:** `ESP32-WROOM-32` + **`2× PCA9685`** (`0x40` = venstre 3 ben, `0x41` = højre 3 ben)
- **Gangarter (Gaits):** Tripod (hurtig), Wave (ekstra stabil) og Ripple — styret via indbygget WiFi Web-UI joystick, USB Serial eller Modbus TCP
- **Valgfrie sensorer:** `MPU6050` 6-DOF IMU (live selv-nivellering af krop) + `HC-SR04P` / `VL53L0X` forhindringsundvigelse i front-hovedet

## Mappestruktur
- `01_bom/` — Dansk stykliste (`bom_priser_dkk.csv`, `stykliste.md`)
- `02_print_files/` — Færdige `.3mf`-byggeplader til **både Mini og Heavy** (`bambu_orca`, `prusa`, `creality_generic`)
- `03_cad_and_drawings/` — 14 OpenCASCADE `.step`/`.stl`-dele (`HEX_MINI_01..07` + `HEX_HEAVY_01..07`) + 2D ISO A3 tegningssæt
- `05_assembly_guide/` — IKEA-style samleguide (`samleguide.pdf`)
- `06_firmware/` — 18-DOF ESP32 firmware (analytisk IK + 3 gaits + IMU + Web-UI) & Python-klient
