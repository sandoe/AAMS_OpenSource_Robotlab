"""Reproducible nominal COTS visualization B-Reps, mm; not manufacturing drawings.
Public GitHub tree searched: adafruit/Adafruit_CAD_Parts main 0be074c1c4855bdb660f1d18809d5897756d6f3c.
No 1334/TCS34725 STEP found. Local models are dimensional interpretations, not vendor CAD.
"""
from build123d import *
from pathlib import Path
import json, math, yaml, hashlib
ROOT=Path(__file__).resolve().parents[1]; C=ROOT/'03_cad_and_drawings/cots'
W=ROOT.parents[2]/'web/public/models/conveyor_v2/cots'; W.mkdir(parents=True,exist_ok=True)
p=yaml.safe_load((ROOT/'_generator/conveyor_v2_params.yaml').read_text())
models={}; instances=[]
def box(x,y,z,a=0,b=0,c=0): return Pos(a,b,c)*Box(x,y,z,align=(Align.CENTER,Align.CENTER,Align.MIN))
def cyl(r,h,z=0,x=0,y=0): return Pos(x,y,z)*Cylinder(r,h,align=(Align.CENTER,Align.CENTER,Align.MIN))
def ring(ro,ri,h,z=0): return cyl(ro,h,z)-cyl(ri,h+2,z-1)
def hexa(af,h,z=0): return Pos(0,0,z)*extrude(RegularPolygon(af/math.sqrt(3),6),amount=h)
def save(n,s,frame='XY centred; Z=0 base; +Z component side',source='Local nominal detailed B-Rep'):
 s=Compound(children=s) if isinstance(s,list) else s
 export_step(s,C/f'cots_{n}.step'); export_stl(s,C/f'cots_{n}.stl',tolerance=.04,angular_tolerance=.25)
 groups=[]
 if n in ['esp32','w5500','tmc2209','lm2596s','tcs34725','wago221','mg996r','lj12a3','nema17']:
  import struct
  records=[]
  for idx,solid in enumerate(s.solids()):
   vertices,triangles=solid.tessellate(.04,.25)
   start=len(records)*3
   color=0xb8bec3
   if n in ['esp32','w5500','tmc2209','lm2596s','tcs34725']:
    color=({'esp32':0x193b32,'w5500':0x205486,'tmc2209':0x8e2436,'lm2596s':0x28598a,'tcs34725':0x654498}[n] if idx==0 else 0x292b30)
    bb=solid.bounding_box();size=bb.size
    if idx>0 and (size.Z>4 or size.X<1 or size.Y<1):color=0xc4b67a
    if n=='esp32' and idx in [3,4]:color=0xc1c7ce
    if n=='esp32' and size.X>40 and size.Y>20 and size.Z<2:color=0x193b32
    if n=='tmc2209' and bb.min.Z>=2.8:color=0x323d49
   elif n=='wago221':color=0xd0d5d8 if idx==0 else 0xb97e44 if idx==1 else 0xf78413
   elif n=='mg996r':color=0x353639 if idx<5 else 0xc3b27e
   elif n=='lj12a3':color=0xc48d34 if idx==1 else 0x22252a if idx>=63 else 0xbac0c3
   elif n=='nema17':color=0x61656b if idx==0 else 0xcbd0d5
   for tri in triangles:
    a,b,c=[vertices[i] for i in tri];normal=(b-a).cross(c-a)
    if normal.length>1e-12:normal=normal.normalized()
    records.append(struct.pack('<12fH',*normal,*a,*b,*c,0))
   groups.append({'start':start,'count':len(records)*3-start,'color':color})
  data=b'AAMS nominal COTS visualization'.ljust(80,b' ')+struct.pack('<I',len(records))+b''.join(records)
  (C/f'cots_{n}.stl').write_bytes(data)
 (W/f'cots_{n}.stl').write_bytes((C/f'cots_{n}.stl').read_bytes())
 b=s.bounding_box(); models[n]={'file':f'cots_{n}.stl','frame':frame,'source':source,'bbox_min':list(b.min),'bbox_max':list(b.max),'faces':len(s.faces()),'color_regions':groups,'revision':hashlib.sha256((W/f'cots_{n}.stl').read_bytes()).hexdigest()[:12]}
 print(n,len(s.faces()),flush=True)
