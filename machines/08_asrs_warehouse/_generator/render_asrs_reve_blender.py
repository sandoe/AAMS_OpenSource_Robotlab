#!/usr/bin/env python3
"""
AAMS Machine #8 — 08_asrs_warehouse (Rev E)
Blender 5.3.0 Cycles GPU Renderer.
Loads the exact 42 verified STLs from reve_assembly_manifest.json (after 3-layer gate PASS).
"""
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

GEN_DIR = Path(__file__).resolve().parent
ROOT = GEN_DIR.parent
MANIFEST_PATH = GEN_DIR / "reve_assembly_manifest.json"
GATE_PATH = GEN_DIR / "reve_verification_report.json"
RENDER_DIR = ROOT / "03_cad_and_drawings" / "renders"
BLEND_OUT = ROOT / "03_cad_and_drawings" / "blender" / "ASRS_00_RevE_Master.blend"
ARTIFACT_DIR = Path("/home/aso/.gemini/antigravity/brain/1a936420-cff1-4223-8f7c-3ec4f8ba0a49")

gate = json.loads(GATE_PATH.read_text(encoding="utf-8"))
assert gate["all_passed"], "Refusing to render: Rev E 3-layer verification gate did NOT pass!"
manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

INPUT_HASHES = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (MANIFEST_PATH, GEN_DIR / "asrs_params.yaml", GEN_DIR / "asrs_wiring.py", Path(__file__))}
assert len(manifest["parts"]) == 48
S = 0.001  # mm -> m

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

collections = {}
for cname in ("Base", "Rack", "IO", "Crane", "Fork", "Electronics", "Pallets_Pucks", "Studio"):
    c = bpy.data.collections.new(cname)
    bpy.context.scene.collection.children.link(c)
    collections[cname] = c


def finish(obj, name, mat, col):
    obj.name = name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collections[col].objects.link(obj)
    if mat:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj


def make_mat(name, color, metal=0.0, rough=0.32, bump_tex=False):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if bump_tex:
        # Position in metres: 0.20 mm print layers, independent of STL scale.
        tex = nodes.new("ShaderNodeTexWave")
        tex.wave_type = 'BANDS'
        tex.bands_direction = 'Z'
        tex.inputs["Scale"].default_value = 1666.667
        geo = nodes.new("ShaderNodeNewGeometry")
        m.node_tree.links.new(geo.outputs['Position'], tex.inputs['Vector'])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.08
        bump.inputs["Distance"].default_value = 0.00003
        m.node_tree.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        m.node_tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


mat_base = make_mat("PETG_Graphite_Base", (0.14, 0.16, 0.19), 0.0, 0.36, True)
mat_rack = make_mat("PETG_AAMS_Navy", (0.025, 0.075, 0.18), 0.0, 0.30, True)
mat_io = make_mat("PETG_Station_Green", (0.03, 0.42, 0.14), 0.0, 0.30, True)
mat_crane = make_mat("PETG_Crane_Slate", (0.24, 0.28, 0.34), 0.0, 0.32, True)
mat_fork = make_mat("PETG_Fork_Orange", (0.88, 0.32, 0.03), 0.0, 0.28, True)
mat_ebox = make_mat("PETG_EBox_LightGray", (0.45, 0.48, 0.52), 0.0, 0.35, True)
mat_steel = make_mat("Hardened_Steel_8mm", (0.68, 0.72, 0.77), 0.92, 0.18, False)
mat_motor = make_mat("NEMA_Matte_Black", (0.025, 0.028, 0.035), 0.25, 0.38, False)
mat_pallet = make_mat("PETG_Pallet_Cream", (0.78, 0.72, 0.57), 0.0, 0.30, True)
mat_puck_colors = [
    make_mat("Puck_Red", (0.82, 0.04, 0.05), 0.0, 0.24, False),
    make_mat("Puck_Blue", (0.04, 0.22, 0.85), 0.0, 0.24, False),
    make_mat("Puck_Green", (0.04, 0.58, 0.18), 0.0, 0.24, False),
]
mat_chain = make_mat("PETG_Anthracite_Chain", (.035,.042,.052), 0,.36,True)
mat_chain_accent = make_mat("PETG_Chain_Crossbars", (.09,.105,.12), 0,.3,True)
mat_floor = make_mat("Studio_Porcelain", (0.80, 0.82, 0.85), 0.0, 0.55, False)

