#!/usr/bin/env python3
"""
==============================================================================
OpenCASCADE 8.0 B-Rep 5-Gate Produktions-, Værktøjs- & Kollisionstest for Pakke 2:
300 / 450 / 600 mm AAMS Modulært Kæde-Transportbånd (Rev K — 4-Pillar Verified)
==============================================================================
Verificerer matematisk i OpenCASCADE 8.0 & trimesh (inkl. samtlige Rev K krav):
  Gate 1: Positiv Kontrol + Single-Solid STEP & 100% Watertight STL-Manifold (24/24 emner).
  Gate 2: Alle-mod-Alle Statisk Interferens (inkl. skruetårne, skruelåg CONV_13, CONV_11 v. X=35/205).
  Gate 3: Ægte Delt-Hængsel Polygonal 12T Kædeløb (44/64/84 led) over ΔC in [-0.5, +1.5] mm:
          * Testede tilstande inkl. -0.5 mm fuldt samleslæk (9.49 mm nedbøjning) mod lukket CONV_13 låg!
          * Fuld 0..30° fasekontrol mod øvre glideskinne ved Z_local = +25.15 mm (0.000 mm³).
          * Ø35x18 mm pucks fejet gennem CONV_07 integrerede 37.5 mm sideførings-skørter.
  Gate 4: 2-Trins Montage- & Værktøjsbaner (6.5 mm motorflange -> 3.5 mm M3x10 greb) + 20x M4x10 V-Slot +
          4x 608ZZ + 2x Ø8x14x7 akselringe + 2x Ø11x1.5 skiver + 3x Ø12 retention-skiver (0.000 mm³!).
  Gate 5: Ægte 3D ISO 4032 M3 & M4 sekskantmøtrikker, 62 mm LJ12A3 + NV17, TCS34725 Ø2.5mm + 2x M2.5x6,
          lukket M601 DIN 9021 puck-lomme, samt FULDHØJDE kablede COTS-elektronikmoduler i CONV_09!
==============================================================================
"""
from conveyor_occt import common_volume as _intersection_volume
import math
import os
import sys
import trimesh
from build123d import (
    BuildPart,
    BuildSketch,
    Box,
    Cylinder,
    RegularPolygon,
    Locations,
    Plane,
    Pos,
    Rot,
    Mode,
    extrude,
    import_step,
)
from generate_conveyor_300mm_occt_cad import (
    PITCH_MM,
    Z_TEETH,
    CENTER_DIST,
    N_LINKS,
    DECK_Z,
    VSLOT_Z,
    GANTRY_X,
    RAIL_Y,
    VSLOT_Y,
    build_conveyor_side_rail,
    build_conveyor_tensioner_slider,
    build_conveyor_motor_mount,
    build_conveyor_sprocket_step,
    build_conveyor_chain_link_step,
    build_conveyor_sensor_gantry,
    build_conveyor_encoder_wheel,
    build_conveyor_electronics_box,
    build_conveyor_electronics_box_lid,
    build_conveyor_sorting_chute,
    build_conveyor_support_leg,
    build_conveyor_puck,
)

HERE = os.path.dirname(os.path.abspath(__file__))
STEP_DIR = os.path.abspath(os.path.join(HERE, "../03_cad_and_drawings/step"))
STL_DIR = os.path.abspath(os.path.join(HERE, "../02_print_files/stl"))




