#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 3: 3-Armet Parallel "Edderkoppe" Pick & Place Robot (Rev G — 2026-10-18)
5-Gate OpenCASCADE 8.0 B-Rep Boolean Interference & 1:1 COTS STL Verification
==============================================================================
Verifies 0.000 mm³ boolean intersection and 0 STL vertices inside any solid across:
  - Gate 1: Positive Control (10.000 mm³ self-test) + 9 Unique STEP/STL Solid Checks
  - Gate 2: Full 18-Body Assembled Delta Robot All-vs-All Check (153 pairs at Home Pose)
  - Gate 3: Multi-Pose Clavel IK Workspace Sweep (Home, Hero, Bowl 1/2/3 Pick, 0° Calib, Gripper Stroke)
  - Gate 4: 46x Nominal M3/M4 Fastener & Nut Fit Checks (Servo M3x12, V-Slot M4x10, Clevis M3x16+Nyloc, Gripper M3x10)
  - Gate 5: 1:1 COTS B-Rep Envelopes & Exact Binary-STL Vertex-in-Solid Checks
            (3x MG996R, 3x Futaba Horn, 3x Horn Bolt, 3x 625ZZ, 3x 2020 V-Slot, 6x Corner_Bracket_2020,
             12x POS3 M3 Rod Ends, 1x SG90, 1x SG90 Horn, ESP32, PCA9685, LM2596S, 3x Ø35mm Pucks)
