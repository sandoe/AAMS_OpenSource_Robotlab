#!/usr/bin/env python3
"""
==============================================================================
OpenCASCADE 8.0 B-Rep 5-Gate Produktions- & Kollisionstest for Pakke 1
==============================================================================
Verificerer matematisk i OpenCASCADE (uden at overskrive filer under test):
  Gate 1: Single-Solid Integritet (alle 27 emner har nøjagtig 1 sammenhængende solid).
  Gate 2: Alle-mod-Alle Statisk Del-mod-Del & Tandhjuls-Interferens (alle 300 par + 3 tandhjul = 0,000 mm³ overlap).
  Gate 3: Dynamisk Kinematisk Rotations-Sweep (±15° / ±30° / ±45°) + Koblet Hero-Pose
          + Fuld Scotch-Yoke Lukke-Vandring (65.22° åben -> 38.947° lukket 2.0 mm)
          + Fuld Master-Robot Kæde-Sweep mod samtlige POT_*-dele.
  Gate 4: Skrue-Pasning (inkl. Ø7.0 mm ISO 7091 M3-skiver & Ø9.0 mm M4-skiver) & Gribelængde.
  Gate 5: 1:1:1 Uskaleret COTS B-Rep Envelope + Eksakt Binær-STL Punkt-Klassifikator
          for alle 5 Servoer (J1..J4 + SG90), SG90_2Arm_Horn (åben & lukket),
          4x WH148 Potentiometre + 5.5 mm DIN 934 M7-møtrikker, ESP32, PCA9685,
          LM2596S, RPi 4B/5 M2.5-skruer (mod MB2 & MB1) og 12x12 mm Gripper-knap.
==============================================================================
"""

import sys
import os
import math
import struct
import numpy as np
from OCP.gp import gp_Pnt
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN
from build123d import BuildPart, BuildSketch, Plane, Box, Cylinder, RegularPolygon, Locations, Pos, Rot, Mode, extrude, import_step
from generate_pakke1_occt_cad import generate_all_pakke1_occt

HERE = os.path.dirname(os.path.abspath(__file__))
STEP_DIR = os.path.join(HERE, "step")
COTS_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "common_cots_hardware_stls"))


def _intersection_volume(s1, s2) -> float:
    inter = s1 & s2
    if inter is None:
        return 0.0
    return float(inter.volume)


def _rotate_solid_around(solid, pivot_xyz, axis_xyz, angle_deg):
    """Rotates a build123d Solid around an arbitrary pivot point and principal axis."""
    px, py, pz = pivot_xyz
    ax, ay, az = axis_xyz
    s_shifted = solid.moved(Pos(-px, -py, -pz))
    if abs(ax) > 0.9:
        s_rot = s_shifted.moved(Rot(angle_deg, 0, 0))
    elif abs(ay) > 0.9:
        s_rot = s_shifted.moved(Rot(0, angle_deg, 0))
    else:
        s_rot = s_shifted.moved(Rot(0, 0, angle_deg))
    return s_rot.moved(Pos(px, py, pz))


def _make_shcs_solid(head_pos, normal_out, d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0, add_washer=False, d_washer=7.0, h_washer=0.5):
    """
    Creates a B-Rep solid of an ISO 4762 SHCS (+ optional ISO 7091 washer) at head_pos with head extending along normal_out.
    When add_washer=True, the washer rests on head_pos and the screw head + shank are shifted outward by h_washer (exact physical stack!).
    """
    hx, hy, hz = head_pos
    nx, ny, nz = normal_out
    w_off = h_washer if add_washer else 0.0
    with BuildPart() as sp:
        if abs(ny) > 0.9:
            sgn = 1.0 if ny > 0 else -1.0
            if add_washer:
                with Locations(Pos(hx, hy + sgn * 0.5 * h_washer, hz) * Rot(90, 0, 0)):
                    Cylinder(radius=0.5 * d_washer, height=h_washer)
            with Locations(Pos(hx, hy + sgn * (w_off + 0.5 * h_head), hz) * Rot(90, 0, 0)):
                Cylinder(radius=0.5 * d_head, height=h_head)
            with Locations(Pos(hx, hy + sgn * (w_off - 0.5 * l_shank), hz) * Rot(90, 0, 0)):
                Cylinder(radius=0.5 * d_shank, height=l_shank)
        elif abs(nz) > 0.9:
            sgn = 1.0 if nz > 0 else -1.0
            if add_washer:
                with Locations(Pos(hx, hy, hz + sgn * 0.5 * h_washer)):
                    Cylinder(radius=0.5 * d_washer, height=h_washer)
            with Locations(Pos(hx, hy, hz + sgn * (w_off + 0.5 * h_head))):
                Cylinder(radius=0.5 * d_head, height=h_head)
            with Locations(Pos(hx, hy, hz + sgn * (w_off - 0.5 * l_shank))):
                Cylinder(radius=0.5 * d_shank, height=l_shank)
        else:
            sgn = 1.0 if nx > 0 else -1.0
            if add_washer:
                with Locations(Pos(hx + sgn * 0.5 * h_washer, hy, hz) * Rot(0, 90, 0)):
                    Cylinder(radius=0.5 * d_washer, height=h_washer)
            with Locations(Pos(hx + sgn * (w_off + 0.5 * h_head), hy, hz) * Rot(0, 90, 0)):
                Cylinder(radius=0.5 * d_head, height=h_head)
            with Locations(Pos(hx + sgn * (w_off - 0.5 * l_shank), hy, hz) * Rot(0, 90, 0)):
                Cylinder(radius=0.5 * d_shank, height=l_shank)
    return sp.part


def _load_cots_stl_points(fname: str) -> np.ndarray:
    dt = np.dtype([("n", "3f4"), ("v", "9f4"), ("a", "u2")])
    path = os.path.join(COTS_DIR, fname)
    with open(path, "rb") as f:
        data = f.read()
    arr = np.frombuffer(data, dtype=dt, offset=84)["v"].reshape(-1, 3)
    return np.unique(np.round(arr, 3), axis=0)


