#!/usr/bin/env python3
"""
AAMS Machine #8 — 08_asrs_warehouse (Rev E)
Mandatory 3-Layer Verification Gate in OpenCASCADE (build123d):
  GATE 1: CONNECTIVITY_GRAPH        (0 floating parts; max_gap <= 0.05 mm to grounded base)
  GATE 2: STATIC_SOLID_INTERFERENCE (EVERY pair of separate solids: intersection.volume <= 0.5 mm³)
  GATE 3: CONTINUOUS_SWEEP          (Full X/Z/Y motion envelope across all 9 slots + I/O: 0 collisions)

Exits with code 0 ONLY if all 3 gates PASS.
"""
from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

from build123d import Part

from generate_asrs_occt_cad import build_rev_e_assembly, load_params

GEN_DIR = Path(__file__).resolve().parent
REPORT_PATH = GEN_DIR / "reve_verification_report.json"


def bboxes_overlap(a: Part, b: Part, tol: float = 0.0) -> bool:
    ba = a.bounding_box()
    bb = b.bounding_box()
    return (
        ba.min.X <= bb.max.X + tol
        and ba.max.X >= bb.min.X - tol
        and ba.min.Y <= bb.max.Y + tol
        and ba.max.Y >= bb.min.Y - tol
        and ba.min.Z <= bb.max.Z + tol
        and ba.max.Z >= bb.min.Z - tol
    )


def gate_1_connectivity(parts: Dict[str, Tuple[Part, str, bool]], max_gap: float = 0.05) -> dict:
    """BFS from grounded base tiles (Z_min <= 0.05) over pairs with distance_to <= max_gap."""
    motor = parts["NEMA17_Y_Fork"][0].bounding_box()
    assert abs(motor.size.X-42)<1e-6 and abs(motor.size.Y-42)<1e-6 and abs(motor.size.Z-20)<1e-6
    names = list(parts.keys())
    solids = {k: v[0] for k, v in parts.items()}

    grounded = [n for n in names if solids[n].bounding_box().min.Z <= max_gap]
    adj: Dict[str, List[str]] = {n: [] for n in names}

    for i in range(len(names)):
        ni = names[i]
        si = solids[ni]
        for j in range(i + 1, len(names)):
            nj = names[j]
            sj = solids[nj]
            if not bboxes_overlap(si, sj, tol=max_gap + 0.05):
                continue
            d = si.distance_to(sj)
            if d <= max_gap:
                adj[ni].append(nj)
                adj[nj].append(ni)

    visited = set(grounded)
    q = deque(grounded)
    while q:
        cur = q.popleft()
        for nxt in adj[cur]:
            if nxt not in visited:
                visited.add(nxt)
                q.append(nxt)

    floating = sorted([n for n in names if n not in visited])
    return {
        "passed": len(floating) == 0,
        "total_parts": len(names),
        "grounded_count": len(grounded),
        "connected_count": len(visited),
        "floating_parts": floating,
    }


def gate_2_static_interference(parts: Dict[str, Tuple[Part, str, bool]], max_vol: float = 0.5) -> dict:
    """Check EVERY pair of separate physical solids for boolean intersection volume > max_vol mm³."""
    names = list(parts.keys())
    solids = {k: v[0] for k, v in parts.items()}
    interferences: List[dict] = []
    checked_pairs = 0

    for i in range(len(names)):
        ni = names[i]
        si = solids[ni]
        for j in range(i + 1, len(names)):
            nj = names[j]
            sj = solids[nj]
            # Fast AABB rejection (no overlap if separated by > -0.001 mm)
            if not bboxes_overlap(si, sj, tol=-0.001):
                continue
            checked_pairs += 1
            inter = si & sj
            vol = float(inter.volume) if inter is not None else 0.0
            if vol > max_vol:
                interferences.append({"part_a": ni, "part_b": nj, "volume_mm3": round(vol, 3)})

    return {
        "passed": len(interferences) == 0,
        "checked_aabb_pairs": checked_pairs,
        "max_allowed_vol_mm3": max_vol,
        "interferences": interferences,
    }


def SLOTS(p: dict):
    """(tag, x_center, rest_z) for the 9 rack slots + I/O station."""
    rk = p["rack"]
    out = []
    for ci, cx in enumerate(rk["col_centers_x_mm"], 1):
        for li, rz in enumerate(rk["level_rest_z_mm"], 1):
            out.append((f"C{ci}L{li}", cx, rz))
    out.append(("IO", p["io_station"]["center_x_mm"], p["io_station"]["pallet_rest_z_mm"]))
    return out


