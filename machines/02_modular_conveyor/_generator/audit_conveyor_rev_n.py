"""Audit Rev N production files, optionally slice and fail on CLI warnings."""

import argparse
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile

from build123d import import_step
import numpy as np
from scipy.spatial import cKDTree
from shapely import MultiPoint
import trimesh
import yaml

from conveyor_print_common import PRINT_DIR, print_step_path, validate_plate_bounds

HERE = Path(__file__).resolve().parent


@lru_cache(None)
def source(name):
    path = PRINT_DIR / "stl" / name
    m = trimesh.load(path, force="mesh")
    s = import_step(str(print_step_path(path)))
    assert s.is_valid and len(s.solids()) == 1 and m.is_volume, name
    box = s.bounding_box()
    assert np.allclose(m.bounds, [tuple(box.min), tuple(box.max)], atol=0.05), name
    assert abs(m.volume / s.volume - 1) < 0.005, name
    return m


def check_model(name, m):
    stl = source(name)
    if "_Frame_Side_" in name:
        # The print-only layer adds two ears. Compare upper vertices independently.
        assert 29 < m.volume - stl.volume < 32, name
        a, b = (mesh.vertices[mesh.vertices[:, 2] > 0.21] for mesh in (m, stl))
        a = a - a.min(axis=0)
        b = b - b.min(axis=0)
    else:
        assert (
            len(stl.faces) == len(m.faces) and abs(m.volume / stl.volume - 1) < 0.001
        ), name
        a, b = m.vertices, stl.vertices
        if not np.allclose(m.extents, stl.extents, atol=0.001):
            b = b[:, [1, 0, 2]] * [-1, 1, 1]
        b = b - (b.max(axis=0) + b.min(axis=0)) / 2
        b[:, 2] -= b[:, 2].min()
    assert cKDTree(b).query(a)[0].max() < 0.001, name


def audit_plate(path, spec, printer, brim):
    with zipfile.ZipFile(path) as z:
        cfg = dict(
            re.findall(
                r"^; (\w+) = (.*)$", z.read("Metadata/Slic3r_PE.config").decode(), re.M
            )
        )
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    assert cfg["support_material"] == "0" and float(cfg["brim_width"]) == brim
    assert cfg["filament_type"] == "PETG" and cfg["printer_model"] == "MK4IS"
    assert all(
        float(cfg[k]) == v
        for k, v in [
            ("layer_height", 0.2),
            ("first_layer_height", 0.2),
            ("nozzle_diameter", 0.4),
        ]
    )
    remaining = dict(spec["inputs"])
    footprints = []
    objects = {obj.get("id"): obj for obj in root.findall(".//{*}object")}
    for item in root.findall(".//{*}item"):
        obj = objects[item.get("objectid")]
        label = obj.get("name")
        name = next(k for k in remaining if remaining[k] > 0)
        remaining[name] -= 1
        verts = np.array(
            [[float(v.get(k)) for k in "xyz"] for v in obj.findall(".//{*}vertex")]
        )
        faces = np.array(
            [
                [int(f.get(k)) for k in ("v1", "v2", "v3")]
                for f in obj.findall(".//{*}triangle")
            ]
        )
        m = trimesh.Trimesh(verts, faces, process=False)
        assert m.is_volume, label
        check_model(name, m)
        tf = np.fromstring(item.get("transform"), sep=" ").reshape(4, 3)
        assert np.array_equal(tf[:3], np.eye(3))
        m.apply_translation(tf[3])
        validate_plate_bounds(
            label, m.bounds, 215 if printer == "creality_generic" else 245
        )
        bed = m.triangles[m.triangles[:, :, 2].max(axis=1) < 0.0001]
        assert len(bed), label
        footprint = MultiPoint(bed[:, :, :2].reshape(-1, 2)).convex_hull
        assert footprint.area > 0
        footprints.append(footprint)
    assert not any(remaining.values()), remaining
    gap = min(a.distance(b) for a, b in combinations(footprints, 2))
    assert gap >= 2 * brim - 0.001, (path, gap)
    print(
        printer,
        path.stem,
        len(footprints),
        f"first-layer hull gap {gap:.4f} mm",
        flush=True,
    )


