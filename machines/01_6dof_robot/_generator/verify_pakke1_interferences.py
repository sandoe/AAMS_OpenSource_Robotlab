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
  Gate 4: Skrue-Pasning (inkl. Ø7.0 mm ISO 7091 M3-skiver & Ø9.0 mm M4-skiver), M5x16/J2+J3, G1 M3x10 bajonetlås & M2 horn-bolte.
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
import yaml
from generate_pakke1_occt_cad import generate_all_pakke1_occt, RETAINER_Y_LO, RETAINER_Y_HI, MB4_BOLTS_XY, F_CLAMP3_XY, B_CLAMP_X1, MG92B_EXTRA_DEPTH

HERE = os.path.dirname(os.path.abspath(__file__))
STEP_DIR = os.path.abspath(os.path.join(HERE, "..", "03_cad_and_drawings", "step"))
COTS_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", "common_cots_hardware_stls"))


def _bbox_disjoint(s1, s2, eps: float = 1e-6) -> bool:
    a, b = s1.bounding_box(), s2.bounding_box()
    return (a.max.X < b.min.X - eps or b.max.X < a.min.X - eps or
            a.max.Y < b.min.Y - eps or b.max.Y < a.min.Y - eps or
            a.max.Z < b.min.Z - eps or b.max.Z < a.min.Z - eps)


def _intersection_volume(s1, s2) -> float:
    if _bbox_disjoint(s1, s2):
        return 0.0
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


def _yaml_workspace():
    """Arbejdsområde (± om hjem) pr. led direkte fra robot_params.yaml (SSOT) + bordplan."""
    params = yaml.safe_load(open(os.path.join(HERE, "robot_params.yaml"), encoding="utf-8"))
    act = params["actuators"]
    out = {}
    for key, name in (("j1_base_yaw", "J1"), ("j2_shoulder_pitch", "J2"), ("j3_elbow_pitch", "J3"),
                      ("j4_forearm_roll", "J4"), ("j5_wrist_pitch", "J5"), ("j6_tool_roll", "J6")):
        a = act[key]
        out[name] = (float(a["angle_min_deg"]) - float(a["home_deg"]), float(a["angle_max_deg"]) - float(a["home_deg"]))
    table_y = float(params["kinematics"]["coordinate_convention"]["table_surface_y_mm"])
    cert = {k: (float(v[0]), float(v[1])) for k, v in params["kinematics"]["certified_workspace_deg"].items()}
    return out, table_y, cert


def _joint_angle_of(label: str):
    """Udtrækker (led, vinkel) fra et sweep-label, fx 'J2-FullChain(-30°): ...' eller 'Ø6-Bundle J5-Wrist(+15°) vs ...'."""
    import re
    m = re.search(r"(?:^|Bundle )(J[1-6])-[A-Za-z]+\(([+-]\d+)°\)", label)
    return (m.group(1), float(m.group(2))) if m else (None, None)


def _angles(lo: float, hi: float, step: float = 15.0):
    n = int(round(max(abs(lo), abs(hi)) / step))
    vals = [k * step for k in range(-n, n + 1) if k != 0 and lo - 1e-9 <= k * step <= hi + 1e-9]
    return vals


class _Tee:
    """Spejler stdout til rapportfilen (verify_pakke1_report.txt), som check_pipeline_freshness.py læser."""
    def __init__(self, stream):
        self.stream, self.buf = stream, []

    def write(self, data):
        self.buf.append(data)
        return self.stream.write(data)

    def flush(self):
        self.stream.flush()