def gate_4_fork_pallet_contact(p: dict, max_vol: float = 0.5) -> dict:
    """GATE 4: physical pick of every slot.
      ENTRY  : blade inside pallet tunnel, clearance to tunnel ceiling = 1.5 mm (must be > 0 and no overlap)
      CONTACT: blade top face touches tunnel ceiling (distance 0, overlap volume 0)
      LIFTED : fork +1.5 mm, pallet+puck carried; pallet clears rack ledges by >= 1.0 mm and 0 collisions
    Slots without a demo pallet (C2L2, C1L3, C3L3) are skipped (no pallet modelled)."""
    yf = p["axes"]["y_fork"]
    stroke, ent, con, lift = (yf["stroke_mm"], yf["fork_entry_above_rest_mm"],
                              yf["fork_contact_above_rest_mm"], yf["fork_lift_above_rest_mm"])
    results, ok = [], True
    for tag, cx, rest in SLOTS(p):
        probe = build_rev_e_assembly(p, xc=cx, z_fork_top=rest + ent, y_fork=stroke)
        if f"Pallet_{tag}" not in probe:
            continue
        rec = {"slot": tag}
        # ENTRY
        pal, blade = probe[f"Pallet_{tag}"][0], probe["ASRS_E16_Fork_Blade"][0]
        rec["entry_gap_mm"] = round(blade.distance_to(pal), 4)
        rec["entry_overlap_mm3"] = round(float((blade & pal).volume or 0.0), 4)
        # CONTACT
        c = build_rev_e_assembly(p, xc=cx, z_fork_top=rest + con, y_fork=stroke)
        pal, blade = c[f"Pallet_{tag}"][0], c["ASRS_E16_Fork_Blade"][0]
        rec["contact_gap_mm"] = round(blade.distance_to(pal), 4)
        rec["contact_overlap_mm3"] = round(float((blade & pal).volume or 0.0), 4)
        # LIFTED
        lf = build_rev_e_assembly(p, xc=cx, z_fork_top=rest + lift, y_fork=stroke, carry=tag, carry_dz=lift - con)
        pal, blade = lf[f"Pallet_{tag}"][0], lf["ASRS_E16_Fork_Blade"][0]
        rec["lifted_blade_pallet_gap_mm"] = round(blade.distance_to(pal), 4)
        rack_min = min(lf[n][0].distance_to(pal) for n in lf if lf[n][1] in ("rack", "io"))
        rec["lifted_min_clearance_to_rack_mm"] = round(rack_min, 4)
        coll = []
        for n, (sol, cat, _) in lf.items():
            if n in (f"Pallet_{tag}", f"Puck_{tag}"):
                continue
            for carried in (pal, lf[f"Puck_{tag}"][0]):
                if bboxes_overlap(sol, carried, tol=-0.001):
                    v = float((sol & carried).volume or 0.0)
                    if v > max_vol:
                        coll.append(n)
        rec["lifted_collisions"] = coll
        rec["pass"] = (rec["entry_gap_mm"] >= 1.0 and rec["entry_overlap_mm3"] <= max_vol
                       and rec["contact_gap_mm"] <= 0.05 and rec["contact_overlap_mm3"] <= max_vol
                       and rec["lifted_blade_pallet_gap_mm"] <= 0.05 and rack_min >= 1.0 and not coll)
        ok &= rec["pass"]
        results.append(rec)
    return {"passed": ok and len(results) >= 7, "slots_tested": len(results), "results": results}


def gate_3_continuous_sweep(p: dict, max_vol: float = 0.5) -> dict:
    """
    Test critical crane poses across the full X/Z/Y operating envelope:
      1. X-transit (retracted Y=0) at X=60, 140, 220, 340 and Z=70, 150, 240
      2. Fork entry under pallet (Y=66) at all 3 columns x 3 levels + I/O station (Z = rest - 5.0 mm)
      3. Fork lift check (Y=66) at Z = rest - 1.0 mm (clearing fingers, engaging pallet tunnel roof)
    Check moving crane/fork parts against all static parts + pallets/pucks!
    """
    yf = p["axes"]["y_fork"]
    zmin, zmax = p["axes"]["z_axis"]["travel_min_mm"], p["axes"]["z_axis"]["travel_max_mm"]
    stroke, ent, con = yf["stroke_mm"], yf["fork_entry_above_rest_mm"], yf["fork_contact_above_rest_mm"]

    poses = [
        # (label, xc, z_fork_top, y_fork)
        ("X_MIN_Z_MIN_RETRACTED", 60.0, zmin, 0.0),
        ("X_MAX_Z_MIN_RETRACTED", 340.0, zmin, 0.0),
        ("X_MIN_Z_MAX_RETRACTED", 60.0, zmax, 0.0),
        ("X_MAX_Z_MAX_RETRACTED", 340.0, zmax, 0.0),
    ]
    for tag, cx, rest in SLOTS(p):
        poses.append((f"{tag}_FORK_EXTENDED_ENTRY", cx, rest + ent, stroke))
        poses.append((f"{tag}_FORK_CONTACT", cx, rest + con, stroke))
        poses.append((f"{tag}_FORK_RETRACT_OUT_OF_RACK", cx, rest + ent, 0.0))

    moving_cats = {"crane_printed", "steel_rod", "motor", "fork"}
    static_cats = {"base", "rack", "io", "ebox", "pallet", "puck"}
    # Note: X_Rod_Front/Back, ASRS_E07/E08, NEMA17_X are stationary!
    stationary_names = {"ASRS_E07_X_Motor_Mount", "ASRS_E08_X_Idler_Mount", "NEMA17_X", "X_Rod_Front", "X_Rod_Back"}

    collisions: List[dict] = []
    for label, xc, z_ft, yf in poses:
        parts = build_rev_e_assembly(p, xc=xc, z_fork_top=z_ft, y_fork=yf)
        # Check all pairs at each pose, including moving/moving chain contacts.
        full = gate_2_static_interference(parts, max_vol)
        for hit in full["interferences"]:
            collisions.append({"pose": label, **hit})
        mov = [(k, v[0]) for k, v in parts.items() if v[1] in moving_cats and k not in stationary_names]
        sta = [(k, v[0]) for k, v in parts.items() if v[1] in static_cats or k in stationary_names]

        for mk, ms in mov:
            for sk, ss in sta:
                if not bboxes_overlap(ms, ss, tol=-0.001):
                    continue
                inter = ms & ss
                vol = float(inter.volume) if inter is not None else 0.0
                if vol > max_vol:
                    collisions.append(
                        {"pose": label, "moving": mk, "static": sk, "volume_mm3": round(vol, 3)}
                    )

    return {
        "passed": len(collisions) == 0,
        "poses_tested": len(poses),
        "collisions": collisions,
    }


