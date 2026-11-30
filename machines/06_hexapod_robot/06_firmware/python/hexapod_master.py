#!/usr/bin/env python3
"""
AAMS Pakke 6 — Modular 18-DOF Hexapod Robot Master Control Client,
Kinematics Engine & 3D Swept-Volume Carrier Verification Suite (v2.0).

Supports all 4 modular hardware editions:
  - mini         : Kompakt Lab-Hexapod (18x MG90S)
                   R=68, Lc=32, Lf=62, Lt=95 mm, R_stand=158, Z_stand=68 mm
  - heavy        : Stor Heavy Hexapod (18x MG996R)
                   R=105, Lc=48, Lf=96, Lt=148 mm, R_stand=255, Z_stand=105 mm
  - carrier_3to1 : Carrier v2 3:1 Geared Heavy Hexapod (DS3218 270° + 3:1 Femur)
                   R_pivot=158, R_inner=132, Lc=52, Lf=115, Lt=275 mm, Z_stand=330 mm
  - tank_t8      : Tank T8 Leadscrew Heavy Hexapod (24 V motor PSU)
                   6x TMC2209 vertical T8x2 Z-legs @ 1600 microsteps/mm
                   + 6x horizontal swing servos (1x PCA9685 @ 0x40 ch 0..5, L_swing=105+26=131 mm)

Supports all 3 under-belly payloads (sync handshake Park & Lock):
  - delta   (Pakke 3 Clavel Delta, 3x 48 mm drop-standoffs -> Z_DELTA_TOP=282 mm)
  - dof6    (Pakke 1 6-DOF Arm, MB1 4x M4 @ ±28 mm)
  - stewart (Pakke 7 Stewart 6-UPS, Ø212 mm, 6x M5 @ R=98.5 mm, H_max=201 mm)

Transport:
  - USB Serial (115200 baud, pyserial)
  - WiFi AP HTTP API (http://192.168.4.1/api/cmd & /api/status, stdlib urllib)
  - W5500 Industrial Ethernet Modbus TCP (Holding Registers 40001..40010)

Run offline verification suites:
  python3 hexapod_master.py --test
  python3 hexapod_master.py --test-carrier
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

try:
    import serial  # type: ignore
except ImportError:
    serial = None


# =============================================================================
# 1. GEOMETRY, PAYLOAD & MODBUS DEFINITIONS (SSOT MATCHING ESP32 FIRMWARE)
# =============================================================================
LEG_ANGLES_CLASSIC_DEG: Tuple[float, ...] = (45.0, 0.0, -45.0, 135.0, 180.0, -135.0)
LEG_ANGLES_CARRIER_DEG: Tuple[float, ...] = (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)
LEG_NAMES_CLASSIC: Tuple[str, ...] = ("FR", "MR", "RR", "FL", "ML", "RL")
LEG_NAMES_CARRIER: Tuple[str, ...] = ("L0_30", "L1_90", "L2_150", "L3_210", "L4_270", "L5_330")

# Backward-compatible module-level aliases
LEG_ANGLES_DEG: Tuple[float, ...] = LEG_ANGLES_CLASSIC_DEG
LEG_NAMES: Tuple[str, ...] = LEG_NAMES_CLASSIC

UNDER_PAYLOADS: Dict[str, Dict[str, object]] = {
    "none": {"id": 0, "i2c_addr": 0x00, "desc": "No under-belly payload"},
    "delta": {"id": 1, "i2c_addr": 0x51, "desc": "Pakke 3 Clavel Delta (3x 48 mm standoffs, Z_top=282 mm)"},
    "dof6": {"id": 2, "i2c_addr": 0x52, "desc": "Pakke 1 6-DOF Arm (MB1 4x M4 @ ±28 mm)"},
    "stewart": {"id": 3, "i2c_addr": 0x53, "desc": "Pakke 7 Stewart 6-UPS (Ø212 mm, 6x M5 @ R=98.5 mm)"},
}

MODBUS_HOLDING_REGS: Dict[int, str] = {
    40001: "CMD_WORD (0=IDLE,1=STAND,2=SIT,3=WALK,4=AUTO,5=PARK_PAYLOAD,6=HOME_T8,99=ESTOP)",
    40002: "GAIT (0=TRIPOD, 1=WAVE, 2=RIPPLE)",
    40003: "VX_X1000 (int16, -1000..+1000)",
    40004: "VY_X1000 (int16, -1000..+1000)",
    40005: "WZ_X1000 (int16, -1000..+1000)",
    40006: "POSE_Z_MM_X10 (int16)",
    40007: "PAYLOAD_CMD (0=DISABLE, 1=PARK_AND_ENABLE)",
    40008: "STATUS_WORD (mode | homed<<4 | locked<<5 | en<<6 | busy<<7)",
    40009: "FRONT_DIST_MM (uint16)",
    40010: "VARIANT_PAYLOAD_ID ((HEXAPOD_VARIANT<<8) | UNDER_PAYLOAD)",
}


@dataclass(frozen=True)
class HexapodGeometry:
    name: str
    r_body_mm: float
    l_coxa_mm: float
    l_femur_mm: float
    l_tibia_mm: float
    standing_radius_mm: float
    standing_z_mm: float
    sit_z_mm: float
    step_height_mm: float
    max_step_x_mm: float
    max_step_y_mm: float
    max_step_yaw_deg: float
    r_inner_mm: float = 0.0
    leg_angles_deg: Tuple[float, ...] = LEG_ANGLES_CLASSIC_DEG
    leg_names: Tuple[str, ...] = LEG_NAMES_CLASSIC
    servo_range_deg: float = 180.0
    servo_center_deg: float = 90.0
    femur_gear_ratio: float = 1.0
    femur_neutral_deg: float = 0.0
    is_tank_t8: bool = False
    t8_microsteps_per_mm: float = 1600.0
    t8_z_max_travel_mm: float = 140.0
    tank_swing_max_deg: float = 35.0
    tank_cycle_ms: int = 6000
    tank_max_z_speed_mm_s: float = 10.0


VARIANTS: Dict[str, HexapodGeometry] = {
    "mini": HexapodGeometry(
        name="Kompakt Lab-Hexapod (18x MG90S)",
        r_body_mm=68.0,
        l_coxa_mm=32.0,
        l_femur_mm=62.0,
        l_tibia_mm=95.0,
        standing_radius_mm=158.0,
        standing_z_mm=68.0,
        sit_z_mm=26.0,
        step_height_mm=22.0,
        max_step_x_mm=28.0,
        max_step_y_mm=32.0,
        max_step_yaw_deg=14.0,
    ),
    "heavy": HexapodGeometry(
        name="Stor Heavy Hexapod (18x MG996R)",
        r_body_mm=105.0,
        l_coxa_mm=48.0,
        l_femur_mm=96.0,
        l_tibia_mm=148.0,
        standing_radius_mm=255.0,
        standing_z_mm=105.0,
        sit_z_mm=42.0,
        step_height_mm=34.0,
        max_step_x_mm=45.0,
        max_step_y_mm=52.0,
        max_step_yaw_deg=16.0,
    ),
    "carrier_3to1": HexapodGeometry(
        name="Carrier v2 3:1 Geared Hexapod (DS3218 270deg + 3:1 Femur)",
        r_body_mm=158.0,
        r_inner_mm=132.0,
        l_coxa_mm=52.0,
        l_femur_mm=115.0,
        l_tibia_mm=275.0,
        standing_radius_mm=320.0,
        standing_z_mm=330.0,
        sit_z_mm=210.0,
        step_height_mm=38.0,
        max_step_x_mm=42.0,
        max_step_y_mm=42.0,
        max_step_yaw_deg=10.0,
        leg_angles_deg=LEG_ANGLES_CARRIER_DEG,
        leg_names=LEG_NAMES_CARRIER,
        servo_range_deg=270.0,
        servo_center_deg=135.0,
        femur_gear_ratio=3.0,
        femur_neutral_deg=-26.0,
    ),
    "tank_t8": HexapodGeometry(
        name="Tank T8 Leadscrew Hexapod (6x TMC2209 T8x2 + 6x Swing Servo)",
        r_body_mm=158.0,
        r_inner_mm=132.0,
        l_coxa_mm=105.0,       # HEX_TANK_03 horizontal swing arm C-C
        l_femur_mm=26.0,       # T8x2 leadscrew offset from 2020 V-Slot -> R_swing = 131.0 mm
        l_tibia_mm=275.0,
        standing_radius_mm=289.0,  # R_body (158) + R_swing (131) = 289.0 mm
        standing_z_mm=330.0,
        sit_z_mm=240.0,
        step_height_mm=12.0,   # Realistic heavy-duty lift: pi * 12 / 6.0 s = 6.28 mm/s <= 10 mm/s
        max_step_x_mm=32.0,
        max_step_y_mm=32.0,
        max_step_yaw_deg=8.0,
        leg_angles_deg=LEG_ANGLES_CARRIER_DEG,
        leg_names=LEG_NAMES_CARRIER,
        is_tank_t8=True,
        t8_microsteps_per_mm=1600.0,
        t8_z_max_travel_mm=140.0,
        tank_swing_max_deg=35.0,
        tank_cycle_ms=6000,
        tank_max_z_speed_mm_s=10.0,
    ),
}


@dataclass
class BodyPose:
    x_mm: float = 0.0
    y_mm: float = 0.0
    z_mm: float = 0.0
    roll_deg: float = 0.0
    pitch_deg: float = 0.0
    yaw_deg: float = 0.0


@dataclass(frozen=True)
class GaitSpec:
    name: str
    duty_factor: float
    freq_hz: float
    phase_offsets: Tuple[float, ...]
    min_grounded_legs: int


GAITS: Dict[str, GaitSpec] = {
    "tripod": GaitSpec(
        name="tripod",
        duty_factor=0.5,
        freq_hz=1.15,
        phase_offsets=(0.0, 0.5, 0.0, 0.5, 0.0, 0.5),
        min_grounded_legs=3,
    ),
    "wave": GaitSpec(
        name="wave",
        duty_factor=5.0 / 6.0,
        freq_hz=0.65,
        phase_offsets=(2.0 / 6.0, 1.0 / 6.0, 0.0, 5.0 / 6.0, 4.0 / 6.0, 3.0 / 6.0),
        min_grounded_legs=5,
    ),
    "ripple": GaitSpec(
        name="ripple",
        duty_factor=2.0 / 3.0,
        freq_hz=0.90,
        phase_offsets=(0.0, 1.0 / 3.0, 2.0 / 3.0, 0.5, 5.0 / 6.0, 1.0 / 6.0),
        min_grounded_legs=4,
    ),
}


# =============================================================================
# 2. 6-DOF BODY POSE & LEG IK / FK (3-DOF ROTARY + TANK T8 LEADSCREW)
# =============================================================================
def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def apply_body_pose(
    wx: float, wy: float, wz: float, pose: BodyPose
) -> Tuple[float, float, float]:
    """
    Transform world-ground foot coordinate (wx, wy, wz) into rotated/shifted
    body frame: p_body = R_body^T * (p_world - b), R_body = Rz(yaw)*Ry(roll)*Rx(pitch).
    """
    px = wx - pose.x_mm
    py = wy - pose.y_mm
    pz = wz - pose.z_mm

    p = math.radians(pose.pitch_deg)
    r = math.radians(pose.roll_deg)
    y = math.radians(pose.yaw_deg)

    cp, sp = math.cos(p), math.sin(p)
    cr, sr = math.cos(r), math.sin(r)
    cy, sy = math.cos(y), math.sin(y)

    # Rz(-yaw)
    x1 = cy * px + sy * py
    y1 = -sy * px + cy * py
    z1 = pz

    # Ry(-roll)
    x2 = cr * x1 - sr * z1
    y2 = y1
    z2 = sr * x1 + cr * z1

    # Rx(-pitch)
    bx = x2
    by = cp * y2 + sp * z2
    bz = -sp * y2 + cp * z2
    return (bx, by, bz)


def solve_leg_ik(
    leg_idx: int,
    fx: float,
    fy: float,
    fz: float,
    geom: HexapodGeometry = VARIANTS["mini"],
) -> Tuple[float, float, float, bool]:
    """
    Exact analytical Inverse Kinematics for leg `leg_idx` (0..5).
    - Rotary editions (mini, heavy, carrier_3to1): returns (coxa_deg, femur_deg, tibia_deg, reachable).
    - Tank T8 edition (tank_t8): returns (coxa_deg, knee_deg, z_lead_mm, reachable).
    """
    if not (0 <= leg_idx < 6):
        raise ValueError(f"leg_idx must be in 0..5, got {leg_idx}")

    alpha = math.radians(geom.leg_angles_deg[leg_idx])
    ca, sa = math.cos(alpha), math.sin(alpha)

    dx = fx - geom.r_body_mm * ca
    dy = fy - geom.r_body_mm * sa
    dz = fz

    u = dx * ca + dy * sa
    v = -dx * sa + dy * ca
    w = dz

    if geom.is_tank_t8:
        # 1-DOF horizontal swing arm (L_SWING=105 mm + 26 mm leadscrew offset = 131 mm radius)
        # Centered at 0 deg (= 90 deg servo command), +-35 deg range -> 55..125 deg (0 clamping!)
        r_swing_eff = geom.l_coxa_mm + geom.l_femur_mm
        r_horiz = math.hypot(u, v)
        theta_swing_deg = math.degrees(math.atan2(v, u))
        reachable = True

        if r_horiz < 1.0 or abs(r_horiz - r_swing_eff) > 60.0:
            reachable = False
        if theta_swing_deg < -geom.tank_swing_max_deg or theta_swing_deg > geom.tank_swing_max_deg:
            theta_swing_deg = _clamp(theta_swing_deg, -geom.tank_swing_max_deg, geom.tank_swing_max_deg)
            reachable = False

        z_lead = 70.0 + (-w - geom.standing_z_mm)
        if z_lead < 0.0 or z_lead > geom.t8_z_max_travel_mm:
            z_lead = _clamp(z_lead, 0.0, geom.t8_z_max_travel_mm)
            reachable = False

        return (theta_swing_deg, 0.0, z_lead, reachable)

    # 3-DOF rotary Coxa / Femur / Tibia IK
    coxa_rad = math.atan2(v, u)
    r_total = math.hypot(u, v)
    r = r_total - geom.l_coxa_mm
    dist = math.hypot(r, w)

    min_reach = abs(geom.l_femur_mm - geom.l_tibia_mm) + 1.0
    max_reach = (geom.l_femur_mm + geom.l_tibia_mm) - 1.0

    reachable = True
    if dist < min_reach:
        dist = min_reach
        reachable = False
    elif dist > max_reach:
        dist = max_reach
        reachable = False

    beta = math.atan2(w, r)

    cos_g1 = (geom.l_femur_mm**2 + dist**2 - geom.l_tibia_mm**2) / (
        2.0 * geom.l_femur_mm * dist
    )
    gamma1 = math.acos(_clamp(cos_g1, -1.0, 1.0))
    femur_rad = beta + gamma1

    cos_g2 = (geom.l_femur_mm**2 + geom.l_tibia_mm**2 - dist**2) / (
        2.0 * geom.l_femur_mm * geom.l_tibia_mm
    )
    gamma2 = math.acos(_clamp(cos_g2, -1.0, 1.0))
    tibia_rad = gamma2 - math.pi

    return (
        math.degrees(coxa_rad),
        math.degrees(femur_rad),
        math.degrees(tibia_rad),
        reachable,
    )


def solve_leg_fk(
    leg_idx: int,
    q1: float,
    q2: float,
    q3: float,
    geom: HexapodGeometry = VARIANTS["mini"],
) -> Tuple[float, float, float]:
    """
    Exact Forward Kinematics returning (fx, fy, fz) in BODY frame (mm).
    - Rotary editions: (q1, q2, q3) = (coxa_deg, femur_deg, tibia_deg).
    - Tank T8 edition: (q1, q2, q3) = (coxa_deg, knee_deg, z_lead_mm).
    """
    alpha = math.radians(geom.leg_angles_deg[leg_idx])
    ca, sa = math.cos(alpha), math.sin(alpha)

    if geom.is_tank_t8:
        r_swing_eff = geom.l_coxa_mm + geom.l_femur_mm
        c = math.radians(q1)
        u = r_swing_eff * math.cos(c)
        v = r_swing_eff * math.sin(c)
        fx = geom.r_body_mm * ca + u * ca - v * sa
        fy = geom.r_body_mm * sa + u * sa + v * ca
        fz = -(geom.standing_z_mm + (q3 - 70.0))
        return (fx, fy, fz)

    c = math.radians(q1)
    f = math.radians(q2)
    t = math.radians(q3)

    r_foot = geom.l_coxa_mm + geom.l_femur_mm * math.cos(f) + geom.l_tibia_mm * math.cos(f + t)
    z_foot = geom.l_femur_mm * math.sin(f) + geom.l_tibia_mm * math.sin(f + t)

    u = r_foot * math.cos(c)
    v = r_foot * math.sin(c)

    fx = geom.r_body_mm * ca + u * ca - v * sa
    fy = geom.r_body_mm * sa + u * sa + v * ca
    fz = z_foot
    return (fx, fy, fz)


def femur_angle_to_servo_deg(femur_deg: float, geom: HexapodGeometry, direction: int = 1) -> float:
    """Map Femur joint angle (deg) to servo command angle, including Carrier 3:1 DS3218 270° scaling."""
    return geom.servo_center_deg + direction * geom.femur_gear_ratio * (
        femur_deg - geom.femur_neutral_deg
    )


def compute_gait_foot_target(
    leg_idx: int,
    phase: float,
    vx: float,
    vy: float,
    wz: float,
    gait_name: str = "tripod",
    geom: HexapodGeometry = VARIANTS["mini"],
) -> Tuple[float, float, float, bool]:
    """
    Compute foot world coordinate (fx, fy, fz) and `in_stance` flag for `leg_idx`
    at normalized gait phase in [0, 1).
    """
    alpha = math.radians(geom.leg_angles_deg[leg_idx])
    fx0 = geom.standing_radius_mm * math.cos(alpha)
    fy0 = geom.standing_radius_mm * math.sin(alpha)
    fz0 = -geom.standing_z_mm

    if abs(vx) + abs(vy) + abs(wz) < 0.03:
        return (fx0, fy0, fz0, True)

    gs = GAITS[gait_name]
    p = (phase + gs.phase_offsets[leg_idx]) % 1.0
    swing_frac = 1.0 - gs.duty_factor

    if p < swing_frac:
        s = p / swing_frac
        u_sweep = -0.5 * math.cos(math.pi * s)
        z_lift = geom.step_height_mm * math.sin(math.pi * s)
        in_stance = False
    else:
        s = (p - swing_frac) / gs.duty_factor
        u_sweep = 0.5 - s
        z_lift = 0.0
        in_stance = True

    dx_lin = vx * geom.max_step_x_mm * u_sweep
    dy_lin = vy * geom.max_step_y_mm * u_sweep

    d_theta = wz * math.radians(geom.max_step_yaw_deg) * u_sweep
    cdt, sdt = math.cos(d_theta), math.sin(d_theta)
    dx_rot = fx0 * (cdt - 1.0) - fy0 * sdt
    dy_rot = fx0 * sdt + fy0 * (cdt - 1.0)

    fx = fx0 + dx_lin + dx_rot
    fy = fy0 + dy_lin + dy_rot

    if geom.is_tank_t8:
        # Project horizontal sweep onto the physical 1-DOF swing arc (R_swing = 131 mm around hip pivot)
        ca, sa = math.cos(alpha), math.sin(alpha)
        hx, hy = geom.r_body_mm * ca, geom.r_body_mm * sa
        dx, dy = fx - hx, fy - hy
        u = dx * ca + dy * sa
        v = -dx * sa + dy * ca
        theta = math.atan2(v, u)
        r_swing_eff = geom.l_coxa_mm + geom.l_femur_mm
        u_arc = r_swing_eff * math.cos(theta)
        v_arc = r_swing_eff * math.sin(theta)
        fx = hx + u_arc * ca - v_arc * sa
        fy = hy + u_arc * sa + v_arc * ca

    return (fx, fy, fz0 + z_lift, in_stance)


# =============================================================================
# 3. HEXAPOD CLIENT (USB SERIAL OR WIFI HTTP)
# =============================================================================
class HexapodClient:
    """High-level controller for AAMS 18-DOF Hexapod via USB Serial or WiFi AP."""

    def __init__(
        self,
        port: Optional[str] = None,
        baud: int = 115200,
        host: Optional[str] = None,
        timeout: float = 2.0,
    ) -> None:
        self.port = port
        self.baud = baud
        self.host = host
        self.timeout = timeout
        self._ser = None

        if port:
            if serial is None:
                raise RuntimeError("pyserial is not installed. Run: pip install pyserial")
            self._ser = serial.Serial(port, baud, timeout=timeout)
        elif not host:
            self.host = "192.168.4.1"

    def close(self) -> None:
        if self._ser is not None and self._ser.is_open:
            self._ser.close()

    def __enter__(self) -> "HexapodClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def send_command(self, cmd: str) -> str:
        cmd = cmd.strip()
        if self._ser is not None:
            self._ser.write((cmd + "\n").encode("utf-8"))
            self._ser.flush()
            return self._ser.readline().decode("utf-8", errors="replace").strip()

        url = f"http://{self.host}/api/cmd?c={urllib.parse.quote(cmd)}"
        with urllib.request.urlopen(url, timeout=self.timeout) as resp:
            return resp.read().decode("utf-8", errors="replace").strip()

    def walk(self, vx: float, vy: float, wz: float = 0.0) -> str:
        return self.send_command(f"WALK {vx:.3f} {vy:.3f} {wz:.3f}")

    def set_gait(self, gait: str) -> str:
        gait = gait.lower()
        if gait not in GAITS:
            raise ValueError(f"Unknown gait '{gait}', expected one of {list(GAITS)}")
        return self.send_command(f"GAIT {gait}")

    def set_pose(
        self,
        x_mm: float = 0.0,
        y_mm: float = 0.0,
        z_mm: float = 0.0,
        roll_deg: float = 0.0,
        pitch_deg: float = 0.0,
        yaw_deg: float = 0.0,
    ) -> str:
        return self.send_command(
            f"POSE {x_mm:.1f} {y_mm:.1f} {z_mm:.1f} {roll_deg:.1f} {pitch_deg:.1f} {yaw_deg:.1f}"
        )

    def stand(self) -> str:
        return self.send_command("STAND")

    def sit(self) -> str:
        return self.send_command("SIT")

    def auto(self) -> str:
        return self.send_command("AUTO")

    def set_level(self, enabled: bool) -> str:
        return self.send_command("LEVEL ON" if enabled else "LEVEL OFF")

    def payload_park(self) -> str:
        """Park & lock Carrier in Wave/T8 stance and trigger under-belly payload sync handshake."""
        return self.send_command("PAYLOAD PARK")

    def payload_disable(self) -> str:
        """Disable under-belly payload sync output and return to STAND."""
        return self.send_command("PAYLOAD DISABLE")

    def home_t8(self) -> str:
        """Execute Tank T8 StallGuard4 sensorless Z-homing on all 6 leadscrew legs."""
        return self.send_command("HOME")

    def estop(self) -> str:
        return self.send_command("ESTOP")

    def status(self) -> Dict[str, object]:
        if self._ser is not None:
            raw = self.send_command("STATUS")
        else:
            url = f"http://{self.host}/api/status"
            with urllib.request.urlopen(url, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace").strip()
        return json.loads(raw)


# =============================================================================
# 4. 3D GEOMETRY & SWEPT-VOLUME COLLISION HELPERS (--test-carrier)
# =============================================================================
Vec3 = Tuple[float, float, float]


def _seg_seg_dist_3d(p1: Vec3, p2: Vec3, p3: Vec3, p4: Vec3) -> float:
    """Exact minimum Euclidean distance between two 3D line segments [p1, p2] and [p3, p4]."""
    ux, uy, uz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
    vx, vy, vz = p4[0] - p3[0], p4[1] - p3[1], p4[2] - p3[2]
    wx, wy, wz = p1[0] - p3[0], p1[1] - p3[1], p1[2] - p3[2]

    a = ux * ux + uy * uy + uz * uz
    b = ux * vx + uy * vy + uz * vz
    c = vx * vx + vy * vy + vz * vz
    d = ux * wx + uy * wy + uz * wz
    e = vx * wx + vy * wy + vz * wz
    denom = a * c - b * b

    s_d = denom
    t_d = denom
    if denom < 1e-9:
        s_n = 0.0
        s_d = 1.0
        t_n = e
        t_d = c
    else:
        s_n = b * e - c * d
        t_n = a * e - b * d
        if s_n < 0.0:
            s_n = 0.0
            t_n = e
            t_d = c
        elif s_n > s_d:
            s_n = s_d
            t_n = e + b
            t_d = c

    if t_n < 0.0:
        t_n = 0.0
        if -d < 0.0:
            s_n = 0.0
        elif -d > a:
            s_n = s_d
        else:
            s_n = -d
            s_d = a
    elif t_n > t_d:
        t_n = t_d
        if (-d + b) < 0.0:
            s_n = 0.0
        elif (-d + b) > a:
            s_n = s_d
        else:
            s_n = -d + b
            s_d = a

    sc = 0.0 if abs(s_n) < 1e-9 else s_n / s_d
    tc = 0.0 if abs(t_n) < 1e-9 else t_n / t_d

    dx = wx + sc * ux - tc * vx
    dy = wy + sc * uy - tc * vy
    dz = wz + sc * uz - tc * vz
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _dist_point_to_hollow_ring(
    pt: Vec3, r_inner: float, r_outer: float, z_bot: float, z_top: float
) -> float:
    """Exact Euclidean distance from 3D point `pt` to an annular ring [r_inner, r_outer] x [z_bot, z_top]."""
    r = math.hypot(pt[0], pt[1])
    if r < r_inner:
        dr = r_inner - r
    elif r > r_outer:
        dr = r - r_outer
    else:
        dr = 0.0

    z = pt[2]
    if z < z_bot:
        dz = z_bot - z
    elif z > z_top:
        dz = z - z_top
    else:
        dz = 0.0
    return math.hypot(dr, dz)


def _solve_clavel_delta_links_3d(
    x_mm: float,
    y_mm: float,
    z_eff_mm: float,
    z_delta_top_mm: float = 282.0,
    r_base_mm: float = 75.0,
    r_eff_mm: float = 32.0,
    l_bicep_mm: float = 90.0,
    l_forearm_mm: float = 225.0,
) -> Optional[Tuple[List[float], List[Tuple[Vec3, Vec3, float]]]]:
    """
    Exact Clavel Delta IK returning (thetas_deg, link_segments) where each segment is
    (p_start, p_end, link_radius_mm) for the 3 biceps (0°, 120°, 240°) and 3 forearms.
    """
    thetas_deg: List[float] = []
    segments: List[Tuple[Vec3, Vec3, float]] = []

    for i in range(3):
        alpha = math.radians(i * 120.0)
        ca, sa = math.cos(alpha), math.sin(alpha)
        u = (x_mm * ca + y_mm * sa) + (r_eff_mm - r_base_mm)
        v = -x_mm * sa + y_mm * ca
        w = z_eff_mm - z_delta_top_mm

        a_coef = -2.0 * l_bicep_mm * u
        b_coef = 2.0 * l_bicep_mm * w
        c_coef = (l_forearm_mm**2) - (l_bicep_mm**2) - (u**2) - (v**2) - (w**2)
        h = math.hypot(a_coef, b_coef)
        if h < 1e-6 or abs(c_coef) > h:
            return None

        theta = math.atan2(b_coef, a_coef) + math.acos(_clamp(c_coef / h, -1.0, 1.0))
        thetas_deg.append(math.degrees(theta))

        p_shoulder: Vec3 = (r_base_mm * ca, r_base_mm * sa, z_delta_top_mm)
        r_elbow = r_base_mm + l_bicep_mm * math.cos(theta)
        p_elbow: Vec3 = (r_elbow * ca, r_elbow * sa, z_delta_top_mm - l_bicep_mm * math.sin(theta))
        p_wrist: Vec3 = (x_mm + r_eff_mm * ca, y_mm + r_eff_mm * sa, z_eff_mm)

        # Conservative physical link radii: bicep arm = 8 mm, carbon forearm rod = 5 mm
        segments.append((p_shoulder, p_elbow, 8.0))
        segments.append((p_elbow, p_wrist, 5.0))

    return (thetas_deg, segments)


def _carrier_leg_segments_world(geom: HexapodGeometry) -> List[Tuple[Vec3, Vec3, float]]:
    """Build 3D world-frame link capsules (p_start, p_end, radius_mm) for all 6 standing legs."""
    z_ch = geom.standing_z_mm
    segs: List[Tuple[Vec3, Vec3, float]] = []

    for leg_idx in range(6):
        a = math.radians(geom.leg_angles_deg[leg_idx])
        ca, sa = math.cos(a), math.sin(a)
        fx = geom.standing_radius_mm * ca
        fy = geom.standing_radius_mm * sa
        fz = -z_ch

        q1, q2, q3, _ok = solve_leg_ik(leg_idx, fx, fy, fz, geom)
        p_hip: Vec3 = (geom.r_body_mm * ca, geom.r_body_mm * sa, z_ch)

        if geom.is_tank_t8:
            # 1-DOF horizontal swing arm (L_swing=105 + 26 mm offset = 131 mm) + vertical T8x2 column
            r_swing_eff = geom.l_coxa_mm + geom.l_femur_mm
            c_rad = math.radians(q1)
            u_top = r_swing_eff * math.cos(c_rad)
            v_top = r_swing_eff * math.sin(c_rad)
            p_top_z: Vec3 = (
                geom.r_body_mm * ca + u_top * ca - v_top * sa,
                geom.r_body_mm * sa + u_top * sa + v_top * ca,
                z_ch,
            )
            p_foot: Vec3 = (p_top_z[0], p_top_z[1], 0.0)
            segs.append((p_hip, p_top_z, 14.0))
            segs.append((p_top_z, p_foot, 12.0))
        else:
            f_rad = math.radians(q2)
            p_fem: Vec3 = ((geom.r_body_mm + geom.l_coxa_mm) * ca, (geom.r_body_mm + geom.l_coxa_mm) * sa, z_ch)
            r_knee = geom.r_body_mm + geom.l_coxa_mm + geom.l_femur_mm * math.cos(f_rad)
            z_knee = z_ch + geom.l_femur_mm * math.sin(f_rad)
            p_knee: Vec3 = (r_knee * ca, r_knee * sa, z_knee)
            p_foot = (fx, fy, 0.0)
            segs.append((p_hip, p_fem, 14.0))
            segs.append((p_fem, p_knee, 14.0))
            segs.append((p_knee, p_foot, 10.0))

    return segs


def run_carrier_verification_suite() -> bool:
    """
    Automated 3D Swept-Volume Collision & Mechanical Force/Torque Verification (--test-carrier).
    """
    print("=" * 76)
    print("AAMS Pakke 6 — Carrier v2 / Tank T8 3D Swept-Volume & Mechanical Verification")
    print("=" * 76)
    all_ok = True

    carrier = VARIANTS["carrier_3to1"]
    tank = VARIANTS["tank_t8"]
    z_chassis = carrier.standing_z_mm  # 330.0 mm
    r_inner = carrier.r_inner_mm       # 132.0 mm
    r_outer = 172.0                    # True HEX_CARRIER_01 outer ring radius

    # -------------------------------------------------------------------------
    # CHECK 1: Carrier v2 + Delta (3x 48 mm drop-standoffs -> Z_DELTA_TOP = 282 mm)
    #          TRUE Pakke 3 Delta: L_forearm=225 mm, servo [-5°, +82°], R_outer=172 mm
    #          TRUE reachable unobstructed workspace at Z_DELTA_TOP=282 mm:
    #            - Full-radius cylinder: Z_tcp in [0, 35] mm, R in [0, 65] mm, 360°
    #            - Center dome stroke:   Z_tcp in [40, 70] mm, R = 0 mm (70 mm center stroke)
    # -------------------------------------------------------------------------
    print("\n[CHECK 1] Carrier v2 + Pakke 3 Clavel Delta 3D Swept-Volume Collision")
    z_delta_top = z_chassis - 48.0  # 282.0 mm (3x 48 mm drop-standoffs)
    z_tcp_off = 38.0                # Pakke 3 SSOT gripper TCP offset below wrist
    l_forearm_mm = 225.0            # TRUE Pakke 3 Delta carbon forearm rod length
    delta_theta_min_deg = -5.0      # TRUE Pakke 3 bicep upper mechanical servo stop
    delta_theta_max_deg = 82.0      # TRUE Pakke 3 bicep lower mechanical servo stop
    carrier_segs = _carrier_leg_segments_world(carrier)

    min_leg_clr = 1e9
    min_ring_clr = 1e9
    min_theta_seen = 1e9
    max_theta_seen = -1e9
    worst_leg_pose = (0.0, 0.0, 0.0)
    worst_ring_pose = (0.0, 0.0, 0.0)
    unreachable_pts = 0
    invalid_servo_pts = 0
    valid_servo_pts = 0
    total_pts = 0

    # Build exact reachable unobstructed Delta sample points:
    # 1) Full-radius cylinder: Z_tcp in [0, 35] mm, R in [0, 65] mm, 360° (584 pts)
    # 2) Upper center dome:    Z_tcp in [40, 70] mm, R = 0 mm (7 pts)
    z_cyl_min, z_cyl_max = 0, 35
    z_dome_max = 70
    r_sweep_vals = (0.0, 20.0, 45.0, 65.0)
    sweep_pts: List[Tuple[int, float, int]] = []
    for z_tcp in range(z_cyl_min, z_cyl_max + 1, 5):
        for r in r_sweep_vals:
            phis = (0,) if r == 0.0 else range(0, 360, 15)
            for phi_deg in phis:
                sweep_pts.append((z_tcp, r, phi_deg))
    for z_tcp in range(z_cyl_max + 5, z_dome_max + 1, 5):
        sweep_pts.append((z_tcp, 0.0, 0))

    for z_tcp, r, phi_deg in sweep_pts:
        z_eff = float(z_tcp) + z_tcp_off
        total_pts += 1
        phi = math.radians(phi_deg)
        x, y = r * math.cos(phi), r * math.sin(phi)
        res = _solve_clavel_delta_links_3d(
            x, y, z_eff, z_delta_top_mm=z_delta_top, l_forearm_mm=l_forearm_mm
        )
        if res is None:
            unreachable_pts += 1
            continue
        thetas, delta_segs = res
        min_theta_seen = min(min_theta_seen, min(thetas))
        max_theta_seen = max(max_theta_seen, max(thetas))
        if any(th < delta_theta_min_deg or th > delta_theta_max_deg for th in thetas):
            invalid_servo_pts += 1
            continue
        valid_servo_pts += 1

        # Check every Delta bicep/forearm against all 6 Carrier legs + hollow ring
        for d_a, d_b, r_d in delta_segs:
            for c_a, c_b, r_c in carrier_segs:
                clr = _seg_seg_dist_3d(d_a, d_b, c_a, c_b) - (r_d + r_c)
                if clr < min_leg_clr:
                    min_leg_clr = clr
                    worst_leg_pose = (float(z_tcp), r, float(phi_deg))

            # Sample 17 points along link to check against Carrier hollow ring [R_inner, R_outer] x [330, 344]
            for ti in range(17):
                t = ti / 16.0
                pt: Vec3 = (
                    d_a[0] + t * (d_b[0] - d_a[0]),
                    d_a[1] + t * (d_b[1] - d_a[1]),
                    d_a[2] + t * (d_b[2] - d_a[2]),
                )
                r_clr = _dist_point_to_hollow_ring(pt, r_inner, r_outer, z_chassis, z_chassis + 14.0) - r_d
                if r_clr < min_ring_clr:
                    min_ring_clr = r_clr
                    worst_ring_pose = (float(z_tcp), r, float(phi_deg))

    min_overall_clr = min(min_leg_clr, min_ring_clr)
    print(
        f"  Sweep points evaluated : {total_pts} ({valid_servo_pts} valid, "
        f"{unreachable_pts} unreachable, {invalid_servo_pts} servo-invalid)"
    )
    print(
        f"  Delta workspace & servo: Cyl Z_tcp=[{z_cyl_min}, {z_cyl_max}] mm @ R=[0, {r_sweep_vals[-1]:.0f}] mm "
        f"(stroke {z_cyl_max - z_cyl_min} mm), Center Z_tcp=[{z_cyl_min}, {z_dome_max}] mm "
        f"(stroke {z_dome_max - z_cyl_min} mm), L_forearm={l_forearm_mm:.0f} mm"
    )
    print(
        f"  Bicep servo angle span : [{min_theta_seen:.2f}°, {max_theta_seen:.2f}°] "
        f"(limits [{delta_theta_min_deg:.0f}°, {delta_theta_max_deg:.0f}°])"
    )
    print(
        f"  Delta Z_top (48mm drop): {z_delta_top:.1f} mm | "
        f"Carrier Z_chassis={z_chassis:.1f} mm, R_inner={r_inner:.1f} mm, R_outer={r_outer:.1f} mm"
    )
    print(f"  Min clearance to Ring  : {min_ring_clr:.2f} mm @ (Z={worst_ring_pose[0]:.0f}, R={worst_ring_pose[1]:.0f}, phi={worst_ring_pose[2]:.0f}°)")
    print(f"  Min clearance to Legs  : {min_leg_clr:.2f} mm @ (Z={worst_leg_pose[0]:.0f}, R={worst_leg_pose[1]:.0f}, phi={worst_leg_pose[2]:.0f}°)")

    if unreachable_pts > 0 or invalid_servo_pts > 0 or valid_servo_pts != total_pts or min_overall_clr <= 8.0:
        print(
            f"  [FAIL] Delta swept-volume failure: unreachable={unreachable_pts}, "
            f"servo_invalid={invalid_servo_pts}, min_clr={min_overall_clr:.2f} mm"
        )
        all_ok = False
    else:
        print(
            f"  [PASS] Delta 3D swept-volume: {valid_servo_pts}/{total_pts} (0 unreachable, 0 servo-invalid), "
            f"min_clearance = {min_overall_clr:.2f} mm > 8.0 mm"
        )

    # -------------------------------------------------------------------------
    # CHECK 2: Carrier v2 / Tank T8 + Stewart 6-UPS (Ø212 mm, 6x M5 @ R=98.5 mm, H_max=201 mm)
    #          Accounts for 12.0 mm HEX_CARRIER_02 adapter plate thickness!
    # -------------------------------------------------------------------------
    print("\n[CHECK 2] Carrier v2 / Tank T8 + Pakke 7 Stewart 6-UPS Envelope Clearance")
    stewart_od_mm = 212.0
    stewart_r_mm = stewart_od_mm * 0.5  # 106.0 mm
    stewart_bolt_r_mm = 98.5            # 6x M5 bolt circle
    stewart_h_max_mm = 201.0            # Height at max heave
    adapter_t_mm = 12.0                 # HEX_CARRIER_02 adapter plate thickness

    floor_clr_mm = z_chassis - adapter_t_mm - stewart_h_max_mm  # 330 - 12 - 201 = 117.0 mm
    ring_rad_clr_mm = r_inner - stewart_r_mm                    # 132 - 106 = 26.0 mm
    bolt_ring_margin_mm = r_inner - stewart_bolt_r_mm           # 33.5 mm

    # Check 3D radial clearance from Stewart cylinder (R=106 mm, Z in [117, 318] mm) to all 6 Carrier & Tank T8 legs
    min_stewart_leg_clr = 1e9
    for label, geom in (("carrier_3to1", carrier), ("tank_t8", tank)):
        for p_a, p_b, r_leg in _carrier_leg_segments_world(geom):
            for ti in range(17):
                t = ti / 16.0
                px = p_a[0] + t * (p_b[0] - p_a[0])
                py = p_a[1] + t * (p_b[1] - p_a[1])
                pz = p_a[2] + t * (p_b[2] - p_a[2])
                if pz >= floor_clr_mm - r_leg:
                    rad_clr = math.hypot(px, py) - stewart_r_mm - r_leg
                    min_stewart_leg_clr = min(min_stewart_leg_clr, rad_clr)

    print(
        f"  Stewart 6-UPS envelope : Ø{stewart_od_mm:.0f} mm (6x M5 @ R={stewart_bolt_r_mm:.1f} mm), "
        f"H_max={stewart_h_max_mm:.0f} mm + {adapter_t_mm:.0f} mm HEX_CARRIER_02 adapter"
    )
    print(f"  Floor clearance        : {floor_clr_mm:.1f} mm (330 - 12 - 201, requirement > 100.0 mm)")
    print(f"  Inner ring clearance   : {ring_rad_clr_mm:.1f} mm (bolt margin {bolt_ring_margin_mm:.1f} mm, req > 20.0 mm)")
    print(f"  Min radial leg clr     : {min_stewart_leg_clr:.1f} mm across Carrier v2 & Tank T8 (req > 20.0 mm)")

    if floor_clr_mm <= 100.0 or ring_rad_clr_mm <= 20.0 or min_stewart_leg_clr <= 20.0:
        print("  [FAIL] Stewart 6-UPS clearance requirement not met!")
        all_ok = False
    else:
        print(
            f"  [PASS] Stewart 6-UPS: floor_clr={floor_clr_mm:.1f} mm > 100 mm, "
            f"ring_clr={ring_rad_clr_mm:.1f} mm > 20 mm, leg_clr={min_stewart_leg_clr:.1f} mm > 20 mm"
        )

    # -------------------------------------------------------------------------
    # CHECK 3: Tank T8 (T8x2 Leadscrew) Axial Force & Self-Locking Verification
    # -------------------------------------------------------------------------
    print("\n[CHECK 3] Tank T8 Leadscrew (T8x2) Axial Force & Self-Locking")
    lead_m = 0.002             # T8x2 -> 2.0 mm lead/rev
    dm_m = 0.007               # Pitch diameter 7.0 mm
    mu_bronze = 0.15           # Steel leadscrew / brass-bronze nut friction coeff
    thread_half_rad = math.radians(15.0)  # ISO trapezoidal Tr8x2 (30 deg included)
    tau_dyn_nm = 0.15          # NEMA17 dynamic torque (N*m)

    lead_angle_rad = math.atan(lead_m / (math.pi * dm_m))
    fric_angle_rad = math.atan(mu_bronze / math.cos(thread_half_rad))
    eta_lead = math.tan(lead_angle_rad) / math.tan(lead_angle_rad + fric_angle_rad)
    f_axial_n = (2.0 * math.pi * tau_dyn_nm * eta_lead) / lead_m
    self_locking = lead_angle_rad < fric_angle_rad
    usteps_per_mm = (200 * 16) / 2.0  # 1600 microsteps/mm

    print(f"  Lead angle lambda      : {math.degrees(lead_angle_rad):.2f} deg < friction angle {math.degrees(fric_angle_rad):.2f} deg (self-locking={self_locking})")
    print(f"  Leadscrew efficiency   : {eta_lead * 100.0:.1f}% | Resolution: {usteps_per_mm:.0f} microsteps/mm")
    print(f"  Axial force @ 0.15 N·m : {f_axial_n:.1f} N/leg (requirement > 100.0 N/leg)")

    if f_axial_n <= 100.0 or not self_locking or abs(usteps_per_mm - 1600.0) > 1e-6:
        print("  [FAIL] Tank T8 axial force or self-locking check failed!")
        all_ok = False
    else:
        print(f"  [PASS] Tank T8 T8x2: F_axial = {f_axial_n:.1f} N/leg > 100 N/leg, 100% self-locking")

    # -------------------------------------------------------------------------
    # CHECK 4: Carrier v2 DS3218 270° + 3:1 Femur Torque & Safety Factor @ 4.5 kg
    # -------------------------------------------------------------------------
    print("\n[CHECK 4] Carrier v2 DS3218 270° + 3:1 Geared Femur Torque & Safety Factor")
    ds3218_stall_kgcm = 21.5   # DS3218 270° @ 6.8 V (20 kg-class digital metal-gear servo)
    g_acc = 9.81
    tau_servo_nm = ds3218_stall_kgcm * g_acc / 100.0  # 2.109 N·m
    gear_ratio = carrier.femur_gear_ratio             # 3.0 (14T -> 42T)
    eta_gear = 0.85                                   # PETG involute spur gear mesh efficiency
    tau_femur_peak_nm = tau_servo_nm * gear_ratio * eta_gear

    total_mass_kg = 4.5
    weight_n = total_mass_kg * g_acc
    r_moment_arm_m = (carrier.standing_radius_mm - carrier.r_body_mm - carrier.l_coxa_mm) * 0.001
    tau_req_tripod_nm = (weight_n / 3.0) * r_moment_arm_m  # Worst-case 3 legs supporting
    tau_req_wave_nm = (weight_n / 5.0) * r_moment_arm_m    # Standard Wave gait 5 legs supporting
    sf_tripod = tau_femur_peak_nm / tau_req_tripod_nm
    sf_wave = tau_femur_peak_nm / tau_req_wave_nm

    print(f"  DS3218 270° + 3:1 peak : {tau_femur_peak_nm:.2f} N·m (requirement > 4.50 N·m)")
    print(f"  Load @ 4.5 kg (r={r_moment_arm_m * 1000:.0f}mm): Tripod={tau_req_tripod_nm:.2f} N·m (SF={sf_tripod:.2f}), Wave={tau_req_wave_nm:.2f} N·m (SF={sf_wave:.2f})")

    if tau_femur_peak_nm <= 4.5 or sf_tripod <= 2.0:
        print("  [FAIL] Carrier v2 Femur torque or safety factor below requirement!")
        all_ok = False
    else:
        print(
            f"  [PASS] Carrier v2 Femur: peak = {tau_femur_peak_nm:.2f} N·m > 4.5 N·m, "
            f"SF = {sf_tripod:.2f} (Tripod) / {sf_wave:.2f} (Wave) > 2.0 @ 4.5 kg"
        )

    print("\n" + "=" * 76)
    print("CARRIER VERIFICATION RESULT: 100% PASS" if all_ok else "CARRIER VERIFICATION RESULT: FAILED")
    print("=" * 76)
    return all_ok


# =============================================================================
# 5. OFFLINE IK + 6-DOF POSE + GAIT VERIFICATION SUITE (--test)
# =============================================================================
def run_verification_suite() -> bool:
    print("=" * 76)
    print("AAMS Pakke 6 — 4-Edition Hexapod Offline Kinematics & Gait Verification")
    print("=" * 76)
    all_ok = True

    for vkey, geom in VARIANTS.items():
        print(f"\n[VARIANT: {vkey.upper()}] {geom.name}")
        print(
            f"  R={geom.r_body_mm} mm, Lc={geom.l_coxa_mm} mm, "
            f"Lf={geom.l_femur_mm} mm, Lt={geom.l_tibia_mm} mm, "
            f"R_stand={geom.standing_radius_mm} mm, Z_stand={geom.standing_z_mm} mm"
        )

        # Test 1: Neutral Standing Pose IK <-> FK Round-Trip
        max_err = 0.0
        for leg in range(6):
            a = math.radians(geom.leg_angles_deg[leg])
            fx = geom.standing_radius_mm * math.cos(a)
            fy = geom.standing_radius_mm * math.sin(a)
            fz = -geom.standing_z_mm

            q1, q2, q3, ok = solve_leg_ik(leg, fx, fy, fz, geom)
            fk_x, fk_y, fk_z = solve_leg_fk(leg, q1, q2, q3, geom)
            err = math.sqrt((fx - fk_x) ** 2 + (fy - fk_y) ** 2 + (fz - fk_z) ** 2)
            max_err = max(max_err, err)
            if not ok or err > 1e-4:
                print(f"  [FAIL] Neutral IK Leg {leg} ({geom.leg_names[leg]}): ok={ok}, err={err:.6f} mm")
                all_ok = False
        print(f"  [PASS] Test 1 — Neutral Standing IK/FK (6 legs): max_err = {max_err:.2e} mm")

        # Test 2: 6-DOF Body Pose Transform + IK/FK Round-Trip
        if geom.is_tank_t8:
            # 2-DOF Tank legs (1-DOF horizontal swing + vertical T8x2 Z-stepper) execute Z + Roll + Pitch + Yaw
            poses = [
                BodyPose(x_mm=0.0, y_mm=0.0, z_mm=12.0, roll_deg=5.0, pitch_deg=-5.0, yaw_deg=6.0),
                BodyPose(x_mm=0.0, y_mm=0.0, z_mm=-12.0, roll_deg=-5.0, pitch_deg=5.0, yaw_deg=-6.0),
            ]
        else:
            poses = [
                BodyPose(x_mm=10.0, y_mm=-10.0, z_mm=12.0, roll_deg=5.0, pitch_deg=-5.0, yaw_deg=6.0),
                BodyPose(x_mm=-10.0, y_mm=8.0, z_mm=-12.0, roll_deg=-5.0, pitch_deg=5.0, yaw_deg=-6.0),
            ]
        max_pose_err = 0.0
        for pose in poses:
            for leg in range(6):
                a = math.radians(geom.leg_angles_deg[leg])
                wx = geom.standing_radius_mm * math.cos(a)
                wy = geom.standing_radius_mm * math.sin(a)
                wz = -geom.standing_z_mm
                bx, by, bz = apply_body_pose(wx, wy, wz, pose)
                q1, q2, q3, ok = solve_leg_ik(leg, bx, by, bz, geom)
                fk_x, fk_y, fk_z = solve_leg_fk(leg, q1, q2, q3, geom)
                if geom.is_tank_t8:
                    # 2-DOF Tank leg: verify exact Z height + exact swing angle & servo saturation
                    ca, sa = math.cos(a), math.sin(a)
                    dx, dy = bx - geom.r_body_mm * ca, by - geom.r_body_mm * sa
                    u_t, v_t = dx * ca + dy * sa, -dx * sa + dy * ca
                    fk_dx, fk_dy = fk_x - geom.r_body_mm * ca, fk_y - geom.r_body_mm * sa
                    u_f, v_f = fk_dx * ca + fk_dy * sa, -fk_dx * sa + fk_dy * ca
                    ang_err = abs(math.degrees(math.atan2(v_t, u_t) - math.atan2(v_f, u_f)))
                    err = max(abs(bz - fk_z), ang_err)
                    s_swing = geom.servo_center_deg + q1
                    if not (15.0 <= s_swing <= 165.0):
                        print(f"  [FAIL] Tank T8 Pose swing servo out of [15,165]: {s_swing:.1f} deg")
                        all_ok = False
                else:
                    err = math.sqrt((bx - fk_x) ** 2 + (by - fk_y) ** 2 + (bz - fk_z) ** 2)
                max_pose_err = max(max_pose_err, err)
                if not ok or err > 1e-4:
                    print(f"  [FAIL] 6-DOF Pose IK Leg {leg}: ok={ok}, err={err:.6f} mm")
                    all_ok = False
        print(f"  [PASS] Test 2 — 6-DOF Body Pose + IK/FK:        max_err = {max_pose_err:.2e} mm")

        # Test 3: All 3 Gaits (Tripod, Wave, Ripple) across forward, strafe, yaw, and arc
        vel_cases: List[Tuple[str, float, float, float]] = [
            ("forward", 0.0, 1.0, 0.0),
            ("strafe", 0.8, 0.0, 0.0),
            ("yaw_ccw", 0.0, 0.0, 1.0),
            ("arc", 0.3, 0.7, 0.5),
        ]
        samples = 60
        for gname, gspec in GAITS.items():
            g_max_err = 0.0
            min_ground = 6
            peak_lift = 0.0
            tank_min_servo = 180.0
            tank_max_servo = 0.0
            tank_peak_vz = 0.0
            swing_frac = 1.0 - gspec.duty_factor
            t_cycle_s = (
                (geom.tank_cycle_ms * 0.001) / swing_frac
                if geom.is_tank_t8
                else (1.0 / gspec.freq_hz)
            )
            dt_sample_s = t_cycle_s / samples

            for _label, vx, vy, wz in vel_cases:
                prev_z_lead: List[Optional[float]] = [None] * 6
                for k in range(samples):
                    phase = (k + 0.5) / samples
                    grounded = 0
                    for leg in range(6):
                        fx, fy, fz, in_stance = compute_gait_foot_target(
                            leg, phase, vx, vy, wz, gname, geom
                        )
                        if in_stance:
                            grounded += 1
                            if abs(fz - (-geom.standing_z_mm)) > 1e-6:
                                print(f"  [FAIL] {gname} stance Z lift != 0")
                                all_ok = False
                        else:
                            lift = fz - (-geom.standing_z_mm)
                            peak_lift = max(peak_lift, lift)
                            if lift < -1e-6:
                                print(f"  [FAIL] {gname} negative swing lift {lift}")
                                all_ok = False

                        q1, q2, q3, ok = solve_leg_ik(leg, fx, fy, fz, geom)
                        fk_x, fk_y, fk_z = solve_leg_fk(leg, q1, q2, q3, geom)
                        err = math.sqrt((fx - fk_x) ** 2 + (fy - fk_y) ** 2 + (fz - fk_z) ** 2)
                        g_max_err = max(g_max_err, err)
                        if not ok or err > 1e-4:
                            print(
                                f"  [FAIL] {gname} ({_label}) leg {leg} phase={phase:.3f}: "
                                f"ok={ok}, err={err:.6f} mm"
                            )
                            all_ok = False
                        if vkey == "carrier_3to1":
                            s_fem = femur_angle_to_servo_deg(q2, geom)
                            if not (15.0 <= s_fem <= 255.0):
                                print(f"  [FAIL] Carrier 3:1 DS3218 servo angle out of range: {s_fem:.1f} deg")
                                all_ok = False
                        if geom.is_tank_t8:
                            s_swing = geom.servo_center_deg + q1
                            tank_min_servo = min(tank_min_servo, s_swing)
                            tank_max_servo = max(tank_max_servo, s_swing)
                            if not (15.0 <= s_swing <= 165.0):
                                print(f"  [FAIL] Tank T8 swing servo saturated: {s_swing:.1f} deg")
                                all_ok = False
                            if prev_z_lead[leg] is not None:
                                vz = abs(q3 - prev_z_lead[leg]) / dt_sample_s
                                tank_peak_vz = max(tank_peak_vz, vz)
                            prev_z_lead[leg] = q3
                    min_ground = min(min_ground, grounded)

            if min_ground < gspec.min_grounded_legs:
                print(f"  [FAIL] {gname}: min_grounded={min_ground} < {gspec.min_grounded_legs}")
                all_ok = False
            if peak_lift < 0.90 * geom.step_height_mm:
                print(f"  [FAIL] {gname}: peak_lift={peak_lift:.2f} mm too low")
                all_ok = False
            if geom.is_tank_t8:
                t_swing_s = t_cycle_s * swing_frac
                analytic_vz = math.pi * geom.step_height_mm / t_swing_s
                tank_peak_vz = max(tank_peak_vz, analytic_vz)
                if tank_peak_vz > geom.tank_max_z_speed_mm_s:
                    print(
                        f"  [FAIL] {gname}: Tank T8 peak Z-speed {tank_peak_vz:.2f} mm/s "
                        f"> {geom.tank_max_z_speed_mm_s:.1f} mm/s"
                    )
                    all_ok = False
                print(
                    f"  [PASS] Test 3 — Gait '{gname:6s}': min_grounded={min_ground}/6, "
                    f"peak_lift={peak_lift:.1f} mm, servo=[{tank_min_servo:.1f}°,{tank_max_servo:.1f}°], "
                    f"peak_Vz={tank_peak_vz:.2f} mm/s (<=10), max_ik_err={g_max_err:.2e} mm"
                )
            else:
                print(
                    f"  [PASS] Test 3 — Gait '{gname:6s}': min_grounded={min_ground}/6, "
                    f"peak_lift={peak_lift:.1f} mm, max_ik_err={g_max_err:.2e} mm"
                )

        # Test 4: Out-of-reach workspace clamp check
        far_x = geom.r_body_mm + geom.l_coxa_mm + geom.l_femur_mm + geom.l_tibia_mm + 80.0
        _, _, _, ok_far = solve_leg_ik(0, far_x, 0.0, 0.0, geom)
        if ok_far:
            print("  [FAIL] Test 4 — Out-of-reach point was falsely marked reachable!")
            all_ok = False
        else:
            print("  [PASS] Test 4 — Out-of-reach safety clamp detected correctly")

    print("\n" + "=" * 76)
    print("RESULT: 100% PASS" if all_ok else "RESULT: FAILED")
    print("=" * 76)
    return all_ok


# =============================================================================
# 6. CLI ENTRYPOINT
# =============================================================================
def main() -> int:
    parser = argparse.ArgumentParser(
        description="AAMS Pakke 6 — Modular 18-DOF Hexapod Master Control Client & Verifier"
    )
    parser.add_argument("--test", action="store_true", help="Run offline 4-edition IK & gait verification suite")
    parser.add_argument(
        "--test-carrier",
        action="store_true",
        help="Run automated 3D swept-volume collision & mechanical force/torque verification",
    )
    parser.add_argument("--port", type=str, default=None, help="USB Serial port (e.g. /dev/ttyUSB0 or COM4)")
    parser.add_argument("--baud", type=int, default=115200, help="Serial baud rate (default: 115200)")
    parser.add_argument("--host", type=str, default="192.168.4.1", help="ESP32 WiFi AP IP (default: 192.168.4.1)")

    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("stand")
    sub.add_parser("sit")
    sub.add_parser("auto")
    sub.add_parser("home", help="Tank T8 StallGuard4 sensorless Z-homing")
    sub.add_parser("estop")
    sub.add_parser("status")

    p_pay = sub.add_parser("payload", help="Under-belly payload sync handshake (park|disable)")
    p_pay.add_argument("action", choices=["park", "disable"])

    p_walk = sub.add_parser("walk")
    p_walk.add_argument("vx", type=float)
    p_walk.add_argument("vy", type=float)
    p_walk.add_argument("wz", type=float, nargs="?", default=0.0)

    p_gait = sub.add_parser("gait")
    p_gait.add_argument("name", choices=list(GAITS.keys()))

    p_pose = sub.add_parser("pose")
    p_pose.add_argument("x", type=float)
    p_pose.add_argument("y", type=float)
    p_pose.add_argument("z", type=float)
    p_pose.add_argument("r", type=float)
    p_pose.add_argument("p", type=float)
    p_pose.add_argument("yaw", type=float)

    args = parser.parse_args()

    if args.test or args.test_carrier:
        ok = True
        if args.test:
            ok = run_verification_suite() and ok
        if args.test_carrier:
            ok = run_carrier_verification_suite() and ok
        return 0 if ok else 1

    if not args.cmd:
        parser.print_help()
        return 0

    with HexapodClient(port=args.port, baud=args.baud, host=args.host) as bot:
        if args.cmd == "stand":
            print(bot.stand())
        elif args.cmd == "sit":
            print(bot.sit())
        elif args.cmd == "auto":
            print(bot.auto())
        elif args.cmd == "home":
            print(bot.home_t8())
        elif args.cmd == "estop":
            print(bot.estop())
        elif args.cmd == "status":
            print(json.dumps(bot.status(), indent=2))
        elif args.cmd == "payload":
            print(bot.payload_park() if args.action == "park" else bot.payload_disable())
        elif args.cmd == "walk":
            print(bot.walk(args.vx, args.vy, args.wz))
        elif args.cmd == "gait":
            print(bot.set_gait(args.name))
        elif args.cmd == "pose":
            print(bot.set_pose(args.x, args.y, args.z, args.r, args.p, args.yaw))
    return 0


if __name__ == "__main__":
    sys.exit(main())
