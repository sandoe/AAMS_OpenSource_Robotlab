#!/usr/bin/env python3
"""
AAMS Pakke 6: 18-DOF Hexapod Robot — samlet .3mf byggeplade-generator (Mini, Heavy, Carrier 3:1, Tank T8).

Single source of truth for ALLE Hexapod-byggeplader. Genererer hver plade i 3 printermapper
(bambu_orca/, prusa/, creality_generic/) direkte fra OpenCASCADE STL-filerne og haandhaever
en streng Prusa MK4 250 x 210 mm gate (issue #17):

  1. Sikker konvolut inkl. >= 5 mm PETG-brim-margin:  X in [5.0, 245.0], Y in [5.0, 205.0]
     (maks. plade-span 240 x 200 mm). Hver plade auto-centreres paa (125, 105) mm.
  2. Parvis 3D boolean overlap = 0.000 mm^3 (manifold3d exact mesh-boolean, alle par).
  3. Parvis 2D fodaftryks-frigang >= 2.0 mm (manifold3d projektion + offset; ogsaa for
     interlockede/nestede dele som Carrier-femur-parrene).
  4. Hver del vandtaet (trimesh), Z_min = 0.000 mm (fladt paa pladen).

prusa/*.3mf indeholder desuden en indlejret Prusa MK4 PETG-profil (Metadata/Slic3r_PE.config,
bed_shape 250x210, 5 mm brim). Forældede Pakke6_*.3mf filer, der ikke laengere er en del af
pladelisten, slettes automatisk, og 02_print_files/README.md genskrives med den eksakte pladeliste.

Brug:
    python generate_hexapod_3mf_plates.py                # alle familier
    python generate_hexapod_3mf_plates.py carrier tank   # kun udvalgte familier
"""

from __future__ import annotations

import json
import math
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
CAD_DIR = ROOT_DIR / "03_cad_and_drawings"
PRINT_DIR = ROOT_DIR / "02_print_files"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")

STL_DIRS = {
    "mini": CAD_DIR / "stl",
    "heavy": CAD_DIR / "stl",
    "carrier": CAD_DIR / "carrier_3to1" / "stl",
    "tank": CAD_DIR / "tank_t8" / "stl",
}

# ------------------------------------------------------------------------------
# Prusa MK4 250 x 210 mm gate (issue #17)
# ------------------------------------------------------------------------------
BED_X, BED_Y = 250.0, 210.0
BRIM_MARGIN = 5.0
SAFE_X_MIN, SAFE_X_MAX = BRIM_MARGIN, BED_X - BRIM_MARGIN  # 5.0 .. 245.0
SAFE_Y_MIN, SAFE_Y_MAX = BRIM_MARGIN, BED_Y - BRIM_MARGIN  # 5.0 .. 205.0
MIN_2D_CLEARANCE = 2.0  # mm between any two part footprints
OVERLAP_TOL_MM3 = 5e-4  # reported as 0.000 mm^3
CREALITY_220_SAFE = 210.0  # 220 x 220 mm bed minus 2 x 5 mm brim margin

CONTENT_TYPES_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    '<Default Extension="config" ContentType="text/x.gcode"/>'
    "</Types>\n"
)

RELS_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
    "</Relationships>\n"
)

