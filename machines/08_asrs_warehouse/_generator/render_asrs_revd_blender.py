"""Rev D: only the 69 SHA-256 verified STEP meshes, unchanged coordinates.
Run with --convert under build123d, then with Blender 5.3.0.
Studio floor, lights and cameras are presentation only.
"""
import json, hashlib, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'03_cad_and_drawings'
CACHE=Path('/tmp/asrs_revd_blender_meshes')
source=json.loads((OUT/'step/revd_scene.json').read_text())
gate=json.loads((ROOT/'_generator/revd_connectivity_report.json').read_text())
assert gate['passed'] and len(source)==69
for e in source:
    assert hashlib.sha256((OUT/'step'/e['file']).read_bytes()).hexdigest()==gate['files'][e['file']], e['name']
if '--convert' in sys.argv:
    import build123d as bd
    CACHE.mkdir(exist_ok=True)
    for e in source:
        shape=bd.import_step(str(OUT/'step'/e['file']))
        bd.export_stl(shape,str(CACHE/(e['name']+'.stl')),tolerance=.025,angular_tolerance=.06)
        bb=shape.bounding_box(); e['bounds']=[list(bb.min),list(bb.max)]
        e['sha256']=gate['files'][e['file']]
    (CACHE/'manifest.json').write_text(json.dumps(source,indent=2))
    print('Verified and converted 69 STEP meshes')
    sys.exit(0)
import bpy, math, os
from mathutils import Vector
S=.001
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
collections={}
for name in ('Base_Frame','Crane_XZ','Fork_Y','Rack_4Post','IO_Station','Motors_Electronics','Endstops_Chains','Studio'):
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
    if metal:
        for socket in ('Anisotropic IOR Level','Anisotropic'):
            if socket in p.inputs: p.inputs[socket].default_value=.35; break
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
manifest=json.loads((CACHE/'manifest.json').read_text())
assert [e['name'] for e in manifest]==[e['name'] for e in source]
for e in manifest:
    name=e['name']; mat,col=navy,'Crane_XZ'
    if name.startswith(('Base_','Crane_post','Xrail')): mat,col=alu,'Base_Frame'
    elif name.startswith(('Rack_post','Rack_beam')): mat,col=alu,'Rack_4Post'
    elif name.startswith('Shelf'): mat,col=navy,'Rack_4Post'
    elif name=='Mast': mat,col=alu,'Crane_XZ'
    elif name.startswith(('MGN','T8','Z_coupler')): mat,col=chrome,'Fork_Y' if name.endswith('_Y') else 'Crane_XZ'
    elif name in ('Z_NEMA17','Pancake_Y','X_NEMA17'): mat,col=black,'Motors_Electronics'
    elif name.startswith(('ASRS_13','ASRS_14','Electronics_L')): mat,col=gray,'Motors_Electronics'
    elif 'chain' in name: mat,col=purple,'Endstops_Chains'
    elif name.startswith('Flange_') or name in ('X_MIN','X_MAX','Y_MIN','Y_MAX','Z_MIN','Z_MAX'): mat,col=red,'Endstops_Chains'
    elif name=='IO': mat,col=green,'IO_Station'
    elif name=='ASRS_10': mat,col=cream,'Fork_Y'
    elif name=='CONV_12': mat,col=blue,'Fork_Y'
    elif name in ('ASRS_04','Y_motor_mount','Y_pinion_16T'): mat,col=navy if name!='Y_pinion_16T' else chrome,'Fork_Y'
    o=mesh(name,mat,col)
    o['STEP_source']=e['file']; o['STEP_sha256']=e['sha256']
    # Bevel shader only; no extra solids or geometry displacement.
    nodes=mat.node_tree.nodes
    if not nodes.get('CAD edge highlights'):
        bevel=nodes.new('ShaderNodeBevel'); bevel.name='CAD edge highlights'; bevel.inputs['Radius'].default_value=.00015; bevel.samples=3
        mat.node_tree.links.new(bevel.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal'])
# Bright neutral tabletop, three softboxes.
box('Studio tabletop',(230,130,-8.1),(6000,6000,16),white,'Studio',3)
scene=bpy.context.scene; scene.world.color=(.3,.3,.3); scene.world.use_nodes=True; scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.7,.76,.85,1); scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
for name,pos,power,size in [('Key',(-.3,-.4,.85),13,.65),('Fill',(.8,-.1,.55),9,.5),('Rim',(.3,.65,.8),17,.45)]:
    d=bpy.data.lights.new(name,'AREA'); d.energy=power; d.shape='DISK'; d.size=size; o=bpy.data.objects.new(name,d); collections['Studio'].objects.link(o); o.location=pos; o.rotation_euler=(Vector((.22,.13,.15))-o.location).to_track_quat('-Z','Y').to_euler()
cameras=[]
for name,pos,target,scale in [('01_hero_front_left',(-.65,-.85,.65),(.23,.13,.17),.93),('02_hero_front_right_ebox',(1,-.75,.65),(.23,.13,.17),.93),('03_closeup_fork_rack_beam',(.38,-.20,.245),(.16,.165,.176),.225),('04_top_layout',(.64,-.25,1.08),(.24,.13,.18),1.1)]:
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
scene['CAD_source']='revd_scene.json: 69 SHA-256 verified STEP parts, unchanged world coordinates'
scene['Visual_supplements']='None. Only Studio floor, lights and cameras are non-CAD.'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=.85; area.spaces.active.region_3d.view_location=(.22,.13,.17); area.spaces.active.clip_start=.001
(OUT/'blender').mkdir(exist_ok=True); (OUT/'renders').mkdir(exist_ok=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'blender/AAMS_ASRS_Warehouse_RevD.blend'))
for camera in cameras:
    if os.environ.get('ASRS_CAMERAS') and camera.name[:2] not in os.environ['ASRS_CAMERAS'].split(','): continue
    scene.camera=camera; scene.render.filepath=str(OUT/'renders'/('asrs_revd_'+camera.name+'.png')); bpy.ops.render.render(write_still=True)
print('ASRS COMPLETE',len(manifest),'source meshes; selected renders complete')