def place(n,pos,rot=(0,0,0),group='gantry_elec',fast=False):
 instances.append(dict(model=n,position=pos,rotation_deg=list(rot),group=group,isFastener=fast))
def fetched(pattern): return import_step(next(C.glob(pattern)))
# Distinct races, recessed shields and chamfered ring edges.
a=[]
for ro,ri in [(11,9.3),(5.5,4)]:
 s=ring(ro,ri,7)
 s=chamfer(s.edges().filter_by(GeomType.CIRCLE),length=.18)
 a.append(s)
for z in [.3,6.45]: a.append(ring(9.2,5.6,.25,z))
save('608zz',a)
for x,y in [(0,-30.7),(0,21.7),(480,-21.7),(480,21.7)]:place('608zz',[x,y-3.5,92],[-90,0,0],'bearings_axes')
for n,pat in [('m4x10','*iso4762-m4x10*.step'),('m3x10','*iso4762-m3x10*.step'),('m3x20','*iso4762-m3x20*.step'),('nema17','*nema-nema17-40*.step')]:
 save(n,fetched(pat),'Screws: head seat Z=0, shaft -Z; NEMA: mounting face Z=0, shaft +Z', 'Existing cots_search_and_fetch_part STEP')
place('nema17',[2,-13,28.28],[90,0,0],'motor_mount')
# DIN125 1.6 mm and ISO7040 style locking collar.
save('washer_m8',ring(8,4.2,1.6)); save('nyloc_m8',[hexa(13,5.5)-cyl(4,9),ring(6.3,4,2.5,5.5)])
save('axle_m8x130',(hexa(13,5.3)-cyl(0.01,.01))+cyl(4,130,-130),'Head seat Z=0; shaft -Z','Local ISO4014 nominal unthreaded-shank visualization')
for x in [0,480]:
 place('axle_m8x130',[x,-57.6,92],[90,0,0],'bearings_axes',True)
 for y in [-57.6,56]:place('washer_m8',[x,y,92],[-90,0,0],'bearings_axes',True)
 place('nyloc_m8',[x,57.6,92],[-90,0,0],'bearings_axes',True)
# Toothed pulley: 20 axial grooves, two radial grub screw bores.
s=ring(6.112,2.5,7,5)
for i in range(20):
 t=2*math.pi*i/20; s-=cyl(.75,7.2,4.9,6.112*math.cos(t),6.112*math.sin(t))
s+=ring(8,2.5,1,4);s+=ring(8,2.5,1,12);s+=ring(6,2.5,4)
for ang in [0,90]: s-=Rot(0,0,ang)*Pos(4,0,2)*Rot(0,90,0)*Cylinder(1.25,8)
save('gt2_20t',s);place('gt2_20t',[2,-20,28.28],[90,0,0],'motor_mount')
# MG996R: detailed shell seams, mounting holes, gear boss, spline, grommet.
a=[box(40.7,19.7,25.2),box(40.5,19.5,14.7,c=25.4),box(40.7,19.7,2,c=40.3)]
ears=box(54,19.7,2.6,c=25.2)
for x in [-24.25,24.25]:
 for y in [-5,5]:ears-=cyl(1.65,4,24.5,x,y)
