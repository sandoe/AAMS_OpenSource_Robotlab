#!/usr/bin/env python3
"""
==============================================================================
AAMS OpenSource Robotlab — Optional 3D-Printed Tool & Conveyor Sensor Add-Ons
OpenCASCADE (`build123d`) B-Rep CAD Generator
==============================================================================
Generates 8 non-breaking optional add-on parts exported ONLY into
`optional_addons/` subdirectories (never touching core `step/*.step` or
`stl/*.stl` files):

1. Delta Tools (`machines/03_delta_robot/.../optional_addons/`):
   - DELTA_15_Electromagnet_Tool_Adapter  (DELTA_06 32x18 mm M3 @ +-16, +-9)
   - DELTA_16_Pen_Plotter_Tool_Adapter    (DELTA_06 32x18 mm M3 @ +-16, +-9)

2. 6-DOF Tools (`machines/01_6dof_robot/.../optional_addons/`):
   - DOF6_OPT_01_Suction_Cup_Tool         (J6_QUICK_CHANGE quarter-turn bayonet)
   - DOF6_OPT_02_Pen_Calibration_Tool     (J6_QUICK_CHANGE quarter-turn bayonet)

3. Conveyor Sensor Mounts (`machines/02_modular_conveyor/.../optional_addons/`):
   - CONV_OPT_01_Inductive_M12_Mount      (2020 V-Slot M4 ear + M12 clamp)
   - CONV_OPT_02_TCS34725_Color_Sensor_Mount (2020 V-Slot M4 ear + 8 mm shroud)
   - CONV_OPT_03_VL53L0X_ToF_Laser_Mount  (2020 V-Slot M4 ear + 19 mm C-C)
   - CONV_OPT_04_HCSR04_Ultrasonic_Mount  (2020 V-Slot M4 ear + 2x Ø16.6 @ 26 mm)

Every part is verified for `len(part.solids()) == 1` before export.
"""