PETG_MK4_SLIC3R_CONFIG = """\
; printer_model = MK4
; printer_settings_id = Original Prusa MK4 0.4 nozzle
; gcode_flavor = marlin2
; bed_shape = 0x0,250x0,250x210,0x210
; max_print_height = 220
; nozzle_diameter = 0.4
; layer_height = 0.2
; first_layer_height = 0.2
; perimeters = 4
; top_solid_layers = 5
; bottom_solid_layers = 5
; fill_density = 30%
; fill_pattern = gyroid
; top_fill_pattern = monotoniclines
; bottom_fill_pattern = monotonic
; filament_settings_id = Prusament PETG
; filament_diameter = 1.75
; filament_density = 1.27
; filament_cost = 190
; filament_type = PETG
; temperature = 250
; first_layer_temperature = 240
; bed_temperature = 90
; first_layer_bed_temperature = 85
; perimeter_speed = 55
; small_perimeter_speed = 35
; external_perimeter_speed = 40
; infill_speed = 75
; solid_infill_speed = 65
; top_solid_infill_speed = 40
; support_material_speed = 45
; bridge_speed = 25
; travel_speed = 150
; first_layer_speed = 25
; retract_length = 0.8
; retract_lift = 0.2
; retract_speed = 35
; deretract_speed = 35
; skirts = 0
; brim_type = outer_only
; brim_width = 5
; brim_separation = 0.1
; support_material = 1
; support_material_auto = 1
; support_material_buildplate_only = 1
; support_material_style = snug
; support_material_threshold = 46
; support_material_contact_distance = 0.2
; support_material_spacing = 2
; support_material_pattern = rectilinear
; notes = AAMS Pakke 6 Hexapod (Mini/Heavy/Carrier 3:1/Tank T8): structural Prusament PETG, 4 perimeters, 30% gyroid, 5 mm brim inside the MK4 X[5,245] Y[5,205] mm safe envelope, auto snug buildplate-only supports only where the overhang exceeds 44 deg from vertical (PrusaSlicer threshold 46 = slope angle from horizontal).
"""


@dataclass(frozen=True)
class Spec:
    stl: str
    rot: tuple[float, float, float]
    center: tuple[float, float]  # AABB centre in the plate's layout frame (auto-centred later)


def S(stl: str, rot: tuple[float, float, float], cx: float, cy: float) -> Spec:
    return Spec(stl, rot, (cx, cy))