a += [ears,cyl(6.5,4,42.3,10),cyl(3,3,46.3,10),box(4,7,5,-21,0,5)]
for i in range(25): a.append(Pos(10,0,0)*Rot(0,0,i*360/25)*box(.35,.5,2.5,3,0,46.3))
save('mg996r',a);place('mg996r',[312,74.2,65.5])
s=ring(12.5,1.6,3)-cyl(3,1.3,1.7)
for x,y in [(7,0),(-7,0),(0,7),(0,-7)]:s-=cyl(1.25,4,-.5,x,y)
save('horn25t',s);place('horn25t',[322,74.2,114])
s=box(10,10,3);s=chamfer(s.edges().filter_by(Axis.X).sort_by(Axis.Z)[:2],length=1.2);s+=box(6,6,1.5,c=3);s-=cyl(1.65,6,-.5)
save('tnut_m4',s)
# LJ12: annular thread crests are display approximation (not helical manufacturing thread).
a=[cyl(5.65,60),cyl(6,.7)]
for i in range(59):a.append(ring(6,5.65,.35,i+.65))
for z in [0,14.8]:a.append(hexa(19,4,z)-cyl(6.05,4,z))
a += [cyl(5.8,2,60),cyl(2,1,62),cyl(3.2,15,62),cyl(2.5,10,77)]
save('lj12a3',a);place('lj12a3',[222,0,145.2])
# Electronics: perforated PCB, headers, packages and connector cavities.
def pcb(l,w):
 s=box(l,w,1.6)
 for x in [-l/2+2.54,l/2-2.54]:
  for y in [-w/2+2.54,w/2-2.54]:s-=cyl(1.3,2,-.2,x,y)
 return s
def headers(count,xs,ys,z=0):
 a=[]
 for x in xs:
  for y in ys:
   a += [box(2.3,2.3,2.4,x,y,1.6),box(.64,.64,6,x,y,z)]
 return a