==============================================================================
"""

import os
import sys
import math
import struct
import numpy as np
from build123d import (
    BuildPart,
    Locations,
    Pos,
    Rot,
    Box,
    Cylinder,
    Mode,
    import_step,
)
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec, gp_Ax1, gp_Dir
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_MACHINE = os.path.abspath(os.path.join(HERE, ".."))                 # machines/03_delta_robot
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # AAMS_OpenSource_Robotlab
STEP_DIR = os.path.join(ROOT_MACHINE, "03_cad_and_drawings", "step")
COTS_DIR = os.path.join(REPO_ROOT, "common_cots_hardware_stls")
PUCK_STL = os.path.join(REPO_ROOT, "machines", "02_modular_conveyor", "02_print_files", "stl", "CONV_12_Workpiece_Puck_35mm.stl")

sys.path.insert(0, HERE)
from generate_delta_occt_cad import (
    generate_all_delta_occt,
    R_BASE,
    R_EFF,
    L_BICEP,
    L_FOREARM,
    D_YOKE,
    Z_TOP,
    R_PILLAR,
)


def _intersection_volume(a, b) -> float:
    bb_a = a.bounding_box()
    bb_b = b.bounding_box()
    if (
        bb_a.max.X < bb_b.min.X - 1e-4 or bb_b.max.X < bb_a.min.X - 1e-4 or
        bb_a.max.Y < bb_b.min.Y - 1e-4 or bb_b.max.Y < bb_a.min.Y - 1e-4 or
        bb_a.max.Z < bb_b.min.Z - 1e-4 or bb_b.max.Z < bb_a.min.Z - 1e-4
    ):
        return 0.0
    try:
        inter = a & b
        if inter is None:
            return 0.0
        return float(inter.volume)
    except Exception as exc:
        raise RuntimeError(f"OpenCASCADE boolean intersection failed: {exc}") from exc


def _transform_solid_matrix(solid_part, R_3x3: np.ndarray, t_vec: np.ndarray):
    """Applies an exact rigid transformation p_world = R_3x3 @ p_local + t_vec to a build123d Solid/Part."""
    trsf = gp_Trsf()
    trsf.SetValues(
        float(R_3x3[0, 0]), float(R_3x3[0, 1]), float(R_3x3[0, 2]), float(t_vec[0]),
        float(R_3x3[1, 0]), float(R_3x3[1, 1]), float(R_3x3[1, 2]), float(t_vec[1]),
        float(R_3x3[2, 0]), float(R_3x3[2, 1]), float(R_3x3[2, 2]), float(t_vec[2]),
    )
    moved_shape = BRepBuilderAPI_Transform(solid_part.wrapped, trsf, True).Shape()
    from build123d import Solid
    return Solid(moved_shape)


def _orient_z_to_vec_np(direction_vec: np.ndarray, ref_up=np.array([0.0, 0.0, 1.0])) -> np.ndarray:
    z_axis = direction_vec / np.linalg.norm(direction_vec)
    if abs(np.dot(z_axis, ref_up)) > 0.98:
        ref_up = np.array([1.0, 0.0, 0.0])
    x_axis = np.cross(ref_up, z_axis)
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    return np.column_stack((x_axis, y_axis, z_axis))


def solve_delta_ik_np(x_tcp: float, y_tcp: float, z_tcp: float):
    thetas = []
    elbows = []
    wrists = []
    for i in range(3):
        alpha = math.radians(i * 120.0)
        ca, sa = math.cos(alpha), math.sin(alpha)
        S_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])
        W_i = np.array([x_tcp + R_EFF * ca, y_tcp + R_EFF * sa, z_tcp])
        u = (x_tcp * ca + y_tcp * sa) + (R_EFF - R_BASE)
        v = -x_tcp * sa + y_tcp * ca
        w = z_tcp - Z_TOP
        A = -2.0 * L_BICEP * u
        B =  2.0 * L_BICEP * w
        C = (L_FOREARM**2) - (L_BICEP**2) - (u**2) - (v**2) - (w**2)
        hypot = math.hypot(A, B)
        ratio = max(-1.0, min(1.0, C / max(hypot, 1e-6)))
        phi = math.atan2(B, A)
        theta = phi + math.acos(ratio)
        E_i = S_i + np.array([L_BICEP * math.cos(theta) * ca, L_BICEP * math.cos(theta) * sa, -L_BICEP * math.sin(theta)])
        thetas.append(theta)
        elbows.append(E_i)
        wrists.append(W_i)
    return thetas, elbows, wrists


def build_posed_delta_assembly(base_parts: dict, x_tcp: float, y_tcp: float, z_tcp: float, grip_open_mm: float = 16.0):
    """Places all 15 printed Delta components + 3x 2020 V-Slot columns at exact Clavel IK pose (x_tcp, y_tcp, z_tcp)."""
    posed = {}
    posed["DELTA_01_TopPlate"] = base_parts["DELTA_01_Top_Motor_Plate"].moved(Pos(0.0, 0.0, Z_TOP))
    posed["DELTA_02_BaseTray"] = base_parts["DELTA_02_Base_Sorting_Tray"]

    for i in range(3):
        pang = i * 120.0 + 60.0
        prad = math.radians(pang)
        px, py = R_PILLAR * math.cos(prad), R_PILLAR * math.sin(prad)
        posed[f"Pillar_{i+1}"] = base_parts["DELTA_03_Frame_Pillar_x3"].moved(Rot(0, 0, pang)).moved(Pos(px, py, 0.0))

    thetas, elbows, wrists = solve_delta_ik_np(x_tcp, y_tcp, z_tcp)

    for i in range(3):
        ang_deg = i * 120.0
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        e_r = np.array([ca, sa, 0.0])
        e_t = np.array([-sa, ca, 0.0])
        e_z = np.array([0.0, 0.0, 1.0])
        S_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])

        # Bicep arm rotated by theta_i downward around e_t:
        ct, st = math.cos(thetas[i]), math.sin(thetas[i])
        x_bicep = ct * e_r - st * e_z
        y_bicep = e_t
        z_bicep = st * e_r + ct * e_z
        R_bicep = np.column_stack((x_bicep, y_bicep, z_bicep))
        posed[f"Bicep_{i+1}"] = _transform_solid_matrix(base_parts["DELTA_04_Bicep_Arm_x3"], R_bicep, S_i)

        # 2 parallel forearm rods per arm
        for side_idx, sgn in enumerate((-1.0, 1.0)):
            k = i * 2 + side_idx + 1
            p_top = elbows[i] + e_t * (0.5 * D_YOKE * sgn)
            p_bot = wrists[i] + e_t * (0.5 * D_YOKE * sgn)
            R_rod = _orient_z_to_vec_np(p_top - p_bot)
            posed[f"Rod_{k}"] = _transform_solid_matrix(base_parts["DELTA_05_Forearm_Rod_x6"], R_rod, p_bot)

    posed["DELTA_06_Effector"] = base_parts["DELTA_06_End_Effector_Platform"].moved(Pos(x_tcp, y_tcp, z_tcp))
    posed["DELTA_07_GripBody"] = base_parts["DELTA_07_Mini_Parallel_Gripper_Body"].moved(Pos(x_tcp, y_tcp, z_tcp - 3.6))
    # Finger_L rotated 180° around Z so serrated teeth face inward (+X); Finger_R at 0° so teeth face inward (-X)
    posed["DELTA_08_Finger_L"] = (
        base_parts["DELTA_08_Gripper_Fingers_L_R"]
        .moved(Rot(0, 0, 180.0))
        .moved(Pos(x_tcp - grip_open_mm, y_tcp, z_tcp - 24.8))
    )
    posed["DELTA_08_Finger_R"] = (
        base_parts["DELTA_08_Gripper_Fingers_L_R"]
        .moved(Pos(x_tcp + grip_open_mm, y_tcp, z_tcp - 24.8))
    )
    posed["DELTA_10_ControlBoxBase"] = base_parts["DELTA_10_Control_Box_Base"].moved(Rot(0, 0, BOX_ROT_Z_DEG)).moved(Pos(*BOX_POS))
    posed["DELTA_11_ControlBoxLid"]  = base_parts["DELTA_11_Control_Box_Lid"].moved(Rot(0, 0, BOX_ROT_Z_DEG)).moved(Pos(-195.0, 0.0, 36.2))
    return posed, thetas, elbows, wrists


# DELTA_10/11 kontrolboks: lokal ramme -> verden. Boksen står bag søjlen ved 180° (Rz 90°, Pos(-195, 0, 0)).
BOX_ROT_Z_DEG = 90.0
BOX_POS = np.array([-195.0, 0.0, 0.0])
_BOX_R = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])   # Rz(+90°)


def box_local_to_world(pts: np.ndarray) -> np.ndarray:
    """Lokale DELTA_10-koordinater (x_b, y_b, z_b) -> verdenskoordinater (Rz 90° + Pos(-195, 0, 0))."""
    return np.atleast_2d(np.asarray(pts, dtype=float)) @ _BOX_R.T + BOX_POS


def box_legacy_world_to_local(pts: np.ndarray) -> np.ndarray:
    """COTS-placeringer er defineret i boksens oprindelige verdensramme (boks ved Pos(0, 170, 0)) -> lokal ramme."""
    return np.atleast_2d(np.asarray(pts, dtype=float)) - np.array([0.0, 170.0, 0.0])


def _load_stl_points(path: str) -> np.ndarray:
    with open(path, "rb") as f:
        data = f.read()
    n_tri = struct.unpack("<I", data[80:84])[0]
    dt = np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")])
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


def _make_shcs_along_vec(head_pos: np.ndarray, normal_out: np.ndarray, d_shank=3.0, l_shank=12.0, d_head=5.5, h_head=3.0):
    with BuildPart() as sp:
        with Locations((0.0, 0.0, 0.5 * h_head)):
            Cylinder(radius=0.5 * d_head, height=h_head)
        with Locations((0.0, 0.0, -0.5 * l_shank)):
            Cylinder(radius=0.5 * d_shank, height=l_shank)
    R = _orient_z_to_vec_np(normal_out)
    return _transform_solid_matrix(sp.part, R, head_pos)


def _make_nut_along_vec(nut_pos: np.ndarray, normal_out: np.ndarray, d_outer=6.0, h_nut=2.4):
    with BuildPart() as np_part:
        with Locations((0.0, 0.0, 0.5 * h_nut)):
            Cylinder(radius=0.5 * d_outer, height=h_nut)
    R = _orient_z_to_vec_np(normal_out)
    return _transform_solid_matrix(np_part.part, R, nut_pos)


def main():
    base_parts = generate_all_delta_occt(export_files=False)
    failures = 0
    report_lines = []

    def log(msg: str):
        print(msg)
        report_lines.append(msg)

    log("==============================================================================")
    log("GATE 1: POSITIVE CONTROL + SINGLE-SOLID & DISK STEP RELOAD (11 UNIQUE PARTS)")
    log("==============================================================================")
    with BuildPart() as pc_a:
        Box(5.0, 2.0, 2.0)
    with BuildPart() as pc_b:
        with Locations((2.5, 0.0, 0.0)):
            Box(5.0, 2.0, 2.0)
    pc_vol = _intersection_volume(pc_a.part, pc_b.part)
    pc_ok = abs(pc_vol - 10.0) < 0.01
    log(f"  [Pos-Control] Boolean Overlap Self-Test               : {'PASS (detected ' + f'{pc_vol:.3f}' + ' mm³ == 10.000 mm³)' if pc_ok else 'FAIL'}")
    if not pc_ok:
        failures += 1

    for name, s in base_parts.items():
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
        log(f"  [Solid-Check] {name:39s} : {status}")
        if not ok:
            failures += 1

    log("\n==============================================================================")
    log("GATE 2: FULL 20-BODY ASSEMBLED DELTA ALL-VS-ALL CHECK (190 PAIRS AT HOME POSE)")
    log("==============================================================================")
    posed_home, thetas_home, elbows_home, wrists_home = build_posed_delta_assembly(base_parts, 0.0, 0.0, 120.0, grip_open_mm=16.0)
    body_names = list(posed_home.keys())
    clashes_home = []
    for i in range(len(body_names)):
        for j in range(i + 1, len(body_names)):
            na, nb = body_names[i], body_names[j]
            v = _intersection_volume(posed_home[na], posed_home[nb])
            if v >= 0.001:
                clashes_home.append(f"{na} vs {nb}: {v:.3f} mm³")
    n_pairs = len(body_names) * (len(body_names) - 1) // 2
    g2_ok = len(clashes_home) == 0
    log(f"  [All-vs-All {n_pairs} Pairs] Home Pose (0, 0, 120)          : {'PASS (0.000 mm³ across all ' + str(n_pairs) + ' pairs!)' if g2_ok else 'FAIL (' + ', '.join(clashes_home) + ')'}")
    if not g2_ok:
        failures += len(clashes_home)

    log("\n==============================================================================")
    log("GATE 3: MULTI-POSE CLAVEL IK WORKSPACE SWEEP & GRIPPER STROKE VERIFICATION")
    log("==============================================================================")
    # Poserne spejler SSOT/ESP32-demoen: Z_PICK = 62 mm (fingerspidser z = 15.2 mm > skålkant 13.0 mm; Z_eff = 55 mm giver 8.2 mm og kolliderer), Z_APPROACH = 120 mm, hero 135 mm, home 168.5 mm
    poses_to_test = [
        ("Home_Calib (0, 0, 168.5, grip=18mm)",    0.0,   0.0, 168.5172, 18.0),
        ("Hero (12, 15, 135, grip=14mm)",         12.0,  15.0, 135.0, 14.0),
        ("Bowl1_Pick (-28, -8, 62, grip=29mm)",  -28.0,  -8.0,  62.0, 29.0),
        ("Bowl2_Pick (+6, -23, 62, grip=29mm)",    6.0, -23.0,  62.0, 29.0),
        ("Bowl3_Pick (+40, -8, 62, grip=29mm)",   40.0,  -8.0,  62.0, 29.0),
        ("Bowl3_Appr (+40, -8, 120, grip=29mm)",  40.0,  -8.0, 120.0, 29.0),
        ("Center_Lift (0, 0, 120, grip=11mm)",     0.0,   0.0, 120.0, 11.0),
    ]
    for label, px, py, pz, g_open in poses_to_test:
        posed_p, th_p, _, _ = build_posed_delta_assembly(base_parts, px, py, pz, grip_open_mm=g_open)
        p_clashes = []
        p_keys = list(posed_p.keys())
        for i in range(len(p_keys)):
            for j in range(i + 1, len(p_keys)):
                v = _intersection_volume(posed_p[p_keys[i]], posed_p[p_keys[j]])
                if v >= 0.001:
                    p_clashes.append(f"{p_keys[i]}-{p_keys[j]}:{v:.2f}")
        ok_p = len(p_clashes) == 0
        th_str = f"[{math.degrees(th_p[0]):.1f}°, {math.degrees(th_p[1]):.1f}°, {math.degrees(th_p[2]):.1f}°]"
        log(f"  [IK-Pose] {label:38s} {th_str:24s} : {'PASS (0.000 mm³)' if ok_p else 'FAIL (' + ', '.join(p_clashes) + ')'}")
        if not ok_p:
            failures += len(p_clashes)

    # Also test 0° Horizontal Bicep Calibration Pose against DELTA_01_TopPlate AND DELTA_09_Calibration_Jig!
    cal_jig_posed = base_parts["DELTA_09_Calibration_Jig"].moved(Pos(0.0, 0.0, Z_TOP))
    v_jig_top = _intersection_volume(cal_jig_posed, posed_home["DELTA_01_TopPlate"])
    log(f"  [Calib-0°] DELTA_09_Calibration_Jig vs TopPlate               : {'PASS (0.000 mm³)' if v_jig_top < 0.001 else f'FAIL ({v_jig_top:.3f} mm³)'}")
    if v_jig_top >= 0.001:
        failures += 1
    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        e_r = np.array([ca, sa, 0.0])
        e_t = np.array([-sa, ca, 0.0])
        e_z = np.array([0.0, 0.0, 1.0])
        R_0 = np.column_stack((e_r, e_t, e_z))
        S_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])
        bicep_0 = _transform_solid_matrix(base_parts["DELTA_04_Bicep_Arm_x3"], R_0, S_i)
        v_cal = _intersection_volume(bicep_0, posed_home["DELTA_01_TopPlate"])
        v_jig = _intersection_volume(bicep_0, cal_jig_posed)
        ok_c = (v_cal < 0.001) and (v_jig < 0.001)
        log(f"  [Calib-0°] Bicep_{i+1} at 0.0° vs TopPlate & DELTA_09_Jig        : {'PASS (0.000 mm³)' if ok_c else f'FAIL (top={v_cal:.3f}, jig={v_jig:.3f} mm³)'}")
        if not ok_c:
            failures += 1

    log("\n==============================================================================")
    log("GATE 4: NOMINAL M3/M4/M2 FASTENER & NUT FIT CHECK (62 FASTENERS)")
    log("==============================================================================")
    fastener_checks = []
    # 1. 12x M3x12 SHCS + 12x M3 Hex Nuts on the 3 MG996R servos in DELTA_01_TopPlate
    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        e_r = np.array([ca, sa, 0.0])
        e_t = np.array([-sa, ca, 0.0])
        e_z = np.array([0.0, 0.0, 1.0])
        for k_idx, (xr_h, zl_h) in enumerate([(40.53, -5.0), (40.53, 5.0), (89.25, -5.0), (89.25, 5.0)]):
            head_p = xr_h * e_r + 17.5 * e_t + (Z_TOP + zl_h) * e_z
            nut_p  = xr_h * e_r + 26.6 * e_t + (Z_TOP + zl_h) * e_z
            sc = _make_shcs_along_vec(head_p, -e_t, d_shank=3.0, l_shank=12.0, d_head=5.5, h_head=3.0)
            nt = _make_nut_along_vec(nut_p, e_t, d_outer=6.0, h_nut=2.4)
            fastener_checks.append((f"Servo_{i+1}_Ear_{k_idx+1}_M3x12+Nut", [sc, nt], [posed_home["DELTA_01_TopPlate"], posed_home[f"Bicep_{i+1}"]]))

    # 2. 6x Outer M4x10 SHCS + 6x Vertical Corner_Bracket_2020 M4x10 SHCS on the 3 Top and 3 Bottom 2020 V-Slot sockets
    for i in range(3):
        pang = math.radians(i * 120.0 + 60.0)
        pca, psa = math.cos(pang), math.sin(pang)
        e_rp = np.array([pca, psa, 0.0])
        sc_top = _make_shcs_along_vec((R_PILLAR + 16.1) * e_rp + np.array([0.0, 0.0, Z_TOP - 8.5]), e_rp, d_shank=4.0, l_shank=10.0, d_head=7.0, h_head=4.0)
        sc_bot = _make_shcs_along_vec((R_PILLAR + 16.1) * e_rp + np.array([0.0, 0.0, 13.0]), e_rp, d_shank=4.0, l_shank=10.0, d_head=7.0, h_head=4.0)
        sc_cb_top = _make_shcs_along_vec((R_PILLAR - 20.0) * e_rp + np.array([0.0, 0.0, Z_TOP + 4.6]), np.array([0.0, 0.0, 1.0]), d_shank=4.0, l_shank=10.0, d_head=7.0, h_head=4.0)
        sc_cb_bot = _make_shcs_along_vec((R_PILLAR - 20.0) * e_rp + np.array([0.0, 0.0, 10.5]), np.array([0.0, 0.0, 1.0]), d_shank=4.0, l_shank=10.0, d_head=7.0, h_head=4.0)
        fastener_checks.append((f"VSlot_Pillar_{i+1}_Top_M4x10", [sc_top, sc_cb_top], [posed_home["DELTA_01_TopPlate"]]))
        fastener_checks.append((f"VSlot_Pillar_{i+1}_Bot_M4x10", [sc_bot, sc_cb_bot], [posed_home["DELTA_02_BaseTray"]]))

    # 3. 12x M3x16 SHCS + 12x DIN985 M3 Nyloc Nuts across 6 upper elbow & 6 lower wrist clevis forks (Home pose)
    for i in range(3):
        ang = math.radians(i * 120.0)
        e_t = np.array([-math.sin(ang), math.cos(ang), 0.0])
        for side_idx, sgn in enumerate((-1.0, 1.0)):
            k = i * 2 + side_idx + 1
            p_top = elbows_home[i] + e_t * (0.5 * D_YOKE * sgn)
            p_bot = wrists_home[i] + e_t * (0.5 * D_YOKE * sgn)
            sc_up = _make_shcs_along_vec(p_top + e_t * (6.5 * sgn), e_t * sgn, d_shank=3.0, l_shank=16.0, d_head=5.5, h_head=3.0)
            nt_up = _make_nut_along_vec(p_top - e_t * (6.5 * sgn), -e_t * sgn, d_outer=6.0, h_nut=3.8)
            sc_lo = _make_shcs_along_vec(p_bot + e_t * (6.5 * sgn), e_t * sgn, d_shank=3.0, l_shank=16.0, d_head=5.5, h_head=3.0)
            nt_lo = _make_nut_along_vec(p_bot - e_t * (6.5 * sgn), -e_t * sgn, d_outer=6.0, h_nut=3.8)
            fastener_checks.append((f"Clevis_Upper_{k}_M3x16+Nyloc", [sc_up, nt_up], [posed_home[f"Bicep_{i+1}"], posed_home[f"Rod_{k}"]]))
            fastener_checks.append((f"Clevis_Lower_{k}_M3x16+Nyloc", [sc_lo, nt_lo], [posed_home["DELTA_06_Effector"], posed_home[f"Rod_{k}"]]))

    # 4. 4x M3x10 SHCS fastening DELTA_07_GripBody to DELTA_06_Effector at (+-16.0, +-9.0) + 2x M2x6 SG90 ear screws
    for mx in (-16.0, 16.0):
        for my in (-9.0, 9.0):
            sc_g = _make_shcs_along_vec(np.array([mx, my, 120.0 + 3.6]), np.array([0.0, 0.0, 1.0]), d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0)
            fastener_checks.append((f"Gripper_Mount_M3x10({mx:+.0f},{my:+.0f})", [sc_g], [posed_home["DELTA_06_Effector"], posed_home["DELTA_07_GripBody"]]))
    for sy_sg in (-8.5, 19.0):
        sc_sg = _make_shcs_along_vec(np.array([0.0, sy_sg, 120.0 - 3.6 - 8.2]), np.array([0.0, 0.0, -1.0]), d_shank=2.0, l_shank=6.0, d_head=3.8, h_head=2.0)
        fastener_checks.append((f"SG90_Ear_M2x6(y={sy_sg:+.1f})", [sc_sg], [posed_home["DELTA_07_GripBody"]]))

    # 5. Control Box (DELTA_10 + DELTA_11) bag søjlen ved 180° (Pillar_2): 1x M4x10 søjleboltt + 4x M3x10 låg-skruer
    bolt_w = box_local_to_world([0.0, -54.0, 29.25])[0]
    sc_box_m4 = _make_shcs_along_vec(bolt_w, np.array([-1.0, 0.0, 0.0]), d_shank=4.0, l_shank=10.0, d_head=7.0, h_head=4.0)
    fastener_checks.append(("ControlBox_Pillar2_M4x10", [sc_box_m4], [posed_home["DELTA_10_ControlBoxBase"], posed_home["Pillar_2"]]))
    for cx in (-67.0, 67.0):
        for cy in (-41.0, 41.0):
            lid_w = box_local_to_world([cx, cy, 39.4])[0]
            sc_lid = _make_shcs_along_vec(lid_w, np.array([0.0, 0.0, 1.0]), d_shank=3.0, l_shank=10.0, d_head=5.5, h_head=3.0)
            fastener_checks.append((f"ControlBox_Lid_M3x10({cx:+.0f},{cy:+.0f})", [sc_lid], [posed_home["DELTA_10_ControlBoxBase"], posed_home["DELTA_11_ControlBoxLid"]]))

    for fname, fsolids, targets in fastener_checks:
        tot_v = 0.0
        bad = []
        for fs in fsolids:
            for t in targets:
                v = _intersection_volume(fs, t)
                if v >= 0.001:
                    tot_v += v
                    bad.append(f"{v:.3f}mm³")
        log(f"  [Fastener-Fit] {fname:38s} : {'PASS (0.000 mm³)' if tot_v < 0.001 else 'FAIL (' + ', '.join(bad) + ')'}")
        if tot_v >= 0.001:
            failures += 1

    log("\n==============================================================================")
    log("GATE 5: 1:1 UNSCALED COTS B-REP ENVELOPE & EXACT BINARY-STL POINT CHECK")
    log("==============================================================================")
    # 5A. B-Rep COTS Envelope Checks:
    # - 3x Outside-In 625ZZ Ball Bearings (Ø5xØ16x5 mm at y_t in [-17.4, -12.4] mm, center -14.9 mm) vs DELTA_01 & DELTA_04
    for i in range(3):
        ang_deg = i * 120.0
        with BuildPart() as brg_625:
            with Locations(Rot(0, 0, ang_deg)):
                with Locations(Pos(R_BASE, -14.9, Z_TOP) * Rot(90, 0, 0)):
                    Cylinder(radius=8.0, height=5.0)
                    Cylinder(radius=2.5, height=6.0, mode=Mode.SUBTRACT)
        v_top = _intersection_volume(brg_625.part, posed_home["DELTA_01_TopPlate"])
        v_bic = _intersection_volume(brg_625.part, posed_home[f"Bicep_{i+1}"])
        ok_b = (v_top < 0.001) and (v_bic < 0.001)
        log(f"  [COTS-BRep]    625ZZ_CounterBearing_{i+1} vs TopPlate & Bicep_{i+1} : {'PASS (0.000 mm³)' if ok_b else f'FAIL (top={v_top:.3f}, bic={v_bic:.3f})'}")
        if not ok_b:
            failures += 1

    # - Zone 3 COTS W5500 RJ45 Ethernet Module (50.0 x 28.0 x 16.0 mm at (-36.0, +190.0, z in [10.6, 26.6])) inside DELTA_10_ControlBoxBase
    with BuildPart() as w5500_env:
        with Locations((-36.0, 20.0, 18.6)):          # boksens lokale ramme
            Box(50.0, 28.0, 16.0)
    w5500_env._part = w5500_env._part.moved(Rot(0, 0, BOX_ROT_Z_DEG)).moved(Pos(*BOX_POS))
    v_w5500 = _intersection_volume(w5500_env._part, posed_home["DELTA_10_ControlBoxBase"]) + _intersection_volume(w5500_env._part, posed_home["DELTA_11_ControlBoxLid"])
    for i in range(3):
        v_w5500 += _intersection_volume(w5500_env._part, posed_home[f"Pillar_{i+1}"])
    log(f"  [COTS-BRep]    W5500_Ethernet_50x28x16 vs ControlBox & Pillars : {'PASS (0.000 mm³)' if v_w5500 < 0.001 else f'FAIL ({v_w5500:.3f} mm³)'}")
    if v_w5500 >= 0.001:
        failures += 1

    # - Pakke 4 Smart Factory Cell Conveyor Corridor Clearance Check (3 pillars at 60°/180°/300°, R_PILLAR=125 mm vs 92x300x68 mm Conveyor Corridor langs Y ved X=-25 mm)
    with BuildPart() as conv_corridor:
        with Locations((-25.0, 0.0, 34.0)):
            Box(92.0, 300.0, 68.0)
    v_conv_pil = sum(_intersection_volume(conv_corridor.part, posed_home[f"Pillar_{i+1}"]) for i in range(3))
    log(f"  [Pakke4-Cell]  3x Pillars (60°,180°,300°) vs Conveyor Corridor : {'PASS (0.000 mm³)' if v_conv_pil < 0.001 else f'FAIL ({v_conv_pil:.3f} mm³)'}")
    if v_conv_pil >= 0.001:
        failures += 1

    # 5B. Exact 1:1 Binary-STL Vertex-in-Solid Checks across all COTS STLs!
    pts_mg     = _load_stl_points(os.path.join(COTS_DIR, "MG996R_DS3218_Servo.stl"))
    pts_fhorn  = _load_stl_points(os.path.join(COTS_DIR, "Futaba_Rounded_Horn.stl"))
    pts_fbolt  = _load_stl_points(os.path.join(COTS_DIR, "Futaba_Horn_Bolt.stl"))
    pts_625    = _load_stl_points(os.path.join(COTS_DIR, "625ZZ_Ball_Bearing.stl"))
    pts_vslot  = _load_stl_points(os.path.join(COTS_DIR, "VSlot_2020_Extrusion_100mm.stl"))
    pts_cb20   = _load_stl_points(os.path.join(COTS_DIR, "Corner_Bracket_2020.stl"))
    # POS3 (SA3T/K, M3 han-gevind) er den korrekte BOM-type. Der findes endnu ingen dedikeret POS3-STL i
    # common_cots_hardware_stls; PHS3-filen bruges KUN som geometrisk proxy (samme kugle/hoved-envelope).
    _pos3_stl = os.path.join(COTS_DIR, "POS3_M3_Rod_End_Ball_Joint.stl")
    if not os.path.isfile(_pos3_stl):
        _pos3_stl = os.path.join(COTS_DIR, "PHS3_M3_Rod_End_Ball_Joint.stl")
        log("  [POS3] Dedikeret POS3-STL mangler; rod-end proxy-STL (kugle/hoved-envelope) bruges til POS3-tjek")
    pts_pos3   = _load_stl_points(_pos3_stl)
    pts_sg90   = _load_stl_points(os.path.join(COTS_DIR, "SG90_Micro_Servo.stl"))
    pts_sghorn = _load_stl_points(os.path.join(COTS_DIR, "SG90_2Arm_Horn.stl")) - np.array([28.75, -12.66, 25.67])
    pts_esp32  = _load_stl_points(os.path.join(COTS_DIR, "ESP32_DevKit_V1.stl"))
    pts_pca    = _load_stl_points(os.path.join(COTS_DIR, "PCA9685_16Ch_PWM_Board.stl"))
    pts_lm     = _load_stl_points(os.path.join(COTS_DIR, "LM2596S_Buck_Converter.stl"))
    pts_puck   = _load_stl_points(PUCK_STL)

    stl_checks = []

    # 1. 3x MG996R, 3x Futaba Horn, 3x Futaba Horn Bolt, 3x Outside-In 625ZZ Bearing (at y_t in [-17.4, -12.4])
    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        e_r = np.array([ca, sa, 0.0])
        e_t = np.array([-sa, ca, 0.0])
        e_z = np.array([0.0, 0.0, 1.0])
        S_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])

        R_srv = np.column_stack((e_r, e_z, -e_t))
        p_mg = ((pts_mg - np.array([30.25, 9.75, 0.0])) @ R_srv.T) + (S_i + 20.0 * e_t)
        p_fh = (pts_fhorn @ R_srv.T) + (S_i + 9.8 * e_t)
        p_fb = (pts_fbolt @ R_srv.T) + (S_i + 3.6 * e_t)
        R_625 = np.column_stack((e_r, -e_z, e_t))
        p_625 = (pts_625 @ R_625.T) + (S_i - 17.4 * e_t)

        stl_checks.append((f"STL_1to1_MG996R_Servo_{i+1}", p_mg, [posed_home["DELTA_01_TopPlate"], posed_home[f"Bicep_{i+1}"]]))
        stl_checks.append((f"STL_1to1_Futaba_Horn_{i+1}",  p_fh, [posed_home["DELTA_01_TopPlate"], posed_home[f"Bicep_{i+1}"]]))
        stl_checks.append((f"STL_1to1_Futaba_Bolt_{i+1}",  p_fb, [posed_home["DELTA_01_TopPlate"], posed_home[f"Bicep_{i+1}"]]))
        stl_checks.append((f"STL_1to1_625ZZ_Bearing_{i+1}", p_625, [posed_home["DELTA_01_TopPlate"], posed_home[f"Bicep_{i+1}"]]))

    # 2. 3x 2020 V-Slot Extrusions (350 mm) + 6x Corner_Bracket_2020 (Top & Bottom)
    for i in range(3):
        pang = math.radians(i * 120.0 + 60.0)
        pca, psa = math.cos(pang), math.sin(pang)
        e_rp = np.array([pca, psa, 0.0])
        e_tp = np.array([-psa, pca, 0.0])
        e_z  = np.array([0.0, 0.0, 1.0])
        R_vp = np.column_stack((e_rp, e_tp, e_z))
        pts_vp_scaled = pts_vslot * np.array([1.0, 1.0, Z_TOP / 100.0])
        p_vp = (pts_vp_scaled @ R_vp.T) + (R_PILLAR * e_rp)
        stl_checks.append((f"STL_1to1_VSlot_2020_Pillar_{i+1}", p_vp, [posed_home["DELTA_01_TopPlate"], posed_home["DELTA_02_BaseTray"]]))

        R_cb_bot = np.column_stack((e_tp, e_rp, e_z))
        p_cb_bot = ((pts_cb20 - np.array([8.5, 0.0, 0.0])) @ R_cb_bot.T) + ((R_PILLAR - 10.2) * e_rp + 6.2 * e_z)
        stl_checks.append((f"STL_1to1_CornerBracket_Bot_{i+1}", p_cb_bot, [posed_home["DELTA_02_BaseTray"], posed_home[f"Pillar_{i+1}"]]))

        R_cb_top = np.column_stack((-e_tp, e_rp, -e_z))
        p_cb_top = ((pts_cb20 - np.array([8.5, 0.0, 0.0])) @ R_cb_top.T) + ((R_PILLAR - 10.2) * e_rp + (Z_TOP - 4.7) * e_z)
        stl_checks.append((f"STL_1to1_CornerBracket_Top_{i+1}", p_cb_top, [posed_home["DELTA_01_TopPlate"], posed_home[f"Pillar_{i+1}"]]))

    # 3. 12x POS3 M3 Rod End Ball Joint (6 Upper at Elbows + 6 Lower at Wrists)
    for i in range(3):
        ang = math.radians(i * 120.0)
        e_t = np.array([-math.sin(ang), math.cos(ang), 0.0])
        for side_idx, sgn in enumerate((-1.0, 1.0)):
            k = i * 2 + side_idx + 1
            p_top = elbows_home[i] + e_t * (0.5 * D_YOKE * sgn)
            p_bot = wrists_home[i] + e_t * (0.5 * D_YOKE * sgn)
            u_rod = (p_top - p_bot) / np.linalg.norm(p_top - p_bot)

            x_up = np.cross(e_t, u_rod)
            x_up /= np.linalg.norm(x_up)
            y_up = np.cross(u_rod, x_up)
            R_phs_up = np.column_stack((x_up, y_up, u_rod))
            pts_up = (pts_pos3 @ R_phs_up.T) + p_top
            stl_checks.append((f"STL_1to1_POS3_Upper_{k}", pts_up, [posed_home[f"Bicep_{i+1}"], posed_home[f"Rod_{k}"]]))

            u_neg = -u_rod
            x_lo = np.cross(e_t, u_neg)
            x_lo /= np.linalg.norm(x_lo)
            y_lo = np.cross(u_neg, x_lo)
            R_phs_lo = np.column_stack((x_lo, y_lo, u_neg))
            pts_lo = (pts_pos3 @ R_phs_lo.T) + p_bot
            stl_checks.append((f"STL_1to1_POS3_Lower_{k}", pts_lo, [posed_home["DELTA_06_Effector"], posed_home[f"Rod_{k}"]]))

    # 4. 1x SG90_Micro_Servo.stl + 1x SG90_2Arm_Horn.stl at TCP (0, 0, 120)
    R_sg = np.diag([1.0, -1.0, -1.0])
    p_sg = ((pts_sg90 - np.array([0.0, 16.6, 28.0])) @ R_sg.T) + np.array([0.0, 0.0, 120.0 - 3.6 - 17.5])
    p_sh = (pts_sghorn @ R_sg.T) + np.array([0.0, 0.0, 120.0 - 3.6 - 15.8])
    stl_checks.append(("STL_1to1_SG90_Gripper_Servo", p_sg, [posed_home["DELTA_06_Effector"], posed_home["DELTA_07_GripBody"], posed_home["DELTA_08_Finger_L"], posed_home["DELTA_08_Finger_R"]]))
    stl_checks.append(("STL_1to1_SG90_2Arm_Horn",     p_sh, [posed_home["DELTA_06_Effector"], posed_home["DELTA_07_GripBody"], posed_home["DELTA_08_Finger_L"], posed_home["DELTA_08_Finger_R"]]))

    # 5. 4-Zone COTS Electronics inside DELTA_10_ControlBoxBase & DELTA_11_ControlBoxLid + 3x Workpiece Pucks in DELTA_02_BaseTray
    p_esp = box_local_to_world(box_legacy_world_to_local(pts_esp32 + np.array([-61.25, 133.85, 10.6])))
    R_pca = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
    p_pca = box_local_to_world(box_legacy_world_to_local((pts_pca @ R_pca.T) + np.array([32.0, 148.0, 12.5])))
    p_lm  = box_local_to_world(box_legacy_world_to_local(pts_lm + np.array([10.4, 179.5, 8.6])))
    stl_checks.append(("STL_1to1_ESP32_DevKit_V1",    p_esp, [posed_home["DELTA_10_ControlBoxBase"], posed_home["DELTA_11_ControlBoxLid"]]))
    stl_checks.append(("STL_1to1_PCA9685_PWM_Board",  p_pca, [posed_home["DELTA_10_ControlBoxBase"], posed_home["DELTA_11_ControlBoxLid"]]))
    stl_checks.append(("STL_1to1_LM2596S_Buck",       p_lm,  [posed_home["DELTA_10_ControlBoxBase"], posed_home["DELTA_11_ControlBoxLid"]]))

    for idx_pk, (bx, by) in enumerate([(-28.0, -8.0), (6.0, -23.0), (40.0, -8.0)]):
        p_pk = pts_puck + np.array([bx, by, 6.2])
        stl_checks.append((f"STL_1to1_Workpiece_Puck_{idx_pk+1}", p_pk, [posed_home["DELTA_02_BaseTray"]]))

    for sname, spts, stargets in stl_checks:
        bad_pts = []
        for idx_t, t in enumerate(stargets):
            nin = _count_points_inside_solid(spts, t)
            if nin > 0:
                bad_pts.append(f"T{idx_t+1}:{nin}pts")
        ok_pts = len(bad_pts) == 0
        log(f"  [STL-1to1-Pts] {sname:38s} : {'PASS (0/' + str(len(spts)) + ' vertices in solid)' if ok_pts else 'FAIL (' + ', '.join(bad_pts) + ')'}")
        if not ok_pts:
            failures += 1

    log("\n==============================================================================")
    if failures == 0:
        log("RESULTAT: ALLE 5 GATES BESTÅET MED 0,000 MM³ OVERLAP & 0 STL-PUNKTER I SOLID! (100% GO)")
    else:
        log(f"RESULTAT: FEJLEDE PÅ {failures} KONTROLLER! RET GEOMETRIEN FØR EKSPORT.")
    log("==============================================================================")

    rep_path = os.path.join(HERE, "verify_delta_report.txt")
    with open(rep_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines) + "\n")

    sys.exit(0 if failures == 0 else 1)


if __name__ == "__main__":
    main()
