#!/usr/bin/env python3
"""
AAMS Open-Source Robotlab — Eksakt 3D STL Mesh-Kinematik & FCL Kollisionsmotor
Indlæser de RIGTIGE 3D-printede CAD STL-filer for:
  - Pakke 2: Modulært Kæde-Transportbånd (44x CONV_06 kædeled + tandhjul + ramme + portal + sliske)
  - Pakke 3: Clavel Delta Robot (DELTA_01..08: 3 overarme, 6 stænger, effektor, griber, søjler, top/bund)

Bruger trimesh + python-fcl (BVH konkav trekant-mod-trekant kollision), så huller,
U-udskæringer, kædebaner og parallelle arme testes med ægte 3D-geometri (ingen convex-hull fejl!).
"""

from __future__ import annotations
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import trimesh

# --- Find machines/ rodmappe (virker både i Docker /machines og lokalt) ---
MACHINES_DIR = Path("/machines") if Path("/machines").exists() else Path(__file__).resolve().parent.parent / "machines"
DOF6_STL_DIR = MACHINES_DIR / "01_6dof_robot" / "02_print_files" / "stl"
CONV_STL_DIR = MACHINES_DIR / "02_modular_conveyor" / "02_print_files" / "stl"
DELTA_STL_DIR = MACHINES_DIR / "03_delta_robot" / "02_print_files" / "stl"

# --- Eksakte Conveyor Rev K1 CAD konstanter (mm) ---
PITCH_MM = 15.0
Z_TEETH = 12
CENTER_DIST = 240.0
N_LINKS = 44
DECK_Z = 82.0
GANTRY_X = 120.0
RAIL_Y = 29.0

# --- Eksakte Delta Rev I CAD konstanter (mm — 350 mm V-Slot, R_PILLAR=125 mm @ 60°/180°/300°) ---
R_BASE = 75.0
R_EFF = 32.0
L_BICEP = 90.0
L_FOREARM = 180.0
D_YOKE = 36.0
Z_TOP = 350.0
R_PILLAR = 125.0
PILLAR_OFFSET_DEG = 60.0


