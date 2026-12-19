#!/usr/bin/env python3
"""
Genererer 10 gyldige, vandtætte .3mf-byggeplader til Prusa, Bambu/Orca og Creality
for AAMS Pakke 3: Clavel Delta Pick & Place Robot (Rev H) direkte fra STL-filerne.
"""

from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh
import manifold3d

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STL_DIR = ROOT_DIR / "02_print_files" / "stl"
PRINT_DIR = ROOT_DIR / "02_print_files"

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="config" ContentType="text/x.gcode"/>
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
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
    # Læg fladt på Z = 0 og centrér i XY
    bounds = m.bounds
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cy = 0.5 * (bounds[0][1] + bounds[1][1])
    zmin = bounds[0][2]
    m.apply_translation([-cx, -cy, -zmin])
    return m


def _write_3mf(out_path: Path, placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]) -> tuple[float, float]:
    """Skriver en 100 % standardkonform 3MF (ZIP med 3D/3dmodel.model) og returnerer (X_span, Y_span)."""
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

        # Placér på byggeplade (centreret omkring 110, 105 mm)
        tf = f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000"
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id), "transform": tf})

        b = mesh.bounds
        pmin = b[0] + np.array([tx, ty, 0.0])
        pmax = b[1] + np.array([tx, ty, 0.0])
        all_min = np.minimum(all_min, pmin)
        all_max = np.maximum(all_max, pmax)

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        # Ensartet PETG-profil (4 perimetre, 5 top/bund). Støtte (snug, kun fra byggeplade) kun på Testplade0 + Plade 3;
        # øvrige plader bruger nosupport-profilen. De løse .ini-filer er den eneste sandhedskilde -> ingen overrides her.
        # PrusaSlicer 2.9 CLI-verificeret: Plade 2A, 2B og 6 slicer uden stabilitetsadvarsler uden support; 1B ville med support ramme X > 250 mm (bed) og printes derfor uden.
        needs_support = any(tag in out_path.name for tag in ("Plade1A", "Plade3", "Plade4", "Plade5", "Plade7", "Testplade"))
        ini_name = "prusa_mk4_020mm_structural.ini" if needs_support else "prusa_mk4_020mm_nosupport.ini"
        profile = (PRINT_DIR / "prusa" / ini_name).read_text()
        settings = dict(line.split(" = ", 1) for line in profile.splitlines() if " = " in line and not line.startswith("#"))
        zf.writestr("Metadata/Slic3r_PE.config", "".join(f"; {k} = {v}\n" for k, v in settings.items()))

    span = all_max - all_min
    return float(span[0]), float(span[1])


