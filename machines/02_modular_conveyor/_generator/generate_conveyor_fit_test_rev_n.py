"""Small Rev N coupons. Engraved numbers give hundredths of a millimetre."""

from build123d import (
    Box,
    BuildPart,
    BuildSketch,
    Cone,
    Cylinder,
    FontStyle,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    Rot,
    Text,
    export_step,
    export_stl,
    extrude,
)
import generate_conveyor_dfm_0support as dfm
from generate_conveyor_nylon175_belt import _d_crown_profile
from generate_conveyor_split_sprockets import SOCKET_ENTRY_CHAMFER


def mark(x, y, z, value):
    with BuildSketch(Plane.XY.offset(z - 0.4)) as sk:
        with Locations((x, y)):
            Text(f"{value:02d}", 3.8, font_style=FontStyle.BOLD)
    extrude(sk.sketch, amount=0.5, mode=Mode.SUBTRACT)


def bearing_axle():
    with BuildPart() as p:
        with Locations((0, 0, 3.5)):
            Box(150, 51, 7)
        for i, d in enumerate((5, 10, 15, 20, 25)):
            x = 30 * (i - 2)
            r = 11 + d / 200
            with Locations((x, 11, 3.5)):
                Cylinder(r, 8, mode=Mode.SUBTRACT)
            with Locations((x, 11, 6.85)):
                Cone(r, r + 0.4, 0.4, mode=Mode.SUBTRACT)
            mark(x, -3.5, 7, d)
        for i, d in enumerate((5, 10, 15, 16, 20, 25)):
            x = 25 * (i - 2.5)
            with Locations((x, -13, 3.5)):
                Cylinder(4 + d / 200, 8, mode=Mode.SUBTRACT)
            mark(x, -21, 7, d)
    return p.part


def nylon():
    # Flip the production D crown onto the bed, hinge parallel to X.
    with BuildPart() as p:
        with Locations((0, -6, 1)):
            Box(90, 10, 2)
        for i, d in enumerate((185, 190, 195, 200, 205, 215)):
            x = 15 * (i - 2.5)
            with BuildSketch(Plane.YZ.offset(x - 2.9)) as sk:
                Polygon(
                    [(y, 3 - z) for y, z in _d_crown_profile(0, 3.03, 2.2, 3)],
                    align=None,
                )
            extrude(sk.sketch, amount=5.8)
            with Locations(Pos(x, 0, 4.2) * Rot(0, 90, 0)):
                Cylinder(3.03, 5.8)
                Cylinder(d / 200, 7, mode=Mode.SUBTRACT)
            mark(x, -7, 2, d)
    return p.part


def sockets():
    with BuildPart() as p:
        with Locations((0, 0, 3.5)):
            Box(58, 16, 7)
        for i, d in enumerate((310, 315, 318, 320)):
            x = 14 * (i - 1.5)
            with Locations((x, 3, 3.5)):
                Cylinder(d / 200, 8, mode=Mode.SUBTRACT)
            c = SOCKET_ENTRY_CHAMFER
            with Locations((x, 3, 7 - c / 2)):
                Cone(d / 200, d / 200 + c, c, mode=Mode.SUBTRACT)
            mark(x, -4, 7, d)
    return p.part


def main():
    items = []
    for name, builder, xy in [
        ("CONV_TOOL_02_Fit_Test_608_Axle", bearing_axle, (110, 120)),
        ("CONV_TOOL_03_Fit_Test_Nylon175", nylon, (75, 75)),
        ("CONV_TOOL_04_Fit_Test_Sprocket_Pins", sockets, (159, 75)),
    ]:
        model = builder()
        assert model.is_valid and len(model.solids()) == 1
        path = dfm.OUT_STL_DIR / (name + ".stl")
        export_step(model, str(path.with_suffix(".step")))
        export_stl(model, str(path), tolerance=0.02, angular_tolerance=0.1)
        items.append((name, dfm._load_mesh(path), xy))
    pin = dfm.PRINT_DIR / "stl/split_sprockets_2pc/CONV_Sprocket_Alignment_Pin_3mm.stl"
    items.append((pin.stem, dfm._load_mesh(pin), (200, 75)))
    dfm._write_3mf(
        "Pakke2_0Support_RevN_Pasningstest_PETG.3mf", items, dfm.rev_n_profile()
    )


if __name__ == "__main__":
    main()
