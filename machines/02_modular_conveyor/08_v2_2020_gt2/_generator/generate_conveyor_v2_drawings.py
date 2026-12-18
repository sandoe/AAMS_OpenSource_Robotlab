#!/usr/bin/env python3
"""AAMS Pakke 2 v2 - Phase 2a: ISO 128 / ISO 5457 A3 teknisk tegningssaet (OCCT B-Rep HLR).

* Re-uses Rev N `drawing_kit.py` UNCHANGED (read-only, imported via sys.path): real OCCT HLR projections
  (build123d `project_to_viewport`), A3 frame, title block, dimension renderer and QA (a/b/d/e).
* Only the title-block texts that are Rev N specific (drawing no. prefix, revision, date, 'pr. kit' header)
  are re-labelled for v2 by re-compiling the kit's own title-block function with replaced string literals.
* Dimensions are generated greedily from the STEP B-Rep (overall extents + distinct cylinder diameters); every
  candidate is rendered, run through the kit's text-collision QA and rolled back if it would collide.
* Output: 22 per-part SVG + DXF (03_cad_and_drawings/2d_vector) and one combined A3 PDF (23 pages).
"""
from __future__ import annotations

import inspect
import json
import math
import subprocess
import sys
from pathlib import Path

import build123d as bd
import yaml

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
REV_N = V2.parent
sys.path.insert(0, str(REV_N / "_generator"))
sys.path.insert(0, str(HERE))
import drawing_kit as dk  # noqa: E402  (Rev N, read-only)
from drawing_kit import (  # noqa: E402
    Ax, BalloonSpec, DiaDim, LinDim, SheetSpec, TableCellSpec, build_sheet_canvas, export_canvas_to_files, fmt_num,
)

STEP_DIR = V2 / "03_cad_and_drawings" / "step"
SVG_DIR = V2 / "03_cad_and_drawings" / "2d_vector" / "svg"
DXF_DIR = V2 / "03_cad_and_drawings" / "2d_vector" / "dxf"
PDF_DIR = V2 / "03_cad_and_drawings" / "2d_pdf"
PDF_NAME = "AAMS_Pakke2_v2_Tekniske_Tegninger.pdf"
PDF_TITLE = "AAMS Pakke 2 v2 — Modulært Transportbånd 500 mm (20x20 V-Slot + GT2 3:1)"
P = yaml.safe_load((HERE / "conveyor_v2_params.yaml").read_text())

# ----------------------------------------------------------------------------- title block re-label (v2)
_src = inspect.getsource(dk.draw_iso_frame_and_title_block)
for old, new in (
    ("AAMS-CONV-{spec.code}", "AAMS-P2V2-{spec.code}"),
    ('"ANTAL PR. KIT (300/450/600)"', '"ANTAL PR. TRANSPORTBÅND"'),
    ('"Rev L1"', '"v2 · 2a"'),
    ('"2026-11-30"', '"2026-12-18"'),
):
    assert old in _src, old
    _src = _src.replace(old, new)
exec(compile(_src, "<v2_title_block>", "exec"), dk.__dict__)

# ----------------------------------------------------------------------------- zones: wider side/plan views for part sheets
ZONES_ASM = dict(dk.ZONES)
ZONES_PART = dict(dk.ZONES)
ZONES_PART["Z1"] = dk.ZoneDef("Z1", -110.0, 80.0, 140.0, 88.0, "OPSTALT (FORFRA)")
ZONES_PART["Z2"] = dk.ZoneDef("Z2", -110.0, -22.0, 140.0, 88.0, "PLAN (OPPEFRA)")
ZONES_PART["Z3"] = dk.ZoneDef("Z3", 60.0, 80.0, 140.0, 88.0, "SIDEBILLEDE (FRA VENSTRE)")
ZONES_PART["Z6"] = dk.ZoneDef("Z6", 75.0, -26.0, 70.0, 60.0, "ISOMETRI (IKKE I SKALA)")

