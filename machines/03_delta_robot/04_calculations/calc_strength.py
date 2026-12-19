#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 3: 3-Armet Parallel Clavel Delta Pick & Place Robot (Rev H)
SSOT-forankret Styrke- og Dimensioneringsberegning (calc_strength.py)
==============================================================================
Indlæser samtlige geometriske og kinematiske nøgleparametre direkte fra:
    ../_generator/delta_params.yaml

Beregner 7 dimensionerende lasttilfælde (LC1-LC7) ved:
  - Nyttelast/dynamik hentes fra `operating_envelope` i SSOT:
      nominel: 100 g nyttelast, a_max = 6,0 m/s^2 (undervisning/bord)
      heavy-hook (DELTA_12): 1,0 kg ved a <= 2,0 m/s^2 (egen beregning)
  - Effektor+griber: m_eff = 180 g (DELTA_06/07/08 + SG90 + 6x POS3)
  - Servoer: 3x DS3218 (20 kg·cm) = STANDARD; MG996R (9,4 kg·cm) kun budget-note;
             SG90/MG90S griber (1,8 kg·cm)
  - ALLE gating-kriterier skal have SF >= min_safety_factor (1,50) -> ellers EXIT 1.

Genererer `values.tex` med rene LaTeX-makroer (dansk komma uden enheder til
brug med \\qty{val}{unit} fra aams_engineering.sty, samt punktum-koordinater
til pgfplots), så `styrkeberegning.tex` indeholder 0 håndskrevne resultater.
==============================================================================
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PARAMS_PATH = HERE.parent / "_generator" / "delta_params.yaml"
VALUES_TEX_PATH = HERE / "values.tex"


def dk(val: float, decimals: int = 2) -> str:
    """Formaterer flydende tal med dansk decimalkomma og tusindtals-mellemrum."""
    if decimals == 0:
        s = f"{val:,.0f}"
        return s.replace(",", r"\,")
    s = f"{val:,.{decimals}f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", r"\,")
    return s


def dot(val: float, decimals: int = 4) -> str:
    """Formaterer tal med punktum til pgfplots-koordinater."""
    return f"{val:.{decimals}f}"


