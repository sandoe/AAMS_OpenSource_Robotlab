#!/usr/bin/env python3
"""
Genererer 5 gyldige, vandtætte .3mf-byggeplader til Prusa, Bambu/Orca og Creality
for AAMS Pakke 1: 6-DOF Rinnegan Robotarm & 4-DOF Mimic Master (Rev I) fra alle 27 STL-filer.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STL_DIR = ROOT_DIR / "02_print_files" / "stl"
PRINT_DIR = ROOT_DIR / "02_print_files"
PLATE_GAP_MM = 10.0   # luft mellem emner (snug support må ikke røre nabo-emner)
BEDS_MM = {"prusa": (250.0, 210.0), "bambu_orca": (256.0, 256.0), "creality_generic": (220.0, 220.0)}

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="ini" ContentType="text/plain"/>
  <Default Extension="config" ContentType="text/plain"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""


def _load_mesh(stl_name: str, rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    m = trimesh.load(str(STL_DIR / stl_name), force="mesh")
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    bounds = m.bounds
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cy = 0.5 * (bounds[0][1] + bounds[1][1])
    zmin = bounds[0][2]
    m.apply_translation([-cx, -cy, -zmin])
    return m


def _pack_shelf(items: list[tuple[str, trimesh.Trimesh]], max_w: float = 216.0, gap: float = 4.0) -> list[tuple[str, trimesh.Trimesh, tuple[float, float]]]:
    """Deterministisk 2D guillotine-pakning med 0 kollision inden for Prusa MK4 (250x210), Bambu (256x256) og Creality (220x220)."""
    enriched = []
    for name, m in items:
        sx, sy, _ = m.bounds[1] - m.bounds[0]
        enriched.append((name, m, float(sx), float(sy)))
    enriched.sort(key=lambda x: (-max(x[2], x[3]), -(x[2] * x[3])))

    # Free rectangles (x, y, w, h): 0..max_w x 0..204 (ydre margin = 0; layoutet centreres bagefter på bedet via _centre_on_bed)
    free_rects: list[tuple[float, float, float, float]] = [(0.0, 0.0, max_w, 204.0)]
    placed: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = []
    for name, m, sx, sy in enriched:
        best_idx = -1
        best_key = (1e9, 1e9)
        for idx, (fx, fy, fw, fh) in enumerate(free_rects):
            if sx <= fw + 1e-6 and sy <= fh + 1e-6:
                key = (fy, fx)
                if key < best_key:
                    best_key = key
                    best_idx = idx
        if best_idx < 0:
            raise RuntimeError(f"Delen {name} ({sx:.1f}x{sy:.1f} mm) kunne ikke pakkes inden for {max_w:.0f}x200 mm!")
        fx, fy, fw, fh = free_rects.pop(best_idx)
        placed.append((name, m, (fx + 0.5 * sx, fy + 0.5 * sy)))
        # Split remaining space (guillotine: right strip + top strip)
        rem_w = fw - (sx + gap)
        rem_h = fh - (sy + gap)
        if rem_w > 1.0:
            free_rects.append((fx + sx + gap, fy, rem_w, sy))
        if rem_h > 1.0:
            free_rects.append((fx, fy + sy + gap, fw, rem_h))
    return placed


def _centre_on_bed(placed: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], bed: tuple[float, float]) -> list[tuple[str, trimesh.Trimesh, tuple[float, float]]]:
    """Flytter hele den pakkede layout så dens footprint-midte ligger i midten af printbedet (MK4: 125, 105)."""
    lo = np.array([1e9, 1e9])
    hi = np.array([-1e9, -1e9])
    for _, m, (tx, ty) in placed:
        b = m.bounds
        lo = np.minimum(lo, b[0][:2] + np.array([tx, ty]))
        hi = np.maximum(hi, b[1][:2] + np.array([tx, ty]))
    dx = 0.5 * bed[0] - 0.5 * (lo[0] + hi[0])
    dy = 0.5 * bed[1] - 0.5 * (lo[1] + hi[1])
    out = [(n, m, (tx + dx, ty + dy)) for n, m, (tx, ty) in placed]
    assert lo[0] + dx >= -1e-6 and lo[1] + dy >= -1e-6 and hi[0] + dx <= bed[0] + 1e-6 and hi[1] + dy <= bed[1] + 1e-6, \
        f"Layout {hi - lo} passer ikke på bed {bed}"
    return out


def _write_3mf(out_path: Path, placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]) -> tuple[float, float]:
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")

    all_min = np.array([1e9, 1e9, 1e9])
    all_max = np.array([-1e9, -1e9, -1e9])

    for obj_id, (name, mesh, (tx, ty)) in enumerate(placed_items, start=1):
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(obj_id), "type": "model", "name": name})
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        verts_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in mesh.vertices:
            ET.SubElement(verts_el, f"{{{ns}}}vertex", {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"})
        tris_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in mesh.faces:
            ET.SubElement(tris_el, f"{{{ns}}}triangle", {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))})
        tf = f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000"
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id), "transform": tf})
        b = mesh.bounds
        all_min = np.minimum(all_min, b[0] + np.array([tx, ty, 0.0]))
        all_max = np.maximum(all_max, b[1] + np.array([tx, ty, 0.0]))

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        if out_path.parent.name == "prusa":
            config = (PRINT_DIR / "prusa/prusa_mk4_020mm_petg_support.ini").read_text()
            zf.writestr("Metadata/PrusaSlicer_config.ini", config)
            zf.writestr("Metadata/Slic3r_PE.config", "".join(
                "; " + line + "\n" for line in config.splitlines()))

    span = all_max - all_min
    return float(span[0]), float(span[1])


PLATES: dict[str, list[tuple[str, tuple[float, float, float]]]] = {
    "Pakke1_Testplade0_Tolerance_Lejer_og_Bajonet.3mf": [
        ("J6_QUICK_CHANGE.stl", (0, 0, 0)),
        ("G1.stl", (0, 0, 0)),
        ("G3.stl", (0, 0, 0)),
        ("NS1.stl", (0, 0, 0)),
    ],
    "Pakke1_Plade1_Base_og_Daeksler_PETG.3mf": [
        ("MB1.stl", (90, 0, 0)),
        ("MB1R.stl", (90, 0, 0)),
        ("MB3.stl", (90, 0, 0)),
        ("MB4.stl", (0, 0, 0)),
    ],
    "Pakke1_Plade2_Taarn_Overarm_og_MB2_PETG.3mf": [
        ("MB2.stl", (90, 0, 0)),
        ("B1.stl", (0, 0, 0)),
        ("B2.stl", (180, 0, 0)),   # vendt: overhæng 1684 -> 526 mm²
        ("M1.stl", (0, 0, 90)),
        ("M2.stl", (0, 0, 90)),
        ("S1.stl", (90, 0, 0)),
        ("S2.stl", (90, 0, 0)),
        ("NS1.stl", (90, 0, 0)),
        ("NS2.stl", (90, 0, 0)),
    ],
    "Pakke1_Plade3_Underarm_Rinnegan_Haandled_og_Griber.3mf": [
        ("F1.stl", (0, 0, 0)),
        ("F2.stl", (180, 0, 0)),   # vendt: overhæng 3440 -> 1267 mm²
        ("J4_RINNEGAN_ROLL.stl", (0, 0, 0)),
        ("J5_RINNEGAN_WRIST.stl", (0, 0, 0)),
        ("J6_QUICK_CHANGE.stl", (0, 0, 0)),
        ("G1.stl", (0, 0, 0)),
        ("G2.stl", (0, 0, 0)),
        ("G3.stl", (180, 0, 0)),   # vendt: overhæng 414 -> 112 mm²
        ("G4.stl", (0, 0, 0)),
    ],
    "Pakke1_Plade4_4DOF_Mimic_Master_Robot.3mf": [
        ("POT_B.stl", (0, 0, 0)),   # overhæng 713 -> 246 mm²
        ("POT_RB.stl", (0, 0, 0)),
        ("POT_MA_2.stl", (0, 0, 0)),
        ("POT_FA.stl", (0, 0, 0)),
        ("POT_G.stl", (0, 0, 0)),
    ],
}



def main() -> None:
    plates = PLATES

    for target in ("prusa", "bambu_orca", "creality_generic"):
        stale = PRINT_DIR / target / "Pakke1_Plade1_Base_og_Daeksler_PLA.3mf"
        if stale.exists():
            stale.unlink()
    for plate_name, specs in plates.items():
        loaded = [(stl[:-4], _load_mesh(stl, rot)) for stl, rot in specs]
        placed = _pack_shelf(loaded, max_w=218.0, gap=PLATE_GAP_MM)
        prusa_path = PRINT_DIR / "prusa" / plate_name
        sx, sy = _write_3mf(prusa_path, _centre_on_bed(placed, BEDS_MM["prusa"]))
        for target in ("bambu_orca", "creality_generic"):
            _write_3mf(PRINT_DIR / target / plate_name, _centre_on_bed(placed, BEDS_MM[target]))
        print(f"  [OK] {plate_name:54s} | footprint = {sx:5.1f} x {sy:5.1f} mm ({len(placed)} dele)")


if __name__ == "__main__":
    main()
