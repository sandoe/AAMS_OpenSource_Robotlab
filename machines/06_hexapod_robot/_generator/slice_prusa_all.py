#!/usr/bin/env python3
"""Slice alle 17 prusa/*.3mf med PrusaSlicer CLI, log PETG-vaegt (g), tid og support-brug.

Skriver 02_print_files/prusa_slice_report.json og sletter derefter midlertidig gcode-mappe.
Brug: python slice_prusa_all.py                 # alle 17 plader
       python slice_prusa_all.py <delstreng> ...  # kun plader hvis filnavn indeholder delstrengen; resten af rapporten bevares
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRUSA = ROOT / "02_print_files" / "prusa"
OUT = Path("/tmp/prusa_hexapod_test")
REPORT = ROOT / "02_print_files" / "prusa_slice_report.json"


def _secs(txt: str) -> int:
    t = 0
    for n, u in re.findall(r"(\d+)([dhms])", txt):
        t += int(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u]
    return t


def slice_one(f: Path) -> dict:
    g = OUT / (f.stem + ".gcode")
    r = subprocess.run(
        ["prusa-slicer", "--export-gcode", "--dont-arrange", "--loglevel", "2", "-o", str(g), str(f)],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not g.exists():
        raise RuntimeError(f"slice failed {f.name}: {r.stderr[-400:]}")
    txt = g.read_text(errors="replace")
    grams = float(re.search(r"^; filament used \[g\] = ([\d.]+)", txt, re.M).group(1))
    mm = float(re.search(r"^; filament used \[mm\] = ([\d.]+)", txt, re.M).group(1))
    t_norm = re.search(r"^; estimated printing time \(normal mode\) = (.+)$", txt, re.M).group(1).strip()
    cfg = {k: v for k, v in re.findall(r"^; (\w+) = (.*)$", txt, re.M)}
    support_lines = len(re.findall(r"^;TYPE:Support material", txt, re.M))
    return {
        "plate": f.name,
        "filament_g": grams,
        "filament_mm": mm,
        "time": t_norm,
        "time_s": _secs(t_norm),
        "support_layers_with_support": support_lines,
        "perimeters": int(cfg["perimeters"]),
        "fill_density": cfg["fill_density"],
        "fill_pattern": cfg["fill_pattern"],
        "support_style": cfg.get("support_material_style"),
        "support_buildplate_only": cfg.get("support_material_buildplate_only"),
    }


def main() -> int:
    only = sys.argv[1:]
    files = [f for f in sorted(PRUSA.glob("*.3mf")) if not only or any(o in f.name for o in only)]
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    try:
        rows = [slice_one(f) for f in files]
    finally:
        shutil.rmtree(OUT, ignore_errors=True)  # slet gcode-mappen
    if only:  # flet de nyslicede plader ind i den eksisterende rapport
        old = {r["plate"]: r for r in json.loads(REPORT.read_text())["plates"]}
        old.update({r["plate"]: r for r in rows})
        rows_all = [old[k] for k in sorted(old)]
    else:
        rows_all = rows
    tot_g = sum(r["filament_g"] for r in rows_all)
    tot_s = sum(r["time_s"] for r in rows_all)
    REPORT.write_text(json.dumps({"slicer": "PrusaSlicer 2.9.6", "plates": rows_all,
                                  "total_g": round(tot_g, 2), "total_s": tot_s}, indent=1, ensure_ascii=False))
    for r in rows:
        print(f"{r['plate']:80s} {r['filament_g']:7.2f} g  {r['time']:>12s}  support={'JA' if r['support_layers_with_support'] else 'nej'}")
    print(f"N={len(rows)} slicet ({len(rows_all)} i rapport)  TOTAL {tot_g:.2f} g  {tot_s//3600} h {(tot_s%3600)//60} m ; /tmp/prusa_hexapod_test exists={OUT.exists()}")
    return 0 if len(rows_all) == 17 else 1


if __name__ == "__main__":
    sys.exit(main())
