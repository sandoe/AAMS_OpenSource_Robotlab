#!/usr/bin/env python3
"""Independent export verification. Writes no artifacts; stdout is the report.
No generator execution, no blanket contact exclusions, no swallowed Boolean errors.
COTS reconstructed from generator are explicitly envelopes, never certified vendor solids.
Exit 1 means measured failures OR incomplete required coverage. Units mm, mm², mm³.
"""
import sys
sys.dont_write_bytecode = True
import ast
import hashlib
import json
import math
from pathlib import Path
from collections import Counter
import numpy as np
import trimesh
import yaml
from build123d import Compound, Axis, Location, Matrix, Plane, Pos, Rot, Solid, Face, Wire, Vector, import_step
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OLD = ROOT.parent / '_generator'
sys.path.insert(0, str(HERE))
import generate_conveyor_v2_cad as gen
from v2_cad_lib import bx, cyl, prism
P = yaml.safe_load((HERE/'conveyor_v2_params.yaml').read_text())
META = json.loads((HERE/'assembly_transforms_v2.json').read_text())['parts']
COUNT = Counter()
EPS = 1e-7  # numeric detection floor, NOT a design allowance

def emit(status, label, detail=''):
    COUNT[status] += 1
    print(f'{status} | {label} | {detail}', flush=True)

def check(ok, label, detail=''):
    emit('PASS' if ok else 'FAIL', label, detail)

_BOUNDS = {}
def bounds(s):
    k=id(s)
    if k not in _BOUNDS:
        b=s.bounding_box()
        _BOUNDS[k]=(s,np.array([[b.min.X,b.min.Y,b.min.Z],[b.max.X,b.max.Y,b.max.Z]]))
    return _BOUNDS[k][1]

def common(a,b):
    ba,bb = bounds(a),bounds(b)
    if np.any(ba[1] < bb[0]) or np.any(bb[1] < ba[0]):
        return 0.0
    op = BRepAlgoAPI_Common(a.wrapped,b.wrapped)
    op.Build()
    if not op.IsDone():
        raise RuntimeError('OCCT common failed')
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(),props)
    return abs(props.Mass())

def pair(a,sa,b,sb):
    try:
        v = common(sa,sb)
        if v > EPS:
            emit('FAIL',f'CLASH {a} / {b}',f'{v:.9f} mm³')
        return v
    except Exception as e:
        emit('ERROR',f'Boolean {a} / {b}',repr(e))
        return float('inf')

def matrix(items,label):
    hits=0
    for i,(a,sa) in enumerate(items):
        for b,sb in items[i+1:]:
            hits += pair(a,sa,b,sb)>EPS
    check(bool(items) and hits==0,label,f'{len(items)} items; {len(items)*(len(items)-1)//2} pairs; {hits} nonzero/error; floor {EPS:g} mm³')

def transform(s,m):
    from OCP.gp import gp_Trsf
    t=gp_Trsf()
    t.SetValues(*np.asarray(m,dtype=float)[:3,:4].flatten().tolist())
    return s.moved(Location(t))

def extracted_functions(path,names,namespace,datum=None):
    """Use exact existing solver bodies without importing legacy modules with side effects.
    datum: the legacy solver hard-codes its glide-deck top (107.15 mm). If given, that single literal is replaced by the
    v2 deck top from the SSOT; no other solver line is touched (the solver's own assert lift<=1.0 mm still applies)."""
    text=path.read_text()
    if datum is not None:
        assert text.count('107.15')==2 or text.count('107.15')>=1
        text=text.replace('107.15',repr(float(datum)))
    tree=ast.parse(text)
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    exec(compile(tree,str(path),'exec'),namespace)
    return namespace

