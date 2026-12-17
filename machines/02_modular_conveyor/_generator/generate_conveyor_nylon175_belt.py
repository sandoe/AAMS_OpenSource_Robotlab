#!/usr/bin/env python3
"""
AAMS Pakke 2: 1.75 mm Nylon Filament Hinge-Pin Belt Link Generator
Generates dedicated 1.75 mm nylon filament hinge variants of both Pakke 2 belt links:
  1. CONV_06_Chain_Link_Nylon175.stl          (Standard: Ø6.06 mm knuckle OD, Ø2.15 mm bore, Ø3.5x1.0 mm flush heat-stake cones)
  2. CONV_HD_04_Heavy_Chain_Link_Nylon175.stl (Heavy Duty: Ø6.80 mm knuckle OD, Ø2.15 mm bore, Ø3.5x1.0 mm flush heat-stake cones)

Keeps exact external pitch (15.0 mm), width (48.0 mm), and sprocket engagement geometry identical
to the metal-pin links so they run on the exact same sprockets and conveyor frame.
Also generates ready-to-print .3mf plates using the official AAMS MK4 2026.3mf profile into:
  02_print_files/{prusa,bambu_orca,creality_generic}/nylon_175_belt/
"""
from __future__ import annotations

import math
from pathlib import Path

import trimesh
from conveyor_link_edges import finish_link
from build123d import Box, BuildPart, BuildSketch, Cone, Cylinder, Locations, Mode, Plane, Polygon, Pos, Rot, export_step, export_stl, extrude

from conveyor_print_common import (
    load_mk4_profile as _load_aams_mk4_config,
    load_print_mesh as _load_mesh,
    print_step_path,
    write_3mf as _write_3mf,
)

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
NYLON_STL_DIR = PRINT_DIR / "stl" / "nylon_175_belt"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")

# Hinge geometry constants for 1.75 mm nylon filament
NYLON_BORE_DIA = 2.15       # mm (free-running bore after FDM horizontal-hole shrinkage)
NYLON_BORE_R = NYLON_BORE_DIA / 2.0  # 1.075 mm
RECESS_OUTER_DIA = 3.50     # mm (flush heat-stake / flare cone outer diameter)
RECESS_OUTER_R = RECESS_OUTER_DIA / 2.0  # 1.75 mm
RECESS_DEPTH = 1.00         # mm (cone depth inward from the entry at Y = -23.3 mm)
OUTER_KNUCKLE_Y = 23.30     # mm (yc=20.4 + height/2=2.9)


NYLON_STOP_WALL = 1.50
NYLON_STOP_Y = OUTER_KNUCKLE_Y - NYLON_STOP_WALL


def build_nylon175_cutting_jig(cut_length_mm=46.60):
    from build123d import Text, FontStyle
    if not 4 < cut_length_mm < 54:
        raise ValueError("Cut plane outside jig")
    with BuildPart() as jig:
        with Locations((29, 0, 3)):
            Box(58, 18, 6)
        for y, length in ((-5, 46.0), (0, cut_length_mm), (5, 47.0)):
            with Locations((31, y, 5.5)):
                Box(56, 2.2, 3, mode=Mode.SUBTRACT)
            # Stop-side face of the blade slot is the reference.
            with Locations((3 + length + .3, y, 4.5)):
                Box(.6, 4.6, 4, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XY.offset(5.6)) as label:
                with Locations((25, y + 2.5)):
                    Text(f"1.75 / {length:.1f}", 2.4, font_style=FontStyle.BOLD)
            extrude(label.sketch, amount=.5, mode=Mode.SUBTRACT)
    return jig.part


