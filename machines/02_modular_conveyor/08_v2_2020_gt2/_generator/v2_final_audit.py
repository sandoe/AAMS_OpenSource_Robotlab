"""Additional export-only B-Rep evidence. Missing dimensions remain explicit gates.
Nominal dimensional reconstructions are not purchased-vendor geometry certificates.
"""
import math
import numpy as np
from build123d import Axis, Pos, Solid, Plane
from v2_cad_lib import bx, cyl, prism, cone_y


def audit(v, placed, world):
    P=v.P; C=P['cots_components']; SP=P['sprocket']; A=P['axles']
    hardware={}
    # Closed chamfered section revolved about Y: no rectangular bearing envelope.
    for tag, loc in C['bearing_608zz']['placements'].items():
        x,z=loc['x_mm'],loc['z_mm']; b=C['bearing_608zz']
        r=b['od_mm']/2; ri=b['bore_mm']/2; ch=b['outer_ring_chamfer_mm']
        for i,(lo,hi) in enumerate(loc['y_ranges_mm']):
            outer=cyl('y',x,z,r,lo+ch,hi-ch)
            outer+=cone_y(r-ch,r,lo,lo+ch).moved(Pos(x,0,z))
            outer+=cone_y(r,r-ch,hi-ch,hi).moved(Pos(x,0,z))
            hardware[f'608ZZ_{tag}_{i}']=outer-cyl('y',x,z,ri,lo-1,hi+1)
    for name in ('esp32_30pin','w5500_ethernet','tmc2209','lm2596s','wago_221_415'):
        d=C[name]; dims=d.get('board_mm',d.get('body_mm'))
        for i,p in enumerate(d.get('placements',[d.get('placement')])):
            x0,x1=p['x_range_mm']; y=p['y_centre_mm']; z=p['z0_mm']
            hardware[f'{name}_{i}']=bx(x0,x1,y-dims[1]/2,y+dims[1]/2,z,z+dims[2])
    sensor=C['lj12a3_m12']; x,y=sensor['centre_xy_mm']; lo,hi=sensor['body_z_range_mm']
    hardware['LJ12A3_body']=cyl('z',x,y,sensor['thread_mm']/2,lo,hi)
    for tag,nut in sensor['jam_nuts'].items():
        pts=[(x+nut['af_mm']/math.sqrt(3)*math.cos(math.radians(a)),y+nut['af_mm']/math.sqrt(3)*math.sin(math.radians(a))) for a in range(0,360,60)]
        lo,hi=nut['z_range_mm']
        hardware['LJ12A3_nut_'+tag]=prism('z',pts,lo,hi)-cyl('z',x,y,sensor['thread_mm']/2,lo-1,hi+1)
    pcb=C['tcs34725']; lo,hi=pcb['pcb_z_range_mm']
    board=bx(*pcb['board_x_range_mm'],*pcb['board_y_range_mm'],lo,hi)
    for x,y in pcb['hole_xy_mm']:board=board-cyl('z',x,y,pcb['hole_dia_mm']/2,lo-1,hi+1)
    hardware['TCS34725_PCB']=board
    # Washers are seated outside the actual annular pocket floors, not recessed into plastic.
    washer_count=0
    manifest={d['id']:d for d in P['fastener_schedule']}
    W=manifest['M3_washer_ISO7089']; wr=W['od_mm']/2; wb=W['bore_mm']/2; wt=W['thickness_mm']
    for x0 in A['x_mm']:
        for angle in SP['clamp_angles_deg']:
            th=math.radians(angle); x=x0+SP['clamp_radius_mm']*math.cos(th); z=A['z_mm']+SP['clamp_radius_mm']*math.sin(th)
            for sign in (1,):
                lo,hi=sorted((sign*SP['pocket_floor_y_mm'], sign*(SP['pocket_floor_y_mm']+wt)))
                w=cyl('y',x,z,wr,lo,hi)-cyl('y',x,z,wb,lo-1,hi+1)
                name=f'M3_washer_{x0}_{angle}_{sign}';hardware[name]=w;washer_count+=1
                # Support area is measured using the exact washer footprint and a 1 micron slice INTO the seat.
                a,b=sorted((sign*SP['pocket_floor_y_mm'],sign*(SP['pocket_floor_y_mm']-.001)))
                probe=cyl('y',x,z,3.5,a,b)-cyl('y',x,z,1.7,a-1,b+1)
                supported=sum(v.common(probe,o) for n,o in placed if n.startswith(('V2_04','V2_05')))
                v.check(abs(supported-probe.volume)<1e-6,name+' full planar support',f'{supported:.9f}/{probe.volume:.9f} mm³ seat slice')
            # Nuts seat directly in the -Y captive hex pockets.
            y=-SP['pocket_floor_y_mm']
            pts=[(x+5.5/math.sqrt(3)*math.cos(math.radians(angle+30+a)),z+5.5/math.sqrt(3)*math.sin(math.radians(angle+30+a))) for a in range(0,360,60)]
            nut=prism('y',pts,y-2.4,y)-cyl('y',x,z,1.5,y-3,y+1)
            hardware[f'M3_clamp_nut_{x0}_{angle}']=nut
    v.check(washer_count==manifest['M3_washer_ISO7089']['qty']==P['fastener_totals']['M3_washer_ISO7089'],'ISO7089 washer count',str(washer_count))
    import json
    from build123d import import_step, Rot
    cdir=v.ROOT/'03_cad_and_drawings/cots'
    cm=json.loads((cdir/'cots_manifest_v2.json').read_text())
    motor_washers=[q for q in cm['instances'] if q['model']=='washer_m3_din9021']
    for i,q in enumerate(motor_washers):
        hardware[f'washer_m3_din9021_{i}']=Pos(*q['position'])*Rot(*q['rotation_deg'])*import_step(cdir/'cots_washer_m3_din9021.step')
    v.check(len(motor_washers)==manifest['M3_washer_DIN9021']['qty']==P['fastener_totals']['M3_washer_DIN9021']==4
            and all(q['group']=='motor_mount' for q in motor_washers),
            'DIN9021 hardware / COTS manifest / fastener count',str(len(motor_washers)))
    v.check('fc03_speed_sensor' not in C,'FC03 absent from V2 manifest','stationary axle; no encoder mount in V2')
    for x in A['x_mm']:
        seat=A['bolt_head_y_mm']-A['washer_thk_mm']; tip=seat+A['bolt_length_mm']
        pts=[(x+13/math.sqrt(3)*math.cos(math.radians(a)),A['z_mm']+13/math.sqrt(3)*math.sin(math.radians(a))) for a in range(0,360,60)]
        hardware[f'M8_head_{x}']=prism('y',pts,seat-5.3,seat)
        hardware[f'M8_shank_{x}']=cyl('y',x,A['z_mm'],4,seat,tip)
        for sign in (-1,1):
            lo,hi=sorted((sign*A['support_outer_span_mm']/2,sign*(A['support_outer_span_mm']/2+A['washer_thk_mm'])))
            hardware[f'M8_washer_{x}_{sign}']=cyl('y',x,A['z_mm'],A['washer_od_mm']/2,lo,hi)-cyl('y',x,A['z_mm'],4.2,lo-1,hi+1)
        ny=A['support_outer_span_mm']/2+A['washer_thk_mm']
        hardware[f'M8_nyloc_{x}']=prism('y',pts,ny,ny+A['nut_height_mm'])-cyl('y',x,A['z_mm'],4,ny-1,ny+A['nut_height_mm']+1)
        v.check(abs(tip-(ny+A['nut_height_mm'])-6.8)<1e-7,f'M8 {x} nominal protrusion',f'{tip-(ny+A["nut_height_mm"]):.9f} mm')
    # One representation per component; every pair is tested.
    generated=v.gen.cots_items()
    for name in ('nema17','pinion_20T','gt2_belt','mg996r','horn_25T'):
        hardware[name]=generated[name]
    for name,shape in v.CURRENT_COTS.items():
        if name.startswith('rail_slotted_'):hardware[name]=shape
    hardware.update(v.RAIL_NUTS)
    v.matrix(list(hardware.items()),'full nominal COTS/hardware internal B-Rep matrix')
    hits=0
    for n,s in hardware.items():
        for pn,o in placed:hits+=v.pair(n,s,pn,o)>v.EPS
    v.check(hits==0,'full nominal COTS/hardware versus every printed instance',f'{len(hardware)*len(placed)} pairs; {hits} clashes')
    # Exact continuous straight puck swept volume from SSOT, including radius beyond path endpoints.
    pu=P['puck'];path=pu['path'];x0,x1=path['x_range_mm'];y=path['centre_y_mm'];z=path['chain_top_z_mm'];r=pu['diameter_mm']/2;h=pu['height_mm']
    swept=cyl('z',x0,y,r,z,z+h)+bx(x0,x1,y-r,y+r,z,z+h)+cyl('z',x1,y,r,z,z+h)
    hits=0
    for n,o in placed:hits+=v.pair('SSOT puck continuous straight sweep',swept,n,o)>v.EPS
    v.check(hits==0,'SSOT puck continuous passage through gantry',f'{hits} nonzero intersections')
    # Directional B-Rep rays in both handed nut-to-slot webs; avoid the intentional pull-screw bore.
    for name in ('V2_03L_Idler_Tensioner_Block','V2_03R_Idler_Tensioner_Block'):
        sign=-1 if '03L' in name else 1
        vals=[]
        for dz in (-3.5,-3.,3.,3.5):
            seg=v.material_intervals(world[name],(P['tensioner']['nut_x_mm'][1],sign*46,A['z_mm']+dz),(1,0,0),10)
            vals.append(seg[0][1]-seg[0][0] if seg and seg[0][0]<1e-6 else 0)
        v.check(min(vals)>=P['fasteners']['min_wall_mm']-v.EPS,name+' nut-to-slot directional material rays',f'measured {vals} mm')
    # Retaining ring measured radially at 0.25 mm from each flush bearing outer face.
    for tag, loc in C['bearing_608zz']['placements'].items():
        x,z=loc['x_mm'],loc['z_mm']
        for i,(lo,hi) in enumerate(loc['y_ranges_mm']):
            sign=-1 if lo<0 else 1; face=lo if sign<0 else hi
            face+=sign*P['bearing_fits']['collar_stop_gap_mm']
            # Just inside the lip avoids ambiguous coincident surface classification.
            widths=[]
            for angle in range(0,360,30):
                th=math.radians(angle);d=(math.cos(th),0,math.sin(th))
                origin=(x+9.5*d[0],face+sign*1e-5,z+9.5*d[2])
                spans=[]
                for n,o in placed:
                    if n.startswith(('V2_02','V2_16')):spans+=v.material_intervals(o,origin,d,1.1)
                widths.append(sum(b-a for a,b in spans))
            v.check(all(abs(w-1.1)<=v.EPS for w in widths),f'{tag} bearing {i} flat lip radial sections at nominal 0.25 gap',f'min overlap {min(widths):.9f} mm; angles 0:30:330 deg = {widths}')
    for tag, loc in C['bearing_608zz']['placements'].items():
        x,z=loc['x_mm'],loc['z_mm']
        pieces=[o for n,o in placed if n.startswith('V2_04' if tag.startswith('drive') else 'V2_05')]
        for i,(lo,hi) in enumerate(loc['y_ranges_mm']):
            sign=-1 if lo<0 else 1
            inward=(hi if sign<0 else lo)-sign*1e-5
            shoulder=[];walls=[]
            for angle in range(0,360,15):
                th=math.radians(angle);d=(math.cos(th),0,math.sin(th))
                origin=(x+10*d[0],inward,z+10*d[2])
                shoulder.append(sum(b-a for o in pieces for a,b in v.material_intervals(o,origin,d,1.0)))
                rseat=P['bearing_fits']['bore_mm']/2
                origin=(x+rseat*d[0],(lo+hi)/2,z+rseat*d[2])
                intervals=[seg for o in pieces for seg in v.material_intervals(o,origin,d,5)]
                walls.append(sum(b-a for a,b in intervals if a<1e-6))
            v.check(min(shoulder)>=P['bearing_fits']['shoulder_min_overlap_mm']-v.EPS,f'{tag} bearing {i} inward shoulder radial material sections',f'min {min(shoulder):.9f} mm, 24 rays')
            v.check(min(walls)>=P['fasteners']['min_wall_mm']-v.EPS,f'{tag} bearing {i} seat radial wall material sections',f'min {min(walls):.9f} mm, 24 rays')
    # Do not silently turn absent nominal dimensions or unproved motion into PASS.
    v.check(len(v.RAIL_NUTS)==40 and len([n for n in hardware if n.startswith('wago_')])==2,'full nominal matrix component coverage',f'{len(hardware)} nominal solids; not vendor geometry certification')
    motion_audit(v,placed,world,hardware)
    pocket_wall_audit(v,placed,world)