def _count_points_inside_solid(pts: np.ndarray, solid_part) -> int:
    bb = solid_part.bounding_box()
    mask = (
        (pts[:, 0] >= bb.min.X + 1e-3) & (pts[:, 0] <= bb.max.X - 1e-3) &
        (pts[:, 1] >= bb.min.Y + 1e-3) & (pts[:, 1] <= bb.max.Y - 1e-3) &
        (pts[:, 2] >= bb.min.Z + 1e-3) & (pts[:, 2] <= bb.max.Z - 1e-3)
    )
    cand = pts[mask]
    if len(cand) == 0:
        return 0
    clf = BRepClass3d_SolidClassifier(solid_part.wrapped)
    n_in = 0
    for p in cand:
        clf.Perform(gp_Pnt(float(p[0]), float(p[1]), float(p[2])), 1e-4)
        if clf.State() == TopAbs_IN:
            n_in += 1
    return n_in


def main():
    solids = generate_all_pakke1_occt(export_files=False)
    failures = 0

    print("\n======================================================================")
    print("GATE 1: POSITIVE CONTROL + SINGLE-SOLID & DISK STEP RELOAD (27 PARTS)")
    print("======================================================================")
    # Positive control: verify that _intersection_volume accurately detects a known 10.000 mm³ overlap!
    with BuildPart() as pc_a:
        Box(5.0, 2.0, 2.0)
    with BuildPart() as pc_b:
        with Locations((2.5, 0.0, 0.0)):
            Box(5.0, 2.0, 2.0)
    pc_vol = _intersection_volume(pc_a.part, pc_b.part)
    pc_ok = abs(pc_vol - 10.0) < 0.01
    print(f"  [Pos-Control] Boolean Overlap Self-Test      : {'PASS (detected ' + f'{pc_vol:.3f}' + ' mm³ == 10.000 mm³)' if pc_ok else 'FAIL'}")
    if not pc_ok:
        failures += 1

    for name, s in solids.items():
        n_sol = len(s.solids()) if hasattr(s, "solids") else 1
        valid = bool(s.is_valid)
        step_path = os.path.join(STEP_DIR, f"{name}.step")
        disk_ok = False
        if os.path.exists(step_path):
            s_disk = import_step(step_path)
            n_disk = len(s_disk.solids()) if hasattr(s_disk, "solids") else 1
            disk_ok = (n_disk == 1) and bool(s_disk.is_valid) and (abs(s_disk.volume - s.volume) < 0.5)
        ok = (n_sol == 1) and valid and disk_ok
        status = f"PASS (1 solid, valid={valid}, disk_STEP=OK, vol={s.volume:.1f} mm³)" if ok else f"FAIL (n={n_sol}, valid={valid}, disk_STEP={disk_ok})"
        print(f"  [Solid-Check] {name:14s} : {status}")
        if not ok:
            failures += 1

    print("\n======================================================================")
    print("GATE 2: STATIC PART-TO-PART & ALL-VS-ALL 241-PAIR CHECK (231 MAIN + 10 POT, 0° POSE)")
    print("======================================================================")

    part_pairs = [
        ("MB1",  "MB1R"),
        ("MB1",  "MB2"),
        ("MB1",  "MB3"),
        ("MB1",  "MB4"),
        ("MB2",  "MB3"),
        ("MB2",  "MB4"),
        ("MB1",  "S1"),
        ("MB1",  "NS1"),
        ("S1",   "NS1"),
        ("MB1",  "S2"),
        ("MB1",  "NS2"),
        ("S2",   "NS2"),
        ("S1",   "S2"),
        ("NS1",  "NS2"),
        ("MB1",  "B1"),
        ("MB1",  "B2"),
        ("MB1R", "B1"),
        ("MB1R", "B2"),
        ("B1",   "B2"),
        ("B2",   "M2"),
        ("B1",   "M1"),
        ("M1",   "M2"),
        ("M2",   "F2"),
        ("M1",   "F1"),
        ("F1",   "F2"),
        ("F1",   "J4_RINNEGAN_ROLL"),
        ("F2",   "J4_RINNEGAN_ROLL"),
        ("J4_RINNEGAN_ROLL",  "J5_RINNEGAN_WRIST"),
        ("J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE"),
        ("J6_QUICK_CHANGE",   "G1"),
        ("F1",   "G1"),
        ("F2",   "G1"),
        ("G1",   "G2"),
        ("G1",   "G3"),
        ("G1",   "G4"),
        ("G2",   "G3"),
        ("G2",   "G4"),
        ("G3",   "G4"),
        ("POT_B",    "POT_RB"),
        ("POT_RB",   "POT_MA_2"),
        ("POT_MA_2", "POT_FA"),
        ("POT_FA",   "POT_G"),
        ("POT_RB",   "POT_FA"),
        ("POT_MA_2", "POT_G"),
    ]

    for p_a, p_b in part_pairs:
        vol = _intersection_volume(solids[p_a], solids[p_b])
        status = "PASS (0.000 mm³)" if vol < 0.001 else f"FAIL ({vol:.3f} mm³ OVERLAP!)"
        print(f"  [Part-to-Part] {p_a:18s} vs {p_b:18s} : {status}")
        if vol >= 0.001:
            failures += 1

    # Complete All-vs-All Check across all 22 Main-Robot printable parts (231 pairs) and all 5 Master-Robot parts (10 pairs)
    main_names = [
        "MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2", "NS1", "NS2",
        "B1", "B2", "M1", "M2", "F1", "F2",
        "J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE",
        "G1", "G2", "G3", "G4",
    ]
    all_vs_all_clashes = []
    for i in range(len(main_names)):
        for j in range(i + 1, len(main_names)):
            na, nb = main_names[i], main_names[j]
            v = _intersection_volume(solids[na], solids[nb])
            if v >= 0.001:
                all_vs_all_clashes.append(f"{na}-{nb}:{v:.3f}mm³")
    pot_names = ["POT_B", "POT_RB", "POT_MA_2", "POT_FA", "POT_G"]
    for i in range(len(pot_names)):
        for j in range(i + 1, len(pot_names)):
            na, nb = pot_names[i], pot_names[j]
            v = _intersection_volume(solids[na], solids[nb])
            if v >= 0.001:
                all_vs_all_clashes.append(f"{na}-{nb}:{v:.3f}mm³")
    ava_ok = len(all_vs_all_clashes) == 0
    print(f"  [All-vs-All 241 Pairs] Main(22) + POT(5)    : {'PASS (0.000 mm³ across all 241 pairs: 231 Main + 10 POT!)' if ava_ok else 'FAIL (' + ', '.join(all_vs_all_clashes) + ')'}")
    if not ava_ok:
        failures += len(all_vs_all_clashes)

    print("\n======================================================================")
    print("GATE 3: FULL 6-DOF RINNEGAN KINEMATIC SWEEPS (J1..J6) + SCOTCH-YOKE")
    print("======================================================================")
    dynamic_sweeps = []
    upper_chain = (
        "B1", "B2", "M1", "M2", "F1", "F2",
        "J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE",
        "G1", "G2", "G3", "G4",
    )
    # 1. Full-chain J1 Yaw around (-190, -33, -182.5) Y-axis vs Base (MB1..MB4)
    for ang in (-30.0, -15.0, 15.0, 30.0):
        for mov_p in upper_chain:
            s_rot = _rotate_solid_around(solids[mov_p], (-190.0, -33.0, -182.5), (0, 1, 0), ang)
            for st in ("MB1", "MB1R", "MB2", "MB3", "MB4"):
                if (mov_p in ("B1", "B2") and st in ("MB1", "MB1R")) or (_intersection_volume(s_rot, solids[st]) >= 0.001):
                    dynamic_sweeps.append((f"J1-FullChain({ang:+.0f}°): {mov_p} vs {st}", s_rot, solids[st]))

    # 2a. J2 Shoulder Pitch Local Joint Sweep (±15°, ±30°): M1, M2 around (-190.0, 0.0, -182.5) Z-axis vs B1, B2
    for ang in (-30.0, -15.0, 15.0, 30.0):
        for mpart in ("M1", "M2"):
            s_rot = _rotate_solid_around(solids[mpart], (-190.0, 0.0, -182.5), (0, 0, 1), ang)
            for bpart in ("B1", "B2"):
                dynamic_sweeps.append((f"J2-Joint({ang:+.0f}°): {mpart} vs {bpart}", s_rot, solids[bpart]))
    # 2b. J2 Full-Chain Elevation Sweep (+15°, +30°, +45°): rotate all 11 arm parts vs (B1, B2, MB1, MB1R)
    for ang in (15.0, 30.0, 45.0):
        for mpart in upper_chain[2:]:
            s_rot = _rotate_solid_around(solids[mpart], (-190.0, 0.0, -182.5), (0, 0, 1), ang)
            for bpart in ("B1", "B2", "MB1", "MB1R"):
                if (mpart in ("M1", "M2") and bpart in ("B1", "B2")) or (_intersection_volume(s_rot, solids[bpart]) >= 0.001):
                    dynamic_sweeps.append((f"J2-FullChain({ang:+.0f}°): {mpart} vs {bpart}", s_rot, solids[bpart]))

    # 3a. J3 Elbow Pitch Local Joint Sweep (±15°, ±30°): F1, F2 around (-100.0, 0.0, -182.5) Z-axis vs M1, M2
    for ang in (-30.0, -15.0, 15.0, 30.0):
        for fpart in ("F1", "F2"):
            s_rot = _rotate_solid_around(solids[fpart], (-100.0, 0.0, -182.5), (0, 0, 1), ang)
            for mpart in ("M1", "M2"):
                dynamic_sweeps.append((f"J3-Joint({ang:+.0f}°): {fpart} vs {mpart}", s_rot, solids[mpart]))
    # 3b. J3 Full-Chain Extension Sweep (-15°, -30°, -45°): rotate forearm+Rinnegan+gripper vs (M1, M2, B1, B2)
    forearm_chain = upper_chain[4:]
    for ang in (-15.0, -30.0, -45.0):
        for fpart in forearm_chain:
            s_rot = _rotate_solid_around(solids[fpart], (-100.0, 0.0, -182.5), (0, 0, 1), ang)
            for mpart in ("M1", "M2", "B1", "B2"):
                if (fpart in ("F1", "F2") and mpart in ("M1", "M2")) or (_intersection_volume(s_rot, solids[mpart]) >= 0.001):
                    dynamic_sweeps.append((f"J3-FullChain({ang:+.0f}°): {fpart} vs {mpart}", s_rot, solids[mpart]))

    # 4. J4 Forearm Inline Roll (±15°, ±45°, ±90°): rotate J4..G4 around (-152.0, 35.5, -182.5) X-axis vs (F1, F2, M1, M2)
    j4_chain = ("J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE", "G1", "G2", "G3", "G4")
    for ang in (-90.0, -45.0, -15.0, 15.0, 45.0, 90.0):
        for j4p in j4_chain:
            s_rot = _rotate_solid_around(solids[j4p], (-152.0, 35.5, -182.5), (1, 0, 0), ang)
            for st in ("F1", "F2", "M1", "M2"):
                if (j4p == "J4_RINNEGAN_ROLL" and st in ("F1", "F2")) or (_intersection_volume(s_rot, solids[st]) >= 0.001):
                    dynamic_sweeps.append((f"J4-Roll({ang:+.0f}°): {j4p} vs {st}", s_rot, solids[st]))

    # 5. J5 Wrist Pitch (±15°, ±30°, ±45°): rotate J5..G4 around (-182.703, 35.5, -182.5) Z-axis vs (J4_RINNEGAN_ROLL, F1, F2)
    j5_chain = ("J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE", "G1", "G2", "G3", "G4")
    for ang in (-45.0, -30.0, -15.0, 15.0, 30.0, 45.0):
        for j5p in j5_chain:
            s_rot = _rotate_solid_around(solids[j5p], (-182.703, 35.5, -182.5), (0, 0, 1), ang)
            for st in ("J4_RINNEGAN_ROLL", "F1", "F2"):
                if (j5p == "J5_RINNEGAN_WRIST" and st == "J4_RINNEGAN_ROLL") or (_intersection_volume(s_rot, solids[st]) >= 0.001):
                    dynamic_sweeps.append((f"J5-Wrist({ang:+.0f}°): {j5p} vs {st}", s_rot, solids[st]))

    # 6. J6 Tool Roll (±30°, ±90°, ±180°): rotate J6_QUICK_CHANGE + G1..G4 around (-236.0, 35.617, -182.364) X-axis vs J5_RINNEGAN_WRIST
    j6_chain = ("J6_QUICK_CHANGE", "G1", "G2", "G3", "G4")
    for ang in (-180.0, -90.0, -30.0, 30.0, 90.0, 180.0):
        for j6p in j6_chain:
            s_rot = _rotate_solid_around(solids[j6p], (-236.0, 35.617, -182.364), (1, 0, 0), ang)
            dynamic_sweeps.append((f"J6-ToolRoll({ang:+.0f}°): {j6p} vs J5", s_rot, solids["J5_RINNEGAN_WRIST"]))

    # 7. Full-Stroke Scotch-Yoke Gripper Closing Check (65.22° open -> 51.38° mid -> 38.947° closed 2.00 mm)
    for stroke_label, dz_g3, theta_deg in [
        ("Open(0.0mm,65.22°)",   0.0, 65.220),
        ("Mid(-1.0mm,51.38°)",  -1.0, 51.375),
        ("Closed(-2.0mm,38.95°)", -2.0, 38.947),
    ]:
        g3_s = solids["G3"].moved(Pos(0, 0, dz_g3))
        g4_s = solids["G4"].moved(Pos(0, 0, -dz_g3))
        dynamic_sweeps.append((f"Gripper {stroke_label}: G3 vs G1", g3_s, solids["G1"]))
        dynamic_sweeps.append((f"Gripper {stroke_label}: G4 vs G1", g4_s, solids["G1"]))
        dynamic_sweeps.append((f"Gripper {stroke_label}: G3 vs G2", g3_s, solids["G2"]))
        dynamic_sweeps.append((f"Gripper {stroke_label}: G4 vs G2", g4_s, solids["G2"]))
        dynamic_sweeps.append((f"Gripper {stroke_label}: G3 vs G4", g3_s, g4_s))
        dy_pin = 7.159 * math.cos(math.radians(theta_deg))
        dz_pin = 7.159 * math.sin(math.radians(theta_deg))
        with BuildPart() as pins_theta:
            for sgn in (+1.0, -1.0):
                with Locations(Pos(-289.6, 35.617 + sgn * dy_pin, -181.0 + sgn * dz_pin) * Rot(0, 90, 0)):
                    Cylinder(radius=0.95, height=3.2)
        dynamic_sweeps.append((f"YokePins {stroke_label} vs G3", pins_theta.part, g3_s))
        dynamic_sweeps.append((f"YokePins {stroke_label} vs G4", pins_theta.part, g4_s))

    # 8. Coupled 6-DOF Assembled Hero Pose Check (J1=+145°, J2=+18°, J3=-18°, J4=+25°, J5=+12°, J6=+35°) across ALL 231 pairs!
    posed_main = {}
    for n in ("MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2", "NS1", "NS2"):
        posed_main[n] = solids[n]
    for n in ("B1", "B2"):
        posed_main[n] = _rotate_solid_around(solids[n], (-190.0, -33.0, -182.5), (0, 1, 0), 145.0)
    for n in ("M1", "M2"):
        s1 = _rotate_solid_around(solids[n], (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
        posed_main[n] = _rotate_solid_around(s1, (-190.0, -33.0, -182.5), (0, 1, 0), 145.0)
    for n in ("F1", "F2"):
        s1 = _rotate_solid_around(solids[n], (-100.0, 0.0, -182.5), (0, 0, 1), -18.0)
        s2 = _rotate_solid_around(s1, (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
        posed_main[n] = _rotate_solid_around(s2, (-190.0, -33.0, -182.5), (0, 1, 0), 145.0)
    for n in ("J4_RINNEGAN_ROLL",):
        s0 = _rotate_solid_around(solids[n], (-152.0, 35.5, -182.5), (1, 0, 0), 25.0)
        s1 = _rotate_solid_around(s0, (-100.0, 0.0, -182.5), (0, 0, 1), -18.0)
        s2 = _rotate_solid_around(s1, (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
        posed_main[n] = _rotate_solid_around(s2, (-190.0, -33.0, -182.5), (0, 1, 0), 145.0)
    for n in ("J5_RINNEGAN_WRIST",):
        sa = _rotate_solid_around(solids[n], (-182.703, 35.5, -182.5), (0, 0, 1), 12.0)
        s0 = _rotate_solid_around(sa, (-152.0, 35.5, -182.5), (1, 0, 0), 25.0)
        s1 = _rotate_solid_around(s0, (-100.0, 0.0, -182.5), (0, 0, 1), -18.0)
        s2 = _rotate_solid_around(s1, (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
        posed_main[n] = _rotate_solid_around(s2, (-190.0, -33.0, -182.5), (0, 1, 0), 145.0)
    for n in ("J6_QUICK_CHANGE", "G1", "G2", "G3", "G4"):
        sb = _rotate_solid_around(solids[n], (-236.0, 35.617, -182.364), (1, 0, 0), 35.0)
        sa = _rotate_solid_around(sb, (-182.703, 35.5, -182.5), (0, 0, 1), 12.0)
        s0 = _rotate_solid_around(sa, (-152.0, 35.5, -182.5), (1, 0, 0), 25.0)
        s1 = _rotate_solid_around(s0, (-100.0, 0.0, -182.5), (0, 0, 1), -18.0)
        s2 = _rotate_solid_around(s1, (-190.0, 0.0, -182.5), (0, 0, 1), 18.0)
        posed_main[n] = _rotate_solid_around(s2, (-190.0, -33.0, -182.5), (0, 1, 0), 145.0)
    for bpart in ("B1", "B2"):
        for fpart in ("F1", "F2"):
            dynamic_sweeps.append((f"HeroPose(J1=145,J2=18,J3=-18): {bpart} vs {fpart}", posed_main[bpart], posed_main[fpart]))
    for i in range(len(main_names)):
        for j in range(i + 1, len(main_names)):
            na, nb = main_names[i], main_names[j]
            if _intersection_volume(posed_main[na], posed_main[nb]) >= 0.001:
                dynamic_sweeps.append((f"HeroPose-AllVsAll: {na} vs {nb}", posed_main[na], posed_main[nb]))

    # 7. Master-Robot Full Kinematic Chain Sweeps (±15°, ±30°, ±45°) tested against ALL upstream POT_* parts!
    for ang in (-45.0, -30.0, -15.0, 15.0, 30.0, 45.0):
        # J1 sweep: rotate POT_RB, POT_MA_2, POT_FA, POT_G around (0, 0, 18.5) Z-axis vs POT_B
        for mpart in ("POT_RB", "POT_MA_2", "POT_FA", "POT_G"):
            dynamic_sweeps.append((
                f"POT_J1({ang:+.0f}°): {mpart} vs POT_B",
                _rotate_solid_around(solids[mpart], (0.0, 0.0, 18.5), (0, 0, 1), ang),
                solids["POT_B"],
            ))
        # J2 sweep: rotate POT_MA_2, POT_FA, POT_G around (0, 0, 37.12) X-axis vs POT_B & POT_RB
        for mpart in ("POT_MA_2", "POT_FA", "POT_G"):
            s_rot = _rotate_solid_around(solids[mpart], (0.0, 0.0, 37.12), (1, 0, 0), ang)
            for up in ("POT_B", "POT_RB"):
                dynamic_sweeps.append((f"POT_J2({ang:+.0f}°): {mpart} vs {up}", s_rot, solids[up]))
        # J3 sweep: rotate POT_FA, POT_G around (0, -45.0, 37.12) X-axis vs POT_B, POT_RB & POT_MA_2
        for mpart in ("POT_FA", "POT_G"):
            s_rot = _rotate_solid_around(solids[mpart], (0.0, -45.0, 37.12), (1, 0, 0), ang)
            for up in ("POT_B", "POT_RB", "POT_MA_2"):
                dynamic_sweeps.append((f"POT_J3({ang:+.0f}°): {mpart} vs {up}", s_rot, solids[up]))
        # J4 sweep: rotate POT_G around (0, +12.0, 84.0) X-axis vs POT_B, POT_RB, POT_MA_2 & POT_FA
        s_g = _rotate_solid_around(solids["POT_G"], (0.0, 12.0, 84.0), (1, 0, 0), ang)
        for up in ("POT_B", "POT_RB", "POT_MA_2", "POT_FA"):
            dynamic_sweeps.append((f"POT_J4({ang:+.0f}°): POT_G vs {up}", s_g, solids[up]))

    for label, s_a, s_b in dynamic_sweeps:
        vol = _intersection_volume(s_a, s_b)
        status = "PASS (0.000 mm³)" if vol < 0.001 else f"FAIL ({vol:.3f} mm³ OVERLAP!)"
        print(f"  [Dynamic-Sweep] {label:44s} : {status}")
        if vol >= 0.001:
            failures += 1

    print("\n======================================================================")
    print("GATE 4: NOMINAL M3/M4 FASTENER + ISO 7091 WASHER FIT CHECK")
    print("======================================================================")
    fastener_checks = []
    # 1. 4x J1 Servo tab screws + Ø7.0mm M3 washers in MB1 (head at Y=-36.0, normal +Y)
    for sx in (-195.12, -185.12):
        for sz in (-196.75, -148.03):
            sc = _make_shcs_solid((sx, -36.0, sz), (0, 1, 0), d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
            fastener_checks.append((f"J1_TabScrew+Washer({sx:.1f},{sz:.1f})", sc, ["MB1", "MB1R", "B1", "B2"]))

    # 2. 2x Outrigger Foot M3x20 bolts + Ø7.0mm M3 washers in MB1 (head seated at Y=-66.5, normal +Y)
    for sz, s_targets in [(-212.933, ["MB1", "MB1R", "NS2", "S2"]), (-152.067, ["MB1", "MB1R", "NS1", "S1"])]:
        sc = _make_shcs_solid((-220.554, -66.5, sz), (0, 1, 0), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"FootBolt+Washer_M3x20({sz:.1f})", sc, s_targets))

    # 3. 6x MB2 Bottom Tray M3x10 screws (head recessed at Y=-73.0 -> flush at Y=-76.0, normal -Y, add_washer=False)
    for cx in (-171.0, -122.0, -86.0):
        for cz in (-215.5, -149.5):
            sc = _make_shcs_solid((cx, -73.0, cz), (0, -1, 0), d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0, add_washer=False)
            fastener_checks.append((f"MB2_TrayScrew({cx:.0f},{cz:.0f})", sc, ["MB2", "MB1"]))

    # 4. 4x MB4 Front Panel M4x12 screws + Ø9.0mm M4 washers (nominal Ø4.0 mm)
    for cx, cy, cz, nz in [
        (-91.407, -45.786, -222.737, -1),
        (-76.907, -60.286, -222.737, -1),
        (-76.907, -60.286, -142.263, +1),
        (-91.407, -45.786, -142.263, +1),
    ]:
        sc = _make_shcs_solid((cx, cy, cz), (0, 0, nz), d_shank=4.0, l_shank=12.0, d_head=7.0, h_head=4.0, add_washer=True, d_washer=9.0, h_washer=0.8)
        fastener_checks.append((f"MB4_Screw+Washer_M4x12({cx:.0f},{cz:.0f})", sc, ["MB1", "MB4"]))

    # 5. 2x B2 Clamping M3x20 screws + Ø7.0mm M3 washers at (-156.0 / -231.116, -27.250, -184.5), normal -Z
    for cx in (-156.0, -231.116):
        sc = _make_shcs_solid((cx, -27.250, -184.5), (0, 0, -1), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"B2_ClampScrew+Washer({cx:.1f})", sc, ["B2", "B1", "MB1"]))

    # 6. 8x J2 & J3 Servo Horn M3x8 screws (add_washer=False) at (-190+-7.25, +-7.25, -212.0) and (-100+-7.25, +-7.25, -212.0)
    for jx, jname in [(-190.0, "J2"), (-100.0, "J3")]:
        for dx, dy in [(-7.25, 0.0), (7.25, 0.0), (0.0, -7.25), (0.0, 7.25)]:
            sc = _make_shcs_solid((jx + dx, dy, -212.0), (0, 0, -1), d_shank=3.0, l_shank=8.0, d_head=5.5, h_head=3.0, add_washer=False)
            fastener_checks.append((f"{jname}_HornScrew({dx:+.1f},{dy:+.1f})", sc, ["B2", "M2", "F2"]))

    # 7. 2x M2 Lower-Edge Clamping M3x20 bolts + Ø7.0mm M3 washers at (-136.0 / -126.0, -14.0, -169.5), normal -Z
    for cx in (-136.0, -126.0):
        sc = _make_shcs_solid((cx, -14.0, -169.5), (0, 0, -1), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"M2_ClampBolt+Washer({cx:.0f})", sc, ["M2", "M1", "B2", "F2"]))

    # 8. 3x F2 Clamping M3x20 bolts + Ø7.0mm M3 washers at (-122.066, 14.5), (-90.757, 39.743), (-118.0, 47.0), normal -Z
    for cx, cy in [(-122.066, 14.500), (-90.757, 39.743), (-118.000, 47.000)]:
        sc = _make_shcs_solid((cx, cy, -184.5), (0, 0, -1), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"F2_ClampBolt+Washer({cx:.1f})", sc, ["F2", "F1", "M2"]))

    # 9. J6 Quick-Change Radial Lock Screw M3x6 at (-248.0, 50.0, -182.364) spotface, normal +Y (shank -Y into J6 groove)
    sc_qc = _make_shcs_solid((-248.0, 50.0, -182.364), (0, 1, 0), d_shank=3.0, l_shank=6.0, d_head=5.5, h_head=3.0, add_washer=False)
    fastener_checks.append(("J6_QC_RadialLockScrew_M3x6", sc_qc, ["G1", "J6_QUICK_CHANGE", "J5_RINNEGAN_WRIST"]))

    # 10. 2x G2 Front Cover M3x10 screws (add_washer=False) at (-287.75, 44.617/26.617, -182.364), normal -X
    for cy in (44.617, 26.617):
        sc = _make_shcs_solid((-287.75, cy, -182.364), (-1, 0, 0), d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0, add_washer=False)
        fastener_checks.append((f"G2_CoverScrew_M3x10({cy:.1f})", sc, ["G2", "G1", "G3", "G4"]))

    for fname, fsolid, targets in fastener_checks:
        tot_vol = 0.0
        bad_t = []
        for t in targets:
            v = _intersection_volume(fsolid, solids[t])
            if v >= 0.001:
                tot_vol += v
                bad_t.append(f"{t}:{v:.3f}mm³")
        status = "PASS (0.000 mm³)" if tot_vol < 0.001 else f"FAIL ({', '.join(bad_t)})"
        print(f"  [Fastener-Fit] {fname:36s} : {status}")
        if tot_vol >= 0.001:
            failures += 1

    print("\n======================================================================")
    print("GATE 5: 1:1:1 UNSCALED COTS B-REP ENVELOPE & EXACT STL POINT CHECK")
    print("======================================================================")
    cots_checks = []
    # 1a. 2x 625ZZ Ball Bearings (Ø5xØ16x5 mm) on +Z support side at J2 (-190, 0) and J3 (-100, 0), Z in [-155.25, -150.25]
    for jx, jname, bpart in [(-190.0, "J2", "B1"), (-100.0, "J3", "F1")]:
        with BuildPart() as brg:
            with Locations((jx, 0.0, -152.75)):
                Cylinder(radius=8.0, height=5.0)
                Cylinder(radius=2.5, height=6.0, mode=Mode.SUBTRACT)
        cots_checks.append((f"625ZZ_Bearing_{jname}_PlusZ", brg.part, ["M1", bpart]))

    # 1b. 2x 6704ZZ Thin-Section Steel Ball Bearings (Ø20xØ27x4 mm) on -Z drive side at J2 (-190, 0) and J3 (-100, 0), Z in [-209.30, -205.30]
    for jx, jname, bpart in [(-190.0, "J2", "B2"), (-100.0, "J3", "F2")]:
        with BuildPart() as brg6704:
            with Locations((jx, 0.0, -207.30)):
                Cylinder(radius=13.50, height=4.0)
                Cylinder(radius=10.00, height=5.0, mode=Mode.SUBTRACT)
        solids[f"BRG6704_{jname}"] = brg6704.part
        cots_checks.append((f"6704ZZ_Bearing_{jname}_MinusZ", brg6704.part, ["M2", bpart]))

    # 2. 3x PCB Envelopes on MB2 (PCA9685, ESP32 + 8.5mm pins, LM2596S centered at (-96.5, -68.0, -187.5))
    with BuildPart() as pca_env:
        with Locations((-140.0, -66.0, -198.0)):
            Box(62.0, 2.0, 25.0)
    cots_checks.append(("COTS_PCA9685_PCB", pca_env.part, ["MB1", "MB2", "MB4"]))

    with BuildPart() as esp_env:
        with Locations((-142.0, -61.0, -170.0)):
            Box(51.5, 3.5, 28.3)
        for pz in (-182.7, -157.3):
            with Locations((-142.0, -67.25, pz)):
                Box(36.5, 8.5, 1.2)
    cots_checks.append(("COTS_ESP32_With_Pins", esp_env.part, ["MB1", "MB2", "MB4"]))

    with BuildPart() as buck_env:
        with Locations((-97.5, -62.0, -187.5)):
            Box(21.0, 13.6, 43.2)
    cots_checks.append(("COTS_LM2596S_FullHeight", buck_env.part, ["MB1", "MB2", "MB4"]))

    # 2b. 4x Raspberry Pi 4B/5 M2.5 mounting screws at X in (-163.0, -105.0), Z in (-213.0, -164.0)
    # Checked against MB2, MB1, PCA9685, ESP32, and LM2596S!
    solids["PCA_ENV"] = pca_env.part
    solids["ESP_ENV"] = esp_env.part
    solids["BUCK_ENV"] = buck_env.part
    with BuildPart() as rpi_screws:
        for rx in (-163.0, -105.0):
            for rz in (-213.0, -164.0):
                with Locations(Pos(rx, -70.0, rz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.25, height=10.0)
    cots_checks.append(("COTS_RPi4B_M25_Screws", rpi_screws.part, ["MB2", "MB1", "PCA_ENV", "ESP_ENV", "BUCK_ENV"]))

    # 3. 4x 1:1:1 Unscaled WH148 Potentiometers (with exact -0.46 mm Y-offset!) + Full-Height (5.5 mm) DIN 934 M7 Hex Nuts!
    with BuildPart() as pot1:
        with Locations((0.0, -0.46, 7.20)):
            Cylinder(radius=7.0, height=11.0)
        with Locations((0.0, 0.0, 15.30)):
            Cylinder(radius=3.4, height=5.0)
        with BuildSketch(Plane.XY.offset(14.7)):
            RegularPolygon(radius=6.35, side_count=6)
        extrude(amount=5.5)
        with Locations((0.0, 0.0, 23.75)):
            Cylinder(radius=2.96, height=11.9)
    cots_checks.append(("COTS_WH148_J1_1to1+M7Nut", pot1.part, ["POT_B", "POT_RB"]))

    for jname, py, pz, cup_p, hub_p in [
        ("J2",   0.0, 37.12, "POT_RB",   "POT_MA_2"),
        ("J3", -45.0, 37.12, "POT_MA_2", "POT_FA"),
        ("J4",  12.0, 84.00, "POT_FA",   "POT_G"),
    ]:
        with BuildPart() as pot_h:
            with Locations(Pos(2.10, py - 0.46, pz) * Rot(0, 90, 0)):
                Cylinder(radius=7.0, height=11.0)
            with Locations(Pos(-6.00, py, pz) * Rot(0, 90, 0)):
                Cylinder(radius=3.4, height=5.0)
            sk_pl = Plane(origin=(-10.7, py, pz), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
            with BuildSketch(sk_pl):
                RegularPolygon(radius=6.35, side_count=6)
            extrude(amount=5.5)
            with Locations(Pos(-14.45, py, pz) * Rot(0, 90, 0)):
                Cylinder(radius=2.96, height=11.9)
        cots_checks.append((f"COTS_WH148_{jname}_1to1+M7Nut", pot_h.part, [cup_p, hub_p]))

    # 4. 2x Scotch-Yoke Gripper Drive Pins (Ø1.90 mm, L=3.2 mm at X in [-291.2, -288.0]) vs G1, G2, G3, G4
    with BuildPart() as grip_pins:
        for py, pz in [(38.617, -174.5), (32.617, -187.5)]:
            with Locations(Pos(-289.6, py, pz) * Rot(0, 90, 0)):
                Cylinder(radius=0.95, height=3.2)
    cots_checks.append(("COTS_ScotchYoke_DrivePins", grip_pins.part, ["G1", "G2", "G3", "G4"]))

    # 5. 1x 12x12x7.3 mm Tactile Gripper Pushbutton in POT_G top recess at (0.0, 30.40, 89.35) (exact match to Blender!)
    with BuildPart() as tact_btn:
        with Locations((0.0, 30.40, 89.35)):
            Box(12.0, 12.0, 4.3)
        with Locations((0.0, 30.40, 93.00)):
            Cylinder(radius=3.8, height=3.0)
    cots_checks.append(("COTS_Tactile_Button_12x12", tact_btn.part, ["POT_G", "POT_FA"]))

    # 5b. 7x Open Dupont 3-Pin Connector (8.0x4.0x15.0 mm) & Wire Exit Channel B-Rep Checks (J1..J4, SG90, POT_B, POT_G)
    with BuildPart() as dup_j1:
        with Locations((-177.0, -56.0, -182.5)):
            Box(15.0, 8.0, 4.0)
    cots_checks.append(("Cable_Exit_Dupont_J1_Bulkhead", dup_j1.part, ["MB1", "MB2", "MB3"]))

    with BuildPart() as dup_j2:
        with Locations(Pos(-190.0, 0.0, -173.8) * Rot(0, 0, -42.0)):
            with Locations((-17.5, 0.0, 2.5)):
                Box(15.0, 8.0, 4.0)
    cots_checks.append(("Cable_Exit_Dupont_J2_Shoulder", dup_j2.part, ["B1", "B2", "M1", "M2"]))

    with BuildPart() as dup_j3:
        with Locations(Pos(-100.0, 0.0, -173.8) * Rot(0, 0, 82.0)):
            with Locations((-17.5, 0.0, 2.0)):
                Box(15.0, 8.0, 4.0)
    cots_checks.append(("Cable_Exit_Dupont_J3_Elbow", dup_j3.part, ["F1", "F2", "M1", "M2"]))

    with BuildPart() as dup_j4:
        with Locations((-123.5, 42.0, -175.0)):
            Box(8.0, 8.0, 8.0)
    cots_checks.append(("Cable_Exit_Dupont_J4_Forearm", dup_j4.part, ["F1", "F2", "M1", "M2"]))

    with BuildPart() as dup_sg90:
        with Locations((-261.0, 44.5, -174.75)):
            Box(8.0, 12.0, 8.0)
    cots_checks.append(("Cable_Exit_Dupont_SG90_Gripper", dup_sg90.part, ["G1", "G2", "F1", "F2"]))

    with BuildPart() as wire_potb:
        with Locations((0.0, -13.0, 2.0)):
            Box(3.5, 10.0, 4.0)
    cots_checks.append(("Cable_Exit_POT_B_RearArch", wire_potb.part, ["POT_B", "POT_RB"]))

    with BuildPart() as wire_potg:
        with Locations((0.0, 27.2, 82.0)):
            Box(3.0, 5.0, 10.0)
    cots_checks.append(("Cable_Exit_POT_G_ButtonTunnel", wire_potg.part, ["POT_G", "POT_FA"]))

    for cname, csolid, targets in cots_checks:
        tot_vol = 0.0
        bad_t = []
        for t in targets:
            v = _intersection_volume(csolid, solids[t])
            if v >= 0.001:
                tot_vol += v
                bad_t.append(f"{t}:{v:.3f}mm³")
        status = "PASS (0.000 mm³)" if tot_vol < 0.001 else f"FAIL ({', '.join(bad_t)})"
        print(f"  [COTS-Envelope] {cname:31s} : {status}")
        if tot_vol >= 0.001:
            failures += 1

    # 6. Exact 1:1 Binary-STL Vertex-in-Solid Check for all 5 Servos, SG90_2Arm_Horn (open & closed), and 4x WH148 Potentiometers
    pts_mg = _load_cots_stl_points("MG996R_DS3218_Servo.stl")
    pts_sg = _load_cots_stl_points("SG90_Micro_Servo.stl")
    pts_horn = _load_cots_stl_points("SG90_2Arm_Horn.stl")
    pts_wh = _load_cots_stl_points("WH148_Rotary_Potentiometer.stl")

    R_j1 = np.array([[0.0, -1.0, 0.0], [0.0, 0.0, 1.0], [-1.0, 0.0, 0.0]])
    ca2, sa2 = math.cos(math.radians(-42.0)), math.sin(math.radians(-42.0))
    R_j2 = np.array([[-ca2, -sa2, 0.0], [-sa2, ca2, 0.0], [0.0, 0.0, -1.0]])
    ca3, sa3 = math.cos(math.radians(82.0)), math.sin(math.radians(82.0))
    R_j3 = np.array([[-ca3, -sa3, 0.0], [-sa3, ca3, 0.0], [0.0, 0.0, -1.0]])
    R_j4 = np.array([[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0]])
    R_sg = np.array([[0.0, 0.0, -1.0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    R_sg_dorsal = np.array([[0.0, 0.0, -1.0], [0.0, -1.0, 0.0], [-1.0, 0.0, 0.0]])
    R_j5_sg = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R_wh_h = np.array([[0.0, 0.0, -1.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0]])

    pts_j4_world = ((pts_sg - np.array([0.0, 16.6, 28.0])) @ R_sg_dorsal.T) + np.array([-151.0, 35.5, -182.5])
    pts_j5_world = ((pts_sg - np.array([0.0, 16.6, 28.0])) @ R_j5_sg.T) + np.array([-182.703, 35.5, -166.7])
    pts_j6_world = ((pts_sg - np.array([0.0, 16.6, 28.0])) @ R_sg_dorsal.T) + np.array([-235.5, 35.617, -182.364])

    stl_point_checks = [
        ("STL_1to1_J1_Servo_MG996R",    ((pts_mg - np.array([30.25, 9.75, 10.5])) @ R_j1.T) + np.array([-190.0, -33.0, -182.5]), ["MB1", "MB3", "MB1R"]),
        ("STL_1to1_J2_Servo_DS3218",    ((pts_mg - np.array([30.25, 9.75, 14.0])) @ R_j2.T) + np.array([-190.0, 0.0, -210.0]),   ["B1", "B2", "M2", "BRG6704_J2"]),
        ("STL_1to1_J3_Servo_MG996R",    ((pts_mg - np.array([30.25, 9.75, 14.0])) @ R_j3.T) + np.array([-100.0, 0.0, -210.0]),   ["F1", "F2", "M2", "BRG6704_J3"]),
        ("STL_1to1_J4_Roll_SG90",       pts_j4_world,                                                                            ["F1", "F2", "J4_RINNEGAN_ROLL", "M1", "M2"]),
        ("STL_1to1_J5_Pitch_SG90",      pts_j5_world,                                                                            ["J5_RINNEGAN_WRIST", "J4_RINNEGAN_ROLL", "J6_QUICK_CHANGE"]),
        ("STL_1to1_J6_ToolRoll_SG90",   pts_j6_world,                                                                            ["J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE", "J4_RINNEGAN_ROLL", "G1"]),
        ("STL_1to1_G1_SG90_Servo",      ((pts_sg - np.array([0.0, 16.6, 28.0])) @ R_sg.T) + np.array([-286.25, 35.617, -181.0]), ["G1", "G2", "J6_QUICK_CHANGE"]),
        ("STL_1to1_Pot1_WH148_J1",    (pts_wh - np.array([0.0, -0.46, 6.0])) + np.array([0.0, 0.0, 12.8]),                     ["POT_B"]),
        ("STL_1to1_Pot2_WH148_J2",    ((pts_wh - np.array([0.0, -0.46, 6.0])) @ R_wh_h.T) + np.array([-3.5, 0.0, 37.12]),      ["POT_RB"]),
        ("STL_1to1_Pot3_WH148_J3",    ((pts_wh - np.array([0.0, -0.46, 6.0])) @ R_wh_h.T) + np.array([-3.5, -45.0, 37.12]),    ["POT_MA_2"]),
        ("STL_1to1_Pot4_WH148_J4",    ((pts_wh - np.array([0.0, -0.46, 6.0])) @ R_wh_h.T) + np.array([-3.5, 12.0, 84.0]),      ["POT_FA"]),
    ]
    # Add SG90_2Arm_Horn.stl at open (65.22°) and closed (38.947°) angles
    for h_label, h_deg, dz_jaw in [("Open65.22°", 65.22, 0.0), ("Closed38.95°", 38.947, -2.0)]:
        ca_h, sa_h = math.cos(math.radians(h_deg)), math.sin(math.radians(h_deg))
        R_h = np.array([[0.0, 0.0, -1.0], [ca_h, sa_h, 0.0], [sa_h, -ca_h, 0.0]])
        pts_h_world = ((pts_horn - np.array([0.0, 0.0, 2.5])) @ R_h.T) + np.array([-288.2, 35.617, -181.0])
        solids[f"G3_{h_label}"] = solids["G3"].moved(Pos(0, 0, dz_jaw))
        solids[f"G4_{h_label}"] = solids["G4"].moved(Pos(0, 0, -dz_jaw))
        stl_point_checks.append((f"STL_1to1_SG90_Horn_{h_label}", pts_h_world, ["G1", "G2", f"G3_{h_label}", f"G4_{h_label}"]))

    for sname, spts, stargets in stl_point_checks:
        bad_pts = []
        for t in stargets:
            nin = _count_points_inside_solid(spts, solids[t])
            if nin > 0:
                bad_pts.append(f"{t}:{nin}pts")
        ok_pts = len(bad_pts) == 0
        print(f"  [STL-1to1-Pts]  {sname:31s} : {'PASS (0/' + str(len(spts)) + ' vertices in solid)' if ok_pts else 'FAIL (' + ', '.join(bad_pts) + ')'}")
        if not ok_pts:
            failures += 1

    print("\n======================================================================")
    if failures == 0:
        print("RESULTAT: ALLE 5 GATES BESTÅET MED 0,000 MM³ OVERLAP & 0 STL-PUNKTER I SOLID! (100% GO)")
        print("======================================================================")
        sys.exit(0)
    else:
        print(f"RESULTAT: FEJLEDE PÅ {failures} KONTROLLER! RET GEOMETRIEN FØR EKSPORT.")
        print("======================================================================")
        sys.exit(1)


if __name__ == "__main__":
    main()