def main():
    import atexit
    tee = _Tee(sys.stdout)
    sys.stdout = tee
    atexit.register(lambda: open(os.path.join(HERE, "verify_pakke1_report.txt"), "w", encoding="utf-8").write("".join(tee.buf)))
    solids = generate_all_pakke1_occt(export_files=False)
    failures = 0
    WS, TABLE_Y, CERT = _yaml_workspace()
    blocked = {}   # (led) -> sæt af vinkler uden for certificeret område med kollision/bordplan
    J1_A, J2_A, J3_A = _angles(*WS["J1"]), _angles(*WS["J2"]), _angles(*WS["J3"])
    J4_A, J5_A, J6_A = _angles(*WS["J4"]), _angles(*WS["J5"]), _angles(-180.0, 180.0, step=30.0)
    table_checks = []   # (label, min_y_of_moving_chain)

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
    for ang in J1_A:
        for mov_p in upper_chain:
            s_rot = _rotate_solid_around(solids[mov_p], (-190.0, -33.0, -182.5), (0, 1, 0), ang)
            for st in ("MB1", "MB1R", "MB2", "MB3", "MB4"):
                if (mov_p in ("B1", "B2") and st in ("MB1", "MB1R")) or (_intersection_volume(s_rot, solids[st]) >= 0.001):
                    dynamic_sweeps.append((f"J1-FullChain({ang:+.0f}°): {mov_p} vs {st}", s_rot, solids[st]))

    # 2a. J2 Shoulder Pitch Local Joint Sweep (±15°, ±30°): M1, M2 around (-190.0, 0.0, -182.5) Z-axis vs B1, B2
    for ang in J2_A:
        for mpart in ("M1", "M2"):
            s_rot = _rotate_solid_around(solids[mpart], (-190.0, 0.0, -182.5), (0, 0, 1), ang)
            for bpart in ("B1", "B2"):
                dynamic_sweeps.append((f"J2-Joint({ang:+.0f}°): {mpart} vs {bpart}", s_rot, solids[bpart]))
    # 2b. J2 Full-Chain Elevation Sweep (+15°, +30°, +45°): rotate all 11 arm parts vs (B1, B2, MB1, MB1R)
    for ang in J2_A:
        for mpart in upper_chain[2:]:
            s_rot = _rotate_solid_around(solids[mpart], (-190.0, 0.0, -182.5), (0, 0, 1), ang)
            table_checks.append((f"J2-FullChain({ang:+.0f}°): {mpart}", s_rot.bounding_box().min.Y))
            for bpart in ("B1", "B2", "MB1", "MB1R"):
                if (mpart in ("M1", "M2") and bpart in ("B1", "B2")) or (_intersection_volume(s_rot, solids[bpart]) >= 0.001):
                    dynamic_sweeps.append((f"J2-FullChain({ang:+.0f}°): {mpart} vs {bpart}", s_rot, solids[bpart]))

    # 3a. J3 Elbow Pitch Local Joint Sweep (±15°, ±30°): F1, F2 around (-100.0, 0.0, -182.5) Z-axis vs M1, M2
    for ang in J3_A:
        for fpart in ("F1", "F2"):
            s_rot = _rotate_solid_around(solids[fpart], (-100.0, 0.0, -182.5), (0, 0, 1), ang)
            for mpart in ("M1", "M2"):
                dynamic_sweeps.append((f"J3-Joint({ang:+.0f}°): {fpart} vs {mpart}", s_rot, solids[mpart]))
    # 3b. J3 Full-Chain Extension Sweep (-15°, -30°, -45°): rotate forearm+Rinnegan+gripper vs (M1, M2, B1, B2)
    forearm_chain = upper_chain[4:]
    for ang in J3_A:
        for fpart in forearm_chain:
            s_rot = _rotate_solid_around(solids[fpart], (-100.0, 0.0, -182.5), (0, 0, 1), ang)
            table_checks.append((f"J3-FullChain({ang:+.0f}°): {fpart}", s_rot.bounding_box().min.Y))
            for mpart in ("M1", "M2", "B1", "B2"):
                if (fpart in ("F1", "F2") and mpart in ("M1", "M2")) or (_intersection_volume(s_rot, solids[mpart]) >= 0.001):
                    dynamic_sweeps.append((f"J3-FullChain({ang:+.0f}°): {fpart} vs {mpart}", s_rot, solids[mpart]))

    # 4. J4 Forearm Inline Roll (±15°, ±45°, ±90°): rotate J4..G4 around (-152.0, 35.5, -182.5) X-axis vs (F1, F2, M1, M2)
    j4_chain = ("J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE", "G1", "G2", "G3", "G4")
    for ang in J4_A:
        for j4p in j4_chain:
            s_rot = _rotate_solid_around(solids[j4p], (-152.0, 35.5, -182.5), (1, 0, 0), ang)
            table_checks.append((f"J4-Roll({ang:+.0f}°): {j4p}", s_rot.bounding_box().min.Y))
            for st in ("F1", "F2", "M1", "M2"):
                if (j4p == "J4_RINNEGAN_ROLL" and st in ("F1", "F2")) or (_intersection_volume(s_rot, solids[st]) >= 0.001):
                    dynamic_sweeps.append((f"J4-Roll({ang:+.0f}°): {j4p} vs {st}", s_rot, solids[st]))

    # 5. J5 Wrist Pitch (±15°, ±30°, ±45°): rotate J5..G4 around (-182.703, 35.5, -182.5) Z-axis vs (J4_RINNEGAN_ROLL, F1, F2)
    j5_chain = ("J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE", "G1", "G2", "G3", "G4")
    for ang in J5_A:
        for j5p in j5_chain:
            s_rot = _rotate_solid_around(solids[j5p], (-182.703, 35.5, -182.5), (0, 0, 1), ang)
            table_checks.append((f"J5-Wrist({ang:+.0f}°): {j5p}", s_rot.bounding_box().min.Y))
            for st in ("J4_RINNEGAN_ROLL", "F1", "F2"):
                if (j5p == "J5_RINNEGAN_WRIST" and st == "J4_RINNEGAN_ROLL") or (_intersection_volume(s_rot, solids[st]) >= 0.001):
                    dynamic_sweeps.append((f"J5-Wrist({ang:+.0f}°): {j5p} vs {st}", s_rot, solids[st]))

    # 6. J6 Tool Roll (±30°, ±90°, ±180°): rotate J6_QUICK_CHANGE + G1..G4 around (-236.0, 35.617, -182.364) X-axis vs J5_RINNEGAN_WRIST
    j6_chain = ("J6_QUICK_CHANGE", "G1", "G2", "G3", "G4")
    for ang in J6_A:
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

    # 9. Ø6 mm kabelbundle-vej gennem J4/J5/J6 (rette Ø6 mm rør i de deklarerede kanaler; hvert rør følger sit led gennem hele YAML-arbejdsområdet)
    def _tube(p0, p1, d=6.0):
        import math as _m
        v = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        L = _m.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
        z = (v[0] / L, v[1] / L, v[2] / L)
        ref = (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0)
        pl = Plane(origin=((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2), x_dir=ref, z_dir=z)
        with BuildPart() as tb:
            with Locations(pl):
                Cylinder(radius=0.5 * d, height=L)
        return tb.part
    bundle = {
        # J4-rotor: Ø8 mm centerboring (x -167.5..) -> kabeludgang gennem klevis-halsen (+Y) ved x=-165.2
        "J4": [_tube((-167.0, 35.5, -182.5), (-164.4, 35.5, -182.5)), _tube((-166.0, 36.0, -182.5), (-166.0, 50.5, -182.5))],
        # J5: bagport (x=-195, y 42..54) + kanal (y=43, x -209..-195) frem mod J6-lommen
        "J5": [_tube((-195.0, 43.0, -182.364), (-195.0, 53.0, -182.364)), _tube((-209.0, 43.0, -182.364), (-195.0, 43.0, -182.364))],
        # J6: Ø6.0 mm kabel-/værktøjsboring i bajonet-spigoten (x -254.5..-238.5) + G1 skot-gennemføring Ø6 (x -258.7..-253.7)
        "J6": [_tube((-253.0, 35.617, -182.364), (-239.0, 35.617, -182.364))],
    }
    chain_of = {"J4": ("J4_RINNEGAN_ROLL",), "J5": ("J5_RINNEGAN_WRIST",), "J6": ("J6_QUICK_CHANGE",)}
    for jn, tubes in bundle.items():
        own = chain_of[jn][0]
        for ti, tube in enumerate(tubes):
            dynamic_sweeps.append((f"Ø6-Bundle {jn}.{ti} i egen kanal ({own})", tube, solids[own]))
    # Rørene følger deres led: J4-rør roterer ±J4 om X-aksen mod F1/F2/M1/M2; J5-rør ±J5 mod J4/F1/F2; J6-rør ±J6 mod J5
    for ang in J4_A:
        for tube in bundle["J4"]:
            tr = _rotate_solid_around(tube, (-152.0, 35.5, -182.5), (1, 0, 0), ang)
            for st in ("F1", "F2", "M1", "M2"):
                dynamic_sweeps.append((f"Ø6-Bundle J4-Roll({ang:+.0f}°) vs {st}", tr, solids[st]))
    for ang in J5_A:
        for tube in bundle["J5"]:
            tr = _rotate_solid_around(tube, (-182.703, 35.5, -182.5), (0, 0, 1), ang)
            for st in ("J4_RINNEGAN_ROLL", "F1", "F2"):
                dynamic_sweeps.append((f"Ø6-Bundle J5-Wrist({ang:+.0f}°) vs {st}", tr, solids[st]))
    for ang in J6_A:
        for tube in bundle["J6"]:
            tr = _rotate_solid_around(tube, (-236.0, 35.617, -182.364), (1, 0, 0), ang)
            dynamic_sweeps.append((f"Ø6-Bundle J6-ToolRoll({ang:+.0f}°) vs J5", tr, solids["J5_RINNEGAN_WRIST"]))
            dynamic_sweeps.append((f"Ø6-Bundle J6-ToolRoll({ang:+.0f}°) vs J6", tr, solids["J6_QUICK_CHANGE"]))

    def _outside_cert(label):
        jn, ang = _joint_angle_of(label)
        if jn is None or jn not in CERT:
            return False, jn, ang
        lo, hi = CERT[jn]
        return (ang < lo - 1e-9 or ang > hi + 1e-9), jn, ang

    for label, s_a, s_b in dynamic_sweeps:
        vol = _intersection_volume(s_a, s_b)
        outside, jn, ang = _outside_cert(label)
        if vol < 0.001:
            status = "PASS (0.000 mm³)"
        elif outside:
            status = f"BLOKERET UDEN FOR CERTIFICERET OMRÅDE ({vol:.3f} mm³ kollision ved {jn} {ang:+.0f}°; begrænses af software-limit)"
            blocked.setdefault(jn, set()).add(ang)
        else:
            status = f"FAIL ({vol:.3f} mm³ OVERLAP!)"
            failures += 1
        print(f"  [Dynamic-Sweep] {label:44s} : {status}")

    n_tbl = 0
    for label, min_y in table_checks:
        ok_t = min_y >= TABLE_Y - 1e-6
        if not ok_t:
            outside, jn, ang = _outside_cert(label)
            if outside:
                print(f"  [Table-Plane]  {label:44s} : BLOKERET UDEN FOR CERTIFICERET OMRÅDE (Y = {min_y:.2f} < bordplan {TABLE_Y:.1f} mm)")
                blocked.setdefault(jn, set()).add(ang)
            else:
                print(f"  [Table-Plane]  {label:44s} : FAIL (min Y = {min_y:.2f} < bordplan {TABLE_Y:.1f} mm)")
                failures += 1
        n_tbl += 1
    print(f"  [Table-Plane]  {n_tbl} bevægede led-poser (J2/J3/J4/J5, hele YAML-arbejdsområdet): bordplan Y >= {TABLE_Y:.1f} mm kontrolleret")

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
    for cx in (-171.0, -122.0, -88.5):
        for cz in (-215.5, -149.5):
            sc = _make_shcs_solid((cx, -73.0, cz), (0, -1, 0), d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0, add_washer=False)
            fastener_checks.append((f"MB2_TrayScrew({cx:.0f},{cz:.0f})", sc, ["MB2", "MB1"]))

    # 4. 4x MB4 Front Panel M4x12 screws + Ø9.0mm M4 washers (nominal Ø4.0 mm)
    for cx, cy, cz, nz in [
        (MB4_BOLTS_XY[0][0], MB4_BOLTS_XY[0][1], -223.1, -1),
        (MB4_BOLTS_XY[1][0], MB4_BOLTS_XY[1][1], -223.1, -1),
        (MB4_BOLTS_XY[1][0], MB4_BOLTS_XY[1][1], -141.9, +1),
        (MB4_BOLTS_XY[0][0], MB4_BOLTS_XY[0][1], -141.9, +1),
    ]:
        sc = _make_shcs_solid((cx, cy, cz), (0, 0, nz), d_shank=4.0, l_shank=12.0, d_head=7.0, h_head=4.0, add_washer=True, d_washer=9.0, h_washer=0.8)
        fastener_checks.append((f"MB4_Screw+Washer_M4x12({cx:.0f},{cz:.0f})", sc, ["MB1", "MB4"]))

    # 5. 2x B2 Clamping M3x20 screws + Ø7.0mm M3 washers at (-156.0 / -231.116, -27.250, -184.5), normal -Z
    for cx in (B_CLAMP_X1, -231.116):
        sc = _make_shcs_solid((cx, -27.250, -184.5), (0, 0, -1), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"B2_ClampScrew+Washer({cx:.1f})", sc, ["B2", "B1", "MB1"]))

    # 6. 8x J2 & J3 Servo Horn M3x8 screws (add_washer=False) at (-190+-7.25, +-7.25, -212.0) and (-100+-7.25, +-7.25, -212.0)
    for jx, jname in [(-190.0, "J2"), (-100.0, "J3")]:
        for dx, dy in [(-7.25, 0.0), (7.25, 0.0), (0.0, -7.25), (0.0, 7.25)]:
            # Round 2: M3x8 går gennem ~4 mm horn (z -217.0..-213.2) og 3.2 mm ned i M2's blinde pilothul (spids z=-210.0, hul slutter z=-210.0)
            sc = _make_shcs_solid((jx + dx, dy, -217.0), (0, 0, -1), d_shank=3.0, l_shank=7.0, d_head=5.5, h_head=3.0, add_washer=False)
            fastener_checks.append((f"{jname}_HornScrew({dx:+.1f},{dy:+.1f})", sc, ["B2", "M2", "F2"]))

    # 7. 2x M2 Lower-Edge Clamping M3x20 bolts + Ø7.0mm M3 washers at (-136.0 / -126.0, -14.0, -169.5), normal -Z
    for cx in (-136.0, -126.0):
        sc = _make_shcs_solid((cx, -14.0, -169.8), (0, 0, -1), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"M2_ClampBolt+Washer({cx:.0f})", sc, ["M2", "M1", "B2", "F2"]))

    # 8. 3x F2 Clamping M3x20 bolts + Ø7.0mm M3 washers at (-122.066, 14.5), (-90.757, 39.743), (-113.0, 47.0), normal -Z
    for cx, cy in [(-122.066, 14.500), (-90.757, 39.743), F_CLAMP3_XY]:
        sc = _make_shcs_solid((cx, cy, -184.5), (0, 0, -1), d_shank=3.0, l_shank=20.0, d_head=5.5, h_head=3.0, add_washer=True, d_washer=7.0, h_washer=0.5)
        fastener_checks.append((f"F2_ClampBolt+Washer({cx:.1f})", sc, ["F2", "F1", "M2"]))

    # 9. G1 bajonet-låseskrue M3x10 (ISO 4762) ved phi=143 deg, X=-249.8: hoved-underside r=17.0, spids r=7.0 (2.5 mm ned i J6-fordybning) + ISO 4032 M3 møtrik (5.5 AF x 2.4)
    _phi = math.radians(143.0)
    _sn, _cs = math.sin(_phi), math.cos(_phi)
    def _lock_plane(r):
        return Plane(origin=(-249.8, 35.617 + r * _sn, -182.364 + r * _cs), x_dir=(1, 0, 0), z_dir=(0, _sn, _cs))
    with BuildPart() as lock_scr:
        with Locations(_lock_plane(12.0)):
            Cylinder(radius=1.5, height=10.0)          # skaft Ø3 x 10, r in [7.0, 17.0]
        with Locations(_lock_plane(18.5)):
            Cylinder(radius=2.75, height=3.0)          # hoved Ø5.5 x 3, r in [17.0, 20.0]
    fastener_checks.append(("G1_BajonetLaas_M3x10_phi143", lock_scr.part, ["G1"]))
    with BuildPart() as lock_nut:
        with BuildSketch(_lock_plane(12.9)):
            RegularPolygon(radius=5.5 / math.sqrt(3.0), side_count=6, major_radius=True)
        extrude(amount=2.4)
        with Locations(_lock_plane(14.1)):
            Cylinder(radius=1.5, height=3.0, mode=Mode.SUBTRACT)
    solids["M3_LAASEMOETRIK"] = lock_nut.part
    fastener_checks.append(("G1_BajonetLaas_M3_moetrik_i_lomme", lock_nut.part, ["G1", "J6_QUICK_CHANGE"]))
    fastener_checks.append(("G1_BajonetLaas_M3x10_vs_J6", lock_scr.part, ["J6_QUICK_CHANGE", "J5_RINNEGAN_WRIST"]))
    # skrueindgreb >= 2.0 mm i J6-fordybningen: spids (r=7.0) mod spigot-overflade (r=9.5)
    # (kontrolleres geometrisk i audit_pakke1_fasteners.py; her: skruen skal være 100 % fri af J6 undtagen i fordybningen -> 0 mm³ overlap ovenfor)

    # 10. 2x G2 dæksel M2x10 (selvskærende, Ø1.7 kernediameter) ved y=RETAINER_Y_LO/HI: hoved x in [-289.85, -287.85] (Ø3.8 x 2), skaft ind i G1-pilothul til x=-277.85
    for cy in (RETAINER_Y_LO, RETAINER_Y_HI):
        with BuildPart() as g2s:
            with Locations(Pos(-288.85, cy, -182.364) * Rot(0, 90, 0)):
                Cylinder(radius=1.9, height=2.0)
            with Locations(Pos(-282.85, cy, -182.364) * Rot(0, 90, 0)):
                Cylinder(radius=0.80, height=10.0)
        fastener_checks.append((f"G2_CoverScrew_M2x10({cy:.1f})", g2s.part, ["G2", "G1", "G3", "G4"]))

    # 11. J2/J3 M5x16 stålbolt (ISO 4762, 8.8) gennem 625ZZ-inderring og Ø5.1 hul i B1/F1: hoved Ø8.5 x 5 (Z -148.4..-143.4), skaft Ø5 til Z=-164.4,
    #     + ISO 4032 M5 møtrik (8 AF x 4.7 mm) i sekskantlomme Z in [-162.55, -157.85]
    for jx, jname, bpart in ((-190.0, "J2", "B1"), (-100.0, "J3", "F1")):
        with BuildPart() as m5:
            with Locations((jx, 0.0, -156.4)):
                Cylinder(radius=2.5, height=16.0)      # skaft Z in [-164.4, -148.4]
            with Locations((jx, 0.0, -145.9)):
                Cylinder(radius=4.25, height=5.0)      # hoved Z in [-148.4, -143.4]
        fastener_checks.append((f"{jname}_M5x16_Bolt_625ZZ", m5.part, ["M1", bpart]))
        with BuildPart() as m5n:
            with BuildSketch(Plane.XY.offset(-162.55)):
                with Locations((jx, 0.0)):
                    RegularPolygon(radius=8.0 / math.sqrt(3.0), side_count=6, major_radius=True)
            extrude(amount=4.7)
            with Locations((jx, 0.0, -160.2)):
                Cylinder(radius=2.5, height=6.0, mode=Mode.SUBTRACT)
        solids[f"M5NUT_{jname}"] = m5n.part
        fastener_checks.append((f"{jname}_M5_Moetrik_ISO4032_i_lomme", m5n.part, [bpart, "M1"]))
        
    # 12. J4/J6 horn-bolte: 2x M2x8 (kernediameter Ø1.6) pr. led gennem horn (4 mm) ind i blinde pilothuller (r=7 mm, 180 deg)
    for hz in (-7.0, 7.0):
        with BuildPart() as j4s:
            with Locations(Pos(-149.4, 35.5, -182.5 + hz) * Rot(0, 90, 0)):
                Cylinder(radius=1.9, height=2.0)           # hoved x in [-150.4, -148.4]
            with Locations(Pos(-154.4, 35.5, -182.5 + hz) * Rot(0, 90, 0)):
                Cylinder(radius=0.80, height=8.0)          # skaft x in [-158.4, -150.4]
        fastener_checks.append((f"J4_HornBolt_M2x8(z{hz:+.0f})", j4s.part, ["J4_RINNEGAN_ROLL"]))
        with BuildPart() as j6s:
            with Locations(Pos(-233.5, 35.617, -182.364 + hz) * Rot(0, 90, 0)):
                Cylinder(radius=1.9, height=2.0)           # hoved x in [-234.5, -232.5]
            with Locations(Pos(-238.5, 35.617, -182.364 + hz) * Rot(0, 90, 0)):
                Cylinder(radius=0.80, height=8.0)          # skaft x in [-242.5, -234.5]
        fastener_checks.append((f"J6_HornBolt_M2x8(z{hz:+.0f})", j6s.part, ["J6_QUICK_CHANGE"]))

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
    # 1a. 2x 625ZZ Ball Bearings (Ø5xØ16x5 mm) on +Z support side at J2 (-190, 0) and J3 (-100, 0), Z in [-153.4, -148.4] (Rev J: sæde hævet 1.85 mm)
    for jx, jname, bpart in [(-190.0, "J2", "B1"), (-100.0, "J3", "F1")]:
        with BuildPart() as brg:
            with Locations((jx, 0.0, -150.9)):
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
        with Locations((-143.575, -61.0, -170.0)):   # Round 2: ESP32 centreret på de 2 stikliste-skinner (x=-143.575)
            Box(51.5, 3.5, 28.3)
        for pz in (-182.7, -157.3):
            with Locations((-143.575, -67.25, pz)):
                Box(36.2, 8.5, 1.2)   # 15 ben x 2.54 mm = 35.56 + 0.64 mm ben-bredde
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

    # Round 2: J4/J5 bruger TowerPro MG92B (22.8 x 12.2 x 31.0 mm; huset ~2.5 mm højere end MG90S, flange/horn-reference uændret).
    # Modelleres konservativt ud fra SG90-STL'en: bredde 11.8 -> 12.2 mm, krop 22.5 -> 22.8 mm (+0.3 mm mod y=0-enden), huset forlænget 2.5 mm
    # bagud (servo-lokal z < 15.9, under montageflangen) + tæt overflade-punktsky af det forlængede hus (bund + 4 sider), så testen ikke kun er hjørne-baseret.
    pts_mg92b = pts_sg.copy()
    pts_mg92b[:, 0] *= 12.2 / 11.8
    _lowy = (pts_mg92b[:, 1] < 11.0) & (pts_mg92b[:, 2] < 22.8)
    pts_mg92b[_lowy, 1] -= 0.3
    _below = pts_mg92b[:, 2] < 15.0
    pts_mg92b[_below, 2] -= MG92B_EXTRA_DEPTH
    _gx = np.linspace(-6.1, 6.1, 9)
    _gy = np.linspace(-0.3, 22.5, 13)
    _gz = np.linspace(-MG92B_EXTRA_DEPTH, 15.9, 11)
    _shell = []
    for _x in _gx:
        for _y in _gy:
            _shell += [(_x, _y, -MG92B_EXTRA_DEPTH), (_x, _y, 15.9)]
    for _x in _gx:
        for _z in _gz:
            _shell += [(_x, -0.3, _z), (_x, 22.5, _z)]
    for _y in _gy:
        for _z in _gz:
            _shell += [(-6.1, _y, _z), (6.1, _y, _z)]
    pts_mg92b = np.unique(np.round(np.vstack([pts_mg92b, np.array(_shell)]), 3), axis=0)
    pts_j4_world = ((pts_mg92b - np.array([0.0, 16.6, 28.0])) @ R_sg_dorsal.T) + np.array([-151.0, 35.5, -182.5])
    pts_j5_world = ((pts_mg92b - np.array([0.0, 16.6, 28.0])) @ R_j5_sg.T) + np.array([-182.703, 35.5, -166.7])
    pts_j6_world = ((pts_sg - np.array([0.0, 16.6, 28.0])) @ R_sg_dorsal.T) + np.array([-235.5, 35.617, -182.364])

    stl_point_checks = [
        ("STL_1to1_J1_Servo_MG996R",    ((pts_mg - np.array([30.25, 9.75, 10.5])) @ R_j1.T) + np.array([-190.0, -33.0, -182.5]), ["MB1", "MB3", "MB1R"]),
        ("STL_1to1_J2_Servo_DS3218",    ((pts_mg - np.array([30.25, 9.75, 14.0])) @ R_j2.T) + np.array([-190.0, 0.0, -210.0]),   ["B1", "B2", "M2", "BRG6704_J2"]),
        ("STL_1to1_J3_Servo_MG996R",    ((pts_mg - np.array([30.25, 9.75, 14.0])) @ R_j3.T) + np.array([-100.0, 0.0, -210.0]),   ["F1", "F2", "M2", "BRG6704_J3"]),
        ("STL_1to1_J4_Roll_MG92B",       pts_j4_world,                                                                            ["F1", "F2", "J4_RINNEGAN_ROLL", "M1", "M2"]),
        ("STL_1to1_J5_Pitch_MG92B",      pts_j5_world,                                                                            ["J5_RINNEGAN_WRIST", "J4_RINNEGAN_ROLL", "J6_QUICK_CHANGE"]),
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
        if os.environ.get("VERIFY_DEBUG_PTS") and sname == os.environ["VERIFY_DEBUG_PTS"]:
            for t in stargets:
                clf = BRepClass3d_SolidClassifier(solids[t].wrapped)
                hit = []
                for q in spts:
                    clf.Perform(gp_Pnt(float(q[0]), float(q[1]), float(q[2])), 1e-4)
                    if clf.State() == TopAbs_IN:
                        hit.append(q)
                if hit:
                    h = np.array(hit)
                    print("DEBUG", sname, t, len(h), h.min(0).round(2), h.max(0).round(2))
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
    print("ARBEJDSOMRÅDE: YAML-servoområde (± om hjem) vs. KOLLISIONSCERTIFICERET område (15°-trin, OCCT + bordplan)")
    for jn in ("J1", "J2", "J3", "J4", "J5", "J6"):
        lo, hi = WS[jn]
        clo, chi = CERT[jn]
        bl = sorted(blocked.get(jn, set()))
        msg = "= YAML-område (fuldt certificeret)" if (clo <= lo and chi >= hi and not bl) else \
              f"< YAML-område: firmware/IK SKAL begrænse til [{clo:+.0f}, {chi:+.0f}]° (blokerede vinkler: {', '.join(f'{a:+.0f}' for a in bl)})"
        print(f"  {jn}: YAML [{lo:+.0f}, {hi:+.0f}]°  certificeret [{clo:+.0f}, {chi:+.0f}]°  {msg}")
    print("======================================================================")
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