def chip(l,w,x,y,pins=0):
 a=[box(l,w,1.2,x,y,1.6)]
 for i in range(pins//4):
  t=(i-(pins//4-1)/2)*.5
  for sg in [-1,1]:a += [box(.25,1,.15,x+t,y+sg*(w/2+.3),1.6),box(1,.25,.15,x+sg*(l/2+.3),y+t,1.6)]
 return a
def usb(x,y):return box(6,8,2.8,x,y,1.6)-box(5.2,8,2,x,y-.5,2)
def module(n,l,w,detail):save(n,[pcb(l,w)]+detail)
module('esp32',51.9,28.7,[box(18,16,2.6,10,0,1.6),usb(-23,0)]+chip(5,5,-12,0,28)+headers(15,[(i-7)*2.54 for i in range(15)],[-12.7,12.7])+[box(3,4,1.5,-19,y,1.6) for y in [-8,8]]+[cyl(1,1,3.1,-19,y) for y in [-8,8]])
jack=box(21,16,13,16,0,1.6)-box(13,12,8,21,0,3.5)
module('w5500',55.4,28.4,[jack,box(6,3,2,-5,9,1.6)]+chip(7,7,-4,0,48)+headers(5,[-24,-21.46],[(i-2)*2.54 for i in range(5)]))
module('tmc2209',20.7,15.9,chip(5,5,0,0,28)+headers(8,[(i-3.5)*2.54 for i in range(8)],[-6.35,6.35])+[cyl(1.7,1.5,1.6,7,0),box(9,9,1,0,0,2.8)]+[box(.65,9,4,i,0,3.8) for i in [-4,-2,0,2,4]])
ind=ring(5.4,2.6,5,1.6).moved(Location((-1,0,0)))
module('lm2596s',43.6,21.4,[ind,cyl(4,9,1.6,-15,0),cyl(4,9,1.6,15,0),box(6,5,3,7,5,1.6),cyl(1.4,1,4.6,7,5)]+chip(10,5,3,-6,20))
s=box(30.4,21.4,7)
for x in [-12,-6,0,6,12]:s-=Pos(x,0,3)*Rot(90,0,0)*Cylinder(1.8,24)
a=[s,box(27,3,1,0,0,3)]
for x in [-12,-6,0,6,12]:a += [box(4.5,13,2,x,0,8),Pos(x,-6,7)*Rot(0,90,0)*Cylinder(1.2,4.6)]
save('wago221',a)
module('tcs34725',20.32,20.32,chip(2.4,2.4,0,0,8)+[box(2,1.5,1.2,0,-4,1.6)]+[box(1,.6,.4,x,y,1.6) for x in [-5,5] for y in [-3,0,3]])
place('tcs34725',[198,0,149.2],[180,0,0])
for n,key in [('esp32','esp32_30pin'),('w5500','w5500_ethernet'),('tmc2209','tmc2209'),('lm2596s','lm2596s'),('wago221','wago_221_415')]:
 d=p['cots_components'][key]
 for q in d.get('placements',[d.get('placement')]):place(n,[sum(q['x_range_mm'])/2,q['y_centre_mm'],q['z0_mm']])
# Public FreeCAD-library CAD, pinned for reproducibility. ESP32 headers remounted
# component-side (pins start at PCB underside); duplicate board solid omitted.
upstream='https://github.com/FreeCAD/FreeCAD-library/tree/abe9eaf5243196137c68b25dda740b30dae6a423'
a=[]
for i,t in enumerate(import_step(C/'upstream_esp32.step').solids()):
 if i==40:continue
 if i==4:t=Pos(.9,0,0)*t  # USB shell inset to stay inside the SSOT nest
 bb=t.bounding_box()
 if bb.min.Z<0:
  t=Pos(0,0,4.1 if bb.size.X>2 else 8.5)*t
 a.append(Pos(-25.75,-14.15,0)*t)
save('esp32',a,source=upstream+'/Computing/SingleBoardComputers/ESP32/ESP32_DOIT_DevKit_v1 (header orientation adapted)')
save('lm2596s',Pos(-21.6,-10.5,0)*import_step(C/'upstream_lm2596s.step'),source=upstream+'/Electrical%20Parts/DCDC/LM2596S_Buck_Module_43x21')
# Remaining ISO fasteners (18 pieces): nuts ISO 4032 (chamfered hex, bore = nominal thread dia, no overlap with the screw shank),
# washer ISO 7089 M3 (7.0 OD x 3.2 ID x 0.5) and ISO 4762 M2.5x6. Frame: base Z=0, +Z toward the head side.
def nut(af,h,d):
 e=af/math.sqrt(3);s=hexa(af,h)&chamfer(cyl(e,h).edges().filter_by(GeomType.CIRCLE),length=e-.475*af)
 return s-cyl(d/2,h+2,-1)
src='Local nominal ISO dimensions (B-Rep)'
save('nut_m4',nut(7.0,3.2,4.0),'Nut base Z=0, +Z up; corners on local X',src)
save('nut_m3',nut(5.5,2.4,3.0),'Nut base Z=0, +Z up; corners on local X',src)
save('nut_m25',nut(5.0,2.0,2.5),'Nut base Z=0, +Z up; corners on local X',src)
save('washer_m3',ring(3.5,1.6,.5),'Washer base Z=0, +Z up',src)
save('washer_m3_din9021',ring(4.5,1.6,.8),'DIN 9021 M3 fender washer base Z=0, +Z up',src)
save('m25x6',(cyl(2.25,2.5)-cyl(1.0,1.3,1.2))+cyl(1.25,6,-6),'Screw: head seat Z=0, shaft -Z',src)
# M4 nuts: captive in V2_03L/R pull-screw pockets (x 469.3..472.6, y = -/+46, z = 92); hex corners along Y.
for y in [-46,46]:place('nut_m4',[469.3,y,92],[0,90,30],'frame_base',True)
# M3 nuts: 4 sprocket-clamp pockets (V2_04A/V2_05A, seat Y=-7.8, nut Y -10.2..-7.8, flats radial) + 4 e-box lid posts (nut Z 24.7..27.1).
for x,z in [(11.455,103.455),(-11.455,80.545),(491.455,103.455),(468.545,80.545)]:place('nut_m3',[x,-7.8,z],[90,0,15],'bearings_axes',True)
for x in [140.4,289.6]:
 for y in [-18,18]:place('nut_m3',[x,y,24.7],[0,0,30],'gantry_elec',True)
# M3 washers: 4x ISO 7089 under sprocket-clamp M3x20 heads (seat Y=+7.8, head Y=+8.3) + 4x DIN 9021 M3 under NEMA17 M3x10 heads (seat Y=-18.5, head Y=-19.3)
for x,z in [(11.455,103.455),(-11.455,80.545),(491.455,103.455),(468.545,80.545)]:place('washer_m3',[x,7.8,z],[-90,0,0],'bearings_axes',True)
for x in [-13.5,17.5]:
 for z in [12.78,43.78]:place('washer_m3_din9021',[x,-18.5,z],[90,0,0],'motor_mount',True)
# M2.5 captive nuts below the TCS34725 PCB (Z 145.6..147.6)
for x in [190.38,205.62]:place('nut_m25',[x,7.62,145.6],[0,0,0],'gantry_elec',True)
# Euler XYZ to map screw local -Z onto schedule axis.
def rotation(axis):return {(0,0,-1):(0,0,0),(0,0,1):(180,0,0),(0,1,0):(90,0,0),(0,-1,0):(-90,0,0),(1,0,0):(0,-90,0)}[tuple(axis)]
for row in p['fastener_schedule']:
 n={'M4x10':'m4x10','M3x10':'m3x10','M3x20':'m3x20','M2.5x6':'m25x6'}.get(row['id'])
 if not n:continue
 for q in row['positions_mm']:
  group='motor_mount' if q['use'] in ['NEMA17','motor_bracket','guard'] else 'gantry_elec' if q['use'] in ['servo_flange','lid','horn','ebox_ear','gantry','diverter_chute','TCS'] else 'frame_base'
  place(n,q['origin'],rotation(q['axis']),group,True)
  if n=='m4x10' and q['use']!='tension_pull':
   # collar top at rail-face depth .3; local top Z=4.5 toward head.
   axis=q['axis'];o=q['origin']; depth=5.4 if q['use']=='deck' else 5.3 if q['use']=='guard' else 5.2
   pos=[o[i]+axis[i]*(depth+4.8) for i in range(3)]
   place('tnut_m4',pos,rotation(axis),group,True)
# Belt pitch path: convex hull of exact 20T and 60T pitch circles.
from scipy.spatial import ConvexHull
import numpy as np
points=np.array([(cx+r*math.cos(t),cy+r*math.sin(t)) for cx,cy,r in [(2,28.28,20/math.pi),(0,92,60/math.pi)] for t in np.linspace(0,2*math.pi,720,endpoint=False)])
v=points[ConvexHull(points).vertices]; delta=np.roll(v,-1,axis=0)-v; lengths=np.linalg.norm(delta,axis=1); cumulative=np.r_[0,np.cumsum(lengths)]; perimeter=float(cumulative[-1])
def sample(d):
 j=min(len(v)-1,int(np.searchsorted(cumulative,d,side='right')-1)); tangent=delta[j]/lengths[j]; return v[j]+tangent*(d-cumulative[j]),np.array([tangent[1],-tangent[0]])
def contour(offset):return [tuple(pt+normal*offset) for pt,normal in [sample(d) for d in np.linspace(0,perimeter,900,endpoint=False)]]
outer=extrude(Polygon(*contour(1.0),align=None),amount=6)
inner=extrude(Polygon(*contour(.25),align=None),amount=6)
belt=outer-inner
teeth=[]
for i in range(105):
 pt,n=sample(i*perimeter/105);t=np.array([-n[1],n[0]])
 poly=[tuple(pt+t*a+n*b) for a,b in [(-.72,.28),(.72,.28),(.48,-.5),(-.48,-.5)]]
 teeth.append(extrude(Polygon(*poly,align=None),amount=6))
belt=Compound(children=[belt]+teeth)
belt=Pos(0,-25.45,0)*Rot(90,0,0)*belt
save('gt2_210',belt,'World-aligned belt: centres XZ (2,28.28),(0,92); Y=-28.45 centre')
place('gt2_210',[0,0,0],group='motor_mount')
manifest={'units':'mm','euler_order':'XYZ','rotation_units':'degrees','world_frame':'X conveyor length; Y transverse; Z up, before viewer assembly offset -240X','models':models,'instances':instances,'belt_pitch_path_length_mm':perimeter,'belt_tooth_count':105,'limitations':['Nominal locally constructed visualization CAD, not supplier-certified models.','See collision_audit_v2.json for measured world-space printed-part intersections.','LJ12 thread crests are annular approximation.','Electronics header solder tails trimmed flush to PCB underside to fit the solid SSOT nests.']}
(W/'cots_manifest_v2.json').write_text(json.dumps(manifest,indent=2));(C/'cots_manifest_v2.json').write_text(json.dumps(manifest,indent=2))
