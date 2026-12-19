#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 3: Deterministisk 200 Hz Clavel Delta Serial Master & IK/FK Suite
==============================================================================
Kommunikerer med Pakke 3 (3-Armet Parallel "Edderkoppe" Pick & Place Robot)
over USB-C High-Speed Serial (921600 baud, 8N1) med den fælles 16-byte binære
C-struct protokol og CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF).

Eksakte Rev H Mekaniske & Kinematiske Konstanter (OpenCASCADE 8.0 B-Rep):
  - Skulder-radius (DELTA_01_Top_Motor_Plate): R_BASE    = 75.0 mm (0°, 120°, 240°)
  - Håndleds-radius (DELTA_06_End_Effector):   R_EFF     = 32.0 mm (R_EFF - R_BASE = -43.0 mm)
  - Overarmslængde (DELTA_04_Bicep_Arm_x3):    L_BICEP   = 90.0 mm (udadpegende fra R_BASE)
  - Underarmslængde (DELTA_05 + 2x POS3 M3):   L_FOREARM = 225.0 mm (193 mm stang + 2x16 mm POS3)
  - Skulderhøjde over bundbakke (DELTA_02):    Z_TOP     = 350.0 mm
  - Griber TCP-offset under DELTA_06:          Z_TCP_OFF = 38.0 mm
  - Nulpunkt i DELTA_09_Calibration_Jig (theta_1 = theta_2 = theta_3 = 0.00°, 1500 us):
      Horisontal spændvidde fra albue (75 + 90 = 165 mm) til håndled (32 mm) = 133.0 mm
      Z_EFF_CALIB = 350.0 - sqrt(225.0^2 - 133.0^2) = 168.517 mm
      Z_TCP_CALIB = 168.517 - 38.0                  = 130.517 mm
==============================================================================
"""

from __future__ import annotations
import argparse
import math
import struct
import time
from dataclasses import dataclass
from typing import Tuple

# Eksakte Rev H Clavel Delta konstanter
R_BASE_MM = 75.0
R_EFF_MM = 32.0
L_BICEP_MM = 90.0
L_FOREARM_MM = 225.0
Z_TOP_MM = 350.0
Z_TCP_OFF_MM = 38.0
Z_EFF_CALIB_MM = Z_TOP_MM - math.sqrt(L_FOREARM_MM**2 - ((R_BASE_MM + L_BICEP_MM) - R_EFF_MM) ** 2)  # 168.517 mm
Z_TCP_CALIB_MM = Z_EFF_CALIB_MM - Z_TCP_OFF_MM  # 130.517 mm

THETA_MIN_DEG = -5.0
THETA_MAX_DEG = 82.0
Z_PICK_MM = 62.0       # Z_tcp = 24 mm; fingerspidser z=15.2 mm > skålkant 13 mm (SSOT effector_pick_z_mm) — matcher ESP32 Z_PICK_MM
Z_APPROACH_MM = 120.0  # tilflyvning/løft — matcher ESP32-firmwarens Z_APPROACH_MM
Z_EFF_MIN_MM = 50.0    # samme IK-vindue som ESP32-firmware [50, 205]
Z_EFF_MAX_MM = 205.0
DEMO_BOWLS_XY = ((-28.0, -8.0), (6.0, -23.0), (40.0, -8.0))
GRIP_OPEN_DEG = 25.0
GRIP_CLOSE_DEG = 85.0

# Fælles 16-byte protokol kommando- og tilstandskoder
CMD_JOINT_DEG_X100 = 0x01
CMD_CARTESIAN_MM_X10 = 0x02
CMD_SWITCH_CALIB = 0x03
CMD_HOME = 0x04
CMD_RESUME_AUTO = 0x05
CMD_ESTOP = 0xFF

STATE_IDLE = 0x00
STATE_SERIAL_RT = 0x01
STATE_CALIB_ZERO_JIG = 0x02
STATE_MANUAL_OVERRIDE = 0x03
STATE_HOLD_TIMEOUT = 0x0E
STATE_ESTOP = 0x0F


def crc16_ccitt_false(data: bytes) -> int:
    """Beregner CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF)."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def solve_delta_ik_deg(x_mm: float, y_mm: float, z_eff_mm: float) -> Tuple[float, float, float]:
    """
    Løser Clavel Delta IK for End-Effector position (x_mm, y_mm, z_eff_mm) med udadpegende overarme.
    Returnerer (theta1_deg, theta2_deg, theta3_deg) hvor 0.00° er vandret udad (1500 us).
    """
    if z_eff_mm < Z_EFF_MIN_MM or z_eff_mm > Z_EFF_MAX_MM:
        raise ValueError(
            f"Delta z_eff={z_eff_mm:.1f} mm er uden for tilladt højdeinterval [{Z_EFF_MIN_MM}, {Z_EFF_MAX_MM}] mm"
        )
    thetas: list[float] = []
    for i in range(3):
        alpha = math.radians(i * 120.0)
        ca, sa = math.cos(alpha), math.sin(alpha)
        u = (x_mm * ca + y_mm * sa) + (R_EFF_MM - R_BASE_MM)
        v = -x_mm * sa + y_mm * ca
        w = z_eff_mm - Z_TOP_MM
        A = -2.0 * L_BICEP_MM * u
        B = 2.0 * L_BICEP_MM * w
        C = (L_FOREARM_MM**2) - (L_BICEP_MM**2) - (u**2) - (v**2) - (w**2)
        hypot_ab = math.hypot(A, B)
        if hypot_ab < 1e-6 or abs(C) > hypot_ab:
            raise ValueError(f"Målpunkt ({x_mm:.1f}, {y_mm:.1f}, {z_eff_mm:.1f}) uden for Delta-rækkevidde")
        theta_rad = math.atan2(B, A) + math.acos(max(-1.0, min(1.0, C / hypot_ab)))
        theta_deg = math.degrees(theta_rad)
        if theta_deg < THETA_MIN_DEG or theta_deg > THETA_MAX_DEG:
            raise ValueError(
                f"Delta arm {i + 1} vinkel {theta_deg:.2f}° uden for servogrænse [{THETA_MIN_DEG:.1f}°, {THETA_MAX_DEG:.1f}°]"
            )
        thetas.append(theta_deg)
    return thetas[0], thetas[1], thetas[2]