def main():
    print('Independent v2 Gate Audit: actual exported print solids; strict no exclusions',flush=True)
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.name not in ('verify_conveyor_v2.py','verify_conveyor_v2_report.txt'):
            print('INPUT',path.name,hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)
    check(abs(common(bx(0,10,0,10,0,10),bx(5,15,0,10,0,10))-500)<1e-8,'positive Boolean overlap self-test','expected 500 mm³')
    check(common(bx(0,1,0,1,0,1),bx(2,3,0,1,0,1))==0,'negative Boolean self-test')
    placed=[]
    world={}
    for name,m in META.items():
        try:
            step=import_step(ROOT/m['step'])
            mesh=trimesh.load(ROOT/m['stl'],force='mesh',process=True)
            bb=bounds(step)
            ve=abs(mesh.volume-step.volume)/abs(step.volume)
            be=np.max(abs(mesh.bounds-bb)/np.maximum(bb[1]-bb[0],1e-9))
            check(len(step.solids())==1 and step.is_valid,name+' STEP',f'solids={len(step.solids())}; valid={step.is_valid}')
            check(mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0,name+' STL',f'watertight={mesh.is_watertight}; winding={mesh.is_winding_consistent}')
            check(ve<.005 and be<.005,name+' parity',f'volume error={100*ve:.6f}%; bbox error={100*be:.6f}%')
            check(abs(bb[0,2])<1e-6 and abs(mesh.bounds[0,2])<1e-6,name+' print Z=0',f'STEP={bb[0,2]:.9g}; STL={mesh.bounds[0,2]:.9g}')
            mask=(mesh.face_normals[:,2]<-math.sin(math.pi/4)-1e-7)&(mesh.triangles[:,:,2].max(axis=1)>.05)
            area=float(mesh.area_faces[mask].sum())
            deep=mask & (mesh.face_normals[:,2]<-math.sin(math.radians(46)))
            if area: print('OVERHANG_DETAIL',name,'area >46deg',float(mesh.area_faces[deep].sum()),'max angle',float(np.degrees(np.arcsin(-mesh.face_normals[mask,2])).max()),flush=True)
            check(area<1e-5,name+' overhang >45°',f'{mask.sum()} downward triangles; {area:.9f} mm² above first 0.05 mm')
            m44=(mesh.face_normals[:,2]<-math.sin(math.radians(44)))&(mesh.triangles[:,:,2].max(axis=1)>.05)
            a44=float(mesh.area_faces[m44].sum())
            check(a44<1e-5,name+' overhang >44° (STL discretisation margin)',f'{m44.sum()} downward triangles; {a44:.9f} mm² above first 0.05 mm; steepest downward-facing triangle above the bed {float(np.degrees(np.arcsin(np.clip(-mesh.face_normals[(mesh.triangles[:,:,2].max(axis=1)>.05)&(mesh.face_normals[:,2]<0),2],0,1).max(initial=0.0)))):.1f}° from vertical')
            check(np.allclose(np.array(m['print_to_world'])@np.array(m['world_to_print']),np.eye(4)),name+' transform inverse')
            w=transform(step,m['print_to_world']);world[name]=w
            for i,inst in enumerate(m['instances']):
                # Reflection requires OCCT mirror, not a proper rigid Location.
                s=w.mirror(Plane.XZ) if inst['type']=='mirror_y' else transform(w,inst['matrix'])
                placed.append((f'{name}#{i}',s))
        except Exception as e:
            emit('ERROR',name,repr(e))
    check(len(placed)==sum(v['qty'] for v in META.values()),'assembly coverage',f'{len(placed)} placed')
    matrix(placed,'exported printable static matrix')
    # Generator COTS are useful negative evidence but are NOT actual purchased hardware.
    cots=gen.cots_items()
    cots={k:v for k,v in cots.items() if not k.startswith(('chain_','rail_','M8_'))}
    # Slotted 2020 cross section reconstructed from the existing repository profile definition.
    # This is T-slot geometry, not certification of the purchased V-slot profile.
    slot=[(-3.1,10.5),(-3.1,8.2),(-5.05,8.2),(-5.05,6.2),(-3.35,4.5),(3.35,4.5),(5.05,6.2),(5.05,8.2),(3.1,8.2),(3.1,10.5)]
    rail=bx(-10,490,-10,10,-10,10)-cyl('x',0,0,2.4,-11,491)
    for angle in (0,90,180,270):
        cut=prism('x',slot,-11,491).rotate(Axis.X,angle)
        rail=rail-cut
    for sign in (-1,1):cots[f'rail_slotted_{sign}']=rail.moved(Pos(0,sign*46,60))
    matrix(placed+list(cots.items()),'static matrix including reconstructed COTS (diagnostic)')
    # Exactly reuse solver source, with v2 axle datum. Legacy glide clamp remains unchanged and is disclosed.
    ns=dict(math=math,Rot=Rot,Pos=Pos,N_LINKS=76,CENTER_DIST=480.,PITCH_MM=15.,Z_TEETH=12,DECK_Z=92.)
    DECK_TOP=float(P['glide_deck']['top_z_mm'])
    ns_nat=dict(ns)
    extracted_functions(OLD/'verify_conveyor_interferences.py',{'solve_closed_chain_pins','place_chain_links_from_pins'},ns,datum=DECK_TOP)
    extracted_functions(OLD/'verify_conveyor_interferences.py',{'solve_closed_chain_pins'},ns_nat,datum=-1e6)   # no glide clamp at all
    lifts=[]
    for dc_ in (-1.5,0.,3.1):
        for ph_ in (0.,15.):
            pa,_=ns['solve_closed_chain_pins'](76,480.,dc_,phase_deg=ph_)
            pb,_=ns_nat['solve_closed_chain_pins'](76,480.,dc_,phase_deg=ph_)
            lifts.append(max(abs(a[1]-b[1]) for a,b in zip(pa,pb)))
    check(max(lifts)<=1.0,'legacy solver glide datum = v2 deck top',f'datum {DECK_TOP} mm (SSOT glide_deck.top_z_mm); worst pin lift onto the deck {max(lifts):.3f} mm (solver limit 1.0); chain pins above the deck are NOT lifted; no other solver line altered')
    link=import_step(ROOT.parent/'03_cad_and_drawings/step/CONV_06_Chain_Link.step')
    print('CHAIN SOURCE bbox',bounds(link).tolist(),flush=True)
    # Rev N STEP is centered in XY, print bottom Z=0; original local part is centered Z=0.
    # Verify rather than silently normalizing an unknown file.
    bb=bounds(link)
    if abs(bb[0,2])<1e-5 and abs(bb[1,2]-7.2)<.05:
        link=link.moved(Pos(0,0,-3.6))
        print('CHAIN FRAME print Z[0,7.2] -> local Z[-3.6,3.6]',flush=True)
    elif not np.allclose(bb,[[-10.53,-24,-4.23],[10.53,24,3]],atol=.01):
        emit('INCOMPLETE','chain local frame','unexpected export frame; cannot trust placement')
    for dc in (-1.5,0.,3.1):
        for phase in (0.,15.):
            tag=f'dc={dc:+g} phase={phase:g}'
            print('POSE',tag,'sprocket clocking=15+phase degrees (legacy tooth handoff)',flush=True)
            try:
                pins,rotation=ns['solve_closed_chain_pins'](76,480.,dc,phase_deg=phase)
                links,exceed,play=ns['place_chain_links_from_pins'](link,pins)
                check(len(links)==76 and exceed<=1e-6,'chain closure '+tag,f'links={len(links)} pin exceed={exceed:.6f} play={play:.6f}; idler correction={rotation:.6f}°')
                hits=0
                obstacles=[]
                for name,s in placed:
                    if name.startswith('V2_04'):s=s.rotate(Axis((0,0,92),(0,1,0)),15+phase)
                    if name.startswith('V2_05'):s=s.rotate(Axis((480,0,92),(0,1,0)),15+phase+rotation).moved(Pos(dc,0,0))
                    obstacles.append((name,s))
                obstacles+=list(cots.items())
                for i,s in enumerate(links):
                    hits+=pair(f'link{i} '+tag,s,f'link{(i+1)%76}',links[(i+1)%76])>EPS
                    for name,o in obstacles:hits+=pair(f'link{i} '+tag,s,name,o)>EPS
                check(hits==0,'chain all-obstacle geometry '+tag,f'{hits} collisions; includes sprockets, deck, return motor/feet')
                upper=[s for s in links if bounds(s)[0,0]>40 and bounds(s)[1,0]<440 and bounds(s).mean(axis=0)[2]>92]
                if upper:
                    gaps=[bounds(s)[0,2]-DECK_TOP for s in upper]
                    check(min(gaps)>=-1e-6 and max(gaps)<.5,'deck support '+tag,f'link bbox-bottom minus deck top range {min(gaps):.6f}..{max(gaps):.6f} mm; BRep clashes above resolve local interference')
                if dc==-1.5:
                    # >2.0 mm design clearance of the sagging return run to e-box, lid, bracket and the NEMA17 (nominal and +2.0 mm slot travel)
                    guards=[(n,o) for n,o in obstacles if n.startswith(('V2_09','V2_10','V2_06'))]
                    nema=cots['nema17']
                    guards+= [('nema17',nema),('nema17 +slot',nema.moved(Pos(0,0,P['gt2_drive']['motor_slot_travel_mm'])))]
                    mind={}
                    for n,o in guards:
                        ds=[s.distance_to(o) for s in links if not (np.any(bounds(s)[1]<bounds(o)[0]-6) or np.any(bounds(o)[1]<bounds(s)[0]-6))]
                        mind[n]=min(ds) if ds else 99.0
                    for n,v in mind.items():check(v>2.0,f'return-chain clearance {n} '+tag,f'min distance {v:.3f} mm (> 2.000 required)')
            except Exception as e:emit('ERROR','chain '+tag,repr(e))
    arm=world['V2_13_Diverter_Arm']
    hits=0
    for angle in range(66):
        s=arm.rotate(Axis((322,74.2,0),(0,0,1)),-angle)
        for n,o in placed:
            if not n.startswith('V2_13'):hits+=pair(f'arm sweep -{angle}°',s,n,o)>EPS
    check(hits==0,'arm sampled sweep 0..-65°',f'{hits} hits; 1° samples are not a continuous swept-volume proof')
    audit_targeted_brep(placed,world)
    audit_fasteners(placed,cots,world)
    audit_measured_design_claims(placed,cots,world)
    globals()['CURRENT_COTS']=cots
    import v2_final_audit
    try:
        v2_final_audit.audit(sys.modules[__name__],placed,world)
    except Exception as e:
        emit('ERROR','extended SSOT audit',repr(e))
    GD=P['gt2_drive']
    R=60*2/(2*math.pi);r=20*2/(2*math.pi);C=math.hypot(GD['motor_x_mm'],P['axles']['z_mm']-GD['motor_z_mm'])
    alpha=math.asin((R-r)/C)
    L=2*math.sqrt(C*C-(R-r)**2)+math.pi*(R+r)+2*(R-r)*alpha
    check(abs(L-210)<.1,'GT2 nominal pitch loop',f'analytic length={L:.6f} mm; C={C:.6f} (SSOT motor x,z); small-pulley wrap={180-2*math.degrees(alpha):.3f}°; V2_06 vertical slots give +/-{GD["motor_slot_travel_mm"]} mm of motor travel = {2*GD["motor_slot_travel_mm"]*(P["axles"]["z_mm"]-GD["motor_z_mm"])/C:.2f} mm of centre-distance adjustment')
    print('SUMMARY',dict(COUNT),flush=True)
    return 1 if any(COUNT[k] for k in ('FAIL','ERROR','INCOMPLETE','REVIEW')) else 0


