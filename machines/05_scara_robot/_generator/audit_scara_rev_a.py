#!/usr/bin/env python3
"""Check the nominal Rev A assembly digitally, without operating hardware.

Requires CadQuery. The motor/column/spindle placements are the existing Rev A
reference. If the hardware/layout changes, update the reference with the
actual purchased parts and add swept assembly checks; this check alone is not
a print or commissioning approval.
"""
import argparse
import math
from pathlib import Path
import cadquery as cq

def box(dx, dy, dz, x, y, z):
    return cq.Workplane("XY").box(dx, dy, dz).translate((x,y,z)).val()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step-dir", type=Path, default=Path(__file__).resolve().parents[1] / "03_cad_and_drawings/step")
    d = parser.parse_args().step_dir
    names = sorted(d.glob("SCARA_*.step"))
    if len(names) != 11:
        raise SystemExit(f"Expected 11 standard STEP files, found {len(names)}")
    forms = {p.name.split("_")[1]: cq.importers.importStep(str(p)).val() for p in names}
    bad = [i for i, shape in forms.items() if not shape.isValid() or len(shape.Solids()) != 1]
    if bad:
        raise SystemExit(f"Invalid standard STEP components: {', '.join(bad)}")
    print("All 11 standard STEP parts are valid single solids.")

    column = box(20, 20, 300, 0, 0, 150)
    motor_envelope = box(42, 42, 38, 26, 0, 21)
    clash = column.intersect(motor_envelope)
    v = clash.Volume()
    if v > 1e-6:
        print(f"BLOCK: column/motor overlap {clash.BoundingBox().xlen:.2f} mm in X ({v:.0f} mm³ nominal envelopes).")

    bearing_edge_heights = [
        e.arcCenter().z for e in forms["02"].Edges()
        if e.geomType() == "CIRCLE" and abs(e.radius()-11.075) < .001
        and abs(e.arcCenter().x-26) < .001 and abs(e.arcCenter().y) < .001
    ]
    if not bearing_edge_heights:
        raise SystemExit("Cap bearing reference not found; update this Rev A check.")
    drawn_top_seat = 286 + min(bearing_edge_heights)
    drawn_end = 170 + 250/2
    gap = drawn_top_seat - drawn_end
    if gap > 0.001:
        print(f"BLOCK: ASM-00 reference screw ends {gap:.2f} mm before the upper bearing seat.")
    minimum_radius = math.sqrt(150**2 + 130**2 + 2*150*130*math.cos(math.radians(135)))
    print(f"Ideal minimum TCP radius from J1: {minimum_radius:.1f} mm with J2 limited to ±135°.")
    return int(v>1e-6 or gap>0.001)

if __name__ == "__main__":
    raise SystemExit(main())
