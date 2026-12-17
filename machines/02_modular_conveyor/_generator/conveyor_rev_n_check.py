"""OCCT checks on the actual print STEP files, in assembly coordinates."""

from pathlib import Path
from itertools import combinations
from functools import lru_cache
from conveyor_occt import common_volume
from build123d import (
    Cylinder,
    Cone,
    Pos,
    Rot,
    Compound,
    RegularPolygon,
    extrude,
    import_step,
)
import generate_conveyor_split_sprockets as gear

ROOT = Path(__file__).resolve().parents[1] / "03_cad_and_drawings/step/print_variants"


@lru_cache(None)
def part(pattern):
    (path,) = ROOT.glob(f"*/CONV_{pattern}.step")
    model = import_step(str(path))
    assert model.is_valid and len(model.solids()) == 1, path
    return model


def axial(r, h, y=0):
    return Cylinder(r, h).moved(Pos(0, y, 0) * Rot(90, 0, 0))


def nylon_pin():
    # Nominal flush formed head. Raw stock is checked separately.
    return axial(0.875, 44.1, -0.25) + Cone(1.075, 1.75, 1).moved(
        Pos(0, -22.8, 0) * Rot(90, 0, 0)
    )


def wheel(code):
    parts = {}
    for suffix, angle, shift in [
        ("ToothDisc_L", -90, -5.8),
        ("CenterHub", 90, 5.8),
        ("ToothDisc_R", 90, -5.8),
    ]:
        parts[suffix] = part(code + "_*12T_" + suffix).moved(
            (Pos(0, 0, shift) * Rot(angle, 0, 0)).inverse()
        )
    for i, angle in enumerate(gear.PIN_ANGLES_DEG):
        tf = Rot(0, -angle, 0) * Pos(gear.PIN_BOLT_CIRCLE_R, -8.3, 0) * Rot(-90, 0, 0)
        parts[f"guide{i}"] = part("Sprocket_Alignment_Pin_3mm").moved(tf)
    washer = axial(3.5, 0.5) - axial(1.6, 1)
    nut = extrude(RegularPolygon(2.75, 6, major_radius=False), amount=2.4).moved(
        Rot(-90, 0, 0)
    ) - axial(1.5, 6)
    for i, angle in enumerate(gear.CLAMP_BOLT_ANGLES_DEG):
        tf = Rot(0, -angle, 0) * Pos(gear.CLAMP_BOLT_R, 0, 0)
        parts[f"M3x20_{i}"] = (axial(1.5, 20, 2) + axial(2.75, 3, -9.5)).moved(tf)
        parts[f"nut{i}"] = nut.moved(tf * Pos(0, 8, 0))
        for sign in (-1, 1):
            parts[f"washer{i}/{sign}"] = washer.moved(tf * Pos(0, sign * 7.75, 0))
    return parts


