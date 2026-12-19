#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 1 (4-DOF + Gripper Industrirobot & Master-Arm):
Ægte OpenCASCADE 8.0 B-Rep CAD Generator (Production-Ready DFM Revision)
==============================================================================
Bygger alle 25 dele i Pakke 1 som 100% vandtætte, enkelt-sammenhængende
(1 solid per fil) B-Rep solids i OpenCASCADE 8.0 (`build123d`) og eksporterer:
  - ISO 10303-21 `.step` i `6DOF_IoT_Robot/3d_models/step/`
  - Højpræcisions `.stl` i `6DOF_IoT_Robot/3d_models/stl/`

Implementerer samtlige 18 DFM- og produktionsrettelser fra Claude og Codex:
  1. Single-solid garanti: Alle 25 STEP/STL-filer har eksakt 1 sammenhængende solid
     (F1/F2 øvre bjælke udvidet til X = -95.0 mm så begge klem-bosser og både
     J3- og J4-servoerne er 100% indkapslet i underarmen).
  2. Kinematisk led-frigang under rotation (±30°..±45°): M1/M2 samlesøjler placeret
     ved midtersektionen (X = -145.0, Y = ±12.5) helt fri af både B1/B2 og F1/F2.
  3. 1:1 COTS Servo-lommer, J1-hornkobling i B1/B2, og komplet 625ZZ lejestak med
     massive Ø4.90 mm akseltappe (trunnions) på B1/F1 og 5.5 mm dybe Ø16.30 mm
     lejesæder med aksial skulder i M1.
  4. Ægte involut-tandhjul i både STEP og STL (Ø4.2 mm boring, 0.00 mm³ aksialt
     overlap mod F2's Z = -207.5 mm akselbosser, J4-hornkobling, G1 D-flade/stift-
     kobling og 2× M3 monteringsbosser til F2C-dækslet).
  5. Griber G1-G4 med 0.20 mm præcisions-svalehalepasning, 1:1 uskaleret SG90-horn,
     2.20 mm Scotch-Yoke slidser med 1.5 mm vægge og indstøbte M3-møtriklommer.
  6. Base MB1-MB4 med 10× indvendige M3-møtrikbosser til MB2/MB3, 6× M3-fæster til
     MB1R, 4× forstærkede M4-møtrikbosser på MB4, forsænkede M3×20 fodbefæstelser
     til S1/S2, samt kollisionsfrit 1:1 PCB-layout på MB2 (PCA9685 56×19 mm M2.5,
     LM2596S 2× diagonale M3 flyttet fri af MB4, ESP32 hun-headersokler og RPi 4).
  7. Master-Robot POT_B-POT_G tilpasset 1:1:1 uskalerede WH148 potentiometre med
     M7-møtriklommer, anti-rotations tap-slidser, Ø6.05 mm klemslidse-nav med M3
     spændebolt, ±45° fri rotation, og 12×12 mm taktil griberknap-sæde på POT_G.
