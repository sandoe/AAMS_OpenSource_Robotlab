#!/usr/bin/env python3
"""
AAMS Pakke 4 — Verifikation af issues #11, #12 og #12a
=====================================================
#11  : HOUSE_01L/01R kælder — 1 solid, vandtæt, 0 løse skaller (STEP + STL) og 0,000 mm³
       interferens mod alle øvrige 23 dele i samlet position.
#12  : HOUSE_03R STL + mesh i Plate_04 — 0 non-manifold kanter (>2 flader), 0 åbne kanter.
       Skal-optælling + fortegnsbestemt volumen for HOUSE_04L/04R/05L/05R (lukkede hulrum?).
#12a : Alle Prusa .3mf plader — ingen materialeblanding, indlejret Slic3r_PE.config med korrekt
       filament_type, passer i Prusa MK4 (250 x 210 mm), 0 parvise 3D mesh-kollisioner.

Kør:  <venv>/bin/python _generator/verify_issues_11_12_12a.py
"""
from __future__ import annotations

import itertools
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT = GEN_DIR.parent
STEP_DIR = ROOT / "03_cad_and_drawings" / "step"
STL_DIR = ROOT / "02_print_files" / "stl"
PRINT_DIR = ROOT / "02_print_files"
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
MK4_X, MK4_Y = 250.0, 210.0
PETG_REQUIRED = ("HOUSE_01L", "HOUSE_01R", "HOUSE_02L", "HOUSE_02R", "HOUSE_12a")

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(f"    [{'PASS' if cond else 'FAIL'}] {msg}")
    if not cond:
        FAILS.append(msg)