# ------------------------------------------------------------------------------
# Plate definitions. Layout-frame coordinates; each plate is auto-centred on the
# MK4 bed (125, 105). Print orientations are zero-support flat faces:
#   Mini/Heavy : chassis/standoffs (0,0,0); coxa/femur/tibia (90,0,0); head (0,-90,90)
#   Carrier    : belly halves rotated so the seam lies on the bed X axis; femur (-90,0,±90)
#   Tank       : Z-tower & slider upside-down (180,0,0); end-cap/swing arm (0,0,0|90)
# ------------------------------------------------------------------------------
def _plates() -> dict[str, dict[str, list[Spec]]]:
    mini = {
        "Pakke6_Mini_Plade1_Chassis_og_Hoved_PETG.3mf": [
            S("HEX_MINI_01_Chassis_Bottom.stl", (0, 0, 0), 110.0, 74.0),
            S("HEX_MINI_07_Front_Sensor_Head.stl", (0, -90, 90), 62.0, 174.0),
            *[S("HEX_MINI_03_Chassis_Standoff_x6.stl", (0, 0, 0), x, y) for y in (162.0, 182.0) for x in (120.0, 138.0, 156.0)],
        ],
        "Pakke6_Mini_Plade1b_Chassis_Top_PETG.3mf": [
            S("HEX_MINI_02_Chassis_Top.stl", (0, 0, 0), 110.0, 110.0),
        ],
        "Pakke6_Mini_Plade2_6x_Coxa_og_Femur_PETG.3mf": [
            *[S("HEX_MINI_04_Coxa_Bracket_x6.stl", (90, 0, 0), x, y) for y in (32.0, 64.0) for x in (54.0, 110.0, 166.0)],
            *[S("HEX_MINI_05_Femur_Link_x6.stl", (90, 0, 0), x, y) for y in (108.0, 136.0, 164.0) for x in (62.0, 158.0)],
        ],
        "Pakke6_Mini_Plade3_6x_Tibia_Ben_PETG.3mf": [
            S("HEX_MINI_06_Tibia_Leg_x6.stl", (90, 0, 0), 35.0 + 30.0 * i, 110.0) for i in range(6)
        ],
    }

    heavy = {
        # Chassis Bottom 211.0 x 189.3 mm + 6x Standoffs (16.2 x 14.0) in a column on the right (#17 repack)
        "Pakke6_Heavy_Plade1_Chassis_Bund_og_Standoffs_PETG.3mf": [
            S("HEX_HEAVY_01_Chassis_Bottom.stl", (0, 0, 0), 105.5, 94.65),
            *[S("HEX_HEAVY_03_Chassis_Standoff_x6.stl", (0, 0, 0), 223.1, 94.65 - 45.0 + 18.0 * i) for i in range(6)],
        ],
        "Pakke6_Heavy_Plade2_Chassis_Top_PETG.3mf": [
            S("HEX_HEAVY_02_Chassis_Top.stl", (0, 0, 0), 110.0, 110.0),
        ],
        "Pakke6_Heavy_Plade3a_6x_Coxa_og_Hoved_PETG.3mf": [
            *[S("HEX_HEAVY_04_Coxa_Bracket_x6.stl", (90, 0, 0), x, y) for y in (38.0, 88.0) for x in (38.0, 110.0, 182.0)],
            S("HEX_HEAVY_07_Front_Sensor_Head.stl", (0, -90, 90), 110.0, 154.0),
        ],
        "Pakke6_Heavy_Plade3b_6x_Femur_PETG.3mf": [
            S("HEX_HEAVY_05_Femur_Link_x6.stl", (90, 0, 0), 110.0, 25.0 + 34.0 * i) for i in range(6)
        ],
        # 6x Heavy Tibia (36.6 x 161.5 mm) side by side, 3.0 mm gaps, centred (#17)
        "Pakke6_Heavy_Plade4_6x_Tibia_Ben_PETG.3mf": [
            S("HEX_HEAVY_06_Tibia_Leg_x6.stl", (90, 0, 0), 18.3 + 39.6 * i, 80.75) for i in range(6)
        ],
    }

    femur_dx_pair = 29.5  # interlocked head-to-tail pair offset (2D clearance >= 2.5 mm verified)
    femur_pitch = 46.12 + femur_dx_pair + 3.0
    carrier = {
        # Ø212 mm Belly Adapter split along 105°/285° -> half A (212 x 106 mm) + 3x Delta drop-standoffs
        "Pakke6_Carrier_Plade1a_Belly_Adapter_Halvdel_A_og_3x_Standoffs_PETG.3mf": [
            S("HEX_CARRIER_02a_Belly_Adapter_Half_A.stl", (0, 0, -105), 106.0, 53.0),
            *[S("HEX_CARRIER_07_Delta_Drop_Standoff_x3.stl", (0, 0, 0), x, 121.0) for x in (76.0, 106.0, 136.0)],
        ],
        # 120° chassis arc (print x3): rotated 68° -> 236.4 x 195.9 mm (max margin inside 240 x 200 mm)
        "Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf": [
            S("HEX_CARRIER_01_Chassis_Arc_120deg_x3.stl", (0, 0, 68), 0.0, 0.0),
        ],
        # Belly Adapter half B + 4x M4 seam splice straps
        "Pakke6_Carrier_Plade1c_Belly_Adapter_Halvdel_B_og_4x_Splejsning_PETG.3mf": [
            S("HEX_CARRIER_02b_Belly_Adapter_Half_B.stl", (0, 0, -285), 106.0, 53.0),
            *[S("HEX_CARRIER_02c_Belly_Splice_Strap_x4.stl", (0, 0, 0), x, 115.0) for x in (61.0, 91.0, 121.0, 151.0)],
        ],
        # 6x Coxa Box (79.8 x 63.2) 2 cols x 3 rows + 6x 14T pinion 2 cols x 3 rows
        "Pakke6_Carrier_Plade2_6x_Coxa_og_14T_Tandhjul_PETG.3mf": [
            *[S("HEX_CARRIER_03_Geared_Coxa_Box_x6.stl", (90, 0, 0), 39.9 + 83.8 * c, 31.6 + 66.7 * r) for r in range(3) for c in range(2)],
            *[S("HEX_CARRIER_04_Gear_14T_Pinion_x6.stl", (0, 0, 0), x, 31.6 + 66.7 * r) for r in range(3) for x in (179.5, 207.3)],
        ],
        # 6x Geared Femur 42T rotated 90°: 3 interlocked head-to-tail pairs side by side (231.9 x 162.4 mm)
        "Pakke6_Carrier_Plade3_6x_Gearet_Femur_42T_PETG.3mf": [
            spec
            for p in range(3)
            for spec in (
                S("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, -90), 23.06 + femur_pitch * p, 81.2),
                S("HEX_CARRIER_05_Geared_Femur_42T_x6.stl", (-90, 0, 90), 23.06 + femur_dx_pair + femur_pitch * p, 81.2),
            )
        ],
        # 3x Upper (06a, 31.0 x 153.0) + 3x Lower (06b, 28.4 x 150.0) = 3 complete 275 mm tibias (print x2)
        "Pakke6_Carrier_Plade4_6x_Lang_Tibia_PETG.3mf": [
            *[S("HEX_CARRIER_06a_Tibia_Upper_x6.stl", (-90, 0, 0), 15.5 + 35.0 * i, 76.5) for i in range(3)],
            *[S("HEX_CARRIER_06b_Tibia_Lower_x6.stl", (90, 0, 0), 119.2 + 32.4 * i, 76.5) for i in range(3)],
        ],
    }

    tank = {
        # 6x Z-Tower (62 x 44) + 6x Foot Slider (64.5 x 38) in 3 cols + 3x End-Cap rotated 90° (28 x 54) column
        "Pakke6_Tank_Plade1_6x_ZTower_og_Sliders_PETG.3mf": [
            *[S("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), 31.0 + 68.5 * c, y) for y in (22.0, 70.0) for c in range(3)],
            *[S("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), 32.25 + 68.5 * c, y) for y in (115.0, 157.0) for c in range(3)],
            *[S("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 90), 219.5, y) for y in (27.0, 85.0, 143.0)],
        ],
        # 5x Swing Arm vertical (42 x 120.5) + 1x horizontal (120.5 x 42) + 3x End-Cap (54 x 28)
        "Pakke6_Tank_Plade2_6x_SwingArme_PETG.3mf": [
            S("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 0), 60.25, 21.0),
            S("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), 151.5, 14.0),
            S("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), 209.5, 14.0),
            S("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), 151.5, 46.0),
            *[S("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 90), 21.0 + 45.0 * i, 124.25) for i in range(5)],
        ],
    }
    return {"mini": mini, "heavy": heavy, "carrier": carrier, "tank": tank}


PLATES = _plates()


# ------------------------------------------------------------------------------
# Geometry helpers
# ------------------------------------------------------------------------------
_MESH_CACHE: dict[tuple[str, str, tuple[float, float, float]], trimesh.Trimesh] = {}


def _load_mesh(family: str, stl_name: str, rot_xyz_deg: tuple[float, float, float]) -> trimesh.Trimesh:
    key = (family, stl_name, rot_xyz_deg)
    if key not in _MESH_CACHE:
        m = trimesh.load(str(STL_DIRS[family] / stl_name), force="mesh")
        assert m.is_watertight, f"{stl_name} is NOT watertight!"
        for ang, axis in zip(rot_xyz_deg, ([1, 0, 0], [0, 1, 0], [0, 0, 1])):
            if ang:
                m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), axis))
        b = m.bounds
        m.apply_translation([-0.5 * (b[0][0] + b[1][0]), -0.5 * (b[0][1] + b[1][1]), -b[0][2]])
        _MESH_CACHE[key] = m
    return _MESH_CACHE[key].copy()


def _to_manifold(mesh: trimesh.Trimesh) -> mf.Manifold:
    man = mf.Manifold(
        mf.Mesh(
            vert_properties=np.asarray(mesh.vertices, dtype=np.float32),
            tri_verts=np.asarray(mesh.faces, dtype=np.uint32),
        )
    )
    assert man.status() == mf.Error.NoError, f"manifold3d rejected mesh: {man.status()}"
    return man


@dataclass
class Placed:
    name: str
    mesh: trimesh.Trimesh  # already translated to its final bed position


@dataclass
class PlateReport:
    family: str
    plate: str
    n_parts: int
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    z_max: float
    max_overlap_mm3: float
    min_clearance_mm: float
    n_pairs: int

    @property
    def span(self) -> tuple[float, float]:
        return self.x_max - self.x_min, self.y_max - self.y_min


def _place_plate(family: str, specs: list[Spec]) -> list[Placed]:
    counts: dict[str, int] = {}
    raw: list[tuple[str, trimesh.Trimesh]] = []
    for sp in specs:
        base = sp.stl[:-4]
        counts[base] = counts.get(base, 0) + 1
        label = f"{base}_{counts[base]}" if counts[base] > 1 else base
        m = _load_mesh(family, sp.stl, sp.rot)
        m.apply_translation([sp.center[0], sp.center[1], 0.0])
        raw.append((label, m))
    # Auto-centre the whole group on the MK4 bed centre (125, 105)
    lo = np.min([m.bounds[0] for _, m in raw], axis=0)
    hi = np.max([m.bounds[1] for _, m in raw], axis=0)
    shift = np.array([0.5 * BED_X - 0.5 * (lo[0] + hi[0]), 0.5 * BED_Y - 0.5 * (lo[1] + hi[1]), 0.0])
    placed = []
    for label, m in raw:
        m.apply_translation(shift)
        placed.append(Placed(label, m))
    return placed


def _min_clearance(ca: mf.CrossSection, cb: mf.CrossSection, cap: float = 10.0) -> float:
    """Smallest 2D clearance between two footprints (bisection on offset, capped)."""
    def hits(d: float) -> bool:
        a = ca.offset(d * 0.5, mf.JoinType.Round)
        b = cb.offset(d * 0.5, mf.JoinType.Round)
        return mf.CrossSection.batch_boolean([a, b], mf.OpType.Intersect).area() > 1e-9

    if not hits(cap):
        return cap
    lo, hi = 0.0, cap
    if hits(0.0):
        return 0.0
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if hits(mid) else (mid, hi)
    return lo


def verify_plate(family: str, plate: str, placed: list[Placed]) -> PlateReport:
    """MK4 gate: envelope X[5,245] Y[5,205], pairwise 3D boolean = 0.000 mm^3, 2D clearance >= 2.0 mm."""
    mans, sects = [], []
    for p in placed:
        b = p.mesh.bounds
        assert p.mesh.is_watertight, f"{plate}/{p.name}: not watertight"
        assert abs(b[0][2]) < 1e-3, f"{plate}/{p.name}: z_min = {b[0][2]:.4f} != 0"
        assert (
            b[0][0] >= SAFE_X_MIN - 1e-6 and b[1][0] <= SAFE_X_MAX + 1e-6
            and b[0][1] >= SAFE_Y_MIN - 1e-6 and b[1][1] <= SAFE_Y_MAX + 1e-6
        ), (
            f"{plate}/{p.name} outside MK4 safe envelope X[{SAFE_X_MIN},{SAFE_X_MAX}] Y[{SAFE_Y_MIN},{SAFE_Y_MAX}]: "
            f"X=[{b[0][0]:.2f},{b[1][0]:.2f}] Y=[{b[0][1]:.2f},{b[1][1]:.2f}]"
        )
        man = _to_manifold(p.mesh)
        mans.append(man)
        sects.append(man.project())

    max_ov, min_cl, n_pairs = 0.0, float("inf"), 0
    for i in range(len(placed)):
        for j in range(i + 1, len(placed)):
            n_pairs += 1
            ov = mf.Manifold.batch_boolean([mans[i], mans[j]], mf.OpType.Intersect).volume()
            max_ov = max(max_ov, abs(ov))
            assert abs(ov) < OVERLAP_TOL_MM3, f"{plate}: 3D overlap {ov:.4f} mm^3 between {placed[i].name} & {placed[j].name}"
            cl = _min_clearance(sects[i], sects[j])
            min_cl = min(min_cl, cl)
            assert cl >= MIN_2D_CLEARANCE - 1e-3, (
                f"{plate}: 2D clearance {cl:.2f} mm < {MIN_2D_CLEARANCE} between {placed[i].name} & {placed[j].name}"
            )

    lo = np.min([p.mesh.bounds[0] for p in placed], axis=0)
    hi = np.max([p.mesh.bounds[1] for p in placed], axis=0)
    return PlateReport(
        family, plate, len(placed), float(lo[0]), float(hi[0]), float(lo[1]), float(hi[1]), float(hi[2]),
        max_ov, (min_cl if n_pairs else float("nan")), n_pairs,
    )


def _model_xml(placed: list[Placed]) -> bytes:
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")
    for obj_id, p in enumerate(placed, start=1):
        # Object mesh is stored centred at its own XY origin; placement goes in the build transform.
        b = p.mesh.bounds
        tx, ty = 0.5 * (b[0][0] + b[1][0]), 0.5 * (b[0][1] + b[1][1])
        local = p.mesh.vertices - np.array([tx, ty, 0.0])
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(obj_id), "type": "model", "name": p.name})
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        verts_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in local:
            ET.SubElement(verts_el, f"{{{ns}}}vertex", {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"})
        tris_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in p.mesh.faces:
            ET.SubElement(tris_el, f"{{{ns}}}triangle", {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))})
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id), "transform": f"1 0 0 0 1 0 0 0 1 {tx:.4f} {ty:.4f} 0.0000"})
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")


def _write_3mf(plate: str, placed: list[Placed]) -> None:
    xml_bytes = _model_xml(placed)
    for folder in SLICER_DIRS:
        out = PRINT_DIR / folder / plate
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
            zf.writestr("_rels/.rels", RELS_XML)
            zf.writestr("3D/3dmodel.model", xml_bytes)
            if folder == "prusa":
                zf.writestr("Metadata/Slic3r_PE.config", PETG_MK4_SLIC3R_CONFIG)


def _remove_obsolete() -> list[Path]:
    valid = {name for fam in PLATES.values() for name in fam}
    removed = []
    for folder in SLICER_DIRS:
        for f in sorted((PRINT_DIR / folder).glob("Pakke6_*.3mf")):
            if f.name not in valid:
                f.unlink()
                removed.append(f)
    return removed


FAMILY_TITLES = {
    "mini": "Kompakt Mini (18x MG90S)",
    "heavy": "Heavy (18x MG996R)",
    "carrier": "Carrier 3:1 (geared, Z_CHASSIS = 330 mm)",
    "tank": "Tank T8x2 (NEMA 17 leadscrew)",
}


def _slice_section() -> list[str]:
    rp = PRINT_DIR / "prusa_slice_report.json"
    if not rp.exists():
        return []
    d = json.loads(rp.read_text())
    out = [
        f"## Slicet PETG-vægt og printtid ({d['slicer']}, `--export-gcode`, Prusa MK4-profil fra `.3mf`)",
        "",
        "Målt ved at slice alle 17 `prusa/*.3mf` med den indlejrede profil (Prusament PETG, densitet 1,27 g/cm³, 0,2 mm lag). "
        "Resultatet er ekskl. purge/skirt-spild; printtid er PrusaSlicers *normal mode*-estimat. "
        "Rå data: `prusa_slice_report.json` (genereres af `_generator/slice_prusa_all.py`).",
        "",
        "| Plade (`.3mf`) | PETG [g] | Printtid | Support genereret |",
        "|---|---:|---:|:---:|",
    ]
    for r in d["plates"]:
        out.append(f"| `{r['plate']}` | {r['filament_g']:.2f} | {r['time']} | {'ja (snug, kun byggeplade)' if r['support_layers_with_support'] else 'nej'} |")
    ts = d["total_s"]
    out += [f"| **Total (17 plader, 1 koersel hver)** | **{d['total_g']:.2f}** | **{ts // 3600} t {(ts % 3600) // 60} m** | |", "",
            "**Printkoersler pr. variant** (inkl. gentagne plader): Mini 4 · Heavy 5 · Carrier 9 (6 plader + 2 ekstra Chassis Arc + 1 ekstra Tibia) · "
            "Tank 7 (2 Tank-plader + 3× Chassis Arc + Belly Adapter A og B). Total pr. variant: se `01_bom/stykliste.md`.", ""]
    return out


def _write_readme(reports: list[PlateReport]) -> None:
    lines = [
        "# AAMS Pakke 6 — Hexapod `.3mf` byggeplader",
        "",
        "> Autogenereret af `_generator/generate_hexapod_3mf_plates.py` — rediger ikke manuelt.",
        "",
        "## Prusa MK4 250 × 210 mm gate (issue #17)",
        "",
        f"- Sikker konvolut inkl. ≥ {BRIM_MARGIN:.0f} mm PETG-brim-margin: **X ∈ [{SAFE_X_MIN:.1f}, {SAFE_X_MAX:.1f}] mm, "
        f"Y ∈ [{SAFE_Y_MIN:.1f}, {SAFE_Y_MAX:.1f}] mm** (maks. span {SAFE_X_MAX - SAFE_X_MIN:.0f} × {SAFE_Y_MAX - SAFE_Y_MIN:.0f} mm).",
        "- Parvis 3D boolean-overlap mellem alle dele på en plade = **0.000 mm³** (`manifold3d`).",
        f"- Parvis 2D fodaftryks-frigang ≥ **{MIN_2D_CLEARANCE:.1f} mm**; alle dele vandtætte og fladt på Z = 0.",
        "- `prusa/*.3mf` indeholder en indlejret Prusa MK4 PETG-profil (`Metadata/Slic3r_PE.config`: "
        "`bed_shape 250x210`, 0.2 mm lag, 4 perimetre, 30 % gyroid, 240/250 °C, 85/90 °C seng, 5 mm brim, "
        "auto **snug buildplate-only support** kun hvor overhæng > 44° fra lodret = PrusaSlicer `support_material_threshold = 46`; "
        "hver linje har `; `-præfiks så PrusaSlicer læser dem).",
        "- `bambu_orca/` og `creality_generic/` indeholder identisk geometri uden Prusa-profil.",
        f"- **Creality 220 × 220:** plader med span > {CREALITY_220_SAFE:.0f} mm (markeret ✗ nedenfor) passer ikke med "
        "5 mm brim på en 220 × 220 mm seng — brug MK4 / Bambu (256 × 256) eller del pladen manuelt i sliceren.",
        "",
    ]
    for fam in ("mini", "heavy", "carrier", "tank"):
        fam_reps = [r for r in reports if r.family == fam]
        if not fam_reps:
            continue
        lines += [
            f"## {FAMILY_TITLES[fam]}",
            "",
            "| Plade (`.3mf`) | Dele | Span X × Y × Z [mm] | X-område [mm] | Y-område [mm] | Maks. 3D overlap | Min. 2D frigang | Creality 220 |",
            "|---|---:|---|---|---|---:|---:|:---:|",
        ]
        for r in fam_reps:
            sx, sy = r.span
            cre = "✓" if (sx <= CREALITY_220_SAFE and sy <= CREALITY_220_SAFE) else "✗"
            cl = "—" if math.isnan(r.min_clearance_mm) else f"{r.min_clearance_mm:.2f} mm"
            lines.append(
                f"| `{r.plate}` | {r.n_parts} | {sx:.1f} × {sy:.1f} × {r.z_max:.1f} | {r.x_min:.1f} – {r.x_max:.1f} "
                f"| {r.y_min:.1f} – {r.y_max:.1f} | {r.max_overlap_mm3:.3f} mm³ | {cl} | {cre} |"
            )
        lines.append("")
    lines += _slice_section()
    lines += [
        "## Bemærkninger",
        "",
        "- **Carrier Belly Adapter (Ø212 mm)** passer ikke i 240 × 200 mm i nogen rotation og printes derfor som "
        "2 halvskiver (`HEX_CARRIER_02a/02b`, delt langs 105°/285°) samlet med 4× PETG-splejsebånd "
        "(`HEX_CARRIER_02c`, 26 × 10 × 4 mm) og 8× M4×16 + M4 nyloc.",
        "- **Carrier Chassis Arc** (Plade 1b) printes 3× — roteret 68° på pladen (236.4 × 195.9 mm).",
        "- **Carrier Tibia** (Plade 4) printes 2× (3 øvre + 3 nedre pr. plade).",
        "",
    ]
    (PRINT_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")


def generate(families: list[str] | None = None, write_readme: bool = True) -> list[PlateReport]:
    fams = families or list(PLATES)
    reports: list[PlateReport] = []
    for fam in fams:
        for plate, specs in PLATES[fam].items():
            placed = _place_plate(fam, specs)
            rep = verify_plate(fam, plate, placed)
            _write_3mf(plate, placed)
            reports.append(rep)
    if write_readme:
        if families:  # README must always list every plate -> verify the remaining families too (no write)
            for fam in PLATES:
                if fam not in fams:
                    for plate, specs in PLATES[fam].items():
                        reports.append(verify_plate(fam, plate, _place_plate(fam, specs)))
        _write_readme(reports)
    return reports


def generate_family_summary(family: str) -> list[tuple[str, float, float, int]]:
    """Back-compat helper for generate_hexapod_{carrier,tank}_cad.py."""
    return [(r.plate, *r.span, r.n_parts) for r in generate([family])]


def main() -> None:
    fams = [a for a in sys.argv[1:] if a in PLATES] or None
    print("=" * 118)
    print("AAMS Pakke 6 Hexapod — .3mf generator | Prusa MK4 250x210 gate: X[5,245] Y[5,205], 3D overlap 0.000 mm^3")
    print("=" * 118)
    reports = generate(fams)
    removed = _remove_obsolete()
    for r in reports:
        sx, sy = r.span
        print(
            f"  [MK4 OK] {r.plate:72s} | {r.n_parts:2d} parts | {sx:5.1f} x {sy:5.1f} mm "
            f"| X[{r.x_min:5.1f},{r.x_max:5.1f}] Y[{r.y_min:5.1f},{r.y_max:5.1f}] "
            f"| ov={r.max_overlap_mm3:.3f} mm3 ({r.n_pairs} pairs) | clr={r.min_clearance_mm:.2f} mm"
        )
    for f in removed:
        print(f"  [REMOVED obsolete] {f.relative_to(PRINT_DIR)}")
    n = len({r.plate for r in reports})
    print("-" * 118)
    print(f"{n} plates x {len(SLICER_DIRS)} slicer folders = {n * len(SLICER_DIRS)} .3mf files (prusa/ with Slic3r_PE.config).")


if __name__ == "__main__":
    main()
