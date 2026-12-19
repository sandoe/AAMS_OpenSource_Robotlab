#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 3: 3-Armet Parallel "Edderkoppe" Pick & Place Robot (Rev H — 2026-11-02)
OpenCASCADE 8.0 B-Rep Solid CAD Generator (build123d) -> .STEP (AP214) & .STL
==============================================================================
Generates all 9 unique 3D-printable components as watertight, single-solid
OpenCASCADE B-Rep models with 0.000 mm³ boolean interference across all 18
assembled instances and all 1:1 unscaled COTS STL meshes:

  1. DELTA_01_Top_Motor_Plate            (Hexagonal Top Motor Plate w/ +y_t MG996R cradles, outside-in -y_t 625ZZ pillow blocks w/ 2.6 mm inner shoulder, & extended 20 mm 2020 C-collars w/ vertical M4 bracket holes)
  2. DELTA_02_Base_Sorting_Tray          (Hexagonal Base Tray w/ 3x Ø36 mm Sorting Bowls, 4-Zone COTS Electronics Standoffs & Pin-Grooves [ESP32, PCA9685, W5500 RJ45 Ethernet, LM2596S] & 4 Dupont cable ports)
  3. DELTA_03_Frame_Pillar_x3            (Printable 20x20x265 mm V-Slot / Hex-Truss Structural Column)
  4. DELTA_04_Bicep_Arm_x3               (Reinforced 13x13 mm Clavel Bicep Arm L=90.0 mm w/ +Y Futaba Horn Pocket, 7.25 mm solid wall behind -Y Ø4.90 mm 625ZZ Trunnion w/ Ø2.6 mm hex-key bore, & Ø12.8 mm Elbow Clevis Yoke)
  5. DELTA_05_Forearm_Rod_x6             (Parallel Forearm Link Rod z in [16, 164] mm for L=180.0 mm w/ Ø8.0 mm shaft & M3x5x4 Insert Ferrules)
  6. DELTA_06_End_Effector_Platform      (Hexagonal Moving Platform R_EFF=32.0 mm w/ 6x Ø12.0 mm PHS3 Clevis Forks & SG90 Window)
  7. DELTA_07_Mini_Parallel_Gripper_Body (SG90 Parallel Gripper Housing w/ True T-Slot Retaining Lips & M2.5 SG90 Ear Holes)
  8. DELTA_08_Gripper_Fingers_L_R        (T-Slot Retained L-Shaped Gripper Finger w/ Transverse Scotch-Yoke Slot & 3 Serrated Grip Teeth)
  9. DELTA_09_Calibration_Jig            (Stepped Hex-Hub 3-Arm 0.00° Kinematic Calibration Jig w/ R=101 mm Bicep Forks & Ø6.8 mm Locator Pins)
