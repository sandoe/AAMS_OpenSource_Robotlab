#!/usr/bin/env python3
"""
==============================================================================
Shared Photorealistic COTS Hardware & Cycles Ray-Tracing Library
For AAMS Open-Source Robot Packages 1, 2, 3, and 4
==============================================================================
Provides:
  1. Blender Cycles GPU (RTX 3080 OPTIX/CUDA) + OpenImageDenoise + Studio HDRI
     Reflection Dome setup (eliminates dark/flat metals while keeping a crisp
     studio background).
  2. Physically-Based Rendering (PBR) Materials with ShaderNodeBevel (micro-
     chamfers on CAD edges/screws) and 0.20 mm FDM Layer-Line Bump on printed
     parts.
  3. Multi-material face assignment on imported COTS STL meshes (MG996R/DS3218,
     SG90, NEMA17, ESP32, PCA9685, L298N, LM2596S, PHS3 Ball Joints, Bearings,
     KFL08, E-Stop, PSU).
  4. Exact datum-to-datum rigid transformation placement:
       p_world = R * S * (p_stl - o_datum) + q_target
==============================================================================
"""

import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

ROOT_OPGAVER = os.path.dirname(os.path.abspath(__file__))
COTS_DIR = os.path.join(ROOT_OPGAVER, "common_cots_hardware_stls")


