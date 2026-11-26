"""
AAMS Shared COTS STEP Loader (build123d / OpenCASCADE 8.0)
==========================================================
Brug i enhver maskin-generator for 100 % nøjagtig kollisionskontrol og
styringskasse-/sensorbeslag-design:

    from _shared.cots_library.cots_loader import load_cots, list_cots
    esp32 = load_cots("esp32_devkit_v1")
    pca   = load_cots("pca9685_16ch")
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml
import build123d as bd

LIB_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = LIB_DIR / "manifest.yaml"


def load_manifest() -> dict[str, Any]:
    return yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))


def list_cots() -> list[str]:
    return list(load_manifest()["parts"].keys())


def load_cots(part_id: str, center_xy: bool = False, z_min_zero: bool = False) -> bd.Shape:
    """Importerer en verificeret open-source STEP-komponent som OpenCASCADE Shape."""
    parts = load_manifest()["parts"]
    if part_id not in parts:
        raise KeyError(f"Ukendt COTS-komponent '{part_id}'. Tilgængelige: {', '.join(sorted(parts))}")
    step_path = LIB_DIR / parts[part_id]["file"]
    shape = bd.import_step(str(step_path))
    if center_xy or z_min_zero:
        bb = shape.bounding_box()
        dx = -0.5 * (bb.min.X + bb.max.X) if center_xy else 0.0
        dy = -0.5 * (bb.min.Y + bb.max.Y) if center_xy else 0.0
        dz = -bb.min.Z if z_min_zero else 0.0
        shape = shape.moved(bd.Pos(dx, dy, dz))
    return shape
