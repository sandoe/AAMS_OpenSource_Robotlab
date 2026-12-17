"""Common MK4 profile, print transforms and plate serialization."""

from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
import trimesh

PRINT_DIR = Path(__file__).resolve().parents[1] / "02_print_files"
PRINT_STEP_DIR = Path(__file__).resolve().parents[1] / "03_cad_and_drawings" / "step" / "print_variants"
AAMS_MK4_PROFILE_3MF = PRINT_DIR.parent.parent / "AAMS MK4 2026.3mf"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")


def print_step_path(stl_path: Path) -> Path:
    """Map `02_print_files/stl/<rel>.stl` -> `03_cad_and_drawings/step/print_variants/<rel>.step`."""
    stl_root = PRINT_DIR / "stl"
    rel = stl_path.resolve().relative_to(stl_root.resolve())
    step_out = PRINT_STEP_DIR / rel.with_suffix(".step")
    step_out.parent.mkdir(parents=True, exist_ok=True)
    return step_out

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


def load_mk4_profile(overrides: dict[str, str]) -> str:
    if not AAMS_MK4_PROFILE_3MF.exists():
        raise FileNotFoundError(
            f"Missing official AAMS MK4 profile: {AAMS_MK4_PROFILE_3MF}"
        )
    with zipfile.ZipFile(AAMS_MK4_PROFILE_3MF, "r") as zf:
        raw = zf.read("Metadata/Slic3r_PE.config").decode("utf-8")
    out_lines: list[str] = []
    seen: set[str] = set()
    for line in raw.splitlines():
        if line.startswith("; ") and " = " in line:
            k, _ = line[2:].split(" = ", 1)
            k = k.strip()
            if k in overrides:
                out_lines.append(f"; {k} = {overrides[k]}")
                seen.add(k)
                continue
        out_lines.append(line)
    for k, v in overrides.items():
        if k not in seen:
            out_lines.append(f"; {k} = {v}")
    return "\n".join(out_lines) + "\n"


def load_print_mesh(stl_path: Path, rot_z_deg: float = 0.0) -> trimesh.Trimesh:
    m = trimesh.load(str(stl_path), force="mesh")
    assert m.is_watertight, f"{stl_path.name} is NOT watertight!"
    if rot_z_deg != 0.0:
        rad = np.deg2rad(rot_z_deg)
        tf = trimesh.transformations.rotation_matrix(rad, [0, 0, 1])
        m.apply_transform(tf)
    b = m.bounds
    cx, cy = (b[0][0] + b[1][0]) * 0.5, (b[0][1] + b[1][1]) * 0.5
    m.apply_translation([-cx, -cy, -b[0][2]])
    return m


def write_3mf(
    filename: str,
    items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]],
    config_text: str,
    printers=SLICER_DIRS,
    folder="standard",
    gap=2.5,
):
    if (
        len(printers) > 1
        and "creality_generic" in printers
        and filename.startswith(("Pakke2_RammeSider_", "Pakke2_0Support_PladeB_"))
    ):
        small = compact_layout(items, "RammeSider" in filename)
        write_3mf(
            filename,
            small,
            config_text.replace("; brim_width = 3", "; brim_width = 1.5"),
            ("creality_generic",),
            folder,
            3,
        )
        printers = tuple(p for p in printers if p != "creality_generic")
    compact = "creality_generic" in printers and (
        folder == "nylon_175_belt" or len(printers) == 1
    )
    xmax = 215 if compact else 245

    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")

    placed_boxes: list[tuple[str, np.ndarray]] = []
    for idx, (name, mesh, (tx, ty)) in enumerate(items, start=1):
        obj = ET.SubElement(
            resources,
            f"{{{ns}}}object",
            {"id": str(idx), "type": "model", "name": name},
        )
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        v_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in mesh.vertices:
            ET.SubElement(
                v_el,
                f"{{{ns}}}vertex",
                {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"},
            )
        t_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in mesh.faces:
            ET.SubElement(
                t_el,
                f"{{{ns}}}triangle",
                {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))},
            )
        ET.SubElement(
            build,
            f"{{{ns}}}item",
            {
                "objectid": str(idx),
                "transform": f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000",
            },
        )
        b = mesh.bounds.copy()
        b[:, 0] += tx
        b[:, 1] += ty
        validate_plate_bounds(name, b, xmax)
        placed_boxes.append((name, b))

    validate_brim_clearance(filename, placed_boxes, gap)

    xml_bytes = ET.tostring(model, encoding="utf-8", xml_declaration=True)

    primary = PRINT_DIR / printers[0] / folder / filename
    primary.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        primary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)
        zf.writestr("Metadata/Slic3r_PE.config", config_text)

    for sd in printers[1:]:
        dst = PRINT_DIR / sd / folder / filename
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(primary, dst)

    all_min = np.min([b[0] for _, b in placed_boxes], axis=0)
    all_max = np.max([b[1] for _, b in placed_boxes], axis=0)
    return float(all_max[0] - all_min[0]), float(all_max[1] - all_min[1])


