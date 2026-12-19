"""Convert installed STEP parts to temporary meshes; preserve source coordinates."""
import json
from pathlib import Path
import build123d as bd
import yaml
root=Path(__file__).resolve().parent.parent
step=root/'03_cad_and_drawings/step'
out=Path('/tmp/asrs_blender_meshes'); out.mkdir(exist_ok=True)
entries=json.loads((step/'revc_scene.json').read_text())
for prefix in ('ASRS_01','ASRS_02','ASRS_11','ASRS_12'):
    source=next(step.glob(prefix+'*.step'))
    entries.append(dict(name=prefix,file=source.name,supplemental=True))
for item in entries:
    shape=bd.import_step(str(step/item['file']))
    bd.export_stl(shape,str(out/(item['name']+'.stl')),tolerance=0.035,angular_tolerance=0.08)
    bb=shape.bounding_box(); item['bounds']=[list(bb.min),list(bb.max)]
(out/'manifest.json').write_text(json.dumps(entries,indent=2))
(out/'params.json').write_text(json.dumps(yaml.safe_load((root/'_generator/asrs_params.yaml').read_text())))
print('Exported',len(entries),'meshes')
