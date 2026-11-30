#!/usr/bin/env python3
"""
==============================================================================
OpenCASCADE 8.0 (build123d) Real 3D B-Rep Boolean Interference Verifier
AAMS Pakke 2: Heavy-Duty 3:1 Geared Edition + MG996R Active Sorting Diverter
==============================================================================
Verifies mathematically via real OpenCASCADE B-Rep solid intersection
(partA.intersect(partB).volume):
  1. Positive Control: Two overlapping boxes MUST report 10.000 mm³.
  2. Full Assembled Pairwise Interference Matrix (Base + HD + Diverter + COTS
     + Upper & Return Chain Envelopes) using hd_assembly_transforms.json SSOT.
  3. Both Diverter Arm poses: Rest (0°) AND Active Full Sweep (90° across belt).
  4. Real ISO 4032 M3 Hex Nut Z-centering (0.0 mm offset) inside Pinion (z=16.0)
     and Bull Gear (z=16.5) nut traps, plus NEMA 17 D-flat shaft fit.
  5. HD Chain Link (CONV_HD_04) neighbor clearance at 0° straight & 30° bend.

Exits 0 ONLY if EVERY single non-mating pair has 0.000 mm³ interference!
==============================================================================
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from build123d import (
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    RegularPolygon,
    Rot,
    extrude,
)

from generate_conveyor_300mm_occt_cad import (
    CENTER_DIST,
    DECK_Z,
    GANTRY_X,
    PITCH_MM,
    RAIL_Y,
    VSLOT_Y,
    VSLOT_Z,
    build_conveyor_cross_brace,
    build_conveyor_electronics_box,
    build_conveyor_electronics_box_lid,
    build_conveyor_sensor_gantry,
    build_conveyor_side_rail,
    build_conveyor_sorting_chute,
    build_conveyor_sprocket_step,
    build_conveyor_support_leg,
)
from generate_conveyor_hd_cad import (
    TRANSFORMS_JSON,
    build_hd_bull_gear_54t,
    build_hd_full_slide_bed,
    build_hd_geared_motor_housing,
    build_hd_heavy_chain_link,
    build_hd_pinion_18t,
    build_opt_diverter_arm,
    build_opt_diverter_base_mg996r,
    build_opt_side_exit_chute,
)


def _bbox_disjoint(a, b, tol: float = 1e-4) -> bool:
    ba = a.bounding_box()
    bb = b.bounding_box()
    return (
        ba.max.X < bb.min.X - tol
        or bb.max.X < ba.min.X - tol
        or ba.max.Y < bb.min.Y - tol
        or bb.max.Y < ba.min.Y - tol
        or ba.max.Z < bb.min.Z - tol
        or bb.max.Z < ba.min.Z - tol
    )


def _intersection_volume(a, b) -> float:
    if _bbox_disjoint(a, b):
        return 0.0
    common = a.intersect(b)
    if common is None:
        return 0.0
    if hasattr(common, "solids"):
        sols = common.solids()
        return float(sum(s.volume for s in sols))
    return float(common.volume)


def _apply_ssot(part, entry: dict):
    rx, ry, rz = entry["rot_xyz_deg"]
    px, py, pz = entry["pos_mm"]
    return part.moved(Rot(rx, ry, rz)).moved(Pos(px, py, pz))


def _make_vslot_2020(length_mm: float = 188.0):
    with BuildPart() as p:
        Box(length_mm, 20.0, 20.0)
        for sz in (-9.1, 9.1):
            with Locations((0.0, 0.0, sz)):
                Box(length_mm + 2.0, 6.0, 1.8, mode=Mode.SUBTRACT)
        for sy in (-9.1, 9.1):
            with Locations((0.0, sy, 0.0)):
                Box(length_mm + 2.0, 1.8, 6.0, mode=Mode.SUBTRACT)
    return p.part


def _make_nema17_cots():
    """True NEMA 17: 42x42x40 mm body (+Y from y=0..40), Ø22x2 mm pilot (-Y), Ø5x24 mm D-shaft (-Y to y=-24)."""
    with BuildPart() as p:
        with Locations((0.0, 20.0, 0.0)):
            Box(42.0, 40.0, 42.0)
        with Locations(Pos(0.0, -1.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=2.0)
        # Ø5.0 mm D-shaft extending from y = 0 to y = -24.0 (flat at x = +2.0 mm -> 4.5 mm across flat)
        pln = Plane(origin=(0.0, -24.0, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
        with BuildSketch(pln) as sk:
            Circle(2.50)
            Polygon([(2.00, -3.0), (3.5, -3.0), (3.5, 3.0), (2.00, 3.0)], align=None, mode=Mode.SUBTRACT)
        extrude(sk.sketch, amount=24.0)
    return p.part


def _make_mg996r_cots():
    """
    True MG996R metal-gear servo (local origin at body XY center, flange bottom at z=0):
      - Body: 40.7 x 19.7 x 42.9 mm (z in [-26.5, +16.4] -> world Z in [55.5, 98.4] when flange at Z=82.0!)
      - Mounting flange: 54.0 x 19.7 x 2.5 mm (z in [0.0, 2.5])
      - Output spline: Ø6.0 x 5.6 mm at (x = +10.0, y = 0.0, z in [16.4, 22.0] -> world Z in [98.4, 104.0])
    """
    with BuildPart() as p:
        with Locations((0.0, 0.0, -5.05)):
            Box(40.7, 19.7, 42.9)
        with Locations((0.0, 0.0, 1.25)):
            Box(54.0, 19.7, 2.5)
        with Locations((10.0, 0.0, 19.2)):
            Cylinder(radius=3.0, height=5.6)
    return p.part


def _make_608zz():
    with BuildPart() as p:
        Cylinder(radius=11.0, height=7.0)
        Cylinder(radius=4.0, height=9.0, mode=Mode.SUBTRACT)
    return p.part


def _make_iso4032_m3_nut():
    """ISO 4032 M3 hex nut: 5.50 mm AF (flats parallel to Y-slot walls), e = 6.351 mm along Z, 2.40 mm thick along X."""
    r_c = 5.50 / math.sqrt(3.0)
    pln = Plane(origin=(-1.20, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
    with BuildPart() as p:
        with BuildSketch(pln) as sk:
            RegularPolygon(radius=r_c, side_count=6, rotation=30.0)
        extrude(sk.sketch, amount=2.40)
        with Locations(Rot(0, 90, 0)):
            Cylinder(radius=1.5, height=4.0, mode=Mode.SUBTRACT)
    return p.part


def main() -> int:
    failures = 0
    tf = json.loads(TRANSFORMS_JSON.read_text(encoding="utf-8"))

    print("=" * 86)
    print("GATE 1: POSITIVE CONTROL + HD CHAIN & M3 NUT TRAP GEOMETRIC VERIFICATION")
    print("=" * 86)

    # 1A. Positive Control
    with BuildPart() as pc_a:
        Box(5.0, 2.0, 2.0)
    with BuildPart() as pc_b:
        with Locations((2.5, 0.0, 0.0)):
            Box(5.0, 2.0, 2.0)
    pc_vol = _intersection_volume(pc_a.part, pc_b.part)
    pc_ok = abs(pc_vol - 10.0) < 0.01
    print(f"  [Pos-Control] Boolean Overlap Self-Test               : {'PASS' if pc_ok else 'FAIL'} ({pc_vol:.3f} mm³)")
    if not pc_ok:
        failures += 1

    # 1B. Pinion & Bull Gear M3 Hex Nut Trap Z-Centering (exact 0.0 mm offset!)
    pinion_raw = build_hd_pinion_18t()
    bull_raw = build_hd_bull_gear_54t()
    m3_nut = _make_iso4032_m3_nut()

    ov_nut_pinion = _intersection_volume(pinion_raw, m3_nut.moved(Pos(5.5, 0.0, 16.0)))
    ov_nut_bull0 = _intersection_volume(bull_raw, m3_nut.moved(Pos(7.8, 0.0, 16.5)))
    ov_nut_bull90 = _intersection_volume(bull_raw, m3_nut.moved(Pos(7.8, 0.0, 16.5)).moved(Rot(0, 0, 90)))
    nut_ok = (ov_nut_pinion < 0.001) and (ov_nut_bull0 < 0.001) and (ov_nut_bull90 < 0.001)
    print(
        f"  [M3-Nut-Trap] Pinion(z=16.0) & Bull(z=16.5, 0°/90°)   : {'PASS' if nut_ok else 'FAIL'} "
        f"({ov_nut_pinion:.3f} / {ov_nut_bull0:.3f} / {ov_nut_bull90:.3f} mm³)"
    )
    if not nut_ok:
        failures += 1

    # 1C. HD Chain Link neighbor clearance (0° straight & 30° sprocket bend)
    hd_link = build_hd_heavy_chain_link()
    ov_hd_str = _intersection_volume(hd_link, hd_link.moved(Pos(PITCH_MM, 0.0, 0.0)))
    hd_bent = hd_link.moved(Pos(7.5, 0.0, 1.2)).moved(Rot(0, 30.0, 0)).moved(Pos(7.5, 0.0, -1.2))
    ov_hd_bent = _intersection_volume(hd_link, hd_bent)
    hd_link_ok = (ov_hd_str < 0.001) and (ov_hd_bent < 0.001)
    print(
        f"  [HD-Chain]    CONV_HD_04 Neighbor (0° & 30° bend)     : {'PASS' if hd_link_ok else 'FAIL'} "
        f"({ov_hd_str:.3f} / {ov_hd_bent:.3f} mm³)"
    )
    if not hd_link_ok:
        failures += 1

    print("\n" + "=" * 86)
    print("GATE 2: FULL ASSEMBLED HEAVY-DUTY 3:1 + MG996R DIVERTER B-REP INTERFERENCE MATRIX")
    print("=" * 86)

    # Build & place ALL parts in exact 1:1 world coordinates
    vslot = _make_vslot_2020(188.0)
    cross_brace = build_conveyor_cross_brace()
    diverter_arm = build_opt_diverter_arm()
    b608 = _make_608zz()

    # Chain envelopes
    with BuildPart() as env_up_bp:
        with Locations((120.0, 0.0, 0.5 * (107.15 + 115.6))):
            Box(170.0, 48.0, 115.6 - 107.15)
    with BuildPart() as env_ret_bp:
        with Locations((120.0, 0.0, 0.5 * (48.8 + 56.5))):
            Box(184.0, 48.0, 56.5 - 48.8)
    with BuildPart() as shaft_bp:
        with Locations(Pos(0.0, -18.5, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=4.0, height=107.0)

    asm = {
        # Base conveyor structure
        "CONV_01_Rail_L":      build_conveyor_side_rail(-1.0, "FULL", 0).moved(Pos(0.0, -RAIL_Y, DECK_Z)),
        "CONV_02_Rail_R":      build_conveyor_side_rail( 1.0, "FULL", 0).moved(Pos(0.0,  RAIL_Y, DECK_Z)),
        "VSlot_2020_L":        vslot.moved(Pos(120.0, -VSLOT_Y, VSLOT_Z)),
        "VSlot_2020_R":        vslot.moved(Pos(120.0,  VSLOT_Y, VSLOT_Z)),
        "CONV_11_Leg_Front":   build_conveyor_support_leg().moved(Pos(35.0, 0.0, 0.0)),
        "CONV_11_Leg_Rear":    build_conveyor_support_leg().moved(Pos(CENTER_DIST - 35.0, 0.0, 0.0)),
        "CONV_07_Gantry":      build_conveyor_sensor_gantry().moved(Pos(GANTRY_X, 0.0, DECK_Z + 7.5)),
        "CONV_09_EBox":        build_conveyor_electronics_box().moved(Pos(GANTRY_X, 0.0, 0.0)),
        "CONV_13_EBox_Lid":    build_conveyor_electronics_box_lid().moved(Pos(GANTRY_X, 0.0, 32.75)),
        "CONV_04_Sprocket_D":  build_conveyor_sprocket_step(True).moved(Pos(0.0, 0.0, DECK_Z)),
        "CONV_05_Sprocket_I":  build_conveyor_sprocket_step(False).moved(Pos(CENTER_DIST, 0.0, DECK_Z)),
        "CONV_10_End_Chute":   build_conveyor_sorting_chute().moved(Pos(CENTER_DIST + 36.5, 0.0, DECK_Z + 12.0)),
        # HD + Cross-Braces + Diverter (from SSOT JSON!)
        "CONV_15_Brace_Front": _apply_ssot(cross_brace, tf["CONV_15_Cross_Brace_Front"]),
        "CONV_15_Brace_Rear":  _apply_ssot(cross_brace, tf["CONV_15_Cross_Brace_Rear"]),
        "CONV_HD_01_Housing":  _apply_ssot(build_hd_geared_motor_housing(), tf["CONV_HD_01_Geared_Motor_Housing"]),
        "CONV_HD_02_Pinion":   _apply_ssot(pinion_raw, tf["CONV_HD_02_Pinion_18T"]),
        "CONV_HD_03_BullGear": _apply_ssot(bull_raw, tf["CONV_HD_03_Bull_Gear_54T"]),
        "CONV_HD_05_SlideBed": _apply_ssot(build_hd_full_slide_bed(), tf["CONV_HD_05_Full_Slide_Bed"]),
        "CONV_OPT_05a_Base":   _apply_ssot(build_opt_diverter_base_mg996r(), tf["CONV_OPT_05a_Diverter_Base_MG996R"]),
        "CONV_OPT_05b_Rest":   _apply_ssot(diverter_arm, tf["CONV_OPT_05b_Diverter_Arm_Rest"]),
        "CONV_OPT_05b_Sweep":  _apply_ssot(diverter_arm, tf["CONV_OPT_05b_Diverter_Arm_Sweep90"]),
        "CONV_OPT_05c_Chute":  _apply_ssot(build_opt_side_exit_chute(), tf["CONV_OPT_05c_Side_Exit_Chute"]),
        # Real COTS proxies
        "COTS_NEMA17_HD":      _apply_ssot(_make_nema17_cots(), tf["COTS_NEMA17_HD"]),
        "COTS_MG996R":         _apply_ssot(_make_mg996r_cots(), tf["COTS_MG996R_Diverter"]),
        "COTS_608ZZ_Outboard": b608.moved(Rot(90, 0, 0)).moved(Pos(0.0, -44.2, DECK_Z)),
        "COTS_608ZZ_Diverter": b608.moved(Pos(175.0, -62.5, 110.3)),
        "COTS_Drive_Shaft":    shaft_bp.part,
        # Chain envelopes
        "ENV_Upper_Chain_HD":  env_up_bp.part,
        "ENV_Return_Chain":    env_ret_bp.part,
    }

    # Mutually exclusive pose pair (Rest vs Sweep90 are two poses of the same physical arm!)
    skip_pairs = {
        frozenset(("CONV_OPT_05b_Rest", "CONV_OPT_05b_Sweep")),
    }

    names = list(asm.keys())
    total_pairs = 0
    clashes = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            na, nb = names[i], names[j]
            if frozenset((na, nb)) in skip_pairs:
                continue
            total_pairs += 1
            vol = _intersection_volume(asm[na], asm[nb])
            if vol >= 0.001:
                clashes.append((na, nb, vol))
                failures += 1
                print(f"  [CLASH] {na:<22} vs {nb:<22} : {vol:10.3f} mm³")

    print(f"  [Matrix] Checked {total_pairs} B-Rep solid pairs -> {len(clashes)} clashes ({'ALL 0.000 mm³ PASS!' if not clashes else 'FAIL'})")

    print("\n" + "=" * 86)
    print("GATE 3: KEY VERIFIED PART WORLD BOUNDING BOXES (SSOT)")
    print("=" * 86)
    key_parts = [
        "CONV_HD_01_Housing",
        "CONV_HD_02_Pinion",
        "CONV_HD_03_BullGear",
        "CONV_HD_05_SlideBed",
        "CONV_15_Brace_Front",
        "CONV_15_Brace_Rear",
        "CONV_OPT_05a_Base",
        "CONV_OPT_05b_Rest",
        "CONV_OPT_05b_Sweep",
        "CONV_OPT_05c_Chute",
        "COTS_NEMA17_HD",
        "COTS_MG996R",
    ]
    for k in key_parts:
        bb = asm[k].bounding_box()
        print(
            f"  {k:<22} | X=[{bb.min.X:6.1f}, {bb.max.X:6.1f}] | "
            f"Y=[{bb.min.Y:6.1f}, {bb.max.Y:6.1f}] | Z=[{bb.min.Z:6.1f}, {bb.max.Z:6.1f}]"
        )

    print("\n" + "=" * 86)
    if failures == 0:
        print("RESULT: 100% PASS — 0.000 mm³ B-REP INTERFERENCE ACROSS ENTIRE HD + DIVERTER ASSEMBLY!")
        print("=" * 86)
        return 0
    print(f"RESULT: FAIL — {failures} issue(s) detected!")
    print("=" * 86)
    return 1


if __name__ == "__main__":
    sys.exit(main())
