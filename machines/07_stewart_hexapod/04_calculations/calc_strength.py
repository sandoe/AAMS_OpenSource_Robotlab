#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 7: 6-DOF Stewart Platform (6-RUS, 6x MG996R) — calc_strength.py
Styrke-, moment- og strømberegning med krav SF >= 1,50 (EXIT 0 kun hvis alle kriterier består)
==============================================================================
Alle geometri- og lastparametre læses fra ../_generator/stewart_params.yaml (SSOT);
masser og tværsnit hentes fra STL-filerne i ../03_cad_and_drawings/stl/.

Metode (statik, kvasistatisk + acceleration):
  1. Platformens vrid (tyngde + (g+a)-faktor, CoG over toppladen, 4 excentre) løses som 6x6 benkraft-ligevægt
     A f = w, hvor kolonne i = [u_i ; p_i x u_i] (u_i = enhedsvektor langs stang i).
  2. Servomoment tau_i = |(r_crank x F_i) . akse_i| ved faktisk RUS-IK (krankvinkel alpha_i).
  3. Worst-case tages over et pose-gitter (tilt, heave, xy, yaw) hvor IK er gyldig.

Kriterier (SF = tilladt / aktuel):
  K1  Servomoment:        0,70 * T_stall(MG996R, 5 V)  /  tau_max
  K2  Krankarm STEW_03:   sigma_tilladt (PETG XY, 32 MPa) / sigma_bøj (snit ved lysningsslids, in-plane + out-of-plane)
  K3  Stang STEW_04:      Euler-knæk (pinned-pinned, L = 148 mm, E_PETG = 1,5 GPa) / aksialkraft
  K4  Ørehul STEW_03:     udrivning M3-kugleledsbolt (PETG Z, 20 MPa) / rodkraft
  K5  Hornboltsamling:    hulrandstryk 4x M3 på Ø16 mm BCD ved servoens STALL-moment / PETG XY 32 MPa
  K6  Strøm (drift):      5 V/10 A PSU / (nominel servostrøm + elektronik)
Fejltilstand (ikke SF-krav): 6 x 1,4 A stall = 8,4 A + elektronik ≤ 10 A (sikring), + ledningsdimensionering.
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PARAMS = yaml.safe_load((ROOT / "_generator" / "stewart_params.yaml").read_text())
STL = ROOT / "03_cad_and_drawings" / "stl"

K = PARAMS["kinematics"]
S = PARAMS["strength"]

G = 9.81
KGCM_TO_NM = 0.0980665
RHO_PETG = 1.27e-6  # kg/mm^3 (1,27 g/cm^3)
SIG_XY, SIG_Z = 32.0, 20.0  # MPa (PETG, konservativt, samme basis som pakke 1)
E_PETG = 1500.0  # MPa (print XY, konservativt)
SF_REQ = float(S["required_sf"])

BASE_ANG = [-11.0, 11.0, 109.0, 131.0, 229.0, 251.0]
PLAT_ANG = [-46.0, 46.0, 74.0, 166.0, 194.0, 286.0]
BETA = [-90.0, 90.0, 30.0, 210.0, 150.0, 330.0]
RB, RP = float(K["base_radius_mm"]), float(K["platform_radius_mm"])
C, R = float(K["rus_crank_length_mm"]), float(K["rus_rod_length_mm"])
Z_HOME = float(K["z_home_mm"])


def anchors():
    b = np.array([[RB * math.cos(math.radians(a)), RB * math.sin(math.radians(a)), 0.0] for a in BASE_ANG])
    p = np.array([[RP * math.cos(math.radians(a)), RP * math.sin(math.radians(a)), 0.0] for a in PLAT_ANG])
    return b, p


def rot(roll, pitch, yaw):
    r, p, y = (math.radians(v) for v in (roll, pitch, yaw))
    rx = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
    ry = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0], [-math.sin(p), 0, math.cos(p)]])
    rz = np.array([[math.cos(y), -math.sin(y), 0], [math.sin(y), math.cos(y), 0], [0, 0, 1]])
    return rz @ ry @ rx


