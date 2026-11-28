#!/usr/bin/env bash
# =============================================================================
# AAMS Open-Source Robotlab — Docker WireViz Schematic Builder
# Bygger det lokale aams-wireviz Docker-image (hvis det mangler) og genererer
# farvekodede ledningsplaner (SVG, 2400px PNG, HTML & kabel-BOM) fra YAML.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
DOCKER_DIR="$REPO_ROOT/_shared/docker/wireviz"

if ! docker image inspect aams-wireviz:latest >/dev/null 2>&1; then
  echo "Bygger aams-wireviz:latest Docker-image..."
  docker build -t aams-wireviz:latest "$DOCKER_DIR"
fi

SHEETS=(
  "conveyor_sheet1_power_motor"
  "conveyor_sheet2_sensors_io"
  "conveyor_wiring"
)

for base in "${SHEETS[@]}"; do
  echo "Genererer WireViz: ${base}.yml ..."
  docker run --rm -u "$(id -u):$(id -g)" -v "$SCRIPT_DIR:/work" aams-wireviz:latest "/work/${base}.yml"
  docker run --rm -u "$(id -u):$(id -g)" --entrypoint rsvg-convert -v "$SCRIPT_DIR:/work" aams-wireviz:latest \
    -w 2400 -b white "/work/${base}.svg" -o "/work/${base}_hires.png"
done

echo "Færdig! Alle WireViz-ark genereret i $SCRIPT_DIR:"
ls -lh "$SCRIPT_DIR"/*.svg "$SCRIPT_DIR"/*_hires.png