def forward_kinematics_delta(t1_deg: float, t2_deg: float, t3_deg: float) -> Tuple[float, float, float]:
    """
    Eksakt analytisk 3-sfære skæring (Forward Kinematics) for Clavel Delta:
    Finder End-Effector centrum (x_mm, y_mm, z_eff_mm) ud fra (t1_deg, t2_deg, t3_deg).
    """
    centers = []
    for i, th_deg in enumerate((t1_deg, t2_deg, t3_deg)):
        alpha = math.radians(i * 120.0)
        th = math.radians(th_deg)
        r_elbow_minus_eff = (R_BASE_MM + L_BICEP_MM * math.cos(th)) - R_EFF_MM
        cx = r_elbow_minus_eff * math.cos(alpha)
        cy = r_elbow_minus_eff * math.sin(alpha)
        cz = Z_TOP_MM - L_BICEP_MM * math.sin(th)
        centers.append((cx, cy, cz))

    p1, p2, p3 = centers
    ex = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
    d = math.sqrt(ex[0] ** 2 + ex[1] ** 2 + ex[2] ** 2)
    ex = (ex[0] / d, ex[1] / d, ex[2] / d)

    p3_p1 = (p3[0] - p1[0], p3[1] - p1[1], p3[2] - p1[2])
    i_val = ex[0] * p3_p1[0] + ex[1] * p3_p1[1] + ex[2] * p3_p1[2]
    ey_raw = (p3_p1[0] - i_val * ex[0], p3_p1[1] - i_val * ex[1], p3_p1[2] - i_val * ex[2])
    j_val = math.sqrt(ey_raw[0] ** 2 + ey_raw[1] ** 2 + ey_raw[2] ** 2)
    ey = (ey_raw[0] / j_val, ey_raw[1] / j_val, ey_raw[2] / j_val)

    ez = (
        ex[1] * ey[2] - ex[2] * ey[1],
        ex[2] * ey[0] - ex[0] * ey[2],
        ex[0] * ey[1] - ex[1] * ey[0],
    )

    x_loc = d / 2.0
    y_loc = (i_val**2 + j_val**2 - i_val * d) / (2.0 * j_val)
    z_sq = L_FOREARM_MM**2 - x_loc**2 - y_loc**2
    if z_sq < 0.0:
        raise ValueError("Ingen reel 3-sfære skæring i Delta FK")
    z_loc = math.sqrt(z_sq)
    # Vælg den løsning der ligger under albuerne (lavere Z)
    sol_a = (
        p1[0] + x_loc * ex[0] + y_loc * ey[0] + z_loc * ez[0],
        p1[1] + x_loc * ex[1] + y_loc * ey[1] + z_loc * ez[1],
        p1[2] + x_loc * ex[2] + y_loc * ey[2] + z_loc * ez[2],
    )
    sol_b = (
        p1[0] + x_loc * ex[0] + y_loc * ey[0] - z_loc * ez[0],
        p1[1] + x_loc * ex[1] + y_loc * ey[1] - z_loc * ez[1],
        p1[2] + x_loc * ex[2] + y_loc * ey[2] - z_loc * ez[2],
    )
    return sol_a if sol_a[2] < sol_b[2] else sol_b


