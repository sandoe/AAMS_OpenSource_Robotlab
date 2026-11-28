#!/usr/bin/env python3
"""
Automatisk kollisions- & bevægelsestest mod AAMS Robotlab Docker-simulatoren.
Verificerer at MuJoCo fanger:
  1) Fri bevægelse -> 0 kollisioner (PASS)
  2) 6-DOF kørt ned i bordplanet -> BORDKOLLISION detekteret (PASS)
  3) 6-DOF kørt ind i transportbåndet -> KRYDSKOLLISION detekteret (PASS)
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aams_sim_client import AAMSRobotLabSim


def main() -> None:
    sim = AAMSRobotLabSim("http://localhost:8095")
    sim.reset()

    # Test 1: Fri bevægelse
    sim.set_6dof_joints(j1=0, j2=15, j3=-25, j4=0, j5=10, j6=0)
    sim.set_delta_xyz(0, 0, 145)
    c1 = sim.wait_and_check(0.8)
    assert len(c1) == 0, f"Forventede 0 kollisioner i hjemmeposition, fik: {c1}"
    print("[PASS] Test 1: Hjemmeposition har 0 kollisioner.")

    # Test 2: Provokér bordkollision (6-DOF kører hårdt nedad i Z < 0)
    sim.set_6dof_joints(j1=-90, j2=90, j3=50, j4=0, j5=45, j6=0)
    c2 = sim.wait_and_check(1.6)
    assert any(c["type"] == "BORDKOLLISION" for c in c2), f"Forventede BORDKOLLISION, fik: {c2}"
    print(f"[PASS] Test 2: Bordkollision detekteret ({c2[0]['geom1']} <-> {c2[0]['geom2']}, {c2[0]['penetration_mm']} mm).")

    # Test 3: Provokér krydskollision med transportbåndet
    sim.reset()
    sim.set_6dof_joints(j1=32, j2=78, j3=32, j4=0, j5=10, j6=0)
    c3 = sim.wait_and_check(1.6)
    assert any(c["type"] == "KRYDSKOLLISION" for c in c3), f"Forventede KRYDSKOLLISION, fik: {c3}"
    print(f"[PASS] Test 3: Krydskollision detekteret ({c3[0]['geom1']} <-> {c3[0]['geom2']}, {c3[0]['penetration_mm']} mm).")

    sim.reset()
    print("=== ALLE 3 KOLLISIONSTESTS BESTÅET (100 % PASS) ===")


if __name__ == "__main__":
    main()
