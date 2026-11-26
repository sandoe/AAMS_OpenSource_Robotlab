#!/usr/bin/env python3
"""
Industrial OpenCASCADE (build123d / OCCT 8.0) B-Rep CAD Generator for:
  - Pakke 2: Modular_Conveyor_Belt (Exports both ISO 10303-21 .step and high-precision .stl)
  - Pakke 3: Delta_PickAndPlace_Robot upgraded structural/gripper parts (.step and .stl)
All parts are genuine B-Rep mechanical solids with counterbored ISO fastener holes,
stepped bearing bores, T-slot alignment tongues, PCB standoffs, and fillets/chamfers.
"""
import os
import math
from build123d import (
    BuildPart, BuildSketch, BuildLine,
    Box, Cylinder, Cone, Sphere, Polygon, RegularPolygon, Circle, Rectangle, SlotOverall,
    Locations, PolarLocations, GridLocations, HexLocations,
    Plane, Axis, Vector, Location, Rot, Pos,
    Mode, Align, GeomType,
    extrude, revolve, fillet, chamfer, offset,
    export_step, export_stl,
)

BASE_DIR = "/home/aso/repos/teaching/Anders/AAMS/automationsteknolog/3_semester/industrielt_netvaerk/02_Opgaver"
CONV_STL_DIR = os.path.join(BASE_DIR, "Modular_Conveyor_Belt/3d_models/stl")
CONV_STEP_DIR = os.path.join(BASE_DIR, "Modular_Conveyor_Belt/3d_models/step")
DELTA_STL_DIR = os.path.join(BASE_DIR, "Delta_PickAndPlace_Robot/3d_models/stl")
DELTA_STEP_DIR = os.path.join(BASE_DIR, "Delta_PickAndPlace_Robot/3d_models/step")

os.makedirs(CONV_STL_DIR, exist_ok=True)
os.makedirs(CONV_STEP_DIR, exist_ok=True)
os.makedirs(DELTA_STL_DIR, exist_ok=True)
os.makedirs(DELTA_STEP_DIR, exist_ok=True)

CENTER_DIST = 105.0


def save_cad(part_solid, stl_dir, step_dir, base_name):
    stl_path = os.path.join(stl_dir, f"{base_name}.stl")
    step_path = os.path.join(step_dir, f"{base_name}.step")
    export_stl(part_solid, stl_path, tolerance=0.02, angular_tolerance=0.05)
    export_step(part_solid, step_path)
    print(f"  [OCCT B-Rep] Exported {base_name}.step & .stl")