cat_map = {
    "base": (mat_base, "Base"),
    "rack": (mat_rack, "Rack"),
    "io": (mat_io, "IO"),
    "ebox": (mat_ebox, "Electronics"),
    "crane_printed": (mat_crane, "Crane"),
    "steel_rod": (mat_steel, "Crane"),
    "motor": (mat_motor, "Electronics"),
    "fork": (mat_fork, "Fork"),
    "pallet": (mat_pallet, "Pallets_Pucks"),
}

originals = {}
puck_idx = 0
for entry in manifest["parts"]:
    name = entry["name"]
    cat = entry["category"]
    bpy.ops.wm.stl_import(filepath=entry["stl"])
    obj = bpy.context.object
    obj.scale = (S, S, S)
    if cat == "puck":
        mat, col = mat_puck_colors[puck_idx % len(mat_puck_colors)], "Pallets_Pucks"
        puck_idx += 1
    else:
        mat, col = cat_map[cat]
    if "Chain" in name or "Cable_Chain" in name:
        mat = mat_chain
    finish(obj, name, mat, col)
    if "Cable_Chain" in name:
        obj.data.materials.append(mat_chain_accent)
        for face in obj.data.polygons:
            if abs(face.normal.z) > .9:
                face.material_index = 1
    originals[name] = obj
    # Keep source vertices/transforms untouched; shading bevel does not alter fit.
    if entry['is_printed']:
        nt = mat.node_tree
        if not nt.nodes.get('Edge highlights'):
            bevel = nt.nodes.new('ShaderNodeBevel')
            bevel.name = 'Edge highlights'
            bevel.inputs['Radius'].default_value = 0.00015
            bevel.samples = 4
            bump = next((n for n in nt.nodes if n.type == 'BUMP'), None)
            if bump:
                nt.links.new(bevel.outputs['Normal'], bump.inputs['Normal'])
            else:
                nt.links.new(bevel.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])

# All decorative dimensions below are millimetres. Original STL objects remain
# available in the blend; only primitive motor proxies are hidden from rendering.
aluminum = make_mat('Satin machined aluminum', (.62,.66,.70), .92,.26)
brass = make_mat('Turned brass', (.58,.34,.09), .86,.25)
rubber = make_mat('Belt rubber and seals', (.009,.012,.016), 0,.64)
blue = make_mat('Blue anodized aluminum', (.025,.16,.42), .75,.25)
white = make_mat('JST nylon', (.85,.84,.77), 0,.38)
red = make_mat('Illuminated rocker', (.55,.008,.006), 0,.24)
red.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (.8,.01,.002,1)
red.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = .5

def box(name, pos, size, mat, bevel=.3):
    bpy.ops.mesh.primitive_cube_add(size=1, location=Vector(pos)*S)
    o=bpy.context.object
    o.dimensions=Vector(size)*S
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(o,name,mat,'Electronics')
    if bevel:
        m=o.modifiers.new('Machined edge radius','BEVEL'); m.width=bevel*S; m.segments=3
        o.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL')
    return o

def cylinder(name, pos, radius, length, mat, axis=(0,0,1), vertices=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius*S, depth=length*S, location=Vector(pos)*S)
    o=bpy.context.object
    o.rotation_euler=Vector(axis).to_track_quat('Z','Y').to_euler()
    finish(o,name,mat,'Electronics')
    for f in o.data.polygons: f.use_smooth=len(f.vertices)==4
    m=o.modifiers.new('Turned edge','BEVEL'); m.width=.10*S; m.segments=2
    o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o

def ring(name, pos, outer, inner, length, mat, axis=(0,0,1), sides=64):
    # True annular mesh: no solid cylinder filling the rod bore.
    verts=[]; faces=[]
    for z,r in [(-length/2,outer),(length/2,outer),(-length/2,inner),(length/2,inner)]:
        verts.extend([(r*math.cos(i*2*math.pi/sides)*S,r*math.sin(i*2*math.pi/sides)*S,z*S) for i in range(sides)])
    for a,b in [(0,1),(1,3),(3,2),(2,0)]:
        for i in range(sides):
            j=(i+1)%sides; faces.append((a*sides+i,a*sides+j,b*sides+j,b*sides+i))
    mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update()
    o=bpy.data.objects.new(name,mesh); collections['Electronics'].objects.link(o)
    o.location=Vector(pos)*S; o.rotation_euler=Vector(axis).to_track_quat('Z','Y').to_euler()
    o.data.materials.append(mat)
    for f in mesh.polygons: f.use_smooth=True
    return o

