#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Modular Conveyor — Heavy-Duty 3:1 (Rev L1) & MG996R Diverter
Photorealistic RTX 4060 Cycles Studio Renderer (1280x800, OPTIX + OIDN)
==============================================================================
Renders 5 studio images from OpenCASCADE-verified hd_assembly_transforms.json:
  1. web/public/renders/conveyor_hd_base.png     (+ copy -> 05_assembly_guide/images/conveyor_hd_base.png)
  2. web/public/renders/conveyor_hd_diverter.png (+ copy -> 05_assembly_guide/images/conveyor_hd_hero.png)
  3. web/public/renders/conveyor_diverter.png    (+ copy -> 05_assembly_guide/images/conveyor_diverter.png)
  4. 05_assembly_guide/images/conveyor_hd_exploded_overview.png
  5. 05_assembly_guide/images/conveyor_hd_all_stls_knolling.png

Run with:
  /snap/bin/blender -b --python render_conveyor_hd_cycles.py
==============================================================================
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

# ==============================================================================
# PATHS
# ==============================================================================
SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
REPO_ROOT = PKG_DIR.parent.parent

TRANSFORMS_JSON = SCRIPT_DIR / "hd_assembly_transforms.json"
SSOT = json.loads(TRANSFORMS_JSON.read_text(encoding="utf-8"))

STL_DIR = REPO_ROOT / "web" / "public" / "models" / "conveyor"
OUT_RENDERS = REPO_ROOT / "web" / "public" / "renders"
OUT_GUIDE_IMG = PKG_DIR / "05_assembly_guide" / "images"

OUT_RENDERS.mkdir(parents=True, exist_ok=True)
OUT_GUIDE_IMG.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# KINEMATIC CONSTANTS (EXACT SSOT FROM conveyor_params.yaml & HD Rev L1, IN MM)
# ==============================================================================
S = 0.001  # 1 mm -> 0.001 m
DEG = math.pi / 180.0

PITCH_MM = 15.0
Z_TEETH = 12
CENTER_DIST = 240.0
N_LINKS = 44
DECK_Z = 82.0
VSLOT_Z = 56.0
RAIL_Y = 29.0
VSLOT_Y = 36.0
GANTRY_X = 120.0
BELT_TOP_Z_STD = 114.20
BELT_TOP_Z_HD = 115.60

# Enclosed 2-part 3:1 Gearbox constants (17T : 51T, m = 1.25 mm, C = 42.50 mm)
HD_MOTOR_Z = 39.50
HD_SHAFT_LEN_MM = 125.00      # Y in [-78.50, +46.50] mm
HD_SHAFT_CENTER_Y = -16.00    # 0.5 * (-78.50 + 46.50)
HD_OUTBOARD_608_Y = -75.30    # Y in [-78.80, -71.80] mm inside CONV_HD_06 pocket
COVER_BOLT_XZ: tuple[tuple[float, float], ...] = (
    (-36.0, 16.0),
    (36.0, 16.0),
    (-15.0, -68.0),
    (15.0, -68.0),
)


# ==============================================================================
# CYCLES RTX 4060 GPU SETUP
# ==============================================================================
def configure_cycles_gpu(samples: int = 80, res_x: int = 1280, res_y: int = 800) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.012
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4

    prefs = bpy.context.preferences.addons["cycles"].preferences
    backend_set = False
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_found = False
            for d in prefs.devices:
                if d.type == backend:
                    d.use = True
                    gpu_found = True
                else:
                    d.use = False
            if gpu_found:
                print(f"[CYCLES] Using GPU backend: {backend}")
                backend_set = True
                break
        except Exception as exc:
            print(f"[CYCLES] Backend {backend} failed: {exc}")
    if not backend_set:
        print("[CYCLES] WARNING: No GPU found, falling back to CPU")
        scene.cycles.device = "CPU"

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.15