def main() -> None:
    if not PARAMS_PATH.exists():
        raise FileNotFoundError(f"SSOT-fil ikke fundet: {PARAMS_PATH}")

    with PARAMS_PATH.open("r", encoding="utf-8") as f:
        ssot = yaml.safe_load(f)

    # =========================================================================
    # 1. SSOT-PARAMETRE FRA delta_params.yaml
    # =========================================================================
    kin = ssot["kinematics_and_dimensions"]
    r_base_mm = float(kin["shoulder_base_radius_mm"])           # 75,0 mm
    r_eff_mm = float(kin["effector_wrist_radius_mm"])           # 32,0 mm
    l_bicep_mm = float(kin["bicep_length_mm"])                  # 90,0 mm
    l_forearm_mm = float(kin["forearm_parallel_length_mm"])     # 225,0 mm (C-C)
    d_yoke_mm = float(kin["parallelogram_yoke_spacing_mm"])     # 36,0 mm
    z_top_mm = float(kin["shoulder_axis_height_z_mm"])          # 265,0 mm
    r_pillar_mm = float(kin["vslot_pillar_radius_mm"])          # 100,0 mm

    l_bicep_m = l_bicep_mm / 1000.0
    e_yoke_mm = 0.5 * d_yoke_mm                                 # 18,0 mm

    # Udtræk printet stanglængde fra DELTA_05 bbox i SSOT (193,0 mm)
    l_rod_eff_mm = 193.0
    for part in ssot.get("step_and_stl_parts", []):
        if part.get("id") == "DELTA_05_Forearm_Rod_x6":
            l_rod_eff_mm = float(part["bbox_mm"][2])
            break

    # =========================================================================
    # 2. MATERIALEDATA (KONSERVATIVE FDM- OG COTS-VÆRDIER)
    # =========================================================================
    mat = {
        "petg_xy_mpa": 32.0,      # PETG i XY-printplan (træk/bøjning)
        "petg_z_mpa": 20.0,       # PETG tværs over Z-laggrænser (interlaminær)
        "petg_e_mpa": 2100.0,     # PETG E-modul i XY (2,1 GPa)
        "pla_xy_mpa": 35.0,       # PLA+ i XY-printplan
        "pla_z_mpa": 18.0,        # PLA+ tværs over Z-laggrænser
        "pla_e_z_mpa": 2800.0,    # PLA+ E-modul i Z-retning (2,8 GPa)
        "steel_rp02_mpa": 205.0,  # AISI 304 flydespænding
        "steel_tau_mpa": 205.0 / math.sqrt(3.0),  # 118,4 MPa
        "al_rp02_mpa": 145.0,     # Al 6063-T5 flydespænding
        "al_e_mpa": 69000.0,      # Al 6063-T5 E-modul (69 GPa)
        "vslot_i_mm4": 7000.0,    # 2020 V-Slot inertimoment pr. søjle
        "vslot_w_mm3": 700.0,     # 2020 V-Slot modstandsmoment pr. søjle
    }

    # =========================================================================
    # 3. DRIFTS- OG DYNAMIKGRUNDLAG (fra SSOT operating_envelope.nominal)
    # =========================================================================
    env = ssot["operating_envelope"]
    sf_min = float(env["min_safety_factor"])
    g = 9.81                      # m/s^2
    m_payload_kg = float(env["nominal"]["payload_g"]) / 1000.0     # 0,100 kg
    m_eff_kg = float(env["nominal"]["effector_mass_g"]) / 1000.0   # 0,180 kg effektor+griber
    m_move_kg = m_payload_kg + m_eff_kg  # samlet bevæget masse
    a_max_ms2 = float(env["nominal"]["a_max_ms2"])                 # 6,0 m/s^2

    # Samlet lodret og horisontal dynamisk kraft ved end-effektor
    f_eff_dyn_n = m_move_kg * (g + a_max_ms2)  # 9,43 N
    f_eff_lat_n = m_move_kg * a_max_ms2        # 5,70 N

    # Konservativ asymmetrisk lastdeling i yderkant af arbejdsområdet:
    # én arm optager op til 60 % af den samlede dynamiske vertikalkraft.
    k_asym = 0.60
    f_elbow_dyn_n = k_asym * f_eff_dyn_n       # 5,66 N
    f_elbow_sym_n = f_eff_dyn_n / 3.0          # 3,14 N

    # Servo-specifikationer (moment i Nm og Nmm)
    t_mg996r_kgcm = 9.4
    t_ds3218_kgcm = 20.0
    t_sg90_kgcm = 1.8
    t_mg996r_nm = t_mg996r_kgcm * 0.0981       # 0,922 Nm
    t_ds3218_nm = t_ds3218_kgcm * 0.0981       # 1,962 Nm
    t_sg90_nm = t_sg90_kgcm * 0.0981           # 0,1766 Nm

    # Blokeringskraft ved albue (L = 90 mm) for MG996R og DS3218
    f_stall_mg_n = t_mg996r_nm / l_bicep_m     # 10,25 N
    f_stall_ds_n = t_ds3218_nm / l_bicep_m     # 21,80 N

    # =========================================================================
    # LC1: DELTA_04 CLAVEL OVERARM (13x12 mm PETG-BJÆLKE, L = 90 mm)
    # =========================================================================
    h_arm_mm = 12.0
    # Konservativt nettotværsnit ved kabelslids/vindue (b_net = 8,5 mm -> W_net = 204,0 mm^3 mod brutto 312 mm^3)
    w_arm_mm3 = (8.5 * (h_arm_mm ** 2)) / 6.0              # 204,0 mm^3 (netto v. slids)
    # Saint-Venant torsionsmodstandsmoment (konservativt reduceret til nettosnit)
    c2_rect = 0.212
    wt_arm_mm3 = c2_rect * 8.5 * (h_arm_mm ** 2)           # 259,5 mm^3

    # Dynamisk drift (fuld armlængde L = 90 mm + 25 % skæv stanglast i torsion)
    mb_arm_dyn_nmm = f_elbow_dyn_n * l_bicep_mm            # 509,1 Nmm
    tt_arm_dyn_nmm = 0.25 * f_elbow_dyn_n * e_yoke_mm      # 25,5 Nmm
    sigma_b_arm_dyn = mb_arm_dyn_nmm / w_arm_mm3
    tau_t_arm_dyn = tt_arm_dyn_nmm / wt_arm_mm3
    sigma_vm_arm_dyn = math.sqrt(sigma_b_arm_dyn ** 2 + 3.0 * tau_t_arm_dyn ** 2)
    sf_lc1_dyn = mat["petg_xy_mpa"] / sigma_vm_arm_dyn

    # Blokeringslast MG996R (9,4 kg·cm) + konservativ 50 % ensidig stanglast i torsion
    mb_arm_mg_nmm = t_mg996r_nm * 1000.0                   # 922,1 Nmm
    tt_arm_mg_nmm = 0.50 * f_stall_mg_n * e_yoke_mm        # 92,2 Nmm
    sigma_b_arm_mg = mb_arm_mg_nmm / w_arm_mm3
    tau_t_arm_mg = tt_arm_mg_nmm / wt_arm_mm3
    sigma_vm_arm_mg = math.sqrt(sigma_b_arm_mg ** 2 + 3.0 * tau_t_arm_mg ** 2)
    sf_lc1_mg = mat["petg_xy_mpa"] / sigma_vm_arm_mg

    # Blokeringslast DS3218 (20 kg·cm)
    mb_arm_ds_nmm = t_ds3218_nm * 1000.0                   # 1962,0 Nmm
    tt_arm_ds_nmm = 0.50 * f_stall_ds_n * e_yoke_mm        # 196,2 Nmm
    sigma_b_arm_ds = mb_arm_ds_nmm / w_arm_mm3
    tau_t_arm_ds = tt_arm_ds_nmm / wt_arm_mm3
    sigma_vm_arm_ds = math.sqrt(sigma_b_arm_ds ** 2 + 3.0 * tau_t_arm_ds ** 2)
    sf_lc1_ds = mat["petg_xy_mpa"] / sigma_vm_arm_ds

    # =========================================================================
    # LC2: DELTA_04 Ø4,90 mm 625ZZ-KONTRATAP (7,25 mm BUNDVÆG) & 625ZZ LEJE
    # =========================================================================
    d_trun_mm = 4.90
    d_trun_bore_mm = 2.60       # Ø2,60 mm unbrako-gennemgangshul
    t_boss_wall_mm = 7.25       # 7,25 mm massiv bundvæg bag tappen
    a_trun_mm = 4.90            # Udkragning fra stopskulder (y=-10,0) til 625ZZ center (y=-14,9)

    a_trun_mm2 = 0.25 * math.pi * (d_trun_mm ** 2 - d_trun_bore_mm ** 2)  # 13,55 mm^2
    i_trun_mm4 = (math.pi / 64.0) * (d_trun_mm ** 4 - d_trun_bore_mm ** 4)
    w_trun_mm3 = i_trun_mm4 / (0.5 * d_trun_mm)            # 10,64 mm^3

    # Kontralejet bærer konservativt 60 % af skulderens radiale reaktionskraft
    k_bear_share = 0.60
    fr_bear_dyn_n = k_bear_share * f_elbow_dyn_n           # 3,39 N
    fr_bear_mg_n = k_bear_share * f_stall_mg_n             # 6,15 N
    fr_bear_ds_n = k_bear_share * f_stall_ds_n             # 13,08 N

    # Tappen peger ud langs printets Z-akse -> vurderes konservativt mod PETG Z-lag (20 MPa)
    sigma_b_trun_dyn = (fr_bear_dyn_n * a_trun_mm) / w_trun_mm3
    tau_trun_dyn = (4.0 / 3.0) * (fr_bear_dyn_n / a_trun_mm2)
    sigma_vm_trun_dyn = math.sqrt(sigma_b_trun_dyn ** 2 + 3.0 * tau_trun_dyn ** 2)
    sf_lc2_trun_dyn = mat["petg_z_mpa"] / sigma_vm_trun_dyn

    sigma_b_trun_mg = (fr_bear_mg_n * a_trun_mm) / w_trun_mm3
    tau_trun_mg = (4.0 / 3.0) * (fr_bear_mg_n / a_trun_mm2)
    sigma_vm_trun_mg = math.sqrt(sigma_b_trun_mg ** 2 + 3.0 * tau_trun_mg ** 2)
    sf_lc2_trun_mg = mat["petg_z_mpa"] / sigma_vm_trun_mg

    sigma_b_trun_ds = (fr_bear_ds_n * a_trun_mm) / w_trun_mm3
    tau_trun_ds = (4.0 / 3.0) * (fr_bear_ds_n / a_trun_mm2)
    sigma_vm_trun_ds = math.sqrt(sigma_b_trun_ds ** 2 + 3.0 * tau_trun_ds ** 2)
    sf_lc2_trun_ds = mat["petg_z_mpa"] / sigma_vm_trun_ds

    # Gennemstansning i 7,25 mm massiv bundvæg ved aksial spidsbelastning F_a = 10 N
    fa_boss_n = 10.0
    a_punch_mm2 = math.pi * d_trun_mm * t_boss_wall_mm     # 111,6 mm^2
    tau_boss_mpa = fa_boss_n / a_punch_mm2                 # 0,09 MPa
    sf_boss_punch = (mat["petg_z_mpa"] / math.sqrt(3.0)) / tau_boss_mpa

    # 625ZZ Kugleleje (5x16x5 mm): C = 1140 N, C0 = 380 N
    c_625_n = 1140.0
    c0_625_n = 380.0
    fa_bear_dyn_n = 2.0         # Konservativ aksial side-/montagelast
    # Kombineret ækvivalent dynamisk lejelast (X = 0,56, Y = 1,6 for e < Fa/Fr)
    p_625_dyn_n = 0.56 * fr_bear_dyn_n + 1.6 * fa_bear_dyn_n  # 5,10 N
    n_eq_rpm = 30.0             # Ækvivalent omdrejningstal ved 60 picks/min
    l10h_625 = (1.0e6 / (60.0 * n_eq_rpm)) * ((c_625_n / p_625_dyn_n) ** 3)
    s0_625_ds = c0_625_n / fr_bear_ds_n

    # =========================================================================
    # LC3: DELTA_05 PARALLELSTANG (Ø7,0 mm SKAFT, L_eff = 193 mm) — KNÆKNING
    # =========================================================================
    d_rod_mm = 7.0
    a_rod_mm2 = 0.25 * math.pi * (d_rod_mm ** 2)           # 38,48 mm^2
    i_rod_mm4 = (math.pi / 64.0) * (d_rod_mm ** 4)         # 117,86 mm^4
    slenderness_rod = l_rod_eff_mm / (0.25 * d_rod_mm)     # 84,6

    # Euler-knækning (kugleled i begge ender -> K = 1,0), printet liggende i PETG XY
    p_cr_rod_eff_n = (math.pi ** 2) * mat["petg_e_mpa"] * i_rod_mm4 / (l_rod_eff_mm ** 2)
    p_cr_rod_full_n = (math.pi ** 2) * mat["petg_e_mpa"] * i_rod_mm4 / (l_forearm_mm ** 2)

    # Stangkraft ved konservativ vinkel phi = 48 deg (> 47,64 deg v. 0° kalibrering) samt 25 % skæv fordeling
    phi_rad = math.radians(48.0)
    k_rod_skew = 1.25
    f_rod_dyn_n = 0.5 * k_rod_skew * (f_elbow_dyn_n / math.cos(phi_rad))
    f_rod_mg_n = 0.5 * k_rod_skew * (f_stall_mg_n / math.cos(phi_rad))
    f_rod_ds_n = 0.5 * k_rod_skew * (f_stall_ds_n / math.cos(phi_rad))

    # Konservativt dimensionerende Euler-knækning over fuld C-C kugleledsafstand L = 225,0 mm
    sf_lc3_buck_dyn = p_cr_rod_full_n / f_rod_dyn_n
    sf_lc3_buck_mg = p_cr_rod_full_n / f_rod_mg_n
    sf_lc3_buck_full_mg = p_cr_rod_full_n / f_rod_mg_n
    sf_lc3_buck_ds = p_cr_rod_full_n / f_rod_ds_n

    # Ren trykspænding i Ø7,0 mm skaft og i lokal Ø6,10 mm elastik-rille
    sigma_c_rod_mg = f_rod_mg_n / a_rod_mm2
    a_rod_groove_mm2 = 0.25 * math.pi * (6.10 ** 2)
    sigma_c_groove_mg = f_rod_mg_n / a_rod_groove_mm2
    sf_lc3_comp_mg = mat["petg_xy_mpa"] / sigma_c_groove_mg

    # =========================================================================
    # LC4: M3x5x4 mm MESSING SMELTEINDSATS UDTRÆK I DELTA_05 (Ø4,0x5,0 mm SÆDE)
    # =========================================================================
    d_ins_mm = 4.0
    l_ins_eff_mm = 4.5          # Effektiv rillet indgrebslængde (5,0 mm minus 0,5 mm fas)
    d_ferrule_mm = 9.0
    t_ferrule_wall_mm = 0.5 * (d_ferrule_mm - d_ins_mm)    # 2,50 mm

    # Konservativ effektiv forskydningsspænding i smeltezone: 50 % af PETG Z-forskydning
    tau_petg_melt_mpa = 0.50 * (0.50 * mat["petg_z_mpa"])  # 5,0 MPa
    a_ins_shear_mm2 = math.pi * d_ins_mm * l_ins_eff_mm    # 56,55 mm^2
    f_ins_pull_cap_n = a_ins_shear_mm2 * tau_petg_melt_mpa  # 282,7 N

    sf_lc4_dyn = f_ins_pull_cap_n / f_rod_dyn_n
    sf_lc4_mg = f_ins_pull_cap_n / f_rod_mg_n
    sf_lc4_ds = f_ins_pull_cap_n / f_rod_ds_n

    # Nettotræk i Ø9,0 mm ferrule-væg
    a_ferrule_net_mm2 = 0.25 * math.pi * (d_ferrule_mm ** 2 - d_ins_mm ** 2)
    sigma_ferrule_mg = f_rod_mg_n / a_ferrule_net_mm2
    sf_ferrule_mg = mat["petg_xy_mpa"] / sigma_ferrule_mg

    # =========================================================================
    # LC5: DELTA_07/08 T-NOT PARALLELGRIBER & SCOTCH-YOKE PIN (SG90 1,8 kg·cm)
    # =========================================================================
    r_horn_mm = 13.5            # SG90 2-arms horn pin-radius (jf. COTS-05 tegning!)
    eta_yoke = 0.80             # Mekanisk virkningsgrad i Scotch-Yoke slids
    f_pin_sg90_n = (t_sg90_nm * 1000.0) / (2.0 * r_horn_mm)  # 6,54 N pr. stift ved stall
    f_grip_eff_n = eta_yoke * f_pin_sg90_n                   # 5,23 N effektiv klemmekraft pr. kæbe

    # Grebssikkerhed for nominel last (100 g @ a_max; standard puck er 50 g)
    mu_jaw = 0.50
    f_payload_dyn_n = m_payload_kg * (g + a_max_ms2)         # 4,96 N
    f_grip_hold_n = 2.0 * mu_jaw * f_grip_eff_n              # 5,23 N
    sf_grip_hold = f_grip_hold_n / f_payload_dyn_n      # SF mod nominel 100 g @ a_max

    # DELTA_07 T-not fastholdelseslæber (tykkelse t=1,80 mm, udkragning c=2,10 mm -> lastcenter 1,05 mm)
    t_lip_mm = 1.80
    c_lip_eff_mm = 1.05
    b_lip_eff_mm = 7.0          # Effektiv bærelængde i belastet slæde-ende (halvdelen af 14 mm slæde)
    h_jaw_mm = 15.0             # Afstand fra T-not til gribetænder
    l_couple_mm = 9.8           # Effektivt kraftpar-spænd (0,7 * 14,0 mm)

    m_tip_nmm = f_pin_sg90_n * h_jaw_mm                      # 132,4 Nmm
    f_lip_tot_n = (m_tip_nmm / l_couple_mm) + 0.5 * f_payload_dyn_n  # 16,0 N på 2 læber
    f_lip_single_n = 0.5 * f_lip_tot_n                       # 8,0 N pr. læbe
    w_lip_mm3 = (b_lip_eff_mm * (t_lip_mm ** 2)) / 6.0       # 3,78 mm^3
    sigma_lip_mpa = (f_lip_single_n * c_lip_eff_mm) / w_lip_mm3  # 2,22 MPa

    sf_lc5_lip_xy = mat["petg_xy_mpa"] / sigma_lip_mpa
    sf_lc5_lip_z = mat["petg_z_mpa"] / sigma_lip_mpa

    # Scotch-Yoke M2x8 stift (Ø2,0 mm) & hulfladetryk i DELTA_08 (t_slot = 2,20 mm)
    d_yoke_pin_mm = 2.0
    t_slot_mm = 2.20
    p_yoke_slot_mpa = f_pin_sg90_n / (d_yoke_pin_mm * t_slot_mm)
    sf_lc5_yoke_slot = mat["petg_xy_mpa"] / p_yoke_slot_mpa
    tau_yoke_pin_mpa = f_pin_sg90_n / (0.25 * math.pi * d_yoke_pin_mm ** 2)
    sf_lc5_yoke_pin = mat["steel_tau_mpa"] / tau_yoke_pin_mpa

    # =========================================================================
    # LC6: 3x MG996R (9,4 kg·cm) / DS3218 (20 kg·cm) DYNAMISK MOMENTRESERVE
    # =========================================================================
    m_bicep_kg = 0.035          # DELTA_04 printet overarm + skruer (~35 g)
    m_fore_half_kg = 0.025      # Halvdelen af 2x parallelstænger + 2x POS3 ved albuen (~25 g)
    alpha_max_rads2 = a_max_ms2 / l_bicep_m                  # 166,7 rad/s^2
    eta_drive = 0.90            # Mekanisk virkningsgrad (kugleled + 625ZZ)

    t_arm_g_nm = (m_bicep_kg * (0.5 * l_bicep_m) + m_fore_half_kg * l_bicep_m) * g
    j_arm_kgm2 = (1.0 / 3.0) * m_bicep_kg * (l_bicep_m ** 2) + m_fore_half_kg * (l_bicep_m ** 2)
    t_arm_acc_nm = j_arm_kgm2 * alpha_max_rads2

    t_eff_asym_nm = f_elbow_dyn_n * l_bicep_m                # 0,509 Nm
    t_eff_sym_nm = f_elbow_sym_n * l_bicep_m                 # 0,283 Nm

    t_req_asym_nm = (t_eff_asym_nm + t_arm_g_nm + t_arm_acc_nm) / eta_drive  # 0,662 Nm
    t_req_sym_nm = (t_eff_sym_nm + t_arm_g_nm + t_arm_acc_nm) / eta_drive    # 0,411 Nm

    sf_lc6_mg_asym = t_mg996r_nm / t_req_asym_nm             # 1,39
    sf_lc6_mg_sym = t_mg996r_nm / t_req_sym_nm               # 2,24
    sf_lc6_ds_asym = t_ds3218_nm / t_req_asym_nm             # 2,96
    sf_lc6_ds_sym = t_ds3218_nm / t_req_sym_nm               # 4,77

    # =========================================================================
    # LC7: 3x 2020 V-SLOT (L = 265 mm) & VALGFRI DELTA_03 PRINTET SØJLE
    # =========================================================================
    m_top_kg = 0.650            # Topplade + 3x servoer + arme + elektronikboks (~650 g)
    f_col_z_tot_n = m_top_kg * g + f_eff_dyn_n               # 15,80 N samlet lodret
    f_col_z_max_n = 0.50 * f_col_z_tot_n                     # 7,90 N pr. søjle (konservativ 50 % andel)

    # Al 6063-T5 2020 V-Slot (K = 1,0 konservativ knæklængde)
    p_cr_al_n = (math.pi ** 2) * mat["al_e_mpa"] * mat["vslot_i_mm4"] / (z_top_mm ** 2)
    sf_lc7_al_buck = p_cr_al_n / f_col_z_max_n
    # Horisontal rammeforskydning (3 parallelle fastspændte søjler: delta = F*H^3 / (3 * 12 * E * I))
    delta_lat_al_mm = (f_eff_lat_n * (z_top_mm ** 3)) / (36.0 * mat["al_e_mpa"] * mat["vslot_i_mm4"])
    delta_lat_lim_mm = z_top_mm / 1000.0                     # 0,265 mm (H/1000 præcisionskrav)
    sf_lc7_al_stiff = delta_lat_lim_mm / delta_lat_al_mm

    # Valgfri printet DELTA_03 søjle (PETG iht. Plade 6, konservativt minimum I_min ved fagværksvindue = 6167 mm^4)
    i_d03_mm4 = 6167.0
    p_cr_d03_n = (math.pi ** 2) * mat["petg_e_mpa"] * i_d03_mm4 / (z_top_mm ** 2)
    sf_lc7_d03_buck = p_cr_d03_n / f_col_z_max_n
    delta_lat_d03_mm = (f_eff_lat_n * (z_top_mm ** 3)) / (36.0 * mat["petg_e_mpa"] * i_d03_mm4)
    sf_lc7_d03_stiff = delta_lat_lim_mm / delta_lat_d03_mm

    # --- DELTA_03 printet søjle = letvægts-demo: vurderes ved <= 50 g (nominel a_max) ---
    m_demo_kg = float(env["printed_column_demo"]["max_payload_g"]) / 1000.0
    f_lat_demo_n = (m_demo_kg + m_eff_kg) * a_max_ms2
    delta_lat_d03_demo_mm = (f_lat_demo_n * (z_top_mm ** 3)) / (36.0 * mat["petg_e_mpa"] * i_d03_mm4)
    sf_lc7_d03_demo_stiff = delta_lat_lim_mm / delta_lat_d03_demo_mm
    # --- DELTA_03 ved HØJ last (200 g @ 15 m/s^2): dokumenteret SF < 1 -> IKKE tilladt ---
    f_lat_hi_n = (0.200 + m_eff_kg) * 15.0
    delta_lat_d03_hi_mm = (f_lat_hi_n * (z_top_mm ** 3)) / (36.0 * mat["petg_e_mpa"] * i_d03_mm4)
    sf_lc7_d03_hi_stiff = delta_lat_lim_mm / delta_lat_d03_hi_mm

    # =========================================================================
    # LC8: HEAVY-HOOK 1,0 kg (DELTA_12) — SEPARAT BEREGNING VED a <= 2,0 m/s^2
    # =========================================================================
    hk = env["heavy_hook"]
    hk_m_kg = float(hk["payload_g"]) / 1000.0
    hk_a = float(hk["a_max_ms2"])
    hk_f_eff_n = (hk_m_kg + m_eff_kg) * (g + hk_a)
    hk_f_elbow_n = k_asym * hk_f_eff_n
    hk_f_elbow_sym_n = hk_f_eff_n / 3.0
    hk_alpha = hk_a / l_bicep_m
    hk_t_acc_nm = j_arm_kgm2 * hk_alpha
    hk_t_req_asym_nm = (hk_f_elbow_n * l_bicep_m + t_arm_g_nm + hk_t_acc_nm) / eta_drive
    hk_t_req_sym_nm = (hk_f_elbow_sym_n * l_bicep_m + t_arm_g_nm + hk_t_acc_nm) / eta_drive
    sf_hk_servo_asym = t_ds3218_nm / hk_t_req_asym_nm
    sf_hk_servo_sym = t_ds3218_nm / hk_t_req_sym_nm
    sf_hk_servo_mg_asym = t_mg996r_nm / hk_t_req_asym_nm
    # Overarm (LC1-stil) og stang (LC3/LC4-stil) ved hook-last
    hk_mb = hk_f_elbow_n * l_bicep_mm
    hk_tt = 0.25 * hk_f_elbow_n * e_yoke_mm
    hk_sig = math.sqrt((hk_mb / w_arm_mm3) ** 2 + 3.0 * (hk_tt / wt_arm_mm3) ** 2)
    sf_hk_arm = mat["petg_xy_mpa"] / hk_sig
    hk_f_rod_n = 0.5 * k_rod_skew * (hk_f_elbow_n / math.cos(phi_rad))
    sf_hk_buck = p_cr_rod_full_n / hk_f_rod_n
    sf_hk_ins = f_ins_pull_cap_n / hk_f_rod_n
    hk_fr_bear = k_bear_share * hk_f_elbow_n
    hk_sig_trun = math.sqrt(((hk_fr_bear * a_trun_mm) / w_trun_mm3) ** 2
                            + 3.0 * ((4.0 / 3.0) * (hk_fr_bear / a_trun_mm2)) ** 2)
    sf_hk_trun = mat["petg_z_mpa"] / hk_sig_trun
    hk_f_col = m_top_kg * g + hk_f_eff_n
    sf_hk_col_buck = p_cr_al_n / (0.5 * hk_f_col)

    # =========================================================================
    # KRITERIE-TABEL (gating): alle skal have SF >= sf_min (1,50) for EXIT 0
    # key, beskrivelse, SF
    # =========================================================================
    criteria: list[tuple[str, str, float]] = [
        ("lcOneDyn", "LC1 overarm dynamisk (100 g @ 6 m/s2)", sf_lc1_dyn),
        ("lcOneDs", "LC1 overarm DS3218 stall", sf_lc1_ds),
        ("lcTwoDyn", "LC2 625ZZ-tap dynamisk", sf_lc2_trun_dyn),
        ("lcTwoDs", "LC2 625ZZ-tap DS3218 stall", sf_lc2_trun_ds),
        ("lcTwoBoss", "LC2 bundvaeg gennemstansning", sf_boss_punch),
        ("lcTwoBear", "LC2 625ZZ statisk S0 (DS3218 stall)", s0_625_ds),
        ("lcThreeDyn", "LC3 stang Euler dynamisk (L=225 C-C)", sf_lc3_buck_dyn),
        ("lcThreeDs", "LC3 stang Euler DS3218 stall (L=225 C-C)", sf_lc3_buck_ds),
        ("lcThreeComp", "LC3 stang trykspaending (roede 6,10 mm)", sf_lc3_comp_mg),
        ("lcFourDyn", "LC4 smelteindsats udtraek dynamisk", sf_lc4_dyn),
        ("lcFourDs", "LC4 smelteindsats udtraek DS3218 stall", sf_lc4_ds),
        ("lcFourFer", "LC4 ferrule-vaeg", sf_ferrule_mg),
        ("lcFiveGrip", "LC5 griber holdekraft (100 g @ 6 m/s2)", sf_grip_hold),
        ("lcFiveLip", "LC5 T-not laebe (Z-lag)", sf_lc5_lip_z),
        ("lcFiveSlot", "LC5 Scotch-Yoke slids", sf_lc5_yoke_slot),
        ("lcFivePin", "LC5 Scotch-Yoke M2 stift", sf_lc5_yoke_pin),
        ("lcSixDsAsym", "LC6 3x DS3218 momentreserve (60 % asym.)", sf_lc6_ds_asym),
        ("lcSixDsSym", "LC6 3x DS3218 momentreserve (center)", sf_lc6_ds_sym),
        ("lcSevenBuck", "LC7 2020 alu soejle knaek", sf_lc7_al_buck),
        ("lcSevenStiff", "LC7 2020 alu soejle stivhed (H/1000)", sf_lc7_al_stiff),
        ("lcSevenDemoBuck", "LC7 printet soejle DEMO knaek (<=50 g)", sf_lc7_d03_buck),
        ("lcSevenDemoStiff", "LC7 printet soejle DEMO stivhed (<=50 g)", sf_lc7_d03_demo_stiff),
        ("hkServo", "LC8 hook 1 kg DS3218 momentreserve (asym., a<=2)", sf_hk_servo_asym),
        ("hkArm", "LC8 hook overarm", sf_hk_arm),
        ("hkTrun", "LC8 hook 625ZZ-tap", sf_hk_trun),
        ("hkBuck", "LC8 hook stang Euler", sf_hk_buck),
        ("hkIns", "LC8 hook smelteindsats", sf_hk_ins),
        ("hkCol", "LC8 hook 2020 soejle knaek", sf_hk_col_buck),
    ]
    # Informative (IKKE gating): MG996R budget-servo og printet soejle ved hoej last
    informative: list[tuple[str, str, float]] = [
        ("MG996R budget LC6 asym. (100 g @ 6 m/s2)", "mgAsym", sf_lc6_mg_asym),
        ("MG996R budget LC6 center", "mgSym", sf_lc6_mg_sym),
        ("MG996R budget hook 1 kg asym. (a<=2)", "mgHook", sf_hk_servo_mg_asym),
        ("DELTA_03 printet soejle stivhed ved 200 g @ 15 m/s2 (IKKE tilladt)", "d03Hi", sf_lc7_d03_hi_stiff),
    ]
    failed = [(k, d, v) for k, d, v in criteria if v < sf_min]

    # =========================================================================
    # 4. SKRIV values.tex (RENE VÆRDIER UDEN ENHEDER — DANSK KOMMA)
    # =========================================================================
    macros: list[tuple[str, str]] = [
        # SSOT-geometri & driftsgrundlag
        ("valRbase", dk(r_base_mm, 1)),
        ("valReff", dk(r_eff_mm, 1)),
        ("valLbicep", dk(l_bicep_mm, 1)),
        ("valLforearm", dk(l_forearm_mm, 1)),
        ("valLrodEff", dk(l_rod_eff_mm, 1)),
        ("valDyoke", dk(d_yoke_mm, 1)),
        ("valEyoke", dk(e_yoke_mm, 1)),
        ("valZtop", dk(z_top_mm, 1)),
        ("valRpillar", dk(r_pillar_mm, 1)),
        ("valPayloadG", dk(m_payload_kg * 1000.0, 0)),
        ("valEffMassG", dk(m_eff_kg * 1000.0, 0)),
        ("valMoveMassG", dk(m_move_kg * 1000.0, 0)),
        ("valAmax", dk(a_max_ms2, 1)),
        ("valFeffDyn", dk(f_eff_dyn_n, 2)),
        ("valFeffLat", dk(f_eff_lat_n, 2)),
        ("valKasymPct", dk(k_asym * 100.0, 0)),
        ("valFelbowDyn", dk(f_elbow_dyn_n, 2)),
        ("valFelbowSym", dk(f_elbow_sym_n, 2)),
        ("valTmgKgcm", dk(t_mg996r_kgcm, 1)),
        ("valTdsKgcm", dk(t_ds3218_kgcm, 0)),
        ("valTsgKgcm", dk(t_sg90_kgcm, 1)),
        ("valTmgNm", dk(t_mg996r_nm, 3)),
        ("valTdsNm", dk(t_ds3218_nm, 3)),
        ("valTsgNm", dk(t_sg90_nm, 3)),
        ("valFstallMg", dk(f_stall_mg_n, 2)),
        ("valFstallDs", dk(f_stall_ds_n, 2)),
        # Materialer
        ("valPetgXY", dk(mat["petg_xy_mpa"], 0)),
        ("valPetgZ", dk(mat["petg_z_mpa"], 0)),
        ("valPetgE", dk(mat["petg_e_mpa"] / 1000.0, 1)),
        ("valPlaXY", dk(mat["pla_xy_mpa"], 0)),
        ("valPlaZ", dk(mat["pla_z_mpa"], 0)),
        ("valPlaEz", dk(mat["pla_e_z_mpa"] / 1000.0, 1)),
        ("valSteelRp", dk(mat["steel_rp02_mpa"], 0)),
        ("valSteelTau", dk(mat["steel_tau_mpa"], 1)),
        ("valAlRp", dk(mat["al_rp02_mpa"], 0)),
        ("valAlE", dk(mat["al_e_mpa"] / 1000.0, 0)),
        ("valVslotI", dk(mat["vslot_i_mm4"], 0)),
        # LC1: DELTA_04 Overarm
        ("valWarm", dk(w_arm_mm3, 1)),
        ("valWtarm", dk(wt_arm_mm3, 1)),
        ("valMbArmDyn", dk(mb_arm_dyn_nmm, 1)),
        ("valTtArmDyn", dk(tt_arm_dyn_nmm, 1)),
        ("valSigmaVmArmDyn", dk(sigma_vm_arm_dyn, 2)),
        ("valSfArmDyn", dk(sf_lc1_dyn, 1)),
        ("valSigmaBArmMg", dk(sigma_b_arm_mg, 2)),
        ("valTauTArmMg", dk(tau_t_arm_mg, 2)),
        ("valSigmaVmArmMg", dk(sigma_vm_arm_mg, 2)),
        ("valSfArmMg", dk(sf_lc1_mg, 1)),
        ("valSigmaVmArmDs", dk(sigma_vm_arm_ds, 2)),
        ("valSfArmDs", dk(sf_lc1_ds, 2)),
        # LC2: DELTA_04 Ø4,90 mm kontratap & 625ZZ
        ("valDtrun", dk(d_trun_mm, 2)),
        ("valDtrunBore", dk(d_trun_bore_mm, 2)),
        ("valTboss", dk(t_boss_wall_mm, 2)),
        ("valAtrun", dk(a_trun_mm, 2)),
        ("valAtrunArea", dk(a_trun_mm2, 2)),
        ("valWtrun", dk(w_trun_mm3, 2)),
        ("valFrBearDyn", dk(fr_bear_dyn_n, 2)),
        ("valFrBearMg", dk(fr_bear_mg_n, 2)),
        ("valFrBearDs", dk(fr_bear_ds_n, 2)),
        ("valSigmaVmTrunDyn", dk(sigma_vm_trun_dyn, 2)),
        ("valSfTrunDyn", dk(sf_lc2_trun_dyn, 1)),
        ("valSigmaVmTrunMg", dk(sigma_vm_trun_mg, 2)),
        ("valSfTrunMg", dk(sf_lc2_trun_mg, 1)),
        ("valSigmaVmTrunDs", dk(sigma_vm_trun_ds, 2)),
        ("valSfTrunDs", dk(sf_lc2_trun_ds, 2)),
        ("valTauBoss", dk(tau_boss_mpa, 2)),
        ("valSfBoss", dk(sf_boss_punch, 0)),
        ("valBearC", dk(c_625_n, 0)),
        ("valBearCzero", dk(c0_625_n, 0)),
        ("valBearPdyn", dk(p_625_dyn_n, 2)),
        ("valBearLtenhBill", dk(l10h_625 / 1.0e9, 2)),
        ("valBearSzero", dk(s0_625_ds, 1)),
        # LC3: DELTA_05 Parallelstang
        ("valDrod", dk(d_rod_mm, 1)),
        ("valArod", dk(a_rod_mm2, 2)),
        ("valIrod", dk(i_rod_mm4, 2)),
        ("valLambdaRod", dk(slenderness_rod, 1)),
        ("valPcrRod", dk(p_cr_rod_eff_n, 1)),
        ("valPcrRodFull", dk(p_cr_rod_full_n, 1)),
        ("valFrodDyn", dk(f_rod_dyn_n, 2)),
        ("valFrodMg", dk(f_rod_mg_n, 2)),
        ("valSfBuckDyn", dk(sf_lc3_buck_dyn, 1)),
        ("valSfBuckMg", dk(sf_lc3_buck_mg, 1)),
        ("valSfBuckFullMg", dk(sf_lc3_buck_full_mg, 1)),
        ("valSigmaCrodMg", dk(sigma_c_rod_mg, 2)),
        ("valSigmaCgrooveMg", dk(sigma_c_groove_mg, 2)),
        ("valSfCompMg", dk(sf_lc3_comp_mg, 0)),
        # LC4: M3x5x4 mm smelteindsats udtræk
        ("valDins", dk(d_ins_mm, 1)),
        ("valLinsEff", dk(l_ins_eff_mm, 1)),
        ("valTferrule", dk(t_ferrule_wall_mm, 2)),
        ("valTauMelt", dk(tau_petg_melt_mpa, 1)),
        ("valAinsShear", dk(a_ins_shear_mm2, 1)),
        ("valFinsCap", dk(f_ins_pull_cap_n, 1)),
        ("valSfInsDyn", dk(sf_lc4_dyn, 1)),
        ("valSfInsMg", dk(sf_lc4_mg, 1)),
        ("valSigmaFerruleMg", dk(sigma_ferrule_mg, 2)),
        ("valSfFerruleMg", dk(sf_ferrule_mg, 0)),
        # LC5: DELTA_07/08 T-not & Scotch-Yoke
        ("valRhorn", dk(r_horn_mm, 1)),
        ("valFpinSg", dk(f_pin_sg90_n, 2)),
        ("valFgripEff", dk(f_grip_eff_n, 2)),
        ("valFpayloadDyn", dk(f_payload_dyn_n, 2)),
        ("valFgripHold", dk(f_grip_hold_n, 2)),
        ("valSfGripHold", dk(sf_grip_hold, 2)),
        ("valTlip", dk(t_lip_mm, 2)),
        ("valClipEff", dk(c_lip_eff_mm, 2)),
        ("valWlip", dk(w_lip_mm3, 2)),
        ("valMtip", dk(m_tip_nmm, 1)),
        ("valFlipSingle", dk(f_lip_single_n, 2)),
        ("valSigmaLip", dk(sigma_lip_mpa, 2)),
        ("valSfLipXY", dk(sf_lc5_lip_xy, 1)),
        ("valSfLipZ", dk(sf_lc5_lip_z, 1)),
        ("valPyokeSlot", dk(p_yoke_slot_mpa, 2)),
        ("valSfYokeSlot", dk(sf_lc5_yoke_slot, 1)),
        ("valTauYokePin", dk(tau_yoke_pin_mpa, 2)),
        ("valSfYokePin", dk(sf_lc5_yoke_pin, 1)),
        # LC6: MG996R / DS3218 dynamisk momentreserve
        ("valAlphaMax", dk(alpha_max_rads2, 1)),
        ("valTarmG", dk(t_arm_g_nm, 3)),
        ("valTarmAcc", dk(t_arm_acc_nm, 3)),
        ("valTeffAsym", dk(t_eff_asym_nm, 3)),
        ("valTreqAsym", dk(t_req_asym_nm, 3)),
        ("valTreqSym", dk(t_req_sym_nm, 3)),
        ("valSfMgAsym", dk(sf_lc6_mg_asym, 2)),
        ("valSfMgSym", dk(sf_lc6_mg_sym, 2)),
        ("valSfDsAsym", dk(sf_lc6_ds_asym, 2)),
        ("valSfDsSym", dk(sf_lc6_ds_sym, 2)),
        # pgfplots-koordinater til LC6-diagram (punktum-decimal)
        ("valSfDthreeDemoStiff", dk(sf_lc7_d03_demo_stiff, 2)),
        ("valSfDthreeHiStiff", dk(sf_lc7_d03_hi_stiff, 2)),
        ("valDeltaDthreeDemo", dk(delta_lat_d03_demo_mm, 3)),
        ("valDemoPayloadG", dk(m_demo_kg * 1000.0, 0)),
        ("valSfMin", dk(sf_min, 2)),
        ("valSfBuckDs", dk(sf_lc3_buck_ds, 1)),
        ("valSfInsDs", dk(sf_lc4_ds, 1)),
        ("valFrodDs", dk(f_rod_ds_n, 2)),
        # LC8: heavy-hook 1 kg @ a <= 2 m/s^2
        ("valHkPayloadG", dk(hk_m_kg * 1000.0, 0)),
        ("valHkAmax", dk(hk_a, 1)),
        ("valHkFeff", dk(hk_f_eff_n, 2)),
        ("valHkTreqAsym", dk(hk_t_req_asym_nm, 3)),
        ("valHkTreqSym", dk(hk_t_req_sym_nm, 3)),
        ("valSfHkServoAsym", dk(sf_hk_servo_asym, 2)),
        ("valSfHkServoSym", dk(sf_hk_servo_sym, 2)),
        ("valSfHkServoMg", dk(sf_hk_servo_mg_asym, 2)),
        ("valSfHkArm", dk(sf_hk_arm, 1)),
        ("valSfHkTrun", dk(sf_hk_trun, 1)),
        ("valSfHkBuck", dk(sf_hk_buck, 1)),
        ("valSfHkIns", dk(sf_hk_ins, 1)),
        ("valSfHkCol", dk(sf_hk_col_buck, 0)),
        ("plotTreqSym", dot(t_req_sym_nm, 3)),
        ("plotTreqAsym", dot(t_req_asym_nm, 3)),
        ("plotTmg", dot(t_mg996r_nm, 3)),
        ("plotTds", dot(t_ds3218_nm, 3)),
        # LC7: 3x 2020 V-Slot & DELTA_03 printet søjle
        ("valFcolZtot", dk(f_col_z_tot_n, 2)),
        ("valFcolZmax", dk(f_col_z_max_n, 2)),
        ("valPcrAlKn", dk(p_cr_al_n / 1000.0, 1)),
        ("valSfAlBuck", dk(sf_lc7_al_buck, 0)),
        ("valDeltaAl", dk(delta_lat_al_mm, 4)),
        ("valDeltaLim", dk(delta_lat_lim_mm, 3)),
        ("valSfAlStiff", dk(sf_lc7_al_stiff, 1)),
        ("valIdThree", dk(i_d03_mm4, 0)),
        ("valPcrDthree", dk(p_cr_d03_n, 0)),
        ("valSfDthreeBuck", dk(sf_lc7_d03_buck, 0)),
        ("valDeltaDthree", dk(delta_lat_d03_mm, 3)),
        ("valSfDthreeStiff", dk(sf_lc7_d03_stiff, 2)),
    ]

    for k, _d, v in criteria:
        macros.append((f"st{k}", r"\passbadge" if v >= sf_min else r"\failbadge"))
    macros.append(("stAll", r"\passbadge" if not failed else r"\failbadge"))

    lines = [
        "% =============================================================================",
        "% AUTO-GENERERET AF calc_strength.py FRA ../_generator/delta_params.yaml",
        "% REDIGÉR IKKE MANUELT — KØR `uv run --with pyyaml python3 calc_strength.py`!",
        "% =============================================================================",
    ]
    for name, value in macros:
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")

    VALUES_TEX_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Udskriv kompakt verifikationsoversigt til terminal
    print("=" * 78)
    print("AAMS Pakke 3 Clavel Delta Robot (Rev H) — Styrkeberegning Verificeret")
    print("=" * 78)
    print(
        f"SSOT: R_base={r_base_mm} mm, R_eff={r_eff_mm} mm, L_bicep={l_bicep_mm} mm, "
        f"L_forearm={l_forearm_mm} mm (L_eff={l_rod_eff_mm} mm), Z_top={z_top_mm} mm"
    )
    print(
        f"Last: m_move={m_move_kg*1000:.0f} g (100+180 g), a_max={a_max_ms2} m/s^2 -> "
        f"F_eff_dyn={f_eff_dyn_n:.2f} N, F_elbow_dyn={f_elbow_dyn_n:.2f} N"
    )
    print("-" * 78)
    print(
        f"LC1 (DELTA_04 13x12 PETG): dyn={sigma_vm_arm_dyn:.2f} MPa (SF={sf_lc1_dyn:.1f}) | "
        f"MG996R stall={sigma_vm_arm_mg:.2f} MPa (SF={sf_lc1_mg:.1f}) | "
        f"DS3218 stall={sigma_vm_arm_ds:.2f} MPa (SF={sf_lc1_ds:.2f})"
    )
    print(
        f"LC2 (Ø4,90 tap Z-lag & 625ZZ): dyn={sigma_vm_trun_dyn:.2f} MPa (SF={sf_lc2_trun_dyn:.1f}) | "
        f"MG996R={sigma_vm_trun_mg:.2f} MPa (SF={sf_lc2_trun_mg:.1f}) | "
        f"DS3218={sigma_vm_trun_ds:.2f} MPa (SF={sf_lc2_trun_ds:.2f}) | "
        f"625ZZ S0={s0_625_ds:.1f}, L10h={l10h_625/1e9:.2f}e9 h"
    )
    print(
        f"LC3 (DELTA_05 Ø7,0 L=193 Euler): P_cr={p_cr_rod_eff_n:.1f} N | "
        f"SF_dyn={sf_lc3_buck_dyn:.1f} | SF_MG={sf_lc3_buck_mg:.1f} (225 mm C-C: {sf_lc3_buck_full_mg:.1f})"
    )
    print(
        f"LC4 (M3x5x4 smelteindsats): F_cap={f_ins_pull_cap_n:.1f} N | "
        f"SF_dyn={sf_lc4_dyn:.1f} | SF_MG={sf_lc4_mg:.1f}"
    )
    print(
        f"LC5 (DELTA_07/08 T-not & Yoke): lip={sigma_lip_mpa:.2f} MPa (SF_XY={sf_lc5_lip_xy:.1f}, "
        f"SF_Z={sf_lc5_lip_z:.1f}) | slot SF={sf_lc5_yoke_slot:.1f} | M2 pin SF={sf_lc5_yoke_pin:.1f}"
    )
    print(
        f"LC6 (3x Servo momentreserve): T_req_asym={t_req_asym_nm:.3f} Nm, T_req_sym={t_req_sym_nm:.3f} Nm | "
        f"MG996R SF={sf_lc6_mg_asym:.2f} (sym {sf_lc6_mg_sym:.2f}) | "
        f"DS3218 SF={sf_lc6_ds_asym:.2f} (sym {sf_lc6_ds_sym:.2f})"
    )
    print(
        f"LC7 (3x Søjler H={z_top_mm:.0f} mm): 2020 Al SF_knæk={sf_lc7_al_buck:.0f}, "
        f"delta={delta_lat_al_mm:.4f} mm (SF_stiv={sf_lc7_al_stiff:.1f}) | "
        f"DELTA_03 SF_knæk={sf_lc7_d03_buck:.0f}, delta={delta_lat_d03_mm:.3f} mm (SF_stiv={sf_lc7_d03_stiff:.2f})"
    )
    print("=" * 78)
    print(f"[OK] Skrev {len(macros)} makroer til {VALUES_TEX_PATH}")
    print("-" * 78)
    print(f"LC8 HEAVY-HOOK {hk_m_kg*1000:.0f} g @ a<={hk_a} m/s^2: F_eff={hk_f_eff_n:.2f} N, "
          f"T_req_asym={hk_t_req_asym_nm:.3f} Nm -> DS3218 SF={sf_hk_servo_asym:.2f} "
          f"(sym {sf_hk_servo_sym:.2f}) | arm SF={sf_hk_arm:.1f} | tap SF={sf_hk_trun:.1f} | "
          f"stang SF={sf_hk_buck:.1f} | indsats SF={sf_hk_ins:.1f} | soejle SF={sf_hk_col_buck:.0f}")
    print(f"DELTA_03 printet soejle (demo <= {m_demo_kg*1000:.0f} g @ {a_max_ms2} m/s^2): "
          f"knaek SF={sf_lc7_d03_buck:.0f}, stivhed SF={sf_lc7_d03_demo_stiff:.2f}; "
          f"ved 200 g @ 15 m/s^2: stivhed SF={sf_lc7_d03_hi_stiff:.2f} (<1,0 -> kun alu 2020 til hoej last)")
    print("Informativt (ikke gating):")
    for d, _k, v in informative:
        print(f"   {d}: SF={v:.2f}")
    print("-" * 78)
    print(f"KRITERIER (SF >= {sf_min:.2f}): {len(criteria) - len(failed)}/{len(criteria)} bestaaet; min SF = "
          f"{min(v for _k, _d, v in criteria):.2f} ({min(criteria, key=lambda c: c[2])[1]})")
    for _k, d, v in criteria:
        print(f"   [{'PASS' if v >= sf_min else 'FAIL'}] {d}: SF={v:.2f}")
    if failed:
        for _k, d, v in failed:
            print(f"[FAIL] {d}: SF={v:.2f} < {sf_min:.2f}")
        raise SystemExit(1)
    print(f"[PASS] Alle {len(criteria)} kriterier har SF >= {sf_min:.2f}")


if __name__ == "__main__":
    main()