def audit_fasteners(placed,cots,world):
    """Explicit nominal screw schedule derived from the SSOT/generator hole constants, not claimed authoritative BOM."""
    screws=[]
    def add(label,d,L,seat,axis):screws.append((label,d,L,np.array(seat,float),np.array(axis,float)))
    # Axis points from underhead towards screw tip.
    SP=P['sprocket'];GD=P['gt2_drive'];AXP=P['axles'];TN=P['tensioner'];DV=P['diverter']
    aliases={'pillow_tensioner':'pillow/tensioner','diverter_chute':'diverter/chute'}
    for entry in P['fastener_schedule']:
        if 'positions_mm' not in entry:continue
        diameter, length=map(float,entry['id'][1:].split('x'))
        check(len(entry['positions_mm'])==entry['qty'],entry['id']+' SSOT position coverage')
        for loc in entry['positions_mm']:
            label=aliases.get(loc['use'],loc['use'].replace('_',' '))
            add(label,diameter,length,loc['origin'],loc['axis'])
    pillow_x=sorted(set(p[0] for label,d,L,p,a in screws if label=='pillow/tensioner'))
    check(pillow_x==sorted(P['series20_tnut']['bolt_x_mm']['V2_02']+P['series20_tnut']['bolt_x_mm']['V2_03']),
          'pillow/tensioner bolt_x and position schedule agree',str(pillow_x))
    check(Counter(d for _,d,_,_,_ in screws)=={4:42,3:18,2.5:2,8:2},'nominal screw schedule',str(Counter(d for _,d,_,_,_ in screws)))
    for i,(label,d,L,p,a) in enumerate(screws):
        # Socket-head outer volume and full nominal shank; threads intentionally unmodelled.
        shaft=Solid.make_cylinder(d/2,L,Plane(origin=tuple(p),z_dir=tuple(a)))
        head=Solid.make_cylinder({4:3.5,3:2.75,2.5:2.25,8:7.505}[d],d,Plane(origin=tuple(p),z_dir=tuple(-a)))
        tool=Solid.make_cylinder({4:1.75,3:1.5,2.5:1.25,8:6.5}[d],60,Plane(origin=tuple(p-a*d),z_dir=tuple(-a)))
        for n,o in placed:
            # Staged assembly (documented, not a relaxed threshold): the sprocket clamp screws are tightened on the sprocket
            # sub-assembly BEFORE it is installed in the frame; the MG996R screws are tightened BEFORE the horn + V2_13 arm.
            if label=='sprocket clamp' and not n.startswith(('V2_04','V2_05','V2_15')):continue
            if label=='servo flange' and n.startswith('V2_13'):continue
            if label=='NEMA17' and n.startswith('V2_17'):continue   # motor shroud V2_17 installs AFTER NEMA17 mounting/tensioning
            pair(f'screw{i} {label} M{d}x{L} head',head,n,o)
            pair(f'screw{i} {label} tool60',tool,n,o)
            # Pilot-hole thread engagement is expected, report as diagnostic not accidental clash.
            v=common(shaft,o)
            if v>EPS:
                if label=='tension pull' and n.startswith('V2_03'):
                    audit_pull_graze(shaft,o,p,a,L,f'screw{i} shank / {n}')
                else:
                    emit('REVIEW',f'screw{i} shank / {n}',f'{v:.9f} mm³; validate intentional thread engagement vs obstruction')
    audit_rail_fasteners(screws,placed,cots)
    audit_flat_seats(screws,placed)
    # Inspect actual cylindrical BRep surfaces and measure to separate coaxial outer faces.
    from build123d import GeomType
    for name,s in world.items():
        cylinders=[]
        for f in s.faces():
            if f.geom_type==GeomType.CYLINDER:
                ad=f.geom_adaptor();cy=ad.Cylinder()
                loc=cy.Location();ax=cy.Axis().Direction()
                cylinders.append((cy.Radius(),np.array([loc.X(),loc.Y(),loc.Z()]),np.array([ax.X(),ax.Y(),ax.Z()]),f))
        measured=[]
        for i,(r,p,a,f) in enumerate(cylinders):
            for rr,q,b,g in cylinders[i+1:]:
                if abs(abs(np.dot(a,b))-1)<1e-6 and np.linalg.norm(np.cross(q-p,a))<1e-5 and abs(rr-r)>.01 and f.distance_to(g)<abs(rr-r)+1e-5:
                    measured.append(abs(rr-r))
        if measured:emit('MEASURE',name+' coaxial BRep face separations',f'min={min(measured):.6f} mm (face separation alone does not certify material continuity)')

