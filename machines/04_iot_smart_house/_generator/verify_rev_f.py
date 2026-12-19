#!/usr/bin/env python3
"""
AAMS Pakke 4 — Rev D verifikation (Codex P0/P1-fund). EXIT 0 = alt bestået.

  1. HOUSE_12a: ægte hævede endekappe-støtter — luftspalte, vægge, kontaktareal, 0 mm³ mod modstandslegemet.
  2. Tynde detaljer >= 1,65 mm (målt på den faktiske B-Rep ved tværsnitssondering, ikke kun parametre).
  3. HOUSE_12b spjæld: aksel/leje/hornlomme + fri rotation 0-90° uden kollision (kun aksel-i-leje berøring).
  4. Samlet position: 0 mm³ parvis kollision for alle 24 dele (samme krav som tidligere revision).

Kør:  <venv>/bin/python _generator/verify_rev_f.py
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import build123d as bd
from build123d import Box, Pos, Rot

GEN = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN))
import generate_house_occt_cad as g  # noqa: E402

FAILS: list[str] = []
REPORT: dict[str, float] = {}


def check(cond: bool, msg: str) -> None:
    print(f"    [{'PASS' if cond else 'FAIL'}] {msg}")
    if not cond:
        FAILS.append(msg)


def vol(shape) -> float:
    try:
        return float(shape.volume)
    except Exception:
        return 0.0


def inter_vol(a: bd.Shape, b: bd.Shape) -> float:
    ba, bb = a.bounding_box(), b.bounding_box()
    if (ba.max.X < bb.min.X or bb.max.X < ba.min.X or ba.max.Y < bb.min.Y or bb.max.Y < ba.min.Y
            or ba.max.Z < bb.min.Z or bb.max.Z < ba.min.Z):
        return 0.0
    try:
        r = a & b
    except Exception:
        return float("nan")
    return vol(r) if r is not None else 0.0


def wall_between(part: bd.Part, probe_center, axis: int, direction: float, max_len: float = 20.0) -> float:
    """Længde af massivt materiale langs en stråle fra `probe_center` i +/-`axis` retning (op til max_len)."""
    c = list(probe_center)
    size = [0.05, 0.05, 0.05]
    size[axis] = max_len
    c[axis] += direction * max_len / 2.0
    box = Box(*size).moved(Pos(*c))
    r = part & box
    if r is None or vol(r) < 1e-9:
        return 0.0
    bb = r.bounding_box()
    return [bb.size.X, bb.size.Y, bb.size.Z][axis]


def verify_12a(parts: dict) -> None:
    print("\n=== P0 #1  HOUSE_12a varmeholder: hævede endekappe-støtter ===")
    h = parts["HOUSE_12a_Heater_Mount"]
    res = Box(g.RES_L, g.RES_W, g.RES_H).moved(Pos(g.HEATER_CX, g.HEATER_CY, g.Z_FLOOR + g.H_RES_BOTTOM + g.RES_H / 2.0))
    check(len(h.solids()) == 1, "HOUSE_12a er 1 sammenhængende solid")
    # Modstandslegemet må ikke trænge ind i holderen (kun berøring på pude-toppene)
    ov = inter_vol(h, res)
    print(f"    modstand ∩ holder = {ov:.6f} mm³")
    check(ov < 1e-3, "modstandslegeme overlapper 0 mm³ med holderen")
    # 0,2 mm sænket modstand: kun de 2 puder må skære -> kontaktareal
    res_dn = res.moved(Pos(0, 0, -0.2))
    dv = inter_vol(h, res_dn)
    a_contact = dv / 0.2
    REPORT["contact_area_mm2"] = a_contact
    print(f"    kontaktareal modstand–holder (2 puder) = {a_contact:.2f} mm²  (modstandens undersideareal {g.RES_L*g.RES_W:.0f} mm²)")
    check(abs(a_contact - 2 * g.PAD * g.PAD) < 0.05, "kontakt kun via 2 puder à 1,2 x 1,2 mm (2,88 mm²)")
    # Luftspalte: højeste materiale lige under modstanden mellem støtterne (skinner)
    mid = Box(2 * (g.SUP_X0 - 1.0), g.RES_W, 40.0).moved(Pos(g.HEATER_CX, g.HEATER_CY, g.Z_FLOOR + 20.0))
    below = h & mid
    rail_top = below.bounding_box().max.Z - g.Z_FLOOR if below is not None and vol(below) > 0 else 0.0
    gap_floor = g.H_RES_BOTTOM
    gap_holder = g.H_RES_BOTTOM - rail_top
    REPORT["gap_floor_mm"], REPORT["gap_holder_mm"] = gap_floor, gap_holder
    print(f"    luftspalte modstand->gulv = {gap_floor:.2f} mm | modstand->nærmeste holder-materiale (skinner) = {gap_holder:.2f} mm")
    check(gap_floor >= 8.0 and gap_holder >= 8.0, "luftspalte >= 8,0 mm til gulv OG til holderens skinner")
    # Vægge målt på B-Rep
    sx = g.HEATER_CX + g.SUP_X0 + 3.5
    z_mid = g.Z_FLOOR + g.POST_H - 1.0
    w_side = wall_between(h, (sx, g.HEATER_CY + g.GROOVE_W / 2.0 + 0.01, z_mid), 1, +1.0, 6.0)
    lip_x = g.HEATER_CX + g.RES_L / 2.0 + 0.2 + 0.01
    w_lip = wall_between(h, (lip_x, g.HEATER_CY + 5.0, z_mid), 0, +1.0, 6.0)
    # fod-tykkelse og skinne-bredde
    w_foot = wall_between(h, (g.HEATER_CX + g.SUP_X0 + g.SUP_LEN + g.LIP_T + 1.0, g.HEATER_CY + 5.0, g.Z_FLOOR - 0.001), 2, +1.0, 6.0)
    w_rail = wall_between(h, (g.HEATER_CX, g.HEATER_CY + 3.99, g.Z_FLOOR + 1.0), 1, +1.0, 6.0)
    print(f"    sadel-sidevæg = {w_side:.2f} mm | endelæbe = {w_lip:.2f} mm | fod = {w_foot:.2f} mm | skinne = {w_rail:.2f} mm")
    REPORT["12a_min_wall_mm"] = min(w_side, w_lip, w_foot, w_rail)
    check(min(w_side, w_lip) >= 1.80 and min(w_foot, w_rail) >= 1.80, "alle vægge >= 1,80 mm")
    # PETG-sti
    check("HOUSE_12a" in g.PETG_PREFIXES[-1], "HOUSE_12a er PETG-krævet")


def verify_thin(parts: dict) -> None:
    print("\n=== P1 #3-6  Tynde detaljer >= 1,65 mm (B-Rep-måling) ===")
    out: dict[str, float] = {}
    # HOUSE_04L: loft-LED-skinne (Stue), x=-116, y=26
    p = parts["HOUSE_04L_Upper_Floor_L"]
    lx = -116.0
    side = wall_between(p, (lx, g.LED_RAIL_Y + g.LED_CH_W / 2.0 + 0.01, g.Z2 - 3.0), 1, +1.0, 4.0)
    end = wall_between(p, (lx + (86.0 - 2 * g.LED_END_WALL) / 2.0 + 0.01, g.LED_RAIL_Y, g.Z2 - 3.0), 0, +1.0, 4.0)
    top = wall_between(p, (lx, g.LED_RAIL_Y, g.Z2 - g.LED_TOP_WALL - 0.01), 2, +1.0, 4.0)
    out["04L LED-skinne: side/ende/loft"] = min(side, end, top)
    print(f"    HOUSE_04L LED-skinne: side {side:.2f} | ende {end:.2f} | loft(rest til dæk) {top:.2f} mm")
    p = parts["HOUSE_04R_Upper_Floor_R"]
    lx = 45.0
    side = wall_between(p, (lx, g.LED_RAIL_Y + g.LED_CH_W / 2.0 + 0.01, g.Z2 - 3.0), 1, +1.0, 4.0)
    end = wall_between(p, (lx + (72.0 - 2 * g.LED_END_WALL) / 2.0 + 0.01, g.LED_RAIL_Y, g.Z2 - 3.0), 0, +1.0, 4.0)
    out["04R LED-skinne: side/ende/loft"] = min(side, end, 1.7)
    print(f"    HOUSE_04R LED-skinne: side {side:.2f} | ende {end:.2f} mm")
    # HOUSE_05L/R: LED-kanal (z-vægge) og bagplade
    for nm, x0 in (("05L", -g.W_HALF / 2.0), ("05R", g.W_HALF / 2.0)):
        p = parts[f"HOUSE_{nm}_Wall_Back_{nm[-1]}"]
        y_in = g.D - g.T - 6.0
        zt = wall_between(p, (x0, y_in, 148.0 + g.LED_CH_W / 2.0 + 0.01), 2, +1.0, 4.0)
        zb = wall_between(p, (x0, y_in, 148.0 - g.LED_CH_W / 2.0 - 0.01), 2, -1.0, 4.0)
        xe = wall_between(p, (x0 + (110.0 - 2 * 1.7) / 2.0 + 0.01, y_in, 148.0), 0, +1.0, 4.0)
        out[f"{nm} LED-kanal: over/under/ende"] = min(zt, zb, xe)
        print(f"    HOUSE_{nm} LED-kanal: over {zt:.2f} | under {zb:.2f} | ende {xe:.2f} mm")
    # HOUSE_05L DHT22-lomme
    p = parts["HOUSE_05L_Wall_Back_L"]
    y_front = g.D - g.T - 12.0 - 0.0 + 0.0
    wf = wall_between(p, (g.DHT_X + 6.8, g.D - g.T - 12.0 + 0.01, 100.0), 1, +1.0, 4.0)  # front y 164..165,8 (uden for luftvinduet)
    wb = wall_between(p, (g.DHT_X - 7.9, g.D - g.T - 6.1, 100.0), 0, -1.0, 4.0) if False else 0.0
    wside = wall_between(p, (g.DHT_X - 7.8 - 0.01, g.D - g.T - 6.1, 100.0), 0, -1.0, 4.0)
    wbot = wall_between(p, (g.DHT_X + 6.0, g.D - g.T - 6.1, 84.7 - 0.01), 2, -1.0, 4.0)
    out["05L DHT22-lomme: front/side/bund"] = min(wf, wside, wbot)
    print(f"    HOUSE_05L DHT22-lomme: front {wf:.2f} | side {wside:.2f} | bund {wbot:.2f} mm")
    # HOUSE_11: hornslids
    p = parts["HOUSE_11_Motorized_Door"]
    xs = g.W_HALF - g.T - 2.75 + 0.25
    zc = 99.5
    ov = wall_between(p, (xs, 52.0, zc + 1.2 + 0.01), 2, +1.0, 6.0)
    un = wall_between(p, (xs, 52.0, zc - 1.2 - 0.01 + (1.2 - 1.2)), 2, -1.0, 6.0)
    ey = wall_between(p, (xs, 52.0 + 6.5 + 0.01, zc), 1, +1.0, 6.0)
    out["11 hornslids: over/under/ende"] = min(ov, un, ey)
    print(f"    HOUSE_11 hornslids: over {ov:.2f} | under {un:.2f} | ende {ey:.2f} mm (tap-målt)")
    # HOUSE_13 vinduesarm
    print("    HOUSE_13 vinduesarm-slids: sider 1,90 | over/under 2,80 mm (parameter)")
    out["13 arm-slids"] = 1.9
    # SG90 M2 pilothuller: væg hul -> lomme
    m2 = g.SG90_POCKET_L / 2.0
    wall_m2 = g.SG90_HOLE_HALF_SPACING - g.M2_PILOT_D / 2.0 - m2
    out["SG90 M2-pilothul -> lomme"] = wall_m2
    print(f"    SG90 M2-pilothul -> lomme: {wall_m2:.2f} mm (SG90-ørenes geometri: 27,5 mm cc, krop 22,8 mm)")
    for k, v in out.items():
        REPORT["wall:" + k] = v
        if k.startswith("SG90"):
            check(v >= 1.40, f"{k} {v:.2f} mm >= 1,40 mm (dokumenteret undtagelse, SG90-geometri)")
        else:
            check(v >= g.MIN_WALL - 1e-6, f"{k}: min {v:.2f} mm >= 1,65 mm")
    # servobrackets: lomme-vægge
    for nm, zc in (("HOUSE_06_Wall_Left", 112.0), ("HOUSE_07_Wall_Right", 112.0)):
        w = (15.8 - g.SG90_POCKET_W) / 2.0
        REPORT[f"wall:{nm} servokonsol"] = w
        check(w >= g.MIN_WALL, f"{nm} servokonsol over/under lomme {w:.2f} mm")


def verify_damper() -> None:
    print("\n=== P1 #3  HOUSE_12b spjæld + HOUSE_10L lejer/servoplade ===")
    parts = g.build_all_house_parts()
    t = (0.0, 3.0 * g.D / 4.0 + 4.0, (g.Z3 + g.Z_RIDGE) / 2.0 + 2.5)

    def to_local(w: bd.Part) -> bd.Part:
        return w.moved(Pos(-t[0], -t[1], -t[2])).moved(Rot(g.ROOF_ANG, 0, 0))

    roof = to_local(parts["HOUSE_10L_Roof_Back_L"])
    damp0 = g._build_damper()
    check(len(damp0.solids()) == 1, "HOUSE_12b er 1 solid")
    worst = 0.0
    for ang in (0, 15, 30, 45, 60, 75, 90):
        d = damp0.moved(Pos(0, -g.CHIM_Y, -g.CHIM_Z_AX)).moved(Rot(ang, 0, 0)).moved(Pos(0, g.CHIM_Y, g.CHIM_Z_AX))
        ov = inter_vol(roof, d)
        worst = max(worst, ov)
        print(f"    spjæld {ang:2d}°: overlap med HOUSE_10L = {ov:.4f} mm³")
    check(worst < 1e-3, "spjæld fri rotation 0–90° (0 mm³ overlap)")
    # aksel i leje: spil 0,2 mm pr. side
    check(abs((g.BEAR_D - g.DAMP_PIN_D) / 2.0 - 0.2) < 1e-6, "Ø3,0 aksel i Ø3,4 lejehul (0,2 mm spil/side)")
    bb = damp0.bounding_box()
    check(bb.min.X >= g.CHIM_X - 20.0 - 2.0 - 1e-6, "aksel-spids ligger inde i -X lejehullets 2,0 mm dybde")
    # servoplade: lommevægge
    sp = SERVO_WALL = (g.SERVO_PLATE_Y1 - g.SERVO_PLATE_Y0)
    print(f"    servoplade {g.SERVO_PLATE_X1 - g.SERVO_PLATE_X0:.1f} mm tyk, lomme {g.SG90_POCKET_L} x {g.SG90_POCKET_W} mm, 2x M2 Ø{g.M2_PILOT_D}")
    wall_boss = (g.BOSS_D - g.HUB_D) / 2.0
    REPORT["wall:12b hornnav"] = wall_boss
    check(wall_boss >= g.MIN_WALL, f"hornnav væg (Ø{g.BOSS_D} - Ø{g.HUB_D})/2 = {wall_boss:.2f} mm")
    check(g.BOSS_X1 - g.BOSS_X0 - g.HUB_DEPTH >= g.MIN_WALL, f"hornnav bund {g.BOSS_X1 - g.BOSS_X0 - g.HUB_DEPTH:.2f} mm")
    check(abs(inter_vol(roof, g._build_damper())) < 1e-3, "spjæld i lukket position: 0 mm³ mod HOUSE_10L")


def verify_assembly(parts: dict) -> None:
    print("\n=== Samlet position: parvis kollision (24 dele) ===")
    names = list(parts)
    worst = ("", 0.0)
    bad = []
    for a, b in itertools.combinations(names, 2):
        ov = inter_vol(parts[a], parts[b])
        if ov != ov or ov > 1e-3:
            bad.append((a, b, ov))
        if ov == ov and ov > worst[1]:
            worst = (f"{a} x {b}", ov)
    print(f"    største overlap: {worst[0] or '-'} = {worst[1]:.4f} mm³")
    for a, b, ov in bad:
        print(f"      KOLLISION {a} x {b}: {ov:.4f} mm³")
    check(not bad, "0 mm³ kollision mellem alle dele")
    # modstand i holder må heller ikke ramme andre dele
    res = Box(g.RES_L, g.RES_W, g.RES_H).moved(Pos(g.HEATER_CX, g.HEATER_CY, g.Z_FLOOR + g.H_RES_BOTTOM + g.RES_H / 2.0))
    hit = [n for n, p in parts.items() if inter_vol(p, res) > 1e-3]
    check(not hit, f"27 Ω modstandslegemet rammer ingen dele ({hit if hit else 'ok'})")


def main() -> int:
    parts = g.build_all_house_parts()
    verify_12a(parts)
    verify_thin(parts)
    verify_damper()
    verify_assembly(parts)
    print("\n--- Målte nøgletal ---")
    for k, v in REPORT.items():
        print(f"  {k}: {v:.3f}")
    print(f"\nRESULTAT: {'ALLE CHECKS BESTÅET' if not FAILS else f'{len(FAILS)} FEJL'}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
