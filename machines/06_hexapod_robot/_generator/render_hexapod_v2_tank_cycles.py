#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6 — Carrier 3:1 v2 & Tank T8x2 Cycles RTX 4060 Studio Renderer
==============================================================================
Renders all 8 photorealistic 1280x800 Cycles GPU (OPTIX/CUDA + OIDN) studio
renders on a #0b1120 dark studio background with soft 3-point area lighting:

  Carrier 3:1 v2 (Z_CHASSIS = 330 mm, L_TIBIA = 275 mm):
    1. hexapod_carrier_none.png
    2. hexapod_carrier_delta.png    (open Ø264 mm center + 3x 48 mm standoffs!)
    3. hexapod_carrier_dof6.png     (inverted Pakke 1 6-DOF arm under belly)
    4. hexapod_carrier_stewart.png  (inverted Pakke 7 6-UPS Stewart platform)

  Tank T8x2 Spindel (Z_CHASSIS = 330 mm, 6x 2020 + NEMA 17 + T8x2 leadscrew):
    5. hexapod_tank_none.png
    6. hexapod_tank_delta.png
    7. hexapod_tank_dof6.png
    8. hexapod_tank_stewart.png

Run with:
  blender --background --python render_hexapod_v2_tank_cycles.py
"""

from __future__ import annotations

import math
import os
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

# ==============================================================================
# PATHS
# ==============================================================================
SCRIPT_DIR = Path(__file__).resolve().parent
HEX_ROOT = SCRIPT_DIR.parent
MACHINES_DIR = HEX_ROOT.parent
REPO_ROOT = MACHINES_DIR.parent

CARRIER_STL = HEX_ROOT / "03_cad_and_drawings" / "carrier_3to1" / "stl"
TANK_STL = HEX_ROOT / "03_cad_and_drawings" / "tank_t8" / "stl"
DELTA_STL = MACHINES_DIR / "03_delta_robot" / "02_print_files" / "stl"
DOF6_STL = MACHINES_DIR / "01_6dof_robot" / "02_print_files" / "stl"
STEWART_STL = MACHINES_DIR / "07_stewart_hexapod" / "03_cad_and_drawings" / "stl"

OUT_RENDERS = REPO_ROOT / "web" / "public" / "renders"
OUT_GUIDE_IMG = HEX_ROOT / "05_assembly_guide" / "images"

OUT_RENDERS.mkdir(parents=True, exist_ok=True)
OUT_GUIDE_IMG.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# KINEMATIC CONSTANTS (EXACT CAD SINGLE SOURCE OF TRUTH, IN MM)
# ==============================================================================
S = 0.001  # 1 mm -> 0.001 m
DEG = math.pi / 180.0

Z_CHASSIS = 330.0          # Bottom of HEX_CARRIER_01 at Z = 330 mm (top = 344 mm)
RING_H = 14.0
R_INNER = 132.0
R_PIVOT = 158.0
R_OUTER = 172.0
R_DELTA_M5 = 125.0
LEG_ANGLES_DEG = (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)

# Carrier 3:1 v2 leg dimensions
L_COXA = 52.0
L_FEMUR = 115.0
L_TIBIA = 275.0
PINION_X = 27.0
PINION_Z = 33.749
CARRIER_STAND_R = 355.0    # Athletic spider stance (feet at Z = 0.00 mm)

# Tank T8x2 dimensions
TANK_SWING_L = 105.0       # C-C from Coxa pivot to tower -X flange face
TANK_TOWER_X_OFF = 15.0    # HEX_TANK_01 -X flange is at X = -15.0 mm
TANK_LEADSCREW_X = 26.0    # T8x2 & NEMA 17 radial offset from 2020 center
TANK_Z_SWING = 302.0       # HEX_TANK_03 sits cleanly under ring (Z = 302..330)
TANK_2020_LEN = 280.0      # 2020 V-Slot extrusion: Z = 56..336 mm
TANK_Z_ENDCAP = 52.0       # HEX_TANK_01b: Z = 52..70 mm (2020 socket Z=56..70)
TANK_Z_SLIDER = 70.0       # HEX_TANK_02 carriage Z=70..126, foot tip Z=5 + 5mm rubber pad -> Z=0!

# Delta Pakke 3 dimensions
DELTA_R_BASE = 75.0
DELTA_R_EFF = 32.0
DELTA_L_BICEP = 90.0
DELTA_L_FOREARM = 225.0
DELTA_Z_TOP_IK = 350.0
DELTA_D_YOKE = 36.0
DELTA_ARM_ANGLES_DEG = (0.0, 120.0, 240.0)
DELTA_STANDOFF_H = 48.0    # HEX_CARRIER_07 Z = 282..330 mm
DELTA_PLATE_TOP_LOCAL = 14.5  # DELTA_01 local Z spans [-15.5, +14.5]

# Stewart Pakke 7 dimensions (6-UPS industrial linear mode)
STEW_R_BASE = 92.0
STEW_R_PLAT = 72.0
STEW_H_NEUTRAL = 155.0
STEW_BASE_ANGLES = (-11.0, 11.0, 109.0, 131.0, 229.0, 251.0)
STEW_PLAT_ANGLES = (46.0, 74.0, 166.0, 194.0, 286.0, 314.0)
STEW_PAIRING = (5, 0, 1, 2, 3, 4)
STEW_Z_BASE_JOINT = 34.0
STEW_Z_PLAT_JOINT_OFF = -13.0


# ==============================================================================
# CYCLES RTX 4060 ENGINE SETUP
# ==============================================================================
def configure_cycles_gpu(samples: int = 72) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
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

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # Color management
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.15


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
        "charcoal": make_mat("PETG_Charcoal", "#1f2630", metallic=0.05, roughness=0.32, coat=0.12),
        "navy": make_mat("PETG_Navy", "#124c8a", metallic=0.05, roughness=0.28, coat=0.18),
        "orange": make_mat("PETG_Orange", "#f97316", metallic=0.02, roughness=0.28, coat=0.15),
        "sky": make_mat("PETG_Sky", "#2563eb", metallic=0.04, roughness=0.30, coat=0.15),
        "slate": make_mat("PETG_Slate", "#475569", metallic=0.08, roughness=0.34, coat=0.10),
        "servo": make_mat("Servo_Black", "#12161d", metallic=0.05, roughness=0.44),
        "rubber": make_mat("Rubber_Pad", "#0d1015", metallic=0.0, roughness=0.72),
        "alu": make_mat("Alu_2020", "#cfd8e3", metallic=0.90, roughness=0.22),
        "chrome": make_mat("Chrome_Steel", "#eef2f7", metallic=0.98, roughness=0.10),
        "titanium": make_mat("Titanium_Dark", "#2b3544", metallic=0.80, roughness=0.24),
        "brass": make_mat("Brass_C360", "#d4a238", metallic=0.94, roughness=0.20),
        "carbon": make_mat("Carbon_Rod", "#161b24", metallic=0.18, roughness=0.24, coat=0.20),
        "cable_white": make_mat("Cable_White", "#e2e8f0", metallic=0.0, roughness=0.40),
        "pcb_dark": make_mat("PCB_Dark", "#132238", metallic=0.10, roughness=0.35),
        "pcb_blue": make_mat("PCB_Blue", "#0c4a8c", metallic=0.10, roughness=0.35),
        "led_green": make_mat("LED_Green", "#22c55e", roughness=0.2, emission_hex="#22c55e", emission_strength=4.0),
        "puck_red": make_mat("Puck_Red", "#ef4444", roughness=0.28, coat=0.25),
        "puck_green": make_mat("Puck_Green", "#22c55e", roughness=0.28, coat=0.25),
        "puck_blue": make_mat("Puck_Blue", "#3b82f6", roughness=0.28, coat=0.25),
        "floor": make_mat("Studio_Floor", "#374151", metallic=0.08, roughness=0.36, coat=0.08),
    }


# ==============================================================================
# SCENE / STUDIO / MESH HELPERS
# ==============================================================================
_MESH_CACHE: dict[str, bpy.types.Mesh] = {}


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MESH_CACHE.clear()


def load_stl_mesh(path: Path) -> bpy.types.Mesh:
    key = str(path)
    if key in _MESH_CACHE:
        return _MESH_CACHE[key]
    if not path.exists():
        raise FileNotFoundError(f"STL not found: {path}")
    prev_objs = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=str(path))
    new_objs = [o for o in bpy.data.objects if o not in prev_objs]
    if not new_objs:
        raise RuntimeError(f"Failed to import STL: {path}")
    obj = new_objs[0]
    mesh = obj.data
    mesh.use_fake_user = True
    bpy.data.objects.remove(obj, do_unlink=True)
    _MESH_CACHE[key] = mesh
    return mesh


def make_empty(name: str, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(emp)
    if parent is not None:
        emp.parent = parent
    emp.location = loc
    emp.rotation_euler = rot
    return emp


def place_stl(
    path: Path,
    name: str,
    mat: bpy.types.Material,
    parent=None,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    matrix_local: Matrix | None = None,
) -> bpy.types.Object:
    mesh = load_stl_mesh(path)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if matrix_local is not None:
        obj.matrix_local = matrix_local
    else:
        obj.location = loc
        obj.rotation_euler = rot
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.material_slots[0].link = "OBJECT"
        obj.material_slots[0].material = mat
    return obj


def add_box(
    name: str,
    size: tuple[float, float, float],
    mat: bpy.types.Material,
    parent=None,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if parent is not None:
        obj.parent = parent
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    return obj


def add_cylinder(
    name: str,
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    parent=None,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    verts: int = 28,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    if parent is not None:
        obj.parent = parent
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    return obj


def add_sphere(
    name: str,
    radius: float,
    mat: bpy.types.Material,
    parent=None,
    loc=(0, 0, 0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=radius, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    if parent is not None:
        obj.parent = parent
    obj.location = loc
    obj.data.materials.append(mat)
    return obj


def setup_studio(mats: dict[str, bpy.types.Material], cam_loc, cam_target, lens_mm: float = 48.0) -> None:
    scene = bpy.context.scene

    # World: clean #0b1120 dark studio background
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = _hex_to_linear("#0b1120")
    bg.inputs["Strength"].default_value = 0.45

    # Large smooth studio floor at Z = 0
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=3.8, depth=0.01, location=(0, 0, -0.005))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor.data.materials.append(mats["floor"])

    # Soft 3-point area lighting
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

    # Key light (front-right-high, warm-neutral)
    add_area_light("KeyLight", (1.35, -1.25, 1.35), (0.0, 0.0, 0.20), energy=150.0, size=1.15, color=(1.0, 0.98, 0.95))
    # Fill light (front-left-mid, subtle cool tint)
    add_area_light("FillLight", (-1.45, -0.95, 0.85), (0.0, 0.0, 0.18), energy=75.0, size=1.40, color=(0.86, 0.93, 1.0))
    # Rim light (back-top, crisp highlight for aluminum/steel/edges)
    add_area_light("RimLight", (-0.30, 1.45, 1.25), (0.0, 0.0, 0.22), energy=155.0, size=1.20, color=(0.92, 0.97, 1.0))
    # Subtle under-belly bounce light so Delta / 6-DOF / Stewart details pop cleanly!
    add_area_light("BellyFill", (0.55, -0.85, 0.18), (0.0, 0.0, 0.14), energy=14.0, size=0.55, color=(0.95, 0.97, 1.0))

    # Camera
    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = lens_mm
    cam_data.clip_start = 0.01
    cam_data.clip_end = 50.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = cam_loc
    direction = Vector(cam_target) - Vector(cam_loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj


# ==============================================================================
# KINEMATIC SOLVERS
# ==============================================================================
def solve_hexapod_leg_ik(x: float, y: float, z: float, l_coxa: float, l_femur: float, l_tibia: float):
    coxa_rad = math.atan2(y, x)
    r_horiz = math.hypot(x, y)
    u = r_horiz - l_coxa
    v = z
    d = math.hypot(u, v)
    cos_a = max(-1.0, min(1.0, (l_femur**2 + d**2 - l_tibia**2) / (2.0 * l_femur * d)))
    cos_b = max(-1.0, min(1.0, (l_femur**2 + l_tibia**2 - d**2) / (2.0 * l_femur * l_tibia)))
    femur_rad = math.atan2(v, u) + math.acos(cos_a)
    tibia_rad = math.pi / 2.0 - math.acos(cos_b)
    return coxa_rad, femur_rad, tibia_rad


def solve_delta_ik(x: float, y: float, z_ik: float):
    z_rel = z_ik - DELTA_Z_TOP_IK
    thetas = []
    elbows = []
    wrists = []
    for ang_deg in DELTA_ARM_ANGLES_DEG:
        phi = ang_deg * DEG
        c, s = math.cos(phi), math.sin(phi)
        u_eff = x * c + y * s
        v_eff = -x * s + y * c
        du = u_eff + DELTA_R_EFF - DELTA_R_BASE
        dv = v_eff
        dz = z_rel
        l_fore_sq = DELTA_L_FOREARM**2 - dv**2
        rhs = (du**2 + dz**2 + DELTA_L_BICEP**2 - l_fore_sq) / (2.0 * DELTA_L_BICEP)
        R = math.hypot(du, -dz)
        alpha = math.atan2(-dz, du)
        delta = math.acos(max(-1.0, min(1.0, rhs / R)))
        theta = alpha - delta
        thetas.append(theta)
        eu = DELTA_R_BASE + DELTA_L_BICEP * math.cos(theta)
        ez = DELTA_Z_TOP_IK - DELTA_L_BICEP * math.sin(theta)
        elbows.append((eu * c, eu * s, ez))
        wu = u_eff + DELTA_R_EFF
        wv = v_eff
        wrists.append((wu * c - wv * s, wu * s + wv * c, z_ik))
    return thetas, elbows, wrists


def solve_stewart_ik(x: float, y: float, z: float, roll_deg: float, pitch_deg: float, yaw_deg: float):
    rx, ry, rz = roll_deg * DEG, pitch_deg * DEG, yaw_deg * DEG
    rot = Euler((rx, ry, rz), "XYZ").to_matrix()  # Rz * Ry * Rx
    plat_pos = Vector((x, y, STEW_H_NEUTRAL + z))
    base_anchors = []
    plat_anchors = []
    leg_lengths = []
    for i in range(6):
        b_rad = STEW_BASE_ANGLES[i] * DEG
        b = Vector((STEW_R_BASE * math.cos(b_rad), STEW_R_BASE * math.sin(b_rad), STEW_Z_BASE_JOINT))
        base_anchors.append(b)
        p_rad = STEW_PLAT_ANGLES[STEW_PAIRING[i]] * DEG
        p_loc = Vector((STEW_R_PLAT * math.cos(p_rad), STEW_R_PLAT * math.sin(p_rad), STEW_Z_PLAT_JOINT_OFF))
        p_w = plat_pos + rot @ p_loc
        plat_anchors.append(p_w)
        leg_lengths.append((p_w - b).length)
    return plat_pos, rot, base_anchors, plat_anchors, leg_lengths


# ==============================================================================
# SHARED CHASSIS RING (3x HEX_CARRIER_01 at Z = 330..344 mm)
# ==============================================================================
def build_shared_chassis_ring(body_root, mats, include_belly_adapter: bool):
    arc_stl = CARRIER_STL / "HEX_CARRIER_01_Chassis_Arc_120deg_x3.stl"
    for i, deg in enumerate((0.0, 120.0, 240.0)):
        place_stl(arc_stl, f"ChassisArc_{i}", mats["charcoal"], parent=body_root, rot=(0, 0, deg * DEG))

    # M4 stainless bolts at the 3 seam joints (0, 120, 240 deg)
    for deg in (0.0, 120.0, 240.0):
        rad = deg * DEG
        for r_b in (122.0, 146.0):
            add_cylinder(
                f"SeamBolt_{int(deg)}_{int(r_b)}",
                radius=2.6,
                depth=16.5,
                mat=mats["chrome"],
                parent=body_root,
                loc=(r_b * math.cos(rad), r_b * math.sin(rad), 7.5),
            )

    # Top-deck electronics on solid arc centers (60°, 180°, 300° at R=152 mm, Z=14+1.6)
    # ESP32 at 300°, 2x PCA9685 at 60° and 180°
    for label, ang_deg, dims, mat_k in (
        ("PCA9685_A", 60.0, (24.0, 56.0, 3.0), "pcb_blue"),
        ("PCA9685_B", 180.0, (24.0, 56.0, 3.0), "pcb_blue"),
        ("ESP32_MCU", 300.0, (26.0, 48.0, 3.2), "pcb_dark"),
    ):
        rad = ang_deg * DEG
        r_e = 152.0
        grp = make_empty(label, parent=body_root, loc=(r_e * math.cos(rad), r_e * math.sin(rad), 15.6), rot=(0, 0, rad))
        add_box(f"{label}_PCB", dims, mats[mat_k], parent=grp)
        if label == "ESP32_MCU":
            add_box("ESP32_RF", (14.0, 16.0, 3.0), mats["chrome"], parent=grp, loc=(0, 10.0, 2.8))
            add_box("ESP32_LED", (2.5, 2.5, 1.5), mats["led_green"], parent=grp, loc=(4.0, -14.0, 2.0))
        else:
            add_box(f"{label}_Pins", (8.0, 44.0, 6.0), mats["servo"], parent=grp, loc=(4.0, 0.0, 4.0))

    # Optional HEX_CARRIER_02 Belly Adapter (Z = -12..0 relative to body_root -> world Z = 318..330)
    if include_belly_adapter:
        place_stl(
            CARRIER_STL / "HEX_CARRIER_02_Belly_Adapter_Delta_6DOF.stl",
            "BellyAdapter",
            mats["navy"],
            parent=body_root,
            loc=(0, 0, -12.0),
        )
        # 3x M5 bolts tying Belly Adapter to the 3 inward chassis tabs (R=98.5 at 60, 180, 300°)
        for deg in (60.0, 180.0, 300.0):
            rad = deg * DEG
            add_cylinder(
                f"BellyBolt_{int(deg)}",
                radius=3.5,
                depth=28.0,
                mat=mats["chrome"],
                parent=body_root,
                loc=(98.5 * math.cos(rad), 98.5 * math.sin(rad), 1.0),
            )


# ==============================================================================
# VARIANT A: CARRIER 3:1 v2 LEGS (L_TIBIA = 275 mm, Z_CHASSIS = 330 mm)
# ==============================================================================
def build_carrier_v2_legs(body_root, mats):
    coxa_stl = CARRIER_STL / "HEX_CARRIER_03_Geared_Coxa_Box_x6.stl"
    pinion_stl = CARRIER_STL / "HEX_CARRIER_04_Gear_14T_Pinion_x6.stl"
    femur_stl = CARRIER_STL / "HEX_CARRIER_05_Geared_Femur_42T_x6.stl"
    tibia_stl = CARRIER_STL / "HEX_CARRIER_06_Tall_Tibia_275mm_x6.stl"

    # Compute exact standing IK for foot at R = CARRIER_STAND_R, Z_world = 0.0
    lx = CARRIER_STAND_R - R_PIVOT
    coxa_rad, femur_rad, tibia_rad = solve_hexapod_leg_ik(lx, 0.0, -Z_CHASSIS, L_COXA, L_FEMUR, L_TIBIA)
    print(f"[CARRIER v2] Stand R={CARRIER_STAND_R}mm, Z={Z_CHASSIS}mm -> femur={math.degrees(femur_rad):.2f}°, tibia={math.degrees(tibia_rad):.2f}°")

    for idx, ang_deg in enumerate(LEG_ANGLES_DEG):
        ang = ang_deg * DEG
        mount = make_empty(
            f"CarrierLeg_{idx}_Mount",
            parent=body_root,
            loc=(R_PIVOT * math.cos(ang), R_PIVOT * math.sin(ang), 0.0),
            rot=(0, 0, ang),
        )
        # Tangential Coxa MG996R servo
        tang_dir = 1.0 if idx % 2 == 0 else -1.0
        add_box(f"CoxaSrv_{idx}", (20.4, 40.7, 38.0), mats["servo"], parent=mount, loc=(0, tang_dir * 10.0, -5.0))

        coxa_grp = make_empty(f"Coxa_{idx}", parent=mount, rot=(0, 0, coxa_rad))
        place_stl(coxa_stl, f"CoxaSTL_{idx}", mats["charcoal"], parent=coxa_grp)

        # 2x 608ZZ chrome bearings + M8 stainless hip axle at (L_COXA, ±11.5, 0)
        for sy in (-11.5, 11.5):
            add_cylinder(
                f"HipBrg_{idx}_{int(sy)}",
                radius=11.0,
                depth=7.0,
                mat=mats["chrome"],
                parent=coxa_grp,
                loc=(L_COXA, sy, 0.0),
                rot=(math.pi / 2.0, 0, 0),
            )
        add_cylinder(
            f"HipAxle_{idx}",
            radius=4.0,
            depth=36.0,
            mat=mats["chrome"],
            parent=coxa_grp,
            loc=(L_COXA, 0.0, 0.0),
            rot=(math.pi / 2.0, 0, 0),
        )

        # MG996R femur drive servo + 14T orange pinion at (PINION_X, 0, PINION_Z)
        add_box(f"FemurSrv_{idx}", (40.7, 20.4, 38.0), mats["servo"], parent=coxa_grp, loc=(PINION_X - 8.0, 18.0, PINION_Z))
        pinion_grp = make_empty(f"PinionGrp_{idx}", parent=coxa_grp, loc=(PINION_X, 0.0, PINION_Z), rot=(0, 3.0 * femur_rad, 0))
        place_stl(pinion_stl, f"PinionSTL_{idx}", mats["orange"], parent=pinion_grp, loc=(0, 5.0, 0), rot=(math.pi / 2.0, 0, 0))

        # 42T Geared Femur
        femur_grp = make_empty(f"Femur_{idx}", parent=coxa_grp, loc=(L_COXA, 0.0, 0.0), rot=(0, -femur_rad, 0))
        place_stl(femur_stl, f"FemurSTL_{idx}", mats["navy"], parent=femur_grp)

        # Knee MG996R servo + orange accent cap + chrome pin
        add_box(f"KneeSrv_{idx}", (40.7, 20.4, 38.0), mats["servo"], parent=femur_grp, loc=(L_FEMUR - 10.0, 0.0, 0.0))
        add_cylinder(
            f"KneePin_{idx}",
            radius=4.5,
            depth=24.0,
            mat=mats["orange"],
            parent=femur_grp,
            loc=(L_FEMUR, 0.0, 0.0),
            rot=(math.pi / 2.0, 0, 0),
        )

        # Tall 275 mm Tibia touching Z = 0.00 mm cleanly
        tibia_grp = make_empty(f"Tibia_{idx}", parent=femur_grp, loc=(L_FEMUR, 0.0, 0.0), rot=(0, tibia_rad, 0))
        place_stl(tibia_stl, f"TibiaSTL_{idx}", mats["charcoal"], parent=tibia_grp)
        # Small orange rubber tip highlight at foot (0, 0, -273)
        add_sphere(f"FootTip_{idx}", radius=4.8, mat=mats["orange"], parent=tibia_grp, loc=(0.0, 0.0, -L_TIBIA + 4.5))


# ==============================================================================
# VARIANT B: TANK T8x2 SPINDEL LEGS (Z_CHASSIS = 330 mm)
# ==============================================================================
def build_tank_t8_legs(body_root, mats):
    tower_stl = TANK_STL / "HEX_TANK_01_Vertical_Z_Tower_x6.stl"
    endcap_stl = TANK_STL / "HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl"
    slider_stl = TANK_STL / "HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl"
    swing_stl = TANK_STL / "HEX_TANK_03_Horizontal_Swing_Arm_x6.stl"

    # Relative to body_root (Z_CHASSIS = 330.0 mm):
    z_swing_rel = TANK_Z_SWING - Z_CHASSIS       # -28.0 mm (Z_world = 302..330)
    z_endcap_rel = TANK_Z_ENDCAP - Z_CHASSIS     # -278.0 mm (Z_world = 52..70)
    z_slider_rel = TANK_Z_SLIDER - Z_CHASSIS     # -260.0 mm (Z_world = 70..126, foot = 5 -> rubber pad -> 0)

    for idx, ang_deg in enumerate(LEG_ANGLES_DEG):
        ang = ang_deg * DEG
        mount = make_empty(
            f"TankLeg_{idx}_Mount",
            parent=body_root,
            loc=(R_PIVOT * math.cos(ang), R_PIVOT * math.sin(ang), 0.0),
            rot=(0, 0, ang),
        )

        # 1. Coxa DS3218 / MG996R heavy servo seated in chassis arc pocket + top chrome hub
        tang_dir = 1.0 if idx % 2 == 0 else -1.0
        add_box(f"TankCoxaSrv_{idx}", (20.4, 40.7, 38.0), mats["servo"], parent=mount, loc=(0.0, tang_dir * 10.0, 12.0))
        add_cylinder(f"TankCoxaHub_{idx}", radius=11.0, depth=34.0, mat=mats["chrome"], parent=mount, loc=(0.0, 0.0, -14.0))

        # 2. Horizontal Swing Arm (HEX_TANK_03: X = -15.5..+105.0, Z = 0..28 -> world 302..330)
        place_stl(swing_stl, f"TankSwing_{idx}", mats["charcoal"], parent=mount, loc=(0.0, 0.0, z_swing_rel))

        # 3. Vertical Z-Tower group centered on 2020 V-Slot axis at X = 105 + 15 = 120 mm (R = 278 mm)
        tower_x = TANK_SWING_L + TANK_TOWER_X_OFF
        tower_grp = make_empty(f"TankTowerGrp_{idx}", parent=mount, loc=(tower_x, 0.0, 0.0))

        # Top Z-Tower block (HEX_TANK_01: Z_local = 0..44 -> world 302..346)
        place_stl(tower_stl, f"TankTowerTop_{idx}", mats["navy"], parent=tower_grp, loc=(0.0, 0.0, z_swing_rel))

        # 4x M4 chrome flange bolts joining Swing Arm (+105) to Tower (-15)
        for fy in (-16.0, 16.0):
            for fz in (6.0, 22.0):
                add_cylinder(
                    f"TankFlangeBolt_{idx}_{int(fy)}_{int(fz)}",
                    radius=2.6,
                    depth=20.0,
                    mat=mats["chrome"],
                    parent=tower_grp,
                    loc=(-15.0, fy, z_swing_rel + fz),
                    rot=(0.0, math.pi / 2.0, 0.0),
                )

        # 4. NEMA 17 Stepper Motor (42x42x40 mm) bolted on top deck of HEX_TANK_01 (world Z = 346..386)
        nema_z0 = z_swing_rel + 44.0
        # Silver anodized front flange plate (42x42x6 mm)
        add_box(f"NEMA17_Flange_{idx}", (42.0, 42.0, 6.0), mats["alu"], parent=tower_grp, loc=(TANK_LEADSCREW_X, 0.0, nema_z0 + 3.0))
        # Matte black stator stack (42x42x28 mm)
        add_box(f"NEMA17_Body_{idx}", (41.6, 41.6, 28.0), mats["servo"], parent=tower_grp, loc=(TANK_LEADSCREW_X, 0.0, nema_z0 + 20.0))
        # Silver rear endbell (42x42x6 mm)
        add_box(f"NEMA17_Rear_{idx}", (42.0, 42.0, 6.0), mats["alu"], parent=tower_grp, loc=(TANK_LEADSCREW_X, 0.0, nema_z0 + 37.0))
        # 4x M3 corner bolts on NEMA 17
        for bx in (-15.5, 15.5):
            for by in (-15.5, 15.5):
                add_cylinder(
                    f"NEMA17_Bolt_{idx}_{int(bx)}_{int(by)}",
                    radius=1.8,
                    depth=43.0,
                    mat=mats["chrome"],
                    parent=tower_grp,
                    loc=(TANK_LEADSCREW_X + bx, by, nema_z0 + 20.0),
                )

        # 5. Silver anodized 2020 V-Slot aluminum extrusion (20x20x280 mm, world Z = 56..336 mm)
        z_2020_center = (z_endcap_rel + 4.0) + TANK_2020_LEN * 0.5
        add_box(f"Alu2020_{idx}", (20.0, 20.0, TANK_2020_LEN), mats["alu"], parent=tower_grp, loc=(0.0, 0.0, z_2020_center))
        # Subtle dark V-slot groove strips on all 4 faces so 2020 extrusion reads unmistakably!
        for sx, sy, gw, gd in ((10.1, 0, 0.6, 5.6), (-10.1, 0, 0.6, 5.6), (0, 10.1, 5.6, 0.6), (0, -10.1, 5.6, 0.6)):
            add_box(f"VSlot_{idx}_{int(sx)}_{int(sy)}", (gw, gd, TANK_2020_LEN - 4.0), mats["titanium"], parent=tower_grp, loc=(sx, sy, z_2020_center))

        # 6. Gleaming Stainless T8x2 Leadscrew (Ø8 mm, world Z = 58..330) + Aluminum Coupler (Z = 315..340)
        z_rod_bot = z_endcap_rel + 6.0
        z_rod_top = z_swing_rel + 36.0
        add_cylinder(
            f"Leadscrew_T8_{idx}",
            radius=4.0,
            depth=(z_rod_top - z_rod_bot),
            mat=mats["chrome"],
            parent=tower_grp,
            loc=(TANK_LEADSCREW_X, 0.0, 0.5 * (z_rod_bot + z_rod_top)),
        )
        # Flexible aluminum shaft coupler (Ø19 x 25 mm)
        add_cylinder(
            f"Coupler_{idx}",
            radius=9.5,
            depth=25.0,
            mat=mats["alu"],
            parent=tower_grp,
            loc=(TANK_LEADSCREW_X, 0.0, z_swing_rel + 24.0),
        )

        # 7. Lower 608ZZ EndCap (HEX_TANK_01b, world Z = 52..70 mm) + 608ZZ chrome bearing
        place_stl(endcap_stl, f"TankEndCap_{idx}", mats["orange"], parent=tower_grp, loc=(0.0, 0.0, z_endcap_rel))
        add_cylinder(
            f"EndCapBrg_{idx}",
            radius=11.0,
            depth=7.0,
            mat=mats["chrome"],
            parent=tower_grp,
            loc=(TANK_LEADSCREW_X, 0.0, z_endcap_rel + 14.5),
        )

        # 8. Leadscrew Foot Slider (HEX_TANK_02, world Z = 70..126, foot = 5..70) + Brass T8 Nut + Rubber Pad (Z=0..7.5)
        place_stl(slider_stl, f"TankSlider_{idx}", mats["charcoal"], parent=tower_grp, loc=(0.0, 0.0, z_slider_rel))
        # Flanged brass T8x2 nut seated cleanly on top deck of carriage (Z_local = 52..62)
        add_cylinder(
            f"BrassNutFlange_{idx}",
            radius=11.0,
            depth=4.0,
            mat=mats["brass"],
            parent=tower_grp,
            loc=(TANK_LEADSCREW_X, 0.0, z_slider_rel + 54.0),
        )
        add_cylinder(
            f"BrassNutCollar_{idx}",
            radius=5.4,
            depth=11.0,
            mat=mats["brass"],
            parent=tower_grp,
            loc=(TANK_LEADSCREW_X, 0.0, z_slider_rel + 61.0),
        )
        # Molded black rubber foot pad (Ø20 x 7.5 mm) seated in Ø16 pocket at foot bottom (X=36, Z_world=0..7.5)
        add_cylinder(
            f"TankFootPad_{idx}",
            radius=10.2,
            depth=7.5,
            mat=mats["rubber"],
            parent=tower_grp,
            loc=(36.0, 0.0, -Z_CHASSIS + 3.75),
        )


# ==============================================================================
# UNDER-BELLY PAYLOAD 1: PAKKE 3 DELTA ROBOT (OPEN CENTER + 3x 48 mm STANDOFFS!)
# ==============================================================================
def build_under_delta(body_root, mats):
    standoff_stl = CARRIER_STL / "HEX_CARRIER_07_Delta_Drop_Standoff_x3.stl"

    # 1. Mount 3x HEX_CARRIER_07_Delta_Drop_Standoff_x3 hanging from HEX_CARRIER_01 inward tabs
    #    at R = 125.0 mm, angles 60°, 180°, 300°, Z_local = -48.0..0.0 (world Z = 282..330 mm)
    for deg in (60.0, 180.0, 300.0):
        rad = deg * DEG
        sx, sy = R_DELTA_M5 * math.cos(rad), R_DELTA_M5 * math.sin(rad)
        place_stl(standoff_stl, f"DeltaStandoff_{int(deg)}", mats["navy"], parent=body_root, loc=(sx, sy, -DELTA_STANDOFF_H))
        # M5 stainless through-bolt spanning Chassis Arc + Standoff + DELTA_01 top plate
        add_cylinder(
            f"DeltaStandoffBolt_{int(deg)}",
            radius=2.8,
            depth=84.0,
            mat=mats["chrome"],
            parent=body_root,
            loc=(sx, sy, -26.0),
        )

    # 2. Bolt DELTA_01_Top_Motor_Plate flush against bottom of the 3 standoffs (Z_world = 282 mm)
    #    DELTA_01 local top face is at +14.5 mm -> plate origin (shoulder plane) is at Z_rel = -48 - 14.5 = -62.5 mm
    z_delta_origin_rel = -DELTA_STANDOFF_H - DELTA_PLATE_TOP_LOCAL  # -62.5 mm -> world Z = 267.5 mm
    delta_root = make_empty("DeltaRoot", parent=body_root, loc=(0.0, 0.0, z_delta_origin_rel - DELTA_Z_TOP_IK))

    place_stl(
        DELTA_STL / "DELTA_01_Top_Motor_Plate.stl",
        "DeltaTopPlate",
        mats["charcoal"],
        parent=delta_root,
        loc=(0.0, 0.0, DELTA_Z_TOP_IK),
    )

    # Solve Delta IK for graceful centered-slightly-offset pick pose (Z_eff = 267.5 - 145 = 122.5 mm, Z_tcp ≈ 76 mm)
    dx, dy, dz_ik = 12.0, -8.0, DELTA_Z_TOP_IK - 145.0
    thetas, elbows, wrists = solve_delta_ik(dx, dy, dz_ik)
    z_eff_world = Z_CHASSIS + z_delta_origin_rel + (dz_ik - DELTA_Z_TOP_IK)
    print(f"[DELTA] Open-center Z_plate_top={Z_CHASSIS - DELTA_STANDOFF_H:.1f}mm, Z_eff={z_eff_world:.1f}mm, Z_tcp≈{z_eff_world - 46.8:.1f}mm")

    bicep_stl = DELTA_STL / "DELTA_04_Bicep_Arm_x3.stl"
    rod_stl = DELTA_STL / "DELTA_05_Forearm_Rod_x6.stl"
    z_axis = Vector((0.0, 0.0, 1.0))

    for i, ang_deg in enumerate(DELTA_ARM_ANGLES_DEG):
        phi = ang_deg * DEG
        c, s = math.cos(phi), math.sin(phi)
        pivot = make_empty(
            f"DeltaPivot_{i}",
            parent=delta_root,
            loc=(DELTA_R_BASE * c, DELTA_R_BASE * s, DELTA_Z_TOP_IK),
            rot=(0, 0, phi),
        )
        # Bicep arm
        bicep_grp = make_empty(f"DeltaBicep_{i}", parent=pivot, rot=(0, thetas[i], 0))
        place_stl(bicep_stl, f"DeltaBicepSTL_{i}", mats["navy"], parent=bicep_grp)

        # Shoulder MG996R servo
        add_box(
            f"DeltaSrv_{i}",
            (40.0, 20.0, 38.0),
            mats["servo"],
            parent=delta_root,
            loc=((DELTA_R_BASE - 8.0) * c - 14.0 * s, (DELTA_R_BASE - 8.0) * s + 14.0 * c, DELTA_Z_TOP_IK + 2.0),
            rot=(0, 0, phi),
        )

        # Twin parallel carbon forearm rods + chrome ball joints
        tx, ty = -s, c
        ex, ey, ez = elbows[i]
        wx, wy, wz = wrists[i]
        for j, sign in enumerate((-1.0, 1.0)):
            off = sign * (DELTA_D_YOKE * 0.5)
            p_top = Vector((ex + tx * off, ey + ty * off, ez))
            p_bot = Vector((wx + tx * off, wy + ty * off, wz))
            vec = p_top - p_bot
            q = z_axis.rotation_difference(vec.normalized())
            mat_loc = Matrix.Translation(p_bot) @ q.to_matrix().to_4x4()
            place_stl(rod_stl, f"DeltaRod_{i}_{j}", mats["carbon"], parent=delta_root, matrix_local=mat_loc)
            add_sphere(f"DeltaBallTop_{i}_{j}", radius=4.0, mat=mats["chrome"], parent=delta_root, loc=p_top)
            add_sphere(f"DeltaBallBot_{i}_{j}", radius=4.0, mat=mats["chrome"], parent=delta_root, loc=p_bot)

    # End effector + Mini Parallel Gripper + SG90 blue servo + orange fingers
    eff_grp = make_empty("DeltaEffector", parent=delta_root, loc=(dx, dy, dz_ik))
    place_stl(DELTA_STL / "DELTA_06_End_Effector_Platform.stl", "DeltaEffSTL", mats["charcoal"], parent=eff_grp)
    place_stl(DELTA_STL / "DELTA_07_Mini_Parallel_Gripper_Body.stl", "DeltaGripBody", mats["navy"], parent=eff_grp, loc=(0, 0, -3.6))
    add_box("DeltaSG90", (22.0, 12.0, 22.0), mats["sky"], parent=eff_grp, loc=(0, 6.0, -10.0))
    place_stl(DELTA_STL / "DELTA_08_Gripper_Fingers_L_R.stl", "DeltaFingerL", mats["orange"], parent=eff_grp, loc=(-13.0, 0, -24.8), rot=(0, 0, math.pi))
    place_stl(DELTA_STL / "DELTA_08_Gripper_Fingers_L_R.stl", "DeltaFingerR", mats["orange"], parent=eff_grp, loc=(13.0, 0, -24.8))


# ==============================================================================
# UNDER-BELLY PAYLOAD 2: PAKKE 1 6-DOF ROBOT ARM (INVERTED UNDER HEX_CARRIER_02)
# ==============================================================================
def _make_pivot_mat(pivot: tuple[float, float, float], axis: str, deg: float) -> Matrix:
    p = Vector(pivot)
    return Matrix.Translation(p) @ Matrix.Rotation(deg * DEG, 4, axis) @ Matrix.Translation(-p)


def build_under_dof6(body_root, mats):
    # Mounted inverted directly underneath HEX_CARRIER_02 at Z_rel = -12.0 mm (world Z = 318 mm)
    dof6_mount = make_empty("Dof6Mount", parent=body_root, loc=(0.0, 0.0, -12.0), rot=(math.pi, 0.0, 0.0))
    T_base = Matrix.Rotation(math.pi / 2.0, 4, "X") @ Matrix.Translation((190.0, 76.0, 182.5))

    # Graceful forward-down reaching pose aimed cleanly between the front legs toward the pucks
    deg = [68.0, -34.0, -84.0, 15.0, -32.0, 20.0]
    T1 = T_base @ _make_pivot_mat((-190.0, -33.0, -182.5), "Y", deg[0])
    T2 = T1 @ _make_pivot_mat((-190.0, 0.0, -182.5), "Z", deg[1])
    T3 = T2 @ _make_pivot_mat((-100.0, 0.0, -182.5), "Z", deg[2])
    T4 = T3 @ _make_pivot_mat((-152.0, 35.5, -182.5), "X", deg[3])
    T5 = T4 @ _make_pivot_mat((-182.703, 35.5, -182.5), "Z", deg[4])
    T6 = T5 @ _make_pivot_mat((-236.0, 35.5, -182.5), "X", deg[5])

    # Check approximate gripper tip Z in world mm
    tip_local = T6 @ Vector((-290.0, 35.5, -182.5))
    tip_world = Vector((0.0, 0.0, Z_CHASSIS - 12.0)) + (Matrix.Rotation(math.pi, 3, "X") @ tip_local)
    print(f"[6-DOF] Inverted tip world approx: ({tip_world.x:.1f}, {tip_world.y:.1f}, {tip_world.z:.1f}) mm")

    parts = [
        ("MB1", T_base, "charcoal"),
        ("B1", T1, "charcoal"),
        ("M1", T2, "navy"),
        ("F1", T3, "charcoal"),
        ("J4_RINNEGAN_ROLL", T4, "navy"),
        ("J5_RINNEGAN_WRIST", T5, "charcoal"),
        ("J6_QUICK_CHANGE", T6, "brass"),
        ("G1", T6, "navy"),
        ("G2", T6, "charcoal"),
        ("G3", T6, "orange"),
        ("G4", T6, "orange"),
    ]
    for fname, tmat, mk in parts:
        place_stl(DOF6_STL / f"{fname}.stl", f"Dof6_{fname}", mats[mk], parent=dof6_mount, matrix_local=tmat)


# ==============================================================================
# UNDER-BELLY PAYLOAD 3: PAKKE 7 STEWART 6-DOF PLATFORM (INVERTED 6-UPS!)
# ==============================================================================
def build_under_stewart(body_root, mats):
    # Bolted UPRIGHT ON TOP of HEX_CARRIER_02 (Z_rel = 0.0 mm -> world Z = 330.0 mm, recessed cleanly inside Ø264 mm ring!)
    # STEW_01 6x M5 ears @ R=98.5 mm (-29, 29, 91, 149, 211, 269°) bolt straight onto HEX_CARRIER_02!
    stew_mount = make_empty("StewartMount", parent=body_root, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0))

    # Base plate (STEW_01) + ventilated cover (STEW_08)
    place_stl(STEWART_STL / "STEW_01_Base_Plate.stl", "StewBase", mats["alu"], parent=stew_mount)
    place_stl(STEWART_STL / "STEW_08_Base_Electronics_Cover.stl", "StewCover", mats["titanium"], parent=stew_mount, loc=(0, 0, 18.0))

    # 6x M5 stainless bolts on STEW_01 mounting ears
    for deg in (-29.0, 29.0, 91.0, 149.0, 211.0, 269.0):
        rad = deg * DEG
        add_cylinder(
            f"StewMountBolt_{int(deg)}",
            radius=3.0,
            depth=22.0,
            mat=mats["chrome"],
            parent=stew_mount,
            loc=(98.5 * math.cos(rad), 98.5 * math.sin(rad), 0.0),
        )

    # Solve 6-DOF Stewart IK with dramatic +8° roll / +8° pitch tilt!
    plat_pos, rot_mat, base_anchors, plat_anchors, leg_lengths = solve_stewart_ik(
        x=0.0, y=0.0, z=12.0, roll_deg=8.0, pitch_deg=8.0, yaw_deg=10.0
    )
    z_plat_world = (Z_CHASSIS - 12.0) - plat_pos.z
    print(f"[STEWART] Inverted 6-UPS plat Z_world={z_plat_world:.1f}mm (bottom≈{z_plat_world - 16.0:.1f}mm), legs={[round(l,1) for l in leg_lengths]}")

    # Top payload platform (STEW_02)
    plat_grp = make_empty("StewPlatGrp", parent=stew_mount)
    plat_grp.matrix_local = Matrix.Translation(plat_pos) @ rot_mat.to_4x4()
    place_stl(STEWART_STL / "STEW_02_Top_Platform.stl", "StewPlatform", mats["alu"], parent=plat_grp)

    clev_stl = STEWART_STL / "STEW_07_Universal_Joint_Clevis_x12.stl"
    cyl_stl = STEWART_STL / "STEW_05_UPS_Actuator_Cylinder_x6.stl"
    pis_stl = STEWART_STL / "STEW_06_UPS_Actuator_Piston_x6.stl"

    # 6x base clevises + cross-pins
    for i, b_deg in enumerate(STEW_BASE_ANGLES):
        b_rad = b_deg * DEG
        bx, by = STEW_R_BASE * math.cos(b_rad), STEW_R_BASE * math.sin(b_rad)
        place_stl(clev_stl, f"StewBaseClev_{i}", mats["titanium"], parent=stew_mount, loc=(bx, by, 21.0), rot=(0, 0, b_rad + math.pi / 2.0))
        add_cylinder(
            f"StewBasePin_{i}",
            radius=1.8,
            depth=20.0,
            mat=mats["chrome"],
            parent=stew_mount,
            loc=(bx, by, 34.0),
            rot=(math.pi / 2.0, 0, b_rad),
        )

    # 6x upper inverted clevises on STEW_02 underside + cross-pins
    for i, p_deg in enumerate(STEW_PLAT_ANGLES):
        p_rad = p_deg * DEG
        px, py = STEW_R_PLAT * math.cos(p_rad), STEW_R_PLAT * math.sin(p_rad)
        clev_mat = (
            Matrix.Translation((px, py, 0.0))
            @ Matrix.Rotation(p_rad + math.pi / 2.0, 4, "Z")
            @ Matrix.Rotation(math.pi, 4, "X")
        )
        place_stl(clev_stl, f"StewPlatClev_{i}", mats["titanium"], parent=plat_grp, matrix_local=clev_mat)
        add_cylinder(
            f"StewPlatPin_{i}",
            radius=1.8,
            depth=20.0,
            mat=mats["chrome"],
            parent=plat_grp,
            loc=(px, py, -13.0),
            rot=(math.pi / 2.0, 0, p_rad),
        )

    # 6x telescopic linear actuator cylinders (STEW_05) + gleaming chrome pistons (STEW_06)
    z_axis = Vector((0.0, 0.0, 1.0))
    for i in range(6):
        b = base_anchors[i]
        p = plat_anchors[i]
        v = p - b
        length = v.length
        q = z_axis.rotation_difference(v.normalized())
        leg_grp = make_empty(f"StewUPSLeg_{i}", parent=stew_mount)
        leg_grp.matrix_local = Matrix.Translation(b) @ q.to_matrix().to_4x4()
        place_stl(cyl_stl, f"StewCyl_{i}", mats["titanium"], parent=leg_grp)
        place_stl(pis_stl, f"StewPis_{i}", mats["chrome"], parent=leg_grp, loc=(0.0, 0.0, max(18.0, length - 76.0)))


# ==============================================================================
# OPTIONAL FLOOR SORTING PUCKS (FOR DELTA & 6-DOF VISUAL SCALE)
# ==============================================================================
def add_floor_pucks(root_mm, mats):
    for name, loc, mk in (
        ("Puck_Red", (8.0, -14.0, 7.0), "puck_red"),
        ("Puck_Green", (-28.0, 14.0, 7.0), "puck_green"),
        ("Puck_Blue", (38.0, 22.0, 7.0), "puck_blue"),
    ):
        add_cylinder(name, radius=13.0, depth=14.0, mat=mats[mk], parent=root_mm, loc=loc)


# ==============================================================================
# MASTER RENDER FUNCTION
# ==============================================================================
def render_config(variant: str, payload: str, out_path: Path, samples: int = 72) -> None:
    print(f"\n==================== RENDERING: {variant} + {payload} -> {out_path.name} ====================")
    reset_scene()
    configure_cycles_gpu(samples=samples)
    mats = create_materials()

    # Camera framing tuned for Z_CHASSIS = 330 mm (and taller upright Stewart top-deck payload!)
    if payload == "stewart":
        cam_loc = (0.94, -1.16, 0.68)
        cam_target = (0.0, 0.0, 0.255)
        lens_mm = 44.0
    elif variant == "carrier":
        cam_loc = (0.78, -0.96, 0.50)
        cam_target = (0.0, 0.0, 0.175)
        lens_mm = 44.0
    else:
        cam_loc = (0.80, -0.98, 0.54)
        cam_target = (0.0, 0.0, 0.190)
        lens_mm = 44.0

    setup_studio(mats, cam_loc=cam_loc, cam_target=cam_target, lens_mm=lens_mm)

    # Root empty scaled 1 mm -> 0.001 m
    root_mm = make_empty("RobotRoot_mm")
    root_mm.scale = (S, S, S)

    body_root = make_empty("ChassisBody", parent=root_mm, loc=(0.0, 0.0, Z_CHASSIS))

    # Delta omits HEX_CARRIER_02 so the Ø264 mm open center is 100% unobstructed!
    include_belly = payload != "delta"
    build_shared_chassis_ring(body_root, mats, include_belly_adapter=include_belly)

    if variant == "carrier":
        build_carrier_v2_legs(body_root, mats)
    elif variant == "tank":
        build_tank_t8_legs(body_root, mats)
    else:
        raise ValueError(f"Unknown variant: {variant}")

    if payload == "delta":
        build_under_delta(body_root, mats)
        add_floor_pucks(root_mm, mats)
    elif payload == "dof6":
        build_under_dof6(body_root, mats)
        add_floor_pucks(root_mm, mats)
    elif payload == "stewart":
        build_under_stewart(body_root, mats)
    elif payload == "none":
        pass
    else:
        raise ValueError(f"Unknown payload: {payload}")

    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"[DONE] Saved: {out_path}")


def main() -> None:
    jobs = [
        ("carrier", "none", OUT_RENDERS / "hexapod_carrier_none.png"),
        ("carrier", "delta", OUT_RENDERS / "hexapod_carrier_delta.png"),
        ("carrier", "dof6", OUT_RENDERS / "hexapod_carrier_dof6.png"),
        ("carrier", "stewart", OUT_RENDERS / "hexapod_carrier_stewart.png"),
        ("tank", "none", OUT_RENDERS / "hexapod_tank_none.png"),
        ("tank", "delta", OUT_RENDERS / "hexapod_tank_delta.png"),
        ("tank", "dof6", OUT_RENDERS / "hexapod_tank_dof6.png"),
        ("tank", "stewart", OUT_RENDERS / "hexapod_tank_stewart.png"),
    ]

    # Allow optional CLI filter after "--", e.g. -- carrier_delta tank_stewart
    cli_filter = []
    if "--" in sys.argv:
        cli_filter = sys.argv[sys.argv.index("--") + 1 :]

    for variant, payload, out_path in jobs:
        tag = f"{variant}_{payload}"
        if cli_filter and tag not in cli_filter:
            continue
        render_config(variant, payload, out_path, samples=72)

    # Copy hero images to assembly guide folder
    hero_map = [
        (OUT_RENDERS / "hexapod_carrier_delta.png", OUT_GUIDE_IMG / "hexapod_carrier_delta_hero.png"),
        (OUT_RENDERS / "hexapod_tank_stewart.png", OUT_GUIDE_IMG / "hexapod_tank_stewart_hero.png"),
    ]
    for src, dst in hero_map:
        if src.exists():
            shutil.copy2(src, dst)
            print(f"[HERO] Copied {src.name} -> {dst}")


if __name__ == "__main__":
    main()