# ----------------------------------------------------------------------------- greedy collision-checked dimensions
_LISTS = ("frame_edges", "frame_fills", "vis_edges", "hid_edges", "cl_edges", "hatch_edges", "dim_edges",
          "dim_fills", "dim_texts", "label_texts", "text_boxes")
REQUIRED: set[int] = set()
GROUP_OF: dict[int, int] = {}
DONE_GROUPS: set[tuple[str, int]] = set()
STATS = {"kept": 0, "skipped": 0}


def _greedy(orig):
    def wrapped(dim, *rest):
        canvas = rest[-2]
        gid = GROUP_OF.get(id(dim))
        key = (canvas.spec.code, gid)
        if gid is not None and key in DONE_GROUPS:
            return
        snap = {n: len(getattr(canvas, n)) for n in _LISTS}
        try:
            orig(dim, *rest)
            canvas.validate_qa()
        except Exception as exc:  # noqa: BLE001 - collision / anchor failure -> roll back this candidate
            for n, k in snap.items():
                del getattr(canvas, n)[k:]
            if id(dim) in REQUIRED:
                raise RuntimeError(f"{canvas.spec.code}: PAAKRAEVET maal kunne ikke placeres: {exc}") from exc
            STATS["skipped"] += 1
            return
        STATS["kept"] += 1
        if gid is not None:
            DONE_GROUPS.add(key)
    return wrapped


dk.render_lin_dim = _greedy(dk.render_lin_dim)
dk.render_dia_dim = _greedy(dk.render_dia_dim)
dk.render_balloon = _greedy(dk.render_balloon)