# ------------------------------------------------------------------------------------------
# Mesh-topologi
# ------------------------------------------------------------------------------------------
def mesh_topology(m: trimesh.Trimesh) -> dict:
    m = trimesh.Trimesh(vertices=m.vertices, faces=m.faces, process=True)  # svejs vertices
    edges = np.sort(m.edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    bodies = m.split(only_watertight=False)
    return {
        "watertight": bool(m.is_watertight),
        "nonmanifold": int((counts > 2).sum()),
        "boundary": int((counts == 1).sum()),
        "bodies": len(bodies),
        "body_vols": sorted((float(b.volume) for b in bodies), reverse=True),
        "volume": float(m.volume),
        "mesh": m,
    }


def fmt_vols(vols: list[float]) -> str:
    return "[" + ", ".join(f"{v:+.3f}" for v in vols) + "] mm³"


def step_topology(path: Path) -> dict:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    import build123d as bd

    shp = bd.import_step(str(path))
    w = shp.wrapped
    solids, shells, shell_vols = 0, 0, []
    ex = TopExp_Explorer(w, TopAbs_SOLID)
    while ex.More():
        solids += 1
        ex.Next()
    ex = TopExp_Explorer(w, TopAbs_SHELL)
    while ex.More():
        shells += 1
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(ex.Current(), props)
        shell_vols.append(props.Mass())
        ex.Next()
    return {"solids": solids, "shells": shells, "shell_vols": sorted(shell_vols, reverse=True),
            "volume": float(shp.volume)}


def read_3mf(path: Path) -> tuple[list[tuple[str, trimesh.Trimesh]], str | None]:
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        cfg = zf.read("Metadata/Slic3r_PE.config").decode() if "Metadata/Slic3r_PE.config" in zf.namelist() else None
    objs = []
    for o in root.iter(f"{NS}object"):
        vs = np.array([[float(v.get(a)) for a in "xyz"] for v in o.iter(f"{NS}vertex")])
        fs = np.array([[int(t.get(a)) for a in ("v1", "v2", "v3")] for t in o.iter(f"{NS}triangle")])
        objs.append((o.get("name"), trimesh.Trimesh(vertices=vs, faces=fs, process=True)))
    return objs, cfg


def cfg_value(cfg: str, key: str) -> str | None:
    for line in cfg.splitlines():
        s = line.lstrip("; ").strip()
        if s.startswith(key + " ") or s.startswith(key + "="):
            return s.split("=", 1)[1].strip()
    return None


# ------------------------------------------------------------------------------------------
def verify_11() -> None:
    print("\n=== #11  HOUSE_01L / HOUSE_01R kælder (montageører) ===")
    for name in ("HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic"):
        st = step_topology(STEP_DIR / f"{name}.step")
        mt = mesh_topology(trimesh.load(STL_DIR / f"{name}.stl", force="mesh"))
        print(f"  {name}")
        print(f"    STEP: Solids={st['solids']}  Shells={st['shells']}  V={st['volume']:.3f} mm³")
        print(f"    STL : Watertight={mt['watertight']}  Bodies={mt['bodies']}  NonManifold={mt['nonmanifold']}"
              f"  Boundary={mt['boundary']}  Body-V={fmt_vols(mt['body_vols'])}")
        check(st["solids"] == 1 and st["shells"] == 1, f"{name} STEP: 1 solid / 1 shell")
        check(mt["watertight"] and mt["bodies"] == 1 and mt["nonmanifold"] == 0 and mt["boundary"] == 0,
              f"{name} STL: vandtæt, 1 krop, 0 løse skaller")

    print("  Interferens i samlet position (B-Rep boolean, alle 23 øvrige dele):")
    sys.path.insert(0, str(GEN_DIR))
    import generate_house_occt_cad as gen  # noqa: E402

    parts = gen.build_all_house_parts()
    for name in ("HOUSE_01L_Basement_Power", "HOUSE_01R_Basement_Logic"):
        a = parts[name]
        abb = a.bounding_box()
        worst = 0.0
        for other, b in parts.items():
            if other == name:
                continue
            bbb = b.bounding_box()
            if (abb.max.X < bbb.min.X or bbb.max.X < abb.min.X or abb.max.Y < bbb.min.Y
                    or bbb.max.Y < abb.min.Y or abb.max.Z < bbb.min.Z or bbb.max.Z < abb.min.Z):
                continue
            inter = a & b
            v = float(inter.volume) if inter is not None else 0.0
            worst = max(worst, v)
            if v > 1e-6:
                print(f"    {name} ∩ {other} = {v:.3f} mm³")
        print(f"    {name}: maks. interferens = {worst:.3f} mm³")
        check(worst < 1e-3, f"{name}: 0,000 mm³ interferens")


def verify_12() -> None:
    print("\n=== #12  HOUSE_03R mesh + interne hulrum i 04L/04R/05L/05R ===")
    mt = mesh_topology(trimesh.load(STL_DIR / "HOUSE_03R_Ground_Floor_R.stl", force="mesh"))
    print(f"  HOUSE_03R STL : Watertight={mt['watertight']}  NonManifold(>2)={mt['nonmanifold']}  "
          f"Boundary={mt['boundary']}  Bodies={mt['bodies']}")
    check(mt["watertight"] and mt["nonmanifold"] == 0 and mt["boundary"] == 0, "HOUSE_03R STL 100 % manifold")
    objs, _ = read_3mf(PRINT_DIR / "prusa" / "Plate_04_PLA_Floors_Right.3mf")
    for oname, m in objs:
        t = mesh_topology(m)
        print(f"  Plate_04 3MF [{oname}]: Watertight={t['watertight']}  NonManifold(>2)={t['nonmanifold']}  "
              f"Boundary={t['boundary']}  Bodies={t['bodies']}")
        check(t["watertight"] and t["nonmanifold"] == 0 and t["boundary"] == 0, f"Plate_04 {oname} 100 % manifold")

    for name in ("HOUSE_04L_Upper_Floor_L", "HOUSE_04R_Upper_Floor_R", "HOUSE_05L_Wall_Back_L", "HOUSE_05R_Wall_Back_R"):
        st = step_topology(STEP_DIR / f"{name}.step")
        t = mesh_topology(trimesh.load(STL_DIR / f"{name}.stl", force="mesh"))
        neg = [v for v in t["body_vols"] if v < 0]
        print(f"  {name}")
        print(f"    STEP: Solids={st['solids']}  Shells={st['shells']}  Shell-V={fmt_vols(st['shell_vols'])}")
        print(f"    STL : Bodies={t['bodies']}  Negative skaller={len(neg)}  Body-V={fmt_vols(t['body_vols'])}"
              f"  Watertight={t['watertight']}  NonManifold={t['nonmanifold']}")
        check(st["shells"] == 1 and t["bodies"] == 1 and not neg, f"{name}: 0 lukkede hulrum (1 skal)")


def verify_12a() -> None:
    print("\n=== #12a  Plader, materialer & Prusa MK4 profiler ===")
    for slicer in ("prusa", "bambu_orca", "creality_generic"):
        names = sorted(p.name for p in (PRINT_DIR / slicer).glob("*.3mf"))
        mixed = [n for n in names if "BackWall_L_and_Fronts" in n]
        print(f"  {slicer:17s}: {len(names)} plader")
        check(not mixed, f"{slicer}: gammel blandet Plate_07_PLA_BackWall_L_and_Fronts fjernet")
    prusa_names = sorted(p.name for p in (PRINT_DIR / "prusa").glob("*.3mf"))
    for slicer in ("bambu_orca", "creality_generic"):
        check(sorted(p.name for p in (PRINT_DIR / slicer).glob("*.3mf")) == prusa_names,
              f"{slicer}: samme pladenavne som prusa/")

    print(f"  {'Plade':42s} {'Fil.':5s} {'Temp':>4s} {'Bed':>3s}  {'X-range':>15s} {'Y-range':>15s}  Kollision  Dele")
    for path in sorted((PRINT_DIR / "prusa").glob("*.3mf")):
        objs, cfg = read_3mf(path)
        plate_mat = "PETG" if ("PETG" in path.name or path.name.startswith("Plate_00")) else "PLA"
        fil = cfg_value(cfg, "filament_type") if cfg else None
        temp = cfg_value(cfg, "temperature") if cfg else None
        bed = cfg_value(cfg, "bed_temperature") if cfg else None
        model = cfg_value(cfg, "printer_model") if cfg else None
        allv = np.vstack([m.vertices for _, m in objs])
        lo, hi = allv.min(axis=0), allv.max(axis=0)
        worst = 0.0
        for (n1, m1), (n2, m2) in itertools.combinations(objs, 2):
            b1, b2 = m1.bounds, m2.bounds
            if np.any(b1[1] < b2[0]) or np.any(b2[1] < b1[0]):
                continue
            inter = trimesh.boolean.intersection([m1, m2], engine="manifold")
            worst = max(worst, float(inter.volume) if not inter.is_empty else 0.0)
        pnames = [n for n, _ in objs]
        print(f"  {path.name:42s} {str(fil):5s} {str(temp):>4s} {str(bed):>3s}  "
              f"[{lo[0]:6.1f},{hi[0]:6.1f}] [{lo[1]:6.1f},{hi[1]:6.1f}]  {worst:7.3f}    {', '.join(n[:9] for n in pnames)}")
        check(cfg is not None and model == "MK4", f"{path.name}: Slic3r_PE.config (MK4) indlejret")
        check(fil == plate_mat, f"{path.name}: filament_type={fil} matcher plademateriale {plate_mat}")
        if plate_mat == "PLA":
            bad = [n for n in pnames if n.startswith(PETG_REQUIRED)]
            check(not bad, f"{path.name}: ingen PETG-krævede dele på PLA-plade {bad if bad else ''}")
        check(lo[0] >= 0 and lo[1] >= 0 and hi[0] <= MK4_X and hi[1] <= MK4_Y and lo[2] >= -1e-6,
              f"{path.name}: inden for MK4 250x210 mm")
        check(worst < 1e-3, f"{path.name}: 0 parvise mesh-kollisioner")
    allparts = Counter()
    for path in (PRINT_DIR / "prusa").glob("*.3mf"):
        allparts.update(n for n, _ in read_3mf(path)[0])
    check(len(allparts) == 24 and all(c == 1 for c in allparts.values()),
          f"Alle 24 dele præcis én gang på pladerne ({len(allparts)} unikke)")


if __name__ == "__main__":
    which = set(sys.argv[1:]) or {"11", "12", "12a"}
    if "11" in which:
        verify_11()
    if "12" in which:
        verify_12()
    if "12a" in which:
        verify_12a()
    print(f"\nRESULTAT: {'ALLE CHECKS BESTÅET' if not FAILS else f'{len(FAILS)} FEJL'}")
    for f in FAILS:
        print(f"  - {f}")
    sys.exit(1 if FAILS else 0)