def audit_rail_fasteners(screws, placed, cots):
    """Nominal SSOT square-wing nuts against the current reconstructed rail profile.

    This is a fit gate for these explicit nominal solids, not vendor certification.
    Rail cavities taper near the floor; tip clearance alone cannot prove nut fit.
    """
    T=P['series20_tnut']; F=P['frame']; nuts=[]
    groups={'foot':'V2_01','pillow/tensioner':'V2_02','motor bracket':'V2_06',
            'guard':'V2_07','shroud':'V2_17','deck':'V2_08','ebox ear':'V2_09','gantry':'V2_11',
            'diverter/chute':'V2_12'}
    rails=[(n,o) for n,o in cots.items() if n.startswith('rail_slotted_')]
    for i,(label,d,L,p,a) in enumerate(screws):
        if d!=4 or label=='tension pull':continue
        key=groups[label]
        if label=='pillow/tensioner' and p[0]>P['belt']['c_dist_mm']/2:key='V2_03'
        if label=='diverter/chute' and p[0]>P['diverter']['servo_centre_x_mm']+30:key='V2_14'
        stack=T['m4x10_flange_stacks_mm'][key]
        face=p+stack*a
        depth=L-stack; floor=T['slot_geometry_mm']['floor_depth_from_rail_face']
        check(floor-depth>=.7-EPS,f'M4x10 {i} {key} slot-floor tip gap',f'{floor-depth:.9f} mm; stack {stack:.3f}; tip depth {depth:.3f} mm')
        w=T['width_mm']/2; h=T['length_mm']/2
        lip=T['slot_geometry_mm']['lip_thickness']; bottom=T['nut_bottom_depth_mm']
        collar=T['collar']['width_mm']/2
        ch=T['wing_bottom_chamfer_mm']
        # Exact six-sided wing section extruded along rail X.
        section=[(-w,lip),(w,lip),(w,bottom-ch),(w-ch,bottom),
                 (-w+ch,bottom),(-w,bottom-ch)]
        nut=prism('x',section,-h,h)+bx(-h,h,-collar,collar,lip-T['collar']['height_mm'],lip)
        nut=nut-cyl('z',0,0,2,-1,bottom+1)
        nut=nut.moved(Plane(origin=tuple(face),x_dir=(1,0,0),z_dir=tuple(a)).location)
        name=f'Series20_M4_{i}_{key}';nuts.append((name,nut))
        nb=bounds(nut); rail_lo,rail_hi=F['vslot_x_range_mm']
        margin=min(nb[0,0]-rail_lo,rail_hi-nb[1,0])
        check(margin>=2.0-EPS and nb[0,0]>rail_lo and nb[1,0]<rail_hi,
              name+' rail end margin',f'X [{nb[0,0]:.6f}, {nb[1,0]:.6f}]; margin {margin:.6f} mm')
        hits=sum(pair(name,nut,n,o)>EPS for n,o in rails+placed)
        check(hits==0,name+' nominal solid fit',f'{hits} rail/printed clashes; reconstructed profile, 45 degree bottom wing chamfers')
    expected=next(f['qty'] for f in P['fastener_schedule'] if f['id']=='M4_tnut_series20')
    check(len(nuts)==expected,'Series20 T-nut schedule coverage',f'{len(nuts)}/{expected}')
    matrix(nuts,'Series20 T-nut internal matrix')
    globals()['RAIL_NUTS']=dict(nuts)


