"""Self-contained Rev C studio scene. Run STEP helper first, then Blender -b --python this_file.
CAD meshes retain millimetre world coordinates; scene uses metres.
Supplemental hardware is illustrative, not manufacturing geometry.
"""
import bpy, json, math, os
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'03_cad_and_drawings'
CACHE=Path('/tmp/asrs_blender_meshes')
S=.001
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
collections={}
for name in ('Frame_2020','Crane_XZ','Fork_Y','Rack_and_IO','Pallets_Pucks','Motors_Electronics','Endstops_Chains','Studio'):
    c=bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); collections[name]=c

def finish(o,name,mat,col):
    o.name=name
    for c in list(o.users_collection): c.objects.unlink(o)
    collections[col].objects.link(o)
    if mat: o.data.materials.append(mat)
    return o

def material(name,color,metal=0,rough=.3,texture=False):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    n=m.node_tree.nodes; p=n.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*color,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough
    if texture:
        tex=n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=1800
        bump=n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.12; bump.inputs['Distance'].default_value=.000035
        m.node_tree.links.new(tex.outputs['Fac'],bump.inputs['Height']); m.node_tree.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return m
alu=material('Brushed aluminium',(.57,.63,.69),.82,.29,True)
chrome=material('Machined chrome',(.55,.62,.7),.9,.2)
navy=material('AAMS navy PETG',(.018,.055,.13),0,.28,True)
gray=material('Graphite PETG',(.16,.19,.23),0,.35,True)
black=material('NEMA matte black',(.018,.022,.028),.2,.36)
cream=material('Cream yellow pallets',(.92,.68,.22),0,.3,True)
red=material('Signal red',(.8,.018,.025),0,.28)
green=material('Station green',(.025,.43,.12),0,.3)
blue=material('Puck blue',(.025,.16,.8),0,.25)
purple=material('Igus purple',(.32,.035,.56),0,.32)
white=material('Studio porcelain',(.75,.78,.8),0,.58)

def box(name,loc,size,mat,col,bevel=.6):
    bpy.ops.mesh.primitive_cube_add(size=1,location=Vector(loc)*S); o=bpy.context.object; o.dimensions=Vector(size)*S; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=o.modifiers.new('Soft manufactured edges','BEVEL'); b.width=bevel*S; b.segments=3
        o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return finish(o,name,mat,col)
def cyl(name,loc,r,h,mat,col,axis='Z'):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r*S,depth=h*S,location=Vector(loc)*S)
    o=bpy.context.object
    if axis=='X': o.rotation_euler[1]=math.pi/2
    if axis=='Y': o.rotation_euler[0]=math.pi/2
    return finish(o,name,mat,col)
def mesh(name,mat,col,offset=(0,0,0)):
    bpy.ops.wm.stl_import(filepath=str(CACHE/(name+'.stl')))
    o=bpy.context.object; o.scale=(S,)*3; o.location=Vector(offset)*S
    return finish(o,name,mat,col)
manifest=json.loads((CACHE/'manifest.json').read_text()); params=json.loads((CACHE/'params.json').read_text())
objects={}
for e in manifest:
    name=e['name']
    if e.get('supplemental'): continue
    mat,col=navy,'Crane_XZ'
    if name.startswith(('Xrail','Post')) or name=='Mast': mat,col=alu,'Frame_2020' if name!='Mast' else 'Crane_XZ'
    elif name.startswith(('MGN','T8','Z_coupler')): mat,col=chrome,'Crane_XZ'
    elif name in ('Z_NEMA17','Pancake_Y'): mat,col=black,'Motors_Electronics'
    elif name.startswith('Shelf'): mat,col=navy,'Rack_and_IO'
    elif name=='IO': mat,col=green,'Rack_and_IO'
    elif name.startswith(('ASRS_13','ASRS_14')): mat,col=gray,'Motors_Electronics'
    elif name in params['endstops']: mat,col=red,'Endstops_Chains'
    elif name=='ASRS_10': mat,col=cream,'Pallets_Pucks'
    elif name=='CONV_12': mat,col=blue,'Pallets_Pucks'
    elif name=='ASRS_04': mat,col=gray,'Fork_Y'
    objects[name]=mesh(name,mat,col)
