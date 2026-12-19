#!/usr/bin/env python3
"""
Genererer 5 gyldige, vandtætte .3mf-byggeplader til Bambu/Orca, Prusa og Creality
(15 .3mf-filer i alt) for AAMS Pakke 7: 6-DOF Stewart Platform (6-RUS & 6-UPS)
direkte fra OpenCASCADE STL-filerne.
Alle plader passer på 250 x 210 mm byggeplade med 0 overlap (3D boolean-verificeret)!
"""

from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "stl"
PRINT_DIR = ROOT_DIR / "02_print_files"

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""


PRUSA_CONFIG = "".join(f"; {l}\n" for l in (
    'printer_settings_id = Original Prusa MK4 0.4 nozzle',
    'printer_technology = FFF',
    'bed_shape = 0x0,250x0,250x210,0x210',
    'max_print_height = 220',
    'nozzle_diameter = 0.4',
    'filament_settings_id = Generic PETG',
    'filament_type = PETG',
    'filament_diameter = 1.75',
    'temperature = 240',
    'first_layer_temperature = 240',
    'bed_temperature = 85',
    'first_layer_bed_temperature = 85',
    'print_settings_id = 0.20mm STRUCTURAL MK4 PETG',
    'layer_height = 0.2',
    'first_layer_height = 0.2',
    'perimeters = 5',
    'top_solid_layers = 5',
    'bottom_solid_layers = 4',
    'fill_density = 30%',
    'fill_pattern = gyroid',
    'brim_width = 3',
    'support_material = 1',
    'support_material_auto = 1',
    'support_material_buildplate_only = 1',
    'support_material_style = snug',
    'support_material_threshold = 44',
    'support_material_contact_distance = 0.2',
    'support_material_spacing = 2',
    'filament_density = 1.27',
    'filament_cost = 250',
    'gcode_flavor = marlin2',
    'max_layer_height = 0.3',
    'min_layer_height = 0.07',
    'extrusion_width = 0.45',
    'external_perimeter_extrusion_width = 0.45',
    'perimeter_extrusion_width = 0.45',
    'infill_extrusion_width = 0.45',
    'solid_infill_extrusion_width = 0.45',
    'top_infill_extrusion_width = 0.4',
    'first_layer_extrusion_width = 0.42',
    'retract_length = 0.8',
    'bridge_speed = 25',
    'perimeter_speed = 45',
    'external_perimeter_speed = 30',
    'infill_speed = 80',
    'max_print_speed = 100',
    'first_layer_speed = 20',
    'fan_always_on = 1',
    'min_fan_speed = 30',
    'max_fan_speed = 50',
    'skirts = 1',
))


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


def _check_no_overlap(placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]) -> None:
    meshes = []
    for name, mesh, (tx, ty) in placed_items:
        m = mesh.copy()
        m.apply_translation([tx, ty, 0])
        assert (m.bounds[0][:2] >= 0).all() and (m.bounds[1][:2] <= [250, 210]).all(), (name, m.bounds)
        for other in meshes:
            overlap = trimesh.boolean.intersection([m, other], engine="manifold")
            assert abs(overlap.volume) < 0.0005, (name, overlap.volume)
        meshes.append(m)


def _write_3mf(
    out_path: Path, placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]]
) -> tuple[float, float]:
    """Skriver en 100 % standardkonform 3MF (ZIP med 3D/3dmodel.model) og returnerer (X_span, Y_span)."""
    # Rotate the large base by 90 degrees, then center every plate on MK4.
    if len(placed_items) == 1 and "Base_Plate" in placed_items[0][0]:
        name, mesh, pos = placed_items[0]
        mesh = mesh.copy()
        mesh.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 0, 1]))
        placed_items = [(name, mesh, pos)]
    lo = np.min([m.bounds[0][:2] + t for _, m, t in placed_items], axis=0)
    hi = np.max([m.bounds[1][:2] + t for _, m, t in placed_items], axis=0)
    shift = np.array([125, 105]) - (lo + hi) / 2
    placed_items = [(n, m, tuple(np.array(t) + shift)) for n, m, t in placed_items]
    _check_no_overlap(placed_items)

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
        zf.writestr("Metadata/Slic3r_PE.config", PRUSA_CONFIG)

    span = all_max - all_min
    return float(span[0]), float(span[1])