def audit_flat_seats(screws,placed):
    """Every screw whose head bears on a printed part must find a PLANAR face normal to the screw axis, lying in the seat plane
    and surrounding the hole (<= 3.2 mm from the axis point); no conical face may be coaxial within 6 mm of the seat."""
    from build123d import GeomType, Vertex
    planar=[];cones=[]
    for name,sh in placed:
        for f in sh.faces():
            if f.geom_type==GeomType.PLANE:
                n=f.normal_at();c=f.center()
                planar.append((name,f,np.array([n.X,n.Y,n.Z]),np.array([c.X,c.Y,c.Z])))
            elif f.geom_type==GeomType.CONE:
                co=f.geom_adaptor().Cone();ax=co.Axis().Direction();lo=co.Location()
                cones.append((name,f,np.array([ax.X(),ax.Y(),ax.Z()]),np.array([lo.X(),lo.Y(),lo.Z()])))
    skip={'sprocket clamp','servo flange','axle','NEMA17','tension pull'}      # heads bear on COTS tabs / washers / a captive channel, not on a printed seat
    res={}
    for label,d,L,p,a in screws:
        if label in skip:continue
        ok=False;where=''
        for name,f,n,c in planar:
            if abs(abs(float(np.dot(n,a)))-1)<1e-4 and abs(float(np.dot(p-c,n)))<0.02:
                if f.distance_to(Vertex(*p))<=3.2:
                    ok=True;where=name;break
        cone_hit=0
        for name,f,ax,lo in cones:
            if abs(abs(float(np.dot(ax,a)))-1)<1e-3 and np.linalg.norm(np.cross(p-lo,a))<0.3 and f.distance_to(Vertex(*p))<6.0:
                cone_hit+=1
        r=res.setdefault(label,[0,0,0]);r[0]+=ok;r[1]+=1;r[2]+=cone_hit
    for label,(ok,n,c) in res.items():
        check(ok==n and c==0,'flat head seat '+label,f'{ok}/{n} seats have a planar face normal to the axis in the seat plane; {c} coaxial conical faces within 6 mm')