def validate_plate_bounds(name, b, xmax):
    if (
        abs(b[0, 2]) > 1e-4
        or min(b[0, :2]) < 4.999
        or b[1, 0] > xmax + 0.001
        or b[1, 1] > 205.001
    ):
        raise ValueError(f"{name} outside plate: {b}")


def compact_layout(items, frames):
    # Separate 220 mm layout. The chute brackets turn upright in XY.
    if not frames and len(items) == 19:
        # PladeB_Motor with 2-piece openable motor mount (CONV_03A_Motor_Cradle + CONV_03B_Motor_Lid)
        coords19 = [
            (70, 37), (70, 106), (159, 39), (189, 22), (203, 22),
            (157, 92), (197, 92), (161, 131), (199, 130),
            (88, 175), (198, 59), (180, 164), (180, 185),
            (80, 148), (92, 148), (104, 148), (116, 148),
            (36, 175), (126, 175),
        ]
        small = []
        for i, (name, mesh, _) in enumerate(items):
            xy = coords19[i]
            if i in (3, 4):
                mesh = mesh.copy().apply_transform(
                    trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1])
                )
            small.append((name, mesh, xy))
        return small

    coords = [
        (70, 37),
        (70, 106),
        (162, 39),
        (195, 22),
        (209, 22),
        (157, 92),
        (197, 92),
        (161, 131),
        (199, 130),
        (88, 173),
        (123, 173),
        (182, 164),
        (182, 185),
        (196, 48),
        (207, 48),
        (196, 60),
        (207, 60),
        (36, 172),
    ]
    small = []
    for i, (name, mesh, xy) in enumerate(items):
        if frames:
            if i < 7:
                xy = [
                    (86, 36),
                    (86, 92),
                    (75, 138),
                    (75, 158),
                    (198, 36),
                    (198, 86),
                    (170, 144),
                ][i]
            elif "FC03" in name:
                xy = (205, 144)
        else:
            xy = coords[i]
            if i in (3, 4):
                mesh = mesh.copy().apply_transform(
                    trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1])
                )
        small.append((name, mesh, xy))
    return small


def validate_brim_clearance(filename, placed_boxes, gap):
    for i in range(len(placed_boxes)):
        n1, b1 = placed_boxes[i]
        for j in range(i + 1, len(placed_boxes)):
            n2, b2 = placed_boxes[j]
            dx = max(b1[0][0] - b2[1][0], b2[0][0] - b1[1][0])
            dy = max(b1[0][1] - b2[1][1], b2[0][1] - b1[1][1])
            if max(dx, dy) < gap - 0.05:
                raise AssertionError(
                    f"{filename}: {n1} and {n2} gap too small (dx={dx:.2f}, dy={dy:.2f})"
                )
