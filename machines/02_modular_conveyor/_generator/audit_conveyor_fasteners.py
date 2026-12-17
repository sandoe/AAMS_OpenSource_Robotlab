"""Count installed Rev N fasteners. Geometric checks live in the OCCT verifiers."""

from pathlib import Path
import yaml


def main():
    params = yaml.safe_load(
        Path(__file__).with_name("conveyor_params.yaml").read_text()
    )
    hardware = params["electronics_zones_and_cots"]["fasteners_installed_300mm"]
    gears = params["split_sprocket"]["totals_two_wheels"]
    assert gears["iso4762_M3x20"] == hardware["iso4762_shcs"]["M3x20"] == 4
    assert gears["iso7089_M3"] == hardware["iso7089_washers_m3"] == 8
    assert gears["iso4032_M3"] + 12 == hardware["hex_nuts_iso4032"]["M3"] == 16
    assert gears["printed_pins"] == 6
    screws = sum(sum(hardware[k].values()) for k in ("iso4762_shcs", "din916_grub"))
    assert screws == hardware["total_screws"] == 63
    nuts = sum(hardware["hex_nuts_iso4032"].values())
    assert nuts == 28 and hardware["vslot_t_nuts_m4"] == 20
    assert hardware["iso4762_shcs"]["M4x12"] == 2 * 4 + 2 + 2
    assert hardware["iso4762_shcs"]["M3x6"] == 2 + 4 + 3
    assert hardware["optional_w5500"]["M3x6"] + screws == 67
    for variant in ("dfm-revn", "nylon175-revn"):
        for i in range(3):
            print(
                variant,
                300 + 150 * i,
                "mm",
                screws + 12 * i,
                "screws",
                nuts + 8 * i,
                "nuts",
                20 + 4 * i,
                "T-nuts",
            )


if __name__ == "__main__":
    main()