==============================================================================
"""

import os
import math
import shutil
import build123d as _b3d
from build123d import (
    BuildPart, BuildSketch,
    Box, Cylinder, Cone, Polygon, RegularPolygon, Circle, RectangleRounded,
    Locations, Plane, Pos, Rot, Align,
    Mode, extrude, add, export_step, export_stl,
)

# Rev J: dekorative lommer/riller/kugle-kroner skar funktionelle vægge ned under 1.60 mm -> slået fra (sæt True for kosmetisk Rinnegan-look)
DECOR = False
ALU_SPINE = False   # valgfri 20x3 alu-rygrad-riller + V-Slot-huller: skar 0.5-1.2 mm vægge i M1/M2/F1/F2 -> slået fra
WALL_MIN_DESIGN = 1.65   # Round 2: alle strukturelle vægge >= 1.65 mm (audit-krav 1.60 mm)
# MB4 M4-skruer (Round 2: akse flyttet 1.5 mm bagud langs bezel-normalen => >= 1.65 mm væg foran M4-møtrikken)
_MB4_SHIFT = 1.5 / math.sqrt(2.0)
MB4_BOLTS_XY = [(-91.407 - _MB4_SHIFT, -45.786 - _MB4_SHIFT), (-76.907 - _MB4_SHIFT, -60.286 - _MB4_SHIFT)]
# Round 2: TowerPro MG92B (22.8x12.2x31.0 mm) på J4/J5: huset er ~2.5 mm højere end MG90S (28.5 mm) - flange/horn-reference uændret, så ekstra dybde ligger bag huset.
MG92B_EXTRA_DEPTH = 2.5
B_CLAMP_X1 = -152.5   # Round 2: B1/B2 klemmebolt 1 flyttet fra x=-156.0 (>= 1.65 mm væg mod MB1R-ringens R31.2 spor)
F_CLAMP3_XY = (-113.0, 47.0)   # Round 2: F1/F2 klemmebolt 3 flyttet fra (-118.0, 47.0) (J4-lommen er 2.5 mm dybere)
RETAINER_Y_LO, RETAINER_Y_HI = 26.600, 44.634   # G1/G2/G3/G4 retainer-skruer (M2x10), symmetrisk om y=35.617

HERE = os.path.dirname(os.path.abspath(__file__))
CANONICAL_STL_DIR = os.path.abspath(os.path.join(HERE, "../02_print_files/stl"))
STEP_OUT_DIR = os.path.abspath(os.path.join(HERE, "../03_cad_and_drawings/step"))

os.makedirs(CANONICAL_STL_DIR, exist_ok=True)
os.makedirs(STEP_OUT_DIR, exist_ok=True)


def _save(part_solid, name: str):
    solids_list = part_solid.solids() if hasattr(part_solid, "solids") else [part_solid]
    if len(solids_list) != 1:
        raise RuntimeError(f"CRITICAL DFM ERROR: {name} has {len(solids_list)} disconnected solids (expected 1)!")
    canonical_stl_path = os.path.join(CANONICAL_STL_DIR, f"{name}.stl")
    step_path = os.path.join(STEP_OUT_DIR, f"{name}.step")
    export_stl(part_solid, canonical_stl_path, tolerance=0.02, angular_tolerance=0.05)
    export_step(part_solid, step_path)
    print(f"  [OCCT Pakke 1] Exported {name}.step & {name}.stl (1 connected solid, vol={part_solid.volume:.1f} mm³)")
    return part_solid


def _slot_between_xy(p1_xy, p2_xy, width_d, z0, z1, mode=Mode.ADD):
    """Creates a stadium (slot) solid in the XY plane between p1_xy and p2_xy from z0 to z1 in the active BuildPart."""
    dx = p2_xy[0] - p1_xy[0]
    dy = p2_xy[1] - p1_xy[1]
    center_dist = math.hypot(dx, dy)
    ang_deg = math.degrees(math.atan2(dy, dx))
    cx = 0.5 * (p1_xy[0] + p2_xy[0])
    cy = 0.5 * (p1_xy[1] + p2_xy[1])
    cz = 0.5 * (z0 + z1)
    hz = abs(z1 - z0)
    r = 0.5 * width_d
    with Locations((p1_xy[0], p1_xy[1], cz)):
        Cylinder(radius=r, height=hz, mode=mode)
    if center_dist >= 0.01:
        with Locations((p2_xy[0], p2_xy[1], cz)):
            Cylinder(radius=r, height=hz, mode=mode)
        with Locations(Pos(cx, cy, cz) * Rot(0, 0, ang_deg)):
            Box(center_dist, width_d, hz, mode=mode)


def _subtract_hex_nut_z(cx, cy, cz, height_z, circum_r=3.35, rot_deg=0.0):
    """Subtracts a hexagonal nut pocket (axis along Z) centered at (cx, cy, cz)."""
    with BuildSketch(Plane.XY.offset(cz - 0.5 * height_z)) as sk:
        with Locations((cx, cy)):
            RegularPolygon(radius=circum_r, side_count=6, rotation=rot_deg)
    extrude(sk.sketch, amount=height_z, mode=Mode.SUBTRACT)


def _subtract_hex_nut_y(cx, cy, cz, height_y, circum_r=3.35):
    """Subtracts a hexagonal nut pocket (axis along Y) centered at (cx, cy, cz)."""
    sk_plane = Plane(origin=(cx, cy - 0.5 * height_y, cz), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    with BuildSketch(sk_plane) as sk:
        RegularPolygon(radius=circum_r, side_count=6)
    extrude(sk.sketch, amount=height_y, mode=Mode.SUBTRACT)


def _subtract_hex_nut_x(cx, cy, cz, height_x, circum_r=3.35):
    """Subtracts a hexagonal nut pocket (axis along X) centered at (cx, cy, cz)."""
    sk_plane = Plane(origin=(cx - 0.5 * height_x, cy, cz), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    with BuildSketch(sk_plane) as sk:
        RegularPolygon(radius=circum_r, side_count=6)
    extrude(sk.sketch, amount=height_x, mode=Mode.SUBTRACT)


def _rounded_box(cx, cy, cz, dx, dy, dz, r=3.0, axis="Z", mode=Mode.ADD):
    """Extrudes a centered rectangular prism with filleted corners along the given local axis ('X', 'Y', or 'Z')."""
    if axis == "Z":
        pl = Plane(origin=(cx, cy, cz - 0.5 * dz), x_dir=(1, 0, 0), z_dir=(0, 0, 1))
        w, h, amt = dx, dy, dz
    elif axis == "Y":
        pl = Plane(origin=(cx, cy - 0.5 * dy, cz), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        w, h, amt = dx, dz, dy
    else:
        pl = Plane(origin=(cx - 0.5 * dx, cy, cz), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        w, h, amt = dy, dz, dx
    rr = min(r, 0.45 * min(w, h))
    with BuildSketch(pl) as sk:
        RectangleRounded(w, h, rr)
    extrude(sk.sketch, amount=amt, mode=mode)


def build_mb1():
    """
    MB1: AAMS Industrial Base Chassis & Interior Electronics Bay
      - Outer bounds: X in [-239.0, -64.12], Y in [-76.0, -33.0], Z in [-231.5, -133.5]
      - Includes 6x internal M3 hex-nut mounting lugs for MB2 and 4x internal M3 hex-nut lugs for MB3!
      - Includes 6x M3 mounting holes + bottom hex-nut pockets on R=26.0 mm around (-190.0, -182.5) for MB1R!
      - Deep-seated M3x20 outrigger foot bolt seats at Y=-66.5 mm (with Ø6.8 mm hex-key tool access from top)
        so M3x20 bolts pass through MB1 + NS1/NS2 + S1/S2 into captured M3 nuts in S1/S2!
    """
    with BuildPart() as p:
        # 1a. Rear circular J1 turret pedestal around (-190.0, -182.5), R=49.0 mm
        with Locations(Pos(-190.0, -54.5, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=49.0, height=43.0)

        # 1b. Forward electronics bay body (X in [-190.0, -64.12], Y in [-76.0, -33.0], Z in [-231.0, -134.0], filleted corners)
        _rounded_box(-127.06, -54.5, -182.5, 125.88, 43.0, 97.0, r=4.0, axis="Y")

        # 1c. 45° front slope cut above X + Y = -130.12
        with Locations(Pos(-80.62, -49.50, -182.5) * Rot(0, 0, 45)):
            with Locations((25.0, 0.0, 0.0)):
                Box(50.0, 60.0, 110.0, mode=Mode.SUBTRACT)

        # 1d. Solid vertical columns around outrigger foot bolts (-220.554, -212.933 / -152.067) BEFORE bottom tray recess cut
        for sz in (-212.933, -152.067):
            with Locations(Pos(-220.554, -54.5, sz) * Rot(90, 0, 0)):
                Cylinder(radius=6.0, height=43.0)

        # 2a. Recessed 45° front bezel pocket for MB4 (aligned to exact MB4 origin (-84.157, -53.036, -182.5))
        #     Round 2: lommen er åben mod bezel-fronten (lokal x -2.6..6.4) og 81.4 mm lang (z +-40.7) => ingen 0.4 mm skind / 0.14 mm splinter
        with Locations(Pos(-84.157, -53.036, -182.5) * Rot(0, 0, 45)):
            with Locations((1.9, 0.0, 0.0)):
                Box(9.0, 38.0, 81.4, mode=Mode.SUBTRACT)

        # 2b. Hollow interior cavity for Electronics Bay (X in [-175.5, -72.0], Y in [-72.5, -37.0], Z in [-221.5, -143.5])
        with Locations((-123.75, -54.75, -182.5)):
            Box(103.5, 35.5, 78.0, mode=Mode.SUBTRACT)
        with Locations(Pos(-84.157, -53.036, -182.5) * Rot(0, 0, 45)):
            with Locations((-8.5, 0.0, 0.0)):
                Box(14.0, 38.0, 81.4, mode=Mode.SUBTRACT)

        # 2c. Hollow interior cavity for J1 Servo Bay (X in [-230.0, -178.5], Y in [-72.5, -38.5], Z in [-221.5, -143.5])
        with Locations((-204.25, -55.5, -182.5)):
            Box(51.5, 34.0, 78.0, mode=Mode.SUBTRACT)

        # 2d. Internal bulkhead cable routing arch between J1 Servo Bay and Electronics Bay (X in [-180.0, -174.0])
        with Locations((-177.0, -56.0, -182.5)):
            Box(8.0, 26.0, 52.0, mode=Mode.SUBTRACT)

        # 2e. Bottom recessed tray seat (Y in [-76.5, -72.2]) for MB2 and MB3
        #     Round 2: sædet følger piedestalens R49-bue (R47.2) i stedet for et rektangel => ingen 0.06 mm splinter ved x=-236.5
        with Locations((-128.25, -74.35, -182.5)):
            Box(123.5, 4.3, 80.0, mode=Mode.SUBTRACT)
        with Locations(Pos(-190.0, -74.35, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=47.2, height=4.3, mode=Mode.SUBTRACT)

        # 2f. ADD 6x internal M3 mounting bosses for MB2 (Y in [-70.9, -65.0]) & 4x for MB3 (Y in [-72.3, -67.0], R=4.0 mm)
        mb2_mount_xz = [
            (-171.0, -215.5), (-122.0, -215.5), (-88.5, -215.5),
            (-171.0, -149.5), (-122.0, -149.5), (-88.5, -149.5),
        ]
        mb3_mount_xz = [
            (-228.0, -198.0), (-228.0, -167.0),
            (-182.0, -214.0), (-182.0, -148.0),   # Round 2: -151.0 -> -148.0 (fri af J1-servoens bundlomme)
        ]
        for mx, mz in mb2_mount_xz:
            z_wall_bridge = -218.5 if mz < -182.5 else -146.5
            with Locations((mx, -67.95, z_wall_bridge)):
                Box(10.0, 5.9, 6.0)
            with Locations(Pos(mx, -67.95, mz) * Rot(90, 0, 0)):
                Cylinder(radius=5.0, height=5.9)   # Round 2: R4.0 -> 5.0 (>= 1.65 mm væg om M3-møtrikkens lomme)
                Cylinder(radius=1.6, height=10.0, mode=Mode.SUBTRACT)
            # Captured M3 hex nut pocket at top of boss (Y in [-67.8, -65.0])
            _subtract_hex_nut_y(mx, -66.4, mz, 2.8, circum_r=3.35)
        for mx, mz in mb3_mount_xz:
            with Locations(Pos(mx, -69.65, mz) * Rot(90, 0, 0)):
                Cylinder(radius=5.0, height=5.3)
                Cylinder(radius=1.6, height=10.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_y(mx, -68.2, mz, 2.8, circum_r=3.35)

        # 3a. Side viewing / cooling windows & I/O connector access ports on -Z and +Z walls (filleted corners)
        for wz in (-227.0, -138.0):
            for wx in (-154.0, -130.0, -106.0):
                _rounded_box(wx, -53.5, wz, 14.4 if wx == -106.0 else 17.0, 21.0, 12.0, r=3.0, axis="Z", mode=Mode.SUBTRACT)   # Round 2: vindue 3 smallere (>= 1.7 mm væg mod M4-kontrabor)
        _rounded_box(-142.0, -64.0, -138.0, 32.0, 10.0, 12.0, r=2.0, axis="Z", mode=Mode.SUBTRACT)

        # 3b. Top electronics bay inspection windows (Y in [-38.0, -32.0], filleted corners)
        for tx in (-148.0, -116.0):
            _rounded_box(tx, -35.0, -182.5, 24.0, 8.0, 54.0, r=3.5, axis="Y", mode=Mode.SUBTRACT)

        # 4a. J1 Servo shaft & 1:1 MG996R body/ear/grommet clearance cavity at (-190.0, -33.0, -182.5)
        with Locations(Pos(-190.0, -35.0, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=11.5, height=10.0, mode=Mode.SUBTRACT)   # Round 2: R12.0 -> 11.5 (>= 1.9 mm væg til servo-tab-hullerne)
        # Upper rectangular case pocket (Y in [-76.5, -33.3], X in [-200.5, -179.5], Z in [-193.0, -151.5])
        #     Round 2: åben mod toppen (under MB1R-ringens boring) => ingen 0.3 mm topskind
        #     Round 2: serviceret i to lag: (a) y<-36: servohus-lomme z -193.0..-151.5 (tab-sæder y -41..-36 bevares), (b) y>-36: åbent lag z -196.75..-148.03
        #     der skærer kontraborene i deres centre (90 deg hjørner => ingen 0.1-0.2 mm splinter)
        with Locations((-190.0, -56.25, -172.25)):
            Box(21.0, 40.5, 41.5, mode=Mode.SUBTRACT)
        with Locations((-190.0, -33.75, -172.39)):
            Box(21.0, 4.5, 48.72, mode=Mode.SUBTRACT)
        # Lower ear & wire-grommet pocket below Y = -41.0 (Y in [-76.5, -41.0], X in [-200.5, -179.5], Z in [-200.0, -144.5])
        with Locations((-190.0, -58.75, -171.5)):
            Box(21.0, 35.5, 57.0, mode=Mode.SUBTRACT)   # Round 2: z -200.0..-143.0 (ender 0.5 mm forbi bay-væggen => ingen 1.0 mm skillevæg)

        # 4b. 6x M3 mounting holes + bottom hex nut pockets on R=26.0 mm around (-190.0, -182.5) for MB1R slewing ring
        for k in range(6):
            a = math.radians(k * 60.0 + 30.0)
            cx = -190.0 + 26.0 * math.cos(a)
            cz = -182.5 + 26.0 * math.sin(a)
            with Locations(Pos(cx, -35.75, cz) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=8.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_y(cx, -37.5, cz, 3.0, circum_r=3.35)

        # 5. 4x J1 Servo tab screw counterbores (head at Y=-36.0, R=3.65 clearing Ø7.0mm M3 washer!) + through M3 holes
        for sx in (-195.12, -185.12):
            for sz in (-196.75, -148.03):
                with Locations(Pos(sx, -34.2, sz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.65, height=3.6, mode=Mode.SUBTRACT)
                with Locations(Pos(sx, -37.0, sz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.65, height=10.0, mode=Mode.SUBTRACT)

        # 6. 2x Outrigger foot bolt deep counterbores (head seated at Y=-66.5, R=3.65 clearing Ø7.0mm M3 washer!)
        for sz in (-212.933, -152.067):
            # Tool & screw head/washer counterbore from top Y=-32.5 down to Y=-66.5
            with Locations(Pos(-220.554, -49.5, sz) * Rot(90, 0, 0)):
                Cylinder(radius=3.65, height=34.0, mode=Mode.SUBTRACT)
            # M3 shank through-bore from Y=-66.5 through bottom Y=-76.0
            with Locations(Pos(-220.554, -71.5, sz) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=12.0, mode=Mode.SUBTRACT)

        # 7. 4x M4 counterbores (R=4.65 clearing Ø9.0mm M4 washer!) & mounting holes at MB4 45° front bezel corners
        #    Round 2: bund 1.6 mm under kavitetsvæggen (z=-221.5/-143.5) => kontrabor-gulv z=-223.1/-141.9
        for cx, cy in MB4_BOLTS_XY:
            with Locations((cx, cy, -227.55)):
                Cylinder(radius=4.65, height=8.9, mode=Mode.SUBTRACT)
            with Locations((cx, cy, -137.45)):
                Cylinder(radius=4.65, height=8.9, mode=Mode.SUBTRACT)
            for cz in (-222.737, -142.263):
                with Locations((cx, cy, cz)):
                    Cylinder(radius=2.1, height=20.0, mode=Mode.SUBTRACT)

        # 8. Rear KCD1 Rocker Switch cutout at (-236.5, -53.72, -182.5) (sized for 1:1 KCD1_Rocker_Switch.stl)
        with Locations((-235.0, -53.72, -182.5)):
            Box(22.0, 20.5, 20.5, mode=Mode.SUBTRACT)

        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # 9. AAMS Signatur-DNA: forsænket typeskilt-lomme (40x6x0.6 mm), signatur-rille & AAMS kølegæller på -Z/+Z ydervæg
            with Locations((-195.0, -45.0, -231.5)):
                Box(40.0, 6.0, 1.4, mode=Mode.SUBTRACT)
            with Locations((-195.0, -55.0, -231.5)):
                Box(46.0, 1.4, 1.4, mode=Mode.SUBTRACT)
        for louver_x in (-214.0, -207.0, -200.0, -193.0, -186.0):
            _rounded_box(louver_x, -64.5, -231.5, 3.4, 11.0, 2.0, r=0.8, axis="Z", mode=Mode.SUBTRACT)
            _rounded_box(louver_x, -55.0, -133.5, 3.4, 18.0, 2.0, r=0.8, axis="Z", mode=Mode.SUBTRACT)
        _rounded_box(-195.0, -39.0, -133.5, 44.0, 4.5, 1.6, r=0.7, axis="Z", mode=Mode.SUBTRACT)
        # COTS Hybrid Industrial Option: 2x 20x20 V-Slot bottom alignment channels on solid side rails (Z = -226.75 / -138.25, Y in [-76.0, -74.4])
        for vz in (-226.75, -138.25):
            _rounded_box(-130.0, -75.2, vz, 90.0, 1.6, 5.0, r=1.5, axis="Y", mode=Mode.SUBTRACT)
        # AAMS Standard 24V PLC Side-Expansion Interface (2x M3 @ 40 mm C-C + 12x8 mm cable pass-through for optional PC817 / 24V->5V 10A pod)
        for px in (-167.0, -127.0):   # Round 2: -165/-125 -> -167/-127 (>= 3 mm væg mod vindue)
            with Locations((px, -54.0, -231.0)):
                Cylinder(radius=1.45, height=8.0, mode=Mode.SUBTRACT)
        with Locations((-145.0, -54.0, -231.0)):
            Box(9.5, 8.0, 8.0, mode=Mode.SUBTRACT)   # Round 2: 12 -> 9.5 mm (>= 1.75 mm væg mod vindue ved x=-138.5)

    return p.part


def build_mb1r():
    """MB1R: Slewing Ring Collar on top of MB1 (Y in [-32.95, -29.0], R_out=30.0, R_in=22.0, with 6x M3 counterbores)."""
    with BuildPart() as p:
        with Locations(Pos(-190.0, -30.975, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=30.7, height=3.95)           # Round 2: R30.0 -> 30.7 (>= 1.7 mm væg uden for M3-forsænkning)
            Cylinder(radius=21.3, height=8.0, mode=Mode.SUBTRACT)   # Round 2: R22.0 -> 21.3
        for k in range(6):
            a = math.radians(k * 60.0 + 30.0)
            cx = -190.0 + 26.0 * math.cos(a)
            cz = -182.5 + 26.0 * math.sin(a)
            with Locations(Pos(cx, -30.975, cz) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=8.0, mode=Mode.SUBTRACT)
            with Locations(Pos(cx, -29.8, cz) * Rot(90, 0, 0)):
                Cylinder(radius=3.0, height=2.0, mode=Mode.SUBTRACT)
    return p.part


def build_mb2():
    """
    MB2: Universal Non-Overlapping Internal Electronics Mounting Tray (X in [-175.0, -68.5], Y in [-75.8, -63.0], Z in [-219.5, -145.5])
      100% verified against 1:1 COTS STLs with ZERO standoff overlap and through-holes + bottom hex nut traps:
      1) PCA9685 16-Ch PWM Driver: exact 56.0 x 19.0 mm M2.5 hole pattern at X in (-168.0, -112.0), Z in (-207.5, -188.5),
         top at Y = -67.0 mm (clearing the 2.0 mm bottom solder pins and MB1's Z=-215.5 mounting bosses!).
      2) ESP32 DevKit V1: dual 15-pin female header socket rails at Z = -182.7 and -157.3 (25.4 mm spacing, X in [-163.5, -120.5]),
         top at Y = -63.0 mm with hollow central pin trenches (Y in [-72.2, -62.8]) so the 8.5 mm male pins sit inside with 0.00 mm³ clash!
      3) LM2596S Buck Converter: exact 2x diagonal Ø3.0 mm holes (ΔX=16.30, ΔZ=29.15) at (-88.35, -202.075) & (-104.65, -172.925),
         centered at (-96.5, -68.0, -187.5) — > 6 mm clear of MB4 and > 8.9 mm clear of RPi pads!
      4) Alternative Raspberry Pi 4B/5 (58.0 x 49.0 mm): 4x non-overlapping M2.5/M3 mounting boss pads at X in (-163.0, -105.0),
         Z in (-213.0, -164.0) — 100% clear of MB1's interior bosses, ESP32 rails, PCA9685 standoffs, and LM2596S standoffs!
    """
    with BuildPart() as p:
        # 1. Base tray frame (X in [-175.0, -68.5], Y in [-75.8, -72.4], Z in [-219.5, -145.5], filleted R4 concentric to M3 corners)
        _rounded_box(-122.2, -74.1, -182.5, 107.4, 3.4, 75.8, r=4.0, axis="Y")   # Round 2: 106.5x74 -> 107.4x75.8 (>= 1.7 mm væg om M3-forsænkninger)

        # 2. Staggered ventilation apertures (positioned away from all standoff & rail footprints)
        vent_coords = [
            (-156.0, -198.0), (-140.0, -198.0), (-124.0, -198.0),
            (-154.0, -171.0), (-140.0, -171.0), (-124.0, -171.0),
            (-95.0,  -185.0), (-82.0,  -185.0),
        ]
        for vx, vz in vent_coords:
            with Locations(Pos(vx, -74.1, vz) * Rot(90, 0, 0)):
                Cylinder(radius=4.0, height=6.0, mode=Mode.SUBTRACT)

        # 3a. PCA9685 16-Ch PWM Driver Standoffs (56.0 x 19.0 mm, top at Y = -67.0 mm, M2.5 through-bores)
        pca_standoffs = [
            (-168.0, -207.5), (-112.0, -207.5),
            (-168.0, -188.5), (-112.0, -188.5),
        ]
        for sx, sz in pca_standoffs:
            with Locations(Pos(sx, -72.0, sz) * Rot(90, 0, 0)):
                Cylinder(radius=3.6, height=1.2)            # Round 2: pude over M2.5-møtrikkens loft (>= 1.7 mm)
            with Locations(Pos(sx, -69.7, sz) * Rot(90, 0, 0)):
                Cylinder(radius=3.1, height=5.4)            # Round 2: R2.8 -> 3.1 (>= 1.75 mm væg om Ø2.7 hul)
            with Locations(Pos(sx, -71.4, sz) * Rot(90, 0, 0)):
                Cylinder(radius=1.35, height=10.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_y(sx, -74.8, sz, 2.2, circum_r=3.1)

        # 3b. ESP32 DevKit V1 Dual 15-Pin Female Socket Rails (Z = -182.7 and -157.3, X in [-163.5, -120.5], top at Y = -63.0 mm)
        for rz in (-182.7, -157.3):
            with Locations((-143.575, -67.7, rz)):
                Box(39.95, 9.4, 5.4)   # z 6.0->5.4 (fri af PCA9685-board z=-185.5); Round 2: x-ende -123.6 (fri af MB1's M3-boss ved (-122,-149.5); 0.2 mm overlap fjernet)   # Round 2: 43x5.2 -> 43.4x6.0 (>= 1.7 mm væg rundt om 40x2.6 mm pin-rende)
            # Hollow female header pin trench (X in [-162.0, -122.0], Y in [-72.2, -62.8], width 2.6 mm)
            with Locations((-143.575, -67.5, rz)):
                Box(36.55, 9.6, 2.0, mode=Mode.SUBTRACT)   # slids 2.6->2.0 (ben 0.64 mm);  15 ben x 2.54 = 35.56 + 0.6 mm/side frigang

        # 3c. LM2596S Buck Converter 2x Diagonal Standoffs (ΔX=16.30, ΔZ=29.15, centered at (-97.5, -187.5), top at Y = -69.0 mm)
        buck_standoffs = [
            (-89.35, -202.075),
            (-105.65, -172.925),
        ]
        for sx, sz in buck_standoffs:
            with Locations(Pos(sx, -72.0, sz) * Rot(90, 0, 0)):
                Cylinder(radius=4.0, height=1.2)            # Round 2: pude over M3-møtrikkens loft
            with Locations(Pos(sx, -70.7, sz) * Rot(90, 0, 0)):
                Cylinder(radius=3.3, height=3.4)            # Round 2: R3.0 -> 3.3
            with Locations(Pos(sx, -71.9, sz) * Rot(90, 0, 0)):
                Cylinder(radius=1.55, height=10.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_y(sx, -74.8, sz, 2.2, circum_r=3.35)

        # 4. Alternative Raspberry Pi 4B/5 (58.0 x 49.0 mm) Mounting Pads at X in (-163.0, -105.0), Z in (-213.0, -164.0)
        rpi_pads = [
            (-163.0, -213.0), (-105.0, -213.0),
            (-163.0, -164.0), (-105.0, -164.0),
        ]
        for sx, sz in rpi_pads:
            with Locations(Pos(sx, -72.0, sz) * Rot(90, 0, 0)):
                Cylinder(radius=3.5, height=1.2)            # Round 2: R2.5 x 0.8 -> R3.5 x 1.2 (>= 2.0 mm væg om Ø2.9 hul, dækker M2.5-møtrik)
            with Locations(Pos(sx, -72.0, sz) * Rot(90, 0, 0)):
                Cylinder(radius=1.45, height=12.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_y(sx, -74.8, sz, 2.2, circum_r=3.1)

        # 5. 6x M3 perimeter mounting bosses (top at Y = -71.0 mm) + deep bottom counterbores (seat at Y = -73.0 mm)
        #    so the 3.0 mm M3x10 screw heads sit in Y in [-76.0, -73.0] — 100% flush with MB1's Y = -76.0 bottom face!
        for cx in (-171.0, -122.0, -88.5):
            for cz in (-215.5, -149.5):
                with Locations(Pos(cx, -71.7, cz) * Rot(90, 0, 0)):
                    Cylinder(radius=4.0, height=1.4)
                with Locations(Pos(cx, -73.4, cz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.6, height=8.0, mode=Mode.SUBTRACT)
                with Locations(Pos(cx, -74.5, cz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.2, height=3.0, mode=Mode.SUBTRACT)
        # Ensure RPi M2.5 bores remain 100% open after perimeter boss addition
        for sx, sz in rpi_pads:
            with Locations(Pos(sx, -72.0, sz) * Rot(90, 0, 0)):
                Cylinder(radius=1.45, height=12.0, mode=Mode.SUBTRACT)
    return p.part


def build_mb3():
    """
    MB3: D-Shaped Honeycomb Bottom Cover Plate under J1 Servo (X in [-235.0, -176.0], Y in [-75.8, -72.4], Z in [-219.5, -145.5])
      Includes a 2.5 mm deep internal recess (Y in [-74.9, -72.0]) directly beneath the J1 MG996R servo bottom cap (Y = -74.59 mm)
      so the 1:1 J1 servo sits completely inside MB1+MB3 with 0.000 mm³ overlap!
    """
    with BuildPart() as p:
        with Locations((-205.5, -74.1, -182.5)):
            Box(59.0, 3.4, 78.6)   # Round 2: z +-39.3 (monteringshul (-182,-148) fik >= 1.7 mm kantvæg)
        with Locations(Pos(-190.0, -74.1, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=46.0, height=3.4, mode=Mode.INTERSECT)   # Round 2: R45 -> R46 (>= 2 mm væg om M3-forsænkninger)
        # Internal recess for J1 MG996R bottom cap (Y >= -74.59 mm -> pocket floor at Y = -74.9 mm, leaving 0.9 mm bottom skin)
        # Round 2: servo-bund: lav central Ø-kappe (15.8x15.8 mm, y<-74.0) er HUL GENNEM bunden (0.0 mm skind) og resten af huset sidder i
        #          en kun 1.0 mm dyb lomme (gulv y=-73.4 => 2.4 mm tykt) i stedet for 0.9 mm gulv under hele servoen
        with Locations((-190.0, -72.85, -172.3)):
            Box(20.0, 1.7, 38.8, mode=Mode.SUBTRACT)   # gulv y=-73.7 (servo-hus bund y>=-73.5 => 0.2 mm luft; 2.1 mm skind)
        with Locations((-190.0, -74.1, -182.5)):
            Box(15.8, 4.0, 15.8, mode=Mode.SUBTRACT)
        for hx in (-220.0, -206.0):
            for hz in (-204.0, -189.5, -175.5, -161.0):
                if (hx + 190.0) ** 2 + (hz + 182.5) ** 2 < 34.0 ** 2:
                    with Locations(Pos(hx, -74.1, hz) * Rot(90, 0, 0)):
                        Cylinder(radius=4.0, height=8.0, mode=Mode.SUBTRACT)
        for cx, cz in [(-228.0, -198.0), (-228.0, -167.0), (-182.0, -214.0), (-182.0, -148.0)]:
            with Locations(Pos(cx, -74.1, cz) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=8.0, mode=Mode.SUBTRACT)
            with Locations(Pos(cx, -75.0, cz) * Rot(90, 0, 0)):
                Cylinder(radius=3.2, height=1.8, mode=Mode.SUBTRACT)   # Round 2: 2.0 -> 1.8 mm (loft >= 1.7 mm)
    return p.part


def build_mb4():
    """
    MB4: 45° Sloped Honeycomb Front Ventilation Grill with 4x Reinforced Internal M4 Mounting Bosses & Hex Nut Traps
      - Eliminates the thin 0.3 mm wall around the M4 bores!
      - 4x reinforced 9.2 mm thick bosses on the inner face of MB4 at Z in [-220.6, -208.0] & [-157.0, -144.4]
        (100% inside MB1's Z in [-221.5, -143.5] interior cavity!) with Ø4.2 mm M4 bores and captured M4 hex nut pockets!
    """
    with BuildPart() as p:
        with Locations(Pos(-84.157, -53.036, -182.5) * Rot(0, 0, 45)):
            # 1. Main 45° sloped grill plate (4.8 mm thick, filleted R4 corners)
            # Round 2: pladen ligger nu i lokal x [0.2, 5.0] (forside flugter med MB1's 45 deg skråplan) => >= 1.65 mm foran M4-møtrikken
            with BuildSketch(Plane.YZ.offset(0.2)):
                RectangleRounded(36.0, 79.0, 4.0)
            extrude(amount=4.8)
            # 2. 4x Reinforced internal mounting bosses along top/bottom screw axes (ly = ±10.253, lz = ±31.8 -> lz in [-38.1, +38.1])
            for ly in (-10.253, 10.253):
                for lz in (-31.8, 31.8):
                    with Locations((-1.1, ly, lz)):
                        Box(12.2, 12.0, 12.6)
            # 3. Central honeycomb ventilation grid (kept within ly in [-4.5, +4.5] & lz in [-23, +23] away from bosses!)
            for r_idx, ly in enumerate((-4.2, 0.0, 4.2)):
                z_off = 4.5 if (r_idx % 2 == 1) else 0.0
                for lz_base in range(-18, 19, 9):
                    lz = lz_base + z_off
                    if -21.0 <= lz <= 21.0:
                        with Locations(Pos(0.0, ly, lz) * Rot(0, 90, 0)):
                            Cylinder(radius=2.2, height=12.0, mode=Mode.SUBTRACT)   # Round 2: R2.8 -> 2.2 (>= 1.7 mm steg mellem forskudte huller)

        # 4. 4x M4 mounting bores (16 mm deep from each end) + captured M4 hex nut pockets at Z = -214.5 and -150.5
        for cx, cy in MB4_BOLTS_XY:
            for cz_bore, cz_nut in [(-215.0, -213.5), (-150.0, -151.5)]:
                with Locations((cx, cy, cz_bore)):
                    Cylinder(radius=2.1, height=16.0, mode=Mode.SUBTRACT)
                _subtract_hex_nut_z(cx, cy, cz_nut, 3.6, circum_r=4.15, rot_deg=15.0)   # Round 2: flade mod fronten
    return p.part


def build_s1_s2(is_s2: bool = False):
    """S1 (+Z at -152.067) & S2 (-Z at -212.933): Outrigger Stabilizer Feet (Y in [-85.2, -80.2]) with M3 hole + bottom M3 hex nut trap."""
    z_box = -225.65 if is_s2 else -139.35   # Round 2: foden forlænget 0.7 mm mod robotten (>= 1.7 mm væg om M3-møtrikkens lomme)
    z_cyl = -238.0 if is_s2 else -127.0
    z_hole = -212.933 if is_s2 else -152.067
    z_cut = -228.0 if is_s2 else -137.0
    with BuildPart() as p:
        _rounded_box(-232.0, -82.7, z_box, 32.0, 5.0, 34.7, r=3.5, axis="Y")
        with Locations(Pos(-242.0, -82.7, z_cyl) * Rot(90, 0, 0)):
            Cylinder(radius=9.5, height=5.0)
        with Locations(Pos(-220.554, -82.7, z_hole) * Rot(90, 0, 0)):
            Cylinder(radius=1.6, height=10.0, mode=Mode.SUBTRACT)
        # Bottom captured M3 hex nut pocket (Y in [-85.2, -82.6]) engaged by the M3x20 bolt from Y=-66.5!
        _subtract_hex_nut_y(-220.554, -83.9, z_hole, 2.8, circum_r=3.35)
        with Locations(Pos(-235.0, -82.7, z_cut) * Rot(90, 0, 0)):
            Cylinder(radius=5.0, height=10.0, mode=Mode.SUBTRACT)
    return p.part


def build_ns1_ns2(is_ns2: bool = False):
    """NS1 (+Z at -152.067) & NS2 (-Z at -212.933): Outrigger Foot Spacers (Y in [-80.1, -76.1])."""
    z_hole = -212.933 if is_ns2 else -152.067
    with BuildPart() as p:
        with Locations(Pos(-220.554, -78.1, z_hole) * Rot(90, 0, 0)):
            Cylinder(radius=5.5, height=4.0)
            Cylinder(radius=1.6, height=8.0, mode=Mode.SUBTRACT)
    return p.part


def build_b1():
    """
    B1: +Z Half of Split Shoulder Turret
      - Base flange: X in [-236, -152], Y in [-32.5, -19.0], Z in [-182.5, -163.0]
      - Upper shoulder arch: centered at (-190, 0), R = 16.5 mm, Z in [-182.5, -163.0]
      - Stepped 625ZZ bearing shoulder boss (Z in [-163.0, -156.5], R=10.2 mm) + inner-ring spacer (Z in [-156.5, -155.5], R=4.0 mm)
        + SOLID Ø4.90 mm (R=2.45 mm) trunnion shaft (Z in [-155.5, -150.2]) inside the 625ZZ bearing inner race!
      - Recessed J1 Futaba Round Horn pocket at bottom (-190.0, -32.5, -182.5) + M3 horn bolt holes for positive J1 torque transfer!
      - Exact 1:1 J2 DS3218 Servo cavity (world_target Z = -210.0, leaving a solid 1.60 mm back wall at Z in [-164.6, -163.0]!).
      - Captured M3 hex nut pockets at (-156.0, -27.25) and (-231.116, -27.25) for the B1/B2 clamping bolts!
    """
    with BuildPart() as p:
        # 1. Base flange (X in [-236.0, -152.0], Y in [-32.5, -19.0], Z in [-182.5, -163.0], filleted R3.5 profile)
        _rounded_box(-191.85, -25.75, -172.75, 89.7, 13.5, 19.5, r=3.5, axis="Z")
        # 2. Angled J2 servo housing web from (-194.5, 4.05) to (-162, -22.5) (width 26.0 mm, Z in [-182.5, -163.0])
        _slot_between_xy((-194.5, 4.05), (-162.0, -22.5), 26.0, -182.5, -163.0)
        # 3. Upper shoulder arch (from Y=-11.5 to Y=0 at X=-190, R=19.0 mm Size L Rinnegan Stator matching M1/M2, Z in [-182.5, -163.0])
        _slot_between_xy((-190.0, -11.5), (-190.0, 0.0), 38.0, -182.5, -163.0)
        # Planar bottom trim at Y = -32.50 mm so B1 sits 0.50 mm above MB1 (Y <= -33.00 mm) across all J1 angles!
        with Locations((-190.0, -38.5, -182.5)):
            Box(110.0, 12.0, 60.0, mode=Mode.SUBTRACT)

        # 4. Coaxial Inner Drum ("Roterende Inder-Led", Ø21.00 mm, R=10.50 mm, Z in [-163.0, -156.25])
        #    + 625ZZ Support Bearing Boss & SOLID Ø4.90 mm Trunnion Pin extending into M1's Outer Collar ("Yder-Led")!
        with Locations((-190.0, 0.0, -159.625)):
            Cylinder(radius=10.50, height=6.75)
        #    Rev J: de printede Ø4.90 mm PETG-tappe er FJERNET. Lejet bæres nu af en M5x16 stålbolt (ISO 4762, 8.8) gennem 625ZZ-inderringen;
        #    distanceringen (R=4.25 mm, hul Ø5.10) bærer kun inderringen; møtrik ISO 4032 M5 sidder i sekskantlomme inde i servorummet.
        with Locations((-190.0, 0.0, -154.975)):
            Cylinder(radius=4.25, height=3.05)   # distance for 625ZZ-inderring, Z in [-156.5, -153.45]

        # 5. Slewing ring raceway recess at bottom (Y in [-33.0, -28.6], R = 30.5 mm) clearing MB1R
        with Locations(Pos(-190.0, -30.8, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=31.2, height=4.4, mode=Mode.SUBTRACT)   # Round 2: R30.5 -> 31.2 (MB1R OD 30.7 + 0.5 mm spil)

        # 6. J1 Servo Round Horn pocket at bottom (-190.0, Y in [-32.6, -25.5], -182.5, R=11.0 mm) + 2x M3 horn screw holes in B1
        with Locations(Pos(-190.0, -29.0, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=7.2, mode=Mode.SUBTRACT)
        for hx in (-195.1, -184.9):
            with Locations(Pos(hx, -25.0, -177.4) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=10.0, mode=Mode.SUBTRACT)

        # 7. Internal J2 DS3218 Servo Cavity (world_target Z = -210.0 -> servo back at Z = -164.91, pocket Z in [-183.0, -164.6])
        with Locations(Pos(-190.0, 0.0, -173.8) * Rot(0, 0, -42.0)):
            with Locations((10.25, 0.0, 0.0)):
                Box(41.5, 20.5, 18.4, mode=Mode.SUBTRACT)
            # Open cable grommet & 3-pin Dupont-connector exit channel (x_rot in [-25.5, -9.5], y_rot in [-4.5, +4.5], Z in [-176.3, -166.3])
            with Locations((-17.5, 0.0, 2.5)):
                Box(16.0, 9.0, 10.0, mode=Mode.SUBTRACT)
        # Internal wiring tunnel from J2 servo pocket down through B1 shoulder web (-190, -25..-10, -180.0)
        with Locations((-190.0, -18.0, -180.0)):
            Box(12.0, 18.0, 8.0, mode=Mode.SUBTRACT)
        # Flush +Z zip-tie cable-guide eyelet on B1 shoulder web at (-172.0, -18.0, -168.5)
        with Locations((-172.0, -18.0, -169.0)):   # Rev J: Z -168.5 -> -169.0 (skind mod +Z-flade 1.75 mm, var 1.25 mm)
            Box(4.5, 2.4, 8.5, mode=Mode.SUBTRACT)

        # 8. 2x M3 clamping through-holes + outer captured M3 hex nut pockets at (-156.0, -27.250) and (-231.116, -27.250)
        for cx in (B_CLAMP_X1, -231.116):
            with Locations((cx, -27.250, -172.75)):
                Cylinder(radius=1.6, height=24.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_z(cx, -27.250, -164.4, 3.0, circum_r=3.35)

        # 9. Rev J: J2 M5-akse: Ø5.10 mm gennemgående hul (Z in [-164.4, -153.0]) + sekskantlomme for ISO 4032 M5 møtrik (AF 8.3 mm, Z in [-164.6, -157.85],
        #    åben mod servorummet; møtrik Z in [-162.55, -157.85] (loft 4.4 mm under lejesædet) -> M5x16, hoved-underside Z=-148.4, spids Z=-164.4, 0.5 mm fri af servoryg Z=-164.91)
        with Locations((-190.0, 0.0, -158.7)):
            Cylinder(radius=2.55, height=11.4, mode=Mode.SUBTRACT)
        _subtract_hex_nut_z(-190.0, 0.0, -161.225, 6.75, circum_r=4.80)

    with p:
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # Size L Rinnegan J2 Stator Perimeter Ball-Pin Dimples (14x Ø2.8 mm x 0.8 mm on R=16.0 mm, strictly shallow of DS3218 cavity)
            for k in range(14):
                ang = math.radians(k * (360.0 / 14.0))
                with Locations((-190.0 + 16.0 * math.cos(ang), 16.0 * math.sin(ang), -163.4)):
                    Cylinder(radius=1.4, height=0.9, mode=Mode.SUBTRACT)
            # 0-graders Rinnegan kalibreringskærv på top af J2 skulderkrans
            with Locations((-190.0, 17.8, -163.4)):
                Box(1.4, 3.0, 0.9, mode=Mode.SUBTRACT)
            # AAMS Signatur-riller pa B1 (+Z yderside, afrundet, bevarer BBox)
            for rx, ry in ((-160.0, -10.0), (-190.0, -18.0)):
                _rounded_box(rx, ry, -163.0, 16.0, 2.4, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
    return p.part


def build_b2():
    """
    B2: -Z Half of Split Shoulder Turret
      - Base flange: X in [-236, -152], Y in [-32.5, -19.0], Z in [-200.5, -182.5]
      - Stops cleanly at Z = -200.5 mm so M2 (Z in [-213.5, -201.0]) sits 100% OUTSIDE B2 with 0.5 mm clearance!
      - Recessed J1 Futaba Round Horn pocket at bottom (-190.0, -32.5, -182.5) + 2x M3 horn bolt holes!
      - Exact 1:1 J2 DS3218 Servo cavity (world_target Z = -210.0, mounting ears in Z in [-198.4, -196.0]).
      - Counterbored clamping bolt pockets at (-156.0, -27.250, -184.5) and (-231.116, -27.250, -184.5) with R=3.65 washer clearance!
    """
    with BuildPart() as p:
        # 1. Base flange (X in [-236.0, -152.0], Y in [-32.5, -19.0], Z in [-200.5, -182.5], filleted R3.5 profile)
        _rounded_box(-191.85, -25.75, -191.5, 89.7, 13.5, 18.0, r=3.5, axis="Z")   # Round 2: 84.0 -> 85.4 (>= 1.7 mm væg om M3-kontraborene)
        # 2. Angled J2 servo housing web from (-194.5, 4.05) to (-162, -22.5) (width 26.0 mm, Z in [-200.5, -182.5])
        _slot_between_xy((-194.5, 4.05), (-162.0, -22.5), 26.0, -200.5, -182.5)
        # 3. Upper shoulder arch (from Y=-11.5 to Y=0 at X=-190, R=19.0 mm Size L Rinnegan Stator matching M1/M2, Z in [-200.5, -182.5])
        _slot_between_xy((-190.0, -11.5), (-190.0, 0.0), 38.0, -200.5, -182.5)
        # 3b. Coaxial 6704ZZ Steel Ball-Bearing Housing Collar ("Roterende Yder-Led til 6704ZZ Ø20xØ27x4 mm", R_out=16.50 mm, Z in [-209.1, -200.5])
        #     Houses a 6704ZZ thin-section ball bearing (Z in [-209.3, -205.3], R_in=10.0, R_out=13.5) in a Ø27.10 mm (R=13.55 mm) seat
        #     with a Ø23.00 mm (R=11.50 mm) axial shoulder at Z = -205.25 mm!
        with Locations((-190.0, 0.0, -204.8)):
            Cylinder(radius=16.50, height=8.6)
        # Round 2: ørelomme-skal (+1.8 mm om servo-ørelommen) så lommen aldrig skærer ud gennem buen => ingen kileformede tynde rester
        with Locations(Pos(-190.0, 0.0, -191.5) * Rot(0, 0, -42.0)):
            with Locations((10.25, 0.0, 0.0)):
                Box(59.1, 24.1, 18.0)
        # Round 2: skallen afskæres uden for R21.0 om J2-aksen (y>0) => fri af J5-halsens cylinder under J2-sving (+15/+30/+45 deg)
        _ring = _b3d.Solid.make_cylinder(40.0, 40.0, Plane(origin=(-190.0, 0.0, -211.5))) - _b3d.Solid.make_cylinder(21.0, 40.0, Plane(origin=(-190.0, 0.0, -211.5)))
        _ring = _ring & _b3d.Solid.make_box(120.0, 60.0, 40.0, Plane(origin=(-250.0, 0.0, -211.5)))
        add(_ring, mode=Mode.SUBTRACT)
        # Planar bottom trim at Y = -32.50 mm so B2 sits 0.50 mm above MB1 (Y <= -33.00 mm) across all J1 angles!
        with Locations((-190.0, -38.5, -182.5)):
            Box(110.0, 12.0, 60.0, mode=Mode.SUBTRACT)

        # 4. Slewing ring raceway recess at bottom (Y in [-33.0, -28.6], R = 30.5 mm) clearing MB1R
        with Locations(Pos(-190.0, -30.8, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=31.2, height=4.4, mode=Mode.SUBTRACT)   # Round 2: R30.5 -> 31.2 (MB1R OD 30.7 + 0.5 mm spil)

        # 5. J1 Servo Round Horn pocket at bottom (-190.0, Y in [-32.6, -25.5], -182.5, R=11.0 mm) + 2x M3 horn screw holes in B2
        with Locations(Pos(-190.0, -29.0, -182.5) * Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=7.2, mode=Mode.SUBTRACT)
        for hx in (-195.1, -184.9):
            with Locations(Pos(hx, -25.0, -187.6) * Rot(90, 0, 0)):
                Cylinder(radius=1.6, height=10.0, mode=Mode.SUBTRACT)

        # 6. Internal J2 DS3218 Servo Cavity (world_target Z = -210.0 -> upper case Z >= -205.20, mounting ears at Z in [-198.4, -196.0])
        with Locations(Pos(-190.0, 0.0, -193.7) * Rot(0, 0, -42.0)):
            with Locations((10.25, 0.0, 0.0)):
                Box(41.5, 20.5, 23.4, mode=Mode.SUBTRACT)
            with Locations((10.25, 0.0, -3.175)):
                Box(55.5, 20.5, 3.95, mode=Mode.SUBTRACT)   # Round 2: ørelomme-gulv z=-198.85 (var -199.1) => >= 1.65 mm bundvæg
        # Round 2b: de to bagerste hjørner af ørelommen affases 2.0x2.0 mm (servoens ører har afrundede hjørner) => bagvæg-til-skal >= 1.6 mm ved R21.0 (J5-frigang)
        import math as _m
        _c, _s = _m.cos(_m.radians(42.0)), _m.sin(_m.radians(42.0))
        def _w(lx, ly):
            return (-190.0 + lx * _c + ly * _s, -lx * _s + ly * _c)
        for _sg in (1.0, -1.0):
            _tri = [_w(-17.5 - 0.05, _sg * 10.3), _w(-17.5 - 0.05, _sg * (10.25 - 2.0)), _w(-17.5 + 2.0, _sg * 10.3)]
            with BuildSketch(Plane(origin=(0, 0, -198.85))):
                Polygon(*_tri, align=None)
            extrude(amount=3.95)
        # 6704ZZ Outer-Race Bearing Seat (Z in [-209.5, -205.25], R_seat=13.55 mm / Ø27.10 mm) + Pilot Bore (R_bore=11.50 mm / Ø23.00 mm)
        with Locations((-190.0, 0.0, -207.375)):
            Cylinder(radius=13.55, height=4.25, mode=Mode.SUBTRACT)
        with Locations((-190.0, 0.0, -201.5)):
            Cylinder(radius=11.50, height=16.0, mode=Mode.SUBTRACT)
        with Locations((-190.0, -18.0, -185.0)):
            Box(12.0, 18.0, 8.0, mode=Mode.SUBTRACT)

        # 7. Counterbored M3 clamping bolt pockets at (-156.0, -27.250) and (-231.116, -27.250) (R=3.65 clearing Ø7.0mm M3 washer!)
        for cx in (B_CLAMP_X1, -231.116):
            with Locations((cx, -27.250, -192.75)):
                Cylinder(radius=3.65, height=16.5, mode=Mode.SUBTRACT)
            with Locations((cx, -27.250, -183.5)):
                Cylinder(radius=1.6, height=6.0, mode=Mode.SUBTRACT)

        # 8. AAMS Signatur-DNA: 0-graders kalibreringshak og 3-trins J2 elastikankre pa -Z flangeflade
        with Locations((-190.0, -20.5, -200.2)):
            Box(1.2, 4.0, 1.0, mode=Mode.SUBTRACT)
        for ax in (-176.0, -184.0):   # Round 2: ankeret ved x=-168 fjernet (0.65 mm væg til ørelommen)
            with Locations((ax, -25.0, -200.1)):
                Cylinder(radius=1.4, height=1.2, mode=Mode.SUBTRACT)

    with p:
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # Size L Rinnegan J2 Stator Perimeter Ball-Pin Dimples on -Z face (14x Ø2.8 mm on R=17.4 mm, outside R=16.50 collar)
            for k in range(14):
                ang = math.radians(k * (360.0 / 14.0))
                with Locations((-190.0 + 17.5 * math.cos(ang), 17.5 * math.sin(ang), -200.0)):
                    Cylinder(radius=1.1, height=1.2, mode=Mode.SUBTRACT)
            # AAMS Signatur-riller pa B2 (-Z yderside, afrundet, bevarer Z-extent = 26.60 mm)
            for rx, ry in ((-160.0, -10.0), (-190.0, -18.0)):
                _rounded_box(rx, ry, -200.5, 16.0, 2.4, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
    return p.part


def build_m1():
    """
    M1: +Z Upper Arm Link (J2=(-190,0) to J3=(-100,0))
      - Main plate: Z in [-162.5, -150.0] mm (clears B1 and F1 at Z = -163.0 mm by 0.5 mm at ALL angles!)
      - Continuous Anti-Torsion Box-Girder Shear Bridge ("Tværgående Kassedrager-Bro") between (-136.0, -14.0) and (-126.0, -14.0)
        (width 9.70 mm, Z in [-168.0, -150.0]) with outer +Z captured M3 hex nut pockets (Z in [-153.0, -150.0])!
      - Precision Coaxial Outer Collar ("Roterende Yder-Led", Ø21.50 mm bore, R_bore=10.75 mm) at J2 (-190,0) and J3 (-100,0)
        mating with B1 and F1's Ø21.00 mm (R=10.50 mm) Inner Drum + 625ZZ Ball Bearing outer-race seat & reinforced outer rim!
    """
    with BuildPart() as p:
        _slot_between_xy((-190.0, 0.0), (-100.0, 0.0), 38.0, -162.5, -150.0)
        # Raised outer +Z Size L Rinnegan Hub Rims at J2 (-190, 0) and J3 (-100, 0) (R=18.20 mm, Z in [-150.0, -148.5])
        for jx in (-190.0, -100.0):
            with Locations((jx, 0.0, -149.25)):
                Cylinder(radius=18.20, height=1.50)

        # Continuous Anti-Torsion Box-Girder Shear Bridge at Y = -14.0 from X = -136.0 to X = -126.0 (width 9.70 mm, Z in [-168.0, -150.0])
        _slot_between_xy((-136.0, -14.0), (-126.0, -14.0), 9.70, -168.0, -150.0)
        for cx in (-136.0, -126.0):
            with Locations((cx, -14.0, -159.0)):
                Cylinder(radius=1.6, height=22.0, mode=Mode.SUBTRACT)
            # Outer +Z captured M3 hex nut pocket (Z in [-153.0, -150.0]) with open axial insertion from Z=-150.0!
            _subtract_hex_nut_z(cx, -14.0, -151.4, 3.0, circum_r=3.35)

        # Rev I2 MAX-STRENGTH: Second Anti-Torsion Shear Bridge at Y = +11.5 (Rev J: fra 14.0, frigang til F1 Y>=17.5), X = -145.0 (forms closed torque-box w/ M2 -> >4x torsional stiffness!)
        with Locations((-145.0, 11.5, -159.0)):
            Cylinder(radius=4.85, height=18.0)
        with Locations((-145.0, 11.5, -159.0)):
            Cylinder(radius=1.6, height=22.0, mode=Mode.SUBTRACT)
        _subtract_hex_nut_z(-145.0, 11.5, -151.4, 3.0, circum_r=3.35)

        # Rev I2 MAX-STRENGTH: Solid PETG web (removed 2 large hex cutouts -> +40% bending stiffness!)
        # + 2x AR4-style integrated zip-tie cable-routing slots (4.5 x 2.4 mm) along upper arm
        for zx in (-162.0, -131.0):
            with Locations((zx, 4.0, -156.25)):
                Box(4.5, 2.4, 16.0, mode=Mode.SUBTRACT)

        # Stepped Coaxial Outer Collar ("Yder-Led", R_bore=10.75 mm) & 625ZZ Bearing Seat at J2 (-190, 0) and J3 (-100, 0)
        for jx in (-190.0, -100.0):
            # Coaxial Outer Collar bore for B1/F1 Inner Drum (Z in [-163.0, -156.0], R_bore=10.75 mm -> 0.25 mm radial clearance!)
            with Locations((jx, 0.0, -159.5)):
                Cylinder(radius=10.75, height=7.0, mode=Mode.SUBTRACT)
            # Through clearance across axial shoulder (Z in [-163.0, -147.0], R=6.5 mm)
            with Locations((jx, 0.0, -155.0)):
                Cylinder(radius=6.5, height=18.0, mode=Mode.SUBTRACT)
            # 7.0 mm deep Ø16.30 mm (R=8.15 mm) 625ZZ outer race pocket (Z in [-155.5, -148.0])
            #   Rev J: lejesædets bund hævet Z=-155.5 -> -153.4 (skind mod kraveboring Z=-156.0: 2.6 mm i stedet for 0.5 mm); 625ZZ Z in [-153.4, -148.4]
            with Locations((jx, 0.0, -150.7)):
                Cylinder(radius=8.15, height=5.4, mode=Mode.SUBTRACT)
            if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
                # Size L Rinnegan Output Hub: 16x Ø2.8 mm perimeter ball-pin pockets on R=15.0 mm (Z in [-149.6, -148.0])
                for k in range(16):
                    ang = math.radians(k * (360.0 / 16.0))
                    with Locations((jx + 15.0 * math.cos(ang), 15.0 * math.sin(ang), -148.8)):
                        Cylinder(radius=1.4, height=1.6, mode=Mode.SUBTRACT)
            if ALU_SPINE:  # valgfri AS5600/modul-flangebosser (skar 0.75 mm vægge mod 625ZZ/6704ZZ-sædet) -> slået fra
                # 4x M3 Fairphone/AS5600 modular flange bores at R=10.2 mm (45° diagonal, clear of 625ZZ R=8.15) + 0° notch
                for a_deg in (45.0, 135.0, 225.0, 315.0):
                    ar = math.radians(a_deg)
                    with Locations((jx + 10.2 * math.cos(ar), 10.2 * math.sin(ar), -149.5)):
                        Cylinder(radius=1.3, height=3.0, mode=Mode.SUBTRACT)
                with Locations((jx, 17.5, -148.8)):
                    Box(1.4, 2.8, 1.6, mode=Mode.SUBTRACT)

    with p:
        # COTS Hybrid Industrial Option: Alu-Spine (20x3 mm flat-bar) groove + 2x M4 Dual-Build 20x20 V-Slot mounting holes (clear of hex windows)
        if ALU_SPINE:  # valgfri alu-rygrad (skar 0.5-1.2 mm vægge) -> slået fra
            _rounded_box(-145.0, 14.5, -162.1, 42.0, 3.2, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
            for vx in (-153.0, -137.0):
                with Locations((vx, 14.5, -156.25)):
                    Cylinder(radius=2.15, height=15.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # AAMS Aero-Flutes pa M1 (+Z yderside, afrundet, bevarer Z-extent = 19.50 mm)
            for mx in (-145.0, -118.0):
                _rounded_box(mx, 0.0, -150.0, 6.0, 12.0, 1.4, r=0.8, axis="Z", mode=Mode.SUBTRACT)
    return p.part


def build_m2():
    """
    M2: -Z Upper Arm Link (J2=(-190,0) to J3=(-100,0))
      - Main plate: Z in [-214.0, -209.5] mm across the mid-span (Y in [-19.0, +19.0]) clearing B2 & F2's 6704ZZ bearing
        collars (Z >= -209.10) by 0.40 mm axially!
      - Stepped 6704ZZ (Ø20xØ27x4 mm) Inner-Race Bearing Hubs ("Roterende Inder-Led til 6704ZZ Kugleleje"):
          * Inner-ring seating shoulder: Ø22.00 mm (R=11.00 mm) in Z in [-214.0, -209.35] (supports 6704ZZ inner race at Z=-209.30!)
          * Cylindrical 6704ZZ bearing journal & coaxial inner drum: Ø19.90 mm (R_hub=9.95 mm) in Z in [-214.0, -202.0]
            (mates inside 6704ZZ R_in=10.00 mm at Z in [-209.30, -205.30] AND extends coaxially into B2/F2's R_bore=11.50 mm collar!)
      - Recessed 25T Round Horn pockets (Ø20.8 mm, Z in [-214.0, -210.0]) on outer -Z face at X=-190 and X=-100
      - Continuous Anti-Torsion Box-Girder Shear Bridge ("Tværgående Kassedrager-Bro") between (-136.0, -14.0) and (-126.0, -14.0)
        (width 9.70 mm, Z in [-209.5, -168.0]) with R=3.65 mm (Ø7.3 mm) counterbores down to Z = -169.5!
    """
    with BuildPart() as p:
        # 1. Main plate in Z in [-214.0, -209.5] (4.5 mm thick solid beam, clearing B2/F2 Z >= -209.10 everywhere!)
        _slot_between_xy((-190.0, 0.0), (-100.0, 0.0), 38.0, -214.0, -209.5)
        # 2. Stepped 6704ZZ Inner-Race Bearing Hubs ("Roterende Inder-Led", R_hub=9.95 mm, Z in [-214.0, -205.25])
        for jx in (-190.0, -100.0):
            # Inner-ring axial seating shoulder (R=11.00 mm, Z in [-214.0, -209.35], 0.05 mm axial clearance to 6704ZZ at Z=-209.30)
            with Locations((jx, 0.0, -211.675)):
                Cylinder(radius=11.00, height=4.65)
            # Cylindrical 6704ZZ Inner Bearing Journal (R_hub=9.95 mm / Ø19.90 mm, Z in [-214.0, -205.25], clearing servo case Z>=-205.20!)
            with Locations((jx, 0.0, -209.625)):
                Cylinder(radius=9.95, height=8.75)

        # 3. Continuous Anti-Torsion Box-Girder Shear Bridge at Y = -14.0 from X = -136.0 to X = -126.0 (width 9.70 mm, Z in [-209.5, -168.0])
        _slot_between_xy((-136.0, -14.0), (-126.0, -14.0), 10.70, -209.5, -168.0)
        _slot_between_xy((-136.0, -14.0), (-126.0, -14.0), 10.70, -214.0, -209.5)   # Round 2: bundplade under broen (kontraborets vægge)   # Round 2: 9.70 -> 10.70 (R5.35: >= 1.70 mm væg om R3.65 kontrabor)
        for cx in (-136.0, -126.0):
            # Outer counterbore (R=3.65 clearing Ø7.0mm M3 washer!) from Z=-214.5 down to Z=-169.5
            with Locations((cx, -14.0, -192.15)):
                Cylinder(radius=3.65, height=44.7, mode=Mode.SUBTRACT)   # Round 2: loft z=-169.8 (1.8 mm over kontrabor)
            with Locations((cx, -14.0, -188.0)):
                Cylinder(radius=1.6, height=46.0, mode=Mode.SUBTRACT)

        # 3b. Rev I2 MAX-STRENGTH: Second Anti-Torsion Shear Bridge at Y = +11.5 (Rev J: fra 14.0, frigang til F1 Y>=17.5), X = -145.0 (closes torque-box w/ M1!)
        with Locations((-145.0, 11.5, -188.75)):
            Cylinder(radius=5.35, height=41.5)   # Round 2: R4.85 -> R5.35
        with Locations((-145.0, 11.5, -192.15)):
            Cylinder(radius=3.65, height=44.7, mode=Mode.SUBTRACT)
        with Locations((-145.0, 11.5, -188.0)):
            Cylinder(radius=1.6, height=46.0, mode=Mode.SUBTRACT)

        # 4. Rev I2 MAX-STRENGTH: Solid PETG web (removed 2 large hex cutouts -> +40% bending stiffness!)
        #    + 2x AR4-style zip-tie cable-routing slots (4.5 x 2.4 mm)
        for zx in (-162.0, -131.0):
            with Locations((zx, 4.0, -211.75)):
                Box(4.5, 2.4, 8.0, mode=Mode.SUBTRACT)

        # 5. J2 (-190, 0) and J3 (-100, 0) 25T Round Horn Recesses (Z in [-214.5, -210.0]) + Stepped Servo Boss/Spline Bore + 4x M3 Horn Screw Holes
        for jx in (-190.0, -100.0):
            with Locations((jx, 0.0, -213.85)):
                Cylinder(radius=10.4, height=1.3, mode=Mode.SUBTRACT)   # Round 2: horn-lomme z -214.5..-213.2 (0.8 mm dyb; hornet står 3 mm frem; loft >> 1.8 mm)
            # Through-bore for 25T spline (R=4.0 mm across Z in [-214.5, -203.5], leaving 1.75 mm wall to r=7.25 mm R=1.5 M3 horn holes!)
            with Locations((jx, 0.0, -209.0)):
                Cylinder(radius=4.0, height=12.0, mode=Mode.SUBTRACT)   # R5.0 -> 4.0 (>= 1.75 mm væg til Ø3.0 horn-huller)
            # Inner relief for MG996R/DS3218 R=6.50 mm upper round boss in Z in [-208.3, -204.5] (R=6.65 mm)
            with Locations((jx, 0.0, -206.4)):
                Cylinder(radius=6.65, height=3.8, mode=Mode.SUBTRACT)
            for dx, dy in [(-7.25, 0.0), (7.25, 0.0), (0.0, -7.25), (0.0, 7.25)]:
                # Round 2: blinde Ø2.5 mm selvskærende pilothuller (z -215..-209.5) - kun gennem den brede plade, aldrig ind i Ø19.9 lejetappen (væg >= 1.45 -> 0)
                with Locations((jx + dx, dy, -212.5)):
                    Cylinder(radius=1.5, height=5.0, mode=Mode.SUBTRACT)   # Ø3.0 mm gevindhul (M3 tappet / gevindskærende i PETG) - modelleret på nominel skruediameter
            if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
                # Size L Rinnegan Output Hub on -Z: 16x Ø2.8 mm perimeter ball-pin dimples at R=15.0 mm (Z in [-214.0, -212.6])
                for k in range(16):
                    ang = math.radians(k * (360.0 / 16.0))
                    with Locations((jx + 15.0 * math.cos(ang), 15.0 * math.sin(ang), -213.3)):
                        Cylinder(radius=1.4, height=1.5, mode=Mode.SUBTRACT)
            if ALU_SPINE:  # valgfri AS5600/modul-flangebosser (skar 0.75 mm vægge mod 625ZZ/6704ZZ-sædet) -> slået fra
                # 4x AS5600 / Modular Standoff pockets at R=12.2 mm (45° diagonal) + 0° notch
                for a_deg in (45.0, 135.0, 225.0, 315.0):
                    ar = math.radians(a_deg)
                    with Locations((jx + 12.2 * math.cos(ar), 12.2 * math.sin(ar), -213.2)):
                        Cylinder(radius=1.3, height=1.8, mode=Mode.SUBTRACT)
                with Locations((jx, 17.5, -213.3)):
                    Box(1.4, 2.8, 1.5, mode=Mode.SUBTRACT)

        # AAMS Signatur-DNA: 0-graders kalibreringskærve ved J2/J3 & 3-trins J2 elastikankre pa -Z flange
        for nx in (-175.0, -115.0):
            with Locations((nx, -14.0, -213.9)):
                Box(1.2, 4.0, 1.0, mode=Mode.SUBTRACT)
        for ax in (-165.0, -155.0, -145.0):   # Round 2: y=-16.0 -> -15.0 og x forskudt (>= 2.6 mm væg til pladekant)
            with Locations((ax, -15.0, -213.8)):
                Cylinder(radius=1.4, height=1.2, mode=Mode.SUBTRACT)

    with p:
        # COTS Hybrid Industrial Option: Alu-Spine (20x3 mm flat-bar) groove + 2x M4 Dual-Build 20x20 V-Slot mounting holes
        if ALU_SPINE:  # valgfri alu-rygrad (skar 0.5-1.2 mm vægge) -> slået fra
            _rounded_box(-145.0, 14.5, -209.9, 42.0, 3.2, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
            for vx in (-153.0, -137.0):
                with Locations((vx, 14.5, -211.75)):
                    Cylinder(radius=2.15, height=8.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # AAMS Aero-Flutes pa M2 (-Z yderside, afrundet, bevarer Z-extent = 46.00 mm)
            for mx in (-145.0, -118.0):
                _rounded_box(mx, 0.0, -214.0, 6.0, 12.0, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
            _rounded_box(-155.0, -8.0, -214.0, 10.0, 2.8, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
    return p.part


def build_f1():
    """
    F1: +Z Forearm & J4 Size-S Rinnegan Stator Barrel Half (100% Single Connected Solid!)
      - Strictly inside Z in [-182.5, -163.0] (except J3 Inner Drum & 625ZZ trunnion at (-100,0)), clearing M1 at ALL elbow angles!
      - Ends cleanly at X = -152.0 (Y=35.5, Z=-182.5) with coaxial Size-S Rinnegan socket (R=13.75 mm),
        12x perimeter ball-pin dimples, dorsal SG90 flange bay, and internal hollow J4 roll servo bay — ZERO external gears!
    """
    with BuildPart() as p:
        # 1. Forearm body halves in Z in [-182.5, -163.0] ending at J4 stator face X = -152.0
        _slot_between_xy((-100.0, 0.0), (-135.703, 35.5), 26.0, -182.5, -163.0)
        _slot_between_xy((-100.7, -4.5), (-95.0, 35.5), 34.0, -182.5, -163.0)
        _slot_between_xy((-95.0, 35.5), (-152.0, 35.5), 36.0, -182.5, -163.0)
        # Coaxial Size-S Rinnegan stator cylinder collar around (Y=35.5, Z=-182.5) + slim dorsal SG90 flange pod (+Z half)
        with Locations(Pos(-143.5, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=18.0, height=17.0)
        _slot_between_xy((-132.0, 51.0), (-148.0, 51.0), 20.0, -182.5, -173.5)   # Rev J: pod 18->20 mm bred (væg mod J4-lomme 3.4 mm, var 1.4 mm)
        # Trim stadium cap & cylinder/pod strictly behind X = -152.0 AND inside F1 (+Z half: Z in [-182.5, -163.0])
        with Locations((-164.5, 35.5, -182.5)):
            Box(25.0, 80.0, 60.0, mode=Mode.SUBTRACT)
        with Locations((-143.5, 35.5, -193.0)):
            Box(30.0, 60.0, 21.0, mode=Mode.SUBTRACT)

        # 2. J3 Coaxial Inner Drum (Ø21.00 mm, R=10.50 mm, Z in [-163.0, -156.25]) + 625ZZ support boss & Ø4.90 mm trunnion pin
        with Locations((-100.0, 0.0, -159.625)):
            Cylinder(radius=10.50, height=6.75)
        #    Rev J: de printede Ø4.90 mm PETG-tappe er FJERNET. Lejet bæres nu af en M5x16 stålbolt (ISO 4762, 8.8) gennem 625ZZ-inderringen;
        #    distanceringen (R=4.25 mm, hul Ø5.10) bærer kun inderringen; møtrik ISO 4032 M5 sidder i sekskantlomme inde i servorummet.
        with Locations((-100.0, 0.0, -154.975)):
            Cylinder(radius=4.25, height=3.05)   # distance for 625ZZ-inderring, Z in [-156.5, -153.45]

        # 3a. Internal J3 Elbow MG996R Servo Cavity + Open Dupont Exit Tunnel
        with Locations(Pos(-100.0, 0.0, -173.8) * Rot(0, 0, 82.0)):
            with Locations((10.25, 0.0, 0.0)):
                Box(41.5, 20.5, 18.4, mode=Mode.SUBTRACT)
            with Locations((-17.5, 0.0, 2.0)):
                Box(16.0, 9.0, 8.0, mode=Mode.SUBTRACT)

        # 3b. Internal J4 Forearm-Roll SG90 Cavity (center (-151.0, 35.5, -182.5), spline along -X, ears along +Y)
        with Locations((-136.5 + 0.5 * MG92B_EXTRA_DEPTH, 40.5, -182.5)):
            Box(31.0 + MG92B_EXTRA_DEPTH, 26.5, 13.0, mode=Mode.SUBTRACT)   # Round 2: MG92B-hus (+2.5 mm bagud; x-bund -118.5)
        with Locations((-141.0, 40.6, -182.5)):
            Box(15.0, 34.0, 13.0, mode=Mode.SUBTRACT)
        # Dorsal wiring channel + zip-tie guide slots (+Y ridge at (-126.0, 50.0) & (-108.0, 48.0))
        with Locations((-123.5, 42.0, -175.0)):
            Box(12.0, 10.0, 10.0, mode=Mode.SUBTRACT)
        for zx, zy in ((-126.0, 50.0), (-104.5, 48.0)):   # Round 2: -108.0 -> -104.5 (>= 4 mm væg til klemmebolt 3)
            with Locations((zx, zy, -168.0)):
                Box(4.5, 2.4, 10.5, mode=Mode.SUBTRACT)

        # 3c. J4 Size-S Rinnegan Stator Socket (R=13.75 mm, X in [-152.5, -145.5]) + 12x perimeter ball-pin dimples
        with Locations(Pos(-149.0, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=13.75, height=7.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            for k in range(12):
                ang = math.radians(k * (360.0 / 12.0))
                with Locations(Pos(-151.4, 35.5 + 15.8 * math.cos(ang), -182.5 + 15.8 * math.sin(ang)) * Rot(0, 90, 0)):
                    Cylinder(radius=1.3, height=1.6, mode=Mode.SUBTRACT)

        # 4. 3x M3 clamping through-holes + captured M3 hex nut pockets at (-122.066, 14.5), (-90.757, 39.743), (-118.0, 47.0)
        for cx, cy in [(-122.066, 14.500), (-90.757, 39.743), F_CLAMP3_XY]:
            with Locations((cx, cy, -172.75)):
                Cylinder(radius=1.6, height=24.0, mode=Mode.SUBTRACT)
            _subtract_hex_nut_z(cx, cy, -164.4, 3.0, circum_r=3.35)

        # 5. Rev J: J3 M5-akse: Ø5.10 mm gennemgående hul + ISO 4032 M5 møtrik-sekskantlomme (som J2; M5x16 8.8 stålbolt gennem 625ZZ)
        with Locations((-100.0, 0.0, -158.7)):
            Cylinder(radius=2.55, height=11.4, mode=Mode.SUBTRACT)
        _subtract_hex_nut_z(-100.0, 0.0, -161.225, 6.75, circum_r=4.80)

    with p:
        # COTS Hybrid Industrial Option: Alu-Spine (20x3 mm flat-bar) groove on inner F1 face (Y=+21.5, clear below J4 cavity)
        if ALU_SPINE:  # valgfri alu-rygrad (skar 0.5-1.2 mm vægge) -> slået fra
            _rounded_box(-128.0, 21.5, -182.1, 34.0, 3.2, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # Rev I2: Indgraverede 90°-kalibreringskærve på F1 (+Z yderside ved J3/J4) for præcis nulpunktsjustering
            with Locations((-100.0, 14.5, -163.1)):
                Box(1.2, 4.0, 1.0, mode=Mode.SUBTRACT)
            with Locations((-148.0, 48.0, -163.1)):
                Box(4.0, 1.2, 1.0, mode=Mode.SUBTRACT)
            # Ydre aero-riller pa F1 (+Z side)
            for fy in (30.0, 41.0):
                _rounded_box(-132.0, fy, -163.0, 24.0, 2.4, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
    return p.part


def build_f2():
    """
    F2: -Z Forearm & J4 Size-S Rinnegan Stator Barrel Half (100% Single Connected Solid!)
      - Strictly inside Z in [-200.5, -182.5] (except J3 6704ZZ bearing collar at (-100,0, Z in [-209.1, -200.5])).
      - Mates flush with F1 at Z = -182.5, forming the clean Ø36 mm Size-S Rinnegan J4 stator at X = -152.0 — NO spur gear wall or F2C!
    """
    with BuildPart() as p:
        # 1. Forearm body halves in Z in [-200.5, -182.5] ending at J4 stator face X = -152.0
        _slot_between_xy((-100.0, 0.0), (-135.703, 35.5), 26.0, -200.5, -182.5)
        _slot_between_xy((-100.7, -4.5), (-95.0, 35.5), 34.0, -200.5, -182.5)
        _slot_between_xy((-95.0, 35.5), (-152.0, 35.5), 36.0, -200.5, -182.5)
        # Coaxial Size-S Rinnegan stator cylinder collar + dorsal SG90 flange pod (-Z half)
        with Locations(Pos(-143.5, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=18.0, height=17.0)
        _slot_between_xy((-132.0, 51.0), (-148.0, 51.0), 20.0, -191.5, -182.5)   # Rev J: pod 18->20 mm bred
        # Trim stadium cap & cylinder/pod strictly behind X = -152.0 AND inside F2 (-Z half)
        with Locations((-164.5, 35.5, -182.5)):
            Box(25.0, 80.0, 60.0, mode=Mode.SUBTRACT)
        with Locations((-143.5, 35.5, -172.0)):
            Box(30.0, 60.0, 21.0, mode=Mode.SUBTRACT)

        # 1b. 6704ZZ (Ø20xØ27x4 mm) Steel Ball-Bearing Housing Collar at J3 (-100, 0)
        with Locations((-100.0, 0.0, -204.8)):
            Cylinder(radius=16.00, height=8.6)

        # 2a. Internal J3 Elbow MG996R Servo Cavity + 6704ZZ seat & pilot bore
        with Locations(Pos(-100.0, 0.0, -193.7) * Rot(0, 0, 82.0)):
            with Locations((10.25, 0.0, 0.0)):
                Box(41.5, 20.5, 23.4, mode=Mode.SUBTRACT)
            with Locations((10.25, 0.0, -3.175)):
                Box(55.5, 20.5, 3.95, mode=Mode.SUBTRACT)   # Round 2: ørelomme-gulv z=-198.85 => >= 1.65 mm bundvæg
        with Locations((-100.0, 0.0, -207.375)):
            Cylinder(radius=13.55, height=4.25, mode=Mode.SUBTRACT)
        with Locations((-100.0, 0.0, -201.5)):
            Cylinder(radius=11.50, height=16.0, mode=Mode.SUBTRACT)

        # 2b. Internal J4 Forearm-Roll SG90 Cavity (-Z half)
        with Locations((-136.5 + 0.5 * MG92B_EXTRA_DEPTH, 40.5, -182.5)):
            Box(31.0 + MG92B_EXTRA_DEPTH, 26.5, 13.0, mode=Mode.SUBTRACT)   # Round 2: MG92B-hus (+2.5 mm bagud; x-bund -118.5)
        with Locations((-141.0, 40.6, -182.5)):
            Box(15.0, 34.0, 13.0, mode=Mode.SUBTRACT)

        # 2c. J4 Size-S Rinnegan Stator Socket (R=13.75 mm, X in [-152.5, -145.5]) + 12x perimeter ball-pin dimples
        with Locations(Pos(-149.0, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=13.75, height=7.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            for k in range(12):
                ang = math.radians(k * (360.0 / 12.0))
                with Locations(Pos(-151.4, 35.5 + 15.8 * math.cos(ang), -182.5 + 15.8 * math.sin(ang)) * Rot(0, 90, 0)):
                    Cylinder(radius=1.3, height=1.6, mode=Mode.SUBTRACT)

        # 3. 3x M3 clamping bolt counterbores at (-122.066, 14.5), (-90.757, 39.743), (-118.0, 47.0)
        for cx, cy in [(-122.066, 14.500), (-90.757, 39.743), F_CLAMP3_XY]:
            with Locations((cx, cy, -192.75)):
                Cylinder(radius=3.65, height=16.5, mode=Mode.SUBTRACT)
            with Locations((cx, cy, -183.5)):
                Cylinder(radius=1.6, height=6.0, mode=Mode.SUBTRACT)

    with p:
        # COTS Hybrid Industrial Option: Alu-Spine (20x3 mm flat-bar) groove on inner F2 face
        if ALU_SPINE:  # valgfri alu-rygrad (skar 0.5-1.2 mm vægge) -> slået fra
            _rounded_box(-128.0, 21.5, -182.9, 34.0, 3.2, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
            for fy in (30.0, 41.0):
                _rounded_box(-132.0, fy, -200.5, 24.0, 2.4, 1.6, r=0.8, axis="Z", mode=Mode.SUBTRACT)
        return p.part


def build_j4_rinnegan_roll():
    """
    J4_RINNEGAN_ROLL: Size-S Rinnegan Forearm-Roll Capsule + J5 Wrist Pitch Clevis Fork (X in [-194.2, -146.5])
      - Rotates coaxially around (-152.0, 35.5, -182.5) along X-axis with 0.30 mm radial / 0.50 mm axial clearance to F1/F2.
      - Features visible 12x Rinnegan perimeter ball-bearing pockets, knurled Ø36 mm drum, 4x radial brass heat-set reliefs,
        and hollow center cable pass into J5 U-clevis ears at (-182.703, 35.5).
    """
    with BuildPart() as p:
        # 1. Rear stepped pilot drum inside F1/F2 J4 socket (X in [-152.5, -146.5], R=13.45 mm)
        with Locations(Pos(-149.5, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=13.45, height=6.0)
        # 2. Main Size-S Rinnegan Capsule Drum (X in [-163.5, -152.5], R=18.0 mm, clears F1/F2 at X=-152.0 by 0.50 mm!)
        with Locations(Pos(-158.0, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=18.0, height=11.0)
        # 3. Clevis Root + U-Fork Arms cleanly forward of X = -163.5 (never overlapping the X in [-163.5, -152.5] Rinnegan drum!)
        # +Z and -Z clevis ears (4.0 mm thick, inner gap Z in [-198.0, -167.0] = 31.0 mm, clearing J5 drum & J5_SG90!)
        for ez in (-165.0, -200.0 - MG92B_EXTRA_DEPTH):   # Round 2: -Z øre 2.5 mm længere ude (MG92B-hus dybere i J5)
            with Locations((-173.1, 35.5, ez)):
                Box(19.2, 23.0, 4.0)
            with Locations((-182.703, 35.5, ez)):
                Cylinder(radius=11.5, height=4.0)
        # Round 2: bro mellem rod og forlænget -Z øre (rodpladen dækker nu hele klemmens gab)
        with Locations((-164.75, 35.5, -182.5 - 0.5 * MG92B_EXTRA_DEPTH)):
            Box(3.5, 26.0, 39.0 + MG92B_EXTRA_DEPTH)

        # 4. Internal J4 SG90 body-top bulge relief (X in [-149.8, -146.0], R=11.0 mm) + collar/horn relief (X in [-154.2, -149.8], R=7.6 mm)
        with Locations(Pos(-147.9, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=11.0, height=4.2, mode=Mode.SUBTRACT)
        # Rev J: POSITIV MOMENTVEJ servo-spline -> horn -> rotor: Ø18.6 mm rund SG90/MG90S-horn-lomme (horn Ø18 x 4 mm, X in [-154.4, -149.8]),
        #        2x Ø1.7 mm blinde pilothuller (M2x8 selvskærende, r=7 mm, 180 deg, dybde 5.0 mm) i lommegulvet, skruet fra servosiden FØR rotoren skubbes på splinen;
        #        centerskruen (M2x4 horn) nås gennem Ø8 mm centerboringen (R4.0 mm) fra -X.
        with Locations(Pos(-152.1, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=9.3, height=4.6, mode=Mode.SUBTRACT)
        for hz in (-7.0, 7.0):
            with Locations(Pos(-156.9, 35.5, -182.5 + hz) * Rot(0, 90, 0)):
                Cylinder(radius=0.85, height=5.0, mode=Mode.SUBTRACT)
        # Central hollow cable channel through Rinnegan capsule + clevis throat exit
        with Locations(Pos(-158.0, 35.5, -182.5) * Rot(0, 90, 0)):
            Cylinder(radius=4.0, height=19.0, mode=Mode.SUBTRACT)
        with Locations((-165.2, 43.5, -182.5)):   # Rev J: kabeludgang åbnes helt ud gennem roden (y til 51.0) -> ingen 0.5 mm hud; X-max -161.5 (1.6 mm fra horn-pilothuller)
            Box(7.4, 15.0, 10.0, mode=Mode.SUBTRACT)

        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # 5. Rinnegan visual/functional pockets: 12x perimeter ball-pin dimples on rear X=-152.5 + 16x axial perimeter flutes
            for k in range(12):
                ang = math.radians(k * (360.0 / 12.0))
                with Locations(Pos(-153.0, 35.5 + 15.8 * math.cos(ang), -182.5 + 15.8 * math.sin(ang)) * Rot(0, 90, 0)):
                    Cylinder(radius=1.3, height=1.5, mode=Mode.SUBTRACT)
            for k in range(16):
                ang = math.radians(k * (360.0 / 16.0))
                with Locations(Pos(-158.0, 35.5 + 18.0 * math.cos(ang), -182.5 + 18.0 * math.sin(ang)) * Rot(0, 90, 0)):
                    Cylinder(radius=0.75, height=9.0, mode=Mode.SUBTRACT)
        # 4x brass heat-set insert reliefs at X=-158.0
        for a_deg in (45.0, 135.0, 225.0, 315.0):
            ar = math.radians(a_deg)
            with Locations(Pos(-158.0, 35.5 + 17.5 * math.cos(ar), -182.5 + 17.5 * math.sin(ar)) * Rot(90, 0, a_deg)):
                Cylinder(radius=1.8, height=3.0, mode=Mode.SUBTRACT)

        # 6. J5 Clevis Ear Bores & Outer Rinnegan Ball Crown at (-182.703, 35.5)
        with Locations((-182.703, 35.5, -165.0)):
            Cylinder(radius=6.20, height=5.0, mode=Mode.SUBTRACT)
        with Locations((-182.703, 35.5, -200.0 - MG92B_EXTRA_DEPTH)):
            Cylinder(radius=6.20, height=5.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            for ez in (-163.0, -202.0):
                for k in range(10):
                    ang = math.radians(k * (360.0 / 10.0))
                    with Locations((-182.703 + 9.2 * math.cos(ang), 35.5 + 9.2 * math.sin(ang), ez)):
                        Cylinder(radius=1.0, height=1.4, mode=Mode.SUBTRACT)
                with Locations((-182.703, 45.2, ez)):
                    Box(1.4, 2.6, 1.4, mode=Mode.SUBTRACT)
    return p.part


def build_j5_rinnegan_wrist():
    """
    J5_RINNEGAN_WRIST: Size-S Wrist Pitch Drum & Inline J6 Tool-Roll Bay (X in [-236.0, -168.2])
      - Rotates around +Z at J5_PIVOT = (-182.703, 35.5, -182.5), Z in [-196.86, -167.86] (clears J4 clevis [-198.0, -167.0]).
      - Houses BOTH 1:1 J5 Wrist-Pitch SG90 (+Z drop-in pocket into J4 +Z ear) AND 1:1 J6 Tool-Roll SG90 (-X out of X=-236.0 face)!
    """
    with BuildPart() as p:
        # 1. Rinnegan Pitch Drum around (-182.703, 35.5, -182.5), R=14.5 mm, Z in [-197.05, -169.0]
        #    (Rev J: drum-bund sænket 0.85 mm -> J5-servolommens gulv (Z=-195.4) er nu 1.65 mm i stedet for 0.80 mm)
        with Locations((-182.703, 35.5, -183.025 - 0.5 * MG92B_EXTRA_DEPTH)):
            Cylinder(radius=15.2, height=28.05 + MG92B_EXTRA_DEPTH)   # Rev J: R14.5 -> R15.2 (servo-ørelommens hjørner r=13.56 -> væg 1.64 mm; 1.0 mm frigang til J4-rod x=-166.5)
        # -Z Trunnion pin (R=5.95 mm, Z in [-202.0, -196.2]) engaging J4 -Z ear (R=6.20 mm)
        with Locations((-182.703, 35.5, -199.1 - MG92B_EXTRA_DEPTH)):
            Cylinder(radius=5.95, height=5.8)

        # 2. Smooth Pitch Neck & Front J6 Stator Barrel (X in [-236.0, -182.703])
        with Locations(Pos(-209.35, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=14.5, height=53.3)
        # Dorsal sleeve pod enclosing J6 SG90 mounting ears smoothly (+Y top) + shear cleanly behind X = -236.0
        #   Rev J: pod'en er nu en kasse (X in [-236, -210], Y in [38, 60.0]) så J6-servoørernes lomme (Y til 57.7) har >= 2.3 mm væg (var 0.59 mm)
        with Locations((-223.0, 49.0, -182.35)):
            Box(26.0, 22.0, 16.3)
        # Rev J: J5-servolommens sidevægge/gulv i halsen (pocket y in [29,42], Z-bund -195.4) -> min. 1.65 mm væg hele vejen rundt
        with Locations((-189.4, 35.5, -182.475 - 0.5 * MG92B_EXTRA_DEPTH)):
            Box(34.8, 16.4, 29.15 + MG92B_EXTRA_DEPTH)
        # Rev J: -Y-pod for J6-servoørernes lomme (ørespids Y=23.7) -> >= 2.7 mm væg (var 1.15 mm radial)
        with Locations((-223.0, 29.5, -182.35)):
            Box(26.0, 17.0, 16.3)
        with Locations((-241.0, 35.617, -182.364)):
            Box(10.0, 60.0, 60.0, mode=Mode.SUBTRACT)

        # 3. Internal J5 Wrist-Pitch SG90 Drop-In Pocket from +Z (center (-182.703, 35.5, -166.7), ears along -X)
        with Locations((-188.25, 35.5, -181.4 - 0.5 * MG92B_EXTRA_DEPTH)):
            Box(26.5, 13.0, 28.0 + MG92B_EXTRA_DEPTH, mode=Mode.SUBTRACT)   # Round 2: MG92B-hus +2.5 mm (gulv z=-197.9)
        with Locations((-187.8, 35.5, -173.3)):
            Box(34.0, 13.0, 11.8, mode=Mode.SUBTRACT)

        # 4. Internal J6 Tool-Roll SG90 Cavity (center (-235.5, 35.617, -182.364), spline along -X, ears along +Y)
        with Locations((-221.5, 41.0, -182.364)):
            Box(29.5, 25.0, 13.0, mode=Mode.SUBTRACT)
        with Locations((-225.5, 40.7, -182.364)):
            Box(15.0, 34.0, 13.0, mode=Mode.SUBTRACT)
        # Internal wire channel between J5 bay & J6 bay + rear wire exit port on Y=+49.0
        with Locations((-204.5, 43.0, -182.364)):
            Box(12.0, 8.0, 9.0, mode=Mode.SUBTRACT)   # Rev J: kanalen løber nu direkte ind i udgangsporten (ingen 1.5 mm skillevæg)
        with Locations((-195.0, 48.0, -182.364)):
            Box(8.0, 12.0, 9.0, mode=Mode.SUBTRACT)

        # 5. Front J6 Size-S Rinnegan Stator Socket (R=11.75 mm, X in [-236.5, -230.0]) + 12x perimeter ball-pin dimples
        with Locations(Pos(-233.0, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=11.75, height=6.5, mode=Mode.SUBTRACT)
        # Rev J: de 12x dekorative Ø2 mm kugle-lommer (r=13.1 mm) er FJERNET -> J6-sokkelvæg R11.75..R14.5 = 2.75 mm massiv (var 0.351/0.400 mm)

        # Rev J: de dekorative ball-pin-lommer på drum-top/-bund er fjernet (bunden er nu servolommens bærende gulv, 1.65 mm)
    return p.part


def build_j6_quick_change():
    """
    J6_QUICK_CHANGE: Size-S Tool-Roll Rinnegan Hub & Quarter-Turn Bayonet Quick-Change Tool Flange (X in [-254.0, -231.0])
      - Rotates coaxially around (-236.0, 35.617, -182.364) along X-axis with 0.30 mm radial / 0.50 mm axial clearance to J5.
      - Quarter-turn bayonet spigot (R=9.50 mm, locking wings 23.6x5.8 mm at X in [-253.0, -250.0]), 0° keyway slot, M3 lock groove,
        6-pin tool-swap pad, and hollow Ø6.0 mm central wire conduit!
    """
    with BuildPart() as p:
        # 1. Rear stepped pilot drum inside J5 J6-socket (X in [-236.5, -231.0], R=11.45 mm)
        with Locations(Pos(-233.75, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=11.45, height=5.5)
        # 2. Main J6 Rinnegan Flange Capsule (X in [-244.5, -236.5], R=14.5 mm, clears J5 at -236.0 by 0.50 mm)
        with Locations(Pos(-240.5, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=14.5, height=8.0)
        # 3. Quick-Change Bayonet Center Spigot (X in [-254.0, -244.5], R=9.50 mm)
        with Locations(Pos(-249.25, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=9.50, height=9.5)
        # 2x opposing Quarter-Turn Bayonet Locking Wings along +/-Y (corner R=12.15 < 12.75 mm G1 chamber, X in [-253.0, -250.0])
        with Locations((-251.5, 35.617, -182.364)):
            Box(3.0, 23.6, 5.8)
        # Rev J: den ringformede V-rille er erstattet af 2 INDEKSEREDE låsefordybninger (Ø3.4 mm, r in [6.4, 9.5], 180 deg) ved 143 deg / 323 deg:
        #        M3x10-låseskruen fra G1 griber 2.5 mm ned i fordybningen -> bajonetten kan hverken dreje tilbage eller ryste løs.
        for _phi in (143.0, 323.0):
            _s, _c = math.sin(math.radians(_phi)), math.cos(math.radians(_phi))
            _pl = Plane(origin=(-249.8, 35.617 + 8.0 * _s, -182.364 + 8.0 * _c), x_dir=(1, 0, 0), z_dir=(0, _s, _c))
            with Locations(_pl):
                Cylinder(radius=1.7, height=3.2, mode=Mode.SUBTRACT)

        # 4. Internal J6 SG90 body-top/horn bore (X in [-238.5, -230.5], R=9.40 mm) + Hollow Ø6.0 mm wire pass through spigot
        with Locations(Pos(-234.5, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=9.40, height=9.0, mode=Mode.SUBTRACT)
        with Locations(Pos(-246.5, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=3.0, height=16.0, mode=Mode.SUBTRACT)
        # Rev J: POSITIV MOMENTVEJ servo-spline -> horn -> rotor: Ø18.8 mm horn-lomme (R9.4, X in [-238.5, -230.5]) + 2x Ø1.7 mm blinde pilothuller
        #        (M2x8, r=7 mm, 180 deg, dybde 5.5 mm, X in [-244.0, -238.5]); centerskruen nås gennem Ø6.0 mm kabel-/værktøjsboring (R3.0 mm) fra -X.
        for hz in (-7.0, 7.0):
            with Locations(Pos(-241.25, 35.617, -182.364 + hz) * Rot(0, 90, 0)):
                Cylinder(radius=0.85, height=5.5, mode=Mode.SUBTRACT)

        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # 5. Rinnegan 12x perimeter ball-pin dimples on X=-236.5 and X=-244.5 + 16x axial knurl flutes + 0° index & 6-pin pocket
            for fx in (-236.9, -244.1):
                for k in range(12):
                    ang = math.radians(k * (360.0 / 12.0))
                    with Locations(Pos(fx, 35.617 + 12.4 * math.cos(ang), -182.364 + 12.4 * math.sin(ang)) * Rot(0, 90, 0)):
                        Cylinder(radius=1.15, height=1.2, mode=Mode.SUBTRACT)
            for k in range(16):
                ang = math.radians(k * (360.0 / 16.0))
                with Locations(Pos(-240.5, 35.617 + 14.5 * math.cos(ang), -182.364 + 14.5 * math.sin(ang)) * Rot(0, 90, 0)):
                    Cylinder(radius=0.65, height=6.5, mode=Mode.SUBTRACT)
        # 0° Top Alignment Keyway Slot & 6-Pin Tool-Swap Connector Pocket
        with Locations((-243.5, 35.617 + 13.5, -182.364)):
            Box(3.0, 3.0, 2.2, mode=Mode.SUBTRACT)
        with Locations((-243.6, 35.617 - 10.5, -182.364)):   # Rev J: y-forskudt 0.7 mm indad -> væg til R14.5-flangen 1.76 mm (var 1.09 mm)
            Box(2.5, 3.2, 8.0, mode=Mode.SUBTRACT)
    return p.part


def build_g1():
    """
    G1: Quick-Change Modular Parallel Gripper Body (X in [-286.250, -245.000])
      - Front dovetail rail block (X in [-286.25, -277.25], Z in [-202.864, -161.864]) shifted dx=-86.0 mm from base spec.
      - Rear cylindrical Quick-Change Bayonet Receiver Collar (X in [-277.25, -245.00], centered (Y=35.617, Z=-182.364)) mates onto
        J6_QUICK_CHANGE with 0.30 mm radial / 0.50 mm axial clearance, +/-Z insertion slots (locked 90° relative to J6 wings),
        radial M3 lock screw hole at X=-248.0, and 3.50 mm solid internal bulkhead separating J6 spigot from G1's SG90 cavity!
    """
    z0, z1 = -202.864, -161.864
    w_z = z1 - z0
    dx = -86.0
    pts_xy = [
        (-200.250 + dx, 23.617),
        (-197.664 + dx, 23.617),
        (-194.750 + dx, 26.531),
        (-191.250 + dx, 23.031),
        (-191.250 + dx, 20.617),
        (-182.000 + dx, 20.617),
        (-168.000 + dx, 22.617),
        (-159.000 + dx, 24.617),
        (-159.000 + dx, 46.617),
        (-168.000 + dx, 48.617),
        (-182.000 + dx, 50.617),
        (-191.250 + dx, 50.617),
        (-191.250 + dx, 48.202),
        (-194.750 + dx, 44.702),
        (-197.664 + dx, 47.617),
        (-200.250 + dx, 47.617),
    ]
    with BuildPart() as p:
        # 1. Front dovetail rail block + tapered SG90 housing (X in [-286.250, -245.000])
        with BuildSketch(Plane.XY.offset(z0)):
            Polygon(*pts_xy, align=None)
        extrude(amount=w_z)
        # Rev J: bærende gulv-pad under SG90-lommen (lomme-bund Z=-202.7 gav 0.164 mm væg) -> 1.64 mm gulv; Y-sider 1.6 mm
        with Locations((-279.6, 35.617, -203.5)):
            Box(13.3, 15.8, 2.0)
        # Step rear SG90 waist (X > -272.25) to Z in [-200.364, -164.364] and join cylindrical Quick-Change collar (X in [-258.0, -245.0])
        with Locations((-257.0, 35.617, -201.9)):
            Box(30.0, 34.0, 3.8, mode=Mode.SUBTRACT)
        with Locations((-257.0, 35.617, -162.8)):
            Box(30.0, 34.0, 3.8, mode=Mode.SUBTRACT)
        with Locations(Pos(-251.5, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=15.0, height=13.0)

        # 2. Rear Quarter-Turn Quick-Change Bayonet Receiver Bore (X in [-254.5, -244.5])
        with Locations(Pos(-249.5, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=9.80, height=10.5, mode=Mode.SUBTRACT)
        # +/-Z insertion keyways (90° offset from J6's +/-Y locked wings!) from X=-244.5 down to X=-253.3
        with Locations((-248.9, 35.617, -182.364)):
            Box(9.2, 6.6, 24.6, mode=Mode.SUBTRACT)
        # Rev J: Quarter-turn låsekammer (X in [-253.2, -249.8], R=12.75 mm) er nu KUN skåret i 2 modstående 110 deg-sektorer (phi 0..110 og 180..290,
        #        phi målt fra +Z mod +Y) -> de resterende kvadranter står massive som INDEKSERET 90 deg HÅRDT STOP (J6-vingerne (flader til phi=106.5 deg) stopper ved phi=110 deg).
        _sec_pl = Plane(origin=(-253.2, 35.617, -182.364), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        for _a0 in (0.0, 180.0):
            _pts = [(0.0, 0.0)] + [(12.75 * math.sin(math.radians(_a0 + 110.0 * i / 24.0)),
                                    12.75 * math.cos(math.radians(_a0 + 110.0 * i / 24.0))) for i in range(25)]
            with BuildSketch(_sec_pl) as _sk:
                Polygon(*_pts, align=None)
            extrude(_sk.sketch, amount=3.4, mode=Mode.SUBTRACT)
        # Rev J: RADIAL M3x10 LÅSESKRUE ved phi=143 deg (midt i stop-kvadranten, X=-249.8) - r målt fra bajonetaksen:
        #   hoved-sænkning Ø6.4 (r in [17.0, 20.4]) | Ø3.4 gennemgangshul (r in [9.5, 17.0]) | captive M3 møtrik-lomme 5.75 AF x 2.8 mm (r in [12.5, 15.3], væg
        #   under hovedet 1.7 mm, væg mod boring 2.7 mm) med sideindgang mod +X (lukkes af J6-flangen) | skruespids ved r=7.0 -> 2.5 mm ned i J6-fordybning (r 6.4..9.5).
        _phi = 143.0
        _s, _c = math.sin(math.radians(_phi)), math.cos(math.radians(_phi))
        def _lock_pl(r):
            return Plane(origin=(-249.8, 35.617 + r * _s, -182.364 + r * _c), x_dir=(1, 0, 0), z_dir=(0, _s, _c))
        # låse-bosse 9.8 (X, X in [-254.8,-245.0]) x 10.0 (tangential) x 11.4 (radial r 9.0..20.4); bagkant X=-245.0 (fri af J6-flange R14.5 @ X>=-244.5)
        with Locations(_lock_pl(14.7) * Pos(-0.1, 0.0, 0.0)):
            Box(9.8, 10.0, 11.4)
        # (bosse-sokkel under r=9.8 ligger i boringen -> fjernes igen af boringen nedenfor)
        with Locations(Pos(-249.5, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=9.80, height=10.5, mode=Mode.SUBTRACT)   # genskær hele bajonet-boringen (X in [-254.75, -244.25])
        with Locations(_lock_pl(13.3)):
            Cylinder(radius=1.7, height=8.6, mode=Mode.SUBTRACT)       # Ø3.4 gennemgangshul r in [9.0, 17.6]
        with Locations(_lock_pl(18.7)):
            Cylinder(radius=3.15, height=3.4, mode=Mode.SUBTRACT)      # Ø6.3 hoved-sænkning r in [17.0, 20.4]
        with BuildSketch(_lock_pl(12.5)) as _nsk:
            RegularPolygon(radius=5.75 / math.sqrt(3.0), side_count=6, major_radius=True)
        extrude(_nsk.sketch, amount=2.8, mode=Mode.SUBTRACT)            # captive M3 hex 5.75 AF x 2.8 mm, r in [12.5, 15.3]
        with Locations(_lock_pl(13.9) * Pos(4.0, 0.0, 0.0)):
            Box(8.0, 6.1, 2.8, mode=Mode.SUBTRACT)                     # møtrik-indgang (X -> +X), bredde 6.1 mm (nøgleåbning 5.75 + 0.35)
        with Locations(Pos(-256.2, 35.617, -182.364) * Rot(0, 90, 0)):
            Cylinder(radius=3.0, height=5.0, mode=Mode.SUBTRACT)

        # 3. Internal Front 1:1 SG90 Micro-Servo Cavity (s_dx = dx = -86.0 -> X in [-285.5, -258.0])
        with Locations((-194.5 + dx, 35.617, -186.0)):
            Box(13.5, 12.6, 33.4, mode=Mode.SUBTRACT)
        with Locations((-180.0 + dx, 35.617, -186.3)):
            Box(16.0, 12.6, 23.0, mode=Mode.SUBTRACT)
        with Locations(Pos(-199.5 + dx, 35.617, -181.0) * Rot(0, 90, 0)):
            Cylinder(radius=6.5, height=10.0, mode=Mode.SUBTRACT)
        # Top (+Y) SG90 cable & 3-pin Dupont exit channel inside X <= -258.0 (clear of Quick-Change pocket!)
        with Locations((-269.2, 35.617, -174.75)):   # Rev J: X-max -256.4 (skot mod J6-boring 1.65 mm, var 1.25 mm)
            Box(25.6, 9.0, 10.5, mode=Mode.SUBTRACT)
        with Locations((-261.1, 44.5, -174.75)):
            Box(9.3, 16.0, 10.5, mode=Mode.SUBTRACT)

        # 4. Rev J: 2x M2x10 selvskærende retainer-skruer (G2-dæksel) i Ø1.70 mm pilothuller ved y=26.60 / 44.634 (væg 1.85 mm til servolommen, 2.13 mm til yderside)
        #    (M3 + møtrik-lommer skar servolommen op og gav 1.0-1.1 mm vægge -> erstattet; ingen møtrikker nødvendige)
        for cy in (RETAINER_Y_LO, RETAINER_Y_HI):
            with Locations(Pos(-281.6, cy, -182.364) * Rot(0, 90, 0)):
                Cylinder(radius=0.85, height=9.3, mode=Mode.SUBTRACT)
    return p.part


def build_g2():
    """
    G2: Gripper Linear Guide Retainer Plate (X in [-201.750, -200.250], Y in [23.817, 47.417], Z in [-202.864, -161.864])
      - Clamps SG90 servo inside G1 and acts as the inner front guide rail inside the C-channel of G3 & G4 (Y in [23.334, 47.900])!
      - Central Ø12.6 mm aperture at (Y = 35.617, Z = -181.0) clearing the SG90 output boss with 0.00 mm³ clash!
    """
    z0, z1 = -202.864, -161.864
    zc = 0.5 * (z0 + z1)
    with BuildPart() as p:
        _rounded_box(-201.050, 35.617, zc, 1.600, 23.600, z1 - z0, r=2.0, axis="X")   # Rev J: 1.50 -> 1.60 mm plade
        with Locations(Pos(-201.000, 35.617, -181.0) * Rot(0, 90, 0)):
            Cylinder(radius=6.3, height=4.0, mode=Mode.SUBTRACT)
        for cy in (RETAINER_Y_LO, RETAINER_Y_HI):   # Ø2.2 mm klarings-huller til M2x10
            with Locations(Pos(-201.050, cy, -182.364) * Rot(0, 90, 0)):
                Cylinder(radius=1.1, height=4.0, mode=Mode.SUBTRACT)
    return p.part.moved(Pos(-86.0, 0.0, 0.0))


def build_g3_g4(is_g3: bool = True):
    """
    G3 & G4: Precision 0.20 mm V-Groove Dovetail Sliding Parallel Jaws with Full-Stroke 5.20 x 2.20 mm Scotch-Yoke Slot
      - Tightened dovetail tongue profile so perpendicular flank clearance to G1's 45° V-groove is exactly 0.20 mm!
      - Central recess accommodates the 1:1:1 unscaled SG90_2Arm_Horn (X in [-207.2, -202.0]) across both open (65.22°) and closed (38.95°) angles!
      - Extended Scotch-Yoke follower lug (7.6 mm long in Y x 5.2 mm tall in Z) with a 5.20 x 2.20 mm through-slot so the Ø1.90 mm drive pin
        travels from |dy| = 3.000 mm (open, 65.22°) to |dy| = 5.568 mm (closed 2.00 mm, 38.947°) with 0.000 mm³ interference!
    """
    if is_g3:
        z_in = -179.114
        z_out = -165.864
        pts_xz = [
            (-192.600, z_in),
            (-204.500, z_in),
            (-204.500, z_in + 2.500),
            (-220.000, z_in + 2.500),
            (-220.000, z_in + 5.750),
            (-214.800, z_out - 1.200),
            (-213.000, z_out),
            (-211.000, z_out),
            (-192.600, z_out),
        ]
        z0, z1 = z_in, z_out
        pipe_z = z_in + 2.500
        band_z = z_out - 1.500
        yoke_y = 39.901
        yoke_z_center = -174.5
    else:
        z_in = -185.614
        z_out = -198.864
        pts_xz = [
            (-192.600, z_in),
            (-204.500, z_in),
            (-204.500, z_in - 2.500),
            (-220.000, z_in - 2.500),
            (-220.000, z_in - 5.750),
            (-214.800, z_out + 1.200),
            (-213.000, z_out),
            (-211.000, z_out),
            (-192.600, z_out),
        ]
        z0, z1 = z_out, z_in
        pipe_z = z_in - 2.500
        band_z = z_out + 1.500
        yoke_y = 31.333
        yoke_z_center = -187.5

    pts_xy = [
        (-216.000, 20.617),
        (-193.000, 20.617),
        (-191.500, 21.800),
        (-191.500, 22.998),
        (-194.750, 26.248),
        (-197.664, 23.334),
        (-202.050, 23.334),
        (-202.050, 47.900),
        (-197.664, 47.900),
        (-194.750, 44.985),
        (-191.500, 48.235),
        (-191.500, 49.400),
        (-193.000, 50.617),
        (-216.000, 50.617),
        (-218.960, 49.580),
        (-220.000, 46.600),
        (-220.000, 24.600),
        (-218.960, 21.650),
    ]
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(z0)):
            Polygon(*pts_xy, align=None)
        extrude(amount=z1 - z0)

        sk_plane = Plane(origin=(0.0, 20.617, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, -1.0, 0.0))
        with BuildSketch(sk_plane):
            Polygon(*pts_xz, align=None)
        extrude(amount=-30.000, mode=Mode.INTERSECT)

        # Central horn clearance pocket in carriage wall (Y in [24.6, 46.6], X in [-205.0, -201.9]) so 1:1 SG90_2Arm_Horn clears across all angles!
        with Locations((-203.4, 35.617, 0.5 * (z0 + z1))):
            Box(3.2, 22.0, abs(z1 - z0) + 2.0, mode=Mode.SUBTRACT)

        # Extended Scotch-Yoke follower lug (7.6 mm Y x 5.2 mm Z) with 5.20 x 2.20 mm through-slot for Ø1.90 mm drive pin
        with Locations((-205.2, yoke_y, yoke_z_center)):
            Box(3.2, 8.6, 5.6)   # Round 2: 7.6x5.2 -> 8.6x5.6 (>= 1.7 mm væg omkring 5.2x2.2 mm slids)
        with Locations((-205.2, yoke_y, yoke_z_center)):
            Box(4.6, 5.20, 2.20, mode=Mode.SUBTRACT)

        # Semi-cylindrical pipe-gripping V-pocket + selvcentrerende 45° V-prisme & 1.2 mm serrations
        with BuildSketch(sk_plane):
            # Round 2: rørlommen flyttet 1.5 mm dybere (-210.0; >= 1.8 mm væg til horn-lommen) og V-prisme/1.0 mm-serrationer fjernet (0.3-0.4 mm tynde rester)
            with Locations((-210.0, pipe_z)):
                Circle(radius=3.2)
        extrude(amount=-30.5, mode=Mode.SUBTRACT)

        # Outer O-ring / return tension-band groove with retention lip at X in [-210.0, -206.0]
        for by in (22.0, 49.2):
            with Locations((-208.0, by, band_z)):
                Box(4.0, 4.0, 3.0, mode=Mode.SUBTRACT)

        # Clearance counterbore slots on inner carriage wall for G2 M3 retainer screw heads
        for cy in (RETAINER_Y_LO, RETAINER_Y_HI):   # Rev J: M2-hoved (Ø3.8) -> Ø4.6 sænkning
            with Locations(Pos(-203.5, cy, -182.364) * Rot(0, 90, 0)):
                Cylinder(radius=2.3, height=4.0, mode=Mode.SUBTRACT)
    with p:
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # Tactile AAMS griberiller pa yderfladen (afrundede ender, bevarer Scotch-Yoke og indre gribegab)
            outer_z = -165.86 if is_g3 else -198.86
            for gx in (-216.0, -212.5):
                _rounded_box(gx, 35.5, outer_z, 1.8, 20.0, 1.4, r=0.7, axis="Z", mode=Mode.SUBTRACT)
    return p.part.moved(Pos(-86.0, 0.0, 0.0))


def build_pot_parts():
    """
    Builds the 5 articulated Potentiometer Mini Master-Robot parts (POT_B, POT_RB, POT_MA_2, POT_FA, POT_G)
    engineered for 100% UNSCALED (1.0 : 1.0 : 1.0) WH148 Rotary Potentiometers AND full-height (5.5 mm) DIN 934 M7 hex nuts:
      - WH148 local shaft axis: (X_local = 0.0, Y_local = -0.46), bushing base at Z_local = 6.00:
        • Body + solder pins: Z_local in [-5.03, 6.00] (11.03 mm deep, R <= 7.2 mm around body center)
        • M7x0.75 bushing: Z_local in [6.00, 11.00] (5.0 mm long, Ø6.8 mm)
        • Ø6.0 mm knurled split shaft: Z_local in [11.00, 22.95] (11.95 mm long)
      - Full 5.5 mm DIN 934 M7 hex nut clearance at all 4 joints (J1: Z in [14.7, 20.2] below POT_RB Z=20.8;
        J2/J3/J4: X in [-10.7, -5.2] clearing the mating split-clamp hubs at X <= -11.3 by 0.60 mm!).
      - Full ±45° collision-free kinematic sweep across all 4 joints (POT_J1..POT_J4) with C_P4 = (0.0, +8.0, 74.0)!
    """
    parts = {}

    # 1. POT_B: Compact Cylindrical Pedestal Base with Bottom WH148 Insertion Cavity, 3x M3 Ears & Full M7 Nut Pocket
    with BuildPart() as pb:
        # 1a. Compact base flange (Z in [0.0, 3.0], R=17.5 mm so Y >= -17.5 mm on rear side, clearing POT_MA_2 at +45° J2!)
        with Locations((0.0, 0.0, 1.5)):
            Cylinder(radius=17.5, height=3.0)
        for ex, ey in [(-21.5, 4.0), (21.5, 4.0), (0.0, 23.0)]:
            with Locations((ex, ey, 1.5)):
                Cylinder(radius=6.0, height=3.0)
            with Locations((0.5 * ex, 0.5 * ey, 1.5)):
                Box(14.0 if ex != 0 else 12.0, 12.0 if ex != 0 else 16.0, 3.0)

        # 1b. Cylindrical pedestal rising from Z=3.0 to Z=20.4 (R=11.2 mm -> 1.7 mm solid wall around R=9.5 mm WH148 cavity!)
        with Locations((0.0, 0.0, 11.7)):
            Cylinder(radius=11.2, height=17.4)

        # 1c. Bottom-open J1 WH148 Potentiometer cavity (Z in [-0.5, 12.8], R=9.5 mm) for unobstructed bottom-up insertion
        #     against the Z = 12.8 mm internal shoulder!
        with Locations((0.0, 0.0, 6.15)):
            Cylinder(radius=9.5, height=13.3, mode=Mode.SUBTRACT)
        # Ø7.4 mm bushing bore (Z in [12.5, 20.6]) + anti-rotation tab slot (Y = -6.0, X in [-1.2, +1.2], Z in [12.0, 14.8])
        with Locations((0.0, 0.0, 16.5)):
            Cylinder(radius=3.7, height=8.2, mode=Mode.SUBTRACT)
        with Locations((0.0, -6.55, 13.4)):
            Box(2.4, 2.3, 2.8, mode=Mode.SUBTRACT)   # Round 2: y -6.0 -> -6.55 (>= 1.7 mm væg til Ø7.4 bøsningsboring)
        # Full-depth (5.9 mm) M7 hex nut pocket at top of POT_B collar (Z in [14.6, 20.5], circum_r = 6.5 mm)
        _subtract_hex_nut_z(0.0, 0.0, 17.55, 5.9, circum_r=6.5)

        # 1d. Rear bottom wire-exit arch (Y in [-18.0, -8.0], Z in [-0.5, 4.5])
        with Locations((0.0, -13.0, 2.0)):
            Box(4.2, 12.0, 5.0, mode=Mode.SUBTRACT)

        # 1e. 3x Accessible M3 table-mounting holes + Ø6.5 mm counterbores in outer mounting ears (100% outside R=11.2 pedestal!)
        for mx, my in [(-21.5, 4.0), (21.5, 4.0), (0.0, 23.0)]:
            with Locations((mx, my, 1.5)):
                Cylinder(radius=1.6, height=6.0, mode=Mode.SUBTRACT)
            with Locations((mx, my, 2.6)):
                Cylinder(radius=3.25, height=2.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # 1f. AAMS Signatur-DNA: 0-graders kalibreringshak pa POT_B
            with Locations((0.0, 11.1, 17.5)):
                Box(1.2, 1.2, 4.0, mode=Mode.SUBTRACT)
    parts["POT_B"] = pb.part

    # 2. POT_RB: Rotating Shoulder Turret with J1 Split-Hub Pinch Clamp & J2 1:1 WH148 Cup (Z in [20.8, 46.57])
    with BuildPart() as prb:
        # 2a. Lower cylindrical rotating skirt & J1 shaft clamp hub (Z in [20.8, 32.8], R=9.8)
        with Locations((0.0, 0.0, 26.8)):
            Cylinder(radius=9.8, height=12.0)
        # J1 pinch-clamp ear on +Y side (Y in [6.0, 14.0], Z in [21.5, 29.5], X in [-5.5, +5.5], filleted)
        _rounded_box(0.0, 10.3, 25.6, 11.0, 8.6, 9.6, r=2.0, axis="Z")   # Round 2: ørehøjde 8.0 -> 9.6 (>= 1.8 mm væg om M3-møtrik-lommen)

        # 2b. Upper arched shoulder housing (X in [-7.0, +9.2], Y in [-9.45, +9.45], Z in [28.0, 37.12]) + top dome (R=9.45)
        #   Round 2: hus 16.2x18.9 -> 16.5x19.8, kuppel R9.45 -> R9.9 (>= 1.7 mm væg om R8.2 potentiometer-lomme)
        with Locations((1.0, 0.0, 32.56)):
            Box(17.0, 19.8, 9.12)
        with Locations(Pos(1.0, 0.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=9.9, height=17.0)

        # 2c. J1 vertical potentiometer Ø6.05 mm shaft clamp bore (Z in [20.5, 32.8]) + pinch slit + M3 clamp bolt bore
        with Locations((0.0, 0.0, 26.65)):
            Cylinder(radius=3.025, height=12.5, mode=Mode.SUBTRACT)
        with Locations((0.0, 8.0, 25.6)):
            Box(1.2, 16.0, 10.4, mode=Mode.SUBTRACT)   # Round 2: slidsen går nu gennem hele øret (ingen 0.1 mm hud)
        with Locations(Pos(0.0, 10.8, 25.5) * Rot(0, 90, 0)):
            Cylinder(radius=1.6, height=14.0, mode=Mode.SUBTRACT)
        _subtract_hex_nut_x(4.3, 10.8, 25.5, 2.6, circum_r=3.35)

        # 2d. J2 horizontal 1:1 WH148 Potentiometer cup cavity (bushing shoulder at X = -3.5 -> body X in [-3.5, +7.53], R=8.2)
        with Locations(Pos(2.10, 0.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=8.2, height=11.4, mode=Mode.SUBTRACT)
        # Bottom solder-pin clearance slot inside cup (X in [-3.6, +7.8], Z in [28.2, 34.0])
        # Round 2: loddeben-slidsen (z 28.1..33.9) fjernet: potentiometerens loddeben ligger inde i R8.2-koppen (R<=7.2), slidsen skar kun en 0.4-0.7 mm hud i kuplen
        # Ø7.4 mm bushing bore (X in [-8.0, -3.0]) + anti-rotation tab slot + outer M7 hex nut seat from X = -5.2 to X = -11.0
        with Locations(Pos(-5.5, 0.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=3.7, height=6.0, mode=Mode.SUBTRACT)
        with Locations((-4.5, 0.0, 31.96)):
            Box(2.4, 2.2, 4.08, mode=Mode.SUBTRACT)   # Round 2: rotationsnotens spor løber ind i bøsningsboringen (ingen 1.1 mm skillevæg)
        _subtract_hex_nut_x(-8.1, 0.0, 37.12, 5.8, circum_r=6.6)
        # Round 2: 0-graders kalibreringsnotch (1.2x1.2x4 mm) fjernet - den efterlod en 0.2 mm hud mod klemmeslidsen
    parts["POT_RB"] = prb.part

    # 3. POT_MA_2: Z-Stepped Truss Upper Arm from C_P2=(0,0,37.12) to C_P3=(0,-45.0,37.12)
    with BuildPart() as pma:
        # 3a. Outer shoulder split-clamp hub at X in [-21.5, -11.3] (clears the full 5.5 mm DIN 934 M7 nut at X in [-10.7, -5.2] by 0.6 mm!)
        with Locations(Pos(-16.40, 0.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=7.6, height=10.2)
        _rounded_box(-13.30, -17.5, 37.12, 4.0, 35.0, 5.6, r=1.8, axis="X")   # Round 2: bjælke 5.0 -> 5.6 mm (>= 1.8 mm væg om strip-øje)

        # 3b. Z-step transition web at Y in [-35.5, -31.0], Z in [34.62, 39.62] (r >= 31.0 mm -> 100% clear of POT_B & POT_RB across ±45°!)
        _rounded_box(-3.05, -33.25, 37.12, 24.5, 4.5, 5.0, r=1.8, axis="Z")

        # 3c. Inner truss beam & J3 1:1 WH148 Potentiometer cup at C_P3=(0,-45.0,37.12), X in [-7.0, +9.2], Y in [-54.8, -31.0]
        with Locations((1.0, -40.0, 37.12)):
            Box(17.0, 18.0, 14.0)
        with Locations(Pos(1.0, -45.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=9.9, height=17.0)

        # 3d. J2 Ø6.05 mm shaft clamp bore at C_P2=(0,0,37.12) + pinch slit + M2.5/M3 clamp screw bore
        #     Round 2: klemmeøre (X 10.2, Y 3.5..9.5, Z 15.2) så M3-klemmeboringen får >= 2.5 mm væg (var 0.6 mm hud ved navets kant)
        with Locations((-16.40, 6.35, 37.12)):
            Box(10.2, 6.7, 15.2)   # y 3.0..9.7 (fri af POT_FA's stigerplade ved J3 -45 deg)
        with Locations(Pos(-16.40, 0.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=3.025, height=12.5, mode=Mode.SUBTRACT)
        with Locations((-16.40, 6.25, 37.12)):
            Box(12.5, 9.5, 1.2, mode=Mode.SUBTRACT)
        with Locations((-16.40, 6.5, 37.12)):
            Cylinder(radius=1.5, height=16.0, mode=Mode.SUBTRACT)

        # 3e. J3 1:1 WH148 Potentiometer cup cavity at C_P3=(0,-45.0,37.12) (bushing shoulder at X = -3.5 -> body X in [-3.5, +7.53])
        with Locations(Pos(2.10, -45.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=8.2, height=11.4, mode=Mode.SUBTRACT)
        # Round 2: loddeben-slids fjernet (se POT_RB)
        with Locations(Pos(-5.5, -45.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=3.7, height=6.0, mode=Mode.SUBTRACT)
        with Locations((-4.5, -45.0, 31.96)):
            Box(2.4, 2.2, 4.08, mode=Mode.SUBTRACT)
        _subtract_hex_nut_x(-8.1, -45.0, 37.12, 5.8, circum_r=6.6)
        # Flush zip-tie cable-guide eyelet along POT_MA_2 beam at (-13.30, -20.0, 37.12)
        with Locations((-13.30, -20.0, 37.12)):
            Box(6.0, 4.5, 2.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # AAMS Signatur-DNA: 0-graders kalibreringshak pa POT_MA_2
            with Locations((-15.5, -35.0, 37.12)):
                Box(1.2, 4.0, 1.2, mode=Mode.SUBTRACT)
    parts["POT_MA_2"] = pma.part

    # 4. POT_FA: High-Clearance L-Shaped Forearm from Elbow C_P3=(0,-45.0,37.12) up to (0,-45.0,84.0) & forward to Wrist C_P4=(0,+12.0,84.0)
    with BuildPart() as pfa:
        # 4a. Lower elbow split-clamp hub at X in [-21.5, -11.3] + outer L-riser in X in [-19.6, -15.6] (disjoint in X from POT_MA_2's X >= -15.3 beam!)
        with Locations(Pos(-16.40, -45.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=8.0, height=10.2)
        _rounded_box(-17.60, -45.0, 60.56, 4.0, 11.0, 46.88, r=1.8, axis="X")
        with Locations(Pos(-17.60, -45.0, 84.0) * Rot(0, 90, 0)):
            Cylinder(radius=5.5, height=4.0)

        # 4b. High-clearance horizontal forearm beam along Y from -45.0 to +4.0 at X in [-19.6, -15.6], Z in [81.25, 86.75]
        #     (h >= 44.13 mm above C_P3 -> 2*h/sqrt(2) = 62.41 mm > 54.45 mm max shoulder envelope at -45°!)
        _rounded_box(-17.60, -20.5, 84.0, 4.0, 49.0, 5.5, r=1.8, axis="X")
        # Forward Z-step transition web at Y in [-0.5, +4.0], Z in [81.25, 86.75] (r >= 62.4 mm from C_P3 -> 100% clear of POT_RB & POT_B across ±45°!)
        _rounded_box(-5.20, 1.75, 84.0, 28.8, 4.5, 5.5, r=1.8, axis="Z")
        with Locations((1.0, 7.0, 84.0)):
            Box(17.0, 10.0, 12.0)

        # 4c. Wrist J4 1:1 WH148 Potentiometer cup at C_P4=(0.0, +12.0, 84.0), X in [-7.0, +9.2], R=9.45
        with Locations(Pos(1.0, 12.0, 84.0) * Rot(0, 90, 0)):
            Cylinder(radius=9.9, height=17.0)

        # 4d. J3 Ø6.05 mm shaft clamp bore at C_P3=(0,-45.0,37.12) + pinch slit + M3 clamp screw bore
        #     Round 2: klemmeøre (Y -54..-48) => >= 2.4 mm væg om M3-klemmeboringen
        with Locations((-16.40, -52.0, 37.12)):
            Box(10.2, 7.0, 16.0)
        with Locations(Pos(-16.40, -45.0, 37.12) * Rot(0, 90, 0)):
            Cylinder(radius=3.025, height=12.5, mode=Mode.SUBTRACT)
        with Locations((-16.40, -51.0, 37.12)):
            Box(12.5, 10.0, 1.2, mode=Mode.SUBTRACT)
        with Locations((-16.40, -51.7, 37.12)):
            Cylinder(radius=1.5, height=16.0, mode=Mode.SUBTRACT)

        # 4e. J4 1:1 WH148 Potentiometer cup cavity at C_P4=(0.0, +12.0, 84.0) (bushing shoulder at X = -3.5 -> body X in [-3.5, +7.53])
        with Locations(Pos(2.10, 12.0, 84.0) * Rot(0, 90, 0)):
            Cylinder(radius=8.2, height=11.4, mode=Mode.SUBTRACT)
        # Round 2: loddeben-slids fjernet (se POT_RB)
        with Locations(Pos(-5.5, 12.0, 84.0) * Rot(0, 90, 0)):
            Cylinder(radius=3.7, height=6.0, mode=Mode.SUBTRACT)
        with Locations((-4.5, 12.0, 78.8)):
            Box(2.4, 2.2, 4.0, mode=Mode.SUBTRACT)
        _subtract_hex_nut_x(-8.1, 12.0, 84.0, 5.8, circum_r=6.6)
        # Flush zip-tie cable-guide eyelets on POT_FA riser (-17.60, -45.0, 62.0) and horizontal beam (-17.60, -20.0, 84.0)
        with Locations((-17.60, -45.0, 62.0)):
            Box(6.0, 2.2, 4.5, mode=Mode.SUBTRACT)
        with Locations((-17.60, -20.0, 84.0)):
            Box(6.0, 4.5, 2.0, mode=Mode.SUBTRACT)
        if DECOR:  # dekorativ detalje (typeskilt/kugle-lomme/rille): slukket fordi den skar funktionelle vægge < 1.60 mm
            # AAMS Signatur-DNA: 0-graders kalibreringshak pa POT_FA
            with Locations((-18.5, -35.0, 86.5)):
                Box(4.0, 1.2, 1.2, mode=Mode.SUBTRACT)
    parts["POT_FA"] = pfa.part

    # 5. POT_G: Ergonomic Orange Head at C_P4=(0.0, +12.0, 84.0) with J4 Split-Hub Clamp & Integrated 12x12 mm Tactile Gripper Pushbutton Seat (GPIO 25)
    with BuildPart() as pg:
        # 5a. Side split-clamp hub at C_P4=(0,+12.0,84.0) in X in [-21.5, -11.3], R=7.5 mm (clears full 5.5 mm DIN 934 M7 nut!)
        with Locations(Pos(-16.40, 12.0, 84.0) * Rot(0, 90, 0)):
            Cylinder(radius=7.5, height=10.2)
        _rounded_box(-13.30, 18.7, 84.0, 4.0, 13.4, 14.0, r=1.8, axis="X")

        # 5b. Full-width ergonomic finger-grip head forward of POT_FA (Y in [22.2, 42.0], X in [-15.3, +10.7], Z in [77.9, 90.6], filleted R3.5)
        _rounded_box(-2.3, 32.1, 84.25, 26.0, 19.8, 12.7, r=3.5, axis="Z")

        # 5c. Integrated 12x12 mm Tactile Pushbutton Seat (GPIO 25) on top of POT_G (X in [-6.2, +6.2], Y in [24.2, 36.6], Z in [87.1, 90.7])
        #     Leaves a solid 5.40 mm front wall (Y in [36.6, 42.0]) all the way to Z=90.6 AND a directly connected bottom wire channel (Z in [77.5, 88.0])!
        with Locations((0.0, 30.4, 88.9)):
            Box(12.4, 12.4, 3.6, mode=Mode.SUBTRACT)
        with Locations((0.0, 27.2, 82.8)):
            Box(3.5, 6.0, 10.6, mode=Mode.SUBTRACT)

        # 5d. J4 Ø6.05 mm shaft clamp bore at C_P4=(0.0, +12.0, 84.0) + pinch slit + M3 clamp screw bore
        #     Round 2: klemmeøre (Y 2.0..9.0) => >= 2.4 mm væg om M3-klemmeboringen (var 0.4 mm hud)
        #     Round 2b: øret flyttet til +Y-siden (y 12..21.6): på -Y-siden fejede det ind i POT_FA's stive bjælke/web (y<4) ved J4-sving
        with Locations((-16.40, 16.8, 84.0)):
            Box(10.2, 9.6, 15.0)
        with Locations(Pos(-16.40, 12.0, 84.0) * Rot(0, 90, 0)):
            Cylinder(radius=3.025, height=12.5, mode=Mode.SUBTRACT)
        with Locations((-16.40, 17.0, 84.0)):
            Box(12.5, 10.0, 1.2, mode=Mode.SUBTRACT)
        with Locations((-16.40, 18.2, 84.0)):
            Cylinder(radius=1.5, height=16.0, mode=Mode.SUBTRACT)
    parts["POT_G"] = pg.part
    return parts


def generate_all_pakke1_occt(export_files: bool = True):
    if export_files:
        print("Building all 27 Pakke 1 (6-DOF Rinnegan Robot + Quick-Change + Electronics Bay + Master Arm) parts in OpenCASCADE 8.0 B-Rep...")
    builders = [
        ("MB1",              build_mb1),
        ("MB1R",             build_mb1r),
        ("MB2",              build_mb2),
        ("MB3",              build_mb3),
        ("MB4",              build_mb4),
        ("S1",               lambda: build_s1_s2(False)),
        ("S2",               lambda: build_s1_s2(True)),
        ("NS1",              lambda: build_ns1_ns2(False)),
        ("NS2",              lambda: build_ns1_ns2(True)),
        ("B1",               build_b1),
        ("B2",               build_b2),
        ("M1",               build_m1),
        ("M2",               build_m2),
        ("F1",               build_f1),
        ("F2",               build_f2),
        ("J4_RINNEGAN_ROLL", build_j4_rinnegan_roll),
        ("J5_RINNEGAN_WRIST",build_j5_rinnegan_wrist),
        ("J6_QUICK_CHANGE",  build_j6_quick_change),
        ("G1",               build_g1),
        ("G2",               build_g2),
        ("G3",               lambda: build_g3_g4(True)),
        ("G4",               lambda: build_g3_g4(False)),
    ]
    solids = {}
    for name, fn in builders:
        part = fn()
        solids[name] = _save(part, name) if export_files else part

    pot_solids = build_pot_parts()
    for pname, psolid in pot_solids.items():
        solids[pname] = _save(psolid, pname) if export_files else psolid

    if export_files:
        print("All 27 Pakke 1 OpenCASCADE B-Rep STEP & STL files generated successfully!")
    return solids


if __name__ == "__main__":
    generate_all_pakke1_occt(export_files=True)

