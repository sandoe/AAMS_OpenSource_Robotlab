#!/usr/bin/env python3
"""
AAMS Pakke 5 SCARA (Rev A, direkte-drev J1/J2/J4) — styrke- og momentverifikation.

Nominel nyttelast 0,100 kg, a_max = 1,5 m/s^2 (TCP, vandret og lodret). Alle SF skal være >= 1,50.
Der er INGEN Ø8x60 stift/J-lejer i designet (servo-udgangen er koaksial med leddet), så stiftkriteriet
er erstattet af horn-bolte, servo-moment, armbjælke og Z-spindel. Servoens interne udgangslejes
momentrating er IKKE specificeret af producenten og er derfor ikke beregnet her.

!! BEGRÆNSNING (ÆRLIG NOTE) — DIREKTE-DREV UDGANGSLEJE & VANDRING !!
 * MG996R's interne udgangsleje (bøsning/kuglelejer i plastik/metal-hus) bærer HELE armlasten (bøjningsmoment +
   aksiallast) fordi der ikke er nogen ekstern J-lejring. Producenten oplyser INGEN tilladt bøjnings-/radial-last,
   så lejet kan ikke verificeres her -> hold nyttelast <= 100 g (undervisningsbrug) og undgå stød/overbelastning.
 * MG996R-batches varierer i mekanisk vandring mellem ca. 159° og 180°. Verificér faktisk vandring ved indkøb
   (J2 kræver 165°: -135..+30°) og kalibrér endepunkter før samling.

Hornsamling (som modelleret i CAD): 4x M3 gennemgangshuller Ø3,3 mm i PETG-armen -> bolte gevindskåret i
25T aluminiumshorn (6061-T6, 3,0 mm). Kontrol: bolt-forskydning, gevindudtræk i alu, PETG anlægstryk under bolthoved (m. Ø7 skive).
Bevægelsesprofil: quintic smoothstep a_max = 5,7735*dTheta/T^2 (kontrolleres mod firmware, 1350 ms / 90°).
Exit 0 = alle kriterier >= 1,50 og tangentialaccel <= 1,50 m/s^2.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import trimesh
import shapely
from shapely.ops import unary_union

STL = Path(__file__).resolve().parent.parent / "03_cad_and_drawings" / "stl"
G = 9.81
SF_MIN = 1.50
PAYLOAD = 0.100          # kg
A_MAX = 1.5              # m/s^2
RHO = 1.27e-3            # g/mm3 PETG
# Fyldfaktor kalibreret fra PrusaSlicer (4 perimeters, 30 % gyroid): sliced g / (solid volumen * rho)
SLICED_G = {"p1": 365.51, "p2": 198.69, "p3": 135.34}
L1, L2 = 0.150, 0.130


def vol_cm3(name):
    return trimesh.load(str(STL / name)).volume / 1000.0


def fill(vols, g):
    return g / (sum(vols) * 1.27)


f1 = fill([vol_cm3("SCARA_01_Base_Pedestal.stl"), vol_cm3("SCARA_02_Column_Top_Cap.stl"),
           vol_cm3("SCARA_03_Z_Carriage_Shoulder.stl")], SLICED_G["p1"])
f2 = fill([vol_cm3("SCARA_04_Upper_Arm_L1.stl"), vol_cm3("SCARA_05_Forearm_L2.stl"),
           vol_cm3("SCARA_06_Wrist_Tool_Flange.stl")], SLICED_G["p2"])
f3 = fill([vol_cm3(n) for n in ("SCARA_09_Electronics_Box_Base.stl", "SCARA_10_Electronics_Box_Lid.stl",
                                "SCARA_07_Mini_Parallel_Gripper_Body.stl", "SCARA_08_Gripper_Fingers_L_R.stl")] +
          [vol_cm3("SCARA_08_Gripper_Fingers_L_R.stl")], SLICED_G["p3"])


def mass_kg(name, f):
    return vol_cm3(name) * 1.27 * f / 1000.0


m_carriage = mass_kg("SCARA_03_Z_Carriage_Shoulder.stl", f1)
m_upper = mass_kg("SCARA_04_Upper_Arm_L1.stl", f2)
m_fore = mass_kg("SCARA_05_Forearm_L2.stl", f2)
m_flange = mass_kg("SCARA_06_Wrist_Tool_Flange.stl", f2)
m_grip = (mass_kg("SCARA_07_Mini_Parallel_Gripper_Body.stl", f3) + 2 * mass_kg("SCARA_08_Gripper_Fingers_L_R.stl", f3)
          + 0.009)                                  # + SG90 i griber
M_MG996R, M_SG90 = 0.055, 0.009
m_j1servo, m_j2servo, m_j4servo = M_MG996R, M_MG996R, M_SG90
m_horns = 0.020

results: list[tuple[str, float, str]] = []


def add(name, demand, capacity, unit):
    sf = capacity / demand
    results.append((name, sf, f"krav {demand:.4g} {unit} / kapacitet {capacity:.4g} {unit}"))


# ---------------------------------------------------------------- masser (punktmasser langs armen, J1-aksen = 0)
pts = [  # (masse kg, radius fra J1 m)
    (m_upper, 0.075),                       # overarm (tyngdepunkt ca. midt)
    (m_j2servo, L1),                        # J2-servo i overarmens spids
    (m_fore, L1 + 0.065 - 0.0),             # underarm (hænger under)
    (m_j4servo, L1 + L2),                   # J4 servo
    (m_flange, L1 + L2),
    (m_grip, L1 + L2),
    (PAYLOAD, L1 + L2),
]
m_arm_total = sum(m for m, _ in pts)
M_gravity_J1 = sum(m * r for m, r in pts) * G            # Nm tipmoment om vandret akse ved J1-hornet

print(f"Fyldfaktorer (PrusaSlicer-kalibreret): plade1 {f1:.3f}, plade2 {f2:.3f}, plade3 {f3:.3f}")
print(f"Masser: overarm {m_upper*1e3:.0f} g, underarm {m_fore*1e3:.0f} g, flange {m_flange*1e3:.0f} g, "
      f"griber {m_grip*1e3:.0f} g, vogn {m_carriage*1e3:.0f} g, nyttelast {PAYLOAD*1e3:.0f} g")

# ---------------------------------------------------------------- 1) J1 servo-moment (inertimoment * alfa)
I1 = (m_upper * (L1 ** 2 / 3.0) + m_j2servo * L1 ** 2 + m_fore * (L1 + 0.065) ** 2 +
      (m_j4servo + m_flange + m_grip + PAYLOAD) * (L1 + L2) ** 2)
alpha1 = A_MAX / (L1 + L2)                                # rad/s2 (tangential a ved fuld rækkevidde)
T_J1 = I1 * alpha1
T_MG996R_stall = 9.4 * 0.0980665                          # 4,8 V stall 9,4 kg·cm
T_MG996R_allow = 0.5 * T_MG996R_stall                     # 50 % kontinuerlig derating
add("J1 servo-moment (MG996R, 50 % derating)", T_J1, T_MG996R_allow, "Nm")

# J2
I2 = (m_fore * 0.065 ** 2 + (m_j4servo + m_flange + m_grip + PAYLOAD) * L2 ** 2)
alpha2 = A_MAX / L2
T_J2 = I2 * alpha2 + (I2 * alpha1 * 0.0)
add("J2 servo-moment (MG996R, 50 % derating)", T_J2, T_MG996R_allow, "Nm")

# J4: rotation af flange+griber+emne (emne 40x40 mm blok ~ r=0.02 m); alpha_J4 = 20 rad/s2
I4 = (m_flange + m_grip) * 0.012 ** 2 + PAYLOAD * 0.02 ** 2
alpha4 = 20.0
add("J4 servo-moment (SG90, 50 % derating)", I4 * alpha4, 0.5 * 1.8 * 0.0980665, "Nm")

# ---------------------------------------------------------------- 2) horn-samling (faktisk modelleret)
# 4x M3 gennemgangshuller Ø3,3 mm i PETG-arm; bolte gevindskåret i 25T alu-horn (6061-T6, t = 3,0 mm).
r_b = 0.007                                              # BCD 14 mm
F_bolt_max = M_gravity_J1 / (2 * r_b)                    # N traek i hoejst belastet bolt (tipmoment, 4 bolte paa cirkel)
F_bolt_max *= (1 + A_MAX / G)                            # dynamisk faktor
# A) bolt-forskydning: drejemoment servo -> horn -> arm, ved stall (worst case), 4 bolte paa BCD14
A_s = 5.03e-6                                            # M3 traekspaendingsareal 5,03 mm2
TAU_BOLT = 0.6 * 450e6                                   # A2-70: Rp0,2 = 450 MPa, forskydning 0,6*Rp
F_shear = (T_MG996R_stall / r_b) / 4
add("J1/J2 horn-bolte M3 forskydning (stall-moment, A2-70)", F_shear, TAU_BOLT * A_s, "N")
# B) gevindudtraek i 6061-T6 alu-horn: tau_shear = 207 MPa, indgreb Le = 3,0 mm (hornets tykkelse),
#    gevindets forskydningsareal ~ 0,5*pi*d*Le (ISO-profil), knockdown 0,5 for haandskaaret gevind i tyndt emne
D_M3, LE_HORN, TAU_AL = 3.0e-3, 3.0e-3, 207e6
F_pullout_al = 0.5 * (0.5 * math.pi * D_M3 * LE_HORN * TAU_AL)
add("J1 horn-bolte M3 gevindudtræk i 6061-T6 alu (tipmoment)", F_bolt_max, F_pullout_al, "N")
# C) PETG anlaegstryk under bolthoved: M3 ISO 7089 spaendeskive Ø7 mm (påkrævet — uden skive, Ø5,5 hoved: SF 1,44 < 1,50)
#    paa hul Ø3,3 mm; forspaending 150 N + driftslast
F_PRELOAD = 150.0
A_head = math.pi / 4 * (7.0e-3 ** 2 - 3.3e-3 ** 2)
sigma_head = (F_PRELOAD + F_bolt_max) / A_head / 1e6     # MPa
add("J1/J2 PETG anlægstryk under M3 skive (Ø7/Ø3,3, 20 MPa kryb)", sigma_head, 20.0, "MPa")
# D) hul-leje i PETG (Ø3,3 x 3 mm), bolten overfoerer stall-moment i skaering mod hulvaeg
F_bearing = F_shear
add("J1 hul-leje i PETG (Ø3,3 x 3 mm, 25 MPa)", F_bearing, 3.3e-3 * 3.0e-3 * 25e6, "N")

# ---------------------------------------------------------------- 3) armbjaelke (overarm, snit ved X=40 mm ... J1-aksen)
up = trimesh.load(str(STL / "SCARA_04_Upper_Arm_L1.stl"))


def section_I(mesh, x):
    sec = mesh.section(plane_origin=[x, 0, 0], plane_normal=[1, 0, 0])
    p2, T = sec.to_2D()
    polys = p2.polygons_full
    shp = unary_union(polys)
    # bøjning om y-aksen (lodret last): tværsnit (y,z) -> koordinat for z
    pts3 = np.array(shp.exterior.coords) if shp.geom_type == "Polygon" else None
    # robust: brug raster
    minx, miny, maxx, maxy = shp.bounds
    xs = np.linspace(minx, maxx, 300)
    ys = np.linspace(miny, maxy, 300)
    X, Y = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(shp, X, Y)
    dA = (xs[1] - xs[0]) * (ys[1] - ys[0])
    A = inside.sum() * dA
    # planar-koordinaternes akser er vilkårlige; find den akse der svarer til Z via T
    ax_z = np.argmax(np.abs(T[:3, :3][2, :2]))
    coord = Y if ax_z == 1 else X
    zc = (coord[inside]).mean()
    I = (((coord[inside] - zc) ** 2).sum() * dA) * 1e-12
    zmax = max(abs(coord[inside] - zc).max(), 1e-6) * 1e-3
    return A, I, zmax


Aeff, Ix, c = section_I(up, 80.0)
# skaller (4 perimeters) baerer: solid snit x 0,85
Ix *= 0.85
F_tip = (m_fore + m_j2servo + m_j4servo + m_flange + m_grip + PAYLOAD) * (G + A_MAX)
M_arm = F_tip * (L1 - 0.040)   # moment i snit X=80 mm (spids-last x arm)
sigma = M_arm * c / Ix / 1e6                    # MPa
add("Overarm-bjælke bøjning (PETG, 20 MPa lagretning)", sigma, 20.0, "MPa")

# ---------------------------------------------------------------- 4) Z-spindel T8x8
m_moving = m_carriage + m_arm_total + m_horns + m_j1servo + 0.012
F_z = m_moving * (G + A_MAX)
lead, eta = 0.008, 0.35
T_screw = F_z * lead / (2 * math.pi * eta)
# friktion i V-slot-glid: moment om vognen
M_tip = (M_gravity_J1 + (m_carriage * 0.04 + m_j1servo * 0.062) * G)   # Nm om vandret akse (tyngde x udlaeg)
Hguide = 0.050
N = M_tip / Hguide / 1.0
F_fric = 2 * N * 0.20 * 0.5
T_screw_tot = (F_z + F_fric) * lead / (2 * math.pi * eta)
T_nema = 0.5 * 0.40 * (0.8 / 1.5)               # 40 Ncm holdemoment, 800 mA/1,5 A, 50 % pull-out
add("Z-spindel drejemoment (NEMA17 @ 800 mA, 50 % pull-out)", T_screw_tot, T_nema * 1.0, "Nm")
# knaekning Ø6 kerne (T8 core ~Ø6), L=0.30 m, fast-fri (K=0.7); last = F_z (spindlen kun traek/tryk)
E = 200e9
I_c = math.pi * (6e-3) ** 4 / 64
Pcr = math.pi ** 2 * E * I_c / (0.7 * 0.30) ** 2
add("Z-spindel knækning (Euler, Ø6 kerne, L=300 mm)", F_z, Pcr, "N")
# T8 messingmoetrik: fladetryk 5 MPa-ish; gaengeoverflade ~ pi*d2*0,5*h*n  (n=7 gaenge)
A_thread = math.pi * 7e-3 * 0.5 * 1.5e-3 * 7
add("T8 møtrik fladetryk (brass/PETG, 6 MPa)", F_z / A_thread / 1e6, 6.0, "MPa")

# ---------------------------------------------------------------- 5) firmware-acceleration (quintic smoothstep)
# a_max(u) = 5,7735 * dTheta / T^2 (max af 2. afledte af 10u^3-15u^4+6u^5 = 5,7735 ved u = 0,2113)
INO = Path(__file__).resolve().parent.parent / "06_firmware" / "esp32" / "aams_scara_esp32_firmware.ino"
ino = INO.read_text(encoding="utf-8")
FW_MS_PER_90 = 1350.0
fw_ok = "* 1350.0f" in ino and "* 650.0f" not in ino
R_MAX = L1 + L2
T90 = FW_MS_PER_90 / 1000.0
a_ang = 5.7735 * (math.pi / 2) / T90 ** 2                # rad/s2 ved 90 grader
a_tan = a_ang * R_MAX                                    # m/s2 tangentialt ved R = 280 mm
a_old = 5.7735 * (math.pi / 2) / 0.650 ** 2 * R_MAX
# centripetal ved max vinkelhastighed (5,7735 -> omega_max = 1,875 dTheta/T)
omega_max = 1.875 * (math.pi / 2) / T90
a_cen = omega_max ** 2 * R_MAX
a_tot = math.hypot(a_tan, a_cen)
# Tangential og centripetal topper ikke samtidig (u=0,21 vs u=0,5); worst-case vektorsum vises som info.
print(f"\nFirmware-profil: {FW_MS_PER_90:.0f} ms/90° (gammel 650 ms -> {a_old:.2f} m/s²). Tangentialaccel ved R={R_MAX*1e3:.0f} mm: "
      f"{a_tan:.2f} m/s² (grænse {A_MAX:.2f}); centripetal @ omega_max: {a_cen:.2f} m/s² (ikke samtidig med a_tan; vektorsum worst-case {a_tot:.2f})")
print(f"Firmware-konstant 1350 ms/90° fundet i .ino: {fw_ok}")
accel_ok = fw_ok and a_tan <= A_MAX

# ---------------------------------------------------------------- output
print("\n" + "=" * 96)
print(f"{'Kriterium':64s} {'SF':>6s}  detaljer")
print("-" * 96)
ok = accel_ok
for name, sf, det in results:
    flag = "OK " if sf >= SF_MIN else "FEJL"
    if sf < SF_MIN:
        ok = False
    print(f"{name:64s} {sf:6.2f}  {flag} {det}")
print("=" * 96)
print(f"Min SF = {min(r[1] for r in results):.2f} (krav >= {SF_MIN:.2f}); nyttelast {PAYLOAD*1e3:.0f} g @ {A_MAX} m/s^2")
print(f"Acceleration: a_tan = {a_tan:.2f} m/s² <= {A_MAX:.2f} m/s² -> {'OK' if accel_ok else 'FEJL'}")
print("ADVARSEL: MG996R's interne udgangsleje bærer hele armlasten; producenten oplyser ikke tilladt bøjningsmoment "
      "-> hold nyttelast <= 100 g. MG996R-vandring varierer ~159°..180° mellem batches — verificér ved indkøb.")
sys.exit(0 if ok else 1)