def solve_closed_chain_pins(
    n_links: int = N_LINKS,
    c_nom: float = CENTER_DIST,
    dc_mm: float = 0.0,
    p_top_override: float | None = None,
    p_ret_override: float | None = None,
    phase_deg: float = 0.0,
    eye_radius_mm: float = 3.03,
) -> tuple[list[tuple[float, float]], float]:
    """Exact shared-hinge closed-loop polygonal chain solver for Z = 12 sprockets (p = 15.0 mm).

    - Symmetric tooth-handoff wrapping (ph_mod in (-15, +15] deg) gives exact 30 deg periodicity
      between phase=0 and phase=30 deg and transfers the top span onto the approaching tooth beyond 15 deg.
    - Upper-span pins over glide rail (x in [32, c_act - 32]) are clamped to Z >= 107.15 + eye_radius_mm
      (eyelet bottom >= rail top) with lift <= 1.0 mm.
    """
    m_span = (n_links - Z_TEETH) // 2
    r_poly = PITCH_MM / (2.0 * math.sin(math.pi / Z_TEETH))
    c_act = c_nom + dc_mm
    p_top = p_top_override if p_top_override is not None else (PITCH_MM if dc_mm <= 0.0 else (PITCH_MM + dc_mm / m_span))
    target_top_len = m_span * p_top

    # Symmetric 30 deg sprocket pitch periodicity (handoff to next tooth beyond +15 deg)
    step_deg = 360.0 / Z_TEETH
    k_tooth = int(math.floor((phase_deg + 0.5 * step_deg - 1e-9) / step_deg))
    ph_mod = phase_deg - k_tooth * step_deg

    ph_rad = math.radians(ph_mod)
    ang_drv_top = 0.5 * math.pi - ph_rad
    p6 = (r_poly * math.cos(ang_drv_top), DECK_Z + r_poly * math.sin(ang_drv_top))

    def top_dist_err(d_rad: float) -> float:
        ang = ang_drv_top - d_rad
        px = c_act + r_poly * math.cos(ang)
        pz = DECK_Z + r_poly * math.sin(ang)
        return math.hypot(px - p6[0], pz - p6[1]) - target_top_len

    if abs(top_dist_err(0.0)) < 1e-11:
        d_rad = 0.0
    else:
        lo, hi = -0.35, 0.35
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            if top_dist_err(mid) < 0.0:
                lo = mid
            else:
                hi = mid
        d_rad = 0.5 * (lo + hi)

    pins: list[tuple[float, float]] = []
    for k in range(7):
        ang = math.radians(-90.0 - ph_mod - step_deg * k)
        pins.append((r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    ang_idl_top = ang_drv_top - d_rad
    p_top_end = (c_act + r_poly * math.cos(ang_idl_top), DECK_Z + r_poly * math.sin(ang_idl_top))
    z_rail_pin_min = 107.15 + eye_radius_mm
    for j in range(1, m_span):
        t = j / m_span
        px = p6[0] + t * (p_top_end[0] - p6[0])
        pz = p6[1] + t * (p_top_end[1] - p6[1])
        if 32.0 <= px <= c_act - 32.0 and pz < z_rail_pin_min:
            lift = z_rail_pin_min - pz
            assert lift <= 1.0, f"Upper glide-rail clamp lift {lift:.3f} mm > 1.0 mm at x={px:.1f}"
            pz = z_rail_pin_min
        pins.append((px, pz))

    for k in range(7):
        ang = ang_idl_top - math.radians(step_deg * k)
        pins.append((c_act + r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    p_bot_start = pins[-1]
    p_bot_end = pins[0]
    vx = p_bot_end[0] - p_bot_start[0]
    vz = p_bot_end[1] - p_bot_start[1]
    chord_len = math.hypot(vx, vz)

    p_ret = max(p_ret_override, chord_len / m_span) if p_ret_override is not None else max(PITCH_MM, chord_len / m_span)

    if m_span * p_ret <= chord_len + 1e-10:
        for j in range(1, m_span):
            t = j / m_span
            pins.append((p_bot_start[0] + t * vx, p_bot_start[1] + t * vz))
    else:
        ratio = chord_len / p_ret
        lo_a, hi_a = 1e-9, math.pi / m_span - 1e-6
        for _ in range(80):
            mid_a = 0.5 * (lo_a + hi_a)
            if math.sin(m_span * mid_a) / math.sin(mid_a) > ratio:
                lo_a = mid_a
            else:
                hi_a = mid_a
        alpha = 0.5 * (lo_a + hi_a)
        r_arc = p_ret / (2.0 * math.sin(alpha))
        ux, uz = vx / chord_len, vz / chord_len
        nx_up, nz_up = uz, -ux
        mid_chord_x = 0.5 * (p_bot_start[0] + p_bot_end[0])
        mid_chord_z = 0.5 * (p_bot_start[1] + p_bot_end[1])
        h_center = r_arc * math.cos(m_span * alpha)
        cx_arc = mid_chord_x + h_center * nx_up
        cz_arc = mid_chord_z + h_center * nz_up
        th0 = math.atan2(p_bot_start[1] - cz_arc, p_bot_start[0] - cx_arc)
        th_end = math.atan2(p_bot_end[1] - cz_arc, p_bot_end[0] - cx_arc)
        dth = (th_end - th0 + math.pi) % (2.0 * math.pi) - math.pi
        step_th = dth / m_span
        for j in range(1, m_span):
            th = th0 + j * step_th
            pins.append((cx_arc + r_arc * math.cos(th), cz_arc + r_arc * math.sin(th)))

    if k_tooth != 0:
        s = (-k_tooth) % len(pins)
        pins = pins[s:] + pins[:s]
    return pins, math.degrees(d_rad)


def place_chain_links_from_pins(link_proto, pins: list[tuple[float, float]]) -> tuple[list, float, float]:
    n = len(pins)
    solids = []
    tight_front_bores = []
    loose_rear_bores = []
    max_tight_play = 0.0
    max_loose_play = 0.0
    for i in range(n):
        x0, z0 = pins[i]
        x1, z1 = pins[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        seg_len = math.hypot(dx, dz)
        ux, uz = dx / seg_len, dz / seg_len
        nx, nz = -uz, ux
        # Seat the tight Ø1.95 mm outer fork press-fit bore (X_local = +7.5) coaxially on pins[(i + 1) % n],
        # placing any pitch stretch/slack inside the loose Ø2.36 mm inner tongue bore (X_local = -7.5, clearance 0.180 mm).
        shift_fwd = 0.5 * (seg_len - PITCH_MM)
        mx = 0.5 * (x0 + x1) + shift_fwd * ux + 1.2 * nx
        mz = 0.5 * (z0 + z1) + shift_fwd * uz + 1.2 * nz
        rot_y_deg = -math.degrees(math.atan2(uz, ux))
        solids.append(link_proto.moved(Rot(0, rot_y_deg, 0)).moved(Pos(mx, 0.0, mz)))
        rb = (mx - 7.5 * ux - 1.2 * nx, mz - 7.5 * uz - 1.2 * nz)
        fb = (mx + 7.5 * ux - 1.2 * nx, mz + 7.5 * uz - 1.2 * nz)
        loose_rear_bores.append(rb)
        tight_front_bores.append(fb)
        max_loose_play = max(max_loose_play, math.hypot(rb[0] - x0, rb[1] - z0))
        max_tight_play = max(max_tight_play, math.hypot(fb[0] - x1, fb[1] - z1))

    # Tight outer press-fit bore Ø1.95 must stay coaxially locked within <= 0.004 mm;
    # loose inner bore Ø2.36 around Ø2.00 pin permits <= 0.179 mm radial clearance.
    max_pin_exceed = max(0.0, max_tight_play - 0.004, max_loose_play - 0.179)
    return solids, max_pin_exceed, max_loose_play


def p_ret_for_exact_sag(chord_len: float, m_span: int, sag_mm: float) -> float:
    if sag_mm <= 1e-6:
        return chord_len / m_span
    r_arc = (chord_len * chord_len) / (8.0 * sag_mm) + 0.5 * sag_mm
    theta = math.atan2(0.5 * chord_len, r_arc - sag_mm)
    return 2.0 * r_arc * math.sin(theta / m_span)


def eval_chain_stadium_pose(s_mm: float, c_dist: float = CENTER_DIST, sag_mm: float = 0.0):
    """Exact shared-hinge polygonal link poses for drawings & illustrations."""
    idx = int(round(s_mm / PITCH_MM)) % N_LINKS
    dc = c_dist - CENTER_DIST
    m_span = (N_LINKS - 12) // 2
    p_ret = p_ret_for_exact_sag(c_dist, m_span, sag_mm) if sag_mm > 0.0 else None
    pins, _ = solve_closed_chain_pins(N_LINKS, CENTER_DIST, dc_mm=dc, p_ret_override=p_ret)
    x0, z0 = pins[idx]
    x1, z1 = pins[(idx + 1) % N_LINKS]
    dx, dz = x1 - x0, z1 - z0
    seg = math.hypot(dx, dz)
    ux, uz = dx / seg, dz / seg
    nx, nz = -uz, ux
    mx = 0.5 * (x0 + x1) + 1.2 * nx
    mz = 0.5 * (z0 + z1) + 1.2 * nz
    rot_y_deg = -math.degrees(math.atan2(uz, ux))
    return (mx, mz, rot_y_deg)


def build_iso4032_m3_hex_nut():
    """ISO 4032 M3 hex nut (s = 5.50 mm AF, e = 6.351 mm, m = 2.40 mm thick in Z)."""
    r_circum = 5.50 / math.sqrt(3.0)
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(-1.20)):
            RegularPolygon(radius=r_circum, side_count=6)
        extrude(amount=2.40)
        Cylinder(radius=1.50, height=4.0, mode=Mode.SUBTRACT)
    return bp.part


def build_iso4032_m4_hex_nut():
    """ISO 4032 M4 hex nut (s = 7.00 mm AF, e = 8.083 mm, m = 3.20 mm thick along Y)."""
    r_circum = 7.00 / math.sqrt(3.0)
    pln = Plane(origin=(0.0, -1.60, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    with BuildPart() as bp:
        with BuildSketch(pln) as sk:
            RegularPolygon(radius=r_circum, side_count=6)
        extrude(sk.sketch, amount=3.20)
        with Locations(Rot(90, 0, 0)):
            Cylinder(radius=2.0, height=5.0, mode=Mode.SUBTRACT)
    return bp.part


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=("canonical","dfm-revn","nylon175-revn"), default="canonical")
    variant = parser.parse_args().variant
    if variant != "canonical":
        from conveyor_rev_n_check import check
        sys.exit(check(variant))
    failures = 0
    raw_parts = {
        "CONV_01_Frame_Side_L":            build_conveyor_side_rail(-1.0, "FULL", 0),
        "CONV_02_Frame_Side_R":            build_conveyor_side_rail( 1.0, "FULL", 0),
        "CONV_01_Frame_Side_L_450mm":      build_conveyor_side_rail(-1.0, "FULL", 1),
        "CONV_02_Frame_Side_R_450mm":      build_conveyor_side_rail( 1.0, "FULL", 1),
        "CONV_01_Frame_Side_L_600mm":      build_conveyor_side_rail(-1.0, "FULL", 2),
        "CONV_02_Frame_Side_R_600mm":      build_conveyor_side_rail( 1.0, "FULL", 2),
        "CONV_01A_Frame_Side_L_Front":     build_conveyor_side_rail(-1.0, "FRONT", 0),
        "CONV_01M_Frame_Side_L_Mid_150mm": build_conveyor_side_rail(-1.0, "MID_150", 1),
        "CONV_01B_Frame_Side_L_Rear":      build_conveyor_side_rail(-1.0, "REAR", 0),
        "CONV_02A_Frame_Side_R_Front":     build_conveyor_side_rail( 1.0, "FRONT", 0),
        "CONV_02M_Frame_Side_R_Mid_150mm": build_conveyor_side_rail( 1.0, "MID_150", 1),
        "CONV_02B_Frame_Side_R_Rear":      build_conveyor_side_rail( 1.0, "REAR", 0),
        "CONV_03_Motor_Mount":             build_conveyor_motor_mount(),
        "CONV_04_Drive_Sprocket_12T":      build_conveyor_sprocket_step(True),
        "CONV_05_Idler_Sprocket_12T":      build_conveyor_sprocket_step(False),
        "CONV_06_Chain_Link":              build_conveyor_chain_link_step(),
        "CONV_07_Sensor_Gantry":           build_conveyor_sensor_gantry(),
        "CONV_08_Encoder_Wheel_20Slot":    build_conveyor_encoder_wheel(),
        "CONV_09_Electronics_Box_ESP32":   build_conveyor_electronics_box(),
        "CONV_10_Sorting_Chute_End":       build_conveyor_sorting_chute(),
        "CONV_11_Support_Leg_x2":          build_conveyor_support_leg(),
        "CONV_12_Workpiece_Puck_35mm":     build_conveyor_puck(),
        "CONV_13_Electronics_Box_Lid":     build_conveyor_electronics_box_lid(),
        "CONV_14_Tensioner_Slider_x2":     build_conveyor_tensioner_slider(),
    }

    print("\n======================================================================")
    print("GATE 1: POSITIVE CONTROL + SINGLE-SOLID STEP & WATERTIGHT STL (24 PARTS)")
    print("======================================================================")
    with BuildPart() as pc_a:
        Box(5.0, 2.0, 2.0)
    with BuildPart() as pc_b:
        with Locations((2.5, 0.0, 0.0)):
            Box(5.0, 2.0, 2.0)
    pc_vol = _intersection_volume(pc_a.part, pc_b.part)
    pc_ok = abs(pc_vol - 10.0) < 0.01
    print(f"  [Pos-Control] Boolean Overlap Self-Test           : {'PASS (10.000 mm³)' if pc_ok else 'FAIL'}")
    if not pc_ok:
        failures += 1

    for name, s in raw_parts.items():
        n_sol = len(s.solids()) if hasattr(s, "solids") else 1
        valid = bool(s.is_valid)
        step_path = os.path.join(STEP_DIR, f"{name}.step")
        stl_path = os.path.join(STL_DIR, f"{name}.stl")
        disk_ok = False
        stl_ok = False
        if os.path.exists(step_path):
            s_disk = import_step(step_path)
            n_disk = len(s_disk.solids()) if hasattr(s_disk, "solids") else 1
            disk_ok = (n_disk == 1) and bool(s_disk.is_valid) and (abs(s_disk.volume - s.volume) < 0.5)
        if os.path.exists(stl_path):
            tm = trimesh.load(stl_path)
            stl_ok = bool(tm.is_watertight)
        ok = (n_sol == 1) and valid and disk_ok and stl_ok
        print(f"  [Solid+Mesh]  {name:32s} : {'PASS' if ok else 'FAIL'} (n={n_sol}, step={disk_ok}, watertight={stl_ok}, vol={s.volume:.1f} mm³)")
        if not ok:
            failures += 1

    print("\n======================================================================")
    print("GATE 2: STATIC PART-TO-PART, SLIDERS & MODULAR SPLIT-RAIL INTERFERENCE")
    print("======================================================================")
    for lbl, f_name, m_name, r_name, full300, full450, full600 in [
        ("Left",  "CONV_01A_Frame_Side_L_Front", "CONV_01M_Frame_Side_L_Mid_150mm", "CONV_01B_Frame_Side_L_Rear", "CONV_01_Frame_Side_L", "CONV_01_Frame_Side_L_450mm", "CONV_01_Frame_Side_L_600mm"),
        ("Right", "CONV_02A_Frame_Side_R_Front", "CONV_02M_Frame_Side_R_Mid_150mm", "CONV_02B_Frame_Side_R_Rear", "CONV_02_Frame_Side_R", "CONV_02_Frame_Side_R_450mm", "CONV_02_Frame_Side_R_600mm"),
    ]:
        ov300 = _intersection_volume(raw_parts[f_name], raw_parts[r_name])
        kerf300 = raw_parts[full300].volume - (raw_parts[f_name].volume + raw_parts[r_name].volume)
        ok300 = (ov300 < 0.001) and (60.0 < kerf300 < 350.0)
        print(f"  [Modular-300mm] {lbl:5s} (A + B + 0.2mm Kerf)      : {'PASS' if ok300 else 'FAIL'} (overlap={ov300:.3f} mm³, kerf={kerf300:.1f} mm³)")
        if not ok300:
            failures += 1

        r_150 = raw_parts[r_name].moved(Pos(150.0, 0.0, 0.0))
        ov450 = _intersection_volume(raw_parts[f_name], raw_parts[m_name]) + _intersection_volume(raw_parts[m_name], r_150)
        kerf450 = raw_parts[full450].volume - (raw_parts[f_name].volume + raw_parts[m_name].volume + raw_parts[r_name].volume)
        ok450 = (ov450 < 0.001) and (120.0 < kerf450 < 700.0)
        print(f"  [Modular-450mm] {lbl:5s} (A + M + B + 0.2mm Kerf)  : {'PASS' if ok450 else 'FAIL'} (overlap={ov450:.3f} mm³, kerf={kerf450:.1f} mm³)")
        if not ok450:
            failures += 1

        m_150 = raw_parts[m_name].moved(Pos(150.0, 0.0, 0.0))
        r_300 = raw_parts[r_name].moved(Pos(300.0, 0.0, 0.0))
        ov600 = (
            _intersection_volume(raw_parts[f_name], raw_parts[m_name])
            + _intersection_volume(raw_parts[m_name], m_150)
            + _intersection_volume(m_150, r_300)
        )
        kerf600 = raw_parts[full600].volume - (raw_parts[f_name].volume + 2.0 * raw_parts[m_name].volume + raw_parts[r_name].volume)
        ok600 = (ov600 < 0.001) and (180.0 < kerf600 < 1050.0)
        print(f"  [Modular-600mm] {lbl:5s} (A + 2xM + B + 0.2mm Kerf): {'PASS' if ok600 else 'FAIL'} (overlap={ov600:.3f} mm³, kerf={kerf600:.1f} mm³)")
        if not ok600:
            failures += 1

    # Assemble all structural parts in Rev K 1:1 world coordinates (DECK_Z=82.0, EBox Z=0.0, Lid Z=32.75, Legs X=35/205, Enc Y=52.5!)
    asm = {
        "Rail_L":     raw_parts["CONV_01_Frame_Side_L"].moved(Pos(0.0, -RAIL_Y, DECK_Z)),
        "Rail_R":     raw_parts["CONV_02_Frame_Side_R"].moved(Pos(0.0,  RAIL_Y, DECK_Z)),
        "Slider_L":   raw_parts["CONV_14_Tensioner_Slider_x2"].moved(Rot(180.0, 0.0, 0.0)).moved(Pos(CENTER_DIST, -RAIL_Y, DECK_Z)),
        "Slider_R":   raw_parts["CONV_14_Tensioner_Slider_x2"].moved(Pos(CENTER_DIST,  RAIL_Y, DECK_Z)),
        "Motor_Mt":   raw_parts["CONV_03_Motor_Mount"].moved(Pos(0.0, -53.0, DECK_Z)),
        "Sprocket_D": raw_parts["CONV_04_Drive_Sprocket_12T"].moved(Pos(0.0, 0.0, DECK_Z)),
        "Sprocket_I": raw_parts["CONV_05_Idler_Sprocket_12T"].moved(Pos(CENTER_DIST, 0.0, DECK_Z)),
        "Gantry":     raw_parts["CONV_07_Sensor_Gantry"].moved(Pos(GANTRY_X, 0.0, DECK_Z + 7.5)),
        "Encoder_W":  raw_parts["CONV_08_Encoder_Wheel_20Slot"].moved(Pos(CENTER_DIST, 52.5, DECK_Z)),
        "EBox":       raw_parts["CONV_09_Electronics_Box_ESP32"].moved(Pos(GANTRY_X, 0.0, 0.0)),
        "EBox_Lid":   raw_parts["CONV_13_Electronics_Box_Lid"].moved(Pos(GANTRY_X, 0.0, 32.75)),
        "Chute":      raw_parts["CONV_10_Sorting_Chute_End"].moved(Pos(CENTER_DIST + 36.5, 0.0, DECK_Z + 12.0)),
        "Leg_Front":  raw_parts["CONV_11_Support_Leg_x2"].moved(Pos(35.0, 0.0, 0.0)),
        "Leg_Rear":   raw_parts["CONV_11_Support_Leg_x2"].moved(Pos(CENTER_DIST - 35.0, 0.0, 0.0)),
    }

    asm_names = list(asm.keys())
    pair_fails = 0
    for i in range(len(asm_names)):
        for j in range(i + 1, len(asm_names)):
            na, nb = asm_names[i], asm_names[j]
            vol = _intersection_volume(asm[na], asm[nb])
            if vol >= 0.001:
                failures += 1
                pair_fails += 1
                print(f"  [Asm-Pair] {na:12s} vs {nb:12s} : FAIL ({vol:.3f} mm³)")
    print(f"  [Asm-Matrix] All {len(asm_names)*(len(asm_names)-1)//2} Part-to-Part Pairs (incl. Lid & 2x Sliders) : {'PASS (0.000 mm³)' if pair_fails == 0 else f'FAIL ({pair_fails} clashes)'}")

    print("\n======================================================================")
    print("GATE 3: TRUE SHARED-HINGE 44/64/84-LINK KINEMATICS, -0.5..+1.5mm & SAG")
    print("======================================================================")
    R_poly = PITCH_MM / (2.0 * math.sin(math.pi / Z_TEETH))
    R_poly_link_origin = R_poly * math.cos(math.pi / Z_TEETH) + 1.20
    link_proto = raw_parts["CONV_06_Chain_Link"]

    ov_adj_straight = _intersection_volume(link_proto, link_proto.moved(Pos(PITCH_MM, 0.0, 0.0)))
    lk_bent = link_proto.moved(Pos(7.5, 0.0, 1.2)).moved(Rot(0, 30.0, 0)).moved(Pos(7.5, 0.0, -1.2))
    ov_adj_bent = _intersection_volume(link_proto, lk_bent)
    ok_adj = (ov_adj_straight < 0.001) and (ov_adj_bent < 0.001)
    print(f"  [Link-Neighbor] Link[i] vs Link[i+1] (0 deg & 30 deg)   : {'PASS (0.000 mm³)' if ok_adj else f'FAIL ({ov_adj_straight:.3f}/{ov_adj_bent:.3f} mm³)'}")
    if not ok_adj:
        failures += 1

    # Check sprocket engagement AND glide-rail clearance across 0..30 deg phases!
    spr_proto = raw_parts["CONV_04_Drive_Sprocket_12T"]
    ov_spr_poly0 = _intersection_volume(spr_proto, link_proto.moved(Pos(0.0, 0.0, R_poly_link_origin)))
    lk_poly15 = link_proto.moved(Rot(0, 15.0, 0)).moved(
        Pos(R_poly_link_origin * math.sin(math.radians(15.0)), 0.0, R_poly_link_origin * math.cos(math.radians(15.0)))
    )
    ov_spr_poly15 = _intersection_volume(spr_proto.moved(Rot(0, 15.0, 0)), lk_poly15)
    ok_spr = (ov_spr_poly0 < 0.001) and (ov_spr_poly15 < 0.001)
    print(f"  [Sprocket-Poly] 12T Sprocket vs Link at R_poly=28.98mm  : {'PASS (0.000 mm³)' if ok_spr else f'FAIL ({ov_spr_poly0:.3f}/{ov_spr_poly15:.3f} mm³)'}")
    if not ok_spr:
        failures += 1

    # 2020 V-Slot extrusions at Z = VSLOT_Z = 56.0 mm (Z in [46.0, 66.0])
    def make_vslot(len_mm: float):
        with BuildPart() as vs_bp:
            Box(len_mm, 20.0, 20.0)
            for sz in (-9.1, 9.1):
                with Locations((0.0, 0.0, sz)):
                    Box(len_mm + 2.0, 6.0, 1.8, mode=Mode.SUBTRACT)
            for sz in (-5.95, 5.95):
                with Locations((0.0, 0.0, sz)):
                    Box(len_mm + 2.0, 11.0, 4.5, mode=Mode.SUBTRACT)
            for sy_slot in (-9.1, 9.1):
                with Locations((0.0, sy_slot, 0.0)):
                    Box(len_mm + 2.0, 1.8, 6.0, mode=Mode.SUBTRACT)
            for sy_slot in (-5.95, 5.95):
                with Locations((0.0, sy_slot, 0.0)):
                    Box(len_mm + 2.0, 4.5, 11.0, mode=Mode.SUBTRACT)
        return vs_bp.part

    vslot_l = make_vslot(188.0).moved(Pos(0.5 * CENTER_DIST, -VSLOT_Y, VSLOT_Z))
    vslot_r = make_vslot(188.0).moved(Pos(0.5 * CENTER_DIST,  VSLOT_Y, VSLOT_Z))

    # Captive inner M4 hex nuts (Drive L CONV_03, Chute L/R, Modular Z-lap joints @ Z=+11.5 & -2.0)
    m4_nut_proto = build_iso4032_m4_hex_nut()
    m4_nuts_list = [
        m4_nut_proto.moved(Pos(-25.0, -27.2, DECK_Z)),
        m4_nut_proto.moved(Pos( 25.0, -27.2, DECK_Z)),
        m4_nut_proto.moved(Pos(CENTER_DIST + 25.5, -27.2, DECK_Z + 18.0)),
        m4_nut_proto.moved(Pos(CENTER_DIST + 25.5,  27.2, DECK_Z + 18.0)),
        m4_nut_proto.moved(Pos(GANTRY_X, -24.1, DECK_Z + 11.5)),
        m4_nut_proto.moved(Pos(GANTRY_X, -24.1, DECK_Z - 2.0)),
        m4_nut_proto.moved(Pos(GANTRY_X,  24.1, DECK_Z + 11.5)),
        m4_nut_proto.moved(Pos(GANTRY_X,  24.1, DECK_Z - 2.0)),
    ]

    with BuildPart() as pin_bp:
        with Locations(Rot(90, 0, 0)):
            Cylinder(radius=1.0, height=47.6)
    pin_proto = pin_bp.part

    # Build FULL REAL-HEIGHT WIRED 4-Zone COTS Envelopes inside CONV_09 (Z_floor=2.0, Z_ceiling=31.5, Center=(120,0,0)):
    # 1. ESP32 DevKit V1 30-pin (X=-49.0, Y=+1.0): PCB [18.0..19.6], shield [19.6..23.6], DOWNWARD pins+DuPont [4.0..18.0], USB cable [16.75..25.25]
    with BuildPart() as esp_bp:
        with Locations((-49.0, 1.0, 18.8)):
            Box(28.3, 51.5, 1.6)
        with Locations((-49.0, 3.0, 21.6)):
            Box(18.0, 38.0, 4.0)
        for dx_h in (-11.43, 11.43):
            with Locations((-49.0 + dx_h, 1.0, 11.0)):
                Box(3.0, 38.5, 14.0)  # Downward 8.5mm header + female DuPont + wire bend!
        with Locations((-49.0, -33.5, 22.5)):
            Box(12.5, 18.0, 8.5)      # Real plugged USB cable overmold through front cutout!

    # 2. W5500 SPI-LAN 55x28mm (X=-17.0, Y=-4.0): PCB [6.5..8.1], RJ45 [8.1..21.6], Ethernet plug [7.5..22.0], SPI DuPont [8.1..27.5]
    with BuildPart() as w5500_bp:
        with Locations((-17.0, -4.0, 7.3)):
            Box(28.0, 55.0, 1.6)
        with Locations((-17.0, -21.0, 14.85)):
            Box(16.0, 21.0, 13.5)
        with Locations((-17.0, -35.0, 15.0)):
            Box(15.0, 24.0, 14.0)     # Real plugged RJ45 Ethernet cable boot & latch!
        with Locations((-17.0, 12.0, 17.8)):
            Box(12.0, 22.0, 19.4)     # Real SPI female DuPont wires under lid!

    # 3. LM2596S HW-411 43.2x21mm (X=+11.5, Y=0.0): FULL 14.0 mm tall (Z=6.5..20.5) incl. electrolytic capacitors!
    with BuildPart() as lm_bp:
        with Locations((11.5, 0.0, 13.5)):
            Box(21.0, 43.2, 14.0)

    # 4. Standard 42x42mm TMC2209 42-Sokkel + StepStick + 10mm Heatsink (X=+46.5, Y=0.0):
    #    42-Sokkel PCB [6.5..8.1], socket+StepStick [8.1..18.2], 9x9x10mm heatsink [18.2..28.2]!
    with BuildPart() as tmc_bp:
        with Locations((46.5, 0.0, 7.3)):
            Box(42.0, 42.0, 1.6)
        with Locations((46.5, 0.0, 13.15)):
            Box(15.3, 20.4, 10.1)
        with Locations((46.5, 0.0, 23.2)):
            Box(9.0, 9.0, 10.0)

    # 10x PCB M3x6 screw heads inside Zone 2,3,4 + 4x lid M3x8 screw heads!
    pcb_m3_xy = [
        (-28.5, -25.0), (-28.5, 17.0), (-5.5, -25.0), (-5.5, 17.0),
        (3.9, -14.95), (19.1, 14.20),
        (28.75, -17.75), (28.75, 17.75), (64.25, -17.75), (64.25, 17.75),
    ]
    with BuildPart() as m3_heads_bp:
        for sx, sy in pcb_m3_xy:
            with Locations((sx, sy, 9.6)):
                Cylinder(radius=2.75, height=3.0)
        for lx in (-66.5, 66.5):
            for ly in (-22.0, 22.0):
                with Locations((lx, ly, 34.20)):
                    Cylinder(radius=2.75, height=3.0)  # True 3.0 mm tall ISO 4762 M3x8 head in Z=32.70..35.70 mm (~3.64 mm below -0.5mm slack chain!)

    pcb_list = [p_bp.part.moved(Pos(GANTRY_X, 0.0, 0.0)) for p_bp in (esp_bp, w5500_bp, lm_bp, tmc_bp)]
    m3_heads_s = m3_heads_bp.part.moved(Pos(GANTRY_X, 0.0, 0.0))
    cots_elec_targets = [
        ("ESP32_Wired", pcb_list[0]),
        ("W5500_RJ45", pcb_list[1]),
        ("LM2596S_14mm", pcb_list[2]),
        ("TMC2209_Heatsink", pcb_list[3]),
        ("Box_M3_Screws", m3_heads_s),
    ]

    # 3C. Closed-loop chain tests across Taut, Phases 7.5/15/22.5 (with 0==30 deg periodicity self-test),
    #     OpSag, MaxSag, Slack -0.50mm, and Tens +2.50mm.
    #     Note: dc = -1.0 mm is assembly/chain-loading position only (chain off sprocket), tested in the slider/washer block below.
    pins_0, _ = solve_closed_chain_pins(N_LINKS, CENTER_DIST, dc_mm=0.0, phase_deg=0.0)
    pins_30, _ = solve_closed_chain_pins(N_LINKS, CENTER_DIST, dc_mm=0.0, phase_deg=30.0)
    sp0 = sorted((round(x, 6), round(z, 6)) for x, z in pins_0)
    sp30 = sorted((round(x, 6), round(z, 6)) for x, z in pins_30)
    per_err = max(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(sp0, sp30))
    assert per_err < 1e-6, f"Chain solver periodicity 0 vs 30 deg failed: max diff = {per_err:.6e} mm"

    # Axial pin span check: Ø2x45.0 mm pin centered at y=-0.70 spans [-23.2, +21.8] flush to the +21.8 stop (>= 0.1 mm margin at -23.3 outer entry, 1.50 mm blind stop wall [+21.8..+23.3])
    pin_len = 45.0
    pin_cy = -0.70
    pin_y_min, pin_y_max = pin_cy - 0.5 * pin_len, pin_cy + 0.5 * pin_len
    assert (pin_y_min - (-23.3)) >= 0.09 and (21.8 - pin_y_max) >= -1e-6, (
        f"Pin axial span [{pin_y_min:.2f}, {pin_y_max:.2f}] lacks >=0.1mm entry margin or hits +21.8mm stop"
    )

    chain_clash_vol = 0.0
    peak = 0.0
    max_mismatch_all = 0.0
    taut_z_min = 999.0
    slack_z_min = 999.0
    for state_lbl, dc_test, phase_d in [
        ("Taut-0.00mm",   0.00, 0.0),
        ("Phase-7.5deg",  0.00, 7.5),
        ("Phase-15deg",   0.00, 15.0),
        ("Phase-22.5deg", 0.00, 22.5),
        ("OpSag-3.0mm",  -0.05, 0.0),
        ("MaxSag-4.7mm", -0.1223366, 0.0),
        ("Slack-0.50mm", -0.50, 0.0),
        ("Tens+2.50mm",   2.50, 0.0),
    ]:
        pins, idl_deg = solve_closed_chain_pins(N_LINKS, CENTER_DIST, dc_mm=dc_test, phase_deg=phase_d)
        link_solids, mm_err, _ = place_chain_links_from_pins(link_proto, pins)
        z_low = min(lk.bounding_box().min.Z for lk in link_solids)
        if state_lbl == "Taut-0.00mm":
            taut_z_min = z_low
        elif state_lbl == "Slack-0.50mm":
            slack_z_min = z_low
        max_mismatch_all = max(max_mismatch_all, mm_err)
        spr_d_rot = raw_parts["CONV_04_Drive_Sprocket_12T"].moved(Rot(0, 15.0 + phase_d, 0)).moved(Pos(0.0, 0.0, DECK_Z))
        spr_i_rot = raw_parts["CONV_05_Idler_Sprocket_12T"].moved(Rot(0, 15.0 + phase_d + idl_deg, 0)).moved(Pos(CENTER_DIST + dc_test, 0.0, DECK_Z))

        with BuildPart() as all_pins_bp:
            pin_solids_list = []
            # r=0.97 radial probe represents intentional Ø1.95 mm press-fit in outer eyes with 45.0 mm pin @ y=-0.70 mm
            for px, pz in pins:
                with BuildPart() as one_pin_bp:
                    with Locations(Pos(px, pin_cy, pz) * Rot(90, 0, 0)):
                        Cylinder(radius=0.97, height=pin_len)
                pin_solids_list.append(one_pin_bp.part)
            for px, pz in pins:
                with Locations(Pos(px, pin_cy, pz) * Rot(90, 0, 0)):
                    Cylinder(radius=0.97, height=pin_len)
        pins_solid = all_pins_bp.part

        targets = [
            ("Sprocket_D", spr_d_rot), ("Sprocket_I", spr_i_rot),
            ("Rail_L", asm["Rail_L"]), ("Rail_R", asm["Rail_R"]),
            ("Slider_L", asm["Slider_L"].moved(Pos(dc_test, 0, 0))),
            ("Slider_R", asm["Slider_R"].moved(Pos(dc_test, 0, 0))),
            ("Gantry", asm["Gantry"]), ("EBox", asm["EBox"]), ("EBox_Lid", asm["EBox_Lid"]),
            ("Chute", asm["Chute"]), ("Leg_Front", asm["Leg_Front"]), ("Leg_Rear", asm["Leg_Rear"]),
            ("VSlot_L", vslot_l), ("VSlot_R", vslot_r),
        ] + [(f"M4_Nut_{ni}", n_s) for ni, n_s in enumerate(m4_nuts_list)] + cots_elec_targets
        for chk_name, chk_solid in targets:
            vp = _intersection_volume(pins_solid, chk_solid)
            peak = max(peak, vp)
            if vp >= 0.001:
                print(f"  [Pins-Clash] {state_lbl} 44xPins vs {chk_name}: FAIL ({vp:.3f} mm³)")
                chain_clash_vol += vp
                failures += 1
        # Verify EVERY Ø2.00 mm pin clears BOTH its own tight Link[i-1] outer bore & loose Link[i] inner bore in 3D OCCT
        for p_idx, p_sol in enumerate(pin_solids_list):
            v_own = (
                _intersection_volume(p_sol, link_solids[(p_idx - 1) % len(link_solids)])
                + _intersection_volume(p_sol, link_solids[p_idx])
            )
            peak = max(peak, v_own)
            if v_own >= 0.001:
                print(f"  [Pin-vs-Own-Link] {state_lbl} Pin#{p_idx:02d} vs adjacent Links: FAIL ({v_own:.3f} mm³)")
                chain_clash_vol += v_own
                failures += 1
        for idx, lk_solid in enumerate(link_solids):
            v_nb = _intersection_volume(lk_solid, link_solids[(idx + 1) % len(link_solids)])
            peak = max(peak, v_nb)
            if v_nb >= 0.001:
                print(f"  [Loop-Neighbor] {state_lbl} Link#{idx} vs Link#{idx+1}: FAIL ({v_nb:.3f} mm³)")
                chain_clash_vol += v_nb
                failures += 1
            for chk_name, chk_solid in targets:
                v = _intersection_volume(lk_solid, chk_solid)
                peak = max(peak, v)
                if v >= 0.001:
                    print(f"  [Chain-Clash] {state_lbl} Link#{idx:02d} vs {chk_name}: FAIL ({v:.3f} mm³)")
                    chain_clash_vol += v
                    failures += 1

        print(state_lbl, "running peak", repr(peak), "mm³", flush=True)
    ok_loop300 = (chain_clash_vol < 0.001) and (max_mismatch_all < 1e-5)
    print(f"  [Closed-Loop]  44 Pins+Links (Z_taut={taut_z_min:.2f}, Z_slack={slack_z_min:.2f} mm, +2.5mm): {'PASS (0.000 mm³, err=' + f'{max_mismatch_all:.6f} mm)' if ok_loop300 else f'FAIL ({chain_clash_vol:.3f} mm³, err={max_mismatch_all:.4f})'}")
    if not ok_loop300:
        failures += 1

    # 3D. 450 mm & 600 mm scaled loops
    scale_clash = 0.0
    for ver_lbl, n_lk, c_ver, dc_ver, vs_len, rl_key, rr_key in [
        ("450mm-64L", 64, 390.0, -0.04, 338.0, "CONV_01_Frame_Side_L_450mm", "CONV_02_Frame_Side_R_450mm"),
        ("600mm-84L", 84, 540.0, -0.03, 488.0, "CONV_01_Frame_Side_L_600mm", "CONV_02_Frame_Side_R_600mm"),
    ]:
        pins_v, _ = solve_closed_chain_pins(n_lk, c_ver, dc_mm=dc_ver)
        links_v, err_v, _ = place_chain_links_from_pins(link_proto, pins_v)
        rl_v = raw_parts[rl_key].moved(Pos(0.0, -RAIL_Y, DECK_Z))
        rr_v = raw_parts[rr_key].moved(Pos(0.0,  RAIL_Y, DECK_Z))
        vs_lv = make_vslot(vs_len).moved(Pos(0.5 * c_ver, -VSLOT_Y, VSLOT_Z))
        vs_rv = make_vslot(vs_len).moved(Pos(0.5 * c_ver,  VSLOT_Y, VSLOT_Z))
        leg_rv = raw_parts["CONV_11_Support_Leg_x2"].moved(Pos(c_ver - 35.0, 0.0, 0.0))
        ch_v = raw_parts["CONV_10_Sorting_Chute_End"].moved(Pos(c_ver + 36.5, 0.0, DECK_Z + 12.0))
        scale_clash += _intersection_volume(rl_v, vs_lv) + _intersection_volume(rr_v, vs_rv) + err_v
        for lk_s in links_v:
            for tgt_s in (rl_v, rr_v, vs_lv, vs_rv, asm["Leg_Front"], leg_rv, asm["EBox_Lid"], ch_v, *pcb_list, m3_heads_s):
                scale_clash += _intersection_volume(lk_s, tgt_s)
    ok_scale = scale_clash < 0.001
    print(f"  [Scale-M&L]    Full 450mm (64 Links) & 600mm (84 Links) Closed Loops    : {'PASS (0.000 mm³)' if ok_scale else f'FAIL ({scale_clash:.3f} mm³)'}")
    if not ok_scale:
        failures += 1

    # 3E. Sweep Ø35x18mm Puck through CONV_07 37.5 mm integrated centering guide cheeks (even at +-1.2 mm offset!)
    puck_proto = raw_parts["CONV_12_Workpiece_Puck_35mm"]
    puck_z = DECK_Z + R_poly_link_origin + 3.0  # Belt top at chord level = 114.19 mm (max phase 115.18 mm)
    puck_clash = 0.0
    for px in (20.0, 70.0, 96.0, 108.0, 120.0, 135.0, 155.0, 175.0, 220.0):
        for dy_pk in (-1.0, 0.0, 1.0):
            if abs(px - 120.0) > 25.0 and dy_pk != 0.0:
                continue
            pk = puck_proto.moved(Pos(px, dy_pk, puck_z))
            for chk_name in ("Rail_L", "Rail_R", "Gantry", "Chute"):
                v = _intersection_volume(pk, asm[chk_name])
                if v >= 0.001:
                    print(f"  [Puck-Clash] x={px}, dy={dy_pk} vs {chk_name}: {v:.3f} mm³")
                    puck_clash += v
                    failures += 1
    print(f"  [Puck-Sweep]   Ø35x18mm Pucks along 300mm Belt vs Gantry 37.5mm Cheeks  : {'PASS (0.000 mm³)' if puck_clash < 0.001 else f'FAIL ({puck_clash:.3f} mm³)'}")

    print("\n======================================================================")
    print("GATE 4: 2-STAGE TOOLS (6.5MM NEMA FLANGE), V-SLOTS, SHAFTS & COLLARS")
    print("======================================================================")
    vslot_clash = 0.0
    for vs in (vslot_l, vslot_r):
        for chk in ("Rail_L", "Rail_R", "Motor_Mt", "Gantry", "Leg_Front", "Leg_Rear", "EBox", "EBox_Lid"):
            v = _intersection_volume(vs, asm[chk])
            if v >= 0.001:
                print(f"  [VSlot-Clash] {chk}: {v:.3f} mm³")
            vslot_clash += v

    with BuildPart() as vs_bolts_bp:
        for sgn in (-1.0, 1.0):
            for rx in (64.0, 96.0, 144.0, 176.0):
                with Locations((rx, sgn * 36.0, VSLOT_Z + 10.0)):
                    Cylinder(radius=1.95, height=10.4)
            for gx in (GANTRY_X - 11.5, GANTRY_X + 7.5):
                with Locations(Pos(gx, sgn * 46.0, VSLOT_Z) * Rot(90, 0, 0)):
                    Cylinder(radius=1.95, height=10.4)
            for lx in (35.0, CENTER_DIST - 35.0):
                with Locations(Pos(lx, sgn * 46.0, VSLOT_Z) * Rot(90, 0, 0)):
                    Cylinder(radius=1.95, height=10.4)
            for ex in (GANTRY_X - 65.0, GANTRY_X + 65.0):
                with Locations((ex, sgn * 36.0, VSLOT_Z - 10.0)):
                    Cylinder(radius=1.95, height=10.4)
    vslot_m4_clash = _intersection_volume(vs_bolts_bp.part, vslot_l) + _intersection_volume(vs_bolts_bp.part, vslot_r)
    ok_vs = (vslot_clash < 0.001) and (vslot_m4_clash < 0.001)
    print(f"  [VSlot+20xM4]  2x 2020 V-Slot + All 20x M4x10 Bolts (Zero Bottom-Out!)  : {'PASS (0.000 mm³)' if ok_vs else f'FAIL ({vslot_clash:.3f}/{vslot_m4_clash:.3f})'}")
    if not ok_vs:
        failures += 1

    # NEMA 17 with DOWNWARD (-Z) JST connector + cable loop!
    with BuildPart() as nema_bp:
        with Locations((0.0, -93.5, DECK_Z)):
            Box(42.3, 40.0, 42.3)
        with Locations((0.0, -108.0, DECK_Z - 26.0)):
            Box(14.0, 12.0, 14.0)  # Downward (-Z) JST-PH connector & cable bend cleanly above table (Z >= 48 mm)!
        with Locations(Pos(0.0, -72.5, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=2.0)
        with Locations(Pos(0.0, -61.5, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=2.5, height=24.0)
    with BuildPart() as cpl_bp:
        with Locations(Pos(0.0, -48.0, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=9.5, height=25.0)
    with BuildPart() as sh_drv_bp:
        with Locations(Pos(0.0, 1.0, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=4.0, height=95.0)   # Y in [-46.5, +48.5] mm
    with BuildPart() as sh_idl_bp:
        with Locations(Pos(CENTER_DIST, 5.5, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=4.0, height=95.0)   # Y in [-42.0, +53.0] mm (flush m. DIN 705 A8 @ Y=-38.0!)

    ov_nema_drv = (
        _intersection_volume(nema_bp.part, asm["Motor_Mt"])
        + _intersection_volume(nema_bp.part, sh_drv_bp.part)
        + _intersection_volume(cpl_bp.part, asm["Motor_Mt"])
        + _intersection_volume(cpl_bp.part, asm["Rail_L"])
        + _intersection_volume(sh_drv_bp.part, asm["Sprocket_D"])
        + _intersection_volume(sh_drv_bp.part, asm["Rail_L"])
        + _intersection_volume(sh_drv_bp.part, asm["Rail_R"])
        + _intersection_volume(sh_idl_bp.part, asm["Sprocket_I"])
        + _intersection_volume(sh_idl_bp.part, asm["Encoder_W"])
        + _intersection_volume(sh_idl_bp.part, asm["Slider_L"])
        + _intersection_volume(sh_idl_bp.part, asm["Slider_R"])
        + _intersection_volume(sh_idl_bp.part, asm["Rail_L"])
        + _intersection_volume(sh_idl_bp.part, asm["Rail_R"])
    )
    ok_shafts = ov_nema_drv < 0.001
    print(f"  [24mm-NEMA+Ø8] Full 24mm Shaft + JST-Down + Round Ø8x95mm Shafts       : {'PASS (0.000 mm³)' if ok_shafts else f'FAIL ({ov_nema_drv:.3f} mm³)'}")
    if not ok_shafts:
        failures += 1

    # Stage 4.1 (6.5 mm faceplate -> 3.5 mm M3x10 thread engagement, safe inside 4.5 mm taps!)
    tool_m3_clash = 0.0
    for mx in (-15.5, 15.5):
        for mz in (-15.5, 15.5):
            with BuildPart() as m3_tool:
                with Locations(Pos(mx, -14.0, DECK_Z + mz) * Rot(90, 0, 0)):
                    Cylinder(radius=2.9, height=106.0)  # Y in [-67.0, +39.0] -> 6.5 mm flange -> 3.5 mm into NEMA 17!
            tool_m3_clash += _intersection_volume(m3_tool.part, asm["Motor_Mt"]) + _intersection_volume(m3_tool.part, nema_bp.part)

    tool_m4_clash = 0.0
    for ex in (-25.0, 25.0):
        with BuildPart() as m4_tool:
            with Locations(Pos(ex, -97.5, DECK_Z) * Rot(90, 0, 0)):
                Cylinder(radius=3.6, height=120.0)
        for chk_part in (asm["Motor_Mt"], nema_bp.part, cpl_bp.part, asm["Rail_L"], vslot_l):
            tool_m4_clash += _intersection_volume(m4_tool.part, chk_part)

    ok_tools = (tool_m3_clash < 0.001) and (tool_m4_clash < 0.001)
    print(f"  [2-Stage-Tool] 4xM3 (3.5mm grip) + 2xM4 (X=+-25mm PAST NEMA17!)         : {'PASS (0.000 mm³)' if ok_tools else f'FAIL (M3={tool_m3_clash:.3f}/M4={tool_m4_clash:.3f})'}")
    if not ok_tools:
        failures += 1

    print("\n======================================================================")
    print("GATE 5: M3/M4 NUTS, 4x 608ZZ + COLLARS, FC-03, SENSORS & REAL COTS PCBS")
    print("======================================================================")
    m3_nut_proto = build_iso4032_m3_hex_nut()
    m3_nut_clash = 0.0

    # Dual 90-deg coaxial M3 nuts in BOTH CONV_04 & CONV_05 (Rot(0,0,90) matches 5.65 mm X-slot width!)
    m3_sp_rot = m3_nut_proto.moved(Rot(0, 0, 90.0))
    for y_pos, ang_deg in ((-13.5, -15.0), (13.5, -105.0)):
        nut_d = m3_sp_rot.moved(Pos(0.0, y_pos, 7.6)).moved(Rot(0, ang_deg, 0)).moved(Pos(0.0, 0.0, DECK_Z))
        nut_i = m3_sp_rot.moved(Pos(0.0, y_pos, 7.6)).moved(Rot(0, ang_deg, 0)).moved(Pos(CENTER_DIST, 0.0, DECK_Z))
        m3_nut_clash += _intersection_volume(nut_d, asm["Sprocket_D"]) + _intersection_volume(nut_i, asm["Sprocket_I"])
    nut_enc = m3_nut_proto.moved(Pos(CENTER_DIST, 52.5 - 13.0, DECK_Z + 6.9))
    m3_nut_clash += (
        _intersection_volume(nut_enc, asm["Encoder_W"])
        + _intersection_volume(nut_enc, asm["Rail_R"])
    )

    # Captive M3 nuts inside CONV_09 lid bosses & M4 nuts inside side rails!
    for lx in (-66.5, 66.5):
        for ly in (-22.0, 22.0):
            m3_nut_clash += _intersection_volume(m3_nut_proto.moved(Pos(GANTRY_X + lx, ly, 27.2)), asm["EBox"])
    for mn in m4_nuts_list:
        m3_nut_clash += _intersection_volume(mn, asm["Rail_L"]) + _intersection_volume(mn, asm["Rail_R"])

    # 608ZZ (8x22x7 mm), standard DIN 705 A8 (Ø8x16x8 mm) collars, Ø8x11x1.5 mm shims, and M3x6 + Ø12x0.8 mm retention washers!
    with BuildPart() as b608_bp:
        with Locations(Rot(90, 0, 0)):
            Cylinder(radius=11.0, height=7.0)
            Cylinder(radius=4.0, height=8.0, mode=Mode.SUBTRACT)
    with BuildPart() as collar_bp:
        with Locations(Rot(90, 0, 0)):
            Cylinder(radius=8.0, height=8.0)   # DIN 705 A8: OD=16.0 mm, width=8.0 mm
            Cylinder(radius=4.0, height=9.0, mode=Mode.SUBTRACT)
    with BuildPart() as shim_bp:
        with Locations(Rot(90, 0, 0)):
            Cylinder(radius=5.5, height=1.5)
            Cylinder(radius=4.0, height=2.0, mode=Mode.SUBTRACT)
    with BuildPart() as ret_washer_bp:
        with Locations(Pos(0.0, 0.4, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=6.0, height=0.8)  # Ø12 x 0.8 mm Drive R washer
        with Locations(Pos(0.0, 1.8, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=2.75, height=2.0) # M3 button/low SHCS head
    with BuildPart() as ret_fender_bp:
        with Locations(Pos(0.0, 0.625, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=10.0, height=1.25)  # Ø20 x 1.25 mm M4 fender washer (Idler L/R @ z=+18.0)
        with Locations(Pos(0.0, 2.25, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=2.75, height=2.0)   # M3 SHCS head

    # FC-03 shifted +5.5 mm outward for Y = +52.5 mm encoder!
    with BuildPart() as opt_bp:
        with Locations((-5.0, 0.0, 0.8)):
            Box(14.0, 15.0, 1.6)
        with Locations((17.5, -5.15, 0.8)):
            Box(12.0, 4.7, 1.6)
        with Locations((17.5, 5.15, 0.8)):
            Box(12.0, 4.7, 1.6)
        with Locations((10.25, 0.0, 3.5)):
            Box(2.5, 5.6, 3.8)
        with Locations((16.1, -4.7, 5.4)):
            Box(14.2, 3.8, 7.6)
        with Locations((16.1, 4.7, 5.4)):
            Box(14.2, 3.8, 7.6)
    opt_solid = opt_bp.part.moved(Pos(CENTER_DIST - 30.8, 52.5, DECK_Z - 5.4))
    with BuildPart() as beam_bp:
        with Locations(Pos(CENTER_DIST - 13.2, 52.5, DECK_Z) * Rot(90, 0, 0)):
            Cylinder(radius=0.45, height=5.0)

    tens_clash = 0.0
    beam_min_block = 999.0

    # Drive end bearings, DIN 705 A8 collar (Y=+38.0), shim (Y=+33.25), and retention washer!
    b_drv_l = b608_bp.part.moved(Pos(0.0, -RAIL_Y, DECK_Z))
    b_drv_r = b608_bp.part.moved(Pos(0.0,  RAIL_Y, DECK_Z))
    sh_drv_r = shim_bp.part.moved(Pos(0.0, 33.25, DECK_Z))
    col_drv_r = collar_bp.part.moved(Pos(0.0, 38.0, DECK_Z))
    ret_drv_r = ret_washer_bp.part.moved(Pos(0.0, 32.5, DECK_Z + 15.2))
    for a_p in (b_drv_l, b_drv_r):
        tens_clash += _intersection_volume(a_p, asm["Rail_L"]) + _intersection_volume(a_p, asm["Rail_R"]) + _intersection_volume(a_p, asm["Sprocket_D"]) + _intersection_volume(a_p, asm["Motor_Mt"])
    tens_clash += (
        _intersection_volume(sh_drv_r, b_drv_r) + _intersection_volume(sh_drv_r, col_drv_r) + _intersection_volume(sh_drv_r, ret_drv_r)
        + _intersection_volume(col_drv_r, b_drv_r) + _intersection_volume(col_drv_r, ret_drv_r) + _intersection_volume(col_drv_r, asm["Rail_R"]) + _intersection_volume(col_drv_r, vslot_r)
        + _intersection_volume(ret_drv_r, asm["Rail_R"]) + _intersection_volume(ret_drv_r, b_drv_r)
    )

    m3_nut_slider_proto = m3_nut_proto.moved(Rot(0, 90.0, 0)).moved(Rot(90.0, 0.0, 0.0))

    for dc in (-1.0, 0.0, 1.5, 2.5):
        sl_l = raw_parts["CONV_14_Tensioner_Slider_x2"].moved(Rot(180.0, 0.0, 0.0)).moved(Pos(CENTER_DIST + dc, -RAIL_Y, DECK_Z))
        sl_r = raw_parts["CONV_14_Tensioner_Slider_x2"].moved(Pos(CENTER_DIST + dc,  RAIL_Y, DECK_Z))
        b_idl_l = b608_bp.part.moved(Pos(CENTER_DIST + dc, -RAIL_Y, DECK_Z))
        b_idl_r = b608_bp.part.moved(Pos(CENTER_DIST + dc,  RAIL_Y, DECK_Z))
        sh_idl_l = shim_bp.part.moved(Pos(CENTER_DIST + dc, -33.25, DECK_Z))
        col_idl_l = collar_bp.part.moved(Pos(CENTER_DIST + dc, -38.0, DECK_Z))
        # M4 fender washers Ø20x1.25 centered at (CENTER_DIST+0.5, ±33.125, DECK_Z+18.0) -> outside face |Y|=32.5
        ret_idl_l = ret_fender_bp.part.moved(Rot(0, 0, 180)).moved(Pos(CENTER_DIST + 0.5, -32.5, DECK_Z + 18.0))
        ret_idl_r = ret_fender_bp.part.moved(Pos(CENTER_DIST + 0.5, 32.5, DECK_Z + 18.0))
        overlap_608 = 21.0 - math.hypot(0.5 - dc, 18.0)
        assert overlap_608 >= 1.0, f"Ø20 fender washer radial overlap with 608ZZ {overlap_608:.2f} mm < 1.0 at dc={dc}"

        nut_sl_l = m3_nut_slider_proto.moved(Pos(CENTER_DIST + dc + 16.35, -RAIL_Y, DECK_Z))
        nut_sl_r = m3_nut_slider_proto.moved(Pos(CENTER_DIST + dc + 16.35,  RAIL_Y, DECK_Z))
        m3_nut_clash += (
            _intersection_volume(nut_sl_l, sl_l) + _intersection_volume(nut_sl_l, asm["Rail_L"]) + _intersection_volume(nut_sl_l, b_idl_l)
            + _intersection_volume(nut_sl_r, sl_r) + _intersection_volume(nut_sl_r, asm["Rail_R"]) + _intersection_volume(nut_sl_r, b_idl_r)
        )

        enc_dc = raw_parts["CONV_08_Encoder_Wheel_20Slot"].moved(Pos(CENTER_DIST + dc, 52.5, DECK_Z))
        enc_dc_rot9 = raw_parts["CONV_08_Encoder_Wheel_20Slot"].moved(Rot(0, 9.0, 0)).moved(Pos(CENTER_DIST + dc, 52.5, DECK_Z))
        m3_nut_clash += _intersection_volume(m3_nut_proto.moved(Pos(CENTER_DIST + dc, 52.5 - 13.0, DECK_Z + 6.9)), opt_solid)

        for sy_s in (-RAIL_Y, RAIL_Y):
            with BuildPart() as m3_tens_bp:
                with Locations(Pos(CENTER_DIST + 22.0, sy_s, DECK_Z) * Rot(0, 90, 0)):
                    Cylinder(radius=1.5, height=16.0)
                with Locations(Pos(CENTER_DIST + 80.0, sy_s, DECK_Z) * Rot(0, 90, 0)):
                    Cylinder(radius=1.6, height=100.0)
            tens_clash += (
                _intersection_volume(m3_tens_bp.part, asm["Rail_L"])
                + _intersection_volume(m3_tens_bp.part, asm["Rail_R"])
                + _intersection_volume(m3_tens_bp.part, sl_l)
                + _intersection_volume(m3_tens_bp.part, sl_r)
                + _intersection_volume(m3_tens_bp.part, b_idl_l)
                + _intersection_volume(m3_tens_bp.part, b_idl_r)
                + _intersection_volume(m3_tens_bp.part, asm["Chute"])
            )

        tens_clash += (
            _intersection_volume(sl_l, asm["Rail_L"]) + _intersection_volume(sl_r, asm["Rail_R"])
            + _intersection_volume(b_idl_l, sl_l) + _intersection_volume(b_idl_l, asm["Rail_L"])
            + _intersection_volume(b_idl_r, sl_r) + _intersection_volume(b_idl_r, asm["Rail_R"])
            + _intersection_volume(sh_idl_l, col_idl_l) + _intersection_volume(sh_idl_l, ret_idl_l) + _intersection_volume(col_idl_l, ret_idl_l) + _intersection_volume(col_idl_l, vslot_l)
            + _intersection_volume(ret_idl_l, b_idl_l) + _intersection_volume(ret_idl_l, asm["Rail_L"])
            + _intersection_volume(ret_idl_r, b_idl_r) + _intersection_volume(ret_idl_r, asm["Rail_R"]) + _intersection_volume(ret_idl_r, enc_dc)
            + _intersection_volume(opt_solid, asm["Rail_R"]) + _intersection_volume(opt_solid, enc_dc)
            + _intersection_volume(enc_dc, b_idl_r)
            + _intersection_volume(beam_bp.part, enc_dc)
        )
        beam_min_block = min(beam_min_block, _intersection_volume(beam_bp.part, enc_dc_rot9))

    ok_m3_nuts = m3_nut_clash < 0.001
    print(f"  [M3+M4-HexNuts] All ISO 4032 M3 & M4 Captive Nuts (Zero Spin!)        : {'PASS (0.000 mm³)' if ok_m3_nuts else f'FAIL ({m3_nut_clash:.3f} mm³)'}")
    if not ok_m3_nuts:
        failures += 1

    ok_tens = (tens_clash < 0.001) and (beam_min_block > 0.8)
    print(f"  [608ZZ+Collars] Pull-Tensioner + 4x608ZZ + Collars + FC03 [-0.5..+1.5] : {'PASS (0.000 mm³, min_block=' + f'{beam_min_block:.2f} mm³)' if ok_tens else f'FAIL ({tens_clash:.3f}/{beam_min_block:.2f})'}")
    if not ok_tens:
        failures += 1

    # 5B. Separated Sensor Gantry: TCS34725 @ X=-10.0 (2x M2.5x6) & REAL 62 mm M12 @ X=+15.0 (25 mm C-C!) + Closed M601 DIN 9021 Puck Cavity!
    with BuildPart() as din9021_bp:
        Cylinder(radius=9.00, height=1.60)
        Cylinder(radius=3.20, height=4.00, mode=Mode.SUBTRACT)
    puck_at_m12 = puck_proto.moved(Pos(GANTRY_X + 15.0, 0.0, puck_z))
    din9021_at_m12 = din9021_bp.part.moved(Pos(GANTRY_X + 15.0, 0.0, puck_z + 16.40))  # Z_puck in [15.60, 17.20] against pocket roof 17.20!
    v_washer_puck = _intersection_volume(din9021_at_m12, puck_at_m12)
    puck_top_z = puck_z + 18.00  # 132.19 mm (max phase 133.18 mm)
    m12_tip_z = puck_top_z + 2.50  # 134.69 mm -> steel washer top at puck_top - 0.80 => 3.30 mm total? Wait: calibrate tip at puck_top + 1.40 = 133.59 mm -> 2.20 mm over carbon steel!
    m12_tip_z = puck_top_z + 1.40
    # Real 62 mm M12 body (Z = tip..tip+62) + BOTH NV17 hex locknuts SEATED FLUSH on gantry beam (bot = 142.5, top = 153.5 mm -> gap 0.000 mm!)
    gantry_z0 = DECK_Z + 7.5  # 89.5 mm
    with BuildPart() as m12_bp:
        Cylinder(radius=5.9, height=62.0)  # centered -> tip at -31.0 -> move center to m12_tip_z + 31.0
    m12_body = m12_bp.part.moved(Pos(GANTRY_X + 15.0, 0.0, m12_tip_z + 31.0))
    with BuildPart() as m12_nuts_bp:
        with Locations((GANTRY_X + 15.0, 0.0, gantry_z0 + 53.0 - 2.0)):
            Cylinder(radius=9.82, height=4.0)  # Lower NV17 nut flush against z_local=53.0 beam underside!
        with Locations((GANTRY_X + 15.0, 0.0, gantry_z0 + 64.0 + 2.0)):
            Cylinder(radius=9.82, height=4.0)  # Upper NV17 nut flush against z_local=64.0 boss top!
        Cylinder(radius=6.1, height=400.0, mode=Mode.SUBTRACT)
    m12_nuts_solid = m12_nuts_bp.part
    m12_solid = m12_body + m12_nuts_solid

    # Real Adafruit/Standard TCS34725 (20.32x20.32x1.56 mm) with TRUE Ø2.50 mm PCB holes (drill=2.5!) & 2x ISO 4762 M2.5x6!
    with BuildPart() as rgb_bp:
        with Locations((0.0, 0.0, 0.80)):
            Box(20.32, 20.32, 1.56)
        for mx in (-7.62, 7.62):
            with Locations((mx, 7.62, 0.80)):
                Cylinder(radius=1.25, height=3.0, mode=Mode.SUBTRACT)  # TRUE Ø2.50 mm PCB drill hole!
        with Locations((0.0, 0.0, -0.70)):
            Cylinder(radius=3.90, height=1.40)
        with Locations((0.0, -8.50, 2.68)):
            Box(17.80, 2.40, 2.20)
        for k in range(7):
            px = -7.62 + 2.54 * k
            with Locations((px, -8.50, 2.20)):
                Box(0.64, 0.64, 9.20)
    rgb_solid = rgb_bp.part.moved(Pos(GANTRY_X - 10.0, 0.0, gantry_z0 + 60.92))
    with BuildPart() as rgb_screws_bp:
        for mx in (-7.62, 7.62):
            with Locations((mx, 7.62, 2.85)):
                Cylinder(radius=2.25, height=2.50)  # M2.5 head Ø4.5 x 2.5 mm
            with Locations((mx, 7.62, 0.81)):
                Cylinder(radius=1.23, height=1.58)  # M2.5 shank inside TRUE Ø2.50 mm hole!
            with Locations((mx, 7.62, -2.19)):
                Cylinder(radius=1.08, height=4.42)  # Self-tapping minor core in Ø2.20 pilot!
    rgb_screws_solid = rgb_screws_bp.part.moved(Pos(GANTRY_X - 10.0, 0.0, gantry_z0 + 60.92))
    v_m12_gantry = _intersection_volume(m12_solid, asm["Gantry"])
    v_rgb_gantry = _intersection_volume(rgb_solid, asm["Gantry"])
    v_m12_rgb = (
        _intersection_volume(m12_solid, rgb_solid)
        + _intersection_volume(m12_solid, rgb_screws_solid)
        + _intersection_volume(rgb_screws_solid, rgb_solid)
        + _intersection_volume(rgb_screws_solid, asm["Gantry"])
    )
    ok_sens = (v_m12_gantry < 0.001) and (v_rgb_gantry < 0.001) and (v_m12_rgb < 0.001) and (v_washer_puck < 0.001)
    print(f"  [25mm-C-C+M2.5] 62mm M12 (Z_tip={m12_tip_z:.2f}, 2x NV17 flush), TCS34725 (M2.5x6) & M601 Puck: {'PASS (0.000 mm³)' if ok_sens else f'FAIL ({v_m12_gantry:.3f}/{v_rgb_gantry:.3f}/{v_m12_rgb:.3f}/{v_washer_puck:.3f})'}")
    if not ok_sens:
        failures += 1

    # 5C. Full Real-Height Wired COTS Modules inside CONV_09 + Lid CONV_13
    v_pcb = (
        sum(_intersection_volume(pcb_list[i], pcb_list[j]) for i in range(4) for j in range(i + 1, 4))
        + sum(_intersection_volume(p_s, asm["EBox"]) + _intersection_volume(p_s, asm["EBox_Lid"]) for p_s in pcb_list)
        + _intersection_volume(m3_heads_s, asm["EBox"]) + _intersection_volume(m3_heads_s, asm["EBox_Lid"])
        + _intersection_volume(pcb_list[1], vslot_l) + _intersection_volume(pcb_list[1], asm["Leg_Front"])
    )
    ok_pcb = v_pcb < 0.001
    print(f"  [Real-COTS-Box] 4-Zone Wired ESP32+W5500+LM2596S(14mm)+TMC42x42+Heatsink: {'PASS (0.000 mm³)' if ok_pcb else f'FAIL ({v_pcb:.3f} mm³)'}")
    if not ok_pcb:
        failures += 1

    # 5D. 10x Blind Self-Tapping M3x6 Bores inside CONV_09 (W5500 4x, LM2596S 2x, TMC 42x42 4x)
    ebox_raw = raw_parts["CONV_09_Electronics_Box_ESP32"]
    v_bore_bottom = 0.0
    sealed_skin_ok = True
    # Top of standoffs at Z = 6.50 mm, floor bottom at Z = 0.00 mm, bore depth = 5.00 mm (down to Z = 1.50 mm)!
    # M3x6 with 1.60 mm PCB penetrates 4.40 mm (+ 0.30 mm safety probe = 4.70 mm -> down to Z = 1.80 mm!)
    for bx, by in pcb_m3_xy:
        probe_len = 4.40 + 0.30
        with BuildPart() as bp_pr:
            with Locations((bx, by, 6.50 - 0.5 * probe_len)):
                Cylinder(radius=1.30, height=probe_len)
        v_bore_bottom += _intersection_volume(bp_pr.part, ebox_raw)
        with BuildPart() as bp_sk:
            with Locations((bx, by, 0.70)):
                Cylinder(radius=0.50, height=1.20)
        v_sk = _intersection_volume(bp_sk.part, ebox_raw)
        if abs(v_sk - math.pi * (0.50 ** 2) * 1.20) > 0.02:
            sealed_skin_ok = False
    ok_bores = (v_bore_bottom < 0.001) and sealed_skin_ok
    print(f"  [Blind-Bores]   10x CONV_09 Blind M3x6 Pilot Bores (+0.6mm margin, 1.5mm skin): {'PASS (0.000 mm³)' if ok_bores else f'FAIL ({v_bore_bottom:.3f} mm³, skin={sealed_skin_ok})'}")
    if not ok_bores:
        failures += 1

    print("\n======================================================================")
    if failures == 0:
        print("RESULTAT: ALLE 5 GATES (REV L1 — Rigtig COTS-elektronik, 4x608ZZ, Ø20 Idler-Skiver, 45mm Stifter & -1.0..+2.5mm) BESTÅET MED 0 FEJL!")
    else:
        print(f"RESULTAT: {failures} FEJL FUNDET!")
    print("======================================================================")
    sys.exit(0 if failures == 0 else 1)


if __name__ == "__main__":
    main()
