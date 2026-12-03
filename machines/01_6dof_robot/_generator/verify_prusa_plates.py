#!/usr/bin/env python3
"""Read-only reload, topology, bed bounds and embedded-profile verification."""
from pathlib import Path
import json
import zipfile
import numpy as np
import trimesh
ROOT=Path(__file__).resolve().parent.parent

def verify():
    report={}
    paths=sorted((ROOT/'02_print_files/prusa').glob('*.3mf'))
    assert len(paths)==5
    for p in paths:
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            config=z.read('Metadata/PrusaSlicer_config.ini').decode()
            standard=z.read('Metadata/Slic3r_PE.config').decode()
            for setting in ['printer_model = MK4','filament_type = PETG','support_material = 1','support_material_buildplate_only = 1','support_material_style = organic']:
                assert setting in config and '; '+setting in standard
        scene=trimesh.load(p,force='scene')
        boundary=nonmanifold=faces=0
        for m in scene.geometry.values():
            m=m.copy(); m.merge_vertices()
            counts=np.bincount(m.edges_unique_inverse)
            boundary+=int((counts==1).sum());nonmanifold+=int((counts>2).sum());faces+=len(m.faces)
            assert m.is_watertight
        bounds=scene.bounds
        assert boundary==nonmanifold==0
        assert np.all(bounds[0]>=-0.001) and np.all(bounds[1]<=[250,210,220])
        report[p.name]={'objects':len(scene.geometry),'triangles':faces,'open_edges':boundary,'nonmanifold_edges':nonmanifold,'bounds_mm':bounds.tolist(),'size_mm':scene.extents.tolist(),'embedded_config':True}
    return report
if __name__=='__main__':
    report=verify()
    (ROOT/'_generator/prusa_verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
