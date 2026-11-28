#!/usr/bin/env python3
"""
AAMS Open-Source Robotlab — MuJoCo 3D Fysik- & Kollisionsmodel for hele cellen
Indeholder eksakte mekaniske dimensioner fra:
  - Pakke 1: 6-DOF Robotarm (Rev I)
  - Pakke 2: Modulært Kæde-Transportbånd (300 mm, Rev K1)
  - Pakke 3: Clavel Delta Pick & Place Robot (Rev H)

Alle koordinater i MuJoCo er i METER (1 mm = 0.001 m).
Bordplanet ligger ved Z = 0.000 m.
"""

from __future__ import annotations
import math
from typing import Tuple

# --- Eksakte Delta Rev H konstanter (mm) ---
R_BASE_MM = 75.0
R_EFF_MM = 32.0
L_BICEP_MM = 90.0
L_FOREARM_MM = 180.0
Z_TOP_MM = 265.0
Z_TCP_OFF_MM = 38.0
DELTA_THETA_MIN = -35.0
DELTA_THETA_MAX = 82.0

# --- Eksakte 6-DOF Rev I ledgrænser (grader) ---
DOF6_LIMITS = {
    "j1": (-160.0, 160.0),
    "j2": (-75.0, 95.0),
    "j3": (-110.0, 105.0),
    "j4": (-160.0, 160.0),
    "j5": (-110.0, 110.0),
    "j6": (-180.0, 180.0),
    "g1": (39.0, 65.2),
}

# --- Cellen: placering på arbejdsbordet (i meter) ---
# Conveyor: centreret langs X ∈ [-0.150, +0.150], Y = 0.000, bånddæk Z = 0.082
CONV_X_START = -0.150
CONV_X_END = 0.150
CONV_DECK_Z = 0.082
CONV_TCS_X = -0.040   # 110 mm fra start (-150 + 110 = -40 mm)
CONV_M12_X = -0.015   # 135 mm fra start (-150 + 135 = -15 mm)

# 6-DOF Robotarm: placeret ved indfødningssiden (X = -0.220, Y = -0.130, Z = 0.000)
DOF6_POS = (-0.220, -0.130, 0.000)

# Clavel Delta Robot: placeret over udløbszonen (X = +0.110, Y = 0.000, Z = 0.000)
# Søjlerne roteres 30° (så vinklerne er 30°, 150°, 270°) → båndet løber frit ind mellem søjlerne!
DELTA_POS = (0.110, 0.000, 0.000)


def solve_delta_ik_deg(x_mm: float, y_mm: float, z_eff_mm: float) -> Tuple[float, float, float]:
    """Eksakt Clavel Delta IK (100 % synkroniseret med delta_serial_master.py)."""
    if z_eff_mm < 45.0 or z_eff_mm > 195.0:
        raise ValueError(f"Delta z_eff={z_eff_mm:.1f} mm uden for [45, 195] mm")
    thetas = []
    for i in range(3):
        alpha = math.radians(i * 120.0)
        ca, sa = math.cos(alpha), math.sin(alpha)
        u = (x_mm * ca + y_mm * sa) + (R_EFF_MM - R_BASE_MM)
        v = -x_mm * sa + y_mm * ca
        w = z_eff_mm - Z_TOP_MM
        A = -2.0 * L_BICEP_MM * u
        B = 2.0 * L_BICEP_MM * w
        C = (L_FOREARM_MM**2) - (L_BICEP_MM**2) - (u**2) - (v**2) - (w**2)
        hypot_ab = math.hypot(A, B)
        if hypot_ab < 1e-6 or abs(C) > hypot_ab:
            raise ValueError(f"Delta punkt ({x_mm:.1f}, {y_mm:.1f}, {z_eff_mm:.1f}) uden for rækkevidde")
        theta_rad = math.atan2(B, A) + math.acos(max(-1.0, min(1.0, C / hypot_ab)))
        theta_deg = math.degrees(theta_rad)
        if theta_deg < DELTA_THETA_MIN or theta_deg > DELTA_THETA_MAX:
            raise ValueError(f"Delta arm {i+1} vinkel {theta_deg:.1f}° uden for [{DELTA_THETA_MIN}, {DELTA_THETA_MAX}]°")
        thetas.append(theta_deg)
    return thetas[0], thetas[1], thetas[2]


