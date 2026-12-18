"""Geometry + verification helpers for the AAMS Pakke 2 v2 CAD package (build123d / OCCT).

Design rules enforced here:
  * every part is authored in WORLD (assembly) coordinates and printed after a pure axis-aligned
    rotation + translation (stored as `world_to_print` metadata),
  * holes whose axis is horizontal in the print frame become teardrops whose roof is 40 deg from vertical
    (50 deg from horizontal), so the STL passes nz < -sin(45 deg) with margin (nz = -sin 40 = -0.643),
  * every printable bevel / roof / cone uses ROOF_DEG = 40 deg from vertical (never 45),
  * the overhang metric counts every downward facing triangle steeper than 45 deg from vertical
    (nz < -sin 45 deg, default 45.0) above Z=0.05 -> flat ceilings and bridges count.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np
import trimesh
from build123d import Axis, Box, Cylinder, Face, Location, Plane, Pos, Rot, Solid, Vector, Wire, Compound

ROOF_DEG = 40.0                                   # max printable overhang, measured from vertical
TAN_ROOF = math.tan(math.radians(ROOF_DEG))      # run per unit rise of a printable roof (0.839)
ROOF_PHI = 90.0 - ROOF_DEG                       # teardrop tangent point, measured from the print-up axis
TEAR = 1.0 / math.cos(math.radians(ROOF_PHI))    # apex distance / radius of the teardrop (1.556)


def rise_for(run: float) -> float:
    """Vertical rise needed so a roof that spans `run` horizontally stays <= ROOF_DEG from vertical."""
    return run / TAN_ROOF


# ----------------------------------------------------------------------------- primitives
def bx(x0, x1, y0, y1, z0, z1):
    """Axis-aligned box from min/max coordinates."""
    assert x1 > x0 and y1 > y0 and z1 > z0, (x0, x1, y0, y1, z0, z1)
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(axis: str, a: float, b: float, r: float, lo: float, hi: float):
    """Cylinder along `axis` between lo..hi. (a,b) = (y,z) for x, (x,z) for y, (x,y) for z."""
    h = hi - lo
    mid = 0.5 * (lo + hi)
    if axis == "x":
        return Pos(mid, a, b) * Rot(0, 90, 0) * Cylinder(r, h)
    if axis == "y":
        return Pos(a, mid, b) * Rot(-90, 0, 0) * Cylinder(r, h)
    return Pos(a, b, mid) * Cylinder(r, h)


def cone_y(r0: float, r1: float, y0: float, y1: float):
    """Cone along Y from radius r0 at y0 to radius r1 at y1 (about X=Z=0)."""
    d = 1.0 if y1 > y0 else -1.0
    return Solid.make_cone(r0, r1, abs(y1 - y0), Plane(origin=(0, y0, 0), z_dir=(0, d, 0)))


def prism(axis: str, pts: Iterable[tuple[float, float]], lo: float, hi: float):
    """Extrude a 2D polygon along `axis` from lo to hi. pts are (y,z) for x, (x,z) for y, (x,y) for z."""
    pts = list(pts)
    if axis == "x":
        v = [Vector(lo, p[0], p[1]) for p in pts]
        d = Vector(hi - lo, 0, 0)
    elif axis == "y":
        v = [Vector(p[0], lo, p[1]) for p in pts]
        d = Vector(0, hi - lo, 0)
    else:
        v = [Vector(p[0], p[1], lo) for p in pts]
        d = Vector(0, 0, hi - lo)
    sol = Solid.extrude(Face(Wire.make_polygon(v, close=True)), d)
    if sol.volume < 0:  # reversed polygon winding
        return prism(axis, pts[::-1], lo, hi)
    return sol


def unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


# ----------------------------------------------------------------------------- print-aware drilling
class Drill:
    """Hole factory aware of the print-up direction (world vector)."""

    def __init__(self, up):
        self.up = unit(up)

    def tool(self, axis, c, r, length, offset=0.0):
        """Tool solid: cylinder (axis parallel to print Z) or 40 deg-from-vertical teardrop (roof toward print +Z).
        `c` is the centre of the hole, `length` total, `offset` shifts the tool along `axis`."""
        a = unit(axis)
        c = np.asarray(c, float) + a * offset
        start = c - a * length / 2
        if abs(float(np.dot(a, self.up))) > 0.999:
            return Solid.make_cylinder(r, length, Plane(origin=tuple(start), z_dir=tuple(a)))
        e1 = self.up - a * float(np.dot(self.up, a))
        e1 = unit(e1)
        e2 = np.cross(a, e1)
        pts = [c + e1 * r * TEAR]
        for k in range(0, 49):  # ROOF_PHI .. 360-ROOF_PHI measured from the print-up axis
            th = math.radians(ROOF_PHI + (360.0 - 2.0 * ROOF_PHI) * k / 48.0)
            pts.append(c + r * (math.cos(th) * e1 + math.sin(th) * e2))
        wire = Wire.make_polygon([Vector(*(p - a * length / 2)) for p in pts], close=True)
        return Solid.extrude(Face(wire), Vector(*(a * length)))

    def hole(self, part, axis, c, r, length, offset=0.0):
        return part - self.tool(axis, c, r, length, offset)

    def hole_span(self, part, axis, c, r, t0, t1):
        """Hole along `axis` from parameter t0 to t1 measured from the point c (t=0)."""
        a = unit(axis)
        mid = np.asarray(c, float) + a * (t0 + t1) / 2
        return part - self.tool(a, mid, r, t1 - t0)


def gable_x(part, d, x0, x1, cy, zb, zs, w):
    """Rectangular cut through an X-normal wall (x0..x1) with a 40 deg-from-vertical peaked roof: w wide, base zb, shoulder zs."""
    hw = w / 2
    pts = [(cy - hw, zb), (cy + hw, zb), (cy + hw, zs), (cy, zs + rise_for(hw)), (cy - hw, zs)]
    return part - prism("x", pts, x0, x1)


def gable_y(part, cx, y0, y1, zb, zs, w):
    hw = w / 2
    pts = [(cx - hw, zb), (cx + hw, zb), (cx + hw, zs), (cx, zs + rise_for(hw)), (cx - hw, zs)]
    return part - prism("y", pts, y0, y1)


# ----------------------------------------------------------------------------- print orientation
_UP_SPEC = {
    (0, 0, 1): [],
    (0, 0, -1): [("X", 180.0)],
    (0, 1, 0): [("X", 90.0)],
    (0, -1, 0): [("X", -90.0)],
    (1, 0, 0): [("Y", -90.0)],
    (-1, 0, 0): [("Y", 90.0)],
}
_AXES = {"X": Axis.X, "Y": Axis.Y, "Z": Axis.Z}


def _rot(axis: str, deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = np.eye(4)
    if axis == "X":
        m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    elif axis == "Y":
        m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    else:
        m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def to_print(part, up):
    """Rotate so `up` -> +Z, centre XY on the bbox, bbox min Z -> 0. Returns (print_part, 4x4 world->print)."""
    spec = _UP_SPEC[tuple(int(round(v)) for v in unit(up))]
    m = np.eye(4)
    p = part
    for name, deg in spec:
        p = p.rotate(_AXES[name], deg)
        m = _rot(name, deg) @ m
    bb = p.bounding_box()
    t = np.array([-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z])
    p = p.moved(Pos(*t))
    tm = np.eye(4)
    tm[:3, 3] = t
    return p, tm @ m


# ----------------------------------------------------------------------------- verification
def overhang_area(mesh: trimesh.Trimesh, max_deg_from_vertical: float = 45.0) -> float:
    """Total area (mm^2) of downward-facing triangles above Z=0.05 steeper than `max_deg_from_vertical`
    (flat ceilings / bridges count; a 40 deg roof does not)."""
    thr = -math.sin(math.radians(max_deg_from_vertical))
    zmax = mesh.vertices[mesh.faces, 2].max(axis=1)
    mask = (zmax > 0.05) & (mesh.face_normals[:, 2] < thr)
    return float(mesh.area_faces[mask].sum())


# ----------------------------------------------------------------------------- bodies of revolution about a Y-parallel axis
def revolve_y(pts_rs, y0: float, toward: int, xc: float, zc: float):
    """Solid of revolution about the line (x=xc, z=zc) parallel to Y. pts_rs = closed (r, s) polygon, s = distance from the
    support face y0 measured along `toward` (+1/-1) along Y."""
    vec = [Vector(r, y0 + toward * s, 0.0) for r, s in pts_rs]
    sol = Solid.revolve(Face(Wire.make_polygon(vec, close=True)), 360.0, Axis.Y)
    return sol.moved(Pos(xc, 0.0, zc))


def swept_revolve_y(pts_rs, y0: float, toward: int, t0: float, t1: float, zc: float):
    """Body of revolution (profile touching the axis, r=0) translated along X from t0 to t1: end bodies + the axial
    cross-section prism (exact swept volume for a solid-of-revolution profile)."""
    out = revolve_y(pts_rs, y0, toward, t0, zc)
    if t1 > t0:
        out = out + revolve_y(pts_rs, y0, toward, t1, zc)
        up = [(y0 + toward * s, zc + r) for r, s in pts_rs]
        lo = [(y0 + toward * s, zc - r) for r, s in reversed(pts_rs) if r > 1e-9]
        out = out + prism("x", up + lo, t0, t1)
    return out
