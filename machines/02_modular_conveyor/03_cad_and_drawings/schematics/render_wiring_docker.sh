#!/usr/bin/env bash
# =============================================================================
# AAMS Open-Source Robotlab — Docker A4 El-Skema & WireViz Builder
# 1) Genererer 2 fuld-side A4-landscape IEC/modul-skemaer (SVG + 300 DPI PNG)
#    med rigtige komponenter og 10-12 pt skrift i Docker (aams-schematic:latest).
# 2) Genererer også kabel-BOM og vektor-netliste med WireViz i Docker.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
SCHEM_DOCKER_DIR="$REPO_ROOT/_shared/docker/schematic"
WIREVIZ_DOCKER_DIR="$REPO_ROOT/_shared/docker/wireviz"

if ! docker image inspect aams-schematic:latest >/dev/null 2>&1; then
  echo "Bygger aams-schematic:latest Docker-image..."
  docker build -t aams-schematic:latest "$SCHEM_DOCKER_DIR"
fi

echo "Genererer fuld-side A4-landscape el-skemaer i Docker..."
docker run --rm -u "$(id -u):$(id -g)" -v "$SCRIPT_DIR:/work" aams-schematic:latest /work/generate_conveyor_schematics.py

for base in conveyor_a4_sheet1_power_motor conveyor_a4_sheet2_sensors_io; do
  docker run --rm -u "$(id -u):$(id -g)" --entrypoint rsvg-convert -v "$SCRIPT_DIR:/work" aams-schematic:latest \
    -w 3508 -b white "/work/${base}.svg" -o "/work/${base}.png"
done

if ! docker image inspect aams-wireviz:latest >/dev/null 2>&1; then
  echo "Bygger aams-wireviz:latest Docker-image..."
  docker build -t aams-wireviz:latest "$WIREVIZ_DOCKER_DIR"
fi

echo "Genererer WireViz kabel-BOM (conveyor_wiring.yml) i Docker..."
docker run --rm -u "$(id -u):$(id -g)" -v "$SCRIPT_DIR:/work" aams-wireviz:latest /work/conveyor_wiring.yml

echo "Færdig! A4 el-skemaer (300 DPI) klar i $SCRIPT_DIR:"
ls -lh "$SCRIPT_DIR"/conveyor_a4_sheet*.svg "$SCRIPT_DIR"/conveyor_a4_sheet*.png