def check(variant):
    from verify_conveyor_interferences import (
        solve_closed_chain_pins,
        place_chain_links_from_pins,
    )

    nylon = variant == "nylon175-revn"
    link = part("06_Chain_Link_" + ("Nylon175" if nylon else "0Support")).moved(
        Rot(180, 0, 90).inverse()
    )
    pins = (
        {"raw": axial(0.875, 46.6, -1.5), "formed": nylon_pin()}
        if nylon
        else {"metal": axial(1, 45, -0.7)}
    )
    peaks = {}
    failures = set()

    def compare(group, a, b, label, press=False):
        ba, bb = bounds(a), bounds(b)
        if all(x >= y and u >= v for x, y, u, v in zip(ba.max, bb.min, bb.max, ba.min)):
            v = common_volume(a, b)
        else:
            v = 0.0
        if group not in peaks or v > peaks[group][0]:
            peaks[group] = (v, label)
            if v >= 0.001:
                print(group, label, repr(v), "mm³", flush=True)
        if v >= 0.001 and not press:
            failures.add(group)

    @lru_cache(None)
    def bounds(obj):
        return obj.bounding_box()

    wheels = []
    for code in ("04", "05"):
        pieces = wheel(code)
        for (na, a), (nb, b) in combinations(pieces.items(), 2):
            compare("gear internal", a, b, code + na + "/" + nb)
        wheels.append(Compound(children=list(pieces.values())))
    print("Wheel assemblies checked", flush=True)
    for n, c in [(44, 240), (64, 390), (84, 540)]:
        fixed = {
            "motor_cradle": part("03A_Motor_Cradle").moved(
                Pos(0, -53, 82) * Rot(-90, 0, 0) * Pos(0, 0, -20.5)
            ),
            "motor_lid": part("03B_Motor_Lid").moved(
                Pos(0, -53, 82) * Pos(0, 0, 16.0) * Rot(180, 0, 0)
            ),
        }
        for code, sign in [("01", -1), ("02", 1)]:
            for tag, dx in [("A", 0), ("B", c - 240)] + [
                ("M", i * 150) for i in range((c - 240) // 150)
            ]:
                tf = Pos(dx, 29 * sign, 82) * Rot(sign * 90, 0, 0) * Pos(0, 0, -3.5)
                fixed[f"{code}{tag}{dx}"] = part(code + tag + "_Frame*Flat").moved(tf)
            for x, key in [(0, "Drive_Bearing"), (c + 2.25, "Idler_Tensioner")]:
                fixed[key + code] = part(key + "_Retainer").moved(
                    Pos(x, 25.5 * sign, 82) * Rot(sign * 90, 0, 0)
                )
        for (na, a), (nb, b) in combinations(fixed.items(), 2):
            compare("fixed", a, b, na + "/" + nb)
        for dc, phase in [(0, p) for p in (0, 7.5, 15, 22.5, 30)] + [
            (-1, 0),
            (-0.5, 0),
            (-0.05, 0),
            (2.5, 0),
        ]:
            state = f"{n}/{dc}/{phase}"
            points, delta = solve_closed_chain_pins(n, c, dc_mm=dc, phase_deg=phase)
            links, _, play = place_chain_links_from_pins(link, points)
            moving = {}
            for x, angle, w, y in [
                (0, phase, wheels[0], 1),
                (c + dc, phase + delta, wheels[1], 5.5),
            ]:
                moving[f"gear{x}"] = w.moved(Pos(x, 0, 82) * Rot(0, 15 + angle, 0))
                moving[f"shaft{x}"] = axial(4, 95, y).moved(Pos(x, 0, 82))
            for sign in (-1, 1):
                moving[f"slider{sign}"] = part("14_Tensioner_Slider_0Support").moved(
                    Pos(c + dc, 29 * sign, 82) * Rot(-sign * 90, 0, 0) * Pos(0, 0, -3.5)
                )
            for key, y in [("08A_Encoder_Disc", 54), ("08B_Clamping_Collar", 44.5)]:
                moving[key] = part(key).moved(Pos(c + dc, y, 82) * Rot(90, 0, 0))
            for na, a in moving.items():
                for nb, b in fixed.items():
                    compare("moving/fixed", a, b, state + na + "/" + nb)
            for (na, a), (nb, b) in combinations(moving.items(), 2):
                compare("moving", a, b, state + na + "/" + nb)
            targets = fixed | moving
            for i, (x, z) in enumerate(points):
                label = state + f" #{i} "
                compare("neighbours", links[i - 1], links[i], label)
                for name, obj in targets.items():
                    compare("chain", links[i], obj, label + name)
                for kind, proto in pins.items():
                    pin = proto.moved(Pos(x, 0, z))
                    compare(kind + " outer", pin, links[i - 1], label, press=not nylon)
                    compare(kind + " inner", pin, links[i], label)
                    for name, obj in targets.items():
                        compare(kind + " external", pin, obj, label + name)
            bounds.cache_clear()
            print(state, "max pitch error", play, flush=True)
    for key, (v, where) in peaks.items():
        print(key, "max", repr(v), "mm³", where)
    return int(bool(failures))
