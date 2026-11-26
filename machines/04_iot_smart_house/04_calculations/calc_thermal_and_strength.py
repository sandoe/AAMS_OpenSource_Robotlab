#!/usr/bin/env python3
"""
AAMS Pakke 4 — IoT Smart House (AAMS-IOT-200)
Single Source of Truth (SSOT) Termisk, Elektrisk & Mekanisk Beregningsscript.

Læser alle geometriske og elektriske parametre fra ../_generator/house_params.yaml,
udfører fuld dimensions- og sikkerhedsverifikation og eksporterer LaTeX-makroer til
generated_values.tex.
"""

from __future__ import annotations

import math
from pathlib import Path
import yaml


def fmt_dk(value: float, decimals: int = 2) -> str:
    """Formater tal med dansk decimalkomma beskyttet til LaTeX math-mode ({,})."""
    formatted = f"{value:.{decimals}f}"
    return formatted.replace(".", "{,}")


def main() -> None:
    here = Path(__file__).resolve().parent
    params_path = here.parent / "_generator" / "house_params.yaml"
    out_tex_path = here / "generated_values.tex"

    with params_path.open("r", encoding="utf-8") as f:
        params = yaml.safe_load(f)

    proj = params["project"]
    env = params["envelope_mm"]
    elec = params["electrical_and_thermal"]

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
    p_heater = (v_sup ** 2) / r_heater               # 5.333 W
    i_heater = v_sup / r_heater                      # 0.444 A

    p_fan = float(elec["fan_4010_power_w"])          # 1.20 W
    i_fan = p_fan / v_sup                            # 0.100 A

    p_12v_direct = p_heater + p_fan                  # 6.533 W
    i_12v_direct = i_heater + i_fan                  # 0.544 A

    # 5,00 V DC skinne (peak samtidig belastning — Rev C: 20x WS2812B med 60% firmware-cap)
    i_esp32_5v = 0.30   # ESP32 Wi-Fi TX peak + I2C sensorer + PIR + buzzer
    i_leds_5v = 0.72    # 20x WS2812B i 6 rum @ 60% firmware-cap (~36 mA/LED)
    i_servos_5v = 0.54  # 2x SG90 samtidig bevægelse/spids
    i_5v_peak = i_esp32_5v + i_leds_5v + i_servos_5v  # 1.56 A
    p_5v_peak = v_buck * i_5v_peak                    # 6.60 W

    p_buck_in = p_5v_peak / eta_buck                 # 7.765 W
    p_buck_loss = p_buck_in - p_5v_peak              # 1.165 W
    i_buck_in = p_buck_in / v_sup                    # 0.647 A

    # Samlet 12 V peak-belastning
    p_12v_peak = p_12v_direct + p_buck_in            # 14.30 W
    i_12v_peak = p_12v_peak / v_sup                  # 1.19 A
    psu_margin_pct = (1.0 - i_12v_peak / i_psu_max) * 100.0  # 40.4 %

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
    # 2. Termisk PID-anlægsmodel (Stue-zone 115 x 142 x 66 mm ≈ 1,08 L)
    # =========================================================================
    wall_t_mm = float(env["wall_thickness"])         # 4.0 mm
    floor_t_mm = float(env["floor_thickness"])       # 4.0 mm
    depth_y_mm = float(env["depth_y"])               # 150.0 mm
    ground_h_mm = float(env["ground_h"])             # 70.0 mm

    zone_x_mm = 100.0                                # Stuebredde Rev C (100 mm x 172 mm x 71 mm = 1,22 L)
    zone_y_mm = depth_y_mm - 2.0 * wall_t_mm         # 172.0 mm
    zone_z_mm = ground_h_mm - floor_t_mm             # 71.0 mm
    zone_vol_m3 = (zone_x_mm * zone_y_mm * zone_z_mm) * 1e-9
    zone_vol_l = zone_vol_m3 * 1000.0                # 1.078 L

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
    m_res_kg = 0.011                                 # 11 g keramik/cement
    cp_res = 880.0                                   # J/(kg*K)
    c_res = m_res_kg * cp_res                        # 9.68 J/K
    f_wall_skin = 0.022                              # ~2.2% indre overfladelag ved tau~90 s
    c_wall_eff = f_wall_skin * c_wall_tot            # 11.6 J/K
    c_eff = c_air + c_res + c_wall_eff               # 22.6 J/K

    # Termisk transmissionstab gennem 4 mm PLA+ vægge + infiltration (lukket spjæld)
    h_in = 6.0                                       # W/(m^2*K)
    h_out = 8.0                                      # W/(m^2*K)
    r_wall_spec = (1.0 / h_in) + ((wall_t_mm * 1e-3) / k_pla) + (1.0 / h_out)
    u_wall = 1.0 / r_wall_spec                       # 3.10 W/(m^2*K)
    g_wall = u_wall * a_wall_m2                      # 0.183 W/K
    g_inf = 0.065                                    # W/K (overføringsåbning + kabelskakt)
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
    r_th_res_amb = 21.0                              # K/W (10 W cementmodstand i fri luft)
    t_res_surf_max = t_ss + p_heater * r_th_res_amb  # ~155.5 °C på keramikoverfladen
    t_petg_hdt_min = 75.0                            # °C (PETG HDT 75-80 °C)
    t_petg_hdt_max = 80.0                            # °C
    t_pla_tg = 60.0                                  # °C (PLA+ glasovergang)
    t_fw_cutoff = 55.0                               # °C (BME280 hard cutoff)
    # PETG-standoff kontaktpunkt (punktberøring ved endekapper m. 10 mm luftspalte til gulv)
    t_petg_contact = t_ss + 0.18 * (t_res_surf_max - t_ss)  # ~63.7 °C
    margin_petg_contact_k = t_petg_hdt_min - t_petg_contact # 11.3 K
    margin_fw_pla_k = t_pla_tg - t_fw_cutoff                # 5.0 K
    margin_fw_petg_k = t_petg_hdt_min - t_fw_cutoff         # 20.0 K
    margin_ss_fw_k = t_fw_cutoff - t_ss                     # 11.5 K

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

    # Konsol-opsummering
    print(f"[OK] Skrev {len(macros)} SSOT-makroer til {out_tex_path}")
    print(f"  12V Peak:    {p_12v_peak:.2f} W / {i_12v_peak:.2f} A (PSU margin: {psu_margin_pct:.1f}%)")
    print(f"  INA219:      V_shunt={v_shunt_peak_mv:.1f} mV, P_shunt={p_shunt_peak_w:.3f} W (I_max={i_ina_max:.2f} A)")
    print(f"  Stue-zone:   {zone_vol_l:.2f} L, dT_ss={dt_ss:.1f} K (T_ss={t_ss:.1f} C), tau_heat={tau_heat_s:.1f} s")
    print(f"  4010 Blæser: {q_fan_eff_lmin:.1f} L/min -> {ac_per_min:.1f} skift/min ({ach_per_h:.0f} ACH), tau_cool={tau_cool_s:.1f} s")
    print(f"  Termisk sik: PETG kontakt={t_petg_contact:.1f} C (margin {margin_petg_contact_k:.1f} K til 75 C), FW cutoff={t_fw_cutoff:.1f} C")
    print(f"  Struktur:    Knækning SF={sf_buck_hand:.1f} (25 N), Bøjning SF={sf_bend_hand:.1f} (20 N, d={delta_floor_mm:.2f} mm)")


if __name__ == "__main__":
    main()
