#!/usr/bin/env bash
# =============================================================================
# AAMS Open-Source Robotlab — Fælles LaTeX PDF-Bygger (_shared/latex/build_pdf.sh)
# =============================================================================
# Brug: ./_shared/latex/build_pdf.sh machines/02_modular_conveyor/04_calculations/styrkeberegning.tex
# Sætter automatisk TEXINPUTS til _shared/latex/, så alle .tex-filer blot bruger
# \usepackage{aams_engineering} uden skrøbelige relative stier.
# =============================================================================
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Brug: $0 <sti/til/dokument.tex>" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEX_FILE="$(realpath "$1")"
TEX_DIR="$(dirname "$TEX_FILE")"
TEX_BASE="$(basename "$TEX_FILE")"

export TEXINPUTS="${SCRIPT_DIR}//:${TEX_DIR}//:${TEXINPUTS:-}"

cd "$TEX_DIR"
latexmk -pdf -interaction=nonstopmode -halt-on-error "$TEX_BASE"
latexmk -c "$TEX_BASE" >/dev/null 2>&1 || true
rm -f "${TEX_BASE%.tex}.fls" "${TEX_BASE%.tex}.fdb_latexmk" "${TEX_BASE%.tex}.xdv"

echo "[OK] Kompileret: ${TEX_FILE%.tex}.pdf"