def wire(name, points, radius, mat):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; c.bevel_depth=radius*S; c.bevel_resolution=3
    sp=c.splines.new('BEZIER'); sp.bezier_points.add(len(points)-1)
    for j,(p,co) in enumerate(zip(sp.bezier_points,points)):
        p.co=Vector(co)*S; p.handle_left_type='FREE'; p.handle_right_type='FREE'
        prev=Vector(points[max(0,j-1)]); nxt=Vector(points[min(len(points)-1,j+1)])
        tangent=(nxt-prev).normalized()
        reach=min((Vector(co)-prev).length,(nxt-Vector(co)).length,8)*.25*S
        p.handle_left=p.co-tangent*reach; p.handle_right=p.co+tangent*reach
    o=bpy.data.objects.new(name,c); collections['Electronics'].objects.link(o); c.materials.append(mat)
    return o

def screw(pos, axis=(0,0,1), dia=3):
    ring('Black oxide socket head',pos,dia*.9,dia*.43,dia*.65,mat_motor,axis,32)
    # Hexagonal dark socket floor, inset below the head face.
    cylinder('Hex socket',Vector(pos)-Vector(axis)*dia*.15,dia*.42,.15,rubber,axis,6)

def nema(name, front, axis):
    originals[name].hide_render=True
    a=Vector(axis); f=Vector(front)
    u=Vector((0,1,0)); v=a.cross(u)
    for d,depth,mat in [(4,8,aluminum),(21,26,mat_motor),(38,8,aluminum)]:
        size=(depth,42,42) if abs(a.x) else (42,42,depth)
        box(name+' endcap / stator', f-a*d,size,mat,2)
    cylinder(name+' centering boss',f+a*.9,11,1.8,aluminum,a)
    cylinder(name+' chrome shaft',f+a*9,2.5,18,mat_steel,a)
    for i in [-15.5,15.5]:
        for j in [-15.5,15.5]: screw(f+u*i+v*j+a*.8,a)
    rear=f-a*42
    box(name+' JST-PH 4 pin',rear-a*2,(5,10,5),white,.5)

nema('NEMA17_X',(0,42,48),(1,0,0))
nema('NEMA17_Z',(140,42,324),(0,0,-1))
originals['NEMA17_Y_Fork'].hide_render=True
for z,depth,mat in [(118,4,aluminum),(126,12,mat_motor),(134,4,aluminum)]:
    box('NEMA17_Y_Fork endcap stator',(140,103,z),(42,42,depth),mat,1.8)
for x in [124.5,155.5]:
    for y in [87.5,118.5]:
        screw((x,y,136.5))
        screw((x,y,115.5),(0,0,-1))
box('NEMA17_Y_Fork JST-PH 4 pin',(163,103,126),(5,9,5),white,.4)
cylinder('Y GT2 drive pulley',(140,103,139),6,6,aluminum)
cylinder('Y GT2 idler',(140,150,139),6,6,aluminum)
# Closed GT2 belt: 6 mm axial width, 1.3 mm backing, 2 mm tooth pitch.
belt_pts=[(134,103),(134,150)]
belt_pts += [(140+6*math.cos(math.pi-math.pi*i/16),150+6*math.sin(math.pi-math.pi*i/16)) for i in range(1,17)]
belt_pts += [(146,103)]
belt_pts += [(140+6*math.cos(-math.pi*i/16),103+6*math.sin(-math.pi*i/16)) for i in range(1,17)]
for j,(a,b) in enumerate(zip(belt_pts,belt_pts[1:]+belt_pts[:1])):
    dx,dy=b[0]-a[0],b[1]-a[1]; length=math.hypot(dx,dy)
    if length<.01: continue
    angle=math.atan2(dy,dx)
    o=box('GT2 6mm backing',((a[0]+b[0])/2,(a[1]+b[1])/2,139),(length+.05,1.3,6),rubber,.1)
    o.rotation_euler.z=angle
    for k in range(max(1,round(length/2))):
        t=(k+.5)/max(1,round(length/2)); x=a[0]+dx*t; y=a[1]+dy*t
        nx,ny=-dy/length,dx/length
        o=box('GT2 2mm pitch tooth',(x+nx*.8,y+ny*.8,139),(.9,.7,6),rubber,.12)
        o.rotation_euler.z=angle


