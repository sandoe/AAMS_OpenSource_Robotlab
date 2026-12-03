#!/usr/bin/env python3
"""Verify actual serialized plate geometry, not the pre-export meshes."""
from pathlib import Path
from itertools import combinations
import json
import zipfile
import xml.etree.ElementTree as ET
import numpy as np
import trimesh
import manifold3d as md

ROOT = Path(__file__).resolve().parents[1]

def verify():
    report = []
    for path in sorted(ROOT.rglob('*.3mf')):
        with zipfile.ZipFile(path) as z:
            config = z.read('Metadata/Slic3r_PE.config').decode()
            settings = dict(line[2:].split(' = ', 1) for line in config.splitlines() if line.startswith('; ') and ' = ' in line)
            assert settings['printer_model'] == 'MK4'
            assert settings['bed_shape'] == '0x0,250x0,250x210,0x210'
            assert settings['nozzle_diameter'] == '0.4'
            model = ET.fromstring(z.read('3D/3dmodel.model'))
        ns = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        objects = {}
        for obj in model.findall('m:resources/m:object', ns):
            vertices = [[float(v.attrib[k]) for k in ('x','y','z')] for v in obj.findall('m:mesh/m:vertices/m:vertex', ns)]
            faces = [[int(f.attrib[k]) for k in ('v1','v2','v3')] for f in obj.findall('m:mesh/m:triangles/m:triangle', ns)]
            objects[obj.attrib['id']] = trimesh.Trimesh(vertices,faces,process=True)
        meshes = []
        for item in model.findall('m:build/m:item', ns):
            mesh = objects[item.attrib['objectid']].copy()
            transform = np.eye(4)
            transform[:3,:] = np.array([float(v) for v in item.attrib['transform'].split()]).reshape(4,3).T
            mesh.apply_transform(transform)
            meshes.append(mesh)
        solids = []
        opened = nonmanifold = 0
        for mesh in meshes:
            mesh.merge_vertices()
            counts = np.bincount(mesh.edges_unique_inverse)
            opened += int(np.sum(counts == 1))
            nonmanifold += int(np.sum(counts > 2))
            assert mesh.is_volume, path
            solid = md.Manifold(md.Mesh(np.asarray(mesh.vertices, dtype=np.float32), np.asarray(mesh.faces, dtype=np.uint32)))
            assert solid.status() == md.Error.NoError, path
            solids.append(solid)
        volumes = [abs((a ^ b).volume()) for a,b in combinations(solids,2)]
        bounds = np.array([m.bounds for m in meshes])
        lo, hi = bounds[:,0].min(axis=0), bounds[:,1].max(axis=0)
        assert np.all(lo >= -1e-4) and np.all(hi <= [250.0001,210.0001,220.0001]), (path,lo,hi)
        assert opened == nonmanifold == 0, path
        assert max(volumes,default=0) < 0.0005, (path,volumes)
        row = dict(plate=str(path.relative_to(ROOT)), objects=len(meshes), pairs=len(volumes), max_overlap_mm3=max(volumes,default=0), total_overlap_mm3=sum(volumes), open_edges=opened, nonmanifold_edges=nonmanifold, span_mm=(hi-lo).tolist(), min_mm=lo.tolist(), max_mm=hi.tolist(), profile='MK4')
        report.append(row)
        print(f'{path.parent.name}/{path.name}: {len(meshes)} objects, {len(volumes)} pairs, overlap={max(volumes,default=0):.6f}, open={opened}, nonmanifold={nonmanifold}, XY={hi[0]-lo[0]:.4f}x{hi[1]-lo[1]:.4f}')
    assert len(report)==30
    (ROOT/'_generator/verify_delta_plates_report.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__ == '__main__':
    verify()
