#!/usr/bin/env python3
"""
==============================================================================
AAMS Deterministisk 200 Hz Serial Master & Kinematik-Verifikationssuite (Rev I)
==============================================================================
Kommunikerer med ESP32-robotten over USB-C High-Speed Serial (921600 baud, 8N1)
med faste 20-byte binære CommandFrames (int16[7] = J1..J6 + G1), 16-byte
TelemetryAckFrames og CRC-16/CCITT-FALSE (0x1021).
Indeholder også fuld 6-DOF Forward/Inverse Kinematics (FK <-> IK) round-trip test
baseret på de eksakte mål fra AAMS' 27 OpenCASCADE 8.0 Rev I STEP/STL-filer:
  - D1_BASE_TO_J2  = 33.0 mm
  - L_BASE         = 76.0 mm (J2 skulderhøjde over bordplan Y=-76.0 mm)
  - L1_UPPER       = 90.0 mm (M1/M2 center-til-center, J2 -> J3)
  - L2_EFFECTIVE   = 90.0002 mm (J3 -> J5: dX=-82.703 mm, dY=+35.5 mm v. neutral 90°)
  - ELBOW_OFFSET   = 23.2313 deg (atan2(35.5, 82.703))
  - L_WRIST_TCP    = 127.297 mm (J5 Wrist Pitch -> J6 Bajonet -> TCP fingerspids)
==============================================================================
"""

from __future__ import annotations
import argparse
import math
import random
import struct
import time
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

# Eksakte kinematiske konstanter målt fra de 27 OpenCASCADE Rev I STL-filer
D1_BASE_TO_J2_Z_MM = 33.0
L_BASE_MM = 76.0
L1_UPPER_MM = 90.0
L2_DX_MM = 82.703
L2_DY_MM = 35.5
L2_EFFECTIVE_MM = math.hypot(L2_DX_MM, L2_DY_MM)  # 90.000201 mm
ELBOW_OFFSET_DEG = math.degrees(math.atan2(L2_DY_MM, L2_DX_MM))  # 23.231275 deg
ALPHA_L2_RAD = math.atan2(L2_DY_MM, -L2_DX_MM)  # 156.768725 deg (URDF J3->J5 ved q2=q3=0)
L_WRIST_TCP_MM = 127.297  # J5 (-182.703) -> J6 (-236.0) -> TCP (-310.0)
MIN_TCP_Z_MM: float = 0.0  # Bordplan i URDF/FK/IK-koordinater (svarende til Y_CAD = -76.0 mm)
IK_POS_TOL_MM: float = 0.05  # 2x finere end 0.1 mm CMD_CARTESIAN_MM_X10 opløsning

# Kommando-koder i det 20-byte binære telegram
CMD_JOINT_DEG_X100 = 0x01
CMD_CARTESIAN_MM_X10 = 0x02
CMD_SWITCH_MIMIC = 0x03
CMD_HOME = 0x04
CMD_RESUME_AUTO = 0x05
CMD_WRIST6_DEG_X100 = 0x06
CMD_PWM_US = 0x07
CMD_KEEPALIVE = 0x08
CMD_ESTOP = 0xFF

# Fejlflag (nedre nibble i state_err)
ERR_NONE = 0x00
ERR_CRC_MISMATCH = 0x01
ERR_IK_OUT_OF_REACH = 0x02
ERR_WATCHDOG_TIMEOUT = 0x04
ERR_SEQ_GAP = 0x08

# Fælles RobotState-koder (øvre nibble i state_err)
STATE_IDLE = 0x00
STATE_SERIAL_RT = 0x01
STATE_MIMIC_LOCAL = 0x02
STATE_MANUAL_OVERRIDE = 0x03
STATE_HOLD_TIMEOUT = 0x0E
STATE_ESTOP = 0x0F

# G1 Scotch-Yoke gribergrænser (5-Gate OpenCASCADE verificeret)
GRIPPER_MIN_DEG = 39.0
GRIPPER_MAX_DEG = 65.2


