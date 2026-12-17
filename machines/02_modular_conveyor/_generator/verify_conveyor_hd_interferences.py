#!/usr/bin/env python3
"""
==============================================================================
OpenCASCADE 8.0 (build123d) Real 3D B-Rep Interference & Positive Function Audit
AAMS Pakke 2: Heavy-Duty 3:1 Enclosed Gearbox + MG996R Active Sorting Diverter
==============================================================================
Verifies mathematically via real OpenCASCADE B-Rep solid operations:
  GATE 1: Positive Control (10.000 mm³) + M3 Nut Trap Centering + HD Chain Link Bend.
  GATE 2: Full Assembled Pairwise Interference Matrix (Base + HD_01..06 + Diverter
          + Accurate COTS_NEMA17_HD + 5th 608ZZ + D-Flatted Ø8x125 Shaft) +
          Gate 2B Closed-Loop 44x CONV_HD_04 Chain vs ALL HD/Motor/Cover Targets.
  GATE 2C: Explicit 3D B-Rep Fastener & Nut Verification (9 groups, all 0.000 mm³):
          - 4x ISO 4762 M3x10 in CONV_HD_06 -> NEMA 17 (4.00 <= 4.20 mm tap grip)
          - 4x ISO 4762 M3x16 + 4x ISO 4032 M3 in CONV_HD_06 -> CONV_HD_01
          - 2x ISO 4762 M4x20 + 2x ISO 4032 M4 in CONV_HD_01 -> CONV_01 vs HD chain
          - 1x DIN 916 M3x6 + 1x ISO 4032 M3 in CONV_HD_02_Pinion_17T
          - 2x DIN 916 M3x8 + 2x ISO 4032 M3 in CONV_HD_03_Bull_Gear_51T
          - 4x ISO 4762 M4x20 + 4x ISO 4032 M4 in CONV_HD_05 -> CONV_15
          - 4x ISO 4762 M3x12 + 4x ISO 4032 M3 in MG996R -> CONV_OPT_05a
          - 2x ISO 4762 M3x20 in CONV_OPT_05b -> 25T Alu Disc Horn (0° & 90°)
          - 2x M4x8 (05a) + 2x M4x10 (05c) + 4x Series-20 M4 T-nuts -> VSlot_2020_L/R
  GATE 3: Key Verified Part World Bounding Boxes (SSOT).
  GATE 4: Positive Mechanical Function & Engagement Audit:
          4.1 Pinion M3x6 positive D-flat intersection (>2.0 mm³), perpendicularity,
              and >= 3.0 mm (actual 7.50 mm!) margin to both ends of 15.0 mm D-flat.
          4.2 Bull Gear 2x M3x8 positive Ø8 shaft / 0.5 mm D-flat intersection (>2.0 mm³
              each, >= 4.0 mm from shaft ends) + Base CONV_04/05/08 set-screw bite.
          4.3 Axial shaft engagement >= 95% (actual 100.0%!) in CONV_HD_02 & CONV_HD_03.
          4.4 8-phase involute 17T:51T mesh check (0.000 mm³ clash at k=0..7, 12.0 mm
              100% axial tooth overlap, 2.50 mm >= 2.0 mm radial addendum overlap).
          4.5 Double-bearing straddle check (>= 6.5 mm in BOTH CONV_01 & CONV_HD_06 608ZZ),
              Bull Z_max < 115.60 mm, and 0.000 mm³ gear protrusion outside enclosure XZ!
          4.6 100% SHA-256 binary STL parity in web/public/models/conveyor/ + 0 stale files!
==============================================================================
"""

from __future__ import annotations

from conveyor_occt import common_volume as _intersection_volume
import hashlib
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
    GeomType,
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
    build_conveyor_encoder_wheel,
    build_conveyor_sensor_gantry,
    build_conveyor_side_rail,
    build_conveyor_sorting_chute,
    build_conveyor_sprocket_step,
    build_conveyor_support_leg,
)
from generate_conveyor_hd_cad import (
    BULL_TEETH,
    COVER_BOLT_XZ,
    GEAR_CENTER_DIST_MM,
    GEAR_FACE_WIDTH_MM,
    GEAR_MODULE_MM,
    HD_SHAFT_LEN_MM,
    HD_SHAFT_Y_MAX,
    HD_SHAFT_Y_MIN,
    HD_STL_DIR,
    PINION_TEETH,
    STD_STL_DIR,
    TRANSFORMS_JSON,
    WEB_STL_DIR,
    _extrude_gearbox_outer_silhouette,
    build_hd_bull_gear_51t,
    build_hd_full_slide_bed,
    build_hd_gearbox_cover,
    build_hd_geared_motor_housing,
    build_hd_heavy_chain_link,
    build_hd_pinion_17t,
    build_opt_diverter_arm,
    build_opt_diverter_base_mg996r,
    build_opt_side_exit_chute,
)
from verify_conveyor_interferences import (
    N_LINKS,
    place_chain_links_from_pins,
    solve_closed_chain_pins,
)


def _solid_volume(s) -> float:
    if s is None:
        return 0.0
    if hasattr(s, "solids"):
        sols = s.solids()
        return float(sum(sol.volume for sol in sols))
    return float(s.volume)




def _apply_ssot(part, entry: dict):
    rx, ry, rz = entry["rot_xyz_deg"]
    px, py, pz = entry["pos_mm"]
    return part.moved(Rot(rx, ry, rz)).moved(Pos(px, py, pz))


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_vslot_2020(length_mm: float = 188.0):
    """Exact 2020 V-Slot extrusion along X with both 6.0x1.8 mm outer throats and 11.0x4.5 mm inner T-nut channels."""
    with BuildPart() as p:
        Box(length_mm, 20.0, 20.0)
        for sz in (-9.1, 9.1):
            with Locations((0.0, 0.0, sz)):
                Box(length_mm + 2.0, 6.0, 1.8, mode=Mode.SUBTRACT)
        for sz in (-5.95, 5.95):
            with Locations((0.0, 0.0, sz)):
                Box(length_mm + 2.0, 11.0, 4.5, mode=Mode.SUBTRACT)
        for sy in (-9.1, 9.1):
            with Locations((0.0, sy, 0.0)):
                Box(length_mm + 2.0, 1.8, 6.0, mode=Mode.SUBTRACT)
        for sy in (-5.95, 5.95):
            with Locations((0.0, sy, 0.0)):
                Box(length_mm + 2.0, 4.5, 11.0, mode=Mode.SUBTRACT)
    return p.part


