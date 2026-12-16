#!/usr/bin/env python3
"""
AAMS Pakke 2: Standard & Extension .3mf Build Plate Generator (Rev L1)
Generates verified multi-plate .3mf packages (with embedded Slic3r_PE.config and
Prusa M601 Z=17.20 pause XML for Plade 5) inside the common safe build envelope
X in [5, 215] mm, Y in [5, 205] mm (fits Prusa MK4 250x210, Creality 220x220, Bambu 256x256).
Copies identical validated .3mf files into standard/ under each slicer directory.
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
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
STL_DIR = PRINT_DIR / "stl"
OPT_STL_DIR = STL_DIR / "optional_addons"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")

SAFE_X_MIN, SAFE_X_MAX = 5.0, 215.0
SAFE_Y_MIN, SAFE_Y_MAX = 5.0, 205.0
MIN_XY_GAP = 4.0

CONTENT_TYPES_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="jpeg" ContentType="image/jpeg"/>'
    '<Default Extension="jpg" ContentType="image/jpeg"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    '<Default Extension="png" ContentType="image/png"/>'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="texture" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodeltexture"/>'
    '<Default Extension="config" ContentType="text/x.gcode"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    "</Types>"
)

RELS_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" '
    'Target="/3D/3dmodel.model" Id="rel0"/>'
    "</Relationships>"
)

AAMS_MK4_PROFILE_3MF = BASE_DIR.parent / "AAMS MK4 2026.3mf"


def _load_aams_mk4_config(overrides: dict[str, str] | None = None) -> str:
    """Load authoritative Metadata/Slic3r_PE.config from AAMS MK4 2026.3mf and apply per-plate overrides."""
    with zipfile.ZipFile(AAMS_MK4_PROFILE_3MF, "r") as zf:
        raw = zf.read("Metadata/Slic3r_PE.config").decode("utf-8")
    if not overrides:
        return raw
    lines: list[str] = []
    applied: set[str] = set()
    for line in raw.splitlines():
        replaced = False
        if line.startswith("; ") and " = " in line:
            key = line[2:].split(" = ", 1)[0]
            if key in overrides:
                lines.append(f"; {key} = {overrides[key]}")
                applied.add(key)
                replaced = True
        if not replaced:
            lines.append(line)
    for key, val in overrides.items():
        if key not in applied:
            lines.append(f"; {key} = {val}")
    return "\n".join(lines) + "\n"


PETG_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "1",
    "support_material_auto": "1",
    "support_material_style": "organic",
    "support_material_buildplate_only": "1",
    "notes": "AAMS Pakke 2 Modular Conveyor Rev L1: AAMS MK4 2026 PETG profile + buildplate-only organic support.",
})

PETG_BRIM_SLIC3R_CONFIG = _load_aams_mk4_config({
    "brim_width": "4",
    "support_material": "1",
    "support_material_auto": "1",
    "support_material_style": "organic",
    "support_material_buildplate_only": "1",
    "notes": "AAMS Pakke 2 Modular Conveyor Rev L1 Core1: AAMS MK4 2026 PETG profile + 6 mm brim for tall upright CONV_04/05 + buildplate-only organic support.",
})

PLA_PUCK_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "pause_print_gcode": "M601",
    "prusa_m601_pause_mm": "17.20",
    "prusa_m601_pause_layer": "86",
    "notes": "AAMS Pakke 2 Rev L1 Plade 5: AAMS MK4 2026 profile, 0 support, M601 pause at Z=17.20 mm (Layer 86) for 5x DIN 9021 M6 carbon-steel washers.",
})

M601_PUCK_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<custom_gcodes_per_print_z bed_idx="0">\n'
    ' <code print_z="17.2" type="1" extruder="1" color="" '
    'extra="Insert 5x carbon-steel DIN 9021 M6 washers into puck pockets" gcode="M601"/>\n'
    ' <mode value="SingleExtruder"/>\n'
    '</custom_gcodes_per_print_z>\n'
)


def _load_mesh(stl_path: Path, rot_xyz_deg: tuple[float, float, float]) -> tuple[trimesh.Trimesh, int, float]:
    m = trimesh.load(str(stl_path), force="mesh")
    assert m.is_watertight, f"{stl_path.name} is NOT watertight!"
    src_tris = len(m.faces)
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
    contact_area = float(m.area_faces[(m.face_normals[:, 2] < -0.9) & (m.triangles_center[:, 2] < 0.35)].sum())
    return m, src_tris, contact_area


def _check_plate_items(
    plate_name: str,
    placed_items: list[tuple[str, trimesh.Trimesh, int, float, tuple[float, float]]],
    min_contact_mm2: float,
) -> None:
    boxes = []
    for name, mesh, src_tris, contact_area, (tx, ty) in placed_items:
        assert mesh.is_watertight, f"{plate_name}/{name}: mesh is not watertight"
        assert len(mesh.faces) == src_tris, f"{plate_name}/{name}: tris mismatch"
        assert contact_area >= min_contact_mm2, (
            f"{plate_name}/{name}: bed contact {contact_area:.1f} mm2 < {min_contact_mm2:.1f}"
        )
        b = mesh.bounds
        assert abs(b[0][2]) < 1e-3, f"{plate_name}/{name}: z_min={b[0][2]:.4f} != 0"
        x0, y0 = b[0][0] + tx, b[0][1] + ty
        x1, y1 = b[1][0] + tx, b[1][1] + ty
        assert x0 >= SAFE_X_MIN and y0 >= SAFE_Y_MIN and x1 <= SAFE_X_MAX and y1 <= SAFE_Y_MAX, (
            f"{plate_name}/{name} exceeds X[{SAFE_X_MIN},{SAFE_X_MAX}] Y[{SAFE_Y_MIN},{SAFE_Y_MAX}]: "
            f"X=[{x0:.1f},{x1:.1f}], Y=[{y0:.1f},{y1:.1f}]"
        )
        for oname, ox0, oy0, ox1, oy1 in boxes:
            overlap_x = min(x1, ox1) - max(x0, ox0)
            overlap_y = min(y1, oy1) - max(y0, oy0)
            assert not (overlap_x > -MIN_XY_GAP + 0.001 and overlap_y > -MIN_XY_GAP + 0.001), (
                f"{plate_name}: overlap or <{MIN_XY_GAP}mm gap between {name} and {oname}: "
                f"overlap_x={overlap_x:.1f}, overlap_y={overlap_y:.1f}"
            )
        boxes.append((name, x0, y0, x1, y1))


def _write_3mf(
    plate_name: str,
    placed_items: list[tuple[str, trimesh.Trimesh, int, float, tuple[float, float]]],
    slic3r_config: str,
    custom_gcode_xml: str | None = None,
    min_contact_mm2: float = 45.0,
) -> tuple[float, float]:
    _check_plate_items(plate_name, placed_items, min_contact_mm2=min_contact_mm2)

    # Slice nearby organic supports together, so separate objects cannot generate
    # intersecting support trees. Original part names are recorded in archive metadata.
    shared_supports = plate_name.startswith(("Pakke2_Core", "Pakke2_Plade4A_", "Pakke2_Plade4B_"))

    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")

    all_min = np.array([1e9, 1e9, 1e9])
    all_max = np.array([-1e9, -1e9, -1e9])

    for obj_id, (name, mesh, _tris, _area, (tx, ty)) in enumerate(placed_items, start=1):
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

    if shared_supports:
        assembly_id = str(len(placed_items) + 1)
        assembly = ET.SubElement(resources, f"{{{ns}}}object", {"id": assembly_id, "type": "model", "name": Path(plate_name).stem})
        # Components are imported as separate PrusaSlicer objects. A single mesh
        # with disconnected solids makes organic support generation truly shared.
        merged_mesh = ET.SubElement(assembly, f"{{{ns}}}mesh")
        merged_vertices = ET.SubElement(merged_mesh, f"{{{ns}}}vertices")
        merged_triangles = ET.SubElement(merged_mesh, f"{{{ns}}}triangles")
        offset = 0
        for item in list(build):
            source = next(o for o in resources if o.get("id") == item.get("objectid"))
            tf = list(map(float, item.get("transform").split()))[-3:]
            vertices = source.find(f"{{{ns}}}mesh/{{{ns}}}vertices")
            for v in vertices:
                ET.SubElement(merged_vertices, f"{{{ns}}}vertex", {c: f"{float(v.get(c)) + tf[i]:.4f}" for i, c in enumerate("xyz")})
            for tri in source.findall(f"{{{ns}}}mesh/{{{ns}}}triangles/{{{ns}}}triangle"):
                ET.SubElement(merged_triangles, f"{{{ns}}}triangle", {c: str(int(tri.get(c)) + offset) for c in ("v1", "v2", "v3")})
            offset += len(vertices)
            build.remove(item)
        for source in list(resources):
            if source is not assembly:
                resources.remove(source)
        assembly.set("id", "1")
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": "1", "transform": "1 0 0 0 1 0 0 0 1 0 0 0"})

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")
    out_path = PRINT_DIR / SLICER_DIRS[0] / "standard" / plate_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        zf.writestr("Metadata/AAMS_part_names.txt", "\n".join(item[0] for item in placed_items))
        zf.writestr("Metadata/Slic3r_PE.config", slic3r_config)
        if custom_gcode_xml is not None:
            zf.writestr("Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml", custom_gcode_xml)

    for folder in SLICER_DIRS[1:]:
        dst = PRINT_DIR / folder / "standard" / plate_name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_path, dst)

    span = all_max - all_min
    return float(span[0]), float(span[1])


def _item(name: str, stl_rel: str, rot: tuple[float, float, float], pos: tuple[float, float]):
    p = (OPT_STL_DIR / stl_rel) if stl_rel.startswith("CONV_OPT_") else (STL_DIR / stl_rel)
    m, tris, area = _load_mesh(p, rot)
    return (name, m, tris, area, pos)


def generate_all_standard_plates() -> None:
    print("=" * 86)
    print("Generating Standard & Extension .3mf Build Plates (Rev L1, safe X[5,215] Y[5,205])")
    print("=" * 86)

    # Remove superseded unsplit standard plates if still present
    obsolete = (
        "Pakke2_Plade1_Ramme_Venstre_Ben_og_Strammere_250x210.3mf",
        "Pakke2_Plade3_Gantry_og_ElBoks.3mf",
    )
    for sd in SLICER_DIRS:
        for old_fn in obsolete:
            p = PRINT_DIR / sd / old_fn
            if p.exists():
                p.unlink()

    link_mesh, link_tris, link_area = _load_mesh(STL_DIR / "CONV_06_Chain_Link.stl", (180, 0, 90))
    puck_mesh, puck_tris, puck_area = _load_mesh(STL_DIR / "CONV_12_Workpiece_Puck_35mm.stl", (0, 0, 0))
    slid_mesh, slid_tris, slid_area = _load_mesh(STL_DIR / "CONV_14_Tensioner_Slider_x2.stl", (90, 0, 0))
    cb_mesh, cb_tris, cb_area = _load_mesh(STL_DIR / "CONV_15_Cross_Brace_x2.stl", (0, 0, 90))

    # Testplade 0: 2x CONV_06 (test hinge press/free bore) + 1x CONV_08 (hub + M3 nut fit) + 1x CONV_14 (rail glide test)
    testplade0 = [
        ("CONV_06_Chain_Link_Test1", link_mesh, link_tris, link_area, (35.0, 50.0)),
        ("CONV_06_Chain_Link_Test2", link_mesh, link_tris, link_area, (35.0, 82.0)),
        _item("CONV_08_Encoder_Wheel_Test", "CONV_08_Encoder_Wheel_20Slot.stl", (-90, 0, 0), (105.0, 66.0)),
        ("CONV_14_Tensioner_Slider_Test", slid_mesh, slid_tris, slid_area, (162.0, 66.0)),
    ]

    # Plade 1A: Left frame front+rear + 2x tensioner sliders (155.9 x 42.9 mm + 34.3 x 29 mm)
    plade1a = [
        _item("CONV_01A_Frame_Side_L_Front", "CONV_01A_Frame_Side_L_Front.stl", (-90, 0, 0), (88.0, 32.0)),
        _item("CONV_01B_Frame_Side_L_Rear",  "CONV_01B_Frame_Side_L_Rear.stl",  (-90, 0, 0), (88.0, 84.0)),
        ("CONV_14_Tensioner_Slider_1", slid_mesh, slid_tris, slid_area, (55.0, 132.0)),
        ("CONV_14_Tensioner_Slider_2", slid_mesh, slid_tris, slid_area, (115.0, 132.0)),
    ]

    # Plade 1B: Twin support legs CONV_11_Support_Leg_x2 (64 x 130 mm each)
    plade1b = [
        _item("CONV_11_Support_Leg_1", "CONV_11_Support_Leg_x2.stl", (0, 90, 0), (65.0, 105.0)),
        _item("CONV_11_Support_Leg_2", "CONV_11_Support_Leg_x2.stl", (0, 90, 0), (145.0, 105.0)),
    ]

    # Plade 2: Right frame + drive train + end chute (packed cleanly inside X[5,215] Y[5,205])
    # End chute: inverted floor, 22-degree slope neutralized; mounting ears need support.
    # Motor mount: horizontal beams reduce support; chute moved into lower-left free area.
    plade2 = [
        _item("CONV_02A_Frame_Side_R_Front",   "CONV_02A_Frame_Side_R_Front.stl",   (90, 0, 90),  (189.7, 86.0)),
        _item("CONV_02B_Frame_Side_R_Rear",    "CONV_02B_Frame_Side_R_Rear.stl",    (90, 0, 90),  (141.5, 86.0)),
        _item("CONV_10_Sorting_Chute_End",     "CONV_10_Sorting_Chute_End.stl",     (0, 158, 90), (44.0, 166.0)),
        _item("CONV_04_Drive_Sprocket_12T",    "CONV_04_Drive_Sprocket_12T.stl",    (90, 0, 0),   (84.0, 38.0)),
        _item("CONV_05_Idler_Sprocket_12T",    "CONV_05_Idler_Sprocket_12T.stl",    (90, 0, 0),   (84.0, 103.0)),
        _item("CONV_03_Motor_Mount",           "CONV_03_Motor_Mount.stl",           (0, 0, 90),   (28.5, 38.0)),
        _item("CONV_08_Encoder_Wheel_20Slot",  "CONV_08_Encoder_Wheel_20Slot.stl",  (-90, 0, 0),  (28.0, 92.0)),
    ]

    # Plade 3A: Sensor Gantry (107.5 x 110.3) + 2x Cross Braces (63.6 x 14.0)
    plade3a = [
        _item("CONV_07_Sensor_Gantry", "CONV_07_Sensor_Gantry.stl", (0, -90, 0), (110.0, 75.0)),
        ("CONV_15_Cross_Brace_1", cb_mesh, cb_tris, cb_area, (70.0, 155.0)),
        ("CONV_15_Cross_Brace_2", cb_mesh, cb_tris, cb_area, (150.0, 155.0)),
    ]

    # Plade 3B: ESP32 Electronics Box (147.4 x 84.0) + Lid (147.4 x 62.0)
    plade3b = [
        _item("CONV_09_Electronics_Box_ESP32", "CONV_09_Electronics_Box_ESP32.stl", (0, 0, 0), (110.0, 52.0)),
        _item("CONV_13_Electronics_Box_Lid",   "CONV_13_Electronics_Box_Lid.stl",   (0, 0, 0), (110.0, 134.0)),
    ]

    # Plade 4A (26x CONV_06) & Plade 4B (20x CONV_06): link_mesh rotated (180,0,90) is 48.0(X) x 21.1(Y)
    # 4 cols x 7 rows = 28 slots; stride X=52, Y=26 gives >=4 mm gaps.
    plade4a = []
    for idx in range(26):
        r, c = divmod(idx, 4)
        plade4a.append((f"CONV_06_Chain_Link_{idx + 1:02d}", link_mesh, link_tris, link_area, (31.0 + c * 52.0, 20.0 + r * 26.0)))

    plade4b = []
    for idx in range(20):
        r, c = divmod(idx, 4)
        plade4b.append((f"CONV_06_Chain_Link_{idx + 27:02d}", link_mesh, link_tris, link_area, (31.0 + c * 52.0, 25.0 + r * 26.0)))

    # Plade 5: 5x Workpiece Pucks (Ø35 x 18 mm) Matte PLA + M601 at Z=17.20 mm
    plade5 = [
        (f"CONV_12_Workpiece_Puck_{i + 1:02d}", puck_mesh, puck_tris, puck_area, (35.0 + i * 42.0 if i < 3 else 56.0 + (i - 3) * 48.0, 65.0 if i < 3 else 125.0))
        for i in range(5)
    ]

    # Plade 6: 450/600 mm Extension Frame Middle Sections (01M & 02M: 161.8 x 42.5 mm each)
    plade6 = [
        _item("CONV_01M_Frame_Side_L_Mid_150mm", "CONV_01M_Frame_Side_L_Mid_150mm.stl", (-90, 0, 0), (110.0, 65.0)),
        _item("CONV_02M_Frame_Side_R_Mid_150mm", "CONV_02M_Frame_Side_R_Mid_150mm.stl", (90, 0, 0),  (110.0, 125.0)),
    ]

    # Opt Plade: Optional Sensor Mounts OPT-01..04
    opt_sensors = [
        _item("CONV_OPT_01_Inductive_M12_Mount",      "CONV_OPT_01_Inductive_M12_Mount.stl",      (0, 0, 0), (65.0, 65.0)),
        _item("CONV_OPT_02_TCS34725_Color_Mount",     "CONV_OPT_02_TCS34725_Color_Sensor_Mount.stl", (0, 0, 0), (145.0, 65.0)),
        _item("CONV_OPT_03_VL53L0X_ToF_Laser_Mount",  "CONV_OPT_03_VL53L0X_ToF_Laser_Mount.stl",  (0, 0, 0), (65.0, 135.0)),
        _item("CONV_OPT_04_HCSR04_Ultrasonic_Mount",  "CONV_OPT_04_HCSR04_Ultrasonic_Mount.stl",  (0, 0, 0), (145.0, 135.0)),
    ]

    # Deterministic three-plate packing; original low-support rotations are unchanged.
    core_by_name = {item[0]: item for item in plade1a + plade1b + plade2 + plade3a + plade3b}
    core_layout = [[('CONV_10_Sorting_Chute_End', 41.805, 34.2), ('CONV_02B_Frame_Side_R_Rear', 104.09, 82.96), ('CONV_11_Support_Leg_1', 37.005, 132.405), ('CONV_14_Tensioner_Slider_2', 90.165, 179.42499999999998), ('CONV_15_Cross_Brace_2', 161.375, 12.01), ('CONV_08_Encoder_Wheel_20Slot', 129.125, 182.725), ('CONV_14_Tensioner_Slider_1', 168.085, 37.525), ('CONV_05_Idler_Sprocket_12T', 180.935, 86.035), ('CONV_04_Drive_Sprocket_12T', 180.935, 150.045), ('CONV_15_Cross_Brace_1', 182.735, 191.05999999999997)], [('CONV_13_Electronics_Box_Lid', 78.705, 36.004999999999995), ('CONV_11_Support_Leg_2', 37.005, 136.015), ('CONV_07_Sensor_Gantry', 126.76500000000001, 126.16499999999999)], [('CONV_01A_Frame_Side_L_Front', 82.96, 26.279999999999998), ('CONV_02A_Frame_Side_R_Front', 186.2, 82.96), ('CONV_01B_Frame_Side_L_Rear', 82.96, 73.03999999999999), ('CONV_09_Electronics_Box_ESP32', 78.705, 140.525)]]
    core_plates = [[(*core_by_name[name][:-1], (round(x, 3), round(y, 3))) for name, x, y in plate] for plate in core_layout]

    specs = [
        ("Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf", testplade0, PETG_SLIC3R_CONFIG, None, 350.0),
        ("Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf",               plade4a,    PETG_SLIC3R_CONFIG, None, 500.0),
        ("Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf",               plade4b,    PETG_SLIC3R_CONFIG, None, 500.0),
        ("Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf",              plade5,     PLA_PUCK_SLIC3R_CONFIG, M601_PUCK_XML, 900.0),
        ("Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf",   plade6,     PETG_SLIC3R_CONFIG, None, 1000.0),
        ("Pakke2_Opt_Plade_Sensorbeslag_OPT01-04.3mf",           opt_sensors, PETG_SLIC3R_CONFIG, None, 250.0),
    ]

    specs[1:1] = [(name, items, PETG_BRIM_SLIC3R_CONFIG if any(item[0].startswith("CONV_04_") for item in items) else PETG_SLIC3R_CONFIG, None, 45.0)
                  for index, (name, items) in enumerate(zip(['Pakke2_Core1_Structural_PETG.3mf', 'Pakke2_Core2_Structural_PETG.3mf', 'Pakke2_Core3_Structural_PETG.3mf'], core_plates))]
    expected = {spec[0] for spec in specs}
    protected_prefixes = (
        "Pakke2_0Support_",
        "Pakke2_RammeSider_",
        "Pakke2_Split_Kaedehjul_",
        "Pakke2_Motorhus_1del_",
        "Pakke2_2x_2020_Profil_",
    )
    for sd in SLICER_DIRS:
        for old in (PRINT_DIR / sd / "standard").glob("Pakke2_*.3mf"):
            if old.name not in expected and not (
                old.name.startswith(protected_prefixes) or "0Support" in old.name
            ):
                old.unlink()

    for fname, items, cfg, m601, min_c in specs:
        sx, sy = _write_3mf(fname, items, cfg, custom_gcode_xml=m601, min_contact_mm2=min_c)
        print(f"  [3MF OK] {fname:<56} | {sx:5.1f} x {sy:5.1f} mm ({len(items):2d} parts) | 0 overlap")

    print("=" * 86)
    print(f"Generated {len(specs)} standard/extension plates x 3 slicer dirs = {len(specs) * 3} .3mf files!")


if __name__ == "__main__":
    generate_all_standard_plates()