# Thread appearance stays within the exact original 8 mm shaft envelope.
leadmat=make_mat('T8 machined trapezoidal thread',(.55,.59,.63),.93,.23)
nt=leadmat.node_tree; n=nt.nodes; l=nt.links
geo=n.new('ShaderNodeNewGeometry'); sep=n.new('ShaderNodeSeparateXYZ'); l.new(geo.outputs['Position'],sep.inputs[0])
wave=n.new('ShaderNodeMath'); wave.operation='MULTIPLY'; wave.inputs[1].default_value=math.tau/.002
l.new(sep.outputs['Z'],wave.inputs[0]); sine=n.new('ShaderNodeMath'); sine.operation='SINE'; l.new(wave.outputs[0],sine.inputs[0])
bump=n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.65; bump.inputs['Distance'].default_value=.0003
l.new(sine.outputs[0],bump.inputs['Height']); l.new(bump.outputs[0],n['Principled BSDF'].inputs['Normal'])
originals['Z_Leadscrew_T8x2'].data.materials.clear(); originals['Z_Leadscrew_T8x2'].data.materials.append(leadmat)
ring('T8 brass flange',(140,42,165.5),11,4.05,3,brass)
ring('T8 brass nut barrel',(140,42,171),5.2,4.05,8,brass)
for dx,dy in [(8,0),(-8,0),(0,8),(0,-8)]: screw((140+dx,42+dy,167.5))
# Existing bores are only 8.02 mm: full LM8UU/608/coupler bodies cannot
# fit without changing the certified printed geometry. Exposed end rings only.
for y in [22,62]:
    for x in [108.5,171.5]:
        ring('LM8UU visible sleeve',(x,y,34),7.5,4.02,3,mat_steel,(1,0,0))
        ring('LM8UU dust seal',(x+(-1.6 if x<140 else 1.6),y,34),7.2,4.02,.3,rubber,(1,0,0))
for x in [118,162]:
    for z in [126.5,165.5]:
        ring('LM8UU exposed sleeve',(x,42,z),7.5,4.02,3,mat_steel)
        ring('LM8UU dust seal',(x,42,z+(-1.6 if z<150 else 1.6)),7.2,4.02,.3,rubber)

# Surface fasteners on actual printed lands.
for x,y in [(204,14),(216,14),(204,126),(216,126),(14,114),(14,126),(406,114),(406,126)]:
    ring('Knurled brass insert',(x,y,16.25),2.6,1.6,.5,brass)
    screw((x,y,17.4))
for x in [25,95,105,175,185,255]: screw((x,236,141),(0,0,1))
for x in [5,415]:
    for y in [14,70]: screw((x,y,75))
for x in [113,167]: screw((x,24,325))

# Enclosure controls remain on its rear face; no profiles are introduced.
for x in [46,184]:
    for z in [30,128]: screw((x,283,z),(0,1,0))
box('Control panel bezel',(112,282.3,88),(104,.6,58),mat_motor,.4)
box('Rocker bezel',(78,283.5,93),(18,3,25),rubber,1)
box('Red illuminated main rocker',(78,285.2,93),(13,2,19),red,1)
for x, color in [(114,(.02,.8,.08)),(130,(.01,.22,1))]:
    led=make_mat('Status LED '+str(x),color,.1,.2)
    led.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(*color,1)
    led.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=2
    ring('Recessed LED bezel',(x,283,99),3.2,2.2,1.5,mat_motor,(0,1,0))
    cylinder('Status lens',(x,283.4,99),2.1,1,led,(0,1,0))
for x in range(65,170,8): box('Vent louver shadow',(x,282.15,49),(3,.3,14),rubber,.2)
cylinder('PG7 nylon gland',(62,258,24),6,10,rubber,vertices=6)
cylinder('PG7 nylon gland',(82,258,24),6,10,rubber,vertices=6)
wire('PG7 supply cable',[(82,258,24),(82,258,18),(62,258,18)],1.3,rubber)

