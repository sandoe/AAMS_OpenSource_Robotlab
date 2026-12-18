"""World-space OCCT positive-volume intersection audit; contact is allowed."""
from pathlib import Path
from build123d import *
import json
from OCP.gp import gp_Trsf
def transform(s, rows):
 t=gp_Trsf();t.SetValues(*[v for row in rows[:3] for v in row]);return s.moved(Location(t))
R=Path(__file__).resolve().parents[1]; C=R/'03_cad_and_drawings/cots';m=json.loads((C/'cots_manifest_v2.json').read_text());tf=json.loads((R/'_generator/assembly_transforms_v2.json').read_text())
printed=[]
for n,info in tf['parts'].items():
 s=import_step(R/f'03_cad_and_drawings/step/{n}.step')
 # Both STEP and STL exports are in print coordinates.
 s=transform(s,info['print_to_world'])
 for inst in info['instances']:printed.append((n,transform(s,inst['matrix'])))
results=[]
for q in m['instances']:
 if q['model'] not in ['608zz','nema17','mg996r','lj12a3','tcs34725','esp32','w5500','tmc2209','lm2596s','wago221']:continue
 a,b,c=q['rotation_deg'];s=Pos(*q['position'])*Rot(a,b,c)*import_step(C/f"cots_{q['model']}.step");bb=s.bounding_box()
 for n,t in printed:
  bt=t.bounding_box()
  if any(list(bb.max)[i]<=list(bt.min)[i]+1e-5 or list(bt.max)[i]<=list(bb.min)[i]+1e-5 for i in range(3)):continue
  inter=s&t;vol=abs(inter.volume) if inter else 0
  if vol>0.01:results.append({'model':q['model'],'position':q['position'],'printed':n,'intersection_mm3':round(vol,4)})
 print(q['model'],flush=True)
report={'method':'OCCT STEP intersection, print_to_world + instance matrix; positive volume threshold 0.01 mm3','collisions':results}
(C/'collision_audit_v2.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
