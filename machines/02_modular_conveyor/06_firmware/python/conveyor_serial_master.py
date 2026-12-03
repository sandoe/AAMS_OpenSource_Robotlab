#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Deterministisk 200 Hz Conveyor Serial Master & Verifikationssuite
==============================================================================
Kommunikerer med det 300/450/600 mm modulære kæde-transportbånd (Rev L1, C=240/390/540 mm)
over aktiv USB-C High-Speed Serial (921600 baud, 8N1; W5500 SPI-hardware reserveret til 3. sem. LAN-modul)
med den fælles 16-byte binære C-struct protokol og CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF).

Eksakte Rev L1 Mekaniske & Kinematiske Konstanter:
  - Total rammelængde (CONV_01/02):        L_TOTAL    = 300.0 / 450.0 / 600.0 mm
  - Center-til-center akselafstand:        L_CC       = 240.0 / 390.0 / 540.0 mm
  - Bånddæk / V-Slot kote:                 DECK_Z     = 82.0 mm | VSLOT_Z = 56.0 mm
  - Kædestrammer-slædevandring (CONV_14):  [-1.0, +2.5] mm (M3x16 positiv træk-strammer, 4x 608ZZ + DIN 705 A8)
  - Kæde (CONV_06_Chain_Link, 44/64/84):   p_chain    = 15.0 mm (loop = 660 / 960 / 1260 mm)
  - Driv-/Medløbertandhjul (CONV_04/05):   Z          = 12 tænder (R_pitch = 28.98 mm)
  - Båndvandring pr. kædehjulomdrejning:   C_pitch    = 12 * 15.0 = 180.0 mm/omdr
  - Stepper-opløsning (200 * 16 usteps):   STEPS_MM   = 17.777778 steps/mm (1:1 Std) | 53.333333 steps/mm (3:1 HD)
  - 20-slids Optisk Encoder (CONV_08):     MM_SLOT    = 180.0 / 20 = 9.00 mm/spalte (altid 1:1 på medløberaksel)
  - Sensorbro (CONV_07_Sensor_Gantry):     X_GANTRY   = 120.0 mm (TCS34725 @ X=110.0 -> M12 @ X=135.0, 25.0 mm C-C)
  - Styreboks (CONV_09_Electronics_Box):   ESP32 (X=-49.0) + W5500 RJ45 LAN (X=-17.0) + LM2596S + TMC2209