def _subtract_nylon_hinge_bores():
    for xh, end in ((-7.5, 26), (7.5, NYLON_STOP_Y)):
        with Locations(Pos(xh, (end-26)/2, -1.2) * Rot(90, 0, 0)):
            Cylinder(NYLON_BORE_R, end+26, mode=Mode.SUBTRACT)

    over = 0.20
    cone_h = RECESS_DEPTH + over
    r_ext = RECESS_OUTER_R + over * (RECESS_OUTER_R - NYLON_BORE_R) / RECESS_DEPTH
    y_center = OUTER_KNUCKLE_Y - RECESS_DEPTH + cone_h / 2.0  # 22.90 mm

    with Locations(Pos(7.5, -y_center, -1.2) * Rot(90, 0, 0)):
        Cone(bottom_radius=NYLON_BORE_R, top_radius=r_ext, height=cone_h, mode=Mode.SUBTRACT)


def _d_crown_profile(x_c: float, r: float, x_flat_half: float, z_top: float, z_pin: float = -1.2):
    cham = r - x_flat_half
    return [
        (x_c - r, z_pin),
        (x_c + r, z_pin),
        (x_c + r, z_top - cham),
        (x_c + x_flat_half, z_top),
        (x_c - x_flat_half, z_top),
        (x_c - r, z_top - cham),
    ]


def build_standard_nylon175_link():
    """
    CONV_06_Chain_Link_Nylon175 (Pitch = 15.0 mm, Width = 48.0 mm):
      - Identical external slat, underside ribs, sprocket pockets, and Ø6.06 mm (r=3.03 mm) knuckles
        to CONV_06_Chain_Link, with bed-connected 45° D-crowns for zero-support flat printing.
      - Ø2.15 mm (r=1.075 mm) bore for 1.75 mm nylon filament (min wall = 1.955 mm >= 1.2 mm).
      - Ø3.50 mm x 1.00 mm conical flush heat-stake recess at Y = -23.3 mm (rim wall = 1.28 mm >= 1.2 mm).
    """
    r_eye, r_cut, z_top = 3.03, 3.23, 3.0
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.3)):
            Box(13.6, 48.0, 3.4)
        with Locations((0.0, 0.0, -1.2)):
            Box(12.4, 10.0, 2.8)
        for sy in (-15.4, 15.4):
            with Locations((0.0, sy, -1.2)):
                Box(12.8, 2.8, 2.8)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(5.2, 8.0, 8.0, mode=Mode.SUBTRACT)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=6.6, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.3))) as sk:
                Polygon(_d_crown_profile(7.5, r_cut, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=6.6, mode=Mode.SUBTRACT)
        for yc, cut_height in ((-20.9, 7.2), (-6.8, 6.2), (6.8, 6.2), (20.9, 7.2)):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=cut_height, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 0.5 * cut_height))) as sk:
                Polygon(_d_crown_profile(-7.5, r_cut, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=cut_height, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=5.8)
            with BuildSketch(Plane.XZ.offset(-(yc + 2.9))) as sk:
                Polygon(_d_crown_profile(7.5, r_eye, 2.20, z_top), align=None)
            extrude(sk.sketch, amount=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=6.2)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.1))) as sk:
                Polygon(_d_crown_profile(-7.5, r_eye, 2.20, z_top), align=None)
            extrude(sk.sketch, amount=6.2)
        _subtract_nylon_hinge_bores()
    return finish_link(p.part, z_top)