def _make_nema17_cots():
    """
    Accurate NEMA 17 (17HS4401) oriented with shaft pointing INWARD (+Y):
      - Body: 42.0 x 42.0 x 40.0 mm extending in -Y (y in [-40.0, 0.0])
      - Pilot boss: Ø22.0 x 2.0 mm extending in +Y (y in [0.0, +2.0])
      - Ø5.0 x 24.0 mm shaft extending in +Y (y in [0.0, +24.0]):
        * 9.0 mm round Ø5.00 mm root (y in [0.0, +9.0])
        * 15.0 mm D-flat at tip (y in [+9.0, +24.0], 0.50 mm flat on -X -> x = -2.00 mm)
    """
    with BuildPart() as p:
        with Locations((0.0, -20.0, 0.0)):
            Box(42.0, 40.0, 42.0)
        with Locations(Pos(0.0, 1.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=2.0)
        # Round root y in [0.0, 9.0] + full cylinder to y = 24.0, then subtract -X D-flat on y in [9.0, 24.0]
        with Locations(Pos(0.0, 12.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=2.50, height=24.0)
        with Locations((-3.00, 16.50, 0.0)):
            Box(2.00, 15.00, 6.00, mode=Mode.SUBTRACT)
    return p.part


def _make_hd_drive_shaft(with_d_flat: bool = True):
    """
    Ø8.0 x 125.0 mm AISI 304 HD drive shaft (world Y in [-78.50, +46.50], Z = 82.0):
      - Optional 0.50 mm filed D-flat (7.50 mm across flat -> X = -3.50 mm) across Y in [-56.00, -44.00]
        directly under CONV_HD_03's clamping hub (100% clear of all 608ZZ bearings!).
    """
    y_mid = 0.5 * (HD_SHAFT_Y_MIN + HD_SHAFT_Y_MAX)
    with BuildPart() as p:
        with Locations(Pos(0.0, y_mid, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=4.00, height=HD_SHAFT_LEN_MM)
        if with_d_flat:
            with Locations((-4.50, -50.00, DECK_Z)):
                Box(2.00, 12.00, 10.00, mode=Mode.SUBTRACT)
    return p.part


def _make_mg996r_cots():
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


def _make_iso4032_m3_nut_along_y():
    """ISO 4032 M3 hex nut in XZ plane (rotation=0.0 matching CONV_HD_01 pockets): 5.50 mm AF, 2.40 mm along Y."""
    r_c = 5.50 / math.sqrt(3.0)
    pln = Plane(origin=(0.0, -1.20, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    with BuildPart() as p:
        with BuildSketch(pln) as sk:
            RegularPolygon(radius=r_c, side_count=6, rotation=0.0)
        extrude(sk.sketch, amount=2.40)
        with Locations(Rot(90.0, 0.0, 0.0)):
            Cylinder(radius=1.55, height=4.0, mode=Mode.SUBTRACT)
    return p.part


def _make_iso4032_m4_nut_xy():
    r_c = 7.00 / math.sqrt(3.0)
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(-1.60)) as sk:
            RegularPolygon(radius=r_c, side_count=6, rotation=0.0)
        extrude(sk.sketch, amount=3.20)
        Cylinder(radius=2.0, height=5.0, mode=Mode.SUBTRACT)
    return p.part


def _make_shcs_along_z(d_shank: float, l_shank: float, d_head: float, h_head: float):
    """ISO 4762 SHCS with under-head seat at z = 0: head in [0, +h_head], shank in [-l_shank, 0]."""
    with BuildPart() as p:
        with Locations((0.0, 0.0, 0.5 * h_head)):
            Cylinder(radius=0.5 * d_head, height=h_head)
        with Locations((0.0, 0.0, -0.5 * l_shank)):
            Cylinder(radius=0.5 * d_shank, height=l_shank)
    return p.part


def _make_iso4032_m3_nut_xy():
    r_c = 5.50 / math.sqrt(3.0)
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(-1.20)) as sk:
            RegularPolygon(radius=r_c, side_count=6, rotation=0.0)
        extrude(sk.sketch, amount=2.40)
        Cylinder(radius=1.55, height=4.0, mode=Mode.SUBTRACT)
    return p.part


def _make_iso4032_m4_nut_along_y():
    r_c = 7.00 / math.sqrt(3.0)
    pln = Plane(origin=(0.0, -1.60, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    with BuildPart() as p:
        with BuildSketch(pln) as sk:
            RegularPolygon(radius=r_c, side_count=6, rotation=0.0)
        extrude(sk.sketch, amount=3.20)
        with Locations(Rot(90.0, 0.0, 0.0)):
            Cylinder(radius=2.05, height=5.0, mode=Mode.SUBTRACT)
    return p.part


def _make_2020_m4_tnut_y(y_outer_sign: float):
    with BuildPart() as p:
        with Locations((0.0, y_outer_sign * 6.50, 0.0)):
            Box(10.0, 3.20, 9.8)
        with Locations((0.0, y_outer_sign * 8.925, 0.0)):
            Box(6.0, 1.85, 5.6)
        with Locations(Pos(0.0, y_outer_sign * 7.0, 0.0) * Rot(90.0, 0.0, 0.0)):
            Cylinder(radius=2.05, height=10.0, mode=Mode.SUBTRACT)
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

    # 1B. Pinion, Bull Gear & Housing Cover Captive M3 Hex Nut Trap Centering
    pinion_raw = build_hd_pinion_17t()
    bull_raw = build_hd_bull_gear_51t()
    hd01_raw = build_hd_geared_motor_housing()
    hd06_raw = build_hd_gearbox_cover()
    m3_nut = _make_iso4032_m3_nut()
    m3_nut_y = _make_iso4032_m3_nut_along_y()

    ov_nut_pinion = _intersection_volume(pinion_raw, m3_nut.moved(Pos(5.45, 0.0, 9.70)).moved(Rot(0, 0, 180.0)))
    ov_nut_bull180 = _intersection_volume(bull_raw, m3_nut.moved(Pos(7.80, 0.0, 20.00)).moved(Rot(0, 0, 180.0)))
    ov_nut_bullm90 = _intersection_volume(bull_raw, m3_nut.moved(Pos(7.80, 0.0, 20.00)).moved(Rot(0, 0, -90.0)))
    ov_nut_hd01 = max(
        _intersection_volume(hd01_raw, m3_nut_y.moved(Pos(bx, -18.60, bz)))
        for bx, bz in COVER_BOLT_XZ
    )
    nut_ok = max(ov_nut_pinion, ov_nut_bull180, ov_nut_bullm90, ov_nut_hd01) < 0.001
    print(
        f"  [M3-Nut-Trap] Pinion(9.7) / Bull(20.0) / 4x HD_01     : {'PASS' if nut_ok else 'FAIL'} "
        f"({ov_nut_pinion:.3f} / {ov_nut_bull180:.3f} / {ov_nut_bullm90:.3f} / {ov_nut_hd01:.3f} mm³)"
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

    vslot = _make_vslot_2020(188.0)
    cross_brace = build_conveyor_cross_brace()
    diverter_arm = build_opt_diverter_arm()
    b608 = _make_608zz()

    with BuildPart() as env_up_bp:
        with Locations((120.0, 0.0, 0.5 * (107.15 + 115.6))):
            Box(170.0, 48.0, 115.6 - 107.15)
    with BuildPart() as env_ret_bp:
        with Locations((120.0, 0.0, 0.5 * (48.8 + 56.5))):
            Box(184.0, 48.0, 56.5 - 48.8)

    shaft_hd = _make_hd_drive_shaft(with_d_flat=True)
    shaft_hd_round = _make_hd_drive_shaft(with_d_flat=False)

    arm_world_z = float(tf["CONV_OPT_05b_Diverter_Arm_Rest"]["pos_mm"][2])
    arm_hub_bottom_z = arm_world_z - 27.0
    assert abs(arm_hub_bottom_z - 107.0) < 0.05, f"Expected 05b hub bottom at Z=107.0, got {arm_hub_bottom_z:.2f}"
    with BuildPart() as horn_bp:
        with Locations((175.0, -62.5, 105.5)):
            Cylinder(radius=12.5, height=3.0)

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
        "CONV_HD_01_Housing":  _apply_ssot(hd01_raw, tf["CONV_HD_01_Geared_Motor_Housing"]),
        "CONV_HD_02_Pinion":   _apply_ssot(pinion_raw, tf["CONV_HD_02_Pinion_17T"]),
        "CONV_HD_03_BullGear": _apply_ssot(bull_raw, tf["CONV_HD_03_Bull_Gear_51T"]),
        "CONV_HD_05_SlideBed": _apply_ssot(build_hd_full_slide_bed(), tf["CONV_HD_05_Full_Slide_Bed"]),
        "CONV_HD_06_Cover":    _apply_ssot(hd06_raw, tf["CONV_HD_06_Gearbox_Cover"]),
        "CONV_OPT_05a_Base":   _apply_ssot(build_opt_diverter_base_mg996r(), tf["CONV_OPT_05a_Diverter_Base_MG996R"]),
        "CONV_OPT_05b_Rest":   _apply_ssot(diverter_arm, tf["CONV_OPT_05b_Diverter_Arm_Rest"]),
        "CONV_OPT_05b_Gate":  _apply_ssot(diverter_arm, tf["CONV_OPT_05b_Diverter_Arm_Gate65"]),
        "CONV_OPT_05c_Chute":  _apply_ssot(build_opt_side_exit_chute(), tf["CONV_OPT_05c_Side_Exit_Chute"]),
        # Real COTS proxies (with accurate 9 mm round root + 15 mm D-flat NEMA 17 shaft & 5th 608ZZ!)
        "COTS_NEMA17_HD":      _apply_ssot(_make_nema17_cots(), tf["COTS_NEMA17_HD"]),
        "COTS_MG996R":         _apply_ssot(_make_mg996r_cots(), tf["COTS_MG996R_Diverter"]),
        "COTS_608ZZ_Drive_L":  b608.moved(Rot(90, 0, 0)).moved(Pos(0.0, -RAIL_Y, DECK_Z)),
        "COTS_608ZZ_Drive_R":  b608.moved(Rot(90, 0, 0)).moved(Pos(0.0,  RAIL_Y, DECK_Z)),
        "COTS_608ZZ_Outboard": b608.moved(Rot(90, 0, 0)).moved(Pos(0.0, -75.30, DECK_Z)),
        "COTS_25T_Alu_Horn":   horn_bp.part,
        "COTS_Drive_Shaft":    shaft_hd,
        # Chain envelopes
        "ENV_Upper_Chain_HD":  env_up_bp.part,
        "ENV_Return_Chain":    env_ret_bp.part,
    }

    # Named mutually-exclusive poses ONLY (note: COTS_Drive_Shaft & COTS_NEMA17_HD ARE checked against all bores!)
    skip_pairs = {
        frozenset(("CONV_OPT_05b_Rest", "CONV_OPT_05b_Gate")),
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

    # Gate 2B: Real Closed-Loop CONV_HD_04 Chain Mesh Verification at 0° and 15° phases (incl. COTS_NEMA17_HD & CONV_HD_06!)
    hd_loop_clash = 0.0
    hd_mm_max = 0.0
    all_hd_loop_links = []
    for phase_d in (0.0, 15.0):
        pins_hd, idl_deg = solve_closed_chain_pins(
            N_LINKS, CENTER_DIST, dc_mm=0.0, phase_deg=phase_d, eye_radius_mm=3.40
        )
        links_hd, mm_err, _ = place_chain_links_from_pins(hd_link, pins_hd)
        all_hd_loop_links.extend(links_hd)
        hd_mm_max = max(hd_mm_max, mm_err)
        spr_d_rot = build_conveyor_sprocket_step(True).moved(Rot(0, 15.0 + phase_d, 0)).moved(Pos(0.0, 0.0, DECK_Z))
        spr_i_rot = build_conveyor_sprocket_step(False).moved(Rot(0, 15.0 + phase_d + idl_deg, 0)).moved(Pos(CENTER_DIST, 0.0, DECK_Z))
        hd_targets = [
            ("CONV_HD_01_Housing", asm["CONV_HD_01_Housing"]),
            ("CONV_HD_06_Cover", asm["CONV_HD_06_Cover"]),
            ("COTS_NEMA17_HD", asm["COTS_NEMA17_HD"]),
            ("CONV_HD_02_Pinion", asm["CONV_HD_02_Pinion"]),
            ("CONV_HD_03_BullGear", asm["CONV_HD_03_BullGear"]),
            ("CONV_HD_05_SlideBed", asm["CONV_HD_05_SlideBed"]),
            ("CONV_15_Brace_Front", asm["CONV_15_Brace_Front"]),
            ("CONV_15_Brace_Rear", asm["CONV_15_Brace_Rear"]),
            ("CONV_01_Rail_L", asm["CONV_01_Rail_L"]),
            ("CONV_02_Rail_R", asm["CONV_02_Rail_R"]),
            ("CONV_04_Sprocket_D", spr_d_rot),
            ("CONV_05_Sprocket_I", spr_i_rot),
            ("VSlot_2020_L", asm["VSlot_2020_L"]),
            ("VSlot_2020_R", asm["VSlot_2020_R"]),
            ("CONV_OPT_05b_Rest", asm["CONV_OPT_05b_Rest"]),
            ("CONV_OPT_05b_Gate", asm["CONV_OPT_05b_Gate"]),
            ("CONV_OPT_05c_Chute", asm["CONV_OPT_05c_Chute"]),
        ]
        for idx, lk in enumerate(links_hd):
            vn = _intersection_volume(lk, links_hd[(idx + 1) % len(links_hd)])
            if vn >= 0.001:
                print(f"  [HD-Loop-Nb]  phase={phase_d:4.1f}° Link#{idx:02d} vs Next : {vn:.3f} mm³")
                hd_loop_clash += vn
                failures += 1
            for tname, tsol in hd_targets:
                vt = _intersection_volume(lk, tsol)
                if vt >= 0.001:
                    print(f"  [HD-Loop]     phase={phase_d:4.1f}° Link#{idx:02d} vs {tname}: {vt:.3f} mm³")
                    hd_loop_clash += vt
                    failures += 1
    from build123d import Compound
    from conveyor_rev_n_check import part, nylon_pin, wheel
    wheels = [Compound(children=list(wheel(code).values())) for code in ("04","05")]
    hd_nylon = part("HD_04_Heavy_Chain_Link_Nylon175").moved(Rot(180,0,90).inverse())
    pin = nylon_pin()
    peak = 0.
    for phase in (0, 7.5, 15, 22.5, 30):
        points, delta = solve_closed_chain_pins(N_LINKS, CENTER_DIST, phase_deg=phase, eye_radius_mm=3.40)
        links, _, _ = place_chain_links_from_pins(hd_nylon, points)
        targets = [obj for name,obj in hd_targets if "Sprocket" not in name]
        for x, angle, sprocket in [(0,phase,wheels[0]),(CENTER_DIST,phase+delta,wheels[1])]:
            targets.append(sprocket.moved(Pos(x,0,DECK_Z)*Rot(0,15+angle,0)))
        for i,(x,z) in enumerate(points):
            rod = pin.moved(Pos(x,0,z))
            for a,b in [(links[i-1],links[i]),(rod,links[i-1]),(rod,links[i])] + [
                    (a,b) for a in (links[i],rod) for b in targets]:
                peak = max(peak,_intersection_volume(a,b))
        print("HD nylon",phase,"max",repr(peak),"mm³",flush=True)
    failures += int(peak >= .001)
    hd_loop_ok = (hd_loop_clash < 0.001) and (hd_mm_max < 1e-5)
    print(f"  [HD-Loop]     44x CONV_HD_04 vs All HD/Motor/Cover (0°&15°): {'PASS (0.000 mm³)' if hd_loop_ok else f'FAIL ({hd_loop_clash:.3f} mm³)'}")
    if not hd_loop_ok:
        failures += 1

    print("\n" + "=" * 86)
    print("GATE 2C: EXPLICIT 3D B-REP HD & DIVERTER FASTENER / NUT VERIFICATION (9 GROUPS)")
    print("=" * 86)

    # 1. 4x ISO 4762 M3x10 SHCS in CONV_HD_06 -> COTS_NEMA17_HD (6.00 mm flange -> 4.00 mm <= 4.20 mm tap grip!)
    #    Inserted from +Y onto seat Y = -74.50 mm: head in [-74.50, -71.50], shank in [-84.50, -74.50].
    m3x10_shcs_raw = _make_shcs_along_z(d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0)
    # Rot(-90, 0, 0) maps +Z (head) -> +Y, -Z (shank) -> -Y!
    hd06_m3x10_screws = [
        m3x10_shcs_raw.moved(Rot(-90.0, 0.0, 0.0)).moved(Pos(dx, -74.50, 39.50 + dz))
        for dx in (-15.5, 15.5)
        for dz in (-15.5, 15.5)
    ]
    with BuildPart() as nema17_tap_cut_bp:
        for dx in (-15.5, 15.5):
            for dz in (-15.5, 15.5):
                with Locations(Pos(dx, -80.50 - 2.25, 39.50 + dz) * Rot(90.0, 0.0, 0.0)):
                    Cylinder(radius=1.55, height=4.50)
    nema17_tapped = asm["COTS_NEMA17_HD"] - nema17_tap_cut_bp.part

    m3x10_max_pen = max((-80.50) - s.bounding_box().min.Y for s in hd06_m3x10_screws)
    m3x10_min_pen = min((-80.50) - s.bounding_box().min.Y for s in hd06_m3x10_screws)
    m3x10_clash = 0.0
    for s in hd06_m3x10_screws:
        for tgt in (asm["CONV_HD_06_Cover"], asm["CONV_HD_01_Housing"], asm["CONV_HD_02_Pinion"], asm["CONV_HD_03_BullGear"], nema17_tapped):
            m3x10_clash = max(m3x10_clash, _intersection_volume(s, tgt))
    m3x10_ok = (3.00 <= m3x10_min_pen) and (m3x10_max_pen <= 4.20) and (m3x10_clash < 0.001)
    print(
        f"  [4x M3x10]    CONV_HD_06 -> NEMA 17 (pen={m3x10_max_pen:.2f}<=4.20mm) : "
        f"{'PASS' if m3x10_ok else 'FAIL'} (clash={m3x10_clash:.3f} mm³)"
    )
    if not m3x10_ok:
        failures += 1

    # 2. 4x ISO 4762 M3x16 SHCS + 4x ISO 4032 M3 captive nuts in CONV_HD_06 -> CONV_HD_01
    #    Seat Y = -65.50 (head in [-68.50, -65.50], shank in [-65.50, -49.50]); nut centered at Y = -51.10 ([-52.30, -49.90]).
    m3x16_raw = _make_shcs_along_z(d_shank=3.0, l_shank=16.0, d_head=5.5, h_head=3.0)
    cover_m3_clash = 0.0
    cover_m3_bounds_ok = True
    cover_targets = (
        asm["CONV_HD_06_Cover"],
        asm["CONV_HD_01_Housing"],
        asm["COTS_NEMA17_HD"],
        asm["CONV_HD_02_Pinion"],
        asm["CONV_HD_03_BullGear"],
        asm["CONV_11_Leg_Front"],
        asm["VSlot_2020_L"],
        asm["CONV_01_Rail_L"],
    )
    for bx, bz in COVER_BOLT_XZ:
        s_cov = m3x16_raw.moved(Rot(90.0, 0.0, 0.0)).moved(Pos(bx, -65.50, DECK_Z + bz))
        n_cov = m3_nut_y.moved(Pos(bx, -51.10, DECK_Z + bz))
        s_bb = s_cov.bounding_box()
        n_bb = n_cov.bounding_box()
        if not (s_bb.max.Y >= n_bb.max.Y + 0.30 and s_bb.min.Y >= -80.50):
            cover_m3_bounds_ok = False
        cover_m3_clash = max(cover_m3_clash, _intersection_volume(s_cov, n_cov))
        for tgt in cover_targets:
            cover_m3_clash = max(cover_m3_clash, _intersection_volume(s_cov, tgt), _intersection_volume(n_cov, tgt))
    cover_m3_ok = cover_m3_bounds_ok and (cover_m3_clash < 0.001)
    print(
        f"  [4x M3x16+M3] CONV_HD_06 -> CONV_HD_01 Cover Enclosure         : "
        f"{'PASS' if cover_m3_ok else 'FAIL'} (clash={cover_m3_clash:.3f} mm³)"
    )
    if not cover_m3_ok:
        failures += 1

    # 3. 1x DIN 916 M3x6 grub screw + 1x ISO 4032 M3 nut in CONV_HD_02_Pinion_17T (buried inside r_f = 9.0625 mm!)
    with BuildPart() as din916_m3x6_bp:
        with Locations(Pos(-5.05, 0.0, 9.70) * Rot(0.0, 90.0, 0.0)):
            Cylinder(radius=1.50, height=6.00)
    pinion_grub_local = din916_m3x6_bp.part
    pinion_grub_r_max = math.hypot(pinion_grub_local.bounding_box().min.X, pinion_grub_local.bounding_box().max.Y)
    pinion_grub_world = _apply_ssot(pinion_grub_local, tf["CONV_HD_02_Pinion_17T"])
    pinion_nut_world = _apply_ssot(m3_nut.moved(Pos(5.45, 0.0, 9.70)).moved(Rot(0, 0, 180.0)), tf["CONV_HD_02_Pinion_17T"])
    pinion_grub_clash = max(
        _intersection_volume(pinion_grub_world, asm["CONV_HD_02_Pinion"]),
        _intersection_volume(pinion_grub_world, asm["COTS_NEMA17_HD"]),
        _intersection_volume(pinion_grub_world, asm["CONV_HD_01_Housing"]),
        _intersection_volume(pinion_grub_world, asm["CONV_HD_06_Cover"]),
        _intersection_volume(pinion_grub_world, asm["CONV_HD_03_BullGear"]),
        _intersection_volume(pinion_nut_world, asm["CONV_HD_02_Pinion"]),
    )
    pinion_grub_ok = (pinion_grub_r_max <= 9.0625) and (pinion_grub_clash < 0.001)
    print(
        f"  [1x DIN916-6] CONV_HD_02_Pinion_17T (r_max={pinion_grub_r_max:.2f}<=9.06mm rf): "
        f"{'PASS' if pinion_grub_ok else 'FAIL'} (clash={pinion_grub_clash:.3f} mm³)"
    )
    if not pinion_grub_ok:
        failures += 1

    # 4. 2x DIN 916 M3x8 grub screws + 2x ISO 4032 M3 nuts in CONV_HD_03_Bull_Gear_51T (flush inside Ø26.0 mm hub)
    with BuildPart() as bull_hub_outside_bp:
        with Locations((0.0, 0.0, 20.00)):
            Cylinder(radius=30.0, height=10.0)
            Cylinder(radius=13.0, height=12.0, mode=Mode.SUBTRACT)
    bull_grub_clash = 0.0
    bull_grub_r_max = 0.0
    for ang_deg, r_contact in ((180.0, 3.55), (-90.0, 4.05)):
        r_mid = r_contact + 4.00
        with BuildPart() as g_bp:
            with Locations(Rot(0.0, 0.0, ang_deg) * Pos(r_mid, 0.0, 20.00) * Rot(0.0, 90.0, 0.0)):
                Cylinder(radius=1.50, height=8.00)
        g_loc = g_bp.part
        bull_grub_r_max = max(bull_grub_r_max, math.hypot(r_contact + 8.00, 1.50))
        bull_grub_clash = max(bull_grub_clash, _intersection_volume(g_loc, bull_hub_outside_bp.part))
        g_world = _apply_ssot(g_loc, tf["CONV_HD_03_Bull_Gear_51T"])
        n_world = _apply_ssot(m3_nut.moved(Pos(7.80, 0.0, 20.00)).moved(Rot(0.0, 0.0, ang_deg)), tf["CONV_HD_03_Bull_Gear_51T"])
        for tgt in (
            asm["CONV_HD_03_BullGear"],
            asm["COTS_Drive_Shaft"],
            asm["CONV_HD_01_Housing"],
            asm["CONV_HD_06_Cover"],
            asm["CONV_HD_02_Pinion"],
            asm["CONV_11_Leg_Front"],
        ):
            bull_grub_clash = max(bull_grub_clash, _intersection_volume(g_world, tgt))
        bull_grub_clash = max(bull_grub_clash, _intersection_volume(n_world, asm["CONV_HD_03_BullGear"]))
    bull_grub_ok = (bull_grub_r_max <= 13.00) and (bull_grub_clash < 0.001)
    print(
        f"  [2x DIN916-8] CONV_HD_03_Bull_Gear_51T (r_max={bull_grub_r_max:.2f}<=13.0mm): "
        f"{'PASS' if bull_grub_ok else 'FAIL'} (clash={bull_grub_clash:.3f} mm³)"
    )
    if not bull_grub_ok:
        failures += 1

    # 5. 4x ISO 4762 M4x20 SHCS + 4x ISO 4032 M4 hex nuts in CONV_HD_05 -> CONV_15
    m4x20_raw = _make_shcs_along_z(d_shank=4.0, l_shank=20.0, d_head=7.0, h_head=4.0)
    m4_nut_raw = _make_iso4032_m4_nut_xy()
    hd05_m4_clash = 0.0
    hd05_bounds_ok = True
    hd05_targets = (
        asm["CONV_HD_05_SlideBed"],
        asm["CONV_15_Brace_Front"],
        asm["CONV_15_Brace_Rear"],
        asm["CONV_01_Rail_L"],
        asm["CONV_02_Rail_R"],
        asm["ENV_Upper_Chain_HD"],
        asm["ENV_Return_Chain"],
    )
    for bx_w in (65.0, 176.0):
        for by_w in (-12.0, 12.0):
            s_m4 = m4x20_raw.moved(Pos(bx_w, by_w, 94.05))
            n_m4 = m4_nut_raw.moved(Pos(bx_w, by_w, 77.95))
            s_bb = s_m4.bounding_box()
            n_bb = n_m4.bounding_box()
            if not (s_bb.max.Z <= 107.15 - 8.0 and n_bb.min.Z >= 76.20 and s_bb.min.Z <= n_bb.min.Z - 1.5 and s_bb.min.Z >= 60.0):
                hd05_bounds_ok = False
            for tgt in hd05_targets:
                hd05_m4_clash = max(hd05_m4_clash, _intersection_volume(s_m4, tgt), _intersection_volume(n_m4, tgt))
    hd05_m4_ok = hd05_bounds_ok and (hd05_m4_clash < 0.001)
    print(
        f"  [4x M4x20+M4] CONV_HD_05 -> CONV_15 (head Z=98.05, tip Z=74.05): "
        f"{'PASS' if hd05_m4_ok else 'FAIL'} (clash={hd05_m4_clash:.3f} mm³)"
    )
    if not hd05_m4_ok:
        failures += 1

    # 6. 2x ISO 4762 M4x20 SHCS + 2x ISO 4032 M4 captive nuts in CONV_HD_01 -> CONV_01 vs 44x HD Chain
    m4_nut_y_raw = _make_iso4032_m4_nut_along_y()
    hd01_rail_clash = 0.0
    hd01_rail_bounds_ok = True
    hd01_rail_targets = (
        asm["CONV_HD_01_Housing"],
        asm["CONV_HD_06_Cover"],
        asm["CONV_01_Rail_L"],
        asm["CONV_HD_03_BullGear"],
        asm["CONV_HD_02_Pinion"],
        asm["CONV_04_Sprocket_D"],
        asm["ENV_Upper_Chain_HD"],
        asm["ENV_Return_Chain"],
    )
    for ex_w in (-25.0, 25.0):
        s_rail = m4x20_raw.moved(Rot(90.0, 0.0, 0.0)).moved(Pos(ex_w, -45.20, DECK_Z))
        n_rail = m4_nut_y_raw.moved(Pos(ex_w, -27.25, DECK_Z))
        s_bb = s_rail.bounding_box()
        n_bb = n_rail.bounding_box()
        if not (s_bb.max.Y >= n_bb.max.Y + 0.30 and s_bb.max.Y <= -25.00):
            hd01_rail_bounds_ok = False
        hd01_rail_clash = max(hd01_rail_clash, _intersection_volume(s_rail, n_rail))
        for tgt in hd01_rail_targets:
            hd01_rail_clash = max(hd01_rail_clash, _intersection_volume(s_rail, tgt), _intersection_volume(n_rail, tgt))
        for lk in all_hd_loop_links:
            hd01_rail_clash = max(hd01_rail_clash, _intersection_volume(s_rail, lk), _intersection_volume(n_rail, lk))
    hd01_rail_ok = hd01_rail_bounds_ok and (hd01_rail_clash < 0.001)
    print(
        f"  [2x M4x20+M4] CONV_HD_01 -> CONV_01 vs 44x HD Chain (tip Y=-25.20): "
        f"{'PASS' if hd01_rail_ok else 'FAIL'} (clash={hd01_rail_clash:.3f} mm³)"
    )
    if not hd01_rail_ok:
        failures += 1

    # 7. 4x ISO 4762 M3x12 SHCS + 4x ISO 4032 M3 nuts in MG996R -> CONV_OPT_05a
    m3x12_raw = _make_shcs_along_z(d_shank=3.0, l_shank=12.0, d_head=5.5, h_head=3.0)
    m3_nut_xy_raw = _make_iso4032_m3_nut_xy()
    with BuildPart() as mg996r_holes_bp:
        for sx_w in (140.5, 189.5):
            for sy_w in (-67.5, -57.5):
                with Locations((sx_w, sy_w, 83.25)):
                    Cylinder(radius=1.60, height=5.0)
    mg996r_drilled = asm["COTS_MG996R"] - mg996r_holes_bp.part
    opt05a_m3_clash = 0.0
    opt05a_m3_bounds_ok = True
    opt05a_m3_targets = (
        asm["CONV_OPT_05a_Base"],
        mg996r_drilled,
        asm["VSlot_2020_L"],
        asm["CONV_07_Gantry"],
        asm["CONV_11_Leg_Rear"],
    )
    for sx_w in (140.5, 189.5):
        for sy_w in (-67.5, -57.5):
            s_sv = m3x12_raw.moved(Pos(sx_w, sy_w, 84.50))
            n_sv = m3_nut_xy_raw.moved(Pos(sx_w, sy_w, 74.75))
            if not (s_sv.bounding_box().min.Z <= 73.60 and n_sv.bounding_box().max.Z <= 76.00):
                opt05a_m3_bounds_ok = False
            opt05a_m3_clash = max(opt05a_m3_clash, _intersection_volume(s_sv, n_sv))
            for tgt in opt05a_m3_targets:
                opt05a_m3_clash = max(opt05a_m3_clash, _intersection_volume(s_sv, tgt), _intersection_volume(n_sv, tgt))
    opt05a_m3_ok = opt05a_m3_bounds_ok and (opt05a_m3_clash < 0.001)
    print(
        f"  [4x M3x12+M3] MG996R -> CONV_OPT_05a (tip Z=72.50<=73.60)       : "
        f"{'PASS' if opt05a_m3_ok else 'FAIL'} (clash={opt05a_m3_clash:.3f} mm³)"
    )
    if not opt05a_m3_ok:
        failures += 1

    # 8. 2x ISO 4762 M3x20 SHCS in CONV_OPT_05b -> 25T Alu Disc Horn (Rest & Gate65)
    m3x20_raw = _make_shcs_along_z(d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0)
    opt05b_m3_clash = 0.0
    opt05b_m3_bounds_ok = True
    for arm_key, hole_offsets in (
        ("CONV_OPT_05b_Rest", [(-7.0, 0.0), (7.0, 0.0)]),
        ("CONV_OPT_05b_Gate", [(-7.0 * math.cos(math.radians(65.0)), -7.0 * math.sin(math.radians(65.0))), (7.0 * math.cos(math.radians(65.0)), 7.0 * math.sin(math.radians(65.0)))]),
    ):
        with BuildPart() as horn_holes_bp:
            for dx_h, dy_h in hole_offsets:
                with Locations((175.0 + dx_h, -62.5 + dy_h, 105.5)):
                    Cylinder(radius=1.55, height=4.0)
        horn_tapped = asm["COTS_25T_Alu_Horn"] - horn_holes_bp.part
        for dx_h, dy_h in hole_offsets:
            s_arm = m3x20_raw.moved(Pos(175.0 + dx_h, -62.5 + dy_h, 124.00))
            s_bb = s_arm.bounding_box()
            if not (s_bb.max.Z <= 134.0 - 6.0 and abs(s_bb.min.Z - 104.00) < 0.05):
                opt05b_m3_bounds_ok = False
            for tgt in (asm[arm_key], horn_tapped, asm["COTS_MG996R"], asm["CONV_OPT_05a_Base"], asm["ENV_Upper_Chain_HD"]):
                opt05b_m3_clash = max(opt05b_m3_clash, _intersection_volume(s_arm, tgt))
    opt05b_m3_ok = opt05b_m3_bounds_ok and (opt05b_m3_clash < 0.001)
    print(
        f"  [2x M3x20]    CONV_OPT_05b -> 25T Alu Horn (Rest & Gate65)      : "
        f"{'PASS' if opt05b_m3_ok else 'FAIL'} (clash={opt05b_m3_clash:.3f} mm³)"
    )
    if not opt05b_m3_ok:
        failures += 1

    # 9. 2x ISO 4762 M4x8 (05a) + 2x ISO 4762 M4x10 (05c) + 4x Series-20 M4 T-nuts -> VSlot_2020_L/R
    m4x8_raw = _make_shcs_along_z(d_shank=4.0, l_shank=8.0, d_head=7.0, h_head=4.0)
    m4x10_raw = _make_shcs_along_z(d_shank=4.0, l_shank=10.0, d_head=7.0, h_head=4.0)
    tnut_l_raw = _make_2020_m4_tnut_y(-1.0)
    tnut_r_raw = _make_2020_m4_tnut_y(1.0)
    vslot_opt_clash = 0.0
    vslot_opt_bounds_ok = True
    for vx_a in (161.0, 189.0):
        s_vs = m4x8_raw.moved(Rot(90.0, 0.0, 0.0)).moved(Pos(vx_a, -48.30, VSLOT_Z))
        t_vs = tnut_l_raw.moved(Pos(vx_a, -VSLOT_Y, VSLOT_Z))
        if not (-43.5 <= s_vs.bounding_box().max.Y <= -40.0 and s_vs.bounding_box().min.Y >= -52.60):
            vslot_opt_bounds_ok = False
        vslot_opt_clash = max(vslot_opt_clash, _intersection_volume(s_vs, t_vs))
        for tgt in (asm["CONV_OPT_05a_Base"], asm["VSlot_2020_L"], asm["COTS_MG996R"], asm["CONV_07_Gantry"], asm["CONV_11_Leg_Rear"]):
            vslot_opt_clash = max(vslot_opt_clash, _intersection_volume(s_vs, tgt), _intersection_volume(t_vs, tgt))
    for vx_c in (163.0, 187.0):
        s_vs = m4x10_raw.moved(Rot(-90.0, 0.0, 0.0)).moved(Pos(vx_c, 52.00, VSLOT_Z))
        t_vs = tnut_r_raw.moved(Pos(vx_c, VSLOT_Y, VSLOT_Z))
        if not (40.0 <= s_vs.bounding_box().min.Y <= 43.5):
            vslot_opt_bounds_ok = False
        vslot_opt_clash = max(vslot_opt_clash, _intersection_volume(s_vs, t_vs))
        for tgt in (asm["CONV_OPT_05c_Chute"], asm["VSlot_2020_R"], asm["CONV_02_Rail_R"], asm["CONV_07_Gantry"], asm["CONV_11_Leg_Rear"]):
            vslot_opt_clash = max(vslot_opt_clash, _intersection_volume(s_vs, tgt), _intersection_volume(t_vs, tgt))
    vslot_opt_ok = vslot_opt_bounds_ok and (vslot_opt_clash < 0.001)
    print(
        f"  [2xM4x8+2x10] CONV_OPT_05a & 05c -> VSlot_2020_L/R (+ 4x T-nuts): "
        f"{'PASS' if vslot_opt_ok else 'FAIL'} (clash={vslot_opt_clash:.3f} mm³)"
    )
    if not vslot_opt_ok:
        failures += 1

    print("\n" + "=" * 86)
    print("GATE 3: KEY VERIFIED PART WORLD BOUNDING BOXES (SSOT)")
    print("=" * 86)
    key_parts = [
        "CONV_HD_01_Housing",
        "CONV_HD_06_Cover",
        "CONV_HD_02_Pinion",
        "CONV_HD_03_BullGear",
        "CONV_HD_05_SlideBed",
        "CONV_15_Brace_Front",
        "CONV_15_Brace_Rear",
        "CONV_OPT_05a_Base",
        "CONV_OPT_05b_Rest",
        "CONV_OPT_05b_Gate",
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
    bb_bull = asm["CONV_HD_03_BullGear"].bounding_box()
    bb_cov = asm["CONV_HD_06_Cover"].bounding_box()
    bb_nema = asm["COTS_NEMA17_HD"].bounding_box()
    bb_gate = asm["CONV_OPT_05b_Gate"].bounding_box()
    g3_ok = (
        bb_bull.max.Z < 115.60
        and bb_cov.max.Z <= 116.60
        and bb_nema.min.Z >= 18.0
        and bb_nema.min.X >= -22.0
        and bb_gate.max.Y >= 24.0
    )
    print(f"  [Gate-3-Env]  Key Envelope Assertions (Bull<115.6, NEMA>=18.0Z, GateTipY>=24 belt edge): {'PASS' if g3_ok else 'FAIL'}")
    if not g3_ok:
        failures += 1

    # Gate 3-Div: POSITIVE diverter FUNCTION & 2D COULOMB TRANSPORT AUDIT of the 65 deg deflector gate:
    #   (a) puck slides along gate under belt drag: u_slide = cos(alpha) - mu_w*sin(alpha) > 0 (design mu_w <= 0.30)
    #   (b) full 2D Coulomb ODE transport (v_belt=60 mm/s, mu_belt=0.25, mu_wall=0.30, zero rolling, incl. 3.25 mm upstream
    #       arm half-thickness) reaches arm-tip release (s = 98 mm) BEFORE firmware DIVERTER_OPEN_AFTER_M12_MM (320.0 mm)
    #   (c) puck released at arm tip with centre >= 6 mm beyond chain edge (Y=24) & footprint inside OPT_05c floor walls
    #   (d) firmware .ino DIVERTER_OPEN_AFTER_M12_MM matches conveyor_params.yaml gate_open_after_m12_mm
    import re as _re
    import yaml as _yaml
    cfg_yaml = _yaml.safe_load((Path(__file__).resolve().parent / "conveyor_params.yaml").read_text(encoding="utf-8"))
    div_cfg = cfg_yaml["optional_diverter_mg996r"]
    mu_design = float(div_cfg["max_wall_friction_mu"])
    gate_close_mm = float(div_cfg["gate_close_after_m12_mm"])
    gate_open_mm = float(div_cfg["gate_open_after_m12_mm"])
    ino_txt = (Path(__file__).resolve().parent.parent / "06_firmware/esp32/aams_conveyor_esp32_firmware.ino").read_text(encoding="utf-8")
    m_open = _re.search(r"DIVERTER_OPEN_AFTER_M12_MM\s*=\s*([0-9.]+)f", ino_txt)
    m_deg = _re.search(r"DIVERTER_GATE_DEG\s*=\s*([0-9.]+)f", ino_txt)
    fw_open_mm = float(m_open.group(1)) if m_open else -1.0
    fw_gate_deg = float(m_deg.group(1)) if m_deg else -1.0

    tf_gate = tf["CONV_OPT_05b_Diverter_Arm_Gate65"]
    alpha_deg = -float(tf_gate["rot_xyz_deg"][2])
    alpha = math.radians(alpha_deg)
    piv_x, piv_y = float(tf_gate["pos_mm"][0]), float(tf_gate["pos_mm"][1])
    arm_len, puck_r, m12_x = 98.0, 17.5, 135.0
    tip_x, tip_y = piv_x + arm_len * math.cos(alpha), piv_y + arm_len * math.sin(alpha)
    rel_x, rel_y = tip_x - puck_r * math.sin(alpha), tip_y + puck_r * math.cos(alpha)

    # Worst-case 2D vector Coulomb ODE integration (zero rolling, mu_belt=0.25, mu_wall=mu_design=0.30, v_belt=60 mm/s)
    # checked for BOTH centerline (t_half=0) and finite upstream paddle face (t_half=3.25 mm):
    u_slide = math.cos(alpha) - mu_design * math.sin(alpha)
    worst_belt_to_release_mm = 0.0
    for t_half in (0.0, 3.25):
        r_eff = puck_r + t_half
        x_hit = piv_x + (abs(piv_y) * math.cos(alpha) - r_eff) / math.sin(alpha)
        s_pos = (x_hit - piv_x) * math.cos(alpha) + (0.0 - piv_y) * math.sin(alpha)
        v_b, g_mm, mu_b, dt_s = 60.0, 9810.0, 0.25, 0.0005
        vp = 0.5 * v_b * math.cos(alpha)
        t_el = (x_hit - m12_x) / v_b
        while s_pos < arm_len and t_el < 20.0:
            vrx = vp * math.cos(alpha) - v_b
            vry = vp * math.sin(alpha)
            vrm = math.hypot(vrx, vry) + 1e-12
            fb_x, fb_y = -mu_b * g_mm * (vrx / vrm), -mu_b * g_mm * (vry / vrm)
            n_mag = max(0.0, -(-fb_x * math.sin(alpha) + fb_y * math.cos(alpha)))
            ft_b = fb_x * math.cos(alpha) + fb_y * math.sin(alpha)
            vp = max(0.0, vp + (ft_b - (mu_design * n_mag if vp > 0.0 else 0.0)) * dt_s)
            s_pos += vp * dt_s
            t_el += dt_s
        worst_belt_to_release_mm = max(worst_belt_to_release_mm, t_el * v_b)

    # OPT_05c floor walls: local X in [-13.0, -9.5] (upstream) and [46.5, 50.0] (downstream catch wall)
    ch_x = float(tf["CONV_OPT_05c_Side_Exit_Chute"]["pos_mm"][0])
    floor_in_lo, floor_in_hi = ch_x - 9.5, ch_x + 46.5
    slide_ok = u_slide > 0.10 and (worst_belt_to_release_mm <= gate_open_mm - 10.0) and (gate_close_mm < 15.0)
    fw_sync_ok = abs(fw_open_mm - gate_open_mm) < 1e-3 and abs(fw_gate_deg - alpha_deg) < 1e-3
    reach_ok = rel_y >= 30.0
    chute_ok = (rel_x - puck_r) >= floor_in_lo and (rel_x + puck_r) <= floor_in_hi
    deflect_ok = 0.0 < alpha_deg < 90.0 and tip_x > piv_x
    g3d_ok = slide_ok and fw_sync_ok and reach_ok and chute_ok and deflect_ok
    print(
        f"  [Gate-3-Div]  alpha={alpha_deg:.1f} deg, mu_w<={mu_design:.2f} (u={u_slide:.3f}), "
        f"2D-Coulomb release={worst_belt_to_release_mm:.1f}mm < hold={gate_open_mm:.0f}mm (FW={fw_open_mm:.0f}mm), "
        f"release=({rel_x:.1f}, {rel_y:+.1f}), footprint X=[{rel_x-puck_r:.1f}, {rel_x+puck_r:.1f}] in [{floor_in_lo:.1f}, {floor_in_hi:.1f}] : "
        f"{'PASS' if g3d_ok else 'FAIL'}"
    )
    if not g3d_ok:
        failures += 1

    # Gate 3-Swing: the arm swinging 0 -> 65 deg must clear EVERY other solid at intermediate angles
    swing_max = 0.0
    swing_worst = ""
    for ang in (10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 65.0):
        arm_ang = _apply_ssot(diverter_arm, {"pos_mm": tf_gate["pos_mm"], "rot_xyz_deg": [180.0, 0.0, -ang]})
        for k_t, solid_t in asm.items():
            if k_t.startswith("CONV_OPT_05b") or k_t == "COTS_25T_Alu_Horn":
                continue
            v_sw = _intersection_volume(arm_ang, solid_t)
            if v_sw > swing_max:
                swing_max, swing_worst = v_sw, f"{k_t}@{ang:.0f}deg"
    swing_ok = swing_max < 0.001
    print(
        f"  [Gate-3-Swing] OPT_05b swing 10..65 deg vs all {len(asm) - 3} solids: max clash={swing_max:.3f} mm³ "
        f"{('(' + swing_worst + ')') if swing_worst else ''} : {'PASS' if swing_ok else 'FAIL'}"
    )
    if not swing_ok:
        failures += 1

    print("\n" + "=" * 86)
    print("GATE 4: POSITIVE MECHANICAL FUNCTION & ENGAGEMENT AUDIT")
    print("=" * 86)

    # 4.1 Pinion M3x6 positive D-flat engagement (>2.0 mm³ bite, measured planar D-flat normal, 0 bore clash, >=3.5 mm margins)
    nema_y = float(tf["COTS_NEMA17_HD"]["pos_mm"][1])   # -80.50
    nema_z = float(tf["COTS_NEMA17_HD"]["pos_mm"][2])   #  39.50
    pin_screw_y = float(tf["CONV_HD_02_Pinion_17T"]["pos_mm"][1]) + 9.70  # -64.00
    # Extract the actual planar D-flat face from COTS_NEMA17_HD B-Rep solid (no hardcoded normals!)
    dflat_faces = [
        f for f in asm["COTS_NEMA17_HD"].faces().filter_by(GeomType.PLANE)
        if f.bounding_box().min.Y < -60.0 and f.bounding_box().max.Y > -68.0
        and abs(f.center().X - (-2.00)) < 0.25 and abs(f.center().Z - nema_z) < 1.0
    ]
    assert len(dflat_faces) == 1, f"Expected 1 planar D-flat face on COTS_NEMA17_HD, found {len(dflat_faces)}"
    df_face = dflat_faces[0]
    df_bb = df_face.bounding_box()
    dflat_margin_root = pin_screw_y - df_bb.min.Y
    dflat_margin_tip = df_bb.max.Y - pin_screw_y
    n_vec = df_face.normal_at(df_face.center())
    dflat_normal = (n_vec.X, n_vec.Y, n_vec.Z)
    pin_screw_axis = (1.0, 0.0, 0.0)
    perp_dot = abs(sum(a * b for a, b in zip(pin_screw_axis, dflat_normal)))
    with BuildPart() as pin_bite_bp:
        with Locations(Pos(-4.45, pin_screw_y, nema_z) * Rot(0, 90, 0)):
            Cylinder(radius=1.50, height=6.00)
    with BuildPart() as nema_unflatted_shaft_bp:
        with Locations(Pos(0.0, nema_y + 12.00, nema_z) * Rot(90, 0, 0)):
            Cylinder(radius=2.50, height=24.00)
    vol_pin_dshaft = _intersection_volume(pin_bite_bp.part, asm["COTS_NEMA17_HD"])
    vol_pin_round = _intersection_volume(pin_bite_bp.part, nema_unflatted_shaft_bp.part)
    vol_pin_bore_clash = _intersection_volume(pin_bite_bp.part, asm["CONV_HD_02_Pinion"])
    g4_1_ok = (
        vol_pin_dshaft > 2.0
        and vol_pin_round > 2.0
        and vol_pin_bore_clash < 0.001
        and abs(perp_dot - 1.0) < 1e-5
        and dflat_margin_root >= 3.5
        and dflat_margin_tip >= 3.5
    )
    print(
        f"  [4.1 Pinion-SetScrew] Bite={vol_pin_dshaft:.2f} mm³ (>2.0), BoreClash={vol_pin_bore_clash:.4f}, |n·u|={perp_dot:.4f}, "
        f"D-flat margins=[{dflat_margin_root:.2f}, {dflat_margin_tip:.2f}]>=3.5mm : {'PASS' if g4_1_ok else 'FAIL'}"
    )
    if not g4_1_ok:
        failures += 1

    # 4.2 Bull Gear 2x M3x8 & Real Base Sprocket/Encoder Set-Screws (both 0.000 mm³ hub bore clash AND >2.0 mm³ shaft bite!)
    bull_screw_y = float(tf["CONV_HD_03_Bull_Gear_51T"]["pos_mm"][1]) + 20.00  # -50.50
    bull_end_margin_min = min(bull_screw_y - HD_SHAFT_Y_MIN, HD_SHAFT_Y_MAX - bull_screw_y)
    with BuildPart() as bull_bite1_bp:
        with Locations(Pos(-6.95, bull_screw_y, DECK_Z) * Rot(0, 90, 0)):
            Cylinder(radius=1.50, height=8.00)
    with BuildPart() as bull_bite2_bp:
        with Locations((0.0, bull_screw_y, DECK_Z + 4.00 - 0.55 + 4.00)):
            Cylinder(radius=1.50, height=8.00)
    vol_bull_1 = _intersection_volume(bull_bite1_bp.part, asm["COTS_Drive_Shaft"])
    vol_bull_2 = _intersection_volume(bull_bite2_bp.part, asm["COTS_Drive_Shaft"])
    vol_bull_unflatted = _intersection_volume(bull_bite1_bp.part, shaft_hd_round)
    bull_bore_clash = max(
        _intersection_volume(bull_bite1_bp.part, asm["CONV_HD_03_BullGear"]),
        _intersection_volume(bull_bite2_bp.part, asm["CONV_HD_03_BullGear"]),
    )

    # Real CONV_04 (2x 90° at Y=±13.5, Rot(0,-15/-105,0)), CONV_05 (2x 90° at X=CENTER_DIST, Y=±13.5), and CONV_08 (Y=39.5) grubs!
    with BuildPart() as idler_shaft_bp:
        with Locations(Pos(CENTER_DIST, 5.50, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=4.00, height=95.00)  # Y in [-42.0, +53.0]
    enc_placed = build_conveyor_encoder_wheel().moved(Pos(CENTER_DIST, 52.5, DECK_Z))
    with BuildPart() as local_grub8_bp:
        with Locations((0.0, 0.0, 7.45)):
            Cylinder(radius=1.50, height=8.00)
    c04_g1 = local_grub8_bp.part.moved(Pos(0.0, -13.5, 0.0)).moved(Rot(0, -15.0, 0)).moved(Pos(0.0, 0.0, DECK_Z))
    c04_g2 = local_grub8_bp.part.moved(Pos(0.0,  13.5, 0.0)).moved(Rot(0, -105.0, 0)).moved(Pos(0.0, 0.0, DECK_Z))
    c05_g1 = local_grub8_bp.part.moved(Pos(0.0, -13.5, 0.0)).moved(Rot(0, -15.0, 0)).moved(Pos(CENTER_DIST, 0.0, DECK_Z))
    c05_g2 = local_grub8_bp.part.moved(Pos(0.0,  13.5, 0.0)).moved(Rot(0, -105.0, 0)).moved(Pos(CENTER_DIST, 0.0, DECK_Z))
    with BuildPart() as c08_bite_bp:
        with Locations((CENTER_DIST, 52.5 - 13.0, DECK_Z + 6.45)):
            Cylinder(radius=1.50, height=6.00)

    vol_c04 = min(_intersection_volume(c04_g1, asm["COTS_Drive_Shaft"]), _intersection_volume(c04_g2, asm["COTS_Drive_Shaft"]))
    vol_c05 = min(_intersection_volume(c05_g1, idler_shaft_bp.part), _intersection_volume(c05_g2, idler_shaft_bp.part))
    vol_c08 = _intersection_volume(c08_bite_bp.part, idler_shaft_bp.part)
    base_bore_clash = max(
        _intersection_volume(c04_g1, asm["CONV_04_Sprocket_D"]),
        _intersection_volume(c04_g2, asm["CONV_04_Sprocket_D"]),
        _intersection_volume(c05_g1, asm["CONV_05_Sprocket_I"]),
        _intersection_volume(c05_g2, asm["CONV_05_Sprocket_I"]),
        _intersection_volume(c08_bite_bp.part, enc_placed),
    )
    g4_2_ok = (
        min(vol_bull_1, vol_bull_2, vol_bull_unflatted, vol_c04, vol_c05, vol_c08) > 2.0
        and max(bull_bore_clash, base_bore_clash) < 0.001
        and bull_end_margin_min >= 4.0
    )
    print(
        f"  [4.2 Bull+Base-Grubs] Bull=({vol_bull_1:.2f}, {vol_bull_2:.2f} mm³, end_margin={bull_end_margin_min:.1f}>=4mm), "
        f"04/05/08=({vol_c04:.2f}/{vol_c05:.2f}/{vol_c08:.2f} mm³, BoreClash={max(bull_bore_clash, base_bore_clash):.4f}) : {'PASS' if g4_2_ok else 'FAIL'}"
    )
    if not g4_2_ok:
        failures += 1

    # 4.3 Axial shaft bore engagement >= 95% in BOTH CONV_HD_02 & CONV_HD_03
    pin_bb = asm["CONV_HD_02_Pinion"].bounding_box()
    bull_bb = asm["CONV_HD_03_BullGear"].bounding_box()
    pin_bore_len = pin_bb.max.Y - pin_bb.min.Y
    pin_eng_len = min(pin_bb.max.Y, df_bb.max.Y) - max(pin_bb.min.Y, nema_y)
    pin_eng_pct = 100.0 * pin_eng_len / pin_bore_len
    bull_bore_len = bull_bb.max.Y - bull_bb.min.Y
    bull_eng_len = min(bull_bb.max.Y, HD_SHAFT_Y_MAX) - max(bull_bb.min.Y, HD_SHAFT_Y_MIN)
    bull_eng_pct = 100.0 * bull_eng_len / bull_bore_len
    g4_3_ok = (pin_eng_pct >= 95.0) and (bull_eng_pct >= 95.0)
    print(
        f"  [4.3 Bore-Engagement] Pinion={pin_eng_pct:.1f}% ({pin_eng_len:.1f}/{pin_bore_len:.1f}mm), "
        f"Bull={bull_eng_pct:.1f}% ({bull_eng_len:.1f}/{bull_bore_len:.1f}mm) >=95% : {'PASS' if g4_3_ok else 'FAIL'}"
    )
    if not g4_3_ok:
        failures += 1

    # 4.4 8-Phase Involute 17T:51T Mesh Check + Measured B-Rep Center Distance & Positive Tooth-Blocking Torque Transfer!
    pitch_deg = 360.0 / PINION_TEETH
    mesh_max_clash = 0.0
    pin_orient = pinion_raw.moved(Rot(-90.0, 0.0, 0.0))
    bull_orient = bull_raw.moved(Rot(-90.0, 0.0, 0.0))
    pin_pos = tf["CONV_HD_02_Pinion_17T"]["pos_mm"]
    bull_pos = tf["CONV_HD_03_Bull_Gear_51T"]["pos_mm"]
    for k in range(8):
        th = k * pitch_deg / 8.0
        p_k = pin_orient.moved(Rot(0.0, th, 0.0)).moved(Pos(*pin_pos))
        b_k = bull_orient.moved(Rot(0.0, -th / 3.0, 0.0)).moved(Pos(*bull_pos))
        mesh_max_clash = max(mesh_max_clash, _intersection_volume(p_k, b_k))

    # Measure exact placed XZ mathematical cylinder axis distance from OpenCASCADE BRepAdaptor_Surface!
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    pin_cyls = [f for f in asm["CONV_HD_02_Pinion"].faces() if f.geom_type == GeomType.CYLINDER and abs(f.radius - 2.60) < 0.05]
    bull_cyls = [f for f in asm["CONV_HD_03_BullGear"].faces() if f.geom_type == GeomType.CYLINDER and abs(f.radius - 4.08) < 0.05]
    assert pin_cyls and bull_cyls, "Missing cylindrical bore faces in HD_02 / HD_03"
    pin_axis_loc = BRepAdaptor_Surface(pin_cyls[0].wrapped).Cylinder().Axis().Location()
    bull_axis_loc = BRepAdaptor_Surface(bull_cyls[0].wrapped).Cylinder().Axis().Location()
    axis_center_dist = math.hypot(bull_axis_loc.X() - pin_axis_loc.X(), bull_axis_loc.Z() - pin_axis_loc.Z())
    cx_pin = 0.5 * (pin_bb.min.X + pin_bb.max.X)
    cz_pin = 0.5 * (pin_bb.min.Z + pin_bb.max.Z)
    cx_bull = 0.5 * (bull_bb.min.X + bull_bb.max.X)
    cz_bull = 0.5 * (bull_bb.min.Z + bull_bb.max.Z)
    actual_center_dist = math.hypot(cx_bull - cx_pin, cz_bull - cz_pin)
    r_a1_meas = 0.25 * ((pin_bb.max.X - pin_bb.min.X) + (pin_bb.max.Z - pin_bb.min.Z))
    r_a2_meas = 0.25 * ((bull_bb.max.X - bull_bb.min.X) + (bull_bb.max.Z - bull_bb.min.Z))
    radial_addendum_overlap = (r_a1_meas + r_a2_meas) - axis_center_dist

    pin_teeth_y = (pin_bb.min.Y, pin_bb.min.Y + 15.20)
    bull_teeth_y = (bull_bb.min.Y, bull_bb.min.Y + GEAR_FACE_WIDTH_MM)
    axial_tooth_overlap = max(0.0, min(pin_teeth_y[1], bull_teeth_y[1]) - max(pin_teeth_y[0], bull_teeth_y[0]))

    # Positive tooth-blocking torque-transfer test: holding pinion fixed at 0° while rotating bull gear +3.0° MUST
    # produce > 5.0 mm³ solid tooth-to-tooth interference (proving real physical tooth engagement, impossible if separated!).
    p_fixed = pin_orient.moved(Pos(*pin_pos))
    b_blocked = bull_orient.moved(Rot(0.0, 3.0, 0.0)).moved(Pos(*bull_pos))
    tooth_block_vol = _intersection_volume(p_fixed, b_blocked)

    g4_4_ok = (
        mesh_max_clash < 0.001
        and abs(axis_center_dist - GEAR_CENTER_DIST_MM) < 0.01
        and abs(actual_center_dist - GEAR_CENTER_DIST_MM) < 0.15
        and abs(axial_tooth_overlap - 12.00) < 0.05
        and radial_addendum_overlap >= 2.00
        and tooth_block_vol > 5.0
    )
    print(
        f"  [4.4 8-Phase-Mesh]    MaxClash={mesh_max_clash:.4f} mm³, C_axis={axis_center_dist:.3f}mm (BBox={actual_center_dist:.2f}), "
        f"AxialOverlap={axial_tooth_overlap:.2f}mm, AddendumOverlap={radial_addendum_overlap:.2f}>=2.0mm, "
        f"ToothBlock={tooth_block_vol:.2f}>5.0mm³ : {'PASS' if g4_4_ok else 'FAIL'}"
    )
    if not g4_4_ok:
        failures += 1

    # 4.5 Straddle-Bearing, Below-Belt Z_max & 100% XZ Enclosure Silhouette Check
    b_in_bb = asm["COTS_608ZZ_Drive_L"].bounding_box()
    b_out_bb = asm["COTS_608ZZ_Outboard"].bounding_box()
    eng_608_in = min(b_in_bb.max.Y, HD_SHAFT_Y_MAX) - max(b_in_bb.min.Y, HD_SHAFT_Y_MIN)
    eng_608_out = min(b_out_bb.max.Y, HD_SHAFT_Y_MAX) - max(b_out_bb.min.Y, HD_SHAFT_Y_MIN)
    straddle_ok = (b_out_bb.max.Y < bull_bb.min.Y) and (bull_bb.max.Y < b_in_bb.min.Y)
    bull_z_max = bull_bb.max.Z
    with BuildPart() as sil_bp:
        _extrude_gearbox_outer_silhouette(y_start=-82.0, thickness_y=40.0)
    sil_world = sil_bp.part.moved(Pos(0.0, 0.0, DECK_Z))
    protrude_pin = _solid_volume(asm["CONV_HD_02_Pinion"] - sil_world)
    protrude_bull = _solid_volume(asm["CONV_HD_03_BullGear"] - sil_world)
    g4_5_ok = (
        straddle_ok
        and eng_608_in >= 6.50
        and eng_608_out >= 6.50
        and bull_z_max < 115.60
        and protrude_pin < 0.001
        and protrude_bull < 0.001
    )
    print(
        f"  [4.5 Straddle+Guard]  608ZZ_in={eng_608_in:.1f}mm, 608ZZ_out={eng_608_out:.1f}mm (>=6.5), "
        f"BullZ={bull_z_max:.2f}<115.6, Protrude={max(protrude_pin, protrude_bull):.3f}mm³ : {'PASS' if g4_5_ok else 'FAIL'}"
    )
    if not g4_5_ok:
        failures += 1

    # 4.6 SHA-256 Parity Check on web/public/models/conveyor/ vs canonical STL directories + 0 stale 18T/54T files
    stale_found = []
    for d in (WEB_STL_DIR, HD_STL_DIR, STD_STL_DIR, TRANSFORMS_JSON.parent / "stl", TRANSFORMS_JSON.parent / "step", HD_STL_DIR.parent / "step"):
        for pat in ("*18T*", "*54T*"):
            stale_found.extend(str(p.name) for p in d.glob(pat))
    required_web_stls = [
        "CONV_01_Frame_Side_L.stl",
        "CONV_01A_Frame_Side_L_Front.stl",
        "CONV_01M_Frame_Side_L_Mid_150mm.stl",
        "CONV_01B_Frame_Side_L_Rear.stl",
        "CONV_02_Frame_Side_R.stl",
        "CONV_02A_Frame_Side_R_Front.stl",
        "CONV_02M_Frame_Side_R_Mid_150mm.stl",
        "CONV_02B_Frame_Side_R_Rear.stl",
        "CONV_03_Motor_Mount.stl",
        "CONV_04_Drive_Sprocket_12T.stl",
        "CONV_05_Idler_Sprocket_12T.stl",
        "CONV_06_Chain_Link.stl",
        "CONV_07_Sensor_Gantry.stl",
        "CONV_08_Encoder_Wheel_20Slot.stl",
        "CONV_09_Electronics_Box_ESP32.stl",
        "CONV_10_Sorting_Chute_End.stl",
        "CONV_11_Support_Leg_x2.stl",
        "CONV_12_Workpiece_Puck_35mm.stl",
        "CONV_13_Electronics_Box_Lid.stl",
        "CONV_14_Tensioner_Slider_x2",
        "CONV_15_Cross_Brace_x2.stl",
        "CONV_OPT_01_Inductive_M12_Mount.stl",
        "CONV_OPT_02_TCS34725_Color_Sensor_Mount.stl",
        "CONV_OPT_03_VL53L0X_ToF_Laser_Mount.stl",
        "CONV_OPT_04_HCSR04_Ultrasonic_Mount.stl",
        "CONV_HD_01_Geared_Motor_Housing.stl",
        "CONV_HD_02_Pinion_17T.stl",
        "CONV_HD_03_Bull_Gear_51T.stl",
        "CONV_HD_04_Heavy_Chain_Link.stl",
        "CONV_HD_05_Full_Slide_Bed.stl",
        "CONV_HD_06_Gearbox_Cover.stl",
        "CONV_OPT_05a_Diverter_Base_MG996R.stl",
        "CONV_OPT_05b_Diverter_Arm.stl",
        "CONV_OPT_05c_Side_Exit_Chute.stl",
    ]
    required_web_stls = [s if s.endswith(".stl") else f"{s}.stl" for s in required_web_stls]
    sha_mismatches = []
    web_files = sorted(WEB_STL_DIR.glob("*.stl"))
    web_names = {wf.name for wf in web_files}
    if len(web_files) != len(required_web_stls) or web_names != set(required_web_stls):
        for req in required_web_stls:
            if req not in web_names:
                sha_mismatches.append(f"MISSING:{req}")
        for extra in sorted(web_names - set(required_web_stls)):
            sha_mismatches.append(f"EXTRA:{extra}")
    pub_tf = HD_STL_DIR.parent / "hd_assembly_transforms.json"
    if not pub_tf.exists() or _sha256(pub_tf) != _sha256(TRANSFORMS_JSON):
        sha_mismatches.append("TRANSFORMS_JSON_SYNC_FAIL")
    for wf in web_files:
        if (HD_STL_DIR / wf.name).exists():
            canon = HD_STL_DIR / wf.name
        elif (STD_STL_DIR / wf.name).exists():
            canon = STD_STL_DIR / wf.name
        elif (STD_STL_DIR / "optional_addons" / wf.name).exists():
            canon = STD_STL_DIR / "optional_addons" / wf.name
        else:
            sha_mismatches.append(f"ORPHAN:{wf.name}")
            continue
        if _sha256(wf) != _sha256(canon):
            sha_mismatches.append(f"HASH_DIFF:{wf.name}")
    g4_6_ok = (len(stale_found) == 0) and (len(sha_mismatches) == 0) and (len(web_files) == len(required_web_stls))
    print(
        f"  [4.6 Web-STL-SHA256]  {len(web_files)}/{len(required_web_stls)} STLs SHA-256 identical, {len(stale_found)} stale files : "
        f"{'PASS' if g4_6_ok else f'FAIL ({stale_found + sha_mismatches})'}"
    )
    if not g4_6_ok:
        failures += 1

    print("\n" + "=" * 86)
    if failures == 0:
        print("GATES 1, 2, 2B, 2C, 3 & 4 POSITIVE MECHANICAL FUNCTION AUDIT: 100% PASS!")
        print("RESULT: 100% PASS — 0.000 mm³ B-REP INTERFERENCE ACROSS ENTIRE HD + DIVERTER ASSEMBLY!")
        print("=" * 86)
        return 0
    print(f"RESULT: FAIL — {failures} issue(s) detected!")
    print("=" * 86)
    return 1


if __name__ == "__main__":
    sys.exit(main())
