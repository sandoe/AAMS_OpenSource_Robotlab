#!/usr/bin/env python3
"""
Demo-script: Styr 6-DOF, Clavel Delta og Conveyor samtidigt fra Python!
Åbn først http://localhost:8080 i din browser, og kør derefter:
    python3 examples/demo_cell_control.py
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aams_sim_client import AAMSRobotLabSim


def report(step_name: str, cols: list) -> None:
    if cols:
        print(f"[KOLLISION!] {step_name}:")
        for c in cols:
            print(f"   ⚠ {c['type']}: {c['geom1']} ↔ {c['geom2']} ({c['penetration_mm']} mm)")
    else:
        print(f"[OK — 0 kollisioner] {step_name}")


def main() -> None:
    sim = AAMSRobotLabSim("http://localhost:8095")
    sim.reset()
    print("=== AAMS Robotlab — Python Celle-Demo (6-DOF + Delta + Conveyor) ===")

    # 1. Start transportbåndet og følg sensorerne
    sim.set_conveyor(speed_mm_s=55.0, stop_on_detect=False)
    sim.set_6dof_joints(j1=35, j2=22, j3=-35, j4=0, j5=18, j6=0, gripper=60.0)
    sim.set_delta_xyz(x_mm=0.0, y_mm=0.0, z_eff_mm=155.0, gripper=25.0)
    report("Trin 1: Kør til klar-position + start bånd", sim.wait_and_check(1.8))

    st = sim.get_state()
    print(
        f"   Conveyor: RGB={st['conveyor']['sensor_rgb']} | "
        f"M12 Metal={st['conveyor']['sensor_metal']} | "
        f"Encoder={st['conveyor']['encoder_slots']} spalter"
    )

    # 2. Delta dykker ned over pluk-zonen og flytter mod rød sorteringsbakke
    sim.set_delta_xyz(x_mm=0.0, y_mm=0.0, z_eff_mm=125.0, gripper=80.0)
    report("Trin 2: Delta ned over båndet (pluk)", sim.wait_and_check(1.2))

    sim.set_delta_xyz(x_mm=0.0, y_mm=-55.0, z_eff_mm=145.0, gripper=80.0)
    sim.set_6dof_joints(j1=-40, j2=25, j3=-45, j4=20, j5=25, j6=0, gripper=45.0)
    report("Trin 3: Delta mod rød bakke + 6-DOF svinger til indfødning", sim.wait_and_check(1.6))

    # 3. Stop båndet og returner pænt til hjemmeposition
    sim.set_conveyor(speed_mm_s=0.0)
    sim.set_delta_xyz(x_mm=0.0, y_mm=0.0, z_eff_mm=145.0, gripper=25.0)
    sim.set_6dof_joints(j1=0, j2=15, j3=-25, j4=0, j5=10, j6=0, gripper=45.0)
    report("Trin 4: Retur til sikker hjemmeposition", sim.wait_and_check(1.5))
    print("=== Demo færdig! ===")


if __name__ == "__main__":
    main()