def build_hd_nylon175_link():
    """
    CONV_HD_04_Heavy_Chain_Link_Nylon175 (Pitch = 15.0 mm, Width = 48.0 mm):
      - Identical external thickened 3.8 mm slat, 3x stiffening ribs, sprocket pockets, and Ø6.80 mm (r=3.40 mm)
        knuckles to CONV_HD_04_Heavy_Chain_Link, with bed-connected 45° D-crowns for zero-support flat printing.
      - Ø2.15 mm (r=1.075 mm) bore for 1.75 mm nylon filament (min wall = 2.325 mm >= 1.2 mm).
      - Ø3.50 mm x 1.00 mm conical flush heat-stake recess at Y = -23.3 mm (rim wall = 1.65 mm >= 1.2 mm).
    """
    r_eye, r_cut, z_top = 3.40, 3.60, 3.40
    with BuildPart() as p:
        with Locations((0.0, 0.0, 1.5)):
            Box(13.6, 48.0, 3.8)
        with Locations((0.0, 0.0, -1.6)):
            Box(12.6, 10.4, 3.6)
        for sy in (-15.3, 15.3):
            with Locations((0.0, sy, -1.6)):
                Box(12.8, 3.0, 3.6)
        for py in (-9.4, 9.4):
            with Locations((0.0, py, 1.5)):
                Box(5.2, 8.0, 9.0, mode=Mode.SUBTRACT)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=6.6, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.3))) as sk:
                Polygon(_d_crown_profile(7.5, r_cut, 2.60, z_top), align=None)
            extrude(sk.sketch, amount=6.6, mode=Mode.SUBTRACT)
        for yc, cut_height in ((-20.9, 7.2), (-6.8, 6.2), (6.8, 6.2), (20.9, 7.2)):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_cut, height=cut_height, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XZ.offset(-(yc + 0.5 * cut_height))) as sk:
                Polygon(_d_crown_profile(-7.5, r_cut, 2.60, z_top), align=None)
            extrude(sk.sketch, amount=cut_height, mode=Mode.SUBTRACT)
        for yc in (-20.4, -6.8, 6.8, 20.4):
            with Locations(Pos(7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=5.8)
            with BuildSketch(Plane.XZ.offset(-(yc + 2.9))) as sk:
                Polygon(_d_crown_profile(7.5, r_eye, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=5.8)
        for yc in (-13.6, 0.0, 13.6):
            with Locations(Pos(-7.5, yc, -1.2) * Rot(90, 0, 0)):
                Cylinder(radius=r_eye, height=6.2)
            with BuildSketch(Plane.XZ.offset(-(yc + 3.1))) as sk:
                Polygon(_d_crown_profile(-7.5, r_eye, 2.40, z_top), align=None)
            extrude(sk.sketch, amount=6.2)
        _subtract_nylon_hinge_bores()
    return finish_link(p.part, z_top)


NYLON_BELT_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "3",
    "notes": "AAMS Pakke 2 Modular Conveyor — 1.75 mm Nylon Filament Hinge Belt Links (AAMS MK4 2026 PETG, 0 support).",
})


def _write_nylon(filename, items, config, printers=SLICER_DIRS):
    return _write_3mf(filename, items, config, printers, "nylon_175_belt", 3)