def audit_measured_design_claims(placed,cots,world):
    """Replaces former unconditional FAIL lines by measurements on the exported solids / SSOT."""
    from build123d import GeomType
    AXP=P['axles'];TN=P['tensioner'];BRp=P['bearing_fits'];G60=P['sprocket']['gt2_60t']
    # 1. explicit handedness, zero slicer mirroring
    names=[n for n in META if n.startswith('V2_03')]
    mirrors=[n for n,m in META.items() for i in m['instances'] if i['type']=='mirror_y']
    l,r=world['V2_03L_Idler_Tensioner_Block'],world['V2_03R_Idler_Tensioner_Block']
    mir=common(r,l.mirror(Plane.XZ))
    check(sorted(names)==['V2_03L_Idler_Tensioner_Block','V2_03R_Idler_Tensioner_Block'] and all(META[n]['qty']==1 for n in names) and not mirrors and abs(mir-r.volume)<1e-3*r.volume and abs(l.volume-r.volume)<1e-6*l.volume,
          'DFM explicit V2_03L / V2_03R',f'files={names}; qty=1 each; mirror_y instances={mirrors}; R == CAD mirror of L: common {mir:.3f} of {r.volume:.3f} mm³')
    # 2. tensioner slot / pull-screw reach / nut wall, slot ends measured on the STEP
    xs=[]
    for f in l.faces():
        if f.geom_type==GeomType.CYLINDER:
            cy=f.geom_adaptor().Cylinder();ax=cy.Axis().Direction()
            if abs(abs(ax.Y())-1)<1e-6 and abs(cy.Radius()-AXP['bolt_through_hole_mm']/2)<1e-6:xs.append(cy.Location().X())
    t0,t1=min(xs),max(xs)
    nut0,nut1=TN['nut_x_mm']
    reach=nut0+10+AXP['bolt_through_hole_mm']/2*0+4.0-480.0      # screw tip + bolt radius, relative to nominal axle X
    wall=(t0-AXP['bolt_through_hole_mm']/2)-nut1
    check(abs(t0-478.5)<1e-6 and abs(t1-TN['slot_centre_travel_x_mm'][1])<1e-6 and reach>=t1-480.0 and reach>=3.2 and wall>=1.6,
          'tension range = pull-screw reach',f'measured slot centres {t0:.3f}..{t1:.3f} (travel {t0-480:+.2f}..{t1-480:+.2f} mm); M4x10 reach {reach:+.2f} mm; nut wall {wall:.2f} mm')
    # 3. M8 stack
    pl,pr=world['V2_02_Drive_Pillow_Block_L'],world['V2_02_Drive_Pillow_Block_R']
    span=bounds(pr)[1,1]-bounds(pl)[0,1]
    stack=span+2*AXP['washer_thk_mm']+AXP['nut_height_mm']
    prot=AXP['bolt_length_mm']-stack
    check(abs(span-AXP['support_outer_span_mm'])<1e-6 and 4.0<=prot<=8.0,'M8 stack protrusion',f'measured support span {span:.3f} + 2 DIN125 {2*AXP["washer_thk_mm"]:.1f} + nyloc {AXP["nut_height_mm"]:.1f} = {stack:.2f} mm; M8x{AXP["bolt_length_mm"]:g} -> {prot:.2f} mm thread protrusion (4.0..8.0 required)')
    # 4. 608ZZ outer-race axial stop: stationary collar must sit 0.05..0.25 mm from every outer-race outer face
    sup=[(n,o) for n,o in placed if n.startswith(('V2_02_','V2_16'))]
    for k,v in cots.items():
        if not k.startswith('608ZZ'):continue
        b=bounds(v);xc=float(b[:,0].mean())
        ring=cyl('y',xc,92.0,11.0,b[0,1],b[1,1])-cyl('y',xc,92.0,9.7,b[0,1]-1,b[1,1]+1)
        dmin=min(ring.distance_to(o) for n,o in sup)
        check(0.05-EPS<=dmin<=0.25+EPS,'608ZZ outer-race positive axial stop '+k,f'stationary retaining collar {dmin:.3f} mm from the outer-race face (inward shoulder in V2_04/05 holds the other side); bore fit 22.15/22.00')
    # 5. real GT2 tooth profile measured on the exported V2_04A STL
    m=META['V2_04A_Drive_Sprocket_ToothDisc_L']
    mesh=trimesh.load(ROOT/m['stl'],force='mesh');mesh.apply_transform(np.array(m['print_to_world']))
    sec=mesh.section(plane_origin=[0,-28.45,92],plane_normal=[0,1,0])
    pts=np.vstack([np.asarray(d) for d in sec.discrete]);rr=np.hypot(pts[:,0],pts[:,2]-92);sel=rr>17.5
    rr=rr[sel];ang=np.degrees(np.arctan2(pts[sel,2]-92,pts[sel,0]))%360
    bins=np.full(3600,np.nan)
    for a_,r_ in zip(ang,rr):
        k=int(a_*10)%3600;bins[k]=r_ if np.isnan(bins[k]) else max(bins[k],r_)
    # fill gaps by linear interpolation then count grooves (below the mid radius)
    idx=np.arange(3600);good=~np.isnan(bins);prof=np.interp(idx,idx[good],bins[good],period=3600)
    mid=0.5*(G60['tip_radius_mm']+G60['root_radius_mm']);low=prof<mid
    starts=[i for i in range(3600) if low[i] and not low[i-1]]
    cent=[]
    for st in starts:
        j=st
        while low[j%3600]:j+=1
        cent.append(((st+j)/2.0/10.0)%360)
    cent=np.sort(np.array(cent));gap=np.diff(np.append(cent,cent[0]+360))
    pitch_arc=float(np.mean(gap))*math.pi/180*G60['pitch_radius_mm']
    tip,root=float(rr.max()),float(prof.min())
    check(len(starts)==60 and abs(tip-G60['tip_radius_mm'])<0.02 and abs(root-G60['root_radius_mm'])<0.03 and abs(pitch_arc-2.0)<0.01 and float(np.max(np.abs(gap-6.0)))<0.35,
          'GT2 60T tooth profile (measured)',f'{len(starts)} circular R{G60["groove_radius_mm"]} grooves; tip r={tip:.3f} (OD {2*tip:.2f}); root r={root:.3f}; pitch {pitch_arc:.4f} mm on r={G60["pitch_radius_mm"]}; tooth angle spread {float(np.min(gap)):.2f}..{float(np.max(gap)):.2f}° (6.00 nominal)')


