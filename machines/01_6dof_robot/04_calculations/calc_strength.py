#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 1: 6-DOF Rinnegan Robotarm (AAMS-6DOF-RT, Rev I)
SSOT-forankret Styrke- og Dimensioneringsberegning (calc_strength.py)
==============================================================================
Indlæser samtlige geometriske og kinematiske nøgleparametre direkte fra:
    ../_generator/robot_params.yaml

Beregner 7 konservative lasttilfælde (LC1-LC7) + en fuld LED-MOMENTPROFIL LC1-LC4 (J1..J6 + G1) ved:
  - Nyttelast:       m_payload = 50 g (SSOT: strength_load_basis.payload_g) ved TCP, R_reach = 217 mm fra J2
  - Bevæget arm:     m_arm     = 235 g (fra SSOT shoulder_torque_analysis)
  - Dynamik:         a_max     = 1,5 m/s^2 (SSOT; bord-undervisningsrampe 0->150 mm/s på 0,1 s)
  - Materialer:      PETG (B1/B2/M1/M2: XY=32 MPa / Z=20 MPa)
                     PLA+ (øvrige emner: XY=35 MPa / Z=22 MPa)
  - Servoer:         J1/J2/J3 = DS3218 (20 kg·cm), J4/J5 = TowerPro MG92B (3,5 kg·cm @ 6,0 V / 3,1 @ 5,0 V), J6/G1 = MG90S (1,8 kg·cm);
                     MG996R (9,4 kg·cm) kun som budget-sammenligning (model_2)

LED-MOMENTPROFIL (SF = 0,70 · T_servo / T_krævet, krav SF >= 1,50 for ALLE led; worst-pose = arm
fuldt udstrakt horisontalt, J5 pitch horisontalt, 50 g + værktøjsvægt fra SSOT):
  LC1  Statisk:        tyngde af arm + håndled + værktøj + 50 g (J1: friktions-/kabelmoment, J4/J6: excentrisk last)
  LC2  Dynamik:        LC1 + inerti ved a_max (SSOT) ved TCP (alfa = a_max / afstand led->TCP), /eta = 0,90
  LC3  Løft-worst-pose: alle tyngdebidrag x (g + a_max)/g (opadgående acceleration) + tangentiel inerti, /eta
  LC4  Nødstop/kollision: bremsning fra 120 deg/s (SSOT max_slew_budget) på 100 ms + statisk tyngde, /eta
J2 modregner M2-aflastningselastikken (SSOT 1,90 kg·cm) på tyngdeleddet; SF uden elastik rapporteres også.

