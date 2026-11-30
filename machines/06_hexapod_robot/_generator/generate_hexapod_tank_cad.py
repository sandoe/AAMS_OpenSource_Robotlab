#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 6: Tank T8x2 Leadscrew Carrier (10-15 kg Self-Locking Hexapod!)
100% Ren OpenCASCADE B-Rep (build123d) CAD-Generator — 4 Vandtaette Dele
==============================================================================
Genererer 4 single-solid (Solids=1), vandtaette (trimesh.is_watertight=True),
zero-support 3D-printbare .step og binaere .stl filer + 2x .3mf byggeplader
(i 3 printermapper = 6 .3mf filer, alle strengt inden for 220 x 220 mm) til
Tank T8x2 drivlinjen: **6x horisontale swing-servoer (1 pr. ben, 1x PCA9685 @ 0x40)**
+ **6x NEMA 17 + T8x2 vertikale Z-ben (TMC2209 @ 24 V)**:

  1. HEX_TANK_01_Vertical_Z_Tower_x6        (PETG, top NEMA 17 + 2020 V-Slot cap, Z=0..44 mm)
  2. HEX_TANK_01b_Lower_608ZZ_EndCap_x6     (PETG, bund 2020 V-Slot cap + 608ZZ lejesaede)
  3. HEX_TANK_02_Leadscrew_Foot_Slider_x6   (PETG, 2020 V-Slot vogn + T8x2 moemtrik + fod Z=-65..56)
  4. HEX_TANK_03_Horizontal_Swing_Arm_x6    (PETG, L=105 mm C-C, Z=0..28 mm, 2x 608ZZ + 25T hub Ø14 BCD)

Eksportstier:
  - machines/06_hexapod_robot/03_cad_and_drawings/tank_t8/step/
  - machines/06_hexapod_robot/03_cad_and_drawings/tank_t8/stl/
  - web/public/models/hexapod/
  - machines/06_hexapod_robot/02_print_files/{bambu_orca,prusa,creality_generic}/ (6 .3mf)

LOKALE KOORDINATKONVENTIONER (synkroniseret med HEX_CARRIER_01, Blender & Three.js):
  - HEX_TANK_01_Vertical_Z_Tower_x6 : 2020 V-Slot soejleakse i (0, 0), T8x2 / NEMA 17 i (+26, 0).
                                      Z = 0..44.0 mm. 4x M4 monteringsflange mod -X (X=-15 mm, Y=±16 mm).
  - HEX_TANK_01b_Lower_608ZZ_EndCap : 2020 V-Slot bundsokkel i (0, 0), 608ZZ lejesaede i (+26, 0).
                                      Z = 0..18.0 mm.
  - HEX_TANK_02_Leadscrew_Foot_Slider: 2020 V-Slot glidekanal i (0, 0), T8x2 flangemoetrik i (+26, 0).
                                      Vognkrop 58 x 38 x 56 mm (Z = 0..56 mm), fodforlaengelse
                                      langs ydre +X skinne (fri af 2020 + T8x2!) ned til Z = -65.0 mm
                                      med afrundet gummifod ved (X=+36, Y=0, Z=-65).
  - HEX_TANK_03_Horizontal_Swing_Arm: Vertikal Coxa-pivot langs Z i (0, 0, 0) (2x 608ZZ + 25T hub)
                                      til taarnflange i (+105.0, 0, 0), Z = 0..28.0 mm.