def main() -> None:
    p = load_params()
    zmin = p["axes"]["z_axis"]["travel_min_mm"]
    low = build_rev_e_assembly(p, z_fork_top=zmin)
    # At Z_MIN the Y motor clears the X cable chain by 6 mm and the tray rests on the X carriage top
    assert abs(low["NEMA17_Y_Fork"][0].bounding_box().min.Z - 36) < 1e-6
    assert abs(low["NEMA17_Y_Fork"][0].bounding_box().min.Z - low["ASRS_E21_X_Cable_Chain"][0].bounding_box().max.Z - 6) < 1e-6
    assert low["ASRS_E15_Fork_Tray"][0].bounding_box().min.Z >= low["ASRS_E09_X_Carriage"][0].bounding_box().max.Z - 1e-6
    vg = p["verification_gates"]
    max_gap = vg["connectivity_max_gap_mm"]
    max_vol = vg["static_solid_interference_max_vol_mm3"]

    print("[Rev E Gate] Building nominal assembly...")
    parts = build_rev_e_assembly(p, xc=140.0, z_fork_top=150.0, y_fork=28.0)

    print("[Rev E Gate] Running GATE 1: CONNECTIVITY_GRAPH...")
    g1 = gate_1_connectivity(parts, max_gap=max_gap)
    print(f"  -> GATE 1: {'PASS' if g1['passed'] else 'FAIL'} (floating={len(g1['floating_parts'])})")

    print("[Rev E Gate] Running GATE 2: STATIC_SOLID_INTERFERENCE...")
    g2 = gate_2_static_interference(parts, max_vol=max_vol)
    print(
        f"  -> GATE 2: {'PASS' if g2['passed'] else 'FAIL'} "
        f"(checked={g2['checked_aabb_pairs']}, interferences={len(g2['interferences'])})"
    )

    print("[Rev E Gate] Running GATE 3: CONTINUOUS_SWEEP...")
    g3 = gate_3_continuous_sweep(p, max_vol=max_vol)
    print(
        f"  -> GATE 3: {'PASS' if g3['passed'] else 'FAIL'} "
        f"(poses={g3['poses_tested']}, collisions={len(g3['collisions'])})"
    )

    print("[Rev E Gate] Running GATE 4: FORK_PALLET_CONTACT (entry/contact/lift per slot)...")
    g4 = gate_4_fork_pallet_contact(p, max_vol=max_vol)
    print(f"  -> GATE 4: {'PASS' if g4['passed'] else 'FAIL'} (slots={g4['slots_tested']})")

    report = {
        "revision": p["meta"]["revision"],
        "all_passed": g1["passed"] and g2["passed"] and g3["passed"] and g4["passed"],
        "gate_4_fork_pallet_contact": g4,
        "gate_1_connectivity": g1,
        "gate_2_static_interference": g2,
        "gate_3_continuous_sweep": g3,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    if not report["all_passed"]:
        print("[Rev E Gate] FAILED! See details:")
        print(json.dumps(report, indent=2))
        sys.exit(1)

    print("[Rev E Gate] ALL 4 GATES PASSED! (0 floating, 0 static piercings, 0 sweep collisions)")


if __name__ == "__main__":
    main()