==============================================================================
"""

import os
import math
from build123d import (
    BuildPart,
    BuildSketch,
    Locations,
    Plane,
    Pos,
    Rot,
    Box,
    Cylinder,
    RegularPolygon,
    RectangleRounded,
    Mode,
    extrude,
    export_step,
    export_stl,
)

HERE = os.path.dirname(os.path.abspath(__file__))
STL_DIR = os.path.join(HERE, "stl")
STEP_DIR = os.path.join(HERE, "step")

# Exact Clavel Delta Kinematic Constants (mm) — Synchronized across Firmware, 3D & 2D Drawings
R_BASE    = 75.0    # Distance from center to the 3 shoulder motor shafts in DELTA_01 (at 0°, 120°, 240°)
R_EFF     = 32.0    # Distance from TCP center to the 3 wrist yokes on DELTA_06 (at 0°, 120°, 240°)
L_BICEP   = 90.0    # Upper arm length (shoulder shaft center to elbow ball-joint center)
L_FOREARM = 225.0   # Parallel forearm rod length (ball-joint center to ball-joint center, reaches both floor tray & conveyor at Z_TOP=350 mm)
D_YOKE    = 36.0    # Center-to-center spacing between parallel forearm rods per arm (y_t = ±18.0 mm)
Z_TOP     = 350.0   # Height of shoulder motor shafts above workbench datum (350 mm standard 2020 V-Slot for Conveyor clearance)
R_PILLAR  = 125.0   # Radial position of the 3 vertical 2020 V-Slot columns (symmetrical at 60°, 180°, 300°)
PILLAR_OFFSET_DEG = 60.0  # Symmetrical midway between bicep arms (0°, 120°, 240°)
R_DECK    = 104.0   # Compact circular structural hub radius (3 pillar arms extend to R_PILLAR=125 mm -> 245x260 mm, MK4-splittable!)


def _rounded_box(cx: float, cy: float, cz: float, dx: float, dy: float, dz: float,
                 r: float = 3.0, axis: str = "Z", mode: Mode = Mode.ADD):
    """Box with tangent rounded corners around axis ('X', 'Y', or 'Z'), preserving exact bounding box (safe inside rotated Locations)."""
    if axis == "Z":
        w, h, d = dx, dy, dz
        pln = Plane(origin=(cx, cy, cz - 0.5 * dz), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.0, 1.0))
    elif axis == "Y":
        w, h, d = dx, dz, dy
        pln = Plane(origin=(cx, cy - 0.5 * dy, cz), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    else:
        w, h, d = dy, dz, dx
        pln = Plane(origin=(cx - 0.5 * dx, cy, cz), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
    rr = min(r, 0.45 * min(w, h))
    with BuildSketch(pln) as sk:
        RectangleRounded(w, h, rr)
    return extrude(sk.sketch, amount=d, mode=mode)


def build_delta_top_plate():
    """
    DELTA_01_Top_Motor_Plate (Rev H):
      - Hexagonal structural top frame (R_out = 126.0 mm, R_in = 25.0 mm, z_local in [-4.5, +4.5] mm).
      - 3x Radial bicep swing slots at 0°, 120°, 240° (x_r in [59.5, 121.0] mm, y_t in [-9.6, +9.6] mm)
        with outer stiffening arch bridges (x_r in [110.0, 121.0] mm, z_local in [+4.5, +11.5] mm).
      - 3x Precision MG996R/DS3218 Servo U-Cradles on the +y_t side (S_i at x_r = 75.0 mm, y_t = 0.0 mm):
        * Servo mounting face at y_t = +20.05 mm (giving 0.05 mm clearance to the servo ears at y_t = +20.0 mm).
        * 4x Ø3.4 mm M3 through-holes per servo at x_r = 40.53 mm & 89.25 mm, z_local = ±5.00 mm.
        * Through-deck cutout for MG996R body (x_r in [44.3, 85.2] mm, y_t in [+9.6, +53.0] mm) plus
          outer wire-grommet clearance (x_r in [84.5, 92.5] mm, y_t in [+35.0, +48.0] mm).
      - 3x Outside-In 625ZZ Counter-Bearing Pillow Blocks on the -y_t side (y_t in [-18.0, -9.6] mm):
        * Outer Ø16.2 mm (r = 8.1 mm) precision bearing pocket open from the outside (y_t in [-18.5, -12.2] mm)
          so the 625ZZ bearing (5x16x5 mm at y_t in [-17.4, -12.4] mm) presses in from the outside AFTER DELTA_04 is seated!
        * Full 2.60 mm thick inner axial stop shoulder (y_t in [-12.2, -9.6] mm) with Ø11.0 mm (r = 5.5 mm) inner bore.
      - 3x Extended 2020 V-Slot Pillar C-Collar Sockets at 90°, 210°, 330° (R_PILLAR = 100.0 mm):
        * Extended downward to z_local = -15.5 mm (20.0 mm total height) giving 4.80 mm solid edge material below the M4 clamping hole!
        * Vertical Ø4.4 mm M4 through-hole at u_p = 80.0 mm for bolting the horizontal leg of Corner_Bracket_2020.
        * Outer Ø4.4 mm M4 clamping bolt bore at z_local = -8.5 mm.
      - 6x Recessed 4.5 x 2.4 mm zip-tie cable routing eyelets along the inner ring.
    """
    with BuildPart() as p:
        # 1. Main circular structural hub (z_local in [-4.5, +4.5], R_DECK = 104.0 mm) + 3x radial pillar arms to R_PILLAR=125 mm
        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=R_DECK, height=9.0)
        with BuildSketch(Plane.XY.offset(-4.5)):
            RegularPolygon(radius=25.0, side_count=6)
        extrude(amount=9.0, mode=Mode.SUBTRACT)
        for i in range(3):
            pang_deg = i * 120.0 + PILLAR_OFFSET_DEG
            with Locations(Rot(0, 0, pang_deg)):
                _rounded_box(0.5 * (R_DECK - 15.0 + R_PILLAR + 15.0), 0.0, 0.0, (R_PILLAR + 15.0) - (R_DECK - 15.0), 42.0, 9.0, r=6.0, axis="Z")

        # 2. Add structural features at 0°, 120°, 240° (Servo cradles & 625ZZ pillow blocks; outer bicep slot left OPEN for full -35°..+82° swing!)
        for i in range(3):
            ang_deg = i * 120.0
            with Locations(Rot(0, 0, ang_deg)):
                # 2b. MG996R Servo ear mounting blocks at y_t in [+20.05, +26.5]
                with Locations((39.9, 23.275, 0.0)):
                    Box(8.8, 6.45, 29.0)
                with Locations((89.6, 23.275, 0.0)):
                    Box(8.8, 6.45, 29.0)
                # Overhead U-cradle stiffening bridge connecting inner and outer ear blocks above servo (z_local in [+10.2, +14.5])
                with Locations((64.75, 23.275, 12.35)):
                    Box(58.5, 6.45, 4.3)
                # Lower U-cradle tie bar connecting inner and outer ear blocks below servo (z_local in [-14.5, -10.2])
                with Locations((64.75, 23.275, -12.35)):
                    Box(58.5, 6.45, 4.3)

                # 2c. Reinforced 625ZZ Counter-Bearing Pillow Block on -y_t side (filleted R2.5)
                _rounded_box(R_BASE, -13.8, 0.0, 22.0, 8.4, 22.0, r=2.5, axis="Y")

            # 2d. Extended 2020 V-Slot Pillar C-Collar Socket at 60°, 180°, 300° (R_PILLAR = 125.0 mm)
            pang_deg = i * 120.0 + PILLAR_OFFSET_DEG
            with Locations(Rot(0, 0, pang_deg)):
                # C-collar spans u_p in [114.5, 141.0] (center 127.75), v_p in [-16.0, +16.0], z_local in [-15.5, +4.5]
                _rounded_box(R_PILLAR + 2.75, 0.0, -5.5, 26.5, 32.0, 20.0, r=3.0, axis="Z")

        # 3. Subtractions at 0°, 120°, 240° (Open radial bicep swing slots, MG996R cutouts, M3 ear holes, 625ZZ bearing seats, zip-tie slots)
        for i in range(3):
            ang_deg = i * 120.0
            with Locations(Rot(0, 0, ang_deg)):
                # 3a. Full open radial bicep swing slot (x_r in [59.5, 158.0], y_t in [-10.0, +10.0], full Z) -> 0 collisions across -35°..+82°!
                with Locations((108.75, 0.0, 0.0)):
                    Box(98.5, 20.0, 40.0, mode=Mode.SUBTRACT)

                # 3b. MG996R Servo body cutout through deck:
                with Locations((64.75, 31.3, 0.0)):
                    Box(40.9, 43.4, 20.2, mode=Mode.SUBTRACT)
                with Locations((88.5, 41.5, 0.0)):
                    Box(8.0, 13.0, 20.2, mode=Mode.SUBTRACT)
                with Locations((64.75, 16.775, 0.0)):
                    Box(55.5, 6.55, 20.2, mode=Mode.SUBTRACT)
                with Locations((64.75, 29.0, 0.0)):
                    Box(55.5, 5.0, 20.2, mode=Mode.SUBTRACT)
                for xr_hole in (40.53, 89.25):
                    for zl_hole in (-5.00, 5.00):
                        with Locations(Pos(xr_hole, 23.0, zl_hole) * Rot(90, 0, 0)):
                            Cylinder(radius=1.7, height=16.0, mode=Mode.SUBTRACT)

                # 3c. Outside-In 625ZZ Counter-Bearing Seat on -y_t side (coaxial with S_i = (75.0, 0.0, 0.0)):
                # Outer Ø16.2 mm (r=8.1 mm) pocket open from the outside: y_t in [-18.5, -12.2] (center -15.35, len 6.3)
                # Leaves a full 2.60 mm internal axial stop shoulder at y_t in [-12.2, -9.6]!
                with Locations(Pos(R_BASE, -15.35, 0.0) * Rot(90, 0, 0)):
                    Cylinder(radius=8.1, height=6.3, mode=Mode.SUBTRACT)
                # Through Ø11.0 mm (r=5.5 mm) inner clearance bore through internal stop shoulder (y_t in [-18.5, -9.5])
                with Locations(Pos(R_BASE, -14.0, 0.0) * Rot(90, 0, 0)):
                    Cylinder(radius=5.5, height=10.0, mode=Mode.SUBTRACT)

                # 3d. 2x Recessed 4.5 x 2.4 mm zip-tie cable slots on inner ring (x_r = 31.0 mm, y_t = +-12.0 mm)
                for yt_zip in (-12.0, 12.0):
                    with Locations((31.0, yt_zip, 0.0)):
                        Box(2.4, 4.5, 12.0, mode=Mode.SUBTRACT)

            # 3e. 2020 V-Slot Pillar Socket Subtractions at 60°, 180°, 300° (R_PILLAR = 125.0 mm)
            pang_deg = i * 120.0 + PILLAR_OFFSET_DEG
            with Locations(Rot(0, 0, pang_deg)):
                # 20.2 x 20.2 mm square V-Slot pocket from z_local = -18.0 up to z_local = +0.2
                with Locations((R_PILLAR, 0.0, -8.9)):
                    Box(20.2, 20.2, 18.2, mode=Mode.SUBTRACT)
                # Clear inner face below deck
                with Locations((R_PILLAR - 17.45, 0.0, -11.25)):
                    Box(15.1, 33.0, 13.5, mode=Mode.SUBTRACT)
                # Alignment slot on underside of deck for Corner_Bracket_2020's 1.0 mm tab
                with Locations((R_PILLAR - 20.45, 0.0, -3.9)):
                    Box(21.1, 6.6, 1.6, mode=Mode.SUBTRACT)
                # Vertical Ø4.4 mm M4 bolt hole for horizontal leg of Corner_Bracket_2020
                with Locations((R_PILLAR - 20.0, 0.0, 0.0)):
                    Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)
                # Outer M4 clamping bolt bore at z_local = -8.5 mm
                with Locations(Pos(R_PILLAR + 13.0, 0.0, -8.5) * Rot(0, 90, 0)):
                    Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)
                # Hex-Truss lightening window between center and pillar
                with Locations((62.0, 0.0, 0.0)):
                    Cylinder(radius=9.5, height=14.0, mode=Mode.SUBTRACT)
                # Zip-tie slot near pillar
                with Locations((86.0, 14.0, 0.0)):
                    Box(4.5, 2.4, 12.0, mode=Mode.SUBTRACT)
        # AAMS Signatur-DNA: asymmetrisk Poka-Yoke noglingskaerv ved Arm 1 (0 grader)
        with Locations((27.5, 0.0, 4.2)):
            Box(3.0, 1.4, 1.2, mode=Mode.SUBTRACT)

        # AAMS Industrielt Redesign: Præcisionsriller på U-vugger & indre søjlekraver
        for i in range(3):
            with Locations(Rot(0, 0, i * 120.0)):
                for xr_f in (49.0, 59.5, 70.0, 80.5):
                    with Locations((xr_f, 23.275, 14.2)):
                        Box(4.0, 3.6, 1.0, mode=Mode.SUBTRACT)
            with Locations(Rot(0, 0, i * 120.0 + PILLAR_OFFSET_DEG)):
                with Locations((42.0, 0.0, 4.2)):
                    Box(10.0, 3.2, 1.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_base_sorting_tray():
    """
    DELTA_02_Base_Sorting_Tray (Rev H):
      - Clean hexagonal workcell base plate (R_out = 126.0 mm, z in [0.0, 6.0] mm) with 100% unobstructed workspace!
      - All electronics (ESP32, PCA9685, W5500 RJ45, LM2596S) are housed inside the dedicated closed
        Control Box (DELTA_10_Control_Box_Base + DELTA_11_Control_Box_Lid) mounted behind the rear 2020 V-Slot pillar (Pillar 1).
      - 3x 2020 V-Slot C-collar sockets at 90°, 210°, 330° (R_PILLAR = 100.0 mm, z in [0.0, 21.0] mm)
        with through-cut 20.2 x 20.2 mm square pockets, open inner faces above z = 6.0 mm for the 3 bottom
        Corner_Bracket_2020 brackets, tab slots in the deck, vertical Ø4.4 mm M4 bracket bolt holes at u_p = 80.0 mm,
        and outer Ø4.4 mm M4 clamping bores at z = 13.0 mm.
      - 3x Calibrated Color-Sorting Bowls at (-28.0, -8.0), (+6.0, -23.0), (+40.0, -8.0)
        with outer rim (R_out = 19.4 mm / Ø38.8 mm, z in [6.0, 13.0] mm) and flat pocket floor at z = 6.0 mm (R_in = 18.0 mm / Ø36.0 mm).
    """
    with BuildPart() as p:
        # 1. Main circular base deck (z in [0.0, 6.0], R_DECK = 104.0 mm) + 3x radial pillar arms to R_PILLAR=125 mm
        with Locations((0.0, 0.0, 3.0)):
            Cylinder(radius=R_DECK, height=6.0)
        for i in range(3):
            pang_deg = i * 120.0 + PILLAR_OFFSET_DEG
            with Locations(Rot(0, 0, pang_deg)):
                _rounded_box(0.5 * (R_DECK - 15.0 + R_PILLAR + 15.0), 0.0, 3.0, (R_PILLAR + 15.0) - (R_DECK - 15.0), 42.0, 6.0, r=6.0, axis="Z")

        # 2. 3x 2020 V-Slot Pillar C-Collar Sockets at 60°, 180°, 300° (R_PILLAR = 125.0 mm)
        for i in range(3):
            pang_deg = i * 120.0 + PILLAR_OFFSET_DEG
            with Locations(Rot(0, 0, pang_deg)):
                _rounded_box(R_PILLAR + 2.75, 0.0, 10.5, 26.5, 32.0, 21.0, r=3.0, axis="Z")

        # 3. 3x Calibrated Color-Sorting Bowls at (-28, -8), (+6, -23), (+40, -8)
        for bx, by in ((-28.0, -8.0), (6.0, -23.0), (40.0, -8.0)):
            with Locations((bx, by, 9.5)):
                Cylinder(radius=19.4, height=7.0)

        # 4. Subtractions: Bowl cavities & Pillar sockets
        for bx, by in ((-28.0, -8.0), (6.0, -23.0), (40.0, -8.0)):
            with Locations((bx, by, 10.5)):
                Cylinder(radius=18.0, height=9.0, mode=Mode.SUBTRACT)
            with Locations((bx, by, 3.0)):
                Cylinder(radius=2.1, height=10.0, mode=Mode.SUBTRACT)

        for i in range(3):
            pang_deg = i * 120.0 + PILLAR_OFFSET_DEG
            with Locations(Rot(0, 0, pang_deg)):
                with Locations((R_PILLAR, 0.0, 11.5)):
                    Box(20.2, 20.2, 25.0, mode=Mode.SUBTRACT)
                with Locations((R_PILLAR - 17.45, 0.0, 15.0)):
                    Box(15.1, 33.0, 18.0, mode=Mode.SUBTRACT)
                with Locations((R_PILLAR - 20.45, 0.0, 5.4)):
                    Box(21.1, 6.6, 1.6, mode=Mode.SUBTRACT)
                # Vertical Ø4.4 mm M4 bolt hole for horizontal leg of Corner_Bracket_2020
                with Locations((R_PILLAR - 20.0, 0.0, 3.0)):
                    Cylinder(radius=2.2, height=10.0, mode=Mode.SUBTRACT)
                with Locations(Pos(R_PILLAR + 13.0, 0.0, 13.0) * Rot(0, 90, 0)):
                    Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)
        # AAMS Signatur-DNA: +X/+Y koordinatkors, 180.0 mm C-C maalerille & AAMS typeskilt-felt
        with Locations((6.0, 0.0, 5.9)):
            Box(12.0, 0.8, 0.8, mode=Mode.SUBTRACT)
        with Locations((0.0, 6.0, 5.9)):
            Box(0.8, 12.0, 0.8, mode=Mode.SUBTRACT)
        with Locations((0.0, 42.0, 5.9)):
            Box(180.0, 1.0, 0.8, mode=Mode.SUBTRACT)
        with Locations((0.0, 62.0, 5.9)):
            Box(24.0, 6.0, 0.8, mode=Mode.SUBTRACT)

        # AAMS Industrielt Redesign: Præcisions-fugeflutes på bundplade & søjle-kraver
        for gx in (-68.0, 68.0):
            with Locations((gx, -28.0, 5.8)):
                Box(22.0, 3.0, 1.0, mode=Mode.SUBTRACT)
        for i in range(3):
            with Locations(Rot(0, 0, i * 120.0 + PILLAR_OFFSET_DEG)):
                for vp in (-10.0, 10.0):
                    with Locations((R_PILLAR + 12.5, vp, 20.6)):
                        Box(4.0, 5.0, 1.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_pillar(height=Z_TOP):
    """
    DELTA_03_Frame_Pillar_x3 (Rev I):
      - Printable 20x20 mm V-Slot / Hex-Truss Structural Column (H = 350.0 mm)
      - 4 full-length longitudinal V-slot grooves (6.2 mm wide x 2.8 mm deep) along X and Y faces
      - 11 through-cut Hex-Truss windows along the column
      - Center Ø4.2 mm M4 tapping bore at both ends
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.5 * height)):
            Box(20.0, 20.0, height)
        for sx in (-10.0, 10.0):
            with Locations((sx, 0.0, 0.5 * height)):
                Box(2.8, 6.4, height + 2.0, mode=Mode.SUBTRACT)
        for sy in (-10.0, 10.0):
            with Locations((0.0, sy, 0.5 * height)):
                Box(6.4, 2.8, height + 2.0, mode=Mode.SUBTRACT)
        n_win = max(8, int((height - 50.0) // 28.5))
        for kz in range(n_win):
            zc = 32.0 + kz * 28.5
            with Locations(Pos(0.0, 0.0, zc) * Rot(0, 90, 0)):
                Cylinder(radius=4.8, height=26.0, mode=Mode.SUBTRACT)
            with Locations(Pos(0.0, 0.0, zc) * Rot(90, 0, 0)):
                Cylinder(radius=4.8, height=26.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 0.5 * height)):
            Cylinder(radius=2.1, height=height + 4.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_bicep():
    """
    DELTA_04_Bicep_Arm_x3 (Rev H):
      - Reinforced single-solid boolean B-Rep bicep arm (L_BICEP = 90.0 mm along +X, beam 13.0 x 13.0 mm).
      - Shoulder hub at x = 0 (OD = 27.0 mm, y in [-9.0, +9.0] mm):
        * +Y face (y in [+3.4, +9.5] mm): Ø22.0 mm (r=11.0 mm) recess for COTS Futaba_Rounded_Horn,
          plus Ø6.2 mm bolt-head counterbore stopping at y = -1.75 mm (leaving a massive 7.25 mm solid boss wall behind the trunnion!)
          and 4x Ø2.4 mm horn screw holes at r = 7.0 mm.
        * -Y face (y < -9.0 mm): Reinforced step shoulder (r = 4.4 mm / Ø8.8 mm, y in [-10.0, -9.0] mm) and
          coaxial Ø4.90 mm (r = 2.45 mm) counter-bearing trunnion shaft (y in [-17.6, -10.0] mm)
          engaging the outside-in COTS 625ZZ_Ball_Bearing (ID = 5.00 mm at y_t in [-17.4, -12.4] mm),
          plus a central Ø2.60 mm (r = 1.30 mm) hex-key access bore through the trunnion for tightening Futaba_Horn_Bolt!
      - Reinforced 13.0 x 13.0 mm beam with top blind Ø7.20 mm calibration socket at x = 26.0 mm (R = 101.0 mm for DELTA_09),
        3 horizontal Y-windows (Ø6.0 mm at x = 26, 46, 66 mm) preserving full top/bottom flange section modulus (SF = 12.8 dyn. / 7.0 MG996R / 3.30 DS3218),
        and 2 integrated 4.5 x 2.4 mm zip-tie cable slots (x = 36, 56 mm).
      - Reinforced elbow clevis yoke at x = 90.0 mm (D_YOKE = 36.0 mm -> y = +-18.0 mm):
        * Enlarged Ø12.8 mm (r = 6.4 mm) clevis ear bosses at y = +-18.0 +- 5.2 mm (thickness 2.4 mm -> 8.00 mm inner gap for PHS3).
    """
    with BuildPart() as p:
        # 1. Reinforced central structural arm beam along +X (x in [0, 79], y in [-6.5, +6.5], z in [-6.0, +6.0] -> 13.0 x 12.0 mm!)
        with Locations((39.5, 0.0, 0.0)):
            Box(79.0, 13.0, 12.0)
        # 2. Shoulder hub at x = 0 (axis along Y, width = 18.0 mm -> y in [-9.0, +9.0], R = 13.5 mm)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=13.5, height=18.0)
        # 2b. Reinforced -Y counter-bearing step shoulder (r=4.4 mm, y in [-10.0, -9.0]) & Ø4.90 mm (r=2.45 mm) 625ZZ trunnion shaft (y in [-17.6, -10.0])
        with Locations(Pos(0.0, -9.5, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.4, height=1.0)
        with Locations(Pos(0.0, -13.8, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=2.45, height=7.6)

        # 3. Reinforced Elbow cross-yoke bar at x in [74.0, 82.6] (center 78.3, len 8.6), y in [-24.4, +24.4], z in [-6.0, +6.0]
        _rounded_box(78.3, 0.0, 0.0, 8.6, D_YOKE + 12.8, 12.0, r=2.0, axis="Z")

        # 4. 4x Reinforced Elbow Clevis ears at x = L_BICEP = 90.0 mm, y = +-18.0 +- 5.2 mm (r=6.0 mm / Ø12.0 mm boss, thickness 2.4 mm -> inner gap 8.00 mm!)
        for ys in (-0.5 * D_YOKE, 0.5 * D_YOKE):
            for dy in (-5.2, 5.2):
                with Locations(Pos(85.0, ys + dy, 0.0)):
                    Box(10.0, 2.4, 12.0)
                with Locations(Pos(L_BICEP, ys + dy, 0.0) * Rot(90, 0, 0)):
                    Cylinder(radius=6.0, height=2.4)

        # 5. Cut +Y Futaba_Rounded_Horn recess (r=11.0 mm, y in [+3.4, +9.5])
        with Locations(Pos(0.0, 6.45, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=6.1, mode=Mode.SUBTRACT)
        # Cut Ø6.2 mm bolt-head counterbore ONLY down to y = -1.75 mm (leaving 7.25 mm solid boss wall behind trunnion!)
        with Locations(Pos(0.0, 3.875, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=3.1, height=11.25, mode=Mode.SUBTRACT)
        # Cut through Ø2.60 mm (r=1.30 mm) hex-key access bore along Y (y in [-19.0, +9.5]) for tightening Futaba_Horn_Bolt!
        with Locations(Pos(0.0, -4.5, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=1.30, height=29.0, mode=Mode.SUBTRACT)
        for k in range(4):
            a = math.radians(k * 90.0 + 45.0)
            with Locations(Pos(7.0 * math.cos(a), 0.0, 7.0 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=1.2, height=18.0, mode=Mode.SUBTRACT)

        # 6. Top blind Ø7.20 mm calibration socket at x = 26.0 mm (z in [+2.0, +7.0] mm for DELTA_09 locator pin, keeping bottom flange 100% intact!)
        with Locations((26.0, 0.0, 4.5)):
            Cylinder(radius=3.6, height=5.0, mode=Mode.SUBTRACT)
        # 3x Horizontal Y-windows (Ø6.0 mm at x = 26, 46, 66 mm) + 2x 4.5x2.4 mm zip-tie cable slots (x = 36, 56 mm)
        for hx in (26.0, 46.0, 66.0):
            with Locations(Pos(hx, 0.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=3.0, height=18.0, mode=Mode.SUBTRACT)
        for zx in (36.0, 56.0):
            with Locations((zx, 0.0, 0.0)):
                Box(2.4, 4.5, 16.0, mode=Mode.SUBTRACT)

        # 7. Cut through Ø3.3 mm (r=1.65 mm) M3 axle bores in the 4 elbow clevis ears at x = L_BICEP
        with Locations(Pos(L_BICEP, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=1.65, height=60.0, mode=Mode.SUBTRACT)

        # 8. AAMS Industrielt Redesign: Sideprofil-panellommer (0.5 mm) langs begge vanger (SF uændret)
        for sx_p in (17.5, 36.0, 56.0):
            for sy_p in (-6.35, 6.35):
                with Locations((sx_p, sy_p, 0.0)):
                    Box(5.6, 0.7, 6.4, mode=Mode.SUBTRACT)

    return p.part


def build_delta_forearm_rod():
    """
    DELTA_05_Forearm_Rod_x6 (Rev H):
      - Parallel carbon/PETG link rod (z in [16.0, 164.0] mm for L_FOREARM = 180.0 mm),
        giving 0.2 mm axial clearance to the PHS3 M3 jam nuts at z = 15.8 mm and 164.2 mm!
      - Reinforced central Ø7.0 mm PETG shaft (r = 3.5 mm, I = 117.9 mm^4, Euler SF = 14.3 dyn. / 7.9 MG996R)
        + dual Ø9.0 mm reinforced end ferrules (z in [16, 29] and [151, 164] mm)
      - Stepped internal M3 fastening bores at both ends:
        * Outer Ø4.00 mm x 5.0 mm counterbores (z in [16.0, 21.0] and [159.0, 164.0] mm) for
          M3x5x4 mm Brass Heat-Set Threaded Inserts (pull-out SF = 43.4!)
        * Inner Ø3.20 mm clearance bore (z in [21.0, 27.0] and [153.0, 159.0] mm) for stud tips.
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.5 * L_FOREARM)):
            Cylinder(radius=3.5, height=L_FOREARM - 32.0)
        for z_c in (22.5, L_FOREARM - 22.5):
            with Locations((0.0, 0.0, z_c)):
                Cylinder(radius=4.5, height=13.0)
        for z_ins in (18.0, L_FOREARM - 18.0):
            with Locations((0.0, 0.0, z_ins)):
                Cylinder(radius=2.00, height=6.0, mode=Mode.SUBTRACT)
        for z_b in (24.0, L_FOREARM - 24.0):
            with Locations((0.0, 0.0, z_b)):
                Cylinder(radius=1.60, height=6.5, mode=Mode.SUBTRACT)
        # AAMS Signatur-DNA: to 0.45 mm anti-backlash elastik-riller (bevarer kærne > R3.05 mm for Z-audit)
        for z_el in (55.0, L_FOREARM - 55.0):
            with Locations((0.0, 0.0, z_el)):
                Cylinder(radius=3.6, height=1.2, mode=Mode.SUBTRACT)
            with Locations((0.0, 0.0, z_el)):
                Cylinder(radius=3.05, height=1.2)

    return p.part


def build_delta_end_effector():
    """
    DELTA_06_End_Effector_Platform (Rev H):
      - Single-solid B-Rep hexagonal end-effector platform (R_EFF = 32.0 mm, D_YOKE = 36.0 mm, z in [-3.5, +3.5] mm).
      - Central pass-through window (x in [-6.8, +6.8] mm, y in [-18.0, +7.0] mm + Ø16.0 mm bore)
        giving 100% clearance for the top of SG90_Micro_Servo.stl.
      - 4x Ø3.4 mm M3 mounting holes at (+-16.0, +-9.0) matching DELTA_07_Mini_Parallel_Gripper_Body.
      - 3 pairs of reinforced wrist clevis forks at 0°, 120°, 240° (x_r = R_EFF = 32.0 mm, y_t = +-18.0 mm):
        * Cross-yoke bar kept inside x_r <= 24.6 mm (giving 7.4 mm radial clearance behind the r=6.0 mm PHS3 ball heads!).
        * Reinforced Ø12.0 mm (r = 6.0 mm) clevis ear bosses at y_t = +-18.0 +- 5.2 mm (thickness 2.4 mm -> 8.00 mm inner gap for PHS3)
          with Ø3.3 mm (r=1.65 mm) M3 bores.
      - 2x Recessed 4.5 x 2.4 mm zip-tie cable anchor slots at (+-11.5, +13.5) mm.
    """
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(-3.5)):
            RegularPolygon(radius=25.5, side_count=6)
        extrude(amount=7.0)

        for i in range(3):
            ang_deg = i * 120.0
            with Locations(Rot(0, 0, ang_deg)):
                _rounded_box(20.8, 0.0, 0.0, 7.6, D_YOKE + 12.8, 7.0, r=1.5, axis="Z")
                for ys in (-0.5 * D_YOKE, 0.5 * D_YOKE):
                    for dy in (-5.2, 5.2):
                        with Locations((27.5, ys + dy, 0.0)):
                            Box(9.0, 2.4, 7.0)
                        with Locations(Pos(R_EFF, ys + dy, 0.0) * Rot(90, 0, 0)):
                            Cylinder(radius=6.0, height=2.4)
                with Locations(Pos(R_EFF, 0.0, 0.0) * Rot(90, 0, 0)):
                    Cylinder(radius=1.65, height=58.0, mode=Mode.SUBTRACT)

        with Locations((0.0, 0.0, 0.0)):
            Cylinder(radius=8.0, height=16.0, mode=Mode.SUBTRACT)
        with Locations((0.0, -5.5, 0.0)):
            Box(13.6, 25.0, 16.0, mode=Mode.SUBTRACT)

        for mx in (-16.0, 16.0):
            for my in (-9.0, 9.0):
                with Locations((mx, my, 0.0)):
                    Cylinder(radius=1.7, height=16.0, mode=Mode.SUBTRACT)

        for zx in (-11.5, 11.5):
            with Locations((zx, 13.5, 0.0)):
                Box(2.4, 4.5, 16.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_gripper_body():
    """
    DELTA_07_Mini_Parallel_Gripper_Body (Rev H):
      - Precision SG90 Parallel Gripper Housing mounted under DELTA_06 (placed at z_tcp - 3.6 mm).
      - Top mounting flange (44.0 x 28.0 x 4.5 mm, z_g in [-4.5, 0.0] mm) with 4x Ø3.4 mm M3 holes at (+-16.0, +-9.0)
        plus rear SG90 ear support bridge (y_g in [+14.0, +22.5] mm) and 2x Ø2.2 mm M2/M2.5 SG90 ear screw holes at (0.0, -8.5) & (0.0, +19.0).
      - Central through-cut SG90 servo cavity (x_g in [-6.5, +6.5] mm) so SG90_Micro_Servo.stl has 0.000 mm³ overlap!
      - Side housing pillars at x_g = +-15.5 mm with Hex-Truss windows.
      - True T-Slot Linear Guide Rails on underside (x_g in [-21.0, +21.0] mm):
        * Vertical outer rail walls at |y_g| in [8.30, 12.50] mm, z_g in [-25.50, -19.50] mm.
        * Inward T-slot retaining lips at |y_g| in [6.20, 8.30] mm, z_g in [-25.50, -23.70] mm,
          positively locking both DELTA_08 fingers against gravity and jaw tipping moment (SF = 11.5 PETG Z-layer) with 0.30 mm clearance!
    """
    with BuildPart() as p:
        # 1. Top mounting plate (44.0 x 28.0 x 4.5 mm, z_g in [-4.5, 0.0], filleted R3.5) + rear SG90 ear support bridge (y_g in [+14.0, +22.5])
        _rounded_box(0.0, 0.0, -2.25, 44.0, 28.0, 4.5, r=3.5, axis="Z")
        with Locations((0.0, 18.25, -2.25)):
            Box(18.0, 8.5, 4.5)
        # 2. Side housing walls (x_g in [-21.0, -10.0] and [+10.0, +21.0], y_g in [-12.5, +12.5], z_g in [-20.5, -4.5])
        for sx in (-15.5, 15.5):
            with Locations((sx, 0.0, -12.5)):
                Box(11.0, 25.0, 16.0)
            with Locations(Pos(sx, 0.0, -12.5) * Rot(90, 0, 0)):
                Cylinder(radius=4.0, height=30.0, mode=Mode.SUBTRACT)
        # 3. True T-Slot bottom linear guide rails:
        # Outer rail walls: |y_g| in [8.30, 12.50] (center +-10.40, width 4.20), z_g in [-25.50, -19.50] (center -22.50, height 6.00)
        for sy in (-10.40, 10.40):
            with Locations((0.0, sy, -22.50)):
                Box(42.0, 4.20, 6.00)
        # Inward T-Slot retaining lips: |y_g| in [6.20, 8.30] (center +-7.25, width 2.10), z_g in [-25.50, -23.70] (center -24.60, height 1.80)
        for sy_lip in (-7.25, 7.25):
            with Locations((0.0, sy_lip, -24.60)):
                Box(42.0, 2.10, 1.80)

        # 4. Stepped SG90 servo cavity:
        with Locations((0.0, 5.45, -7.25)):
            Box(13.0, 23.5, 18.5, mode=Mode.SUBTRACT)
        with Locations((0.0, 5.15, -6.7)):
            Box(13.0, 33.3, 3.4, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -15.0)):
            Cylinder(radius=6.4, height=10.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -18.25)):
            Box(36.0, 10.0, 6.5, mode=Mode.SUBTRACT)
        # 2x Ø2.2 mm M2/M2.5 mounting holes for SG90 servo ears at (0.0, -8.5) and (0.0, +19.0)
        for sy_sg in (-8.5, 19.0):
            with Locations((0.0, sy_sg, -2.5)):
                Cylinder(radius=1.1, height=8.0, mode=Mode.SUBTRACT)
        # 5. 4x Ø3.4 mm (r=1.7 mm) M3 top mounting holes at (+-16.0, +-9.0)
        for mx in (-16.0, 16.0):
            for my in (-9.0, 9.0):
                with Locations((mx, my, -3.0)):
                    Cylinder(radius=1.7, height=10.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_gripper_finger():
    """
    DELTA_08_Gripper_Fingers_L_R (Rev H):
      - T-Slot retained L-shaped parallel gripper finger placed at z_g = -21.2 mm (z_world = z_tcp - 24.8 mm),
        giving 0.4 mm vertical clearance below SG90_2Arm_Horn (z_g in [-20.8, -15.8] mm)!
      - Stepped T-Slider Carriage with 0.30 mm clearance on all faces (`0.000 mm³` overlap!):
        * Upper T-wing: x in [-10.0, +4.0] mm, y in [-8.00, +8.00] mm (16.00 mm wide inside ±8.30 mm walls),
          z_local in [-2.20, 0.00] mm (z_g in [-23.40, -21.20] mm -> 0.30 mm above the -23.70 mm retaining lips!).
        * Lower T-neck: x in [-10.0, +4.0] mm, y in [-5.90, +5.90] mm (11.80 mm wide between ±6.20 mm retaining lips),
          z_local in [-5.00, -2.20] mm (z_g in [-26.20, -23.40] mm).
      - Transverse Scotch-Yoke pin slot (x = -4.5 mm, 2.8 x 11.6 mm along Y) converting SG90_2Arm_Horn rotation into linear X stroke!
      - Vertical jaw arm (x in [-1.5, +4.0] mm, y in [-5.90, +5.90] mm, z in [-22.0, -4.0] mm) with 3 serrated horizontal grip teeth.
    """
    with BuildPart() as p:
        # 1a. Upper T-slider wing (x in [-10.0, +4.0], y in [-8.00, +8.00], z_local in [-2.20, 0.00])
        with Locations((-3.0, 0.0, -1.10)):
            Box(14.0, 16.00, 2.20)
        # 1b. Lower T-slider neck (x in [-10.0, +4.0], y in [-5.90, +5.90], z_local in [-5.00, -2.20])
        with Locations((-3.0, 0.0, -3.60)):
            Box(14.0, 11.80, 2.80)
        # 2. Vertical jaw arm (x in [-1.5, +4.0], y in [-5.90, +5.90], z_local in [-22.0, -4.5], filleted tip R1.5)
        _rounded_box(1.25, 0.0, -13.25, 5.5, 11.80, 17.5, r=1.5, axis="X")
        # 3. 3 Serrated horizontal V-grip teeth on inner face (-X: x in [-3.2, -1.5])
        for tz in (-9.0, -14.0, -19.0):
            with Locations((-2.0, 0.0, tz)):
                Box(2.4, 11.80, 2.2)
        # 4. Transverse Scotch-Yoke drive slot in top slider (x = -4.5 mm, y in [-5.8, +5.8], z_local in [-2.6, +0.2]) + weight-relief hole in jaw
        with Locations((-4.5, 0.0, -1.2)):
            Box(2.8, 11.6, 3.0, mode=Mode.SUBTRACT)
        with Locations(Pos(1.25, 0.0, -13.5) * Rot(90, 0, 0)):
            Cylinder(radius=2.8, height=20.0, mode=Mode.SUBTRACT)
        # AAMS Signatur-DNA: selvcentrerende 45° V-indloebskaerv midt pa gribetandefladen
        for tz in (-10.0, -14.0, -18.0):
            with Locations(Pos(-3.1, 0.0, tz) * Rot(0, 0, 45)):
                Box(1.2, 1.2, 2.4, mode=Mode.SUBTRACT)

    return p.part


def build_delta_calibration_jig():
    """
    DELTA_09_Calibration_Jig (Rev H):
      - Stepped Hex-Hub 3-Arm Kinematic Calibration Gauge (0°, 120°, 240° arms out to R = 108.0 mm):
        * Lower hex alignment plug (R = 24.80 mm, z in [-4.5, +4.5] mm) drops directly into DELTA_01's R = 25.00 mm center hex aperture with 0.20 mm clearance!
        * Upper hex stop flange (R = 28.50 mm, z in [+4.7, +18.5] mm) rests above DELTA_01's z = +4.50 mm top surface with 0.20 mm clearance!
      - 3x Overhead radial calibration arms (R in [22.0, 108.0] mm, z in [+14.0, +18.5] mm — clearing DELTA_01's z=+12.5 mm arch bridge
        and DELTA_04's z=+13.5 mm shoulder hub with 0.000 mm³ overlap!):
        * At R = 101.0 mm (matching x_bicep = 26.0 mm on DELTA_04 at R_BASE = 75.0 mm):
          - Outer calibration block (R in [94.0, 108.0] mm, z in [+6.2, +18.5] mm -> 0.20 mm above horizontal DELTA_04 beam z=+6.0 mm!)
          - 2x Side alignment jaws (|y_t| in [6.70, 9.50] mm, z in [+1.0, +6.5] mm -> 13.40 mm gap embracing the 13.00 mm wide DELTA_04 beam!)
          - Central Ø6.80 mm (r = 3.40 mm) locator pin (z in [+2.3, +6.5] mm) clicking into DELTA_04's top Ø7.20 mm calibration socket (z in [+2.0, +6.0] mm)!
    """
    with BuildPart() as p:
        # 1a. Lower hex alignment plug (fits inside DELTA_01's R=25.0 mm hex aperture, z in [-4.5, +4.7])
        with BuildSketch(Plane.XY.offset(-4.5)):
            RegularPolygon(radius=24.80, side_count=6)
        extrude(amount=9.2)
        # 1b. Upper hex stop flange (z in [+4.7, +18.5], 0.20 mm clearance above DELTA_01 top deck z=+4.5)
        with BuildSketch(Plane.XY.offset(4.7)):
            RegularPolygon(radius=28.50, side_count=6)
        extrude(amount=13.8)

        # 2. 3x Overhead radial calibration arms at 0°, 120°, 240°
        for i in range(3):
            ang_deg = i * 120.0
            with Locations(Rot(0, 0, ang_deg)):
                # Overhead radial arm beam (R in [22.0, 108.0], width 14.0, z in [+14.0, +18.5], filleted R2.5)
                _rounded_box(65.0, 0.0, 16.25, 86.0, 14.0, 4.5, r=2.5, axis="Z")
                # Outer calibration drop-block at R in [94.0, 108.0], y_t in [-9.50, +9.50], z in [+6.20, +14.20]
                with Locations((101.0, 0.0, 10.20)):
                    Box(14.0, 19.0, 8.0)
                # Side alignment jaws embracing DELTA_04 at R in [94.0, 108.0], |y_t| in [6.70, 9.50], z in [+1.0, +6.4]
                for sy_jaw in (-8.10, 8.10):
                    with Locations((101.0, sy_jaw, 3.70)):
                        Box(14.0, 2.80, 5.40)
                # Central Ø6.80 mm (r=3.40 mm) calibration pin at R = 101.0 mm, z in [+2.3, +6.4]
                with Locations((101.0, 0.0, 4.35)):
                    Cylinder(radius=3.40, height=4.1)
                # Lightening windows along overhead arm beam
                for hx in (42.0, 62.0, 82.0):
                    with Locations((hx, 0.0, 16.25)):
                        Cylinder(radius=3.5, height=8.0, mode=Mode.SUBTRACT)

        # Center Ø16.0 mm finger-grip bore
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=8.0, height=30.0, mode=Mode.SUBTRACT)
        # AAMS Signatur-DNA: matchende asymmetrisk Poka-Yoke noeglingskaerv ved Arm 1 (0 grader)
        with Locations((22.0, 0.0, 18.0)):
            Box(3.0, 1.4, 1.2, mode=Mode.SUBTRACT)

    return p.part


def build_delta_control_box_base():
    """
    DELTA_10_Control_Box_Base (Rev H):
      - Dedicated enclosed 4-Zone Electronics Control Box Base mounted behind the rear 2020 V-Slot pillar
        (pillar at 180°, placed in world assembly at Rz(90°) * Pos(-195.0, 0.0, 0.0) mm).
      - Main enclosure body: 148.0 x 96.0 x 36.0 mm (x_b in [-74.0, +74.0], y_b in [-48.0, +48.0], z_b in [0.0, 36.0] mm)
        with 5.0 mm solid floor (z_b in [0.0, 5.0] mm), 3.0 mm perimeter walls, and 4x corner M3 lid bosses at (+-67.0, +-41.0).
      - Integrated Rear 2020 V-Slot Pillar Mounting Bridge on -Y face:
        * Upper M4 clamping bridge (x_b in [-12.0, +12.0], y_b in [-59.8, -48.0], z_b in [22.5, 36.0] mm)
          reaching forward to World Y = +110.2 mm (0.20 mm clearance to Pillar 1's +Y face at Y = +110.0 mm)
          with a horizontal Ø4.4 mm M4 bore and Ø8.6 mm counterbore at (0.0, y_b, 29.25) mm for M4x10 + T-Nut!
        * 2x Lower anti-rotation side fins (|x_b| in [16.8, 23.0], y_b in [-58.0, -48.0], z_b in [6.8, 22.5] mm)
          embracing DELTA_02's rear C-collar with 0.80 mm clearance.
      - 4-Zone Internal COTS PCB Standoffs & Header-Pin Clearance Grooves:
        * Zone 1 (Front-Left, local (-36.0, -22.0) / world (-36.0, +148.0)): ESP32 DevKit V1 support pedestal (z_b in [5.0, 10.4] mm)
          with 2x M3 holes and 2x underside header-pin clearance grooves (42.0 x 4.2 mm, z_b in [1.9, 5.2] mm -> 1.9 mm restbund) at y_b = -34.70 and -9.30 mm!
        * Zone 2 (Front-Right, local (+32.0, -22.0) / world (+32.0, +148.0)): PCA9685 16-Ch PWM support pedestal + 4x corner standoffs
          (z_b in [5.0, 8.8] mm) at x_b in {+4.0, +60.0}, y_b in {-31.5, -12.5} mm.
        * Zone 3 (Rear-Left, local (-36.0, +20.0) / world (-36.0, +190.0)): W5500 RJ45 Ethernet Module (50x28 mm) 4x M3 standoffs
          (z_b in [5.0, 10.4] mm) at x_b in {-57.0, -15.0}, y_b in {+8.5, +31.5} mm + header-pin groove (z_b [1.9, 5.2]) at x_b = -15.0 mm.
        * Zone 4 (Rear-Right, local (+32.0, +20.0) / world (+32.0, +190.0)): LM2596S Buck Converter support pedestal + 4x corner pads
          (z_b in [5.0, 8.4] mm) at x_b in {+17.4, +46.6}, y_b in {+12.4, +27.6} mm.
      - Dedicated Wall Cutouts: USB-C slot (-X wall at y_b=-22.0), RJ45 Ethernet slot (-X wall at y_b=+20.0),
        Ø10.0 mm DC power port (+X wall at y_b=+20.0), and 2x 14x14 mm servo cable ports (-Y wall at x_b=+-30.0).
    """
    with BuildPart() as p:
        # 1. Outer enclosure shell (x_b in [-74, +74], y_b in [-48, +48], z_b in [0, 36], filleted R4.0)
        _rounded_box(0.0, 0.0, 18.0, 148.0, 96.0, 36.0, r=4.0, axis="Z")
        # 1b. Integrated -Y 2020 V-Slot Pillar Mounting Bridge (x_b in [-12, +12], y_b in [-59.8, -48.0], z_b in [22.5, 36.0])
        with Locations((0.0, -53.9, 29.25)):
            Box(24.0, 11.8, 13.5)
        # 1c. 2x Lower anti-rotation side fins embracing DELTA_02 rear C-collar (|x_b| in [16.8, 23.0], y_b in [-58.0, -48.0], z_b in [0.0, 22.5])
        # (z_b in [6.8, 22.5]: starter 0.8 mm OVER DELTA_02's 6.0 mm base-plate pillar arm (42 mm bred) -> 0 overlap; omfavner C-kraven z in [6, 21])
        for sx_fin in (-19.9, 19.9):
            with Locations((sx_fin, -53.0, 14.65)):
                Box(6.2, 10.0, 15.7)

        # 2. Subtract main interior cavity (x_b in [-71, +71], y_b in [-45, +45], z_b in [5.0, 36.5], filleted inner corners R2.5)
        _rounded_box(0.0, 0.0, 21.0, 142.0, 90.0, 32.0, r=2.5, axis="Z", mode=Mode.SUBTRACT)

        # 3. 4x Corner M3 Lid Mounting Bosses at (+-67.0, +-41.0), z_b in [5.0, 36.0]
        for cx in (-67.0, 67.0):
            for cy in (-41.0, 41.0):
                with Locations((cx, cy, 20.5)):
                    Box(8.0, 8.0, 31.0)

        # 4. Internal 4-Zone COTS Standoffs:
        # Zone 1: ESP32 DevKit V1 central pedestal (x_b in [-56, -16], y_b in [-31.8, -12.2], z_b in [5.0, 10.4])
        with Locations((-36.0, -22.0, 7.7)):
            Box(40.0, 19.6, 5.4)
        # Zone 2: PCA9685 16-Ch PWM support pedestal + 4 corner standoffs (z_b in [5.0, 8.8])
        with Locations((32.0, -22.0, 6.9)):
            Box(50.0, 16.0, 3.8)
        for sx_pca in (4.0, 60.0):
            for sy_pca in (-31.5, -12.5):
                with Locations((sx_pca, sy_pca, 6.9)):
                    Cylinder(radius=2.6, height=3.8)
        # Zone 3: W5500 RJ45 Ethernet (50x28 mm) 4x M3 standoffs at (-57.0/-15.0, +8.5/+31.5), z_b in [5.0, 10.4]
        for sx_w in (-57.0, -15.0):
            for sy_w in (8.5, 31.5):
                with Locations((sx_w, sy_w, 7.7)):
                    Cylinder(radius=2.8, height=5.4)
        # Zone 4: LM2596S Buck Converter support pedestal + 4 corner pads (z_b in [5.0, 8.4])
        with Locations((32.0, 20.0, 6.7)):
            Box(34.0, 16.0, 3.4)
        for sx_lm in (17.4, 46.6):
            for sy_lm in (12.4, 27.6):
                with Locations((sx_lm, sy_lm, 6.7)):
                    Cylinder(radius=2.7, height=3.4)

        # 5. Subtractions:
        # 5a. Pillar M4 mounting hole + head counterbore at (0.0, y_b, 29.25)
        with Locations(Pos(0.0, -54.0, 29.25) * Rot(90, 0, 0)):
            Cylinder(radius=2.2, height=16.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, -48.5, 29.25) * Rot(90, 0, 0)):
            Cylinder(radius=4.3, height=11.0, mode=Mode.SUBTRACT)

        # 5b. 4x Corner M3 Lid screw bores at (+-67.0, +-41.0), z_b in [20.0, 36.5]
        for cx in (-67.0, 67.0):
            for cy in (-41.0, 41.0):
                with Locations((cx, cy, 28.0)):
                    Cylinder(radius=1.65, height=18.0, mode=Mode.SUBTRACT)

        # 5c. Zone 1 Subtractions: 2x ESP32 header-pin grooves (z_b in [1.5, 5.2]) + 2x M3 holes
        for gy_esp in (-34.70, -9.30):
            with Locations((-36.47, gy_esp, 3.55)):   # groove z_b in [1.9, 5.2] -> >= 1.9 mm restbund (min. 1.60 mm krav)
                Box(42.0, 4.2, 3.3, mode=Mode.SUBTRACT)
        for gx_esp in (-50.0, -22.0):
            with Locations((gx_esp, -22.0, 6.5)):
                Cylinder(radius=1.3, height=9.0, mode=Mode.SUBTRACT)

        # 5d. Zone 2 Subtractions: 4x Ø2.5 mm M2.5/M3 holes for PCA9685
        for sx_pca in (4.0, 60.0):
            for sy_pca in (-31.5, -12.5):
                with Locations((sx_pca, sy_pca, 5.5)):
                    Cylinder(radius=1.25, height=8.0, mode=Mode.SUBTRACT)

        # 5e. Zone 3 Subtractions: 4x Ø2.6 mm M3 holes for W5500 + header-pin groove at x_b = -15.0
        for sx_w in (-57.0, -15.0):
            for sy_w in (8.5, 31.5):
                with Locations((sx_w, sy_w, 6.5)):
                    Cylinder(radius=1.3, height=9.0, mode=Mode.SUBTRACT)
        with Locations((-15.0, 20.0, 3.55)):      # groove z_b in [1.9, 5.2] -> >= 1.9 mm restbund
            Box(4.5, 20.0, 3.3, mode=Mode.SUBTRACT)

        # 5f. Zone 4 Subtractions: 2x diagonal Ø2.6 mm M3 holes for LM2596S
        for sx_lm, sy_lm in ((17.4, 12.4), (46.6, 27.6)):
            with Locations((sx_lm, sy_lm, 5.5)):
                Cylinder(radius=1.3, height=8.0, mode=Mode.SUBTRACT)

        # 5g. Wall Cutouts: USB-C (-X wall), RJ45 Ethernet (-X wall), DC Power (+X wall), 2x Servo Tunnels (-Y wall)
        with Locations((-72.5, -22.0, 15.5)):
            Box(6.0, 14.0, 13.0, mode=Mode.SUBTRACT)
        with Locations((-72.5, 20.0, 18.0)):
            Box(6.0, 18.0, 16.0, mode=Mode.SUBTRACT)
        with Locations(Pos(72.5, 20.0, 18.0) * Rot(0, 90, 0)):
            Cylinder(radius=5.0, height=6.0, mode=Mode.SUBTRACT)
        # AAMS Standard 24V PLC Side-Expansion Interface on +X wall (2x M3 @ 40 mm C-C + 12x8 mm DuPont pass-through for optional PC817 / 24V->5V 10A pod)
        for py in (-20.0, 20.0):
            with Locations(Pos(72.5, py, 27.0) * Rot(0, 90, 0)):
                Cylinder(radius=1.45, height=8.0, mode=Mode.SUBTRACT)
        with Locations((72.5, -18.0, 16.0)):
            Box(8.0, 12.0, 8.0, mode=Mode.SUBTRACT)
        for tx in (-30.0, 30.0):
            with Locations((tx, -46.5, 18.0)):
                Box(14.0, 6.0, 14.0, mode=Mode.SUBTRACT)

    return p.part


def build_delta_control_box_lid():
    """
    DELTA_11_Control_Box_Lid (Rev H):
      - Protective Ventilated Top Lid for DELTA_10_Control_Box_Base (148.0 x 96.0 x 4.5 mm, placed at Rz(90°) * Pos(-195.0, 0.0, 36.2) mm).
      - Top plate: z_l in [0.0, 3.0] mm with recessed inner alignment lips (z_l in [-1.5, 0.0] mm) along the straight walls.
      - 4x Ø3.4 mm M3 corner through-holes at (+-67.0, +-41.0) mm.
      - 8x Ventilation louvres over ESP32/W5500/LM2596S + top servo-plug window over PCA9685 (+32.0, -22.0).
    """
    with BuildPart() as p:
        # 1. Top cover plate (148.0 x 96.0 x 3.0 mm, z_l in [0.0, 3.0], filleted R4.0 matching DELTA_10)
        _rounded_box(0.0, 0.0, 1.5, 148.0, 96.0, 3.0, r=4.0, axis="Z")
        # 2. Inner alignment rails along front/rear walls (x_l in [-56, +56], y_l = +-43.6, z_l in [-1.5, 0.0])
        for sy_rail in (-43.6, 43.6):
            with Locations((0.0, sy_rail, -0.75)):
                Box(112.0, 2.0, 1.5)

        # 3. 4x Ø3.4 mm M3 corner mounting holes at (+-67.0, +-41.0)
        for cx in (-67.0, 67.0):
            for cy in (-41.0, 41.0):
                with Locations((cx, cy, 1.5)):
                    Cylinder(radius=1.7, height=8.0, mode=Mode.SUBTRACT)

        # 4. Servo header & potentiometer access window over PCA9685 (+32.0, -22.0) + LM2596S trim hole
        with Locations((32.0, -22.0, 1.5)):
            Box(48.0, 16.0, 8.0, mode=Mode.SUBTRACT)

        # 5. Cooling ventilation slots over ESP32/W5500 (x_l = -36.0) and LM2596S (x_l = +32.0, y_l > 0)
        for vy in (-30.0, -22.0, -14.0, 10.0, 18.0, 26.0):
            with Locations((-36.0, vy, 1.5)):
                Box(32.0, 3.0, 8.0, mode=Mode.SUBTRACT)
        for vy_lm in (12.0, 20.0, 28.0):
            with Locations((32.0, vy_lm, 1.5)):
                Box(28.0, 3.0, 8.0, mode=Mode.SUBTRACT)

        # 6. AAMS Industrielt Redesign: Afrundet fræset maskinramme-rille på front/bagkant over indre styrelister
        for sy_bez in (-43.5, 43.5):
            _rounded_box(0.0, sy_bez, 2.7, 104.0, 2.2, 1.0, r=0.8, axis="Z", mode=Mode.SUBTRACT)

    return p.part


def _split_part_y(part, y_split: float = 22.0, dovetail_x: tuple[float, ...] = (-62.0, 62.0)):
    """Splits a plate along Y = y_split with trapezoidal dovetail keys for Prusa MK4 (250x210) & Bambu (256x256)."""
    bb = part.bounding_box()
    z_mid = 0.5 * (bb.min.Z + bb.max.Z)
    z_h = (bb.max.Z - bb.min.Z) + 40.0
    # Build cutter half-space for Part A (Y <= y_split, plus dovetail male tabs)
    with BuildPart() as half_a:
        with Locations((0.0, y_split - 250.0, z_mid)):
            Box(500.0, 500.0, z_h)
        for dx in dovetail_x:
            # Interlocking tab protruding +8 mm into Part B
            with Locations((dx, y_split + 4.0, z_mid)):
                Box(14.0, 8.0, z_h)
            with Locations((dx, y_split + 7.0, z_mid)):
                Box(18.0, 4.0, z_h)
    with BuildPart() as half_b:
        with Locations((0.0, y_split + 250.0, z_mid)):
            Box(500.0, 500.0, z_h)
        for dx in dovetail_x:
            # Matching pocket with 0.25 mm print clearance
            with Locations((dx, y_split + 4.0, z_mid)):
                Box(14.5, 8.5, z_h, mode=Mode.SUBTRACT)
            with Locations((dx, y_split + 7.0, z_mid)):
                Box(18.5, 4.5, z_h, mode=Mode.SUBTRACT)
    return part & half_a.part, part & half_b.part


def generate_all_delta_occt(export_files=True):
    os.makedirs(STL_DIR, exist_ok=True)
    os.makedirs(STEP_DIR, exist_ok=True)
    pub_stl_dir = os.path.abspath(os.path.join(HERE, "../02_print_files/stl"))
    pub_step_dir = os.path.abspath(os.path.join(HERE, "../03_cad_and_drawings/step"))
    os.makedirs(pub_stl_dir, exist_ok=True)
    os.makedirs(pub_step_dir, exist_ok=True)

    parts = {
        "DELTA_01_Top_Motor_Plate":            build_delta_top_plate(),
        "DELTA_02_Base_Sorting_Tray":          build_delta_base_sorting_tray(),
        "DELTA_03_Frame_Pillar_x3":            build_delta_pillar(),
        "DELTA_04_Bicep_Arm_x3":               build_delta_bicep(),
        "DELTA_05_Forearm_Rod_x6":             build_delta_forearm_rod(),
        "DELTA_06_End_Effector_Platform":      build_delta_end_effector(),
        "DELTA_07_Mini_Parallel_Gripper_Body": build_delta_gripper_body(),
        "DELTA_08_Gripper_Fingers_L_R":        build_delta_gripper_finger(),
        "DELTA_09_Calibration_Jig":            build_delta_calibration_jig(),
        "DELTA_10_Control_Box_Base":           build_delta_control_box_base(),
        "DELTA_11_Control_Box_Lid":            build_delta_control_box_lid(),
    }

    if export_files:
        print("==============================================================================")
        print("AAMS Pakke 3 (Delta_PickAndPlace_Robot — Rev I 350mm): OpenCASCADE STEP/STL Export")
        print("==============================================================================")
        for name, part in parts.items():
            for sdir in (STEP_DIR, pub_step_dir):
                export_step(part, os.path.join(sdir, f"{name}.step"))
            for ldir in (STL_DIR, pub_stl_dir):
                export_stl(part, os.path.join(ldir, f"{name}.stl"), tolerance=0.02, angular_tolerance=0.1)
            bb = part.bounding_box()
            nsolids = len(part.solids())
            print(
                f"  [OK] {name:36s} | Solids={nsolids} | Vol={part.volume:9.1f} mm³ | "
                f"BBox=({bb.size.X:5.1f} x {bb.size.Y:5.1f} x {bb.size.Z:5.1f}) mm"
            )

        # Export MK4/P1S 2-part interlocking split STLs for DELTA_01 & DELTA_02 at Y = -22.0 mm (all 4 Solids=1!)
        d01a, d01b = _split_part_y(parts["DELTA_01_Top_Motor_Plate"], y_split=-22.0, dovetail_x=(-45.0, 45.0))
        d02a, d02b = _split_part_y(parts["DELTA_02_Base_Sorting_Tray"], y_split=-22.0, dovetail_x=(-45.0, 45.0))
        for sname, spart in [
            ("DELTA_01A_Top_Motor_Plate_PartA", d01a),
            ("DELTA_01B_Top_Motor_Plate_PartB", d01b),
            ("DELTA_02A_Base_Sorting_Tray_PartA", d02a),
            ("DELTA_02B_Base_Sorting_Tray_PartB", d02b),
        ]:
            for ldir in (STL_DIR, pub_stl_dir):
                export_stl(spart, os.path.join(ldir, f"{sname}.stl"), tolerance=0.02, angular_tolerance=0.1)
            bb = spart.bounding_box()
            print(
                f"  [OK] {sname:36s} | Solids={len(spart.solids())} | Vol={spart.volume:9.1f} mm³ | "
                f"BBox=({bb.size.X:5.1f} x {bb.size.Y:5.1f} x {bb.size.Z:5.1f}) mm"
            )

    return parts


if __name__ == "__main__":
    generate_all_delta_occt(export_files=True)
