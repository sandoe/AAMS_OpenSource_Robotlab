#!/usr/bin/env python3
"""
AAMS Pakke 5 — 4-Akset SCARA Robot (RRPR, Rev A)
Python Control Client & CLI (USB Serial + Modbus TCP)

Understøtter:
  - USB Serial CLI (115200 baud)
  - W5500 Modbus TCP (Holding Registers 40001..40010, port 502)
  - Eksakt analytisk SCARA IK/FK verificering (--test)
  - 3-Puck Pick & Place demo-sekvens (--demo)
  - Conveyor Rev K2 handover-hjælper (--conveyor-handover)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from typing import Any, Optional

# =============================================================================
# Kinematiske konstanter (SSOT: scara_params.yaml)
# =============================================================================
L1_MM = 150.0
L2_MM = 130.0
J1_OFFSET_X_MM = 62.0
MIN_REACH_MM = 108.7
MAX_REACH_MM = 280.0

Z_MIN_MM = 15.0
Z_MAX_MM = 175.0
Z_TRAY_PUCK_MM = 17.0       # SCARA_11_Workpiece_Sorting_Base puck-højde
Z_CONVEYOR_K2_MM = 136.0    # Pakke 2 Transportbånd Rev K2 puck-højde
Z_CLEARANCE_MM = 170.0      # Sikker transithøjde over transportbånd

J1_RANGE_DEG = (-125.0, 125.0)
J2_RANGE_DEG = (-135.0, 135.0)
J4_RANGE_DEG = (-180.0, 180.0)

# Modbus TCP Holding Register offsets (0-baseret for 40001..40010)
REG_CMD_MODE = 0
REG_TARGET_X_MM = 1
REG_TARGET_Y_MM = 2
REG_TARGET_Z_MM = 3
REG_TARGET_PHI_DEG = 4
REG_TOOL_CMD = 5
REG_ELBOW_CFG = 6
REG_STATUS_FLAGS = 7
REG_ACTUAL_X_MM = 8
REG_ACTUAL_Z_MM = 9

CMD_IDLE = 0
CMD_MOVE = 1
CMD_HOME = 2
CMD_DEMO = 3
CMD_ESTOP = 4
CMD_RESET = 5
CMD_PLAY_WP = 6

ST_HOMED = 1 << 0
ST_MOVING = 1 << 1
ST_IN_POSITION = 1 << 2
ST_IK_ERROR = 1 << 3
ST_STALL_DETECTED = 1 << 4
ST_ESTOP_ACTIVE = 1 << 5
ST_TOOL_ACTIVE = 1 << 6
ST_DEMO_RUNNING = 1 << 7


@dataclass(frozen=True)
class ScaraIKResult:
    valid: bool
    theta1_deg: float = 0.0
    theta2_deg: float = 0.0
    z_mm: float = 0.0
    theta4_deg: float = 0.0
    error: str = "OK"


def _wrap_180(deg: float) -> float:
    while deg > 180.0:
        deg -= 360.0
    while deg < -180.0:
        deg += 360.0
    return deg


def _to_u16(val: int) -> int:
    return int(val) & 0xFFFF


def _from_i16(val: int) -> int:
    val &= 0xFFFF
    return val - 0x10000 if val >= 0x8000 else val


def solve_scara_ik(
    x: float,
    y: float,
    z: float,
    phi_deg: float = 0.0,
    elbow_right: bool = True,
) -> ScaraIKResult:
    """Eksakt analytisk 2-leddet SCARA Invers Kinematik med håndledskompensation."""
    if not (Z_MIN_MM <= z <= Z_MAX_MM):
        return ScaraIKResult(False, error=f"Z={z:.1f} uden for [{Z_MIN_MM}..{Z_MAX_MM}] mm")

    dx = x - J1_OFFSET_X_MM
    dy = y
    r2 = dx * dx + dy * dy
    r = math.sqrt(r2)

    if r < MIN_REACH_MM or r > MAX_REACH_MM:
        return ScaraIKResult(
            False,
            error=f"XY radius r={r:.1f} mm uden for [{MIN_REACH_MM}..{MAX_REACH_MM}] mm",
        )

    cos_t2 = (r2 - L1_MM * L1_MM - L2_MM * L2_MM) / (2.0 * L1_MM * L2_MM)
    if cos_t2 < -1.0001 or cos_t2 > 1.0001:
        return ScaraIKResult(False, error="IK uopløselig (cos(theta2) uden for [-1, 1])")

    cos_t2 = max(-1.0, min(1.0, cos_t2))
    sin_t2_abs = math.sqrt(max(0.0, 1.0 - cos_t2 * cos_t2))
    theta2_rad = -math.atan2(sin_t2_abs, cos_t2) if elbow_right else math.atan2(sin_t2_abs, cos_t2)

    k1 = L1_MM + L2_MM * math.cos(theta2_rad)
    k2 = L2_MM * math.sin(theta2_rad)
    theta1_rad = math.atan2(dy, dx) - math.atan2(k2, k1)

    t1_deg = _wrap_180(math.degrees(theta1_rad))
    t2_deg = _wrap_180(math.degrees(theta2_rad))
    t4_deg = _wrap_180(phi_deg - t1_deg - t2_deg)

    if not (J1_RANGE_DEG[0] <= t1_deg <= J1_RANGE_DEG[1]):
        return ScaraIKResult(False, error=f"J1={t1_deg:.1f}° uden for {J1_RANGE_DEG}")
    if not (J2_RANGE_DEG[0] <= t2_deg <= J2_RANGE_DEG[1]):
        return ScaraIKResult(False, error=f"J2={t2_deg:.1f}° uden for {J2_RANGE_DEG}")
    if not (J4_RANGE_DEG[0] <= t4_deg <= J4_RANGE_DEG[1]):
        return ScaraIKResult(False, error=f"J4={t4_deg:.1f}° uden for {J4_RANGE_DEG}")

    return ScaraIKResult(True, t1_deg, t2_deg, z, t4_deg, "OK")


def solve_scara_fk(theta1_deg: float, theta2_deg: float, theta4_deg: float) -> tuple[float, float, float]:
    """Fremadrettet SCARA kinematik -> (x_mm, y_mm, phi_deg)."""
    t1 = math.radians(theta1_deg)
    t12 = math.radians(theta1_deg + theta2_deg)
    x = J1_OFFSET_X_MM + L1_MM * math.cos(t1) + L2_MM * math.cos(t12)
    y = L1_MM * math.sin(t1) + L2_MM * math.sin(t12)
    phi = _wrap_180(theta1_deg + theta2_deg + theta4_deg)
    return x, y, phi


class ScaraClient:
    """Klient til AAMS Pakke 5 SCARA Robot over USB Serial eller Modbus TCP."""

    def __init__(
        self,
        port: Optional[str] = None,
        baud: int = 115200,
        host: Optional[str] = None,
        modbus_port: int = 502,
        timeout: float = 2.0,
    ) -> None:
        if bool(port) == bool(host):
            raise ValueError("Angiv enten 'port' (USB Serial) eller 'host' (Modbus TCP).")
        self.mode = "serial" if port else "modbus"
        self.port = port
        self.baud = baud
        self.host = host
        self.modbus_port = modbus_port
        self.timeout = timeout
        self._ser: Any = None
        self._mb: Any = None

    def connect(self) -> None:
        if self.mode == "serial":
            import serial  # type: ignore

            self._ser = serial.Serial(self.port, self.baud, timeout=self.timeout)
            time.sleep(1.5)  # ESP32 auto-reset settling
            self._ser.reset_input_buffer()
        else:
            from pymodbus.client import ModbusTcpClient  # type: ignore

            self._mb = ModbusTcpClient(self.host, port=self.modbus_port, timeout=self.timeout)
            if not self._mb.connect():
                raise ConnectionError(f"Kunne ikke forbinde til Modbus TCP {self.host}:{self.modbus_port}")

    def close(self) -> None:
        if self._ser is not None:
            self._ser.close()
            self._ser = None
        if self._mb is not None:
            self._mb.close()
            self._mb = None

    def __enter__(self) -> "ScaraClient":
        self.connect()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def _serial_cmd(self, cmd: str) -> str:
        assert self._ser is not None
        self._ser.write((cmd.strip() + "\n").encode("utf-8"))
        self._ser.flush()
        line = self._ser.readline().decode("utf-8", errors="replace").strip()
        return line

    def home(self) -> str:
        if self.mode == "serial":
            return self._serial_cmd("HOME")
        res = self._mb.write_register(REG_CMD_MODE, CMD_HOME)
        if res.isError():
            raise RuntimeError(f"Modbus HOME fejl: {res}")
        return "OK HOME (Modbus)"

    def grip(self, pct: int, aux_on: bool = False) -> str:
        pct = max(0, min(100, int(pct)))
        if self.mode == "serial":
            r1 = self._serial_cmd(f"GRIP {pct}")
            r2 = self._serial_cmd(f"AUX {1 if aux_on else 0}")
            return f"{r1} | {r2}"
        tool_val = pct | (0x0100 if aux_on else 0)
        res = self._mb.write_register(REG_TOOL_CMD, tool_val)
        if res.isError():
            raise RuntimeError(f"Modbus TOOL fejl: {res}")
        return f"OK TOOL grip={pct}% aux={int(aux_on)}"

    def move(
        self,
        x: float,
        y: float,
        z: float,
        phi_deg: float = 0.0,
        elbow_right: bool = True,
        grip_pct: Optional[int] = None,
        aux_on: bool = False,
        wait: bool = True,
    ) -> str:
        ik = solve_scara_ik(x, y, z, phi_deg, elbow_right)
        if not ik.valid:
            raise ValueError(f"Ugyldig SCARA-destination ({x}, {y}, {z}, {phi_deg}): {ik.error}")

        if self.mode == "serial":
            cfg = "R" if elbow_right else "L"
            resp = self._serial_cmd(f"MOVE {x:.1f} {y:.1f} {z:.1f} {phi_deg:.1f} {cfg}")
            if grip_pct is not None:
                self.grip(grip_pct, aux_on)
            if wait:
                self.wait_until_idle()
            return resp

        tool_val = (max(0, min(100, int(grip_pct))) if grip_pct is not None else 0) | (0x0100 if aux_on else 0)
        regs = [
            CMD_MOVE,
            _to_u16(round(x)),
            _to_u16(round(y)),
            _to_u16(round(z)),
            _to_u16(round(phi_deg)),
            tool_val,
            1 if elbow_right else 0,
        ]
        res = self._mb.write_registers(REG_CMD_MODE, regs)
        if res.isError():
            raise RuntimeError(f"Modbus MOVE fejl: {res}")
        if wait:
            self.wait_until_idle()
        return f"OK MOVE ({x:.1f}, {y:.1f}, {z:.1f}, {phi_deg:.1f})"

    def status(self) -> dict[str, Any]:
        if self.mode == "serial":
            raw = self._serial_cmd("STATUS")
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return {"raw": raw}

        rr = self._mb.read_holding_registers(REG_CMD_MODE, count=10)
        if rr.isError():
            raise RuntimeError(f"Modbus STATUS fejl: {rr}")
        regs = rr.registers
        flags = regs[REG_STATUS_FLAGS]
        return {
            "x": float(_from_i16(regs[REG_ACTUAL_X_MM])),
            "z": float(_from_i16(regs[REG_ACTUAL_Z_MM])),
            "homed": bool(flags & ST_HOMED),
            "moving": bool(flags & ST_MOVING),
            "in_position": bool(flags & ST_IN_POSITION),
            "ik_err": bool(flags & ST_IK_ERROR),
            "stall": bool(flags & ST_STALL_DETECTED),
            "estop": bool(flags & ST_ESTOP_ACTIVE),
            "tool_active": bool(flags & ST_TOOL_ACTIVE),
            "demo_running": bool(flags & ST_DEMO_RUNNING),
            "status_flags": flags,
        }

    def wait_until_idle(self, timeout_s: float = 12.0, poll_s: float = 0.15) -> None:
        deadline = time.monotonic() + timeout_s
        time.sleep(poll_s)
        while time.monotonic() < deadline:
            st = self.status()
            if not st.get("moving", False):
                return
            time.sleep(poll_s)
        raise TimeoutError("Timeout under venten på at SCARA afslutter bevægelse.")

    def run_3puck_demo(self) -> None:
        """Kører 3-puck Pick & Place sekvens på SCARA_11 sorteringsbakken (Z = 17 mm)."""
        picks = [
            (200.0, -70.0, 200.0, 70.0, 90.0),
            (245.0, 0.0, 170.0, 95.0, 45.0),
            (215.0, -45.0, 230.0, 45.0, 0.0),
        ]
        print("[DEMO] Starter 3-puck Pick & Place sekvens...")
        self.move(210.0, 0.0, 150.0, 0.0, grip_pct=0)
        for idx, (px, py, dx, dy, place_phi) in enumerate(picks, start=1):
            print(f"[DEMO] Puck {idx}: ({px}, {py}) -> ({dx}, {dy}), phi={place_phi}°")
            self.move(px, py, 95.0, 0.0, grip_pct=0)
            self.move(px, py, Z_TRAY_PUCK_MM, 0.0, grip_pct=0)
            self.grip(85)
            time.sleep(0.25)
            self.move(px, py, 105.0, 0.0, grip_pct=85)
            self.move(dx, dy, 105.0, place_phi, grip_pct=85)
            self.move(dx, dy, Z_TRAY_PUCK_MM, place_phi, grip_pct=85)
            self.grip(0)
            time.sleep(0.25)
            self.move(dx, dy, 105.0, 0.0, grip_pct=0)
        self.move(210.0, 0.0, 150.0, 0.0, grip_pct=0)
        print("[DEMO] 3-puck Pick & Place færdig!")

    def conveyor_rev_k2_handover(
        self,
        pick_xy: tuple[float, float] = (220.0, -90.0),
        place_xy: tuple[float, float] = (220.0, 70.0),
        place_phi: float = 0.0,
        use_aux_magnet: bool = False,
    ) -> None:
        """
        Handover-hjælper til Pakke 2 Transportbånd Rev K2:
          1. Nærmer sig over båndet ved Z = 170 mm (klarer bånd + puck ved 136 mm).
          2. Sænker til puck-højde Z = 136 mm og griber (eller aktiverer magnet/sugekop).
          3. Løfter fri til Z = 170 mm og placerer på SCARA_11 sorteringsbakke ved Z = 17 mm.
        """
        px, py = pick_xy
        dx, dy = place_xy
        print(f"[HANDOVER] Henter puck fra Conveyor Rev K2 ved ({px}, {py}, Z={Z_CONVEYOR_K2_MM} mm)...")
        self.move(px, py, Z_CLEARANCE_MM, 0.0, grip_pct=0, aux_on=False)
        self.move(px, py, Z_CONVEYOR_K2_MM, 0.0, grip_pct=0, aux_on=False)
        self.grip(0 if use_aux_magnet else 85, aux_on=use_aux_magnet)
        time.sleep(0.3)
        self.move(px, py, Z_CLEARANCE_MM, 0.0, grip_pct=0 if use_aux_magnet else 85, aux_on=use_aux_magnet)

        print(f"[HANDOVER] Placerer puck på sorteringsbakke ved ({dx}, {dy}, Z={Z_TRAY_PUCK_MM} mm)...")
        self.move(dx, dy, Z_CLEARANCE_MM, place_phi, grip_pct=0 if use_aux_magnet else 85, aux_on=use_aux_magnet)
        self.move(dx, dy, Z_TRAY_PUCK_MM, place_phi, grip_pct=0 if use_aux_magnet else 85, aux_on=use_aux_magnet)
        self.grip(0, aux_on=False)
        time.sleep(0.25)
        self.move(dx, dy, 120.0, 0.0, grip_pct=0, aux_on=False)
        print("[HANDOVER] Conveyor Rev K2 handover gennemført.")


def run_self_test() -> int:
    """Offline matematisk selvtest af SCARA IK/FK og arbejdsområdebeskyttelse."""
    test_poses = [
        (210.0, 0.0, 150.0, 0.0, True),
        (200.0, -70.0, 17.0, 45.0, True),
        (200.0, 70.0, 136.0, -90.0, False),
        (245.0, 0.0, 175.0, 120.0, True),
        (170.0, 95.0, 15.0, -45.0, False),
    ]
    for x, y, z, phi, elbow_r in test_poses:
        ik = solve_scara_ik(x, y, z, phi, elbow_r)
        assert ik.valid, f"IK fejlede uventet for {(x, y, z, phi, elbow_r)}: {ik.error}"
        fx, fy, fphi = solve_scara_fk(ik.theta1_deg, ik.theta2_deg, ik.theta4_deg)
        assert abs(fx - x) < 1e-6, f"FK X-afvigelse: {fx} != {x}"
        assert abs(fy - y) < 1e-6, f"FK Y-afvigelse: {fy} != {y}"
        assert abs(_wrap_180(fphi - phi)) < 1e-6, f"FK Phi-afvigelse: {fphi} != {phi}"

    # Verificér grænsebeskyttelse
    assert not solve_scara_ik(400.0, 0.0, 100.0).valid, "Burde afvise X uden for rækkevidde"
    assert not solve_scara_ik(70.0, 0.0, 100.0).valid, "Burde afvise punkt inden for min_reach"
    assert not solve_scara_ik(210.0, 0.0, 5.0).valid, "Burde afvise Z < 15 mm"
    assert not solve_scara_ik(210.0, 0.0, 190.0).valid, "Burde afvise Z > 175 mm"

    print("OK: Alle SCARA IK/FK round-trip og grænsetests bestået!")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="AAMS Pakke 5 SCARA Robot — Python Control Client")
    parser.add_argument("--test", action="store_true", help="Kør offline IK/FK selvtest (uden hardware)")
    parser.add_argument("--port", help="USB Serial port (fx /dev/ttyUSB0 eller COM5)")
    parser.add_argument("--baud", type=int, default=115200, help="Serial baudrate (default: 115200)")
    parser.add_argument("--host", help="Modbus TCP IP-adresse (fx 192.168.10.55)")
    parser.add_argument("--modbus-port", type=int, default=502, help="Modbus TCP port (default: 502)")

    parser.add_argument("--home", action="store_true", help="Udfør StallGuard4 sensorløs Z-homing")
    parser.add_argument("--move", nargs=4, type=float, metavar=("X", "Y", "Z", "PHI"), help="Flyt TCP til (X,Y,Z,PHI)")
    parser.add_argument("--elbow-left", action="store_true", help="Brug albue-venstre konfiguration")
    parser.add_argument("--grip", type=int, help="Sæt griber 0..100%%")
    parser.add_argument("--aux", action="store_true", help="Tænd sugekop/elektromagnet MOSFET")
    parser.add_argument("--status", action="store_true", help="Læs og udskriv robotstatus")
    parser.add_argument("--demo", action="store_true", help="Kør 3-puck Pick & Place demo")
    parser.add_argument("--conveyor-handover", action="store_true", help="Kør Conveyor Rev K2 handover-sekvens")
    args = parser.parse_args()

    if args.test:
        return run_self_test()

    if not args.port and not args.host:
        parser.error("Angiv --test, --port /dev/ttyUSB0 eller --host 192.168.10.55")

    with ScaraClient(port=args.port, baud=args.baud, host=args.host, modbus_port=args.modbus_port) as robot:
        if args.home:
            print(robot.home())
        if args.move:
            x, y, z, phi = args.move
            print(robot.move(x, y, z, phi, elbow_right=not args.elbow_left, grip_pct=args.grip, aux_on=args.aux))
        elif args.grip is not None:
            print(robot.grip(args.grip, aux_on=args.aux))
        if args.demo:
            robot.run_3puck_demo()
        if args.conveyor_handover:
            robot.conveyor_rev_k2_handover(use_aux_magnet=args.aux)
        if args.status or not any([args.home, args.move, args.grip is not None, args.demo, args.conveyor_handover]):
            print(json.dumps(robot.status(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
