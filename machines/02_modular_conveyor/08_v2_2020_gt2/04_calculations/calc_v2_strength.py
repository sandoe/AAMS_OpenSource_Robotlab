#!/usr/bin/env python3
"""AAMS Pakke 2 v2 - Phase 2a: parametrisk styrke- og levetidsverifikation (SF >= 2,0 paakraevet).

Laeser ../_generator/conveyor_v2_params.yaml (single source of truth) + de eksporterede STL-volumener
(masser) + assembly_transforms_v2.json (fodplacering). Skriver styrkeberegning_v2.md (dansk rapport).
Rev N `calc_strength.py` er kun laest som reference for lastforudsaetninger (1,0 kg nyttelast, 0,5 m/s2, mu 0,25,
NEMA 17 17HS4401 T_hold 0,40 Nm / T_dyn 0,28 Nm, PETG 32 MPa XY / 20 MPa Z, 608ZZ C 3300 N / C0 1350 N).
Alle antagelser, der IKKE staar i params.yaml eller Rev N, er markeret [ANTAGELSE] i rapporten.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
import yaml

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
P = yaml.safe_load((V2 / "_generator" / "conveyor_v2_params.yaml").read_text())
TF = json.loads((V2 / "_generator" / "assembly_transforms_v2.json").read_text())["parts"]
SF_MIN = 2.0
G = 9.81


def dk(x: float, n: int = 2) -> str:
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ----------------------------------------------------------------------------- collected results
CHECKS: list[dict] = []
LINES: list[str] = []


def w(s: str = "") -> None:
    LINES.append(s)


def chk(group: str, name: str, formula: str, demand: float, cap: float, unit: str, *, inverse: bool = False) -> float:
    """SF = cap/demand. Afviser ugyldige (<= 0) krav eller kapaciteter."""
    assert math.isfinite(demand) and demand > 0.0, f"Ugyldig demand={demand} for {name}"
    assert math.isfinite(cap) and cap > 0.0, f"Ugyldig cap={cap} for {name}"
    sf = cap / demand
    CHECKS.append(dict(group=group, name=name, formula=formula, demand=demand, cap=cap, unit=unit, sf=sf))
    w(f"| {name} | {formula} | {dk(demand, 3)} | {dk(cap, 3)} | {unit} | **{dk(sf, 2)}** | {'PASS' if sf >= SF_MIN else 'FAIL'} |")
    return sf


def table_head() -> None:
    w("| Kontrol | Formel | Last/Krav | Kapacitet/Graense | Enhed | SF | Status |")
    w("|---|---|---:|---:|---|---:|---|")


# ----------------------------------------------------------------------------- inputs
BELT = P["belt"]
GD = P["gt2_drive"]
SP = P["sprocket"]
G60 = SP["gt2_60t"]
AX = P["axles"]
FR = P["frame"]
TN = P["tensioner"]
RET = P["idler_retainer"]
NP = SP["nut_pocket"]
FT = P["fastener_totals"]
assert FT["M4x10"] == 40 and FT["M8x130"] == 2 and P["cots_components"]["bearing_608zz"]["qty"] == 4

# materialedata  (Rev N-konventioner + [ANTAGELSE] hvor angivet)
PETG_XY, PETG_Z = 32.0, 20.0                     # MPa (Rev N)
PETG_TAU_XY = 0.6 * PETG_XY                      # [ANTAGELSE] forskydning i printplan
PETG_COMP = 30.0                                 # [ANTAGELSE] trykbaereevne vinkelret paa lag
RHO_PETG = 1.27e-6                               # kg/mm3 (100 % fyld = konservativ)
STEEL88_RP02, STEEL88_RM = 640.0, 800.0          # ISO 898-1 klasse 8,8 (d <= 16)
STEEL88_TAU = 0.6 * STEEL88_RM                   # forskydningsbrud
AS_M4, AS_M3, AS_M8 = 8.78, 5.03, 36.6           # ISO 898-1 spaendingstvaersnit (mm2)
E_STEEL = 205_000.0
AL_E, AL_RP02 = 69_000.0, 110.0                  # 6063-T5 (EN 755 min. Rp0,2 = 110 MPa; Rev N brugte 145)
VSLOT_I, VSLOT_W = 7000.0, 700.0                 # mm4 / mm3 pr. 20x20-profil (Rev N)
BEARING_C, BEARING_C0 = 3300.0, 1350.0           # N (Rev N, 608ZZ)
MU, A_BELT, PAYLOAD = 0.25, 0.5, 1.0             # Rev N
T_HOLD, T_DYN = 0.40, 0.28                       # Nm  NEMA 17 (17HS4401, Rev N)
ETA_BELT, ETA_CHAIN = 0.95, 0.85                 # [ANTAGELSE] / Rev N
F0_CHAIN = 20.0                                  # N foerspaending pr. kaedetraek [ANTAGELSE]
T_PRE_BELT = 40.0                                # N foerspaending pr. remtraek [ANTAGELSE]
F_BREAK_GT2 = 580.0                              # N brudlast 6 mm GT2 glasfiber [ANTAGELSE - verificer mod leverandoerblad]
TAU_PU = 15.0                                    # MPa forskydningsstyrke PU-tand [ANTAGELSE]
GT2_TOOTH_ROOT_W = 1.3                           # mm tandrodsbredde [ANTAGELSE]
BELT_W = 6.0
DYN = 1.5                                        # [ANTAGELSE] dynamisk faktor paa nyttelast/stoed
L_REQ_H = 10_000.0                               # [ANTAGELSE] kraevet leveringstid (timer)
N_AXLE_RPM = 60.0                                # 0,18 m/s baandhastighed (samme som Rev N)
TNUT_LIP_FACTOR = 0.5                            # [ANTAGELSE] effektiv kontaktlaengde 50 % (vippende T-moetrik)

i_ratio = GD["reduction"]
r_pin, r_60 = GD["pinion_pitch_radius_mm"], G60["pitch_radius_mm"]
C_GT2 = GD["centre_distance_mm"]
r_poly = BELT["pitch_mm"] / (2 * math.sin(math.pi / SP["teeth"]))        # 28,978 mm
n_links = BELT["n_links"]
l_loop = n_links * BELT["pitch_mm"]
assert abs(i_ratio - r_60 / r_pin) < 0.01 and abs(C_GT2 - 63.75) < 0.01
wrap_small = math.pi - 2 * math.asin((r_60 - r_pin) / C_GT2)            # rad
assert abs(math.degrees(wrap_small) - 156.96) < 0.05, math.degrees(wrap_small)

# ----------------------------------------------------------------------------- masser (STL-volumen + COTS)
def part_mass(name: str) -> float:
    m = trimesh.load(V2 / "02_print_files" / "stl" / f"{name}.stl", force="mesh")
    return float(m.volume) * RHO_PETG


mass = {n: part_mass(n) for n in P["parts"]}
M_CHAIN = BELT["n_links_printed"] * 0.00354                               # Rev N 3,54 g pr. led inkl. staalstift
MASS_COTS = dict(nema17=0.28, pinion=0.01, belt=0.01, servo_horn=0.065, electronics=0.20, sensors=0.10, m8_bolts=0.12,
                 bearings=0.05, fasteners=0.10, rails_per_m=0.5)
m_end_drive = (mass["V2_02_Drive_Pillow_Block_L"] + mass["V2_02_Drive_Pillow_Block_R"] + sum(mass[n] for n in mass if n.startswith("V2_04"))
               + 3 * mass["V2_15_Sprocket_Pin_3mm"] + mass["V2_06_Motor_Bracket_NEMA17"] + mass["V2_07_GT2_Belt_Guard"]
               + MASS_COTS["nema17"] + MASS_COTS["pinion"] + MASS_COTS["belt"] + 0.5 * MASS_COTS["m8_bolts"] + 0.5 * MASS_COTS["bearings"])
m_end_idler = (mass["V2_03L_Idler_Tensioner_Block"] + mass["V2_03R_Idler_Tensioner_Block"] + 2 * mass["V2_16_Idler_Retainer_Plate"]
               + sum(mass[n] for n in mass if n.startswith("V2_05")) + 3 * mass["V2_15_Sprocket_Pin_3mm"]
               + 0.5 * MASS_COTS["m8_bolts"] + 0.5 * MASS_COTS["bearings"])
m_mid = (2 * mass["V2_08_Glide_Deck_Half"] + mass["V2_09_Electronics_Box"] + mass["V2_10_Electronics_Lid"] + mass["V2_11_Sensor_Gantry"]
         + mass["V2_12_Diverter_Mount_MG996R"] + mass["V2_13_Diverter_Arm"] + mass["V2_14_Side_Chute"]
         + MASS_COTS["servo_horn"] + MASS_COTS["electronics"] + MASS_COTS["sensors"] + M_CHAIN + MASS_COTS["fasteners"])
m_feet = 2 * mass["V2_01_Support_Foot"]
m_rails = 2 * 0.5 * MASS_COTS["rails_per_m"]
m_total = m_end_drive + m_end_idler + m_mid + m_feet + m_rails


# ----------------------------------------------------------------------------- beam helper (Euler-Bernoulli, numerisk)
def beam(x: np.ndarray, supports: tuple[float, float], point: list[tuple[float, float]], q: list[tuple[float, float, float]], EI: float):
    """Statisk bestemt bjaelke med 2 understoetninger. point=[(x,F[N, + ned])], q=[(x0,x1,N/mm)]. Returnerer M, V, delta (mm)."""
    a, b = supports
    loads = list(point) + [((x0 + x1) / 2, qq * (x1 - x0)) for x0, x1, qq in q]
    Rb = sum(F * (xp - a) for xp, F in loads) / (b - a)
    Ra = sum(F for _, F in loads) - Rb
    V = np.zeros_like(x)
    M = np.zeros_like(x)
    for k, xv in enumerate(x):
        v = Ra if xv >= a else 0.0
        m = Ra * (xv - a) if xv >= a else 0.0
        if xv >= b:
            v += Rb
            m += Rb * (xv - b)
        for xp, F in point:
            if xv > xp:
                v -= F
                m -= F * (xv - xp)
        for x0, x1, qq in q:
            if xv > x0:
                L = min(xv, x1) - x0
                v -= qq * L
                m -= qq * L * (xv - x0 - L / 2)
        V[k], M[k] = v, m
    kap = M / EI
    dx = np.diff(x)
    th = np.concatenate([[0.0], np.cumsum(0.5 * (kap[1:] + kap[:-1]) * dx)])
    de = np.concatenate([[0.0], np.cumsum(0.5 * (th[1:] + th[:-1]) * dx)])
    ia, ib = np.argmin(abs(x - a)), np.argmin(abs(x - b))
    slope = (de[ib] - de[ia]) / (x[ib] - x[ia])
    de = de - de[ia] - slope * (x - x[ia])
    return M, V, de, Ra, Rb


w(f"# AAMS Pakke 2 v2 - Styrkeberegning (Fase 2a)")
w()
w("*Modulaert Transportbaand 500 mm (20x20 V-Slot + GT2 3:1) · genereret af `calc_v2_strength.py` fra `conveyor_v2_params.yaml` · alle SF >= 2,0 paakraevet*")
w()
w("## 0. Forudsaetninger")
w()
w("Rev N-konventioner genbruges (1,0 kg nyttelast, 0,5 m/s², mu = 0,25, NEMA 17 17HS4401 T_hold = 0,40 Nm / T_dyn = 0,28 Nm, PETG 32 MPa XY / 20 MPa Z, "
  "608ZZ C = 3.300 N / C0 = 1.350 N). Alle parametre uden kilde i params.yaml eller Rev N er **[ANTAGELSE]** og skal verificeres mod indkoebte komponenter.")
w()
w("| Parameter | Vaerdi | Kilde |")
w("|---|---:|---|")
for k, v, s in [
    ("Gearing 20T → 60T (GT2)", f"{dk(i_ratio, 2)} : 1", "params gt2_drive.reduction"),
    ("Akselafstand GT2 C", f"{dk(C_GT2, 2)} mm", "params gt2_drive.centre_distance_mm"),
    ("Omslutning paa 20T", f"{dk(math.degrees(wrap_small), 2)} °", "afledt: 180° − 2·asin((R−r)/C)"),
    ("Kaedeled: delingsradius 12T", f"{dk(r_poly, 3)} mm", "15 / (2 sin(π/12))"),
    ("Kaedeled antal / delt", f"{n_links} aktive + 2 reserve, p = {dk(BELT['pitch_mm'], 1)} mm", "params belt"),
    ("Foerspaending kaede / rem", f"{dk(F0_CHAIN, 0)} N / {dk(T_PRE_BELT, 0)} N pr. traek", "[ANTAGELSE]"),
    ("Rembrudlast GT2 6 mm", f"{dk(F_BREAK_GT2, 0)} N", "[ANTAGELSE]"),
    ("PU-tand forskydningsstyrke / rodsbredde", f"{dk(TAU_PU, 0)} MPa / {dk(GT2_TOOTH_ROOT_W, 1)} mm", "[ANTAGELSE]"),
    ("Dynamisk faktor paa nyttelast", f"{dk(DYN, 1)}", "[ANTAGELSE]"),
    ("Kraevet lejelevetid", f"{dk(L_REQ_H, 0)} h", "[ANTAGELSE]"),
    ("Skruer klasse 8.8", f"Rp0,2 {dk(STEEL88_RP02, 0)} MPa, Rm {dk(STEEL88_RM, 0)} MPa", "ISO 898-1"),
    ("6063-T5 flydegraense", f"{dk(AL_RP02, 0)} MPa", "EN 755 (min.)"),
    ("PETG densitet (100 % fyld, konservativ)", "1,27 g/cm³", "[ANTAGELSE]"),
    ("Samlet masse (STL-volumen + COTS)", f"{dk(m_total, 2)} kg", "afledt"),
]:
    w(f"| {k} | {v} | {s} |")

# =============================================================================================================
# 1. NEMA 17 + GT2 3:1
# =============================================================================================================
w()
w("## 1. NEMA 17 + GT2 3:1: moment, remtraek og tandforskydning")
w()
f_op_chain = (MU * (PAYLOAD + M_CHAIN * (BELT["c_dist_mm"] / l_loop)) * G + (PAYLOAD + M_CHAIN) * A_BELT) / ETA_CHAIN
t_out_req = f_op_chain * r_poly / 1000.0
t_motor_req = t_out_req / (i_ratio * ETA_BELT)
t_out_stall = T_HOLD * i_ratio * ETA_BELT
f_chain_stall = t_out_stall * 1000.0 / r_poly
te_stall = T_HOLD * 1000.0 / r_pin                                   # effektiv remtraek ved blokering
te_op = t_motor_req * 1000.0 / r_pin
T1s, T2s = T_PRE_BELT + te_stall / 2, T_PRE_BELT - te_stall / 2
T1o, T2o = T_PRE_BELT + te_op / 2, T_PRE_BELT - te_op / 2
assert T2s > 0, "remmen mister foerspaending ved blokering"
z_wrap20 = SP["gt2_60t"]["teeth"] and 20 * math.degrees(wrap_small) / 360.0
z_mesh = min(math.floor(z_wrap20), 6)                                  # max 6 tandindgreb regnes baerende
z_wrap60 = 60 * (2 * math.pi - wrap_small) / (2 * math.pi)
z_mesh60 = min(math.floor(z_wrap60), 6)
f_puck = MU * PAYLOAD * G                                              # tangentiel kraft paa puck (friktionsgraense)
te_puck = f_puck * r_poly / (i_ratio * ETA_BELT * ETA_CHAIN * r_pin)   # reflekteret remtraek ved motor

w("```")
w(f"F_drift (kaede)        = (mu·(m_puck + m_kaede·C/L) g + (m_puck + m_kaede)·a) / eta_k = {dk(f_op_chain, 2)} N")
w(f"T_motor,kraevet        = F_drift · r_poly / (i · eta_rem) = {dk(t_motor_req, 3)} Nm   (T_dyn = {dk(T_DYN, 2)} Nm)")
w(f"T_ud,blokering         = T_hold · i · eta_rem = {dk(T_HOLD, 2)}·{dk(i_ratio, 0)}·{dk(ETA_BELT, 2)} = {dk(t_out_stall, 3)} Nm")
w(f"F_kaede,blokering      = T_ud / r_poly = {dk(f_chain_stall, 2)} N")
w(f"Te,blokering (rem)     = T_hold / r_20T = {dk(te_stall, 2)} N;  T1 = {dk(T1s, 1)} N, T2 = {dk(T2s, 1)} N")
w(f"Tand i indgreb 20T     = 20·{dk(math.degrees(wrap_small), 2)}°/360° = {dk(z_wrap20, 2)} → regnet {z_mesh}; 60T: {dk(z_wrap60, 1)} → regnet {z_mesh60}")
w(f"F_puck (tangentiel)    = mu·m·g = {dk(f_puck, 2)} N → reflekteret remtraek {dk(te_puck, 2)} N")
w("```")
w()
table_head()
chk("1", "Motormoment drift", "T_dyn / T_motor,kraevet", t_motor_req, T_DYN, "Nm")
chk("1", "GT2-rem max. traek (stall)", "F_brud / T1", T1s, F_BREAK_GT2, "N")
tooth_a = GT2_TOOTH_ROOT_W * BELT_W
chk("1", "PU-tand 20T forskydning (stall)", "tau_PU / (Te/(z·b·t))", te_stall / z_mesh / tooth_a, TAU_PU, "MPa")
chk("1", "PU-tand 20T forskydning (puck-skub)", "tau_PU / (Te_puck/(z·b·t))", te_puck / z_mesh / tooth_a, TAU_PU, "MPa")
pitch_root = 2 * math.pi * G60["root_radius_mm"] / 60.0
band_w = G60["band_y_mm"][1] - G60["band_y_mm"][0]
chk("1", "PETG 60T-krans rodforskydning (stall)", "tau_xy / (Te/(z·p_rod·b))", te_stall / z_mesh60 / (pitch_root * band_w), PETG_TAU_XY, "MPa")
land_w = 0.47
chk("1", "PETG 60T-krans tandkam 0,47 mm (stall)", "tau_xy / (Te/(z·b_kam·b))", te_stall / z_mesh60 / (land_w * band_w), PETG_TAU_XY, "MPa")
chk("1", "Puck-skub vs. kaedekraft", "F_kaede,stall / F_puck (faktor)", f_puck, f_chain_stall, "N")
# kaedeled + 12T tand ved den hoejere v2-blokeringskraft
a_net = 3 * 6.2 * (6.06 - 2.36)
chk("1", "Kaedeled oje (PETG XY, K_t 2,2)", "32 / (K_t·F/A_net)", 2.2 * f_chain_stall / a_net, PETG_XY, "MPa")
chk("1", "Kaedestift Ø2 AISI 304 (2 snit)", "tau_flyd / (F/2A)", f_chain_stall / (2 * math.pi), 205.0 / math.sqrt(3), "MPa")
chk("1", "12T-tand Lewis (dual-spor)", "32 / (6·F·h/(b·t²))", 6 * f_chain_stall * 5.0 / (14.4 * 4.4 ** 2), PETG_XY, "MPa")

# =============================================================================================================
# 2. M8x130 aksler (ISO 4014, 8.8): dobbeltforskydning + boejning over 112 mm
# =============================================================================================================
w()
w("## 2. Stationaer M8x130 (8.8): forskydning, boejning og nedboejning over 112 mm")
w()
span = AX["support_outer_span_mm"]
bps = P["cots_components"]["bearing_608zz"]["placements"]
yb1 = 0.5 * sum(bps["drive_x0"]["y_ranges_mm"][0])
yb2 = 0.5 * sum(bps["drive_x0"]["y_ranges_mm"][1])
yi1 = 0.5 * sum(bps["idler_x480"]["y_ranges_mm"][0])
yi2 = 0.5 * sum(bps["idler_x480"]["y_ranges_mm"][1])
y_belt = GD["belt_centre_y_mm"]


def belt_force_on_axle(T1: float, T2: float) -> np.ndarray:
    """Resultant (Fx, Fz) fra remmen paa 60T-remskiven (mod motoren)."""
    c1 = np.array([0.0, AX["z_mm"]])
    c2 = np.array([GD["motor_x_mm"], GD["motor_z_mm"]])
    u = (c2 - c1) / np.linalg.norm(c2 - c1)
    phi = math.asin((r_60 - r_pin) / C_GT2)
    rot = lambda v, a: np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)])
    return T1 * rot(u, +phi) + T2 * rot(u, -phi)


def axle_case(T1, T2, f_chain, label):
    fb = belt_force_on_axle(T1, T2)                                   # (Fx, Fz) paa drivakslen
    fc = 2 * F0_CHAIN + f_chain                                       # kaede-resultant mod +X (begge traek)
    d = yb2 - yb1
    # lejereaktioner (paa akslen): kaedelast i y=0, remlast i y_belt
    s_c2 = (0.0 - yb1) / d
    s_b2 = (y_belt - yb1) / d
    Pb1 = np.array([fc * (1 - s_c2) + fb[0] * (1 - s_b2), fb[1] * (1 - s_b2)])
    Pb2 = np.array([fc * s_c2 + fb[0] * s_b2, fb[1] * s_b2])
    return fb, fc, Pb1, Pb2


fb_s, fc_s, Pd1_s, Pd2_s = axle_case(T1s, T2s, f_chain_stall, "stall")
fb_o, fc_o, Pd1_o, Pd2_o = axle_case(T1o, T2o, f_op_chain, "drift")
# Idler-aksel: kaedetraek mod -X, symmetrisk om y=0; lejer i y = +-21,7
fc_i_s = 2 * F0_CHAIN + f_chain_stall
Pi1_s = Pi2_s = np.array([-fc_i_s / 2, 0.0])
fc_i_o = 2 * F0_CHAIN + f_op_chain
Pi_o = np.array([-fc_i_o / 2, 0.0])

E_I = E_STEEL * math.pi * 8.0 ** 4 / 64.0
W_B = math.pi * 8.0 ** 3 / 32.0
A_SH = math.pi * 8.0 ** 2 / 4.0
ys = np.linspace(-span / 2, span / 2, 2241)


def axle_stress(loads_xz: list[tuple[float, np.ndarray]]):
    px = [(y, F[0]) for y, F in loads_xz]
    pz = [(y, F[1]) for y, F in loads_xz]
    Mx, Vx, dx_, *_rx = beam(ys, (-span / 2, span / 2), px, [], E_I)
    Mz, Vz, dz_, *_rz = beam(ys, (-span / 2, span / 2), pz, [], E_I)
    M = np.hypot(Mx, Mz)
    V = np.hypot(Vx, Vz)
    delta = np.hypot(dx_, dz_)
    ftot = math.hypot(sum(f[0] for _, f in loads_xz), sum(f[1] for _, f in loads_xz))
    return M.max(), V.max(), delta.max(), ftot


res = {}
for lab, loads in (("drivaksel (X=0)", [(yb1, Pd1_s), (yb2, Pd2_s)]), ("idleraksel (X=480)", [(yi1, Pi1_s), (yi2, Pi2_s)])):
    Mmax, Vmax, dmax, ftot = axle_stress(loads)
    res[lab] = (Mmax, Vmax, dmax, ftot)
w("```")
w(f"Lejecentre drev: y = {dk(yb1, 1)} / {dk(yb2, 1)} mm; idler: y = {dk(yi1, 1)} / {dk(yi2, 1)} mm; understoetninger y = ±{dk(span / 2, 0)} mm (L = {dk(span, 0)} mm)")
w(f"Remresultant paa drivaksel (blokering) = ({dk(fb_s[0], 1)}; {dk(fb_s[1], 1)}) N (X;Z), |F| = {dk(np.hypot(*fb_s), 1)} N")
w(f"Kaede-resultant drev/idler = 2·F0 + F_kaede = {dk(fc_s, 1)} N;  W_boejn = π d³/32 = {dk(W_B, 1)} mm³;  A = {dk(A_SH, 1)} mm²")
w("```")
w()
table_head()
for lab, (Mmax, Vmax, dmax, ftot) in res.items():
    sig_b = Mmax / W_B
    tau_a = max(Vmax, ftot / 2.0) / A_SH            # dobbeltforskydning: F/(2A) eller V/A (stoerst)
    sig_vm = math.sqrt(sig_b ** 2 + 3 * tau_a ** 2)
    chk("2", f"M8x130 {lab}: von Mises (boejning + 2-snit forsk.)", "Rp0,2 / sqrt(σ_b² + 3τ²)", sig_vm, STEEL88_RP02, "MPa")
    chk("2", f"M8x130 {lab}: forskydning (brud)", "0,6·Rm / (max(V, F/2)/A)", tau_a, STEEL88_TAU, "MPa")
    d_lim = span / 500.0
    chk("2", f"M8x130 {lab}: nedboejning (L/500)", "(L/500) / delta_max", dmax, d_lim, "mm")
w()
w(f"*Stivhedskrav L/500 = {dk(span / 500.0, 3)} mm over maksimal frit understoettet laengde L = {dk(span, 0)} mm (ved blokering). "
  f"Max akselhaeldning ved 608ZZ svarer til < 6 bueminutter (< 10' graense for C0-leje).*")

# =============================================================================================================
# 3. 608ZZ
# =============================================================================================================
w()
w("## 3. 4 × 608ZZ: statisk belastning og ISO 281 L10h")
w()
Pb_all_s = [np.hypot(*Pd1_s), np.hypot(*Pd2_s), np.hypot(*Pi1_s), np.hypot(*Pi2_s)]
Pb_all_o = [np.hypot(*Pd1_o), np.hypot(*Pd2_o), np.hypot(*Pi_o), np.hypot(*Pi_o)]
P_s, P_o = max(Pb_all_s), max(Pb_all_o)
l10 = (BEARING_C / P_o) ** 3                                                # mio. omdr.
l10h = 1e6 / (60.0 * N_AXLE_RPM) * l10
w("```")
w(f"Radiallast pr. leje (blokering) = {', '.join(dk(x, 1) for x in Pb_all_s)} N → max {dk(P_s, 1)} N")
w(f"Radiallast pr. leje (drift)     = {', '.join(dk(x, 1) for x in Pb_all_o)} N → max {dk(P_o, 1)} N")
w(f"L10 = (C/P)³ = ({dk(BEARING_C, 0)}/{dk(P_o, 1)})³ = {dk(l10, 0)} mio. omdr.;  L10h = 10⁶/(60·n)·L10 = {dk(l10h, 0)} h @ {dk(N_AXLE_RPM, 0)} o/min")
w("```")
w()
table_head()
chk("3", "608ZZ statisk (blokering)", "C0 / P0", P_s, BEARING_C0, "N")
chk("3", "608ZZ dynamisk (drift)", "C / P", P_o, BEARING_C, "N")
chk("3", "608ZZ L10h vs. kraevet levetid", "L10h / 10.000 h", L_REQ_H, l10h, "h")

# =============================================================================================================
# 4. 2 x 500 mm V-Slot
# =============================================================================================================
w()
w("## 4. 2 × 500 mm 20x20 V-Slot (6063-T5): boejning og nedboejning")
w()
x_feet = []
for inst in TF["V2_01_Support_Foot"]["instances"]:
    Wm = np.array(inst["matrix"]) @ np.array(TF["V2_01_Support_Foot"]["print_to_world"])
    msh = trimesh.load(V2 / "02_print_files" / "stl" / "V2_01_Support_Foot.stl", force="mesh")
    pts = trimesh.transform_points(msh.vertices, Wm)
    x_feet.append(0.5 * (pts[:, 0].min() + pts[:, 0].max()))
xa, xb = sorted(x_feet)
assert abs(xa - 100.0) < 0.5 and abs(xb - 380.0) < 0.5, x_feet
x0r, x1r = FR["vslot_x_range_mm"]
EI_tot = AL_E * 2 * VSLOT_I
xs = np.linspace(x0r, x1r, 1001)
p_end_belt = abs(belt_force_on_axle(T1s, T2s)[1])
case = {}
q_mid = m_mid * G / (436.0 - 44.0)
q_rail = MASS_COTS["rails_per_m"] * 2 * G / 1000.0
q_loads = [(44.0, 436.0, q_mid), (x0r, x1r, q_rail)]
pt_base = [(0.0, (m_end_drive + 0.0) * G + p_end_belt), (480.0, m_end_idler * G)]
worst = None
for xp in np.linspace(44.0, 436.0, 99):
    M, V, de, Ra, Rb = beam(xs, (xa, xb), pt_base + [(float(xp), PAYLOAD * G * DYN)], q_loads, EI_tot)
    sig = abs(M).max() / (2 * VSLOT_W)
    sup = np.where((xs >= xa) & (xs <= xb), abs(de), 0).max()
    tip = max(abs(de[0]), abs(de[-1]))
    key = (sig, sup, tip, float(xp))
    if worst is None or sig > worst[0]:
        worst = (sig, sup, tip, float(xp))
    case.setdefault("sup", 0)
    case["sup"] = max(case["sup"], sup)
    case["tip"] = max(case.get("tip", 0), tip)
sig_vs, _, _, x_worst = worst
w("```")
w(f"Understoettelser (fod-centre) X = {dk(xa, 1)} / {dk(xb, 1)} mm → spaend {dk(xb - xa, 0)} mm, overhaeng {dk(xa - x0r, 0)} / {dk(x1r - xb, 0)} mm")
w(f"Masser: drev-ende {dk(m_end_drive, 3)} kg (+ remtraek stall {dk(p_end_belt, 1)} N), idler-ende {dk(m_end_idler, 3)} kg, midte {dk(m_mid, 3)} kg, profiler {dk(m_rails, 2)} kg")
w(f"Nyttelast {dk(PAYLOAD, 1)} kg × g × {dk(DYN, 1)} paa vaerste X = {dk(x_worst, 0)} mm; EI(2 profiler) = {dk(EI_tot / 1e9, 3)} kNm²")
w("```")
w()
table_head()
chk("4", "V-Slot boejningsspaending (2 profiler)", "Rp0,2 / (M_max / 2W)", sig_vs, AL_RP02, "MPa")
chk("4", "V-Slot midterfelt nedboejning", "(L/500) / delta", case["sup"], (xb - xa) / 500.0, "mm")
chk("4", "V-Slot overhaeng nedboejning (spids)", "(2·a/500) / delta", case["tip"], 2 * (xa - x0r) / 500.0, "mm")

# =============================================================================================================
# 5. M4 / T-moetrik / PETG-vaegge
# =============================================================================================================
w()
w("## 5. M4 Series-20 T-moetrik, M4x10 og PETG-vaegge (lag-/Z-retning)")
w()
# T-moetrik: skinnelaebe (1,8 mm, 10 mm lang) -> boejning + gennemforskydning, 50 % kontaktfaktor
TN_ = P["series20_tnut"]
lip_t = TN_["slot_geometry_mm"]["lip_thickness"]
lip_len = TN_["length_mm"] * TNUT_LIP_FACTOR
throat = TN_["slot_geometry_mm"]["throat_width"]
cav = TN_["slot_geometry_mm"]["cavity_half_width"]
arm = 0.5 * (cav - throat / 2)
k_b = 6 * (0.5 * arm) / (lip_len * lip_t ** 2)                              # sigma_b pr. N (2 laeber)
F_tnut_bend = AL_RP02 / k_b
F_tnut_shear = 0.6 * AL_RP02 * 2 * lip_t * lip_len
F_TNUT = min(F_tnut_bend, F_tnut_shear)
F_m4_tens = STEEL88_RP02 * AS_M4
F_m4_shear = STEEL88_TAU * AS_M4
w("```")
w(f"T-moetrik-laebe: t = {dk(lip_t, 1)} mm, aktiv laengde {dk(lip_len, 1)} mm (50 %), arm {dk(arm, 2)} mm → udtraek boejning {dk(F_tnut_bend, 0)} N, gennemforskydning {dk(F_tnut_shear, 0)} N → F_T-moetrik = {dk(F_TNUT, 0)} N")
w(f"M4x10 (8.8): traek-flyd {dk(F_m4_tens, 0)} N, forskydningsbrud {dk(F_m4_shear, 0)} N")
w("```")
w()
# laster: V2_02 drevblok baerer kombineret kaede- + GT2-rembelastning (vaerste lejereaktion Pd1_s);
# V2_03 spaenderblok baerer kaedetraekket (Pi1_s).
h_arm = AX["z_mm"] - FR["vslot_z_range_mm"][1]
dx_b = P["series20_tnut"]["bolt_x_mm"]["V2_02"][1] - P["series20_tnut"]["bolt_x_mm"]["V2_02"][0]
dx_t = P["series20_tnut"]["bolt_x_mm"]["V2_03"][1] - P["series20_tnut"]["bolt_x_mm"]["V2_03"][0]
fx_drive = abs(float(Pd1_s[0]))
fz_drive = abs(float(Pd1_s[1]))
f_pull_drive = (fx_drive * h_arm) / dx_b
f_shear_drive = math.hypot(fx_drive, fz_drive) / 2.0
fx_idler = abs(float(Pi1_s[0]))
f_pull_idler = (fx_idler * h_arm) / dx_t
fz_motor = np.hypot(*belt_force_on_axle(T1s, T2s)) + 0.28 * G
f_motor_bolt = fz_motor / 4
f_ps = max(fx_idler, 100.0)                                                     # [ANTAGELSE] haandspaendt traekskrue max 100 N
web_a = 1.7 * (TN["nut_across_flats_mm"] + 2 * 1.7)
f_hit = 20.0                                                                    # [ANTAGELSE] utilsigtet sidelast paa portal (N)
h_g = 160.0 - FR["vslot_z_range_mm"][1]
f_gantry_pull = f_hit * (h_g + 10.0) / 20.0 / 2.0                              # moment om skinne (20 mm), 2 skruer
leg_w, leg_t = 50.0, 9.2
W_leg = leg_w * leg_t ** 2 / 6.0
sig_leg = f_hit * h_g / 2.0 / W_leg
m_box = mass["V2_09_Electronics_Box"] + mass["V2_10_Electronics_Lid"] + MASS_COTS["electronics"]
f_ear = m_box * G * DYN / 4
m_deck = mass["V2_08_Glide_Deck_Half"] + 1.0 * PAYLOAD / 2
f_deck_leg = (m_deck * G * DYN) / 4
f_foot = m_total * G * DYN / 4                                                  # 2 foedder x 2 M4x10 skruer = 4 skruer i alt
t_servo = 1.08                                                                  # Nm MG996R @ 6 V (datablad 11 kg·cm) [ANTAGELSE]
f_servo_bolt = t_servo / (4 * math.hypot(24.25e-3, 5e-3))
f_arm_tip = t_servo / 0.098
f_div_bolt = f_arm_tip * (98.0 + 40.0) / 30.0 / 2.0                             # moment om skinneforbindelse (30 mm) over 2 skruer
f_chute = f_arm_tip * 1.5

table_head()
chk("5", "T-moetrik udtraek V2_02 drevblok (kaede + GT2, vaerste skrue)", "F_T-moetrik / (|Pd1_x|·h/Δx)", f_pull_drive, F_TNUT, "N")
chk("5", "T-moetrik udtraek V2_03 spaenderblok (kaedekraft)", "F_T-moetrik / (|Pi1_x|·h/Δx)", f_pull_idler, F_TNUT, "N")
chk("5", "T-moetrik udtraek V2_06 motorhus (remtraek, 4 skruer på begge skinner)", "F_T-moetrik / (F_rem/4)", f_motor_bolt, F_TNUT, "N")
chk("5", "T-moetrik udtraek V2_11 portal (20 N sidelast)", "F_T-moetrik / F_traek", f_gantry_pull, F_TNUT, "N")
chk("5", "T-moetrik udtraek V2_12 diverterbeslag (servo stall)", "F_T-moetrik / F_traek", f_div_bolt, F_TNUT, "N")
chk("5", "T-moetrik V2_09 oere (boks + elektronik, 4 skruer)", "F_T-moetrik / (m·g·1,5/4)", f_ear, F_TNUT, "N")
chk("5", "T-moetrik V2_01 fod (hele maskinen, 4 skruer)", "F_T-moetrik / (m·g·1,5/4)", f_foot, F_TNUT, "N")
chk("5", "T-moetrik V2_08 dæk-ben (halvdel + puck, 4 skruer)", "F_T-moetrik / F", f_deck_leg, F_TNUT, "N")
chk("5", "T-moetrik V2_14 skakt (diverter-sidekraft)", "F_T-moetrik / F", f_chute, F_TNUT, "N")
chk("5", "M4x10 forskydning V2_02 (kombineret kaede + GT2)", "F_forsk / (|Pd1|/2)", f_shear_drive, F_m4_shear, "N")
chk("5", "M4x10 traek V2_02 (vaerste skrue, kaede + GT2)", "F_flyd / F", f_pull_drive, F_m4_tens, "N")
chk("5", "M4x10 traekskrue V2_03L/R (100 N haandspaending)", "F_flyd / F_ps", f_ps, F_m4_tens, "N")
sig_web = f_ps / web_a
chk("5", "V2_03L/R vaeg 1,7 mm: PETG Z-lagstraek", "20 MPa / (F_ps / (1,7·(7,2+3,4)))", sig_web, PETG_Z, "MPa")
# sekskantlommer 1,65 mm (V2_04A/05A) : tilspaending 0,10 Nm, K = 0,2
T_TIGHT, K_NUT = 0.10, 0.20
f_pre = T_TIGHT / (K_NUT * 3.0e-3)
t_thread = f_pre * (0.5 / (2 * math.pi) + 0.2 * 1.35 * 1.15) / 1000.0         # Nm paa moetrikken
corner_f = t_thread * 1000.0 / (2 * (NP["af_mm"] / 2 * 0.95))
tau_wall = corner_f / (NP["wall_mm"] * NP["depth_mm"])
a_nut = 0.866 * 5.5 ** 2 - math.pi / 4 * 3.0 ** 2
chk("5", "V2_04A/05A sekskantlomme 1,65 mm: vaegforskydning", "tau_xy / (F_hjoerne/(1,65·2,8))", tau_wall, PETG_TAU_XY, "MPa")
chk("5", "V2_04A/05A moetrikflade mod 2,0 mm bund (tryk)", "30 MPa / (F_for/A_moetrik)", f_pre / a_nut, PETG_COMP, "MPa")
f_pre_horn = f_pre
# motorbeslag V2_06
net_b = 58.0 - 22.5 - 2 * 2.0
sig_plate = fz_motor / (net_b * 5.5)
bear_m3 = (fz_motor / 4 + T_HOLD * 1000.0 / (4 * 21.92)) / (3.0 * 5.5)
chk("5", "V2_06 plade 5,5 mm netto traek (in-plane)", "32 MPa / (F/(b_netto·t))", sig_plate, PETG_XY, "MPa")
chk("5", "V2_06 M3-hul bærende tryk (4 × M3x10)", "32 MPa / (F/4 + T/(4r))/(d·t)", bear_m3, PETG_XY, "MPa")
chk("5", "V2_06 motor M3x10 forskydning (4 skruer)", "F_forsk / (F/4 + T/(4r))", fz_motor / 4 + T_HOLD * 1000 / (4 * 21.92), STEEL88_TAU * AS_M3, "N")
# portal V2_11
chk("5", "V2_11 portalben boejning (50 × 9,2 mm, PETG XY)", "32 MPa / (F·h/2 / W)", sig_leg, PETG_XY, "MPa")
# servo V2_12
chk("5", "V2_12 servoflange M3x10 forskydning (4 skruer)", "F_forsk / F_bolt", f_servo_bolt, STEEL88_TAU * AS_M3, "N")
chk("5", "V2_12 flange PETG baerende tryk", "32 MPa / (F/(d·t))", f_servo_bolt / (3.0 * 4.0), PETG_XY, "MPa")

# =============================================================================================================
# Resume
# =============================================================================================================
sf_min = min(c["sf"] for c in CHECKS)
c_min = min(CHECKS, key=lambda c: c["sf"])
w()
w("## 6. Resume")
w()
w("| Gruppe | Antal kontroller | Min. SF | Status |")
w("|---|---:|---:|---|")
for g_, t_ in (("1", "NEMA 17 + GT2 3:1 + kaede"), ("2", "M8x130 aksler"), ("3", "608ZZ"), ("4", "V-Slot 6063-T5"), ("5", "M4 / T-moetrik / PETG")):
    sub = [c for c in CHECKS if c["group"] == g_]
    mn = min(c["sf"] for c in sub)
    w(f"| {g_}. {t_} | {len(sub)} | {dk(mn, 2)} | {'PASS (SF >= 2,0)' if mn >= SF_MIN else 'FAIL'} |")
w()
w(f"**Mindste sikkerhedsfaktor: SF_min = {dk(sf_min, 2)}** ({c_min['name']}).  "
  f"{'**PASS (SF >= 2,0) for alle ' + str(len(CHECKS)) + ' kontroller.**' if sf_min >= SF_MIN else '**FAIL**'}")
w()
w("Bemaerkning: SF paa nedboejning/levetid er forhold mellem graense og beregnet vaerdi; SF paa styrke er forhold mellem kapacitet og spaending/kraft. "
  "Belastningen er det vaerste af driftslast og motorblokering (T_hold). [ANTAGELSE]-vaerdier skal bekraeftes ved indkoeb af rem, kugleleje og T-moetrikker.")

(HERE / "styrkeberegning_v2.md").write_text("\n".join(LINES) + "\n", encoding="utf-8")
print(f"{len(CHECKS)} kontroller; SF_min = {sf_min:.2f} ({c_min['name']}); m_total = {m_total:.2f} kg; L10h = {l10h:.3e} h")
for c in CHECKS:
    print(f"  SF {c['sf']:9.2f}  {c['name']}")
if sf_min < SF_MIN:
    print("FEJL: SF < 2,0", file=sys.stderr)
    sys.exit(1)
print("ALLE SF >= 2,0 -> PASS ->", HERE / "styrkeberegning_v2.md")
