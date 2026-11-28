# Elektriske Ledningsplaner (Docker + WireViz) — Pakke 2: Transportbånd (Rev K1)

Denne mappe indeholder open-source **WireViz** ledningsplaner som kode (YAML), der automatisk genererer farvekodede, pin-nøjagtige el-diagrammer (`SVG`, højopløselig `PNG`, interaktiv `HTML` og kabel-`BOM` i `.tsv`) i en isoleret Docker-container.

## Filer
- **`conveyor_sheet1_power_motor.yml`** — **Ark 1 (A4-optimeret):** Lab-PSU, 3 A sikring + hovedafbryder, WAGO #1 (+V, 4/5) & WAGO #2 (0 V, 5/5), LM2596S Buck (5,00 V), 100 µF ≥ 35 V/50 V afkoblingskondensator, TMC2209 (16× microstep), NEMA 17 og ESP32 Power/STEP/DIR/EN.
- **`conveyor_sheet2_sensors_io.yml`** — **Ark 2 (A4-optimeret):** ESP32 3,3 V & GPIO ↔ M12 induktiv sensor (`LJ12A3-4-Z/BX`) via Schottky `BAT85/1N5819` + 10 kΩ pull-up på `GPIO 35`, `TCS34725` RGB (`I2C 0x29`), `FC-03` optisk encoder (`KUN 3,3 V!`) og `SAFE_01` NC-stop + Jog-knap.
- **`conveyor_wiring.yml`** — **Samlet oversigt (1-ark):** Alle kredsløb i én zoombar vektorfil (`conveyor_wiring.svg` / `conveyor_wiring.html`).

## Regenerér diagrammerne med 1 kommando (kræver kun Docker)
```bash
chmod +x render_wiring_docker.sh
./render_wiring_docker.sh
```
Docker-imaget bygges automatisk fra `_shared/docker/wireviz/Dockerfile` (`python:3.12-slim` + `graphviz` + `librsvg2-bin` + `wireviz==0.4.1`).
