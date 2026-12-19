#!/usr/bin/env python3
"""AAMS Pakke 6 Hexapod — samlet verifikations-gate (EXIT 0 = alt OK).

Checks
  1. Hofte-geometri/benlaengder/arbejdsrum: YAML == CAD-generatorer == hexapod_master.py == ESP32-firmware
  2. STL: alle 31 watertight + vaegtykkelse >= 1.60 mm (ray-baseret; ærlige undtagelser listes)
  3. 3MF: 17/17 prusa-plader indenfor MK4 250x210 + indlejret Slic3r_PE.config ('; '-prefix paa hver linje)
  4. BOM: 9-kolonne ';'-CSV, totaler stemmer med csv.DictReader, kun danske leverandoerer
  5. Docs: PCA9685-label, +-24 mm, Delta Z 0-35 mm, pladeantal
Brug:  python verify_hexapod.py [--no-thickness]
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import trimesh
import yaml

GEN = Path(__file__).resolve().parent
ROOT = GEN.parent
FAILS: list[str] = []
MIN_WALL_MM = 1.60
# AERLIGE UNDTAGELSER: kun CARRIER_04 (14T-tandhjul): tand-spids/-rod < 1,6 mm er gear-geometri, ikke en CAD-fejl.
# De tidligere undtagelser HEAVY_05 (0,15 mm membran mellem kabelkanal og truss-lomme), MINI_01/04/05 (lomme<->skruehul 1,3 mm,
# naesetip-sliver, kabelkanal) og TANK_02 (moetrik-boring<->M3-huller 1,1 mm) er rettet i CAD og skal nu holde >= FIXED_MIN_WALL_MM.
KNOWN_THIN = {"HEX_CARRIER_04_Gear_14T_Pinion_x6.stl"}
FIXED_MIN_WALL_MM = 1.65
FIXED_PARTS = {"HEX_HEAVY_05_Femur_Link_x6.stl", "HEX_MINI_01_Chassis_Bottom.stl", "HEX_MINI_04_Coxa_Bracket_x6.stl",
               "HEX_MINI_05_Femur_Link_x6.stl", "HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl"}


def ok(cond: bool, msg: str) -> bool:
    print(("  [PASS] " if cond else "  [FAIL] ") + msg)
    if not cond:
        FAILS.append(msg)
    return cond


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- 1. geometri
def parse_firmware() -> dict[int, dict]:
    txt = (ROOT / "06_firmware/esp32/aams_hexapod_esp32_firmware.ino").read_text()
    block = txt[txt.index("3. VARIANT KINEMATICS GEOMETRY"):txt.index("#error \"Invalid HEXAPOD_VARIANT")]
    parts = re.split(r"^#(?:if|elif) HEXAPOD_VARIANT == ", block, flags=re.M)[1:]
    out = {}
    consts = {}
    for p in parts:
        name = p.split("\n", 1)[0].strip()
        vid = {"HEXAPOD_MINI": 0, "HEXAPOD_HEAVY": 1, "HEXAPOD_CARRIER_3TO1": 2, "HEXAPOD_TANK_T8": 3}[name]
        c: dict[str, float] = {}
        exprs = re.findall(r"constexpr float (\w+)\s*=\s*([^;]+);", p)
        for _ in range(4):  # loes simple udtryk som 'R_BODY_MM + R_SWING_EFF_MM' / alias
            for k, e in exprs:
                if k in c:
                    continue
                e2 = re.sub(r"(\d+\.?\d*)f\b", r"\1", e.split("//")[0])
                try:
                    c[k] = float(eval(e2, {"__builtins__": {}}, dict(c)))
                except NameError:
                    pass
        ang = re.search(r"LEG_ANGLES_DEG\[6\]\s*=\s*\{([^}]*)\}", p).group(1)
        c["ANG"] = [float(a.replace("f", "")) for a in ang.split(",")]
        out[vid] = c
    return out


def check_geometry() -> None:
    print("[1] Hofte-geometri YAML <-> CAD <-> hexapod_master.py <-> firmware")
    y = yaml.safe_load((GEN / "hexapod_params.yaml").read_text())["variants"]
    ok(set(y) == {"mini", "heavy", "carrier_3to1", "tank_t8"}, f"YAML har 4 varianter: {sorted(y)}")
    occt = _load(GEN / "generate_hexapod_occt_cad.py", "occt")
    src_car = (GEN / "generate_hexapod_carrier_cad.py").read_text()
    src_tank = (GEN / "generate_hexapod_tank_cad.py").read_text()
    car = {k: float(re.search(rf"^{k} = ([\d.]+)", src_car, re.M).group(1)) for k in ("R_PIVOT", "L_COXA", "L_FEMUR", "L_TIBIA")}
    tank = {k: float(re.search(rf"^{k}\s*= ([\d.]+)", src_tank, re.M).group(1)) for k in ("SWING_ARM_L", "LEADSCREW_X")}
    master = _load(ROOT / "06_firmware/python/hexapod_master.py", "hexapod_master")
    fw = parse_firmware()
    cad = {
        "mini": dict(r=occt.MINI_SPEC.r_pivot, lc=occt.MINI_SPEC.l_coxa, lf=occt.MINI_SPEC.l_femur, lt=occt.MINI_SPEC.l_tibia,
                     ang=list(occt.MINI_SPEC.leg_angles_deg)),
        "heavy": dict(r=occt.HEAVY_SPEC.r_pivot, lc=occt.HEAVY_SPEC.l_coxa, lf=occt.HEAVY_SPEC.l_femur, lt=occt.HEAVY_SPEC.l_tibia,
                      ang=list(occt.HEAVY_SPEC.leg_angles_deg)),
        # Carrier: 3 buer x 2 pivoter ved 30 & 90 deg, roteret 0/120/240 -> 30..330 (se generate_hexapod_carrier_cad.py)
        "carrier_3to1": dict(r=car["R_PIVOT"], lc=car["L_COXA"], lf=car["L_FEMUR"], lt=car["L_TIBIA"],
                             ang=sorted((a + 360) % 360 for a in [30, 90, 150, 210, 270, 330])),
        "tank_t8": dict(r=car["R_PIVOT"], lc=tank["SWING_ARM_L"], lf=tank["LEADSCREW_X"], lt=car["L_TIBIA"],
                        ang=[30, 90, 150, 210, 270, 330]),
    }
    for k, v in y.items():
        m = master.VARIANTS[k]
        f = fw[v["firmware_variant_id"]]
        c = cad[k]
        tag = f"{k:13s}"
        srcs = {
            "YAML": dict(r=v["hip_radius_mm"], lc=v["l_coxa_mm"], lf=v["l_femur_mm"], lt=v["l_tibia_mm"]),
            "CAD": c,
            "master": dict(r=m.r_body_mm, lc=m.l_coxa_mm, lf=m.l_femur_mm, lt=m.l_tibia_mm),
            "firmware": dict(r=f["R_BODY_MM"], lc=f["L_COXA_MM"], lf=f["L_FEMUR_MM"], lt=f["L_TIBIA_MM"]),
        }
        for key, label in (("r", "hofte-radius"), ("lc", "L_coxa"), ("lf", "L_femur"), ("lt", "L_tibia")):
            vals = {s: d[key] for s, d in srcs.items()}
            ok(len({round(x, 6) for x in vals.values()}) == 1, f"{tag} {label}: {vals}")
        # standing/sit/step YAML == master == firmware
        for ykey, mattr, fkey in (("standing_radius_mm", "standing_radius_mm", "R_STAND_MM"), ("standing_z_mm", "standing_z_mm", "Z_STAND_MM"),
                                  ("sit_z_mm", "sit_z_mm", "Z_SIT_MM"), ("step_height_mm", "step_height_mm", "STEP_HEIGHT_MM"),
                                  ("max_step_x_mm", "max_step_x_mm", "MAX_STEP_X_MM"), ("max_step_y_mm", "max_step_y_mm", "MAX_STEP_Y_MM"),
                                  ("max_step_yaw_deg", "max_step_yaw_deg", "MAX_STEP_YAW_D")):
            vals = (v[ykey], getattr(m, mattr), f[fkey])
            ok(len({round(x, 6) for x in vals}) == 1, f"{tag} {ykey}: YAML/master/fw = {vals}")
        ang_ok = (list(m.leg_angles_deg) == v["leg_angles_deg"] == f["ANG"]) and (sorted(a % 360 for a in v["leg_angles_deg"]) == sorted(a % 360 for a in c["ang"]))
        ok(ang_ok, f"{tag} ben-vinkler YAML/master/fw/CAD = {v['leg_angles_deg']}")
        # hip X/Y offset
        err = max(math.hypot(x - v["hip_radius_mm"] * math.cos(math.radians(a)), yy - v["hip_radius_mm"] * math.sin(math.radians(a)))
                  for (x, yy), a in zip(v["hip_xy_mm"], v["leg_angles_deg"]))
        ok(err < 1e-3, f"{tag} hip X/Y offsets == R*(cos a, sin a): max afvigelse {err:.4f} mm")
        # arbejdsrum afledt
        if k != "tank_t8":
            lo, hi = abs(v["l_femur_mm"] - v["l_tibia_mm"]) + 1, v["l_femur_mm"] + v["l_tibia_mm"] - 1
            r_leg = v["standing_radius_mm"] - v["hip_radius_mm"] - v["l_coxa_mm"]
            d = math.hypot(r_leg, v["standing_z_mm"])
            ok(v["workspace"]["leg_reach_mm"] == [lo, hi] and lo < d < hi,
               f"{tag} arbejdsrum reach [{lo}, {hi}] mm, staaende D = {d:.1f} mm indenfor")
            # firmware-IK-FK-roundtrip er daekket af hexapod_master.py --test
        else:
            t = v["tank"]
            ok(abs(t["swing_arm_l_mm"] + t["leadscrew_offset_mm"] - t["swing_effective_radius_mm"]) < 1e-9
               and abs(v["hip_radius_mm"] + t["swing_effective_radius_mm"] - v["standing_radius_mm"]) < 1e-9
               and t["z_max_travel_mm"] == m.t8_z_max_travel_mm and t["swing_max_deg"] == m.tank_swing_max_deg
               and t["cycle_ms"] == m.tank_cycle_ms and t["max_z_speed_mm_s"] == m.tank_max_z_speed_mm_s,
               f"{tag} tank swing 105+26=131, R_stand = 158+131 = 289, travel/cyklus/hastighed == master")
            peak = math.pi * v["step_height_mm"] / (t["cycle_ms"] / 1000.0)
            ok(peak <= t["max_z_speed_mm_s"], f"{tag} peak Vz = pi*{v['step_height_mm']}/{t['cycle_ms']/1000:.1f} s = {peak:.2f} mm/s <= {t['max_z_speed_mm_s']}")
    # PCA9685 adresser
    fwtxt = (ROOT / "06_firmware/esp32/aams_hexapod_esp32_firmware.ino").read_text()
    el = yaml.safe_load((GEN / "hexapod_params.yaml").read_text())["electronics"]
    r = int(re.search(r"PCA_ADDR_RIGHT\s*=\s*(0x[0-9A-Fa-f]+)", fwtxt).group(1), 16)
    l = int(re.search(r"PCA_ADDR_LEFT\s*=\s*(0x[0-9A-Fa-f]+)", fwtxt).group(1), 16)
    ok((r, l) == (el["pca9685_right_addr"], el["pca9685_left_addr"]) == (0x40, 0x41), f"PCA9685 hoejre/venstre YAML == firmware == 0x{r:02X}/0x{l:02X}")


# ---------------------------------------------------------------- 2. STL
def wall_thickness(mesh: trimesh.Trimesh, n: int = 6000, seed: int = 1) -> np.ndarray:
    """Vaegtykkelse: straale indad fra overfladeprøver; kun hit paa en (næsten) parallel modstaaende flade tæller som 'væg'
    (filet-/affasnings-artefakter, hvor straalen rammer en skraa nabo-flade, ignoreres)."""
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = mesh.face_normals[fidx]
    org = pts - nrm * 1e-3
    dirs = -nrm
    loc, ray_i, tri_i = mesh.ray.intersects_location(org, dirs, multiple_hits=False)
    ok_hit = np.einsum("ij,ij->i", mesh.face_normals[tri_i], dirs[ray_i]) > 0.95
    return np.linalg.norm(loc[ok_hit] - org[ray_i[ok_hit]], axis=1)


def check_stl(thickness: bool) -> None:
    print("[2] STL watertight + vaegtykkelse")
    stls = sorted((ROOT / "03_cad_and_drawings").rglob("*.stl"))
    ok(len(stls) == 31, f"{len(stls)}/31 STL-filer fundet")
    nwt = 0
    thin = []
    for f in stls:
        m = trimesh.load(f, force="mesh")
        wt = bool(m.is_watertight and m.is_winding_consistent and m.volume > 0)
        nwt += wt
        if not wt:
            ok(False, f"{f.name} IKKE watertight")
        if thickness:
            d = wall_thickness(m)
            p1 = float(np.percentile(d, 1)) if len(d) else float("nan")
            frac = float((d < MIN_WALL_MM).mean()) if len(d) else 1.0
            thin.append((f.name, float(d.min()) if len(d) else 0.0, p1, frac))
    ok(nwt == len(stls), f"{nwt}/{len(stls)} STL watertight, konsistent vikling, positivt volumen")
    if thickness:
        # OK = 1. percentil >= 1.60 og <= 1 % af prøverne under (resten er maale-stoej ved kanter)
        bad = {t[0] for t in thin if t[2] < MIN_WALL_MM or t[3] > 0.01}
        for n, mn, p1, fr in thin:
            tag = "UNDTAGELSE" if n in bad else "ok"
            print(f"     {tag:10s} {n:50s} min={mn:5.2f}  p1={p1:5.2f}  <1.6: {fr*100:4.1f} %")
        fixed = {n: mn for n, mn, _p1, _fr in thin if n in FIXED_PARTS}
        ok(len(fixed) == len(FIXED_PARTS) and all(v >= FIXED_MIN_WALL_MM for v in fixed.values()),
           f"5 rettede dele >= {FIXED_MIN_WALL_MM} mm min-vaeg: " + ", ".join(f"{k[:11]}={v:.2f}" for k, v in sorted(fixed.items())))
        n_ok = len(thin) - len(bad)
        ok(bad == KNOWN_THIN, f"{n_ok}/{len(thin)} STL >= {MIN_WALL_MM} mm; {len(bad)} dokumenterede undtagelser: {sorted(x.replace('.stl','') for x in bad)}")
        (ROOT / "03_cad_and_drawings" / "wall_thickness_report.json").write_text(json.dumps(
            [dict(stl=n, min_mm=round(mn, 3), p1_mm=round(p1, 3), frac_below=round(fr, 4)) for n, mn, p1, fr in thin], indent=1))


# ---------------------------------------------------------------- 3. 3MF
def check_3mf() -> None:
    print("[3] 3MF plader / Prusa-profiler")
    files = sorted((ROOT / "02_print_files/prusa").glob("*.3mf"))
    ok(len(files) == 17, f"{len(files)}/17 prusa .3mf")
    from collections import Counter
    fam = Counter(f.name.split("_")[1] for f in files)
    ok(dict(fam) == {"Mini": 4, "Heavy": 5, "Carrier": 6, "Tank": 2}, f"plader pr. variant {dict(fam)} (4/5/6/2)")
    fits = 0
    for f in files:
        with zipfile.ZipFile(f) as z:
            cfg = z.read("Metadata/Slic3r_PE.config").decode()
            model = z.read("3D/3dmodel.model").decode()
        lines = [l for l in cfg.splitlines() if l.strip()]
        kv = dict(re.findall(r"^; (\w+) = (.*)$", cfg, re.M))
        pref = all(l.startswith("; ") for l in lines)
        good = (pref and kv["perimeters"] == "4" and kv["fill_pattern"] == "gyroid" and int(kv["fill_density"].rstrip("%")) >= 25
                and kv["support_material_style"] == "snug" and kv["support_material_buildplate_only"] == "1"
                and kv["support_material"] == "1" and kv["bed_shape"] == "0x0,250x0,250x210,0x210")
        objs = {}
        for m in re.finditer(r'<object id="(\d+)".*?</object>', model, re.S):
            objs[m.group(1)] = np.array([[float(x) for x in vm.groups()] for vm in
                                         re.finditer(r'<vertex x="([-\d.eE+]+)" y="([-\d.eE+]+)" z="([-\d.eE+]+)"', m.group(0))])
        pts = []
        for it in re.finditer(r'<item objectid="(\d+)" transform="([^"]+)"', model):
            t = [float(x) for x in it.group(2).split()]
            assert t[:9] == [1, 0, 0, 0, 1, 0, 0, 0, 1], "kun translation forventet"
            pts.append(objs[it.group(1)] + np.array(t[9:12]))
        v = np.vstack(pts)
        bx = (v[:, 0].min() >= 5 - 1e-3 and v[:, 0].max() <= 245 + 1e-3 and v[:, 1].min() >= 5 - 1e-3 and v[:, 1].max() <= 205 + 1e-3
              and v[:, 2].min() >= -1e-6)
        fits += bool(good and bx)
        if not (good and bx):
            ok(False, f"{f.name}: profil/passform fejl pref={pref} good={good} box={bx}")
    ok(fits == 17, f"{fits}/17 plader: profil (; prefix, 4 perim., gyroid >= 25 %, snug buildplate-only support) + passer MK4 250x210 inkl. 5 mm brim")


# ---------------------------------------------------------------- 4. BOM
DK_SUPPLIERS = ("bitbyg.dk", "3deksperten.dk", "dk.rs-online.com", "modelhobbyshop.dk", "let-elektronik.dk")


def _num(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def check_bom() -> None:
    print("[4] BOM")
    p = ROOT / "01_bom/bom_priser_dkk.csv"
    raw = p.read_text(encoding="utf-8")
    first = raw.splitlines()[0]
    ncol = first.count(";") + 1
    ok(ncol == 9 and all(l.count(";") + 1 == 9 for l in raw.splitlines() if l.strip()), "CSV: alle raekker har 9 ';'-separerede kolonner")
    rows = list(csv.DictReader(raw.splitlines(), delimiter=";"))
    ok(all(None not in r and None not in r.values() for r in rows), "csv.DictReader: ingen overskydende/manglende felter")
    var = {}
    for r in rows:
        v = r["Variant"]
        var.setdefault(v, []).append(r)
    ok(set(var) == {"MINI", "HEAVY", "CARRIER", "TANK"}, f"BOM-varianter: {sorted(var)}")
    for v, rs in var.items():
        parts = [r for r in rs if not r["Pos"].startswith("TOTAL")]
        tot = next(r for r in rs if r["Pos"] == "TOTAL")
        sk = sum(_num(r["Linjetotal_DKK_inkl_moms"]) for r in parts)
        ok(abs(sk - _num(tot["Linjetotal_DKK_inkl_moms"])) < 0.005, f"{v}: sum af linjer {sk:,.2f} == TOTAL {tot['Linjetotal_DKK_inkl_moms']}")
        ex = next(r for r in rs if r["Pos"] == "TOTAL_EKSKL_MOMS")
        ok(abs(_num(tot["Linjetotal_DKK_inkl_moms"]) / 1.25 - _num(ex["Linjetotal_DKK_inkl_moms"])) < 0.006, f"{v}: ekskl. moms {ex['Linjetotal_DKK_inkl_moms']} == total/1,25")
        ok(all(abs(_num(r["Antal"]) * _num(r["Enhedspris_DKK_inkl_moms"]) - _num(r["Linjetotal_DKK_inkl_moms"])) < 0.005 for r in parts), f"{v}: Antal x enhedspris == linjetotal ({len(parts)} linjer)")
    bad = [r for r in rows if not r["Pos"].startswith("TOTAL") and r["Leverandoer"] not in DK_SUPPLIERS]
    ok(not bad, f"alle {sum(1 for r in rows if not r['Pos'].startswith('TOTAL'))} BOM-linjer har dansk leverandoer fra {DK_SUPPLIERS}")


# ---------------------------------------------------------------- 5. docs
def check_docs() -> None:
    print("[5] Dokumentation")
    tex = (ROOT / "05_assembly_guide/samleguide.tex").read_text()
    top = (ROOT / "README.md").read_text()
    ok("95--125" not in tex and "= 0$--$35" in tex, "samleguide: Delta Z-vandring 0--35 mm (ikke 95--125)")
    ok(re.search(r"venstre kort har adresse \\texttt\{0x40\}", tex) is None, "samleguide: ingen 'venstre = 0x40' fejl")
    ok(re.search(r"højre \\texttt\{PCA9685\}-kort \(\\texttt\{0x41\}\)", tex) is None and "venstre \\texttt{PCA9685}-kort (\\texttt{0x41})" in tex,
       "samleguide: 0x41 = venstre (ben 3--5), 0x40 = hoejre (ben 0--2)")
    ok("pm 24" in tex and "pm 28" not in tex, "samleguide: 6-DOF mount +-24 mm")
    ok("`0x40` = **højre**" in top and "`0x41` = **venstre**" in top, "README: 0x40 = hoejre, 0x41 = venstre")
    ok("±28" not in (ROOT / "06_firmware/python/hexapod_master.py").read_text(), "hexapod_master.py: ingen +-28 mm")


def main() -> int:
    check_geometry()
    check_stl("--no-thickness" not in sys.argv)
    check_3mf()
    check_bom()
    check_docs()
    print("=" * 70)
    print("verify_hexapod:", "ALT OK" if not FAILS else f"{len(FAILS)} FEJL")
    for f in FAILS:
        print("  -", f)
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