"""

from __future__ import annotations

import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import build123d as bd
import numpy as np
import trimesh

GEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GEN_DIR.parent
REPO_ROOT = ROOT_DIR.parent.parent

STEP_DIR = ROOT_DIR / "03_cad_and_drawings" / "tank_t8" / "step"
STL_DIR = ROOT_DIR / "03_cad_and_drawings" / "tank_t8" / "stl"
WEB_STL_DIR = REPO_ROOT / "web" / "public" / "models" / "hexapod"
PRINT_DIR = ROOT_DIR / "02_print_files"

# ==============================================================================
# TANK T8x2 KINEMATIC & HARDWARE PARAMETERS
# ==============================================================================
LEADSCREW_X = 26.0      # T8x2 leadscrew & NEMA 17 center offset from 2020 V-Slot center (0, 0)
VSLOT_POCKET = 20.4     # Tight socket fit for 2020 V-Slot cap
VSLOT_SLIDE = 20.6      # Smooth sliding clearance for 2020 V-Slot carriage
NEMA17_BCD = 31.0       # 31.0 x 31.0 mm M3 bolt pattern
NEMA17_PILOT_D = 23.0   # Ø23.0 mm NEMA 17 pilot boss clearance

BEARING_608_OD = 22.15
BEARING_608_W = 7.0
BEARING_608_BORE_CLR = 12.0

SWING_ARM_L = 105.0     # C-C from Coxa pivot (0,0,0) to Z-Tower flange (+105,0,0)
SWING_ARM_H = 28.0
FLANGE_BOLT_Y = 16.0    # Clear of 2020 V-Slot extrusion (Y = -10..+10 mm)
FLANGE_BOLT_ZS = (6.0, 22.0)


# ==============================================================================
# PART 1: HEX_TANK_01_Vertical_Z_Tower_x6
# ==============================================================================
def build_tank_z_tower() -> bd.Part:
    """
    Top NEMA 17 motor mount & upper 2020 V-Slot column cap (Z = 0..44.0 mm).
    - 2020 V-Slot socket at (0, 0), Z = 0..34.0 mm + M5 end-tap hole + 4x M4 side clamp holes.
    - Vertical NEMA 17 mount on top deck (Z = 36..44 mm) centered at (X = +26, Y = 0):
      31x31 mm M3 holes + Ø23 mm pilot bore + Ø21 mm coupler clearance tunnel.
    - Bolted -X mounting flange at X = -15.0 mm with 4x M4 holes at Y = ±16.0 mm, Z = 6 & 22 mm
      mating directly to HEX_TANK_03_Horizontal_Swing_Arm_x6.
    - Prints upside-down (180° X) on flat NEMA 17 top deck -> 100% zero-support!
    """
    h = 44.0
    deck_t = 8.0

    with bd.BuildPart() as bp:
        # 1. Upper NEMA 17 + 2020 V-Slot unified top deck (Z = 36..44 mm, X = -15..+47, Y = -22..+22)
        with bd.BuildSketch(bd.Plane.XY.offset(h - deck_t)):
            with bd.Locations((16.0, 0.0)):
                bd.RectangleRounded(62.0, 44.0, radius=4.0)
        bd.extrude(amount=deck_t)

        # 2. Lower 2020 V-Slot column socket body (Z = 0..36 mm, X = -15..+14, Y = -16..+16)
        with bd.BuildSketch(bd.Plane.XY):
            with bd.Locations((-0.5, 0.0)):
                bd.RectangleRounded(29.0, 32.0, radius=3.0)
            # Bolted -X flange ears (X = -15..-7, Y = -22..+22) for 4x M4 Swing Arm bolts
            with bd.Locations((-11.0, 0.0)):
                bd.RectangleRounded(8.0, 44.0, radius=2.5)
        bd.extrude(amount=h - deck_t)

        # 3. Twin side stiffening cheeks flanking the coupler bay (Z = 16..36 mm, Y = ±18.5 mm, X = 8..44)
        #    Gives high NEMA 17 cantilevered rigidity while leaving +X and bottom open for coupler access!
        for sy in (-18.5, +18.5):
            with bd.BuildSketch(bd.Plane.XZ.offset(-sy)):
                bd.Polygon(
                    (10.0, 14.0),
                    (46.0, 36.0),
                    (10.0, 36.0),
                )
            bd.extrude(amount=3.5, both=True)

        # 4. Subtract 2020 V-Slot blind socket from bottom (Z = 0..34.0 mm) at (0, 0)
        with bd.BuildSketch(bd.Plane.XY.offset(-1.0)):
            bd.Rectangle(VSLOT_POCKET, VSLOT_POCKET)
        bd.extrude(amount=35.0, mode=bd.Mode.SUBTRACT)

        # 5. Subtract top M5 end-tap hole at (0,0) + NEMA 17 pilot Ø23 mm + 4x M3 (31x31) at (+26, 0)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 1.0)):
            # M5 2020 center end-tap through-hole
            bd.Circle(5.4 * 0.5)
            # NEMA 17 Ø23.0 mm pilot bore through top deck
            with bd.Locations((LEADSCREW_X, 0.0)):
                bd.Circle(NEMA17_PILOT_D * 0.5)
                for dx in (-NEMA17_BCD * 0.5, NEMA17_BCD * 0.5):
                    for dy in (-NEMA17_BCD * 0.5, NEMA17_BCD * 0.5):
                        with bd.Locations((dx, dy)):
                            bd.Circle(3.4 * 0.5)
        bd.extrude(amount=-(deck_t + 2.0), mode=bd.Mode.SUBTRACT)

        # 6. Subtract 4x M4 horizontal Swing Arm mounting holes through -X flange (Y = ±16, Z = 6 & 22)
        with bd.BuildSketch(bd.Plane.YZ.offset(-16.0)):
            for fy in (-FLANGE_BOLT_Y, FLANGE_BOLT_Y):
                for fz in FLANGE_BOLT_ZS:
                    with bd.Locations((fy, fz)):
                        bd.Circle(4.3 * 0.5)
        bd.extrude(amount=14.0, mode=bd.Mode.SUBTRACT)

        # 7. Subtract 4x M4 2020 V-Slot clamping screw holes along Y (X = 0, Z = 10 & 24 mm)
        with bd.BuildSketch(bd.Plane.XZ.offset(-18.0)):
            for cz in (10.0, 24.0):
                with bd.Locations((0.0, cz)):
                    bd.Circle(4.3 * 0.5)
        bd.extrude(amount=36.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 1b: HEX_TANK_01b_Lower_608ZZ_EndCap_x6
# ==============================================================================
def build_tank_lower_endcap() -> bd.Part:
    """
    Lower 2020 V-Slot column end-cap & 608ZZ T8x2 leadscrew thrust/radial bearing block.
    - 2020 V-Slot socket at (0, 0), Z = 4..18.0 mm + M5 bottom end-tap through-hole.
    - 608ZZ bearing seat (Ø22.15 x 7.0 mm deep from top Z = 11..18 mm) at (X = +26.0, Y = 0)
      + Ø12.0 mm through clearance bore.
    - Compact 54 x 28 x 18 mm -> prints flat on Z = 0, zero-support!
    """
    h = 18.0
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY):
            with bd.Locations((13.0, 0.0)):
                bd.RectangleRounded(54.0, 28.0, radius=4.0)
        bd.extrude(amount=h)

        # 2020 V-Slot blind socket from top (Z = 4.0..18.0 mm) at (0, 0)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 1.0)):
            bd.Rectangle(VSLOT_POCKET, VSLOT_POCKET)
        bd.extrude(amount=-(h - 4.0 + 1.0), mode=bd.Mode.SUBTRACT)

        # Bottom M5 2020 end-tap through-hole + Ø12 mm leadscrew clearance bore at (+26, 0)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 1.0)):
            bd.Circle(5.4 * 0.5)
            with bd.Locations((LEADSCREW_X, 0.0)):
                bd.Circle(BEARING_608_BORE_CLR * 0.5)
        bd.extrude(amount=-(h + 2.0), mode=bd.Mode.SUBTRACT)

        # 608ZZ bearing pocket from top (Z = 11.0..18.0 mm) at (+26, 0)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 0.5)):
            with bd.Locations((LEADSCREW_X, 0.0)):
                bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=-(BEARING_608_W + 0.5), mode=bd.Mode.SUBTRACT)

        # Side M4 2020 clamp hole along Y at (X = 0, Z = 11.0 mm)
        with bd.BuildSketch(bd.Plane.XZ.offset(-16.0)):
            with bd.Locations((0.0, 11.0)):
                bd.Circle(4.3 * 0.5)
        bd.extrude(amount=32.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 2: HEX_TANK_02_Leadscrew_Foot_Slider_x6
# ==============================================================================
def build_tank_foot_slider() -> bd.Part:
    """
    Heavy-duty wrap-around 2020 V-Slot linear carriage (58 x 38 x 56 mm, Z = 0..56 mm)
    with flanged T8x2 brass nut seat at (X = +26, Y = 0) AND tapered heavy-duty lower
    foot extension (Z = -65..0 mm -> total Z = -65..+56 mm) ending in a rounded rubber-pad foot!
    - Foot strut runs along the outer +X cheek (X = +32..+42 mm) so the 2020 V-Slot rail (0, 0)
      and T8x2 leadscrew (+26, 0) pass completely unobstructed through full vertical stroke!
    - Prints upside-down (180° X) on flat 58 x 38 mm top nut-deck -> 100% zero-support!
    """
    car_h = 56.0
    foot_z = -65.0
    foot_x = 36.0  # Clear of T8x2 leadscrew (X = 26, R = 4.5 mm)

    with bd.BuildPart() as bp:
        # 1. Main wrap-around 2020 V-Slot carriage block (X = -16..+42 -> 58 mm, Y = -19..+19 -> 38 mm, Z = 0..56)
        with bd.BuildSketch(bd.Plane.XY):
            with bd.Locations((13.0, 0.0)):
                bd.RectangleRounded(58.0, 38.0, radius=4.0)
        bd.extrude(amount=car_h)

        # 2. Tapered heavy-duty lower foot extension along +X outer side (Z = -65..0 mm)
        #    Loft smoothly from carriage +X underside (Z=0, X=31..42, Y=-17..+17) down to foot ankle (Z=-57, Ø20 mm)
        with bd.BuildSketch(bd.Plane.XY):
            with bd.Locations((36.5, 0.0)):
                bd.RectangleRounded(11.0, 34.0, radius=3.0)
        with bd.BuildSketch(bd.Plane.XY.offset(-48.0)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(10.5)
        bd.loft()

        # 3. Rounded heavy-duty rubber-pad foot base (Z = -65..-48 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(-48.0)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(10.5)
        with bd.BuildSketch(bd.Plane.XY.offset(-56.0)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(12.5)
        bd.loft()

        with bd.BuildSketch(bd.Plane.XY.offset(-61.0)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(12.5)
        bd.extrude(amount=5.0)

        # Rounded chamfered bottom foot lip (Z = -65..-61 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(-61.0)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(12.5)
        with bd.BuildSketch(bd.Plane.XY.offset(foot_z)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(10.0)
        bd.loft()

        # 4. Subtract 2020 V-Slot wrap-around sliding channel at (0, 0) through full carriage height
        with bd.BuildSketch(bd.Plane.XY.offset(-1.0)):
            bd.Rectangle(VSLOT_SLIDE, VSLOT_SLIDE)
        bd.extrude(amount=car_h + 2.0, mode=bd.Mode.SUBTRACT)

        # 4b. Add 4x internal V-Slot guide ribs protruding 1.4 mm into the 6 mm V-slot channels
        #     (4.6 mm wide x 1.4 mm deep, running Z = 2..54 mm for smooth zero-play guidance!)
        with bd.BuildSketch(bd.Plane.XY.offset(2.0)):
            with bd.Locations((0.0, VSLOT_SLIDE * 0.5 - 0.5)):
                bd.Rectangle(4.6, 2.4)
            with bd.Locations((0.0, -(VSLOT_SLIDE * 0.5 - 0.5))):
                bd.Rectangle(4.6, 2.4)
            with bd.Locations((VSLOT_SLIDE * 0.5 - 0.5, 0.0)):
                bd.Rectangle(2.4, 4.6)
            with bd.Locations((-(VSLOT_SLIDE * 0.5 - 0.5), 0.0)):
                bd.Rectangle(2.4, 4.6)
        bd.extrude(amount=car_h - 4.0)

        # 5. Subtract T8x2 brass nut barrel bore (Ø10.6 mm) + flange recess (Ø22.4 x 4 mm) + 4x M3 on Ø16 BCD
        with bd.BuildSketch(bd.Plane.XY.offset(car_h + 1.0)):
            with bd.Locations((LEADSCREW_X, 0.0)):
                bd.Circle(10.6 * 0.5)
                for ang in (45.0, 135.0, 225.0, 315.0):
                    ar = math.radians(ang)
                    with bd.Locations((8.0 * math.cos(ar), 8.0 * math.sin(ar))):
                        bd.Circle(3.2 * 0.5)
        bd.extrude(amount=-(car_h + 2.0), mode=bd.Mode.SUBTRACT)

        # Top flange recess for T8x2 brass nut (Z = 52..56 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(car_h + 0.5)):
            with bd.Locations((LEADSCREW_X, 0.0)):
                bd.Circle(22.4 * 0.5)
        bd.extrude(amount=-4.5, mode=bd.Mode.SUBTRACT)

        # 6. Rubber-pad pocket on bottom of foot (Ø16 mm x 2.5 mm deep at Z = -65..-62.5 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(foot_z - 0.5)):
            with bd.Locations((foot_x, 0.0)):
                bd.Circle(8.0)
        bd.extrude(amount=3.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# PART 3: HEX_TANK_03_Horizontal_Swing_Arm_x6
# ==============================================================================
def build_tank_swing_arm() -> bd.Part:
    """
    Rigid boxed horizontal swing arm (L = 105.0 mm C-C from (0,0,0) to (+105,0,0), Z = 0..28.0 mm).
    - At (0, 0, 0): Twin 608ZZ bearing seats (Ø22.15 x 7.0 mm top & bottom) + Ø8.6 mm center bore
      + standard 25T aluminum disc servo horn mount (4x M3 horn holes on R=7.0 mm / Ø14 mm BCD,
      thick solid web Z = 7..21 mm, 1x horizontal swing servo per leg = 6 servos total).
    - Rigid boxed truss beam (28 mm wide x 28 mm tall) with 3x vertical lightening slots.
    - At (+105.0, 0, 0): Bolted tower end-flange (Y = -21..+21 mm, Z = 0..28 mm) with 4x M4
      horizontal bolt holes at Y = ±16.0 mm, Z = 6 & 22 mm mating flush to HEX_TANK_01!
    - Total BBox: 120.5 x 42.0 x 28.0 mm -> prints flat on Z = 0, 100% zero-support!
    """
    h = SWING_ARM_H  # 28.0 mm
    flange_t = 10.0  # X = 95..105 mm (mating face at X = +105.0 mm!)

    with bd.BuildPart() as bp:
        # 1. Main horizontal boxed swing arm profile extruded Z = 0..28.0 mm
        with bd.BuildSketch(bd.Plane.XY):
            # Coxa bearing hub at (0, 0) (R = 15.5 mm -> 4.4 mm wall around 608ZZ Ø22.15!)
            bd.Circle(15.5)
            # Boxed beam connecting (0,0) to flange at X = 95..105 mm
            with bd.Locations((50.0, 0.0)):
                bd.Rectangle(100.0, 28.0)
            # Bolted tower end-flange at X = 95..105 mm, Y = -21..+21 mm (42 mm wide)
            with bd.Locations((SWING_ARM_L - flange_t * 0.5, 0.0)):
                bd.RectangleRounded(flange_t, 42.0, radius=2.5)
            # Gusset fillets transitioning beam (Y=±14) to flange (Y=±21)
            bd.Polygon((78.0, 14.0), (96.0, 21.0), (96.0, -21.0), (78.0, -14.0))
        bd.extrude(amount=h)

        # 2. Subtract Coxa M8/25T center bore (Ø8.6 mm) + 3x truss slots + 4x M3 25T horn holes on R=7.0 mm (Ø14 mm BCD)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 1.0)):
            bd.Circle(8.6 * 0.5)
            # 3x vertical truss lightening slots along beam (X = 28, 52, 74 mm)
            for sx in (28.0, 52.0, 74.0):
                with bd.Locations((sx, 0.0)):
                    bd.SlotOverall(16.0, 14.0)
            # 4x M3 standard 25T aluminum servo horn bolt holes on R=7.0 mm (Ø14.0 mm BCD)
            # Seats cleanly inside the Ø22.15 mm recess against the 14 mm thick Z=7..21 mm web
            # with thick walls (1.1 mm to Ø8.6 center bore, 6.9 mm to Ø31 outer hub).
            for ang in (45.0, 135.0, 225.0, 315.0):
                ar = math.radians(ang)
                with bd.Locations((7.0 * math.cos(ar), 7.0 * math.sin(ar))):
                    bd.Circle(3.2 * 0.5)
        bd.extrude(amount=-(h + 2.0), mode=bd.Mode.SUBTRACT)

        # Top 608ZZ seat (Z = 21..28 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(h + 0.5)):
            bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=-(BEARING_608_W + 0.5), mode=bd.Mode.SUBTRACT)

        # Bottom 608ZZ seat (Z = 0..7 mm)
        with bd.BuildSketch(bd.Plane.XY.offset(-0.5)):
            bd.Circle(BEARING_608_OD * 0.5)
        bd.extrude(amount=(BEARING_608_W + 0.5), mode=bd.Mode.SUBTRACT)

        # 3. Subtract 4x M4 horizontal tower mounting bolt holes through end-flange (X = 95..105 mm)
        with bd.BuildSketch(bd.Plane.YZ.offset(SWING_ARM_L - flange_t - 4.0)):
            for fy in (-FLANGE_BOLT_Y, FLANGE_BOLT_Y):
                for fz in FLANGE_BOLT_ZS:
                    with bd.Locations((fy, fz)):
                        bd.Circle(4.3 * 0.5)
        bd.extrude(amount=flange_t + 6.0, mode=bd.Mode.SUBTRACT)

    return bp.part


# ==============================================================================
# EXPORT & VERIFICATION
# ==============================================================================
def export_and_verify(name: str, part: bd.Part) -> dict[str, object]:
    solids = part.solids()
    assert len(solids) == 1, f"{name}: expected 1 solid, got {len(solids)}"

    step_path = STEP_DIR / f"{name}.step"
    stl_path = STL_DIR / f"{name}.stl"
    web_stl_path = WEB_STL_DIR / f"{name}.stl"

    bd.export_step(part, str(step_path))
    bd.export_stl(part, str(stl_path), tolerance=0.04, angular_tolerance=0.15)
    shutil.copy2(stl_path, web_stl_path)

    mesh = trimesh.load(str(stl_path), force="mesh")
    assert mesh.is_watertight, f"{name}: exported STL is NOT watertight!"

    bb = part.bounding_box()
    return {
        "name": name,
        "solids": len(solids),
        "watertight": bool(mesh.is_watertight),
        "triangles": int(len(mesh.faces)),
        "size_mm": (round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)),
        "min_mm": (round(bb.min.X, 2), round(bb.min.Y, 2), round(bb.min.Z, 2)),
        "max_mm": (round(bb.max.X, 2), round(bb.max.Y, 2), round(bb.max.Z, 2)),
    }


# ==============================================================================
# .3MF BUILD PLATE GENERATOR (2 PLATES x 3 PRINTER FOLDERS = 6 FILES)
# ==============================================================================
CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""


def _load_mesh(stl_name: str, rot_xyz_deg: tuple[float, float, float]) -> trimesh.Trimesh:
    m = trimesh.load(str(STL_DIR / stl_name), force="mesh")
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    bounds = m.bounds
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cy = 0.5 * (bounds[0][1] + bounds[1][1])
    zmin = bounds[0][2]
    m.apply_translation([-cx, -cy, -zmin])
    return m


def _verify_plate_bounds_and_no_collision(
    plate_name: str,
    placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]],
) -> None:
    boxes = []
    for name, mesh, (tx, ty) in placed_items:
        b = mesh.bounds
        x0, y0 = b[0][0] + tx, b[0][1] + ty
        x1, y1 = b[1][0] + tx, b[1][1] + ty
        assert x0 >= 0.0 and y0 >= 0.0 and x1 <= 220.0 and y1 <= 220.0, (
            f"{plate_name} / {name} exceeds 220x220 bed: X=[{x0:.2f},{x1:.2f}], Y=[{y0:.2f},{y1:.2f}]"
        )
        for oname, ox0, oy0, ox1, oy1 in boxes:
            ox = min(x1, ox1) - max(x0, ox0)
            oy = min(y1, oy1) - max(y0, oy0)
            assert not (ox > 0 and oy > 0), (
                f"{plate_name}: AABB overlap between {name} and {oname}: dx={ox:.2f}, dy={oy:.2f}"
            )
        boxes.append((name, x0, y0, x1, y1))


def _write_3mf(
    out_path: Path,
    placed_items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]],
) -> tuple[float, float]:
    _verify_plate_bounds_and_no_collision(out_path.name, placed_items)

    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")

    all_min = np.array([1e9, 1e9, 1e9])
    all_max = np.array([-1e9, -1e9, -1e9])

    for obj_id, (name, mesh, (tx, ty)) in enumerate(placed_items, start=1):
        obj = ET.SubElement(resources, f"{{{ns}}}object", {"id": str(obj_id), "type": "model", "name": name})
        m_el = ET.SubElement(obj, f"{{{ns}}}mesh")
        verts_el = ET.SubElement(m_el, f"{{{ns}}}vertices")
        for v in mesh.vertices:
            ET.SubElement(verts_el, f"{{{ns}}}vertex", {"x": f"{v[0]:.4f}", "y": f"{v[1]:.4f}", "z": f"{v[2]:.4f}"})
        tris_el = ET.SubElement(m_el, f"{{{ns}}}triangles")
        for f in mesh.faces:
            ET.SubElement(tris_el, f"{{{ns}}}triangle", {"v1": str(int(f[0])), "v2": str(int(f[1])), "v3": str(int(f[2]))})

        tf = f"1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0.000"
        ET.SubElement(build, f"{{{ns}}}item", {"objectid": str(obj_id), "transform": tf})

        b = mesh.bounds
        pmin = b[0] + np.array([tx, ty, 0.0])
        pmax = b[1] + np.array([tx, ty, 0.0])
        all_min = np.minimum(all_min, pmin)
        all_max = np.maximum(all_max, pmax)

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(model, encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("3D/3dmodel.model", xml_bytes)

    span = all_max - all_min
    return float(span[0]), float(span[1])


def generate_3mf_plates() -> list[tuple[str, float, float, int]]:
    """Generates 2 Tank T8x2 .3mf plates x 3 printer folders (= 6 files, strict AABB 0-overlap, <=220x220 mm)."""
    plates: dict[str, list[tuple[str, tuple[float, float, float], tuple[float, float]]]] = {
        "Pakke6_Tank_Plade1_6x_ZTower_og_Sliders_PETG.3mf": [
            # 6x Z-Tower (62 x 44 mm, upside-down 180° X on flat NEMA 17 deck) in 3 cols x 2 rows (Y = 4..96)
            ("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), (38.0, 26.0)),
            ("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), (110.0, 26.0)),
            ("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), (182.0, 26.0)),
            ("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), (38.0, 74.0)),
            ("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), (110.0, 74.0)),
            ("HEX_TANK_01_Vertical_Z_Tower_x6.stl", (180, 0, 0), (182.0, 74.0)),
            # 6x Foot Slider (58 x 38 mm, upside-down 180° X on flat top nut-deck) in 3 cols x 2 rows (Y = 100..182)
            ("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), (38.0, 120.0)),
            ("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), (110.0, 120.0)),
            ("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), (182.0, 120.0)),
            ("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), (38.0, 162.0)),
            ("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), (110.0, 162.0)),
            ("HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl", (180, 0, 0), (182.0, 162.0)),
            # 3x Lower 608ZZ End-Cap (54 x 28 mm) along top row (Y = 188..216)
            ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), (38.0, 202.0)),
            ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), (110.0, 202.0)),
            ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), (182.0, 202.0)),
        ],
        "Pakke6_Tank_Plade2_6x_SwingArme_PETG.3mf": [
            # 4x Horizontal Swing Arm (120.5 x 42 mm) stacked on left (X = 2..123, Y = 4..184)
            ("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 0), (63.0, 25.0)),
            ("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 0), (63.0, 71.0)),
            ("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 0), (63.0, 117.0)),
            ("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 0), (63.0, 163.0)),
            # 2x Vertical Swing Arm (42 x 120.5 mm) on right (X = 128..218, Y = 50..171)
            ("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 90), (150.0, 110.0)),
            ("HEX_TANK_03_Horizontal_Swing_Arm_x6.stl", (0, 0, 90), (196.0, 110.0)),
            # Remaining 3x Lower 608ZZ End-Cap (54 x 28 mm) in open bottom-right & top strips
            ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), (173.0, 24.0)),
            ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), (173.0, 198.0)),
            ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl", (0, 0, 0), (63.0, 202.0)),
        ],
    }

    summary = []
    for plate_name, specs in plates.items():
        counts: dict[str, int] = {}
        items = []
        for stl, rot, xy in specs:
            base = stl[:-4]
            counts[base] = counts.get(base, 0) + 1
            label = f"{base}_{counts[base]}" if counts[base] > 1 else base
            items.append((label, _load_mesh(stl, rot), xy))

        for folder in ("bambu_orca", "prusa", "creality_generic"):
            out_path = PRINT_DIR / folder / plate_name
            if folder == "bambu_orca":
                sx, sy = _write_3mf(out_path, items)
            else:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(PRINT_DIR / "bambu_orca" / plate_name, out_path)
        summary.append((plate_name, sx, sy, len(items)))
    return summary


def main() -> None:
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)
    WEB_STL_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 106)
    print("AAMS Pakke 6: Tank T8x2 Leadscrew Carrier (10-15 kg) — OpenCASCADE B-Rep CAD & .3mf Generator")
    print("=" * 106)

    builders = [
        ("HEX_TANK_01_Vertical_Z_Tower_x6", build_tank_z_tower),
        ("HEX_TANK_01b_Lower_608ZZ_EndCap_x6", build_tank_lower_endcap),
        ("HEX_TANK_02_Leadscrew_Foot_Slider_x6", build_tank_foot_slider),
        ("HEX_TANK_03_Horizontal_Swing_Arm_x6", build_tank_swing_arm),
    ]

    for name, fn in builders:
        part = fn()
        info = export_and_verify(name, part)
        sx, sy, sz = info["size_mm"]
        mn = info["min_mm"]
        mx = info["max_mm"]
        print(
            f"  [OK] {name:42s} | Solids={info['solids']} | WT={info['watertight']} "
            f"| {sx:6.2f} x {sy:6.2f} x {sz:6.2f} mm | {info['triangles']:6d} tris"
        )
        print(f"       BBox min={mn}  max={mx}")

    print("-" * 106)
    print("Generating 2x Tank .3mf build plates x 3 printer folders (= 6 .3mf files, 220x220 mm verified)...")
    plate_summary = generate_3mf_plates()
    for pname, sx, sy, n_items in plate_summary:
        print(f"  [3MF] {pname:56s} | {sx:5.1f} x {sy:5.1f} mm ({n_items:2d} dele)")

    print("-" * 106)
    print(f"Done! {len(builders)} STEP + {len(builders)} STL (CAD & web) + {len(plate_summary) * 3} .3mf files exported.")


if __name__ == "__main__":
    main()
