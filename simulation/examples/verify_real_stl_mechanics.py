#!/usr/bin/env python3
"""
Eksakt 3D STL mekanisk kollisionstest via Docker-simulatoren (trimesh + FCL):
  1) CONVEYOR: Tester alle 44 rigtige CONV_06_Chain_Link.stl kædeled rundt om tandhjulene
     over 0..30° fase og kædestrammer ΔC ∈ [-0.5, 0.0, +1.5] mm mod ramme, portal,
     motorhus, sliske og styreboks -> skal give 0 kollisioner!
  2) CLAVEL DELTA (Sikkert arbejdsområde): Tester de rigtige 3x DELTA_04 overarme,
     6x DELTA_05 stænger og DELTA_06/07/08 griber ved R = 45 mm & Z = 95..165 mm
     -> skal give 0 kollisioner!
  3) CLAVEL DELTA (Kollisions-grænsetest): Beviser at simulatoren fanger ægte
     arm-mod-topplade kollision ved Z = 180 mm og effektor/stang-mod-søjle ved R = 60 mm!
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
        for phase in range(0, 30, 5):
            res = get_json(f"/api/stl_scene/conveyor?phase_deg={phase}&dc_mm={dc}&check=true")
            cols = res["collisions"]
            if cols:
                conv_fail += 1
                print(f"  [KOLLISION] dc={dc:+.1f} mm, fase={phase:2d}° -> {cols[:3]}")
    if conv_fail == 0:
        print("  [PASS] 18/18 faser (ΔC = -0,5 / 0,0 / +1,5 mm): 0 kollisioner mellem kæde og ramme/portal/sliske!")

    print("\n=== 2) CLAVEL DELTA: Sikkert arbejdsområde (R = 45 mm, Z = 95..165 mm) ===")
    safe_poses = [(0, 0, 143.7), (0, 0, 165.0), (0, 0, 95.0)]
    for ang in range(0, 360, 45):
        r = 45.0
        safe_poses.append((r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang)), 130.0))

    delta_fail = 0
    for x, y, z in safe_poses:
        res = get_json(f"/api/stl_scene/delta?x_mm={x:.1f}&y_mm={y:.1f}&z_eff_mm={z:.1f}&grip_open_mm=16.0&check=true")
        cols = res["collisions"]
        if cols:
            delta_fail += 1
            print(f"  [KOLLISION] XYZ=({x:5.1f},{y:5.1f},{z:5.1f}) thetas={res['thetas_deg']} -> {cols[:3]}")
    if delta_fail == 0:
        print(f"  [PASS] {len(safe_poses)}/{len(safe_poses)} Delta-positioner (R=45 mm cirkel + Z=95..165 mm): 0 kollisioner!")

    print("\n=== 3) CLAVEL DELTA: Positiv grænsetest (skal fange arm/søjle & arm/topplade!) ===")
    r_top = get_json("/api/stl_scene/delta?x_mm=0&y_mm=0&z_eff_mm=180&grip_open_mm=16&check=true")
    r_pil = get_json("/api/stl_scene/delta?x_mm=0&y_mm=60&z_eff_mm=130&grip_open_mm=16&check=true")
    assert len(r_top["collisions"]) > 0, "Forventede topplade-kollision ved Z=180 mm!"
    assert len(r_pil["collisions"]) > 0, "Forventede søjle-kollision ved Y=60 mm!"
    print(f"  [PASS] Z=180 mm fangede {r_top['collisions'][0]['part1']} <-> {r_top['collisions'][0]['part2']}")
    print(f"  [PASS] Y=60 mm  fangede {r_pil['collisions'][0]['part1']} <-> {r_pil['collisions'][0]['part2']}")

    if conv_fail or delta_fail:
        raise SystemExit(1)
    print("\n=== ALLE ÆGTE STL MEKANIK- & KOLLISIONSTESTS BESTÅET (100 % PASS) ===")


if __name__ == "__main__":
    main()