from pathlib import Path
from build123d import (
    Box,
    BuildPart,
    BuildSketch,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    RegularPolygon,
    Rot,
    export_step,
    export_stl,
    extrude,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
MACHINES = REPO_ROOT / "machines"

DELTA_STL = MACHINES / "03_delta_robot" / "02_print_files" / "stl" / "optional_addons"
DELTA_STEP = MACHINES / "03_delta_robot" / "03_cad_and_drawings" / "step" / "optional_addons"

DOF6_STL = MACHINES / "01_6dof_robot" / "02_print_files" / "stl" / "optional_addons"
DOF6_STEP = MACHINES / "01_6dof_robot" / "03_cad_and_drawings" / "step" / "optional_addons"

CONV_STL = MACHINES / "02_modular_conveyor" / "02_print_files" / "stl" / "optional_addons"
CONV_STEP = MACHINES / "02_modular_conveyor" / "03_cad_and_drawings" / "step" / "optional_addons"

for d in (DELTA_STL, DELTA_STEP, DOF6_STL, DOF6_STEP, CONV_STL, CONV_STEP):
    d.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# Helper builders
# ==============================================================================

def _add_delta06_flange():
    """Adds standard DELTA_06 40x26x6 mm rounded flange (z in [-6, 0])."""
    with BuildSketch(Plane.XY.offset(-6.0)) as sk:
        RectangleRounded(40.0, 26.0, radius=3.5)
    extrude(sk.sketch, amount=6.0)


def _cut_delta06_holes():
    """Subtracts 4x M3 clearance holes (Ø3.4 mm) at (+-16.0, +-9.0)."""
    for mx in (-16.0, 16.0):
        for my in (-9.0, 9.0):
            with Locations((mx, my, -3.0)):
                Cylinder(radius=1.70, height=12.0, mode=Mode.SUBTRACT)


def _add_j6_bayonet_collar():
    """
    Adds the outer cylindrical receiver collar matching Pakke 1 `G1` / `J6_QUICK_CHANGE`
    (Ø30.0 mm, z in [0.0, 14.0]; z = 0.0 mates flush against J6_QUICK_CHANGE).
    """
    with Locations((0.0, 0.0, 7.0)):
        Cylinder(radius=15.0, height=14.0)


def _cut_j6_bayonet_receiver():
    """
    Subtracts the exact Pakke 1 `J6_QUICK_CHANGE` quarter-turn bayonet socket:
      - Spigot bore: R = 9.80 mm (Ø19.6 mm), z in [0.0, 10.0] (clears R=9.50 spigot)
      - Insertion keyway slots: 6.6 x 24.6 mm along Y, z in [0.0, 8.3] (clears 5.8x23.6 wings)
      - Quarter-turn annular locking chamber: R = 12.75 mm, z in [4.8, 8.2]
      - Radial M3 lock-screw bore (Ø3.2 mm) + Ø6.4 mm outer spotface at z = 3.0 mm along +Y
      - 0-deg alignment notch at (0, +14.5, z in [0, 2.0])
    """
    # Spigot bore
    with Locations((0.0, 0.0, 4.75)):
        Cylinder(radius=9.80, height=10.5, mode=Mode.SUBTRACT)
    # Insertion keyways (along Y, 90° offset from locked wings)
    # Round 2: nøglespor topper nu i kammerets loft (z=8.2) i stedet for 0.1 mm over
    with Locations((0.0, 0.0, 3.85)):
        Box(6.6, 24.6, 8.7, mode=Mode.SUBTRACT)
    # Quarter-turn annular locking chamber
    with Locations((0.0, 0.0, 6.5)):
        Cylinder(radius=12.75, height=3.4, mode=Mode.SUBTRACT)
    # Radial M3 lock-screw bore + outer spotface at z = 3.0 mm along +Y
    # Round 2: boring/spotface løftet til z=3.3 (gulv >= 1.7 mm over monteringsfladen; spotface R3.5 åbner rent mod fladen)
    with Locations(Pos(0.0, 11.5, 3.3) * Rot(90, 0, 0)):
        Cylinder(radius=1.60, height=14.0, mode=Mode.SUBTRACT)
    # Round 2: spotface fjernet (R3.5 brød igennem monteringsfladen z=0 og gav 0.03 mm slivers)
    # Round 2: låseskruens boring løber nu ind i det kvarte-drejnings-kammer via en 3.2 mm slids (ingen 0.2 mm skillevæg mellem boring og kammergulv)
    with Locations((0.0, 10.25, 4.6)):
        Box(3.2, 11.5, 2.6, mode=Mode.SUBTRACT)   # y 4.5..16.0, åben mod ydersiden
    # Round 2: 0° indeksnotch (2.2x3.0x2.0 mm) fjernet - efterlod 0.01-0.4 mm tynde rester mod nøglespor og spotface


def _add_vslot_m4_mounting_ear():
    """
    Standardized Conveyor / 2020 V-Slot M4 Mounting Foot:
      - Foot plate: X in [-20.0, +20.0] (40.0 mm), Y in [0.0, 6.0] (6.0 mm thick), Z in [0.0, 20.0] (20.0 mm tall)
      - Back face (Y = 0.0) mates against 2020 V-Slot side face with a 5.4 x 1.8 mm anti-rotation
        V-Slot alignment tongue between the two M4 holes (X in [-5.5, +5.5], Y in [-1.8, 0.0], Z in [7.3, 12.7]).
    """
    with BuildSketch(Plane(origin=(0.0, 0.0, 10.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))) as sk:
        RectangleRounded(40.0, 20.0, radius=3.0)
    extrude(sk.sketch, amount=6.0)
    # V-Slot alignment tongue protruding 1.8 mm into the 6.0 mm V-Slot channel
    with Locations((0.0, -0.9, 10.0)):
        Box(11.0, 1.8, 5.4)


def _cut_vslot_m4_holes():
    """Subtracts 2x M4 clearance holes (Ø4.4 mm) @ 20.0 mm C-C + Ø8.0 mm shallow washer spotfaces."""
    for mx in (-10.0, 10.0):
        with Locations(Pos(mx, 3.0, 10.0) * Rot(90, 0, 0)):
            Cylinder(radius=2.20, height=16.0, mode=Mode.SUBTRACT)
        with Locations(Pos(mx, 5.8, 10.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.00, height=1.6, mode=Mode.SUBTRACT)


# ==============================================================================
# 1. DELTA ROBOT OPTIONAL TOOLS
# ==============================================================================

def build_delta_15_electromagnet():
    """
    DELTA_15_Electromagnet_Tool_Adapter:
      - 40x26x6 mm rounded flange matching DELTA_06 (+-16, +-9 M3 pattern)
      - Ø24 mm cup/boss (z in [-12, 0]) with Ø20.6 x 3.0 mm centering pocket for P20/15 electromagnet
      - Center M4/M3 bolt through-bore (Ø4.3 mm) + top Ø9.0 x 3.0 mm bolt-head recess
      - Side + vertical cable routing slot (4.0 mm wide) so P20/15 leads exit cleanly without pinching
    """
    with BuildPart() as p:
        _add_delta06_flange()

        # Ø24 mm cup/boss protruding below flange (z in [-12.0, 0.0])
        with Locations((0.0, 0.0, -6.0)):
            Cylinder(radius=12.0, height=12.0)

        # 4x DELTA_06 M3 mounting holes
        _cut_delta06_holes()

        # Lower centering pocket for Ø20x15 mm P20/15 electromagnet (Ø20.6 mm, depth 3.0 mm, z in [-12.0, -9.0])
        with Locations((0.0, 0.0, -10.5)):
            Cylinder(radius=10.30, height=3.2, mode=Mode.SUBTRACT)

        # Center M3/M4 mounting bolt bore (Ø4.3 mm) + top screw-head counterbore (Ø9.0 x 3.0 mm)
        with Locations((0.0, 0.0, -6.0)):
            Cylinder(radius=2.15, height=16.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -1.5)):
            Cylinder(radius=4.50, height=3.2, mode=Mode.SUBTRACT)

        # Cable slot along +Y rim of cup and up through flange (clear of (+-16, +-9) M3 holes!)
        with Locations((0.0, 10.5, -8.5)):
            Box(4.2, 6.0, 8.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 9.5, -3.0)):
            Box(4.2, 4.5, 8.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_16_pen_plotter():
    """
    DELTA_16_Pen_Plotter_Tool_Adapter:
      - 40x26x6 mm rounded flange matching DELTA_06 (+-16, +-9 M3 pattern)
      - Vertical Ø13.0 mm pen sleeve (height 26.0 mm, OD Ø19.0 mm, z in [-26.0, 0.0])
      - Reinforced flange transition collar (Ø22.0 mm, z in [-9.0, -6.0])
      - Radial M3 thumb-screw clamp boss on +X with Ø2.8 mm tap bore at z = -16.0 mm
    """
    with BuildPart() as p:
        _add_delta06_flange()

        # Vertical pen sleeve body (OD Ø19.0 mm, z in [-26.0, 0.0]) + collar (OD Ø22.0 mm, z in [-9.0, -6.0])
        with Locations((0.0, 0.0, -13.0)):
            Cylinder(radius=9.50, height=26.0)
        with Locations((0.0, 0.0, -7.5)):
            Cylinder(radius=11.00, height=3.0)

        # Radial M3 thumb-screw clamp boss on +X (gives 5.5 mm solid thread engagement)
        with Locations((10.5, 0.0, -16.0)):
            Box(4.5, 9.0, 10.0)

        # 4x DELTA_06 M3 mounting holes
        _cut_delta06_holes()

        # Vertical Ø13.0 mm through-bore for standard Ø10-12 mm whiteboard/felt markers
        with Locations((0.0, 0.0, -13.0)):
            Cylinder(radius=6.50, height=30.0, mode=Mode.SUBTRACT)

        # Radial M3 thumb-screw clamp hole (Ø2.8 mm tap) at z = -16.0 mm
        with Locations(Pos(9.5, 0.0, -16.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.40, height=10.0, mode=Mode.SUBTRACT)

    return p.part


# ==============================================================================
# 2. 6-DOF ROBOT OPTIONAL TOOLS (J6_QUICK_CHANGE BAYONET INTERFACE)
# ==============================================================================

def build_dof6_opt_01_suction_cup():
    """
    DOF6_OPT_01_Suction_Cup_Tool:
      - Exact Pakke 1 `J6_QUICK_CHANGE` quarter-turn bayonet receiver collar (Ø30x14 mm)
      - Reinforced Ø18.0 mm nozzle boss (z in [14.0, 32.0]) + Ø22.0 mm transition collar
      - Ø5.2 mm M5/PU vacuum hose through-bore
      - Ø10.0 x 6.0 mm top/internal nut recess (accessible from bayonet bore) + radial M3 set-screw bore
    """
    with BuildPart() as p:
        _add_j6_bayonet_collar()

        # Transition collar (Ø22 mm, z in [14, 17]) + reinforced Ø18 mm nozzle boss (z in [14, 32])
        with Locations((0.0, 0.0, 15.5)):
            Cylinder(radius=11.00, height=3.0)
        with Locations((0.0, 0.0, 23.0)):
            Cylinder(radius=9.00, height=18.0)

        # Cut J6 quick-change bayonet socket
        _cut_j6_bayonet_receiver()

        # Central Ø5.2 mm M5 / vacuum hose through-bore
        with Locations((0.0, 0.0, 21.0)):
            Cylinder(radius=2.60, height=26.0, mode=Mode.SUBTRACT)

        # Internal Ø10.0 x 6.0 mm nut/fitting recess (z in [10.0, 16.0], coaxial with J6 conduit)
        with Locations((0.0, 0.0, 13.0)):
            Cylinder(radius=5.00, height=6.2, mode=Mode.SUBTRACT)

        # Radial Ø2.8 mm M3 retention/bleed screw tap hole at z = 26.0 mm
        with Locations(Pos(0.0, 0.0, 26.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.40, height=22.0, mode=Mode.SUBTRACT)

    return p.part


def build_dof6_opt_02_pen_calibration():
    """
    DOF6_OPT_02_Pen_Calibration_Tool:
      - Exact Pakke 1 `J6_QUICK_CHANGE` quarter-turn bayonet receiver collar (Ø30x14 mm)
      - Vertical Ø13.0 mm marker / calibration-pointer sleeve (height 26.0 mm, z in [14.0, 40.0])
      - Positive depth stop at z = 14.0 mm with Ø4.0 mm vent/pass-through hole
      - Radial M3 clamp boss with Ø2.8 mm tap bore at z = 27.0 mm
    """
    with BuildPart() as p:
        _add_j6_bayonet_collar()

        # Transition collar (Ø22 mm, z in [14, 17]) + vertical sleeve (OD Ø19 mm, z in [14, 40])
        with Locations((0.0, 0.0, 15.5)):
            Cylinder(radius=11.00, height=3.0)
        with Locations((0.0, 0.0, 27.0)):
            Cylinder(radius=9.50, height=26.0)

        # Radial M3 clamp boss on +X
        with Locations((10.5, 0.0, 27.0)):
            Box(4.5, 9.0, 10.0)

        # Cut J6 quick-change bayonet socket
        _cut_j6_bayonet_receiver()

        # Ø13.0 mm marker/pointer bore (depth 26.0 mm, z in [14.0, 40.5])
        with Locations((0.0, 0.0, 27.5)):
            Cylinder(radius=6.50, height=27.0, mode=Mode.SUBTRACT)

        # Central Ø4.0 mm vent/wire relief through bulkhead (z in [9.5, 14.5])
        with Locations((0.0, 0.0, 12.0)):
            Cylinder(radius=2.00, height=6.0, mode=Mode.SUBTRACT)

        # Radial Ø2.8 mm M3 clamp tap bore at z = 27.0 mm
        with Locations(Pos(9.5, 0.0, 27.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.40, height=10.0, mode=Mode.SUBTRACT)

    return p.part


# ==============================================================================
# 3. CONVEYOR SENSOR MOUNTS (STANDARDIZED M4 2020 V-SLOT / FRAME-RAIL EAR)
# ==============================================================================

def build_conv_opt_01_inductive_m12():
    """
    CONV_OPT_01_Inductive_M12_Mount:
      - Standardized 40x20x6 mm M4 2020 V-Slot mounting ear (2x Ø4.4 mm @ 20 mm C-C + V-Slot tongue)
      - Heavy-duty gusseted L-arm with Ø12.4 mm bore + clamp slot + M3 pinch bolt & hex nut pocket
        for industrial M12 inductive proximity sensor (e.g. LJ12A3-4-Z/BX).
    """
    with BuildPart() as p:
        _add_vslot_m4_mounting_ear()

        # Horizontal L-arm extending in +Y from Y=6.0 to Y=34.0 (Z in [0.0, 8.0], width 24.0 mm)
        with Locations((0.0, 20.0, 4.0)):
            Box(24.0, 28.0, 8.0)

        # Twin triangular stiffening gussets at X = +-9.5 mm (clear of M4 holes at +-10? Wait: M4 hole edge is +-12.2,
        # washer spotface R=4 -> +-14.0, inner edge +-6.0! Put gussets at X = +-4.5 mm -> 100% clear of M4 heads!)
        for gx in (-4.5, 4.5):
            with BuildSketch(Plane(origin=(gx - 1.5, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))) as sk_g:
                Polygon([(6.0, 8.0), (24.0, 8.0), (6.0, 20.0)], align=None)
            extrude(sk_g.sketch, amount=3.0)

        # M12 clamping boss centered at (0.0, 34.0), OD Ø23.0 mm (R=11.5), Z in [0.0, 12.0]
        with Locations((0.0, 34.0, 6.0)):
            Cylinder(radius=11.50, height=12.0)

        # Front pinch-clamp ears extending to Y = 50.0 mm
        with Locations((0.0, 44.0, 6.0)):
            Box(12.0, 12.0, 12.0)

        # Cut M4 V-Slot mounting holes
        _cut_vslot_m4_holes()

        # Ø12.4 mm (R=6.20 mm) M12 inductive sensor bore
        with Locations((0.0, 34.0, 6.0)):
            Cylinder(radius=6.20, height=16.0, mode=Mode.SUBTRACT)

        # Axial clamp slot (1.8 mm wide) through front pinch ears
        with Locations((0.0, 45.0, 6.0)):
            Box(1.8, 14.0, 16.0, mode=Mode.SUBTRACT)

        # Tangential Ø3.4 mm M3 pinch-bolt bore + M3 hex nut pocket at Y = 46.5, Z = 6.0
        with Locations(Pos(0.0, 46.5, 6.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.70, height=18.0, mode=Mode.SUBTRACT)
        with BuildSketch(Plane(origin=(3.6, 46.5, 6.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))) as sk_hex:
            RegularPolygon(radius=3.35, side_count=6)
        extrude(sk_hex.sketch, amount=3.0, mode=Mode.SUBTRACT)

    return p.part


def build_conv_opt_02_tcs34725():
    """
    CONV_OPT_02_TCS34725_Color_Sensor_Mount:
      - Standardized 40x20x6 mm M4 2020 V-Slot mounting ear
      - Gusseted arm to 26x26x5 mm carrier plate for 20.4x20.4 mm TCS34725 RGB sensor PCB
      - 2x Ø2.8 mm M2.5/M3 holes @ 15.24 mm C-C, 7-pin header slot, and integrated 8 mm ambient-light shroud
    """
    with BuildPart() as p:
        _add_vslot_m4_mounting_ear()

        # Bridge arm from foot (Y=6.0) to sensor carrier (Y=20.0) at Z in [8.0, 13.0]
        with Locations((0.0, 13.0, 10.5)):
            Box(16.0, 14.0, 5.0)

        # Twin stiffening gussets at X = +-4.5 mm (clear of M4 washer spotfaces at X = +-10.0)
        for gx in (-4.5, 4.5):
            with BuildSketch(Plane(origin=(gx - 1.5, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))) as sk_g:
                Polygon([(6.0, 13.0), (20.0, 13.0), (6.0, 20.0)], align=None)
            extrude(sk_g.sketch, amount=3.0)

        # Sensor carrier plate centered at (0.0, 32.0), 26.0 x 26.0 x 5.0 mm (Z in [8.0, 13.0])
        with BuildSketch(Plane.XY.offset(8.0)) as sk_c:
            with Locations((0.0, 32.0)):
                RectangleRounded(26.0, 26.0, radius=2.5)
        extrude(sk_c.sketch, amount=5.0)

        # Integrated 8.0 mm downward ambient-light shroud (OD Ø13.0 mm, Z in [0.0, 8.0])
        with Locations((0.0, 32.0, 4.0)):
            Cylinder(radius=6.50, height=8.0)

        # Cut M4 V-Slot mounting holes
        _cut_vslot_m4_holes()

        # Recessed PCB pocket (21.0 x 21.0 x 1.8 mm, Z in [11.2, 13.2])
        with Locations((0.0, 32.0, 12.2)):
            Box(21.0, 21.0, 2.0, mode=Mode.SUBTRACT)

        # Central optical aperture through plate & 8 mm light shroud (Ø8.4 mm)
        with Locations((0.0, 32.0, 6.5)):
            Cylinder(radius=4.20, height=16.0, mode=Mode.SUBTRACT)

        # 2x Ø2.8 mm M2.5/M3 mounting holes @ 15.24 mm C-C (+-7.62 mm along X, at Y = 32.0 + 7.62 = 39.62 mm)
        for sx in (-7.62, 7.62):
            with Locations((sx, 39.62, 10.5)):
                Cylinder(radius=1.40, height=10.0, mode=Mode.SUBTRACT)

        # 7-pin header pass-through slot along -Y edge of PCB (Y = 32.0 - 8.5 = 23.5 mm)
        with Locations((0.0, 23.5, 10.5)):
            Box(18.5, 3.4, 10.0, mode=Mode.SUBTRACT)

    return p.part


def build_conv_opt_03_vl53l0x():
    """
    CONV_OPT_03_VL53L0X_ToF_Laser_Mount:
      - Standardized 40x20x6 mm M4 2020 V-Slot mounting ear
      - Side-facing upright faceplate (30 x 18 x 5 mm) perpendicular to conveyor rail
      - 2x Ø2.8 mm holes @ 19.0 mm C-C for GY-VL53L0X / CJMCU-530
      - Clear 10x8 mm optical window for 940 nm VCSEL/SPAD + header relief
    """
    with BuildPart() as p:
        _add_vslot_m4_mounting_ear()

        # Horizontal base bridge extending in +Y from Y=6.0 to Y=24.0 (Z in [0.0, 5.0], width 30.0 mm)
        with Locations((0.0, 15.0, 2.5)):
            Box(30.0, 18.0, 5.0)

        # Upright ToF sensor faceplate at Y in [20.0, 25.0], X in [-15.0, +15.0], Z in [0.0, 22.0]
        with BuildSketch(Plane(origin=(0.0, 20.0, 11.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))) as sk_f:
            RectangleRounded(30.0, 22.0, radius=2.5)
        extrude(sk_f.sketch, amount=5.0)

        # Side stiffening gussets at X = +-13.5 mm (outside M4 washer radius 10+4=14? Put at +-13.5 -> clear of +-10 M4!)
        # Actually, M4 spotface reaches X = +-14.0 mm, so put gussets at X = +-14.5? Better: X = +-4.5 mm inside or low rib!
        # Let's place twin low side ribs at X = +-13.5 mm up to Z = 8.0 mm (clear of M4 spotface at Z=10, R=4 -> Z in [6,14],
        # wait: at X=+-13.5, dx=3.5 -> sqrt(4^2 - 3.5^2) = 1.94 -> spotface only reaches Z=8.06..11.94, so ribs at X=+-14.5 or Z<=7.5 are 100% clear!)
        for gx in (-13.5, 13.5):
            with Locations((gx, 13.0, 4.0)):
                Box(3.0, 14.0, 8.0)

        # Cut M4 V-Slot mounting holes
        _cut_vslot_m4_holes()

        # 2x Ø2.8 mm mounting holes @ 19.0 mm C-C (X = +-9.5 mm, Z = 13.0 mm)
        for sx in (-9.5, 9.5):
            with Locations(Pos(sx, 22.5, 13.0) * Rot(90, 0, 0)):
                Cylinder(radius=1.40, height=10.0, mode=Mode.SUBTRACT)

        # Clear optical window (10.0 x 8.0 mm rounded rectangle at X=0, Z=13.0)
        with BuildSketch(Plane(origin=(0.0, 19.0, 13.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))) as sk_w:
            RectangleRounded(10.0, 8.0, radius=1.5)
        extrude(sk_w.sketch, amount=8.0, mode=Mode.SUBTRACT)

        # Bottom header clearance notch in faceplate (X in [-7.5, +7.5], Z in [5.0, 8.0])
        with Locations((0.0, 22.5, 6.5)):
            Box(15.0, 8.0, 3.0, mode=Mode.SUBTRACT)

    return p.part


def build_conv_opt_04_hcsr04():
    """
    CONV_OPT_04_HCSR04_Ultrasonic_Mount:
      - Standardized 40x20x6 mm M4 2020 V-Slot mounting ear
      - Wide upright faceplate (52 x 26 x 5 mm) for 45x20 mm HC-SR04 ultrasonic sensor
      - 2x Ø16.6 mm transducer bores @ 26.0 mm C-C (+-13.0 mm)
      - Bottom 4-pin header slot + rear crystal clearance recess + side PCB retention lips
    """
    with BuildPart() as p:
        _add_vslot_m4_mounting_ear()

        # Horizontal base bridge from Y=6.0 to Y=24.0 (Z in [0.0, 5.0], width 44.0 mm)
        with Locations((0.0, 15.0, 2.5)):
            Box(44.0, 18.0, 5.0)

        # Upright HC-SR04 faceplate at Y in [20.0, 25.0], X in [-26.0, +26.0], Z in [0.0, 26.0]
        with BuildSketch(Plane(origin=(0.0, 20.0, 13.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))) as sk_f:
            RectangleRounded(52.0, 26.0, radius=3.0)
        extrude(sk_f.sketch, amount=5.0)

        # Side PCB retention lips on rear face (Y in [17.0, 20.0], X = +-24.25 mm -> 45.5 mm clear inner span)
        for sx in (-24.25, 24.25):
            with Locations((sx, 18.5, 14.0)):
                Box(3.5, 3.0, 22.0)

        # Central vertical stiffening gusset at X = 0.0 (between M4 holes at +-10.0)
        with BuildSketch(Plane(origin=(-1.5, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))) as sk_g:
            Polygon([(6.0, 5.0), (20.0, 5.0), (6.0, 18.0)], align=None)
        extrude(sk_g.sketch, amount=3.0)

        # Cut M4 V-Slot mounting holes
        _cut_vslot_m4_holes()

        # 2x Ø16.6 mm (R=8.30 mm) ultrasonic transducer bores @ 26.0 mm C-C (X = +-13.0 mm, Z = 15.0 mm)
        for sx in (-13.0, 13.0):
            with Locations(Pos(sx, 22.5, 15.0) * Rot(90, 0, 0)):
                Cylinder(radius=8.30, height=10.0, mode=Mode.SUBTRACT)

        # Rear crystal oscillator clearance recess (X in [-5.5, +5.5], Y in [19.5, 22.0], Z in [21.5, 25.5])
        with Locations((0.0, 20.5, 23.5)):
            Box(11.0, 3.0, 4.0, mode=Mode.SUBTRACT)

        # Bottom 4-pin header pass-through notch (X in [-6.5, +6.5], Z in [4.5, 9.0])
        with Locations((0.0, 22.5, 6.75)):
            Box(13.0, 8.0, 4.5, mode=Mode.SUBTRACT)

    return p.part


# ==============================================================================
# Export & Verification
# ==============================================================================

def main():
    import sys
    only = sys.argv[1] if len(sys.argv) > 1 else None   # fx `dof6` => kun DOF6_OPT_* (rører ikke delta/conveyor-filer)
    jobs = [
        # 1. Delta Tools
        ("DELTA_15_Electromagnet_Tool_Adapter", build_delta_15_electromagnet(), DELTA_STL, DELTA_STEP),
        ("DELTA_16_Pen_Plotter_Tool_Adapter", build_delta_16_pen_plotter(), DELTA_STL, DELTA_STEP),
        # 2. 6-DOF Tools
        ("DOF6_OPT_01_Suction_Cup_Tool", build_dof6_opt_01_suction_cup(), DOF6_STL, DOF6_STEP),
        ("DOF6_OPT_02_Pen_Calibration_Tool", build_dof6_opt_02_pen_calibration(), DOF6_STL, DOF6_STEP),
        # 3. Conveyor Sensor Mounts
        ("CONV_OPT_01_Inductive_M12_Mount", build_conv_opt_01_inductive_m12(), CONV_STL, CONV_STEP),
        ("CONV_OPT_02_TCS34725_Color_Sensor_Mount", build_conv_opt_02_tcs34725(), CONV_STL, CONV_STEP),
        ("CONV_OPT_03_VL53L0X_ToF_Laser_Mount", build_conv_opt_03_vl53l0x(), CONV_STL, CONV_STEP),
        ("CONV_OPT_04_HCSR04_Ultrasonic_Mount", build_conv_opt_04_hcsr04(), CONV_STL, CONV_STEP),
    ]

    if only:
        jobs = [j for j in jobs if j[0].lower().startswith(only.lower())]
    print("=" * 92)
    print("AAMS Optional Tool & Conveyor Sensor Add-Ons — OCCT B-Rep Verification & Export")
    print("=" * 92)
    for name, part, stl_dir, step_dir in jobs:
        n_solids = len(part.solids())
        assert n_solids == 1, f"DFM ERROR: {name} has {n_solids} solids (expected 1)!"
        bb = part.bounding_box()
        sz = bb.size
        stl_path = stl_dir / f"{name}.stl"
        step_path = step_dir / f"{name}.step"
        export_stl(part, str(stl_path), tolerance=0.02, angular_tolerance=0.05)
        export_step(part, str(step_path))
        print(
            f"  [OK] {name:<42} | Solids={n_solids} | "
            f"BBox=({sz.X:5.1f} x {sz.Y:5.1f} x {sz.Z:5.1f}) mm | Vol={part.volume:7.1f} mm³"
        )
    print("=" * 92)
    print(f"All {len(jobs)} optional add-on parts verified (Solids == 1) and exported to optional_addons/.")


if __name__ == "__main__":
    main()
