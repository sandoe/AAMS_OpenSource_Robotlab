#!/usr/bin/env python3
"""
AAMS Pakke 6 — 18-DOF Hexapod Robot Master Control Client & Kinematics Engine.

Supports both hardware variants from hexapod_params.yaml:
  - mini  : Kompakt Lab-Hexapod (18x MG90S)  -> R=68,  Lc=32, Lf=62, Lt=95  mm
  - heavy : Stor Heavy Hexapod  (18x MG996R) -> R=105, Lc=48, Lf=96, Lt=148 mm

Transport:
  - USB Serial (115200 baud, pyserial)
  - WiFi AP HTTP API (http://192.168.4.1/api/cmd & /api/status, stdlib urllib)

Run offline IK + gait verification suite:
  python3 hexapod_master.py --test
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
# 1. GEOMETRY & GAIT DEFINITIONS (SSOT MATCHING hexapod_params.yaml & ESP32)
# =============================================================================
LEG_ANGLES_DEG: Tuple[float, ...] = (45.0, 0.0, -45.0, 135.0, 180.0, -135.0)
LEG_NAMES: Tuple[str, ...] = ("FR", "MR", "RR", "FL", "ML", "RL")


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
# 2. 6-DOF BODY POSE & 3-DOF ANALYTICAL LEG IK / FK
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
    Exact 3-DOF analytical Inverse Kinematics for leg `leg_idx` (0..5).
    Input:  (fx, fy, fz) foot target in BODY frame (mm).
    Output: (coxa_deg, femur_deg, tibia_deg, reachable).
    """
    if not (0 <= leg_idx < 6):
        raise ValueError(f"leg_idx must be in 0..5, got {leg_idx}")

    alpha = math.radians(LEG_ANGLES_DEG[leg_idx])
    ca, sa = math.cos(alpha), math.sin(alpha)

    # Vector from hip mount to foot in body frame
    dx = fx - geom.r_body_mm * ca
    dy = fy - geom.r_body_mm * sa
    dz = fz

    # Rotate into leg-local frame (u = radial outward, v = tangential CCW, w = up)
    u = dx * ca + dy * sa
    v = -dx * sa + dy * ca
    w = dz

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
    coxa_deg: float,
    femur_deg: float,
    tibia_deg: float,
    geom: HexapodGeometry = VARIANTS["mini"],
) -> Tuple[float, float, float]:
    """Exact 3-DOF Forward Kinematics returning (fx, fy, fz) in BODY frame (mm)."""
    alpha = math.radians(LEG_ANGLES_DEG[leg_idx])
    ca, sa = math.cos(alpha), math.sin(alpha)

    c = math.radians(coxa_deg)
    f = math.radians(femur_deg)
    t = math.radians(tibia_deg)

    r_foot = geom.l_coxa_mm + geom.l_femur_mm * math.cos(f) + geom.l_tibia_mm * math.cos(f + t)
    z_foot = geom.l_femur_mm * math.sin(f) + geom.l_tibia_mm * math.sin(f + t)

    u = r_foot * math.cos(c)
    v = r_foot * math.sin(c)

    fx = geom.r_body_mm * ca + u * ca - v * sa
    fy = geom.r_body_mm * sa + u * sa + v * ca
    fz = z_foot
    return (fx, fy, fz)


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
    alpha = math.radians(LEG_ANGLES_DEG[leg_idx])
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

    return (fx0 + dx_lin + dx_rot, fy0 + dy_lin + dy_rot, fz0 + z_lift, in_stance)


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
# 4. OFFLINE IK + 6-DOF POSE + GAIT VERIFICATION SUITE (--test)
# =============================================================================
def run_verification_suite() -> bool:
    print("=" * 72)
    print("AAMS Pakke 6 — 18-DOF Hexapod Offline Kinematics & Gait Verification")
    print("=" * 72)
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
            a = math.radians(LEG_ANGLES_DEG[leg])
            fx = geom.standing_radius_mm * math.cos(a)
            fy = geom.standing_radius_mm * math.sin(a)
            fz = -geom.standing_z_mm

            c, f, t, ok = solve_leg_ik(leg, fx, fy, fz, geom)
            fk_x, fk_y, fk_z = solve_leg_fk(leg, c, f, t, geom)
            err = math.sqrt((fx - fk_x) ** 2 + (fy - fk_y) ** 2 + (fz - fk_z) ** 2)
            max_err = max(max_err, err)
            if not ok or err > 1e-4:
                print(f"  [FAIL] Neutral IK Leg {leg} ({LEG_NAMES[leg]}): ok={ok}, err={err:.6f} mm")
                all_ok = False
        print(f"  [PASS] Test 1 — Neutral Standing IK/FK (6 legs): max_err = {max_err:.2e} mm")

        # Test 2: 6-DOF Body Pose Transform + IK/FK Round-Trip
        poses = [
            BodyPose(x_mm=10.0, y_mm=-10.0, z_mm=12.0, roll_deg=8.0, pitch_deg=-8.0, yaw_deg=10.0),
            BodyPose(x_mm=-12.0, y_mm=8.0, z_mm=-15.0, roll_deg=-10.0, pitch_deg=10.0, yaw_deg=-10.0),
        ]
        max_pose_err = 0.0
        for pose in poses:
            for leg in range(6):
                a = math.radians(LEG_ANGLES_DEG[leg])
                wx = geom.standing_radius_mm * math.cos(a)
                wy = geom.standing_radius_mm * math.sin(a)
                wz = -geom.standing_z_mm
                bx, by, bz = apply_body_pose(wx, wy, wz, pose)
                c, f, t, ok = solve_leg_ik(leg, bx, by, bz, geom)
                fk_x, fk_y, fk_z = solve_leg_fk(leg, c, f, t, geom)
                err = math.sqrt((bx - fk_x) ** 2 + (by - fk_y) ** 2 + (bz - fk_z) ** 2)
                max_pose_err = max(max_pose_err, err)
                if not ok or err > 1e-4:
                    print(f"  [FAIL] 6-DOF Pose IK Leg {leg}: ok={ok}, err={err:.6f} mm")
                    all_ok = False
        print(f"  [PASS] Test 2 — 6-DOF Body Pose + IK/FK:        max_err = {max_pose_err:.2e} mm")

        # Test 3: All 3 Gaits (Tripod, Wave, Ripple) across forward, strafe, and yaw turn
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
            for _label, vx, vy, wz in vel_cases:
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

                        c, f, t, ok = solve_leg_ik(leg, fx, fy, fz, geom)
                        fk_x, fk_y, fk_z = solve_leg_fk(leg, c, f, t, geom)
                        err = math.sqrt((fx - fk_x) ** 2 + (fy - fk_y) ** 2 + (fz - fk_z) ** 2)
                        g_max_err = max(g_max_err, err)
                        if not ok or err > 1e-4:
                            print(
                                f"  [FAIL] {gname} ({_label}) leg {leg} phase={phase:.3f}: "
                                f"ok={ok}, err={err:.6f} mm"
                            )
                            all_ok = False
                    min_ground = min(min_ground, grounded)

            if min_ground < gspec.min_grounded_legs:
                print(
                    f"  [FAIL] {gname}: min_grounded={min_ground} < {gspec.min_grounded_legs}"
                )
                all_ok = False
            if peak_lift < 0.90 * geom.step_height_mm:
                print(f"  [FAIL] {gname}: peak_lift={peak_lift:.2f} mm too low")
                all_ok = False
            print(
                f"  [PASS] Test 3 — Gait '{gname:6s}': min_grounded={min_ground}/6, "
                f"peak_lift={peak_lift:.1f} mm, max_ik_err={g_max_err:.2e} mm"
            )

        # Test 4: Out-of-reach workspace clamp check
        far_x = geom.r_body_mm + geom.l_coxa_mm + geom.l_femur_mm + geom.l_tibia_mm + 80.0
        _, _, _, ok_far = solve_leg_ik(1, far_x, 0.0, 0.0, geom)
        if ok_far:
            print("  [FAIL] Test 4 — Out-of-reach point was falsely marked reachable!")
            all_ok = False
        else:
            print("  [PASS] Test 4 — Out-of-reach safety clamp detected correctly")

    print("\n" + "=" * 72)
    print("RESULT: 100% PASS" if all_ok else "RESULT: FAILED")
    print("=" * 72)
    return all_ok


