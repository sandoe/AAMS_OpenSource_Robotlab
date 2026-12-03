#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: 300.0 / 450.0 / 600.0 mm Modulært Kæde-Transportbånd (Rev K)
OpenCASCADE 8.0 (build123d) B-Rep STEP + STL Generator
==============================================================================
Eksakte Mekaniske & Kinematiske Specifikationer (Rev K — 100% Studenter-Kit):
  - Samlet rammelængde / båndlængde: L_BELT = 300.0 mm (S), 450.0 mm (M), 600.0 mm (L) (351.5 mm m. kæde/sliske)
  - Aksel-centerafstand: CENTER_DIST = 240.0 mm (S), 390.0 mm (M), 540.0 mm (L), justerbar i [-0.5, +1.5] mm
  - Kædeled-pitch: PITCH_MM = 15.0 mm, Antal kædeled: N_LINKS = 44 (S), 64 (M), 84 (L) (+ 2 reserve = 46 stk.)
  - Akselhøjde over bord: DECK_Z = 82.0 mm | 2020 V-Slot center Z = 56.0 mm (Z in [46.0, 66.0] mm)
    -> Returkæde: stram Z=48.82 mm, 4.7 mm drifts-pilhøjde Z=44.13 mm, -0.5 mm samleslæk Z=39.34 mm
  - Rene 4x 608ZZ Lejer + 2x DIN 705 A8 (Ø8x16x8 mm) Akselringe + 2x Ø8x11x1.5 mm Skiver + 3x Ø12 mm Spændeskiver (INGEN KFL08-kollision!):
    -> Positiv aksial sikring af alle 4x 608ZZ yderringe via blind skulder (indad) + CONV_03 / 3x M3x6 + Ø12 mm skive (udad)
    -> Drivaksel (Ø8x95 mm): Y in [-46.5, +48.5] mm (DIN 705 A8 @ Y=+38.0) | Medløberaksel (Ø8x95 mm): Y in [-42.0, +53.0] mm (DIN 705 A8 @ Y=-38.0)
  - Øvre kæde-glideskinne ved Z_local = +25.15 mm (world Z = 107.15 mm, >= 0.34 mm fri under alle kædeknoer over 0..30°)
    med 15° affasede indløbsramper!
  - Modulære Z-halvlasker (CONV_01A/M/B & 02A/M/B): Ægte sekskantede M4-møtriklommer (7.35 mm nøglebredde) ved Z=+11.5 & -2.0
  - CONV_03_Motor_Mount: 6.5 mm NEMA 17 flange (3.5 mm M3x10 greb m. +1.0 mm bundmargin) + Ø18.4 mm 608ZZ støttekant + JST ned (-Z)
  - CONV_04/05 12T kædehjul: Integrerede Ø11.2 mm nav-spacere til ±25.20 mm (automatisk Y-centrering!) + DIN 916 pinolskruer
    (CONV_04: 2x 90°-forskudte M3x8 pinol; CONV_05: 2x M3x8 pinoler i massivt nav uden overlappende hul)
  - CONV_08_Encoder_Wheel_20Slot (ved world Y=+52.5 mm): 10.0 mm bred krave (Ø19.4 mm -> 2.12 mm sidevægge om Y-orienteret M3-møtriklomme!)
  - CONV_12_Workpiece_Puck_35mm: Uændret Ø35.0 x 18.0 mm profil (Pakke 1/3 kompatibel!), lukket M601 pause-lomme (Z in [15.2, 17.2])
    til kulstofstål DIN 9021 M6 skive under 0.80 mm uigennemsigtig mat farvet top + Ø3.0 mm inspektionshul i bund
  - CONV_07_Sensor_Gantry: Coplanær -X printflade (X=-22.0), TCS34725 v. X=-10.0 (2x M2.5x6) & M12 v. X=+15.0 (25 mm C-C),
    sænket lyskollimator (7.0 mm over puck) + integrerede 37.5 mm sideførings-skørter med 1.5° indløbstragt!
  - CONV_09 & CONV_13: 147.4 x 70.0 x 34.0 mm styreboks UNDER V-Slot (Z in [0.0, 34.0], 5.34 mm til låg / 3.64 mm over 3.0 mm ISO 4762 M3x8 hoveder v. -0.5 mm kædeslæk!)
    mellem CONV_11 ben ved X=35/205 (152 mm fri), 4x indadvendte M3-møtriklommer til låget, rigtig plads til 30-pin ESP32 m. nedadvendte
    DuPont, W5500 RJ45, LM2596S HW-411, 42x42 mm TMC2209 42-Sokkel m. 10 mm køleprofil, samt sideværts kabelporte + DC 5.5x2.1mm hul!
