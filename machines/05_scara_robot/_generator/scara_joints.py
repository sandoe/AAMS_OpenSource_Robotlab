"""
Fælles geometri-hjælpere for AAMS Pakke 5 SCARA (Standard + Heavy Duty).

DIREKTE SERVOLED (J1/J2/J4): servoens udgangsaksel ligger KOAKSIALT på ledaksen.
Moment: servo-spline -> aluminiumshorn (25T OD25x3, 4xM3 BCD14 | SG90 rundhorn) -> 4 bolte -> barnelinket.
Ingen mellemliggende aksel/stift/leje på servoaksen (en gennemgående stift kan ikke dele aksen med splinen).
Alle funktioner kaldes INDE I en aktiv BuildPart-kontekst (build123d).
"""

from __future__ import annotations

import math

from build123d import Cylinder, Locations, Mode, Plane, BuildSketch, RectangleRounded, extrude

M3_CLR = 3.30
M3_INSERT = 4.55


def rbox(cx, cy, z0, dx, dy, dz, r=3.0, mode=Mode.ADD):
    rr = min(r, 0.45 * min(dx, dy))
    with BuildSketch(Plane.XY.offset(z0)) as sk:
        with Locations((cx, cy)):
            RectangleRounded(dx, dy, rr)
    return extrude(sk.sketch, amount=dz, mode=mode)


def cyl_z(cx, cy, z0, r, h, mode=Mode.ADD):
    with Locations((cx, cy, z0 + 0.5 * h)):
        return Cylinder(radius=r, height=h, mode=mode)


def servo_geometry(servo: dict, direction: int):
    """Returnerer (xc_offset, bx, by, bz) hvor xc_offset = X-afstand fra splineaksen til kropscentrum."""
    bx, by, bz = (float(v) for v in servo["body_mm"])
    off = float(servo["shaft_offset_mm"])
    # direction=+1: kroppen strækker sig mod +X fra splineaksen; -1: mod -X
    xc = direction * (0.5 * bx - off)
    return xc, bx, by, bz


def servo_pocket_up(cx, cy, z_case_top, servo: dict, direction: int = +1, ear_d: float = M3_INSERT):
    """Servo med spline OP, åben top. Kropstop = z_case_top. Ører hviler på afsats 'ear_plane' under toppen.
    Returnerer dict med nøglekoordinater til verifikation."""
    xc, bx, by, bz = servo_geometry(servo, direction)
    ear_dz = float(servo["ear_plane_from_output_mm"])
    pitch = float(servo["ear_pitch_mm"])
    ear_len = pitch + 4.6
    z_floor = z_case_top - bz
    z_ear = z_case_top - ear_dz
    x_body = cx + xc
    rbox(x_body, cy, z_floor, bx, by, bz + 2.0, r=1.0, mode=Mode.SUBTRACT)            # kropslomme (åben top)
    rbox(x_body, cy, z_ear, ear_len + 0.6, by + 0.4, ear_dz + 2.0, r=0.8, mode=Mode.SUBTRACT)  # ørespor
    for sx in (-0.5 * pitch, 0.5 * pitch):                                              # 4x indsats under afsats
        for sy in (-0.5 * float(servo["ear_y_mm"]), 0.5 * float(servo["ear_y_mm"])):
            cyl_z(x_body + sx, cy + sy, z_ear - 7.0, ear_d / 2.0, 7.5, mode=Mode.SUBTRACT)
    # kabel-/ventilationsslids i bunden mod den fri ende
    rbox(x_body + direction * 0.25 * bx, cy, z_floor - 1.0, 0.45 * bx, 0.5 * by, 5.0, r=2.0, mode=Mode.SUBTRACT)
    return {"shaft_xy": (cx, cy), "body_x": (x_body - bx / 2, x_body + bx / 2), "z_floor": z_floor,
            "z_case_top": z_case_top, "z_ear": z_ear, "ear_holes_x": (x_body - pitch / 2, x_body + pitch / 2)}


def servo_pocket_down(cx, cy, z_out_face, servo: dict, direction: int = -1, ear_d: float = M3_INSERT):
    """Servo med spline NED, åben i bunden (z_out_face = udgangsflade). Ører hænger under en afsats."""
    xc, bx, by, bz = servo_geometry(servo, direction)
    ear_dz = float(servo["ear_plane_from_output_mm"])
    pitch = float(servo["ear_pitch_mm"])
    ear_len = pitch + 4.6
    z_ear = z_out_face + ear_dz
    x_body = cx + xc
    rbox(x_body, cy, z_out_face - 1.0, bx, by, bz + 1.0, r=1.0, mode=Mode.SUBTRACT)
    rbox(x_body, cy, z_out_face - 1.0, ear_len + 0.6, by + 0.4, ear_dz + 1.0, r=0.8, mode=Mode.SUBTRACT)
    for sx in (-0.5 * pitch, 0.5 * pitch):
        for sy in (-0.5 * float(servo["ear_y_mm"]), 0.5 * float(servo["ear_y_mm"])):
            cyl_z(x_body + sx, cy + sy, z_ear - 0.5, ear_d / 2.0, 7.5, mode=Mode.SUBTRACT)
    # kabelkanal i toppen af lommen mod den fri ende
    rbox(x_body - direction * 0.25 * bx, cy, z_out_face + bz - 5.0, 0.45 * bx, 0.5 * by, 6.0, r=2.0, mode=Mode.SUBTRACT)
    return {"shaft_xy": (cx, cy), "body_x": (x_body - bx / 2, x_body + bx / 2), "z_out_face": z_out_face,
            "z_ear": z_ear, "ear_holes_x": (x_body - pitch / 2, x_body + pitch / 2)}


def horn_recess(cx, cy, z_face, horn: dict, facing: str):
    """Hornlomme + 4 pilot-/klaringshuller + centerhul (skrueadgang) i barnelinket.
    facing='bottom': lomme åbner nedad fra z_face (horn under linket -> servo under, spline op) — J1.
    facing='top'   : lomme åbner opad  fra z_face (horn over linket  -> servo over,  spline ned) — J2/J4."""
    od = float(horn["od_mm"]) + 0.4
    depth = float(horn["thickness_mm"]) + 0.2
    bcd = float(horn["bcd_mm"])
    hd = float(horn["hole_d_mm"])
    cd = float(horn["center_hole_d_mm"])
    through = float(horn.get("hole_through_mm", 70.0))
    if facing == "bottom":
        cyl_z(cx, cy, z_face - 0.5, od / 2.0, depth + 0.5, mode=Mode.SUBTRACT)
        z_h0 = z_face - 1.0
    else:
        cyl_z(cx, cy, z_face - depth, od / 2.0, depth + 0.5, mode=Mode.SUBTRACT)
        z_h0 = z_face - through + 1.0
    for deg in (0.0, 90.0, 180.0, 270.0):
        a = math.radians(deg)
        cyl_z(cx + 0.5 * bcd * math.cos(a), cy + 0.5 * bcd * math.sin(a), z_h0, hd / 2.0, through, mode=Mode.SUBTRACT)
    cyl_z(cx, cy, z_face - through + 1.0 if facing == "top" else z_face - 1.0, cd / 2.0, through, mode=Mode.SUBTRACT)