# =============================================================================
# 5. CLI ENTRYPOINT
# =============================================================================
def main() -> int:
    parser = argparse.ArgumentParser(
        description="AAMS Pakke 6 — 18-DOF Hexapod Robot Master Control Client"
    )
    parser.add_argument("--test", action="store_true", help="Run offline IK & gait verification suite")
    parser.add_argument("--port", type=str, default=None, help="USB Serial port (e.g. /dev/ttyUSB0 or COM4)")
    parser.add_argument("--baud", type=int, default=115200, help="Serial baud rate (default: 115200)")
    parser.add_argument("--host", type=str, default="192.168.4.1", help="ESP32 WiFi AP IP (default: 192.168.4.1)")

    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("stand")
    sub.add_parser("sit")
    sub.add_parser("auto")
    sub.add_parser("estop")
    sub.add_parser("status")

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

    if args.test:
        return 0 if run_verification_suite() else 1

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
        elif args.cmd == "estop":
            print(bot.estop())
        elif args.cmd == "status":
            print(json.dumps(bot.status(), indent=2))
        elif args.cmd == "walk":
            print(bot.walk(args.vx, args.vy, args.wz))
        elif args.cmd == "gait":
            print(bot.set_gait(args.name))
        elif args.cmd == "pose":
            print(bot.set_pose(args.x, args.y, args.z, args.r, args.p, args.yaw))
    return 0


if __name__ == "__main__":
    sys.exit(main())