# ----------------------------------------------------------------------------- part catalogue (Danish)
GROUPS = [
    ("A", "Stel og beslag", ["V2_01_Support_Foot", "V2_02_Drive_Pillow_Block_L", "V2_02_Drive_Pillow_Block_R",
                             "V2_03L_Idler_Tensioner_Block", "V2_03R_Idler_Tensioner_Block", "V2_06_Motor_Bracket_NEMA17"]),
    ("B", "Drev, GT2 og tandhjul", ["V2_04A_Drive_Sprocket_ToothDisc_L", "V2_04B_Drive_Sprocket_CenterHub",
                                    "V2_04C_Drive_Sprocket_ToothDisc_R", "V2_05A_Idler_Sprocket_ToothDisc_L",
                                    "V2_05B_Idler_Sprocket_CenterHub", "V2_05C_Idler_Sprocket_ToothDisc_R",
                                    "V2_15_Sprocket_Pin_3mm"]),
    ("C", "Bånd, dæk og holdere", ["V2_16_Idler_Retainer_Plate", "V2_07_GT2_Belt_Guard", "V2_08_Glide_Deck_Half"]),
    ("D", "Elektronik, sensorer, diverter og skakt", ["V2_09_Electronics_Box", "V2_10_Electronics_Lid", "V2_11_Sensor_Gantry",
                                                      "V2_12_Diverter_Mount_MG996R", "V2_13_Diverter_Arm", "V2_14_Side_Chute"]),
]
TITLES = {
    "V2_01_Support_Foot": ("Støttefod", ["2 × M4x10 + Series-20 T-møtrik pr. fod (4 × i alt til 2 fødder)", "Printes med fodsålen ned"]),
    "V2_02_Drive_Pillow_Block_L": ("Drev-lejeblok venstre", ["608ZZ presses i lejesæde; M8x130 aksel fast (ingen glidning)", "2 × M4x10 + T-møtrik i skinne"]),
    "V2_02_Drive_Pillow_Block_R": ("Drev-lejeblok højre", ["608ZZ presses i lejesæde; M8x130 aksel fast (ingen glidning)", "2 × M4x10 + T-møtrik i skinne"]),
    "V2_03L_Idler_Tensioner_Block": ("Idler-spænderblok venstre", ["Slidsen styrer M8x130 aksel: spændevej -1,5 til +3,0", "M4x10 trækskrue i indstøbt M4-møtrik spænder remmen"]),
    "V2_03R_Idler_Tensioner_Block": ("Idler-spænderblok højre", ["Slidsen styrer M8x130 aksel: spændevej -1,5 til +3,0", "M4x10 trækskrue i indstøbt M4-møtrik spænder remmen"]),
    "V2_06_Motor_Bracket_NEMA17": ("Motorhus NEMA 17", ["4 × M3x10 til motor; lodret spændeslids ±2,0", "4 × M4x10 + T-møtrik under begge skinner"]),
    "V2_04A_Drive_Sprocket_ToothDisc_L": ("Drev-tandhjul tandskive venstre", ["12 tænder, 15 mm deling; M3x20 spændebolte + M3-møtrik i sekskantlomme", "3 × Ø3 stifter (V2_15) låser skiverne til navet"]),
    "V2_04B_Drive_Sprocket_CenterHub": ("Drev-tandhjul centernav", ["Hul Ø9 frit mellem to 608ZZ", "Skiver monteres med 3 stifter Ø3 og 2 × M3x20"]),
    "V2_04C_Drive_Sprocket_ToothDisc_R": ("Drev-tandhjul tandskive højre", ["GT2 60T-krans (6,5 mm bånd) til GT2-210 rem", "3 × Ø3 stifter (V2_15) låser skiverne til navet"]),
    "V2_05A_Idler_Sprocket_ToothDisc_L": ("Idler-tandhjul tandskive venstre", ["12 tænder, 15 mm deling; M3x20 spændebolte + M3-møtrik", "3 × Ø3 stifter (V2_15) låser skiverne til navet"]),
    "V2_05B_Idler_Sprocket_CenterHub": ("Idler-tandhjul centernav", ["Hul Ø9 frit mellem to 608ZZ", "Skiver monteres med 3 stifter Ø3 og 2 × M3x20"]),
    "V2_05C_Idler_Sprocket_ToothDisc_R": ("Idler-tandhjul tandskive højre", ["12 tænder, 15 mm deling", "3 × Ø3 stifter (V2_15) låser skiverne til navet"]),
    "V2_15_Sprocket_Pin_3mm": ("Tandhjulsstift Ø3", ["6 stk. pr. transportbånd (3 pr. tandhjul)", "Printes stående med 3 mm skirt-brim"]),
    "V2_16_Idler_Retainer_Plate": ("Idler-holdeplade", ["Ø8,3 hul følger M8-bolten over hele spændevejen", "Nøgleplade 18 mm sidder i kanalen i V2_03"]),
    "V2_07_GT2_Belt_Guard": ("GT2-remafskærmning", ["2 × M4x10 + T-møtrik i skinne", "Dækker GT2-210 rem mellem 20T og 60T"]),
    "V2_08_Glide_Deck_Half": ("Glidedæk halvdel", ["2 stk.: X 44-240 og 240-436 (ens, 180° drejet)", "4 × M4x10 pr. halvdel vandret ind i skinnens indre T-spor"]),
    "V2_09_Electronics_Box": ("Elektronikboks", ["ESP32 + W5500 + TMC2209 + LM2596S + 2 × WAGO 221-415", "4 × M4x10 i ører; 4 × M3-møtrik i lågstolper"]),
    "V2_10_Electronics_Lid": ("Elektroniklåg", ["4 × M3x10 i boksens stolper", "Låget printes med planside ned"]),
    "V2_11_Sensor_Gantry": ("Sensorportal", ["LJ12A3-4-Z/BX i Ø12,4 hul (sensorflade X=222)", "TCS34725 på 2 × M2,5x6 + M2,5-møtrik (X=198); 4 × M4x10"]),
    "V2_12_Diverter_Mount_MG996R": ("Diverterbeslag MG996R", ["4 × M3x10 til servo-flange", "2 × M4x10 + T-møtrik i skinne"]),
    "V2_13_Diverter_Arm": ("Diverterarm", ["25T alu-horn med 2 × M3x20 på delcirkel R7", "Port ned til -65° mod sideskakt på -Y (indløb X=347)"]),
    "V2_14_Side_Chute": ("Sideskakt", ["2 × M4x10 + T-møtrik i -Y skinne", "Rendevæg 1,6 mm under diverterarmens sweep"]),
}