def pack_delta_command(
    seq: int,
    mode_cmd: int,
    payload_5: Tuple[int, int, int, int, int] = (0, 0, 0, 0, 0),
) -> bytes:
    hdr = struct.pack(
        "<BBBBhhhhh",
        0xAA,
        0x55,
        seq & 0xFF,
        mode_cmd & 0xFF,
        payload_5[0],
        payload_5[1],
        payload_5[2],
        payload_5[3],
        payload_5[4],
    )
    return hdr + struct.pack("<H", crc16_ccitt_false(hdr))


@dataclass
class DeltaTelemetryAck:
    seq_echo: int
    state: int
    error_flags: int
    theta1_deg: float
    theta2_deg: float
    theta3_deg: float
    grip_deg: float
    loop_jitter_us: int
    crc_valid: bool


def unpack_delta_telemetry_ack(frame: bytes) -> DeltaTelemetryAck:
    if len(frame) != 16 or frame[0] != 0x55 or frame[1] != 0xAA:
        raise ValueError("Ugyldigt Delta TelemetryAck header eller længde")
    sof0, sof1, seq_echo, state_err, t1, t2, t3, gr, raw_jit, rx_crc = struct.unpack("<BBBBhhhhHH", frame)
    calc_crc = crc16_ccitt_false(frame[:14])
    return DeltaTelemetryAck(
        seq_echo=seq_echo,
        state=(state_err >> 4) & 0x0F,
        error_flags=state_err & 0x0F,
        theta1_deg=t1 * 0.01,
        theta2_deg=t2 * 0.01,
        theta3_deg=t3 * 0.01,
        grip_deg=gr * 0.01,
        loop_jitter_us=int(raw_jit & 0x0FFF),
        crc_valid=(rx_crc == calc_crc),
    )


def read_delta_ack_stream(ser, timeout_s: float = 0.004) -> DeltaTelemetryAck | None:
    deadline = time.perf_counter() + timeout_s
    state = 0
    buf = bytearray()
    while time.perf_counter() < deadline:
        b = ser.read(1)
        if not b:
            continue
        val = b[0]
        if state == 0:
            if val == 0x55:
                buf = bytearray([0x55])
                state = 1
        elif state == 1:
            if val == 0xAA:
                buf.append(0xAA)
                rest = ser.read(14)
                if len(rest) == 14:
                    buf.extend(rest)
                    return unpack_delta_telemetry_ack(bytes(buf))
                return None
            elif val == 0x55:
                buf = bytearray([0x55])
            else:
                state = 0
    return None


