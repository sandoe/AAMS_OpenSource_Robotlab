#!/usr/bin/env python3
"""
AAMS Pakke 7 — 6-DOF Stewart Platform (Industriel Hexapod, Rev A)
Production Python Control Client & Exact Closed-Form 6-DOF IK Solver.

Supports:
  - 6-RUS (Rotary Servo, L_crank=30 mm, L_rod=148 mm)
  - 6-UPS (Linear Actuators, 130..195 mm stroke)
  - USB Serial CLI backend (pyserial)
  - Industrial Ethernet Modbus TCP backend (pymodbus, port 502)
  - Built-in `--test` verification suite (IK + FK geometric closure + rejection)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


# =============================================================================
# 1. GEOMETRY & KINEMATICS (matches stewart_params.yaml & ESP32 firmware)
# =============================================================================
@dataclass(frozen=True)
class StewartGeometry:
    base_radius_mm: float = 92.0
    platform_radius_mm: float = 72.0
    base_pair_half_angle_deg: float = 11.0
    platform_pair_half_angle_deg: float = 14.0
    neutral_height_mm: float = 155.0

    max_xy_mm: float = 32.0
    max_z_offset_mm: float = 30.0
    max_tilt_deg: float = 20.0
    max_yaw_deg: float = 28.0

    rus_crank_length_mm: float = 30.0
    rus_rod_length_mm: float = 148.0
    rus_min_crank_deg: float = -65.0
    rus_max_crank_deg: float = 65.0
    rus_singularity_ratio_max: float = 0.985

    ups_min_length_mm: float = 130.0
    ups_max_length_mm: float = 195.0

    base_angles_deg: Tuple[float, ...] = (-11.0, 11.0, 109.0, 131.0, 229.0, 251.0)
    plat_angles_deg: Tuple[float, ...] = (-46.0, 46.0, 74.0, 166.0, 194.0, 286.0)
    servo_beta_deg: Tuple[float, ...] = (-90.0, 90.0, 30.0, 210.0, 150.0, 330.0)
    servo_dir: Tuple[float, ...] = (-1.0, 1.0, -1.0, 1.0, -1.0, 1.0)


@dataclass
class StewartIKSolution:
    valid: bool
    mode: str
    error: str = ""
    strut_lengths_mm: List[float] = field(default_factory=list)
    crank_angles_deg: List[float] = field(default_factory=list)
    servo_angles_deg: List[float] = field(default_factory=list)
    max_fk_error_mm: float = 0.0


def solve_stewart_ik(
    x: float,
    y: float,
    z: float,
    roll_deg: float,
    pitch_deg: float,
    yaw_deg: float,
    mode: str = "6-RUS",
    geom: StewartGeometry = StewartGeometry(),
) -> StewartIKSolution:
    """
    Exact closed-form 6-DOF Stewart Platform Inverse Kinematics.

    Parameters
    ----------
    x, y : float
        Horizontal surge/sway translation in mm.
    z : float
        Vertical heave offset in mm relative to geom.neutral_height_mm (155 mm).
    roll_deg, pitch_deg, yaw_deg : float
        ZYX Tait-Bryan Euler orientation angles in degrees.
    mode : str
        "6-RUS" (rotary servo + crank + rod) or "6-UPS" (linear actuator).
    """
    mode_u = mode.upper()
    if mode_u not in ("6-RUS", "6-UPS"):
        return StewartIKSolution(False, mode_u, f"Unknown mode: {mode}")

    # 1. Cartesian workspace envelope check
    if (
        abs(x) > geom.max_xy_mm
        or abs(y) > geom.max_xy_mm
        or abs(z) > geom.max_z_offset_mm
        or abs(roll_deg) > geom.max_tilt_deg
        or abs(pitch_deg) > geom.max_tilt_deg
        or abs(yaw_deg) > geom.max_yaw_deg
    ):
        return StewartIKSolution(False, mode_u, "Pose exceeds Cartesian workspace limits")

    # 2. Rotation Matrix R = Rz(yaw) * Ry(pitch) * Rx(roll)
    phi = math.radians(roll_deg)
    theta = math.radians(pitch_deg)
    psi = math.radians(yaw_deg)

    c_phi, s_phi = math.cos(phi), math.sin(phi)
    c_th, s_th = math.cos(theta), math.sin(theta)
    c_psi, s_psi = math.cos(psi), math.sin(psi)

    r00 = c_psi * c_th
    r01 = c_psi * s_th * s_phi - s_psi * c_phi
    r10 = s_psi * c_th
    r11 = s_psi * s_th * s_phi + c_psi * c_phi
    r20 = -s_th
    r21 = c_th * s_phi

    z_abs = geom.neutral_height_mm + z
    a = geom.rus_crank_length_mm
    s = geom.rus_rod_length_mm
    rod_sq_minus_crank_sq = s * s - a * a

    strut_lengths: List[float] = []
    crank_angles: List[float] = []
    servo_angles: List[float] = []
    max_fk_err = 0.0

    for i in range(6):
        b_rad = math.radians(geom.base_angles_deg[i])
        p_rad = math.radians(geom.plat_angles_deg[i])
        beta_rad = math.radians(geom.servo_beta_deg[i])

        bx = geom.base_radius_mm * math.cos(b_rad)
        by = geom.base_radius_mm * math.sin(b_rad)

        px = geom.platform_radius_mm * math.cos(p_rad)
        py = geom.platform_radius_mm * math.sin(p_rad)

        qx = x + (r00 * px + r01 * py)
        qy = y + (r10 * px + r11 * py)
        qz = z_abs + (r20 * px + r21 * py)

        lx = qx - bx
        ly = qy - by
        lz = qz

        len_sq = lx * lx + ly * ly + lz * lz
        length = math.sqrt(len_sq)
        strut_lengths.append(length)

        if mode_u == "6-UPS":
            if length < geom.ups_min_length_mm or length > geom.ups_max_length_mm:
                return StewartIKSolution(
                    False,
                    mode_u,
                    f"Leg {i + 1} strut length {length:.2f} mm outside "
                    f"[{geom.ups_min_length_mm}, {geom.ups_max_length_mm}] mm",
                    strut_lengths_mm=strut_lengths,
                )
            crank_angles.append(0.0)
            norm = (length - geom.ups_min_length_mm) / (
                geom.ups_max_length_mm - geom.ups_min_length_mm
            )
            servo_angles.append(max(0.0, min(180.0, norm * 180.0)))
        else:
            cb, sb = math.cos(beta_rad), math.sin(beta_rad)
            e = 2.0 * a * lz
            f = 2.0 * a * (lx * cb + ly * sb)
            g = len_sq - rod_sq_minus_crank_sq

            denom = math.hypot(e, f)
            if denom < 1e-6:
                return StewartIKSolution(
                    False, mode_u, f"Leg {i + 1} degenerate singularity"
                )
            ratio = g / denom
            if abs(ratio) > geom.rus_singularity_ratio_max:
                return StewartIKSolution(
                    False,
                    mode_u,
                    f"Leg {i + 1} crank-rod singularity / out of reach (ratio={ratio:.4f})",
                    strut_lengths_mm=strut_lengths,
                )

            alpha_rad = math.asin(ratio) - math.atan2(f, e)
            alpha_deg = math.degrees(alpha_rad)

            if alpha_deg < geom.rus_min_crank_deg or alpha_deg > geom.rus_max_crank_deg:
                return StewartIKSolution(
                    False,
                    mode_u,
                    f"Leg {i + 1} crank angle {alpha_deg:.2f} deg outside "
                    f"[{geom.rus_min_crank_deg}, {geom.rus_max_crank_deg}] deg",
                    strut_lengths_mm=strut_lengths,
                )

            # Verify exact geometric closure: ||L_i - h_i(alpha_i)|| == L_rod
            hx = a * math.cos(alpha_rad) * cb
            hy = a * math.cos(alpha_rad) * sb
            hz = a * math.sin(alpha_rad)
            rod_check = math.sqrt((lx - hx) ** 2 + (ly - hy) ** 2 + (lz - hz) ** 2)
            max_fk_err = max(max_fk_err, abs(rod_check - s))

            crank_angles.append(alpha_deg)
            servo_cmd = 90.0 + geom.servo_dir[i] * alpha_deg
            servo_angles.append(max(10.0, min(170.0, servo_cmd)))

    return StewartIKSolution(
        valid=True,
        mode=mode_u,
        strut_lengths_mm=strut_lengths,
        crank_angles_deg=crank_angles,
        servo_angles_deg=servo_angles,
        max_fk_error_mm=max_fk_err,
    )


# =============================================================================
# 2. MODBUS TCP REGISTER MAP & SERIAL/MODBUS CLIENT
# =============================================================================
HR_CMD_MODE = 0      # 40001
HR_X = 1             # 40002 (0.1 mm, int16)
HR_Y = 2             # 40003 (0.1 mm, int16)
HR_Z = 3             # 40004 (0.1 mm, int16)
HR_ROLL = 4          # 40005 (0.1 deg, int16)
HR_PITCH = 5         # 40006 (0.1 deg, int16)
HR_YAW = 6           # 40007 (0.1 deg, int16)
HR_WAVE_COMP_EN = 7  # 40008 (0/1)
HR_STATUS_FLAGS = 8  # 40009 (bitmask)
HR_ERROR_CODE = 9    # 40010


def _to_u16(val_scaled: float) -> int:
    ival = int(round(val_scaled))
    if ival < -32768 or ival > 32767:
        raise ValueError(f"Register value {ival} out of int16 range")
    return ival & 0xFFFF


def _from_u16(raw: int) -> int:
    return raw - 65536 if raw >= 32768 else raw


class StewartClient:
    """Unified USB Serial & Ethernet Modbus TCP client for AAMS Pakke 7."""

    def __init__(
        self,
        transport: str = "serial",
        port: str = "/dev/ttyUSB0",
        baudrate: int = 115200,
        host: str = "192.168.1.107",
        modbus_port: int = 502,
        mode: str = "6-RUS",
        timeout: float = 2.0,
    ) -> None:
        self.transport = transport.lower()
        self.port = port
        self.baudrate = baudrate
        self.host = host
        self.modbus_port = modbus_port
        self.mode = mode.upper()
        self.timeout = timeout
        self._ser = None
        self._mb = None

    def connect(self) -> None:
        if self.transport == "serial":
            import serial  # type: ignore

            self._ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
            time.sleep(0.2)
            self._ser.reset_input_buffer()
        elif self.transport == "modbus":
            from pymodbus.client import ModbusTcpClient  # type: ignore

            self._mb = ModbusTcpClient(
                host=self.host, port=self.modbus_port, timeout=self.timeout
            )
            if not self._mb.connect():
                raise ConnectionError(
                    f"Could not connect to Modbus TCP {self.host}:{self.modbus_port}"
                )
        else:
            raise ValueError(f"Unsupported transport: {self.transport}")

    def close(self) -> None:
        if self._ser is not None:
            self._ser.close()
            self._ser = None
        if self._mb is not None:
            self._mb.close()
            self._mb = None

    def __enter__(self) -> "StewartClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _serial_cmd(self, cmd: str) -> str:
        assert self._ser is not None, "Serial client not connected"
        self._ser.write((cmd.strip() + "\n").encode("ascii"))
        self._ser.flush()
        return self._ser.readline().decode("utf-8", errors="replace").strip()

    def set_pose(
        self,
        x: float,
        y: float,
        z: float,
        roll: float,
        pitch: float,
        yaw: float,
        validate_local: bool = True,
    ) -> StewartIKSolution:
        sol = solve_stewart_ik(x, y, z, roll, pitch, yaw, mode=self.mode)
        if validate_local and not sol.valid:
            raise ValueError(f"Local IK rejected pose: {sol.error}")

        if self.transport == "serial":
            reply = self._serial_cmd(
                f"POSE {x:.2f} {y:.2f} {z:.2f} {roll:.2f} {pitch:.2f} {yaw:.2f}"
            )
            if not reply.startswith("OK"):
                raise RuntimeError(f"ESP32 rejected POSE: {reply}")
        else:
            assert self._mb is not None, "Modbus client not connected"
            regs = [
                1,  # CMD_MODE = 1 (POSE)
                _to_u16(x * 10.0),
                _to_u16(y * 10.0),
                _to_u16(z * 10.0),
                _to_u16(roll * 10.0),
                _to_u16(pitch * 10.0),
                _to_u16(yaw * 10.0),
            ]
            resp = self._mb.write_registers(address=HR_CMD_MODE, values=regs)
            if resp.isError():
                raise RuntimeError(f"Modbus write_registers error: {resp}")
        return sol

    def home(self) -> None:
        if self.transport == "serial":
            self._serial_cmd("HOME")
        else:
            assert self._mb is not None
            self._mb.write_register(address=HR_CMD_MODE, value=2)

    def set_wave_comp(self, enabled: bool) -> None:
        if self.transport == "serial":
            self._serial_cmd("WAVE ON" if enabled else "WAVE OFF")
        else:
            assert self._mb is not None
            self._mb.write_register(address=HR_WAVE_COMP_EN, value=1 if enabled else 0)

    def start_demo(self) -> None:
        if self.transport == "serial":
            self._serial_cmd("DEMO")
        else:
            assert self._mb is not None
            self._mb.write_register(address=HR_CMD_MODE, value=3)

    def estop(self) -> None:
        if self.transport == "serial":
            self._serial_cmd("ESTOP")
        else:
            raise NotImplementedError("Use physical NC E-STOP or Serial CLI for E-STOP")

    def reset_estop(self) -> None:
        if self.transport == "serial":
            self._serial_cmd("RESET")
        else:
            assert self._mb is not None
            self._mb.write_register(address=HR_CMD_MODE, value=99)

    def get_status(self) -> dict:
        if self.transport == "serial":
            raw = self._serial_cmd("STATUS")
            return json.loads(raw)
        assert self._mb is not None
        resp = self._mb.read_holding_registers(address=0, count=10)
        if resp.isError():
            raise RuntimeError(f"Modbus read error: {resp}")
        r = resp.registers
        flags = r[HR_STATUS_FLAGS]
        return {
            "mode": "6-UPS" if (flags & (1 << 6)) else "6-RUS",
            "ready": bool(flags & (1 << 0)),
            "ik_valid": bool(flags & (1 << 1)),
            "wave": bool(flags & (1 << 2)),
            "demo": bool(flags & (1 << 3)),
            "estop": bool(flags & (1 << 4)),
            "imu_ok": bool(flags & (1 << 5)),
            "ik_err": r[HR_ERROR_CODE],
            "pose": [
                _from_u16(r[HR_X]) / 10.0,
                _from_u16(r[HR_Y]) / 10.0,
                _from_u16(r[HR_Z]) / 10.0,
                _from_u16(r[HR_ROLL]) / 10.0,
                _from_u16(r[HR_PITCH]) / 10.0,
                _from_u16(r[HR_YAW]) / 10.0,
            ],
        }


# =============================================================================
# 3. SELF-VERIFICATION TEST SUITE (--test)
# =============================================================================
def run_verification_suite() -> int:
    print("=== AAMS Pakke 7: 6-DOF Stewart Platform IK Verification Suite ===")
    tests_passed = 0
    tests_total = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal tests_passed, tests_total
        tests_total += 1
        status = "PASS" if cond else "FAIL"
        suffix = f" ({detail})" if detail else ""
        print(f"  [{status}] {name}{suffix}")
        if cond:
            tests_passed += 1

    # 1. Neutral pose (0,0,0,0,0,0) in 6-RUS & 6-UPS
    sol_rus = solve_stewart_ik(0, 0, 0, 0, 0, 0, mode="6-RUS")
    sol_ups = solve_stewart_ik(0, 0, 0, 0, 0, 0, mode="6-UPS")
    sym_len = max(sol_rus.strut_lengths_mm) - min(sol_rus.strut_lengths_mm)
    sym_crank = max(sol_rus.crank_angles_deg) - min(sol_rus.crank_angles_deg)
    check(
        "Neutral pose (6-RUS) valid & 6-fold symmetric",
        sol_rus.valid and sym_len < 1e-6 and sym_crank < 1e-6 and sol_rus.max_fk_error_mm < 1e-9,
        f"L={sol_rus.strut_lengths_mm[0]:.2f} mm, alpha={sol_rus.crank_angles_deg[0]:.2f} deg, "
        f"FK_err={sol_rus.max_fk_error_mm:.2e} mm",
    )
    check(
        "Neutral pose (6-UPS) valid & centered in [130..195] mm",
        sol_ups.valid and all(130.0 <= l <= 195.0 for l in sol_ups.strut_lengths_mm),
        f"L={sol_ups.strut_lengths_mm[0]:.2f} mm",
    )

    # 2. Pure heave Z
    heave_down = solve_stewart_ik(0, 0, -20.0, 0, 0, 0, mode="6-RUS")
    heave_up_rus = solve_stewart_ik(0, 0, 10.0, 0, 0, 0, mode="6-RUS")
    heave_up_ups = solve_stewart_ik(0, 0, 25.0, 0, 0, 0, mode="6-UPS")
    check(
        "Pure heave Z=-20 mm (6-RUS)",
        heave_down.valid
        and heave_down.crank_angles_deg[0] < sol_rus.crank_angles_deg[0]
        and heave_down.max_fk_error_mm < 1e-9,
        f"alpha={heave_down.crank_angles_deg[0]:.2f} deg",
    )
    check(
        "Pure heave Z=+10 mm (6-RUS)",
        heave_up_rus.valid
        and heave_up_rus.crank_angles_deg[0] > sol_rus.crank_angles_deg[0]
        and heave_up_rus.max_fk_error_mm < 1e-9,
        f"alpha={heave_up_rus.crank_angles_deg[0]:.2f} deg",
    )
    check(
        "Pure heave Z=+25 mm (6-UPS)",
        heave_up_ups.valid and heave_up_ups.strut_lengths_mm[0] > sol_ups.strut_lengths_mm[0],
        f"L={heave_up_ups.strut_lengths_mm[0]:.2f} mm",
    )

    # 3. Pure Pitch, Roll, Yaw (6-RUS + FK closure)
    for label, pose in [
        ("Pure Pitch +10 deg", (0, 0, -5, 0, 10, 0)),
        ("Pure Pitch -10 deg", (0, 0, -5, 0, -10, 0)),
        ("Pure Roll  +10 deg", (0, 0, -5, 10, 0, 0)),
        ("Pure Roll  -10 deg", (0, 0, -5, -10, 0, 0)),
        ("Pure Yaw   +15 deg", (0, 0, -5, 0, 0, 15)),
        ("Pure Yaw   -15 deg", (0, 0, -5, 0, 0, -15)),
    ]:
        s_rus = solve_stewart_ik(*pose, mode="6-RUS")
        s_ups = solve_stewart_ik(*pose, mode="6-UPS")
        check(
            f"{label} (6-RUS & 6-UPS)",
            s_rus.valid and s_ups.valid and s_rus.max_fk_error_mm < 1e-9,
            f"alpha=[{min(s_rus.crank_angles_deg):.1f}..{max(s_rus.crank_angles_deg):.1f}] deg, "
            f"L=[{min(s_ups.strut_lengths_mm):.1f}..{max(s_ups.strut_lengths_mm):.1f}] mm",
        )

    # 4. Combined 6-DOF pose
    combo_rus = solve_stewart_ik(10.0, -8.0, -8.0, 6.0, -7.0, 10.0, mode="6-RUS")
    combo_ups = solve_stewart_ik(10.0, -8.0, -8.0, 6.0, -7.0, 10.0, mode="6-UPS")
    check(
        "Combined 6-DOF pose (x=10, y=-8, z=-8, r=6, p=-7, yw=10)",
        combo_rus.valid and combo_ups.valid and combo_rus.max_fk_error_mm < 1e-9,
        f"FK_err={combo_rus.max_fk_error_mm:.2e} mm",
    )

    # 5. Out-of-range & singularity rejection
    oor_cases = [
        ("Reject XY out-of-range (x=50 mm)", (50, 0, 0, 0, 0, 0), "6-RUS"),
        ("Reject Z out-of-range (z=45 mm)", (0, 0, 45, 0, 0, 0), "6-UPS"),
        ("Reject Tilt out-of-range (roll=25 deg)", (0, 0, 0, 25, 0, 0), "6-RUS"),
        ("Reject Yaw out-of-range (yaw=35 deg)", (0, 0, 0, 0, 0, 35), "6-UPS"),
        ("Reject 6-RUS crank-rod singularity (z=+28 mm)", (0, 0, 28, 0, 0, 0), "6-RUS"),
        ("Reject 6-UPS stroke overflow (x=30, z=28, r=18, p=18)", (30, 0, 28, 18, 18, 0), "6-UPS"),
    ]
    for label, pose, m in oor_cases:
        s_bad = solve_stewart_ik(*pose, mode=m)
        check(label, not s_bad.valid, s_bad.error)

    print(f"\nResult: {tests_passed}/{tests_total} tests PASSED.")
    return 0 if tests_passed == tests_total else 1


# =============================================================================
# 4. CLI ENTRYPOINT
# =============================================================================
def main() -> int:
    parser = argparse.ArgumentParser(
        description="AAMS Pakke 7 — 6-DOF Stewart Platform Python Control Client"
    )
    parser.add_argument("--test", action="store_true", help="Run 6-DOF IK verification suite")
    parser.add_argument(
        "--ik",
        nargs=6,
        type=float,
        metavar=("X", "Y", "Z", "ROLL", "PITCH", "YAW"),
        help="Solve local 6-DOF IK and print leg lengths & crank angles",
    )
    parser.add_argument("--mode", choices=["6-RUS", "6-UPS"], default="6-RUS")
    parser.add_argument("--serial", metavar="PORT", help="Connect via USB Serial (e.g. /dev/ttyUSB0)")
    parser.add_argument("--modbus", metavar="HOST", help="Connect via Modbus TCP (e.g. 192.168.1.107)")
    parser.add_argument("--pose", nargs=6, type=float, metavar=("X", "Y", "Z", "R", "P", "W"))
    parser.add_argument("--wave", choices=["on", "off"], help="Toggle MPU6050 wave compensation")
    parser.add_argument("--home", action="store_true", help="Send HOME command")
    parser.add_argument("--demo", action="store_true", help="Start onboard wave demo")
    parser.add_argument("--status", action="store_true", help="Read live telemetry")
    args = parser.parse_args()

    if args.test:
        return run_verification_suite()

    if args.ik is not None:
        sol = solve_stewart_ik(*args.ik, mode=args.mode)
        print(json.dumps(sol.__dict__, indent=2))
        return 0 if sol.valid else 1

    if args.serial or args.modbus:
        transport = "serial" if args.serial else "modbus"
        with StewartClient(
            transport=transport,
            port=args.serial or "/dev/ttyUSB0",
            host=args.modbus or "192.168.1.107",
            mode=args.mode,
        ) as client:
            if args.home:
                client.home()
            if args.wave:
                client.set_wave_comp(args.wave == "on")
            if args.demo:
                client.start_demo()
            if args.pose:
                sol = client.set_pose(*args.pose)
                print(f"Sent pose OK (FK_err={sol.max_fk_error_mm:.2e} mm)")
            if args.status:
                print(json.dumps(client.get_status(), indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
