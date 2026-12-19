#!/usr/bin/env python3
"""
AAMS Machine #8 (ASRS, Rev E) - styrkeberegning ved NOMINEL last.
Krav: sikkerhedsfaktor SF >= 1,50 for reol, mast, gaffel, T8, GT2 og motor.

Kør:  python 04_calculations/calc_strength.py     (EXIT 0 = alle SF >= 1,50)

Ærlighed om forudsætninger
  * Masser = STL-volumen x 1,27 g/cm3 (PETG) ved 100 % fyldning = øvre grænse (konservativt).
  * Tilladelige PETG-spændinger er bevidst lave (lag-retning/fladt printet): se MATERIAL.
  * Motor-/lejekatalogtal er TYPISKE værdier - verificér mod de leverede databladene.
    De står som konstanter øverst, så de kan rettes og scriptet køres igen.
  * Dette er en nominel (kvasi-statisk + acceleration) beregning, ingen udmattelse/støj/
    termisk analyse. Fysiske accepttest står i 05_assembly_guide/README.md.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import trimesh
import yaml

ROOT = Path(__file__).resolve().parent.parent
P = yaml.safe_load((ROOT / "_generator" / "asrs_params.yaml").read_text(encoding="utf-8"))
STL = ROOT / "02_print_files" / "stl"
G = 9.81
SF_MIN = 1.50

# ---------------------------------------------------------------- materialer/hardware
MATERIAL = {
    "PETG_density_g_cm3": 1.27,
    "PETG_sigma_allow_MPa": 20.0,    # lag-retning/fladt printet (arket: ~45-50 MPa XY) -> konservativt 20
    "PETG_tau_allow_MPa": 12.0,      # forskydning i print
    "PETG_E_MPa": 1500.0,
    "steel_sigma_y_MPa": 355.0,      # blød/hærdet Ø8 stålstang, konservativt
    "steel_E_MPa": 200000.0,
    "steel_density_g_cm3": 7.85,
}
HW = {
    "LM8UU_C_dyn_N": 100.0,          # ANTAGET lav katalogværdi (typisk 200-300 N)
    "NEMA17_4401_hold_Nm": 0.40,     # 17HS4401 holdemoment (typisk)
    "NEMA17_4401_pullout_Nm": 0.12,  # ANTAGET udtrækmoment ved 3-4 omdr./s på 12 V (konservativt)
    "NEMA17_pancake_hold_Nm": 0.13,  # 17HS08-1004S
    "NEMA17_pancake_pullout_Nm": 0.05,
    "motor_mass_kg": 0.28, "pancake_mass_kg": 0.13,
    "GT2_6mm_working_N": 100.0,      # ANTAGET tilladelig arbejdslast 6 mm GT2 (brud >> 250 N)
    "belt_preload_N": 12.0,          # montage-forspænding pr. rem (guide: 5 N..15 N)
    "belt_clamp_hold_N": 60.0,       # ANTAGET holdekraft: glat slids + 2 stk M3 sætskruer pr. rem-ende; SKAL trækprøves (>= 30 N krævet)
    "T8_root_dia_mm": 6.0, "T8_pitch_dia_mm": 7.0, "T8_lead_mm": 2.0, "T8_nut_len_mm": 15.0,
    "T8_mu": 0.20,                   # messing/stål tør, konservativt
    "M3_selftap_pull_N": 150.0,      # ANTAGET udtræk M3 i PETG, 3 mm indgreb
}

rows: list[tuple[str, str, float, float, str]] = []   # (gruppe, kriterium, SF, værdi, note)


def add(group: str, name: str, capacity: float, demand: float, unit: str):
    sf = capacity / demand if demand > 0 else float("inf")
    rows.append((group, name, sf, demand, f"krav {demand:.4g} {unit} vs kapacitet {capacity:.4g} {unit}"))


def mass_g(stl_name: str) -> float:
    m = trimesh.load_mesh(str(STL / f"{stl_name}.stl"), force="mesh")
    return abs(m.volume) / 1000.0 * MATERIAL["PETG_density_g_cm3"]   # mm3 -> cm3 -> g


def rod_mass_g(dia: float, length: float) -> float:
    return math.pi * (dia / 2) ** 2 * length / 1000.0 * MATERIAL["steel_density_g_cm3"]


# ---------------------------------------------------------------- masser
pal = P["pallet"]
payload_kg = pal["max_payload_g"] / 1000.0
m_pallet_kg = mass_g("Pallet_C1L1") / 1000.0 + 0.025                      # palle + puck (Ø35x18 PETG, øvre grænse 25 g)
W_load_N = (payload_kg + m_pallet_kg) * G                                  # én palle inkl. nyttelast
zr, zl, xr = P["steel_rods_mm"]["z_rods"], P["steel_rods_mm"]["z_leadscrew"], P["steel_rods_mm"]["x_rods"]

m_zstage = (mass_g("ASRS_E12_Z_Carriage") + mass_g("ASRS_E15_Fork_Tray") + mass_g("ASRS_E16_Fork_Blade")
            ) / 1000.0 + HW["pancake_mass_kg"] + 0.03                     # +remme/trisser/bolte
m_xstage = (m_zstage + (mass_g("ASRS_E09_X_Carriage") + mass_g("ASRS_E11_Z_Top_Cap")
                        + 2 * mass_g("ASRS_E24L_X_Belt_Clamp")) / 1000.0
            + 2 * rod_mass_g(zr["dia_mm"], zr["length_mm"]) / 1000.0
            + rod_mass_g(zl["dia_mm"], zl["length_mm"]) / 1000.0
            + HW["motor_mass_kg"] + 0.12)                                  # +4 LM8UU/608/koblinger/kabelkæde
F_z_N = (m_zstage + payload_kg + m_pallet_kg) * G                          # last på T8-møtrik
F_x_total_N = (m_xstage + payload_kg + m_pallet_kg) * G

# ---------------------------------------------------------------- 1) REOL
rk = P["rack"]
t, wall_t = rk["shelf_thickness_z_mm"], rk["side_wall_t_mm"]
ledge_len = rk["rack_depth_y_mm"] - 8.0 - 0.0                              # y_front..y_back_wall0 (62 mm)
half_gap = rk["finger_inner_half_gap_mm"]
half_w = rk["module_width_x_mm"] / 2.0
dyn = 3.0                                                                  # dynamisk faktor ved løft/sætning
# Palle (56 bred) hviler på liste fra x=19 til x=28 fra midten; lever fra sidevæg-inderflade (34-6=... )
arm = (half_w - wall_t) - (half_gap + (pal["width_x_mm"] / 2.0 - half_gap) / 2.0)   # 34 - 23.5 = 10.5
M_root = (W_load_N * dyn / 2.0) * arm                                      # pr. liste, Nmm
b_contact = min(pal["depth_y_mm"], ledge_len)
Zsec = b_contact * t ** 2 / 6.0
add("Reol", "Hyldeliste: bøjning ved væg (3x dynamisk)", MATERIAL["PETG_sigma_allow_MPa"], M_root / Zsec, "MPa")
A_shear = b_contact * t
add("Reol", "Hyldeliste: forskydning ved væg", MATERIAL["PETG_tau_allow_MPa"], (W_load_N * dyn / 2.0) / A_shear, "MPa")
# Søjle: 3 paller + øvre modul + hylder trykker på 2 sidevægge (+ bagvæg) i nederste modul
m_col = 3 * (payload_kg + m_pallet_kg) + (mass_g("ASRS_E05U_Rack_Col1") / 1000.0)
A_col = 2 * wall_t * rk["rack_depth_y_mm"] + rk["module_width_x_mm"] * 8.0
add("Reol", "Søjle: trykspænding sidevægge+bagvæg (nederste modul)", MATERIAL["PETG_sigma_allow_MPa"], m_col * G * dyn / A_col, "MPa")
# Knæk af 6 mm sidevæg (Euler, fast-fri worst case, højde 124 mm, bredde 70)
Lh = rk["tier_split_z_mm"] - rk["rack_z_span_mm"][0]
I_w = 70.0 * wall_t ** 3 / 12.0
Pcr = math.pi ** 2 * MATERIAL["PETG_E_MPa"] * I_w / (2.0 * Lh) ** 2
add("Reol", "Sidevæg: Euler-knæk (fast-fri, 2 vægge)", 2 * Pcr, m_col * G * dyn, "N")

# ---------------------------------------------------------------- 2) MAST (Z-stænger + LM8UU + X-stænger + topkappe)
LM8UU_LEN = 24.0
Z_CAR_H = 56.0
arm_fork = 202.0 - zr["y_mm"]                       # palle-COM (y=202) til stangakse (y=42): 160 mm
y_tray_com = 113.0 - zr["y_mm"]                     # bakke/blad/motor-COM (y~113)
M_tip = (W_load_N * arm_fork + m_zstage * G * y_tray_com) * dyn   # Nmm om X-aksen (3x dynamisk)
bearing_span = Z_CAR_H - LM8UU_LEN                  # afstand mellem øvre/nedre LM8UU-midte = 32 mm
F_bearing = M_tip / bearing_span / 2.0              # pr. stang (2 stænger, 2 lejer pr. stang som kraftpar)
add("Mast", "LM8UU-reaktionskraft ved udstrakt gaffel (3x dyn.)", HW["LM8UU_C_dyn_N"], F_bearing, "N")
I_rod = math.pi * 8.0 ** 4 / 64.0
# bøjemoment i stang = lejereaktion x halv lejelængde (12 mm) - lokal bøjning
M_rod = F_bearing * 12.0
add("Mast", "Z-stang Ø8: lokal bøjning ved lejeender", MATERIAL["steel_sigma_y_MPa"], M_rod / (math.pi * 8.0 ** 3 / 32.0), "MPa")
# udkrager af 12 mm lejehalvlængde: delta = F L^3 / (3 E I)
defl_rod = (F_bearing / dyn) * 12.0 ** 3 / (3 * MATERIAL["steel_E_MPa"] * I_rod)
add("Mast", "Stangnedbøjning ved leje (krav < 0,10 mm)", 0.10, max(defl_rod, 1e-9), "mm")
# X-stænger: nedbøjning (simpelt understøttet, 2 stænger, last midt)
L_x = xr["length_mm"]
defl_x = (F_x_total_N * L_x ** 3) / (48.0 * MATERIAL["steel_E_MPa"] * 2 * I_rod)
add("Mast", "X-stænger: midtnedbøjning (krav < 0,50 mm)", 0.50, defl_x, "mm")
sig_x = (F_x_total_N * L_x / 4.0 / 2.0) / (math.pi * 8.0 ** 3 / 32.0)
add("Mast", "X-stænger: bøjespænding", MATERIAL["steel_sigma_y_MPa"], sig_x, "MPa")
# Z-topkappe: motor 0,28 kg + T8-aksellast
add("Mast", "Topkappe: M3-udtræk (4 skruer, motor+skrue 3x dyn.)", 4 * HW["M3_selftap_pull_N"],
    (HW["motor_mass_kg"] + 0.1) * G * dyn, "N")
# X-motorvæg: motor udkrager 21 mm
Mwall = HW["motor_mass_kg"] * G * 21.0 * dyn
add("Mast", "X-motorvæg: bøjning (udkraget motor, 3x dyn.)", MATERIAL["PETG_sigma_allow_MPa"], Mwall / (44.0 * 4.0 ** 2 / 6.0), "MPa")

# ---------------------------------------------------------------- 3) GAFFEL
fa = P["axes"]["y_fork"]
bw, bh = fa["fork_blade_w_mm"], fa["fork_blade_h_mm"]
tray_end = fa["tray_y_span_mm"][1]
ext_tip = fa["fork_extended_y_span_mm"][1]
sup0, sup1 = rk["pallet_in_rack_y0_mm"], ext_tip                           # palletunnel-kontakt 174..212 (38 mm)
overlap = sup1 - sup0
com_arm = (sup0 + sup1) / 2.0 - tray_end                                   # fra bakkekant til kontaktcentroid
M_blade = W_load_N * dyn * com_arm
add("Gaffel", "Gaffelblad 22x4: bøjning (udkrager 44 mm, 3x dyn.)", MATERIAL["PETG_sigma_allow_MPa"], M_blade / (bw * bh ** 2 / 6.0), "MPa")
defl_blade = (W_load_N * com_arm ** 3) / (3 * MATERIAL["PETG_E_MPa"] * (bw * bh ** 3 / 12.0))
add("Gaffel", "Gaffelblad: nedbøjning (krav < 2,0 mm = < 1,5 mm løfteslag + 0,5)", 2.0, defl_blade, "mm")
# Vipning: pallen er stabil så længe COM (y=202) ligger indenfor bladets spids (y=212).
# Antaget COM-afvigelse: nyttelast +-3 mm fra palle-midte + Y-positionsfejl +-2 mm = 5 mm
add("Gaffel", "Pallevipning: afstand COM->bladspids (10 mm) vs COM-afvigelse (5 mm)", ext_tip - 202.0, 5.0, "mm")
# Belteklemme-fane M3 sætskrue forskydning: fane væg 2,8 mm
add("Gaffel", "Rem-fane: M3-gevind i 2,8 mm væg (2 skruer)", 2 * HW["M3_selftap_pull_N"] * 2.8 / 3.0, HW["belt_preload_N"] * 2, "N")
# Bakkeskinner: gaffelbladets vægt + pallelast på 2 skinner (3,5 mm høj, 11 mm bred, 110 lang) - fladetryk
A_rail = 2 * 11.0 * 110.0
add("Gaffel", "Skinner: fladetryk (blad+palle)", MATERIAL["PETG_sigma_allow_MPa"], (W_load_N + 0.1 * G) * dyn / A_rail, "MPa")

# ---------------------------------------------------------------- 4) T8 (Z-spindel + messingmøtrik)
lead, dp, dr = HW["T8_lead_mm"], HW["T8_pitch_dia_mm"], HW["T8_root_dia_mm"]
lam = math.atan(lead / (math.pi * dp))
phi = math.atan(HW["T8_mu"] / math.cos(math.radians(15.0)))                # 30°-trapezgevind (halvvinkel 15°)
add("T8", "Selvlåsning: friktionsvinkel / ledvinkel (SF = phi/lambda)", phi, lam, "rad")
T_req = F_z_N * (dp / 2.0) * math.tan(lam + phi) / 1000.0                  # Nm (op, uden acceleration)
T_acc = (m_zstage + payload_kg + m_pallet_kg) * 0.040 * (lead / 2 / math.pi) / 1000.0   # 40 mm/s^2
add("T8", "Spindelspænding (træk/tryk på rodsnit)", MATERIAL["steel_sigma_y_MPa"], F_z_N / (math.pi * (dr / 2) ** 2), "MPa")
Pcr_t8 = math.pi ** 2 * MATERIAL["steel_E_MPa"] * (math.pi * dr ** 4 / 64.0) / ((0.7 * 244.0) ** 2)   # fast-led, L=244 (hænger i træk i drift)
add("T8", "Spindelknæk (Euler, værste tilfælde tryk, L=244)", Pcr_t8, F_z_N, "N")
A_thr = math.pi * dp * HW["T8_nut_len_mm"] * 0.5                            # 50 % gevindindgreb
add("T8", "Messingmøtrik: gevindforskydning (tau_brass 80 MPa/3)", 80.0 / 3.0, F_z_N / A_thr, "MPa")
add("T8", "Møtrikflange: 4x M3 udtræk i PETG (3x dyn.)", 4 * HW["M3_selftap_pull_N"], F_z_N * dyn, "N")
add("T8", "Møtrikbærende PETG-flange: fladetryk (Ø22-Ø10,5 ringflade, 3x dyn.)", MATERIAL["PETG_sigma_allow_MPa"],
    F_z_N * dyn / (math.pi / 4.0 * (22.0 ** 2 - 10.5 ** 2)), "MPa")

# ---------------------------------------------------------------- 5) GT2

a_x = 0.40                                                                 # 400 mm/s2 (firmware)
F_belt_acc = m_xstage * a_x + 0.005 * F_x_total_N
F_belt_max = HW["belt_preload_N"] + F_belt_acc
add("GT2", "X-rem: arbejdslast (forspænding + acceleration)", HW["GT2_6mm_working_N"], F_belt_max, "N")
add("GT2", "X-rem: klemmeholdekraft i E24-blokke (slids + 2 sætskruer, ANTAGET holdekraft)", HW["belt_clamp_hold_N"], F_belt_max, "N")
F_belt_y = HW["belt_preload_N"] + (payload_kg + m_pallet_kg + 0.06) * G * 0.30 + (0.06) * 0.30 * 300 / 1000.0
add("GT2", "Y-rem: arbejdslast (forspænding + palle-glidefriktion mu=0,3)", HW["GT2_6mm_working_N"], F_belt_y, "N")
add("GT2", "Y-rem: klemmeholdekraft i fane-lommer, ANTAGET holdekraft", HW["belt_clamp_hold_N"], F_belt_y, "N")
r_p = 6.37 / 1000.0
add("GT2", "Remskive 20T: tandindgreb >= 6 tænder ved 180 graders omslag (10 tænder)", 10, 6, "tænder")

# ---------------------------------------------------------------- 6) MOTORER
# Moment = netto belastningskraft x pitch-radius (forspænding virker lige i begge rem-trum og giver intet netto-moment)
T_x = F_belt_acc * r_p + 0.002                                              # +2 mNm lejefriktion/remtræk
add("Motor", "X: moment/udtræk (NEMA17 17HS4401 @ 135 omdr./min)", HW["NEMA17_4401_pullout_Nm"], T_x, "Nm")
add("Motor", "Z: moment/udtræk (T8, 4 omdr./s, op + acc.)", HW["NEMA17_4401_pullout_Nm"], T_req + T_acc, "Nm")
F_y_net = (payload_kg + m_pallet_kg + 0.06) * G * 0.30 + 0.06 * 0.30 * 0.3 + 0.5     # glidefriktion palle/blad mu 0,3 + 0,5 N remfriktion
T_y = F_y_net * r_p
add("Motor", "Y: moment/udtræk (pancake 17HS08, 90 omdr./min)", HW["NEMA17_pancake_pullout_Nm"], T_y, "Nm")
add("Motor", "12 V/3 A PSU: sekventiel spidseffekt (18 W) mod 36 W", 36.0, P["electrical"]["sequential_peak_w"], "W")

# ---------------------------------------------------------------- rapport
print("=" * 108)
print("AAMS ASRS Rev E - styrkeberegning (nominel last)")
print(f"  nyttelast {payload_kg*1000:.0f} g + palle/puck {m_pallet_kg*1000:.0f} g -> {W_load_N:.2f} N  | dyn.-faktor {dyn:.0f}x på laster i PETG")
print(f"  masse Z-trin {m_zstage:.2f} kg (last på T8 {F_z_N:.1f} N) | masse X-trin {m_xstage:.2f} kg | X-rem acc. {F_belt_acc:.2f} N")
print("=" * 108)
print(f"{'Gruppe':8s} {'SF':>8s}  {'Kriterium':78s}")
fail = 0
group_min: dict[str, float] = {}
for g, name, sf, dem, note in rows:
    flag = "OK " if sf >= SF_MIN else "FAIL"
    if sf < SF_MIN:
        fail += 1
    group_min[g] = min(group_min.get(g, 1e9), sf)
    print(f"{g:8s} {min(sf, 9999):8.2f}  {flag} {name:70s} [{note}]")
print("-" * 108)
for g, v in group_min.items():
    print(f"  minimum SF {g:6s}: {v:8.2f}")
print(f"  KRAV SF >= {SF_MIN:.2f}: {'OPFYLDT' if not fail else str(fail) + ' kriterium(er) FEJLER'}")
sys.exit(1 if fail else 0)
