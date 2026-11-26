# AAMS Fælles COTS STEP-Komponentkatalog (`_shared/cots_library`)

Verificerede, 100 % gratis open-source **STEP (B-Rep)** 3D-modeller til brug ved design af nye styringskasser, sensorbeslag, motorophæng og kollisionstjek i OpenCASCADE (`build123d`).

Alle 22 `.step`-filer i [`step/`](step/) er importeret og målt direkte i OpenCASCADE (`manifest.yaml`), så mål, hulafstande og frigange stemmer 100 % med fysiske komponenter.

## Brug direkte i Python / `build123d`

```python
from _shared.cots_library.cots_loader import load_cots, list_cots

esp32 = load_cots("esp32_devkit_v1", center_xy=True, z_min_zero=True)
pca   = load_cots("pca9685_16ch", center_xy=True, z_min_zero=True)
tof   = load_cots("vl53l4cd_tof", center_xy=True, z_min_zero=True)
```

Til **ISO-skruer, møtrikker, skiver og standardkuglelejer** anbefales desuden `bd_warehouse` direkte i `uv run --with build123d --with bd_warehouse`.

## Opdatering / genverifikation

```bash
uv run --with build123d --with pyyaml python3 _shared/cots_library/fetch_cots.py
```

## Kilder & Licenser
- **Adafruit CAD Parts** (`adafruit/Adafruit_CAD_Parts`, MIT / CC-BY-SA)
- **FreeCAD Official Library** (`FreeCAD/FreeCAD-library`, CC-BY-3.0)
- **Supplerende kataloger til nye komponenter:** `earthtojake/step.parts` (12.000+ STEP-modeller), `KiCad/kicad-packages3D` og `gumyr/bd_warehouse`.