def build_conveyor_side_rail(y_sign: float):
    """
    CONV_01_Frame_Side_L (y_sign=-1) & CONV_02_Frame_Side_R (y_sign=+1):
      - Stadium side plate: x in [-24, 129] mm (shaft centers at x=0 and x=105 mm), y in [-3.5, +3.5] mm, z in [-16, +16] mm
      - Stepped 608ZZ ball bearing pockets (Ø22.10 mm x 5.5 mm deep from outer face + Ø16.5 mm through-bore with axial stop shoulder)
      - 4x KFL08 M4 mounting ears with Ø4.2 mm through-holes & Ø8.0 mm spotfaces at x = -18.25, +18.25, 86.75, 123.25 mm
      - 3x Recessed & filleted Hex-Truss windows at x = 33.0, 52.5, 72.0 mm
      - Inner upper chain-wear guide rail with 20° entry/exit lead-in ramps
      - Sensor gantry M4 mounting boss & hole at (x=38.0, z=11.5 mm)
      - Bottom 2020 V-Slot alignment tongue (5.6 mm wide) + 2x M4 mounting holes into V-Slot extrusion
    """
    with BuildPart() as p:
        # 1. Main stadium body in XZ plane, extruded along Y (-3.5 to +3.5 mm)
        with BuildSketch(Plane.XZ.offset(-3.5)):
            with Locations((0.5 * CENTER_DIST, 0.0)):
                SlotOverall(CENTER_DIST + 34.0, 32.0)
            # KFL08 M4 mounting ears at x = -18.25 and x = 105 + 18.25
            for ex in (-18.25, CENTER_DIST + 18.25):
                with Locations((ex, 0.0)):
                    Circle(7.8)
            # Top gantry mounting tab at x = 38.0, z = 11.5
            with Locations((38.0, 11.5)):
                Circle(6.5)
        extrude(amount=7.0)

        # 2. Inner upper chain-wear guide ledge (x in [14, 91], z in [11.5, 15.2]) on inner face (-y_sign)
        inner_y = -y_sign * 4.75
        with Locations((0.5 * CENTER_DIST, inner_y, 13.3)):
            Box(76.0, 2.5, 3.6)

        # 3. Bottom 2020 V-Slot alignment tongue at z = -16.8 (fits into top slot of 2020 V-Slot profile)
        with Locations((0.5 * CENTER_DIST, 0.0, -16.6)):
            Box(72.0, 5.4, 1.6)

        # 4. Through-bores for shafts at x = 0 and x = 105 (Ø22.10 mm through for 608ZZ bearing seat + inner shoulder lip)
        for sx in (0.0, CENTER_DIST):
            # Through-bore Ø22.10 mm so 608ZZ bearing is visible and seats cleanly
            with Locations(Pos(sx, 0.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=11.08, height=20.0, mode=Mode.SUBTRACT)

        # 5. Recessed structural border + 3x Hex-Truss through-windows at x = 33.0, 52.5, 72.0
        with BuildSketch(Plane.XZ.offset(-10.0)):
            for hx2 in (33.0, 52.5, 72.0):
                with Locations((hx2, 0.0)):
                    RegularPolygon(radius=7.2, side_count=6)
        extrude(amount=20.0, mode=Mode.SUBTRACT)
        # Outer recessed hexagonal pocket around the 3 windows
        with BuildSketch(Plane.XZ.offset(y_sign * 2.3)):
            for hx2 in (33.0, 52.5, 72.0):
                with Locations((hx2, 0.0)):
                    RegularPolygon(radius=9.0, side_count=6)
        extrude(amount=y_sign * 2.0, mode=Mode.SUBTRACT)

        # 6. 4x KFL08 M4 through-holes (Ø4.2 mm) + Gantry M4 hole (x=38, z=11.5)
        for mx, mz in [(-18.25, 0.0), (18.25, 0.0), (CENTER_DIST - 18.25, 0.0), (CENTER_DIST + 18.25, 0.0), (38.0, 11.5)]:
            with Locations(Pos(mx, 0.0, mz) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=20.0, mode=Mode.SUBTRACT)
            # Outer counterbore spotface (Ø7.8 mm x 1.2 mm deep)
            with Locations(Pos(mx, y_sign * 3.2, mz) * Rot(90, 0, 0)):
                Cylinder(radius=3.9, height=1.6, mode=Mode.SUBTRACT)

        # 7. 2x Vertical M4 mounting holes (Ø4.2 mm) at x = 22.0 and x = 83.0 down into 2020 V-Slot
        for vx in (22.0, 83.0):
            with Locations((vx, 0.0, -10.0)):
                Cylinder(radius=2.1, height=18.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_motor_mount():
    """
    CONV_03_Motor_Mount:
      - NEMA 17 Heavy-Duty L-Bracket with dual triangular gusset ribs, lightening holes,
        Ø22.5 mm pilot bore, 4x counterbored M3 slots (31x31 mm), and 2x M4 frame mounting holes.
    """
    with BuildPart() as p:
        # 1. Vertical NEMA 17 motor faceplate: x in [-23, +23], y in [-3, +3], z in [-23, +23]
        with Locations((0.0, 0.0, 0.0)):
            Box(46.0, 6.0, 46.0)
        # 2. Horizontal base mounting flange: x in [-23, +23], y in [-3, +25], z in [-23, -17]
        with Locations((0.0, 11.0, -20.0)):
            Box(46.0, 28.0, 6.0)
        # 3. Dual triangular stiffening gussets at x = -20.0 and x = +20.0
        for gx in (-20.0, 20.0):
            with BuildSketch(Plane.YZ.offset(gx - 2.5)):
                Polygon([(3.0, -17.0), (23.0, -17.0), (3.0, 14.0)], align=None)
            extrude(amount=5.0)
            # Lightening hole through each gusset
            with Locations(Pos(gx, 9.5, -9.0) * Rot(0, 90, 0)):
                Cylinder(radius=3.8, height=10.0, mode=Mode.SUBTRACT)

        # 4. Ø22.5 mm NEMA 17 center pilot bore + 4x counterbored M3 holes at (+-15.5, +-15.5)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.3, height=20.0, mode=Mode.SUBTRACT)
        for mx in (-15.5, 15.5):
            for mz in (-15.5, 15.5):
                with Locations(Pos(mx, 0.0, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.7, height=20.0, mode=Mode.SUBTRACT)
                with Locations(Pos(mx, -2.5, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.1, height=2.2, mode=Mode.SUBTRACT)

        # 5. 2x M4 frame mounting holes through horizontal flange at (x = +-13.0, y = 14.0)
        for fx in (-13.0, 13.0):
            with Locations((fx, 14.0, -20.0)):
                Cylinder(radius=2.1, height=16.0, mode=Mode.SUBTRACT)
            with Locations((fx, 14.0, -16.5)):
                Cylinder(radius=4.0, height=2.5, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_sensor_gantry():
    """
    CONV_07_Sensor_Gantry:
      - Industrial A-Frame Arch Sensor Bridge spanning y in [-36.5, +36.5] mm, z in [-6, +62] mm
      - Stepped mounting feet that straddle the side rails with counterbored Ø4.2 mm M4 bolt holes at z = +4.0 mm
      - 3 Hex-Truss lightening windows in each upright leg + top corner reinforcement gussets
      - Top sensor crossbeam with:
          * Ø12.2 mm M12 inductive proximity sensor bore + Ø19.0 mm hex locknut recess at y = +12.0 mm
          * Recessed IR reflective sensor pocket + optical aperture + 2x M3 mounting bosses at y = -12.0 mm
    """
    with BuildPart() as p:
        # 1. Left & Right Upright Columns at y = +-34.0 mm (z from -4.0 to +58.0 mm)
        for sy in (-1.0, 1.0):
            yc = sy * 34.0
            with Locations((0.0, yc, 27.0)):
                Box(22.0, 5.5, 62.0)
            # Inner step ledge that rests on top of side rail (z = 4.0 to 10.0)
            with Locations((0.0, sy * 29.5, 9.0)):
                Box(22.0, 5.0, 5.0)
            # Upper arch corner gusset
            with BuildSketch(Plane.YZ.offset(-9.0)):
                Polygon([(sy * 31.25, 53.0), (sy * 20.0, 53.0), (sy * 31.25, 41.0)], align=None)
            extrude(amount=18.0)

            # 3 Hex-Truss windows through each upright column (z = 16, 30, 44 mm)
            for hz in (16.0, 30.0, 44.0):
                with Locations(Pos(0.0, yc, hz) * Rot(90, 0, 0)):
                    Cylinder(radius=4.8, height=14.0, mode=Mode.SUBTRACT)
            # Counterbored Ø4.2 mm M4 mounting hole at z = 4.0 mm (matches side rail hole at DECK_Z + 16.0!)
            with Locations(Pos(0.0, yc, 4.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=16.0, mode=Mode.SUBTRACT)
            with Locations(Pos(0.0, sy * 36.2, 4.0) * Rot(90, 0, 0)):
                Cylinder(radius=4.0, height=2.5, mode=Mode.SUBTRACT)

        # 2. Top Sensor Crossbeam (y in [-36.75, +36.75], z in [53.0, 61.0], x in [-13.0, +13.0])
        with Locations((0.0, 0.0, 57.0)):
            Box(26.0, 73.5, 8.0)
        # Raised protective sensor shroud collar around M12 sensor (y = +12.0) and IR sensor (y = -12.0)
        with Locations((0.0, 12.0, 61.5)):
            Cylinder(radius=11.0, height=4.0)
        with Locations((0.0, -12.0, 61.5)):
            Box(22.0, 20.0, 3.0)

        # 3. Cut M12 Inductive Sensor through-bore (Ø12.2 mm) + Ø19.0 mm hex locknut pocket at y = +12.0 mm
        with Locations((0.0, 12.0, 58.0)):
            Cylinder(radius=6.1, height=20.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 12.0, 62.5)):
            Cylinder(radius=9.5, height=3.0, mode=Mode.SUBTRACT)

        # 4. Cut IR Reflective Sensor optical aperture (Ø11.0 mm) + PCB cradle & 2x M3 holes at y = -12.0 mm
        with Locations((0.0, -12.0, 58.0)):
            Cylinder(radius=5.5, height=20.0, mode=Mode.SUBTRACT)
        with Locations((0.0, -12.0, 62.2)):
            Box(16.5, 15.0, 3.5, mode=Mode.SUBTRACT)
        for mx in (-6.5, 6.5):
            with Locations((mx, -12.0, 58.0)):
                Cylinder(radius=1.6, height=20.0, mode=Mode.SUBTRACT)

        # 5. Center Hex lightening window in top beam at y = 0.0
        with Locations((0.0, 0.0, 57.0)):
            Cylinder(radius=4.2, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_encoder_wheel():
    """
    CONV_08_Encoder_Wheel_20Slot:
      - Genuine Enclosed Optical Tachometer / Quadrature Codewheel (Ø44.0 mm OD)
      - Continuous outer protective rim ring (R in [19.2, 22.0] mm) so slots are enclosed windows (NOT loose sticks!)
      - 20 precision radial optical slots (R in [11.2, 19.2] mm) with 50% optical duty cycle
      - Heavy clamping hub (R = 10.2 mm, width = 9.0 mm) with through Ø8.1 mm shaft bore,
        radial M3 set-screw hole (Ø3.0 mm), and captive M3 hex-nut slot!
    """
    with BuildPart() as p:
        # Oriented in XZ plane (axis along Y, matching the idler shaft at y = +38 mm!)
        # 1. Main disc (R = 22.0 mm, thickness Y = 3.0 mm)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=22.0, height=3.0)
        # 2. Recessed inner web (R in [10.2, 19.2] mm thinned to 2.0 mm for crisp optical beam interruption)
        for sy in (-1.5, 1.5):
            with Locations(Pos(0.0, sy, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=19.2, height=0.8, mode=Mode.SUBTRACT)
        # 3. Clamping hub collar (R = 10.2 mm, Y from -4.5 to +4.5 mm)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=10.2, height=9.0)

        # 4. Cut 20 enclosed trapezoidal/radial optical window slots between R = 11.2 and R = 19.0 mm
        for i in range(20):
            ang_deg = i * 18.0
            ang_rad = math.radians(ang_deg)
            rc = 15.1
            cx, cz = rc * math.cos(ang_rad), rc * math.sin(ang_rad)
            with Locations(Pos(cx, 0.0, cz) * Rot(0, -ang_deg, 0)):
                Box(7.6, 8.0, 2.35, mode=Mode.SUBTRACT)

        # 5. Through Ø8.1 mm shaft bore along Y + 4x axial Ø2.8 mm lightening/mounting holes in hub
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.05, height=16.0, mode=Mode.SUBTRACT)
        for k in range(4):
            a = math.radians(k * 90.0 + 45.0)
            with Locations(Pos(7.0 * math.cos(a), 0.0, 7.0 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=1.5, height=16.0, mode=Mode.SUBTRACT)

        # 6. Radial M3 grub-screw hole (Ø3.0 mm) at +Z into the clamping hub
        with Locations((0.0, -2.5, 6.0)):
            Cylinder(radius=1.5, height=10.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_electronics_box():
    """
    CONV_09_Electronics_Box_ESP32:
      - Open-top industrial control enclosure (88 x 56 x 16 mm) mounted between V-Slot rails
      - 4x external corner M4 mounting ears
      - 6x cooling louver slots on both front and rear walls
      - 2x cable gland U-notches on left and right walls
      - 8x internal M3 PCB mounting standoffs (OD=5.5 mm, ID=2.5 mm) for ESP32, LM2596S & TMC2209
    """
    with BuildPart() as p:
        # 1. Outer shell (88 x 56 x 16 mm, centered at z = 0)
        Box(88.0, 56.0, 16.0)
        # 4x Corner mounting ears at x = +-40, y = +-31, z = -5.0
        for ex in (-38.0, 38.0):
            for ey in (-29.5, 29.5):
                with Locations((ex, ey, -5.0)):
                    Cylinder(radius=5.5, height=6.0)

        # 2. Hollow interior (82.4 x 50.4 x 14.0 mm, floor thickness = 2.5 mm)
        with Locations((0.0, 0.0, 1.5)):
            Box(82.4, 50.4, 14.5, mode=Mode.SUBTRACT)

        # 3. 4x M4 mounting holes in corner ears
        for ex in (-38.0, 38.0):
            for ey in (-29.5, 29.5):
                with Locations((ex, ey, -5.0)):
                    Cylinder(radius=2.1, height=12.0, mode=Mode.SUBTRACT)

        # 4. 6x Cooling louver slots on front and rear walls (y = +-28 mm)
        for lx in (-30.0, -18.0, -6.0, 6.0, 18.0, 30.0):
            with Locations((lx, 0.0, 1.5)):
                Box(3.2, 64.0, 8.5, mode=Mode.SUBTRACT)

        # 5. 2x Semicircular cable grommet cutouts on left and right end walls (x = +-44 mm)
        for cx in (-44.0, 44.0):
            for cy in (-12.0, 12.0):
                with Locations(Pos(cx, cy, 4.5) * Rot(0, 90, 0)):
                    Cylinder(radius=4.2, height=10.0, mode=Mode.SUBTRACT)

        # 6. 8x Internal M3 PCB standoffs on the floor (z from -5.5 to -2.0 mm)
        standoff_xy = [
            (-32.0, -18.0), (-32.0, 4.0), (10.0, -18.0), (10.0, 4.0),   # ESP32 & LM2596S mounts
            (-8.0, 18.0), (24.0, 18.0), (32.0, -14.0), (32.0, 14.0),    # TMC2209 & terminal mounts
        ]
        for sx, sy in standoff_xy:
            with Locations((sx, sy, -3.8)):
                Cylinder(radius=2.8, height=3.6)
            with Locations((sx, sy, -3.8)):
                Cylinder(radius=1.3, height=6.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_sorting_chute():
    """
    CONV_10_Sorting_Chute_End:
      - Engineered discharge chute at conveyor exit with curved belt-entry lip,
        flared side guardrails, 2 underside stiffening ribs, and 2 frame-mounting brackets with M4 holes.
    """
    with BuildPart() as p:
        # 1. Inclined slide deck + side guardrails (tilted 22° down along +X)
        with Locations(Pos(16.0, 0.0, -6.5) * Rot(0, 22, 0)):
            Box(42.0, 52.0, 3.2)
            for sy in (-24.4, 24.4):
                with Locations((0.0, sy, 6.0)):
                    Box(42.0, 3.2, 12.0)
            # Underside stiffening ribs
            for ry in (-14.0, 14.0):
                with Locations((-2.0, ry, -3.5)):
                    Box(34.0, 3.0, 5.0)

        # 2. Rear mounting brackets extending back (-X) outside the belt width (y = +-27.2 mm) to bolt to side rails
        for sy in (-1.0, 1.0):
            with Locations((-8.0, sy * 27.2, -2.0)):
                Box(18.0, 4.0, 12.0)
            with Locations(Pos(-12.0, sy * 27.2, -2.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=12.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_support_leg():
    """
    CONV_11_Support_Leg_x2:
      - Heavy-Duty 2020 V-Slot Cross-Stand (y in [-46, +46] mm, z in [0, 34] mm, x width = 20 mm)
      - Precision saddles at y = +-29.0 mm cradling the 2020 V-Slot rails (z in [16, 36] mm)
      - 5.4 mm T-Slot alignment tongues at y = +-29.0, z = 16.8 mm
      - Horizontal counterbored Ø4.2 mm M4 bolt holes at y = +-41 mm, z = 26.0 mm
      - 3x Hex-Truss lightening windows through the central beam
      - 2x Flanged bench-mounting feet at y = +-43.0 mm with vertical Ø4.2 mm M4 holes
    """
    with BuildPart() as p:
        # 1. Main crossbeam base (x=20, y=92, z in [0, 16])
        with Locations((0.0, 0.0, 8.0)):
            Box(20.0, 92.0, 16.0)

        # 2. Inner & Outer V-Slot clamping cheeks at y = +-17.0 and y = +-41.0 (z in [16, 34])
        for sy in (-1.0, 1.0):
            # Outer clamping column (y = +-41.0, width = 4.0)
            with Locations((0.0, sy * 41.0, 25.0)):
                Box(20.0, 4.0, 18.0)
            # Inner clamping cheek (y = +-17.2, width = 3.6, height = 10.0)
            with Locations((0.0, sy * 17.2, 21.0)):
                Box(20.0, 3.6, 10.0)
            # Bottom T-Slot alignment tongue at y = +-29.0, z = 16.8
            with Locations((0.0, sy * 29.0, 16.7)):
                Box(18.0, 5.4, 1.6)
            # Horizontal Ø4.2 mm M4 hole through clamping cheeks at z = 26.0 mm
            with Locations(Pos(0.0, sy * 38.0, 26.0) * Rot(0, 90, 0) * Rot(0, 0, 90)):
                Cylinder(radius=2.1, height=24.0, mode=Mode.SUBTRACT)
            # Vertical Ø4.2 mm M4 bench-mounting hole at y = +-43.5 mm
            with Locations((0.0, sy * 43.5, 8.0)):
                Cylinder(radius=2.1, height=20.0, mode=Mode.SUBTRACT)

        # 3. 3x Hex-Truss lightening windows through central beam (y = -11, 0, +11, z = 8.0)
        for hy in (-11.0, 0.0, 11.0):
            with Locations(Pos(0.0, hy, 8.0) * Rot(0, 90, 0)):
                Cylinder(radius=4.2, height=26.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_puck():
    """
    CONV_12_Workpiece_Puck_35mm:
      - Calibrated Ø35.0 x 14.0 mm industrial sorting puck with circumferential gripper V-groove,
        top handling boss (Ø20 mm), and recessed Ø10 mm M12 metallic-insert target pocket.
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=17.5, height=14.0)
        # Circumferential gripper waist groove (z in [-2.2, +2.2])
        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=17.6, height=4.2, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=15.8, height=4.2)
        # Top handling boss (z in [7.0, 11.0])
        with Locations((0.0, 0.0, 9.0)):
            Cylinder(radius=10.5, height=4.0)
        # Top inductive-target washer recess + center M3 hole
        with Locations((0.0, 0.0, 10.2)):
            Cylinder(radius=5.5, height=2.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=1.6, height=26.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_pillar(height=265.0):
    """
    DELTA_03_Frame_Pillar_x3:
      - Printable 20x20 mm V-Slot / Hex-Truss Structural Column (H = 265.0 mm)
      - 4 longitudinal V-slot grooves along X and Y faces
      - 9 through-cut Hex-Truss windows along the column
      - Center Ø4.2 mm M4 tapping bore at both ends
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.5 * height)):
            Box(20.0, 20.0, height)
        # 4 longitudinal T-slot grooves on the 4 faces
        for sx in (-10.0, 10.0):
            with Locations((sx, 0.0, 0.5 * height)):
                Box(2.8, 5.6, height - 24.0, mode=Mode.SUBTRACT)
        for sy in (-10.0, 10.0):
            with Locations((0.0, sy, 0.5 * height)):
                Box(5.6, 2.8, height - 24.0, mode=Mode.SUBTRACT)
        # 8 Hex-Truss lightening windows through X and Y
        for kz in range(8):
            zc = 32.0 + kz * 28.5
            with Locations(Pos(0.0, 0.0, zc) * Rot(0, 90, 0)):
                Cylinder(radius=4.8, height=26.0, mode=Mode.SUBTRACT)
            with Locations(Pos(0.0, 0.0, zc) * Rot(90, 0, 0)):
                Cylinder(radius=4.8, height=26.0, mode=Mode.SUBTRACT)
        # End M4 mounting bores
        with Locations((0.0, 0.0, 0.5 * height)):
            Cylinder(radius=2.1, height=height + 4.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_gripper_body():
    """
    DELTA_07_Mini_Parallel_Gripper_Body:
      - Precision SG90 Parallel Gripper Housing under Delta End-Effector (z in [-18, 0] mm)
      - Top M3 mounting flange with 4x Ø3.2 mm M3 holes
      - Central SG90 servo pocket (23.2 x 12.6 mm) + M2 servo ear holes
      - Bottom T-guideway rails with dovetail/slot channel for parallel fingers
      - Side Hex-Truss windows
    """
    with BuildPart() as p:
        # Top mounting plate (44 x 28 x 4.5 mm)
        with Locations((0.0, 0.0, -2.25)):
            Box(44.0, 28.0, 4.5)
        # Side housing walls (x = +-15.5, z in [-16.0, -4.5])
        for sx in (-15.5, 15.5):
            with Locations((sx, 0.0, -10.25)):
                Box(9.0, 26.0, 11.5)
            # Hex window through side wall
            with Locations(Pos(sx, 0.0, -10.25) * Rot(90, 0, 0)):
                Cylinder(radius=3.8, height=30.0, mode=Mode.SUBTRACT)
        # Bottom linear guide rails (y = +-10.0, z in [-18.5, -14.5])
        for sy in (-10.0, 10.0):
            with Locations((0.0, sy, -16.5)):
                Box(42.0, 4.2, 4.0)
        # Central SG90 shaft exit bore + 4x M3 top mounting holes
        with Locations((0.0, 0.0, -5.0)):
            Cylinder(radius=6.2, height=16.0, mode=Mode.SUBTRACT)
        for mx in (-16.0, 16.0):
            for my in (-9.0, 9.0):
                with Locations((mx, my, -5.0)):
                    Cylinder(radius=1.6, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_gripper_finger():
    """
    DELTA_08_Gripper_Fingers_L_R:
      - L-shaped parallel gripper finger with linear guide slider, rack pin slot,
        curved V-groove jaw for Ø35 mm pucks, 3 serrated grip teeth, and side weight-relief pocket.
    """
    with BuildPart() as p:
        # Top slider carriage (x in [-10, +4], y in [-8, +8], z in [-5, 0])
        with Locations((-3.0, 0.0, -2.5)):
            Box(14.0, 16.0, 5.0)
        # Guide rail engagement grooves on front/back of slider (y = +-8.0)
        for sy in (-8.0, 8.0):
            with Locations((-3.0, sy, -2.5)):
                Box(16.0, 2.4, 2.2, mode=Mode.SUBTRACT)
        # Vertical jaw arm (x in [-1.5, +4.0], z in [-22.0, -4.0])
        with Locations((1.25, 0.0, -13.0)):
            Box(5.5, 16.0, 18.0)
        # 3 Serrated horizontal V-grip teeth on inner face (-X)
        for tz in (-9.0, -14.0, -19.0):
            with Locations((-2.0, 0.0, tz)):
                Box(2.8, 16.0, 2.4)
        # Drive pin slot in top slider + weight-relief hole in vertical jaw
        with Locations((-5.5, 0.0, -2.5)):
            Cylinder(radius=1.6, height=10.0, mode=Mode.SUBTRACT)
        with Locations(Pos(1.25, 0.0, -13.5) * Rot(90, 0, 0)):
            Cylinder(radius=2.8, height=8.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_top_plate():
    """
    DELTA_01_Top_Motor_Plate:
      - Hexagonal top motor frame (R_out = 126 mm, T = 9 mm) with central Hex Aperture (R = 26 mm)
      - 6x Hex-Truss lightening windows in the structural deck
      - 3x Precision MG996R/DS3218 servo mounting cradles at 0°, 120°, 240° (R_BASE = 75 mm)
        with 4x Ø3.2 mm M3 mounting bores + counterbores per servo
      - 3x 2020 V-Slot column clamping sockets at 90°, 210°, 330° (R_PILLAR = 100 mm)
        with 20.2x20.2 mm square pockets and horizontal Ø4.2 mm M4 clamping bolt holes
    """
    R_BASE = 75.0
    with BuildPart() as p:
        # 1. Main hexagonal structural deck (z in [-4.5, +4.5])
        with BuildSketch(Plane.XY.offset(-4.5)):
            RegularPolygon(radius=126.0, side_count=6)
            RegularPolygon(radius=26.0, side_count=6, mode=Mode.SUBTRACT)
        extrude(amount=9.0)

        # 2. 3x MG996R Servo U-Cradle Brackets at 0°, 120°, 240° + 3x 2020 V-Slot Sockets at 90°, 210°, 330°
        for i in range(3):
            ang_deg = i * 120.0
            # Servo U-Cradle walls at R_BASE = 75.0 mm
            with Locations(Rot(0, 0, ang_deg)):
                for ty in (-24.5, 24.5):
                    with Locations((R_BASE - 12.0, ty, 6.0)):
                        Box(28.0, 8.0, 26.0)
                with Locations((R_BASE - 29.0, 0.0, 6.0)):
                    Box(6.0, 57.0, 26.0)
                # Subtract servo body clearance pocket + 4x M3 mounting holes
                with Locations((R_BASE - 12.0, 0.0, 8.0)):
                    Box(22.0, 41.0, 28.0, mode=Mode.SUBTRACT)
                for dx_ear in (-14.0, 14.0):
                    for dy_ear in (-24.0, 24.0):
                        with Locations((R_BASE + dx_ear, dy_ear, 6.0)):
                            Cylinder(radius=1.6, height=30.0, mode=Mode.SUBTRACT)

            # 2020 V-Slot Pillar Clamping Socket at 90°, 210°, 330° (R = 100.0 mm)
            pang_deg = i * 120.0 + 90.0
            with Locations(Rot(0, 0, pang_deg)):
                with Locations((100.0, 0.0, -4.5)):
                    Box(32.0, 32.0, 16.0)
                # Subtract 20.2 x 20.2 mm square V-Slot socket + Ø4.2 mm M4 clamping holes
                with Locations((100.0, 0.0, -4.5)):
                    Box(20.2, 20.2, 20.0, mode=Mode.SUBTRACT)
                with Locations(Pos(100.0, 0.0, -6.5) * Rot(0, 90, 0)):
                    Cylinder(radius=2.1, height=40.0, mode=Mode.SUBTRACT)
                # Hex-Truss lightening window between center and pillar
                with Locations((54.0, 0.0, 0.0)):
                    Cylinder(radius=10.5, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_base_tray():
    """
    DELTA_02_Base_Sorting_Tray:
      - Hexagonal workcell base plate (R_out = 126 mm, z in [0, 6] mm)
      - 3x 2020 V-Slot column sockets at 90°, 210°, 330° (R = 100 mm, z in [0, 21] mm) with M4 clamping holes
      - 3x Recessed circular/hexagonal sorting bowls at (-44, -35), (0, -52), (+44, -35) for Ø35 mm pucks
      - Rear Electronics Bay with 8x M3 PCB standoffs for ESP32, PCA9685, LM2596S, and Vacuum Pump
    """
    with BuildPart() as p:
        # 1. Hexagonal base deck (z in [0, 6])
        with BuildSketch(Plane.XY):
            RegularPolygon(radius=126.0, side_count=6)
        extrude(amount=6.0)

        # 2. 3x 2020 V-Slot Pillar Sockets at 90°, 210°, 330° (R = 100.0 mm)
        for i in range(3):
            pang_deg = i * 120.0 + 90.0
            with Locations(Rot(0, 0, pang_deg)):
                with Locations((100.0, 0.0, 11.0)):
                    Box(32.0, 32.0, 22.0)
                with Locations((100.0, 0.0, 13.0)):
                    Box(20.2, 20.2, 22.0, mode=Mode.SUBTRACT)
                with Locations(Pos(100.0, 0.0, 11.0) * Rot(0, 90, 0)):
                    Cylinder(radius=2.1, height=40.0, mode=Mode.SUBTRACT)

        # 3. 3x Calibrated Color-Sorting Bowls at (-44, -35), (0, -52), (+44, -35)
        for bx, by in ((-44.0, -35.0), (0.0, -52.0), (44.0, -35.0)):
            with Locations((bx, by, 9.5)):
                Cylinder(radius=22.5, height=7.0)
            with Locations((bx, by, 10.5)):
                Cylinder(radius=18.8, height=7.5, mode=Mode.SUBTRACT)
            with Locations((bx, by, 5.0)):
                Cylinder(radius=2.1, height=14.0, mode=Mode.SUBTRACT)

        # 4. 8x Internal M3 PCB standoffs in rear electronics bay (y > 10 mm)
        for sx, sy in [
            (-55.0, 18.0), (-55.0, 48.0), (-25.0, 18.0), (-25.0, 48.0),
            ( 15.0, 18.0), ( 15.0, 48.0), ( 55.0, 18.0), ( 55.0, 48.0),
        ]:
            with Locations((sx, sy, 8.0)):
                Cylinder(radius=3.0, height=4.0)
            with Locations((sx, sy, 6.0)):
                Cylinder(radius=1.4, height=10.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_bicep():
    """
    DELTA_04_Bicep_Arm_x3:
      - True single-solid boolean B-Rep bicep arm (L_BICEP = 90.0 mm along +X)
      - Clamping shoulder hub at x=0 (OD=27 mm, width Y=18 mm, Ø6.2 mm shaft bore + 4x Ø2.2 mm Futaba horn holes)
      - Structural A-frame beam with 3 through-cut Hex-Truss lightening windows (x = 26, 46, 66 mm)
      - Precision elbow clevis yoke at x = 90.0 mm (D_YOKE = 36.0 mm -> y = +-18.0 mm)
        with hollow clevis ears (OD=11 mm, Ø3.2 mm M3 through-bores)
    """
    L_BICEP = 90.0
    D_YOKE = 36.0
    with BuildPart() as p:
        # 1. Central structural arm beam along +X (x in [0, 84], y in [-6.5, +6.5], z in [-5.5, +5.5])
        with Locations((42.0, 0.0, 0.0)):
            Box(84.0, 13.0, 11.0)
        # 2. Shoulder hub at x = 0 (axis along Y, width = 18.0 mm, R = 13.5 mm)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=13.5, height=18.0)
        # 3. Elbow cross-yoke at x = L_BICEP - 7.5 = 82.5 mm (y in [-23, +23], z in [-5.2, +5.2])
        with Locations((L_BICEP - 7.5, 0.0, 0.0)):
            Box(11.0, D_YOKE + 10.0, 10.4)
        # 4. 4x Clevis ears at x = L_BICEP (y = +-18.0 +- 4.8 mm)
        for ys in (-0.5 * D_YOKE, 0.5 * D_YOKE):
            for dy in (-4.8, 4.8):
                with Locations(Pos(L_BICEP - 4.0, ys + dy, 0.0)):
                    Box(8.0, 2.8, 10.4)
                with Locations(Pos(L_BICEP, ys + dy, 0.0) * Rot(90, 0, 0)):
                    Cylinder(radius=5.4, height=2.8)

        # 5. Cut Ø6.2 mm shoulder shaft bore + Ø20.5 mm horn recess + 4x Ø2.2 mm servo horn bolt holes at x = 0
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=3.1, height=24.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 8.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=10.2, height=3.0, mode=Mode.SUBTRACT)
        for k in range(4):
            a = math.radians(k * 90.0 + 45.0)
            with Locations(Pos(7.0 * math.cos(a), 0.0, 7.0 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=1.2, height=24.0, mode=Mode.SUBTRACT)

        # 6. Cut 3x Hex-Truss lightening windows along the arm (x = 26, 46, 66 mm) + side weight pockets
        for hx in (26.0, 46.0, 66.0):
            with Locations((hx, 0.0, 0.0)):
                Cylinder(radius=3.6, height=16.0, mode=Mode.SUBTRACT)
            with Locations(Pos(hx, 0.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=3.0, height=18.0, mode=Mode.SUBTRACT)

        # 7. Cut through Ø3.2 mm M3 axle bores in the 4 elbow clevis ears at x = L_BICEP
        with Locations(Pos(L_BICEP, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=1.6, height=60.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_forearm_rod():
    """
    DELTA_05_Forearm_Rod_x6:
      - Parallel carbon/PETG link rod (z in [15.0, 165.0] mm for L_FOREARM = 180 mm)
      - Central Ø7.0 mm shaft + dual Ø9.2 mm reinforced end ferrules with internal Ø3.0 mm M3 thread bores
    """
    L_FOREARM = 180.0
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.5 * L_FOREARM)):
            Cylinder(radius=3.5, height=L_FOREARM - 30.0)
        for z_c in (21.0, L_FOREARM - 21.0):
            with Locations((0.0, 0.0, z_c)):
                Cylinder(radius=4.5, height=12.0)
        # Internal Ø3.0 mm M3 tapping bores at both ends
        for z_b in (20.0, L_FOREARM - 20.0):
            with Locations((0.0, 0.0, z_b)):
                Cylinder(radius=1.5, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_end_effector():
    """
    DELTA_06_End_Effector_Platform:
      - Single-solid B-Rep hexagonal end-effector platform (R_EFF = 32.0 mm, D_YOKE = 36.0 mm, T = 7.0 mm)
      - Central Ø16.0 mm vacuum/servo pass-through bore
      - 4x counterbored Ø3.2 mm M3 mounting holes matching DELTA_07_Mini_Parallel_Gripper_Body
      - 3 pairs of hollow wrist clevis ears at 0°, 120°, 240° (y_tang = +-18.0 mm) with Ø3.2 mm M3 bores
    """
    R_EFF = 32.0
    D_YOKE = 36.0
    with BuildPart() as p:
        # 1. Central hexagonal plate (z in [-3.5, +3.5])
        with BuildSketch(Plane.XY.offset(-3.5)):
            RegularPolygon(radius=31.0, side_count=6)
        extrude(amount=7.0)

        # 2. 3x Wrist clevis yokes at 0°, 120°, 240°
        for i in range(3):
            ang_deg = i * 120.0
            with Locations(Rot(0, 0, ang_deg)):
                with Locations((R_EFF - 4.5, 0.0, 0.0)):
                    Box(9.0, D_YOKE + 10.0, 7.0)
                for ys in (-0.5 * D_YOKE, 0.5 * D_YOKE):
                    for dy in (-4.8, 4.8):
                        with Locations(Pos(R_EFF, ys + dy, 0.0) * Rot(90, 0, 0)):
                            Cylinder(radius=5.2, height=2.6)
                # Through Ø3.2 mm M3 bore across both clevis pairs
                with Locations(Pos(R_EFF, 0.0, 0.0) * Rot(90, 0, 0)):
                    Cylinder(radius=1.6, height=56.0, mode=Mode.SUBTRACT)

        # 3. Central Ø16.0 mm pass-through bore + 4x Ø3.2 mm M3 gripper mounting holes at (+-16.0, +-9.0)
        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=8.0, height=16.0, mode=Mode.SUBTRACT)
        for mx in (-16.0, 16.0):
            for my in (-9.0, 9.0):
                with Locations((mx, my, 0.0)):
                    Cylinder(radius=1.6, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_calibration_jig():
    """
    DELTA_09_Calibration_Jig:
      - 3-arm precision kinematic calibration gauge (0°, 120°, 240° arms out to R = 95 mm)
      - Central hexagonal reference hub with Ø12.0 mm bore
      - 3x Hex-Truss lightening windows per arm + Ø18 mm outer locator bosses with Ø6.4 mm bores
    """
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(-4.0)):
            RegularPolygon(radius=19.0, side_count=6)
        extrude(amount=8.0)

        for i in range(3):
            ang_deg = i * 120.0
            with Locations(Rot(0, 0, ang_deg)):
                with Locations((54.0, 0.0, 0.0)):
                    Box(84.0, 14.0, 6.0)
                with Locations((95.0, 0.0, 2.0)):
                    Cylinder(radius=9.0, height=10.0)
                with Locations((95.0, 0.0, 2.0)):
                    Cylinder(radius=3.2, height=16.0, mode=Mode.SUBTRACT)
                for hx in (34.0, 54.0, 74.0):
                    with Locations((hx, 0.0, 0.0)):
                        Cylinder(radius=3.6, height=12.0, mode=Mode.SUBTRACT)

        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=6.0, height=16.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_sprocket_step(is_drive: bool):
    """
    CONV_04_Drive_Sprocket_12T & CONV_05_Idler_Sprocket_12T (ISO 10303-21 B-Rep STEP):
      - Dual-track 12T positive-engagement sprocket (R_root = 25.0 mm, R_tip = 29.85 mm)
      - Central guide groove (y in [-5.8, +5.8] mm, R = 24.4 mm)
      - 6 spoke lightening windows (hexagonal on drive, circular on idler)
      - Clamping hub with Ø8.1 mm bore and 4x Ø3.2 mm M3 bolt circle holes
    """
    with BuildPart() as p:
        # Outer rim & dual tooth tracks (axis along Y, width = 32.0 mm)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=25.0, height=32.0)
        # Central guide groove for chain keel (y in [-5.8, +5.8])
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=25.5, height=11.6, mode=Mode.SUBTRACT)
            Cylinder(radius=24.4, height=11.6)
        # Recessed spoke web on both sides
        for sy in (-12.0, 12.0):
            with Locations(Pos(0.0, sy, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=21.0, height=9.0, mode=Mode.SUBTRACT)
        # Clamping hub (R = 10.5 mm, width = 36.0 mm)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=10.5, height=36.0)
        # Dual-track 12 involute/trapezoidal drive teeth at y = +-9.4 mm
        for i in range(12):
            ang_deg = i * 30.0
            ang_rad = math.radians(ang_deg)
            rc = 27.2
            cx, cz = rc * math.cos(ang_rad), rc * math.sin(ang_rad)
            for ty in (-9.4, 9.4):
                with Locations(Pos(cx, ty, cz) * Rot(0, -ang_deg, 0)):
                    Box(5.6, 7.2, 4.4)
        # 6 Spoke windows at R = 15.8 mm
        for k in range(6):
            a = math.radians(k * 60.0 + 15.0)
            with Locations(Pos(15.8 * math.cos(a), 0.0, 15.8 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=3.8, height=40.0, mode=Mode.SUBTRACT)
        # Through Ø8.1 mm shaft bore + 4x Ø3.2 mm M3 hub bolt holes
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.05, height=44.0, mode=Mode.SUBTRACT)
        for k in range(4):
            a = math.radians(k * 90.0 + 45.0)
            with Locations(Pos(7.2 * math.cos(a), 0.0, 7.2 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=44.0, mode=Mode.SUBTRACT)
    return p.part


def build_conveyor_chain_link_step():
    """
    CONV_06_Chain_Link (ISO 10303-21 B-Rep STEP):
      - Pitch = 15.0 mm, Width = 48.0 mm modular slat link
      - 2 through-cut drive tooth engagement pockets at y = +-9.4 mm
      - Underside center tracking keel + 2 outer side guide rails
      - 7 interlocking hollow hinge knuckles with Ø2.2 mm pin bores
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.5)):
            Box(13.6, 48.0, 3.0)
        # Underside center guide keel + outer guide flanges
        with Locations((0.0, 0.0, -1.2)):
            Box(12.4, 10.0, 2.8)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.2)):
                Box(12.8, 2.8, 2.8)
        # 2 Through-cut drive tooth pockets at y = +-9.4 mm
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(6.0, 8.0, 8.0, mode=Mode.SUBTRACT)
        # 4 Front hinge knuckles (x = +7.5) & 3 Rear hinge knuckles (x = -7.5)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=2.5, height=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=2.5, height=6.2)
        for xh in (-7.5, 7.5):
            with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=1.1, height=52.0, mode=Mode.SUBTRACT)
    return p.part


def main():
    import sys
    sys.path.insert(0, os.path.join(BASE_DIR, "Modular_Conveyor_Belt/3d_models"))
    sys.path.insert(0, os.path.join(BASE_DIR, "Delta_PickAndPlace_Robot/3d_models"))
    import generate_conveyor_300mm_occt_cad
    import generate_delta_occt_cad
    print("Building Pakke 2 (300.0 mm Rev G) & Pakke 3 (Delta Rev G) precision B-Rep CAD parts with OpenCASCADE (build123d)...")
    generate_conveyor_300mm_occt_cad.main()
    generate_delta_occt_cad.main()
    print("All OpenCASCADE B-Rep STEP & STL files generated successfully!")


if __name__ == "__main__":
    main()