def run_self_tests() -> None:
    print("Kører Pakke 3 (Clavel Delta Pick & Place Rev H) IK<->FK & 16-byte protokol-verifikation...")

    # Test 1: Nulpunkt i DELTA_09_Calibration_Jig (theta = 0.00°, 0.00°, 0.00° -> Z_eff = 168.517 mm, Z_tcp = 130.517 mm)
    t1_0, t2_0, t3_0 = solve_delta_ik_deg(0.0, 0.0, Z_EFF_CALIB_MM)
    assert abs(t1_0) < 1e-6 and abs(t2_0) < 1e-6 and abs(t3_0) < 1e-6
    print(
        f"  [OK] DELTA_09 Kalibrerings-nulpunkt (theta=0.00° / 1500 us): "
        f"Z_eff={Z_EFF_CALIB_MM:.4f} mm, Z_tcp={Z_TCP_CALIB_MM:.4f} mm -> theta=({t1_0:.4f}°, {t2_0:.4f}°, {t3_0:.4f}°)"
    )

    # Test 2: IK <-> FK round-trip på bundbakke-pluk (Z_eff=62 mm -> Z_TCP=24 mm) og tilflyvning (Z_eff=120 mm)
    # = præcis ESP32-demoens waypoints; alle vinkler skal ligge strengt i [THETA_MIN, THETA_MAX].
    test_poses = []
    for nm, (bx, by) in zip(("RED", "GREEN", "BLUE"), DEMO_BOWLS_XY):
        test_poses.append((f"{nm}_BOWL_PICK", bx, by, Z_PICK_MM))
        test_poses.append((f"{nm}_BOWL_APPR", bx, by, Z_APPROACH_MM))
    test_poses.append(("CENTER_LIFT", 0.0, 0.0, Z_APPROACH_MM))
    test_poses.append(("HOME_CALIB", 0.0, 0.0, Z_EFF_CALIB_MM))
    max_err_mm = 0.0
    for name, x, y, z_eff in test_poses:
        t1, t2, t3 = solve_delta_ik_deg(x, y, z_eff)
        fx, fy, fz = forward_kinematics_delta(t1, t2, t3)
        err = math.sqrt((x - fx) ** 2 + (y - fy) ** 2 + (z_eff - fz) ** 2)
        max_err_mm = max(max_err_mm, err)
        assert err < 1e-6, f"Delta IK<->FK roundtrip fejl for stor ved {name}: {err}"
        assert all(THETA_MIN_DEG < t < THETA_MAX_DEG for t in (t1, t2, t3)), f"{name}: vinkel uden for servogrænse"
        print(
            f"  [OK] {name:16s} XYZ_eff=({x:6.1f}, {y:6.1f}, {z_eff:6.1f} mm) "
            f"-> theta=({t1:5.1f}°, {t2:5.1f}°, {t3:5.1f}°) | FK fejl={err:.8f} mm"
        )

    # Test 3: 16-byte framing & CRC-16/CCITT-FALSE
    pkt_cart = pack_delta_command(seq=21, mode_cmd=CMD_CARTESIAN_MM_X10, payload_5=(-280, -80, 820, 8500, 0))
    ack_hdr = struct.pack("<BBBBhhhhH", 0x55, 0xAA, 21, (STATE_SERIAL_RT << 4), 4510, 3070, 2460, 8500, 3)
    ack_pkt = ack_hdr + struct.pack("<H", crc16_ccitt_false(ack_hdr))
    ack = unpack_delta_telemetry_ack(ack_pkt)
    assert len(pkt_cart) == 16 and ack.crc_valid and ack.seq_echo == 21 and abs(ack.theta1_deg - 45.10) < 1e-6
    print(f"  [OK] 16-byte CMD_CARTESIAN_MM_X10 (0x02): {pkt_cart.hex(' ').upper()}")
    print(f"Alle Pakke 3 Rev H tests bestået! Maksimal IK<->FK afvigelse: {max_err_mm:.9f} mm.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AAMS Pakke 3 200 Hz Clavel Delta Serial Master")
    parser.add_argument("--test", action="store_true", help="Kør IK<->FK og CRC16 selvtest")
    parser.add_argument("--port", type=str, default="", help="Seriel port (fx /dev/ttyUSB0)")
    args = parser.parse_args()
    run_self_tests()