Genererer `values.tex` med rene LaTeX-makroer (dansk decimalkomma uden enheder
til brug med \\qty{val}{unit} fra aams_engineering.sty, samt punktum-koordinater
til pgfplots), så `styrkeberegning.tex` indeholder 0 håndskrevne resultater.
==============================================================================
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PARAMS_PATH = HERE.parent / "_generator" / "robot_params.yaml"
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
    # 1. SSOT-PARAMETRE FRA robot_params.yaml
    # =========================================================================
    links = ssot["kinematics"]["link_dimensions_mm"]
    l_base_mm = float(links["L_base"])                      # 76,0 mm
    l1_mm = float(links["L1_upper_arm"])                    # 90,0 mm
    l2_dx_mm = float(links["L2_forearm_dx"])                # -52,0 mm
    l2_dy_mm = float(links["L2_forearm_dy"])                # +35,5 mm
    l2_roll_mm = float(links["L2_roll_to_wrist_mm"])        # 30,703 mm
    l3_wrist_mm = float(links["L3_wrist_length_mm"])        # 53,3 mm
    l_tool_mm = float(links["L_tool_tcp"])                  # 74,0 mm

    rinnegan = ssot["kinematics"]["rinnegan_harmonic_drives"]
    d_size_l_mm = float(rinnegan["size_l_spec"]["outer_diameter_mm"])            # 38,0 mm
    d_j4_mm = float(rinnegan["size_s_spec"]["outer_diameter_j4_mm"])             # 36,0 mm
    d_j5_j6_mm = float(rinnegan["size_s_spec"]["outer_diameter_j5_j6_mm"])       # 29,0 mm
    qc = rinnegan["j6_quick_change_bayonet"]
    d_spigot_mm = float(qc["spigot_diameter_mm"])           # 19,0 mm
    wing_span_mm = float(qc["locking_wing_span_mm"])        # 23,6 mm
    d_conduit_mm = float(qc["hollow_conduit_mm"])           # 6,0 mm

    torque_ssot = ssot["shoulder_torque_analysis"]
    r_max_ssot_mm = float(torque_ssot["max_horizontal_reach_mm"])                # 300,0 mm
    m_arm_kg = float(torque_ssot["estimated_moving_arm_mass_g"]) / 1000.0        # 0,235 kg
    t_arm_ssot_kgcm = float(torque_ssot["estimated_max_gravity_torque_kg_cm"])   # 4,55 kg*cm
    m_nom_kg = float(torque_ssot["nominal_payload_g"]) / 1000.0                  # 0,050 kg
    t_elastic_kgcm = float(torque_ssot["estimated_elastic_relief_kg_cm"])        # 1,90 kg*cm

    basis = ssot["strength_load_basis"]
    payload_ssot_kg = float(basis["payload_g"]) / 1000.0
    if abs(payload_ssot_kg - m_nom_kg) > 1e-9:
        raise ValueError("SSOT-uoverensstemmelse: strength_load_basis.payload_g != nominal_payload_g")
    m_tool_kg = float(basis["tool_mass_g"]) / 1000.0              # G1..G4 + J6 + MG90S
    m_wrist_body_kg = float(basis["wrist_body_mass_g"]) / 1000.0  # J5-krop + J6 MG90S
    util = float(basis["servo_utilization"])                      # 0,70
    sf_min = float(basis["sf_min_required"])                      # 1,50
    cat = {k: float(v) for k, v in basis["servo_stall_torque_kg_cm"].items()}

    def servo_kgcm(actuator_key: str) -> float:
        act = ssot["actuators"][actuator_key]
        if "stall_torque_kg_cm" in act:                  # SSOT pr. aktuator har forrang
            return float(act["stall_torque_kg_cm"])
        model = act["servo_model"]
        for name, val in cat.items():
            if name in model:
                return val
        raise ValueError(f"Ukendt servomodel for {actuator_key}: {model}")

    # Dimensionerende arbejdsudstrækning fra J2 og underarmslængde fra J3 til TCP
    r_reach_mm = 217.0
    r_reach_m = r_reach_mm / 1000.0
    l1_m = l1_mm / 1000.0
    l_j3_tcp_x_mm = abs(l2_dx_mm) + l2_roll_mm + l3_wrist_mm + l_tool_mm         # 210,003 mm
    l_j3_tcp_m = l_j3_tcp_x_mm / 1000.0

    # =========================================================================
    # 2. MATERIALEDATA (KONSERVATIVE FDM- OG COTS-VÆRDIER)
    # =========================================================================
    mat = {
        "petg_xy_mpa": 32.0,      # PETG i XY-printplan (B1, B2, M1, M2)
        "petg_z_mpa": 20.0,       # PETG tværs over Z-laggrænser
        "petg_e_mpa": 2100.0,     # PETG E-modul (2,1 GPa)
        "pla_xy_mpa": 35.0,       # PLA+ i XY-printplan (F1/F2, J4..J6, G1..G4, MB1)
        "pla_z_mpa": 22.0,        # PLA+ tværs over Z-laggrænser
        "pla_e_mpa": 2800.0,      # PLA+ E-modul (2,8 GPa)
        "steel_rp02_mpa": 205.0,  # AISI 304 flydespænding
        "steel_tau_mpa": 205.0 / math.sqrt(3.0),  # 118,4 MPa
    }

    # =========================================================================
    # 3. DRIFTS- OG DYNAMIKGRUNDLAG (50 g NYTTELAST @ R=217 mm, a_max fra SSOT)
    # =========================================================================
    g = 9.81                      # m/s^2
    m_payload_kg = payload_ssot_kg  # 50 g nyttelast fra SSOT (strength_load_basis.payload_g)
    a_max_ms2 = float(basis["a_max_ms2"])  # SSOT (1,5 m/s^2)

    # Servo-specifikationer (moment i Nm)
    t_ds3218_kgcm = cat["DS3218"]
    t_mg996r_kgcm = cat["MG996R"]
    t_mg996r_6v_kgcm = 11.0
    t_mg90s_kgcm = cat["MG90S"]
    t_ds3218_nm = t_ds3218_kgcm * 0.0981        # 1,962 Nm
    t_mg996r_nm = t_mg996r_kgcm * 0.0981        # 0,922 Nm
    t_mg996r_6v_nm = t_mg996r_6v_kgcm * 0.0981  # 1,079 Nm
    t_mg90s_nm = t_mg90s_kgcm * 0.0981          # 0,1766 Nm
    t_elastic_nm = t_elastic_kgcm * 0.0981      # 0,1864 Nm

    # Effektivt massemidtpunkt for den bevægede arm (skaleret fra SSOT 300 mm -> 217 mm)
    r_com_ratio = t_arm_ssot_kgcm / (m_arm_kg * (r_max_ssot_mm / 10.0))          # 0,645
    r_arm_com_mm = r_com_ratio * r_reach_mm                                      # 140,0 mm
    r_arm_com_m = r_arm_com_mm / 1000.0

    # =========================================================================
    # LC3 (FORBEREDT FØRST TIL LASTGRUNDLAG): J2 SKULDERSERVO DS3218 vs. MG996R (budget)
    # =========================================================================
    eta_j2 = 0.90                 # Rinnegan kuglekrans + 6704ZZ/625ZZ virkningsgrad
    alpha_j2_rads2 = a_max_ms2 / r_reach_m                                       # 23,04 rad/s^2

    t_j2_arm_g_nm = m_arm_kg * g * r_arm_com_m                                   # 0,323 Nm
    t_j2_pay_g_nm = m_payload_kg * g * r_reach_m                                 # 0,426 Nm
    t_j2_stat_nm = t_j2_arm_g_nm + t_j2_pay_g_nm                                 # 0,749 Nm
    t_j2_stat_el_nm = t_j2_stat_nm - t_elastic_nm                                # 0,562 Nm

    j_j2_pay_kgm2 = m_payload_kg * (r_reach_m ** 2)
    j_j2_arm_kgm2 = m_arm_kg * (r_arm_com_m ** 2)
    t_j2_acc_nm = (j_j2_pay_kgm2 + j_j2_arm_kgm2) * alpha_j2_rads2               # 0,323 Nm

    t_j2_dyn_nm = (t_j2_stat_nm + t_j2_acc_nm) / eta_j2                          # 1,191 Nm
    t_j2_dyn_el_nm = (t_j2_stat_el_nm + t_j2_acc_nm) / eta_j2                    # 0,984 Nm

    # Nominel undervisningsnyttelast (50 g) med elastikaflastning til MG996R-sammenligning
    t_j2_nom_stat_nm = t_j2_arm_g_nm + m_nom_kg * g * r_reach_m - t_elastic_nm
    t_j2_nom_acc_nm = (m_nom_kg * (r_reach_m ** 2) + j_j2_arm_kgm2) * alpha_j2_rads2
    t_j2_nom_dyn_nm = (t_j2_nom_stat_nm + t_j2_nom_acc_nm) / eta_j2              # 0,448 Nm

    # DS3218 (20 kg*cm = 1,962 Nm) — stall-ratio og 70 % dynamisk udnyttelse
    t_ds3218_70_nm = 0.70 * t_ds3218_nm                                          # 1,373 Nm
    sf_lc3_ds_stat = t_ds3218_nm / t_j2_stat_nm
    sf_lc3_ds_dyn_stall = t_ds3218_nm / t_j2_dyn_nm
    sf_lc3_ds_dyn_70 = t_ds3218_70_nm / t_j2_dyn_nm
    sf_lc3_ds_dyn_el_stall = t_ds3218_nm / t_j2_dyn_el_nm
    sf_lc3_ds_dyn_el_70 = t_ds3218_70_nm / t_j2_dyn_el_nm

    # MG996R (9,4 kg*cm = 0,922 Nm) — stall-ratio og 70 % dynamisk udnyttelse
    t_mg996r_70_nm = 0.70 * t_mg996r_nm                                          # 0,645 Nm
    sf_lc3_mg_stat = t_mg996r_nm / t_j2_stat_nm
    sf_lc3_mg_dyn_stall = t_mg996r_nm / t_j2_dyn_nm
    sf_lc3_mg_dyn_70 = t_mg996r_70_nm / t_j2_dyn_nm
    sf_lc3_mg_nom_stall = t_mg996r_nm / t_j2_nom_dyn_nm
    sf_lc3_mg_nom_70 = t_mg996r_70_nm / t_j2_nom_dyn_nm

    # =========================================================================
    # LC1: M1/M2 OVERARMS-LINKS (L1 = 90 mm, 2 PARALLELLE PETG-LINKS)
    # =========================================================================
    # CAD: H = 38,0 mm, M1 t=12,5 mm, M2 t=4,5 mm (netto 3,5 mm efter aero-riller).
    # Konservativt nettosnit ved sekskantvindue (h=15,0 mm), V-slot M4-hul (Ø4,3 mm @ y=+14,5)
    # og tværbro M3-hul (Ø3,2 mm @ y=-14,0).
    h_link_mm = d_size_l_mm                                                      # 38,0 mm
    t_m1_mm = 12.5
    t_m2_nom_mm = 4.5
    t_m2_net_mm = 3.5             # 4,5 mm minus 1,0 mm konservativt fradrag for aero-flute
    i_per_t_mm3 = (
        (h_link_mm ** 3) / 12.0
        - (15.0 ** 3) / 12.0
        - ((4.3 ** 3) / 12.0 + 4.3 * (14.5 ** 2))
        - ((3.2 ** 3) / 12.0 + 3.2 * (14.0 ** 2))
    )                                                                            # 2750,8 mm^3
    w_per_t_mm2 = i_per_t_mm3 / (0.5 * h_link_mm)                                # 144,78 mm^2
    w_m2_net_mm3 = t_m2_net_mm * w_per_t_mm2                                     # 506,7 mm^3
    w_m1m2_tot_mm3 = (t_m1_mm + t_m2_net_mm) * w_per_t_mm2                       # 2316,4 mm^3

    # Saint-Venant torsion i tyndeste plade M2 (h_eff = 38 - 15 = 23 mm, t_net = 3,5 mm)
    c2_m2 = 0.290
    h_eff_m2_mm = h_link_mm - 15.0
    wt_m2_net_mm3 = c2_m2 * h_eff_m2_mm * (t_m2_net_mm ** 2)                     # 81,7 mm^3

    # Konservativ lastdeling: M2 (direkte drevet af DS3218 på -Z) optager 60 % af bøjningen
    # før tværgående kassedrager-bro overfører resten til M1, samt 25 % excentrisk torsion (e_z = 29,25 mm)
    k_m2_share = 0.60
    e_z_m2_mm = 29.25             # Afstand fra arm-centerlinje (-182,5) til M2 (-211,75)
    f_j3_stall_ds_n = t_ds3218_nm / l1_m                                         # 21,80 N
    f_j3_dyn_n = t_j2_dyn_nm / l1_m                                              # 13,23 N

    # Ved fuld dynamisk drift (50 g, 5,0 m/s^2)
    mb_m2_dyn_nmm = k_m2_share * (t_j2_dyn_nm * 1000.0)
    tt_m2_dyn_nmm = 0.25 * f_j3_dyn_n * e_z_m2_mm
    sigma_b_m2_dyn = mb_m2_dyn_nmm / w_m2_net_mm3
    tau_t_m2_dyn = tt_m2_dyn_nmm / wt_m2_net_mm3
    sigma_vm_m2_dyn = math.sqrt(sigma_b_m2_dyn ** 2 + 3.0 * tau_t_m2_dyn ** 2)
    sf_lc1_dyn = mat["petg_xy_mpa"] / sigma_vm_m2_dyn

    # Ved DS3218 fuld servoblokering (20 kg*cm = 1,962 Nm)
    mb_m2_ds_nmm = k_m2_share * (t_ds3218_nm * 1000.0)
    tt_m2_ds_nmm = 0.25 * f_j3_stall_ds_n * e_z_m2_mm
    sigma_b_m2_ds = mb_m2_ds_nmm / w_m2_net_mm3
    tau_t_m2_ds = tt_m2_ds_nmm / wt_m2_net_mm3
    sigma_vm_m2_ds = math.sqrt(sigma_b_m2_ds ** 2 + 3.0 * tau_t_m2_ds ** 2)
    sf_lc1_ds = mat["petg_xy_mpa"] / sigma_vm_m2_ds

    # =========================================================================
    # LC2: J2/J3 HYBRIDLEJER (6704ZZ + 625ZZ) & M5x12 STÅLBOLT (8.8) GENNEM 625ZZ
    # =========================================================================
    # +Z-siden bæres IKKE længere af en printet PETG-tap, men af en ISO 4762 M5x12 8.8 stålbolt
    # gennem 625ZZ-indervæddet (Ø5,1 mm gennemgående hul i B1/F1 + ISO 4032 M5 møtrik i sekskantlomme).
    d_trun_mm = 5.0               # M5 skaft (nominel)
    d_bolt_core_mm = 4.25         # Spændingstværsnitsdiameter (As = 14,2 mm^2 => d_s = 4,25 mm)
    a_trun_mm = 3.50              # Konservativ udkragning fra B1/F1-bossens skulder til 625ZZ-midte
    a_trun_mm2 = 14.2             # M5 spændingstværsnit As (ISO 898-1)
    w_trun_mm3 = (math.pi / 32.0) * (d_bolt_core_mm ** 3)                        # 7,54 mm^3
    rp_bolt_88_mpa = 640.0        # Flydegrænse 8.8 (Rp0,2)

    # Samlet radial skulderreaktion (drift og DS3218 stall + egenvægt)
    f_r_j2_dyn_n = (m_payload_kg + m_arm_kg) * (g + a_max_ms2)
    f_r_j2_ds_n = f_j3_stall_ds_n + (m_payload_kg + m_arm_kg) * g

    # Konservativ lejedeling: 6704ZZ (-Z drivside) 60 %, 625ZZ (+Z støtteside) 50 %
    fr_6704_dyn_n = 0.60 * f_r_j2_dyn_n
    fr_6704_ds_n = 0.60 * f_r_j2_ds_n
    fr_625_dyn_n = 0.50 * f_r_j2_dyn_n
    fr_625_ds_n = 0.50 * f_r_j2_ds_n

    # M5-bolt: udkraget bøjning + tværsnitsforskydning (von Mises), konservativt med spændingstværsnit
    sigma_b_trun_dyn = (fr_625_dyn_n * a_trun_mm) / w_trun_mm3
    tau_trun_dyn = (4.0 / 3.0) * (fr_625_dyn_n / a_trun_mm2)
    sigma_vm_trun_dyn = math.sqrt(sigma_b_trun_dyn ** 2 + 3.0 * tau_trun_dyn ** 2)
    sf_lc2_trun_dyn = rp_bolt_88_mpa / sigma_vm_trun_dyn

    sigma_b_trun_ds = (fr_625_ds_n * a_trun_mm) / w_trun_mm3
    tau_trun_ds = (4.0 / 3.0) * (fr_625_ds_n / a_trun_mm2)
    sigma_vm_trun_ds = math.sqrt(sigma_b_trun_ds ** 2 + 3.0 * tau_trun_ds ** 2)
    sf_lc2_trun_ds = rp_bolt_88_mpa / sigma_vm_trun_ds
    # Aksial boltlast (kun montage-/sidelast, M5 8.8 aksial flydelast = Rp*As)
    f_bolt_axial_cap_n = rp_bolt_88_mpa * a_trun_mm2                             # 9 088 N

    # 6704ZZ (Ø20xØ27x4 mm): C = 1040 N, C0 = 730 N
    c_6704_n = 1040.0
    c0_6704_n = 730.0
    # 625ZZ (Ø5xØ16x5 mm): C = 1140 N, C0 = 380 N
    c_625_n = 1140.0
    c0_625_n = 380.0

    fa_bear_n = 2.0               # Konservativ aksial side-/montagelast
    n_eq_rpm = 20.0               # Ækvivalent omdrejningstal ved 6-DOF pick & place
    p_6704_dyn_n = 0.56 * fr_6704_dyn_n + 1.6 * fa_bear_n
    p_625_dyn_n = 0.56 * fr_625_dyn_n + 1.6 * fa_bear_n

    l10h_6704 = (1.0e6 / (60.0 * n_eq_rpm)) * ((c_6704_n / p_6704_dyn_n) ** 3)
    l10h_625 = (1.0e6 / (60.0 * n_eq_rpm)) * ((c_625_n / p_625_dyn_n) ** 3)
    s0_6704_ds = c0_6704_n / fr_6704_ds_n
    s0_625_ds = c0_625_n / fr_625_ds_n

    # =========================================================================
    # LC4: J3 ALBUESERVO DS3218 & F1/F2 UNDERARM L-OFFSET (-52, +35,5 mm)
    # =========================================================================
    m_fore_kg = m_arm_kg - 0.080  # F1/F2 + J4..J6 + G1..G4 + 4x MG90S (= 155 g; 80 g = M1/M2 + J3-servo)
    r_fore_com_m = 0.095          # Massemidtpunkt fra J3-akse (~95 mm)
    eta_j3 = 0.90
    alpha_j3_rads2 = a_max_ms2 / l_j3_tcp_m                                      # 23,81 rad/s^2

    t_j3_stat_nm = m_payload_kg * g * l_j3_tcp_m + m_fore_kg * g * r_fore_com_m  # 0,556 Nm
    t_j3_acc_nm = (
        m_payload_kg * (l_j3_tcp_m ** 2) + m_fore_kg * (r_fore_com_m ** 2)
    ) * alpha_j3_rads2                                                           # 0,243 Nm
    t_j3_dyn_nm = (t_j3_stat_nm + t_j3_acc_nm) / eta_j3                          # 0,888 Nm

    # Nominel 50 g last ved J3
    t_j3_nom_dyn_nm = (
        (m_nom_kg * g * l_j3_tcp_m + m_fore_kg * g * r_fore_com_m)
        + (m_nom_kg * (l_j3_tcp_m ** 2) + m_fore_kg * (r_fore_com_m ** 2)) * alpha_j3_rads2
    ) / eta_j3                                                                   # 0,370 Nm

    t_j3_servo_nm = servo_kgcm("j3_elbow_pitch") * 0.0981                        # DS3218 20 kg*cm
    sf_lc4_mg_stat = t_j3_servo_nm / t_j3_stat_nm
    sf_lc4_mg_dyn_5v = t_j3_servo_nm / t_j3_dyn_nm
    sf_lc4_mg_dyn_6v = util * t_j3_servo_nm / t_j3_dyn_nm                        # 70 %-udnyttelse (tidl. 6 V MG996R)
    sf_lc4_mg_nom = t_j3_servo_nm / t_j3_nom_dyn_nm

    # F1/F2 underarms L-knæ (PLA+ XY=35 MPa): konservativt nettosnit ved J3/J4-lomme
    # Total bredde 37,5 mm minus 18,4 mm servolomme og aero-riller -> b_net = 16,0 mm, H_knæ = 26,0 mm
    b_f_net_mm = 16.0
    h_f_knee_mm = 26.0
    w_f_net_mm3 = (b_f_net_mm * (h_f_knee_mm ** 2)) / 6.0                        # 1802,7 mm^3
    kt_l_offset = 1.80            # Kærvfaktor ved indvendigt L-offset hjørne (-52, +35,5 mm)
    sigma_f_mg_mpa = kt_l_offset * (t_j3_servo_nm * 1000.0) / w_f_net_mm3          # 0,92 MPa
    sf_lc4_f_xy = mat["pla_xy_mpa"] / sigma_f_mg_mpa                             # 38,0
    sf_lc4_f_z = mat["pla_z_mpa"] / sigma_f_mg_mpa                               # 23,9

    # =========================================================================
    # LC5: J4/J5/J6 SIZE-S RINNEGAN HÅNDLED & J6_QUICK_CHANGE BAJONET
    # =========================================================================
    # Kritisk tværsnit: J6_QUICK_CHANGE Ø19,0 mm spigot i M3-låsespor (Ø16,0 mm bund, Ø6,0 mm kabelrør)
    d_qc_root_mm = 16.0           # Annulær M3-sporbund (R=8,0 mm i CAD)
    i_qc_neck_mm4 = (math.pi / 64.0) * (d_qc_root_mm ** 4 - d_conduit_mm ** 4)   # 3153,4 mm^4
    w_qc_neck_mm3 = i_qc_neck_mm4 / (0.5 * d_qc_root_mm)                         # 394,2 mm^3
    wt_qc_neck_mm3 = 2.0 * w_qc_neck_mm3                                         # 788,3 mm^3

    m_grip_kg = m_tool_kg         # G1..G4 + J6 + MG90S (SSOT strength_load_basis.tool_mass_g)
    f_tcp_dyn_n = (m_payload_kg + m_grip_kg) * (g + a_max_ms2)                   # 3,78 N
    mb_qc_nmm = f_tcp_dyn_n * l_tool_mm                                          # 279,5 Nmm
    tt_qc_nmm = t_mg90s_nm * 1000.0                                              # 176,6 Nmm (J6 MG90S stall)

    kt_qc_groove = 1.80
    sigma_b_qc = kt_qc_groove * mb_qc_nmm / w_qc_neck_mm3
    tau_t_qc = 1.50 * tt_qc_nmm / wt_qc_neck_mm3
    sigma_vm_qc = math.sqrt(sigma_b_qc ** 2 + 3.0 * tau_t_qc ** 2)
    sf_lc5_qc_neck_z = mat["pla_z_mpa"] / sigma_vm_qc

    # Quarter-Turn bajonet-vinger (2 stk. på Ø19 mm spigot, spænd 23,6 mm, t=3,0 mm, b=5,8 mm)
    t_wing_mm = 3.0
    b_wing_mm = 5.8
    c_wing_mm = 0.5 * (wing_span_mm - d_spigot_mm)                               # 2,30 mm udhæng
    c_wing_eff_mm = 0.5 * c_wing_mm                                              # 1,15 mm lastcenter
    d_wing_pitch_mm = 0.5 * (wing_span_mm + d_spigot_mm)                         # 21,3 mm
    f_wing_n = (mb_qc_nmm / d_wing_pitch_mm) + 0.5 * f_tcp_dyn_n                 # 15,01 N pr. vinge
    a_wing_mm2 = b_wing_mm * t_wing_mm                                           # 17,4 mm^2
    w_wing_mm3 = (b_wing_mm * (t_wing_mm ** 2)) / 6.0                            # 8,70 mm^3
    sigma_b_wing = (f_wing_n * c_wing_eff_mm) / w_wing_mm3
    tau_wing = 1.5 * (f_wing_n / a_wing_mm2)
    sigma_vm_wing = math.sqrt(sigma_b_wing ** 2 + 3.0 * tau_wing ** 2)
    sf_lc5_wing_z = mat["pla_z_mpa"] / sigma_vm_wing

    # Radial M3x10 sikringsskrue i G1 mod utilsigtet bajonet-oplåsning ved J6 MG90S stall
    d_m3_core_mm = 2.45
    r_lock_mm = 0.5 * d_qc_root_mm                                               # 8,0 mm
    f_lock_n = tt_qc_nmm / r_lock_mm                                             # 22,07 N
    tau_m3_lock_mpa = f_lock_n / (0.25 * math.pi * d_m3_core_mm ** 2)            # 4,68 MPa
    sf_lc5_m3_lock = mat["steel_tau_mpa"] / tau_m3_lock_mpa

    # J4/J5 hollow tube (Ø36/Ø8 mm i J4 -> enormt modstandsmoment; verificér J5-momentnote)
    l_j5_tcp_m = (l3_wrist_mm + l_tool_mm) / 1000.0                              # 0,1273 m
    t_j5_stat_50g_nm = m_nom_kg * g * l_j5_tcp_m                                 # 0,062 Nm

    # =========================================================================
    # LC6: G1..G4 SCOTCH-YOKE PARALLELGRIBER (MG90S 1,8 kg·cm, 4,0 mm SLAG)
    # =========================================================================
    # CAD: G3/G4 2,0 mm vandring pr. kæbe (4,0 mm total), horn-radius r_horn = 7,16 mm
    # (38,95 deg lukket -> 65,22 deg åben), Ø1,90 mm drivstift i 5,20 x 2,20 mm slids.
    stroke_tot_mm = 4.0
    r_horn_mm = 7.16
    eta_yoke = 0.75               # Konservativ Scotch-Yoke + svalehale-virkningsgrad
    f_pin_mg90s_n = (t_mg90s_nm * 1000.0) / (2.0 * r_horn_mm)                    # 12,33 N pr. stift
    f_clamp_n = eta_yoke * f_pin_mg90s_n                                         # 9,25 N klemmekraft pr. kæbe

    # Grebssikkerhed for 50 g nyttelast ved a_max = 5,0 m/s^2
    mu_jaw = 0.45
    f_pay_dyn_n = m_payload_kg * (g + a_max_ms2)                                 # 2,96 N
    f_grip_hold_n = 2.0 * mu_jaw * f_clamp_n                                     # 8,32 N
    sf_lc6_hold = f_grip_hold_n / f_pay_dyn_n                                    # 2,81

    # Kæbefinger-bøjning i G3/G4 (PLA+ XY=35 MPa, b=12,0 mm højde, t=3,25 mm tykkelse, L=24,0 mm)
    b_jaw_mm = 12.0
    t_jaw_mm = 3.25
    l_jaw_mm = 24.0
    w_jaw_mm3 = (b_jaw_mm * (t_jaw_mm ** 2)) / 6.0                               # 21,13 mm^3
    m_jaw_nmm = f_clamp_n * l_jaw_mm                                             # 222,0 Nmm
    sigma_jaw_mpa = m_jaw_nmm / w_jaw_mm3                                        # 10,51 MPa
    sf_lc6_jaw_xy = mat["pla_xy_mpa"] / sigma_jaw_mpa                            # 3,33

    # Scotch-Yoke drivstift (Ø1,90 mm stål) og hulfladetryk i G3/G4 (t_væg = 3,0 mm)
    d_pin_mm = 1.90
    t_slot_mm = 3.0
    tau_pin_mpa = f_pin_mg90s_n / (0.25 * math.pi * d_pin_mm ** 2)               # 4,35 MPa
    sf_lc6_pin = mat["steel_tau_mpa"] / tau_pin_mpa                              # 27,2
    p_slot_mpa = f_pin_mg90s_n / (d_pin_mm * t_slot_mm)                          # 2,16 MPa
    sf_lc6_slot = mat["pla_xy_mpa"] / p_slot_mpa                                 # 16,2

    # =========================================================================
    # LC7: MB1 BASE + MB1R Ø60 mm DREJEKRANS (6x M3) & VÆLTESIKKERHED (S1/S2)
    # =========================================================================
    d_slew_mm = 60.0
    r_bc_mm = 26.0                # 6x M3 boltcirkelradius i MB1/MB1R
    n_bolts_slew = 6
    a_s_m3_mm2 = 5.03             # M3 spændingstværsnit

    # Væltemoment ved MB1R (Y=-33) og ved bordplan (Y=-76, inkl. horisontal opbremsning)
    m_ot_slew_nm = t_j2_stat_nm + (m_payload_kg * a_max_ms2 * r_reach_m + m_arm_kg * a_max_ms2 * r_arm_com_m)
    f_bolt_slew_n = (m_ot_slew_nm * 1000.0) / (0.5 * n_bolts_slew * r_bc_mm)     # 14,50 N pr. bolt
    sigma_bolt_slew_mpa = f_bolt_slew_n / a_s_m3_mm2                             # 2,88 MPa
    sf_lc7_slew_m3 = mat["steel_rp02_mpa"] / sigma_bolt_slew_mpa                 # 71,1

    # Gennemstansning under M3-hoved i MB1R PLA+ (t_eff = 2,0 mm, Ø5,5 mm skruehoved)
    tau_mb1r_mpa = f_bolt_slew_n / (math.pi * 5.5 * 2.0)                         # 0,42 MPa
    sf_lc7_mb1r_shear = (mat["pla_z_mpa"] / math.sqrt(3.0)) / tau_mb1r_mpa       # 30,3

    # Væltesikkerhed (fritstående) med og uden S1/S2 udsvingbare støttefødder
    # MB1+MB2+MB3+MB4+B1/B2+J1+J2+elektronik: m_base = 0,550 kg
    m_base_kg = 0.550
    d_edge_no_feet_m = 0.049      # MB1 side-/bagkant fra J1-akse (R=49,0 mm)
    d_edge_feet_m = 0.085         # Udsvungne S1/S2 støttefødder fra J1-akse (85,0 mm)
    l_base_m = l_base_mm / 1000.0

    # Uden S1/S2 (statisk & dynamisk)
    m_stab_no_feet_nm = m_base_kg * g * d_edge_no_feet_m                         # 0,264 Nm
    m_ot_edge_no_stat_nm = (
        m_payload_kg * g * (r_reach_m - d_edge_no_feet_m)
        + m_arm_kg * g * (r_arm_com_m - d_edge_no_feet_m)
    )                                                                            # 0,540 Nm
    sf_lc7_tip_no_feet = m_stab_no_feet_nm / m_ot_edge_no_stat_nm                # 0,49 (VÆLTER)

    # Med S1/S2 udsvungne (statisk & dynamisk)
    m_stab_feet_nm = m_base_kg * g * d_edge_feet_m                               # 0,459 Nm
    m_ot_edge_feet_stat_nm = (
        m_payload_kg * g * (r_reach_m - d_edge_feet_m)
        + m_arm_kg * g * (r_arm_com_m - d_edge_feet_m)
    )                                                                            # 0,386 Nm
    m_ot_edge_feet_dyn_nm = (
        m_ot_edge_feet_stat_nm
        + m_payload_kg * a_max_ms2 * (r_reach_m - d_edge_feet_m)
        + m_arm_kg * a_max_ms2 * (r_arm_com_m - d_edge_feet_m)
        + (m_payload_kg + m_arm_kg) * a_max_ms2 * l_base_m
    )                                                                            # 0,748 Nm
    sf_lc7_tip_feet_stat = m_stab_feet_nm / m_ot_edge_feet_stat_nm               # 1,19 (STABIL)
    sf_lc7_tip_feet_dyn = m_stab_feet_nm / m_ot_edge_feet_dyn_nm                 # 0,61 (KRÆVER FIKSERING)

    # Fastspændt til bord / 20x20 V-Slot bundskinner (2x M4 T-møtrik ved bredde 98 mm)
    a_s_m4_mm2 = 8.78
    f_clamp_m4_n = m_ot_edge_feet_dyn_nm / 0.098                                 # 7,63 N total -> 3,82 N pr. bolt
    sigma_m4_base_mpa = (0.5 * f_clamp_m4_n) / a_s_m4_mm2                        # 0,43 MPa
    sf_lc7_base_clamp = mat["steel_rp02_mpa"] / sigma_m4_base_mpa                # > 400

    # =========================================================================
    # LED-MOMENTPROFIL LC1-LC4 FOR ALLE LED (J1..J6 + G1) — SF = 0,70*T_servo / T_krævet
    # =========================================================================
    eta_j = 0.90
    omega_stop = math.radians(120.0)                  # SSOT max_slew_budget_deg_per_s
    t_stop_s = 0.100                                  # bremsetid ved nødstop/kollision
    alpha_stop = omega_stop / t_stop_s                # 41,9 rad/s^2
    m_up_kg = m_arm_kg - m_fore_kg                    # M1/M2 + J3-servo (80 g)
    r_up_m = 0.045
    l_j2_tcp_m = l1_m + l_j3_tcp_m                    # 0,300 m (SSOT maks. udstrækning)
    r_fore_j2_m = l1_m + r_fore_com_m
    r_tool5_m = (l3_wrist_mm + 40.0) / 1000.0         # værktøjs-COM fra J5 (J6-flange + 40 mm)
    r_body5_m = 0.030
    sin_j5 = math.sin(math.radians(75.0))             # J5 workspace-grænse ±75 deg -> arm for J4-rulle
    e_roll_m = 0.020                                  # nyttelast-excentricitet fra J6-akse
    e_tool_m = 0.005                                  # værktøjs-excentricitet fra J6-akse
    t_fric_j1_nm = 0.05                               # antaget drejekrans-/kabelfriktion (0,5 kg*cm)
    r_roll_tcp_m = 0.050                              # alfa_rulle = a_max / 50 mm

    # (masse, gravitationsarm, inertiarm) pr. led — fuldt udstrakt horisontalt, J5 horisontal
    loads = {
        "J1": ([(m_up_kg, r_up_m), (m_fore_kg, r_fore_j2_m), (m_payload_kg, l_j2_tcp_m)], l_j2_tcp_m, 0.0),
        "J2": ([(m_up_kg, r_up_m), (m_fore_kg, r_fore_j2_m), (m_payload_kg, l_j2_tcp_m)], l_j2_tcp_m, 0.0),
        "J3": ([(m_fore_kg, r_fore_com_m), (m_payload_kg, l_j3_tcp_m)], l_j3_tcp_m, 0.0),
        "J4": ([(m_wrist_body_kg + m_tool_kg, sin_j5 * 0.045), (m_payload_kg, sin_j5 * l_j5_tcp_m)], sin_j5 * l_j5_tcp_m, 0.0),
        "J5": ([(m_wrist_body_kg, r_body5_m), (m_tool_kg, r_tool5_m), (m_payload_kg, l_j5_tcp_m)], l_j5_tcp_m, 0.0),
        "J6": ([(m_tool_kg, e_tool_m), (m_payload_kg, e_roll_m)], r_roll_tcp_m, 0.0),
    }
    servo_keys = {"J1": "j1_base_yaw", "J2": "j2_shoulder_pitch", "J3": "j3_elbow_pitch",
                  "J4": "j4_forearm_roll", "J5": "j5_wrist_pitch", "J6": "j6_tool_roll", "G1": "g1_gripper"}
    servo_nm = {j: servo_kgcm(k) * 0.0981 for j, k in servo_keys.items()}
    servo_nm_use = {j: util * v for j, v in servo_nm.items()}

    def joint_lc(j: str, elastic_nm: float = 0.0) -> list[float]:
        masses, l_tcp, _ = loads[j]
        t_g = 0.0 if j == "J1" else sum(m * g * r for m, r in masses)  # J1 har lodret akse: intet tyngdemoment
        i_tot = sum(m * r ** 2 for m, r in masses)                # inerti om leddet
        alpha = a_max_ms2 / l_tcp
        fric = t_fric_j1_nm if j == "J1" else 0.0
        lcs = []
        lcs.append((t_g - elastic_nm + fric))                                                   # LC1
        lcs.append(((t_g - elastic_nm + fric) + i_tot * alpha) / eta_j)                         # LC2
        lcs.append(((t_g * (g + a_max_ms2) / g - elastic_nm + fric) + i_tot * alpha) / eta_j)   # LC3
        lcs.append(((t_g - elastic_nm + fric) + i_tot * alpha_stop) / eta_j)                    # LC4
        return [max(x, 1e-6) for x in lcs]

    # LC1 er statisk (ingen virkningsgradsfaktor); G1 beregnes via klemmekraft
    t_req = {j: joint_lc(j, t_elastic_nm if j == "J2" else 0.0) for j in loads}
    t_req_j2_noel = joint_lc("J2", 0.0)
    f_eff_g1 = [m_payload_kg * g,
                m_payload_kg * math.hypot(g, a_max_ms2),
                m_payload_kg * (g + a_max_ms2),
                m_payload_kg * (g + alpha_stop * l_j2_tcp_m)]
    t_req["G1"] = [max((f / (2.0 * mu_jaw)) * 2.0 * (r_horn_mm / 1000.0) / eta_yoke, 1e-6) for f in f_eff_g1]
    sf_prof = {j: [servo_nm_use[j] / t for t in ts] for j, ts in t_req.items()}
    sf_prof_j2_noel = [servo_nm_use["J2"] / t for t in t_req_j2_noel]
    sf_min_joint = {j: min(v) for j, v in sf_prof.items()}
    # MG92B ved 5,0 V (3,1 kg*cm) i stedet for 6,0 V (3,5): SF skalerer lineært med servomomentet
    mg92b_5v = float(basis.get("mg92b_stall_torque_kg_cm_5v", 3.1))
    sf_min_5v = {j: sf_min_joint[j] * mg92b_5v / servo_kgcm(k)
                 for j, k in (("J4", "j4_forearm_roll"), ("J5", "j5_wrist_pitch"))}
    print(f"  MG92B @ 5,0 V ({mg92b_5v} kg*cm): min SF J4={sf_min_5v['J4']:.2f}, J5={sf_min_5v['J5']:.2f}"
          f" (krav {sf_min:.2f}; 6,0 V forsyning kræves for fuld margin)")
    prof_ok = all(v >= sf_min for v in sf_min_joint.values())

    # Maks. nyttelast (g) pr. led der giver SF = sf_min i hver LC (kun led med lineær payload-afhængighed)
    def max_payload_g(j: str) -> list[float]:
        out = []
        for lc in range(4):
            lo, hi = 0.0, 0.5
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                saved = m_payload_kg
                masses, l_tcp, z = loads[j]
                new_masses = [(mid if abs(m - saved) < 1e-12 else m, r) for m, r in masses]
                loads[j] = (new_masses, l_tcp, z)
                ts = joint_lc(j, t_elastic_nm if j == "J2" else 0.0)
                loads[j] = (masses, l_tcp, z)
                if servo_nm_use[j] / ts[lc] >= sf_min:
                    lo = mid
                else:
                    hi = mid
            out.append(lo * 1000.0)
        return out
    pay_max_g = {j: max_payload_g(j) for j in ("J4", "J5")}

    # =========================================================================
    # 4. SKRIV values.tex (RENE VÆRDIER UDEN ENHEDER — DANSK KOMMA)
    # =========================================================================
    macros: list[tuple[str, str]] = [
        # SSOT-geometri & driftsgrundlag
        ("valLbase", dk(l_base_mm, 1)),
        ("valLone", dk(l1_mm, 1)),
        ("valLtwoDx", dk(abs(l2_dx_mm), 1)),
        ("valLtwoDy", dk(l2_dy_mm, 1)),
        ("valLtwoRoll", dk(l2_roll_mm, 1)),
        ("valLthree", dk(l3_wrist_mm, 1)),
        ("valLtool", dk(l_tool_mm, 1)),
        ("valLjthreeTcp", dk(l_j3_tcp_x_mm, 1)),
        ("valRreach", dk(r_reach_mm, 0)),
        ("valRmaxSsot", dk(r_max_ssot_mm, 0)),
        ("valRarmCom", dk(r_arm_com_mm, 1)),
        ("valPayloadG", dk(m_payload_kg * 1000.0, 0)),
        ("valNomPayloadG", dk(m_nom_kg * 1000.0, 0)),
        ("valArmMassG", dk(m_arm_kg * 1000.0, 0)),
        ("valAmax", dk(a_max_ms2, 1)),
        # Materialer & servoer
        ("valPetgXY", dk(mat["petg_xy_mpa"], 0)),
        ("valPetgZ", dk(mat["petg_z_mpa"], 0)),
        ("valPetgE", dk(mat["petg_e_mpa"] / 1000.0, 1)),
        ("valPlaXY", dk(mat["pla_xy_mpa"], 0)),
        ("valPlaZ", dk(mat["pla_z_mpa"], 0)),
        ("valPlaE", dk(mat["pla_e_mpa"] / 1000.0, 1)),
        ("valSteelRp", dk(mat["steel_rp02_mpa"], 0)),
        ("valSteelTau", dk(mat["steel_tau_mpa"], 1)),
        ("valTdsKgcm", dk(t_ds3218_kgcm, 0)),
        ("valTdsNm", dk(t_ds3218_nm, 3)),
        ("valTdsSeventyNm", dk(t_ds3218_70_nm, 3)),
        ("valTmgKgcm", dk(t_mg996r_kgcm, 1)),
        ("valTmgNm", dk(t_mg996r_nm, 3)),
        ("valTmgSixvNm", dk(t_mg996r_6v_nm, 3)),
        ("valTmgSeventyNm", dk(t_mg996r_70_nm, 3)),
        ("valTsgKgcm", dk(t_mg90s_kgcm, 1)),
        ("valTsgNm", dk(t_mg90s_nm, 4)),
        ("valTelasticKgcm", dk(t_elastic_kgcm, 2)),
        ("valTelasticNm", dk(t_elastic_nm, 3)),
        # LC1: M1/M2 overarms-links
        ("valHlink", dk(h_link_mm, 1)),
        ("valTmOne", dk(t_m1_mm, 1)),
        ("valTmTwoNom", dk(t_m2_nom_mm, 1)),
        ("valTmTwoNet", dk(t_m2_net_mm, 1)),
        ("valWmTwoNet", dk(w_m2_net_mm3, 1)),
        ("valWmTotNet", dk(w_m1m2_tot_mm3, 0)),
        ("valWtmTwo", dk(wt_m2_net_mm3, 1)),
        ("valFjthreeDs", dk(f_j3_stall_ds_n, 2)),
        ("valSigmaBmTwoDs", dk(sigma_b_m2_ds, 2)),
        ("valTauTmTwoDs", dk(tau_t_m2_ds, 2)),
        ("valSigmaVmArmDyn", dk(sigma_vm_m2_dyn, 2)),
        ("valSfArmDyn", dk(sf_lc1_dyn, 1)),
        ("valSigmaVmArmDs", dk(sigma_vm_m2_ds, 2)),
        ("valSfArmDs", dk(sf_lc1_ds, 2)),
        # LC2: Hybride lejer & B1 Ø4,90 tap
        ("valDtrun", dk(d_trun_mm, 1)),
        ("valAtrun", dk(a_trun_mm, 2)),
        ("valAtrunArea", dk(a_trun_mm2, 2)),
        ("valWtrun", dk(w_trun_mm3, 2)),
        ("valFrJtwoDyn", dk(f_r_j2_dyn_n, 2)),
        ("valFrJtwoDs", dk(f_r_j2_ds_n, 2)),
        ("valFrSixSevenDs", dk(fr_6704_ds_n, 2)),
        ("valFrSixTwoDs", dk(fr_625_ds_n, 2)),
        ("valSigmaVmTrunDyn", dk(sigma_vm_trun_dyn, 2)),
        ("valSfTrunDyn", dk(sf_lc2_trun_dyn, 1)),
        ("valSigmaVmTrunDs", dk(sigma_vm_trun_ds, 2)),
        ("valSfTrunDs", dk(sf_lc2_trun_ds, 2)),
        ("valSzeroSixSeven", dk(s0_6704_ds, 1)),
        ("valSzeroSixTwo", dk(s0_625_ds, 1)),
        ("valLtenSixSevenBill", dk(l10h_6704 / 1.0e9, 2)),
        ("valLtenSixTwoBill", dk(l10h_625 / 1.0e9, 2)),
        ("valPsixSevenDyn", dk(p_6704_dyn_n, 2)),
        ("valPsixTwoDyn", dk(p_625_dyn_n, 2)),
        # LC3: J2 Skulderservo DS3218 vs. MG996R
        ("valAlphaJtwo", dk(alpha_j2_rads2, 1)),
        ("valTjtwoArmG", dk(t_j2_arm_g_nm, 3)),
        ("valTjtwoPayG", dk(t_j2_pay_g_nm, 3)),
        ("valTjtwoStat", dk(t_j2_stat_nm, 3)),
        ("valTjtwoAcc", dk(t_j2_acc_nm, 3)),
        ("valTjtwoDyn", dk(t_j2_dyn_nm, 3)),
        ("valTjtwoDynEl", dk(t_j2_dyn_el_nm, 3)),
        ("valTjtwoNomDyn", dk(t_j2_nom_dyn_nm, 3)),
        ("valSfDsStat", dk(sf_lc3_ds_stat, 2)),
        ("valSfDsDynStall", dk(sf_lc3_ds_dyn_stall, 2)),
        ("valSfDsDynSeventy", dk(sf_lc3_ds_dyn_70, 2)),
        ("valSfDsElStall", dk(sf_lc3_ds_dyn_el_stall, 2)),
        ("valSfDsElSeventy", dk(sf_lc3_ds_dyn_el_70, 2)),
        ("valSfMgStat", dk(sf_lc3_mg_stat, 2)),
        ("valSfMgDynStall", dk(sf_lc3_mg_dyn_stall, 2)),
        ("valSfMgDynSeventy", dk(sf_lc3_mg_dyn_70, 2)),
        ("valSfMgNomStall", dk(sf_lc3_mg_nom_stall, 2)),
        ("valSfMgNomSeventy", dk(sf_lc3_mg_nom_70, 2)),
        # pgfplots-koordinater til LC3-diagram (punktum-decimal)
        ("plotTjtwoStat", dot(t_j2_stat_nm, 3)),
        ("plotTjtwoDyn", dot(t_j2_dyn_nm, 3)),
        ("plotTmg", dot(t_mg996r_nm, 3)),
        ("plotTdsSeventy", dot(t_ds3218_70_nm, 3)),
        ("plotTds", dot(t_ds3218_nm, 3)),
        # LC4: J3 Albueservo MG996R & F1/F2
        ("valAlphaJthree", dk(alpha_j3_rads2, 1)),
        ("valTjthreeStat", dk(t_j3_stat_nm, 3)),
        ("valTjthreeDyn", dk(t_j3_dyn_nm, 3)),
        ("valTjthreeNomDyn", dk(t_j3_nom_dyn_nm, 3)),
        ("valSfJthreeStat", dk(sf_lc4_mg_stat, 2)),
        ("valSfJthreeDynFivev", dk(sf_lc4_mg_dyn_5v, 2)),
        ("valSfJthreeDynSixv", dk(sf_lc4_mg_dyn_6v, 2)),
        ("valSfJthreeNom", dk(sf_lc4_mg_nom, 2)),
        ("valWfNet", dk(w_f_net_mm3, 0)),
        ("valSigmaFmg", dk(sigma_f_mg_mpa, 2)),
        ("valSfFxy", dk(sf_lc4_f_xy, 1)),
        ("valSfFz", dk(sf_lc4_f_z, 1)),
        # LC5: J4/J5/J6 Size-S Rinnegan & J6_QUICK_CHANGE bajonet
        ("valDjfour", dk(d_j4_mm, 0)),
        ("valDjfive", dk(d_j5_j6_mm, 0)),
        ("valDspigot", dk(d_spigot_mm, 1)),
        ("valDqcRoot", dk(d_qc_root_mm, 1)),
        ("valDconduit", dk(d_conduit_mm, 1)),
        ("valWingSpan", dk(wing_span_mm, 1)),
        ("valWqcNeck", dk(w_qc_neck_mm3, 1)),
        ("valFtcpDyn", dk(f_tcp_dyn_n, 2)),
        ("valMbQc", dk(mb_qc_nmm, 1)),
        ("valSigmaVmQc", dk(sigma_vm_qc, 2)),
        ("valSfQcNeck", dk(sf_lc5_qc_neck_z, 1)),
        ("valFwing", dk(f_wing_n, 2)),
        ("valSigmaVmWing", dk(sigma_vm_wing, 2)),
        ("valSfWing", dk(sf_lc5_wing_z, 2)),
        ("valFlock", dk(f_lock_n, 2)),
        ("valTauMthreeLock", dk(tau_m3_lock_mpa, 2)),
        ("valSfMthreeLock", dk(sf_lc5_m3_lock, 1)),
        ("valTjfiveFifty", dk(t_j5_stat_50g_nm, 3)),
        # LC6: G1..G4 Scotch-Yoke parallelgriber
        ("valStrokeTot", dk(stroke_tot_mm, 1)),
        ("valRhorn", dk(r_horn_mm, 2)),
        ("valFpinGrip", dk(f_pin_mg90s_n, 2)),
        ("valFclamp", dk(f_clamp_n, 2)),
        ("valFpayDyn", dk(f_pay_dyn_n, 2)),
        ("valFgripHold", dk(f_grip_hold_n, 2)),
        ("valSfGripHold", dk(sf_lc6_hold, 2)),
        ("valWjaw", dk(w_jaw_mm3, 2)),
        ("valSigmaJaw", dk(sigma_jaw_mpa, 2)),
        ("valSfJawXY", dk(sf_lc6_jaw_xy, 2)),
        ("valTauPin", dk(tau_pin_mpa, 2)),
        ("valSfPin", dk(sf_lc6_pin, 1)),
        ("valPslot", dk(p_slot_mpa, 2)),
        ("valSfSlot", dk(sf_lc6_slot, 1)),
        # LC7: MB1 base + MB1R Ø60 mm drejekrans & væltesikkerhed
        ("valDslew", dk(d_slew_mm, 0)),
        ("valRbcSlew", dk(r_bc_mm, 1)),
        ("valMotSlew", dk(m_ot_slew_nm, 3)),
        ("valFboltSlew", dk(f_bolt_slew_n, 2)),
        ("valSigmaBoltSlew", dk(sigma_bolt_slew_mpa, 2)),
        ("valSfSlewMthree", dk(sf_lc7_slew_m3, 1)),
        ("valTauMbOneR", dk(tau_mb1r_mpa, 2)),
        ("valSfMbOneR", dk(sf_lc7_mb1r_shear, 1)),
        ("valMbaseG", dk(m_base_kg * 1000.0, 0)),
        ("valMstabNoFeet", dk(m_stab_no_feet_nm, 3)),
        ("valMotNoFeet", dk(m_ot_edge_no_stat_nm, 3)),
        ("valSfTipNoFeet", dk(sf_lc7_tip_no_feet, 2)),
        ("valMstabFeet", dk(m_stab_feet_nm, 3)),
        ("valMotFeetStat", dk(m_ot_edge_feet_stat_nm, 3)),
        ("valMotFeetDyn", dk(m_ot_edge_feet_dyn_nm, 3)),
        ("valSfTipFeetStat", dk(sf_lc7_tip_feet_stat, 2)),
        ("valSfTipFeetDyn", dk(sf_lc7_tip_feet_dyn, 2)),
        ("valFclampBase", dk(f_clamp_m4_n, 2)),
        ("valSfBaseClamp", dk(sf_lc7_base_clamp, 0)),
    ]

    jn = {"J1": "Jone", "J2": "Jtwo", "J3": "Jthree", "J4": "Jfour", "J5": "Jfive", "J6": "Jsix", "G1": "Gone"}
    lcn = ["One", "Two", "Three", "Four"]
    for j in servo_keys:
        macros.append((f"valProfServoKg{jn[j]}", dk(servo_nm[j] / 0.0981, 1)))
        macros.append((f"valProfServoSeventy{jn[j]}", dk(servo_nm_use[j], 3)))
        macros.append((f"valProfSfMin{jn[j]}", dk(sf_min_joint[j], 2)))
        macros.append((f"valProfStatus{jn[j]}", r"\passbadge" if sf_min_joint[j] >= sf_min else r"\failbadge"))
        for k, lcname in enumerate(lcn):
            macros.append((f"valProfT{jn[j]}Lc{lcname}", dk(t_req[j][k], 3)))
            macros.append((f"valProfSf{jn[j]}Lc{lcname}", dk(sf_prof[j][k], 2)))
    macros += [
        ("valProfSfMinReq", dk(sf_min, 2)),
        ("valProfSfMinJfourVfive", dk(sf_min_5v["J4"], 2)),
        ("valProfSfMinJfiveVfive", dk(sf_min_5v["J5"], 2)),
        ("valMgBstallFiveV", dk(mg92b_5v, 1)),
        ("valProfUtil", dk(util * 100.0, 0)),
        ("valProfToolG", dk(m_tool_kg * 1000.0, 0)),
        ("valProfWristBodyG", dk(m_wrist_body_kg * 1000.0, 1)),
        ("valProfJtwoNoElLcFour", dk(sf_prof_j2_noel[3], 2)),
        ("valProfJtwoNoElLcThree", dk(sf_prof_j2_noel[2], 2)),
        ("valProfPayMaxJfiveLcOne", dk(pay_max_g["J5"][0], 0)),
        ("valProfPayMaxJfiveLcThree", dk(pay_max_g["J5"][2], 0)),
        ("valProfPayMaxJfourLcOne", dk(pay_max_g["J4"][0], 0)),
        ("valProfPayMaxJfourLcThree", dk(pay_max_g["J4"][2], 0)),
        ("valFboltAxialCap", dk(f_bolt_axial_cap_n, 0)),
        ("valRpBolt", dk(rp_bolt_88_mpa, 0)),
    ]

    lines = [
        "% =============================================================================",
        "% AUTO-GENERERET AF calc_strength.py FRA ../_generator/robot_params.yaml",
        "% REDIGÉR IKKE MANUELT — KØR `uv run --with pyyaml python3 calc_strength.py`!",
        "% =============================================================================",
    ]
    for name, value in macros:
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")

    VALUES_TEX_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Udskriv kompakt verifikationsoversigt til terminal
    print("=" * 80)
    print("AAMS Pakke 1: 6-DOF Rinnegan Robotarm (Rev I) — Styrkeberegning Verificeret")
    print("=" * 80)
    print(
        f"SSOT: L_base={l_base_mm} mm, L1={l1_mm} mm, L2=({l2_dx_mm}, +{l2_dy_mm}) mm, "
        f"L3={l3_wrist_mm} mm, L_tool={l_tool_mm} mm | R_reach={r_reach_mm} mm"
    )
    print(
        f"Last: m_payload={m_payload_kg*1000:.0f} g, m_arm={m_arm_kg*1000:.0f} g, "
        f"a_max={a_max_ms2} m/s^2"
    )
    print("-" * 80)
    print(
        f"LC1 (M1/M2 PETG nettosnit): dyn={sigma_vm_m2_dyn:.2f} MPa (SF={sf_lc1_dyn:.1f}) | "
        f"DS3218 stall={sigma_vm_m2_ds:.2f} MPa (SF={sf_lc1_ds:.2f})"
    )
    print(
        f"LC2 (6704ZZ/625ZZ & M5x12 8.8 stålbolt): bolt dyn SF={sf_lc2_trun_dyn:.1f}, "
        f"DS3218 stall={sigma_vm_trun_ds:.2f} MPa (SF={sf_lc2_trun_ds:.2f}) | "
        f"6704ZZ S0={s0_6704_ds:.1f}, L10h={l10h_6704/1e9:.2f}e9 h | "
        f"625ZZ S0={s0_625_ds:.1f}, L10h={l10h_625/1e9:.2f}e9 h"
    )
    print(
        f"LC3 (J2 DS3218 vs MG996R @ 50 g): T_stat={t_j2_stat_nm:.3f} Nm, T_dyn={t_j2_dyn_nm:.3f} Nm | "
        f"DS3218 stat={sf_lc3_ds_stat:.2f}, dyn stall={sf_lc3_ds_dyn_stall:.2f}, 70%={sf_lc3_ds_dyn_70:.2f} "
        f"(m. elastik: 70%={sf_lc3_ds_dyn_el_70:.2f}) | "
        f"MG996R dyn stall={sf_lc3_mg_dyn_stall:.2f} (50 g m. elastik: {sf_lc3_mg_nom_stall:.2f} / 70%={sf_lc3_mg_nom_70:.2f})"
    )
    print(
        f"LC4 (J3 DS3218 & F1/F2 L-offset): T_stat={t_j3_stat_nm:.3f} Nm (SF_stall={sf_lc4_mg_stat:.2f}), "
        f"T_dyn={t_j3_dyn_nm:.3f} Nm (stall={sf_lc4_mg_dyn_5v:.2f}, 70%={sf_lc4_mg_dyn_6v:.2f}, 50g={sf_lc4_mg_nom:.2f}) | "
        f"F1/F2 PLA+ sigma={sigma_f_mg_mpa:.2f} MPa (SF_XY={sf_lc4_f_xy:.1f}, SF_Z={sf_lc4_f_z:.1f})"
    )
    print(
        f"LC5 (J4..J6 & J6_QUICK_CHANGE): neck={sigma_vm_qc:.2f} MPa (SF_Z={sf_lc5_qc_neck_z:.1f}) | "
        f"2x vinger={sigma_vm_wing:.2f} MPa (SF_Z={sf_lc5_wing_z:.2f}) | "
        f"M3x10 sikring={tau_m3_lock_mpa:.2f} MPa (SF={sf_lc5_m3_lock:.1f})"
    )
    print(
        f"LC6 (G1..G4 Scotch-Yoke MG90S): F_klem={f_clamp_n:.2f} N, greb SF={sf_lc6_hold:.2f} | "
        f"kæbe={sigma_jaw_mpa:.2f} MPa (SF_XY={sf_lc6_jaw_xy:.2f}) | "
        f"stift SF={sf_lc6_pin:.1f} | slids SF={sf_lc6_slot:.1f}"
    )
    print(
        f"LC7 (MB1/MB1R Ø60 6xM3 & S1/S2): 6xM3 SF={sf_lc7_slew_m3:.1f}, MB1R shear SF={sf_lc7_mb1r_shear:.1f} | "
        f"vælt u/fødder={sf_lc7_tip_no_feet:.2f} | m/S1+S2 stat={sf_lc7_tip_feet_stat:.2f}, "
        f"dyn={sf_lc7_tip_feet_dyn:.2f} | 2xM4 bordspænding SF={sf_lc7_base_clamp:.0f}"
    )
    print("-" * 80)
    print(f"LED-MOMENTPROFIL (SF = {util:.2f}*T_servo/T_krævet, krav >= {sf_min:.2f}; nyttelast {m_payload_kg*1000:.0f} g, værktøj {m_tool_kg*1000:.0f} g)")
    for j in servo_keys:
        row = "  ".join(f"LC{k+1}: T={t_req[j][k]:.3f} SF={sf_prof[j][k]:.2f}" for k in range(4))
        print(f"  {j}: 0,7*T_servo={servo_nm_use[j]:.3f} Nm | {row} | min SF={sf_min_joint[j]:.2f} {'OK' if sf_min_joint[j] >= sf_min else 'FEJL'}")
    for j in servo_keys:
        req = max(sf_min * t / util / 0.0981 for t in t_req[j])
        print(f"  {j}: krævet stall-moment for SF>={sf_min:.2f} @ {util*100:.0f} %: {req:.2f} kg*cm (valgt {servo_nm[j]/0.0981:.1f})")
    print(f"  J2 uden elastik: LC3 SF={sf_prof_j2_noel[2]:.2f}, LC4 SF={sf_prof_j2_noel[3]:.2f}")
    print(f"  Maks. nyttelast for SF>={sf_min:.2f}: J5 LC1/LC3 = {pay_max_g['J5'][0]:.0f}/{pay_max_g['J5'][2]:.0f} g, J4 LC1/LC3 = {pay_max_g['J4'][0]:.0f}/{pay_max_g['J4'][2]:.0f} g")
    print(f"  M5x12 8.8 bolt: SF_dyn={sf_lc2_trun_dyn:.0f}, SF_DS3218-stall={sf_lc2_trun_ds:.0f}")
    print("=" * 80)
    print(f"[OK] Skrev {len(macros)} makroer til {VALUES_TEX_PATH}")
    if not prof_ok:
        bad = ", ".join(f"{j} (SF={v:.2f})" for j, v in sf_min_joint.items() if v < sf_min)
        print(f"[FEJL] SF < {sf_min:.2f} ved {util*100:.0f} % servokapacitet: {bad}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