def main() -> None:
    # 8 produktionsplader + testplade + valgfri søjleplade, MK4 250x210 mm.
    plates: dict[str, list[tuple[str, tuple[float, float, float], tuple[float, float]]]] = {
        "Pakke3_Testplade0_Tolerance_Indsats_og_Leje.3mf": [
            ("DELTA_04_Bicep_Arm_x3.stl", (0, 0, 0), (80.0, 125.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 0), (110.0, 72.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 0), (110.0, 56.0)),
            ("DELTA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (165.0, 125.0)),
        ],
        "Pakke3_Plade1A_Topplade_PartA.3mf": [
            ("DELTA_01A_Top_Motor_Plate_PartA.stl", (0, 0, 0), (125.0, 105.0)),
        ],
        "Pakke3_Plade1B_Topplade_PartB.3mf": [
            ("DELTA_01B_Top_Motor_Plate_PartB.stl", (0, 0, 0), (125.0, 105.0)),
        ],
        "Pakke3_Plade2A_Bundbakke_PartA.3mf": [
            ("DELTA_02A_Base_Sorting_Tray_PartA.stl", (0, 0, 0), (125.0, 105.0)),
        ],
        "Pakke3_Plade2B_Bundbakke_PartB.3mf": [
            ("DELTA_02B_Base_Sorting_Tray_PartB.stl", (0, 0, 0), (125.0, 105.0)),
        ],
        "Pakke3_Plade3_Biceps_og_Underarme_PETG.3mf": [
            ("DELTA_04_Bicep_Arm_x3.stl", (0, 0, 0), (62.0, 160.0)),
            ("DELTA_04_Bicep_Arm_x3.stl", (0, 0, 0), (62.0, 105.0)),
            ("DELTA_04_Bicep_Arm_x3.stl", (0, 0, 0), (62.0, 50.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 90), (132.0, 105.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 90), (146.0, 105.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 90), (160.0, 105.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 90), (174.0, 105.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 90), (188.0, 105.0)),
            ("DELTA_05_Forearm_Rod_x6.stl", (0, 90, 90), (202.0, 105.0)),
        ],
        "Pakke3_Plade4_Effektor_Griber_og_Kalibreringsjig.3mf": [

            ("DELTA_06_End_Effector_Platform.stl", (0, 0, 0), (45.0, 48.0)),
            ("DELTA_07_Mini_Parallel_Gripper_Body.stl", (0, 0, 0), (178.0, 48.0)),
            ("DELTA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (162.0, 178.0)),
            ("DELTA_08_Gripper_Fingers_L_R.stl", (0, 0, 0), (186.0, 178.0)),
        ],
        "Pakke3_Plade7_Kalibreringsjig.3mf": [
            ("DELTA_09_Calibration_Jig.stl", (0, 0, 30), (125.0, 105.0)),
        ],
        "Pakke3_Plade5_Elektronikboks_og_Laag_PETG.3mf": [
            # Begge roteret 90° og placeret side om side (X-spænd ca. 213 mm, Y-spænd 148 mm) -> inden for MK4 250x210 selv med snug support
            ("DELTA_10_Control_Box_Base.stl", (0, 0, 90), (62.0, 105.0)),
            ("DELTA_11_Control_Box_Lid.stl", (0, 0, 90), (178.0, 105.0)),
        ],
    }

    for plate_name, specs in plates.items():
        items = [(stl[:-4], _load_mesh(stl, rot), xy) for stl, rot, xy in specs]
        prusa_path = PRINT_DIR / "prusa" / plate_name
        sx, sy = _write_3mf(prusa_path, items)
        shutil.copy2(prusa_path, PRINT_DIR / "bambu_orca" / plate_name)
        shutil.copy2(prusa_path, PRINT_DIR / "creality_generic" / plate_name)
        print(f"  [OK] {plate_name:54s} | footprint = {sx:5.1f} x {sy:5.1f} mm ({len(items)} dele)")

    # Plade 6: 6x 175 mm halv-søjler (samles til 3x 350 mm demo-søjler — passer på MK4 250x210, Bambu 256x256 & Creality 220x220;
    # OBS: 350 mm 2020 V-Slot alu-profiler er obligatoriske til produktion, SF_stiv = 24,9 vs. 0,89 for printet PETG!)
    full_pillar = trimesh.load(str(STL_DIR / "DELTA_03_Frame_Pillar_x3.stl"), force="mesh")
    # Manifold solid clipping retriangulates the cap without slice_plane's T-junctions.
    solid = manifold3d.Manifold(manifold3d.Mesh(
        np.asarray(full_pillar.vertices, dtype=np.float32),
        np.asarray(full_pillar.faces, dtype=np.uint32)))
    assert solid.status() == manifold3d.Error.NoError
    clipped = solid.trim_by_plane([0, 0, -1], -175.0)
    cap = clipped.to_mesh()
    half_pillar = trimesh.Trimesh(cap.vert_properties[:, :3], cap.tri_verts, process=True)
    assert half_pillar.is_watertight and half_pillar.is_volume
    half_pillar.apply_transform(trimesh.transformations.rotation_matrix(math.radians(90), [0, 1, 0]))
    b = half_pillar.bounds
    half_pillar.apply_translation([-0.5 * (b[0][0] + b[1][0]), -0.5 * (b[0][1] + b[1][1]), -b[0][2]])
    p6_items = [
        (f"DELTA_03_Half175mm_{k+1}", half_pillar.copy(), (125.0, 35.0 + k * 28.0))
        for k in range(6)
    ]
    p6_name = "Pakke3_Plade6_Valgfri_3x_Printede_Soejler.3mf"
    prusa_p6 = PRINT_DIR / "prusa" / p6_name
    sx, sy = _write_3mf(prusa_p6, p6_items)
    shutil.copy2(prusa_p6, PRINT_DIR / "bambu_orca" / p6_name)
    shutil.copy2(prusa_p6, PRINT_DIR / "creality_generic" / p6_name)
    print(f"  [OK] {p6_name:54s} | footprint = {sx:5.1f} x {sy:5.1f} mm ({len(p6_items)} halv-søjler)")


if __name__ == "__main__":
    main()