def solve_pose(x, y, z, roll, pitch, yaw):
    """Returnerer (gyldig, alpha[6] rad, tips[6,3], pAbs[6,3], T, Rm) — identisk med firmware-IK."""
    b, p = anchors()
    Rm = rot(roll, pitch, yaw)
    T = np.array([x, y, Z_HOME + z])
    pabs = (Rm @ p.T).T + T
    alphas, tips = [], []
    for i in range(6):
        l = pabs[i] - b[i]
        be = math.radians(BETA[i])
        bhat = np.array([math.cos(be), math.sin(be), 0.0])
        e = 2 * C * l[2]
        f = 2 * C * (l[0] * bhat[0] + l[1] * bhat[1])
        g = l @ l - (R * R - C * C)
        d = math.hypot(e, f)
        ratio = g / d
        if abs(ratio) > 0.985:
            return False, None, None, None, T, Rm
        a = math.asin(ratio) - math.atan2(f, e)
        if abs(math.degrees(a)) > 65.0:
            return False, None, None, None, T, Rm
        alphas.append(a)
        tips.append(b[i] + C * (math.cos(a) * bhat + math.sin(a) * np.array([0, 0, 1.0])))
    return True, np.array(alphas), np.array(tips), pabs, T, Rm


def pose_loads(pose, m_plat_kg, m_pay_kg, cog_off_xy):
    """Benkræfter f_i [N] (tryk +) og servomomenter tau_i [N*m] for en pose."""
    ok, alphas, tips, pabs, T, Rm = solve_pose(*pose)
    if not ok:
        return None
    b, _ = anchors()
    gdyn = G + float(S["accel_ms2"])  # opadgående acceleration + tyngde (worst case)
    # Angrebspunkter (mm -> m ved momentberegning):
    # Topplade underside = pivotplan + 13,0 mm; pladetykkelse = 16,0 mm -> midtplan (CoG) = +21,0 mm.
    # Nyttelast står oven på platformen (+29,0 mm + payload_cog_above_platform_mm).
    plat_bot_z = 13.0
    plat_thick_z = 16.0
    plat_cog_z = plat_bot_z + 0.5 * plat_thick_z  # 21,0 mm over øvre pivotplan
    cog_pay = T + Rm @ np.array([cog_off_xy[0], cog_off_xy[1], plat_bot_z + plat_thick_z + float(S["payload_cog_above_platform_mm"])])
    cog_plat = T + Rm @ np.array([0.0, 0.0, plat_cog_z])
    w_f = np.zeros(3)
    w_m = np.zeros(3)
    for m, c in ((m_plat_kg, cog_plat), (m_pay_kg, cog_pay)):
        F = np.array([0.0, 0.0, -m * gdyn])
        w_f += F
        w_m += np.cross(c * 1e-3, F)
    # stangvektorer (fra krankspids til platformsanker) -> kraft på platform = f * u (tryk -> peger mod platform)
    A = np.zeros((6, 6))
    us = []
    for i in range(6):
        u = pabs[i] - tips[i]
        u = u / np.linalg.norm(u)
        us.append(u)
        A[:3, i] = u
        A[3:, i] = np.cross(pabs[i] * 1e-3, u)
    rhs = -np.concatenate([w_f, w_m])
    f = np.linalg.solve(A, rhs)  # N, + = tryk i stang
    taus, f_inplane, f_axial_crank, f_out = [], [], [], []
    for i in range(6):
        be = math.radians(BETA[i])
        bhat = np.array([math.cos(be), math.sin(be), 0.0])
        axis = np.cross(np.array([0, 0, 1.0]), bhat)  # servoakse (vinkelret på krankplan)
        # Kraft fra stang på krankspids = -f*u (reaktion), i N
        Fc = -f[i] * us[i]
        r = (tips[i] - anchors()[0][i]) * 1e-3
        tau = float(np.dot(np.cross(r, Fc), axis))
        taus.append(abs(tau))
        crank_dir = (tips[i] - anchors()[0][i]) / C
        axial = float(np.dot(Fc, crank_dir))
        out = float(np.dot(Fc, axis))
        in_perp = math.sqrt(max(float(np.dot(Fc, Fc)) - axial**2 - out**2, 0.0))
        f_inplane.append(in_perp)
        f_axial_crank.append(abs(axial))
        f_out.append(abs(out))
    return np.array(taus), np.abs(f), np.array(f_inplane), np.array(f_out), np.degrees(alphas)


