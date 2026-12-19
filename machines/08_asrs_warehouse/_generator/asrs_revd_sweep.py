"""Continuous translational B-Rep interference test of exported design solids.

For a linear segment, S swept by vector v equals S union all prisms of its
boundary faces along v. Relative motion reduces each pair to that construction.
No sampling, no AABB-as-collision substitution. Rotating gears and articulated
chains require separate qualification and are not certified by this test.
"""
import math
import build123d as bd

VOL_TOL=1e-5

def run_sweep(objects, entries, params, hashes):
    modes={e['name']:e['follows'] for e in entries}
    report=dict(scene_sha256=hashes, continuous_brep=True, targets=10,
                collision_count=0, segments=[], collisions=[],pair_checks=0,
                limitations=['Translational design-solid test only; no gear rotation or chain articulation qualification'])
    def delta(mode,pose,load):
        x,z,y=pose; lx,lz,ly=load
        return {'fixed':(0,0,0),'x':(x-160,0,0),'xz':(x-160,0,z-170),
                'xyz':(x-160,y,z-170),'load':(lx-160,ly,lz-169)}[mode]
    def shifted(sh,v): return sh.moved(bd.Location(v))
    def volume(sh): return sum(s.volume for s in sh.solids()) if sh is not None else 0
    cache={}
    def segment(label,a,b,la,lb):
        row=dict(label=label,start=list(a),end=list(b),collisions=[])
        report['segments'].append(row)
        names=list(objects)
        for i,n in enumerate(names):
            for m in names[i+1:]:
                # Identically moving bodies have no relative motion. Static assembly
                # penetration is a separate fit/assembly qualification, not a sweep.
                da,db=delta(modes[n],a,la),delta(modes[m],a,la)
                ea,eb=delta(modes[n],b,lb),delta(modes[m],b,lb)
                v=tuple((ea[k]-da[k])-(eb[k]-db[k]) for k in range(3))
                if sum(t*t for t in v)<1e-16: continue
                start=tuple(da[k]-db[k] for k in range(3))
                key=(n,m,start,v)
                if key not in cache:
                    shape=shifted(objects[n],start); obstacle=objects[m]
                    aa,bb=shape.bounding_box(),obstacle.bounding_box()
                    low=[min(tuple(aa.min)[k],tuple(aa.min)[k]+v[k]) for k in range(3)]
                    high=[max(tuple(aa.max)[k],tuple(aa.max)[k]+v[k]) for k in range(3)]
                    if any(min(high[k],tuple(bb.max)[k])-max(low[k],tuple(bb.min)[k])<=1e-7 for k in range(3)):
                        cache[key]=0.
                    else:
                        length=math.sqrt(sum(t*t for t in v))
                        maximum=volume(shape.intersect(obstacle))
                        for face in shape.faces():
                            # Parallel planar faces generate zero-volume prisms.
                            if face.geom_type==bd.GeomType.PLANE and abs(face.normal_at().dot(bd.Vector(v)))<1e-8: continue
                            # A cylinder side translated along its axis sweeps a
                            # surface only, just like a parallel planar face.
                            if face.geom_type==bd.GeomType.CYLINDER:
                                axis=face.axis_of_rotation.direction
                                if axis.cross(bd.Vector(v)).length < 1e-8: continue
                            prism=bd.extrude(face,amount=length,dir=v)
                            assert prism.is_valid, f'Invalid swept B-Rep for {n}'
                            maximum=max(maximum,volume(prism.intersect(obstacle)))
                        cache[key]=maximum
                report['pair_checks']+=1
                if cache[key]>VOL_TOL:
                    hit=dict(segment=label,a=n,b=m,intersection_mm3=cache[key])
                    row['collisions'].append(hit);report['collisions'].append(hit)
        print(label, 'collisions:',len(row['collisions']),flush=True)
    io=params['io_station']['pallet_rest_z_mm']
    # One-way rack AND IO are on +Y. Retrieve, deliver, release, withdraw,
    # return empty to the original slot, then proceed to the next target.
    for ci,x in enumerate(params['rack']['col_centers_x_mm'],1):
        for li,z in enumerate(params['rack']['level_rest_z_mm'],1):
            tag=f'C{ci}L{li}'; low=z-2.5; raised=z+7
            points=[((x,low,0),(x,low,80),(x,z,80),(x,z,80)),
                    ((x,low,80),(x,z+1,80),(x,z,80),(x,z,80)),
                    ((x,z+1,80),(x,raised,80),(x,z,80),(x,z+6,80)),
                    ((x,raised,80),(x,raised,0),(x,z+6,80),(x,z+6,0)),
                    ((x,raised,0),(385,raised,0),(x,z+6,0),(385,z+6,0)),
                    ((385,raised,0),(385,io+7,0),(385,z+6,0),(385,io+6,0)),
                    ((385,io+7,0),(385,io+7,80),(385,io+6,0),(385,io+6,80)),
                    ((385,io+7,80),(385,io+1,80),(385,io+6,80),(385,io,80)),
                    ((385,io+1,80),(385,io-2.5,80),(385,io,80),(385,io,80)),
                    ((385,io-2.5,80),(385,io-2.5,0),(385,io,80),(385,io,80)),
                    ((385,io-2.5,0),(x,io-2.5,0),(385,io,80),(385,io,80)),
                    ((x,io-2.5,0),(x,low,0),(385,io,80),(385,io,80))]
            for j,args in enumerate(points): segment(f'{tag}_{j+1:02}',*args)
    report['collision_count']=len(report['collisions'])
    return report
