#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: Modulært Kæde-Transportbånd (Rev L1)
SSOT-forankret Styrke- og Dimensioneringsberegning (calc_strength.py)
==============================================================================
Indlæser samtlige geometriske og kinematiske nøgleparametre direkte fra:
    ../_generator/conveyor_params.yaml

Beregner 6 dimensionerende lasttilfælde for både:
  - Normal drift: 1,0 kg nyttelast + 0,5 m/s² acceleration, glidefriktion mu = 0,25
  - Blokeringslast (F_stall): NEMA 17 (17HS4401) holdemoment T_hold = 0,40 Nm

Genererer `values.tex` med rene LaTeX-makroer (dansk komma til tekst/tabeller
samt punktum-koordinater til pgfplots) så `styrkeberegning.tex` indeholder
0 håndskrevne beregningsresultater.
==============================================================================
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PARAMS_PATH = HERE.parent / "_generator" / "conveyor_params.yaml"
VALUES_TEX_PATH = HERE / "values.tex"


def dk(val: float, decimals: int = 2) -> str:
    """Formaterer flydende tal med dansk decimalkomma og tusindtals-mellemrum."""
    if decimals == 0:
        s = f"{val:,.0f}"
        return s.replace(",", r"\,")
    s = f"{val:,.{decimals}f}"
    # Byt engelsk tusindtalskomma til smalt mellemrum og punktum til dansk komma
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
    # 1. SSOT-PARAMETRE FRA conveyor_params.yaml
    # =========================================================================
    kin = ssot["kinematics_and_dimensions"]
    vers = ssot["versions"]

    pitch_mm = float(kin["chain_pitch_mm"])                # 15,0 mm
    z_teeth = int(kin["sprocket_teeth_count"])             # 12
    belt_width_mm = float(kin["belt_width_mm"])            # 48,0 mm
    feed_per_rev_mm = float(kin["sprocket_feed_per_rev_mm"])  # 180,0 mm/omdr.

    # Eksakt polygon-delediameter: D_poly = p / sin(pi / Z)
    d_poly_mm = pitch_mm / math.sin(math.pi / z_teeth)     # 57,9555 mm
    r_poly_mm = 0.5 * d_poly_mm                            # 28,9778 mm
    r_poly_m = r_poly_mm / 1000.0

    # Varianter (300 / 450 / 600 mm)
    variants = {
        "300": vers["version_s_300mm_compact"],
        "450": vers["version_m_450mm_cell_standard"],
        "600": vers["version_l_600mm_inline_factory"],
    }

    # Støttebens-spændvidde: for 300 mm er benene ved X = 35 og 205 mm -> 170 mm.
    # Ved 450 mm (+150 mm midtermodul) -> 320 mm; ved 600 mm (+300 mm) -> 470 mm.
    leg_x = kin["support_leg_x_mm"]
    base_leg_span_mm = float(leg_x[1]) - float(leg_x[0])   # 170,0 mm

    # =========================================================================
    # 2. MATERIALEDATA (KONSERVATIVE FDM- OG COTS-VÆRDIER)
    # =========================================================================
    # Konservative regningsmæssige flyde-/brudspændinger (inkl. FDM printvariation)
    mat = {
        "pla_xy_mpa": 35.0,       # PLA+ i XY-printplan (træk/bøjning)
        "pla_z_mpa": 18.0,        # PLA+ tværs over Z-laggrænser (interlaminær)
        "petg_xy_mpa": 32.0,      # PETG i XY-printplan
        "petg_z_mpa": 20.0,       # PETG tværs over Z-laggrænser
        "steel_rp02_mpa": 205.0,  # AISI 304 (1.4301) flydespænding Rp0,2
        "steel_tau_mpa": 205.0 / math.sqrt(3.0),  # ~118,4 MPa (von Mises forskydning)
        "steel_e_gpa": 193.0,     # AISI 304 elasticitetsmodul
        "al_e_gpa": 69.0,         # Al 6063-T5 (2020 V-Slot) elasticitetsmodul
        "al_rp02_mpa": 145.0,     # Al 6063-T5 flydespænding Rp0,2
        "vslot_i_mm4": 7000.0,    # 2020 V-Slot inertimoment pr. profil (mm^4)
        "vslot_w_mm3": 700.0,     # 2020 V-Slot modstandsmoment pr. profil (I / 10 mm)
    }

    # =========================================================================
    # 3. DRIFTS- OG MOTORPARAMETRE
    # =========================================================================
    g = 9.81                      # m/s^2
    m_payload_kg = 1.00           # Dimensionerende nyttelast (kg)
    a_belt_ms2 = 0.50             # Lineær båndacceleration (m/s^2)
    mu_slide = 0.25               # Konservativ glidefriktion PLA+/PETG mod glideskinne
    eta_mech = 0.85               # Mekanisk virkningsgrad (lejer + kædeindgreb + polygon)

    # NEMA 17 (17HS4401) specifikationer
    t_hold_nm = 0.40              # Holdemoment / blokeringsmoment (Nm)
    t_dyn_nm = 0.28               # Dynamisk driftmoment @ 60 RPM (Nm)
    n_rpm = 60.0                  # Nominel akselhastighed (o/min)
    v_belt_ms = (feed_per_rev_mm / 1000.0) * (n_rpm / 60.0)  # 0,18 m/s

    # Masse pr. kædeled (CONV_06 PETG ~2,42 g + Ø2,0x45,0 mm AISI 304 stift ~1,12 g)
    pin_d_mm = 2.0
    pin_len_mm = 45.0
    m_pin_kg = (math.pi * (0.5 * pin_d_mm) ** 2 * pin_len_mm) * 7.9e-6  # ~0,00112 kg
    m_link_plastic_kg = 0.00242
    m_link_total_kg = m_pin_kg + m_link_plastic_kg                       # ~0,00354 kg

    # Blokerings-trækkraft ved drivhjulets polygonradius
    f_stall_n = t_hold_nm / r_poly_m  # 13,80 N

    # =========================================================================
    # LASTTILFÆLDE 1: DRIVMOMENT & TRÆKKRAFT (300 / 450 / 600 mm)
    # =========================================================================
    lc1: dict[str, dict[str, float]] = {}
    for key, vdata in variants.items():
        l_belt = float(vdata["overall_belt_length_mm"])
        c_dist = float(vdata["shaft_center_distance_mm"])
        n_links = int(vdata["chain_links_count"])
        l_loop = float(vdata["chain_total_loop_length_mm"])
        l_vslot = float(vdata["vslot_2020_length_mm"])
        n_mid = int(vdata["modular_mid_150mm_segments"])

        m_chain = n_links * m_link_total_kg
        # Øvre løb glider på glideskinnen (længde C ud af samlet kædelængde L_loop)
        m_chain_upper = m_chain * (c_dist / l_loop)

        f_fric = mu_slide * (m_payload_kg + m_chain_upper) * g
        f_acc = (m_payload_kg + m_chain) * a_belt_ms2
        f_op = (f_fric + f_acc) / eta_mech
        t_op = f_op * r_poly_m

        sf_dyn = t_dyn_nm / t_op
        sf_hold = t_hold_nm / t_op

        lc1[key] = {
            "l_belt": l_belt,
            "c_dist": c_dist,
            "n_links": n_links,
            "l_loop": l_loop,
            "l_vslot": l_vslot,
            "l_span": base_leg_span_mm + 150.0 * n_mid,
            "m_chain": m_chain,
            "m_chain_upper": m_chain_upper,
            "f_fric": f_fric,
            "f_acc": f_acc,
            "f_op": f_op,
            "t_op": t_op,
            "sf_dyn": sf_dyn,
            "sf_hold": sf_hold,
        }

    # Dimensionerende normal drift = 600 mm (højeste kædevægt)
    f_op_max_n = lc1["600"]["f_op"]
    t_op_max_nm = lc1["600"]["t_op"]

    # =========================================================================
    # LASTTILFÆLDE 2: KÆDELED (CONV_06) & Ø2,0 mm RUSTFRI STIFT
    # =========================================================================
    # CAD-verificeret geometri (Rev L — generate_conveyor_300mm_occt_cad.py):
    # - 3-øje siden (x = -7,5 mm) er dimensionerende: 3 øjer a bredde b = 6,2 mm,
    #   ydre Ø6,06 mm (R=3,03 mm -> 1,85 mm øjevæg!), friløbshul Ø2,36 mm (r=1,18 mm).
    # - 4-øje siden (x = +7,5 mm): 4 øjer a bredde 5,8 mm (større areal) + 0,80 mm blind endestop.
    n_eyelets_gov = 3
    b_eyelet_mm = 6.2
    d_eyelet_outer_mm = 6.06
    d_eyelet_bore_mm = 2.36

    # (2a) Hulfladetryk på 3 øjer (projiceret areal = n * b * d_pin)
    a_bearing_link_mm2 = n_eyelets_gov * b_eyelet_mm * pin_d_mm  # 37,20 mm^2
    p_bear_op_mpa = f_op_max_n / a_bearing_link_mm2
    p_bear_stall_mpa = f_stall_n / a_bearing_link_mm2
    sf_link_bear_op = mat["petg_xy_mpa"] / p_bear_op_mpa
    sf_link_bear_stall = mat["petg_xy_mpa"] / p_bear_stall_mpa

    # (2b) Træk i øjevæg (nettotværsnit = n * b * (D_outer - d_bore))
    t_wall_eyelet_mm = 0.5 * (d_eyelet_outer_mm - d_eyelet_bore_mm)  # 1,85 mm pr. side (yderøje Ø1,95: 2,055 mm)
    a_net_link_mm2 = n_eyelets_gov * b_eyelet_mm * (d_eyelet_outer_mm - d_eyelet_bore_mm)  # 68,82 mm^2
    # Spændingskoncentrationsfaktor K_t = 2,2 for bolt/stift i øje (konservativt for plast)
    kt_eyelet = 2.2
    sigma_link_nom_stall = f_stall_n / a_net_link_mm2
    sigma_link_peak_stall = kt_eyelet * sigma_link_nom_stall
    sigma_link_peak_op = kt_eyelet * (f_op_max_n / a_net_link_mm2)
    # Kædeled printes liggende på byggepladen i PETG -> træk i X ligger i XY-planet (32 MPa)
    sf_link_tens_op = mat["petg_xy_mpa"] / sigma_link_peak_op
    sf_link_tens_stall = mat["petg_xy_mpa"] / sigma_link_peak_stall

    # (2c) Forskydning i Ø2,0 mm AISI 304 stift
    # 3 indre øjer mellem 4 ydre øjer giver 6 forskydningssnit (dobbelt-forskydning x 3).
    # Vi beregner både konservativ dobbelt-forskydning (n_shear = 2, hvis kun 1 øje bærer)
    # og nominel 6-snits fordeling (n_shear = 6).
    a_pin_mm2 = math.pi * (0.5 * pin_d_mm) ** 2  # 3,1416 mm^2
    tau_pin_2_stall_mpa = f_stall_n / (2.0 * a_pin_mm2)
    tau_pin_6_stall_mpa = f_stall_n / (6.0 * a_pin_mm2)
    sf_pin_2_stall = mat["steel_tau_mpa"] / tau_pin_2_stall_mpa
    sf_pin_6_stall = mat["steel_tau_mpa"] / tau_pin_6_stall_mpa

    # =========================================================================
    # LASTTILFÆLDE 3: 12T DRIVHJUL (CONV_04 I PETG) & 2x DIN 916 M3x8 PINOLER
    # =========================================================================
    # CAD-verificeret tandgeometri:
    # - Dual-track ved Y = +-9,4 mm: 2 tænder i indgreb parallelt.
    # - Hver tand: bredde b_tooth = 7,2 mm, tangentiel rodtykkelse t_tooth = 4,4 mm,
    #   tandhøjde fra fælgring (R=25,0 mm) til indgrebspunkt (R_poly=28,98 mm): h_load = 3,98 mm
    #   (fuld tandtop R=30,0 mm -> h_max = 5,0 mm bruges som ekstra konservativ arm!).
    b_tooth_single_mm = 7.2
    b_tooth_dual_mm = 2.0 * b_tooth_single_mm  # 14,4 mm
    t_tooth_mm = 4.4
    h_tooth_max_mm = 5.0                       # Konservativ last ved tandspids (R=30,0 mm)
    m_mod_mm = d_poly_mm / z_teeth             # Ækvivalent modul m = 4,83 mm
    # Lewis-formfaktor for rektangulær/trapez tand: Y = t^2 / (6 * m * h)
    y_lewis = (t_tooth_mm ** 2) / (6.0 * m_mod_mm * h_tooth_max_mm)  # 0,1336

    # Tandbøjningsspænding (Lewis): sigma_b = F_t / (b * m * Y) = 6 * F_t * h / (b * t^2)
    # 1) Dual-track (begge tandspor bærer, 1 tandpar i indgreb)
    sigma_tooth_dual_op = (6.0 * f_op_max_n * h_tooth_max_mm) / (b_tooth_dual_mm * t_tooth_mm ** 2)
    sigma_tooth_dual_stall = (6.0 * f_stall_n * h_tooth_max_mm) / (b_tooth_dual_mm * t_tooth_mm ** 2)
    # 2) Konservativ single-track (hvis produktionstolerance lægger 100% last på 1 spor)
    sigma_tooth_single_stall = (6.0 * f_stall_n * h_tooth_max_mm) / (b_tooth_single_mm * t_tooth_mm ** 2)

    # Drivhjul printes stående på akse Y -> tandbøjning ligger i XY-printplanet (PETG XY = 32 MPa)
    sf_tooth_dual_op = mat["petg_xy_mpa"] / sigma_tooth_dual_op
    sf_tooth_dual_stall = mat["petg_xy_mpa"] / sigma_tooth_dual_stall
    sf_tooth_single_stall = mat["petg_xy_mpa"] / sigma_tooth_single_stall

    # Overførbart moment gennem 2x DIN 916 M3x8 pinolskruer (skålspids mod Ø8,0 mm stålaksel)
    # Konservativt tilspændingsmoment i PETG-indstøbt M3-møtrik: T_tight = 0,50 Nm
    # Aksial klemkraft: F_a = T_tight / (K * d) med K = 0,20, d = 3,0 mm -> 833 N.
    # For at tage højde for friktionstab og plast-sætning regnes konservativt med 60% udnyttelse -> F_a,eff = 500 N.
    # Skålspids mod rustfri stålaksel: mu_cup = 0,25 -> F_t,pinol = 125 N pr. skrue.
    t_grub_tight_nm = 0.50
    f_grub_axial_eff_n = 500.0                             # Konservativ effektiv klemkraft pr. pinol
    mu_grub = 0.25
    r_shaft_m = 0.004                                      # Ø8,0 mm aksel -> r = 4,0 mm
    t_grub_cap_nm = 2.0 * (mu_grub * f_grub_axial_eff_n) * r_shaft_m  # 1,00 Nm
    sf_grub_op = t_grub_cap_nm / t_op_max_nm
    sf_grub_stall = t_grub_cap_nm / t_hold_nm

    # =========================================================================
    # LASTTILFÆLDE 4: Ø8,0 mm AISI 304 AKSLER & 4x 608ZZ KUGLELEJER
    # =========================================================================
    d_shaft_mm = 8.0
    l_shaft_span_mm = 58.0         # Lejecentre ved Y = +-29,0 mm -> spænd 58,0 mm
    a_load_mm = 29.0 - 9.4         # Dual-track kræfter ved Y = +-9,4 mm -> a = 19,6 mm fra leje
    i_shaft_mm4 = math.pi * (d_shaft_mm ** 4) / 64.0       # 201,06 mm^4
    w_shaft_mm3 = math.pi * (d_shaft_mm ** 3) / 32.0       # 50,27 mm^3
    wp_shaft_mm3 = math.pi * (d_shaft_mm ** 3) / 16.0      # 100,53 mm^3

    # Kædeforspænding fra manuel M3-strammer (konservativt F_0 = 10,0 N pr. part)
    f_pretension_n = 10.0
    # Samlet radial aksellast: F_r = F_drive + 2 * F_0
    f_rad_op_n = f_op_max_n + 2.0 * f_pretension_n         # ~24,0 N
    f_rad_stall_n = f_stall_n + 2.0 * f_pretension_n       # ~33,8 N

    # Symmetrisk 2-punktslast (F_r/2 ved a = 19,6 mm fra hvert leje):
    # M_max = (F_r / 2) * a
    m_shaft_op_nmm = 0.5 * f_rad_op_n * a_load_mm
    m_shaft_stall_nmm = 0.5 * f_rad_stall_n * a_load_mm

    sigma_b_shaft_op = m_shaft_op_nmm / w_shaft_mm3
    sigma_b_shaft_stall = m_shaft_stall_nmm / w_shaft_mm3

    # Vridningsforskydning i drivaksel ved T_op og T_hold
    tau_shaft_op = (t_op_max_nm * 1000.0) / wp_shaft_mm3
    tau_shaft_stall = (t_hold_nm * 1000.0) / wp_shaft_mm3

    # Ækvivalent von Mises spænding: sigma_vM = sqrt(sigma_b^2 + 3 * tau^2)
    sigma_vm_shaft_op = math.sqrt(sigma_b_shaft_op ** 2 + 3.0 * tau_shaft_op ** 2)
    sigma_vm_shaft_stall = math.sqrt(sigma_b_shaft_stall ** 2 + 3.0 * tau_shaft_stall ** 2)

    sf_shaft_op = mat["steel_rp02_mpa"] / sigma_vm_shaft_op
    sf_shaft_stall = mat["steel_rp02_mpa"] / sigma_vm_shaft_stall

    # Maksimal akselnedbøjning ved symmetrisk 2-punktslast:
    # delta = (P * a) / (24 * E * I) * (3 * L^2 - 4 * a^2), hvor P = F_r / 2
    e_steel_mpa = mat["steel_e_gpa"] * 1000.0
    delta_shaft_op_mm = (
        (0.5 * f_rad_op_n * a_load_mm)
        / (24.0 * e_steel_mpa * i_shaft_mm4)
        * (3.0 * l_shaft_span_mm ** 2 - 4.0 * a_load_mm ** 2)
    )
    delta_shaft_stall_mm = (
        (0.5 * f_rad_stall_n * a_load_mm)
        / (24.0 * e_steel_mpa * i_shaft_mm4)
        * (3.0 * l_shaft_span_mm ** 2 - 4.0 * a_load_mm ** 2)
    )

    # 608ZZ Kuglelejer (C = 3,3 kN = 3300 N, C0 = 1,35 kN)
    c_bearing_n = 3300.0
    c0_bearing_n = 1350.0
    p_bearing_op_n = 0.5 * f_rad_op_n                      # ~12,0 N pr. leje
    p_bearing_stall_n = 0.5 * f_rad_stall_n                # ~16,9 N pr. leje
    # L10 i millioner omdrejninger og L10h i timer @ 60 RPM (kugleleje p = 3)
    l10_rev_mill = (c_bearing_n / p_bearing_op_n) ** 3
    l10h_op = (1.0e6 / (60.0 * n_rpm)) * l10_rev_mill
    # Statisk sikkerhed ved blokering
    s0_bearing_stall = c0_bearing_n / p_bearing_stall_n

    # =========================================================================
    # LASTTILFÆLDE 5: STRAMMERSLÆDE (CONV_14) & MOTORHUS (CONV_03 I PETG)
    # =========================================================================
    # (5a) Strammerslæde CONV_14 (Rev L — 2 stk., bærer hver P_bearing = F_r / 2):
    # - Højde 29,0 mm, Ø22,15 mm lejeboring -> top/bund/front vægtykkelse t_wall = (29,0 - 22,15)/2 = 3,425 mm
    # - Bredde b = 7,0 mm -> 2 vægge i træk: A_slider = 2 * 3,425 * 7,0 = 47,95 mm^2
    t_slider_wall_mm = 3.425
    b_slider_mm = 7.0
    a_slider_walls_mm2 = 2.0 * t_slider_wall_mm * b_slider_mm  # 32,55 mm^2
    # Konservativ K_t = 1,8 ved overgang til Ø22,15 mm hul
    kt_slider = 1.8
    sigma_slider_op = kt_slider * (p_bearing_op_n / a_slider_walls_mm2)
    sigma_slider_stall = kt_slider * (p_bearing_stall_n / a_slider_walls_mm2)
    # CONV_14 printes liggende på siden (Y-akse op) i PETG -> træk i X er i XY-planet (PETG 32 MPa)
    sf_slider_xy_op = mat["petg_xy_mpa"] / sigma_slider_op
    sf_slider_xy_stall = mat["petg_xy_mpa"] / sigma_slider_stall
    # Konservativt tjek mod Z-lagstyrke (hvis printet stående)
    sf_slider_z_stall = mat["petg_z_mpa"] / sigma_slider_stall

    # (5b) Motorhus CONV_03 (PETG):
    # - 2x M4-ører ved X = +-25,0 mm (indbyrdes afstand L_ears = 50,0 mm)
    # - Reaktionsmoment T_hold = 0,40 Nm -> forskydningskraft pr. øre: F_ear = T_hold / 0,050 = 8,0 N
    # - Plus motorvægt m_motor = 0,28 kg (2,75 N) med udhæng ~61 mm -> M_cant = 0,168 Nm
    #   som optages af nedre støtteflange + 2x M4 bolte (aksial træk i øre ~ M_cant / 18,5 mm = 9,07 N total -> 4,53 N/øre)
    ear_x_mm = 25.0
    ear_span_m = 2.0 * ear_x_mm / 1000.0                   # 0,050 m
    ear_thick_mm = 5.0                                     # CAD: Cylinder(r=5,0, h=5,0)
    ear_od_mm = 10.0
    ear_hole_mm = 4.2
    f_ear_op_n = t_op_max_nm / ear_span_m                  # ~2,3 N
    f_ear_stall_n = t_hold_nm / ear_span_m                 # 8,0 N

    m_motor_kg = 0.28
    l_motor_cg_m = 0.061                                   # 41 mm standoff + 20 mm til motor-tyngdepunkt
    m_motor_cant_nm = m_motor_kg * g * l_motor_cg_m        # 0,168 Nm
    f_ear_pull_n = (m_motor_cant_nm / 0.0185) / 2.0        # pr. M4-øre (~4,5 N)

    # Hulfladetryk & kombineret von Mises (normaltræk fra udkraget vægt + tangential forskydning fra reaktionsmoment)
    a_ear_bear_mm2 = 4.0 * ear_thick_mm                    # 20,0 mm^2 (M4 bolt mod 5 mm øre)
    a_ear_net_mm2 = (ear_od_mm - ear_hole_mm) * ear_thick_mm  # 29,0 mm^2
    p_ear_stall_mpa = f_ear_stall_n / a_ear_bear_mm2
    sigma_ear_pull_mpa = f_ear_pull_n / a_ear_net_mm2
    tau_ear_op_mpa = f_ear_op_n / a_ear_net_mm2
    tau_ear_stall_mpa = f_ear_stall_n / a_ear_net_mm2
    sigma_ear_op_mpa = math.sqrt(sigma_ear_pull_mpa ** 2 + 3.0 * (tau_ear_op_mpa ** 2))
    sigma_ear_stall_mpa = math.sqrt(sigma_ear_pull_mpa ** 2 + 3.0 * (tau_ear_stall_mpa ** 2))
    # Konservativt vurderet mod PETG Z-lagstyrke (20 MPa) pga. printorientering
    sf_ear_z_op = mat["petg_z_mpa"] / sigma_ear_op_mpa
    sf_ear_z_stall = mat["petg_z_mpa"] / sigma_ear_stall_mpa

    # Tjek af motorhusets 2x top/bund brobjælker (23 x 8 mm i Y-retning) under udkraget bøjning + torsion (von Mises)
    # I_x = 2 * (23 * 8^3 / 12 + 23 * 8 * 19^2) = 134 816 mm^4 -> W_x = I_x / 23 = 5861 mm^3
    # Torsionsmodstandsmoment (2 rektangulære bjælker b=23, t=8 -> c2 ≈ 0,267): W_t = 2 * 0,267 * 23 * 8^2 = 786 mm^3
    ix_bridge_mm4 = 2.0 * (23.0 * (8.0 ** 3) / 12.0 + 23.0 * 8.0 * (19.0 ** 2))
    wx_bridge_mm3 = ix_bridge_mm4 / 23.0
    wt_bridge_mm3 = 2.0 * 0.267 * 23.0 * (8.0 ** 2)
    sigma_bridge_b_mpa = (m_motor_cant_nm * 1000.0) / wx_bridge_mm3
    tau_bridge_t_mpa = (t_hold_nm * 1000.0) / wt_bridge_mm3
    sigma_bridge_mpa = math.sqrt(sigma_bridge_b_mpa ** 2 + 3.0 * (tau_bridge_t_mpa ** 2))
    sf_bridge_z = mat["petg_z_mpa"] / sigma_bridge_mpa

    # =========================================================================
    # LASTTILFÆLDE 6: 2020 V-SLOT RAMME (2 PARALLELLE PROFILER, 300 / 450 / 600 mm)
    # =========================================================================
    i_vslot_tot_mm4 = 2.0 * mat["vslot_i_mm4"]             # 14 000 mm^4
    w_vslot_tot_mm3 = 2.0 * mat["vslot_w_mm3"]             # 1 400 mm^3
    e_al_mpa = mat["al_e_gpa"] * 1000.0                    # 69 000 MPa

    # Egenvægt af bånd + vanger + styreboks (konservativt fordelt langs spændet)
    m_struct_map = {"300": 0.70, "450": 0.95, "600": 1.20}
    lc6: dict[str, dict[str, float]] = {}
    for key in ("300", "450", "600"):
        l_span = lc1[key]["l_span"]                        # 170 / 320 / 470 mm
        f_point = m_payload_kg * g                         # 9,81 N punktlast midt på spænd
        f_dist_tot = m_struct_map[key] * g                 # Egenvægt som jævnt fordelt last
        q_n_per_mm = f_dist_tot / l_span

        # Simpelt understøttet bjælke: delta = F*L^3/(48*E*I) + 5*q*L^4/(384*E*I)
        delta_point = (f_point * (l_span ** 3)) / (48.0 * e_al_mpa * i_vslot_tot_mm4)
        delta_dist = (5.0 * q_n_per_mm * (l_span ** 4)) / (384.0 * e_al_mpa * i_vslot_tot_mm4)
        delta_tot = delta_point + delta_dist
        delta_limit = l_span / 500.0                       # Streng maskinbygningsgrænse L/500

        m_max_vslot = f_point * l_span / 4.0 + q_n_per_mm * (l_span ** 2) / 8.0
        sigma_vslot = m_max_vslot / w_vslot_tot_mm3
        sf_vslot_stress = mat["al_rp02_mpa"] / sigma_vslot
        sf_vslot_defl = delta_limit / delta_tot

        lc6[key] = {
            "l_span": l_span,
            "delta_mm": delta_tot,
            "delta_limit_mm": delta_limit,
            "sigma_mpa": sigma_vslot,
            "sf_stress": sf_vslot_stress,
            "sf_defl": sf_vslot_defl,
        }

    # =========================================================================
    # LASTTILFÆLDE 7 (rev_l_and_heavy_duty): REV L, HEAVY-DUTY 3:1 (3-5 kg) & MG996R DIVERTER
    # =========================================================================
    # (7a) Heavy-Duty 3:1 Enclosed Geared Edition (SSOT: m = 1,25 mm, 17T:51T = 3,00:1, C = 42,50 mm, b = 12,0 mm PETG,
    #      dobbelt-lejret Ø8,0x125,0 mm drivaksel med 0,50 mm filet D-flade i CONV_01 + CONV_HD_06 608ZZ)
    hd_ssot = ssot.get("heavy_duty_3to1_edition", {})
    hd_module_mm = float(hd_ssot.get("gear_module_mm", 1.25))
    hd_z_pinion = int(hd_ssot.get("pinion_teeth", 17))
    hd_z_bull = int(hd_ssot.get("bull_gear_teeth", 51))
    hd_center_dist_mm = float(hd_ssot.get("center_distance_mm", 42.5))
    hd_face_width_mm = float(hd_ssot.get("face_width_mm", 12.0))
    hd_shaft_len_mm = float(hd_ssot.get("drive_shaft_dims_mm", [8.0, 125.0])[1])
    hd_d_flat_mm = float(hd_ssot.get("drive_shaft_d_flat_depth_mm", 0.50))

    hd_ratio = float(hd_z_bull) / float(hd_z_pinion)        # 51 / 17 = 3,000:1 eksakt
    hd_eta_gear = 0.90                                      # Stirnhjul PETG-gear virkningsgrad
    hd_t_motor_run_nm = 0.20                                # Konservativt NEMA 17 driftmoment @ 180 RPM
    hd_t_run_nm = hd_ratio * hd_t_motor_run_nm * hd_eta_gear  # 0,54 Nm på drivaksel
    hd_t_hold_nm = hd_ratio * t_hold_nm                     # 1,20 Nm holdemoment på drivaksel
    hd_f_pull_run_n = hd_t_run_nm / r_poly_m                # ~18,63 N båndtræk (kontinuerlig drift)
    hd_f_pull_hold_n = hd_t_hold_nm / r_poly_m              # ~41,41 N blokerings-båndtræk

    # Lewis tandbøjningsspænding på 17T PETG-pinion (m = 1,25 mm, b = 12,0 mm, alpha = 20° -> Y_Lewis = 0,302):
    hd_rp_pinion_m = 0.5 * hd_module_mm * hd_z_pinion / 1000.0  # 10,625 mm = 0,010625 m
    hd_ft_gear_hold_n = t_hold_nm / hd_rp_pinion_m              # 37,65 N tangentiel tandkraft ved blokering
    hd_y_lewis_17t = 0.302
    hd_sigma_gear_hold_mpa = hd_ft_gear_hold_n / (hd_face_width_mm * hd_module_mm * hd_y_lewis_17t)  # 8,31 MPa
    hd_sf_gear_hold = mat["petg_xy_mpa"] / hd_sigma_gear_hold_mpa  # 3,85 mod 32 MPa PETG XY!

    # HD kædemasse (Ø3,0x45,0 mm AISI 304 stift ~2,51 g + forstærket PETG led ~3,10 g = 5,61 g/led, 44 led = 0,247 kg)
    hd_pin_d_mm = 3.0
    hd_m_chain_300_kg = 44 * ((math.pi * (0.5 * hd_pin_d_mm) ** 2 * pin_len_mm) * 7.9e-6 + 0.00310)
    hd_m_chain_upper_300_kg = hd_m_chain_300_kg * (240.0 / 660.0)

    # 3,0 kg nyttelast ved konservativ tør friktion mu = 0,25 (a = 0,50 m/s^2, eta = 0,85)
    hd_m_3kg = 3.0
    hd_mu_std = 0.25
    hd_f_req_3kg_n = (
        hd_mu_std * (hd_m_3kg + hd_m_chain_upper_300_kg) * g
        + (hd_m_3kg + hd_m_chain_300_kg) * a_belt_ms2
    ) / eta_mech
    hd_sf_3kg = hd_f_pull_run_n / hd_f_req_3kg_n

    # 5,0 kg nyttelast på fuldbredde PETG/PTFE-glidebund (mu = 0,15, a = 0,50 m/s^2, eta = 0,85)
    hd_m_5kg = 5.0
    hd_mu_low = 0.15
    hd_f_req_5kg_n = (
        hd_mu_low * (hd_m_5kg + hd_m_chain_upper_300_kg) * g
        + (hd_m_5kg + hd_m_chain_300_kg) * a_belt_ms2
    ) / eta_mech
    hd_sf_5kg = hd_f_pull_run_n / hd_f_req_5kg_n

    # HD kædeled (CONV_HD_04: Ø6,80 mm øje, Ø3,35 mm indre hul -> 1,725 mm indre / 1,88 mm ydre væg) ved F_hold = 41,4 N
    hd_d_eye_od = 6.80
    hd_d_eye_bore = 3.35
    hd_a_net_link_mm2 = n_eyelets_gov * b_eyelet_mm * (hd_d_eye_od - hd_d_eye_bore)
    hd_sigma_link_hold_mpa = kt_eyelet * (hd_f_pull_hold_n / hd_a_net_link_mm2)
    hd_sf_link_hold = mat["petg_xy_mpa"] / hd_sigma_link_hold_mpa

    # (7b) Valgfri MG996R Skrå 65° Afvisningsport (6 V, T_stall = 1,08 Nm, 98,0 mm arm CONV_OPT_05b)
    # Armen lukkes til 65° FØR pucken ankommer (s_kontakt = 60,8 mm -> s_spids = 98,0 mm).
    # Worst-case holdekraft ved yderste armspids r_tip = 98,0 mm: F_stall,tip = 1,08 / 0,098 = 11,02 N.
    # Konservativ normal båndreaktion + anslag fra tung test-puck (op til 0,5 kg v. mu_b = 0,30 + dynamisk tillæg): F_op = 2,50 N -> SF = 4,41.
    div_t_stall_nm = float(ssot["optional_diverter_mg996r"]["stall_torque_nm"])  # 1,08 Nm @ 6 V
    div_arm_m = float(ssot["optional_diverter_mg996r"]["arm_length_mm"]) / 1000.0  # 0,098 m (98,0 mm port-arm)
    div_f_stall_n = div_t_stall_nm / div_arm_m              # 11,02 N holdekraft ved yderste 98 mm spids
    div_f_op_n = 2.50                                       # Konservativ nominel port-reaktionskraft (< 23 % af T_stall)
    div_sf_servo = div_f_stall_n / div_f_op_n               # 4,41

    rev_l_and_heavy_duty = {
        "std_rev_l_eyelet_wall_mm": t_wall_eyelet_mm,
        "std_rev_l_sf_link_tens_stall": sf_link_tens_stall,
        "std_rev_l_slider_wall_mm": t_slider_wall_mm,
        "std_rev_l_sf_slider_xy_stall": sf_slider_xy_stall,
        "hd_ratio": hd_ratio,
        "hd_t_run_nm": hd_t_run_nm,
        "hd_t_hold_nm": hd_t_hold_nm,
        "hd_f_pull_run_n": hd_f_pull_run_n,
        "hd_f_pull_hold_n": hd_f_pull_hold_n,
        "hd_f_req_3kg_n": hd_f_req_3kg_n,
        "hd_sf_3kg": hd_sf_3kg,
        "hd_f_req_5kg_n": hd_f_req_5kg_n,
        "hd_sf_5kg": hd_sf_5kg,
        "hd_sf_link_hold": hd_sf_link_hold,
        "div_t_stall_nm": div_t_stall_nm,
        "div_f_op_n": div_f_op_n,
        "div_f_stall_n": div_f_stall_n,
        "div_sf_servo": div_sf_servo,
    }

    # =========================================================================
    # 4. SKRIV values.tex (NUL HÅNDSKREVNE TAL I styrkeberegning.tex!)
    # =========================================================================
    macros: list[tuple[str, str]] = [
        # Projekt & generelle SSOT-parametre
        ("valPitchMM", dk(pitch_mm, 1)),
        ("valTeethCount", str(z_teeth)),
        ("valBeltWidthMM", dk(belt_width_mm, 1)),
        ("valDpolyMM", dk(d_poly_mm, 2)),
        ("valRpolyMM", dk(r_poly_mm, 2)),
        ("valFeedPerRevMM", dk(feed_per_rev_mm, 1)),
        ("valPayloadKG", dk(m_payload_kg, 2)),
        ("valAccelMS", dk(a_belt_ms2, 2)),
        ("valMuSlide", dk(mu_slide, 2)),
        ("valEtaMech", dk(eta_mech * 100.0, 0)),
        ("valRPM", dk(n_rpm, 0)),
        ("valBeltSpeedMS", dk(v_belt_ms, 2)),
        ("valTholdNM", dk(t_hold_nm, 2)),
        ("valTdynNM", dk(t_dyn_nm, 2)),
        ("valFstallN", dk(f_stall_n, 2)),
        ("valLinkMassG", dk(m_link_total_kg * 1000.0, 2)),
        ("valPinMassG", dk(m_pin_kg * 1000.0, 2)),
        # Materialedata
        ("valMatPLAXY", dk(mat["pla_xy_mpa"], 0)),
        ("valMatPLAZ", dk(mat["pla_z_mpa"], 0)),
        ("valMatPETGXY", dk(mat["petg_xy_mpa"], 0)),
        ("valMatPETGZ", dk(mat["petg_z_mpa"], 0)),
        ("valMatSteelRp", dk(mat["steel_rp02_mpa"], 0)),
        ("valMatSteelTau", dk(mat["steel_tau_mpa"], 1)),
        ("valMatSteelE", dk(mat["steel_e_gpa"], 0)),
        ("valMatAlE", dk(mat["al_e_gpa"], 0)),
        ("valMatAlRp", dk(mat["al_rp02_mpa"], 0)),
        ("valVslotI", dk(mat["vslot_i_mm4"], 0)),
        ("valVslotItot", dk(i_vslot_tot_mm4, 0)),
        # Lasttilfælde 1 (300 / 450 / 600 mm)
        ("valCThree", dk(lc1["300"]["c_dist"], 0)),
        ("valCFourFive", dk(lc1["450"]["c_dist"], 0)),
        ("valCSix", dk(lc1["600"]["c_dist"], 0)),
        ("valLinksThree", str(int(lc1["300"]["n_links"]))),
        ("valLinksFourFive", str(int(lc1["450"]["n_links"]))),
        ("valLinksSix", str(int(lc1["600"]["n_links"]))),
        ("valVslotLenThree", dk(lc1["300"]["l_vslot"], 0)),
        ("valVslotLenFourFive", dk(lc1["450"]["l_vslot"], 0)),
        ("valVslotLenSix", dk(lc1["600"]["l_vslot"], 0)),
        ("valMchainThree", dk(lc1["300"]["m_chain"], 3)),
        ("valMchainFourFive", dk(lc1["450"]["m_chain"], 3)),
        ("valMchainSix", dk(lc1["600"]["m_chain"], 3)),
        ("valFfricThree", dk(lc1["300"]["f_fric"], 2)),
        ("valFfricFourFive", dk(lc1["450"]["f_fric"], 2)),
        ("valFfricSix", dk(lc1["600"]["f_fric"], 2)),
        ("valFaccThree", dk(lc1["300"]["f_acc"], 2)),
        ("valFaccFourFive", dk(lc1["450"]["f_acc"], 2)),
        ("valFaccSix", dk(lc1["600"]["f_acc"], 2)),
        ("valFopThree", dk(lc1["300"]["f_op"], 2)),
        ("valFopFourFive", dk(lc1["450"]["f_op"], 2)),
        ("valFopSix", dk(lc1["600"]["f_op"], 2)),
        ("valTopThree", dk(lc1["300"]["t_op"], 3)),
        ("valTopFourFive", dk(lc1["450"]["t_op"], 3)),
        ("valTopSix", dk(lc1["600"]["t_op"], 3)),
        ("valSFdynThree", dk(lc1["300"]["sf_dyn"], 2)),
        ("valSFdynFourFive", dk(lc1["450"]["sf_dyn"], 2)),
        ("valSFdynSix", dk(lc1["600"]["sf_dyn"], 2)),
        ("valSFholdThree", dk(lc1["300"]["sf_hold"], 2)),
        ("valSFholdFourFive", dk(lc1["450"]["sf_hold"], 2)),
        ("valSFholdSix", dk(lc1["600"]["sf_hold"], 2)),
        # pgfplots-koordinater (punktum-decimal)
        ("plotFopThree", dot(lc1["300"]["f_op"], 3)),
        ("plotFopFourFive", dot(lc1["450"]["f_op"], 3)),
        ("plotFopSix", dot(lc1["600"]["f_op"], 3)),
        ("plotFstall", dot(f_stall_n, 3)),
        ("plotTopThree", dot(lc1["300"]["t_op"], 4)),
        ("plotTopFourFive", dot(lc1["450"]["t_op"], 4)),
        ("plotTopSix", dot(lc1["600"]["t_op"], 4)),
        ("plotTdyn", dot(t_dyn_nm, 3)),
        ("plotThold", dot(t_hold_nm, 3)),
        # Lasttilfælde 2: Kædeled & Ø2,0 mm stift
        ("valEyeletBearArea", dk(a_bearing_link_mm2, 1)),
        ("valEyeletNetArea", dk(a_net_link_mm2, 1)),
        ("valEyeletWallMM", dk(t_wall_eyelet_mm, 2)),
        ("valKtEyelet", dk(kt_eyelet, 1)),
        ("valLinkBearOp", dk(p_bear_op_mpa, 2)),
        ("valLinkBearStall", dk(p_bear_stall_mpa, 2)),
        ("valSFLinkBearOp", dk(sf_link_bear_op, 1)),
        ("valSFLinkBearStall", dk(sf_link_bear_stall, 1)),
        ("valLinkTensOp", dk(sigma_link_peak_op, 2)),
        ("valLinkTensStall", dk(sigma_link_peak_stall, 2)),
        ("valSFLinkTensOp", dk(sf_link_tens_op, 1)),
        ("valSFLinkTensStall", dk(sf_link_tens_stall, 1)),
        ("valPinArea", dk(a_pin_mm2, 2)),
        ("valPinTauTwoStall", dk(tau_pin_2_stall_mpa, 2)),
        ("valPinTauSixStall", dk(tau_pin_6_stall_mpa, 2)),
        ("valSFPinTwoStall", dk(sf_pin_2_stall, 1)),
        ("valSFPinSixStall", dk(sf_pin_6_stall, 1)),
        # Lasttilfælde 3: 12T drivhjul & 2x DIN 916 M3x8
        ("valToothBsingle", dk(b_tooth_single_mm, 1)),
        ("valToothBdual", dk(b_tooth_dual_mm, 1)),
        ("valToothThick", dk(t_tooth_mm, 1)),
        ("valToothHmax", dk(h_tooth_max_mm, 1)),
        ("valToothMod", dk(m_mod_mm, 2)),
        ("valLewisY", dk(y_lewis, 3)),
        ("valSigmaToothDualOp", dk(sigma_tooth_dual_op, 2)),
        ("valSigmaToothDualStall", dk(sigma_tooth_dual_stall, 2)),
        ("valSigmaToothSingleStall", dk(sigma_tooth_single_stall, 2)),
        ("valSFToothDualOp", dk(sf_tooth_dual_op, 1)),
        ("valSFToothDualStall", dk(sf_tooth_dual_stall, 1)),
        ("valSFToothSingleStall", dk(sf_tooth_single_stall, 1)),
        ("valGrubTtight", dk(t_grub_tight_nm, 2)),
        ("valGrubFaEff", dk(f_grub_axial_eff_n, 0)),
        ("valGrubMu", dk(mu_grub, 2)),
        ("valGrubTcap", dk(t_grub_cap_nm, 2)),
        ("valSFGrubOp", dk(sf_grub_op, 1)),
        ("valSFGrubStall", dk(sf_grub_stall, 2)),
        # Lasttilfælde 4: Ø8,0 mm aksler & 608ZZ
        ("valShaftD", dk(d_shaft_mm, 1)),
        ("valShaftSpan", dk(l_shaft_span_mm, 1)),
        ("valShaftArmA", dk(a_load_mm, 1)),
        ("valShaftI", dk(i_shaft_mm4, 1)),
        ("valShaftW", dk(w_shaft_mm3, 1)),
        ("valFpretension", dk(f_pretension_n, 1)),
        ("valFradOp", dk(f_rad_op_n, 1)),
        ("valFradStall", dk(f_rad_stall_n, 1)),
        ("valSigmaBShaftStall", dk(sigma_b_shaft_stall, 2)),
        ("valTauShaftStall", dk(tau_shaft_stall, 2)),
        ("valSigmaVMShaftOp", dk(sigma_vm_shaft_op, 2)),
        ("valSigmaVMShaftStall", dk(sigma_vm_shaft_stall, 2)),
        ("valSFShaftOp", dk(sf_shaft_op, 1)),
        ("valSFShaftStall", dk(sf_shaft_stall, 1)),
        ("valDeltaShaftOp", dk(delta_shaft_op_mm, 4)),
        ("valDeltaShaftStall", dk(delta_shaft_stall_mm, 4)),
        ("valBearingC", dk(c_bearing_n / 1000.0, 1)),
        ("valBearingCzero", dk(c0_bearing_n / 1000.0, 2)),
        ("valBearingCzeroN", dk(c0_bearing_n, 0)),
        ("valPbearingOp", dk(p_bearing_op_n, 1)),
        ("valPbearingStall", dk(p_bearing_stall_n, 1)),
        ("valBearingLtenhMill", dk(l10h_op / 1.0e6, 1)),
        ("valBearingSzero", dk(s0_bearing_stall, 1)),
        # Lasttilfælde 5: CONV_14 strammerslæde & CONV_03 motorhus
        ("valSliderWall", dk(t_slider_wall_mm, 3)),
        ("valSliderWidth", dk(b_slider_mm, 1)),
        ("valSliderArea", dk(a_slider_walls_mm2, 2)),
        ("valKtSlider", dk(kt_slider, 1)),
        ("valSigmaSliderOp", dk(sigma_slider_op, 2)),
        ("valSigmaSliderStall", dk(sigma_slider_stall, 2)),
        ("valSFSliderXYOp", dk(sf_slider_xy_op, 1)),
        ("valSFSliderXYStall", dk(sf_slider_xy_stall, 1)),
        ("valSFSliderZStall", dk(sf_slider_z_stall, 1)),
        ("valEarX", dk(ear_x_mm, 1)),
        ("valEarThick", dk(ear_thick_mm, 1)),
        ("valEarNetArea", dk(a_ear_net_mm2, 1)),
        ("valFearOp", dk(f_ear_op_n, 2)),
        ("valFearStall", dk(f_ear_stall_n, 2)),
        ("valMotorCantNM", dk(m_motor_cant_nm, 3)),
        ("valFearPull", dk(f_ear_pull_n, 2)),
        ("valPearStall", dk(p_ear_stall_mpa, 2)),
        ("valSigmaEarStall", dk(sigma_ear_stall_mpa, 2)),
        ("valSFEarZOp", dk(sf_ear_z_op, 1)),
        ("valSFEarZStall", dk(sf_ear_z_stall, 1)),
        ("valSigmaBridge", dk(sigma_bridge_mpa, 2)),
        ("valSFBridgeZ", dk(sf_bridge_z, 0)),
        # Lasttilfælde 6: 2020 V-Slot ramme
        ("valSpanThree", dk(lc6["300"]["l_span"], 0)),
        ("valSpanFourFive", dk(lc6["450"]["l_span"], 0)),
        ("valSpanSix", dk(lc6["600"]["l_span"], 0)),
        ("valDeflThree", dk(lc6["300"]["delta_mm"], 4)),
        ("valDeflFourFive", dk(lc6["450"]["delta_mm"], 4)),
        ("valDeflSix", dk(lc6["600"]["delta_mm"], 4)),
        ("valDeflLimThree", dk(lc6["300"]["delta_limit_mm"], 2)),
        ("valDeflLimFourFive", dk(lc6["450"]["delta_limit_mm"], 2)),
        ("valDeflLimSix", dk(lc6["600"]["delta_limit_mm"], 2)),
        ("valSigmaVslotSix", dk(lc6["600"]["sigma_mpa"], 2)),
        ("valSFVslotStressSix", dk(lc6["600"]["sf_stress"], 0)),
        ("valSFVslotDeflThree", dk(lc6["300"]["sf_defl"], 0)),
        ("valSFVslotDeflFourFive", dk(lc6["450"]["sf_defl"], 0)),
        ("valSFVslotDeflSix", dk(lc6["600"]["sf_defl"], 0)),
        # Lasttilfælde 7: Rev L & Heavy-Duty 3:1 (3-5 kg) + MG996R Diverter
        ("valHDModuleMM", dk(hd_module_mm, 2)),
        ("valHDPinionTeeth", str(hd_z_pinion)),
        ("valHDBullTeeth", str(hd_z_bull)),
        ("valHDCenterDistMM", dk(hd_center_dist_mm, 2)),
        ("valHDShaftLenMM", dk(hd_shaft_len_mm, 1)),
        ("valHDDflatMM", dk(hd_d_flat_mm, 2)),
        ("valHDGearSigmaHold", dk(hd_sigma_gear_hold_mpa, 2)),
        ("valHDGearSFHold", dk(hd_sf_gear_hold, 2)),
        ("valHDTrunNM", dk(rev_l_and_heavy_duty["hd_t_run_nm"], 2)),
        ("valHDTholdNM", dk(rev_l_and_heavy_duty["hd_t_hold_nm"], 2)),
        ("valHDFpullRunN", dk(rev_l_and_heavy_duty["hd_f_pull_run_n"], 1)),
        ("valHDFpullHoldN", dk(rev_l_and_heavy_duty["hd_f_pull_hold_n"], 1)),
        ("valHDSFThreeKG", dk(rev_l_and_heavy_duty["hd_sf_3kg"], 2)),
        ("valHDSFFiveKG", dk(rev_l_and_heavy_duty["hd_sf_5kg"], 2)),
        ("valHDSFLinkHold", dk(rev_l_and_heavy_duty["hd_sf_link_hold"], 1)),
        ("valDivTstallNM", dk(rev_l_and_heavy_duty["div_t_stall_nm"], 2)),
        ("valDivFopN", dk(rev_l_and_heavy_duty["div_f_op_n"], 1)),
        ("valDivFstallN", dk(rev_l_and_heavy_duty["div_f_stall_n"], 1)),
        ("valDivSF", dk(rev_l_and_heavy_duty["div_sf_servo"], 2)),
    ]

    lines = [
        "% =============================================================================",
        "% AUTO-GENERERET AF calc_strength.py FRA ../_generator/conveyor_params.yaml",
        "% REDIGÉR IKKE MANUELT — KØR `python3 calc_strength.py` FOR OPDATERING!",
        "% =============================================================================",
    ]
    for name, value in macros:
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")

    VALUES_TEX_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Udskriv kompakt kontroloversigt til terminal
    print("=" * 74)
    print("AAMS Pakke 2 Modular Conveyor Belt (Rev L + Heavy-Duty 3:1) — Verificeret")
    print("=" * 74)
    print(f"SSOT: pitch={pitch_mm} mm, Z={z_teeth}, D_poly={d_poly_mm:.2f} mm, F_stall={f_stall_n:.2f} N")
    print("-" * 74)
    for k in ("300", "450", "600"):
        d = lc1[k]
        print(
            f"LC1 ({k} mm): C={d['c_dist']:.0f} mm, {d['n_links']} led | "
            f"F_op={d['f_op']:.2f} N, T_op={d['t_op']:.3f} Nm | "
            f"SF_dyn={d['sf_dyn']:.2f}, SF_hold={d['sf_hold']:.2f}"
        )
    print(
        f"LC2 (CONV_06 + Ø2 stift @ F_stall): bear={p_bear_stall_mpa:.2f} MPa (SF={sf_link_bear_stall:.1f}), "
        f"tens_peak={sigma_link_peak_stall:.2f} MPa (SF={sf_link_tens_stall:.1f}), "
        f"pin_2={tau_pin_2_stall_mpa:.2f} MPa (SF={sf_pin_2_stall:.1f})"
    )
    print(
        f"LC3 (CONV_04 12T PETG @ F_stall): dual={sigma_tooth_dual_stall:.2f} MPa (SF={sf_tooth_dual_stall:.1f}), "
        f"single={sigma_tooth_single_stall:.2f} MPa (SF={sf_tooth_single_stall:.1f}), "
        f"2xM3 pinol T_cap={t_grub_cap_nm:.2f} Nm (SF_stall={sf_grub_stall:.2f}, SF_op={sf_grub_op:.1f})"
    )
    print(
        f"LC4 (Ø8 AISI 304 + 608ZZ): sigma_vM_stall={sigma_vm_shaft_stall:.2f} MPa (SF={sf_shaft_stall:.1f}), "
        f"delta_stall={delta_shaft_stall_mm:.4f} mm, L10h={l10h_op/1e6:.1f}e6 h"
    )
    print(
        f"LC5 (CONV_14 & CONV_03 @ F_stall): slider={sigma_slider_stall:.2f} MPa (SF_XY={sf_slider_xy_stall:.1f}, SF_Z={sf_slider_z_stall:.1f}), "
        f"ear={sigma_ear_stall_mpa:.2f} MPa (SF_Z={sf_ear_z_stall:.1f})"
    )
    for k in ("300", "450", "600"):
        d = lc6[k]
        print(
            f"LC6 (2020 V-Slot {k} mm, L={d['l_span']:.0f} mm): "
            f"delta={d['delta_mm']:.4f} mm (L/500={d['delta_limit_mm']:.2f} mm, SF_defl={d['sf_defl']:.0f}), "
            f"sigma={d['sigma_mpa']:.2f} MPa (SF={d['sf_stress']:.0f})"
        )
    print("-" * 74)
    print(
        f"LC7a (Rev L Std): eye_wall={t_wall_eyelet_mm:.2f} mm (SF_stall={sf_link_tens_stall:.1f}), "
        f"slider_wall={t_slider_wall_mm:.3f} mm (SF_XY_stall={sf_slider_xy_stall:.1f})"
    )
    print(
        f"LC7b (Heavy-Duty 3:1, {hd_z_pinion}T:{hd_z_bull}T m={hd_module_mm}): T_run={hd_t_run_nm:.2f} Nm, T_hold={hd_t_hold_nm:.2f} Nm, "
        f"F_pull={hd_f_pull_run_n:.1f} N | 17T Lewis SF_hold={hd_sf_gear_hold:.2f} | 3.0 kg @ mu=0.25: SF={hd_sf_3kg:.2f} | "
        f"5.0 kg @ mu=0.15: SF={hd_sf_5kg:.2f} | HD_link_SF_hold={hd_sf_link_hold:.1f}"
    )
    print(
        f"LC7c (MG996R 65° Diverter-Port @ 6V): T_stall={div_t_stall_nm:.2f} Nm, "
        f"F_op={div_f_op_n:.1f} N @ 98 mm arm tip (F_stall={div_f_stall_n:.1f} N, SF={div_sf_servo:.2f})"
    )
    print("=" * 74)
    print(f"[OK] Skrev {len(macros)} makroer til {VALUES_TEX_PATH}")


if __name__ == "__main__":
    main()
