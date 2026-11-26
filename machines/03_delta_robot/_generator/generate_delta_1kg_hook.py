#!/usr/bin/env python3
"""
Optional 1.0 kg Heavy-Duty Lifting Hook (DELTA_12_Heavy_Hook_1kg) for AAMS Delta Rev H.
Mounts directly under DELTA_06_End_Effector_Platform using the 4x M3x10 holes at (+-16.0, +-9.0) mm.
Print flat on side (XZ-plane -> XY bed) in PETG with 5 perimeters & 40% gyroid infill for >10x SF at 1.0 kg.
"""
import os
import build123d as bd

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "02_print_files", "optional_1kg_hook"))
os.makedirs(OUT_DIR, exist_ok=True)

with bd.BuildPart() as hook:
    # Mounting flange matching DELTA_06 underside: 42 x 28 x 6 mm
    with bd.Locations((0.0, 0.0, 3.0)):
        bd.Box(42.0, 28.0, 6.0)
    # 4x M3 clearance holes at (+-16.0, +-9.0) mm
    for sx in (-16.0, 16.0):
        for sy in (-9.0, 9.0):
            with bd.Locations((sx, sy, 3.0)):
                bd.Cylinder(radius=1.7, height=10.0, mode=bd.Mode.SUBTRACT)
    # Central reinforced neck (12 x 12 x 22 mm downwards -> Z in [-22, 0])
    with bd.Locations((0.0, 0.0, -11.0)):
        bd.Box(12.0, 12.0, 22.0)
    # Horizontal hook cradle bar (X in [-6, +22], Y in [-6, +6], Z in [-32, -22])
    with bd.Locations((8.0, 0.0, -27.0)):
        bd.Box(28.0, 12.0, 10.0)
    # Upward anti-slip lip at tip (X in [+14, +22], Y in [-6, +6], Z in [-22, -14])
    with bd.Locations((18.0, 0.0, -18.0)):
        bd.Box(8.0, 12.0, 8.0)

part = hook.part
part = bd.fillet(part.edges().filter_by(bd.Axis.Y), radius=1.5)

stl_path = os.path.join(OUT_DIR, "DELTA_12_Heavy_Hook_1kg.stl")
step_path = os.path.join(OUT_DIR, "DELTA_12_Heavy_Hook_1kg.step")
bd.export_stl(part, stl_path)
bd.export_step(part, step_path)
print(f"Exported {stl_path} and {step_path} (bbox={part.bounding_box().size})")
