#!/usr/bin/env python3
"""Ray-cast vægtykkelsestjek for alle 15 SCARA-STL'er (min. krav 1,60 mm).

Metode: N overfladeprøver (areal-vægtet) -> stråle ind i godset langs -normal -> afstand til modstående væg
(kun hits hvor modstående flade er næsten parallel, normal.dot(hit_normal) < -0.9, så kanteffekter ikke tæller).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent.parent
STL_DIRS = [ROOT / "03_cad_and_drawings" / "stl", ROOT / "03_cad_and_drawings" / "heavy_duty_2kg" / "stl"]
MIN_WALL = 1.60


def measure(path: Path, n: int = 120000, seed: int = 1):
    mesh = trimesh.load(str(path), force="mesh")
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = mesh.face_normals[fidx]
    origins = pts - nrm * 0.02
    dirs = -nrm
    locs, ray_idx, tri_idx = mesh.ray.intersects_location(origins, dirs, multiple_hits=False)
    thick = np.full(n, np.inf)
    good = np.zeros(n, dtype=bool)
    dots = np.einsum("ij,ij->i", nrm[ray_idx], mesh.face_normals[tri_idx])
    d = np.linalg.norm(locs - origins[ray_idx], axis=1) + 0.02
    sel = dots < -0.9
    thick[ray_idx[sel]] = d[sel]
    good[ray_idx[sel]] = True
    t = thick[good]
    p = pts[good]
    i = int(np.argmin(t))
    return float(t[i]), p[i], float(np.percentile(t, 1)), int(good.sum()), mesh


def thin_clusters(path: Path, n: int = 120000):
    """Grupperer tynde prøver pr. (tykkelse, normalretning) og returnerer bbox af hver gruppe."""
    mesh = trimesh.load(str(path), force="mesh")
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=1)
    nrm = mesh.face_normals[fidx]
    locs, ray_idx, tri_idx = mesh.ray.intersects_location(pts - nrm * 0.02, -nrm, multiple_hits=False)
    dots = np.einsum("ij,ij->i", nrm[ray_idx], mesh.face_normals[tri_idx])
    d = np.linalg.norm(locs - (pts - nrm * 0.02)[ray_idx], axis=1) + 0.02
    sel = (dots < -0.9) & (d < MIN_WALL)
    groups = {}
    for pt, t, nn in zip(pts[ray_idx[sel]], d[sel], nrm[ray_idx[sel]]):
        key = (round(float(t), 1), tuple(np.round(nn, 1)))
        groups.setdefault(key, []).append(pt)
    out = []
    for (t, nn), plist in groups.items():
        a = np.array(plist)
        out.append((t, nn, len(plist), a.min(axis=0), a.max(axis=0)))
    return sorted(out, key=lambda v: v[0])


def main() -> int:
    if len(sys.argv) > 1:
        for d in STL_DIRS:
            for f in sorted(d.glob(sys.argv[1] + "*.stl")):
                print(f.stem)
                for t, nn, cnt, lo, hi in thin_clusters(f):
                    print(f"  t={t:.1f} n={nn} cnt={cnt} bbox X[{lo[0]:.1f},{hi[0]:.1f}] Y[{lo[1]:.1f},{hi[1]:.1f}] Z[{lo[2]:.1f},{hi[2]:.1f}]")
        return 0
    rows = []
    for d in STL_DIRS:
        for f in sorted(d.glob("*.stl")):
            tmin, loc, p1, ng, _ = measure(f)
            rows.append((f.stem, tmin, loc, p1, ng))
    print(f"{'STL':42s} {'min wall mm':>11s} {'p1 mm':>7s}  location (x,y,z)")
    bad = 0
    for name, tmin, loc, p1, ng in rows:
        flag = "OK " if tmin >= MIN_WALL else "THIN"
        bad += tmin < MIN_WALL
        print(f"{name:42s} {tmin:11.3f} {p1:7.2f}  ({loc[0]:.1f},{loc[1]:.1f},{loc[2]:.1f}) {flag}")
    print(f"STL checked: {len(rows)} | thin (<{MIN_WALL} mm): {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