def setup_photoreal_cycles(scene, samples=36, res_x=1920, res_y=1080, fps=24):
    """
    Configures Blender Cycles with NVIDIA RTX 3080 GPU acceleration (OPTIX/CUDA),
    OpenImageDenoise, AgX color management, and a dual-path Studio Softbox HDRI
    World shader (bright softbox reflections for metals + clean studio backdrop
    for camera rays).
    """
    _COTS_MESH_CACHE.clear()
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = fps

    # Configure GPU compute (OPTIX or CUDA on RTX 3080)
    prefs = bpy.context.preferences
    cprefs = prefs.addons['cycles'].preferences
    gpu_enabled = False
    for dev_type in ('OPTIX', 'CUDA'):
        try:
            cprefs.compute_device_type = dev_type
            cprefs.get_devices()
            for dev in cprefs.devices:
                dev.use = True
                if dev.type in ('OPTIX', 'CUDA'):
                    gpu_enabled = True
            if gpu_enabled:
                break
        except Exception:
            pass

    scene.cycles.device = 'GPU' if gpu_enabled else 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, 'denoiser'):
        for dn in ('OPENIMAGEDENOISE', 'OPTIX'):
            try:
                scene.cycles.denoiser = dn
                break
            except Exception:
                pass

    # Color management: AgX Base / Medium High Contrast
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = 0.15

    # Procedural Studio Softbox HDRI Dome World Shader
    world = bpy.data.worlds.new("AAMS_Studio_HDRI_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    n_out = nt.nodes.new("ShaderNodeOutputWorld")
    n_mix_cam = nt.nodes.new("ShaderNodeMixShader")
    n_lp = nt.nodes.new("ShaderNodeLightPath")
    n_bg_cam = nt.nodes.new("ShaderNodeBackground")
    n_bg_refl = nt.nodes.new("ShaderNodeBackground")

    # Camera sees a rich dark-slate studio background
    n_bg_cam.inputs['Color'].default_value = (0.075, 0.088, 0.110, 1.0)
    n_bg_cam.inputs['Strength'].default_value = 1.0

    # Glossy/Diffuse rays see a multi-softbox studio dome (so chrome/alu/steel shine!)
    n_tc = nt.nodes.new("ShaderNodeTexCoord")
    n_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_ramp = nt.nodes.new("ShaderNodeValToRGB")
    n_ramp.color_ramp.elements[0].position = 0.0
    n_ramp.color_ramp.elements[0].color = (0.18, 0.20, 0.24, 1.0)
    e_mid = n_ramp.color_ramp.elements.new(0.48)
    e_mid.color = (0.65, 0.70, 0.78, 1.0)
    n_ramp.color_ramp.elements[1].position = 0.85
    n_ramp.color_ramp.elements[1].color = (1.00, 0.98, 0.94, 1.0)

    n_bg_refl.inputs['Strength'].default_value = 1.65

    nt.links.new(n_tc.outputs['Generated'], n_sep.inputs['Vector'])
    nt.links.new(n_sep.outputs['Z'], n_ramp.inputs['Fac'])
    nt.links.new(n_ramp.outputs['Color'], n_bg_refl.inputs['Color'])

    nt.links.new(n_lp.outputs['Is Camera Ray'], n_mix_cam.inputs['Fac'])
    nt.links.new(n_bg_refl.outputs['Background'], n_mix_cam.inputs[1])
    nt.links.new(n_bg_cam.outputs['Background'], n_mix_cam.inputs[2])
    nt.links.new(n_mix_cam.outputs['Shader'], n_out.inputs['Surface'])


def setup_studio_three_point_lights(scene, center=(0.0, 0.0, 100.0), scale_dist=1.0):
    """
    Adds physically sized Area Softbox lights for crisp studio specular highlights
    and soft contact shadows on the worktable.
    """
    cx, cy, cz = center
    s = scale_dist

    # 1. Key Light (Warm Overhead Front-Left Softbox)
    bpy.ops.object.light_add(type='AREA', location=(cx - 260*s, cy - 310*s, cz + 380*s))
    key = bpy.context.active_object
    key.name = "Studio_Key_Softbox"
    key.data.energy = 85000.0 * (s * s)
    key.data.size = 240.0 * s
    key.data.color = (1.0, 0.97, 0.93)

    # 2. Fill Light (Cool Front-Right Softbox)
    bpy.ops.object.light_add(type='AREA', location=(cx + 320*s, cy - 240*s, cz + 240*s))
    fill = bpy.context.active_object
    fill.name = "Studio_Fill_Softbox"
    fill.data.energy = 42000.0 * (s * s)
    fill.data.size = 280.0 * s
    fill.data.color = (0.88, 0.94, 1.0)

    # 3. Rim / Back Light (Crisp Edge Separation)
    bpy.ops.object.light_add(type='AREA', location=(cx + 60*s, cy + 340*s, cz + 320*s))
    rim = bpy.context.active_object
    rim.name = "Studio_Rim_Softbox"
    rim.data.energy = 65000.0 * (s * s)
    rim.data.size = 220.0 * s
    rim.data.color = (0.95, 0.98, 1.0)

    # Point all 3 area lights toward the scene center
    target_vec = Vector((cx, cy, cz))
    for lt in (key, fill, rim):
        direction = target_vec - lt.location
        lt.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def make_pbr_material(name, base_color, metallic=0.0, roughness=0.32,
                      bevel_radius=0.22, fdm_layer_lines=False, clearcoat=0.0):
    """
    Creates a photorealistic Cycles Principled BSDF material with optional
    0.20 mm FDM layer-line bump map for 3D-printed PLA/PETG parts.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = base_color
    bsdf.inputs['Roughness'].default_value = roughness
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = metallic
    if clearcoat > 0.0:
        for cc_name in ('Coat Weight', 'Clearcoat'):
            if cc_name in bsdf.inputs:
                bsdf.inputs[cc_name].default_value = clearcoat
                break

    if fdm_layer_lines:
        # 0.20 mm FDM layer lines: sin(2*pi*z / 0.22) -> Bump -> Normal
        n_tc = nt.nodes.new("ShaderNodeTexCoord")
        n_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        n_mul = nt.nodes.new("ShaderNodeMath")
        n_mul.operation = 'MULTIPLY'
        n_mul.inputs[1].default_value = (2.0 * math.pi) / 0.22
        n_sin = nt.nodes.new("ShaderNodeMath")
        n_sin.operation = 'SINE'
        n_bump = nt.nodes.new("ShaderNodeBump")
        n_bump.inputs['Strength'].default_value = 0.14
        n_bump.inputs['Distance'].default_value = 0.03

        nt.links.new(n_tc.outputs['Object'], n_sep.inputs['Vector'])
        nt.links.new(n_sep.outputs['Z'], n_mul.inputs[0])
        nt.links.new(n_mul.outputs['Value'], n_sin.inputs[0])
        nt.links.new(n_sin.outputs['Value'], n_bump.inputs['Height'])
        nt.links.new(n_bump.outputs['Normal'], bsdf.inputs['Normal'])

    return mat


def build_pbr_palette():
    """
    Returns a dictionary of photorealistic Cycles materials for both 3D-printed
    PETG/PLA parts and non-printable COTS hardware.
    """
    return {
        # 3D-Printed PETG / Tough PLA materials (with 0.20 mm FDM layer lines + bevel)
        "pla_navy":     make_pbr_material("PLA_AAMS_Navy",      (0.025, 0.085, 0.19, 1.0), metallic=0.06, roughness=0.28, bevel_radius=0.25, fdm_layer_lines=True),
        "pla_slate":    make_pbr_material("PLA_AAMS_Slate",     (0.11, 0.135, 0.17, 1.0), metallic=0.08, roughness=0.30, bevel_radius=0.25, fdm_layer_lines=True),
        "pla_orange":   make_pbr_material("PLA_Safety_Orange",  (0.88, 0.22, 0.02, 1.0), metallic=0.03, roughness=0.25, bevel_radius=0.25, fdm_layer_lines=True),
        "pla_gold":     make_pbr_material("PLA_Signal_Gold",    (0.76, 0.42, 0.03, 1.0), metallic=0.14, roughness=0.24, bevel_radius=0.22, fdm_layer_lines=True),
        "pla_dark":     make_pbr_material("PLA_Charcoal_Grey",  (0.045, 0.055, 0.07, 1.0), metallic=0.06, roughness=0.32, bevel_radius=0.25, fdm_layer_lines=True),
        "pla_teal":     make_pbr_material("PLA_Teal_Accent",    (0.025, 0.32, 0.30, 1.0), metallic=0.05, roughness=0.26, bevel_radius=0.25, fdm_layer_lines=True),
        "pla_red":      make_pbr_material("PLA_Signal_Red",     (0.86, 0.14, 0.14, 1.0), metallic=0.02, roughness=0.24, bevel_radius=0.22, fdm_layer_lines=True),
        "pla_green":    make_pbr_material("PLA_Signal_Green",   (0.14, 0.72, 0.28, 1.0), metallic=0.02, roughness=0.24, bevel_radius=0.22, fdm_layer_lines=True),
        "pla_blue":     make_pbr_material("PLA_Signal_Blue",    (0.14, 0.48, 0.90, 1.0), metallic=0.02, roughness=0.24, bevel_radius=0.22, fdm_layer_lines=True),
        "pla_white":    make_pbr_material("PLA_Natural_White",  (0.88, 0.89, 0.90, 1.0), metallic=0.00, roughness=0.28, bevel_radius=0.20, fdm_layer_lines=True),

        # COTS Metals, Alloys, Plastics, Carbon Fiber & PCBs
        "alu_anodized": make_pbr_material("COTS_Anodized_Alu",  (0.77, 0.80, 0.84, 1.0), metallic=0.98, roughness=0.24, bevel_radius=0.18),
        "alu_red":      make_pbr_material("COTS_Anodized_Red",  (0.76, 0.12, 0.14, 1.0), metallic=0.94, roughness=0.26, bevel_radius=0.18),
        "steel_black":  make_pbr_material("COTS_Black_Oxide",   (0.14, 0.15, 0.17, 1.0), metallic=0.92, roughness=0.30, bevel_radius=0.14),
        "steel_chrome": make_pbr_material("COTS_Chrome_Steel",  (0.86, 0.88, 0.92, 1.0), metallic=1.00, roughness=0.14, bevel_radius=0.14),
        "brass":        make_pbr_material("COTS_Polished_Brass",(0.86, 0.67, 0.24, 1.0), metallic=1.00, roughness=0.18, bevel_radius=0.14),
        "nylon_black":  make_pbr_material("COTS_Nylon_Black",   (0.08, 0.09, 0.11, 1.0), metallic=0.02, roughness=0.36, bevel_radius=0.18),
        "sg90_blue":    make_pbr_material("COTS_SG90_Blue",     (0.08, 0.38, 0.86, 1.0), metallic=0.00, roughness=0.20, bevel_radius=0.18, clearcoat=0.6),
        "carbon_fiber": make_pbr_material("COTS_Carbon_Tube",   (0.09, 0.10, 0.12, 1.0), metallic=0.38, roughness=0.22, bevel_radius=0.15, clearcoat=0.5),
        "pcb_blue":     make_pbr_material("COTS_PCB_Blue",      (0.05, 0.28, 0.58, 1.0), metallic=0.08, roughness=0.24, bevel_radius=0.12, clearcoat=0.7),
        "pcb_green":    make_pbr_material("COTS_PCB_Green",     (0.05, 0.38, 0.18, 1.0), metallic=0.08, roughness=0.24, bevel_radius=0.12, clearcoat=0.7),
        "pcb_dark":     make_pbr_material("COTS_PCB_Dark",      (0.08, 0.10, 0.13, 1.0), metallic=0.08, roughness=0.24, bevel_radius=0.12, clearcoat=0.7),
        "acrylic_tint": make_pbr_material("COTS_Acrylic_Smoke", (0.20, 0.24, 0.28, 1.0), metallic=0.00, roughness=0.12, bevel_radius=0.15, clearcoat=0.9),
        "table_mat":    make_pbr_material("Studio_Worktable",   (0.14, 0.16, 0.19, 1.0), metallic=0.15, roughness=0.42, bevel_radius=0.10),
    }


_COTS_MESH_CACHE = {}


def load_cots_mesh(filename, mats):
    """
    Loads a COTS STL from common_cots_hardware_stls/, applies smooth normals on
    curved surfaces, and assigns realistic multi-materials per face zone.
    Caches the resulting bpy.types.Mesh so multiple instances share geometry!
    """
    if filename in _COTS_MESH_CACHE and _COTS_MESH_CACHE[filename].name in bpy.data.meshes:
        return _COTS_MESH_CACHE[filename]

    filepath = os.path.join(COTS_DIR, filename)
    bpy.ops.wm.stl_import(filepath=filepath)
    obj = bpy.context.selected_objects[0]
    mesh = obj.data
    mesh.name = f"Mesh_{filename}"

    # Remove temporary object from scene; we only keep the configured mesh in cache
    bpy.data.objects.remove(obj, do_unlink=True)

    mesh.materials.clear()

    def add_slots(slot_list):
        for m in slot_list:
            mesh.materials.append(m)

    if filename == "MG996R_DS3218_Servo.stl":
        # 0: nylon_black, 1: alu_red (center heatsink), 2: brass (grommets & spline), 3: steel_chrome
        add_slots([mats["nylon_black"], mats["alu_red"], mats["brass"], mats["steel_chrome"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.z > 8.8 and (c.x - 30.25)**2 + (c.y - 9.75)**2 < 25.0:
                poly.material_index = 2  # Brass 25T spline shaft
            elif (c.x in (2.25, 37.75) or min(abs(c.x - 2.25), abs(c.x - 37.75)) < 2.8) and min(abs(c.y - 2.25), abs(c.y - 17.25)) < 2.8 and -30.5 < c.z < 3.0:
                poly.material_index = 2  # Brass mounting grommets
            elif -21.5 < c.z < -4.5 and -0.5 < c.x < 40.5:
                poly.material_index = 1  # DS3218 anodized red aluminum middle case
            else:
                poly.material_index = 0  # Black glass-filled nylon upper/lower case

    elif filename == "SG90_Micro_Servo.stl":
        # 0: sg90_blue, 1: pla_white (output spline), 2: brass
        add_slots([mats["sg90_blue"], mats["pla_white"], mats["brass"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.z > 26.8:
                poly.material_index = 1
            else:
                poly.material_index = 0

    elif filename == "NEMA17_Stepper_Motor.stl":
        # 0: alu_anodized (end caps), 1: steel_black (stator stack), 2: steel_chrome (shaft), 3: pla_white (connector)
        add_slots([mats["alu_anodized"], mats["steel_black"], mats["steel_chrome"], mats["pla_white"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.z > 42.15:
                poly.material_index = 2  # Polished steel shaft
            elif c.x > 21.2:
                poly.material_index = 3  # White JST connector
            elif 9.6 <= c.z <= 32.35:
                poly.material_index = 1  # Black laminated stator core
            else:
                poly.material_index = 0  # Brushed aluminum front/back endbells

    elif filename in ("JGA25_370_DC_Gearmotor.stl", "DC_Gear_Motor_37mm.stl"):
        # 0: alu_anodized (gearbox), 1: steel_chrome (shaft & motor body), 2: nylon_black (rear cap)
        add_slots([mats["alu_anodized"], mats["steel_chrome"], mats["nylon_black"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.z > 0.2:
                poly.material_index = 1
            elif c.z < -24.0:
                poly.material_index = 2
            else:
                poly.material_index = 0

    elif filename == "TT_Yellow_Gearmotor.stl":
        add_slots([mats["pla_gold"], mats["steel_chrome"], mats["pla_white"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.y > 22.0:
                poly.material_index = 1
            else:
                poly.material_index = 0

    elif filename == "ESP32_DevKit_V1.stl":
        # 0: pcb_dark, 1: steel_chrome (WROOM shield & USB), 2: brass (header pins), 3: nylon_black (ICs/buttons)
        add_slots([mats["pcb_dark"], mats["steel_chrome"], mats["brass"], mats["nylon_black"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.z < -0.05:
                poly.material_index = 2  # Gold header pins below PCB
            elif (c.x > 25.5 and 5.5 < c.y < 22.8 and c.z > 1.7) or (c.x < 6.0 and 9.5 < c.y < 18.5 and c.z > 1.7):
                poly.material_index = 1  # Nickel RF shield & USB-C/Micro-USB connector
            elif c.z > 1.75:
                poly.material_index = 3  # SMD packages & headers
            else:
                poly.material_index = 0  # Dark FR4 PCB substrate

    elif filename == "PCA9685_16Ch_PWM_Board.stl":
        # PCB in XZ plane (local Y is thickness): 0: pcb_blue, 1: brass (pins), 2: pcb_green (terminal), 3: alu_anodized (cap)
        add_slots([mats["pcb_blue"], mats["brass"], mats["pcb_green"], mats["alu_anodized"]])
        for poly in mesh.polygons:
            c = poly.center
            if -1.6 <= c.y <= 0.2:
                poly.material_index = 0  # Blue PCB
            elif -4.5 < c.x < 4.5 and c.z > 4.5 and c.y > 0.2:
                poly.material_index = 2  # Green 5V power screw terminal
            elif 15.0 < c.x < 22.5 and c.z > 4.5 and c.y > 2.0:
                poly.material_index = 3  # Electrolytic capacitor aluminum can
            else:
                poly.material_index = 1  # Gold PWM pin headers

    elif filename == "LM2596S_Buck_Converter.stl":
        # Authentic multi-material zones for LM2596S_Buck_Module_43x21 (X in [0, 43.2], Y in [0, 21.0], Z in [0, 13.6]):
        # 0: pcb_blue, 1: brass (pads/rings/pot screw), 2: nylon_black (LM2596 IC, 47uH inductor, SS34 diode),
        # 3: steel_chrome (IC leads & cap tops), 4: steel_black (electrolytic cap sleeves), 5: sg90_blue (Bourns 3296W pot)
        add_slots([
            mats["pcb_blue"],
            mats["brass"],
            mats["nylon_black"],
            mats["steel_chrome"],
            mats["steel_black"],
            mats["sg90_blue"],
        ])
        for poly in mesh.polygons:
            c = poly.center
            if c.z <= 1.61:
                poly.material_index = 0  # Blue FR4 PCB
            elif c.z <= 1.68:
                poly.material_index = 1  # Gold solder pads & diagonal M3 mounting rings
            elif 23.5 <= c.x <= 33.5 and 14.5 <= c.y <= 19.8:
                if c.z > 11.2:
                    poly.material_index = 1  # Brass multiturn adjustment screw
                else:
                    poly.material_index = 5  # Blue Bourns 3296W trimmer potentiometer body
            elif c.x < 8.8 or c.x > 34.3:
                if c.z > 12.8:
                    poly.material_index = 3  # Brushed aluminum capacitor top vent
                else:
                    poly.material_index = 4  # Dark electrolytic capacitor sleeve
            elif 9.4 <= c.x <= 20.0 and 6.2 <= c.y <= 10.2 and c.z < 3.8:
                poly.material_index = 3  # Chrome/tinned LM2596S gull-wing IC leads
            elif 9.4 <= c.x <= 20.0 and c.y > 18.8 and c.z < 3.1:
                poly.material_index = 3  # Tinned thermal tab of LM2596S
            else:
                poly.material_index = 2  # Matte black LM2596 IC body, 470 shielded inductor & SS34 diode

    elif filename == "TMC2209_StepStick_Driver.stl":
        # Authentic BigTreeTech TMC2209 V1.3 StepStick (X in [-10.16, 10.16], Y in [-7.62, 7.62], Z in [-8.20, 7.37]):
        # 0: pla_red (BTT red PCB), 1: alu_anodized (finned heatsink), 2: brass (header pins & pot), 3: nylon_black (pin insulators)
        add_slots([mats["pla_red"], mats["alu_anodized"], mats["brass"], mats["nylon_black"]])
        for poly in mesh.polygons:
            c = poly.center
            if -0.1 <= c.z <= 1.65:
                poly.material_index = 0  # Red BTT StepStick PCB
            elif -2.6 <= c.z < -0.1:
                poly.material_index = 3  # Black plastic header insulator strip
            elif c.z < -2.6 or c.x > 6.2 and c.z > 1.65:
                poly.material_index = 2  # Gold header pins & trimmer pot/diag pins
            else:
                poly.material_index = 1  # Anodized silver aluminum heatsink fins

    elif filename == "L298N_Motor_Driver.stl":
        add_slots([mats["alu_red"], mats["steel_black"], mats["brass"], mats["alu_anodized"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.z < 2.0:
                poly.material_index = 0
            elif c.z > 10.0:
                poly.material_index = 1
            else:
                poly.material_index = 2

    elif filename == "PHS3_M3_Rod_End_Ball_Joint.stl":
        # 0: steel_chrome (body), 1: brass (swivel ball), 2: steel_black (jam nut)
        add_slots([mats["steel_chrome"], mats["brass"], mats["steel_black"]])
        for poly in mesh.polygons:
            c = poly.center
            if abs(c.z) < 3.6 and (c.x**2 + c.y**2) < 17.5:
                poly.material_index = 1  # Brass spherical ball
            elif -16.0 < c.z < -13.0:
                poly.material_index = 2  # Black-oxide jam nut
            else:
                poly.material_index = 0  # Chrome rod-end housing & stud

    elif filename in ("608ZZ_Ball_Bearing.stl", "624ZZ_Ball_Bearing.stl", "625ZZ_Ball_Bearing.stl"):
        add_slots([mats["steel_chrome"], mats["brass"]])
        r_max = 11.0 if "608" in filename else (8.0 if "625" in filename else 6.5)
        for poly in mesh.polygons:
            c = poly.center
            r = math.hypot(c.x, c.y)
            if 0.42 * r_max < r < 0.78 * r_max:
                poly.material_index = 1  # Metallic shield / balls
            else:
                poly.material_index = 0  # Chrome inner/outer races

    elif filename == "KFL08_Flanged_Pillow_Bearing.stl":
        bm_kfl = bmesh.new()
        def add_hollow_ring_x_asym(r_in, r_out, x0, x1, cy=0.0, cz=0.0, segs=48):
            for s in range(segs):
                a0 = 2.0 * math.pi * s / segs
                a1 = 2.0 * math.pi * (s + 1) / segs
                y0i, z0i = cy + r_in * math.cos(a0), cz + r_in * math.sin(a0)
                y1i, z1i = cy + r_in * math.cos(a1), cz + r_in * math.sin(a1)
                y0o, z0o = cy + r_out * math.cos(a0), cz + r_out * math.sin(a0)
                y1o, z1o = cy + r_out * math.cos(a1), cz + r_out * math.sin(a1)
                v_fi0 = bm_kfl.verts.new((x1, y0i, z0i))
                v_fi1 = bm_kfl.verts.new((x1, y1i, z1i))
                v_fo1 = bm_kfl.verts.new((x1, y1o, z1o))
                v_fo0 = bm_kfl.verts.new((x1, y0o, z0o))
                v_bi0 = bm_kfl.verts.new((x0, y0i, z0i))
                v_bi1 = bm_kfl.verts.new((x0, y1i, z1i))
                v_bo1 = bm_kfl.verts.new((x0, y1o, z1o))
                v_bo0 = bm_kfl.verts.new((x0, y0o, z0o))
                bm_kfl.faces.new((v_fi0, v_fo0, v_fo1, v_fi1))
                bm_kfl.faces.new((v_bi0, v_bi1, v_bo1, v_bo0))
                bm_kfl.faces.new((v_fo0, v_bo0, v_bo1, v_fo1))
                bm_kfl.faces.new((v_fi0, v_fi1, v_bi1, v_bi0))
        # Back mounting plane is x = +3.2 mm (flush against outer face of side rail at |y| = 32.5 mm when placed at |y| = 35.7 mm)
        # 1. Chrome inner race & locking collar (r in [4.0, 6.2], X in [-6.8, +3.2])
        add_hollow_ring_x_asym(4.0, 6.2, -6.8, 3.2, 0.0, 0.0, 48)
        # 2. Dark bearing shield & spherical seat (r in [6.2, 9.6], X in [-5.2, +3.2])
        add_hollow_ring_x_asym(6.2, 9.6, -5.2, 3.2, 0.0, 0.0, 48)
        # 3. Cast zinc-alu central housing boss (r in [9.6, 13.5], X in [-4.5, +3.2])
        add_hollow_ring_x_asym(9.6, 13.5, -4.5, 3.2, 0.0, 0.0, 48)
        # 4. Left & Right mounting ears with M4 holes at Y = +-18.25 (X in [-2.8, +3.2]) + tapered rhombic flange web
        for sgn in (-1.0, 1.0):
            add_hollow_ring_x_asym(2.1, 6.2, -2.8, 3.2, sgn * 18.25, 0.0, 32)
            web = bmesh.ops.create_cube(bm_kfl, size=1.0)
            for v in web["verts"]:
                t_y = v.co.y + 0.5  # 0.0 at inner side (|y|=10.0), 1.0 at ear side (|y|=15.6)
                v.co.x = 0.22 + v.co.x * 5.85
                v.co.y = sgn * (10.0 + t_y * 5.6)
                half_z = 11.8 * (1.0 - t_y) + 5.8 * t_y
                v.co.z = (1.0 if v.co.z > 0 else -1.0) * half_z
        # 5. M3 locking grub screw on top of the inner race collar (X = -5.4, Z in [5.8, 7.6])
        grub = bmesh.ops.create_cube(bm_kfl, size=1.0)
        for v in grub["verts"]:
            v.co.x = -5.4 + v.co.x * 2.6
            v.co.y = v.co.y * 2.6
            v.co.z = 6.6 + v.co.z * 2.0
        bmesh.ops.remove_doubles(bm_kfl, verts=bm_kfl.verts, dist=0.005)
        bmesh.ops.recalc_face_normals(bm_kfl, faces=bm_kfl.faces)
        bm_kfl.to_mesh(mesh)
        bm_kfl.free()
        add_slots([mats["alu_anodized"], mats["steel_black"], mats["steel_chrome"]])
        for poly in mesh.polygons:
            c = poly.center
            r = math.hypot(c.y, c.z)
            if 5.6 < c.z < 7.8 and c.x < -3.8 and abs(c.y) < 1.8:
                poly.material_index = 1  # Black M3 locking set-screw
            elif r < 6.25 and abs(c.y) < 6.5:
                poly.material_index = 2  # Chrome inner race collar
            elif r < 9.65 and abs(c.y) < 10.0:
                poly.material_index = 1  # Dark seal ring
            else:
                poly.material_index = 0  # Cast zinc-alu housing & ears

    elif filename == "Endstop_Optical_Switch.stl":
        # Authentic FC-03 / LM393 Slotted Optical Fork Speed Sensor (with upright H2010 / TCST2103 U-fork):
        # Local datum (0,0,0) sits between the 2x Ø3.2 mm M3 mounting holes on the flat bottom of the PCB (Z=0.0).
        # Mounted horizontally on CONV_02 sensor bracket at world (209.0, 45.5, 66.5) with rot=(0,0,0):
        # - Blue FR4 PCB (Z in [0.0, 1.6] mm, Y in [-7.5, +7.5] mm, X in [-12.0, +23.5] mm) has an open 5.6 mm U-slot
        #   at its front end (X in [12.5, 23.5] mm, Y in [-2.8, +2.8] mm) forming two parallel PCB fork arms!
        # - Upright black H2010 U-shaped optical fork (Z in [1.6, 9.2] mm) stands on top of the two front PCB arms:
        #   rear U-base at X in [9.8, 12.5] mm (Z in [1.6, 5.2] mm) and two upright black sensor towers at
        #   X in [9.8, 23.2] mm, Y in [-6.6, -2.8] mm and [+2.8, +6.6] mm — leaving the 5.6 mm optical slot
        #   100% open at the top (+Z), bottom (-Z), and front (+X) so the yellow CONV_08 encoder wheel cuts cleanly through!
        bm_opt = bmesh.new()
        def add_opt_box(x0, x1, y0, y1, z0, z1):
            c = bmesh.ops.create_cube(bm_opt, size=1.0)
            for v in c["verts"]:
                v.co.x = 0.5 * (x0 + x1) + v.co.x * (x1 - x0)
                v.co.y = 0.5 * (y0 + y1) + v.co.y * (y1 - y0)
                v.co.z = 0.5 * (z0 + z1) + v.co.z * (z1 - z0)

        def add_opt_ring(cx, cy, z0, z1, r_in, r_out, segs=28, outer_sq_half=None):
            in0, in1, out0, out1 = [], [], [], []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                ca, sa = math.cos(a), math.sin(a)
                ro = (outer_sq_half / max(abs(ca), abs(sa))) if outer_sq_half else r_out
                in0.append(bm_opt.verts.new((cx + r_in * ca, cy + r_in * sa, z0)))
                in1.append(bm_opt.verts.new((cx + r_in * ca, cy + r_in * sa, z1)))
                out0.append(bm_opt.verts.new((cx + ro * ca, cy + ro * sa, z0)))
                out1.append(bm_opt.verts.new((cx + ro * ca, cy + ro * sa, z1)))
            for s in range(segs):
                sn = (s + 1) % segs
                bm_opt.faces.new((in0[s], out0[s], out0[sn], in0[sn]))
                bm_opt.faces.new((in1[s], in1[sn], out1[sn], out1[s]))
                bm_opt.faces.new((out0[s], out1[s], out1[sn], out0[sn]))
                bm_opt.faces.new((in0[s], in0[sn], in1[sn], in1[s]))

        # 1. Blue FR4 PCB with open front U-slot (X in [11.5, 23.5], Y in [-2.8, +2.8]) & 2x circular Ø3.2 mm M3 holes at X=0, Y=+-5.0
        add_opt_box(-12.0, -2.6, -7.5,  7.5, 0.0, 1.6)
        add_opt_box( -2.6,  2.6, -2.4,  2.4, 0.0, 1.6)
        add_opt_box(  2.6, 11.5, -7.5,  7.5, 0.0, 1.6)
        add_opt_box( 11.5, 23.5, -7.5, -2.8, 0.0, 1.6)   # Inner front PCB fork arm (-Y)
        add_opt_box( 11.5, 23.5,  2.8,  7.5, 0.0, 1.6)   # Outer front PCB fork arm (+Y)
        for sy in (-5.0, 5.0):
            add_opt_ring(0.0, sy, 0.00, 1.60, 2.48, 2.60, segs=28, outer_sq_half=2.60)
            add_opt_ring(0.0, sy, 0.00, 1.64, 1.60, 2.48, segs=28)

        # 2. Upright Black H2010 U-shaped Optical Fork standing on top of the PCB fork arms (Z in [1.6, 9.2] mm)
        add_opt_box( 9.0, 11.5, -2.8,  2.8, 1.6, 5.4)    # Lower rear U-bridge strictly between the two upright towers (no coplanar outer faces!)
        add_opt_box( 9.0, 23.2, -6.6, -2.8, 1.6, 9.2)    # Upright inner optical tower (IR emitter, -Y)
        add_opt_box( 9.0, 23.2,  2.8,  6.6, 1.6, 9.2)    # Upright outer optical tower (Phototransistor, +Y)
        # Optical slit windows facing each other across the 5.6 mm gap
        add_opt_box(16.2, 19.0, -2.82, -2.68, 3.0, 7.8)
        add_opt_box(16.2, 19.0,  2.68,  2.82, 3.0, 7.8)

        # 3. Top LM393 SOIC-8 comparator IC + 8 silver legs + green/red SMD LEDs + 4-pin header (Z >= 1.6 mm)
        add_opt_box( 3.2,  8.0, -2.0,  2.0, 1.6, 3.1)    # LM393 SOIC-8 IC body
        for px in (3.8, 4.9, 6.0, 7.1):
            add_opt_box(px - 0.25, px + 0.25, -2.9, -2.0, 1.6, 2.3)  # IC pins (-Y)
            add_opt_box(px - 0.25, px + 0.25,  2.0,  2.9, 1.6, 2.3)  # IC pins (+Y)
        add_opt_box(-5.2, -3.2, -4.8, -3.0, 1.6, 2.7)    # Green Power SMD LED
        add_opt_box(-5.2, -3.2,  3.0,  4.8, 1.6, 2.7)    # Red DO Trigger SMD LED
        add_opt_box(-11.2, -7.8, -5.2, 5.2, 1.6, 4.4)    # White 4-pin connector base
        for py in (-3.81, -1.27, 1.27, 3.81):
            add_opt_box(-10.0, -9.0, py - 0.35, py + 0.35, 1.6, 7.2)  # 4x Brass header pins (VCC, GND, DO, AO)

        bmesh.ops.remove_doubles(bm_opt, verts=bm_opt.verts, dist=0.002)
        bmesh.ops.recalc_face_normals(bm_opt, faces=bm_opt.faces)
        bm_opt.to_mesh(mesh)
        bm_opt.free()
        add_slots([
            mats["pcb_blue"],
            mats["nylon_black"],
            mats["brass"],
            mats["pla_white"],
            mats["pla_red"],
            mats["pla_green"],
            mats["steel_chrome"],
        ])
        for poly in mesh.polygons:
            c = poly.center
            r_hole = min(math.hypot(c.x, c.y - 5.0), math.hypot(c.x, c.y + 5.0))
            if c.x > 8.9 and c.z > 1.62:
                poly.material_index = 1  # Upright black H2010 U-shaped optical fork towers & bridge
            elif 3.1 < c.x < 8.1 and -2.1 < c.y < 2.1 and c.z > 1.62:
                poly.material_index = 1  # Black LM393 SOIC-8 IC body
            elif 3.1 < c.x < 8.1 and 2.0 <= abs(c.y) < 3.1 and c.z > 1.62:
                poly.material_index = 6  # Chrome/silver SOIC-8 IC pins
            elif r_hole < 2.49 or (c.x < -8.5 and c.z > 4.45):
                poly.material_index = 2  # Circular Gold/Brass M3 solder rings & 4x header pins
            elif -5.4 < c.x < -3.0 and -5.0 < c.y < -2.8 and c.z > 1.62:
                poly.material_index = 5  # Green Power SMD LED
            elif -5.4 < c.x < -3.0 and 2.8 < c.y < 5.0 and c.z > 1.62:
                poly.material_index = 4  # Red Trigger SMD LED
            elif c.x < -7.6 and c.z > 1.62:
                poly.material_index = 3  # White 4-pin header shroud
            else:
                poly.material_index = 0  # Blue FR4 PCB substrate with open U-slot


    elif filename == "Emergency_Stop_22mm_Mushroom.stl":
        add_slots([mats["nylon_black"], mats["pla_gold"], mats["pla_red"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.y > 52.0:
                poly.material_index = 2  # Red mushroom head
            elif c.y > 34.0:
                poly.material_index = 1  # Yellow safety collar
            else:
                poly.material_index = 0  # Black switch body

    elif filename == "MeanWell_Switching_PSU.stl":
        # Center the PSU vertices near origin so placement is clean
        bm = bmesh.new()
        bm.from_mesh(mesh)
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        cx, cy, cz = 0.5*(min(xs)+max(xs)), 0.5*(min(ys)+max(ys)), min(zs)
        for v in bm.verts:
            v.co.x -= cx
            v.co.y -= cy
            v.co.z -= cz
        bm.to_mesh(mesh)
        bm.free()
        add_slots([mats["alu_anodized"], mats["nylon_black"], mats["brass"]])
        for poly in mesh.polygons:
            c = poly.center
            if c.y < -42.0 and c.z < 35.0:
                poly.material_index = 1  # Terminal block
            else:
                poly.material_index = 0  # Perforated aluminum case

    elif filename in ("SG90_1Arm_Horn.stl", "SG90_2Arm_Horn.stl"):
        # Recenter SG90 horns so spline bore is at (0,0,0)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        if "1Arm" in filename:
            ox, oy, oz = 26.98, 36.34, 25.67
        else:
            ox, oy, oz = 28.75, -12.66, 25.67
        for v in bm.verts:
            v.co.x -= ox
            v.co.y -= oy
            v.co.z -= oz
        bm.to_mesh(mesh)
        bm.free()
        add_slots([mats["pla_white"]])

    elif filename in ("MG996R_25T_Metal_Horn.stl", "Futaba_Rounded_Horn.stl", "Futaba_4Arm_Horn.stl"):
        add_slots([mats["alu_red"] if "MG996R" in filename else mats["alu_anodized"]])

    elif filename.startswith("ISO4762_") or filename == "Futaba_Horn_Bolt.stl":
        add_slots([mats["steel_black"]])

    elif filename.startswith("ISO4032_") or filename.startswith("DIN985_") or filename.startswith("ISO709"):
        add_slots([mats["steel_chrome"]])

    elif filename in ("VSlot_2020_Extrusion_100mm.stl", "Corner_Bracket_2020.stl", "Beam_Coupling_5mm_8mm.stl", "NEMA17_L_Bracket.stl"):
        add_slots([mats["alu_anodized"] if "NEMA17" not in filename else mats["steel_black"]])

    elif filename in ("GEAR_40T_M05.stl", "GEAR_34T_M05.stl"):
        add_slots([mats["pla_gold"]])

    elif filename == "Inductive_Proximity_Sensor_M12.stl":
        # Add 2x M12x1 hex jam nuts (17 mm AF -> R_circum = 9.8 mm) around the M12 barrel at Z in [6.0, 9.5] and [18.5, 22.0]
        bm_m12 = bmesh.new()
        bm_m12.from_mesh(mesh)
        for z_nut in (7.8, 20.2):
            c_nut = bmesh.ops.create_cone(
                bm_m12, cap_ends=True, cap_tris=False, segments=6,
                radius1=9.6, radius2=9.6, depth=3.6
            )
            for v in c_nut["verts"]:
                v.co.z += z_nut
        bmesh.ops.recalc_face_normals(bm_m12, faces=bm_m12.faces)
        bm_m12.to_mesh(mesh)
        bm_m12.free()
        # 0: steel_chrome (M12x1 threaded brass/nickel barrel), 1: sg90_blue (ABS sensing tip Z<5),
        # 2: brass (2x 17mm hex jam nuts), 3: nylon_black (cable boot Z>58), 4: pla_red (LED indicator ring Z in [56, 59])
        add_slots([mats["steel_chrome"], mats["sg90_blue"], mats["brass"], mats["nylon_black"], mats["pla_red"]])
        for poly in mesh.polygons:
            c = poly.center
            r = math.hypot(c.x, c.y)
            if c.z < 5.05:
                poly.material_index = 1  # Blue ABS inductive sensing tip (Sn = 4.0 mm)
            elif r > 6.35:
                poly.material_index = 2  # 2x M12x1 hex jam nuts (17 mm wrench flat)
            elif 56.5 <= c.z <= 59.5:
                poly.material_index = 4  # Red NPN output LED ring
            elif c.z > 59.5:
                poly.material_index = 3  # Black PVC cable strain relief
            else:
                poly.material_index = 0  # Chrome-plated M12x1 threaded barrel

    elif filename == "IR_Reflective_Sensor.stl":
        # Build authentic COTS TCS34725 RGB Color Sensor I2C Module (20.32 x 20.32 x 1.60 mm PCB
        # with 2x Ø3.2 mm M3 corner holes at (+-7.62, +7.62) = 15.24 mm C-C opposite the 7-pin -Y header,
        # central white TCS34725FN optical RGB IC, and 4150K neutral white LED emitter):
        bm_rgb = bmesh.new()
        def add_rgb_box(x0, x1, y0, y1, z0, z1):
            c = bmesh.ops.create_cube(bm_rgb, size=1.0)
            for v in c["verts"]:
                v.co.x = 0.5 * (x0 + x1) + v.co.x * (x1 - x0)
                v.co.y = 0.5 * (y0 + y1) + v.co.y * (y1 - y0)
                v.co.z = 0.5 * (z0 + z1) + v.co.z * (z1 - z0)
        # 1. Blue FR4 PCB with 2 open mounting holes at (+-7.62, +7.62) (Z in [-0.8, +0.8])
        add_rgb_box(-10.16, 10.16, -10.16, 5.12, -0.8, 0.8)
        add_rgb_box(-5.12, 5.12, 5.12, 10.16, -0.8, 0.8)
        for sx in (-7.62, 7.62):
            segs = 24
            in0, in1, out0, out1 = [], [], [], []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                ca, sa = math.cos(a), math.sin(a)
                ro = 2.50 / max(abs(ca), abs(sa))
                in0.append(bm_rgb.verts.new((sx + 1.62 * ca, 7.62 + 1.62 * sa, -0.8)))
                in1.append(bm_rgb.verts.new((sx + 1.62 * ca, 7.62 + 1.62 * sa,  0.8)))
                out0.append(bm_rgb.verts.new((sx + ro * ca,  7.62 + ro * sa,   -0.8)))
                out1.append(bm_rgb.verts.new((sx + ro * ca,  7.62 + ro * sa,    0.8)))
            for s in range(segs):
                sn = (s + 1) % segs
                bm_rgb.faces.new((in0[s], out0[s], out0[sn], in0[sn]))
                bm_rgb.faces.new((in1[s], in1[sn], out1[sn], out1[s]))
                bm_rgb.faces.new((out0[s], out1[s], out1[sn], out0[sn]))
                bm_rgb.faces.new((in0[s], in0[sn], in1[sn], in1[s]))
        # 2. Central TCS34725FN RGB sensor package & 4150K neutral white LED within r <= 3.9 mm
        add_rgb_box(-1.8, 1.8, -1.4, 1.8, -1.6, 1.8)
        add_rgb_box(-1.4, 1.4, -3.7, -2.0, -1.5, 1.7)
        # 3. 7x I2C header pins along Y = -8.5 (LED, INT, SDA, SCL, 3V3, GND, VIN)
        add_rgb_box(-8.9, 8.9, -9.6, -7.4, 0.8, 3.0)
        for k in range(7):
            px = -7.62 + 2.54 * k
            add_rgb_box(px - 0.30, px + 0.30, -8.8, -8.2, -1.8, 6.2)
        bmesh.ops.recalc_face_normals(bm_rgb, faces=bm_rgb.faces)
        bm_rgb.to_mesh(mesh)
        bm_rgb.free()
        add_slots([mats["pcb_blue"], mats["brass"], mats["pla_white"], mats["pla_gold"], mats["nylon_black"]])
        for poly in mesh.polygons:
            c = poly.center
            if abs(c.x) < 2.0 and -1.6 < c.y < 2.0 and abs(c.z) > 0.82:
                poly.material_index = 2  # White TCS34725FN optical sensor window
            elif abs(c.x) < 1.6 and -3.9 < c.y < -1.8 and abs(c.z) > 0.82:
                poly.material_index = 3  # Warm-white 4150K neutral LED dome
            elif min(math.hypot(c.x - 7.62, c.y - 7.62), math.hypot(c.x + 7.62, c.y - 7.62)) < 2.45 or c.z > 3.05 or c.z < -0.82:
                poly.material_index = 1  # Gold M3 mounting rings & I2C header pins
            elif c.y < -7.2 and 0.82 < c.z <= 3.05:
                poly.material_index = 4  # Black header shroud
            else:
                poly.material_index = 0  # Blue PCB substrate

    else:
        add_slots([mats["nylon_black"]])

    _COTS_MESH_CACHE[filename] = mesh
    return mesh


def spawn_cots(filename, name, mats, local_datum=(0.0, 0.0, 0.0),
               world_target=(0.0, 0.0, 0.0), rot_euler=(0.0, 0.0, 0.0),
               scale_xyz=(1.0, 1.0, 1.0), parent=None, collection=None):
    """
    Spawns an instance of a COTS STL part using Codex's exact datum formula:
      p_world = R * S * (p_stl - o_datum) + q_target
      => obj.location = q_target - R * (S * o_datum)
    """
    mesh = load_cots_mesh(filename, mats)
    obj = bpy.data.objects.new(name, mesh)
    if collection is not None:
        collection.objects.link(obj)
    else:
        bpy.context.scene.collection.objects.link(obj)

    if isinstance(rot_euler, Matrix):
        R = rot_euler.to_3x3()
        obj.rotation_euler = R.to_euler()
    else:
        eul = Euler(rot_euler, 'XYZ')
        R = eul.to_matrix()
        obj.rotation_euler = eul

    obj.scale = Vector(scale_xyz)
    o_scaled = Vector((
        local_datum[0] * scale_xyz[0],
        local_datum[1] * scale_xyz[1],
        local_datum[2] * scale_xyz[2],
    ))
    q = Vector(world_target)
    obj.location = q - (R @ o_scaled)

    if parent is not None:
        obj.parent = parent
    return obj


def orient_z_to_vec(direction_vec, ref_up=Vector((0, 0, 1))):
    """
    Returns a 3x3 Rotation Matrix R such that R @ (0,0,1) == normalize(direction_vec).
    """
    z_axis = direction_vec.normalized()
    if abs(z_axis.dot(ref_up)) > 0.98:
        ref_up = Vector((1, 0, 0))
    x_axis = ref_up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    return Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z),
    ))


def spawn_screw_with_washer_nut(screw_stl, name_prefix, mats, head_pos, normal_out,
                                add_washer=True, nut_pos=None, nut_stl="ISO4032_M3_Hex_Nut.stl",
                                parent=None):
    """
    Places an ISO 4762 Socket Head Cap Screw (with optional washer under the head
    and optional hex/nyloc nut on the opposite side) along axis `normal_out`
    (pointing out from the surface toward the screw head).
    """
    n = Vector(normal_out).normalized()
    R = orient_z_to_vec(n)
    q_head = Vector(head_pos)
    spawned = []

    is_m4 = "M4" in screw_stl
    washer_stl = "ISO7091_M4_Washer.stl" if is_m4 else "ISO7090_M3_Washer.stl"
    washer_h = 0.8 if is_m4 else 0.5

    if add_washer:
        w_obj = spawn_cots(
            washer_stl, f"{name_prefix}_Washer", mats,
            local_datum=(0, 0, 0), world_target=q_head,
            rot_euler=R, parent=parent
        )
        spawned.append(w_obj)
        q_screw = q_head + n * washer_h
    else:
        q_screw = q_head

    s_obj = spawn_cots(
        screw_stl, f"{name_prefix}_Screw", mats,
        local_datum=(0, 0, 0), world_target=q_screw,
        rot_euler=R, parent=parent
    )
    spawned.append(s_obj)

    if nut_pos is not None:
        R_nut = orient_z_to_vec(-n)
        n_obj = spawn_cots(
            nut_stl, f"{name_prefix}_Nut", mats,
            local_datum=(0, 0, 0), world_target=Vector(nut_pos),
            rot_euler=R_nut, parent=parent
        )
        spawned.append(n_obj)

    return spawned