def code_of(name: str) -> str:
    tok = name.split("_")[1]
    return "V2-" + tok + (name[-1] if tok == "02" else "")


def load_step(name: str) -> bd.Shape:
    return bd.import_step(str(STEP_DIR / f"{name}.step"))


# ----------------------------------------------------------------------------- auto dimension generator
def _axis_zone(d) -> str | None:
    d = (abs(d.X), abs(d.Y), abs(d.Z))
    k = max(range(3), key=lambda i: d[i])
    return None if d[k] < 0.98 else ("Z3", "Z1", "Z2")[k]       # X axis -> left view, Y -> front, Z -> top


def auto_dims(shape: bd.Shape) -> list:
    bb = shape.bounding_box()
    (x0, y0, z0), (x1, y1, z1) = (bb.min.X, bb.min.Y, bb.min.Z), (bb.max.X, bb.max.Y, bb.max.Z)
    dims: list = []

    def add(d, gid=None):
        if gid is not None:
            GROUP_OF[id(d)] = gid
        dims.append(d)

    add(LinDim("Z1", (x0, y0, z0), (x1, y0, z0), "H", -9.0))
    add(LinDim("Z1", (x0, y0, z0), (x0, y0, z1), "V", -9.0))
    add(LinDim("Z2", (x0, y0, z0), (x0, y1, z0), "V", -9.0))
    add(LinDim("Z3", (x0, y1, z0), (x0, y0, z0), "H", -9.0))      # left view: horizontal axis = -Y
    # distinct cylinder diameters (axis-aligned only), largest first
    groups: dict[tuple, dict] = {}
    for f in shape.faces():
        if f.geom_type != bd.GeomType.CYLINDER or f.radius is None or f.radius < 1.2:
            continue
        ax = f.axis_of_rotation
        z = _axis_zone(ax.direction)
        if z is None:
            continue
        key = (z, round(f.radius, 2))
        c = f.center()
        t = (c - ax.position).dot(ax.direction.normalized())
        on_axis = ax.position + ax.direction.normalized() * t
        pos_key = tuple(round(v / 1.0) for v in (on_axis.X, on_axis.Y, on_axis.Z))
        g = groups.setdefault(key, {"r": f.radius, "pos": {}, "dir": ax.direction.normalized()})
        a = g["pos"].get(pos_key)
        if a is None or f.area > a[1]:
            g["pos"][pos_key] = (on_axis, f.area)
    ordered = sorted(groups.items(), key=lambda kv: -kv[1]["r"])[:7]
    for gi, ((zone, _), g) in enumerate(ordered):
        n = len(g["pos"])
        pos = max(g["pos"].values(), key=lambda t: t[1])[0]
        dia = 2.0 * g["r"]
        lbl = (f"{n} × " if n > 1 else "") + f"Ø{fmt_num(dia)}"
        for ang, sh in ((40, 1), (140, -1), (320, 1), (220, -1), (75, 1), (105, -1), (15, 1), (165, -1), (255, 1), (285, -1)):
            d = DiaDim(zone, Ax(pos.X, pos.Y, pos.Z, g["r"], (g["dir"].X, g["dir"].Y, g["dir"].Z), pos_tol=g["r"] + 2.0),
                       angle_deg=float(ang), leader_len=7.0, shelf_dir=sh, label=lbl)
            add(d, gid=1000 + gi)
    return dims