def material_intervals(shape, origin, direction, length):
    """Intersect an exact OCCT line with faces, classify every bounded open interval.
    No mesh, bbox thickness, or generator wall assertion enters this measurement.
    """
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Lin, gp_Pnt, gp_Dir
    o=np.asarray(origin,float);d=np.asarray(direction,float)
    it=IntCurvesFace_ShapeIntersector();it.Load(shape.wrapped,1e-8)
    it.Perform(gp_Lin(gp_Pnt(*o),gp_Dir(*d)),0.,float(length))
    if not it.IsDone():raise RuntimeError('ray intersection failed')
    ts=sorted(set([0.,float(length)]+[float(it.WParameter(i)) for i in range(1,it.NbPnt()+1)]))
    return [(a,b) for a,b in zip(ts,ts[1:]) if b-a>1e-7 and shape.is_inside(Vector(*(o+d*(a+b)/2)),tolerance=1e-8)]


def audit_pull_graze(shaft,part,p,a,L,label):
    """Do not waive a small volume: isolate it and prove its radial/axial location.
    A sub-0.001 volume alone is insufficient to pass a clearance-hole clash.
    """
    v=common(shaft,part)
    if v<=EPS:
        check(True,label+' clearance',f'nominal Ø4 shank common {v:.9f} mm³')
        return
    hit=Compound(shaft.intersect(part))
    b=hit.bounding_box()
    # Full nominal shank is required to fit the clearance bore. A radial erosion
    # of 1 micron distinguishes shallow grazing from a finite radial obstruction.
    core=Solid.make_cylinder(1.999,L,Plane(origin=tuple(p),z_dir=tuple(a)))
    core_v=common(core,part)
    print('PULL_GRAZE_EVIDENCE',label,'volume',v,'core_r1.999_volume',core_v,
          'bbox',b.min,b.max,flush=True)
    # Even shallow overlap must be demonstrably inside the specified clearance
    # region. A nominal Ø4.3 cylindrical bore cannot intersect a Ø4.0 shank.
    clearance=Solid.make_cylinder(2.15,L,Plane(origin=tuple(p),z_dir=tuple(a)))
    bore_v=common(clearance,part)
    check(False,label+' clearance obstruction',
          f'shank={v:.9f} mm³; r1.999 core={core_v:.9f} mm³; '
          f'Ø4.3 corridor obstruction={bore_v:.9f} mm³; intersection bbox {b.min}..{b.max}; '
          'not waived as facet graze: exported B-Rep intersects nominal major-diameter shank')


