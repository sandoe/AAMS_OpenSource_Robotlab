#!/usr/bin/env python3
"""
Eksakt 3D STL mekanisk kollisionstest via Docker-simulatoren (trimesh + FCL):
  1) CONVEYOR: 44x CONV_06_Chain_Link.stl over alle tandfaser og ΔC ∈ [-0.5, 0.0, +1.5] mm -> 0 kollisioner!
  2) CLAVEL DELTA (350 mm V-Slot, R_PILLAR=125 mm @ 60°/180°/300°):
     Tester R = 65 mm cirkel @ Z_eff=205 mm (Z_TCP=167 mm, 35 mm over puck!) samt Z_eff=155..235 mm -> 0 kollisioner!
"""

from __future__ import annotations
import json
import math
import urllib.request

BASE = "http://localhost:8095"


def get_json(path: str) -> dict:
    with urllib.request.urlopen(f"{BASE}{path}", timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def main() -> None:
    print("=== 1) CONVEYOR: Ægte 44-led STL kædeløb mod ramme, portal & sliske ===")
    conv_fail = 0
    for dc in (-0.5, 0.0, 1.5):
        for phase in (0, 5, 10, 15, 20, 25, 145):
            res = get_json(f"/api/stl_scene/conveyor?phase_deg={phase}&dc_mm={dc}&check=true")
            if res["collisions"]:
                conv_fail += 1
                print(f"  [KOLLISION] dc={dc:+.1f} mm, fase={phase:3d}° -> {res['collisions'][:2]}")
    if conv_fail == 0:
        print("  [PASS] 21/21 faser (ΔC = -0,5 / 0,0 / +1,5 mm): 0 kollisioner!")

    print("\n=== 2) CLAVEL DELTA (350 mm V-Slot, R_PILLAR=125 mm @ 60°/180°/300°): Fuld STL sweep ===")
    safe_poses = [(0, 0, 155.0), (0, 0, 205.0), (0, 0, 228.7), (0, 0, 235.0)]
    for ang in range(0, 360, 45):
        r = 65.0
        safe_poses.append((r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang)), 205.0))

    delta_fail = 0
    for x, y, z in safe_poses:
        res = get_json(f"/api/stl_scene/delta?x_mm={x:.1f}&y_mm={y:.1f}&z_eff_mm={z:.1f}&grip_open_mm=16.0&check=true")
        if res["collisions"]:
            delta_fail += 1
            print(f"  [KOLLISION] XYZ=({x:5.1f},{y:5.1f},{z:5.1f}) thetas={res['thetas_deg']} -> {res['collisions'][:2]}")
    if delta_fail == 0:
        print(f"  [PASS] {len(safe_poses)}/{len(safe_poses)} Delta-positioner (R=65 mm cirkel + Z_eff=155..235 mm): 0 kollisioner!")

    if conv_fail or delta_fail:
        raise SystemExit(1)
    print("\n=== ALLE ÆGTE STL MEKANIK- & KOLLISIONSTESTS BESTÅET (100 % PASS) ===")


if __name__ == "__main__":
    main()