def part_sheet(num: int, group: tuple, name: str) -> SheetSpec:
    gl, gname, _ = group
    shape = load_step(name)
    bb = shape.bounding_box()
    title, specifics = TITLES[name]
    qty = P["parts"][name]
    ext = f"{fmt_num(bb.size.X, 1)} × {fmt_num(bb.size.Y, 1)} × {fmt_num(bb.size.Z, 1)} mm"
    notes = [
        "Alle mål i mm; alm. tolerance ISO 2768-m, FDM ±0,20; tegnet i printorientering (Z op).",
        "PETG, 0,2 mm lag, 3 perimetre, adaptiv kubisk fyld; ingen støttemateriale.",
        *specifics,
        "Tegningsnr. AAMS-P2V2-" + code_of(name) + f" · gruppe {gl}: {gname.lower()}.",
    ]
    dims = auto_dims(shape)
    if name == "V2_13_Diverter_Arm":
        # Ø25.4 at 40 degrees overlaps another diameter label in Z2.
        # Its existing 140 degree alternative passes the same text QA.
        indices = [i for i,d in enumerate(dims) if isinstance(d, DiaDim)
                   and d.label == "Ø25,4"]
        if len(indices) >= 2:
            i,j = indices[:2]
            dims[i],dims[j] = dims[j],dims[i]
    spec = SheetSpec(
        num, code_of(name), name, title, f"{name} · {ext}", name,
        qty_str=f"{qty} stk.", material="PETG", print_info="Uden støtte · MK4",
        dims=dims, notes=notes[:5],
    )
    return spec


# ----------------------------------------------------------------------------- assembly page
def _loc(m4) -> bd.Location:
    """Rigid 4x4 (det +1) -> build123d Location (columns = local axes in world)."""
    import numpy as np
    a = np.array(m4, dtype=float)
    assert abs(np.linalg.det(a[:3, :3]) - 1.0) < 1e-6, "mirror/non-rigid transform"
    return bd.Location(bd.Plane(origin=tuple(a[:3, 3]), x_dir=tuple(a[:3, 0]), z_dir=tuple(a[:3, 2])))


def build_assembly() -> bd.Shape:
    sys.path.insert(0, str(HERE))
    import generate_conveyor_v2_cad as g  # noqa: WPS433 (read-only use of the CAD generator's COTS models)
    tf = json.loads((HERE / "assembly_transforms_v2.json").read_text())["parts"]
    solids: list = []
    for name, meta in tf.items():
        base = load_step(name)
        world0 = base.moved(_loc(meta["print_to_world"]))
        for inst in meta["instances"]:
            solids.append(world0.moved(_loc(inst["matrix"])))
    for k, s in g.cots_items().items():
        if k in ("chain_upper", "chain_lower"):
            continue                      # belt-link envelope boxes would hide the deck; links drawn as outline below
        solids.append(s)
    return bd.Compound(solids)