def main() -> None:
    print("=" * 92)
    print("AAMS Pakke 7: 6-DOF Stewart Platform — .3mf Byggeplade-Generator (250 x 210 mm)")
    print("=" * 92)

    m_base = _load_mesh("STEW_01_Base_Plate.stl")
    m_top = _load_mesh("STEW_02_Top_Platform.stl")
    m_crank = _load_mesh("STEW_03_Servo_Crank_Arm_x6.stl")
    # STEW_04 ligger fladt langs X (rot RY = 90 deg) for maksimal aksial styrke og 0% support!
    m_rod = _load_mesh("STEW_04_RUS_Strut_Rod_x6.stl", rot_xyz_deg=(0.0, 90.0, 0.0))
    m_cyl = _load_mesh("STEW_05_UPS_Actuator_Cylinder_x6.stl")
    m_pist = _load_mesh("STEW_06_UPS_Actuator_Piston_x6.stl")
    m_clev = _load_mesh("STEW_07_Universal_Joint_Clevis_x12.stl")
    m_cov = _load_mesh("STEW_08_Base_Electronics_Cover.stl")

    # Plade 1: Base Plate (PETG)
    plate1 = [("STEW_01_Base_Plate", m_base, (110.0, 110.0))]

    # Plade 2a: Top Platform (PETG)
    plate2a = [("STEW_02_Top_Platform", m_top, (110.0, 110.0))]

    # Plade 2b: Elektronikdæksel (PETG) — separat plade da Ø176 + Ø126 ikke begge kan være på samme 250x210 mm plade
    plate2b = [("STEW_08_Base_Electronics_Cover", m_cov, (110.0, 110.0))]

    # Plade 3: 6-RUS Servoarme (x6) & Forbindelsesstænger (x6) (PETG)
    plate3: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = []
    # 6x STEW_04 (116 x 10.35 mm) i 6 rækker nederst (Y = 20..110 mm, centreret i X = 110 mm)
    for i in range(6):
        plate3.append((f"STEW_04_RUS_Strut_Rod_{i + 1}", m_rod, (110.0, 22.0 + i * 18.0)))
    # 6x STEW_03 (42.7 x 15.0 mm) i 2 rækker x 3 kolonner øverst (Y = 148, 174 mm)
    for idx in range(6):
        col = idx % 3
        row = idx // 3
        plate3.append((f"STEW_03_Servo_Crank_Arm_{idx + 1}", m_crank, (56.0 + col * 54.0, 148.0 + row * 26.0)))

    # Plade 4: 6-UPS Lineære Aktuator-cylindre (x6), Stempler (x6) & Kardanled (x12) (PETG)
    plate4: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = []
    # 6x STEW_05 (31 x 26 mm) i 2 rækker x 3 kolonner (venstre side: X = 32, 72, 112; Y = 34, 70)
    for idx in range(6):
        col = idx % 3
        row = idx // 3
        plate4.append((f"STEW_05_UPS_Actuator_Cylinder_{idx + 1}", m_cyl, (32.0 + col * 40.0, 34.0 + row * 36.0)))
    # 6x STEW_06 (18 x 18 mm) i 2 rækker x 3 kolonner (højre side: X = 152, 178, 204; Y = 34, 70)
    for idx in range(6):
        col = idx % 3
        row = idx // 3
        plate4.append((f"STEW_06_UPS_Actuator_Piston_{idx + 1}", m_pist, (152.0 + col * 26.0, 34.0 + row * 36.0)))
    # 12x STEW_07 (22 x 18 mm) i 2 rækker x 6 kolonner øverst (X = 32..192, step 32; Y = 122, 152)
    for idx in range(12):
        col = idx % 6
        row = idx // 6
        plate4.append((f"STEW_07_Universal_Joint_Clevis_{idx + 1}", m_clev, (30.0 + col * 32.0, 122.0 + row * 30.0)))

    plates = [
        ("Pakke7_Plade1_Base_Plate_PETG.3mf", plate1),
        ("Pakke7_Plade2a_Topplatform_PETG.3mf", plate2a),
        ("Pakke7_Plade2b_Elektronikdaeksel_PETG.3mf", plate2b),
        ("Pakke7_Plade3_6RUS_Servoarme_og_Staenger_PETG.3mf", plate3),
        ("Pakke7_Plade4_6UPS_Lineaer_Aktuatorer_PETG.3mf", plate4),
    ]

    printers = ["bambu_orca", "prusa", "creality_generic"]
    for pdir in printers:
        (PRINT_DIR / pdir).mkdir(parents=True, exist_ok=True)

    for fname, items in plates:
        primary = PRINT_DIR / printers[0] / fname
        sx, sy = _write_3mf(primary, items)
        for other in printers[1:]:
            shutil.copy2(primary, PRINT_DIR / other / fname)
        print(f"  [OK] {fname:52s} | Dele={len(items):2d} | Span={sx:6.1f} x {sy:6.1f} mm (<= 250x210)")

    print("-" * 92)
    print(f"Færdig! {len(plates)} plader x {len(printers)} printerprofiler = {len(plates) * len(printers)} .3mf-filer gemt i {PRINT_DIR}")


if __name__ == "__main__":
    main()
