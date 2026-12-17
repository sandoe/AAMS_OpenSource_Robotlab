#!/usr/bin/env python3
"""
==============================================================================
AAMS Pakke 2: 2-Piece Openable Zero-Support NEMA 17 Motor Mount Generator
              (CONV_03A_Motor_Cradle + CONV_03B_Motor_Lid)
==============================================================================
Redesigns CONV_03 into an openable 2-piece 0-support assembly:
  1. CONV_03A_Motor_Cradle (bottom U-cradle, motor faceplate flat on Z_print = 0):
       - Preserves exact motor faceplate (Y in [-20.5, -14.0], 6.5 mm thick, Ø23.0 pilot,
         4x M3 at (±15.5, ±15.5)) and rail-side flange (Y in [+15.5, +20.5], Ø18.4 lower
         608ZZ lip + AntiRotLip at Z = -18.5).
       - Completely open top (Z > +2.0 between flanges) and open ±X sides below Z = -11.5
         (|X| <= 11.5 below Z = -11.5): gives straight tool access to ALL 4x M3 motor bolts
         even while bolted to the conveyor, and full access to the 5x8 coupler!
       - Short 45°-gusseted M4 rail ears at X = ±25.0, Z = 0.0 (no 36 mm blind tunnels;
         Ø7.4 mm bore clears the 42x42 mm NEMA 17 body with >= 1.70 mm radial wall).
       - Twin captive M3 hex-nut pockets on side walls (X = ±16.8, Y = 0.0, Z = +2.0)
         with 45° printable roofs.
  2. CONV_03B_Motor_Lid (removable top half-shell, printed inverted Z = +23.0 on bed):
       - Covers the Ø24.4 mm coupler channel + 40.6° 608ZZ cone from above (Z in [+2.0, +23.0],
         Y in [-13.6, +20.5], >= 2.4 mm wall) and bolts down with 2x M3x10 SHCS at (±16.8, 0.0).
       - Openable at any time to tighten/replace the 5x8 coupler or motor without tearing down
         the frame.

Exports:
  - STL:  02_print_files/stl/motor_mount_2pc/CONV_03A_Motor_Cradle.stl & CONV_03B_Motor_Lid.stl
  - STEP: 03_cad_and_drawings/step/print_variants/motor_mount_2pc/CONV_03{A,B}_*.step
  - 3MF:  Pakke2_Motorhus_2del_0Support_PETG.3mf (--spare-plate) in bambu_orca, prusa, creality_generic
==============================================================================
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import trimesh
from build123d import (
    Box,
    BuildPart,
    BuildSketch,
    Cone,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    Rot,
    export_step,
    export_stl,
    extrude,
)

from conveyor_print_common import (
    load_mk4_profile as _load_aams_mk4_config,
    load_print_mesh as _load_mesh,
    print_step_path,
    write_3mf as _write_3mf,
)

GEN_DIR = Path(__file__).resolve().parent
BASE_DIR = GEN_DIR.parent
PRINT_DIR = BASE_DIR / "02_print_files"
MOTOR_2PC_DIR = PRINT_DIR / "stl" / "motor_mount_2pc"
SLICER_DIRS = ("bambu_orca", "prusa", "creality_generic")

if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

from generate_conveyor_300mm_occt_cad import _rounded_box, build_conveyor_motor_mount  # noqa: E402

MOTOR_FACE_Y = -20.5     # mm
SPLIT_Z = 2.0            # mm parting plane above shaft centerline (Z = 0)
LID_BOLT_X = 16.8        # mm (centered in 9.0 mm wall [12.2, 21.2])
EAR_BORE_R = 3.70        # mm (Ø7.4 mm M4 socket bore, clears 42x42 mm NEMA 17 body at X=21.3 >= 21.0)
EAR_COL_R = 5.40         # mm (1.70 mm radial wall around Ø7.4 mm M4 bore)


def _gable_cutout_along_x(
    x_center: float, y_center: float, z_bot: float, z_top: float, y_flat: float, y_shoulder: float, x_len: float
):
    """M3 nut slot cut along X with ~50° gable roof pointing in +Y (+Z_print on cradle) for 0 overhang."""
    z_mid = 0.5 * (z_bot + z_top)
    half_z = 0.5 * (z_top - z_bot)
    y_peak = y_shoulder + half_z * 1.25  # slope = 1.25:1 -> ~51.3 deg from horizontal (38.7 deg from vertical!)
    pln = Plane(origin=(x_center - 0.5 * x_len, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
    with BuildSketch(pln) as sk:
        Polygon(
            [
                (y_flat, z_bot),
                (y_shoulder, z_bot),
                (y_peak, z_mid),
                (y_shoulder, z_top),
                (y_flat, z_top),
            ],
            align=None,
        )
    extrude(sk.sketch, amount=x_len, mode=Mode.SUBTRACT)


def _teardrop_along_z(x_c: float, y_c: float, z_bot: float, r: float, z_len: float):
    """Vertical M3 bore along Z with ~52° teardrop roof pointing in +Y (+Z_print) for 0 overhang."""
    # Tangent angle theta from +X: slope dx/dy = tan(theta). Use theta = 38° (52° from horizontal, 38° from vertical!).
    th = math.radians(38.0)
    dx = r * math.cos(th)
    dy = r * math.sin(th)
    y_peak = y_c + r / math.sin(th)
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(z_bot)) as sk:
            Polygon([(x_c - dx, y_c + dy), (x_c, y_peak), (x_c + dx, y_c + dy)], align=None)
        extrude(sk.sketch, amount=z_len)
        with Locations((x_c, y_c, z_bot + 0.5 * z_len)):
            Cylinder(radius=r, height=z_len)
    return bp.part


def build_motor_cradle_0support():
    """
    CONV_03A_Motor_Cradle (bottom half, Z_local in [-23.0, +2.0] + full motor faceplate),
    oriented motor faceplate (Y = -20.5) flat on Z_print = 0 (height = 47.00 mm).
    Zero overhangs > 45 deg, full access to all 4x M3 NEMA screws, 2x M4 rail bolts, and 5x8 coupler.
    """
    # U-cradle outer profile in XZ: narrow |X|<=11.5 below Z=-11.5 (leaves lower M3 motor screws at ±15.5 wide open!)
    # flaring cleanly outward to |X|=21.2 at Z in [-10.0, +2.0]. All vertical extrusion along +Y (+Z_print) = 0° overhang!
    cradle_pts = [
        (-11.5, -23.0),
        ( 11.5, -23.0),
        ( 11.5, -12.0),
        ( 21.2, -10.0),
        ( 21.2,   SPLIT_Z),
        ( 12.2,   SPLIT_Z),
        ( 12.2,   0.0),
        (-12.2,   0.0),
        (-12.2,   SPLIT_Z),
        (-21.2,   SPLIT_Z),
        (-21.2, -10.0),
        (-11.5, -12.0),
    ]

    # ~48°-ramped M4 ear gussets on side walls (grow from |X|=21.2 at Y=+5.5 to |X|=30.4 at Y=+15.7, hold to Y=+20.5)
    ear_wings = []
    for sx in (-1.0, 1.0):
        with BuildPart() as ew:
            with BuildSketch(Plane.XY.offset(-5.4)) as sk_ew:
                Polygon(
                    [
                        (sx * 20.5,  5.5),
                        (sx * 21.2,  5.5),
                        (sx * 30.4, 15.7),
                        (sx * 30.4, 20.5),
                        (sx * 20.5, 20.5),
                    ],
                    align=None,
                )
            extrude(sk_ew.sketch, amount=7.4)  # Z in [-5.4, +2.0] (stays <= SPLIT_Z so lid seats clean!)
        ear_wings.append(ew.part)

    # Bottom ~50° gable zip-tie slot at Z = -19.0
    with BuildPart() as zip_bp:
        with BuildSketch(Plane.XY.offset(-24.0)) as sk_zip:
            Polygon([(-2.25, -12.5), (2.25, -12.5), (2.25, -10.1), (0.0, -7.4), (-2.25, -10.1)], align=None)
        extrude(sk_zip.sketch, amount=10.0)

    with BuildPart() as p:
        # 1. Full NEMA 17 motor faceplate flat on build plate (Y in [-20.5, -14.0], 6.5 mm thick, 46x46 mm)
        _rounded_box(0.0, -17.25, 0.0, 46.0, 6.5, 46.0, r=3.5, axis="Y")

        # 2. Open U-cradle connecting motor faceplate to rail flange (Y in [-14.0, +20.5])
        with BuildSketch(Plane.XZ.offset(14.0)) as sk_cradle:
            Polygon(cradle_pts, align=None)
        extrude(sk_cradle.sketch, amount=-34.5)  # Plane.XZ normal = -Y -> -34.5 runs Y = -14.0 -> +20.5 with +v = +Z!

        # Lower circular trough (R = 12.2 mm) subtracted from Y in [-14.5, +15.5]
        with Locations(Pos(0.0, 0.5, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=12.2, height=30.0, mode=Mode.SUBTRACT)

        # 40.6° internal cone + Ø18.4 mm 608ZZ lower outer-race retaining lip at rail end (Y in [+15.5, +20.5])
        with Locations(Pos(0.0, 17.25, 0.0) * Rot(-90, 0, 0)):
            Cone(bottom_radius=12.2, top_radius=9.2, height=3.5, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 20.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.2, height=4.0, mode=Mode.SUBTRACT)

        # 3. ~48° gusseted M4 ear wings + through-bores (no flat bosses, no long tunnels!)
        for ew in ear_wings:
            p.part = p.part + ew
        for ex in (-25.0, 25.0):
            with Locations(Pos(ex, 18.8, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=2.1, height=6.6, mode=Mode.SUBTRACT)
            # Short Ø7.4 mm Allen wrench bore opening cleanly out through the ~48° wing with 38.7° seat cone
            with Locations(Pos(ex, 9.4, 0.0) * Rot(90, 0, 0)):
                Cylinder(radius=EAR_BORE_R, height=12.2, mode=Mode.SUBTRACT)
            with Locations(Pos(ex, 16.5625, 0.0) * Rot(-90, 0, 0)):
                Cone(bottom_radius=EAR_BORE_R, top_radius=2.1, height=2.125, mode=Mode.SUBTRACT)

        # 4. Integral bottom anti-rotation support lip under CONV_01 (|X| <= 11.0, Y in [+20.0, +26.5], Z in [-21.0, -16.0])
        with Locations((0.0, 23.25, -18.5)):
            Box(22.0, 6.5, 5.0)

        # 5. Ø23.0 mm motor pilot bore + 4x M3x10 holes through 6.5 mm faceplate (100% open behind faceplate!)
        with Locations(Pos(0.0, -17.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=11.5, height=12.0, mode=Mode.SUBTRACT)
        for mx in (-15.5, 15.5):
            for mz in (-15.5, 15.5):
                with Locations(Pos(mx, -17.25, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=1.7, height=12.0, mode=Mode.SUBTRACT)
                # Spotface relief behind faceplate for flush M3x10 seating
                with Locations(Pos(mx, -12.0, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=3.8, height=4.0, mode=Mode.SUBTRACT)

        # 6. Twin M3 lid-bolt teardrop holes at (X = ±16.8, Y = 0.0) with captive M3 hex-nut slots (open on ±X outer faces!)
        for sx in (-1.0, 1.0):
            lx = sx * LID_BOLT_X
            td = _teardrop_along_z(lx, 0.0, -7.8, 1.7, 10.2)
            p.part = p.part - td
            # M3 nut slot (2.8 mm tall in Z: Z in [-5.8, -3.0], Y_flat=-2.875 to Y_shoulder=+1.4 + ~51° roof in +Y!)
            _gable_cutout_along_x(sx * 18.2, 0.0, -5.8, -3.0, -2.875, 1.4, 10.0)

        # 7. Trim top above SPLIT_Z for Y > -14.0 cleanly (just in case ear cylinders extend above +2.0)
        with Locations((0.0, 7.0, 12.0)):
            Box(70.0, 42.0, 20.0, mode=Mode.SUBTRACT)

        # 8. Bottom 45° gable zip-tie slot
        p.part = p.part - zip_bp.part

    return p.part.moved(Pos(0.0, 0.0, -MOTOR_FACE_Y) * Rot(90, 0, 0))


def build_motor_lid_0support():
    """
    CONV_03B_Motor_Lid (removable top half-shell, Z_local in [+2.0, +16.0], Y_local in [-13.6, +20.5]).
    Oriented INVERTED on the print bed (outer flat top Z = +16.0 down on Z_print = 0, trough upward):
      - Roof slopes at 41.4 deg from vertical (|X| = 11.5 @ Z=+16.0 to |X| = 21.2 @ Z=+5.5) -> 0 overhang!
      - Twin flat-topped M3 clamping lugs at Y in [-4.5, +4.5], |X| in [11.5, 21.2] sit flat on Z_print = 0
        with straight Ø3.4 mm vertical M3x20 through-bores at (±16.8, 0.0) -> 0 counterbore overhang!
      - Completely clears the upper M3 NEMA 17 screws at (±15.5, +15.5) even when installed.
    """
    lid_top_z = 16.0
    lid_pts = [
        (-11.5, lid_top_z),
        ( 11.5, lid_top_z),
        ( 21.2, 5.5),
        ( 21.2, SPLIT_Z),
        (-21.2, SPLIT_Z),
        (-21.2, 5.5),
    ]
    with BuildPart() as p:
        # 1. Beveled upper shell extruded along Y in [-13.6, +20.5] (34.1 mm) -> 0 overhang on print bed!
        with BuildSketch(Plane.XZ.offset(13.6)) as sk_lid:
            Polygon(lid_pts, align=None)
        extrude(sk_lid.sketch, amount=-34.1)

        # 2. Twin full-height vertical M3 clamping lugs at Y in [-4.5, +4.5] (sit flat on bed Z_local = +16.0!)
        for sx in (-1.0, 1.0):
            with Locations((sx * 16.35, 0.0, 9.0)):
                Box(9.7, 9.0, 14.0)

        # 3. Coupler upper cavity R = 12.2 mm (Y in [-14.0, +15.5]) + 40.6° cone + Ø18.4 608ZZ upper retaining lip
        with Locations(Pos(0.0, 0.75, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=12.2, height=30.0, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 17.25, 0.0) * Rot(-90, 0, 0)):
            Cone(bottom_radius=12.2, top_radius=9.2, height=3.5, mode=Mode.SUBTRACT)
        with Locations(Pos(0.0, 20.0, 0.0) * Rot(90, 0, 0)):
            Cylinder(radius=9.2, height=4.0, mode=Mode.SUBTRACT)

        # 4. 2x Vertical Ø3.4 mm M3x20 through-holes at (±16.8, 0.0)
        for sx in (-1.0, 1.0):
            with Locations((sx * LID_BOLT_X, 0.0, 9.0)):
                Cylinder(radius=1.7, height=16.0, mode=Mode.SUBTRACT)

    # Rotate 180° around X so outer flat top Z_local = +16.0 rests flat on Z_print = 0 (height = 14.0 mm, zero overhang!)
    return p.part.moved(Pos(0.0, 0.0, lid_top_z) * Rot(180, 0, 0))


def _check_overhang_area(mesh: trimesh.Trimesh, max_deg_from_vertical: float = 46.0) -> float:
    """Return total area (mm²) of downward-facing triangles above Z=0.05 steeper than max_deg_from_vertical."""
    z_thresh = -math.sin(math.radians(90.0 - max_deg_from_vertical))
    tri_z_max = mesh.vertices[mesh.faces, 2].max(axis=1)
    normals = mesh.face_normals
    mask = (tri_z_max > 0.05) & (normals[:, 2] < z_thresh)
    return float(mesh.area_faces[mask].sum())


MOTOR_MOUNT_SLIC3R_CONFIG = _load_aams_mk4_config({
    "support_material": "0",
    "support_material_auto": "0",
    "support_material_buildplate_only": "0",
    "brim_width": "3",
    "notes": (
        "AAMS Pakke 2 Modular Conveyor — 2-Piece Openable Zero-Support NEMA 17 Motor Mount "
        "(CONV_03A_Motor_Cradle + CONV_03B_Motor_Lid, open access to 4x M3 NEMA screws, "
        "2x M4 frame bolts, and 5x8 coupler, AAMS MK4 2026 PETG, 0 overhang, 0 support)."
    ),
})


def main(spare_plate=False):
    MOTOR_2PC_DIR.mkdir(parents=True, exist_ok=True)

    print("Building 2-piece openable 0-support CONV_03A_Motor_Cradle + CONV_03B_Motor_Lid...")
    cradle = build_motor_cradle_0support()
    lid = build_motor_lid_0support()

    meshes: dict[str, trimesh.Trimesh] = {}
    for name, part in [("CONV_03A_Motor_Cradle", cradle), ("CONV_03B_Motor_Lid", lid)]:
        assert len(part.solids()) == 1 and bool(part.is_valid), f"{name} invalid or multi-solid!"
        stl_path = MOTOR_2PC_DIR / f"{name}.stl"
        step_path = print_step_path(stl_path)
        export_stl(part, str(stl_path), tolerance=0.02, angular_tolerance=0.1)
        export_step(part, str(step_path))
        m = _load_mesh(stl_path)
        ovh = _check_overhang_area(m)
        ext = m.extents
        print(
            f"  [STL+STEP OK] {stl_path.name:<28} | {ext[0]:5.2f} x {ext[1]:5.2f} x {ext[2]:5.2f} mm "
            f"| watertight={m.is_watertight} | ovh(>46°)={ovh:.2f} mm² | vol={m.volume:.1f} mm³"
        )
        assert ovh < 0.05, f"{name} has unsupported overhang area {ovh:.2f} mm²!"
        meshes[name] = m

    if not spare_plate:
        return
    plate_name = "Pakke2_Motorhus_2del_0Support_PETG.3mf"
    items: list[tuple[str, trimesh.Trimesh, tuple[float, float]]] = [
        ("CONV_03A_Motor_Cradle", meshes["CONV_03A_Motor_Cradle"], (85.0, 105.0)),
        ("CONV_03B_Motor_Lid", meshes["CONV_03B_Motor_Lid"], (155.0, 105.0)),
    ]
    sx, sy = _write_3mf(plate_name, items, MOTOR_MOUNT_SLIC3R_CONFIG, gap=6.0)
    print(f"  [3MF OK] {plate_name} | {sx:.1f} x {sy:.1f} mm ({len(items)} parts) | saved to {len(SLICER_DIRS)} slicer dirs")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--spare-plate", action="store_true", help="Also generate the separate motor plate")
    main(spare_plate=parser.parse_args().spare_plate)