def assembly_sheet(shape: bd.Shape) -> SheetSpec:
    bb = shape.bounding_box()
    print("ASM bbox", bb.min, bb.max)
    rail_y = -46.0
    z_rail_top = 70.0
    ax_z = 92.0
    dims: list = []

    def req(d):
        REQUIRED.add(id(d))
        dims.append(d)
        return d

    # Z1 front view: 500 rails, C=480, sensor datums
    req(LinDim("Z1", (0.0, -56.0, 50.0), (198.0, -56.0, 50.0), "H", -7.0, label="198"))            # TCS34725 datum
    req(LinDim("Z1", (0.0, -56.0, 50.0), (222.0, -56.0, 50.0), "H", -13.0, label="222"))           # LJ12A3 datum
    req(LinDim("Z1", (0.0, -56.0, 50.0), (480.0, -56.0, 50.0), "H", -19.0, label="C=480"))         # axle centre distance
    req(LinDim("Z1", (-10.0, -56.0, 50.0), (490.0, -56.0, 50.0), "H", -25.0))                      # 500 rails
    # Z2 top view: diverter pivot / chute trough datums
    req(LinDim("Z2", (0.0, -56.0, 70.0), (322.0, -56.0, 70.0), "H", -9.0, label="322"))
    req(LinDim("Z2", (0.0, -56.0, 70.0), (347.0, -56.0, 70.0), "H", -17.0, label="347"))
    # callouts on bearings / M8 / GT2 pinion
    req(DiaDim("Z1", Ax(480.0, -22.0, ax_z, 11.0, (0.0, 1.0, 0.0), pos_tol=4.0), angle_deg=50.0, leader_len=8.0,
               shelf_dir=1, label="608ZZ Ø22"))
    req(DiaDim("Z1", Ax(0.0, -30.0, ax_z, 4.0, (0.0, 1.0, 0.0), pos_tol=4.0), angle_deg=140.0, leader_len=9.0,
               shelf_dir=-1, label="M8x130 Ø8"))

    opt = []
    opt.append(DiaDim("Z1", Ax(2.0, -31.5, 28.28, 8.0, (0.0, 1.0, 0.0), pos_tol=4.0), angle_deg=220.0, leader_len=8.0,
                      shelf_dir=-1, label="GT2-210 · 20T Ø16"))
    dims += opt
    balloons = [
        BalloonSpec("Z1", "1", (350.0, -56.0, 70.0), (16.0, 30.0)),
        BalloonSpec("Z1", "2", (0.0, -56.0, 92.0), (-14.0, 16.0)),
        BalloonSpec("Z1", "3", (480.0, -29.0, 92.0), (14.0, 16.0)),
        BalloonSpec("Z1", "5", (2.0, -13.0, 28.28), (-16.0, -9.0)),
        BalloonSpec("Z1", "6", (240.0, 0.0, 124.7), (-10.0, 20.0)),
        BalloonSpec("Z1", "4", (0.5, -28.45, 55.0), (-22.0, 12.0)),
        BalloonSpec("Z1", "7", (198.0, 0.0, 160.0), (-12.0, 12.0)),
        BalloonSpec("Z2", "8", (312.0, 74.2, 100.0), (0.0, 14.0)),
    ]
    rows = [
        ["1", "V-Slot 20x20 · 500 mm", "2"],
        ["2", "M8x130 ISO 4014 + 4 × DIN 125 + 2 × nyloc", "2"],
        ["3", "608ZZ kugleleje", "4"],
        ["4", "GT2-210 lukket rem 6 mm", "1"],
        ["5", "GT2-20T pinion Ø5 + NEMA 17", "1+1"],
        ["6", "Kædeled CONV_06 (76 + 2 reserve)", "78"],
        ["7", "V2-printdele (22 typer)", "30"],
        ["8", "MG996R + 25T alu-horn · LJ12A3 · TCS34725", "1+1 · 1 · 1"],
    ]
    tbl = TableCellSpec("STYKLISTE (UDDRAG) · AAMS Pakke 2 v2", ["Pos.", "Benævnelse", "Antal"], rows,
                        [10.0, 92.0, 22.0], 63.0, 126.0, row_h=5.4, font_size=2.15)

    def schematics(canvas):
        canvas.add_text("Remtræk GT2 3:1 (20T → 60T) · C=63,75 · omslutning 156,96°", 125.0, 8.0, font_size=2.4, tag="asm_gt2")
        canvas.add_text("Kæde: 76 aktive led + 2 reserve · tandhjul 12T · C=480", 125.0, 1.0, font_size=2.4, tag="asm_belt")
        canvas.add_text("Sensorer: TCS34725 X=198 · LJ12A3-4-Z/BX X=222", 125.0, -6.0, font_size=2.4, tag="asm_sens")
        canvas.add_text("Diverter-pivot X=322 · sideskakt X=347 (indløb -Y, 322…409)", 125.0, -13.0, font_size=2.4, tag="asm_div")

    return SheetSpec(
        1, "ASM-V2", "AAMS_P2V2_ASM_Samling", "Samlet transportbånd 500 mm",
        "20x20 V-Slot + GT2 3:1 · opstalt, plan, sidebillede og isometri",
        None, qty_str="1 stk.", material="PETG + COTS", print_info="Se tegningsnr. V2-xx",
        dims=dims, balloons=balloons, tables=[tbl], extra_schematics=schematics, fixed_main_scale=0.2,
        notes=[
            "Alle mål i mm. Skinner 2 × 500 mm 20x20 V-Slot; akselafstand C=480.",
            "Aksler 2 × M8x130 ISO 4014 (stationære) på 4 × 608ZZ; ingen koblinger eller kraver.",
            "Motor NEMA 17 + GT2-20T → GT2-210 lukket rem → 60T-krans på drev-tandhjul (3:1).",
            "Sensor-datum X=198 (TCS34725) og X=222 (LJ12A3); diverter X=322, skakt X=347 (indløb -Y, 322…409).",
            "Alle skruer: M4x10 i Series-20 T-møtrik; antal og momenter se styklisten.",
        ],
    )


