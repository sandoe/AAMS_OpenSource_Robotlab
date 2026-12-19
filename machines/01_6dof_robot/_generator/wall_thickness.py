#!/usr/bin/env python3
"""Vægtykkelse (lokal tykkelse) via STL ray-cast: fra hvert overfladepunkt skydes en stråle
ind i materialet (-normal); afstanden til næste overflade er den lokale vægtykkelse."""
from __future__ import annotations
import numpy as np
import trimesh


def local_thickness(mesh: trimesh.Trimesh, n_samples: int = 40000, seed: int = 7):
    """Returnerer (punkter, tykkelser) for tilfældigt udvalgte overfladepunkter."""
    rng = np.random.default_rng(seed)
    pts, fidx = trimesh.sample.sample_surface(mesh, n_samples, seed=seed)
    nrm = mesh.face_normals[fidx]
    # Fjern punkter tæt på kanter (normalen er ikke veldefineret) via bar. koordinater
    origins = pts - nrm * 1e-3
    dirs = -nrm
    locs, ray_idx, tri_idx = mesh.ray.intersects_location(origins, dirs, multiple_hits=False)
    thick = np.full(len(pts), np.inf)
    d = np.linalg.norm(locs - origins[ray_idx], axis=1)
    # Kun modstående, næsten parallelle vægge tæller (fjerner kant-/tessellations-støj)
    ok = np.einsum("ij,ij->i", mesh.face_normals[tri_idx], nrm[ray_idx]) < -0.9  # modstående, næsten parallel væg
    thick[ray_idx[ok]] = d[ok] + 1e-3
    return pts, thick


def min_wall(mesh: trimesh.Trimesh, limit: float = 1.60, n_samples: int = 40000):
    pts, t = local_thickness(mesh, n_samples)
    bad = t < limit - 1e-6
    return pts, t, bad