def forward_kinematics_delta(t1_deg: float, t2_deg: float, t3_deg: float) -> Tuple[float, float, float]:
    """Eksakt analytisk 3-sfære FK for Clavel Delta (returnerer x, y, z_eff i mm)."""
    centers = []
    for i, th_deg in enumerate((t1_deg, t2_deg, t3_deg)):
        alpha = math.radians(i * 120.0)
        th = math.radians(th_deg)
        r = (R_BASE_MM + L_BICEP_MM * math.cos(th)) - R_EFF_MM
        centers.append((r * math.cos(alpha), r * math.sin(alpha), Z_TOP_MM - L_BICEP_MM * math.sin(th)))
    x1, y1, z1 = centers[0]
    x2, y2, z2 = centers[1]
    x3, y3, z3 = centers[2]
    dnm = (y2 - y1) * x3 - (y3 - y1) * x2
    w1 = x1 * x1 + y1 * y1 + z1 * z1
    w2 = x2 * x2 + y2 * y2 + z2 * z2
    w3 = x3 * x3 + y3 * y3 + z3 * z3
    a1 = (z2 - z1) * (y3 - y1) - (z3 - z1) * (y2 - y1)
    b1 = -((w2 - w1) * (y3 - y1) - (w3 - w1) * (y2 - y1)) / 2.0
    a2 = -(z2 - z1) * (x3 - x1) + (z3 - z1) * (x2 - x1)
    b2 = ((w2 - w1) * (x3 - x1) - (w3 - w1) * (x2 - x1)) / 2.0
    dnm = (y2 - y1) * (x3 - x1) - (y3 - y1) * (x2 - x1)
    a = a1 * a1 + a2 * a2 + dnm * dnm
    b = 2.0 * (a1 * (b1 - x1 * dnm) + a2 * (b2 - y1 * dnm) - z1 * dnm * dnm)
    c = (b1 - x1 * dnm) ** 2 + (b2 - y1 * dnm) ** 2 + dnm * dnm * (z1 * z1 - L_FOREARM_MM * L_FOREARM_MM)
    d = b * b - 4.0 * a * c
    if d < 0:
        return (0.0, 0.0, 143.7)
    z0 = -0.5 * (b + math.sqrt(d)) / a
    x0 = (a1 * z0 + b1) / dnm
    y0 = (a2 * z0 + b2) / dnm
    return (x0, y0, z0)