def microswitch(label,pos):
    x,y,z=pos
    box(label+' body',(x,y,z+3),(13,6,6),rubber,.4)
    box(label+' red plunger',(x+3,y,z+6.6),(2,3,1.2),red,.2)
    wire(label+' hinged lever',[(x-5,y,z+6),(x+6,y,z+8)],.45,mat_steel)
    for dx in [-4,4]: screw((x+dx,y,z+6.4),dia=2)
for label,pos in [('X_MIN',(30,12,16)),('X_MAX',(388,12,16)),('Z_MIN',(110,30,52)),('Z_MAX',(110,30,324)),('Y_MIN',(122,63,149.5)),('Y_MAX',(158,155,149.5))]: microswitch(label,pos)
for label,pos in [('Fork IR',(140,155,150)),('IO IR',(372,175,114.2))]:
    x,y,z=pos; box(label+' PCB',(x,y,z+.5),(9,8,1),mat_io,.1)
    for dx in [-2,2]:
        cylinder(label+' optical dome',(x+dx,y,z+2),1.6,2,rubber)

# All branches share their upstream centreline and terminate inside device connectors.
sys.path.insert(0,str(GEN_DIR))
from asrs_wiring import routes
colors=[(.8,.015,.02),(.012,.015,.02),(.015,.13,.8),(.02,.55,.09),(.9,.65,.015)]
insulation=[make_mat('Silicone '+n,c,0,.4) for n,c in zip(['red','black','blue','green','yellow'],colors)]
seen_segments=set()
for label,points in routes().items():
    chunks=[]; chunk=[]
    for a,b in zip(points,points[1:]):
        key=(tuple(a),tuple(b))
        if key in seen_segments:
            if chunk: chunks.append(chunk); chunk=[]
        else:
            if not chunk: chunk=[a]
            chunk.append(b); seen_segments.add(key)
    if chunk: chunks.append(chunk)
    for i,mat in enumerate(insulation):
        for chunk in chunks:
            wire(label+' conductor '+str(i),[(x,y+(i-2)*1.8,z) for x,y,z in chunk],.8,mat)
    if 'motor' not in label:
        box(label+' terminal connector',points[-1],(5,10,5),white,.4)
# Short braided sleeves at strain reliefs leave the coloured cores visible.
for pos in [(62,258,20),(52,116,23),(140,82,23),(118,17,62),(118,-17,140)]:
    x,y,z=pos
    for i in range(10):
        t=i/9
        wire('Braided strain relief',[(x-4,y-5+t*10,z-1),(x,y-3+t*10,z+2),(x+4,y-1+t*10,z-1)],.25,rubber)

# Warm fine-grained oak laminate: low amplitude avoids toy-like broad grain.
nt=mat_floor.node_tree; n=nt.nodes; l=nt.links
tex=n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=6; tex.inputs['Detail'].default_value=3
coord=n.new('ShaderNodeTexCoord'); mapping=n.new('ShaderNodeVectorMath'); mapping.operation='MULTIPLY'; mapping.inputs[1].default_value=(2,180,4)
l.new(coord.outputs['Generated'],mapping.inputs[0]); l.new(mapping.outputs[0],tex.inputs['Vector'])
ramp=n.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(.24,.15,.075,1); ramp.color_ramp.elements[1].color=(.48,.35,.21,1)
l.new(tex.outputs['Fac'],ramp.inputs[0]); l.new(ramp.outputs[0],n['Principled BSDF'].inputs['Base Color'])
b=n.new('ShaderNodeBump'); b.inputs['Distance'].default_value=.000035; b.inputs['Strength'].default_value=.18
l.new(tex.outputs['Fac'],b.inputs['Height']); l.new(b.outputs[0],n['Principled BSDF'].inputs['Normal'])


# Studio tabletop sitting cleanly below Z=0
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.21, 0.14, -0.0081))
floor = bpy.context.object
floor.dimensions = (4.0, 4.0, 0.016)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
finish(floor, "Studio_Tabletop", mat_floor, "Studio")

# World & 3-point softbox lighting
scene = bpy.context.scene
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.78, 0.82, 0.88, 1.0)
bg.inputs[1].default_value = 0.45

