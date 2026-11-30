#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Modular Conveyor — Heavy-Duty 3:1 & MG996R Diverter
Photorealistic RTX 4060 Cycles Studio Renderer (1280x800, OPTIX + OIDN, 72 spp)
==============================================================================
Renders 3 studio images to web/public/renders/:
  1. conveyor_hd_base.png     — Heavy-Duty 3:1 Geared Conveyor (CONV_HD_01..05 + CONV_15)
  2. conveyor_hd_diverter.png — Heavy-Duty 3:1 + Active MG996R Diverter (CONV_OPT_05a/b/c)
  3. conveyor_diverter.png    — Standard Rev L + Active MG996R Diverter (CONV_03 + CONV_15 + CONV_OPT_05a/b/c)

Also copies conveyor_hd_diverter.png -> 05_assembly_guide/images/conveyor_hd_hero.png.

Run with:
  blender -b --python render_conveyor_hd_cycles.py
==============================================================================
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

# ==============================================================================
# PATHS
# ==============================================================================
SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
REPO_ROOT = PKG_DIR.parent.parent

STL_DIR = REPO_ROOT / "web" / "public" / "models" / "conveyor"
OUT_RENDERS = REPO_ROOT / "web" / "public" / "renders"
OUT_GUIDE_IMG = PKG_DIR / "05_assembly_guide" / "images"

OUT_RENDERS.mkdir(parents=True, exist_ok=True)
OUT_GUIDE_IMG.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# KINEMATIC CONSTANTS (EXACT SSOT FROM conveyor_params.yaml, IN MM)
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
BELT_TOP_Z = 114.20


# ==============================================================================
# CYCLES RTX 4060 GPU SETUP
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

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.18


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
        "orange": make_mat("PETG_Orange", "#ea580c", metallic=0.02, roughness=0.28, coat=0.14),
        "chain_silver": make_mat("PETG_Chain_Silver", "#8b97a8", metallic=0.12, roughness=0.34, coat=0.10),
        "chain_hd": make_mat("PETG_Chain_HD_Slate", "#78879a", metallic=0.15, roughness=0.32, coat=0.12),
        "slide_bed": make_mat("PETG_Slide_Bed", "#2c3849", metallic=0.08, roughness=0.28, coat=0.12),
        "servo_black": make_mat("Servo_Black", "#10141b", metallic=0.05, roughness=0.44),
        "servo_label": make_mat("Servo_Label_Blue", "#1d4ed8", metallic=0.0, roughness=0.35),
        "motor_black": make_mat("NEMA_Black", "#12161d", metallic=0.25, roughness=0.44),
        "alu": make_mat("Alu_2020", "#ccd6e2", metallic=0.90, roughness=0.22),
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
        "floor": make_mat("Studio_Floor", "#192230", metallic=0.04, roughness=0.48, coat=0.03),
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
) -> bpy.types.Object:
    mesh = load_stl_mesh(filename)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (loc_mm[0] * S, loc_mm[1] * S, loc_mm[2] * S)
    obj.rotation_euler = (rot_deg[0] * DEG, rot_deg[1] * DEG, rot_deg[2] * DEG)
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.material_slots[0].link = "OBJECT"
        obj.material_slots[0].material = mat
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