# ----------------------------------------------------------------------------- main
def main() -> None:
    names = [n for _, _, ns in GROUPS for n in ns]
    assert sorted(names) == sorted(P["parts"].keys()) and len(names) == 22, "part catalogue != params.yaml"
    for d in (SVG_DIR, DXF_DIR, PDF_DIR):
        d.mkdir(parents=True, exist_ok=True)

    sheets: list[tuple[SheetSpec, bd.Shape | None]] = []
    asm = build_assembly()
    sheets.append((assembly_sheet(asm), asm))
    n = 2
    for grp in GROUPS:
        for name in grp[2]:
            spec = part_sheet(n, grp, name)
            sheets.append((spec, load_step(name)))
            n += 1
    total = len(sheets)
    assert total == 23

    svg_names, report = [], []
    for spec, shape in sheets:
        before = dict(STATS)
        dk.ZONES.clear()
        dk.ZONES.update(ZONES_ASM if spec.code == "ASM-V2" else ZONES_PART)
        canvas = build_sheet_canvas(spec, shape, total)
        svg_path, dxf_path = export_canvas_to_files(canvas, SVG_DIR, DXF_DIR, PDF_DIR)
        kept, skipped = STATS["kept"] - before["kept"], STATS["skipped"] - before["skipped"]
        report.append((spec.sheet_num, spec.filename_stem, kept))
        print(f"  [OK] Ark {spec.sheet_num:02d}/{total}: {svg_path.name}  maal={kept}  (udeladt pga. kollision: {skipped})")
        svg_names.append(svg_path.name)

    typ = SVG_DIR / "_combined_v2.typ"
    body = ['#set document(title: "' + PDF_TITLE + '", author: "AAMS OpenSource Robotlab")\n',
            '#set page(width: 420mm, height: 297mm, margin: 0mm)\n']
    for i, nm in enumerate(svg_names):
        body.append(("#pagebreak()\n" if i else "") + f'#image("{nm}", width: 100%, height: 100%, fit: "contain")\n')
    typ.write_text("".join(body), encoding="utf-8")
    out_pdf = PDF_DIR / PDF_NAME
    subprocess.run(["typst", "compile", str(typ), str(out_pdf)], check=True)
    typ.unlink(missing_ok=True)

    from pypdf import PdfReader
    pages = len(PdfReader(str(out_pdf)).pages)
    assert pages == total, (pages, total)
    svgs = sorted(p.name for p in SVG_DIR.glob("V2_*.svg"))
    dxfs = sorted(p.name for p in DXF_DIR.glob("V2_*.dxf"))
    assert svgs == sorted(f"{n_}.svg" for n_ in names) and dxfs == sorted(f"{n_}.dxf" for n_ in names)
    print(f"PDF: {out_pdf}  ({pages} sider)  SVG={len(svgs)} DXF={len(dxfs)}  maal i alt={STATS['kept']}")


if __name__ == "__main__":
    main()
