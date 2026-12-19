#!/usr/bin/env python3
"""
AAMS Pakke 4 — test-slice af ALLE 18 Prusa .3mf-plader med PrusaSlicer CLI. EXIT 0 = alt bestået.

For hver plade i 02_print_files/prusa/:
  1. `prusa-slicer --export-gcode` med pladens INDLEJREDE profil -> /tmp/prusa_house_test/  (rc == 0, 0 crashes,
     ingen "gcode path conflicts" i loggen).
  2. Aflæser eksakt slicet filamentvægt (g, med profilens PETG/PLA-densitet) og printtid.
  3. Support-ærlighed: plader UDEN support i profilen probes med auto-support (snug, kun byggeplade).
     De må ikke generere én eneste support-ekstrusion — ellers FEJL (så skal pladen i SUPPORT_PLATES).
     Plader MED support i profilen skal faktisk bruge support (ellers er support aktiveret uden grund).
  4. Skriver 02_print_files/prusa_slice_report.json og sletter /tmp/prusa_house_test/ til sidst.

Kør:  <venv>/bin/python _generator/slice_test_prusa.py
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRUSA = ROOT / "02_print_files" / "prusa"
OUT = Path("/tmp/prusa_house_test")
REPORT = ROOT / "02_print_files" / "prusa_slice_report.json"


def hms_to_min(txt: str) -> float:
    d = h = m = s = 0
    for val, unit in re.findall(r"(\d+)([dhms])", txt):
        v = int(val)
        d, h, m, s = (v, h, m, s) if unit == "d" else (d, v, m, s) if unit == "h" else (d, h, v, s) if unit == "m" else (d, h, m, v)
    return d * 1440 + h * 60 + m + s / 60.0


def cfg_has_support(path: Path) -> bool:
    with zipfile.ZipFile(path) as zf:
        cfg = zf.read("Metadata/Slic3r_PE.config").decode()
    return any(ln.strip("; ").replace(" ", "") == "support_material=1" for ln in cfg.splitlines())


def slice_one(path: Path, probe: bool) -> dict:
    tag = "probe" if probe else "real"
    gcode = OUT / f"{path.stem}.{tag}.gcode"
    log = OUT / f"{path.stem}.{tag}.log"
    cmd = ["prusa-slicer", "--export-gcode", "--output", str(gcode)]
    if probe:
        cmd += ["--support-material", "--support-material-auto", "--support-material-style", "snug",
                "--support-material-buildplate-only", "--support-material-threshold", "0"]
    cmd.append(str(path))
    r = subprocess.run(cmd, capture_output=True, text=True)
    log.write_text(r.stdout + "\n" + r.stderr)
    txt = (r.stdout + r.stderr).lower()
    res = {"rc": r.returncode, "path_conflicts": txt.count("path conflict"), "crash": r.returncode < 0 or r.returncode >= 128}
    if r.returncode == 0 and gcode.exists():
        g = gcode.read_text()
        w = re.search(r"filament used \[g\] = ([\d.]+)", g)
        t = re.search(r"estimated printing time \(normal mode\) = (.+)", g)
        res["weight_g"] = float(w.group(1)) if w else None
        res["time"] = t.group(1).strip() if t else None
        res["time_min"] = hms_to_min(res["time"]) if res["time"] else None
        res["support_extrusions"] = sum(1 for ln in g.splitlines() if ln.startswith(";TYPE:Support"))
    return res


def main() -> int:
    plates = sorted(PRUSA.glob("Plate_*.3mf"))
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    fails: list[str] = []
    rows: list[dict] = []
    with cf.ThreadPoolExecutor(max_workers=9) as ex:
        real = {p: ex.submit(slice_one, p, False) for p in plates}
        probe = {p: ex.submit(slice_one, p, True) for p in plates if not cfg_has_support(p)}
        # NB: probe ligger i samme pulje; gcode-navne er unikke (.probe.gcode)
        real_res = {p: f.result() for p, f in real.items()}
        probe_res = {p: f.result() for p, f in probe.items()}

    print(f"{'Plade':44s} {'rc':>3s} {'konfl.':>6s} {'support':>8s} {'PETG/PLA g':>10s} {'tid':>11s}")
    tot_g = {"PETG": 0.0, "PLA": 0.0}
    tot_min = 0.0
    for p in plates:
        r = real_res[p]
        sup_cfg = cfg_has_support(p)
        mat = "PETG" if ("_PETG_" in p.name or p.name.startswith("Plate_00")) else "PLA"
        ok = r["rc"] == 0 and not r["crash"] and r["path_conflicts"] == 0 and r.get("weight_g")
        if not ok:
            fails.append(f"{p.name}: rc={r['rc']} konflikter={r['path_conflicts']} crash={r['crash']}")
        sup_used = r.get("support_extrusions", 0)
        if sup_cfg and ok and sup_used == 0:
            fails.append(f"{p.name}: support aktiveret men ubrugt")
        if not sup_cfg:
            pr = probe_res[p]
            if pr["rc"] != 0 or pr["path_conflicts"] or pr["crash"]:
                fails.append(f"{p.name}: support-probe fejlede rc={pr['rc']}")
            elif pr.get("support_extrusions", 0) > 0:
                fails.append(f"{p.name}: kræver support ({pr['support_extrusions']} support-linjer) men profilen har ingen")
        if ok:
            tot_g[mat] += r["weight_g"]
            tot_min += r["time_min"]
        rows.append({"plate": p.name, "material": mat, "support_in_profile": sup_cfg, **r,
                     "probe_support_extrusions": None if sup_cfg else probe_res[p].get("support_extrusions")})
        print(f"{p.name:44s} {r['rc']:>3d} {r['path_conflicts']:>6d} {'JA' if sup_cfg else 'nej':>8s} "
              f"{(r.get('weight_g') or 0):>8.2f} g {r.get('time', '-'):>12s}")
    n = len(plates)
    total = {"plates": n, "petg_g": round(tot_g["PETG"], 2), "pla_g": round(tot_g["PLA"], 2),
             "total_g": round(tot_g["PETG"] + tot_g["PLA"], 2), "total_h": round(tot_min / 60.0, 2)}
    print(f"\nPlader: {n} | PETG {total['petg_g']:.1f} g | PLA+ {total['pla_g']:.1f} g | samlet {total['total_g']:.1f} g | "
          f"samlet printtid {total['total_h']:.1f} h")
    REPORT.write_text(json.dumps({"total": total, "plates": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(OUT)
    print(f"Slettede {OUT}; rapport: {REPORT.relative_to(ROOT)}")
    if n != 18:
        fails.append(f"forventede 18 plader, fandt {n}")
    print(f"\nRESULTAT: {'ALLE 18 PLADER OK (rc=0, 0 path conflicts, 0 crashes)' if not fails else f'{len(fails)} FEJL'}")
    for f in fails:
        print(f"  - {f}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