def _rot_x(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def _rot_y(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def _rot_z(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def _trans(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def _orient_z_to_vec(vec: np.ndarray) -> np.ndarray:
    z_axis = vec / np.linalg.norm(vec)
    ref_up = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(z_axis, ref_up))) > 0.98:
        ref_up = np.array([1.0, 0.0, 0.0])
    x_axis = np.cross(ref_up, z_axis)
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = x_axis, y_axis, z_axis
    return m


def solve_closed_chain_pins(
    n_links: int = N_LINKS,
    c_nom: float = CENTER_DIST,
    dc_mm: float = 0.0,
    phase_deg: float = 0.0,
) -> List[Tuple[float, float]]:
    """Eksakt 44-led lukket polygonal kædeløbs-solver fra verify_conveyor_interferences.py."""
    m_span = (n_links - Z_TEETH) // 2
    r_poly = PITCH_MM / (2.0 * math.sin(math.pi / Z_TEETH))
    c_act = c_nom + dc_mm
    p_top = PITCH_MM if dc_mm <= 0.0 else (PITCH_MM + dc_mm / m_span)
    target_top_len = m_span * p_top

    ph_rad = math.radians(phase_deg)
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

    pins: List[Tuple[float, float]] = []
    for k in range(7):
        ang = math.radians(-90.0 - phase_deg - 30.0 * k)
        pins.append((r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    ang_idl_top = ang_drv_top - d_rad
    p_top_end = (c_act + r_poly * math.cos(ang_idl_top), DECK_Z + r_poly * math.sin(ang_idl_top))
    for j in range(1, m_span):
        t = j / m_span
        pins.append((p6[0] + t * (p_top_end[0] - p6[0]), p6[1] + t * (p_top_end[1] - p6[1])))

    for k in range(7):
        ang = ang_idl_top - math.radians(30.0 * k)
        pins.append((c_act + r_poly * math.cos(ang), DECK_Z + r_poly * math.sin(ang)))

    p_bot_start = pins[-1]
    p_bot_end = pins[0]
    vx = p_bot_end[0] - p_bot_start[0]
    vz = p_bot_end[1] - p_bot_start[1]
    chord_len = math.hypot(vx, vz)
    p_ret = max(PITCH_MM, chord_len / m_span)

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
        mid_x = 0.5 * (p_bot_start[0] + p_bot_end[0])
        mid_z = 0.5 * (p_bot_start[1] + p_bot_end[1])
        h_c = r_arc * math.cos(m_span * alpha)
        cx_arc = mid_x + h_c * nx_up
        cz_arc = mid_z + h_c * nz_up
        th0 = math.atan2(p_bot_start[1] - cz_arc, p_bot_start[0] - cx_arc)
        th_end = math.atan2(p_bot_end[1] - cz_arc, p_bot_end[0] - cx_arc)
        dth = (th_end - th0 + math.pi) % (2.0 * math.pi) - math.pi
        step_th = dth / m_span
        for j in range(1, m_span):
            th = th0 + j * step_th
            pins.append((cx_arc + r_arc * math.cos(th), cz_arc + r_arc * math.sin(th)))
    return pins


def solve_delta_ik_pose(x_tcp: float, y_tcp: float, z_tcp: float) -> Tuple[List[float], List[np.ndarray], List[np.ndarray]]:
    thetas, elbows, wrists = [], [], []
    for i in range(3):
        alpha = math.radians(i * 120.0)
        ca, sa = math.cos(alpha), math.sin(alpha)
        S_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])
        W_i = np.array([x_tcp + R_EFF * ca, y_tcp + R_EFF * sa, z_tcp])
        u = (x_tcp * ca + y_tcp * sa) + (R_EFF - R_BASE)
        v = -x_tcp * sa + y_tcp * ca
        w = z_tcp - Z_TOP
        A = -2.0 * L_BICEP * u
        B = 2.0 * L_BICEP * w
        C = (L_FOREARM**2) - (L_BICEP**2) - (u**2) - (v**2) - (w**2)
        hypot = math.hypot(A, B)
        if hypot < 1e-6 or abs(C) > hypot:
            raise ValueError(f"Delta punkt ({x_tcp:.1f}, {y_tcp:.1f}, {z_tcp:.1f}) uden for rækkevidde")
        theta = math.atan2(B, A) + math.acos(max(-1.0, min(1.0, C / hypot)))
        E_i = S_i + np.array([L_BICEP * math.cos(theta) * ca, L_BICEP * math.cos(theta) * sa, -L_BICEP * math.sin(theta)])
        thetas.append(theta)
        elbows.append(E_i)
        wrists.append(W_i)
    return thetas, elbows, wrists


class ExactSTLCollisionEngine:
    """Holder de rigtige CAD STL-meshes i hukommelsen og udfører eksakt FCL trekant-kollision."""

    def __init__(self) -> None:
        self.dof6_meshes: Dict[str, trimesh.Trimesh] = {}
        self.conv_meshes: Dict[str, trimesh.Trimesh] = {}
        self.delta_meshes: Dict[str, trimesh.Trimesh] = {}
        self._conv_static_cm: trimesh.collision.CollisionManager | None = None
        self._conv_chain_cm: trimesh.collision.CollisionManager | None = None
        self._conv_last_dc: float | None = None
        self._delta_static_cm: trimesh.collision.CollisionManager | None = None
        self._delta_mov_cm: trimesh.collision.CollisionManager | None = None
        self._cell_conv_cm: trimesh.collision.CollisionManager | None = None
        self._cell_delta_cm: trimesh.collision.CollisionManager | None = None
        self._cell_dof6_cm: trimesh.collision.CollisionManager | None = None
        self._load_stls()

    def _load_stls(self) -> None:
        conv_files = {
            "CONV_01_Frame_Side_L": "CONV_01_Frame_Side_L.stl",
            "CONV_02_Frame_Side_R": "CONV_02_Frame_Side_R.stl",
            "CONV_03_Motor_Mount": "CONV_03_Motor_Mount.stl",
            "CONV_04_Drive_Sprocket_12T": "CONV_04_Drive_Sprocket_12T.stl",
            "CONV_05_Idler_Sprocket_12T": "CONV_05_Idler_Sprocket_12T.stl",
            "CONV_06_Chain_Link": "CONV_06_Chain_Link.stl",
            "CONV_07_Sensor_Gantry": "CONV_07_Sensor_Gantry.stl",
            "CONV_08_Encoder_Wheel_20Slot": "CONV_08_Encoder_Wheel_20Slot.stl",
            "CONV_09_Electronics_Box_ESP32": "CONV_09_Electronics_Box_ESP32.stl",
            "CONV_10_Sorting_Chute_End": "CONV_10_Sorting_Chute_End.stl",
            "CONV_11_Support_Leg_x2": "CONV_11_Support_Leg_x2.stl",
            "CONV_12_Workpiece_Puck_35mm": "CONV_12_Workpiece_Puck_35mm.stl",
            "CONV_13_Electronics_Box_Lid": "CONV_13_Electronics_Box_Lid.stl",
            "CONV_14_Tensioner_Slider_x2": "CONV_14_Tensioner_Slider_x2.stl",
        }
        for key, fname in conv_files.items():
            p = CONV_STL_DIR / fname
            if p.exists():
                self.conv_meshes[key] = trimesh.load_mesh(str(p), force="mesh")

        delta_files = {
            "DELTA_01_Top_Motor_Plate": "DELTA_01_Top_Motor_Plate.stl",
            "DELTA_02_Base_Sorting_Tray": "DELTA_02_Base_Sorting_Tray.stl",
            "DELTA_03_Frame_Pillar_x3": "DELTA_03_Frame_Pillar_x3.stl",
            "DELTA_04_Bicep_Arm_x3": "DELTA_04_Bicep_Arm_x3.stl",
            "DELTA_05_Forearm_Rod_x6": "DELTA_05_Forearm_Rod_x6.stl",
            "DELTA_06_End_Effector_Platform": "DELTA_06_End_Effector_Platform.stl",
            "DELTA_07_Mini_Parallel_Gripper_Body": "DELTA_07_Mini_Parallel_Gripper_Body.stl",
            "DELTA_08_Gripper_Fingers_L_R": "DELTA_08_Gripper_Fingers_L_R.stl",
        }
        for key, fname in delta_files.items():
            p = DELTA_STL_DIR / fname
            if p.exists():
                self.delta_meshes[key] = trimesh.load_mesh(str(p), force="mesh")

        dof6_names = [
            "MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2",
            "B1", "B2", "M1", "M2", "F1", "F2",
            "J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE",
            "G1", "G2", "G3", "G4",
        ]
        for key in dof6_names:
            p = DOF6_STL_DIR / f"{key}.stl"
            if p.exists():
                self.dof6_meshes[key] = trimesh.load_mesh(str(p), force="mesh")

    def conveyor_scene(self, phase_deg: float = 0.0, dc_mm: float = 0.0, check_collisions: bool = True) -> Dict[str, Any]:
        """Returnerer alle STL-transforms (mm) for Conveyor inkl. 44 kædeled + eksakt FCL kollisionstjek."""
        c_act = CENTER_DIST + dc_mm
        static_parts: List[Tuple[str, str, np.ndarray, str]] = [
            ("Rail_L", "CONV_01_Frame_Side_L", _trans(0.0, -RAIL_Y, DECK_Z), "#334155"),
            ("Rail_R", "CONV_02_Frame_Side_R", _trans(0.0, RAIL_Y, DECK_Z), "#334155"),
            ("Slider_L", "CONV_14_Tensioner_Slider_x2", _trans(c_act, -RAIL_Y, DECK_Z) @ _rot_x(180.0), "#f59e0b"),
            ("Slider_R", "CONV_14_Tensioner_Slider_x2", _trans(c_act, RAIL_Y, DECK_Z), "#f59e0b"),
            ("Motor_Mt", "CONV_03_Motor_Mount", _trans(0.0, -53.0, DECK_Z), "#1e293b"),
            ("Gantry", "CONV_07_Sensor_Gantry", _trans(GANTRY_X, 0.0, DECK_Z + 7.5), "#ea580c"),
            ("EBox", "CONV_09_Electronics_Box_ESP32", _trans(GANTRY_X, 0.0, 0.0), "#1d4ed8"),
            ("EBox_Lid", "CONV_13_Electronics_Box_Lid", _trans(GANTRY_X, 0.0, 32.75), "#3b82f6"),
            ("Chute", "CONV_10_Sorting_Chute_End", _trans(CENTER_DIST + 36.5, 0.0, DECK_Z + 12.0), "#0f766e"),
            ("Leg_Front", "CONV_11_Support_Leg_x2", _trans(35.0, 0.0, 0.0), "#475569"),
            ("Leg_Rear", "CONV_11_Support_Leg_x2", _trans(CENTER_DIST - 35.0, 0.0, 0.0), "#475569"),
        ]
        rot_parts: List[Tuple[str, str, np.ndarray, str]] = [
            ("Sprocket_D", "CONV_04_Drive_Sprocket_12T", _trans(0.0, 0.0, DECK_Z) @ _rot_y(phase_deg), "#f97316"),
            ("Sprocket_I", "CONV_05_Idler_Sprocket_12T", _trans(c_act, 0.0, DECK_Z) @ _rot_y(phase_deg), "#f97316"),
            ("Encoder_W", "CONV_08_Encoder_Wheel_20Slot", _trans(c_act, 52.5, DECK_Z) @ _rot_y(phase_deg), "#10b981"),
        ]

        # 44 kædeled langs den eksakte lukkede kædebane (brug øverste tand i [-15°, +15°)!)
        top_tooth_phase = ((phase_deg + 15.0) % 30.0) - 15.0
        pins = solve_closed_chain_pins(N_LINKS, CENTER_DIST, dc_mm, top_tooth_phase)
        chain_parts: List[Tuple[str, str, np.ndarray, str]] = []
        n = len(pins)
        for i in range(n):
            x0, z0 = pins[i]
            x1, z1 = pins[(i + 1) % n]
            dx, dz = x1 - x0, z1 - z0
            seg_len = math.hypot(dx, dz)
            ux, uz = dx / seg_len, dz / seg_len
            nx, nz = -uz, ux
            shift_fwd = 0.5 * (seg_len - PITCH_MM)
            mx = 0.5 * (x0 + x1) + shift_fwd * ux + 1.2 * nx
            mz = 0.5 * (z0 + z1) + shift_fwd * uz + 1.2 * nz
            rot_y_deg = -math.degrees(math.atan2(uz, ux))
            T = _trans(mx, 0.0, mz) @ _rot_y(rot_y_deg)
            chain_parts.append((f"Chain_{i:02d}", "CONV_06_Chain_Link", T, "#0f172a"))

        collisions: List[Dict[str, Any]] = []
        colliding_names = set()
        if check_collisions and self.conv_meshes:
            # Genbrug FCL BVH-træer via set_transform() -> ~5 ms i stedet for ~1200 ms!
            if self._conv_static_cm is None:
                cm_s = trimesh.collision.CollisionManager()
                for name, key, T, _ in static_parts:
                    if key in self.conv_meshes:
                        cm_s.add_object(name, self.conv_meshes[key], transform=T)
                self._conv_static_cm = cm_s
                self._conv_last_dc = dc_mm
            elif self._conv_last_dc != dc_mm:
                for name, key, T, _ in static_parts:
                    if name in ("Slider_L", "Slider_R") and key in self.conv_meshes:
                        self._conv_static_cm.set_transform(name, T)
                self._conv_last_dc = dc_mm

            if self._conv_chain_cm is None:
                cm_c = trimesh.collision.CollisionManager()
                for name, key, T, _ in chain_parts:
                    if key in self.conv_meshes:
                        cm_c.add_object(name, self.conv_meshes[key], transform=T)
                self._conv_chain_cm = cm_c
            else:
                for name, key, T, _ in chain_parts:
                    if key in self.conv_meshes:
                        self._conv_chain_cm.set_transform(name, T)

            is_col, pairs = self._conv_chain_cm.in_collision_other(self._conv_static_cm, return_names=True)
            if is_col:
                for a, b in sorted(pairs):
                    colliding_names.add(a)
                    colliding_names.add(b)
                    collisions.append({"type": "KÆDE-RAMME KOLLISION", "part1": a, "part2": b})

        instances = []
        for name, key, T, color in static_parts + rot_parts + chain_parts:
            instances.append({
                "name": name,
                "stl": f"/api/stl/conveyor/{key}.stl",
                "matrix": [round(float(v), 5) for v in T.T.flatten()],  # Three.js column-major!
                "color": color,
                "colliding": name in colliding_names,
            })

        return {
            "machine": "conveyor",
            "phase_deg": round(phase_deg, 2),
            "dc_mm": round(dc_mm, 2),
            "n_links": len(chain_parts),
            "collisions": collisions,
            "instances": instances,
        }

    def delta_scene(
        self, x_mm: float = 0.0, y_mm: float = 0.0, z_eff_mm: float = 228.7,
        grip_open_mm: float = 16.0, check_collisions: bool = True
    ) -> Dict[str, Any]:
        """Returnerer alle 15 rigtige Delta STL-dele i eksakt Clavel IK-pose + FCL kollisionstjek."""
        thetas, elbows, wrists = solve_delta_ik_pose(x_mm, y_mm, z_eff_mm)
        thetas_deg = [math.degrees(t) for t in thetas]
        out_of_limits = any(t < -5.0 or t > 82.0 for t in thetas_deg) or math.hypot(x_mm, y_mm) > 75.0

        static_parts: List[Tuple[str, str, np.ndarray, str]] = [
            ("DELTA_01_TopPlate", "DELTA_01_Top_Motor_Plate", _trans(0.0, 0.0, Z_TOP), "#1d4ed8"),
            ("DELTA_02_BaseTray", "DELTA_02_Base_Sorting_Tray", np.eye(4), "#334155"),
        ]
        for i in range(3):
            pang = i * 120.0 + PILLAR_OFFSET_DEG
            prad = math.radians(pang)
            px, py = R_PILLAR * math.cos(prad), R_PILLAR * math.sin(prad)
            static_parts.append((f"Pillar_{i+1}", "DELTA_03_Frame_Pillar_x3", _trans(px, py, 0.0) @ _rot_z(pang), "#64748b"))

        moving_parts: List[Tuple[str, str, np.ndarray, str]] = []
        for i in range(3):
            ang = math.radians(i * 120.0)
            ca, sa = math.cos(ang), math.sin(ang)
            e_r = np.array([ca, sa, 0.0])
            e_t = np.array([-sa, ca, 0.0])
            e_z = np.array([0.0, 0.0, 1.0])
            S_i = np.array([R_BASE * ca, R_BASE * sa, Z_TOP])

            ct, st = math.cos(thetas[i]), math.sin(thetas[i])
            T_bicep = np.eye(4)
            T_bicep[:3, 0] = ct * e_r - st * e_z
            T_bicep[:3, 1] = e_t
            T_bicep[:3, 2] = st * e_r + ct * e_z
            T_bicep[:3, 3] = S_i
            moving_parts.append((f"Bicep_{i+1}", "DELTA_04_Bicep_Arm_x3", T_bicep, "#f97316"))

            for side_idx, sgn in enumerate((-1.0, 1.0)):
                k = i * 2 + side_idx + 1
                p_top = elbows[i] + e_t * (0.5 * D_YOKE * sgn)
                p_bot = wrists[i] + e_t * (0.5 * D_YOKE * sgn)
                T_rod = _orient_z_to_vec(p_top - p_bot)
                T_rod[:3, 3] = p_bot
                moving_parts.append((f"Rod_{k}", "DELTA_05_Forearm_Rod_x6", T_rod, "#94a3b8"))

        moving_parts.append(("DELTA_06_Effector", "DELTA_06_End_Effector_Platform", _trans(x_mm, y_mm, z_eff_mm), "#0d9488"))
        moving_parts.append(("DELTA_07_GripBody", "DELTA_07_Mini_Parallel_Gripper_Body", _trans(x_mm, y_mm, z_eff_mm - 3.6), "#1e293b"))
        moving_parts.append((
            "DELTA_08_Finger_L", "DELTA_08_Gripper_Fingers_L_R",
            _trans(x_mm - grip_open_mm, y_mm, z_eff_mm - 24.8) @ _rot_z(180.0), "#10b981"
        ))
        moving_parts.append((
            "DELTA_08_Finger_R", "DELTA_08_Gripper_Fingers_L_R",
            _trans(x_mm + grip_open_mm, y_mm, z_eff_mm - 24.8), "#10b981"
        ))

        collisions: List[Dict[str, Any]] = []
        colliding_names = set()
        if check_collisions and self.delta_meshes:
            if self._delta_static_cm is None:
                cm_static = trimesh.collision.CollisionManager()
                for name, key, T, _ in static_parts:
                    if key in self.delta_meshes:
                        cm_static.add_object(name, self.delta_meshes[key], transform=T)
                self._delta_static_cm = cm_static
            cm_static = self._delta_static_cm

            if self._delta_mov_cm is None:
                cm_mov = trimesh.collision.CollisionManager()
                for name, key, T, _ in moving_parts:
                    if key in self.delta_meshes:
                        cm_mov.add_object(name, self.delta_meshes[key], transform=T)
                self._delta_mov_cm = cm_mov
            else:
                for name, key, T, _ in moving_parts:
                    if key in self.delta_meshes:
                        self._delta_mov_cm.set_transform(name, T)
            cm_mov = self._delta_mov_cm

            # 1) Bevægelige arme/stænger/griber mod topplade/søjler/bundbakke
            is_col, pairs = cm_mov.in_collision_other(cm_static, return_names=True)
            if is_col:
                for a, b in sorted(pairs):
                    colliding_names.add(a)
                    colliding_names.add(b)
                    collisions.append({"type": "DELTA ARM/RAMME KOLLISION", "part1": a, "part2": b})

            # 2) Bevægelige dele mod hinanden (ekskl. mekanisk sammenføjede griberfingre↔griberhus)
            is_self, spairs = cm_mov.in_collision_internal(return_names=True)
            allowed_adj = {
                frozenset(("DELTA_06_Effector", "DELTA_07_GripBody")),
                frozenset(("DELTA_07_GripBody", "DELTA_08_Finger_L")),
                frozenset(("DELTA_07_GripBody", "DELTA_08_Finger_R")),
            }
            if is_self:
                for a, b in sorted(spairs):
                    if frozenset((a, b)) in allowed_adj:
                        continue
                    colliding_names.add(a)
                    colliding_names.add(b)
                    collisions.append({"type": "DELTA SELVKOLLISION", "part1": a, "part2": b})

        instances = []
        for name, key, T, color in static_parts + moving_parts:
            instances.append({
                "name": name,
                "stl": f"/api/stl/delta/{key}.stl",
                "matrix": [round(float(v), 5) for v in T.T.flatten()],
                "color": color,
                "colliding": name in colliding_names,
            })

        return {
            "machine": "delta",
            "xyz_mm": [round(x_mm, 1), round(y_mm, 1), round(z_eff_mm, 1)],
            "thetas_deg": [round(t, 2) for t in thetas_deg],
            "out_of_firmware_limits": out_of_limits,
            "grip_open_mm": round(grip_open_mm, 1),
            "collisions": collisions,
            "instances": instances,
        }

    def _dof6_parts(
        self,
        j1: float = 0.0, j2: float = 0.0, j3: float = 0.0,
        j4: float = 0.0, j5: float = 0.0, j6: float = 0.0,
        world_pos: Tuple[float, float, float] = (-155.0, -110.0, 0.0),
        world_yaw_deg: float = 155.0,
    ) -> List[Tuple[str, str, np.ndarray, str]]:
        """Eksakt fremad-kinematik for alle 20 rigtige 6-DOF Rev I STL-dele (fra robot_params.yaml)."""
        def _rot_about(pivot: Tuple[float, float, float], rot_fn, deg: float) -> np.ndarray:
            px, py, pz = pivot
            return _trans(px, py, pz) @ rot_fn(deg) @ _trans(-px, -py, -pz)

        # CAD (+Y op, bord Y=-76, base X=-190, Z=-182.5) -> World (+Z op, bord Z=0)
        T_base = _trans(*world_pos) @ _rot_z(world_yaw_deg) @ _rot_x(90.0) @ _trans(190.0, 76.0, 182.5)
        T1 = T_base @ _rot_about((-190.0, -33.0, -182.5), _rot_y, j1)
        T2 = T1 @ _rot_about((-190.0, 0.0, -182.5), _rot_z, j2)
        T3 = T2 @ _rot_about((-100.0, 0.0, -182.5), _rot_z, j3)
        T4 = T3 @ _rot_about((-152.0, 35.5, -182.5), _rot_x, j4)
        T5 = T4 @ _rot_about((-182.703, 35.5, -182.5), _rot_z, j5)
        T6 = T5 @ _rot_about((-236.0, 35.5, -182.5), _rot_x, j6)

        groups = [
            (["MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2"], T_base, "#1e293b"),
            (["B1", "B2"], T1, "#1d4ed8"),
            (["M1", "M2"], T2, "#f97316"),
            (["F1", "F2"], T3, "#2563eb"),
            (["J4_RINNEGAN_ROLL"], T4, "#475569"),
            (["J5_RINNEGAN_WRIST"], T5, "#ea580c"),
            (["J6_QUICK_CHANGE", "G1", "G2", "G3", "G4"], T6, "#10b981"),
        ]
        out: List[Tuple[str, str, np.ndarray, str]] = []
        for names, T, col in groups:
            for nm in names:
                out.append((f"DOF6_{nm}", nm, T, col))
        # Beregn 6-DOF TCP (mellem griberfingrene G3/G4 ved CAD (-295, 35.5, -182.5))
        tcp_world = T6 @ np.array([-295.0, 35.5, -182.5, 1.0])
        return out, tcp_world[:3]

    def full_cell_scene(
        self,
        conv_phase_deg: float = 0.0,
        delta_x: float = 0.0, delta_y: float = 0.0, delta_z: float = 205.0,
        j1: float = 0.0, j2: float = 10.0, j3: float = -15.0,
        j4: float = 0.0, j5: float = 10.0, j6: float = 0.0,
        puck_mode: str = "conveyor",
        puck_x: float = 25.0,
        puck_y: float = 0.0,
        puck_z: float = 114.0,
        check_collisions: bool = True,
    ) -> Dict[str, Any]:
        """
        Samlet 3-maskine celle med 100 % ÆGTE CAD STL-dele (~96 STL-instanser) + fysisk brik (CONV_12):
          - Conveyor (58 STL-dele) ved X ∈ [0, 240] mm, Y = 0
          - Clavel Delta (17 STL-dele, 350 mm V-Slot, R_PILLAR=125 mm) ved X = +225 mm, roteret 180° om Z
          - 6-DOF Robotarm (20 STL-dele, alle 6 akser J1..J6) ved indfødningssiden (X = -155, Y = -110, Z = 0)
          - Brik (CONV_12_Workpiece_Puck_35mm.stl): kan sidde i 6-DOF griber ("dof6"), på båndet ("conveyor")
            eller i Delta-griber ("delta")!
        """
        conv = self.conveyor_scene(phase_deg=conv_phase_deg, dc_mm=0.0, check_collisions=False)
        delta = self.delta_scene(x_mm=delta_x, y_mm=delta_y, z_eff_mm=delta_z, grip_open_mm=16.0, check_collisions=False)
        dof6_parts, dof6_tcp = self._dof6_parts(j1, j2, j3, j4, j5, j6)

        # Delta placeret ved (225, 0, 0) og roteret 180° om Z så søjler ved 120°/240° giver 216 mm fri indgang til båndet!
        T_delta_world = _trans(225.0, 0.0, 0.0) @ _rot_z(180.0)
        delta_tcp_world = (T_delta_world @ np.array([delta_x, delta_y, delta_z - 38.0, 1.0]))[:3]

        # Beregn brikkens position (CONV_12_Workpiece_Puck_35mm.stl)
        if puck_mode == "dof6":
            px, py, pz = float(dof6_tcp[0]), float(dof6_tcp[1]), max(0.0, float(dof6_tcp[2]) - 9.0)
        elif puck_mode == "delta":
            px, py, pz = float(delta_tcp_world[0]), float(delta_tcp_world[1]), max(0.0, float(delta_tcp_world[2]) - 9.0)
        else:
            px, py, pz = float(puck_x), float(puck_y), float(puck_z)

        # Saml instanser + FCL kryds- og selvkollision mellem de 3 maskiner
        all_instances: List[Dict[str, Any]] = []
        collisions: List[Dict[str, Any]] = []
        colliding_names = set()

        if check_collisions:
            if self._cell_conv_cm is None:
                cm = trimesh.collision.CollisionManager()
                for inst in conv["instances"]:
                    key = inst["stl"].split("/")[-1].replace(".stl", "")
                    if key in self.conv_meshes and not inst["name"].startswith("Chain_"):
                        T = np.array(inst["matrix"]).reshape(4, 4).T
                        cm.add_object(f"CONV_{inst['name']}", self.conv_meshes[key], transform=T)
                self._cell_conv_cm = cm

            delta_mov_transforms = []
            for inst in delta["instances"]:
                if inst["name"] == "DELTA_02_BaseTray":
                    continue
                key = inst["stl"].split("/")[-1].replace(".stl", "")
                T_loc = np.array(inst["matrix"]).reshape(4, 4).T
                T_w = T_delta_world @ T_loc
                if key in self.delta_meshes and not inst["name"].startswith(("DELTA_01", "Pillar_")):
                    delta_mov_transforms.append((f"DLT_{inst['name']}", key, T_w))

            if self._cell_delta_cm is None:
                cm = trimesh.collision.CollisionManager()
                for nm, key, T_w in delta_mov_transforms:
                    cm.add_object(nm, self.delta_meshes[key], transform=T_w)
                self._cell_delta_cm = cm
            else:
                for nm, key, T_w in delta_mov_transforms:
                    self._cell_delta_cm.set_transform(nm, T_w)

            if self._cell_dof6_cm is None:
                cm = trimesh.collision.CollisionManager()
                for nm, key, T_w, _ in dof6_parts:
                    if key in self.dof6_meshes:
                        cm.add_object(nm, self.dof6_meshes[key], transform=T_w)
                self._cell_dof6_cm = cm
            else:
                for nm, key, T_w, _ in dof6_parts:
                    if key in self.dof6_meshes:
                        self._cell_dof6_cm.set_transform(nm, T_w)

            for lbl, cm_a, cm_b in (
                ("DELTA ↔ CONVEYOR", self._cell_delta_cm, self._cell_conv_cm),
                ("6-DOF ↔ CONVEYOR", self._cell_dof6_cm, self._cell_conv_cm),
                ("6-DOF ↔ DELTA", self._cell_dof6_cm, self._cell_delta_cm),
            ):
                is_c, pairs = cm_a.in_collision_other(cm_b, return_names=True)
                if is_c:
                    for a, b in sorted(pairs):
                        colliding_names.add(a)
                        colliding_names.add(b)
                        collisions.append({"type": lbl, "part1": a, "part2": b})

            # Tjek også om 6-DOF griberen kører ned i bordplanet (Z < 0 mm)
            if float(dof6_tcp[2]) < 5.0:
                colliding_names.add("DOF6_G1")
                colliding_names.add("DOF6_G3")
                colliding_names.add("DOF6_G4")
                collisions.append({"type": "6-DOF BORDKOLLISION", "part1": "DOF6_TCP", "part2": "Bordplan (Z=0)"})

        # Eksporter alle 3 maskiners STL-instanser + brik til Three.js
        for inst in conv["instances"]:
            nm = f"CONV_{inst['name']}"
            all_instances.append({**inst, "name": nm, "colliding": nm in colliding_names})

        for inst in delta["instances"]:
            if inst["name"] == "DELTA_02_BaseTray":
                continue
            nm = f"DLT_{inst['name']}"
            T_loc = np.array(inst["matrix"]).reshape(4, 4).T
            T_w = T_delta_world @ T_loc
            all_instances.append({
                "name": nm,
                "stl": inst["stl"],
                "matrix": [round(float(v), 5) for v in T_w.T.flatten()],
                "color": inst["color"],
                "colliding": nm in colliding_names,
            })

        for nm, key, T_w, col in dof6_parts:
            all_instances.append({
                "name": nm,
                "stl": f"/api/stl/dof6/{key}.stl",
                "matrix": [round(float(v), 5) for v in T_w.T.flatten()],
                "color": col,
                "colliding": nm in colliding_names,
            })

        # Tilføj den fysiske brik (CONV_12_Workpiece_Puck_35mm.stl)
        T_puck = _trans(px, py, pz)
        all_instances.append({
            "name": "PUCK_ACTIVE",
            "stl": "/api/stl/conveyor/CONV_12_Workpiece_Puck_35mm.stl",
            "matrix": [round(float(v), 5) for v in T_puck.T.flatten()],
            "color": "#ef4444",
            "colliding": False,
        })

        return {
            "machine": "full_cell",
            "n_stls": len(all_instances),
            "dof6_tcp_mm": [round(float(v), 1) for v in dof6_tcp],
            "delta_thetas_deg": delta["thetas_deg"],
            "collisions": collisions,
            "instances": all_instances,
        }
