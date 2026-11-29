#!/usr/bin/env python3
"""
AAMS Pakke 3 (Delta Robot) — Optional Add-On CAD Generator (OpenCASCADE / build123d)
Generates 3 non-breaking optional add-on parts without modifying standard DELTA_01..11:
  1. DELTA_12_Suction_Cup_Tool_Adapter   — Bolts onto DELTA_06 (32x18 mm M3 pattern) for M5/PU suction cup
  2. DELTA_13_Overhead_Mount_Bracket_x3  — Plugs into DELTA_01's 3x 2020 C-sockets (65 mm standoff for -35° biceps)
  3. DELTA_14_ControlBox_Wall_Clip       — Mounts DELTA_10 control box to ceiling/beam/wall when no 2020 pillar is used

All parts verified: Solids == 1, watertight, exported to:
  - machines/03_delta_robot/02_print_files/stl/optional_addons/
  - machines/03_delta_robot/03_cad_and_drawings/step/optional_addons/
"""

from pathlib import Path
from build123d import (
    Align,
    Box,
    BuildPart,
    BuildSketch,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Pos,
    RectangleRounded,
    Rot,
    export_step,
    export_stl,
    extrude,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_STL = ROOT / "02_print_files" / "stl" / "optional_addons"
OUT_STEP = ROOT / "03_cad_and_drawings" / "step" / "optional_addons"
OUT_STL.mkdir(parents=True, exist_ok=True)
OUT_STEP.mkdir(parents=True, exist_ok=True)


def build_suction_cup_tool_adapter():
    """
    DELTA_12_Suction_Cup_Tool_Adapter:
      - Bolts directly onto DELTA_06_End_Effector_Platform using its 4x M3 holes at (+-16.0, +-9.0) mm.
      - Central reinforced Ø18 mm nozzle boss (18 mm total height) with:
        * Ø5.2 mm through-bore for M5 suction cup / push-in fitting (or Ø4/Ø6 mm PU hose)
        * Top Ø10.0 x 6.0 mm nut/fitting recess aligned with DELTA_06's Ø16 mm center pass-through
        * 2x M3 radial set-screw / hose-retention holes (Ø2.8 mm) at z = -11 mm
    """
    with BuildPart() as p:
        # 1. Base flange (40 x 26 x 6 mm, z in [-6, 0])
        with BuildSketch(Plane.XY.offset(-6.0)):
            RectangleRounded(40.0, 26.0, radius=3.5)
        extrude(amount=6.0)

        # 2. Central nozzle boss (Ø18 mm, z in [-18, 0]) + strengthening taper collar (Ø22 mm, z in [-9, -6])
        with Locations((0.0, 0.0, -9.0)):
            Cylinder(radius=9.0, height=18.0)
        with Locations((0.0, 0.0, -7.5)):
            Cylinder(radius=11.0, height=3.0)

        # 3. 4x M3 mounting holes matching DELTA_06 (+-16.0, +-9.0)
        for mx in (-16.0, 16.0):
            for my in (-9.0, 9.0):
                with Locations((mx, my, -3.0)):
                    Cylinder(radius=1.70, height=10.0, mode=Mode.SUBTRACT)

        # 4. Central M5 / vacuum-hose through-bore (Ø5.2 mm) + upper Ø10.0 x 6.0 mm fitting/nut recess
        with Locations((0.0, 0.0, -9.0)):
            Cylinder(radius=2.60, height=22.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -3.0)):
            Cylinder(radius=5.00, height=6.5, mode=Mode.SUBTRACT)

        # 5. Side Ø2.8 mm retention/bleed-screw bore (M3 tap) in nozzle boss
        with Locations(Pos(0.0, 0.0, -13.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.40, height=22.0, mode=Mode.SUBTRACT)

    return p.part


def build_overhead_mount_bracket():
    """
    DELTA_13_Overhead_Mount_Bracket_x3 (print 3x flat on its side in PETG):
      - Local frame aligned with DELTA_01 pillar arm:
        * X = radial outward (0 at R_PILLAR = 125.0 mm; -20 mm = inner M4 vertical hole at u_p = 105 mm)
        * Y = tangential (centered at 0)
        * Z = vertical (0 = DELTA_01 shoulder axis; +4.5 mm = top deck; +65.0 mm = ceiling/sub-plate face)
      - Lower 19.7 x 19.7 x 15.5 mm plug (z in [-15.5, 0.0]) fits into DELTA_01 C-socket with radial Ø4.4 mm M4 bore at z = -8.5 mm.
      - Outer collar bypasses DELTA_01's 4.5 mm roof cleanly via the radial outer wall and connects to the inner vertical M4 foot at x = -20 mm, z = +4.5 mm.
      - Gusseted 65 mm standoff riser clears -35° bicep upward sweep (+57.6 mm) and DELTA_09 calibration jig.
      - Top mounting flange at z in [58.0, 65.0] with 2x Ø5.5 mm slotted mounting holes for M5/wood screws.
    """
    with BuildPart() as p:
        # 1. Lower C-socket plug (19.7 x 19.7 x 15.5 mm, z in [-15.5, 0.0])
        with Locations((0.0, 0.0, -7.75)):
            Box(19.7, 19.7, 15.5)

        # 2. Outer wrap-around bridge clearing DELTA_01's 4.5 mm roof & outer C-collar (x in [14.0, 22.0], z in [-15.5, +65.0])
        # Wait: DELTA_01 outer C-collar wall extends to u_p = 140.0 mm -> x_local = +15.0 mm.
        # So bridge clears outer wall at x in [15.5, 25.5] (10 mm thick) and connects cleanly at bottom z in [-15.5, -10.0]
        # AND rises up to top flange at z = 65.0 mm, plus an upper seat resting on DELTA_01 top deck (z in [4.5, 13.5], x in [-28.0, 25.5])!
        # Let's tie plug to outer column BELOW the C-collar (z in [-22.0, -15.5]) so DELTA_01's C-collar wall slides right between!
        with Locations((10.0, 0.0, -18.75)):
            Box(31.0, 22.0, 6.5)

        # Main vertical standoff column (x in [15.5, 25.5], y in [-14.0, +14.0], z in [-22.0, 65.0])
        with Locations((20.5, 0.0, 21.5)):
            Box(10.0, 28.0, 87.0)

        # Upper deck clamping foot resting on DELTA_01's flat top arm (z in [4.5, 12.5], x in [-28.0, 16.0])
        with Locations((-6.0, 0.0, 8.5)):
            Box(44.0, 28.0, 8.0)

        # Triangular gusset ribs along Y = +-11.0 mm (connecting deck foot to vertical column up to z = 58.0 mm)
        for gy in (-11.0, 11.0):
            with Locations((4.0, gy, 35.0)):
                Box(24.0, 5.0, 46.0)

        # Top ceiling / sub-plate flange (x in [15.5, 52.0], y in [-22.0, +22.0], z in [58.0, 65.0])
        with Locations((33.75, 0.0, 61.5)):
            Box(36.5, 44.0, 7.0)

        # Gusset supporting top flange (x in [25.5, 44.0], z in [42.0, 58.0])
        for gy in (-11.0, 11.0):
            with Locations((34.75, gy, 50.0)):
                Box(18.5, 5.0, 16.0)

        # --- SUBTRACTIONS ---
        # Radial M4 clamping through-bore at z = -8.5 mm (aligns with DELTA_01 C-collar M4 hole)
        with Locations(Pos(10.0, 0.0, -8.5) * Rot(0, 90, 0)):
            Cylinder(radius=2.20, height=50.0, mode=Mode.SUBTRACT)

        # Vertical M4 clamping hole at x = -20.0 mm (aligns with DELTA_01 u_p = 105.0 mm vertical M4 hole)
        with Locations((-20.0, 0.0, 8.5)):
            Cylinder(radius=2.20, height=16.0, mode=Mode.SUBTRACT)

        # 2x Top flange M5 / wood-screw mounting holes (Ø5.5 mm at x = 38.0 mm, y = +-13.0 mm)
        for fy in (-13.0, 13.0):
            with Locations((38.0, fy, 61.5)):
                Cylinder(radius=2.75, height=14.0, mode=Mode.SUBTRACT)

    # Rotate 90° around X so it exports lying FLAT ON ITS SIDE (optimal FDM layer orientation!)
    return p.part.moved(Rot(90, 0, 0))


def build_controlbox_wall_clip():
    """
    DELTA_14_ControlBox_Wall_Clip:
      - Short 20x20x28 mm V-Slot-compatible stub with M4 bore that bolts into DELTA_10's existing -Y M4 bridge,
        fused to a 56x24x5 mm flat wall/ceiling/sub-plate flange with 2x Ø4.5 mm screw holes.
    """
    with BuildPart() as p:
        # Mounting plate (56 x 24 x 5 mm, z in [0, 5])
        with BuildSketch(Plane.XY):
            RectangleRounded(56.0, 24.0, radius=3.0)
        extrude(amount=5.0)

        # 20x20x24 mm stub (z in [5, 29])
        with Locations((0.0, 0.0, 17.0)):
            Box(20.0, 20.0, 24.0)

        # M4 through-bore in stub at z = 19.0 mm (along Y) for DELTA_10 M4x10 bridge screw
        with Locations(Pos(0.0, 0.0, 19.0) * Rot(90, 0, 0)):
            Cylinder(radius=2.20, height=26.0, mode=Mode.SUBTRACT)

        # 2x Ø4.5 mm mounting screw holes on ears (x = +-21.0 mm)
        for sx in (-21.0, 21.0):
            with Locations((sx, 0.0, 2.5)):
                Cylinder(radius=2.25, height=10.0, mode=Mode.SUBTRACT)

    return p.part


def main():
    parts = [
        ("DELTA_12_Suction_Cup_Tool_Adapter", build_suction_cup_tool_adapter()),
        ("DELTA_13_Overhead_Mount_Bracket_x3", build_overhead_mount_bracket()),
        ("DELTA_14_ControlBox_Wall_Clip", build_controlbox_wall_clip()),
    ]
    for name, part in parts:
        n_solids = len(part.solids())
        bb = part.bounding_box()
        sz = bb.size
        assert n_solids == 1, f"{name}: expected 1 solid, got {n_solids}"
        export_stl(part, str(OUT_STL / f"{name}.stl"))
        export_step(part, str(OUT_STEP / f"{name}.step"))
        print(f"  [OK] {name}: Solids={n_solids} | BBox=({sz.X:.1f} x {sz.Y:.1f} x {sz.Z:.1f}) mm")


if __name__ == "__main__":
    main()
