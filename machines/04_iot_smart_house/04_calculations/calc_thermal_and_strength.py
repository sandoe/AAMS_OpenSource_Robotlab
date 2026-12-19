#!/usr/bin/env python3
"""
AAMS Pakke 4 — IoT Smart House (AAMS-IOT-200)
Single Source of Truth (SSOT) Termisk, Elektrisk & Mekanisk Beregningsscript.

Læser alle geometriske og elektriske parametre fra ../_generator/house_params.yaml,
udfører fuld dimensions- og sikkerhedsverifikation og eksporterer LaTeX-makroer til
generated_values.tex.

Rev D (Codex P0/P1): strømbudget med 3 samtidige SG90 (bevægelse + stall) fordelt på to separate
5 V-regulatorer, varmeholder-termik beregnet ud fra den FAKTISKE CAD-geometri (heater_holder i YAML,
verificeret 1:1 mod generate_house_occt_cad.py af verify_rev_f.py) og en SSOT-sync-kontrol: afviger YAML
fra de beregnede værdier (stuevolumen, tidskonstant, strømme), afslutter scriptet med EXIT 1.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
import yaml


def fmt_dk(value: float, decimals: int = 2) -> str:
    """Formater tal med dansk decimalkomma beskyttet til LaTeX math-mode ({,})."""
    formatted = f"{value:.{decimals}f}"
    return formatted.replace(".", "{,}")


def main() -> int:
    here = Path(__file__).resolve().parent
    params_path = here.parent / "_generator" / "house_params.yaml"
    out_tex_path = here / "generated_values.tex"

    with params_path.open("r", encoding="utf-8") as f:
        params = yaml.safe_load(f)

    proj = params["project"]
    env = params["envelope_mm"]
    elec = params["electrical_and_thermal"]
    zone = params["living_zone_mm"]
    hh = params["heater_holder"]

    # =========================================================================
    # 1. 12 V DC SELV Effektbudget & INA219 Shunt-verifikation
    # =========================================================================
    v_sup = float(elec["supply_voltage_v"])          # 12.0 V
    i_psu_max = float(elec["supply_current_max_a"])  # 2.0 A
    p_psu_max = v_sup * i_psu_max                    # 24.0 W
    v_buck = float(elec["buck_output_v"])            # 5.00 V
    eta_buck = 0.85                                  # LM2596S virkningsgrad

    # 12 V direkte laster (via 2-kanals AOD4184 MOSFET)
    r_heater = float(elec["heater_resistance_ohm"])  # 27.0 Ohm
    p_heater = (v_sup ** 2) / r_heater               # 5.333 W (100 % PWM)
    i_heater = v_sup / r_heater                      # 0.444 A

    p_fan = float(elec["fan_4010_power_w"])          # 1.20 W
    i_fan = p_fan / v_sup                            # 0.100 A

    p_12v_direct = p_heater + p_fan                  # 6.533 W
    i_12v_direct = i_heater + i_fan                  # 0.544 A

    # Rev D: TO separate 5,00 V skinner (hver sin LM2596S) så servo-spidser/stall ikke trækker ESP32/LED-skinnen ned
    #   Skinne A (logik): ESP32 + I2C + PIR + buzzer + 20x WS2812B (60 % firmware-cap)
    #   Skinne B (servo): 3x SG90 samtidigt
    n_servo = int(elec["servo_count"])               # 3
    i_servo_move = float(elec["servo_moving_current_a"])   # 0.25 A pr. SG90 belastet bevægelse
    i_servo_stall = float(elec["servo_stall_current_a"])   # 0.65 A pr. SG90 stall (mekanisk blokering)
    i_buck_rating = float(elec["buck_rating_a"])           # 3.0 A (LM2596S datablad); 2.0 A uden køleprofil
    i_esp32_5v = 0.30   # ESP32 Wi-Fi TX peak + I2C sensorer + PIR + buzzer
    i_leds_5v = 0.72    # 20x WS2812B i 6 rum @ 60% firmware-cap (~36 mA/LED)
    i_logic_5v = i_esp32_5v + i_leds_5v              # 1.02 A (skinne A)
    i_servos_move_5v = n_servo * i_servo_move        # 0.75 A (3 samtidigt i bevægelse)
    i_servos_stall_5v = n_servo * i_servo_stall      # 1.95 A (3 samtidigt i stall = fejltilstand)
    i_servos_5v = i_servos_stall_5v                  # bevaret makronavn: worst-case servo-strøm
    i_5v_peak = i_logic_5v + i_servos_stall_5v       # 2.97 A samlet 5 V (kun hvis ÉN regulator)
    p_5v_peak = v_buck * i_5v_peak                   # 14.85 W
    single_buck_util_pct = 100.0 * i_5v_peak / i_buck_rating   # 99 % af 3 A -> UTILSTRÆKKELIGT med én regulator
    util_buck_logic_pct = 100.0 * i_logic_5v / i_buck_rating   # 34 %
    util_buck_servo_pct = 100.0 * i_servos_stall_5v / i_buck_rating  # 65 %

    def p_buck_in_for(i5: float) -> float:
        return v_buck * i5 / eta_buck

    p_buck_in = p_buck_in_for(i_logic_5v + i_servos_stall_5v)   # 17.47 W (begge skinner, stall)
    p_buck_loss = p_buck_in - p_5v_peak              # 2.62 W
    i_buck_in = p_buck_in / v_sup

    # Scenarier på 12 V-forsyningen
    p_12v_normal = p_12v_direct + p_buck_in_for(i_logic_5v + i_servos_move_5v)   # 3 servoer i bevægelse
    i_12v_normal = p_12v_normal / v_sup
    p_12v_peak = p_12v_direct + p_buck_in            # 3 servoer i stall (worst-case)
    i_12v_peak = p_12v_peak / v_sup
    psu_margin_normal_pct = (1.0 - i_12v_normal / i_psu_max) * 100.0
    psu_margin_pct = (1.0 - i_12v_peak / i_psu_max) * 100.0   # ~0 %: PSU på grænsen ved 3x stall
    i_shed_a = float(elec["psu_shed_threshold_a"])    # firmware-load-shedding (INA219) ved 1.9 A
    heater_cap_pct = float(elec["heater_duty_cap_pct"])       # firmware-loft på varmer-PWM

    # Typisk CTS-drift (ESP32 0.12 A, LEDs 50% 0.24 A, servo idle 0.02 A; varme 60%, blæser 30%)
    p_5v_typ = v_buck * (0.12 + 0.24 + 0.02)
    p_12v_typ = 0.60 * p_heater + 0.30 * p_fan + (p_5v_typ / eta_buck)
    i_12v_typ = p_12v_typ / v_sup

    # INA219 strøm-shunt verifikation (0,10 Ohm, +-320 mV PGA)
    r_shunt = 0.10                                   # Ohm
    v_shunt_fs_mv = 320.0                            # mV
    i_ina_max = (v_shunt_fs_mv / 1000.0) / r_shunt   # 3.20 A
    v_shunt_peak_mv = i_12v_peak * r_shunt * 1000.0  # 119.2 mV
    v_drop_pct = (v_shunt_peak_mv / (v_sup * 1000.0)) * 100.0  # 0.99 %
    p_shunt_peak_w = (i_12v_peak ** 2) * r_shunt     # 0.142 W
    p_shunt_psu_w = (i_psu_max ** 2) * r_shunt       # 0.400 W
    p_shunt_rated_w = 1.00                           # 2512 SMD 1 W shunt
    sf_shunt_power = p_shunt_rated_w / p_shunt_peak_w
    ina_util_pct = (i_12v_peak / i_ina_max) * 100.0  # 37.2 %
    ina_res_ma = (10e-6 / r_shunt) * 1000.0          # 0.10 mA (10 uV LSB)

    # AOD4184 MOSFET ledningstab (konservativt R_DS(on) = 15 mOhm)
    r_ds_on = 0.015
    p_mosfet_mw = (i_heater ** 2) * r_ds_on * 1000.0  # 3.0 mW

    # =========================================================================
    # 2. Termisk PID-anlægsmodel (Stue-zone fra CAD: 100 x 176 x 71 mm)
    # =========================================================================
    wall_t_mm = float(env["wall_thickness"])         # 4.0 mm
    floor_t_mm = float(env["floor_thickness"])       # 4.0 mm
    depth_y_mm = float(env["depth_y"])               # 180.0 mm
    ground_h_mm = float(env["ground_h"])             # 75.0 mm

    # Stuen er i CAD: x = 100 mm (HOUSE_06 indvendigt -> HOUSE_08a), y = 0..176 mm (front åben ved Y=0 ->
    # bagvæg HOUSE_05 ved Y=176), z = 49..120 mm (HOUSE_03L overside -> HOUSE_04L underside) = 71 mm.
    zone_x_mm = float(zone["x"])
    zone_y_mm = float(zone["y"])
    zone_z_mm = float(zone["z"])
    assert abs(zone_y_mm - (depth_y_mm - wall_t_mm)) < 1e-9, "living_zone_mm.y skal være D - T"
    assert abs(zone_z_mm - (float(env["basement_h"]) + ground_h_mm - (float(env["basement_h"]) + floor_t_mm))
               - floor_t_mm * 0.0) < 1e-9 or abs(zone_z_mm - (ground_h_mm - floor_t_mm)) < 1e-9, "living_zone_mm.z skal være ground_h - T"
    zone_vol_m3 = (zone_x_mm * zone_y_mm * zone_z_mm) * 1e-9
    zone_vol_l = zone_vol_m3 * 1000.0                # 1.250 L

    # Luftens varmekapacitet
    rho_air = 1.20                                   # kg/m^3
    cp_air = 1005.0                                  # J/(kg*K)
    m_air_g = rho_air * zone_vol_m3 * 1000.0         # 1.29 g
    c_air = (m_air_g / 1000.0) * cp_air              # 1.30 J/K

    # Vægge omkring stue-zonen (gulv, loft, bagvæg, venstre gavl, skillevæg)
    a_floor_ceil = 2.0 * (zone_x_mm * zone_y_mm) * 1e-6
    a_back = (zone_x_mm * zone_z_mm) * 1e-6
    a_sides = 2.0 * (zone_y_mm * zone_z_mm) * 1e-6
    a_wall_m2 = a_floor_ceil + a_back + a_sides      # 0.0590 m^2

    # PLA+ termiske data
    rho_pla = 1240.0                                 # kg/m^3
    cp_pla = 1800.0                                  # J/(kg*K)
    k_pla = 0.13                                     # W/(m*K)
    m_wall_kg = a_wall_m2 * (wall_t_mm * 1e-3) * rho_pla
    c_wall_tot = m_wall_kg * cp_pla                  # 529 J/K

    # Effektiv varmekapacitet (luft + 10 W keramikmodstand + indre vægskin)
    m_res_kg = float(hh["resistor_mass_g"]) / 1000.0  # 14 g (SQP 10 W, 50 mm legeme)
    cp_res = 880.0                                   # J/(kg*K)
    c_res = m_res_kg * cp_res                        # 9.68 J/K
    f_wall_skin = 0.022                              # KALIBRERINGSPARAMETER (andel af væg-C der følger luften); verificeres med trinrespons (testprotokol pkt. 6)
    c_wall_eff = f_wall_skin * c_wall_tot            # 11.6 J/K
    c_eff = c_air + c_res + c_wall_eff               # 22.6 J/K

    # Termisk transmissionstab gennem 4 mm PLA+ vægge + infiltration (lukket spjæld)
    h_in = 6.0                                       # W/(m^2*K)
    h_out = 8.0                                      # W/(m^2*K)
    r_wall_spec = (1.0 / h_in) + ((wall_t_mm * 1e-3) / k_pla) + (1.0 / h_out)
    u_wall = 1.0 / r_wall_spec                       # 3.10 W/(m^2*K)
    g_wall = u_wall * a_wall_m2                      # 0.183 W/K
    g_inf = 0.065                                    # W/K (overføringsåbning + kabelskakt + FORUDSAT lukket front)
    g_tot = g_wall + g_inf                           # 0.248 W/K
    r_th_zone = 1.0 / g_tot                          # 4.03 K/W

    # Stationær temperaturstigning & tidskonstant
    t_amb = 22.0                                     # °C
    dt_ss = p_heater / g_tot                         # 21.5 K
    t_ss = t_amb + dt_ss                             # 43.5 °C
    tau_heat_s = c_eff / g_tot                       # 91.2 s (~90 s)
    kp_plant = dt_ss / 100.0                         # 0.215 K/% PWM

    # 4010 blæser kølerate (ACH & luftskift pr. minut)
    q_fan_free_ls = 2.60                             # L/s (~5.5 CFM)
    eta_duct = 0.55                                  # Tryktabsfaktor i Ø38 mm kanal + spjæld
    q_fan_eff_ls = q_fan_free_ls * eta_duct          # 1.43 L/s
    q_fan_eff_lmin = q_fan_eff_ls * 60.0             # 85.8 L/min
    ac_per_min = q_fan_eff_lmin / zone_vol_l         # 79.6 skift/min
    ach_per_h = ac_per_min * 60.0                    # 4776 h^-1
    g_fan = rho_air * cp_air * (q_fan_eff_ls * 1e-3) # 1.725 W/K
    tau_cool_s = c_eff / (g_tot + g_fan)             # 11.5 s

    # =========================================================================
    # 3. Termisk sikkerhed (PETG vs. PLA+ & firmware-afbryder)
    # =========================================================================
    p_res_rated = 10.0                               # W
    res_derating_pct = (p_heater / p_res_rated) * 100.0  # 53.3 %
    r_th_res_amb = 21.0                              # K/W (10 W cementmodstand i FRI luft — gyldigt fordi HOUSE_12a
                                                     #      holder legemet hævet på kun 2 endekappe-støtter)
    t_petg_hdt_min = 75.0                            # °C (PETG HDT 75-80 °C)
    t_petg_hdt_max = 80.0                            # °C
    t_pla_tg = 60.0                                  # °C (PLA+ glasovergang)
    t_fw_cutoff = 55.0                               # °C (firmware-cutoff på DHT22 = RUMLUFT, ikke modstand/holder!)
    t_fuse = float(elec["thermal_fuse_trip_c"])      # 60 °C uafhængig bimetal/NTC på holderens støtte

    # --- Varmeholder HOUSE_12a: geometri fra CAD (heater_holder i YAML, verificeret af verify_rev_f.py) ---
    gap_floor_mm = float(hh["gap_to_floor_mm"])      # 10.6 mm modstandens underside -> gulv
    gap_rail_mm = float(hh["gap_to_holder_rail_mm"]) # 8.6 mm -> holderens nærmeste materiale
    pad_area_mm2 = float(hh["contact_area_total_mm2"])   # 2.88 mm^2 (2 puder à 1,2 x 1,2 mm)
    sup_len_mm = float(hh["support_len_mm"])         # 7.0 mm
    lip_mm = float(hh["lip_mm"])                     # 2.2 mm
    post_w_mm = float(hh["groove_width_mm"]) + 2.0 * float(hh["support_wall_mm"])   # 17.4 mm
    post_h_mm = float(hh["post_height_mm"])          # 14.0 mm
    wall_above_pad_mm = float(hh["groove_depth_mm"]) - float(hh["pad_height_mm"])   # 3.4 mm sidevæg over pude
    n_sup = int(hh["supports"])                      # 2

    def zone_air_c(d: float) -> float:
        return t_amb + d * dt_ss                     # zoneluft ved PWM-duty d (0..1)

    def res_body_rise_k(d: float) -> float:
        return d * p_heater * r_th_res_amb           # modstandslegemets overtemp. over zoneluft

    f_cap = 0.60        # ANTAGELSE: endekappen kører ved 60 % af legemets overtemperatur (SKAL måles m. termoelement)
    h_contact = 800.0   # W/(m^2 K) tør kontakt keramik/PETG (konservativt)
    h_cw = 25.0         # W/(m^2 K) modstand -> sadelvæg (1,5 mm luft + stråling)
    k_petg_eff = 0.20   # W/(m K) PETG med 25 % gyroid/2 mm vægge
    h_conv = 8.0        # W/(m^2 K) naturlig konvektion + stråling fra støtten
    a_pad_m2 = (pad_area_mm2 / n_sup) * 1e-6                       # pr. støtte
    a_wall_m2 = 2.0 * sup_len_mm * wall_above_pad_mm * 1e-6        # begge sidevægge pr. støtte
    g_in = h_contact * a_pad_m2 + h_cw * a_wall_m2                 # modstand -> støtte [W/K]
    a_post_m2 = ((sup_len_mm + lip_mm) * post_w_mm) * 1e-6
    p_post_m = 2.0 * ((sup_len_mm + lip_mm) + post_w_mm) * 1e-3
    m_fin = math.sqrt(h_conv * p_post_m / (k_petg_eff * a_post_m2))
    g_fin = math.sqrt(h_conv * p_post_m * k_petg_eff * a_post_m2) * math.tanh(m_fin * post_h_mm * 1e-3)
    frac_post = (1.0 / g_fin) / ((1.0 / g_in) + (1.0 / g_fin))      # andel af endekap-overtemp. der når støttens top

    def t_post_c(d: float) -> float:
        return zone_air_c(d) + frac_post * f_cap * res_body_rise_k(d)

    d_cap = heater_cap_pct / 100.0
    t_res_surf_max = zone_air_c(1.0) + res_body_rise_k(1.0)          # legemet ved 100 % PWM (~155 °C)
    t_res_surf_cap = zone_air_c(d_cap) + res_body_rise_k(d_cap)      # legemet ved firmware-loft
    t_petg_contact = t_post_c(1.0)                   # støttens top ved 100 % PWM (worst-case)
    t_post_cap = t_post_c(d_cap)                     # ... ved firmware-duty-loft
    margin_petg_contact_k = t_petg_hdt_min - t_petg_contact
    margin_post_cap_k = t_petg_hdt_min - t_post_cap
    margin_fuse_cap_k = t_fuse - t_post_cap          # afstand mellem normal drift og termosikringens udløsning
    margin_fw_pla_k = t_pla_tg - t_fw_cutoff
    margin_fw_petg_k = t_petg_hdt_min - t_fw_cutoff
    margin_ss_fw_k = t_fw_cutoff - t_ss
    # DHT22 måler luften: ved 100 % PWM ser den kun t_ss, mens støtten er t_petg_contact (> t_ss + margin)
    dht_blind_k = t_petg_contact - t_ss              # så meget varmere end DHT22-aflæsningen er PETG-støtten
    duty_fuse_trip_pct = 100.0 * max(d for d in [i / 1000.0 for i in range(0, 1001)] if t_post_c(d) <= t_fuse)

    # =========================================================================
    # 4. Mekanisk styrkekontrol (4 mm PETG/PLA+ væg-knækning & dæk-bøjning)
    # =========================================================================
    e_pla_fdm = 2200.0                               # MPa (konservativ FDM-værdi)
    e_petg_fdm = 1600.0                              # MPa
    sigma_allow_pla = 35.0                           # MPa (konservativ bøjningsflydespænding)

    # 4a. Euler-knækning af 4 mm sidevæg/gavl (b_eff = 100 mm efter 50 mm vindue, L = 105 mm)
    b_wall_eff = 100.0                               # mm
    l_wall_buck = float(env["ground_h"]) + float(env["upper_wall_h"])  # 105.0 mm
    i_wall_mm4 = (b_wall_eff * (wall_t_mm ** 3)) / 12.0  # 533.3 mm^4
    f_cr_wall_n = (math.pi ** 2) * e_pla_fdm * i_wall_mm4 / (l_wall_buck ** 2)  # 1050.4 N
    f_wall_hand_n = 12.5                             # N pr. gavl (25 N total håndtryk + tag)
    f_wall_op_n = 2.5                                # N pr. gavl (tag + 1. sal egenvægt)
    sf_buck_hand = f_cr_wall_n / f_wall_hand_n       # 84.0
    sf_buck_op = f_cr_wall_n / f_wall_op_n           # 420.2

    # 4b. Bøjning af 4 mm etagedæk (Stue-spænd 115 mm, bredde 142 mm, simpelt understøttet)
    l_span_mm = zone_x_mm                            # 115.0 mm
    b_floor_mm = zone_y_mm                           # 142.0 mm
    i_floor_mm4 = (b_floor_mm * (floor_t_mm ** 3)) / 12.0  # 757.3 mm^4
    w_floor_mm3 = (b_floor_mm * (floor_t_mm ** 2)) / 6.0   # 378.7 mm^3

    f_floor_hand_n = 20.0                            # N konservativ punktlast (håndtryk + udstyr)
    f_floor_op_n = 5.0                               # N driftlast (varme + blæser + sensorer)
    m_floor_hand_nmm = (f_floor_hand_n * l_span_mm) / 4.0  # 575.0 Nmm
    sigma_floor_hand_mpa = m_floor_hand_nmm / w_floor_mm3  # 1.52 MPa
    sf_bend_hand = sigma_allow_pla / sigma_floor_hand_mpa  # 23.1
    sf_bend_op = sf_bend_hand * (f_floor_hand_n / f_floor_op_n)  # 92.2
    delta_floor_mm = (f_floor_hand_n * (l_span_mm ** 3)) / (48.0 * e_pla_fdm * i_floor_mm4)
    delta_limit_mm = l_span_mm / 200.0               # 0.58 mm (L/200)

    # =========================================================================
    # 5. Skriv generated_values.tex (SSOT LaTeX-makroer)
    # =========================================================================
    macros = {
        "ProjCode": proj["code"],
        "ProjRev": f"Rev {proj['revision']}",
        "ProjDate": proj["date"],
        # Power & INA219
        "ValVsup": fmt_dk(v_sup, 1),
        "ValIpsuMax": fmt_dk(i_psu_max, 1),
        "ValPpsuMax": fmt_dk(p_psu_max, 1),
        "ValVbuck": fmt_dk(v_buck, 2),
        "ValEtaBuck": fmt_dk(eta_buck * 100.0, 0),
        "ValRheater": fmt_dk(r_heater, 1),
        "ValPheater": fmt_dk(p_heater, 2),
        "ValIheater": fmt_dk(i_heater, 2),
        "ValPfan": fmt_dk(p_fan, 2),
        "ValIfan": fmt_dk(i_fan, 2),
        "ValPtwelveDir": fmt_dk(p_12v_direct, 2),
        "ValItwelveDir": fmt_dk(i_12v_direct, 2),
        "ValIespFive": fmt_dk(i_esp32_5v, 2),
        "ValIledsFive": fmt_dk(i_leds_5v, 2),
        "ValIservosFive": fmt_dk(i_servos_5v, 2),
        "ValNservo": f"{n_servo}",
        "ValIservoMove": fmt_dk(i_servo_move, 2),
        "ValIservoStall": fmt_dk(i_servo_stall, 2),
        "ValIservosMoveFive": fmt_dk(i_servos_move_5v, 2),
        "ValIlogicFive": fmt_dk(i_logic_5v, 2),
        "ValIbuckRating": fmt_dk(i_buck_rating, 1),
        "ValBuckUtilSingle": fmt_dk(single_buck_util_pct, 0),
        "ValBuckUtilLogic": fmt_dk(util_buck_logic_pct, 0),
        "ValBuckUtilServo": fmt_dk(util_buck_servo_pct, 0),
        "ValPpeakNormal": fmt_dk(p_12v_normal, 2),
        "ValIpeakNormal": fmt_dk(i_12v_normal, 2),
        "ValPsuMarginNormal": fmt_dk(psu_margin_normal_pct, 1),
        "ValIshed": fmt_dk(i_shed_a, 1),
        "ValHeaterCap": fmt_dk(heater_cap_pct, 0),
        "ValIfivePeak": fmt_dk(i_5v_peak, 2),
        "ValPfivePeak": fmt_dk(p_5v_peak, 2),
        "ValPbuckIn": fmt_dk(p_buck_in, 2),
        "ValPbuckLoss": fmt_dk(p_buck_loss, 2),
        "ValIbuckIn": fmt_dk(i_buck_in, 2),
        "ValPpeak": fmt_dk(p_12v_peak, 1),
        "ValPpeakExact": fmt_dk(p_12v_peak, 2),
        "ValIpeak": fmt_dk(i_12v_peak, 2),
        "ValPsuMargin": fmt_dk(psu_margin_pct, 1),
        "ValPtyp": fmt_dk(p_12v_typ, 2),
        "ValItyp": fmt_dk(i_12v_typ, 2),
        "ValRshunt": fmt_dk(r_shunt, 2),
        "ValIinaMax": fmt_dk(i_ina_max, 2),
        "ValVshuntPeak": fmt_dk(v_shunt_peak_mv, 1),
        "ValVdropPct": fmt_dk(v_drop_pct, 2),
        "ValPshuntPeak": fmt_dk(p_shunt_peak_w, 3),
        "ValPshuntPsu": fmt_dk(p_shunt_psu_w, 2),
        "ValSfShunt": fmt_dk(sf_shunt_power, 1),
        "ValInaUtil": fmt_dk(ina_util_pct, 1),
        "ValInaRes": fmt_dk(ina_res_ma, 2),
        "ValPmosfet": fmt_dk(p_mosfet_mw, 1),
        # Thermal PID plant
        "ValZoneX": fmt_dk(zone_x_mm, 0),
        "ValZoneY": fmt_dk(zone_y_mm, 0),
        "ValZoneZ": fmt_dk(zone_z_mm, 0),
        "ValZoneVol": fmt_dk(zone_vol_l, 2),
        "ValMairG": fmt_dk(m_air_g, 2),
        "ValCair": fmt_dk(c_air, 2),
        "ValCres": fmt_dk(c_res, 2),
        "ValCwallTot": fmt_dk(c_wall_tot, 0),
        "ValCwallEff": fmt_dk(c_wall_eff, 1),
        "ValCeff": fmt_dk(c_eff, 1),
        "ValAwall": fmt_dk(a_wall_m2, 4),
        "ValUwall": fmt_dk(u_wall, 2),
        "ValGwall": fmt_dk(g_wall, 3),
        "ValGinf": fmt_dk(g_inf, 3),
        "ValGtot": fmt_dk(g_tot, 3),
        "ValRthZone": fmt_dk(r_th_zone, 2),
        "ValTamb": fmt_dk(t_amb, 1),
        "ValDtSS": fmt_dk(dt_ss, 1),
        "ValTss": fmt_dk(t_ss, 1),
        "ValTauHeat": fmt_dk(tau_heat_s, 1),
        "ValKpPlant": fmt_dk(kp_plant, 3),
        "ValQfanFree": fmt_dk(q_fan_free_ls, 2),
        "ValQfanEff": fmt_dk(q_fan_eff_ls, 2),
        "ValQfanLmin": fmt_dk(q_fan_eff_lmin, 1),
        "ValAcMin": fmt_dk(ac_per_min, 1),
        "ValAch": f"{ach_per_h:.0f}",
        "ValGfan": fmt_dk(g_fan, 2),
        "ValTauCool": fmt_dk(tau_cool_s, 1),
        # Thermal safety
        "ValResDerat": fmt_dk(res_derating_pct, 1),
        "ValTresSurf": fmt_dk(t_res_surf_max, 0),
        "ValTresSurfCap": fmt_dk(t_res_surf_cap, 0),
        "ValTfuse": fmt_dk(t_fuse, 0),
        "ValFcap": fmt_dk(f_cap * 100.0, 0),
        "ValGapFloor": fmt_dk(gap_floor_mm, 1),
        "ValGapRail": fmt_dk(gap_rail_mm, 1),
        "ValPadArea": fmt_dk(pad_area_mm2, 2),
        "ValTpostCap": fmt_dk(t_post_cap, 1),
        "ValMarginPostCap": fmt_dk(margin_post_cap_k, 1),
        "ValMarginFuseCap": fmt_dk(margin_fuse_cap_k, 1),
        "ValDhtBlind": fmt_dk(dht_blind_k, 1),
        "ValDutyFuse": fmt_dk(duty_fuse_trip_pct, 0),
        "ValTpetgMin": fmt_dk(t_petg_hdt_min, 0),
        "ValTpetgMax": fmt_dk(t_petg_hdt_max, 0),
        "ValTplaTg": fmt_dk(t_pla_tg, 0),
        "ValTfwCut": fmt_dk(t_fw_cutoff, 1),
        "ValTpetgCont": fmt_dk(t_petg_contact, 1),
        "ValMarginPetg": fmt_dk(margin_petg_contact_k, 1),
        "ValMarginFwPla": fmt_dk(margin_fw_pla_k, 1),
        "ValMarginFwPetg": fmt_dk(margin_fw_petg_k, 1),
        "ValMarginSsFw": fmt_dk(margin_ss_fw_k, 1),
        # Structural
        "ValWallT": fmt_dk(wall_t_mm, 1),
        "ValEpla": f"{e_pla_fdm:.0f}",
        "ValEpetg": f"{e_petg_fdm:.0f}",
        "ValSigmaAllow": fmt_dk(sigma_allow_pla, 1),
        "ValBwallEff": fmt_dk(b_wall_eff, 0),
        "ValLwallBuck": fmt_dk(l_wall_buck, 0),
        "ValIwall": fmt_dk(i_wall_mm4, 1),
        "ValFcrWall": fmt_dk(f_cr_wall_n, 0),
        "ValFwallHand": fmt_dk(f_wall_hand_n, 1),
        "ValFwallOp": fmt_dk(f_wall_op_n, 1),
        "ValSfBuckHand": fmt_dk(sf_buck_hand, 1),
        "ValSfBuckOp": fmt_dk(sf_buck_op, 0),
        "ValLspan": fmt_dk(l_span_mm, 0),
        "ValBfloor": fmt_dk(b_floor_mm, 0),
        "ValIfloor": fmt_dk(i_floor_mm4, 1),
        "ValWfloor": fmt_dk(w_floor_mm3, 1),
        "ValFfloorHand": fmt_dk(f_floor_hand_n, 1),
        "ValFfloorOp": fmt_dk(f_floor_op_n, 1),
        "ValMfloorHand": fmt_dk(m_floor_hand_nmm, 1),
        "ValSigmaFloor": fmt_dk(sigma_floor_hand_mpa, 2),
        "ValSfBendHand": fmt_dk(sf_bend_hand, 1),
        "ValSfBendOp": fmt_dk(sf_bend_op, 1),
        "ValDeltaFloor": fmt_dk(delta_floor_mm, 2),
        "ValDeltaLimit": fmt_dk(delta_limit_mm, 2),
    }

    lines = [
        "% =============================================================================",
        "% AUTO-GENERERET AF calc_thermal_and_strength.py — REDIGER IKKE MANUELT",
        f"% Kilde: {params_path.name} ({proj['code']} Rev {proj['revision']})",
        "% =============================================================================",
    ]
    for key, val in macros.items():
        lines.append(f"\\newcommand{{\\{key}}}{{{val}}}")

    out_tex_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # =========================================================================
    # 6. SSOT-sync: YAML-værdier SKAL matche beregningen 1:1 (ellers EXIT 1)
    # =========================================================================
    sync = [
        ("living_zone_volume_l", float(elec["living_zone_volume_l"]), zone_vol_l, 0.005),
        ("estimated_thermal_tau_s", float(elec["estimated_thermal_tau_s"]), tau_heat_s, 0.5),
        ("peak_12v_current_normal_a", float(elec["peak_12v_current_normal_a"]), i_12v_normal, 0.005),
        ("peak_12v_power_normal_w", float(elec["peak_12v_power_normal_w"]), p_12v_normal, 0.05),
        ("peak_12v_current_a (3x stall)", float(elec["peak_12v_current_a"]), i_12v_peak, 0.005),
        ("peak_12v_power_w (3x stall)", float(elec["peak_12v_power_w"]), p_12v_peak, 0.05),
        ("heater_power_w", float(elec["heater_power_w"]), p_heater, 0.005),
        ("heater_holder.post_temp_at_cap_c", float(hh["post_temp_at_duty_cap_c"]), t_post_cap, 0.1),
        ("heater_holder.post_temp_full_duty_c", float(hh["post_temp_full_duty_c"]), t_petg_contact, 0.1),
    ]
    sync_fail = []
    print("SSOT-sync (YAML vs. beregning):")
    for name, y, c, tol in sync:
        ok = abs(y - c) <= tol
        print(f"  [{'OK ' if ok else 'FEJL'}] {name:38s} YAML={y:9.3f}  beregnet={c:9.3f}")
        if not ok:
            sync_fail.append(name)

    # Konsol-opsummering
    print(f"[OK] Skrev {len(macros)} SSOT-makroer til {out_tex_path}")
    print(f"  12V normal:  {p_12v_normal:.2f} W / {i_12v_normal:.2f} A (3 servoer i bevægelse; PSU-margin {psu_margin_normal_pct:.1f} %)")
    print(f"  12V worst:   {p_12v_peak:.2f} W / {i_12v_peak:.2f} A (3 servoer i STALL; PSU-margin {psu_margin_pct:.1f} %) -> PSU på grænsen")
    print(f"  5V skinner:  logik {i_logic_5v:.2f} A ({util_buck_logic_pct:.0f} % af {i_buck_rating:.0f} A) | servo {i_servos_stall_5v:.2f} A ({util_buck_servo_pct:.0f} %) | "
          f"EN regulator ville være {i_5v_peak:.2f} A ({single_buck_util_pct:.0f} %) -> to separate LM2596S kræves")
    print(f"  INA219:      V_shunt={v_shunt_peak_mv:.1f} mV, P_shunt={p_shunt_peak_w:.3f} W (I_max={i_ina_max:.2f} A)")
    print(f"  Stue-zone:   {zone_vol_l:.2f} L, dT_ss={dt_ss:.1f} K (T_ss={t_ss:.1f} C), tau_heat={tau_heat_s:.1f} s")
    print(f"  4010 Blæser: {q_fan_eff_lmin:.1f} L/min -> {ac_per_min:.1f} skift/min ({ach_per_h:.0f} ACH), tau_cool={tau_cool_s:.1f} s")
    print(f"  HOUSE_12a:   luftspalte {gap_floor_mm:.1f} mm (gulv) / {gap_rail_mm:.1f} mm (holder), kontakt {pad_area_mm2:.2f} mm2; "
          f"legeme {t_res_surf_max:.0f} C @100 %, {t_res_surf_cap:.0f} C @{heater_cap_pct:.0f} %")
    print(f"  PETG-støtte: {t_petg_contact:.1f} C @100 % (margin {margin_petg_contact_k:.1f} K til HDT {t_petg_hdt_min:.0f} C) | "
          f"{t_post_cap:.1f} C @{heater_cap_pct:.0f} % (margin {margin_post_cap_k:.1f} K) | termosikring {t_fuse:.0f} C trips ved duty > {duty_fuse_trip_pct:.0f} %")
    print(f"  ADVARSEL:    DHT22 måler kun rumluft ({t_ss:.1f} C @100 %); PETG-støtten er {dht_blind_k:.1f} K varmere -> uafhængig termosikring KRÆVES før ubemandet drift")
    print(f"  FW cutoff (luft): {t_fw_cutoff:.1f} C — beskytter IKKE holderen; frontdæksel forudsat lukket i zonemodellen")
    print(f"  Struktur:    Knækning SF={sf_buck_hand:.1f} (25 N), Bøjning SF={sf_bend_hand:.1f} (20 N, d={delta_floor_mm:.2f} mm)")
    if sync_fail:
        print(f"[FEJL] YAML ude af sync med beregning: {', '.join(sync_fail)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