def check_features():
    from conveyor_rev_n_check import part, wheel, gear
    from build123d import Rot
    import math

    for key in ("06_Chain_Link_Nylon175", "HD_04_Heavy_Chain_Link_Nylon175"):
        s = part(key).moved(Rot(180, 0, 90).inverse())
        for y, solid in [(21.79, False), (21.81, True), (23.29, True), (23.31, False)]:
            assert s.is_inside((7.5, y, -1.2)) == solid, (key, y)
        for y in [-23.29, -22.80, -22.29]:
            r = 1.075 + max(-y - 22.30, 0) * 0.675
            assert s.is_inside((7.5 + r + 0.01, y, -1.2)) and not s.is_inside(
                (7.5 + r - 0.01, y, -1.2)
            )
        print(key, "stop, recess OK")
    for key in ["01A_Frame*Flat", "02A_Frame*Flat", "14_Tensioner_Slider_0Support"]:
        s = part(key)
        for depth in [0.01, 0.175, 0.349, 0.5]:
            z = 7 - depth if key.startswith("14") else depth
            r = 11.075 + max(0, 0.35 - depth)
            assert s.is_inside((r + 0.005, 0, z)) and not s.is_inside(
                (r - 0.005, 0, z)
            ), (key, z)
        print(key, "entry OK")
    for code in ["04", "05"]:
        parts = wheel(code)
        for a in gear.PIN_ANGLES_DEG:
            x, z = [8.2 * f(math.radians(a)) for f in (math.cos, math.sin)]
            for sign, disc in [(-1, "ToothDisc_L"), (1, "ToothDisc_R")]:
                for k, d in [("CenterHub", -1), (disc, 1)]:
                    for depth in [0.01, 0.125, 0.26]:
                        r = 1.55 + max(0.25 - depth, 0)
                        y = sign * (5.8 + d * depth)
                        assert parts[k].is_inside((x + r + 0.005, y, z)) and not parts[
                            k
                        ].is_inside((x + r - 0.005, y, z)), (code, k, a, y)
        print(code, "12 socket entrances OK")

    s = part("TOOL_01_Nylon175_Cutting_Jig")
    for y, length in [(-5, 46), (0, 46.6), (5, 47)]:
        assert s.is_inside((2.99, y, 5)) and not s.is_inside((3.01, y, 5))
        cut = 3 + length
        assert s.is_inside((cut - 0.01, y, 3)) and not s.is_inside((cut + 0.01, y, 3))
        assert not s.is_inside((cut + 0.59, y, 3)) and s.is_inside((cut + 0.61, y, 3))
    print("Jig slot datums and widths OK")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slice", action="store_true")
    args = parser.parse_args()
    check_features()
    manifest = yaml.safe_load((HERE / "conveyor_rev_n_manifest.yaml").read_text())
    for name, spec in manifest["plates"].items():
        assert (HERE / spec["generator"]).is_file()
        for printer, brim in spec["brim_mm"].items():
            path = PRINT_DIR / printer / name
            audit_plate(path, spec, printer, brim)
            if printer == "prusa":
                out = path.parent / "bgcode" / (path.stem + ".bgcode")
                if args.slice:
                    out.parent.mkdir(exist_ok=True)
                    r = subprocess.run(
                        [
                            "prusa-slicer",
                            "--export-gcode",
                            "--binary-gcode",
                            "--output",
                            str(out),
                            str(path),
                        ],
                        text=True,
                        capture_output=True,
                        check=True,
                    )
                    if re.search(
                        "warning|error|conflict|unstable|floating",
                        r.stdout + r.stderr,
                        re.I,
                    ):
                        raise RuntimeError(r.stdout + r.stderr)
                with out.open("rb") as f:
                    assert (
                        f.read(4) == b"GCDE"
                        and out.stat().st_mtime >= path.stat().st_mtime
                    )
    print(source.cache_info().currsize, "distinct STL/STEP pairs")


if __name__ == "__main__":
    main()
