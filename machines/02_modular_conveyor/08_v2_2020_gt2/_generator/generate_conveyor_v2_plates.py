#!/usr/bin/env python3
"""AAMS Pakke 2 v2 - Phase 2a: .3mf build plates + PrusaSlicer .bgcode (MK4, PETG, 0 support).

* Reads conveyor_v2_params.yaml (part quantities = single source of truth).
* Re-uses the AAMS MK4 2026 PETG profile loader from the Rev N `conveyor_print_common.py`
  (imported READ-ONLY via sys.path; its PRINT_DIR is redirected to 08_v2_2020_gt2/02_print_files).
* Nests all 30 V2_* instances + 78 CONV_06_Chain_Link_0Support links (76 + 2 spares).
* Writes identical .3mf plates to prusa/, bambu_orca/, creality_generic/ and slices every
  prusa/*.3mf with `prusa-slicer --export-gcode --binary-gcode` into prusa/bgcode/.
* Build envelope used for ALL plates: X [5.0, 215.05] x Y [5.0, 204.98] (inside MK4 250x210 with >= 5 mm bed
  margin on MK4 [>= 34.95 mm right margin], and fits 220x220 Creality beds with >= 4.95 mm margin), hull-to-hull spacing >= 6 mm.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import trimesh
import yaml

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
REV_N = V2.parent
sys.path.insert(0, str(REV_N / "_generator"))
import conveyor_print_common as cpc  # noqa: E402  (Rev N, read-only)

PRINT_DIR = V2 / "02_print_files"
cpc.PRINT_DIR = PRINT_DIR                    # redirect all writes into the v2 tree (Rev N file untouched)
STL_DIR = PRINT_DIR / "stl"
LINK_STL = REV_N / "02_print_files" / "stl" / "dfm_0support" / "CONV_06_Chain_Link_0Support.stl"
PARAMS = HERE / "conveyor_v2_params.yaml"

GAP = 6.0                                    # mm hull-to-hull (bbox-to-bbox is a conservative bound)
X0, X1, Y0, Y1 = 5.0, 215.05, 5.0, 204.98      # >= 5 mm bed margin; 215 keeps 220 mm beds valid too
BED = (250.0, 210.0)

PLATE_BRIM_MM = {"Sprocket_Pins_Brim": "3"}   # tall thin pins need a brim; all other plates brim 0
PLATE_CFG_OVERRIDES = {
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "perimeters": "3",
    "brim_width": "0",
    "raft_layers": "0",
    "notes": "AAMS Pakke 2 v2 (20x20 V-Slot + GT2): AAMS MK4 2026 PETG profile, 0 support, 3 perimeters, adaptive cubic infill.",
}

GROUPS = {
    "Frame_And_Mounts": ["V2_01", "V2_02", "V2_03", "V2_06", "V2_07", "V2_16", "V2_17"],
    "Drive_Sprockets_GT2": ["V2_04", "V2_05"],
    "Sprocket_Pins_Brim": ["V2_15"],      # 3 mm x 16.6 mm upright pins: plate-wide 3 mm brim (no supports)
    "Glide_Deck": ["V2_08"],
    "Electronics_Sensors_Diverter": ["V2_09", "V2_10", "V2_11", "V2_12", "V2_13", "V2_14"],
}


# ----------------------------------------------------------------------------- packing
def maxrects_pack(sizes, bin_w, bin_h, allow_rot=True):
    """Best-short-side-fit max-rects. sizes: [(key, w, h)] (already inflated by GAP).
    Returns (placed {key:(x,y,rot)}, unplaced keys)."""
    free = [(0.0, 0.0, bin_w, bin_h)]
    placed, left = {}, []
    for key, w, h in sorted(sizes, key=lambda s: -max(s[1] * s[2], 1e-9)):
        best = None
        for fx, fy, fw, fh in free:
            for rot in ((False, True) if allow_rot else (False,)):
                ww, hh = (h, w) if rot else (w, h)
                if ww <= fw + 1e-9 and hh <= fh + 1e-9:
                    score = (min(fw - ww, fh - hh), max(fw - ww, fh - hh))
                    if best is None or score < best[0]:
                        best = (score, fx, fy, ww, hh, rot)
        if best is None:
            left.append(key)
            continue
        _, px, py, ww, hh, rot = best
        placed[key] = (px, py, rot)
        new_free = []
        for fx, fy, fw, fh in free:
            if px >= fx + fw or px + ww <= fx or py >= fy + fh or py + hh <= fy:
                new_free.append((fx, fy, fw, fh))
                continue
            if px > fx:
                new_free.append((fx, fy, px - fx, fh))
            if px + ww < fx + fw:
                new_free.append((px + ww, fy, fx + fw - px - ww, fh))
            if py > fy:
                new_free.append((fx, fy, fw, py - fy))
            if py + hh < fy + fh:
                new_free.append((fx, py + hh, fw, fy + fh - py - hh))
        free = [r for r in new_free
                if not any(o is not r and o[0] <= r[0] and o[1] <= r[1]
                           and o[0] + o[2] >= r[0] + r[2] and o[1] + o[3] >= r[1] + r[3] for o in new_free)]
    return placed, left


def pack_group(instances):
    """instances: [(name, mesh)] -> list of plates, each [(name, mesh, (tx, ty))]."""
    plates, todo = [], {n: m for n, m in instances}
    while todo:
        sizes = [(n, m.extents[0] + GAP, m.extents[1] + GAP) for n, m in todo.items()]
        placed, left = maxrects_pack(sizes, (X1 - X0) + GAP, (Y1 - Y0) + GAP)
        assert placed, f"nothing fits on a plate: {left}"
        plate = []
        for n, (px, py, rot) in placed.items():
            m = todo.pop(n)
            if rot:
                m = m.copy()
                m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
                m.apply_translation([-m.bounds[0][0] - m.extents[0] / 2, -m.bounds[0][1] - m.extents[1] / 2, 0])
            ex, ey = m.extents[0], m.extents[1]
            plate.append((n, m, (round(X0 + 0.02 + px + ex / 2, 3), round(Y0 + 0.02 + py + ey / 2, 3))))
        plates.append(plate)
    return plates


def check_plate(pname, items):
    boxes = []
    for n, m, (tx, ty) in items:
        b = m.bounds
        x0, y0, x1, y1 = b[0][0] + tx, b[0][1] + ty, b[1][0] + tx, b[1][1] + ty
        assert abs(b[0][2]) < 1e-4, (pname, n, "z0")
        assert x0 >= X0 - 1e-6 and y0 >= Y0 - 1e-6 and x1 <= X1 + 1e-6 and y1 <= Y1 + 1e-6, (pname, n, x0, y0, x1, y1)
        for on, ox0, oy0, ox1, oy1 in boxes:
            dx = max(x0 - ox1, ox0 - x1)
            dy = max(y0 - oy1, oy0 - y1)
            assert max(dx, dy) >= GAP - 1e-3, f"{pname}: {n}/{on} gap {max(dx, dy):.2f} < {GAP}"
        boxes.append((n, x0, y0, x1, y1))
    return boxes


# ----------------------------------------------------------------------------- slicing
BAD = re.compile(r"warning|error|empty layer|conflict|unstable|floating|out of|outside|unsupported|bridge", re.I)


def slice_plate(path: Path):
    bg_dir = path.parent / "bgcode"
    bg_dir.mkdir(exist_ok=True)
    out = bg_dir / (path.stem + ".bgcode")
    r = subprocess.run(["/usr/bin/prusa-slicer", "--export-gcode", "--binary-gcode", "--output", str(out), str(path)],
                       text=True, capture_output=True)
    log = (r.stdout + r.stderr).strip()
    hits = [l for l in log.splitlines() if BAD.search(l)]
    ok = r.returncode == 0 and out.is_file() and out.read_bytes()[:4] == b"GCDE" and not hits
    # independent ASCII slice to check toolpath bounds (never stored in the package)
    tmp = Path("/tmp") / f"v2chk_{path.stem}.gcode"
    r2 = subprocess.run(["/usr/bin/prusa-slicer", "--export-gcode", "--binary-gcode=0", "--output", str(tmp), str(path)],
                        text=True, capture_output=True)
    log2 = (r2.stdout + r2.stderr).strip()
    hits += [l for l in log2.splitlines() if BAD.search(l)]
    xs, ys, layers, support = [], [], 0, 0
    for line in tmp.read_text(errors="ignore").splitlines():
        if line.startswith("G1") and " E" in line:
            mx, my = re.search(r" X([-\d.]+)", line), re.search(r" Y([-\d.]+)", line)
            if mx and my:
                xs.append(float(mx.group(1)))
                ys.append(float(my.group(1)))
        elif line.startswith(";LAYER_CHANGE"):
            layers += 1
        elif line.startswith(";TYPE:Support"):
            support += 1
    tmp.unlink(missing_ok=True)
    inb = bool(xs) and min(xs) >= 0 and max(xs) <= BED[0] and min(ys) >= 0 and max(ys) <= BED[1]
    return {"bgcode": str(out.relative_to(V2)), "bytes": out.stat().st_size if out.exists() else 0,
            "returncode": r.returncode, "warnings": hits, "layers": layers, "support_moves": support,
            "extrusion_bbox": [min(xs), min(ys), max(xs), max(ys)] if xs else None,
            "in_bounds": inb, "ok": ok and r2.returncode == 0 and inb and support == 0 and not hits}


# ----------------------------------------------------------------------------- main
def main():
    params = yaml.safe_load(PARAMS.read_text())
    parts = params["parts"]
    n_inst = sum(parts.values())
    assert len(parts) == 23 and n_inst == 31, (len(parts), n_inst)
    belt = params["belt"]
    n_links = belt["n_links_printed"]
    assert n_links == 78 and belt["n_links"] == 76

    cfg = cpc.load_mk4_profile(PLATE_CFG_OVERRIDES)
    for k, v in (("support_material", "0"), ("perimeters", "3"), ("bed_shape", "0x0,250x0,250x210,0x210")):
        assert f"; {k} = {v}" in cfg, k

    meshes = {p: cpc.load_print_mesh(STL_DIR / f"{p}.stl") for p in parts}
    link = cpc.load_print_mesh(LINK_STL)

    # wipe previous v2 plates so stale names never survive a re-run
    for sd in cpc.SLICER_DIRS:
        d = PRINT_DIR / sd
        if d.is_dir():
            for f in list(d.glob("*.3mf")) + list((d / "bgcode").glob("*.bgcode") if (d / "bgcode").is_dir() else []):
                f.unlink()

    plates = []                          # (plate_name, items)
    for gname, prefixes in GROUPS.items():
        inst = []
        for p, q in parts.items():
            if any(p.startswith(pre + "_") or p.startswith(pre) and p[len(pre)] in "LRABC_" for pre in prefixes):
                inst += [(f"{p}_{i + 1}" if q > 1 else p, meshes[p]) for i in range(q)]
        for k, pl in enumerate(pack_group(sorted(inst, key=lambda t: t[0]))):
            plates.append((gname if k == 0 else f"{gname}_Del{k + 1}", pl))
    placed_names = sorted(n for _, pl in plates for n, _, _ in pl)
    assert len(placed_names) == 31, len(placed_names)

    # belt links: 3 x 26 on a fixed grid (4 cols x 7 rows, 54 x 27.1 mm stride)
    ex, ey = link.extents[0], link.extents[1]
    for b in range(3):
        items = []
        for i in range(26):
            r, c = divmod(i, 4)
            items.append((f"CONV_06_Chain_Link_0Support_{b * 26 + i + 1:02d}", link,
                          (round(X0 + 0.02 + ex / 2 + c * (ex + GAP), 3), round(Y0 + 0.02 + ey / 2 + r * (ey + GAP), 3))))
        plates.append((f"Chain_Links_x26_Batch{b + 1}", items))

    manifest, counts = [], {}
    for idx, (gname, items) in enumerate(plates, start=1):
        pname = f"Plate_{idx:02d}_{gname}"
        check_plate(pname, items)
        pcfg = cfg if gname not in PLATE_BRIM_MM else cpc.load_mk4_profile(
            {**PLATE_CFG_OVERRIDES, "brim_width": PLATE_BRIM_MM[gname]})
        cpc.write_3mf(f"{pname}.3mf", items, pcfg, printers=("prusa", "bambu_orca", "creality_generic"),
                      folder="", gap=GAP)
        for n, _, _ in items:
            base = re.sub(r"_(\d+)$", "", n) if not n.startswith("CONV_06") else "CONV_06_Chain_Link_0Support"
            base = base if base in parts or base.startswith("CONV_06") else n
            counts[base] = counts.get(base, 0) + 1
        manifest.append({"plate": f"{pname}.3mf", "parts": [n for n, _, _ in items]})
        print(f"[3MF] {pname}.3mf  {len(items):2d} parts")

    # 1:1 quantity check against params
    for p, q in parts.items():
        assert counts.get(p) == q, (p, counts.get(p), q)
    assert counts["CONV_06_Chain_Link_0Support"] == 78
    assert sum(v for k, v in counts.items() if k.startswith("V2_")) == 31
    print(f"QTY OK: 23 V2 part types / 31 V2 instances + 78 chain links on {len(plates)} plates")

    # slice every prusa plate
    results, bad = {}, 0
    for f in sorted((PRINT_DIR / "prusa").glob("*.3mf")):
        res = slice_plate(f)
        results[f.name] = res
        bad += 0 if res["ok"] else 1
        print(f"[SLICE] {f.name}: rc={res['returncode']} warnings={len(res['warnings'])} layers={res['layers']} "
              f"support_moves={res['support_moves']} in_bounds={res['in_bounds']} -> {res['bgcode']}")
        for w in res["warnings"]:
            print("   !!", w)
    (PRINT_DIR / "plates_manifest_v2.json").write_text(json.dumps(
        {"bed_mm": BED, "usable_xy_mm": [X0, Y0, X1, Y1], "gap_mm": GAP, "profile": "AAMS MK4 2026 PETG",
         "plates": manifest, "slicer": results, "totals": counts}, indent=1))
    n_files = sum(len(list((PRINT_DIR / s).glob("*.3mf"))) for s in cpc.SLICER_DIRS)
    print(f"3MF files: {n_files} ({len(plates)} x 3 slicer dirs); bgcode: {len(results)}; slicer failures/warnings: {bad}")
    assert bad == 0, "slicer reported errors/warnings"
    assert n_files == 3 * len(plates)


if __name__ == "__main__":
    main()