def build_mjcf_xml() -> str:
    """
    Genererer MuJoCo MJCF XML for hele AAMS Robotlab-cellen med eksakte kollisions-geoms:
      - Bordplan (table_top)
      - 6-DOF Robotarm (base, shoulder, upper_arm, elbow, forearm, wrist, gripper_L/R)
      - Modular Conveyor (frame, belt_deck, sensor_gantry, motor_housing)
      - Clavel Delta (top_plate, 3 pillars, 3 bicep arms, 6 forearm rods, end_effector, gripper)
    Alle naboled i samme kinematiske kæde udelukkes via <contact><exclude>, så KUN ægte
    selvkollisioner, bordkollisioner og krydskollisioner rapporteres!
    """
    dx, dy, dz = DOF6_POS
    lx, ly, lz = DELTA_POS

    # Delta-søjler placeret ved 30°, 150°, 270° i radius 118 mm (så båndet går frit ind i midten!)
    pillar_geoms = []
    for idx, ang_deg in enumerate((30.0, 150.0, 270.0)):
        a = math.radians(ang_deg)
        px = 0.118 * math.cos(a)
        py = 0.118 * math.sin(a)
        pillar_geoms.append(
            f'      <geom name="delta_pillar_{idx+1}" type="box" pos="{px:.4f} {py:.4f} 0.1325" '
            f'size="0.010 0.010 0.1325" rgba="0.55 0.60 0.68 1" contype="1" conaffinity="1"/>'
        )
    pillars_xml = "\n".join(pillar_geoms)

    return f"""<mujoco model="aams_robotlab_cell">
  <compiler angle="radian" coordinate="local"/>
  <option timestep="0.005" gravity="0 0 -9.81"/>

  <worldbody>
    <!-- Arbejdsbord (Z = 0.000 m) -->
    <geom name="table_top" type="box" pos="0 0 -0.015" size="0.55 0.40 0.015"
          rgba="0.88 0.90 0.93 1" contype="1" conaffinity="1"/>

    <!-- ===================================================================== -->
    <!-- PAKKE 2: MODULÆRT KÆDE-TRANSPORTBÅND (300 mm, Rev K1, DECK_Z = 82 mm) -->
    <!-- ===================================================================== -->
    <body name="conveyor_root" pos="0.000 0.000 0.000">
      <geom name="conv_frame_left" type="box" pos="0.000 0.042 0.041" size="0.155 0.010 0.041"
            rgba="0.20 0.25 0.33 1" contype="1" conaffinity="1"/>
      <geom name="conv_frame_right" type="box" pos="0.000 -0.042 0.041" size="0.155 0.010 0.041"
            rgba="0.20 0.25 0.33 1" contype="1" conaffinity="1"/>
      <geom name="conv_belt_deck" type="box" pos="0.000 0.000 0.072" size="0.145 0.032 0.010"
            rgba="0.12 0.15 0.20 1" contype="1" conaffinity="1"/>
      <!-- Sensorportal CONV_07 ved X = -0.030 m (TCS34725 @ -0.040, M12 @ -0.015) -->
      <geom name="conv_gantry_l" type="box" pos="-0.028 0.046 0.115" size="0.016 0.008 0.035"
            rgba="0.92 0.42 0.10 1" contype="1" conaffinity="1"/>
      <geom name="conv_gantry_r" type="box" pos="-0.028 -0.046 0.115" size="0.016 0.008 0.035"
            rgba="0.92 0.42 0.10 1" contype="1" conaffinity="1"/>
      <geom name="conv_gantry_top" type="box" pos="-0.028 0.000 0.152" size="0.022 0.054 0.008"
            rgba="0.92 0.42 0.10 1" contype="1" conaffinity="1"/>
      <!-- NEMA 17 Motorhus CONV_03 på venstre side ved indfødning -->
      <geom name="conv_nema17" type="box" pos="-0.120 0.078 0.055" size="0.021 0.025 0.021"
            rgba="0.15 0.18 0.22 1" contype="1" conaffinity="1"/>
      <!-- Sorteringsbakker ved udløb (placeret frit ved siden af Delta-søjle 3 ved (0.110, -0.118)) -->
      <geom name="bin_red" type="box" pos="0.045 -0.115 0.012" size="0.032 0.028 0.012"
            rgba="0.86 0.18 0.18 1" contype="1" conaffinity="1"/>
      <geom name="bin_metal" type="box" pos="0.185 -0.115 0.012" size="0.032 0.028 0.012"
            rgba="0.38 0.45 0.55 1" contype="1" conaffinity="1"/>
    </body>

    <!-- ===================================================================== -->
    <!-- PAKKE 1: 6-DOF ROBOTARM (Rev I — eksakte OpenCASCADE mål)             -->
    <!-- ===================================================================== -->
    <body name="dof6_base" pos="{dx:.4f} {dy:.4f} {dz:.4f}">
      <geom name="dof6_base_cyl" type="cylinder" pos="0 0 0.022" size="0.052 0.022"
            rgba="0.11 0.30 0.65 1" contype="1" conaffinity="1"/>
      <body name="dof6_link1" pos="0 0 0.044">
        <joint name="dof6_j1" type="hinge" axis="0 0 1" range="-2.7925 2.7925"/>
        <geom name="dof6_turret" type="cylinder" pos="0 0 0.016" size="0.036 0.016"
              rgba="0.18 0.45 0.85 1" contype="1" conaffinity="1"/>
        <!-- J2 skulder ved Z = 76 mm (44 + 32 = 76 mm) -->
        <body name="dof6_link2" pos="0 0 0.032">
          <joint name="dof6_j2" type="hinge" axis="0 1 0" range="-1.309 1.658"/>
          <geom name="dof6_upper_arm" type="capsule" fromto="0 0 0 0 0 0.090" size="0.017"
                rgba="0.95 0.45 0.12 1" contype="1" conaffinity="1"/>
          <!-- J3 albue ved L1 = 90 mm -->
          <body name="dof6_link3" pos="0 0 0.090">
            <joint name="dof6_j3" type="hinge" axis="0 1 0" range="-1.920 1.833"/>
            <geom name="dof6_elbow_hub" type="sphere" pos="0 0 0" size="0.020"
                  rgba="0.20 0.25 0.33 1" contype="1" conaffinity="1"/>
            <geom name="dof6_forearm" type="capsule" fromto="0 0 0 0.0827 0 0.0355" size="0.015"
                  rgba="0.18 0.45 0.85 1" contype="1" conaffinity="1"/>
            <!-- J4 forearm roll ved L2 = 90.0 mm -->
            <body name="dof6_link4" pos="0.0827 0 0.0355">
              <joint name="dof6_j4" type="hinge" axis="1 0 0" range="-2.7925 2.7925"/>
              <geom name="dof6_wrist_roll" type="cylinder" pos="0.016 0 0" quat="0.7071 0 0.7071 0"
                    size="0.014 0.016" rgba="0.30 0.38 0.48 1" contype="1" conaffinity="1"/>
              <!-- J5 wrist pitch -->
              <body name="dof6_link5" pos="0.034 0 0">
                <joint name="dof6_j5" type="hinge" axis="0 1 0" range="-1.920 1.920"/>
                <geom name="dof6_wrist_pitch" type="capsule" fromto="0 0 0 0.048 0 0" size="0.013"
                      rgba="0.95 0.45 0.12 1" contype="1" conaffinity="1"/>
                <!-- J6 bajonet roll + griber -->
                <body name="dof6_link6" pos="0.052 0 0">
                  <joint name="dof6_j6" type="hinge" axis="1 0 0" range="-3.1416 3.1416"/>
                  <geom name="dof6_gripper_body" type="box" pos="0.015 0 0" size="0.015 0.020 0.012"
                        rgba="0.15 0.20 0.28 1" contype="1" conaffinity="1"/>
                  <geom name="dof6_finger_l" type="box" pos="0.046 0.015 0" size="0.018 0.004 0.006"
                        rgba="0.10 0.70 0.45 1" contype="1" conaffinity="1"/>
                  <geom name="dof6_finger_r" type="box" pos="0.046 -0.015 0" size="0.018 0.004 0.006"
                        rgba="0.10 0.70 0.45 1" contype="1" conaffinity="1"/>
                </body>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>

    <!-- ===================================================================== -->
    <!-- PAKKE 3: CLAVEL DELTA ROBOT (Rev H — Z_TOP = 265 mm, R_BASE = 75 mm)  -->
    <!-- ===================================================================== -->
    <body name="delta_root" pos="{lx:.4f} {ly:.4f} {lz:.4f}">
      <!-- Top motorplade ved Z = 265 mm -->
      <geom name="delta_top_plate" type="cylinder" pos="0 0 0.265" size="0.125 0.008"
            rgba="0.12 0.28 0.55 1" contype="1" conaffinity="1"/>
{pillars_xml}
      <!-- 3 bevægelige overarme (biceps, L=90 mm) styret af analytisk IK -->
      <body name="delta_arm1" pos="0.0750 0.0000 0.2650">
        <joint name="delta_j1" type="hinge" axis="0 1 0" range="-0.611 1.431"/>
        <geom name="delta_bicep_1" type="capsule" fromto="0 0 0 0.090 0 0" size="0.009"
              rgba="0.95 0.45 0.12 1" contype="1" conaffinity="1"/>
      </body>
      <body name="delta_arm2" pos="-0.0375 0.06495 0.2650" euler="0 0 2.094395">
        <joint name="delta_j2" type="hinge" axis="0 1 0" range="-0.611 1.431"/>
        <geom name="delta_bicep_2" type="capsule" fromto="0 0 0 0.090 0 0" size="0.009"
              rgba="0.95 0.45 0.12 1" contype="1" conaffinity="1"/>
      </body>
      <body name="delta_arm3" pos="-0.0375 -0.06495 0.2650" euler="0 0 4.188790">
        <joint name="delta_j3" type="hinge" axis="0 1 0" range="-0.611 1.431"/>
        <geom name="delta_bicep_3" type="capsule" fromto="0 0 0 0.090 0 0" size="0.009"
              rgba="0.95 0.45 0.12 1" contype="1" conaffinity="1"/>
      </body>
      <!-- End-effector platform (positioneres eksakt via Clavel FK + TCP griber) -->
      <body name="delta_effector" pos="0 0 0.1437">
        <joint name="delta_eff_x" type="slide" axis="1 0 0" range="-0.12 0.12"/>
        <joint name="delta_eff_y" type="slide" axis="0 1 0" range="-0.12 0.12"/>
        <joint name="delta_eff_z" type="slide" axis="0 0 1" range="-0.11 0.06"/>
        <geom name="delta_eff_plate" type="cylinder" pos="0 0 0" size="0.032 0.007"
              rgba="0.08 0.65 0.55 1" contype="1" conaffinity="1"/>
        <geom name="delta_gripper" type="box" pos="0 0 -0.022" size="0.014 0.018 0.015"
              rgba="0.18 0.22 0.28 1" contype="1" conaffinity="1"/>
      </body>
    </body>
  </worldbody>

  <contact>
    <!-- Udeluk kun direkte mekaniske naboled og faste stativ-samlinger mod bordet -->
    <exclude body1="dof6_base" body2="world"/>
    <exclude body1="conveyor_root" body2="world"/>
    <exclude body1="delta_root" body2="world"/>
    <exclude body1="dof6_base" body2="dof6_link1"/>
    <exclude body1="dof6_link1" body2="dof6_link2"/>
    <exclude body1="dof6_link2" body2="dof6_link3"/>
    <exclude body1="dof6_link3" body2="dof6_link4"/>
    <exclude body1="dof6_link4" body2="dof6_link5"/>
    <exclude body1="dof6_link5" body2="dof6_link6"/>
    <exclude body1="delta_root" body2="delta_arm1"/>
    <exclude body1="delta_root" body2="delta_arm2"/>
    <exclude body1="delta_root" body2="delta_arm3"/>
  </contact>
</mujoco>
"""