==============================================================================
"""
import math
import os
import shutil
from build123d import (
    BuildPart,
    BuildSketch,
    Box,
    Cylinder,
    Polygon,
    RegularPolygon,
    Circle,
    SlotOverall,
    RectangleRounded,
    Locations,
    Plane,
    Pos,
    Rot,
    Mode,
    extrude,
    export_step,
    export_stl,
)

HERE = os.path.dirname(os.path.abspath(__file__))
CONV_STL_DIR = os.path.join(HERE, "stl")
CONV_STEP_DIR = os.path.join(HERE, "step")
os.makedirs(CONV_STL_DIR, exist_ok=True)
os.makedirs(CONV_STEP_DIR, exist_ok=True)

PITCH_MM = 15.0
Z_TEETH = 12
CENTER_DIST = 16.0 * PITCH_MM  # 240.0 mm (S), 390.0 mm (M), 540.0 mm (L)
N_LINKS = 44                   # 2 * 16 + 12 = 44 links (660.0 mm loop)
DECK_Z = 82.0                  # Shaft centerline height above table (mm)
VSLOT_Z = 56.0                 # 2020 V-Slot centerline height (Z in [46.0, 66.0] mm)
GANTRY_X = 120.0               # Midpoint sensor portal & modular split plane
RAIL_Y = 29.0                  # Side rail centerline Y (|Y| in [25.5, 32.5] mm)
VSLOT_Y = 36.0                 # 2020 V-Slot centerline Y (|Y| in [26.0, 46.0] mm)

# M4 hex nut pocket (ISO 4032 M4: 7.00 mm AF -> 7.35 mm CAD AF => circumradius = 7.35 / sqrt(3))
M4_HEX_AF = 7.35
M4_HEX_R = M4_HEX_AF / math.sqrt(3.0)  # 4.2435 mm -> corners 8.487 mm > 8.083 mm


def _rounded_box(
    cx: float,
    cy: float,
    cz: float,
    dx: float,
    dy: float,
    dz: float,
    r: float = 3.0,
    axis: str = "Z",
    mode: Mode = Mode.ADD,
):
    """Box with tangent rounded corners around axis ('X', 'Y', or 'Z'), preserving exact BBox."""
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


def _hex_pocket_along_y(cx: float, y_center: float, cz: float, af_mm: float, depth_y: float):
    """Cuts an M4 hex-nut pocket along +Y centered at (cx, y_center, cz) with flats horizontal."""
    r_circ = af_mm / math.sqrt(3.0)
    pln = Plane(origin=(cx, y_center - 0.5 * depth_y, cz), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    with BuildSketch(pln) as sk:
        RegularPolygon(radius=r_circ, side_count=6)
    return extrude(sk.sketch, amount=depth_y, mode=Mode.SUBTRACT)


WEB_STL_MODELS_NAMES = {
    "CONV_01_Frame_Side_L",
    "CONV_01A_Frame_Side_L_Front",
    "CONV_01M_Frame_Side_L_Mid_150mm",
    "CONV_01B_Frame_Side_L_Rear",
    "CONV_02_Frame_Side_R",
    "CONV_02A_Frame_Side_R_Front",
    "CONV_02M_Frame_Side_R_Mid_150mm",
    "CONV_02B_Frame_Side_R_Rear",
    "CONV_03_Motor_Mount",
    "CONV_04_Drive_Sprocket_12T",
    "CONV_05_Idler_Sprocket_12T",
    "CONV_06_Chain_Link",
    "CONV_07_Sensor_Gantry",
    "CONV_08_Encoder_Wheel_20Slot",
    "CONV_09_Electronics_Box_ESP32",
    "CONV_10_Sorting_Chute_End",
    "CONV_11_Support_Leg_x2",
    "CONV_12_Workpiece_Puck_35mm",
    "CONV_13_Electronics_Box_Lid",
    "CONV_14_Tensioner_Slider_x2",
    "CONV_15_Cross_Brace_x2",
}


def save_cad(part_solid, base_name: str) -> None:
    pub_stl_dir = os.path.abspath(os.path.join(HERE, "../02_print_files/stl"))
    pub_step_dir = os.path.abspath(os.path.join(HERE, "../03_cad_and_drawings/step"))
    web_stl_dir = os.path.abspath(os.path.join(HERE, "../../../web/public/models/conveyor"))
    os.makedirs(pub_stl_dir, exist_ok=True)
    os.makedirs(pub_step_dir, exist_ok=True)
    os.makedirs(web_stl_dir, exist_ok=True)
    pub_stl_path = os.path.join(pub_stl_dir, f"{base_name}.stl")
    export_stl(part_solid, pub_stl_path, tolerance=0.02, angular_tolerance=0.05)
    shutil.copy2(pub_stl_path, os.path.join(CONV_STL_DIR, f"{base_name}.stl"))
    if base_name in WEB_STL_MODELS_NAMES:
        shutil.copy2(pub_stl_path, os.path.join(web_stl_dir, f"{base_name}.stl"))
    pub_step_path = os.path.join(pub_step_dir, f"{base_name}.step")
    export_step(part_solid, pub_step_path)
    shutil.copy2(pub_step_path, os.path.join(CONV_STEP_DIR, f"{base_name}.step"))
    bb = part_solid.bounding_box()
    sx, sy, sz = bb.size.X, bb.size.Y, bb.size.Z
    print(f"  [OCCT 8.0 Rev L1] {base_name:<34} | Solids={len(part_solid.solids())} | BBox: {sx:6.1f} x {sy:5.1f} x {sz:5.1f} mm")


def build_conveyor_tensioner_slider():
    """
    CONV_14_Tensioner_Slider_x2 (Rev L):
      - Symmetrical sliding 608ZZ bearing block (34.3 x 7.0 x 29.0 mm) seated inside CONV_01/02/01B/02B guideway.
      - Identical part on Right Rail (Rot(0,0,0)) and Left Rail (Rot(180,0,0) around X).
      - Reinforced 29.0 mm height & extended front nose (3.425 mm solid walls >= 3.4 mm on top, bottom, and front
        around Ø22.15 mm 608ZZ bore; 3.85 mm rear wall to nut pocket!).
      - Open Y-through coaxial ISO 4032 M3 hex-nut pocket at x=+16.35 (width 2.75 x height 5.75 mm AF, flats horizontal)
        pulled in +X by rear M3x16 SHCS over ΔC in [-1.0, +2.5] mm.
    """
    with BuildPart() as p:
        with Locations((2.65, 0.0, 0.0)):
            Box(34.3, 7.0, 29.0)
        # Stepped 608ZZ pocket (Ø22.15 mm = r 11.075 mm across entire 7.0 mm width)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.075, height=10.0, mode=Mode.SUBTRACT)
        # Horizontal Ø3.4 mm M3 pull-screw bore through +X nose (from x = +11.1 to +20.0)
        with Locations(Pos(15.6, 0.0, 0.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.7, height=9.5, mode=Mode.SUBTRACT)
        # Coaxial captive M3 hex-nut pocket at x in [+14.975, +17.725] (width 2.75 > 2.40 mm, z in [-2.875, +2.875])
        with Locations((16.35, 0.0, 0.0)):
            Box(2.75, 9.0, 5.75, mode=Mode.SUBTRACT)
        # AAMS Signatur-DNA: Vernier index grooves (clear of center screw axis)
        for kx in (9.5, 11.5, 13.5):
            for ys in (-3.35, 3.35):
                with Locations((kx, ys, 10.5)):
                    Box(0.8, 0.8, 4.0, mode=Mode.SUBTRACT)
    return p.part


def build_conveyor_side_rail(y_sign: float, half_mode: str = "FULL", extra_modules: int = 0):
    """
    CONV_01_Frame_Side_L (y_sign=-1) & CONV_02_Frame_Side_R (y_sign=+1) — Rev K:
      - Placed at world (0.0, y_sign * 29.0, DECK_Z = 82.0 mm).
      - NO KFL08 ears/slots! Pure 608ZZ bearing architecture.
      - Drive L (y_sign < 0): X=+-25.0 mm M4 ears for CONV_03 + inner 3.4 mm captive M4 hex pockets.
      - Drive R (y_sign > 0): upper outer 608ZZ retention boss at (0.0, +15.2) for M3x6 + Ø12 mm washer (retains outer race in +Y!).
      - Idler (both sides): 27.2 mm tall guideway (z in [-13.6, +13.6]) for 26.8 mm CONV_14 across ΔC in [-0.5, +1.5] mm,
        plus upper retention boss at (c_dist + 0.5, +16.2) for M3x6 + Ø12 mm washer capturing BOTH CONV_14 & 608ZZ!
      - Upper chain glide rail top at Z_local = +25.15 mm (world Z = 107.15 mm, >= 0.34 mm below all link knuckles across 0..30°)
        with 15° chamfered entry/exit lead-in ramps!
      - True hexagonal M4 captive nut pockets (7.35 mm AF) on BOTH modular Z-lap joint bolts (z = +11.5 and z = -2.0).
      - FC-03 bracket on Right Rail (y_sign > 0) shifted +5.5 mm outward for world Y = +52.5 mm encoder centerline!
    """
    k_mod = 1 if half_mode == "MID_150" else int(extra_modules)
    c_dist = CENTER_DIST + 150.0 * k_mod

    with BuildPart() as p:
        # 1. Main stadium body in XZ plane (x in [-30.0, c_dist + 30.0], z in [-16.0, +16.0], local y in [-3.5, +3.5])
        with BuildSketch(Plane.XZ.offset(-3.5)):
            with Locations((0.5 * c_dist, 0.0)):
                SlotOverall(c_dist + 60.0, 32.0)
            # Rev L reinforced idler-end boss (35.6 mm tall) around 29.4 mm CONV_14 tensioner slot (>=3.1 mm top/bottom walls!)
            with Locations((c_dist + 2.0, 0.0)):
                SlotOverall(54.0, 35.6)
            if y_sign < 0:
                # Left Rail only: Drive M4 ears at X = +-25.0 mm for CONV_03_Motor_Mount
                for ex in (-25.0, 25.0):
                    with Locations((ex, 0.0)):
                        Circle(5.0)
            else:
                # Drive R bearing retention boss at (0.0, +15.2)
                with Locations((0.0, 15.2)):
                    Circle(4.8)
            # Idler bearing + CONV_14 retention boss on BOTH rails at (c_dist + 0.5, +18.0)
            with Locations((c_dist + 0.5, 18.0)):
                Circle(4.8)
            # Modular Lap-Joint M4 mounting bosses at x = 120.0 + 150.0 * j, z = +11.5 & z = -2.0 (inner collar support at z=-2)
            for j in range(k_mod + 1):
                with Locations((GANTRY_X + 150.0 * j, 11.5)):
                    Circle(6.8)
            # Discharge Chute M4 mounting tab at x = c_dist + 23.5, z = +15.0
            with Locations((c_dist + 23.5, 15.0)):
                Circle(6.2)
        extrude(amount=7.0)

        # Flat rear spotface boss at x = c_dist + 30.0, z = 0.0 for the M3x16 tensioner pull-screw head
        with Locations(Pos(c_dist + 26.0, 0.0, 0.0) * Rot(0, 90, 0)):
            Cylinder(radius=4.8, height=8.0)

        # 2. Integrated Inner Upper Chain Glide Support Shelf (x in [32, c_dist - 32], Z_local in [8.0, +25.15])
        #    Chamfered 15-deg entry/exit ramps at x in [32..42] and [c_dist-42..c_dist-32] prevent chain slat snagging!
        glide_w = c_dist - 64.0
        with Locations((0.5 * c_dist, -y_sign * 3.25, 16.575)):
            Box(glide_w - 16.0, 6.5, 17.15)
        ramp_pln = Plane(origin=(0.0, -y_sign * 3.25 - 3.25, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
        for ramp_x, dir_x in ((32.0, 1.0), (c_dist - 32.0, -1.0)):
            with BuildSketch(ramp_pln) as sk_ramp:
                Polygon(
                    [
                        (ramp_x, 8.0),
                        (ramp_x + dir_x * 9.0, 8.0),
                        (ramp_x + dir_x * 9.0, 25.15),
                        (ramp_x, 22.40),
                    ],
                    align=None,
                )
            extrude(sk_ramp.sketch, amount=6.5)

        # 2B. Lap-Joint HEXAGONAL M4 nut pockets (both z = +11.5 inside glide shelf AND z = -2.0 on inner face!)
        for j in range(k_mod + 1):
            mx_lap = GANTRY_X + 150.0 * j
            # Top bolt (z=+11.5): pocket spans y from -y_sign*3.20 out past -y_sign*6.5 (full 3.3 mm shelf capture)
            _hex_pocket_along_y(mx_lap, -y_sign * 5.2, 11.5, M4_HEX_AF, 4.0)
            # Bottom bolt (z=-2.0): sink 2.35 mm hex pocket into inner face y = -y_sign*3.5 (floor at |y|=1.15 -> world |Y|=27.85; 3.20 mm nut stays |Y| >= 24.65 mm > 24.0 chain!)
            _hex_pocket_along_y(mx_lap, -y_sign * 2.35, -2.0, M4_HEX_AF, 2.40)

        # 3. Outer Bottom 2020 V-Slot Mounting Shelf (4.8 mm thick under M4x10 spotface -> 5.2 mm T-nut protrusion into V-Slot!)
        with Locations((0.5 * c_dist, y_sign * 5.6, -13.25)):
            Box(c_dist - 52.0, 11.2, 5.5)
        with Locations((0.5 * c_dist, y_sign * 7.0, -16.6)):
            Box(c_dist - 52.0, 5.2, 1.6)

        # 4A. Fixed Drive-End Stepped 608ZZ Bearing Pocket at x = 0.0 (Ø22.15 mm = r 11.075 mm, 7.10 mm deep from outer face)
        with Locations(Pos(0.0, -y_sign * 3.5, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=13.0, height=2.0)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=8.8, height=20.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, y_sign * 0.05, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.075, height=7.10, mode=Mode.SUBTRACT)
        # Drive R outer bearing retention pilot hole (M3x6 + Ø12 mm washer at x=0, z=+15.2 -> 5.8 mm blind bore, 1.2 mm inner skin)
        if y_sign > 0:
            with Locations(Pos(0.0, y_sign * 0.9, 15.2) * Rot(90, 0, 0)):
                Cylinder(radius=1.38, height=6.4, mode=Mode.SUBTRACT)

        # 4B. Idler-End Spring-Loaded Tensioner Guideway at x = c_dist (Rev L: fits 29.0 mm reinforced CONV_14!):
        #     0.95 mm inner retaining wall at |Y| in [24.5, 25.45] mm
        with Locations((c_dist + 2.25, -y_sign * 4.025, 0.0)):
            Box(40.5, 0.95, 31.6)
        #     Shaft + inner race clearance slot through inner retaining wall (r = 8.8 mm, travel [-1.0, +5.5] -> center c_dist + 2.25)
        with BuildSketch(Plane.XZ.offset(-10.0)):
            with Locations((c_dist + 2.25, 0.0)):
                SlotOverall(2.0 * 8.8 + 6.5, 2.0 * 8.8)
        extrude(amount=20.0, mode=Mode.SUBTRACT)
        #     Outer sliding pocket for 29.0 mm CONV_14: 29.4 mm tall (z in [-14.7, +14.7]), x in [c_dist - 18.0, c_dist + 22.5] (40.5 mm)
        y_pock_center = y_sign * 1.45
        with Locations((c_dist + 2.25, y_pock_center, 0.0)):
            Box(40.5, 10.0, 29.4, mode=Mode.SUBTRACT)
        #     Rear Ø3.4 mm M3x25 spring-tensioner pull-screw clearance bore through the 7.5 mm solid rear end-wall
        with Locations(Pos(c_dist + 26.2, 0.0, 0.0) * Rot(0, 90, 0)):
            Cylinder(radius=1.7, height=12.0, mode=Mode.SUBTRACT)
        #     Idler outer retention pilot hole (M3x6 + Ø12 mm washer at x=c_dist+0.5, z=+18.0 -> 5.8 mm blind bore, 1.2 mm skin)
        with Locations(Pos(c_dist + 0.5, y_sign * 0.9, 18.0) * Rot(90, 0, 0)):
            Cylinder(radius=1.38, height=6.4, mode=Mode.SUBTRACT)

        # 5. Hex-Truss through-windows along the span
        hex_xs = [38.0, 65.0, 92.0]
        for j in range(k_mod):
            for dx in (30.0, 60.0, 90.0, 120.0):
                hex_xs.append(120.0 + 150.0 * j + dx)
        for dx in (28.0, 56.0, 84.0):
            hex_xs.append(120.0 + 150.0 * k_mod + dx)

        with BuildSketch(Plane.XZ.offset(-10.0)):
            for hx in hex_xs:
                with Locations((hx, 0.0)):
                    RegularPolygon(radius=7.0, side_count=6)
        extrude(amount=20.0, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XZ.offset(y_sign * 2.3)):
            for hx in hex_xs:
                with Locations((hx, 0.0)):
                    RegularPolygon(radius=8.8, side_count=6)
        extrude(amount=y_sign * 2.0, mode=Mode.SUBTRACT)

        # 5B. Reinforced FC-03 Optical Fork Sensor Bracket on Right Rail (y_sign > 0)
        #     Centered for CONV_08 at world Y = +52.5 mm -> fork at X = c_dist - 13.2 mm (beam R in [12.7, 14.7] across [-0.5, +1.5])
        #     Bracket spans local y in [+0.5, +33.5] (3.0 mm overlap into rail web!) with underside rib!
        if y_sign > 0:
            x_br = c_dist - 30.8
            with Locations((x_br, 17.0, -7.4)):
                Box(15.0, 33.0, 4.0)
            # Twin side stiffening ribs clear of all 3 M3 slots & M3 nuts (x_br +- 5.75 mm)
            for gx_s in (-5.75, 5.75):
                with Locations((x_br + gx_s, 13.5, -10.4)):
                    Box(2.5, 20.0, 2.5)
            # 3 parallel X-slotted M3 holes at world Y = 45.0, 50.0, 55.0 (local y = 16.0, 21.0, 26.0)
            for sy_m3 in (16.0, 21.0, 26.0):
                with BuildSketch(Plane.XY.offset(-14.0)):
                    with Locations((x_br, sy_m3)):
                        SlotOverall(3.2 + 3.0, 3.2)
                extrude(amount=12.0, mode=Mode.SUBTRACT)

        # 6A. Drive-end (CONV_03 L) & Chute M4 holes with INNER 3.4 mm deep HEXAGONAL captive M4 nut pockets!
        captive_m4_holes = [(c_dist + 23.5, 15.0)]
        if y_sign < 0:
            captive_m4_holes.extend([(-25.0, 0.0), (25.0, 0.0)])
        y_nut_recess = -y_sign * 3.5
        for mx, mz in captive_m4_holes:
            with Locations(Pos(mx, 0.0, mz) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=20.0, mode=Mode.SUBTRACT)
            _hex_pocket_along_y(mx, y_nut_recess, mz, M4_HEX_AF, 6.8)

        # 6B. Modular Lap-Joint M4 holes (2x M4x12 per joint at z = +11.5 and z = -2.0)
        for j in range(k_mod + 1):
            for mz in (11.5, -2.0):
                mx = GANTRY_X + 150.0 * j
                with Locations(Pos(mx, 0.0, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=2.1, height=24.0, mode=Mode.SUBTRACT)
                with Locations(Pos(mx, y_sign * 3.2, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.9, height=1.6, mode=Mode.SUBTRACT)

        # 7. External Vertical M4x10 holes (Ø4.2 mm) + Ø8.0 mm top spotfaces at local y = y_sign * 7.0 mm (world |Y| = 36.0 mm)
        vslot_xs = [64.0, 96.0]
        for j in range(k_mod):
            vslot_xs.extend([144.0 + 150.0 * j, 246.0 + 150.0 * j])
        vslot_xs.extend([144.0 + 150.0 * k_mod, 176.0 + 150.0 * k_mod])
        for vx in vslot_xs:
            with Locations((vx, y_sign * 7.0, -14.0)):
                Cylinder(radius=2.1, height=14.0, mode=Mode.SUBTRACT)
            with Locations((vx, y_sign * 7.0, -7.2)):
                Cylinder(radius=4.0, height=8.0, mode=Mode.SUBTRACT)
            with Locations((vx, y_sign * 7.0, -17.2)):
                Box(8.0, 6.2, 2.4, mode=Mode.SUBTRACT)

        # 8. Recessed 4.5 x 2.4 mm zip-tie cable-routing slots along outer shelf edge
        zip_xs = [50.0, 108.0]
        for j in range(k_mod):
            zip_xs.extend([132.0 + 150.0 * j, 210.0 + 150.0 * j, 258.0 + 150.0 * j])
        zip_xs.extend([132.0 + 150.0 * k_mod, 190.0 + 150.0 * k_mod])
        for zx in zip_xs:
            with Locations((zx, y_sign * 10.2, -13.25)):
                Box(4.5, 2.8, 2.4, mode=Mode.SUBTRACT)

        # 8B. Cooling/styling grooves on outer rail web
        louver_xs = [42.0, 65.0, 88.0]
        for j in range(k_mod):
            louver_xs.extend([154.0 + 150.0 * j, 184.0 + 150.0 * j, 214.0 + 150.0 * j, 242.0 + 150.0 * j])
        last_x0 = 120.0 + 150.0 * k_mod
        louver_xs.extend([last_x0 + 30.0, last_x0 + 58.0, last_x0 + 86.0])
        for lx in louver_xs:
            with Locations((lx, y_sign * 3.15, 12.5)):
                Box(12.0, 1.0, 2.2, mode=Mode.SUBTRACT)

        # 9. Modular split with precision step-lap joints and 0.20 mm FDM clearance
        if half_mode == "FRONT":
            with Locations((205.0 - 0.1, 0.0, 0.0)):
                Box(158.0, 100.0, 90.0, mode=Mode.SUBTRACT)
            with Locations((120.0 - 0.05, y_sign * 9.9, 0.0)):
                Box(12.2, 20.0, 90.0, mode=Mode.SUBTRACT)
        elif half_mode == "REAR":
            with Locations((35.0 + 0.1, 0.0, 0.0)):
                Box(158.0, 100.0, 90.0, mode=Mode.SUBTRACT)
            with Locations((120.0 + 0.05, -y_sign * 9.9, 0.0)):
                Box(12.2, 20.0, 90.0, mode=Mode.SUBTRACT)
        elif half_mode == "MID_150":
            with Locations((14.0 + 0.1, 0.0, 0.0)):
                Box(200.0, 100.0, 90.0, mode=Mode.SUBTRACT)
            with Locations((376.0 - 0.1, 0.0, 0.0)):
                Box(200.0, 100.0, 90.0, mode=Mode.SUBTRACT)
            with Locations((120.0 + 0.05, -y_sign * 9.9, 0.0)):
                Box(12.2, 20.0, 90.0, mode=Mode.SUBTRACT)
            with Locations((270.0 - 0.05, y_sign * 9.9, 0.0)):
                Box(12.2, 20.0, 90.0, mode=Mode.SUBTRACT)

        if half_mode in ("FULL", "REAR"):
            # Tension scale graduations (-0.5, 0, +1.5 mm reference ticks)
            for k in range(3):
                for ys in (-4.25, 4.25):
                    with Locations((c_dist + 15.0 + k * 1.0, ys, 15.5)):
                        Box(0.45, 0.6, 2.8, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_motor_mount():
    """
    CONV_03_Motor_Mount (Rev K):
      - Mounted at world (0.0, -53.0, DECK_Z = 82.0 mm); Y in [-73.5, -32.5] mm.
      - Thickened 6.5 mm NEMA 17 flange -> M3x10 gives safe 3.5 mm thread engagement (+1.0 mm bottom-out margin inside 4.5 mm taps!).
      - Inboard annular 608ZZ outer-race retaining step (R in [9.2, 13.0] mm at local Y=+20.5 = world Y=-32.5)
        positively captures Drive L 608ZZ outer race against walking out in -Y!
      - NEMA 17 JST connector points DOWN (-Z) into 60.85 mm free space below motor!
    """
    with BuildPart() as p:
        # 1. Motor faceplate at local y in [-20.5, -14.0] mm (6.5 mm thick motor flange!)
        _rounded_box(0.0, -17.25, 0.0, 46.0, 6.5, 46.0, r=3.5, axis="Y")

        # 2. Central top & bottom bridge beams
        for sz in (-19.0, 19.0):
            with Locations((0.0, 0.0, sz)):
                Box(23.0, 35.0, 8.0)

        # 2B. Side vertical stiffening ribs at x = +-19.6 mm
        for sx in (-19.6, 19.6):
            with Locations((sx, 0.0, 0.0)):
                Box(3.2, 35.0, 21.0)

        # 3. Rail-side mounting flange (local y in [+14.5, +20.5]) + X=+-25.0 mm M4 ears (5.0 mm thick)
        _rounded_box(0.0, 17.5, 0.0, 42.4, 6.0, 46.0, r=3.5, axis="Y")
        with Locations((0.0, 18.0, 0.0)):
            Box(50.0, 5.0, 10.0)
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, 18.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=5.0, height=5.0)

        # 4. Bottom anti-rotation support lip under CONV_01
        with Locations((0.0, 23.5, -18.5)):
            Box(36.0, 6.0, 5.0)

        # 5. Central Ø23.0 mm NEMA 17 pilot bore + Ø24.4 mm coupler cage (stops at local y = +19.0 -> leaves 1.5 mm retaining ring
        #    at local y = [+19.0, +20.5] with Ø18.4 mm inner bore to capture Drive L 608ZZ outer race R=9.2..11.0 mm!)
        with Locations(Pos(0.0, -17.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.5, height=10.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 2.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=12.2, height=34.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 18.5, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.2, height=10.0, mode=Mode.SUBTRACT)

        # 6. 4x M3x10 holes at (+-15.5, +-15.5) with 6.5 mm flange thickness -> counterbore cuts down to y = -14.0!
        for mx in (-15.5, 15.5):
            for mz in (-15.5, 15.5):
                with Locations(Pos(mx, -17.25, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.7, height=12.0, mode=Mode.SUBTRACT)
                with Locations(Pos(mx, 9.5, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.6, height=47.0, mode=Mode.SUBTRACT)  # y in [-14.0, +33.0] -> exact 6.5 mm motor flange!

        # 7. 2x Ø4.2 mm M4x12 holes at (+-25.0, 0.0) + Ø7.6 mm straight key channels
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, 18.0, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=10.0, mode=Mode.SUBTRACT)
            with Locations(Pos(ex, -4.75, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=3.8, height=40.5, mode=Mode.SUBTRACT)

        # 8. Cooling grooves + bottom cable zip-tie eye (-Z JST cable exit!)
        for ky in (-8.0, 0.0, 8.0):
            _rounded_box(0.0, ky, 22.6, 15.0, 3.0, 1.0, r=0.8, axis="Z", mode=Mode.SUBTRACT)
        for sx in (-1.0, 1.0):
            for kz in (-4.5, 4.5):
                _rounded_box(sx * 20.95, 0.0, kz, 0.9, 20.0, 2.4, r=0.8, axis="X", mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -19.0)):
            Box(4.5, 2.4, 10.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_sprocket_step(is_drive: bool):
    """
    CONV_04_Drive_Sprocket_12T & CONV_05_Idler_Sprocket_12T (Rev L1):
      - Integral Ø11.2 mm self-centering axial spacer noses extending BOTH sides from |Y|=18.0 to |Y|=25.20 mm!
        * Clears 608ZZ shields (contact ONLY inner race OD=11.2 mm with 0.30 mm total nominal axial gap!)
        * Eliminates manual sprocket centering!
      - CONV_04 & CONV_05: Dual 90°-offset radial DIN 916 M3x8 cup-point grub screws + coaxial captive ISO 4032 M3 hex nut traps
        + Ø4.0 mm radial tool/insertion access holes through the rim in the tooth gap (1.5 mm hex key).
    """
    with BuildPart() as p:
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=25.0, height=32.0)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=25.5, height=11.6, mode=Mode.SUBTRACT)
            Cylinder(radius=24.4, height=11.6)
        for sy in (-12.0, 12.0):
            with Locations(Pos(0.0, sy, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=21.0, height=9.0, mode=Mode.SUBTRACT)
        # Main hub (Ø24.0 mm x 36.0 mm: |Y| <= 18.0 mm) + integral Ø11.2 mm axial spacer noses to |Y| = 25.20 mm!
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=12.0, height=36.0)
            Cylinder(radius=5.6, height=50.4)
        for i in range(12):
            ang_deg = i * 30.0
            ang_rad = math.radians(ang_deg)
            rc = 27.2
            cx, cz = rc * math.cos(ang_rad), rc * math.sin(ang_rad)
            for ty in (-9.4, 9.4):
                with Locations(Pos(cx, ty, cz) * Rot(0, -ang_deg, 0)):
                    Box(5.6, 7.2, 4.4)
        for k in range(6):
            a = math.radians(k * 60.0 + 15.0)
            with Locations(Pos(16.2 * math.cos(a), 0.0, 16.2 * math.sin(a)) * Rot(90, 0, 0)):
                Cylinder(radius=3.5, height=40.0, mode=Mode.SUBTRACT)
        # Round Ø8.16 mm bore through entire 50.4 mm spacer+hub assembly
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.08, height=56.0, mode=Mode.SUBTRACT)

        # Rev L1: Dual 90°-offset radial M3x8 set-screws + captive ISO 4032 M3 hex nut traps (5.65 mm AF x 2.60 mm slot)
        # on BOTH drive (CONV_04) and idler (CONV_05) sprockets (metal threads instead of threading directly into PETG!)
        # Slot opens axially outward at y = +-18.0 mm and is strictly coaxial with screw axis y = +-13.5 mm.
        for y_pos, y_slot_c, ang_deg in ((-13.5, -14.25, -15.0), (13.5, 14.25, -105.0)):
            with Locations(Rot(0, ang_deg, 0)):
                # Radial Ø3.2 mm M3x8 set-screw bore from shaft bore (r=4.08) out through hub OD (r=12.0)
                with Locations((0.0, y_pos, 8.5)):
                    Cylinder(radius=1.60, height=10.5, mode=Mode.SUBTRACT)
                # Captive ISO 4032 M3 hex nut trap: 5.65 mm AF (X) x 8.0 mm axial slot (Y in +-10.25..+-18.25) x 2.60 mm (Z)
                with Locations((0.0, y_slot_c, 7.6)):
                    Box(5.65, 8.0, 2.60, mode=Mode.SUBTRACT)
                # Rev L1: Ø4.0 mm radial tool/insertion access hole through the rim (r 20 -> 32) in the tooth gap,
                # coaxial with the grub: M3x8 grub is inserted and tightened from outside with a 1.5 mm hex key.
                with Locations((0.0, y_pos, 26.0)):
                    Cylinder(radius=2.0, height=12.0, mode=Mode.SUBTRACT)
    return p.part


def build_conveyor_chain_link_step():
    """
    CONV_06_Chain_Link (Rev L — Pitch = 15.0 mm, Width = 48.0 mm):
      - Strengthened Ø6.06 mm hinge eyes (r=3.03 mm -> 1.85 mm >= 1.80 mm wall around Ø2.36 mm inner bore;
        2.055 mm wall around Ø1.95 mm outer press-fit bore!) while keeping exact p=15.0 mm pitch & tooth clearance.
      - Integral 0.80 mm blind end-stop lip on the +Y outer eye (xh=+7.5, y in [+22.5, +23.3]) so the Ø2.0 mm
        stainless pin can NEVER walk out during operation!
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.3)):
            Box(13.6, 48.0, 3.4)
        with Locations((0.0, 0.0, -1.2)):
            Box(12.4, 10.0, 2.8)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.2)):
                Box(12.8, 2.8, 2.8)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(7.2, 8.0, 8.0, mode=Mode.SUBTRACT)
        # Interleaving clearance cutouts (r=3.23 mm -> 0.20 mm radial clearance around r=3.03 mm eyes)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.23, height=6.6, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.23, height=6.2, mode=Mode.SUBTRACT)
        # Strengthened hinge eyes (r=3.03 mm = Ø6.06 mm -> wall = 1.85 mm >= 1.80 mm!)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.03, height=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=3.03, height=6.2)
        # Rev L1: Ø1.95 mm press-fit in outer eyes + Ø2.36 mm free-running in inner eyes (round bores bridge cleanly in FDM!)
        # + 0.80 mm integral blind end-stop lip on the +Y outer eye (y in [+22.5, +23.3]) for Ø2.0 x 45.0 mm stainless pin!
        for xh in (-7.5, 7.5):
            r_o = 0.975
            if xh > 0:
                # Stop at y = +22.5 mm (leaves 0.80 mm blind end-stop wall on +Y outer eye y in [+22.5, +23.3]!)
                with Locations(Pos(xh, -1.75, -1.2) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=48.5, mode=Mode.SUBTRACT)
            else:
                with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                    Cylinder(radius=r_o, height=52.0, mode=Mode.SUBTRACT)
            # Inner free-running Ø2.36 mm (r = 1.18 mm)
            with Locations(Pos(xh, 0.0, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=1.18, height=34.4, mode=Mode.SUBTRACT)
    return p.part


def build_conveyor_sensor_gantry():
    """
    CONV_07_Sensor_Gantry (Rev K):
      - Mounted at world (X=120.0, Y=0.0, Z = DECK_Z + 7.5 = 89.5 mm) onto 2020 V-Slot (Z in [46.0, 66.0]).
      - Entire -X backplane at X_local = -22.0 mm is 100% COPLANAR for zero-support flat printing on Prusa MK4!
      - TCS34725 RGB Sensor centered at (X_local = -10.0, Y = 0.0) with 2x M2.5x6 slotted pilot holes (Ø2.20 x 2.8 mm, 15.24 C-C)
        matching real Adafruit drill=2.5 holes, and lowered optical collimator skirt (~7.0 mm over puck top).
      - LJ12A3-4-Z/BX M12 Inductive Sensor centered at (X_local = +15.0, Y = 0.0) -> 25.0 mm C-C = 4.49 mm clear of NV17 nuts!
      - Integrated tapered lateral puck-centering cheeks (Y_inner = +-18.75 mm -> 37.5 mm channel, 1.5 deg entry flare,
        vertically engaging only the upper solid Ø35.0 mm puck rim above the Z=4.9..9.1 mm gripper waist!).
    """
    with BuildPart() as p:
        for sy in (-1.0, 1.0):
            yc = sy * 48.95
            # 1. Main upright column: x in [-22.0, +8.0] (30.0 mm), z in [-43.5, +61.0]
            with Locations((-7.0, yc, 8.75)):
                Box(30.0, 5.5, 104.5)

            # 2. V-Slot T-Nut Clamping Foot: x in [-22.0, +18.0] (40.0 mm), z in [-43.5, -22.5]
            with Locations((-2.0, yc, -33.0)):
                Box(40.0, 5.5, 21.0)

            # 3. Load-bearing shoulder
            with Locations((-2.0, sy * 46.25, -21.1)):
                Box(40.0, 10.9, 4.8)

            # 4. V-Slot alignment lug strictly between both M4 T-nut necks (X in [-7.5, +3.5] clears fx=-11.5/+7.5 by +1.0 mm)
            with Locations((-2.0, sy * 46.3, -33.5)):
                Box(11.0, 3.4, 5.2)

            # 5. Upper arch corner gusset (coplanar -X face at X = -22.0!)
            with BuildSketch(Plane.YZ.offset(-22.0)):
                Polygon([(sy * 49.0, 55.5), (sy * 31.0, 55.5), (sy * 49.0, 38.0)], align=None)
            extrude(amount=26.0)

            # 5B. Rev L1: Twin outer side gusset ribs (coplanar -X face at X = -22.0 for 0-support flat printing!)
            # Note: gusset_pln has z_dir=(0,1,0) => y_dir=(0,0,-1), so sketch v-coordinates are negated relative to +Z!
            gusset_pln = Plane(origin=(0.0, sy * 51.7 - (0.0 if sy > 0 else 3.0), 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
            with BuildSketch(gusset_pln) as sk_gus:
                Polygon([(-22.0, 22.5), (-6.0, 22.5), (-14.0, -57.0), (-22.0, -57.0)], align=None)
            extrude(sk_gus.sketch, amount=3.0)

            # 6. Lightening windows
            for hz in (-10.0, 4.0, 18.0, 32.0, 45.0):
                with Locations(Pos(-7.0, yc, hz) * Rot(90, 0, 0)):
                    Cylinder(radius=4.6, height=14.0, mode=Mode.SUBTRACT)

            # 7. 2x M4x10 V-Slot T-nut mounting holes per leg
            for fx in (-11.5, 7.5):
                with Locations(Pos(fx, yc, -33.5) * Rot(90, 0, 0)):
                    Cylinder(radius=2.1, height=18.0, mode=Mode.SUBTRACT)
                with Locations(Pos(fx, sy * 52.0, -33.5) * Rot(90, 0, 0)):
                    Cylinder(radius=4.0, height=2.0, mode=Mode.SUBTRACT)

            # 8. Integrated Tapered Lateral Puck-Centering Guide Cheek (coplanar -X face at X = -22.0!)
            #    Engages puck Z_puck in [10.0, 13.8] mm -> local gantry z in [+31.7, +35.5] (100% above chain top +1.7 mm & waist!).
            #    Wait: chain top is ~DECK_Z+29.0 (straight) -> gantry origin = DECK_Z + 7.5 -> z_chain_top = +21.5 mm!
            #    Check exact puck solid upper cylinder! Puck sits on chain top (~z_local=+22.7 mm), waist z_puck=[4.9,9.1], solid top rim=[9.1,14.0] -> z_local in [32.3, 36.2]!
            with BuildSketch(Plane.XY.offset(32.3)):
                Polygon(
                    [
                        (-22.0, sy * 23.2),
                        (-10.0, sy * 18.75),
                        (24.0, sy * 18.75),
                        (24.0, sy * 22.0),
                        (-10.0, sy * 22.0),
                        (-22.0, sy * 26.5),
                    ],
                    align=None,
                )
            extrude(amount=3.9)
            # Bracket connecting guide cheek firmly up to the gantry upright leg (|y| in [22.0, 48.0] at X in [-22.0, -10.0], z in [32.3, 36.2])
            with Locations((-16.0, sy * 34.5, 34.25)):
                Box(12.0, 29.0, 3.9)

        # Cable routing channel + zip-tie eyes on +Y leg (Rev L)
        with Locations((2.0, 51.2, 10.0)):
            Box(5.5, 2.2, 82.0, mode=Mode.SUBTRACT)
        for zz in (-16.0, -1.0, 15.0, 31.0):
            with Locations((4.0, 48.95, zz)):
                Box(4.5, 6.5, 2.4, mode=Mode.SUBTRACT)

        # Top Sensor Crossbeam: x in [-22.0, +25.5] (47.5 mm, center +1.75 — coplanar at x = -22.0!)
        with Locations((1.75, 0.0, 57.0)):
            Box(47.5, 103.4, 8.0)

        # Rev L1: 3.0 mm protective front bump lip along +X top edge (z in [61.0, 64.0]) + vertical through cable-tie slot
        with Locations((23.75, 0.0, 62.5)):
            Box(3.5, 103.4, 3.0)
        with Locations((-18.5, 44.0, 52.0)):
            Box(4.5, 2.4, 24.0, mode=Mode.SUBTRACT)

        # TCS34725 raised rim pad at (X=-10.0, Y=0.0): X in [-21.2, +1.2] (> -22.0 coplanar backplane!)
        _rounded_box(-10.0, 0.0, 61.2, 22.4, 24.8, 2.4, r=2.5, axis="Z")

        # Raised Ø21.0 mm M12 boss at (X=+15.0, Y=0.0) -> 25.0 mm C-C spacing (4.49 mm clear of NV17 locknuts!)
        with Locations((15.0, 0.0, 61.5)):
            Cylinder(radius=10.5, height=5.0)
        with Locations((15.0, 0.0, 58.0)):
            Cylinder(radius=6.1, height=22.0, mode=Mode.SUBTRACT)

        # TCS34725 pocket (21.4 x 21.4 mm at X=-10.0) + optical collimator + 7-pin slot + 2x M2.5 slotted holes (Ø2.20 mm)!
        with Locations((-10.0, 0.0, 58.0)):
            Cylinder(radius=4.5, height=22.0, mode=Mode.SUBTRACT)
        with Locations((-10.0, 0.0, 63.4)):
            Box(21.4, 21.4, 5.0, mode=Mode.SUBTRACT)
        with Locations((-10.0, -8.5, 58.0)):
            Box(18.2, 3.2, 22.0, mode=Mode.SUBTRACT)
        for mx in (-7.62, 7.62):
            with BuildSketch(Plane.XY.offset(46.0)):
                with Locations((-10.0 + mx, 7.62)):
                    SlotOverall(2.2 + 1.4, 2.2)
            extrude(amount=22.0, mode=Mode.SUBTRACT)

        # Lowered TCS34725 collimator/light-shield skirt extending down to z = 47.0 mm (~7.0 mm above puck top!)
        with Locations((-10.0, 0.0, 50.0)):
            Cylinder(radius=5.0, height=6.0)
        with Locations((-10.0, 0.0, 50.0)):
            Cylinder(radius=3.8, height=7.0, mode=Mode.SUBTRACT)

        # Styling grooves on top beam (outside sensor bosses)
        for sy_w in (-1.0, 1.0):
            for wy in (24.0, 32.0, 40.0):
                _rounded_box(1.75, sy_w * wy, 60.6, 26.0, 3.6, 1.4, r=1.0, axis="Z", mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_encoder_wheel():
    """
    CONV_08_Encoder_Wheel_20Slot (Rev K):
      - Mounted at world Y = +52.5 mm on Ø8x95 mm idler shaft (Y in [-41.0, +54.0] mm).
      - Integral Ø11.2 mm inner spacer (local y in [-19.7, -18.0] -> world Y [32.8, 34.5], clears 608ZZ shields).
      - Widened 10.0 mm clamping collar (Ø19.4 mm = r 9.7 mm) at local y in [-18.0, -8.0] (world Y [34.5, 44.5]):
        * Captive M3 hex-nut slot at local y = -13.0 with flats (5.76 mm) along Y -> 2.12 mm SOLID walls on BOTH sides!
        * Radial Ø3.2 mm bore for 1x M3x6 DIN 916 cup-point grub screw!
      - Slim Ø12.4 mm neck (local y in [-8.0, +1.5] -> world Y [44.5, 54.0]) clears FC-03 near arm!
      - Slotted Ø35.6 x 3.0 mm codewheel disc (local y in [-1.5, +1.5] -> world Y [51.0, 54.0]).
    """
    with BuildPart() as p:
        # 1. Codewheel disc (y in [-1.5, +1.5])
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=17.8, height=3.0)
        for sy in (-1.5, 1.5):
            with Locations(Pos(0.0, sy, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=16.5, height=0.7, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 0.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.8, height=3.0)
        # 2. Slim neck (r = 6.2 mm) at y in [-8.0, +1.5]
        with Locations(Pos(0.0, -3.25, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=6.2, height=9.5)
        # 3. Widened 10.0 mm clamping collar (r = 9.7 mm) at y in [-18.0, -8.0]
        with Locations(Pos(0.0, -13.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.7, height=10.0)
        # 4. Integral Ø11.2 mm inner spacer step at y in [-19.7, -18.0] (contacts 608ZZ inner ring only)
        with Locations(Pos(0.0, -18.85, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=5.6, height=1.7)
        # 5. 20 optical slots through disc
        for i in range(20):
            ang_deg = i * 18.0
            ang_rad = math.radians(ang_deg)
            rc = 13.55
            cx, cz = rc * math.cos(ang_rad), rc * math.sin(ang_rad)
            with Locations(Pos(cx, 0.0, cz) * Rot(0, -ang_deg, 0)):
                Box(5.7, 4.4, 2.0, mode=Mode.SUBTRACT)
        # 6. Full-length round Ø8.16 mm shaft bore across y in [-20.5, +2.5]
        with Locations(Pos(0.0, -9.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=4.08, height=24.0, mode=Mode.SUBTRACT)
        # 7. Rev L1: Radial M3x6 DIN 916 bore + Y-flat captive M3 hex-nut slot (5.76 mm in Y -> 2.12 mm side walls!) at y = -13.0
        with Locations((0.0, -13.0, 7.2)):
            Cylinder(radius=1.6, height=8.5, mode=Mode.SUBTRACT)
        with Locations((3.5, -13.0, 6.9)):
            Box(13.8, 5.76, 2.80, mode=Mode.SUBTRACT)
    return p.part


def build_conveyor_electronics_box():
    """
    CONV_09_Electronics_Box_ESP32 (Rev K — World Origin Z = 0.0!):
      - Overall Footprint: 147.4 x 70.0 x 31.5 mm main box (Z in [0.0, 31.5]) + 4x V-Slot Riser Towers up to Z = 46.0 mm (X = +-65.0, Y = +-36.0)
        * Placed at world (120.0, 0.0, 0.0) inside 152.0 mm clear bay between CONV_11 legs (X=35/205, width 18 mm -> +4.0 mm tower margin!).
        * Total Y width 70.0 mm sits strictly below V-Slot (Z < 46.0 mm), giving spacious 64.0 mm internal Y width!
      - 4x Inboard Captive M3 Hex-Nut Lid Bosses at (X=+-66.5, Y=+-22.0) (inside |Y|<26 V-Slot corridor -> 4x M3x8 SHCS!).
      - 4 REAL COTS Zones (Z_floor = 2.0 mm, Z_ceiling = 31.5 mm -> 29.5 mm internal height!):
        * Zone 1 (X=-49.0, Y=+1.0): 30-pin ESP32 DevKit V1 (28.3x51.5 mm) in snap-cradle at Z=18.0 mm (16.0 mm under-PCB DuPont bay!) + front USB port.
        * Zone 2 (X=-17.0, Y=-4.0): W5500 SPI-LAN (55x28 mm) on 4x M3x6 standoffs (Z=6.5 mm, 5.0 mm bore) + RJ45 front cutout + snap cradle.
        * Zone 3 (X=+11.5, Y=0.0): LM2596S HW-411 (43.2x21 mm) in cradle + 2x M3x6 standoffs (Z=6.5 mm -> caps Z=20.6 < 31.5).
        * Zone 4 (X=+46.5, Y=0.0): Standard 42x42 mm TMC2209 42-Sokkel (35.5x35.5 M3x6 standoffs at Z=6.5 -> heatsink Z=28.2 < 31.5!).
      - Side +Y Cable Grommets (clear of CONV_11!) + Ø11.5 mm DC 5.5x2.1 mm panel-mount jack bore + 3x slotted dividers!
    """
    with BuildPart() as p:
        # 1. Main body: 147.4 x 70.0 x 31.5 mm (Z in [0.0, 31.5])
        _rounded_box(0.0, 0.0, 15.75, 147.4, 70.0, 31.5, r=4.0, axis="Z")

        # 2. 4x Integrated V-Slot Riser Towers at (X=+-65.0, |Y|=36.0) rising to Z = 46.0 mm + 1.5 mm alignment tongue
        for ex in (-65.0, 65.0):
            for sy in (-1.0, 1.0):
                # Lower tower (|Y| in [31.5, 42.0], Z in [0, 31.5]) & upper tower stepped outside lid |Y|>=32.0 (Z in [31.5, 46.0])
                _rounded_box(ex, sy * 36.75, 15.75, 14.0, 10.5, 31.5, r=1.8, axis="Z")
                _rounded_box(ex, sy * 37.0, 38.75, 14.0, 10.0, 14.5, r=1.8, axis="Z")
                for dx_lug in (-5.25, 5.25):
                    with Locations((ex + dx_lug, sy * 36.0, 46.70)):
                        Box(3.1, 5.2, 1.6)

        # 3. Hollow interior: 141.4 x 64.0 mm (X in [-70.7, +70.7], Y in [-32.0, +32.0]), floor Z in [0.0, 2.0] mm -> Z >= 2.0
        _rounded_box(0.0, 0.0, 19.0, 141.4, 64.0, 34.0, r=2.5, axis="Z", mode=Mode.SUBTRACT)

        # 4. Vertical M4x10 tower bores (Ø4.2 mm through top 4.8 mm grip [41.2..46.0] + Ø8.4 mm bottom Allen access [0..41.2])
        for ex in (-65.0, 65.0):
            for sy in (-1.0, 1.0):
                with Locations((ex, sy * 36.0, 24.0)):
                    Cylinder(radius=2.1, height=52.0, mode=Mode.SUBTRACT)
                with Locations((ex, sy * 36.0, 20.6)):
                    Cylinder(radius=4.2, height=41.2, mode=Mode.SUBTRACT)

        # 5. 4x Inboard Captive M3 Hex-Nut Lid Bosses at (+-66.5, +-22.0) -> through Ø3.2 mm bore + M3 hex nut pocket!
        for lx in (-66.5, 66.5):
            for ly in (-22.0, 22.0):
                with Locations((lx, ly, 27.5)):
                    Box(8.4, 8.4, 8.0)
                with Locations((lx, ly, 28.0)):
                    Cylinder(radius=1.6, height=10.5, mode=Mode.SUBTRACT)
                sx_open = 1.0 if lx > 0 else -1.0
                with Locations((lx - sx_open, ly, 27.2)):
                    Box(8.6, 5.80, 2.80, mode=Mode.SUBTRACT)

        # 6. Internal Zone Dividers (1.6 mm thick, 16 mm tall with dual 16x14 mm wire-routing pass-through slots!)
        for dx_div in (-33.0, -1.0, 24.0):
            with Locations((dx_div, 0.0, 10.0)):
                Box(1.6, 63.0, 16.0)
            with Locations((dx_div, -14.0, 14.0)):
                Box(4.0, 16.0, 14.0, mode=Mode.SUBTRACT)
            with Locations((dx_div, 14.0, 14.0)):
                Box(4.0, 16.0, 14.0, mode=Mode.SUBTRACT)

        # 7. Front (-Y) USB-C/Micro-USB Port Cutout for Zone 1 ESP32 (centered at X=-49.0, Z in [16.5, 28.5])
        with Locations((-49.0, -33.5, 22.5)):
            Box(16.0, 8.0, 12.0, mode=Mode.SUBTRACT)

        # 8. Front (-Y) RJ45 Ethernet Cutout for Zone 2 W5500 (centered at X=-17.0, Z in [7.0, 23.0])
        with Locations((-17.0, -33.5, 15.0)):
            Box(17.5, 8.0, 16.0, mode=Mode.SUBTRACT)

        # 9. Cooling Louvers on Front Wall (-Y, outside USB/RJ45/towers) + 3x Side-Free +Y Cable Grommets + DC 5.5x2.1 Jack
        for lx in (4.0, 26.0, 46.0):
            with Locations((lx, -33.5, 16.0)):
                Box(2.8, 6.0, 14.0, mode=Mode.SUBTRACT)
        for cx_wire in (-48.0, 0.0, 48.0):
            with Locations((cx_wire, 33.5, 27.0)):
                Box(12.0, 8.0, 10.0, mode=Mode.SUBTRACT)
        with Locations(Pos(22.0, 33.5, 15.0) * Rot(90, 0, 0)):
            Cylinder(radius=5.75, height=10.0, mode=Mode.SUBTRACT)

        # 10. Zone 1: ESP32 DevKit V1 (28.3 x 51.5 mm) Elevated Snap-Cradle at (X=-49.0, Y=+1.0, PCB bottom Z=18.0 mm -> 16 mm under-bay!)
        #     Support ledges sit OUTSIDE downward header pins (|dx|>12.93) and upper clips stay OUTSIDE PCB width (|dx|>14.15)!
        for sgn_cr in (-1.0, 1.0):
            with Locations((-49.0 + sgn_cr * 14.20, 1.0, 10.0)):
                Box(1.8, 52.0, 16.0)
            with Locations((-49.0 + sgn_cr * 15.25, 1.0, 19.6)):
                Box(1.8, 10.0, 3.6)  # Side retaining wall strictly outside PCB (+-14.15)
            with Locations((-49.0 + sgn_cr * 14.55, 1.0, 20.7)):
                Box(1.4, 8.0, 1.2)   # Snap-lip strictly above PCB top (Z>=20.1 > 19.6)

        # 11. Zone 2 (W5500 55x28 mm @ X=-17.0, Y=-4.0): 4x M3x6 standoffs (23x42 mm, top Z=6.5, bore 5.0 -> 1.5 mm skin!)
        for sx, sy in ((-28.5, -25.0), (-28.5, 17.0), (-5.5, -25.0), (-5.5, 17.0)):
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=2.7, height=4.5)
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=1.38, height=5.5, mode=Mode.SUBTRACT)

        # 12. Zone 3 (LM2596S HW-411 43.2x21 mm @ X=+11.5, Y=0.0): Cradle side ribs + 2x diagonal M3x6 standoffs (top Z=6.5 mm)
        for sx, sy in ((3.9, -14.95), (19.1, 14.20)):
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=2.7, height=4.5)
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=1.38, height=5.5, mode=Mode.SUBTRACT)

        # 13. Zone 4 (Standard 42x42 mm TMC2209 42-Sokkel @ X=+46.5, Y=0.0): 4x M3x6 standoffs at 35.5x35.5 mm (top Z=6.5 mm)
        for sx, sy in ((28.75, -17.75), (28.75, 17.75), (64.25, -17.75), (64.25, 17.75)):
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=2.7, height=4.5)
            with Locations((sx, sy, 4.25)):
                Cylinder(radius=1.38, height=5.5, mode=Mode.SUBTRACT)

        # Recessed nameplate on front (-Y) wall
        with Locations((34.0, -34.75, 6.0)):
            Box(20.0, 0.8, 6.0, mode=Mode.SUBTRACT)
        # AAMS Standard 24V PLC Side-Expansion Interface on -Y wall (2x M3 @ 40 mm C-C + 12x8 mm DuPont pass-through for optional PC817 pod)
        for px in (-30.0, 10.0):
            with Locations(Pos(px, -33.5, 16.0) * Rot(90, 0, 0)):
                Cylinder(radius=1.45, height=8.0, mode=Mode.SUBTRACT)
        with Locations((-10.0, -33.5, 16.0)):
            Box(12.0, 8.0, 8.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_electronics_box_lid():
    """
    CONV_13_Electronics_Box_Lid (Rev K — World Origin Z = 32.75 mm when mounted -> Z in [30.5, 34.0]):
      - 147.4 x 62.0 x 3.5 mm ventilated screw-down lid (|Y| <= 31.0 clears V-Slot towers at |Y|>=32.0!).
      - Top plate Z in [31.5, 34.0] mm (internal ceiling at Z = 31.5 mm, clears -0.5 mm chain sag at Z = 39.34 mm by 5.34 mm!).
      - 4x counterbored M3x8 mounting holes at (+-66.5, +-22.0) inboard of V-Slots!
    """
    with BuildPart() as p:
        # Main 2.5 mm top plate centered at local z = 0.0 -> z in [-1.25, +1.25] (world Z in [31.5, 34.0] at mount Z=32.75)
        _rounded_box(0.0, 0.0, 0.0, 147.4, 62.0, 2.5, r=4.0, axis="Z")
        # 1.2 mm locating skirt beneath plate (z in [-2.45, -1.25], world Z in [30.3, 31.5], clears internal bosses)
        _rounded_box(0.0, 0.0, -1.85, 140.4, 56.0, 1.2, r=2.2, axis="Z")
        _rounded_box(0.0, 0.0, -1.85, 135.4, 51.0, 2.0, r=1.8, axis="Z", mode=Mode.SUBTRACT)
        # Clear +Y cable cutouts & 4x corner lid-boss reliefs in skirt
        for cx in (-48.0, 0.0, 48.0):
            with Locations((cx, 26.8, -1.85)):
                Box(13.0, 5.0, 2.4, mode=Mode.SUBTRACT)
        for lx in (-66.5, 66.5):
            for ly in (-22.0, 22.0):
                with Locations((lx, ly, -1.85)):
                    Box(10.0, 10.0, 2.6, mode=Mode.SUBTRACT)
        # 4x counterbored Ø3.4 mm M3x8 screw holes at (+-66.5, +-22.0)
        for lx in (-66.5, 66.5):
            for ly in (-22.0, 22.0):
                with Locations((lx, ly, 0.0)):
                    Cylinder(radius=1.7, height=8.0, mode=Mode.SUBTRACT)
                with Locations((lx, ly, 0.7)):
                    Cylinder(radius=3.1, height=1.5, mode=Mode.SUBTRACT)
        # Ventilation slots over ESP32, LM2596S, and TMC2209 heatsink (closed over W5500 RJ45; chain stays >= 5.3 mm above!)
        for lx in (-57.0, -50.0, -43.0, 6.0, 12.0, 18.0, 39.0, 46.0, 53.0):
            with Locations((lx, 0.0, 0.0)):
                Box(2.4, 34.0, 6.0, mode=Mode.SUBTRACT)
        # Rev L: Dual return-chain glide runners on top of lid (z in [+1.05, +4.75] overlapping plate by 0.2 mm
        # for watertight OCCT fusion, placed at |Y|=18.8 mm clear of |Y|<=17.0 vent slots & |Y|=22.0 M3 screw heads!)
        for ry in (-18.8, 18.8):
            with Locations((0.0, ry, 2.9)):
                Box(112.0, 3.0, 3.7)
    return p.part


def build_conveyor_sorting_chute():
    """CONV_10_Sorting_Chute_End (Rev K — 10.4 mm inner guide height over slide floor)."""
    with BuildPart() as p:
        with Locations(Pos(18.2, 0.0, -6.8) * Rot(0, 22, 0)):
            Box(42.0, 52.0, 3.2)
            for sy in (-24.4, 24.4):
                with Locations((0.0, sy, 6.0)):
                    Box(42.0, 3.2, 12.0)
            for ry in (-14.0, 14.0):
                with Locations((-2.0, ry, -3.5)):
                    Box(34.0, 3.0, 5.0)
        for sy in (-1.0, 1.0):
            with Locations((1.2, sy * 30.5, 3.0)):
                Box(6.0, 12.6, 8.0)
            _rounded_box(-6.8, sy * 34.6, 3.0, 20.8, 4.2, 8.0, r=2.0, axis="Y")
            with Locations(Pos(-13.0, sy * 34.6, 3.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=12.0, mode=Mode.SUBTRACT)
    return p.part


def build_conveyor_support_leg():
    """
    CONV_11_Support_Leg_x2 (Rev L — Raised +24.0 mm for V-Slot Z in [46.0, 66.0] mm, X-width = 18.0 mm):
      - Mounted at X = 35.0 mm and X = 205.0 mm (clear bay X in [44.0, 196.0] = 152.0 mm for CONV_09!).
      - V-Slot saddle floor at Z = 46.0 mm (V-Slot center Z = 56.0 mm).
      - Rev L upgrades: 4x M4 bench-mounting through-holes (Ø4.4 mm at Y = +-58.0 & +-19.0 mm) +
        shallow recessed rubber-foot pockets (Ø12.2 x 1.5 mm) on bottom feet at Y = +-36.0 mm!
    """
    with BuildPart() as p:
        # Bench-mount base flange (18.0 x 130.0 x 10.0 mm)
        _rounded_box(0.0, 0.0, 5.0, 18.0, 130.0, 10.0, r=3.5, axis="Z")
        # Raised twin vertical columns supporting V-Slots at Y = +-36.0, Z in [10.0, 46.0] mm (central cross-bay clear for wires/access!)
        with Locations((0.0, 0.0, 12.0)):
            Box(18.0, 101.6, 4.0)
        for sy in (-1.0, 1.0):
            with Locations((0.0, sy * 36.0, 30.0)):
                Box(18.0, 20.0, 32.0)
            with Locations((0.0, sy * 36.0, 46.7)):
                Box(16.0, 5.2, 1.6)
            with Locations((0.0, sy * 25.5, 42.5)):
                Box(18.0, 2.0, 7.0)
            # Outer clamping column (|Y| in [46.0, 50.8] -> 4.8 mm thick for M4x10!) at Z in [36.0, 64.0]
            with Locations((0.0, sy * 48.4, 50.0)):
                Box(18.0, 4.8, 28.0)
            with Locations(Pos(0.0, sy * 48.4, VSLOT_Z) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=12.0, mode=Mode.SUBTRACT)
            # Rev L: 4x M4 bench-mounting through-holes (Ø4.4 mm = r 2.2 mm) at Y = +-58.0 and Y = +-19.0 mm
            for by in (58.0, 19.0):
                with Locations((0.0, sy * by, 7.0)):
                    Cylinder(radius=2.2, height=18.0, mode=Mode.SUBTRACT)
            # Rev L: Shallow recessed rubber-foot pockets (Ø12.2 x 1.5 mm) on bottom face under columns (Y = +-36.0 mm)
            with Locations((0.0, sy * 36.0, 0.75)):
                Cylinder(radius=6.1, height=1.5, mode=Mode.SUBTRACT)
            # Column lightening window
            with Locations(Pos(0.0, sy * 36.0, 28.0) * Rot(0, 90, 0)):
                Cylinder(radius=4.5, height=24.0, mode=Mode.SUBTRACT)

        for hy in (-6.0, 6.0):
            with Locations(Pos(0.0, hy, 7.0) * Rot(0, 90, 0)):
                Cylinder(radius=3.5, height=24.0, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_cross_brace():
    """
    CONV_15_Cross_Brace_x2 (Rev L — Hex-Locking Internal Cross-Brace):
      - Mounts at world (X = 65.0 & 176.0 mm, Y = 0.0, Z = 82.0 mm) spanning between CONV_01 and CONV_02!
      - Central beam: 14.0 mm (X) x 50.6 mm (Y in [-25.3, +25.3]) x 9.8 mm (Z_local in [-5.8, +4.0] -> world Z in [76.2, 86.0]).
      - Twin clipped hexagonal locking pegs (r = 6.75 mm, |Y| in [25.3, 31.8]) slide cleanly into CONV_01/02's
        existing r = 7.00 mm hex-truss windows at X = 65.0 & 176.0 (0.25 mm radial clearance -> 0.000 mm³ collision!).
      - Flat top (Z_local = +4.0 -> world Z = 86.0 mm) & flat bottom (Z_local = -5.8 -> world Z = 76.2 mm) -> prints flat with 0 supports!
      - 2x vertical M4 mounting holes at Y = +-12.0 mm + underside captive ISO 4032 M4 hex nut pockets (7.35 mm AF)
        so CONV_HD_05_Full_Slide_Bed bolts straight down onto both cross-braces inside the frame!
    """
    with BuildPart() as p:
        # 1. Central beam strictly between CONV_01/02 inner walls (|Y| <= 25.3 mm, Z_local in [-5.8, +4.0])
        _rounded_box(0.0, 0.0, -0.9, 14.0, 50.6, 9.8, r=2.0, axis="Z")

        # 2. Twin clipped hexagonal locking pegs engaging CONV_01/02 hex-truss windows (r = 6.75 mm < 7.00 mm window)
        #    Clipped to Z_local in [-5.8, +4.0] so top & bottom faces are 100% coplanar with central beam!
        with BuildSketch(Plane.XZ.offset(-31.8)):
            RegularPolygon(radius=6.75, side_count=6)
        extrude(amount=63.6)
        # Clip top above z = +4.0 and bottom below z = -5.8 so entire part is flat on z = -5.8 and z = +4.0
        with Locations((0.0, 0.0, 9.0)):
            Box(20.0, 70.0, 10.0, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, -10.8)):
            Box(20.0, 70.0, 10.0, mode=Mode.SUBTRACT)

        # 3. 2x vertical M4 bolt holes at Y = +-12.0 mm + underside captive ISO 4032 M4 hex nut pockets
        for sy in (-12.0, 12.0):
            with Locations((0.0, sy, -0.9)):
                Cylinder(radius=2.2, height=14.0, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XY.offset(-5.9)):
                with Locations((0.0, sy)):
                    RegularPolygon(radius=M4_HEX_AF / math.sqrt(3.0), side_count=6)
            extrude(amount=3.5, mode=Mode.SUBTRACT)

    return p.part


def build_conveyor_puck():
    """
    CONV_12_Workpiece_Puck_35mm (Rev K):
      - EXACT external silhouette preserved (Ø35.0 x 18.0 mm, waist Z in [4.9, 9.1], Ø25.0 mm top knob Z in [14.0, 18.0])
        for 100% compatibility with Pakke 1 (6DOF) & Pakke 3 (Delta)!
      - Internal pause-and-insert (M601 at Z = 17.2 mm) cavity for carbon-steel DIN 9021 M6 washer (Ø18.0 x 1.6 +- 0.2 mm):
        * Ø18.40 x 2.00 mm pocket at Z in [15.20, 17.20] mm (exact 0.20 mm layer grid)
        * Continuous 0.80 mm (4-layer) matte colored PLA top skin (Z in [17.20, 18.00] mm) -> ZERO steel glare in TCS34725!
        * Single Ø3.0 mm bottom inspection/vent pinhole (Z in [0.0, 15.20] mm -> keeps single-solid watertight STL!).
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=17.5, height=14.0)
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=17.6, height=4.2, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 7.0)):
            Cylinder(radius=15.8, height=4.2)
        with Locations((0.0, 0.0, 16.0)):
            Cylinder(radius=12.5, height=4.0)
        # Closed internal M601 washer cavity (Ø18.40 mm x 2.00 mm at Z in [15.20, 17.20]) + Ø3.0 mm bottom vent/inspect hole!
        with Locations((0.0, 0.0, 16.20)):
            Cylinder(radius=9.20, height=2.00, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 8.0)):
            Cylinder(radius=1.50, height=16.5, mode=Mode.SUBTRACT)
    return p.part


def verify_ssot_params():
    """Verify key Rev K CAD constants match ../conveyor_params.yaml (SSOT)."""
    import re
    yaml_path = os.path.abspath(os.path.join(HERE, "conveyor_params.yaml"))
    if not os.path.exists(yaml_path):
        yaml_path = os.path.abspath(os.path.join(HERE, "..", "conveyor_params.yaml"))
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"Missing SSOT params file: {yaml_path}")
    text = open(yaml_path, "r", encoding="utf-8").read()
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text) or {}
    except Exception:
        data = {}

    kin = data.get("kinematics_and_dimensions", {}) if isinstance(data, dict) else {}
    pkg = data.get("package", {}) if isinstance(data, dict) else {}

    def _get_val(d, keys, pattern):
        if isinstance(d, dict):
            for k in keys:
                if k in d and d[k] is not None:
                    return d[k]
        m = re.search(pattern, text, re.MULTILINE)
        return m.group(1) if m else None

    rev = str(_get_val(pkg, ("revision",), r'^\s*revision:\s*["\']?([A-Za-z0-9]+)["\']?')).strip()
    belt_len = float(_get_val(kin, ("overall_belt_length_mm",), r'^\s*overall_belt_length_mm:\s*([0-9.]+)'))
    cc_dist = float(_get_val(kin, ("shaft_center_distance_mm",), r'^\s*shaft_center_distance_mm:\s*([0-9.]+)'))
    deck_z = float(_get_val(kin, ("shaft_centerline_height_z_mm", "deck_z_mm"), r'^\s*(?:shaft_centerline_height_z_mm|deck_z_mm):\s*([0-9.]+)'))
    vslot_z = float(_get_val(kin, ("vslot_centerline_height_z_mm", "vslot_z_mm"), r'^\s*(?:vslot_centerline_height_z_mm|vslot_z_mm):\s*([0-9.]+)'))

    assert rev in ("K", "K1", "K2", "L", "L1"), f"SSOT revision mismatch: {rev!r} not in ('K', 'K1', 'K2', 'L', 'L1')"
    assert abs(belt_len - 300.0) < 1e-6, f"SSOT overall_belt_length_mm={belt_len}"
    assert abs(cc_dist - CENTER_DIST) < 1e-6, f"SSOT shaft_center_distance_mm={cc_dist} != {CENTER_DIST}"
    assert abs(deck_z - DECK_Z) < 1e-6, f"SSOT deck_z_mm={deck_z} != {DECK_Z}"
    assert abs(vslot_z - VSLOT_Z) < 1e-6, f"SSOT vslot_z_mm={vslot_z} != {VSLOT_Z}"
    print(f"  [SSOT] Verified ../conveyor_params.yaml Rev {rev}: L={belt_len}mm, CC={cc_dist}mm, DECK_Z={deck_z}mm, VSLOT_Z={vslot_z}mm")


def main():
    print("==============================================================================")
    print("Building 300/450/600 mm AAMS Modular Conveyor Belt B-Rep CAD (OCCT 8.0 Rev L1)")
    print("==============================================================================")
    verify_ssot_params()
    save_cad(build_conveyor_side_rail(-1.0, "FULL", 0),    "CONV_01_Frame_Side_L")
    save_cad(build_conveyor_side_rail( 1.0, "FULL", 0),    "CONV_02_Frame_Side_R")
    save_cad(build_conveyor_side_rail(-1.0, "FULL", 1),    "CONV_01_Frame_Side_L_450mm")
    save_cad(build_conveyor_side_rail( 1.0, "FULL", 1),    "CONV_02_Frame_Side_R_450mm")
    save_cad(build_conveyor_side_rail(-1.0, "FULL", 2),    "CONV_01_Frame_Side_L_600mm")
    save_cad(build_conveyor_side_rail( 1.0, "FULL", 2),    "CONV_02_Frame_Side_R_600mm")
    save_cad(build_conveyor_side_rail(-1.0, "FRONT", 0),   "CONV_01A_Frame_Side_L_Front")
    save_cad(build_conveyor_side_rail(-1.0, "MID_150", 1), "CONV_01M_Frame_Side_L_Mid_150mm")
    save_cad(build_conveyor_side_rail(-1.0, "REAR", 0),    "CONV_01B_Frame_Side_L_Rear")
    save_cad(build_conveyor_side_rail( 1.0, "FRONT", 0),   "CONV_02A_Frame_Side_R_Front")
    save_cad(build_conveyor_side_rail( 1.0, "MID_150", 1), "CONV_02M_Frame_Side_R_Mid_150mm")
    save_cad(build_conveyor_side_rail( 1.0, "REAR", 0),    "CONV_02B_Frame_Side_R_Rear")
    save_cad(build_conveyor_motor_mount(),                 "CONV_03_Motor_Mount")
    save_cad(build_conveyor_sprocket_step(True),           "CONV_04_Drive_Sprocket_12T")
    save_cad(build_conveyor_sprocket_step(False),          "CONV_05_Idler_Sprocket_12T")
    save_cad(build_conveyor_chain_link_step(),             "CONV_06_Chain_Link")
    save_cad(build_conveyor_sensor_gantry(),               "CONV_07_Sensor_Gantry")
    save_cad(build_conveyor_encoder_wheel(),               "CONV_08_Encoder_Wheel_20Slot")
    save_cad(build_conveyor_electronics_box(),             "CONV_09_Electronics_Box_ESP32")
    save_cad(build_conveyor_sorting_chute(),               "CONV_10_Sorting_Chute_End")
    save_cad(build_conveyor_support_leg(),                 "CONV_11_Support_Leg_x2")
    save_cad(build_conveyor_puck(),                        "CONV_12_Workpiece_Puck_35mm")
    save_cad(build_conveyor_electronics_box_lid(),         "CONV_13_Electronics_Box_Lid")
    save_cad(build_conveyor_tensioner_slider(),            "CONV_14_Tensioner_Slider_x2")
    save_cad(build_conveyor_cross_brace(),                 "CONV_15_Cross_Brace_x2")
    # Also ensure optional sensor STLs (CONV_OPT_01..04) in web/public/models/conveyor/ match canonical SHA-256
    opt_stl_dir = os.path.abspath(os.path.join(HERE, "../02_print_files/stl/optional_addons"))
    web_stl_dir = os.path.abspath(os.path.join(HERE, "../../../web/public/models/conveyor"))
    if os.path.isdir(opt_stl_dir):
        for fn in sorted(os.listdir(opt_stl_dir)):
            if fn.startswith("CONV_OPT_0") and fn.endswith(".stl"):
                shutil.copy2(os.path.join(opt_stl_dir, fn), os.path.join(web_stl_dir, fn))
    print("==============================================================================")
    print("All 25 STEP & STL files for 300/450/600 mm Modular Conveyor Rev L1 generated!")


if __name__ == "__main__":
    main()