# ==============================================================================
# COTS HARDWARE BUILDERS (V-SLOT 2020, NEMA 17, 608ZZ, MG996R, SENSORS)
# ==============================================================================
def build_vslot_2020(name: str, x_center: float, y_center: float, z_center: float, length: float, mats: dict) -> None:
    add_box_mm(f"{name}_Core", (length, 20.0, 20.0), (x_center, y_center, z_center), mats["alu"])
    # Crisp dark T-slot grooves on all 4 faces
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
    body_dir_y: +1.0 means motor body extends in +Y, shaft protrudes in -Y.
                -1.0 means motor body extends in -Y, shaft protrudes in +Y.
    """
    fx, fy, fz = flange_center_mm
    # Front & rear aluminum endcaps + matte black laminated core
    endcap = 7.0
    core_len = body_len - 2.0 * endcap
    add_box_mm(f"{name}_FrontCap", (42.2, endcap, 42.2), (fx, fy + body_dir_y * (0.5 * endcap), fz), mats["alu"])
    add_box_mm(f"{name}_Core", (41.8, core_len, 41.8), (fx, fy + body_dir_y * (endcap + 0.5 * core_len), fz), mats["motor_black"])
    add_box_mm(f"{name}_RearCap", (42.2, endcap, 42.2), (fx, fy + body_dir_y * (body_len - 0.5 * endcap), fz), mats["alu"])
    # Ø22 mm pilot boss
    add_cyl_mm(f"{name}_Pilot", 11.0, 2.2, (fx, fy - body_dir_y * 1.1, fz), mats["alu"], rot_deg=(90.0, 0.0, 0.0))
    # Ø5 mm steel D-shaft
    add_cyl_mm(f"{name}_Shaft", 2.5, shaft_len, (fx, fy - body_dir_y * (0.5 * shaft_len), fz), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))


def build_mg996r_servo(name: str, shelf_center_mm: tuple[float, float, float], mats: dict) -> None:
    """
    Vertical MG996R metal-gear servo seated in CONV_OPT_05a shelf.
    shelf_center_mm: center of 40.6 x 20.4 mm pocket at top of shelf (Z = 90.0 mm).
    Output spline is at x - 10.0 mm (when CONV_OPT_05a is rotated 180° around Z).
    """
    sx, sy, sz = shelf_center_mm
    # Main servo body (40.4 x 20.0 x 38.0 mm): extends down below shelf and 10 mm above
    add_box_mm(f"{name}_Body", (40.2, 20.0, 38.0), (sx, sy, sz - 10.0), mats["servo_black"])
    # Mounting flange ears (54.0 x 20.0 x 2.6 mm) resting on top of shelf
    add_box_mm(f"{name}_Flange", (54.0, 20.0, 2.6), (sx, sy, sz + 1.3), mats["servo_black"])
    # Blue MG996R side label accent
    add_box_mm(f"{name}_Label", (26.0, 20.3, 12.0), (sx, sy, sz - 10.0), mats["servo_label"])
    # Top brass output spline + coupler extending up into the 608ZZ bearing & diverter arm
    add_cyl_mm(f"{name}_SplineBoss", 6.0, 4.0, (sx - 10.0, sy, sz + 10.5), mats["servo_black"])
    add_cyl_mm(f"{name}_BrassSpline", 3.0, 12.0, (sx - 10.0, sy, sz + 15.0), mats["brass"])
    # 4x M3 flange screws
    for dx in (-24.5, 24.5):
        for dy in (-5.0, 5.0):
            add_cyl_mm(f"{name}_Screw_{dx}_{dy}", 2.2, 3.0, (sx + dx, sy + dy, sz + 3.6), mats["chrome"])


def build_sensors(mats: dict) -> None:
    # M12 Inductive sensor (LJ12A3) on CONV_07 at X = 135.0, Y = 0.0
    add_cyl_mm("Sensor_M12_Body", 6.0, 46.0, (135.0, 0.0, 162.0), mats["chrome"])
    add_cyl_mm("Sensor_M12_Nut1", 8.5, 4.0, (135.0, 0.0, 148.0), mats["brass"], verts=6)
    add_cyl_mm("Sensor_M12_Nut2", 8.5, 4.0, (135.0, 0.0, 158.0), mats["brass"], verts=6)
    add_cyl_mm("Sensor_M12_Tip", 5.8, 3.0, (135.0, 0.0, 138.0), mats["sensor_tip"])
    # TCS34725 Color sensor PCB on CONV_07 at X = 110.0, Y = 0.0
    add_box_mm("Sensor_TCS_PCB", (20.4, 20.4, 1.8), (110.0, 0.0, 144.5), mats["pcb_blue"])
    add_box_mm("Sensor_TCS_LED", (2.2, 2.2, 1.2), (114.0, 0.0, 143.2), mats["led_green"])
    # FC-03 Optical slot encoder on CONV_02 at X = 209.2, Y = 52.5, Z = 82.0
    add_box_mm("Sensor_FC03_PCB", (26.0, 14.0, 1.6), (209.2, 52.5, 76.0), mats["pcb_blue"])
    add_box_mm("Sensor_FC03_Fork", (6.0, 10.0, 10.0), (221.0, 52.5, 82.0), mats["servo_black"])


# ==============================================================================
# EXACT SHARED-HINGE 44-LINK CLOSED CHAIN SOLVER
# ==============================================================================
def solve_closed_chain_pins(n_links: int = N_LINKS, c_nom: float = CENTER_DIST) -> list[tuple[float, float]]:
    m_span = (n_links - Z_TEETH) // 2
    r_poly = PITCH_MM / (2.0 * math.sin(math.pi / Z_TEETH))

    pins: list[tuple[float, float]] = []
    # Drive sprocket wrap (7 pins: -90° down to -270° = +90°)
    for k in range(7):
        ang = math.radians(-90.0 - 30.0 * k)
        pins.append((r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    # Top straight span (m_span - 1 intermediate pins)
    p_top_start = pins[-1]
    p_top_end = (c_nom, DECK_Z + r_poly)
    for j in range(1, m_span):
        t = j / m_span
        pins.append((p_top_start[0] + t * (p_top_end[0] - p_top_start[0]), p_top_start[1]))

    # Idler sprocket wrap (7 pins: +90° down to -90°)
    for k in range(7):
        ang = math.radians(90.0 - 30.0 * k)
        pins.append((c_nom + r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    # Bottom return straight span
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
        # Stainless hinge pin every link
        add_cyl_mm(f"ChainPin_{i:02d}", pin_r, 47.0, (x0, 0.0, z0), mats["chrome"], rot_deg=(90.0, 0.0, 0.0), verts=14)


# ==============================================================================
# STUDIO LIGHTING & CAMERA SETUP
# ==============================================================================
def setup_studio(mats: dict[str, bpy.types.Material], cam_loc: tuple, cam_target: tuple, lens_mm: float = 48.0) -> None:
    scene = bpy.context.scene

    # World: clean #0b1120 dark studio background
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = _hex_to_linear("#0b1120")
    bg.inputs["Strength"].default_value = 0.28

    # Smooth studio floor at exact Z = 0.0
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=3.5, depth=0.01, location=(0.12, 0.0, -0.005))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor.data.materials.append(mats["floor"])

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

    # 3-point soft studio lighting tailored for 300mm tabletop conveyor
    # Key light: front-left-high to illuminate 3:1 gears, V-Slot, chain & diverter
    add_area_light("KeyLight", (-0.55, -0.85, 0.88), (0.11, 0.0, 0.08), energy=44.0, size=0.85, color=(1.0, 0.98, 0.95))
    # Fill light: front-right-mid subtle cool fill
    add_area_light("FillLight", (0.95, -0.75, 0.55), (0.11, 0.0, 0.08), energy=24.0, size=1.05, color=(0.86, 0.93, 1.0))
    # Rim light: rear-top crisp highlight for aluminum 2020, chrome steel puck & gear teeth
    add_area_light("RimLight", (0.05, 0.95, 0.88), (0.11, 0.0, 0.10), energy=52.0, size=0.90, color=(0.92, 0.97, 1.0))

    # Camera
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
# CONVEYOR ASSEMBLY BUILDER
# ==============================================================================
def build_conveyor_scene(heavy_duty: bool, with_diverter: bool) -> None:
    reset_scene()
    configure_cycles_gpu(samples=72)
    mats = create_materials()

    # 1. Core 2020 V-Slot Frame (2x 188 mm rails at X in [26, 214], Y = +-36, Z = 56)
    build_vslot_2020("VSlot_L", 120.0, -VSLOT_Y, VSLOT_Z, 188.0, mats)
    build_vslot_2020("VSlot_R", 120.0, +VSLOT_Y, VSLOT_Z, 188.0, mats)

    # 2. Support Legs (CONV_11 at X = 35 & 205, Z = 0.0 -> feet flush on Z = 0!)
    place_stl("CONV_11_Support_Leg_x2.stl", "Leg_Front", mats["charcoal"], loc_mm=(35.0, 0.0, 0.0))
    place_stl("CONV_11_Support_Leg_x2.stl", "Leg_Rear", mats["charcoal"], loc_mm=(205.0, 0.0, 0.0))

    # 3. Rev L Rigid Cross-Braces (CONV_15 x2 bolted flush under V-Slot at Z = 46.0 mm!)
    place_stl("CONV_15_Cross_Brace_x2.stl", "CrossBrace_Front", mats["orange"], loc_mm=(72.0, 0.0, 46.0), rot_deg=(180.0, 0.0, 0.0))
    place_stl("CONV_15_Cross_Brace_x2.stl", "CrossBrace_Rear", mats["orange"], loc_mm=(168.0, 0.0, 46.0), rot_deg=(180.0, 0.0, 0.0))

    # 4. Electronics Box & Lid (CONV_09 at Z = 0.0, CONV_13 at Z = 32.75)
    place_stl("CONV_09_Electronics_Box_ESP32.stl", "EBox", mats["charcoal"], loc_mm=(GANTRY_X, 0.0, 0.0))
    place_stl("CONV_13_Electronics_Box_Lid.stl", "EBox_Lid", mats["slide_bed"], loc_mm=(GANTRY_X, 0.0, 32.75))

    # 5. Side Frame Rails (CONV_01 & CONV_02) + Tensioner Sliders (CONV_14 x2)
    place_stl("CONV_01_Frame_Side_L.stl", "Rail_L", mats["charcoal"], loc_mm=(0.0, -RAIL_Y, DECK_Z))
    place_stl("CONV_02_Frame_Side_R.stl", "Rail_R", mats["charcoal"], loc_mm=(0.0, +RAIL_Y, DECK_Z))
    place_stl("CONV_14_Tensioner_Slider_x2.stl", "Slider_L", mats["orange"], loc_mm=(CENTER_DIST, -RAIL_Y, DECK_Z), rot_deg=(180.0, 0.0, 0.0))
    place_stl("CONV_14_Tensioner_Slider_x2.stl", "Slider_R", mats["orange"], loc_mm=(CENTER_DIST, +RAIL_Y, DECK_Z))

    # 6. Sprockets (CONV_04 Drive & CONV_05 Idler), Encoder Wheel (CONV_08), End Chute (CONV_10)
    place_stl("CONV_04_Drive_Sprocket_12T.stl", "Sprocket_Drive", mats["navy"], loc_mm=(0.0, 0.0, DECK_Z))
    place_stl("CONV_05_Idler_Sprocket_12T.stl", "Sprocket_Idler", mats["navy"], loc_mm=(CENTER_DIST, 0.0, DECK_Z))
    place_stl("CONV_08_Encoder_Wheel_20Slot.stl", "Encoder_Wheel", mats["orange"], loc_mm=(CENTER_DIST, 52.5, DECK_Z))
    place_stl("CONV_10_Sorting_Chute_End.stl", "End_Chute", mats["navy"], loc_mm=(CENTER_DIST + 36.5, 0.0, DECK_Z + 12.0))

    # 7. Sensor Gantry (CONV_07) + COTS Sensors
    place_stl("CONV_07_Sensor_Gantry.stl", "Sensor_Gantry", mats["navy"], loc_mm=(GANTRY_X, 0.0, DECK_Z + 7.5))
    build_sensors(mats)

    # 8. 4x Standard 608ZZ Bearings + Idler Shaft
    build_608zz_bearing("Bearing_Drv_L", (0.0, -RAIL_Y, DECK_Z), mats)
    build_608zz_bearing("Bearing_Drv_R", (0.0, +RAIL_Y, DECK_Z), mats)
    build_608zz_bearing("Bearing_Idl_L", (CENTER_DIST, -RAIL_Y, DECK_Z), mats)
    build_608zz_bearing("Bearing_Idl_R", (CENTER_DIST, +RAIL_Y, DECK_Z), mats)
    add_cyl_mm("Shaft_Idler", 4.0, 96.0, (CENTER_DIST, 6.0, DECK_Z), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))
    # DIN 705 shaft collars
    add_cyl_mm("Collar_Idler_L", 8.0, 8.0, (CENTER_DIST, -38.0, DECK_Z), mats["bolt_dark"], rot_deg=(90.0, 0.0, 0.0))
    add_cyl_mm("Collar_Drive_R", 8.0, 8.0, (0.0, +38.0, DECK_Z), mats["bolt_dark"], rot_deg=(90.0, 0.0, 0.0))

    # 9. Drive System: Heavy-Duty 3:1 Geared Drive vs Standard Direct NEMA 17 Drive
    if heavy_duty:
        # CONV_HD_01 Geared Motor Housing bolted to CONV_01 outer face at Y = -32.5 mm
        place_stl("CONV_HD_01_Geared_Motor_Housing.stl", "HD_Motor_Housing", mats["charcoal"], loc_mm=(0.0, -32.5, DECK_Z))
        # Outboard 608ZZ bearing in CONV_HD_01 pocket (Y in [-47.7, -40.5])
        build_608zz_bearing("Bearing_HD_Outboard", (0.0, -44.1, DECK_Z), mats)
        # Extended Ø8 mm chrome steel drive shaft from Y = -72.0 to +48.5 (length 120.5 mm, center Y = -11.75)
        add_cyl_mm("Shaft_Drive_HD", 4.0, 120.5, (0.0, -11.75, DECK_Z), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))
        # NEMA 17 mounted on +Y face of gearbox plate (Y = -40.5), body extends in +Y to -0.5, shaft in -Y to -69.5!
        build_nema17_motor("NEMA17_HD", (-54.0, -40.5, DECK_Z), body_dir_y=+1.0, mats=mats, body_len=40.0, shaft_len=29.0)
        # 18T Orange Pinion at X = -54.0, Y = -50.0, Z = 82.0 (teeth Y in [-62, -50], hub Y in [-70, -62])
        place_stl("CONV_HD_02_Pinion_18T.stl", "HD_Pinion_18T", mats["orange"], loc_mm=(-54.0, -50.0, DECK_Z), rot_deg=(90.0, 0.0, 0.0))
        # 54T Navy Bull Gear at X = 0.0, Y = -50.0, Z = 82.0, phase-rotated +3.333° (half tooth pitch) for exact involute mesh!
        place_stl("CONV_HD_03_Bull_Gear_54T.stl", "HD_BullGear_54T", mats["navy"], loc_mm=(0.0, -50.0, DECK_Z), rot_deg=(90.0, 3.333, 0.0))
        # Full-Width Central Slide Bed (CONV_HD_05, upside-down at Z = 107.15 mm -> 4x legs sit flush on V-Slot Z = 66.0!)
        place_stl("CONV_HD_05_Full_Slide_Bed.stl", "HD_Full_Slide_Bed", mats["slide_bed"], loc_mm=(GANTRY_X, 0.0, 107.15), rot_deg=(180.0, 0.0, 0.0))
        # 2x M4 bolts on CONV_HD_01 mounting ears + 4x M3 NEMA screws (visual polish)
        for ex in (-25.0, 25.0):
            add_cyl_mm(f"Bolt_HD_Ear_{ex}", 3.4, 3.0, (ex, -47.2, DECK_Z), mats["bolt_dark"], rot_deg=(90.0, 0.0, 0.0))
    else:
        # Standard Rev L Direct NEMA 17 Drive (CONV_03)
        place_stl("CONV_03_Motor_Mount.stl", "Motor_Mount_Std", mats["orange"], loc_mm=(0.0, -53.0, DECK_Z))
        add_cyl_mm("Shaft_Drive_Std", 4.0, 95.0, (0.0, 1.0, DECK_Z), mats["chrome"], rot_deg=(90.0, 0.0, 0.0))
        # Flexible 5x8 mm aluminum shaft coupler inside CONV_03
        add_cyl_mm("Coupler_5x8", 9.5, 25.0, (0.0, -55.0, DECK_Z), mats["alu"], rot_deg=(90.0, 0.0, 0.0))
        # NEMA 17 bolted to -Y face of CONV_03 (Y = -73.5), body extends in -Y
        build_nema17_motor("NEMA17_Std", (0.0, -73.5, DECK_Z), body_dir_y=-1.0, mats=mats, body_len=40.0, shaft_len=20.0)

    # 10. 44-Link Closed Chain Loop (CONV_HD_04 for HD, CONV_06 for Standard)
    build_chain_loop(heavy_duty=heavy_duty, mats=mats)

    # 11. Optional MG996R Active Sorting Diverter (CONV_OPT_05a/b/c) & Pucks
    if with_diverter:
        x_div = 168.5
        # Diverter Base clamped flush onto -Y 2020 V-Slot (Y = -46.0, Z_holes = 56.0 -> loc = (168.5, -74.0, 58.0), rotZ = 180°)
        place_stl(
            "CONV_OPT_05a_Diverter_Base_MG996R.stl",
            "Diverter_Base",
            mats["charcoal"],
            loc_mm=(x_div, -74.0, 58.0),
            rot_deg=(0.0, 0.0, 180.0),
        )
        # 2x M4 V-Slot clamping bolts on Diverter Base
        for mx in (-18.0, 18.0):
            add_cyl_mm(f"Bolt_Div_{mx}", 3.2, 4.0, (x_div + mx, -53.0, VSLOT_Z), mats["bolt_dark"], rot_deg=(90.0, 0.0, 0.0))

        # MG996R Servo mounted in shelf (world center (168.5, -63.0, 90.0))
        build_mg996r_servo("MG996R_Diverter", (x_div, -63.0, 90.0), mats)

        # Top 608ZZ bearing in CONV_OPT_05a bridge at (X = 158.5, Y = -63.0, Z = 110.4)
        build_608zz_bearing("Bearing_Diverter_Top", (x_div - 10.0, -63.0, 110.4), mats, axis="Z")

        # Diverter Arm (CONV_OPT_05b) flipped 180° around X so Ø8 journal drops into 608ZZ and 18mm paddle sits at Z = 115..133 mm!
        # Rotated +54° around Z so paddle actively sweeps downstream across the belt toward the +Y Side Exit Chute!
        place_stl(
            "CONV_OPT_05b_Diverter_Arm.stl",
            "Diverter_Arm",
            mats["orange"],
            loc_mm=(x_div - 10.0, -63.0, 133.0),
            rot_deg=(180.0, 0.0, 54.0),
        )

        # Side Exit Chute (CONV_OPT_05c) on +Y side directly opposite diverter sweep (X = 192.0, Y = +35.5, Z = 102.0)
        place_stl(
            "CONV_OPT_05c_Side_Exit_Chute.stl",
            "Side_Exit_Chute",
            mats["navy"],
            loc_mm=(192.0, 35.5, 102.0),
            rot_deg=(0.0, 0.0, 0.0),
        )

        # Pucks: gleaming steel puck actively being swept onto +Y Side Exit Chute + Blue & Red pucks upstream!
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Steel_Diverted", mats["steel_puck"], loc_mm=(198.0, 22.0, BELT_TOP_Z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Blue", mats["puck_blue"], loc_mm=(55.0, 0.0, BELT_TOP_Z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Red", mats["puck_red"], loc_mm=(115.0, 0.0, BELT_TOP_Z))
    else:
        # 3 colorful sorting pucks riding cleanly along the heavy-duty belt
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Blue", mats["puck_blue"], loc_mm=(50.0, 0.0, BELT_TOP_Z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Green", mats["puck_green"], loc_mm=(120.0, 0.0, BELT_TOP_Z))
        place_stl("CONV_12_Workpiece_Puck_35mm.stl", "Puck_Red", mats["puck_red"], loc_mm=(192.0, 0.0, BELT_TOP_Z))

    # 12. Studio Lighting & Framing Camera
    # Front-left (-X, -Y, +Z) 3/4 hero angle showcasing 3:1 gearbox on front-left AND diverter + side chute on right!
    if with_diverter:
        cam_loc = (-0.190, -0.455, 0.365)
        cam_target = (0.112, 0.015, 0.075)
        lens_mm = 46.0
    else:
        cam_loc = (-0.250, -0.410, 0.295)
        cam_target = (0.095, -0.005, 0.078)
        lens_mm = 48.0

    setup_studio(mats, cam_loc=cam_loc, cam_target=cam_target, lens_mm=lens_mm)


def render_to_file(out_path: Path) -> None:
    scene = bpy.context.scene
    scene.render.filepath = str(out_path)
    print(f"[RENDER] Rendering -> {out_path.name} ...")
    bpy.ops.render.render(write_still=True)
    print(f"[RENDER] Done: {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    jobs = [
        ("conveyor_hd_base.png", True, False),
        ("conveyor_hd_diverter.png", True, True),
        ("conveyor_diverter.png", False, True),
    ]
    for filename, heavy_duty, with_diverter in jobs:
        build_conveyor_scene(heavy_duty=heavy_duty, with_diverter=with_diverter)
        render_to_file(OUT_RENDERS / filename)

    # Copy hero render to assembly guide images
    src_hero = OUT_RENDERS / "conveyor_hd_diverter.png"
    dst_hero = OUT_GUIDE_IMG / "conveyor_hd_hero.png"
    shutil.copy2(src_hero, dst_hero)
    print(f"[COPY] {src_hero.name} -> {dst_hero}")


if __name__ == "__main__":
    main()