def main():
    NYLON_STL_DIR.mkdir(parents=True, exist_ok=True)

    std_stl = NYLON_STL_DIR / "CONV_06_Chain_Link_Nylon175.stl"
    hd_stl = NYLON_STL_DIR / "CONV_HD_04_Heavy_Chain_Link_Nylon175.stl"

    print("Building 1.75 mm nylon filament hinge belt links...")
    standard_part = build_standard_nylon175_link()
    hd_part = build_hd_nylon175_link()
    export_stl(standard_part, str(std_stl), tolerance=0.02, angular_tolerance=0.08)
    export_step(standard_part, str(print_step_path(std_stl)))
    export_stl(hd_part, str(hd_stl), tolerance=0.02, angular_tolerance=0.08)
    export_step(hd_part, str(print_step_path(hd_stl)))
    print(f"  [STL OK] {std_stl}")
    print(f"  [STL OK] {hd_stl}")

    std_mesh = _load_mesh(std_stl)
    hd_mesh = _load_mesh(hd_stl)
    print(f"  Standard link printed footprint: {std_mesh.extents[0]:.2f} x {std_mesh.extents[1]:.2f} x {std_mesh.extents[2]:.2f} mm")
    print(f"  HD link printed footprint:       {hd_mesh.extents[0]:.2f} x {hd_mesh.extents[1]:.2f} x {hd_mesh.extents[2]:.2f} mm")

    # Standard Nylon 1.75 mm plates
    std_test = [
        ("CONV_06_Chain_Link_Nylon175_Test1", std_mesh, (50.0, 80.0)),
        ("CONV_06_Chain_Link_Nylon175_Test2", std_mesh, (50.0, 112.0)),
    ]
    std_4a = [
        (f"CONV_06_Chain_Link_Nylon175_{idx + 1:02d}", std_mesh, (31.0 + (idx % 4) * 52.0, 20.0 + (idx // 4) * 26.0))
        for idx in range(26)
    ]
    std_4b = [
        (f"CONV_06_Chain_Link_Nylon175_{idx + 27:02d}", std_mesh, (31.0 + (idx % 4) * 52.0, 25.0 + (idx // 4) * 26.0))
        for idx in range(20)
    ]

    # Heavy Duty Nylon 1.75 mm plates
    hd_test = [
        ("CONV_HD_04_Heavy_Chain_Link_Nylon175_Test1", hd_mesh, (50.0, 80.0)),
        ("CONV_HD_04_Heavy_Chain_Link_Nylon175_Test2", hd_mesh, (50.0, 112.0)),
    ]
    hd_3a = [
        (f"CONV_HD_04_Heavy_Chain_Link_Nylon175_{idx + 1:02d}", hd_mesh, (31.0 + (idx % 4) * 52.0, 22.0 + (idx // 4) * 27.0))
        for idx in range(24)
    ]
    hd_3b = [
        (f"CONV_HD_04_Heavy_Chain_Link_Nylon175_{idx + 25:02d}", hd_mesh, (31.0 + (idx % 4) * 52.0, 22.0 + (idx // 4) * 27.0))
        for idx in range(22)
    ]

    specs = [
        ("Pakke2_Nylon175_Testplade_2x_Kaedeled_PETG.3mf",            std_test),
        ("Pakke2_Nylon175_Plade4A_26x_Kaedeled_Batch1_PETG.3mf",      std_4a),
        ("Pakke2_Nylon175_Plade4B_20x_Kaedeled_Batch2_PETG.3mf",      std_4b),
        ("Pakke2_Nylon175_HD_Testplade_2x_HD_Kaedeled_PETG.3mf",      hd_test),
        ("Pakke2_Nylon175_HD_Plade3A_24x_HD_Kaedeled_Batch1_PETG.3mf", hd_3a),
        ("Pakke2_Nylon175_HD_Plade3B_22x_HD_Kaedeled_Batch2_PETG.3mf", hd_3b),
    ]

    tool = NYLON_STL_DIR / "CONV_TOOL_01_Nylon175_Cutting_Jig.stl"
    jig = build_nylon175_cutting_jig()
    export_stl(jig, str(tool), tolerance=.02, angular_tolerance=.1)
    export_step(jig, str(print_step_path(tool)))
    for test in (std_test, hd_test):
        test.append((tool.stem, _load_mesh(tool), (130,96)))
    batch_cfg = NYLON_BELT_SLIC3R_CONFIG.replace("; brim_width = 3", "; brim_width = 1.5")
    for fname, items in specs:
        if "Testplade" in fname:
            _write_nylon(fname, items, NYLON_BELT_SLIC3R_CONFIG)
            continue
        _write_nylon(fname, items, batch_cfg, ("bambu_orca", "creality_generic"))
        first = "Batch1" in fname
        count = 31 if first else 15
        name, mesh, _ = items[0]
        rotated = mesh.copy().apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, [0,0,1]))
        batch = []
        for i in range(count):
            xy = (34 + 52*(i%4), 27 + 26*(i//4)) if i < 28 else (230, 53 + 52*(i-28))
            batch.append((f"{name[:-2]}{i+(1 if first else 32):02d}", mesh if i < 28 else rotated, xy))
        _write_nylon(fname.replace(f"_{len(items)}x", f"_{count}x"), batch, batch_cfg, ("prusa",))


if __name__ == "__main__":
    main()
