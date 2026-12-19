#!/usr/bin/env python3
"""Fail-closed, exported-solid connectivity acceptance gate.

No graph edge is accepted merely because a manifest declares a joint. Every
edge requires OCCT distance <= 0.01 mm. Each disconnected solid is a node,
including separate solids inside one STEP part. Contact is necessary, but
does not certify fasteners, structural strength or a working bearing.

--check-revc is a negative control and deliberately returns 1 when shelves
are disconnected. --check-plan diagnoses the approved nominal frame layout.
Rev D acceptance computes continuous translational B-Rep sweeps from the
actual exported scene; absent evidence never becomes PASS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import build123d as bd
import yaml
from asrs_revd_sweep import run_sweep

HERE = Path(__file__).resolve().parent
STEP = HERE.parent / '03_cad_and_drawings' / 'step'
TOL = 0.01


def connectivity(objects, roots):
    nodes = {}
    owners = {}
    for name, shape in objects.items():
        assert shape.is_valid, f'Invalid B-Rep: {name}'
        for i, solid in enumerate(shape.solids()):
            key = f'{name}#{i}'
            nodes[key] = solid
            owners[key] = name
    adjacency = {key: set() for key in nodes}
    edges = []
    names = list(nodes)
    boxes = {n: nodes[n].bounding_box() for n in names}
    for i, a in enumerate(names):
        for b in names[i+1:]:
            aa, bb = boxes[a], boxes[b]
            if any(tuple(aa.max)[k] + TOL < tuple(bb.min)[k] or tuple(bb.max)[k] + TOL < tuple(aa.min)[k]
                   for k in range(3)):
                continue
            distance = nodes[a].distance_to(nodes[b])
            if distance <= TOL:
                adjacency[a].add(b)
                adjacency[b].add(a)
                edges.append(dict(a=a, b=b, distance_mm=distance))
    reached = {n for n in names if owners[n] in roots}
    todo = list(reached)
    while todo:
        for nxt in adjacency[todo.pop()] - reached:
            reached.add(nxt)
            todo.append(nxt)
    return dict(nodes=len(nodes), edges=edges, reached=len(reached),
                floating=sorted(set(nodes)-reached), tolerance_mm=TOL)


def plan_objects():
    """Literal user coordinates; no invented support or invisible joints."""
    objects = {}
    def box(name, size, center):
        objects[name] = bd.Pos(*center) * bd.Box(*size)
    roots = []
    for y in (10, 185, 270):
        name = f'Base_long_{y}'
        box(name, (480,20,20), (240,y,10))
        roots.append(name)
    for x in (10,240,470):
        box(f'Base_cross_{x}', (20,240,20), (x,140,10))
    for x in (40,300):
        for y in (185,265):
            box(f'Rack_post_{x}_{y}', (20,20,320), (x,y,180))
    for z in (95,170,245):
        for y in (185,265):
            box(f'Rack_beam_{y}_{z}', (240,20,20), (170,y,z-10))
    box('Crane_bottom', (480,20,20), (240,70,30))
    for x in (10,470):
        box(f'Crane_post_{x}', (20,20,320), (x,70,200))
    box('Crane_top', (480,20,20), (240,70,370))
    box('IO_support', (64,78,94.2), (385,221,67.1))
    return objects, roots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-revc', action='store_true')
    parser.add_argument('--check-plan', action='store_true')
    args = parser.parse_args()
    revision = 'plan' if args.check_plan else ('revc' if args.check_revc else 'revd')
    report = dict(revision=revision, passed=False, errors=[])
    try:
        if args.check_plan:
            objects, roots = plan_objects()
            bases = [sh for n, sh in objects.items() if n.startswith('Base_')]
            report['scope'] = 'Nominal frame only; shelves, brackets and fasteners not modeled'
            report['rack_direct_support_gap_mm'] = {
                n: min(sh.distance_to(base) for base in bases)
                for n, sh in objects.items() if n.startswith('Rack_post_') or n == 'IO_support'}
            for name, gap in report['rack_direct_support_gap_mm'].items():
                if gap > TOL:
                    report['errors'].append(f'{name}: no direct base support; gap {gap:.3f} mm')
        else:
            entries = json.loads((STEP / f'{revision}_scene.json').read_text())
            objects = {e['name']: bd.import_step(str(STEP/e['file'])) for e in entries}
            report['files'] = {e['file']: hashlib.sha256((STEP/e['file']).read_bytes()).hexdigest()
                               for e in entries}
            roots = ([n for n in objects if n.startswith('Xrail_10')] if args.check_revc
                     else [n for n in objects if n.startswith('Base_long_')])
            assert roots, 'No physical base roots in exported scene'
        if revision == 'revd':
            required = {'X_NEMA17', 'Y_pinion_16T', 'X_lower_carriage', 'X_upper_carriage',
                        'Electronics_L_1', 'Electronics_L_2', 'X_chain_fixed_anchor',
                        'X_chain_moving_anchor', 'Z_chain_fixed_anchor', 'Z_chain_moving_anchor',
                        'X_chain', 'Z_chain'}
            required.update('Flange_'+n for n in ('X_MIN','X_MAX','Y_MIN','Y_MAX','Z_MIN','Z_MAX'))
            missing = sorted(required-set(objects))
            report['missing_components'] = missing
            if missing: report['errors'].append('Missing required assembly components: '+', '.join(missing))
            bases = [sh for n,sh in objects.items() if n.startswith('Base_')]
            report['direct_support_gap_mm'] = {n:min(sh.distance_to(base) for base in bases)
                for n,sh in objects.items() if n.startswith('Rack_post_') or n == 'IO'}
            for n,gap in report['direct_support_gap_mm'].items():
                if gap>TOL: report['errors'].append(f'{n}: base gap {gap:.6f} mm')
        report['connectivity'] = connectivity(objects, roots)
        floating = report['connectivity']['floating']
        if floating:
            report['errors'].append(f'{len(floating)} solids lack physical path to base')
        if args.check_revc:
            shelves = [n for n in floating if n.startswith('Shelf_')]
            report['negative_control_detected_shelves'] = shelves
            assert len(shelves) == 9, f'Negative control invalid: expected 9 shelves, found {len(shelves)}'
        elif not args.check_plan:
            # Never reuse Rev C motion evidence or accept a stale report.
            sweep = run_sweep(objects, entries, yaml.safe_load((HERE/'asrs_params.yaml').read_text()), report['files'])
            (HERE/'revd_sweep_report.json').write_text(json.dumps(sweep,indent=2)+'\n')
            report['sweep'] = sweep
            assert sweep['scene_sha256'] == report['files'], 'Stale sweep evidence'
            assert sweep['continuous_brep'] is True, 'Continuous B-Rep sweep required'
            assert sweep['collision_count'] == 0, f"{sweep['collision_count']} continuous B-Rep sweep collisions"
            assert sweep['targets'] == 10, 'Nine slots and IO required'
            report['sweep'] = sweep
        report['passed'] = not report['errors']
    except Exception as exc:
        report['errors'].append(f'{type(exc).__name__}: {exc}')
    path = HERE/f'{revision}_connectivity_report.json'
    path.write_text(json.dumps(report, indent=2)+'\n')
    graph = report.get('connectivity', {})
    print(f"{'PASS' if report['passed'] else 'FAIL'}: {graph.get('nodes',0)} solids; "
          f"{len(graph.get('edges',[]))} contacts; {len(graph.get('floating',[]))} floating")
    for error in report['errors']:
        print(error)
    print(path)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
