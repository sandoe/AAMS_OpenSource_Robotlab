#!/usr/bin/env python3
"""Verify exported STEP B-Reps and a sampled, sequential loaded crane sweep.

Run with uv run --with build123d --with pyyaml python <this file>.
Only the sibling verify_asrs_3d_sweep_report.json is written. No CAD is rebuilt.
Each segment includes both endpoints with at most 2 mm between samples.
This is a discrete interference test, not a continuous collision certificate.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import sys

import build123d as bd
import yaml

HERE = Path(__file__).resolve().parent
STEP = HERE.parent / "03_cad_and_drawings" / "step"
REPORT = HERE / "verify_asrs_3d_sweep_report.json"
STEPS = 20
VOLUME_TOL = 1e-5  # mm³; contact alone is not interference
LENGTH_TOL = 1e-5


def box(size, center):
    return bd.Pos(*center) * bd.Box(*size)


def volume(shape):
    return 0.0 if shape is None else sum(s.volume for s in shape.solids())


def bounds(shape):
    bb = shape.bounding_box()
    return [*bb.min, *bb.max]


def overlap(a, b):
    # Broad phase only rejects disjoint boxes; every candidate uses OCCT B-Reps.
    aa, bb = a.bounding_box(), b.bounding_box()
    amin, amax, bmin, bmax = tuple(aa.min), tuple(aa.max), tuple(bb.min), tuple(bb.max)
    if any(min(amax[i], bmax[i]) - max(amin[i], bmin[i]) <= 0
           for i in range(3)):
        return 0.0
    result = a.intersect(b)
    return volume(result)


def verify(report):
    p=yaml.safe_load((HERE/'asrs_params.yaml').read_text())
    report['parameters_sha256']=hashlib.sha256((HERE/'asrs_params.yaml').read_bytes()).hexdigest()
    entries=json.loads((STEP/'revc_scene.json').read_text())
    objects={}; follows={}
    for e in entries:
        path=STEP/e['file']; shape=bd.import_step(str(path))
        assert shape.is_valid and shape.solids(), e['name']
        objects[e['name']]=shape; follows[e['name']]=e['follows']
        report['files'].append(dict(file=e['file'],sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    assembly_path=STEP/'ASRS_00_Full_Assembly_RevC.step'
    assembly=bd.import_step(str(assembly_path))
    exported=[(bounds(sh),volume(sh)) for sh in assembly.solids()]
    expected=[(bounds(sh),volume(sh)) for obj in objects.values() for sh in obj.solids()]
    assert len(exported)==len(expected), 'Assembly/scene solid count differs'
    for bb,v in expected:
        assert any(all(abs(a-b)<LENGTH_TOL for a,b in zip(bb,eb)) and abs(v-ev)<VOLUME_TOL for eb,ev in exported), 'Scene differs from assembly STEP'
    report['assembly_sha256']=hashlib.sha256(assembly_path.read_bytes()).hexdigest()
    # All tested shapes are imported exports, including bridge gussets, carriage,
    # entire fork/rack, motors, screw, guide and the installed shelf modules.
    report['static_objects']=[n for n in objects if follows[n]=='fixed']
    report['limitations']=['Discrete B-Rep samples at <=2 mm; no continuous collision certificate',
        'Mounting interfaces and intended guide engagement listed explicitly below',
        'COTS motor/rail/mast geometry is simplified; manufacturing and load qualification required',
        'Chain articulation, wheels, fasteners, mounting brackets and gear mesh are not qualified by this scene',
        'Rigid X-following parts are not checked against one another; fixed-fixed assembly joints are excluded']
    interfaces=set()
    report['mounting_interfaces']=[sorted(x) for x in interfaces]
    pair_cache={}
    def run(label,start,end,load_start,load_end):
        steps=max(1,math.ceil(max(abs(b-a) for a,b in zip(start,end))/2))
        row=dict(segment=label,start_mm=start,end_mm=end,samples=steps+1,collisions=[])
        report['segments'].append(row)
        for i in range(steps+1):
            t=i/steps; x,z,y=[a+(b-a)*t for a,b in zip(start,end)]
            assert p['axes']['x_axis']['travel_min_mm'] <= x <= p['axes']['x_axis']['travel_max_mm']
            assert p['axes']['z_axis']['travel_min_mm'] <= z <= p['axes']['z_axis']['travel_max_mm']
            assert -80 <= y <= 80
            lx,lz,ly=[a+(b-a)*t for a,b in zip(load_start,load_end)]
            placed={}; deltas={}
            for n,sh in objects.items():
                mode=follows[n]
                delta={'fixed':(0,0,0),'x':(x-160,0,0),'xz':(x-160,0,z-170),
                       'xyz':(x-160,y,z-170),'load':(lx-160,ly,lz-169)}[mode]
                placed[n]=sh.moved(bd.Location(delta)); deltas[n]=delta
            boxes={n:bounds(sh) for n,sh in placed.items()}
            names=list(objects)
            for ai,n in enumerate(names):
                for m in names[ai+1:]:
                    # Fixed-fixed connections are not motion interference.
                    if follows[n]=='fixed' and follows[m]=='fixed': continue
                    if frozenset((n,m)) in interfaces: continue
                    if follows[n]==follows[m]=='x': continue
                    report['pair_checks']+=1
                    aa,bb=boxes[n],boxes[m]
                    if any(min(aa[k+3],bb[k+3])-max(aa[k],bb[k])<=0 for k in range(3)): continue
                    key=(n,m,tuple(round(a-b,7) for a,b in zip(deltas[n],deltas[m])))
                    if key not in pair_cache: pair_cache[key]=overlap(placed[n],placed[m])
                    v=pair_cache[key]
                    if v>VOLUME_TOL:
                        row['collisions'].append(dict(step=i,pose_x_z_y_mm=[x,z,y],moving=n,obstacle=m,volume_mm3=v))
        print(label, len(row['collisions']), flush=True)
        (HERE/'revc_sweep_progress.json').write_text(json.dumps(report,indent=2))
        if '--fail-fast' in sys.argv and row['collisions']:
            report['collision_count']=sum(len(s['collisions']) for s in report['segments'])
            raise ValueError('First colliding segment; diagnostic early exit')
    # For every rack slot: empty insertion under stationary pallet, lift/contact,
    # loaded retraction, sequential X/Z travel, front delivery, lower and retract.
    for cx in p['rack']['col_centers_x_mm']:
        for rest in p['rack']['level_rest_z_mm']:
            entry=rest-2.5; raised=rest+7; io=p['io_station']['pallet_rest_z_mm']
            tag=f'C{cx}_Z{rest}'
            parked=(cx,rest,80); carried=(cx,raised-1,80)
            run(tag+'_insert',(cx,entry,0),(cx,entry,80),parked,parked)
            # Pallet remains at rest until the flange touches its roof at z=rest+1.
            run(tag+'_takeup',(cx,entry,80),(cx,rest+1,80),parked,parked)
            run(tag+'_lift',(cx,rest+1,80),(cx,raised,80),parked,carried)
            run(tag+'_retract',(cx,raised,80),(cx,raised,0),carried,(cx,raised-1,0))
            run(tag+'_X_to_IO',(cx,raised,0),(345,raised,0),(cx,raised-1,0),(345,raised-1,0))
            run(tag+'_Z_to_IO',(345,raised,0),(345,io+7,0),(345,raised-1,0),(345,io+6,0))
            run(tag+'_front',(345,io+7,0),(345,io+7,-80),(345,io+6,0),(345,io+6,-80))
            run(tag+'_deposit',(345,io+7,-80),(345,io+1,-80),(345,io+6,-80),(345,io,-80))
            run(tag+'_release',(345,io+1,-80),(345,io-2.5,-80),(345,io,-80),(345,io,-80))
            run(tag+'_empty_return',(345,io-2.5,-80),(345,io-2.5,0),(345,io,-80),(345,io,-80))
    count=sum(len(s['collisions']) for s in report['segments'])
    report['collision_count']=count
    if count: report['errors'].append(f'{count} sampled B-Rep interferences')


def main():
    report = {"timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "files": [], "segments": [], "pair_checks": 0, "errors": []}
    try:
        verify(report)
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
    report["passed"] = not report["errors"]
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")
    print(f"{'PASS' if report['passed'] else 'FAIL'}: {len(report['files'])} STEP files, "
          f"{len(report['segments'])} segments, {report['pair_checks']} pair checks. Report: {REPORT}")
    for error in report["errors"]:
        print(error, file=sys.stderr)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