# Actual pallet geometry reused: five rack loads + one I/O load, in addition to fork load.
for i,(x,y,z) in enumerate(((96,216,95),(240,216,95),(96,216,170),(240,216,245),(168,216,245),(345,56,114.2))):
    mesh('ASRS_10',cream,'Pallets_Pucks',(x-160,y-136,z-169))
    mesh('CONV_12',(red,green,blue)[i%3],'Pallets_Pucks',(x-160,y-136,z-169))
# Bridging supports connect the offset mast to the front X guides.
for z in (26,334):
    box('Offset mast carriage bridge',(112,85,z),(54,110,12),navy,'Crane_XZ')
for z in (0,328): mesh('ASRS_01' if z==0 else 'ASRS_02',navy,'Crane_XZ',(112,54,z))
for x in (90,134):
    for z in (10,350): cyl('V wheel',(x,55,z),10,8,black,'Crane_XZ','Y')
box('MGN12H Z bearing block',(112,142,163),(27,12,45),chrome,'Crane_XZ')
box('MGN12H Y bearing block',(133,136,138),(10,45,27),chrome,'Fork_Y')
# Three motors with silver mounting flanges, shafts and socket screws.
box('X NEMA17',(-21,40,41),(42,42,42),black,'Motors_Electronics')
for name,center,size,axis in [('X',(-21,40,64),(42,42,4),'Z'),('Z',(112,146,44),(42,42,4),'Z'),('Pancake Y',(90,136,158),(4,42,42),'X')]:
    box(name+' silver flange',center,size,alu,'Motors_Electronics')
    for a in (-15.5,15.5):
        for b in (-15.5,15.5):
            c=(center[0]+a,center[1]+b,center[2]+2.5) if axis=='Z' else (center[0]+2.5,center[1]+a,center[2]+b)
            cyl(name+' mounting bolt',c,2,2,chrome,'Motors_Electronics',axis)
# Installed rack is X=127, Z=144; YAML pinion coordinates are stale relative to STEP.
# Illustrative shaft and 16T wheel aligned with the actual installed side rack.
p=(127,136,154)
cyl('Pancake Y drive shaft',(109,136,154),2.5,38,chrome,'Fork_Y','X')
cyl('Y 16T pinion hub',p,8,6,chrome,'Fork_Y','X')
for i in range(16):
    a=i*math.tau/16; o=box('Pinion tooth %02d'%i,(p[0],p[1]+9*math.sin(a),p[2]+9*math.cos(a)),(6,2,2.4),chrome,'Fork_Y',.15); o.rotation_euler[0]=-a
# Fine single-start T8x2 helix, 2 mm pitch.
curve=bpy.data.curves.new('T8x2 thread','CURVE'); curve.dimensions='3D'; curve.bevel_depth=.0003; curve.bevel_resolution=2
spline=curve.splines.new('POLY'); count=235*16; spline.points.add(count-1)
for i,v in enumerate(spline.points):
    z=77.5+i/16; a=(z-77.5)*math.pi; v.co=((112+4.05*math.cos(a))*S,(146+4.05*math.sin(a))*S,z*S,1)
o=bpy.data.objects.new('T8x2 single start 2mm pitch',curve); collections['Crane_XZ'].objects.link(o); curve.materials.append(chrome)
# Hollow purple chain links along straight runs and R18 return bends.
def chain(name,points):
    for i,(x,y,z,a) in enumerate(points):
        for side in (-1,1):
            o=box(name+' link side',(x,y+side*7,z),(7,2,9),purple,'Endstops_Chains',.5); o.rotation_euler[1]=a
        for dz in (-4,4): box(name+' link crossbar',(x,y,z+dz),(6,16,2),purple,'Endstops_Chains',.3)
