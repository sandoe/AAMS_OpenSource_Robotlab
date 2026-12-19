#!/usr/bin/env python3
"""
AAMS Pakke 7 Stewart — verifikationstest (18 kontroller). EXIT 0 kun hvis alle består.
Kør:  python 04_calculations/verify_stewart.py [--quick]   (--quick springer ray-cast-målingen over, KUN til hurtig lokal test)
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import trimesh
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PARAMS = yaml.safe_load((ROOT / "_generator" / "stewart_params.yaml").read_text())
FW = (ROOT / "06_firmware" / "esp32" / "aams_stewart_esp32_firmware.ino").read_text()
STL_DIR = ROOT / "03_cad_and_drawings" / "stl"
PRINT = ROOT / "02_print_files"
QUICK = "--quick" in sys.argv

results: list[tuple[str, bool, str]] = []


def check(name: str):
    def deco(fn):
        try:
            ok, msg = fn()
        except Exception as exc:  # noqa: BLE001
            ok, msg = False, f"EXCEPTION {exc!r}"
        results.append((name, bool(ok), msg))
        return fn
    return deco


def fw_const(name: str) -> float:
    m = re.search(rf"{name}\s*=\s*(-?[\d.]+)f?\s*;", FW)
    assert m, f"{name} ikke fundet i firmware"
    return float(m.group(1))


K = PARAMS["kinematics"]
NEUTRAL = PARAMS["rus_neutral"]


def neutral_crank_deg() -> float:
    sys.path.insert(0, str(HERE))
    import calc_strength as cs  # noqa: PLC0415
    ok, al, *_ = cs.solve_pose(0, 0, 0, 0, 0, 0)
    assert ok
    return math.degrees(float(al[0]))


@check("01 SSOT z_home_mm == firmware Z_HOME_MM (== NEUTRAL_HEIGHT_MM)")
def _():
    z = float(K["z_home_mm"])
    return z == fw_const("Z_HOME_MM") == 155.0 and "NEUTRAL_HEIGHT_MM         = Z_HOME_MM" in FW, f"YAML {z} / FW {fw_const('Z_HOME_MM')}"


@check("02 CAD-generator læser z_home_mm fra SSOT")
def _():
    g = (ROOT / "_generator" / "generate_stewart_occt_cad.py").read_text()
    return '["z_home_mm"]' in g and "neutral_height_mm" not in g, "generator -> z_home_mm"


@check("03 IK-neutral krankvinkel == SSOT rus_neutral.crank_deg (±0,01°)")
def _():
    a = neutral_crank_deg()
    return abs(a - float(NEUTRAL["crank_deg"])) < 0.01, f"IK {a:.3f}° / YAML {NEUTRAL['crank_deg']}"


@check("04 Firmware servo-neutral (krank, 64,81°/115,19°) == SSOT")
def _():
    c = fw_const("SERVO_NEUTRAL_CRANK_DEG")
    ok = abs(c - float(NEUTRAL["crank_deg"])) < 1e-6
    ok &= abs((90 - c) - float(NEUTRAL["servo_cmd_deg_dir_neg"])) < 0.005 and abs((90 + c) - float(NEUTRAL["servo_cmd_deg_dir_pos"])) < 0.005
    return ok, f"FW alpha {c}, cmd {90-c:.2f}/{90+c:.2f}"


@check("05 Firmware geometri (radier, krank, stang, stød) == SSOT")
def _():
    pairs = [("BASE_RADIUS_MM", "base_radius_mm"), ("PLATFORM_RADIUS_MM", "platform_radius_mm"), ("RUS_CRANK_MM", "rus_crank_length_mm"),
             ("RUS_ROD_MM", "rus_rod_length_mm"), ("UPS_MIN_LENGTH_MM", "ups_min_length_mm"), ("UPS_MAX_LENGTH_MM", "ups_max_length_mm"),
             ("MAX_XY_MM", "max_xy_mm"), ("MAX_Z_OFFSET_MM", "max_z_offset_mm"), ("MAX_TILT_DEG", "max_tilt_deg"), ("MAX_YAW_DEG", "max_yaw_deg"),
             ("BASE_PAIR_HALF_ANGLE_DEG", "base_pair_half_angle_deg"), ("PLAT_PAIR_HALF_ANGLE_DEG", "platform_pair_half_angle_deg")]
    bad = [f for f, y in pairs if abs(fw_const(f) - float(K[y])) > 1e-6]
    return not bad, "afvigelser: " + (", ".join(bad) or "ingen")


def PINCHK(fw: str) -> bool:
    return bool(re.search(r"#define PIN_ESTOP_NC\s+32\b", fw))


@check("06 Nødstop (GPIO 32) aflæses FØR første PWM-udgang/HOME i setup(), og HOME afbrydes ved aktivt nødstop")
def _():
    setup = FW[FW.index("void setup()"):FW.index("void loop()")]
    i_est = setup.index("digitalRead(PIN_ESTOP_NC)")
    i_pwm = setup.index("pwm.begin()")
    i_write = setup.index("writeActuators(")
    i_guard = setup.index("if (estopLatched) {", setup.index("Move to neutral Home"))
    return PINCHK(FW) and i_est < i_pwm < i_write and i_guard < i_write, f"est@{i_est} pwm@{i_pwm} guard@{i_guard} write@{i_write}"


@check("07 #if USE_MPU6050_WAVE_COMP og #if ENABLE_W5500_MODBUS styrer kompilering")
def _():
    return all(x in FW for x in ("#if USE_MPU6050_WAVE_COMP", "#if ENABLE_W5500_MODBUS", "#ifndef USE_MPU6050_WAVE_COMP", "#ifndef ENABLE_W5500_MODBUS")), "alle 4 direktiver"


def preprocess(flags: tuple[int, int]) -> str:
    with tempfile.TemporaryDirectory() as td:
        for h in ("Arduino.h", "Wire.h", "SPI.h", "WiFi.h", "WebServer.h", "Ethernet.h", "Adafruit_PWMServoDriver.h"):
            (Path(td) / h).write_text(f"// stub {h}\n")
        src = Path(td) / "fw.cpp"
        src.write_text(FW)
        out = subprocess.run(["gcc", "-E", "-P", "-x", "c++", f"-DUSE_MPU6050_WAVE_COMP={flags[0]}", f"-DENABLE_W5500_MODBUS={flags[1]}",
                              "-I", td, str(src)], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr[:300]
        return out.stdout


@check("08 Flag=0 fjerner IMU- og Modbus-kode fra oversat kilde")
def _():
    o = preprocess((0, 0))
    return "requestFrom" not in o and "modbusServer" not in o.replace("static void pollModbusTCP() {}", "") and "Ethernet.begin" not in o and "Wire.requestFrom" not in o, "ingen IMU/Ethernet-kode"


@check("09 Flag=1 beholder IMU- og Modbus-kode")
def _():
    o = preprocess((1, 1))
    return "requestFrom" in o and "modbusServer.begin" in o and "Ethernet.begin" in o, "IMU/Ethernet-kode til stede"


meshes = {p.name: trimesh.load(str(p), force="mesh") for p in sorted(STL_DIR.glob("*.stl"))}


@check("10 Alle 8 STL findes og er vandtætte")
def _():
    return len(meshes) == 8 and all(m.is_watertight for m in meshes.values()), f"{len(meshes)} STL"


def local_thickness(mesh: trimesh.Trimesh, n: int, seed: int = 7) -> np.ndarray:
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = mesh.face_normals[fidx]
    org = pts - nrm * 1e-3
    locs, ray_idx, tri_idx = mesh.ray.intersects_location(org, -nrm, multiple_hits=False)
    t = np.full(len(pts), np.inf)
    d = np.linalg.norm(locs - org[ray_idx], axis=1)
    ok = np.einsum("ij,ij->i", mesh.face_normals[tri_idx], nrm[ray_idx]) < -0.9
    t[ray_idx[ok]] = d[ok] + 1e-3
    return t[np.isfinite(t)]


@check("11 Ray-cast min. vægtykkelse >= 1,60 mm på alle 8 STL")
def _():
    if QUICK:
        return False, "--quick: ikke målt (tæller som FAIL)"
    mins = {n: float(local_thickness(m, 25000).min()) for n, m in meshes.items()}
    worst = min(mins.values())
    return worst >= 1.60, f"min {worst:.3f} mm; " + ", ".join(f"{k[:7]}={v:.2f}" for k, v in mins.items())


@check("12 calc_strength.py EXIT 0 (SF >= 1,50)")
def _():
    r = subprocess.run([sys.executable, str(HERE / "calc_strength.py")], capture_output=True, text=True)
    m = re.search(r"SF_min = ([\d.]+)", r.stdout)
    return r.returncode == 0 and m is not None and float(m.group(1)) >= 1.5, f"rc={r.returncode}, SF_min={m.group(1) if m else '?'}"


def dkf(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


rows = list(csv.reader((ROOT / "01_bom" / "bom_priser_dkk.csv").read_text().splitlines(), delimiter=";"))
hdr, body = rows[0], rows[1:]
lines = [r for r in body if r[0].isdigit()]
tot_row = next(r for r in body if r[0] == "TOTAL")
ex_row = next(r for r in body if r[0] == "TOTAL_EKSKL_MOMS")


@check("13 CSV-totaler (kit, genbrug, ekskl. moms) == sum af linjerne")
def _():
    s_kit = round(sum(dkf(r[5]) for r in lines), 2)
    s_gen = round(sum(dkf(r[6]) for r in lines), 2)
    ok = abs(s_kit - dkf(tot_row[5])) < 0.005 and abs(s_gen - dkf(tot_row[6])) < 0.005
    ok &= abs(dkf(ex_row[5]) - round(s_kit / 1.25, 2)) < 0.005 and abs(dkf(ex_row[6]) - round(s_gen / 1.25, 2)) < 0.005
    return ok, f"sum {s_kit:.2f} / genbrug {s_gen:.2f} / ekskl. {s_kit/1.25:.2f}"


@check("14 CSV linjer: antal x enhedspris == total, og alle felter udfyldt")
def _():
    bad = [r[0] for r in lines if abs(int(r[3]) * dkf(r[4]) - dkf(r[5])) > 0.005 or len(r) != len(hdr)]
    return not bad, "fejl i pos: " + (", ".join(bad) or "ingen")


@check("15 BOM har 6x Ø25 25T alu-horn (4xM3 Ø16 BCD), 24x M3 hornbolte og 1x NC nødstop")
def _():
    txt = [" ".join(r) for r in lines]
    horn = any(r[3] == "6" and "Ø25" in t and "25T" in t and "Ø16" in t and "4x M3" in t for r, t in zip(lines, txt))
    bolt = any(r[3] == "24" and "M3" in t and "hornbolte" in t for r, t in zip(lines, txt))
    estop = any(r[3] == "1" and "nødstop" in t.lower() and "NC" in t and "rød svamp" in t for r, t in zip(lines, txt))
    st = (ROOT / "01_bom" / "stykliste.md").read_text()
    return horn and bolt and estop and "KONCEPT" in st and "Tilbud kræves" not in (ROOT / "01_bom" / "bom_priser_dkk.csv").read_text(), f"horn={horn} bolte={bolt} nødstop={estop}"


@check("16 Kun danske leverandører (bitbyg.dk, 3deksperten.dk, dk.rs-online.com, let-elektronik.dk)")
def _():
    allowed = ("bitbyg.dk", "3deksperten.dk", "dk.rs-online.com", "let-elektronik.dk")
    bad = [r[0] for r in lines if not any(r[7].startswith(a) for a in allowed)]
    return not bad, "ugyldige pos: " + (", ".join(bad) or "ingen")


def model_bounds(path: Path):
    import xml.etree.ElementTree as ET  # noqa: PLC0415
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    objs = {}
    for o in root.find("m:resources", ns).findall("m:object", ns):
        vs = np.array([[float(v.get("x")), float(v.get("y")), float(v.get("z"))] for v in o.find("m:mesh/m:vertices", ns)])
        objs[o.get("id")] = vs
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for it in root.find("m:build", ns).findall("m:item", ns):
        t = [float(x) for x in it.get("transform").split()]
        v = objs[it.get("objectid")] + np.array(t[9:12])
        lo, hi = np.minimum(lo, v.min(0)), np.maximum(hi, v.max(0))
    return lo, hi


@check("17 5 PETG-plader x 3 mapper: ens indhold, PETG-profil, 4-5 perimetre, snug buildplate-support, inden for 250x210")
def _():
    names = sorted(p.name for p in (PRINT / "prusa").glob("*.3mf"))
    ok = len(names) == 5 and not any("PLA" in n for n in names) and all(n.endswith("_PETG.3mf") for n in names)
    msg = []
    for d in ("bambu_orca", "creality_generic"):
        same = sorted(p.name for p in (PRINT / d).glob("*.3mf")) == names
        ok &= same
        for n in names:
            ok &= hashlib.md5((PRINT / d / n).read_bytes()).hexdigest() == hashlib.md5((PRINT / "prusa" / n).read_bytes()).hexdigest()
    for n in names:
        with zipfile.ZipFile(PRINT / "prusa" / n) as z:
            cfg = z.read("Metadata/Slic3r_PE.config").decode()
        kv = dict(re.findall(r"^; (\w+) = (.*)$", cfg, re.M))
        ok &= kv.get("filament_type") == "PETG" and kv.get("perimeters") in ("4", "5")
        ok &= kv.get("support_material_style") == "snug" and kv.get("support_material_buildplate_only") == "1" and kv.get("support_material") == "1"
        lo, hi = model_bounds(PRINT / "prusa" / n)
        ok &= bool((lo[:2] >= -0.01).all() and (hi[:2] <= [250.01, 210.01]).all())
        msg.append(f"{n[8:14]}:{hi[0]-lo[0]:.0f}x{hi[1]-lo[1]:.0f}")
    return ok, ", ".join(msg)


@check("18 Slice-resultater: rc=0, 0 konflikter/crashes for alle 5; gram+tid i README/BOM; ingen 0,55-kg-modsigelse")
def _():
    j = json.loads((PRINT / "prusaslicer_test_results.json").read_text())
    pl = j["plates"]
    ok = len(pl) == 5 and all(p["rc"] == 0 and p["path_conflicts"] == 0 and p["crashes"] == 0 for p in pl)
    rd = (PRINT / "README.md").read_text()
    csvt = (ROOT / "01_bom" / "bom_priser_dkk.csv").read_text()
    st = (ROOT / "01_bom" / "stykliste.md").read_text()
    for p in pl:
        g = f"{p['filament_g']:.2f}".replace(".", ",")
        ok &= g in rd and g in st
    rus = f"{j['total_rus_plates_1_2a_2b_3_g']:.2f}".replace(".", ",")
    ok &= rus in rd and rus in csvt and rus in st
    ok &= "0,55 kg" not in rd and "0,55 kg" not in csvt and "~0,55 kg" not in (ROOT / "README.md").read_text()
    return ok, f"RUS {rus} g, alle 5 {j['total_all_5_plates_g']:.2f} g"


def main() -> int:
    print("=" * 100)
    print("AAMS Pakke 7 Stewart — verify_stewart.py")
    print("=" * 100)
    passed = 0
    for name, ok, msg in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}\n         {msg}")
        passed += ok
    print("-" * 100)
    print(f"{passed}/{len(results)} PASS")
    return 0 if passed == len(results) == 18 else 1


if __name__ == "__main__":
    sys.exit(main())