def polygon_I(r_circ: float, n: int = 8):
    """Areal og I (min) for regulær n-kant (cirkumradius r) via polygon-formel."""
    pts = [(r_circ * math.cos(2 * math.pi * k / n + math.pi / n), r_circ * math.sin(2 * math.pi * k / n + math.pi / n)) for k in range(n)]
    A = Ix = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        cr = x0 * y1 - x1 * y0
        A += cr
        Ix += (y0 * y0 + y0 * y1 + y1 * y1) * cr
    return abs(A) / 2, abs(Ix) / 12


def main() -> int:
    m_plat = trimesh.load(str(STL / "STEW_02_Top_Platform.stl"), force="mesh").volume * RHO_PETG
    m_rods = 6 * trimesh.load(str(STL / "STEW_04_RUS_Strut_Rod_x6.stl"), force="mesh").volume * RHO_PETG
    m_pay = float(S["nominal_payload_kg"])
    m_plat_eff = m_plat + 0.5 * m_rods  # halv stangmasse hænger på platform (konservativt, solid PETG)
    print("=" * 92)
    print("AAMS Pakke 7 — Stewart 6-RUS styrkeberegning (krav SF >= %.2f)" % SF_REQ)
    print("=" * 92)
    print(f"z_home = {Z_HOME:.1f} mm | toppl.+stænger (solid PETG, øvre grænse) = {m_plat_eff*1000:.0f} g | nyttelast = {m_pay*1000:.0f} g")

    # Neutral krankvinkel
    ok, al, *_ = solve_pose(0, 0, 0, 0, 0, 0)
    assert ok
    print(f"Neutral krankvinkel alpha = {math.degrees(al[0]):.2f} deg  (servo-kommando 90 -/+ alpha = {90 - math.degrees(al[0]):.2f} / {90 + math.degrees(al[0]):.2f} deg)")

    # Pose-gitter + 20.000 seeded Monte Carlo poser over hele (x,y,z,roll,pitch,yaw)
    tau_max = f_max = f_in_max = f_out_max = 0.0
    worst = None
    n_valid = 0
    tilts = (-20.0, -10.0, 0.0, 10.0, 20.0)
    offsets = ((0.0, 0.0), (20.0, 0.0), (-20.0, 0.0), (0.0, 20.0), (0.0, -20.0))
    for rl, pt, z, x, y, yaw, off in itertools.product(
        tilts, tilts, (-30.0, 0.0, 30.0), (-32.0, 0.0, 32.0), (-32.0, 0.0, 32.0), (-28.0, 0.0, 28.0), offsets,
    ):
        if x * x + y * y > 32.0 * 32.0 + 1e-6:
            continue
        pose = (x, y, z, rl, pt, yaw)
        res = pose_loads(pose, m_plat_eff, m_pay, off)
        if res is None:
            continue
        n_valid += 1
        taus, f, fin, fout, _ = res
        if taus.max() > tau_max:
            tau_max, worst = float(taus.max()), (pose, off)
        f_max = max(f_max, float(f.max()))
        f_in_max = max(f_in_max, float(fin.max()))
        f_out_max = max(f_out_max, float(fout.max()))
    rng = np.random.default_rng(20261219)
    for _ in range(20000):
        rad = 32.0 * math.sqrt(float(rng.uniform(0.0, 1.0)))
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        pose = (
            rad * math.cos(ang),
            rad * math.sin(ang),
            float(rng.uniform(-30.0, 30.0)),
            float(rng.uniform(-20.0, 20.0)),
            float(rng.uniform(-20.0, 20.0)),
            float(rng.uniform(-28.0, 28.0)),
        )
        off = offsets[int(rng.integers(0, len(offsets)))]
        res = pose_loads(pose, m_plat_eff, m_pay, off)
        if res is None:
            continue
        n_valid += 1
        taus, f, fin, fout, _ = res
        if taus.max() > tau_max:
            tau_max, worst = float(taus.max()), (pose, off)
        f_max = max(f_max, float(f.max()))
        f_in_max = max(f_in_max, float(fin.max()))
        f_out_max = max(f_out_max, float(fout.max()))
    print(f"Gyldige poser (gitter + 20k MC): {n_valid} | worst pose (x,y,z,r,p,y; CoG-offset) = {worst}")
    print(f"tau_max = {tau_max*1000:.1f} N*mm = {tau_max/KGCM_TO_NM:.3f} kg*cm | F_stang_max = {f_max:.1f} N | F_krank,in-plane = {f_in_max:.1f} N | F_out-of-plane = {f_out_max:.1f} N")

    results: list[tuple[str, float, str]] = []

    # K1 Servomoment
    t_stall = float(S["servo_stall_torque_kgcm_5v"]) * KGCM_TO_NM
    t_use = float(S["servo_derate"]) * t_stall
    sf1 = t_use / tau_max
    results.append(("K1 Servomoment (0,70·T_stall / τ_maks)", sf1, f"{t_use/KGCM_TO_NM:.2f} kg·cm / {tau_max/KGCM_TO_NM:.3f} kg·cm"))

    # K2 Krankarm bøjning (snit ved slids x=15,5: bredde 11,6 - 3,8 slids = 7,8; højde 6)
    h, w_tot, slot = 6.0, 2 * (6.8 - (6.8 - 4.8) * 15.5 / 30.0), 3.8
    arm = 15.5  # mm fra navet ... momentarm til spidsen (C - 15,5)
    lever = C - 15.5
    # in-plane bøjning (om Z): I = h*(w^3 - slot^3)/12 ; ydre fiber w/2
    I_ip = h * (w_tot**3 - slot**3) / 12.0
    s_ip = f_in_max * lever * (w_tot / 2) / I_ip
    # out-of-plane bøjning (om Y): to ben á (w-slot)/2 bredde, højde 6 -> I = 2*b*h^3/12 *.. (b=(w-slot)/2)
    b_leg = (w_tot - slot) / 2
    I_op = 2 * b_leg * h**3 / 12.0
    s_op = f_out_max * lever * (h / 2) / I_op
    s_ax = f_max / (b_leg * 2 * h)
    sig = s_ip + s_op + s_ax  # lineær superposition (konservativt)
    sf2 = SIG_XY / sig
    results.append(("K2 Krankarm STEW_03 (bøjning, snit ved slids)", sf2, f"{sig:.2f} MPa (in-plane {s_ip:.2f} + ud-af-plan {s_op:.2f} + aksial {s_ax:.2f}) mod {SIG_XY:.0f} MPa"))

    # K3 Euler-knæk stang (min. snit: omskreven r = 4,85 mm, ottekant)
    A_rod, I_rod = polygon_I(4.85)
    p_cr = math.pi**2 * E_PETG * I_rod / (R**2)
    sf3 = p_cr / f_max
    results.append(("K3 Stang STEW_04 (Euler-knæk, L=148 mm)", sf3, f"P_cr = {p_cr:.0f} N mod F = {f_max:.1f} N (A={A_rod:.1f} mm², I={I_rod:.1f} mm⁴)"))

    # K4 Ørehul tear-out (ear Ø10,4, bore Ø3,2, tykkelse 8, Z-styrke) + bearing
    f_ear = f_max
    shear_area = 2 * (5.2 - 1.6) * 8.0
    tau_to = f_ear / shear_area
    sf4 = (0.577 * SIG_Z) / tau_to
    results.append(("K4 Ørehul STEW_03 (udrivning, PETG Z)", sf4, f"τ = {tau_to:.2f} MPa mod {0.577*SIG_Z:.1f} MPa"))

    # K5 Hornboltsamling ved STALL (4x M3, BCD 16 mm, t=8 mm, d=3,2)
    f_bolt = t_stall / (4 * 0.008)
    sb = f_bolt / (3.2 * 8.0)
    sf5 = SIG_XY / sb
    results.append(("K5 Hornbolte 4×M3 Ø16 BCD (hulrandstryk @ stall)", sf5, f"F_bolt = {f_bolt:.1f} N, σ_b = {sb:.2f} MPa mod {SIG_XY:.0f} MPa"))

    # K6 Strøm i drift (momentbaseret strøm: I = I_idle + (I_stall - I_idle) * tau/T_stall) ; PSU 10 A
    i_stall = float(S["servo_stall_current_a"])
    i_idle = 0.01 * 1  # ~10 mA tomgang
    i_srv = i_idle + (i_stall - i_idle) * min(1.0, tau_max / t_stall)
    i_elec = 0.55 + 0.15 + 0.02 + 0.01  # ESP32 WiFi-peak 0,55 A + W5500 0,15 A + PCA9685 0,02 A + MPU6050 0,01 A
    i_op = 6 * i_srv + i_elec
    sf6 = 10.0 / i_op
    results.append(("K6 PSU 5 V/10 A (drift, worst-pose 6 servoer)", sf6, f"{i_op:.2f} A mod 10,0 A"))
    i_fault = 6 * i_stall + i_elec
    print("-" * 92)
    ok_all = True
    for name, sf, det in results:
        flag = "PASS" if sf >= SF_REQ else "FAIL"
        ok_all &= sf >= SF_REQ
        print(f"  [{flag}] {name:55s} SF = {sf:6.2f}  ({det})")
    print("-" * 92)
    fault_ok = i_fault <= 10.0
    print(f"Fejltilstand (alle 6 stall samtidigt): {6}×{i_stall:.1f} A + elektronik {i_elec:.2f} A = {i_fault:.2f} A  -> {'≤' if fault_ok else '>'} 10,0 A  (SF {10.0/i_fault:.2f}; KUN fejltilstand, 10 A sikring + nødstop skal beskytte)")
    ok_all &= fault_ok

    # Ledningsdimensionering (kobber rho = 0,0178 ohm*mm²/m)
    rho = 0.0178
    def vdrop(i, l_m, a_mm2):
        return i * rho * 2 * l_m / a_mm2
    print("Ledningsdimensionering (5 V DC, spændingsfald, hele ledningen frem+retur):")
    feed = vdrop(i_fault, 0.5, 1.5)
    br = vdrop(i_stall, 0.30, 0.75)
    lead = vdrop(i_stall, 0.30, 0.20)
    print(f"  PSU -> sikring -> WAGO 221 fordeler : 1,5 mm² (AWG16), 0,5 m, {i_fault:.1f} A  -> ΔU = {feed:.3f} V ({100*feed/5:.1f} %)")
    print(f"  WAGO -> hver servo (V+/GND)        : 0,75 mm² (AWG18), 0,30 m, {i_stall:.1f} A  -> ΔU = {br:.3f} V ({100*br/5:.1f} %)")
    print(f"  (MG996R fabriksledning ~0,2 mm², 0,30 m, {i_stall:.1f} A: ΔU = {lead:.3f} V ({100*lead/5:.1f} %))")
    print("  Servo V+ må IKKE føres via PCA9685-printets V+-skinne (print/klemme ~3 A): brug WAGO 221 direkte; PCA9685 leverer kun signal + GND.")
    print("  Sikring: 10 A træg (glas/blade) i + fra PSU; fælles GND mellem PSU, PCA9685 og ESP32; 1000 µF elektrolyt ved PCA9685 V+.")
    drop_ok = (feed + br) / 5.0 < 0.08
    ok_all &= drop_ok
    print(f"  Samlet ΔU feed+gren = {feed+br:.3f} V ({100*(feed+br)/5:.1f} % af 5 V; krav < 8 %) -> {'PASS' if drop_ok else 'FAIL'}")
    print("=" * 92)
    sf_min = min(sf for _, sf, _ in results)
    print(f"SF_min = {sf_min:.2f} (krav {SF_REQ:.2f}) -> {'EXIT 0' if ok_all else 'EXIT 1'}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