pts=[(x,16,24,0) for x in range(24,170,8)]+[(170+18*math.sin(a),16,42-18*math.cos(a),-a) for a in [i*math.pi/8 for i in range(9)]]+[(x,16,60,0) for x in range(162,106,-8)]
chain('X E2 micro',pts)
chain('Z E2 micro',[(85,113,z,math.pi/2) for z in range(60,225,8)]+[(67+18*math.cos(a),113,225+18*math.sin(a),a) for a in [i*math.pi/8 for i in range(9)]]+[(49,113,z,math.pi/2) for z in range(217,165,-8)])
for name,spec in params['endstops'].items():
    x,y,z=spec['center_mm']; box(name+' steel lever',(x,y,z+4),(17,2,1),chrome,'Endstops_Chains',.1)
# Aluminium slot accents on simplified STEP rails.
for z in (10,350): box('2020 longitudinal slot',(210,29.9,z),(418,.3,3),black,'Frame_2020',0)
for x,y in ((10,40),(410,40),(10,235),(410,235),(112,120)):
    box('2020 vertical slot',(x,y-10.1,180),(3,.3,295),black,'Frame_2020',0)
for y in (105,130,155): cyl('Electronics cable gland',(524,y,20),4,7,black,'Motors_Electronics','X')
# Bright neutral tabletop, three softboxes.
box('Studio tabletop',(230,130,-9),(6000,6000,16),white,'Studio',3)
scene=bpy.context.scene; scene.world.color=(.3,.3,.3); scene.world.use_nodes=True; scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.7,.76,.85,1); scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
for name,pos,power,size in [('Key',(-.3,-.4,.85),13,.65),('Fill',(.8,-.1,.55),9,.5),('Rim',(.3,.65,.8),17,.45)]:
    d=bpy.data.lights.new(name,'AREA'); d.energy=power; d.shape='DISK'; d.size=size; o=bpy.data.objects.new(name,d); collections['Studio'].objects.link(o); o.location=pos; o.rotation_euler=(Vector((.22,.13,.15))-o.location).to_track_quat('-Z','Y').to_euler()
cameras=[]
for name,pos,target,scale in [('01_hero_front_left',(-.65,-.85,.65),(.23,.13,.17),.93),('02_hero_front_right_ebox',(1,-.75,.65),(.23,.13,.17),.93),('03_closeup_fork_pallet_puck',(.40,-.48,.28),(.14,.139,.164),.30),('04_top_layout',(.64,-.25,1.08),(.24,.13,.18),1.1)]:
    d=bpy.data.cameras.new(name); d.type='ORTHO'; d.ortho_scale=scale; d.lens=50; d.clip_start=.001
    o=bpy.data.objects.new(name,d); collections['Studio'].objects.link(o); o.location=pos; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler(); cameras.append(o)
scene.render.engine='CYCLES'; scene.cycles.samples=48; scene.cycles.use_denoising=True
prefs=bpy.context.preferences.addons['cycles'].preferences
for backend in ('OPTIX','CUDA'):
    try:
        prefs.compute_device_type=backend; prefs.get_devices()
        if any(d.type==backend for d in prefs.devices):
            for d in prefs.devices: d.use=d.type==backend
            scene.cycles.device='GPU'; break
    except Exception: pass
scene.render.resolution_x=1600; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'; scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=-.6
scene.camera=cameras[0]
scene['CAD_source']='revc_scene.json: all 40 installed STEP parts, unchanged world coordinates'
scene['Visual_supplements']='Illustrative motors, pinion, carriages, chains; not collision-certified'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=.85; area.spaces.active.region_3d.view_location=(.22,.13,.17); area.spaces.active.clip_start=.001
(OUT/'blender').mkdir(exist_ok=True); (OUT/'renders').mkdir(exist_ok=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'blender/AAMS_ASRS_Warehouse_RevC.blend'))
for camera in cameras:
    if os.environ.get('ASRS_CAMERAS') and camera.name[:2] not in os.environ['ASRS_CAMERAS'].split(','): continue
    scene.camera=camera; scene.render.filepath=str(OUT/'renders'/('asrs_revc_'+camera.name+'.png')); bpy.ops.render.render(write_still=True)
print('ASRS COMPLETE',len(manifest),'source meshes; selected renders complete')