for lname, pos, power, size in [
    ("Key", (-0.35, -0.55, 0.85), 18.0, 0.70),
    ("Fill", (0.85, -0.25, 0.60), 11.0, 0.55),
    ("Rim_Back", (0.25, 0.85, 0.75), 16.0, 0.55),
]:
    ld = bpy.data.lights.new(lname, "AREA")
    ld.energy = power
    ld.color = {"Key": (1.0, 0.84, 0.67), "Fill": (0.65, 0.79, 1.0), "Rim_Back": (0.92, 0.96, 1.0)}[lname]
    ld.shape = "DISK"
    ld.size = size
    lo = bpy.data.objects.new(lname, ld)
    collections["Studio"].objects.link(lo)
    lo.location = pos
    lo.rotation_euler = (Vector((0.21, 0.14, 0.16)) - lo.location).to_track_quat("-Z", "Y").to_euler()

# Configure Cycles GPU (OPTIX/CUDA fallback to CPU)
scene.render.engine = "CYCLES"
scene.cycles.samples = 96
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1120
scene.render.image_settings.file_format = "PNG"

prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in (("OPTIX", "CUDA") if Path("/dev/nvidia0").exists() else ()):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            print(f"[Rev E Blender] Using GPU backend: {backend}")
            break
    except Exception:
        pass

print(f"[Rev E Blender] Rendering on {scene.cycles.device}", flush=True)
RENDER_DIR.mkdir(parents=True, exist_ok=True)
BLEND_OUT.parent.mkdir(parents=True, exist_ok=True)

views = [
    ("asrs_reve_01_hero_front_left", (-0.52, -0.68, 0.56), (0.20, 0.14, 0.16), 0.74),
    ("asrs_reve_02_rear_right_ebox", (1.02, 0.98, 0.66), (0.20, 0.16, 0.18), 0.72),
    ("asrs_reve_03_closeup_fork_pallet", (0.34, 0.16, 0.09), (0.14, 0.12, 0.135), 0.24),
    ("asrs_reve_04_top_layout", (0.21, 0.14, 0.95), (0.21, 0.14, 0.14), 0.62),
]

for vname, pos, target, ortho_scale in views:
    cd = bpy.data.cameras.new(vname)
    cd.type = "PERSP"
    cd.lens = 55 if '03_' not in vname else 60
    cd.dof.use_dof = '01_' in vname or '02_' in vname
    cd.dof.focus_distance = (Vector(target) - Vector(pos)).length
    cd.dof.aperture_fstop = 8.0
    cd.clip_start = 0.001
    co = bpy.data.objects.new(vname, cd)
    collections["Studio"].objects.link(co)
    co.location = pos
    co.rotation_euler = (Vector(target) - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    # Optional targeted re-render after visual QA; default still renders all four.
    selected = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--views=')), '')
    if selected and not any(token in vname for token in selected.split(',')):
        continue
    out_png = RENDER_DIR / f"{vname}.png"
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_png, ARTIFACT_DIR / f"{vname}.png")
    if '01_' in vname:
        shutil.copy2(out_png, ROOT / '03_cad_and_drawings' / 'ASRS_00_3D_Preview_RevE.png')
    print(f"[Rev E Blender] Rendered {out_png.name}")

bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
print(f"[Rev E Blender] Saved {BLEND_OUT.name}")

assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in INPUT_HASHES.items())
(RENDER_DIR / 'reve_render_audit.json').write_text(json.dumps({
    'source_hashes': INPUT_HASHES, 'structural_meshes': len(originals),
    'samples': scene.cycles.samples, 'device': scene.cycles.device,
    'note': 'Source geometry unchanged. Decorative hardware is not certified by the structural OCCT gate.',
    'limitations': [
        'Chain links are concept frames; hinge pins, sockets and physical E2 interchangeability are not certified.',
        'Chain compounds are checked against other assembly parts, not internally between adjacent links.',
        'Full LM8UU bodies, 608ZZ and helical coupler do not fit the existing 8.02 mm bores.',
        'Y belt service pocket is modelled; belt teeth and tension adjustment need physical fit validation.',
        'Louver recesses and T8 grooves are shading details rather than CAD cuts.',
        'New decorative hardware has no OCCT interference or motion certification.'
    ]
}, indent=2))