def motion_audit(v,placed,world,hardware):
    """Sweep boundary faces continuously, including both endpoint solids.

    A moving solid's swept set is its start solid plus the swept boundary.
    Test each member of this union: zero common for all members proves zero
    common for the union, without an expensive and lossy Boolean fusion.
    """
    from build123d import Vector, GeomType
    def prove(label,shape,obstacles,delta=None,pivot=None,angle=None):
        members=[shape]
        if delta is not None:
            members.append(shape.moved(Pos(*delta)))
        else:
            members.append(shape.rotate(pivot,angle))
        errors=0
        faces=shape.faces()
        if pivot is not None:
            px,py,_=pivot.position
            halves=[shape & bx(px-200,px+200,py,py+200,100,200),
                    shape & bx(px-200,px+200,py-200,py,100,200)]
            faces=[f for half in halves for f in half.faces()]
        for i,face in enumerate(faces):
            try:
                if delta is not None:
                    # Tangential planar faces have zero swept volume.
                    if face.geom_type==GeomType.PLANE and abs(face.normal_at().dot(Vector(*delta)))<1e-9:continue
                    swept=Solid.extrude(face,delta)
                else:
                    if face.geom_type==GeomType.PLANE:
                        n=face.normal_at();c=face.center()
                        if abs(n.Z)>1-1e-6:continue
                        if abs(c.Y-py)<1e-5 and abs(n.Y)>1-1e-5:continue
                    swept=Solid.revolve(face,angle,pivot)
                if abs(swept.volume)>v.EPS:
                    if not swept.is_valid:
                        if delta is None:raise RuntimeError('invalid swept boundary solid')
                        # Periodic curved faces can self-overlap on extrusion.
                        # A bounding-box sweep is a conservative SUPERSET;
                        # zero intersection still proves clearance, never waive it.
                        bb=face.bounding_box()
                        lo=[min(tuple(bb.min)[j],tuple(bb.min)[j]+delta[j]) for j in range(3)]
                        hi=[max(tuple(bb.max)[j],tuple(bb.max)[j]+delta[j]) for j in range(3)]
                        swept=bx(lo[0],hi[0],lo[1],hi[1],lo[2],hi[2])
                        if not swept.is_valid:raise RuntimeError('invalid conservative face sweep')
                    members.append(swept)
            except Exception as exc:
                errors+=1
                v.emit('ERROR',label+f' boundary face {i}',repr(exc))
        hits=0
        for n,o in obstacles:
            # Every swept union member is checked, no sampled pose approximation.
            for i,member in enumerate(members):
                hits+=v.pair(label+f' union member {i}',member,n,o)>v.EPS
        v.check(hits==0 and errors==0,label+' continuous B-Rep union',
                f'{len(members)} union members; {hits} intersections; {errors} construction errors')
    # Use the exported COTS STEP, independently of the generator envelope.
    import json
    from build123d import import_step, Rot
    cdir=v.ROOT/'03_cad_and_drawings/cots'
    manifest=json.loads((cdir/'cots_manifest_v2.json').read_text())
    loc=next(q for q in manifest['instances'] if q['model']=='nema17')
    motor=Pos(*loc['position'])*Rot(*loc['rotation_deg'])*import_step(cdir/'cots_nema17.step')
    travel=v.P['gt2_drive']['motor_slot_travel_mm']
    obs=placed+[(n,o) for n,o in hardware.items() if n.startswith('rail_slotted_')]
    prove('exported NEMA17 tension -2..+2 mm',motor.moved(Pos(0,0,-travel)),obs,delta=(0,0,2*travel))
    bracket=world['V2_06_Motor_Bracket_NEMA17']
    for dz in (-travel,0.,travel):
        moving=motor.moved(Pos(0,0,dz))
        v.check(v.common(moving,bracket)<=v.EPS,f'exported NEMA17 / entire dual-rail housing dz={dz:g}',
                f'{v.common(moving,bracket):.9f} mm³; table Z_min={moving.bounding_box().min.Z:.6f} mm')
        for prefix in ('V2_02','V2_07'):
            gap=min(moving.distance_to(o) for n,o in placed if n.startswith(prefix))
            v.check(gap>v.EPS,f'exported NEMA17 dz={dz:g} clearance {prefix}',f'{gap:.9f} mm')
    # Actual DIN 9021 footprint, including the bore, through 5.5 mm PETG.
    # Both real flange intersections must carry load; min/max balance >=0.70.
    # Flange masks cover the entire OD and exclude only |X-cx|<1.7 mm.
    # Full-depth volume fraction >=50% is a necessary (not sufficient) condition
    # for >=50% continuous full-thickness backing; a failure disproves backing.
    washers=[q for q in manifest['instances'] if q['model']=='washer_m3_din9021' and q['group']=='motor_mount']
    v.check(len(washers)==4,'NEMA17 DIN 9021 washer count',str(len(washers)))
    for q in washers:
        x,y,z=q['position']
        washer=Pos(x,y,z)*Rot(*q['rotation_deg'])*import_step(cdir/'cots_washer_m3_din9021.step')
        expected=cyl('y',x,z,4.5,-19.3,-18.5)-cyl('y',x,z,1.6,-20,-17)
        overlap=v.common(washer,expected)
        v.check(abs(y+18.5)<1e-7 and abs(washer.volume+expected.volume-2*overlap)<1e-6,
                f'NEMA17 DIN 9021 exported washer x={x:g} z={z:g}',
                f'OD 9.0 / ID 3.2 / thickness 0.8; volume {washer.volume:.9f} mm³')
        seat=min(washer.faces(),key=lambda f:abs(f.center().Y+18.5) if abs(f.normal_at().Y)>0.99 else 1e6)
        for dz in (-travel,0.,travel):
            contact=Solid.extrude(seat,(0,.001,0)).moved(Pos(0,0,dz))
            cl=contact & bx(x-4.5,x-1.7,-18.5,-18.499,z+dz-4.5,z+dz+4.5)
            cr=contact & bx(x+1.7,x+4.5,-18.5,-18.499,z+dz-4.5,z+dz+4.5)
            ca=v.common(contact,bracket); la=v.common(cl,bracket); ra=v.common(cr,bracket)
            v.check(ca/contact.volume>=.5-1e-7 and la>v.EPS and ra>v.EPS,
                    f'NEMA17 washer seat bilateral contact x={x:g} z={z+dz:g} dz={dz:g}',
                    f'{100*ca/contact.volume:.6f}%; left/right {la/.001:.9f}/{ra/.001:.9f} mm²')
            probe=Solid.extrude(seat,(0,5.5,0)).moved(Pos(0,0,dz))
            left=probe & bx(x-4.5,x-1.7,-18.5,-13,z+dz-4.5,z+dz+4.5)
            right=probe & bx(x+1.7,x+4.5,-18.5,-13,z+dz-4.5,z+dz+4.5)
            support=v.common(probe,bracket)
            ls,rs=v.common(left,bracket),v.common(right,bracket)
            ratio=support/probe.volume
            v.check(ratio>=0.5-1e-7 and ls>v.EPS and rs>v.EPS and min(ls,rs)/max(ls,rs)>=.70-1e-7,
                    f'NEMA17 washer full-depth symmetric support x={x:g} z={z+dz:g} dz={dz:g}',
                    f'{100*ratio:.6f}% depth-averaged material coverage; left/right {ls/5.5:.9f}/{rs/5.5:.9f} mm²; balance {min(ls,rs)/max(ls,rs):.9f}; depth 5.5 mm')
    for entry in v.P['fastener_schedule']:
        for screw in entry.get('positions_mm',[]):
            if screw['use']!='NEMA17':continue
            x,y,z=screw['origin'];tip=y+10.0
            engagement=max(0.,min(tip,-9.)-max(y,-13.))
            v.check(entry['id']=='M3x10' and list(screw['axis'])==[0,1,0]
                    and abs(y+19.3)<1e-7 and engagement>=3.6-1e-7,
                    f'NEMA17 M3x10 thread engagement x={x:g} z={z:g}',
                    f'head seat {y:g}; tip {tip:g}; engagement {engagement:.6f} mm')
    # Reversible on-frame assembly against every printed instance and rail (safety shroud V2_17 is removed during motor install/service).
    motor_obs=[(n,o) for n,o in obs if not n.startswith('V2_17')]
    prove('exported NEMA17 on-frame A rear entry',motor.moved(Pos(0,35,-10)),motor_obs,delta=(0,-32.5,0))
    prove('exported NEMA17 on-frame B lift',motor.moved(Pos(0,2.5,-10)),motor_obs,delta=(0,0,10))
    prove('exported NEMA17 on-frame C pilot seating',motor.moved(Pos(0,2.5,0)),obs,delta=(0,-2.5,0))
    D=v.P['puck']['diverter_sweep'];x,y=D['pivot_xy_mm']
    arm=world['V2_13_Diverter_Arm']
    prove('arm 0..-65 degrees',arm,
          [(n,o) for n,o in placed if not n.startswith('V2_13')],
          pivot=Axis((x,y,0),(0,0,1)),angle=D['angle_range_deg'][1])
    service=v.P['service_clearances']
    # Horn and arm are installed after the servo: explicit staged assembly.
    prove('servo insertion',hardware['mg996r'],
          [(n,o) for n,o in placed if not n.startswith('V2_13')],
          delta=(0,0,service['servo_insertion']['insertion_travel_mm']))
    # Box, lid and electronics travel together after rail screws are removed.
    prove('ebox bottom drop',world['V2_09_Electronics_Box'],
          [(n,o) for n,o in placed if not n.startswith(('V2_09','V2_10'))],
          delta=(0,0,-service['ebox_drop']['drop_travel_mm']))
    pu=v.P['puck'];T=D['deflection_trajectory']
    r=pu['diameter_mm']/2;h=pu['height_mm'];cx=T['trough_centre_x_mm']
    def capsule_xy(a,b,z):
        # Exact Minkowski sum of a line segment and the circular puck footprint.
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy); nx,ny=-dy*r/length,dx*r/length
        return (cyl('z',*a,r,z,z+h)+cyl('z',*b,r,z,z+h)+
                prism('z',[(a[0]+nx,a[1]+ny),(b[0]+nx,b[1]+ny),
                           (b[0]-nx,b[1]-ny),(a[0]-nx,a[1]-ny)],z,z+h))
    path=T['puck_path_xy_mm']; sy,sz=T['chute_slide_start_yz_mm']
    slope=abs(T['chute_slope_deg']); length=T['chute_slide_length_mm']
    segments=[capsule_xy(a,b,T['belt_push_z_bottom_mm']) for a,b in zip(path,path[1:])]
    slide=capsule_xy((cx,0),(cx,-length),0).rotate(
        Axis((cx,0,0),(1,0,0)),slope).moved(Pos(0,sy,sz))
    segments.append(slide)
    obstacles=[(n,o.rotate(Axis((x,y,0),(0,0,1)),D['angle_range_deg'][1])
                if n.startswith('V2_13') else o) for n,o in placed]
    hits=0; maximum=0.0
    for i,shape in enumerate(segments):
        v.check(shape.is_valid,'puck trajectory solid '+str(i),'exact continuous B-Rep capsule')
        for n,o in obstacles:
            volume=v.pair('puck deflection segment '+str(i),shape,n,o)
            maximum=max(maximum,volume); hits+=volume>v.EPS
    v.check(hits==0,'puck deflection + chute slide continuous B-Rep union',
            f'{len(segments)} exact capsules; {hits} intersections; maximum {maximum:.9f} mm³')
    # Measure floor containment in the actual STEP B-Rep, with a 1 mm
    # expanded footprint. No bounding-box inference can prove floor support.
    chute=world['V2_14_Side_Chute']
    floor_z=T['chute_floor_start_z_mm']
    saved_r,saved_h=r,h
    r+=T['support_margin_mm']; h=0.01
    # Anchor support to the floor edge, independently of collision clearance.
    probe=capsule_xy((cx,-r-0.1),(cx,-length),-h).rotate(
        Axis((cx,0,0),(1,0,0)),slope).moved(Pos(0,sy,floor_z))
    supported=v.common(probe,chute)
    v.check(abs(supported-probe.volume)<1e-6,
            'chute settled slide floor footprint with 1 mm margin',
            f'{supported:.9f}/{probe.volume:.9f} mm³; '
            f'missing {abs(supported-probe.volume):.9f} mm³; continuous centres {-r-0.1:g}..{-length:g}')
    # Vertical projection of the ACTUAL exported floor measures available
    # footprint support while the puck pitches/settles, not coplanar contact.
    theta=math.radians(slope)
    floor_faces=[]
    for face in chute.faces():
        if face.geom_type!=GeomType.PLANE:continue
        n=face.normal_at(); c=face.center()
        on_floor=abs(-(c.Y-sy)*math.sin(theta)+(c.Z-floor_z)*math.cos(theta))<1e-6
        if on_floor and n.Z>0 and abs(n.Y+math.sin(theta))<1e-6:
            floor_faces.append(face)
    v.check(len(floor_faces)==1,'chute actual inclined support face',
            f'{len(floor_faces)} exported planar floor faces')
    if len(floor_faces)!=1:raise RuntimeError('Cannot establish unique floor face')
    belt_top=pu['path']['chain_top_z_mm']
    floor_column=Solid.extrude(floor_faces[0],(0,0,50))
    belt=bx(cx-r-1,cx+r+1,-25,25,belt_top-h,belt_top)
    support=belt+floor_column
    # Continuous transfer: outside the gap the entire swept footprint must
    # be supported. Any circular pose then loses at most area 2*r*gap.
    transfer=capsule_xy((cx,sy+saved_r),(cx,sy-saved_r),belt_top-h)
    gap=bx(cx-r-1,cx+r+1,sy,-25,belt_top-h-1,belt_top+1)
    required=transfer-gap
    missing=abs(required.volume-v.common(required,support))
    gap_width=-25-sy
    lower_bound=1-2*r*gap_width/(math.pi*r*r)
    v.check(missing<1e-6 and 0<=gap_width and lower_bound>=0.9,
            'belt to chute continuous transition footprint support',
            f'missing outside gap {missing:.9f} mm³; every pose >= '
            f'{100*lower_bound:.6f}% including 1 mm margin')
    mouth=cyl('z',cx,sy,r,belt_top-h,belt_top)
    supported=v.common(mouth,support)
    v.check(supported/mouth.volume>=0.9,
            'belt plus chute mouth footprint support',
            f'{supported:.9f}/{mouth.volume:.9f} mm³; '
            f'{100*supported/mouth.volume:.6f}% at Y={sy:g}')
    r,h=saved_r,saved_h
    # Also check the continuous pitch and release at the mouth, not just
    # the disconnected horizontal and inclined translation envelopes.
    mouth_puck=cyl('z',cx,sy,r,T['belt_push_z_bottom_mm'],T['belt_push_z_bottom_mm']+h)
    pivot=Axis((cx,sy,T['belt_push_z_bottom_mm']),(1,0,0))
    prove('puck mouth pitch',mouth_puck,obstacles,pivot=pivot,angle=slope)
    prove('puck mouth release',mouth_puck.rotate(pivot,slope),obstacles,
          delta=(0,0,sz-T['belt_push_z_bottom_mm']))
    drop=service['sprocket_axial_dropin']
    for tag,label,removable,is_mine in (
        ('V2_04','drive','V2_07',lambda obj:obj.center().X<200.0),
        ('V2_05','idler','V2_16',lambda obj:obj.center().X>200.0),
    ):
        moving=[(n,o) for n,o in placed if n.startswith(tag) or (n.startswith('V2_15') and is_mine(o))]
        moving_objs={id(o) for _,o in moving}
        obs=[(n,o) for n,o in placed if id(o) not in moving_objs and not n.startswith(removable)]
        for n,o in moving:
            prove(label+' sprocket vertical drop-in '+n,o,obs,
                  delta=(0,0,drop['vertical_travel_mm']))
    stage=drop['v2_16_insertion_mm'];plate=world['V2_16_Idler_Retainer_Plate']
    for side,sign in (('L',1),('R',-1)):
        part=plate if side=='L' else plate.rotate(Axis((480,0,0),(0,0,1)),180)
        shift=(0,sign*stage['lateral_unlock_shift_mm'],0)
        obs=[(n,o) for n,o in obstacles if n.startswith(('V2_03','rail_slotted_'))]
        shifted=[(n,o.moved(Pos(0,sign*5.0,0))) for n,o in placed if n.startswith('V2_05')]
        prove('V2_16 staged unlock '+side,part,obs+shifted,delta=shift)
        prove('V2_16 staged unlock + lift '+side,part.moved(Pos(*shift)),obs+shifted,
              delta=(0,0,stage['vertical_drop_travel_mm']))