def crc16_ccitt_false(data: bytes) -> int:
    """Beregner CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF) over data."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def pack_command_frame(
    seq: int, mode_cmd: int, payload_7: Tuple[int, int, int, int, int, int, int]
) -> bytes:
    """Pakker et 20-byte deterministisk 6-DOF+Griber kommando-telegram inkl. CRC-16/CCITT."""
    if len(payload_7) != 7:
        raise ValueError(f"Forventede 7 payload-værdier (J1..J6 + G1), fik {len(payload_7)}")
    header_and_payload = struct.pack(
        "<BBBBhhhhhhh",
        0xAA,
        0x55,
        seq & 0xFF,
        mode_cmd & 0xFF,
        *payload_7,
    )
    crc = crc16_ccitt_false(header_and_payload)
    return header_and_payload + struct.pack("<H", crc)


@dataclass
class TelemetryAck:
    seq_echo: int
    state: int
    error_flags: int
    j1_deg: float
    j2_deg: float
    j3_deg: float
    j4_deg: float
    loop_jitter_us: int
    override_joint: int
    crc_valid: bool

    @property
    def j5_pitch_deg(self) -> float:
        """Bagudkompatibelt alias for 4. analog-kanal (J4 i Rev I YAML)."""
        return self.j4_deg


def unpack_telemetry_ack(frame: bytes) -> TelemetryAck:
    """Udpakker og verificerer et 16-byte binært TelemetryAck-telegram fra ESP32."""
    if len(frame) != 16 or frame[0] != 0x55 or frame[1] != 0xAA:
        raise ValueError("Ugyldigt TelemetryAck header eller længde")
    sof0, sof1, seq_echo, state_err, j1, j2, j3, j4, raw_jitter, rx_crc = struct.unpack(
        "<BBBBhhhhHH", frame
    )
    calc_crc = crc16_ccitt_false(frame[:14])
    ov_code = (raw_jitter >> 12) & 0x0F
    jitter_us = raw_jitter & 0x0FFF
    return TelemetryAck(
        seq_echo=seq_echo,
        state=(state_err >> 4) & 0x0F,
        error_flags=state_err & 0x0F,
        j1_deg=j1 * 0.01,
        j2_deg=j2 * 0.01,
        j3_deg=j3 * 0.01,
        j4_deg=j4 * 0.01,
        loop_jitter_us=jitter_us,
        override_joint=ov_code - 1,
        crc_valid=(rx_crc == calc_crc),
    )


def _resync_ack_buffer(buf: bytearray) -> None:
    """Forskyd bufferen frem til næste mulige 0x55 0xAA SOF-markør."""
    for idx in range(1, len(buf)):
        if buf[idx] == 0x55:
            if idx + 1 >= len(buf) or buf[idx + 1] == 0xAA:
                del buf[:idx]
                return
    buf.clear()


def read_telemetry_ack_stream(ser, timeout_s: float = 0.004) -> TelemetryAck | None:
    """
    Synkroniserer på SOF-sekvensen (0x55, 0xAA) i den serielle byte-strøm og akkumulerer
    robuste 16-byte binære frames selv ved fragmenterede single-byte læsninger.
    """
    deadline = time.perf_counter() + timeout_s
    buf = bytearray()
    while time.perf_counter() < deadline:
        chunk = ser.read(16 - len(buf)) if len(buf) >= 2 else ser.read(1)
        if not chunk:
            continue
        buf.extend(chunk)
        while len(buf) >= 1 and buf[0] != 0x55:
            del buf[0]
        if len(buf) >= 2 and buf[1] != 0xAA:
            _resync_ack_buffer(buf)
            continue
        if len(buf) == 16:
            ack = unpack_telemetry_ack(bytes(buf))
            if ack.crc_valid:
                return ack
            _resync_ack_buffer(buf)
    return None


def _wrap_pi(angle_rad: float) -> float:
    return math.atan2(math.sin(angle_rad), math.cos(angle_rad))


def forward_kinematics(
    j1_deg: float,
    j2_deg: float,
    j3_deg: float,
    j4_roll_deg: float = 90.0,
    j5_pitch_deg: float = 90.0,
    j6_roll_deg: float = 90.0,
) -> Tuple[float, float, float, float, float, float]:
    """
    Eksakt 3D SE(3) Forward Kinematics i overensstemmelse med aams_6dof_robot.urdf og OpenCASCADE Rev I.
    Neutral Home (90,90,90,90,90,90) giver (-120.0, 0.0, 111.5, 90.0, 0.0, 90.0) i mm og grader.
    Medtager fuld 3D J4-forearm-roll kobling med J5 wrist-pitch.
    """
    q1 = math.radians(j1_deg - 90.0)
    q2 = math.radians(j2_deg - 90.0)
    q3 = math.radians(j3_deg - 90.0)
    q4 = math.radians(j4_roll_deg - 90.0)
    q5 = math.radians(j5_pitch_deg - 90.0)
    q23 = q2 + q3

    x_j5 = L1_UPPER_MM * math.cos(q2) + L2_EFFECTIVE_MM * math.cos(q23 + ALPHA_L2_RAD)
    z_j5 = L_BASE_MM + L1_UPPER_MM * math.sin(q2) + L2_EFFECTIVE_MM * math.sin(q23 + ALPHA_L2_RAD)

    vx_f = -L_WRIST_TCP_MM * math.cos(q5)
    vy_f = L_WRIST_TCP_MM * math.sin(q5) * math.sin(q4)
    vz_f = -L_WRIST_TCP_MM * math.sin(q5) * math.cos(q4)

    x_rel = x_j5 + (vx_f * math.cos(q23) - vz_f * math.sin(q23))
    y_rel = vy_f
    z_tcp = z_j5 + (vx_f * math.sin(q23) + vz_f * math.cos(q23))

    x_mm = x_rel * math.cos(q1) - y_rel * math.sin(q1)
    y_mm = x_rel * math.sin(q1) + y_rel * math.cos(q1)
    pitch_deg = math.degrees(q23 + q5)
    return x_mm, y_mm, z_tcp, j4_roll_deg, pitch_deg, j6_roll_deg


# Round 2: KOLLISIONSCERTIFICERET arbejdsområde (verify_pakke1_interferences.py, 15°-trin, OCCT + bordplan), ± om hjem (90°):
#   J1 ±90°, J2 0..+45°, J3 -75..0°, J4 ±90°, J5 -75..+45°, J6 ±90°.
# Servo-grad = 90° + CAD-vinkel (fortegn bekræftet mod FK: +J2/+J3/+J5 sænker armen/folder ind, jf. verify-rapportens blokerede vinkler;
# skal stadig bekræftes fysisk ved første opstart).
JOINT_LIMITS_DEG = (
    (0.0, 180.0),   # 0: J1 Turret Yaw        (CAD -90..+90)
    (90.0, 135.0),  # 1: J2 Shoulder Pitch    (CAD  0..+45)
    (15.0, 90.0),   # 2: J3 Elbow Pitch       (CAD -75..0)
    (0.0, 180.0),   # 3: J4 Forearm Roll      (CAD -90..+90)
    (15.0, 135.0),  # 4: J5 Wrist Pitch       (CAD -75..+45)
    (0.0, 180.0),   # 5: J6 Tool Roll         (CAD -90..+90)
    (39.0, 65.2),   # 6: G1 Gripper
)


_CircleEval = Tuple[float, float, float, float, float]


def _circle_eval(
    q23: float,
    x_mm: float,
    y_mm: float,
    z_mm: float,
    q4: float,
    pitch_rad: float,
    reach_sign: float,
) -> Optional[_CircleEval]:
    """Beregner eksakt cirkel-residual g(q23) = ux^2 + uz^2 - L1^2 samt (q1, q2, q3, q5)."""
    q5 = pitch_rad - q23
    vx_f = -L_WRIST_TCP_MM * math.cos(q5)
    vy_f = L_WRIST_TCP_MM * math.sin(q5) * math.sin(q4)
    vz_f = -L_WRIST_TCP_MM * math.sin(q5) * math.cos(q4)

    r_xy_sq = x_mm * x_mm + y_mm * y_mm
    rem_sq = r_xy_sq - vy_f * vy_f
    if rem_sq < -1e-6:
        return None
    x_rel = reach_sign * math.sqrt(max(0.0, rem_sq))
    if r_xy_sq < 1e-12 and abs(vy_f) < 1e-12:
        q1 = 0.0
    else:
        q1 = _wrap_pi(math.atan2(y_mm, x_mm) - math.atan2(vy_f, x_rel))

    c23, s23 = math.cos(q23), math.sin(q23)
    x_j5 = x_rel - (vx_f * c23 - vz_f * s23)
    dz_j5 = (z_mm - L_BASE_MM) - (vx_f * s23 + vz_f * c23)

    ux = x_j5 - L2_EFFECTIVE_MM * math.cos(q23 + ALPHA_L2_RAD)
    uz = dz_j5 - L2_EFFECTIVE_MM * math.sin(q23 + ALPHA_L2_RAD)
    u_sq = ux * ux + uz * uz
    if u_sq < 1e-9:
        return None
    g = u_sq - L1_UPPER_MM * L1_UPPER_MM
    q2 = math.atan2(uz, ux)
    q3 = _wrap_pi(q23 - q2)
    return g, q1, q2, q3, q5


def _bisect_domain_edge(
    t_valid: float,
    t_invalid: float,
    eval_fn: Callable[[float], Optional[_CircleEval]],
    steps: int = 40,
) -> float:
    """Finder eksakt domænegrænse mellem gyldigt og ugyldigt q23-punkt."""
    lo, hi = t_valid, t_invalid
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        if eval_fn(mid) is not None:
            lo = mid
        else:
            hi = mid
    return lo


def _bisect_sign_root(
    t_a: float,
    g_a: float,
    t_b: float,
    eval_fn: Callable[[float], Optional[_CircleEval]],
    steps: int = 45,
) -> Optional[_CircleEval]:
    """Finder rod i g(q23) = 0 ved fortegnsskift på [t_a, t_b]."""
    lo, hi = t_a, t_b
    best: Optional[_CircleEval] = None
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        rm = eval_fn(mid)
        if rm is None:
            hi = mid
            continue
        best = rm
        if abs(rm[0]) < 1e-11:
            return rm
        if (g_a <= 0.0 and rm[0] <= 0.0) or (g_a >= 0.0 and rm[0] >= 0.0):
            lo, g_a = mid, rm[0]
        else:
            hi = mid
    return best


def _minimize_abs_residual(
    t_lo: float,
    t_hi: float,
    eval_fn: Callable[[float], Optional[_CircleEval]],
    q23_lo: float,
    q23_hi: float,
    steps: int = 45,
) -> Optional[_CircleEval]:
    """Gylden-snit minimering af |g(q23)| efterfulgt af dæmpet Newton for tangent-rødder."""
    inv_phi = (math.sqrt(5.0) - 1.0) * 0.5
    a, b = min(t_lo, t_hi), max(t_lo, t_hi)
    if b - a < 1e-14:
        return eval_fn(0.5 * (a + b))

    def abs_g(t: float) -> Tuple[float, Optional[_CircleEval]]:
        res = eval_fn(t)
        return (abs(res[0]), res) if res is not None else (1e30, None)

    c = b - inv_phi * (b - a)
    d = a + inv_phi * (b - a)
    fc, rc = abs_g(c)
    fd, rd = abs_g(d)
    best_t, best_abs, best_res = (c, fc, rc) if fc <= fd else (d, fd, rd)

    for _ in range(steps):
        if fc <= fd:
            b, d, fd, rd = d, c, fc, rc
            c = b - inv_phi * (b - a)
            fc, rc = abs_g(c)
            if fc < best_abs:
                best_t, best_abs, best_res = c, fc, rc
        else:
            a, c, fc, rc = c, d, fd, rd
            d = a + inv_phi * (b - a)
            fd, rd = abs_g(d)
            if fd < best_abs:
                best_t, best_abs, best_res = d, fd, rd

    if best_res is None:
        return None

    eps = 1e-6
    for _ in range(6):
        if abs(best_res[0]) < 1e-11:
            break
        rp = eval_fn(best_t + eps)
        rm = eval_fn(best_t - eps)
        if rp is None or rm is None:
            break
        dg = (rp[0] - rm[0]) / (2.0 * eps)
        if abs(dg) < 1e-9:
            break
        step = -best_res[0] / dg
        for scale in (1.0, 0.5, 0.25):
            cand_t = best_t + scale * step
            if q23_lo <= cand_t <= q23_hi:
                rc_new = eval_fn(cand_t)
                if rc_new is not None and abs(rc_new[0]) < abs(best_res[0]):
                    best_t, best_res = cand_t, rc_new
                    break
        else:
            break
    return best_res


def inverse_kinematics(
    x_mm: float,
    y_mm: float,
    z_mm: float,
    j4_roll_deg: float = 90.0,
    pitch_deg: float = 0.0,
    j6_roll_deg: float = 90.0,
) -> Tuple[float, float, float, float, float, float]:
    """
    Eksakt 3D 6-DOF Invers Kinematik via cirkel-residual g(q23) = ux^2 + uz^2 - L1^2.
    Afviser mål under bordplan (z_mm < MIN_TCP_Z_MM) og garanterer konvergens over alle grene.
    """
    if z_mm < MIN_TCP_Z_MM:
        raise ValueError(f"Z={z_mm:.1f} mm under bordplan (min={MIN_TCP_Z_MM:.1f} mm)")
    if not (JOINT_LIMITS_DEG[3][0] <= j4_roll_deg <= JOINT_LIMITS_DEG[3][1]):
        raise ValueError(f"J4={j4_roll_deg:.2f}° uden for servogrænse")
    if not (JOINT_LIMITS_DEG[5][0] <= j6_roll_deg <= JOINT_LIMITS_DEG[5][1]):
        raise ValueError(f"J6={j6_roll_deg:.2f}° uden for servogrænse")

    q4 = math.radians(j4_roll_deg - 90.0)
    pitch_rad = math.radians(pitch_deg)
    q23_lim = math.radians(150.0) + 1e-4
    q5_lim = math.radians(75.0) + 1e-4
    q23_lo = max(-q23_lim, pitch_rad - q5_lim)
    q23_hi = min(q23_lim, pitch_rad + q5_lim)
    if q23_lo > q23_hi:
        raise ValueError(f"Pitch={pitch_deg:.1f}° uden for J2/J3/J5 samlet rækkevidde")

    best_joints: Optional[Tuple[float, float, float, float, float, float]] = None
    best_dist_to_home = 1e9
    grid_n = 120

    def consider(sol: Optional[_CircleEval]) -> None:
        nonlocal best_joints, best_dist_to_home
        if sol is None:
            return
        _, q1, q2, q3, q5 = sol
        raw_joints = (
            90.0 + math.degrees(q1),
            90.0 + math.degrees(q2),
            90.0 + math.degrees(q3),
            j4_roll_deg,
            90.0 + math.degrees(q5),
            j6_roll_deg,
        )
        if not all(
            mn - 1e-4 <= val <= mx + 1e-4
            for val, (mn, mx) in zip(raw_joints, JOINT_LIMITS_DEG[:6])
        ):
            return
        clamped = tuple(
            max(mn, min(mx, val)) for val, (mn, mx) in zip(raw_joints, JOINT_LIMITS_DEG[:6])
        )
        fx, fy, fz, *_ = forward_kinematics(*clamped)
        if fz < MIN_TCP_Z_MM:
            return
        if math.dist((x_mm, y_mm, z_mm), (fx, fy, fz)) < IK_POS_TOL_MM:
            dist_home = sum((v - 90.0) ** 2 for v in clamped)
            if dist_home < best_dist_to_home:
                best_dist_to_home = dist_home
                best_joints = clamped  # type: ignore[assignment]

    for reach_sign in (-1.0, 1.0):
        def eval_fn(t: float, rs: float = reach_sign) -> Optional[_CircleEval]:
            return _circle_eval(t, x_mm, y_mm, z_mm, q4, pitch_rad, rs)

        ts = [q23_lo + (q23_hi - q23_lo) * i / grid_n for i in range(grid_n + 1)]
        samples = [eval_fn(t) for t in ts]

        for i in range(grid_n + 1):
            ri = samples[i]
            if ri is not None and abs(ri[0]) < 1e-6:
                consider(ri)

        for i in range(grid_n):
            r0, r1 = samples[i], samples[i + 1]
            t0, t1 = ts[i], ts[i + 1]
            if r0 is not None and r1 is not None:
                if (r0[0] <= 0.0 <= r1[0]) or (r1[0] <= 0.0 <= r0[0]):
                    consider(_bisect_sign_root(t0, r0[0], t1, eval_fn))
            elif (r0 is not None) != (r1 is not None):
                t_val, t_inv = (t0, t1) if r0 is not None else (t1, t0)
                r_val = r0 if r0 is not None else r1
                t_edge = _bisect_domain_edge(t_val, t_inv, eval_fn)
                r_edge = eval_fn(t_edge)
                if r_val is not None and r_edge is not None:
                    if (r_val[0] <= 0.0 <= r_edge[0]) or (r_edge[0] <= 0.0 <= r_val[0]):
                        consider(_bisect_sign_root(t_val, r_val[0], t_edge, eval_fn))
                consider(_minimize_abs_residual(t_val, t_edge, eval_fn, q23_lo, q23_hi))

        for i in range(grid_n + 1):
            ri = samples[i]
            if ri is None:
                continue
            r_prev = samples[i - 1] if i > 0 else None
            r_next = samples[i + 1] if i < grid_n else None
            is_min_prev = r_prev is None or abs(ri[0]) <= abs(r_prev[0])
            is_min_next = r_next is None or abs(ri[0]) <= abs(r_next[0])
            if is_min_prev and is_min_next:
                t_left = ts[i - 1] if (i > 0 and r_prev is not None) else ts[i]
                t_right = ts[i + 1] if (i < grid_n and r_next is not None) else ts[i]
                consider(_minimize_abs_residual(t_left, t_right, eval_fn, q23_lo, q23_hi))

    if best_joints is None:
        raise ValueError(
            f"Målpunkt ({x_mm:.1f}, {y_mm:.1f}, {z_mm:.1f}) med roll={j4_roll_deg:.1f}°/pitch={pitch_deg:.1f}° uden for rækkevidde eller servogrænse"
        )
    return best_joints


def run_self_tests() -> None:
    """Verificerer 3D 6-DOF FK <-> IK round-trip nøjagtighed, servogrænser, fragmenteret ACK og CRC16 framing."""
    print("Kører deterministisk Rev I 20-byte protokol- og 3D 6-DOF kinematik-verifikation...")
    home_fk = forward_kinematics(90.0, 90.0, 90.0, 90.0, 90.0, 90.0)
    assert abs(home_fk[0] - (-120.0)) < 1e-6 and abs(home_fk[1]) < 1e-6 and abs(home_fk[2] - 111.5) < 1e-6, home_fk
    print(f"  [OK] URDF Home FK (90..90°): X={home_fk[0]:.2f}, Y={home_fk[1]:.2f}, Z={home_fk[2]:.2f} mm")

    # Test gyldige 3D arbejdspunkter over bordplan inkl. J4 != 90° kobling samt grænsekonfigurationer
    joint_cases = [
        (90.0, 90.0, 90.0, 90.0, 90.0, 90.0),
        (90.0, 100.0, 60.0, 90.0, 80.0, 90.0),
        (110.0, 95.0, 45.0, 45.0, 75.0, 120.0),
        (75.0, 110.0, 30.0, 135.0, 105.0, 60.0),
        (90.0, 120.0, 25.0, 0.0, 120.0, 90.0),
        (60.0, 105.0, 50.0, 30.0, 110.0, 150.0),
    ]
    max_err_mm = 0.0
    for q in joint_cases:
        x, y, z, roll, pitch, yaw = forward_kinematics(*q)
        assert z >= MIN_TCP_Z_MM, f"Test-case under bordplan: {q} -> Z={z}"
        j1, j2, j3, j4, j5, j6 = inverse_kinematics(x, y, z, roll, pitch, yaw)
        fx, fy, fz, froll, fpitch, fyaw = forward_kinematics(j1, j2, j3, j4, j5, j6)
        err = math.dist((x, y, z), (fx, fy, fz))
        max_err_mm = max(max_err_mm, err)
        assert err < 1e-2, f"FK/IK afvigelse for stor: {err}"
        assert fz >= MIN_TCP_Z_MM, f"IK-løsning under bordplan: fz={fz}"
        assert abs(roll - froll) < 1e-6 and abs(pitch - fpitch) < 1e-2 and abs(yaw - fyaw) < 1e-6
        print(
            f"  [OK] Target=({x:6.1f}, {y:6.1f}, {z:6.1f} mm, J4={roll:5.1f}°/pitch={pitch:5.1f}°) "
            f"-> J=({j1:5.1f}, {j2:5.1f}, {j3:5.1f}, {j4:5.1f}, {j5:5.1f}, {j6:5.1f}°) | Roundtrip fejl={err:.6f} mm"
        )

    # Deterministisk seedet 100-pose tilfældig round-trip test over bordplan
    rng = random.Random(2026)
    random_checked = 0
    max_rand_err_mm = 0.0
    while random_checked < 100:
        rq = tuple(rng.uniform(mn, mx) for mn, mx in JOINT_LIMITS_DEG[:6])
        x, y, z, roll, pitch, yaw = forward_kinematics(*rq)
        if z < MIN_TCP_Z_MM:
            continue
        sol = inverse_kinematics(x, y, z, roll, pitch, yaw)
        fx, fy, fz, froll, fpitch, fyaw = forward_kinematics(*sol)
        err = math.dist((x, y, z), (fx, fy, fz))
        max_rand_err_mm = max(max_rand_err_mm, err)
        max_err_mm = max(max_err_mm, err)
        assert err < 1e-2, f"Random FK/IK fejl {err} for {rq} -> {sol}"
        assert fz >= MIN_TCP_Z_MM
        assert abs(roll - froll) < 1e-6 and abs(pitch - fpitch) < 1e-2 and abs(yaw - fyaw) < 1e-6
        random_checked += 1
    print(f"  [OK] 100/100 deterministiske 3D arbejdspunkter over bordplan bestået (maks fejl={max_rand_err_mm:.6f} mm)")

    # Verificér at punkt uden for rækkevidde og punkt under bordplan afvises korrekt
    for label, target_pose in (
        ("punkt uden for rækkevidde", (350.0, 0.0, 120.0, 90.0, 0.0, 90.0)),
        ("punkt under bordplan (Z=-15 mm)", (-120.0, 0.0, -15.0, 90.0, 0.0, 90.0)),
    ):
        try:
            inverse_kinematics(*target_pose)
            raise AssertionError(f"Forventede ValueError for {label}")
        except ValueError as exc:
            print(f"  [OK] Grænsekontrol afviste {label} korrekt: {exc}")

    # Test fragmenteret 1-byte-ad-gangen ACK stream inkl. foranstillet støj
    class _FragSerial:
        def __init__(self, data: bytes) -> None:
            self.data = data

        def read(self, n: int) -> bytes:
            v = self.data[: min(n, 1)]
            self.data = self.data[len(v) :]
            return v

    raw_jitter_frag = (4 << 12) | 5  # ov_code=4 -> override_joint=3 (J4), jitter=5 us
    frag_hdr = struct.pack("<BBBBhhhhH", 0x55, 0xAA, 77, 0x30, 9000, 9000, 9000, 9100, raw_jitter_frag)
    frag_pkt = b"\x00boot_noise\x55\x10" + frag_hdr + struct.pack("<H", crc16_ccitt_false(frag_hdr))
    frag_ack = read_telemetry_ack_stream(_FragSerial(frag_pkt), timeout_s=0.1)
    assert frag_ack is not None and frag_ack.crc_valid and frag_ack.seq_echo == 77
    assert frag_ack.override_joint == 3 and abs(frag_ack.j4_deg - 91.0) < 1e-6
    print("  [OK] Fragmenteret 1-byte/read TelemetryAck stream med støj og resync bestået")

    pkt_joint = pack_command_frame(
        seq=42,
        mode_cmd=CMD_JOINT_DEG_X100,
        payload_7=(9000, 9000, 9000, 9000, 9000, 9000, 4000),
    )
    pkt_estop = pack_command_frame(
        seq=43,
        mode_cmd=CMD_ESTOP,
        payload_7=(0, 0, 0, 0, 0, 0, 0),
    )
    pkt_home = pack_command_frame(
        seq=44,
        mode_cmd=CMD_HOME,
        payload_7=(0, 0, 0, 0, 0, 0, 0),
    )
    pkt_resume = pack_command_frame(
        seq=45,
        mode_cmd=CMD_RESUME_AUTO,
        payload_7=(0, 0, 0, 0, 0, 0, 0),
    )
    pkt_wrist6 = pack_command_frame(
        seq=46,
        mode_cmd=CMD_WRIST6_DEG_X100,
        payload_7=(9000, 9000, 9000, 4000, 0, 0, 0),
    )
    pkt_keepalive = pack_command_frame(
        seq=47,
        mode_cmd=CMD_KEEPALIVE,
        payload_7=(0, 0, 0, 0, 0, 0, 0),
    )
    assert len(pkt_joint) == 20 and len(pkt_estop) == 20 and len(pkt_home) == 20 and len(pkt_resume) == 20
    assert len(pkt_wrist6) == 20 and len(pkt_keepalive) == 20
    assert pkt_estop[3] == 0xFF and pkt_home[3] == 0x04 and pkt_resume[3] == 0x05
    assert pkt_wrist6[3] == 0x06 and pkt_keepalive[3] == 0x08
    assert crc16_ccitt_false(pkt_keepalive[:18]) == struct.unpack("<H", pkt_keepalive[18:20])[0]

    # Verificér TelemetryAck 16-byte pakning/udpakning, CRC16 og override_joint (upper 4 bits af loop_jitter_us)
    raw_jitter_normal = (0 << 12) | 4  # ov_code=0 -> override_joint=-1, jitter=4 us
    ack_hdr = struct.pack("<BBBBhhhhH", 0x55, 0xAA, 42, 0x10, 9000, 6250, 3400, 10670, raw_jitter_normal)
    ack_frame = ack_hdr + struct.pack("<H", crc16_ccitt_false(ack_hdr))
    ack_parsed = unpack_telemetry_ack(ack_frame)
    assert ack_parsed.crc_valid and ack_parsed.seq_echo == 42 and ack_parsed.state == STATE_SERIAL_RT
    assert ack_parsed.override_joint == -1 and ack_parsed.loop_jitter_us == 4
    assert abs(ack_parsed.j2_deg - 62.50) < 1e-6 and abs(ack_parsed.j4_deg - 106.70) < 1e-6

    raw_jitter_ov = (4 << 12) | 7  # ov_code=4 -> override_joint=3 (J4_ForearmRoll), jitter=7 us
    ack_ov_hdr = struct.pack("<BBBBhhhhH", 0x55, 0xAA, 43, 0x30, 9000, 7500, 3400, 10670, raw_jitter_ov)
    ack_ov = unpack_telemetry_ack(ack_ov_hdr + struct.pack("<H", crc16_ccitt_false(ack_ov_hdr)))
    assert ack_ov.crc_valid and ack_ov.state == STATE_MANUAL_OVERRIDE and ack_ov.override_joint == 3 and ack_ov.loop_jitter_us == 7

    wire_us = (len(pkt_joint) * 10 * 1e6) / 921600.0
    print(f"  [OK] 20-byte JOINT frame:     {pkt_joint.hex(' ').upper()} (UART wire time @ 921600 baud = {wire_us:.1f} us)")
    print(f"  [OK] 20-byte ESTOP (0xFF):    {pkt_estop.hex(' ').upper()}")
    print(f"  [OK] 20-byte HOME  (0x04):    {pkt_home.hex(' ').upper()}")
    print(f"  [OK] 20-byte RESUME(0x05):    {pkt_resume.hex(' ').upper()}")
    print(f"  [OK] 20-byte KEEPALIVE(0x08): {pkt_keepalive.hex(' ').upper()}")
    print(
        f"  [OK] 16-byte TelemetryAck CRC-16, jitter ({ack_parsed.loop_jitter_us} us) & override_joint (J{ack_ov.override_joint + 1}) verificeret"
    )

    # Test 6: Verificér at run_serial_master_loop afviser forældede/mismatch seq_echo ACKs under CMD_HOME og CMD_KEEPALIVE
    import sys
    import types

    sent_opcodes = []

    class _MockSerialPortHomeBad:
        def __init__(self, **_kwargs):
            self._rx = bytearray()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def reset_input_buffer(self):
            self._rx.clear()

        def reset_output_buffer(self):
            pass

        def _reply_seq(self, tx_opcode: int, tx_seq: int) -> int:
            del tx_opcode, tx_seq
            return 250

        def write(self, data: bytes):
            if len(data) == 20 and data[0] == 0xAA and data[1] == 0x55:
                tx_seq = data[2]
                tx_op = data[3]
                sent_opcodes.append(tx_op)
                seq_echo = self._reply_seq(tx_op, tx_seq)
                hdr = struct.pack("<BBBBhhhhH", 0x55, 0xAA, seq_echo, 0x10, 9000, 9000, 9000, 9000, 2)
                self._rx.extend(hdr + struct.pack("<H", crc16_ccitt_false(hdr)))
            return len(data)

        def read(self, n: int) -> bytes:
            out = bytes(self._rx[:n])
            del self._rx[: len(out)]
            return out

    class _MockSerialPortKeepaliveBad(_MockSerialPortHomeBad):
        def _reply_seq(self, tx_opcode: int, tx_seq: int) -> int:
            return tx_seq if tx_opcode == CMD_HOME else 250

    fake_serial_mod = types.ModuleType("serial")
    orig_serial_mod = sys.modules.get("serial")
    sys.modules["serial"] = fake_serial_mod
    try:
        fake_serial_mod.Serial = _MockSerialPortHomeBad
        run_serial_master_loop(port="MOCK_HOME_BAD", duration_sec=0.02, send_home_first=True)
        assert CMD_HOME in sent_opcodes and CMD_JOINT_DEG_X100 not in sent_opcodes, (
            f"Forkert seq_echo blev ikke afvist i HOME-handshake: {sent_opcodes}"
        )

        sent_opcodes.clear()
        fake_serial_mod.Serial = _MockSerialPortKeepaliveBad
        run_serial_master_loop(port="MOCK_KA_BAD", duration_sec=0.02, send_home_first=True)
        assert CMD_HOME in sent_opcodes and CMD_KEEPALIVE in sent_opcodes and CMD_JOINT_DEG_X100 not in sent_opcodes, (
            f"Forkert seq_echo blev ikke afvist i KEEPALIVE-settle: {sent_opcodes}"
        )

        # Test 7: Verificér >= 160 settle-ticks (800 ms > 750 ms @ 120 deg/s budget-kit) før streaming starter
        class _MockSerialPortValidSettle(_MockSerialPortHomeBad):
            def _reply_seq(self, tx_opcode: int, tx_seq: int) -> int:
                del tx_opcode
                return tx_seq

        sent_opcodes.clear()
        fake_serial_mod.Serial = _MockSerialPortValidSettle
        run_serial_master_loop(port="MOCK_SETTLE_160", duration_sec=0.01, send_home_first=True)
        assert CMD_JOINT_DEG_X100 in sent_opcodes, f"Streaming startede aldrig efter settle: {sent_opcodes}"
        first_joint_idx = sent_opcodes.index(CMD_JOINT_DEG_X100)
        ka_before = sent_opcodes[:first_joint_idx].count(CMD_KEEPALIVE)
        assert ka_before >= 160, f"For faa HOME settle-ticks ({ka_before} < 160) til 120 deg/s J6"
    finally:
        if orig_serial_mod is None:
            sys.modules.pop("serial", None)
        else:
            sys.modules["serial"] = orig_serial_mod
    print("  [OK] Mismatch seq_echo afvist & 160 settle-ticks (>= 800 ms for 120 deg/s budget) verificeret")
    print(f"Alle tests bestået! Maksimal 3D 6-DOF FK<->IK afvigelse: {max_err_mm:.8f} mm.")


def run_serial_master_loop(
    port: str,
    baudrate: int = 921600,
    duration_sec: float = 5.0,
    send_home_first: bool = True,
) -> None:
    """
    Kører den deterministiske 200 Hz (5.000 ms) serielle master-sløjfe over USB-C UART.
    Sender 20-byte CommandFrames, modtager og SOF/CRC/seq_echo-validerer 16-byte TelemetryAckFrames,
    og måler round-trip latenstid (RTT) samt ESP32 loop-jitter.
    """
    try:
        import serial  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "pyserial er ikke installeret. Installér med: pip install pyserial"
        ) from exc

    period_ns = 5_000_000  # 5.000 ms = 200 Hz
    total_ticks = max(1, int(duration_sec * 200.0))
    seq = 0
    rtt_samples_us = []
    valid_acks = 0
    crc_or_seq_errors = 0

    print(f"Åbner {port} @ {baudrate} baud (200 Hz cyklustid = 5.000 ms, {total_ticks} ticks)...")
    with serial.Serial(port=port, baudrate=baudrate, timeout=0.001) as ser:
        # Vent efter DTR/RTS boot-puls så evt. ESP32 ROM-bootstøj er færdig før HOME sendes
        time.sleep(0.25)
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        if send_home_first:
            home_ack = None
            for _attempt in range(3):
                tx_seq = seq
                pkt = pack_command_frame(tx_seq, CMD_HOME, (0, 0, 0, 0, 0, 0, 0))
                ser.write(pkt)
                ack = read_telemetry_ack_stream(ser, timeout_s=0.050)
                seq = (tx_seq + 1) & 0xFF
                if ack is not None and ack.crc_valid and ack.seq_echo == tx_seq:
                    home_ack = ack
                    print(
                        f"  [HOME ACK] seq={ack.seq_echo} state=0x{ack.state:X} err=0x{ack.error_flags:X} "
                        f"ov_joint={ack.override_joint} crc_ok={ack.crc_valid}"
                    )
                    break
                crc_or_seq_errors += 1
            if home_ack is None:
                print("  [ABORT] Intet gyldigt HOME-ACK fra ESP32; afbryder streaming.")
                return
            if home_ack.state == STATE_ESTOP:
                print("  [ABORT] Robotten er i STATE_ESTOP (kontroller fysisk NC nødstopskreds).")
                return
            if home_ack.error_flags & ERR_IK_OUT_OF_REACH:
                print("  [ABORT] Multi-hop HOME afvist (ERR_IK_OUT_OF_REACH).")
                return

            # Fodr 50 ms watchdog med CMD_KEEPALIVE (0x08) ved 200 Hz til multi-hop HOME falder til ro
            home_wait_ns = time.perf_counter_ns()
            settled_ticks = 0
            settled_ok = False
            for _ in range(600):  # op til 3.0 s
                home_wait_ns += period_ns
                tx_seq = seq
                ser.write(pack_command_frame(tx_seq, CMD_KEEPALIVE, (0, 0, 0, 0, 0, 0, 0)))
                ka_ack = read_telemetry_ack_stream(ser, timeout_s=0.004)
                seq = (tx_seq + 1) & 0xFF
                if ka_ack is not None and ka_ack.crc_valid and ka_ack.seq_echo == tx_seq:
                    if ka_ack.state == STATE_ESTOP:
                        print("  [ABORT] STATE_ESTOP aktiveret under HOME.")
                        return
                    if ka_ack.state == STATE_MANUAL_OVERRIDE:
                        print(f"  [PAUSE] Operatør overtog via Mimic-arm under HOME (J{ka_ack.override_joint + 1}).")
                        return
                    if ka_ack.error_flags & ERR_IK_OUT_OF_REACH:
                        print("  [ABORT] ERR_IK_OUT_OF_REACH under multi-hop HOME.")
                        return
                    if (
                        ka_ack.state == STATE_SERIAL_RT
                        and abs(ka_ack.j1_deg - 90.0) <= 0.5
                        and abs(ka_ack.j2_deg - 90.0) <= 0.5
                        and abs(ka_ack.j3_deg - 90.0) <= 0.5
                        and abs(ka_ack.j4_deg - 90.0) <= 0.5
                    ):
                        settled_ticks += 1
                        if settled_ticks >= 160:  # 800 ms ro sikrer at J5/J6 også i 120 deg/s budget-kit når 90° Home (maks 750 ms)
                            settled_ok = True
                            break
                    else:
                        settled_ticks = 0
                else:
                    settled_ticks = 0
                    crc_or_seq_errors += 1
                sleep_ns = home_wait_ns - time.perf_counter_ns()
                if sleep_ns > 200_000:
                    time.sleep((sleep_ns - 100_000) / 1e9)
                while time.perf_counter_ns() < home_wait_ns:
                    pass
            if not settled_ok:
                print("  [ABORT] Timeout under afventning af multi-hop HOME; afbryder streaming.")
                return

        next_wake_ns = time.perf_counter_ns()
        start_ns = next_wake_ns
        ack_error_events = 0
        sent_ticks = 0

        for tick in range(total_ticks):
            next_wake_ns += period_ns
            t_sec = tick * 0.005
            # Rolig sinusbevægelse omkring hjem-positionen inden for G1 [39.0°, 65.2°]
            j1_cdeg = int(round((90.0 + 20.0 * math.sin(2.0 * math.pi * 0.25 * t_sec)) * 100.0))
            j2_cdeg = int(round((90.0 + 10.0 * math.sin(2.0 * math.pi * 0.25 * t_sec)) * 100.0))
            j3_cdeg = 9000
            j4_cdeg = 9000
            j5_cdeg = 9000
            j6_cdeg = 9000
            grip_cdeg = 4000  # 40.00° (inden for [39.0°, 65.2°])

            pkt = pack_command_frame(
                seq=seq,
                mode_cmd=CMD_JOINT_DEG_X100,
                payload_7=(j1_cdeg, j2_cdeg, j3_cdeg, j4_cdeg, j5_cdeg, j6_cdeg, grip_cdeg),
            )
            tx_ns = time.perf_counter_ns()
            ser.write(pkt)
            ack = read_telemetry_ack_stream(ser, timeout_s=0.004)
            rx_ns = time.perf_counter_ns()
            sent_ticks += 1

            if ack is not None:
                if ack.crc_valid and ack.seq_echo == seq:
                    valid_acks += 1
                    rtt_samples_us.append((rx_ns - tx_ns) / 1000.0)
                    if ack.error_flags != ERR_NONE:
                        if ack_error_events == 0:
                            print(f"  [WARN] Firmware rapporterede error_flags=0x{ack.error_flags:02X} ved tick={tick}")
                        ack_error_events += 1
                    if ack.state == STATE_ESTOP:
                        print("  [ABORT] ESP32 gik i STATE_ESTOP under drift; stopper 200 Hz master.")
                        break
                    if ack.state == STATE_MANUAL_OVERRIDE:
                        print(f"  [PAUSE] Operatør overtog via Mimic-arm (MANUAL_OVERRIDE J{ack.override_joint + 1}); stopper master.")
                        break
                else:
                    crc_or_seq_errors += 1

            seq = (seq + 1) & 0xFF
            now_ns = time.perf_counter_ns()
            sleep_ns = next_wake_ns - now_ns
            if sleep_ns > 200_000:
                time.sleep((sleep_ns - 100_000) / 1e9)
            while time.perf_counter_ns() < next_wake_ns:
                pass

        elapsed_s = (time.perf_counter_ns() - start_ns) / 1e9
        print(
            f"Færdig: {sent_ticks}/{total_ticks} frames sendt på {elapsed_s:.3f} s | "
            f"Gyldige ACKs={valid_acks}/{sent_ticks} | Fejl (CRC/Seq)={crc_or_seq_errors} | FW-fejl={ack_error_events}"
        )
        if rtt_samples_us:
            avg_rtt = sum(rtt_samples_us) / len(rtt_samples_us)
            print(
                f"RTT (us): min={min(rtt_samples_us):.1f} | avg={avg_rtt:.1f} | max={max(rtt_samples_us):.1f}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AAMS 200 Hz Deterministisk Serial Master")
    parser.add_argument("--test", action="store_true", help="Kør FK/IK og CRC16 selvtest")
    parser.add_argument("--port", type=str, default="", help="Seriel port (fx /dev/ttyACM0 eller /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=921600, help="UART baudrate (default: 921600)")
    parser.add_argument("--duration", type=float, default=5.0, help="Varighed af 200 Hz master-sløjfe i sekunder")
    args = parser.parse_args()
    if args.port:
        run_serial_master_loop(port=args.port, baudrate=args.baud, duration_sec=args.duration)
    else:
        run_self_tests()