def audit_targeted_brep(placed,world):
    lid=world['V2_10_Electronics_Lid']
    vals=[]
    for x in (140.4,289.6):
        for y in (-18.,18.):
            for angle in range(0,360,15):
                th=math.radians(angle)
                ray=(x+2.5*math.cos(th),y+2.5*math.sin(th),26.)
                seg=material_intervals(lid,ray,(0,0,1),10.)
                vals.extend(b-a for a,b in seg)
    check(len(vals)==96 and min(vals)>=1.6-1e-7,'lid recess floors directional B-Rep rays',
          f'{len(vals)}/96 rays; minimum {min(vals,default=0):.9f} mm; required 1.60')
    check(abs(bounds(world['V2_09_Electronics_Box'])[0,2]-8)<1e-7,
          'ebox floor world datum','measured STEP bounding-box bottom must be Z=8.000')
    for name in ('V2_03L_Idler_Tensioner_Block','V2_03R_Idler_Tensioner_Block'):
        part=world[name]
        origin=np.array([469.3,-46. if '03L' in name else 46.,92.])
        shaft=Solid.make_cylinder(2.,10.,Plane(origin=tuple(origin),z_dir=(1,0,0)))
        audit_pull_graze(shaft,part,origin,np.array([1.,0,0]),10.,name)
    # Exact Minkowski sum for straight travel: cylinder + rectangular prism + cylinder.
    # Ø35 x18 puck bottom follows nominal chain top at deck top + link thickness.
    z=float(P['glide_deck']['top_z_mm'])+7.2
    swept=(cyl('z',44,0,17.5,z,z+18)+bx(44,436,-17.5,17.5,z,z+18)
           +cyl('z',436,0,17.5,z,z+18))
    hits=0
    for n,o in placed:
        hits+=pair('Ø35x18 puck continuous straight sweep X44..436',swept,n,o)>EPS
    check(hits==0,'puck exact continuous top-deck passage (nominal height)',
          f'{hits} clashes against all printed instances including gantry; '
          'diversion dynamics and moving-chain contact are separate unresolved coverage')


if __name__=='__main__':
    raise SystemExit(main())