def pocket_wall_audit(v,placed,world):
    """Hex-flat material rays, independent of generator wall assertions."""
    def measure(label,pieces,centre,u,w,af,phase):
        c=np.array(centre,float);u=np.array(u,float);w=np.array(w,float)
        values=[]
        for deg in range(0,360,5):
            theta=math.radians(deg+phase)
            d=u*math.cos(theta)+w*math.sin(theta)
            # Hex radial boundary; flat normals separated by 60 degrees.
            relative=math.radians((deg+30)%60-30)
            radius=af/2/math.cos(relative)
            origin=c+(radius+1e-6)*d
            spans=[seg for o in pieces for seg in v.material_intervals(o,origin,d,20)]
            values.append(max((b for a,b in spans if a<1e-6),default=0))
        v.check(min(values)>=1.6-v.EPS,label+' hex-pocket directional walls',
                f'72 rays; min {min(values):.9f} mm; required 1.600000000')
    P=v.P;SP=P['sprocket'];hx=SP['nut_pocket']
    for tag,x0 in zip(('V2_04','V2_05'),P['axles']['x_mm']):
        pieces=[o for n,o in placed if n.startswith(tag)]
        for angle in SP['clamp_angles_deg']:
            a=math.radians(angle)
            measure(f'{tag} clamp {angle}',pieces,
                    (x0+SP['clamp_radius_mm']*math.cos(a),-SP['pocket_floor_y_mm']-hx['depth_mm']/2,
                     P['axles']['z_mm']+SP['clamp_radius_mm']*math.sin(a)),
                    (1,0,0),(0,0,1),hx['af_mm'],angle)
    E=v.gen.EB
    for x in (E['x0']+E['t']+3,E['x1']-E['t']-3):
        for y in (-E['post_y'],E['post_y']):
            measure(f'ebox post {x},{y}',[world['V2_09_Electronics_Box']],
                    (x,y,E['z1']-E['nut_depth']/2),(1,0,0),(0,1,0),E['nut_af'],0)
    for name,sign in (('V2_03L_Idler_Tensioner_Block',-1),('V2_03R_Idler_Tensioner_Block',1)):
        values=[]
        for x in (469.8,470.95,472.1):
            for deg in range(0,360,5):
                th=math.radians(deg)
                if sign*math.cos(th)<-0.45:continue
                d=(0,math.cos(th),math.sin(th))
                # Hex vertices along Y: flat normals offset by 30 degrees.
                relative=math.radians((deg%60)-30)
                radius=P['tensioner']['nut_across_flats_mm']/2/math.cos(relative)
                origin=(x,sign*v.gen.RAIL_Y+(radius+1e-6)*d[1],
                        P['axles']['z_mm']+(radius+1e-6)*d[2])
                spans=v.material_intervals(world[name],origin,d,20)
                values.append(max((b for a,b in spans if a<1e-6),default=0))
        v.check(min(values)>=1.6-v.EPS,name+' M4 captive-pocket directional retained walls',
                f'{len(values)} rays; min {min(values):.9f} mm; required 1.600000000')