# ==============================================================================
# MATERIAL LIBRARY (AAMS INDUSTRIAL SIGNATURE PALETTE)
# ==============================================================================
def _hex_to_linear(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def srgb_to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


def make_mat(
    name: str,
    hex_color: str,
    metallic: float = 0.0,
    roughness: float = 0.35,
    coat: float = 0.0,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = _hex_to_linear(hex_color)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.18
    if emission_hex and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = _hex_to_linear(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def create_materials() -> dict[str, bpy.types.Material]:
    return {
        "charcoal": make_mat("PETG_Charcoal", "#181e27", metallic=0.05, roughness=0.35, coat=0.08),
        "navy": make_mat("PETG_Navy", "#0f3f75", metallic=0.05, roughness=0.30, coat=0.16),
        "bull_blue": make_mat("PETG_Industrial_Blue", "#17569b", metallic=0.06, roughness=0.28, coat=0.18),
        "orange": make_mat("PETG_Orange", "#ea580c", metallic=0.02, roughness=0.28, coat=0.14),
        "chain_silver": make_mat("PETG_Chain_Silver", "#8b97a8", metallic=0.12, roughness=0.34, coat=0.10),
        "chain_hd": make_mat("PETG_Chain_HD_Slate", "#78879a", metallic=0.15, roughness=0.32, coat=0.12),
        "slide_bed": make_mat("PETG_Slide_Bed", "#2c3849", metallic=0.08, roughness=0.28, coat=0.12),
        "servo_black": make_mat("Servo_Black", "#10141b", metallic=0.05, roughness=0.44),
        "servo_label": make_mat("Servo_Label_Blue", "#1d4ed8", metallic=0.0, roughness=0.35),
        "motor_black": make_mat("NEMA_Black", "#12161d", metallic=0.25, roughness=0.44),
        "alu": make_mat("Alu_2020", "#ccd6e2", metallic=0.90, roughness=0.22),
        "alu_horn": make_mat("Alu_25T_Horn", "#dce5f0", metallic=0.94, roughness=0.16),
        "alu_slot": make_mat("Alu_Slot_Dark", "#202731", metallic=0.65, roughness=0.45),
        "chrome": make_mat("Chrome_Steel", "#e8eef5", metallic=0.98, roughness=0.10),
        "steel_puck": make_mat("Steel_Puck_Machined", "#dde6f0", metallic=0.98, roughness=0.12, coat=0.12),
        "bearing_shield": make_mat("Bearing_Shield", "#64748b", metallic=0.88, roughness=0.28),
        "bolt_dark": make_mat("Bolt_Black_Oxide", "#1a2028", metallic=0.85, roughness=0.30),
        "brass": make_mat("Brass_C360", "#d4a238", metallic=0.94, roughness=0.18),
        "pcb_blue": make_mat("PCB_Blue", "#0c4a8c", metallic=0.10, roughness=0.34),
        "puck_red": make_mat("Puck_Red", "#dc2626", roughness=0.28, coat=0.20),
        "puck_green": make_mat("Puck_Green", "#16a34a", roughness=0.28, coat=0.20),
        "puck_blue": make_mat("Puck_Blue", "#2563eb", roughness=0.28, coat=0.20),
        "sensor_tip": make_mat("Sensor_Tip_Orange", "#ea580c", roughness=0.30, coat=0.15),
        "led_green": make_mat("LED_Green", "#22c55e", roughness=0.2, emission_hex="#22c55e", emission_strength=3.5),
        "axis_guide": make_mat("Explode_Axis_Guide", "#38bdf8", roughness=0.25, emission_hex="#38bdf8", emission_strength=1.4),
        "floor": make_mat("Studio_Floor", "#192230", metallic=0.04, roughness=0.48, coat=0.03),
        "knoll_floor": make_mat("Knolling_Backdrop", "#757d87", metallic=0.02, roughness=0.62, coat=0.02),
    }


# ==============================================================================
# SCENE & MESH HELPERS
# ==============================================================================
_MESH_CACHE: dict[str, bpy.types.Mesh] = {}


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MESH_CACHE.clear()


def load_stl_mesh(filename: str) -> bpy.types.Mesh:
    if filename in _MESH_CACHE:
        return _MESH_CACHE[filename]
    path = STL_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"STL not found: {path}")
    prev_objs = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=str(path))
    new_objs = [o for o in bpy.data.objects if o not in prev_objs]
    if not new_objs:
        raise RuntimeError(f"Failed to import STL: {path}")
    obj = new_objs[0]
    mesh = obj.data
    mesh.transform(Matrix.Scale(S, 4))
    mesh.update()
    mesh.use_fake_user = True
    bpy.data.objects.remove(obj, do_unlink=True)
    _MESH_CACHE[filename] = mesh
    return mesh


def place_stl(
    filename: str,
    name: str,
    mat: bpy.types.Material,
    loc_mm: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_mode: str = "XYZ",
) -> bpy.types.Object:
    mesh = load_stl_mesh(filename)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (loc_mm[0] * S, loc_mm[1] * S, loc_mm[2] * S)
    obj.rotation_mode = rot_mode
    obj.rotation_euler = (rot_deg[0] * DEG, rot_deg[1] * DEG, rot_deg[2] * DEG)
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.material_slots[0].link = "OBJECT"
        obj.material_slots[0].material = mat
    return obj


def place_ssot(
    ssot_key: str,
    name: str,
    mat: bpy.types.Material,
    filename: str | None = None,
    delta_mm: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Place an STL using exact OpenCASCADE-verified hd_assembly_transforms.json SSOT.
    build123d Rot(rx, ry, rz) = Intrinsic XYZ = Rx @ Ry @ Rz = Blender rotation_mode 'ZYX'."""
    entry = SSOT[ssot_key]
    stl_name = filename or f"{entry.get('part_id', ssot_key)}.stl"
    px, py, pz = entry["pos_mm"]
    dx, dy, dz = delta_mm
    rx, ry, rz = entry["rot_xyz_deg"]
    return place_stl(
        stl_name,
        name,
        mat,
        loc_mm=(px + dx, py + dy, pz + dz),
        rot_deg=(rx, ry, rz),
        rot_mode="ZYX",
    )


def place_knolling_stl(
    filename: str,
    name: str,
    mat: bpy.types.Material,
    target_xy_mm: tuple[float, float],
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Places an STL rotated by rot_deg, centered in XY at target_xy_mm, resting flush on Z = 0.0."""
    obj = place_stl(filename, name, mat, loc_mm=(0.0, 0.0, 0.0), rot_deg=rot_deg, rot_mode="XYZ")
    bpy.context.view_layer.update()
    world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    xmin = min(v.x for v in world_verts)
    xmax = max(v.x for v in world_verts)
    ymin = min(v.y for v in world_verts)
    ymax = max(v.y for v in world_verts)
    zmin = min(v.z for v in world_verts)
    cx = 0.5 * (xmin + xmax)
    cy = 0.5 * (ymin + ymax)
    obj.location = (
        target_xy_mm[0] * S - cx,
        target_xy_mm[1] * S - cy,
        -zmin,
    )
    return obj


def add_box_mm(
    name: str,
    size_mm: tuple[float, float, float],
    loc_mm: tuple[float, float, float],
    mat: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (size_mm[0] * S, size_mm[1] * S, size_mm[2] * S)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.location = (loc_mm[0] * S, loc_mm[1] * S, loc_mm[2] * S)
    obj.rotation_euler = (rot_deg[0] * DEG, rot_deg[1] * DEG, rot_deg[2] * DEG)
    obj.data.materials.append(mat)
    return obj


def add_cyl_mm(
    name: str,
    radius_mm: float,
    length_mm: float,
    loc_mm: tuple[float, float, float],
    mat: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    verts: int = 32,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=radius_mm * S, depth=length_mm * S, location=(0, 0, 0)
    )
    obj = bpy.context.active_object
    obj.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.location = (loc_mm[0] * S, loc_mm[1] * S, loc_mm[2] * S)
    obj.rotation_euler = (rot_deg[0] * DEG, rot_deg[1] * DEG, rot_deg[2] * DEG)
    obj.data.materials.append(mat)
    return obj


def add_shcs_y_mm(
    name: str,
    x_mm: float,
    y_seat_mm: float,
    z_mm: float,
    shank_r: float,
    shank_len: float,
    head_r: float,
    head_h: float,
    shank_dir_y: float,
    mat: bpy.types.Material,
) -> None:
    """ISO 4762 socket head cap screw along Y axis.
    shank_dir_y = +1.0 means screw inserted from -Y pointing +Y (head on -Y side of seat)."""
    add_cyl_mm(
        f"{name}_Head",
        head_r,
        head_h,
        (x_mm, y_seat_mm - shank_dir_y * 0.5 * head_h, z_mm),
        mat,
        rot_deg=(90.0, 0.0, 0.0),
        verts=24,
    )
    add_cyl_mm(
        f"{name}_Shank",
        shank_r,
        shank_len,
        (x_mm, y_seat_mm + shank_dir_y * 0.5 * shank_len, z_mm),
        mat,
        rot_deg=(90.0, 0.0, 0.0),
        verts=18,
    )


def add_shcs_z_mm(
    name: str,
    x_mm: float,
    y_mm: float,
    z_seat_mm: float,
    shank_r: float,
    shank_len: float,
    head_r: float,
    head_h: float,
    shank_dir_z: float,
    mat: bpy.types.Material,
) -> None:
    """ISO 4762 socket head cap screw along Z axis.
    shank_dir_z = -1.0 means screw inserted from +Z pointing -Z (head on +Z side of seat)."""
    add_cyl_mm(
        f"{name}_Head",
        head_r,
        head_h,
        (x_mm, y_mm, z_seat_mm - shank_dir_z * 0.5 * head_h),
        mat,
        verts=24,
    )
    add_cyl_mm(
        f"{name}_Shank",
        shank_r,
        shank_len,
        (x_mm, y_mm, z_seat_mm + shank_dir_z * 0.5 * shank_len),
        mat,
        verts=18,
    )


def add_dashed_guide_line(
    name: str,
    p0_mm: tuple[float, float, float],
    p1_mm: tuple[float, float, float],
    mat: bpy.types.Material,
    dash_mm: float = 4.5,
    gap_mm: float = 3.5,
    radius_mm: float = 0.45,
) -> None:
    v0 = Vector(p0_mm)
    v1 = Vector(p1_mm)
    diff = v1 - v0
    total = diff.length
    if total < 1.0:
        return
    u = diff.normalized()
    rot_euler = u.to_track_quat("Z", "Y").to_euler()
    rot_deg = tuple(math.degrees(a) for a in rot_euler)
    s = 0.0
    idx = 0
    while s < total:
        seg = min(dash_mm, total - s)
        if seg > 0.6:
            mid = v0 + u * (s + 0.5 * seg)
            add_cyl_mm(
                f"{name}_{idx:02d}",
                radius_mm,
                seg,
                (mid.x, mid.y, mid.z),
                mat,
                rot_deg=rot_deg,
                verts=12,
            )
        s += dash_mm + gap_mm
        idx += 1


# ==============================================================================
# COTS HARDWARE BUILDERS (V-SLOT 2020, NEMA 17, 608ZZ, MG996R, 25T HORN, SENSORS)
# ==============================================================================
def build_vslot_2020(name: str, x_center: float, y_center: float, z_center: float, length: float, mats: dict) -> None:
    add_box_mm(f"{name}_Core", (length, 20.0, 20.0), (x_center, y_center, z_center), mats["alu"])
    add_box_mm(f"{name}_Slot_YM", (length + 0.2, 1.4, 6.2), (x_center, y_center - 9.6, z_center), mats["alu_slot"])
    add_box_mm(f"{name}_Slot_YP", (length + 0.2, 1.4, 6.2), (x_center, y_center + 9.6, z_center), mats["alu_slot"])
    add_box_mm(f"{name}_Slot_ZP", (length + 0.2, 6.2, 1.4), (x_center, y_center, z_center + 9.6), mats["alu_slot"])
    add_box_mm(f"{name}_Slot_ZM", (length + 0.2, 6.2, 1.4), (x_center, y_center, z_center - 9.6), mats["alu_slot"])


def build_608zz_bearing(name: str, loc_mm: tuple[float, float, float], mats: dict, axis: str = "Y") -> None:
    rot = (90.0, 0.0, 0.0) if axis == "Y" else (0.0, 0.0, 0.0)
    add_cyl_mm(f"{name}_Outer", 11.0, 7.0, loc_mm, mats["chrome"], rot_deg=rot)
    add_cyl_mm(f"{name}_Shield", 9.3, 7.1, loc_mm, mats["bearing_shield"], rot_deg=rot)
    add_cyl_mm(f"{name}_Inner", 5.6, 7.2, loc_mm, mats["chrome"], rot_deg=rot)


def build_nema17_motor(
    name: str,
    flange_center_mm: tuple[float, float, float],
    body_dir_y: float,
    mats: dict,
    body_len: float = 40.0,
    shaft_len: float = 24.0,
) -> None:
    """
    flange_center_mm: center of front mounting face.
    body_dir_y: -1.0 -> motor body extends in -Y (Y in [fy-40, fy]), shaft protrudes in +Y (Y in [fy, fy+24]).
                +1.0 -> motor body extends in +Y, shaft protrudes in -Y.
    """
    fx, fy, fz = flange_center_mm
    endcap = 7.0
    core_len = body_len - 2.0 * endcap
    add_box_mm(f"{name}_FrontCap", (42.0, endcap, 42.0), (fx, fy + body_dir_y * (0.5 * endcap), fz), mats["alu"])
    add_box_mm(
        f"{name}_Core",
        (41.6, core_len, 41.6),
        (fx, fy + body_dir_y * (endcap + 0.5 * core_len), fz),
        mats["motor_black"],
    )
    add_box_mm(
        f"{name}_RearCap",
        (42.0, endcap, 42.0),
        (fx, fy + body_dir_y * (body_len - 0.5 * endcap), fz),
        mats["alu"],
    )
    # Ø22 x 2.0 mm pilot boss
    add_cyl_mm(f"{name}_Pilot", 11.0, 2.0, (fx, fy - body_dir_y * 1.0, fz), mats["alu"], rot_deg=(90.0, 0.0, 0.0))
    # Ø5 mm steel D-shaft (with visible flat machined along -X when exploded!)
    add_cyl_mm(
        f"{name}_Shaft",
        2.5,
        shaft_len,
        (fx, fy - body_dir_y * (0.5 * shaft_len), fz),
        mats["chrome"],
        rot_deg=(90.0, 0.0, 0.0),
    )


def build_mg996r_servo(name: str, flange_center_mm: tuple[float, float, float], mats: dict) -> None:
    """
    True 40.7 x 19.7 x 42.9 mm MG996R metal-gear servo matching COTS_MG996R_Diverter SSOT:
      - flange_center_mm: (165.0, -62.5, 82.0) — body XY center, flange bottom Z = 82.0
      - Body: Z in [55.5, 98.4] (center Z = sz - 5.05)
      - Flange: 54.0 x 19.7 x 2.5 mm (Z in [82.0, 84.5])
      - Output spline: Ø6.0 x 5.6 mm at (sx + 10.0, sy, Z in [98.4, 104.0])
    """
    sx, sy, sz = flange_center_mm
    add_box_mm(f"{name}_Body", (40.7, 19.7, 42.9), (sx, sy, sz - 5.05), mats["servo_black"])
    add_box_mm(f"{name}_Flange", (54.0, 19.7, 2.5), (sx, sy, sz + 1.25), mats["servo_black"])
    add_box_mm(f"{name}_Label", (26.0, 20.0, 12.0), (sx, sy, sz - 8.0), mats["servo_label"])
    add_cyl_mm(f"{name}_SplineBoss", 5.8, 2.5, (sx + 10.0, sy, sz + 17.2), mats["servo_black"])
    add_cyl_mm(f"{name}_BrassSpline", 3.0, 5.6, (sx + 10.0, sy, sz + 19.2), mats["brass"])
    for dx in (-24.5, 24.5):
        for dy in (-5.0, 5.0):
            add_cyl_mm(f"{name}_Screw_{dx}_{dy}", 2.0, 2.8, (sx + dx, sy + dy, sz + 3.6), mats["chrome"])


def build_25t_alu_disc_horn(
    name: str,
    spline_xy_mm: tuple[float, float],
    z_bottom_mm: float,
    mats: dict,
) -> None:
    """25T CNC anodized aluminium servo disc horn (Ø25.0 x 3.0 mm at Z in [104.0, 107.0] mm)."""
    hx, hy = spline_xy_mm
    zc = z_bottom_mm + 1.5
    add_cyl_mm(f"{name}_Disc", 12.5, 3.0, (hx, hy, zc), mats["alu_horn"], verts=48)
    add_cyl_mm(f"{name}_SplineCollar", 4.5, 4.2, (hx, hy, z_bottom_mm + 1.1), mats["alu_horn"], verts=32)
    add_cyl_mm(f"{name}_CenterScrew", 2.6, 1.8, (hx, hy, z_bottom_mm + 3.4), mats["bolt_dark"], verts=20)


def build_sensors(mats: dict) -> None:
    add_cyl_mm("Sensor_M12_Body", 6.0, 46.0, (135.0, 0.0, 161.1), mats["chrome"])
    add_cyl_mm("Sensor_M12_Nut1", 8.5, 4.0, (135.0, 0.0, 147.1), mats["brass"], verts=6)
    add_cyl_mm("Sensor_M12_Nut2", 8.5, 4.0, (135.0, 0.0, 157.1), mats["brass"], verts=6)
    # Exact Z_bottom = 135.60 mm (2.00 mm air gap above Z = 133.60 mm HD puck top; height = 3.0 -> center Z = 137.10 mm)
    add_cyl_mm("Sensor_M12_Tip", 5.8, 3.0, (135.0, 0.0, 137.1), mats["sensor_tip"])
    add_box_mm("Sensor_TCS_PCB", (20.4, 20.4, 1.8), (110.0, 0.0, 144.5), mats["pcb_blue"])
    add_box_mm("Sensor_TCS_LED", (2.2, 2.2, 1.2), (114.0, 0.0, 143.2), mats["led_green"])
    add_box_mm("Sensor_FC03_PCB", (26.0, 14.0, 1.6), (209.2, 52.5, 76.0), mats["pcb_blue"])
    add_box_mm("Sensor_FC03_Fork", (6.0, 10.0, 10.0), (221.0, 52.5, 82.0), mats["servo_black"])


# ==============================================================================
# EXACT SHARED-HINGE 44-LINK CLOSED CHAIN SOLVER
# ==============================================================================
def solve_closed_chain_pins(n_links: int = N_LINKS, c_nom: float = CENTER_DIST) -> list[tuple[float, float]]:
    m_span = (n_links - Z_TEETH) // 2
    r_poly = PITCH_MM / (2.0 * math.sin(math.pi / Z_TEETH))

    pins: list[tuple[float, float]] = []
    for k in range(7):
        ang = math.radians(-90.0 - 30.0 * k)
        pins.append((r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    p_top_start = pins[-1]
    p_top_end = (c_nom, DECK_Z + r_poly)
    for j in range(1, m_span):
        t = j / m_span
        pins.append((p_top_start[0] + t * (p_top_end[0] - p_top_start[0]), p_top_start[1]))

    for k in range(7):
        ang = math.radians(90.0 - 30.0 * k)
        pins.append((c_nom + r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    p_bot_start = pins[-1]
    p_bot_end = pins[0]
    for j in range(1, m_span):
        t = j / m_span
        pins.append((p_bot_start[0] + t * (p_bot_end[0] - p_bot_start[0]), p_bot_start[1]))

    return pins


def build_chain_loop(heavy_duty: bool, mats: dict) -> None:
    stl_file = "CONV_HD_04_Heavy_Chain_Link.stl" if heavy_duty else "CONV_06_Chain_Link.stl"
    link_mat = mats["chain_hd"] if heavy_duty else mats["chain_silver"]
    pin_r = 1.5 if heavy_duty else 1.0
    pin_len = 45.0 if heavy_duty else 45.0
    pins = solve_closed_chain_pins()
    n = len(pins)
    for i in range(n):
        x0, z0 = pins[i]
        x1, z1 = pins[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        seg = math.hypot(dx, dz)
        ux, uz = dx / seg, dz / seg
        nx, nz = -uz, ux
        mx = 0.5 * (x0 + x1) + 1.2 * nx
        mz = 0.5 * (z0 + z1) + 1.2 * nz
        rot_y_deg = -math.degrees(math.atan2(uz, ux))
        place_stl(stl_file, f"ChainLink_{i:02d}", link_mat, loc_mm=(mx, 0.0, mz), rot_deg=(0.0, rot_y_deg, 0.0))
        add_cyl_mm(f"ChainPin_{i:02d}", pin_r, pin_len, (x0, -0.5, z0), mats["chrome"], rot_deg=(90.0, 0.0, 0.0), verts=14)


# ==============================================================================
# STUDIO LIGHTING & CAMERA SETUP
# ==============================================================================
def setup_studio(
    mats: dict[str, bpy.types.Material],
    cam_loc: tuple[float, float, float],
    cam_target: tuple[float, float, float],
    lens_mm: float = 46.0,
    light_backdrop: bool = False,
) -> None:
    scene = bpy.context.scene

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if light_backdrop:
        bg.inputs["Color"].default_value = _hex_to_linear("#949ca6")
        bg.inputs["Strength"].default_value = 0.65
    else:
        bg.inputs["Color"].default_value = _hex_to_linear("#0b1120")
        bg.inputs["Strength"].default_value = 0.30

    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=4.5, depth=0.01, location=(0.10, 0.0, -0.005))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor.data.materials.append(mats["knoll_floor"] if light_backdrop else mats["floor"])

    def add_area_light(name: str, loc, target, energy: float, size: float, color=(1, 1, 1)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    if light_backdrop:
        add_area_light("KnollKey", (-0.45, -0.75, 1.15), (0.0, 0.0, 0.02), energy=52.0, size=1.35, color=(1.0, 0.99, 0.97))
        add_area_light("KnollFill", (0.65, -0.55, 0.95), (0.0, 0.0, 0.02), energy=34.0, size=1.45, color=(0.92, 0.96, 1.0))
        add_area_light("KnollRim", (0.0, 0.85, 1.05), (0.0, 0.0, 0.02), energy=38.0, size=1.30, color=(0.96, 0.98, 1.0))
    else:
        add_area_light("KeyLight", (-0.58, -0.88, 0.86), (0.09, -0.03, 0.07), energy=48.0, size=0.90, color=(1.0, 0.98, 0.95))
        add_area_light("FillLight", (0.92, -0.78, 0.54), (0.09, -0.02, 0.07), energy=26.0, size=1.10, color=(0.86, 0.93, 1.0))
        add_area_light("RimLight", (0.05, 0.95, 0.88), (0.11, 0.0, 0.10), energy=54.0, size=0.95, color=(0.92, 0.97, 1.0))

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = lens_mm
    cam_data.clip_start = 0.005
    cam_data.clip_end = 25.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = cam_loc
    direction = Vector(cam_target) - Vector(cam_loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj


# ==============================================================================
# CONVEYOR ASSEMBLY BUILDER (ASSEMBLED & EXPLODED MODES)
# ==============================================================================
def build_conveyor_scene(heavy_duty: bool, with_diverter: bool, exploded: bool = False) -> None:
    reset_scene()
    configure_cycles_gpu(samples=84 if exploded else 76)
    mats = create_materials()

    # 1. Core 2020 V-Slot Frame (2x 188 mm rails at X in [26, 214], Y = +-36, Z = 56)
    build_vslot_2020("VSlot_L", 120.0, -VSLOT_Y, VSLOT_Z, 188.0, mats)
    build_vslot_2020("VSlot_R", 120.0, +VSLOT_Y, VSLOT_Z, 188.0, mats)

    # 2. Support Legs (CONV_11 at X = 35 & 205, Z = 0.0 -> feet flush on Z = 0)
    place_stl("CONV_11_Support_Leg_x2.stl", "Leg_Front", mats["charcoal"], loc_mm=(35.0, 0.0, 0.0))
    place_stl("CONV_11_Support_Leg_x2.stl", "Leg_Rear", mats["charcoal"], loc_mm=(205.0, 0.0, 0.0))

    # 3. Rev L Rigid Cross-Braces (SSOT: CONV_15_Cross_Brace_x2 at X = 65 & 176, Z = 82)
    place_ssot("CONV_15_Cross_Brace_Front", "CrossBrace_Front", mats["orange"])
    place_ssot("CONV_15_Cross_Brace_Rear", "CrossBrace_Rear", mats["orange"])

    # 4. Electronics Box & Lid (CONV_09 at Z = 0.0, CONV_13 at Z = 32.75)
    place_stl("CONV_09_Electronics_Box_ESP32.stl", "EBox", mats["charcoal"], loc_mm=(GANTRY_X, 0.0, 0.0))
    place_stl("CONV_13_Electronics_Box_Lid.stl", "EBox_Lid", mats["slide_bed"], loc_mm=(GANTRY_X, 0.0, 32.75))

    # 5. Side Frame Rails (CONV_01 & CONV_02) + Tensioner Sliders (CONV_14 x2)
    place_stl("CONV_01_Frame_Side_L.stl", "Rail_L", mats["charcoal"], loc_mm=(0.0, -RAIL_Y, DECK_Z))
    place_stl("CONV_02_Frame_Side_R.stl", "Rail_R", mats["charcoal"], loc_mm=(0.0, +RAIL_Y, DECK_Z))
    place_stl("CONV_14_Tensioner_Slider_x2.stl", "Slider_L", mats["orange"], loc_mm=(CENTER_DIST, -RAIL_Y, DECK_Z), rot_deg=(180.0, 0.0, 0.0))
    place_stl("CONV_14_Tensioner_Slider_x2.stl", "Slider_R", mats["orange"], loc_mm=(CENTER_DIST, +RAIL_Y, DECK_Z))

    # 6. Sprockets (CONV_04 Drive & CONV_05 Idler at +15° B-Rep chain valley phase!), Encoder Wheel (CONV_08), End Chute (CONV_10)
    place_stl("CONV_04_Drive_Sprocket_12T.stl", "Sprocket_Drive", mats["navy"], loc_mm=(0.0, 0.0, DECK_Z), rot_deg=(0.0, 15.0, 0.0))
    place_stl("CONV_05_Idler_Sprocket_12T.stl", "Sprocket_Idler", mats["navy"], loc_mm=(CENTER_DIST, 0.0, DECK_Z), rot_deg=(0.0, 15.0, 0.0))
    place_stl("CONV_08_Encoder_Wheel_20Slot.stl", "Encoder_Wheel", mats["orange"], loc_mm=(CENTER_DIST, 52.5, DECK_Z))
    place_stl("CONV_10_Sorting_Chute_End.stl", "End_Chute", mats["navy"], loc_mm=(CENTER_DIST + 36.5, 0.0, DECK_Z + 12.0))

    # 7. Sensor Gantry (CONV_07) + COTS Sensors
    place_stl("CONV_07_Sensor_Gantry.stl", "Sensor_Gantry", mats["navy"], loc_mm=(GANTRY_X, 0.0, DECK_Z + 7.5))
    build_sensors(mats)

    # 8. 4x Standard 608ZZ Bearings + Idler Shaft + Collars
    build_608zz_bearing("Bearing_Drv_L", (0.0, -RAIL_Y, DECK_Z), mats)
    build_608zz_bearing("Bearing_Drv_R", (0.0, +RAIL_Y, DECK_Z), mats)
    build_608zz_bearing("Bearing_Idl_L", (CENTER_DIST, -RAIL_Y, DECK_Z), mats)
    build_608zz_bearing("Bearing_Idl_R", (CENTER_DIST, +RAIL_Y, DECK_Z), mats)
    add_cyl_mm("Shaft_Idler", 4.0, 95.0, (CENTER_DIST, 6.0, DECK_Z), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))
    add_cyl_mm("Collar_Idler_L", 8.0, 8.0, (CENTER_DIST, -38.0, DECK_Z), mats["bolt_dark"], rot_deg=(90.0, 0.0, 0.0))
    add_cyl_mm("Collar_Drive_R", 8.0, 8.0, (0.0, +38.0, DECK_Z), mats["bolt_dark"], rot_deg=(90.0, 0.0, 0.0))
    add_cyl_mm("Shim_Drive_R", 7.0, 1.0, (0.0, +33.2, DECK_Z), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))

    # 9. Drive System: Heavy-Duty 3:1 Enclosed Geared Drive (Rev L2) vs Standard Direct NEMA 17 Drive
    if heavy_duty:
        # In exploded view, space stages generously along -Y so 45° camera sees 100% of 17T + 51T + 5th 608ZZ + Cover + NEMA 17!
        dy_gears = -20.0 if exploded else 0.0
        dy_b5 = -46.0 if exploded else 0.0
        dy_cover = -68.0 if exploded else 0.0
        dy_bolts = -86.0 if exploded else 0.0
        dy_nema = -108.0 if exploded else 0.0

        # Stage 0 (ΔY = 0): CONV_HD_01 Inner Shell (Y in [-55.5, -32.5]) + Ø8 x 125 mm HD Drive Shaft
        place_ssot("CONV_HD_01_Geared_Motor_Housing", "HD_Motor_Housing", mats["charcoal"])
        add_cyl_mm(
            "Shaft_Drive_HD",
            4.0,
            HD_SHAFT_LEN_MM,
            (0.0, HD_SHAFT_CENTER_Y, DECK_Z),
            mats["chrome"],
            rot_deg=(90.0, 0.0, 0.0),
        )
        for ex in (-25.0, 25.0):
            add_shcs_y_mm(
                f"Bolt_HD01_M4x20_{ex}",
                ex,
                -45.20,
                DECK_Z,
                shank_r=2.0,
                shank_len=20.0,
                head_r=3.5,
                head_h=4.0,
                shank_dir_y=+1.0,
                mat=mats["chrome"],
            )

        # Stage 1: 17T Pinion (Orange) + 51T Bull Gear (Industrial Blue) — 100% unobstructed in exploded view!
        place_ssot("CONV_HD_02_Pinion_17T", "HD_Pinion_17T", mats["orange"], delta_mm=(0.0, dy_gears, 0.0))
        place_ssot("CONV_HD_03_Bull_Gear_51T", "HD_BullGear_51T", mats["bull_blue"], delta_mm=(0.0, dy_gears, 0.0))
        # Set-screws on Pinion (-X at Y=-64.0) & Bull Gear (-X and +Z at Y=-50.5)
        add_cyl_mm(
            "Grub_Pinion_M3x6",
            1.5,
            6.0,
            (-5.0, -64.0 + dy_gears, HD_MOTOR_Z),
            mats["bolt_dark"],
            rot_deg=(0.0, 90.0, 0.0),
            verts=16,
        )
        add_cyl_mm(
            "Grub_Bull_X_M3x8",
            1.5,
            8.0,
            (-8.0, -50.5 + dy_gears, DECK_Z),
            mats["bolt_dark"],
            rot_deg=(0.0, 90.0, 0.0),
            verts=16,
        )
        add_cyl_mm(
            "Grub_Bull_Z_M3x8",
            1.5,
            8.0,
            (0.0, -50.5 + dy_gears, DECK_Z + 8.0),
            mats["bolt_dark"],
            verts=16,
        )

        # Stage 2: 5th 608ZZ Outboard Bearing + CONV_HD_06 Outer Gearbox Cover
        build_608zz_bearing("Bearing_HD_Outboard_5th", (0.0, HD_OUTBOARD_608_Y + dy_b5, DECK_Z), mats)
        place_ssot("CONV_HD_06_Gearbox_Cover", "HD_Gearbox_Cover", mats["navy"], delta_mm=(0.0, dy_cover, 0.0))

        # 4x M3x10 NEMA 17 mounting screws (inserted from +Y inside CONV_HD_06 flange; pulled slightly behind cover in exploded view)
        dy_nema_bolts = (dy_cover + 10.0) if exploded else 0.0
        for sx in (-15.5, 15.5):
            for sz in (-15.5, 15.5):
                add_shcs_y_mm(
                    f"Bolt_NEMA_M3x10_{sx}_{sz}",
                    sx,
                    -74.5 + dy_nema_bolts,
                    HD_MOTOR_Z + sz,
                    shank_r=1.5,
                    shank_len=10.0,
                    head_r=2.75,
                    head_h=3.0,
                    shank_dir_y=-1.0,
                    mat=mats["chrome"],
                )

        # 4x M3x16 Gearbox Closure Bolts (seated at Y = -65.5 inside CONV_HD_06 counterbores)
        for idx, (bx, bz) in enumerate(COVER_BOLT_XZ):
            add_shcs_y_mm(
                f"Bolt_Cover_M3x16_{idx}",
                bx,
                -65.5 + dy_bolts,
                DECK_Z + bz,
                shank_r=1.5,
                shank_len=16.0,
                head_r=2.75,
                head_h=3.0,
                shank_dir_y=+1.0,
                mat=mats["chrome"],
            )

        # Stage 3: NEMA 17 at (0, -80.5, 39.5) with inward +Y 24 mm D-shaft!
        nema_x, nema_y, nema_z = SSOT["COTS_NEMA17_HD"]["pos_mm"]
        build_nema17_motor(
            "NEMA17_HD",
            (nema_x, nema_y + dy_nema, nema_z),
            body_dir_y=-1.0,
            mats=mats,
            body_len=40.0,
            shaft_len=24.0,
        )

        # Full-Width Internal Slide Bed (CONV_HD_05)
        place_ssot("CONV_HD_05_Full_Slide_Bed", "HD_Full_Slide_Bed", mats["slide_bed"])

        if exploded:
            add_dashed_guide_line(
                "Guide_DriveShaft",
                (0.0, -148.0, DECK_Z),
                (0.0, -32.5, DECK_Z),
                mats["axis_guide"],
            )
            add_dashed_guide_line(
                "Guide_MotorShaft",
                (0.0, -188.0, HD_MOTOR_Z),
                (0.0, -56.0, HD_MOTOR_Z),
                mats["axis_guide"],
            )
    else:
        # Standard Rev L Direct NEMA 17 Drive (CONV_03)
        place_stl("CONV_03_Motor_Mount.stl", "Motor_Mount_Std", mats["orange"], loc_mm=(0.0, -53.0, DECK_Z))
        add_cyl_mm("Shaft_Drive_Std", 4.0, 95.0, (0.0, 1.0, DECK_Z), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))
        add_cyl_mm("Coupler_5x8", 9.5, 25.0, (0.0, -55.0, DECK_Z), mats["alu"], rot_deg=(90.0, 0.0, 0.0))
        build_nema17_motor("NEMA17_Std", (0.0, -73.5, DECK_Z), body_dir_y=-1.0, mats=mats, body_len=40.0, shaft_len=20.0)

    # 10. 44-Link Closed Chain Loop (CONV_HD_04 for HD, CONV_06 for Standard)
    build_chain_loop(heavy_duty=heavy_duty, mats=mats)

    puck_z = BELT_TOP_Z_HD if heavy_duty else BELT_TOP_Z_STD

    # 11. Optional MG996R Active Sorting Diverter (SSOT: CONV_OPT_05a/b/c + 25T Alu Disc Horn — ZERO floating 608ZZ!)
    if with_diverter:
        dz_horn = 14.0 if exploded else 0.0
        dz_arm = 30.0 if exploded else 0.0
        dz_arm_bolts = 50.0 if exploded else 0.0
        dy_chute = 14.0 if exploded else 0.0

        place_ssot("CONV_OPT_05a_Diverter_Base_MG996R", "Diverter_Base", mats["charcoal"])
        for mx in (161.0, 189.0):
            add_shcs_y_mm(
                f"Bolt_DivBase_M4x8_{mx}",
                mx,
                -48.3,
                VSLOT_Z,
                shank_r=2.0,
                shank_len=8.0,
                head_r=3.5,
                head_h=4.0,
                shank_dir_y=+1.0,
                mat=mats["chrome"],
            )

        # True 42.9 mm MG996R Servo (SSOT: (165.0, -62.5, 82.0), spline top at Z = 104.0)
        build_mg996r_servo("MG996R_Diverter", tuple(SSOT["COTS_MG996R_Diverter"]["pos_mm"]), mats)

        # Accurate 25T CNC Aluminium Disc Horn (Ø25.0 x 3.0 mm at X=175.0, Y=-62.5, Z in [104.0, 107.0])
        build_25t_alu_disc_horn("Horn_25T_Alu", (175.0, -62.5), 104.0 + dz_horn, mats)

        # Diverter Arm (Gate65: 98 mm arm closed as an angled deflector gate, tip at (216.4, +26.3))
        place_ssot(
            "CONV_OPT_05b_Diverter_Arm_Gate65",
            "Diverter_Arm",
            mats["orange"],
            delta_mm=(0.0, 0.0, dz_arm),
        )
        # 2x M3x20 socket cap bolts on BCD r = 7.0 mm (along the arm at 65 deg in Gate65 pose, seat at Z = 124.0 inside counterbores!)
        for by_off in (-7.0, 7.0):
            add_shcs_z_mm(
                f"Bolt_DivArm_M3x20_{by_off}",
                175.0 + by_off * math.cos(math.radians(65.0)),
                -62.5 + by_off * math.sin(math.radians(65.0)),
                124.0 + dz_arm_bolts,
                shank_r=1.5,
                shank_len=20.0,
                head_r=2.75,
                head_h=3.0,
                shank_dir_z=-1.0,
                mat=mats["chrome"],
            )

        # Side Exit Chute (SSOT: (175.0, 46.0, 56.0)) + 2x M4x10 V-Slot bolts
        place_ssot(
            "CONV_OPT_05c_Side_Exit_Chute",
            "Side_Exit_Chute",
            mats["navy"],
            delta_mm=(0.0, dy_chute, 0.0),
        )
        for cx in (163.0, 187.0):
            add_shcs_y_mm(
                f"Bolt_Chute_M4x10_{cx}",
                cx,
                52.0 + dy_chute,
                VSLOT_Z,
                shank_r=2.0,
                shank_len=10.0,
                head_r=3.5,
                head_h=4.0,
                shank_dir_y=-1.0,
                mat=mats["chrome"],
            )

        if exploded:
            add_dashed_guide_line(
                "Guide_DiverterSpline",
                (175.0, -62.5, 102.0),
                (175.0, -62.5, 178.0),
                mats["axis_guide"],
            )

        # Pucks
        place_stl(
            "CONV_12_Workpiece_Puck_35mm.stl",
            "Puck_Steel_Diverted",
            mats["steel_puck"],
            loc_mm=(175.0, 48.5 + dy_chute, 105.0),
            rot_deg=(-22.0, 0.0, 0.0),
        )
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Blue", mats["puck_blue"], loc_mm=(55.0, 0.0, puck_z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Red", mats["puck_red"], loc_mm=(115.0, 0.0, puck_z))
    else:
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Blue", mats["puck_blue"], loc_mm=(50.0, 0.0, puck_z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Green", mats["puck_green"], loc_mm=(120.0, 0.0, puck_z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Red", mats["puck_red"], loc_mm=(192.0, 0.0, puck_z))

    # 12. Studio Lighting & Framing Camera
    if exploded:
        # 48° oblique -X/-Y angle so CONV_HD_06 sits to the left-front and 100% of 17T + 51T + 5th 608ZZ + Diverter are visible!
        cam_loc = (-0.495, -0.470, 0.365)
        cam_target = (0.045, -0.065, 0.072)
        lens_mm = 38.0
    elif with_diverter:
        cam_loc = (-0.205, -0.505, 0.445)
        cam_target = (0.110, 0.005, 0.068)
        lens_mm = 43.0
    else:
        cam_loc = (-0.265, -0.470, 0.320)
        cam_target = (0.092, -0.020, 0.064)
        lens_mm = 44.0

    setup_studio(mats, cam_loc=cam_loc, cam_target=cam_target, lens_mm=lens_mm, light_backdrop=False)


# ==============================================================================
# CLEAN STUDIO KNOLLING RENDER OF ALL HD & DIVERTER PRINTED UPGRADE STLs
# ==============================================================================
def build_hd_knolling_scene() -> None:
    """
    Studio knolling grid matching conveyor_all_stls_knolling.png house style:
      Row 1 (Rear, Y = +95 mm):   CONV_HD_05 Full Slide Bed + 2x CONV_15 Cross Braces
      Row 2 (Mid,  Y =  -5 mm):   CONV_HD_06 Cover | CONV_HD_01 Inner Shell | CONV_HD_03 51T | CONV_HD_02 17T | 3x CONV_HD_04 Links
      Row 3 (Front,Y = -118 mm):  CONV_OPT_05a Diverter Base | CONV_OPT_05b Arm | CONV_OPT_05c Side Exit Chute
    """
    reset_scene()
    configure_cycles_gpu(samples=80, res_x=1400, res_y=900)
    mats = create_materials()

    # Row 1 (Rear): Full Slide Bed (170 x 42 mm) + 2x Cross Braces (63.6 x 14 mm each)
    place_knolling_stl("CONV_HD_05_Full_Slide_Bed.stl", "Knoll_HD_05", mats["slide_bed"], (-55.0, 95.0), rot_deg=(0.0, 0.0, 0.0))
    place_knolling_stl("CONV_15_Cross_Brace_x2.stl", "Knoll_CONV_15_A", mats["orange"], (95.0, 108.0), rot_deg=(0.0, 0.0, 90.0))
    place_knolling_stl("CONV_15_Cross_Brace_x2.stl", "Knoll_CONV_15_B", mats["orange"], (95.0, 82.0), rot_deg=(0.0, 0.0, 90.0))

    # Row 2 (Middle): Enclosed 3:1 Gearbox & Reinforced Chain Parts (>=18 mm clear gap between every item!)
    place_knolling_stl("CONV_HD_06_Gearbox_Cover.stl", "Knoll_HD_06", mats["navy"], (-155.0, -5.0), rot_deg=(-90.0, 0.0, 0.0))
    place_knolling_stl("CONV_HD_01_Geared_Motor_Housing.stl", "Knoll_HD_01", mats["charcoal"], (-52.0, -5.0), rot_deg=(90.0, 0.0, 0.0))
    place_knolling_stl("CONV_HD_03_Bull_Gear_51T.stl", "Knoll_HD_03_51T", mats["bull_blue"], (42.0, -5.0), rot_deg=(0.0, 0.0, 0.0))
    place_knolling_stl("CONV_HD_02_Pinion_17T.stl", "Knoll_HD_02_17T", mats["orange"], (105.0, -5.0), rot_deg=(0.0, 0.0, 0.0))
    for k in range(3):
        place_knolling_stl(
            "CONV_HD_04_Heavy_Chain_Link.stl",
            f"Knoll_HD_04_{k}",
            mats["chain_hd"],
            (146.0 + k * 27.0, -5.0),
            rot_deg=(0.0, 0.0, 0.0),
        )

    # Row 3 (Front): MG996R Sorting Diverter Upgrade Kit (OPT_05a, OPT_05b, OPT_05c)
    place_knolling_stl("CONV_OPT_05a_Diverter_Base_MG996R.stl", "Knoll_OPT_05a", mats["charcoal"], (-130.0, -148.0), rot_deg=(0.0, 0.0, 0.0))
    place_knolling_stl("CONV_OPT_05b_Diverter_Arm.stl", "Knoll_OPT_05b", mats["orange"], (-5.0, -148.0), rot_deg=(0.0, 0.0, 0.0))
    place_knolling_stl("CONV_OPT_05c_Side_Exit_Chute.stl", "Knoll_OPT_05c", mats["navy"], (138.0, -155.0), rot_deg=(0.0, 0.0, 180.0))

    setup_studio(
        mats,
        cam_loc=(0.005, -0.555, 0.635),
        cam_target=(0.005, -0.030, 0.012),
        lens_mm=42.0,
        light_backdrop=True,
    )


def render_to_file(out_path: Path) -> None:
    scene = bpy.context.scene
    scene.render.filepath = str(out_path)
    print(f"[RENDER] Rendering -> {out_path} ...")
    bpy.ops.render.render(write_still=True)
    print(f"[RENDER] Done: {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    # 1-3: Assembled Studio Renders -> web/public/renders/ + copies to 05_assembly_guide/images/
    jobs = [
        ("conveyor_hd_base.png", True, False, [("conveyor_hd_base.png", OUT_GUIDE_IMG)]),
        ("conveyor_hd_diverter.png", True, True, [("conveyor_hd_hero.png", OUT_GUIDE_IMG)]),
        ("conveyor_diverter.png", False, True, [("conveyor_diverter.png", OUT_GUIDE_IMG)]),
    ]
    for filename, heavy_duty, with_diverter, copies in jobs:
        build_conveyor_scene(heavy_duty=heavy_duty, with_diverter=with_diverter, exploded=False)
        out_file = OUT_RENDERS / filename
        render_to_file(out_file)
        for dst_name, dst_dir in copies:
            dst_path = dst_dir / dst_name
            shutil.copy2(out_file, dst_path)
            print(f"[COPY] {out_file.name} -> {dst_path}")

    # 4: Exploded Gearbox & Diverter Studio Overview -> 05_assembly_guide/images/
    build_conveyor_scene(heavy_duty=True, with_diverter=True, exploded=True)
    render_to_file(OUT_GUIDE_IMG / "conveyor_hd_exploded_overview.png")

    # 5: Clean Studio Knolling Grid of all HD & Diverter Printed STLs -> 05_assembly_guide/images/
    build_hd_knolling_scene()
    render_to_file(OUT_GUIDE_IMG / "conveyor_hd_all_stls_knolling.png")


if __name__ == "__main__":
    main()