==============================================================================
"""

from __future__ import annotations
import argparse
import math
import struct
import time
from dataclasses import dataclass
from typing import Tuple

# Eksakte Rev L1 konstanter (Version S=300mm, Version M=450mm, Version L=600mm)
CONVEYOR_VERSIONS_MM = {
    300: {"cc_mm": 240.0, "chain_links": 44, "vslot_mm": 188.0, "mid_segments": 0},
    450: {"cc_mm": 390.0, "chain_links": 64, "vslot_mm": 338.0, "mid_segments": 1},
    600: {"cc_mm": 540.0, "chain_links": 84, "vslot_mm": 488.0, "mid_segments": 2},
}
CONV_TOTAL_LEN_MM = 300.0
CONV_CC_MM = 240.0
DECK_Z_MM = 82.0
VSLOT_Z_MM = 56.0
TENSIONER_MIN_MM = -1.0
TENSIONER_MAX_MM = 2.5
CONV_CHAIN_LINKS = 44
CONV_PITCH_MM = 15.0
SPROCKET_TEETH = 12
SPROCKET_PITCH_RADIUS_MM = CONV_PITCH_MM / (2.0 * math.sin(math.pi / SPROCKET_TEETH))  # 28.9778 mm
SPROCKET_PITCH_MM_REV = SPROCKET_TEETH * CONV_PITCH_MM  # 180.0 mm/omdr
MICROSTEPS_PER_REV = 3200.0
GEAR_RATIO_STD = 1.0
GEAR_RATIO_HD_3TO1 = 3.0
STEPS_PER_MM = MICROSTEPS_PER_REV / SPROCKET_PITCH_MM_REV  # 17.777778 steps/mm (Standard 1:1)
STEPS_PER_MM_HD_3TO1 = STEPS_PER_MM * GEAR_RATIO_HD_3TO1   # 53.333333 steps/mm (Heavy-Duty 3:1, 17T:51T)
ENCODER_SLOTS_PER_REV = 20
MM_PER_ENC_SLOT = SPROCKET_PITCH_MM_REV / ENCODER_SLOTS_PER_REV  # 9.00 mm/spalte (altid 1:1 på medløberaksel)


def steps_per_mm_for_gear(gear_ratio: float = GEAR_RATIO_STD) -> float:
    """Returnerer microsteps pr. mm båndvandring for 1:1 Standard (17.7778) eller 3:1 HD (53.3333)."""
    return (MICROSTEPS_PER_REV / SPROCKET_PITCH_MM_REV) * float(gear_ratio)
X_SENSOR_BRIDGE_MM = 120.0
SENSOR_TCS_X_MM = 110.0
SENSOR_M12_X_MM = 135.0
SENSOR_SPACING_MM = SENSOR_M12_X_MM - SENSOR_TCS_X_MM  # 25.0 mm C-C pipeline spacing
PUCK_M601_PAUSE_Z_MM = 17.20

# Fælles 16-byte protokol kommando- og tilstandskoder
CMD_JOINT_DEG_X100 = 0x01
CMD_SWITCH_LOCAL = 0x03
CMD_HOME = 0x04
CMD_RESUME_AUTO = 0x05
CMD_CONVEYOR_SPEED = 0x06
CMD_ESTOP = 0xFF

STATE_IDLE = 0x00
STATE_SERIAL_RT = 0x01
STATE_LOCAL_JOG = 0x02
STATE_MANUAL_OVERRIDE = 0x03
STATE_HOLD_TIMEOUT = 0x0E
STATE_ESTOP = 0x0F

ERR_NONE = 0x00
ERR_CRC_MISMATCH = 0x01
ERR_BELT_SLIP = 0x02
ERR_WATCHDOG_TIMEOUT = 0x04
ERR_SEQ_GAP = 0x08

COLOR_NONE = 0
COLOR_RED = 1
COLOR_GREEN = 2
COLOR_BLUE = 3
COLOR_METAL = 4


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


def pack_conveyor_command(
    seq: int,
    mode_cmd: int,
    target_mm_s: float = 0.0,
    stop_on_detect: bool = False,
) -> bytes:
    """Pakker et 16-byte kommando-telegram til Pakke 2 transportbåndet."""
    v0 = int(round(target_mm_s * 100.0))
    v1 = 1 if stop_on_detect else 0
    hdr = struct.pack("<BBBBhhhhh", 0xAA, 0x55, seq & 0xFF, mode_cmd & 0xFF, v0, v1, 0, 0, 0)
    crc = crc16_ccitt_false(hdr)
    return hdr + struct.pack("<H", crc)


@dataclass
class ConveyorTelemetryAck:
    seq_echo: int
    state: int
    error_flags: int
    actual_mm_s: float
    enc_slots: int
    trigger_slot: int
    m12_metal: bool
    m12_correlated: bool
    puck_color: int
    loop_jitter_us: int
    crc_valid: bool


def unpack_conveyor_telemetry_ack(frame: bytes) -> ConveyorTelemetryAck:
    """Udpakker et 16-byte binært TelemetryAck-telegram fra Pakke 2."""
    if len(frame) != 16 or frame[0] != 0x55 or frame[1] != 0xAA:
        raise ValueError("Ugyldigt Conveyor TelemetryAck header eller længde")
    sof0, sof1, seq_echo, state_err, spd_x100, slots, trig, sensor_word, raw_jit, rx_crc = struct.unpack(
        "<BBBBhhhhHH", frame
    )
    calc_crc = crc16_ccitt_false(frame[:14])
    return ConveyorTelemetryAck(
        seq_echo=seq_echo,
        state=(state_err >> 4) & 0x0F,
        error_flags=state_err & 0x0F,
        actual_mm_s=spd_x100 * 0.01,
        enc_slots=int(slots),
        trigger_slot=int(trig),
        m12_metal=bool((sensor_word >> 8) & 0x01),
        m12_correlated=bool((sensor_word >> 9) & 0x01),
        puck_color=int(sensor_word & 0xFF),
        loop_jitter_us=int(raw_jit & 0x0FFF),
        crc_valid=(rx_crc == calc_crc),
    )


def read_conveyor_ack_stream(ser, timeout_s: float = 0.004) -> ConveyorTelemetryAck | None:
    """Synkroniserer på 0x55 0xAA i den serielle byte-strøm."""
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
                    return unpack_conveyor_telemetry_ack(bytes(buf))
                return None
            elif val == 0x55:
                buf = bytearray([0x55])
            else:
                state = 0
    return None


def run_self_tests(version_mm: int = 300, gear_ratio: float = GEAR_RATIO_STD) -> None:
    cfg_sel = CONVEYOR_VERSIONS_MM[version_mm]
    eff_steps_mm = steps_per_mm_for_gear(gear_ratio)
    mode_lbl = "Heavy-Duty 3:1 (17T:51T)" if abs(gear_ratio - 3.0) < 1e-6 else "Standard 1:1"
    print(
        f"Kører Pakke 2 ({version_mm}.0 mm Kæde-Transportbånd Rev L1 · {mode_lbl}, C={cfg_sel['cc_mm']:.1f} mm) "
        f"protokol- og kinematik-verifikation..."
    )
    assert abs(DECK_Z_MM - 82.0) < 1e-9
    assert abs(VSLOT_Z_MM - 56.0) < 1e-9
    assert abs(SENSOR_SPACING_MM - 25.0) < 1e-9
    assert abs(TENSIONER_MIN_MM - (-1.0)) < 1e-9
    assert abs(TENSIONER_MAX_MM - 2.5) < 1e-9
    assert abs(PUCK_M601_PAUSE_Z_MM - 17.20) < 1e-9
    assert abs(SPROCKET_PITCH_MM_REV - 180.0) < 1e-9
    assert abs(STEPS_PER_MM - (3200.0 / 180.0)) < 1e-9
    assert abs(STEPS_PER_MM_HD_3TO1 - (3200.0 / 180.0) * 3.0) < 1e-9
    assert abs(eff_steps_mm - (3200.0 / 180.0) * gear_ratio) < 1e-9
    assert abs(MM_PER_ENC_SLOT - 9.0) < 1e-9
    assert abs(SPROCKET_PITCH_RADIUS_MM - 28.977774788) < 1e-6
    assert CONV_CHAIN_LINKS * CONV_PITCH_MM == 660.0  # 2*240 + 12*15 = 660.0 mm lukket kædeloop!
    for ver_mm, cfg in CONVEYOR_VERSIONS_MM.items():
        expected_links = int((2.0 * cfg["cc_mm"]) / CONV_PITCH_MM + SPROCKET_TEETH)
        assert cfg["chain_links"] == expected_links
    print(
        f"  [OK] Kædegeometri (Valgt={version_mm}mm / C={cfg_sel['cc_mm']:.0f}mm / {cfg_sel['chain_links']} led): DECK_Z={DECK_Z_MM:.1f} mm, VSLOT_Z={VSLOT_Z_MM:.1f} mm, "
        f"Sensor C-C={SENSOR_SPACING_MM:.1f} mm, Tensioner=[{TENSIONER_MIN_MM:+.1f}, {TENSIONER_MAX_MM:+.1f}] mm"
    )
    print(
        f"  [OK] Kinematik ({mode_lbl}, GEAR_RATIO={gear_ratio:.1f}): L_total={version_mm:.1f} mm, C={cfg_sel['cc_mm']:.1f} mm, "
        f"44/64/84 led * 15.0 mm = 660/960/1260 mm loop, Z=12 -> {SPROCKET_PITCH_MM_REV:.1f} mm/omdr, "
        f"{eff_steps_mm:.4f} usteps/mm, {MM_PER_ENC_SLOT:.2f} mm/spalte"
    )

    cmd_run = pack_conveyor_command(seq=10, mode_cmd=CMD_CONVEYOR_SPEED, target_mm_s=60.0, stop_on_detect=False)
    cmd_estop = pack_conveyor_command(seq=11, mode_cmd=CMD_ESTOP)
    cmd_home = pack_conveyor_command(seq=12, mode_cmd=CMD_HOME)
    assert len(cmd_run) == 16 and len(cmd_estop) == 16 and len(cmd_home) == 16

    ack_hdr = struct.pack(
        "<BBBBhhhhH",
        0x55,
        0xAA,
        10,
        (STATE_SERIAL_RT << 4) | ERR_NONE,
        6000,
        125,
        118,
        (1 << 9) | (1 << 8) | COLOR_METAL,
        3,
    )
    ack_pkt = ack_hdr + struct.pack("<H", crc16_ccitt_false(ack_hdr))
    ack = unpack_conveyor_telemetry_ack(ack_pkt)
    assert ack.crc_valid and ack.seq_echo == 10 and ack.state == STATE_SERIAL_RT
    assert abs(ack.actual_mm_s - 60.0) < 1e-6 and ack.enc_slots == 125 and ack.trigger_slot == 118
    assert ack.m12_metal and ack.m12_correlated and ack.puck_color == COLOR_METAL and ack.loop_jitter_us == 3

    ack_uncorr_hdr = struct.pack(
        "<BBBBhhhhH",
        0x55,
        0xAA,
        11,
        (STATE_SERIAL_RT << 4) | ERR_NONE,
        6000,
        140,
        140,
        (1 << 8) | COLOR_METAL,
        3,
    )
    ack_uncorr = unpack_conveyor_telemetry_ack(ack_uncorr_hdr + struct.pack("<H", crc16_ccitt_false(ack_uncorr_hdr)))
    assert ack_uncorr.crc_valid and ack_uncorr.m12_metal and not ack_uncorr.m12_correlated
    print(f"  [OK] 16-byte CMD_CONVEYOR_SPEED (0x06): {cmd_run.hex(' ').upper()}")
    print(f"  [OK] 16-byte TelemetryAck CRC-16, m12_correlated bit (0x0200), hastighed ({ack.actual_mm_s:.1f} mm/s) & encoder-spalter ({ack.enc_slots}) verificeret")

    # Verificér at FAT-godkendelsesfunktionen AFVISER nødstop, stilstand og jitter >= 50 us (ingen falske grønne FAT!)
    ok_valid, _ = evaluate_fat_metrics(
        total_ticks=1000, valid_acks=1000, crc_errors=0, err_flag_frames=0,
        estop_frames=0, non_rt_after_ramp=0, max_esp_jitter_us=12,
        host_overruns=0, speed_mm_s=60.0, duration_sec=5.0,
        enc_delta_slots=33, last_actual_mm_s=60.0,
    )
    assert ok_valid, "FAT evaluator rejected a valid run!"
    ok_estop, _ = evaluate_fat_metrics(
        total_ticks=1000, valid_acks=1000, crc_errors=0, err_flag_frames=0,
        estop_frames=1000, non_rt_after_ramp=1000, max_esp_jitter_us=3,
        host_overruns=0, speed_mm_s=60.0, duration_sec=5.0,
        enc_delta_slots=0, last_actual_mm_s=0.0,
    )
    assert not ok_estop, "FAT evaluator falsely accepted STATE_ESTOP / 0 motion!"
    ok_stalled, _ = evaluate_fat_metrics(
        total_ticks=1000, valid_acks=1000, crc_errors=0, err_flag_frames=0,
        estop_frames=0, non_rt_after_ramp=0, max_esp_jitter_us=8,
        host_overruns=0, speed_mm_s=60.0, duration_sec=5.0,
        enc_delta_slots=0, last_actual_mm_s=0.0,
    )
    assert not ok_stalled, "FAT evaluator falsely accepted zero encoder motion!"
    ok_jitter, _ = evaluate_fat_metrics(
        total_ticks=1000, valid_acks=1000, crc_errors=0, err_flag_frames=0,
        estop_frames=0, non_rt_after_ramp=0, max_esp_jitter_us=50,
        host_overruns=0, speed_mm_s=60.0, duration_sec=5.0,
        enc_delta_slots=33, last_actual_mm_s=60.0,
    )
    assert not ok_jitter, "FAT evaluator falsely accepted >= 50 us jitter!"
    ok_overrun, _ = evaluate_fat_metrics(
        total_ticks=1000, valid_acks=1000, crc_errors=0, err_flag_frames=0,
        estop_frames=0, non_rt_after_ramp=0, max_esp_jitter_us=12,
        host_overruns=1, speed_mm_s=60.0, duration_sec=5.0,
        enc_delta_slots=33, last_actual_mm_s=60.0,
    )
    assert not ok_overrun, "FAT evaluator falsely accepted a host deadline overrun!"
    # Simulér 1000 ticks à 5 ms hvor SIDSTE sendetick blokerer 10 ms i ser.write -> skal tælles som overskridelse
    mon = HostDeadlineMonitor()
    t_ns = 0
    for _ in range(1000):
        mon.tick_start(t_ns)
        t_ns += 5_000_000
    mon.finish(t_ns - 5_000_000 + 10_000_000)
    assert mon.overruns == 1 and mon.max_period_us == 10000, (
        f"Last-tick deadline overrun not detected (overruns={mon.overruns}, max={mon.max_period_us})"
    )
    mon_ok = HostDeadlineMonitor()
    for k in range(1001):
        mon_ok.tick_start(k * 5_000_000) if k < 1000 else mon_ok.finish(k * 5_000_000)
    assert mon_ok.overruns == 0 and mon_ok.max_period_us == 5000
    print("  [OK] FAT-kriterier verificeret (afviser STATE_ESTOP, 0 bevægelse, >= 50 us worst-case tick-jitter og 7,5 ms deadline-overskridelse inkl. SIDSTE sendetick)")
    print("  [INFO] Offline vært-selvtest (uden seriel port) bestået — brug '--port /dev/ttyUSB0 --heavy-duty --fat-check' til live 200 Hz ESP32 hardware-FAT!")
    print("Alle Pakke 2 Rev L1 tests bestået!")


class HostDeadlineMonitor:
    """Måler værtens sendeinterval tick-for-tick INKL. afslutningen af sidste tick (7,5 ms deadline)."""

    DEADLINE_US = 7500

    def __init__(self) -> None:
        self._prev_start_ns: int | None = None
        self.max_period_us = 0
        self.overruns = 0

    def _account(self, now_ns: int) -> None:
        if self._prev_start_ns is not None:
            dt_us = int(round((now_ns - self._prev_start_ns) / 1000.0))
            self.max_period_us = max(self.max_period_us, dt_us)
            if dt_us > self.DEADLINE_US:
                self.overruns += 1

    def tick_start(self, now_ns: int) -> None:
        self._account(now_ns)
        self._prev_start_ns = now_ns

    def finish(self, now_ns: int) -> None:
        """Lukker sidste tick-interval, så en blokering i den sidste skrivning også tælles som overskridelse."""
        self._account(now_ns)
        self._prev_start_ns = None


def evaluate_fat_metrics(
    *,
    total_ticks: int,
    valid_acks: int,
    crc_errors: int,
    err_flag_frames: int,
    estop_frames: int,
    non_rt_after_ramp: int,
    max_esp_jitter_us: int,
    host_overruns: int,
    speed_mm_s: float,
    duration_sec: float,
    enc_delta_slots: int,
    last_actual_mm_s: float,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if abs(speed_mm_s) < 10.0 or duration_sec < 1.5:
        reasons.append(f"FAT kræver |speed|>=10 mm/s og duration>=1.5 s (fik {speed_mm_s:.1f} mm/s, {duration_sec:.1f} s)")
    if valid_acks < total_ticks:
        reasons.append(f"Tabte ACKs ({valid_acks}/{total_ticks})")
    if crc_errors != 0:
        reasons.append(f"CRC-fejl={crc_errors}")
    if err_flag_frames != 0:
        reasons.append(f"ESP32 fejlflag={err_flag_frames}")
    if estop_frames != 0:
        reasons.append(f"STATE_ESTOP detekteret ({estop_frames} frames) — luk NC-stopkreds før FAT!")
    if non_rt_after_ramp != 0:
        reasons.append(f"Ikke i STATE_SERIAL_RT efter opstart ({non_rt_after_ramp} frames)")
    if max_esp_jitter_us >= 50:
        reasons.append(f"ESP32 worst-case 200 Hz tick-jitter {max_esp_jitter_us} us >= 50 us")
    if host_overruns != 0:
        reasons.append(f"Værts-sendeløkke overskred 7,5 ms deadline ({host_overruns} ticks)")
    # Forventet fysisk vandring (med fradrag for 0,4 s accelerationsrampe ved 150 mm/s^2)
    eff_sec = max(0.5, duration_sec - abs(speed_mm_s) / 150.0)
    min_expected_slots = max(1, int(0.75 * (abs(speed_mm_s) * eff_sec) / MM_PER_ENC_SLOT))
    if enc_delta_slots < min_expected_slots:
        reasons.append(f"Manglende fysisk encoder-fremdrift: {enc_delta_slots} spalter < min {min_expected_slots}")
    tol_mm_s = max(8.0, 0.20 * abs(speed_mm_s))
    if abs(abs(last_actual_mm_s) - abs(speed_mm_s)) > tol_mm_s:
        reasons.append(f"Faktisk hastighed {last_actual_mm_s:.1f} mm/s afviger fra mål {speed_mm_s:.1f} mm/s")
    return (len(reasons) == 0, reasons)


def run_serial_master_loop(
    port: str,
    baudrate: int = 921600,
    duration_sec: float = 5.0,
    speed_mm_s: float = 60.0,
    gear_ratio: float = GEAR_RATIO_STD,
    fat_check: bool = False,
) -> None:
    try:
        import serial  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pyserial er ikke installeret. Installér med: pip install pyserial") from exc

    period_ns = 5_000_000
    total_ticks = max(1, int(duration_sec * 200.0))
    ramp_ticks = int((abs(speed_mm_s) / 150.0 + 0.15) * 200.0)
    seq = 0
    valid_acks = 0
    crc_errors = 0
    err_flag_frames = 0
    estop_frames = 0
    non_rt_after_ramp = 0
    max_jitter_us = 0
    host_overruns = 0
    host_max_period_us = 0
    first_enc_slots: int | None = None
    last_enc_slots: int = 0
    last_actual_mm_s: float = 0.0
    eff_steps_mm = steps_per_mm_for_gear(gear_ratio)

    print(
        f"Åbner {port} @ {baudrate} baud til Pakke 2 Transportbånd "
        f"({speed_mm_s:.1f} mm/s, GEAR_RATIO={gear_ratio:.1f} -> {eff_steps_mm:.2f} steps/mm på ESP32)..."
    )
    with serial.Serial(port=port, baudrate=baudrate, timeout=0.001) as ser:
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        ser.write(pack_conveyor_command(seq, CMD_HOME))
        home_ack = read_conveyor_ack_stream(ser, timeout_s=0.015)
        if home_ack is not None and home_ack.crc_valid:
            first_enc_slots = home_ack.enc_slots
        seq = (seq + 1) & 0xFF

        deadline = HostDeadlineMonitor()
        next_wake_ns = time.perf_counter_ns()
        for tick_idx in range(total_ticks):
            next_wake_ns += period_ns
            deadline.tick_start(time.perf_counter_ns())

            ser.write(pack_conveyor_command(seq, CMD_CONVEYOR_SPEED, target_mm_s=speed_mm_s))
            ack = read_conveyor_ack_stream(ser, timeout_s=0.004)
            if ack is not None:
                if not ack.crc_valid:
                    crc_errors += 1
                elif ack.seq_echo == seq:
                    valid_acks += 1
                    # ESP32 rapporterer worst-case maksimal jitter over ALLE mellemliggende 5 ms ticks siden forrige ACK!
                    max_jitter_us = max(max_jitter_us, ack.loop_jitter_us)
                    if ack.error_flags != ERR_NONE:
                        err_flag_frames += 1
                    if ack.state == STATE_ESTOP:
                        estop_frames += 1
                    if tick_idx >= ramp_ticks and ack.state != STATE_SERIAL_RT:
                        non_rt_after_ramp += 1
                    if first_enc_slots is None:
                        first_enc_slots = ack.enc_slots
                    last_enc_slots = ack.enc_slots
                    last_actual_mm_s = ack.actual_mm_s
            seq = (seq + 1) & 0xFF
            while time.perf_counter_ns() < next_wake_ns:
                pass

        # Mål også afslutningen af SIDSTE sendetick (fanger blokering i sidste ser.write/læsning!)
        deadline.finish(time.perf_counter_ns())
        host_overruns = deadline.overruns
        host_max_period_us = deadline.max_period_us

        # Stop båndet sikkert ved afslutning
        ser.write(pack_conveyor_command(seq, CMD_CONVEYOR_SPEED, target_mm_s=0.0))
        _ = read_conveyor_ack_stream(ser, timeout_s=0.010)

    enc_delta = (last_enc_slots - (first_enc_slots or 0)) & 0x7FFF
    print(
        f"Færdig: {valid_acks}/{total_ticks} gyldige 200 Hz ACKs "
        f"(CRC={crc_errors}, fejlflag={err_flag_frames}, ESTOP={estop_frames}, "
        f"enc_delta={enc_delta} spalter, v_slut={last_actual_mm_s:.1f} mm/s, "
        f"ESP32_worst_jitter={max_jitter_us} us, host_max_dt={host_max_period_us} us)."
    )
    if fat_check:
        passed, reasons = evaluate_fat_metrics(
            total_ticks=total_ticks,
            valid_acks=valid_acks,
            crc_errors=crc_errors,
            err_flag_frames=err_flag_frames,
            estop_frames=estop_frames,
            non_rt_after_ramp=non_rt_after_ramp,
            max_esp_jitter_us=max_jitter_us,
            host_overruns=host_overruns,
            speed_mm_s=speed_mm_s,
            duration_sec=duration_sec,
            enc_delta_slots=enc_delta,
            last_actual_mm_s=last_actual_mm_s,
        )
        if not passed:
            raise SystemExit("[FAIL] LIVE 200 HZ HARDWARE-FAT FEJLEDE: " + "; ".join(reasons))
        print(
            "[PASS] LIVE 200 HZ HARDWARE-FAT BESTÅET "
            "(STATE_SERIAL_RT aktiv, fysisk encoder-vandring verificeret, 100% ACK, 0 CRC-fejl, worst-case tick-jitter < 50 us)!"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AAMS Pakke 2 200 Hz Conveyor Serial Master")
    parser.add_argument("--test", action="store_true", help="Kør offline protokol- og kinematik-selvtest (uden seriel port)")
    parser.add_argument("--fat-check", action="store_true", help="Håndhæv live 200 Hz hardware-FAT krav (0 CRC-fejl, 100%% ACK, jitter < 50 us) på --port")
    parser.add_argument("--port", type=str, default="", help="Seriel port til fysisk ESP32 (fx /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=921600, help="Baudrate (default: 921600)")
    parser.add_argument("--speed", type=float, default=60.0, help="Båndhastighed i mm/s (default: 60.0)")
    parser.add_argument("--duration", type=float, default=5.0, help="Varighed i sekunder")
    parser.add_argument("--version", type=int, choices=[300, 450, 600], default=300, help="Modulær båndlængde i mm (300/450/600)")
    parser.add_argument("--gear-ratio", type=float, choices=[1.0, 3.0], default=1.0, help="Udveksling: 1.0 (Standard) eller 3.0 (Heavy-Duty 17T:51T)")
    parser.add_argument("--heavy-duty", action="store_true", help="Genvej for --gear-ratio 3.0 (Heavy-Duty 3:1)")
    args = parser.parse_args()
    sel_gear = GEAR_RATIO_HD_3TO1 if args.heavy_duty else args.gear_ratio
    if args.port:
        run_serial_master_loop(
            port=args.port,
            baudrate=args.baud,
            duration_sec=args.duration,
            speed_mm_s=args.speed,
            gear_ratio=sel_gear,
            fat_check=args.fat_check,
        )
    elif args.fat_check:
        raise SystemExit("--fat-check kræver tilsluttet ESP32 via '--port /dev/ttyUSB0'!")
    elif args.test:
        for g in (GEAR_RATIO_STD, GEAR_RATIO_HD_3TO1):
            for v in (300, 450, 600):
                run_self_tests(v, gear_ratio=g)
    else:
        run_self_tests(args.version, gear_ratio=sel_gear)
