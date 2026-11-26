#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Deterministisk 200 Hz Conveyor Serial Master & Verifikationssuite
==============================================================================
Kommunikerer med det 300/450/600 mm modulære kæde-transportbånd (Rev K, C=240/390/540 mm)
over aktiv USB-C High-Speed Serial (921600 baud, 8N1; W5500 SPI-hardware reserveret til 3. sem. LAN-modul)
med den fælles 16-byte binære C-struct protokol og CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF).

Eksakte Rev K Mekaniske & Kinematiske Konstanter:
  - Total rammelængde (CONV_01/02):        L_TOTAL    = 300.0 / 450.0 / 600.0 mm
  - Center-til-center akselafstand:        L_CC       = 240.0 / 390.0 / 540.0 mm
  - Bånddæk / V-Slot kote:                 DECK_Z     = 82.0 mm | VSLOT_Z = 56.0 mm
  - Kædestrammer-slædevandring (CONV_14):  [-0.5, +1.5] mm (4x 608ZZ + skiver/kraver)
  - Kæde (CONV_06_Chain_Link, 44/64/84):   p_chain    = 15.0 mm (loop = 660 / 960 / 1260 mm)
  - Driv-/Medløbertandhjul (CONV_04/05):   Z          = 12 tænder (R_pitch = 28.98 mm)
  - Båndvandring pr. motoromdrejning:      C_pitch    = 12 * 15.0 = 180.0 mm/omdr
  - Stepper-opløsning (200 * 16 usteps):   STEPS_MM   = 3200 / 180.0 = 17.777778 steps/mm
  - 20-slids Optisk Encoder (CONV_08):     MM_SLOT    = 180.0 / 20 = 9.00 mm/spalte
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

# Eksakte Rev K konstanter (Version S=300mm, Version M=450mm, Version L=600mm)
CONVEYOR_VERSIONS_MM = {
    300: {"cc_mm": 240.0, "chain_links": 44, "vslot_mm": 188.0, "mid_segments": 0},
    450: {"cc_mm": 390.0, "chain_links": 64, "vslot_mm": 338.0, "mid_segments": 1},
    600: {"cc_mm": 540.0, "chain_links": 84, "vslot_mm": 488.0, "mid_segments": 2},
}
CONV_TOTAL_LEN_MM = 300.0
CONV_CC_MM = 240.0
DECK_Z_MM = 82.0
VSLOT_Z_MM = 56.0
TENSIONER_MIN_MM = -0.5
TENSIONER_MAX_MM = 1.5
CONV_CHAIN_LINKS = 44
CONV_PITCH_MM = 15.0
SPROCKET_TEETH = 12
SPROCKET_PITCH_RADIUS_MM = CONV_PITCH_MM / (2.0 * math.sin(math.pi / SPROCKET_TEETH))  # 28.9778 mm
SPROCKET_PITCH_MM_REV = SPROCKET_TEETH * CONV_PITCH_MM  # 180.0 mm/omdr
MICROSTEPS_PER_REV = 3200.0
STEPS_PER_MM = MICROSTEPS_PER_REV / SPROCKET_PITCH_MM_REV  # 17.777778 steps/mm
ENCODER_SLOTS_PER_REV = 20
MM_PER_ENC_SLOT = SPROCKET_PITCH_MM_REV / ENCODER_SLOTS_PER_REV  # 9.00 mm/spalte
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


def run_self_tests(version_mm: int = 300) -> None:
    cfg_sel = CONVEYOR_VERSIONS_MM[version_mm]
    print(f"Kører Pakke 2 ({version_mm}.0 mm Kæde-Transportbånd Rev K, C={cfg_sel['cc_mm']:.1f} mm) protokol- og kinematik-verifikation...")
    assert abs(DECK_Z_MM - 82.0) < 1e-9
    assert abs(VSLOT_Z_MM - 56.0) < 1e-9
    assert abs(SENSOR_SPACING_MM - 25.0) < 1e-9
    assert abs(TENSIONER_MAX_MM - 1.5) < 1e-9
    assert abs(PUCK_M601_PAUSE_Z_MM - 17.20) < 1e-9
    assert abs(SPROCKET_PITCH_MM_REV - 180.0) < 1e-9
    assert abs(STEPS_PER_MM - (3200.0 / 180.0)) < 1e-9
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
        f"  [OK] Kinematik: L_total={version_mm:.1f} mm, C={cfg_sel['cc_mm']:.1f} mm, "
        f"44/64/84 led * 15.0 mm = 660/960/1260 mm loop, Z=12 -> {SPROCKET_PITCH_MM_REV:.1f} mm/omdr, "
        f"{STEPS_PER_MM:.4f} usteps/mm, {MM_PER_ENC_SLOT:.2f} mm/spalte"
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
    print("Alle Pakke 2 Rev K tests bestået!")


def run_serial_master_loop(port: str, baudrate: int = 921600, duration_sec: float = 5.0, speed_mm_s: float = 60.0) -> None:
    try:
        import serial  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pyserial er ikke installeret. Installér med: pip install pyserial") from exc

    period_ns = 5_000_000
    total_ticks = max(1, int(duration_sec * 200.0))
    seq = 0
    valid_acks = 0

    print(f"Åbner {port} @ {baudrate} baud til Pakke 2 Transportbånd ({speed_mm_s:.1f} mm/s)...")
    with serial.Serial(port=port, baudrate=baudrate, timeout=0.001) as ser:
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        ser.write(pack_conveyor_command(seq, CMD_HOME))
        _ = read_conveyor_ack_stream(ser, timeout_s=0.010)
        seq = (seq + 1) & 0xFF

        next_wake_ns = time.perf_counter_ns()
        for _ in range(total_ticks):
            next_wake_ns += period_ns
            ser.write(pack_conveyor_command(seq, CMD_CONVEYOR_SPEED, target_mm_s=speed_mm_s))
            ack = read_conveyor_ack_stream(ser, timeout_s=0.004)
            if ack is not None and ack.crc_valid and ack.seq_echo == seq:
                valid_acks += 1
            seq = (seq + 1) & 0xFF
            while time.perf_counter_ns() < next_wake_ns:
                pass

    print(f"Færdig: {valid_acks}/{total_ticks} gyldige 200 Hz Conveyor ACKs modtaget.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AAMS Pakke 2 200 Hz Conveyor Serial Master")
    parser.add_argument("--test", action="store_true", help="Kør protokol- og kinematik-selvtest")
    parser.add_argument("--port", type=str, default="", help="Seriel port (fx /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=921600, help="Baudrate (default: 921600)")
    parser.add_argument("--speed", type=float, default=60.0, help="Båndhastighed i mm/s (default: 60.0)")
    parser.add_argument("--duration", type=float, default=5.0, help="Varighed i sekunder")
    parser.add_argument("--version", type=int, choices=[300, 450, 600], default=300, help="Modulær båndlængde i mm (300/450/600)")
    args = parser.parse_args()
    if args.port:
        run_serial_master_loop(port=args.port, baudrate=args.baud, duration_sec=args.duration, speed_mm_s=args.speed)
    else:
        for v in ([300, 450, 600] if args.test else [args.version]):
            run_self_tests(v)
