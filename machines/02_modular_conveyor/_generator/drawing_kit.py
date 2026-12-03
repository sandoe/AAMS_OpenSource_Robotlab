#!/usr/bin/env python3
"""
AAMS Pakke 2 ISO 128 1.-Vinkel & ISO 5457 A3 Vektor-CAD Tegningsbibliotek
=========================================================================
Fælles open-source tegningsmotor baseret udelukkende på OpenCASCADE 8.0 / build123d
HLRBRep_Algo (project_to_viewport) uden Matplotlib eller TikZ-overlays.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
from typing import Any, Callable, Sequence

import build123d as bd


# ---------------------------------------------------------------------------
# Formatering & Tekst-Validering (Dansk ISO 128)
# ---------------------------------------------------------------------------
FORBIDDEN_WORDS = (
    "+-",
    "ISO 2768-mK",
    "world",
    "ZERO",
    "single-solid",
    "support_material",
    "Tot.",
    "100%",
    "!",
)

_ALLOWED_DOT_PATTERNS = re.compile(
    r"\b(?:CONV_\d+[A-Za-z_]*|AAMS-[A-Z0-9-]+|\d{4}-\d{2}-\d{2}|DIN\s*\d+|ISO\s*\d+)\b"
)


def fmt_num(val: float, decimals: int = 2) -> str:
    """Formaterer tal med dansk decimal-komma uden afsluttende nuller."""
    rounded = round(float(val), decimals)
    if abs(rounded) < 10 ** (-decimals):
        rounded = 0.0
    txt = f"{rounded:.{decimals}f}".rstrip("0").rstrip(".")
    if txt in ("", "-0"):
        txt = "0"
    return txt.replace(".", ",")


def check_forbidden_text(text: str, *, is_dim: bool = False, context: str = "") -> None:
    """QA Check (d): Afviser forbudt engelsk/intern/ikke-ISO tekst og punktum-decimaler."""
    for bad in FORBIDDEN_WORDS:
        if bad in text:
            raise ValueError(f"QA(d) forbudt streng '{bad}' fundet i {context or 'tekst'}: {text!r}")
    if is_dim and " mm" in text:
        raise ValueError(f"QA(d) forbudt ' mm' i mållabel ({context}): {text!r}")
    cleaned = _ALLOWED_DOT_PATTERNS.sub("", text)
    if re.search(r"\d\.\d", cleaned):
        raise ValueError(f"QA(d) decimal-punktum fundet i {context or 'tekst'}: {text!r}")


# ---------------------------------------------------------------------------
# A3 ISO 5457 Layout & Zoner (420 x 297 mm, origo i midten)
# ---------------------------------------------------------------------------
FRAME_MIN_X, FRAME_MAX_X = -190.0, 200.0
FRAME_MIN_Y, FRAME_MAX_Y = -138.5, 138.5
TITLE_MIN_X, TITLE_MAX_X = 20.0, 200.0
TITLE_MIN_Y, TITLE_MAX_Y = -138.5, -88.5
NOTES_MIN_X, NOTES_MAX_X = -190.0, 15.0
NOTES_MIN_Y, NOTES_MAX_Y = -138.5, -88.5

STANDARD_SCALES: tuple[tuple[float, str], ...] = (
    (0.2, "1:5"),
    (0.5, "1:2"),
    (1.0, "1:1"),
    (2.0, "2:1"),
    (5.0, "5:1"),
)


@dataclass(frozen=True)
class ZoneDef:
    name: str
    cx: float
    cy: float
    w: float
    h: float
    title: str

    @property
    def x_min(self) -> float:
        return self.cx - 0.5 * self.w

    @property
    def x_max(self) -> float:
        return self.cx + 0.5 * self.w

    @property
    def y_min(self) -> float:
        return self.cy - 0.5 * self.h

    @property
    def y_max(self) -> float:
        return self.cy + 0.5 * self.h


ZONES: dict[str, ZoneDef] = {
    "Z1": ZoneDef("Z1", -120.0, 80.0, 125.0, 88.0, "OPSTALT (FORFRA)"),
    "Z2": ZoneDef("Z2", -120.0, -22.0, 125.0, 88.0, "PLAN (OPPEFRA)"),
    "Z3": ZoneDef("Z3", 20.0, 80.0, 70.0, 88.0, "SIDEBILLEDE (FRA VENSTRE)"),
    "Z4": ZoneDef("Z4", 125.0, 80.0, 124.0, 88.0, "SNIT / DETALJE 1"),
    "Z5": ZoneDef("Z5", 125.0, -22.0, 124.0, 88.0, "SNIT / DETALJE 2"),
    "Z6": ZoneDef("Z6", 20.0, -24.0, 70.0, 60.0, "ISOMETRI (IKKE I SKALA)"),
}


# ---------------------------------------------------------------------------
# Feature-Validerede Ankre (Pt, Ax, Pl) mod B-Rep STEP
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Pt:
    """Refererer et 3D-punkt og verificerer at CAD-geometrien berører punktet."""
    x: float
    y: float
    z: float
    tol: float = 0.25

    def resolve(self, shape: bd.Shape) -> bd.Vector:
        p = bd.Vector(self.x, self.y, self.z)
        d = shape.distance_to(p)
        if d > self.tol:
            raise ValueError(
                f"Anker Pt({self.x:.3f}, {self.y:.3f}, {self.z:.3f}) mangler i STEP "
                f"(afstand {d:.3f} > tol {self.tol:.3f})"
            )
        return p


@dataclass(frozen=True)
class Ax:
    """Matcher en cylindrisk B-Rep flade i STEP og returnerer dens faktiske akse & diameter."""
    x: float
    y: float
    z: float
    radius: float
    direction: tuple[float, float, float] | None = None
    pos_tol: float = 1.5
    rad_tol: float = 0.08

    def resolve(self, shape: bd.Shape) -> tuple[bd.Vector, bd.Vector, float]:
        target = bd.Vector(self.x, self.y, self.z)
        dir_req = bd.Vector(*self.direction).normalized() if self.direction else None
        best_dist = 1e9
        best_res: tuple[bd.Vector, bd.Vector, float] | None = None
        for f in shape.faces():
            if f.geom_type != bd.GeomType.CYLINDER or f.radius is None:
                continue
            if abs(f.radius - self.radius) > self.rad_tol:
                continue
            ax = f.axis_of_rotation
            d_vec = ax.direction.normalized()
            if dir_req is not None and abs(d_vec.dot(dir_req)) < 0.98:
                continue
            # Afstand fra target til linjen (ax.position + t * d_vec) samt aksialt inden for cylinderfladen
            diff = target - ax.position
            perp = diff - d_vec * diff.dot(d_vec)
            dist = perp.length
            if dist > self.pos_tol:
                continue
            fbb = f.bounding_box()
            axial_margin = 0.25
            if (
                target.X < fbb.min.X - axial_margin or target.X > fbb.max.X + axial_margin
                or target.Y < fbb.min.Y - axial_margin or target.Y > fbb.max.Y + axial_margin
                or target.Z < fbb.min.Z - axial_margin or target.Z > fbb.max.Z + axial_margin
            ):
                continue
            if dist < best_dist:
                best_dist = dist
                # Brug projektionen af target ned på den sande akse så koordinaten langs aksen bevares
                snapped_pos = ax.position + d_vec * diff.dot(d_vec)
                best_res = (snapped_pos, d_vec, 2.0 * f.radius)
        if best_res is None:
            raise ValueError(
                f"Anker Ax(pos=({self.x:.2f},{self.y:.2f},{self.z:.2f}), R={self.radius:.3f}) "
                f"fandt ingen matchende cylinder i STEP!"
            )
        return best_res


@dataclass(frozen=True)
class Pl:
    """Verificerer at en plan B-Rep flade findes på den angivne koordinat og returnerer dens centrum."""
    axis: str  # "X", "Y", "Z"
    coord: float
    tol: float = 0.15

    def resolve(self, shape: bd.Shape) -> bd.Vector:
        idx = {"X": 0, "Y": 1, "Z": 2}[self.axis.upper()]
        for f in shape.faces():
            if f.geom_type != bd.GeomType.PLANE:
                continue
            n = f.normal_at()
            vals = (n.X, n.Y, n.Z)
            if abs(abs(vals[idx]) - 1.0) > 1e-3:
                continue
            c = f.center()
            c_val = (c.X, c.Y, c.Z)[idx]
            if abs(c_val - self.coord) <= self.tol:
                return c
        raise ValueError(f"Anker Pl({self.axis}={self.coord:.3f}) fandt ingen plan flade i STEP!")


@dataclass(frozen=True)
class Ext:
    """Verificerer og returnerer yderpunkt på STEP-geometrien (inkl. afrundede/cylindriske konturer)."""
    axis: str  # "X", "Y", "Z"
    side: str  # "min" eller "max"
    expected: float
    tol: float = 0.25

    def resolve(self, shape: bd.Shape) -> bd.Vector:
        idx = {"X": 0, "Y": 1, "Z": 2}[self.axis.upper()]
        bb = shape.bounding_box()
        val = (bb.min.X, bb.min.Y, bb.min.Z)[idx] if self.side == "min" else (bb.max.X, bb.max.Y, bb.max.Z)[idx]
        if abs(val - self.expected) > self.tol:
            raise ValueError(
                f"Anker Ext({self.axis}_{self.side}={self.expected:.3f}) stemmer ikke med STEP ({val:.3f})!"
            )
        # Find nærmeste vertex til ekstremværdien (eller bbox-punkt på den akse)
        verts = shape.vertices()
        if verts:
            best_v = min(verts, key=lambda v: abs((v.X, v.Y, v.Z)[idx] - val))
            if abs((best_v.X, best_v.Y, best_v.Z)[idx] - val) < 0.2:
                return bd.Vector(best_v.X, best_v.Y, best_v.Z)
        c = bb.center()
        coords = [c.X, c.Y, c.Z]
        coords[idx] = val
        return bd.Vector(*coords)


def resolve_anchor_3d(anchor: Pt | Ax | Pl | Ext | tuple[float, float, float], shape: bd.Shape) -> bd.Vector:
    if isinstance(anchor, (Pt, Pl, Ext)):
        return anchor.resolve(shape)
    if isinstance(anchor, Ax):
        return anchor.resolve(shape)[0]
    return bd.Vector(*anchor)


# ---------------------------------------------------------------------------
# Projektion & Viewport-Matematik
# ---------------------------------------------------------------------------
VIEW_CAMERAS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    "front": ((0.0, -1000.0, 0.0), (0.0, 0.0, 1.0)),
    "top": ((0.0, 0.0, 1000.0), (0.0, 1.0, 0.0)),
    "left": ((-1000.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "right": ((1000.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "bottom": ((0.0, 0.0, -1000.0), (0.0, -1.0, 0.0)),
    "iso": ((720.0, -720.0, 520.0), (0.0, 0.0, 1.0)),
}


def to_view(view: str, p3: bd.Vector | tuple[float, float, float]) -> bd.Vector:
    """Projektér 3D-punkt til ortografisk 2D-skærmkoordinat (matchende project_to_viewport)."""
    v = bd.Vector(*p3) if not isinstance(p3, bd.Vector) else p3
    if view == "front":
        return bd.Vector(v.X, v.Z, 0.0)
    if view == "top":
        return bd.Vector(v.X, v.Y, 0.0)
    if view == "left":
        return bd.Vector(-v.Y, v.Z, 0.0)
    if view == "right":
        return bd.Vector(v.Y, v.Z, 0.0)
    if view == "bottom":
        return bd.Vector(v.X, -v.Y, 0.0)
    raise ValueError(f"Ukendt ortografisk view: {view!r}")


def to_plane_2d(plane: bd.Plane, p3: bd.Vector | tuple[float, float, float]) -> bd.Vector:
    """Projektér 3D-punkt til lokal (x_dir, y_dir) 2D på snitplan (samme som camera=z_dir, up=y_dir)."""
    v = (bd.Vector(*p3) if not isinstance(p3, bd.Vector) else p3) - plane.origin
    return bd.Vector(v.dot(plane.x_dir), v.dot(plane.y_dir), 0.0)


# ---------------------------------------------------------------------------
# Drawing Specifikationer (Dimensions, Sections, Details, Balloons, Tables)
# ---------------------------------------------------------------------------
@dataclass
class LinDim:
    zone: str  # "Z1", "Z2", "Z3", "Z4", "Z5"
    p1: Pt | Ax | tuple[float, float, float]
    p2: Pt | Ax | tuple[float, float, float]
    direction: str = "H"  # "H" (vandret X), "V" (lodret Y), "A" (justeret/aligned)
    offset: float = 7.0   # +op/+højre eller -ned/-venstre i papir-mm fra p1/p2 bbox
    ref_side: str = "auto"  # "top", "bottom", "left", "right", "auto"
    label: str | None = None
    prefix: str = ""
    tol_str: str = ""


@dataclass
class DiaDim:
    zone: str
    ax: Ax | tuple[float, float, float]
    radius: float | None = None
    angle_deg: float = 40.0
    leader_len: float = 9.0
    shelf_dir: int = 1  # +1 højre, -1 venstre
    label: str | None = None
    prefix: str = ""
    tol_str: str = ""
    is_radius: bool = False


@dataclass
class AngDim:
    zone: str
    vertex: Pt | tuple[float, float, float]
    angle1_deg: float
    angle2_deg: float
    radius_mm: float = 11.0
    label: str | None = None


@dataclass
class CenterMark:
    zone: str
    ax: Ax | tuple[float, float, float]
    radius: float = 3.0


@dataclass
class SectionSpec:
    zone: str              # "Z4" eller "Z5"
    letter: str            # "A" eller "B"
    parent_zone: str       # "Z1" eller "Z2"
    plane: bd.Plane        # Snitplan i rå STEP-koordinater
    title: str | None = None
    scale: float | None = None
    crop_radius: float | None = None  # Valgfri beskæring omkring plane.origin
    keep_side: str = "BOTTOM"  # "BOTTOM" (-z_dir) eller "TOP" (+z_dir)


@dataclass
class DetailSpec:
    zone: str              # "Z4" eller "Z5"
    letter: str            # "B" eller "C"
    parent_zone: str       # "Z1", "Z2", "Z3"
    center_3d: tuple[float, float, float]
    box_size: tuple[float, float, float]
    view: str = "front"
    scale: float = 2.0
    circle_r_parent: float = 8.0
    title: str | None = None
    label_offset_mm: tuple[float, float] | None = None


@dataclass
class BalloonSpec:
    zone: str
    pos: str
    target_3d: tuple[float, float, float]
    label_offset_mm: tuple[float, float] = (8.0, 8.0)


@dataclass
class TableCellSpec:
    title: str
    headers: list[str]
    rows: list[list[str]]
    col_widths: list[float]
    x: float
    y_top: float
    row_h: float = 5.4
    font_size: float = 2.15


@dataclass
class SheetSpec:
    sheet_num: int
    code: str
    filename_stem: str
    title: str
    sub_title: str
    step_name: str | None
    qty_str: str = "1 / 1 / 1 stk."
    material: str = "PLA+ (anbef.)"
    print_info: str = "Uden støtte · 20 %"
    part_transform: bd.Location | None = None
    custom_builder: str | None = None
    view_map: dict[str, str] = field(default_factory=lambda: {"Z1": "front", "Z2": "top", "Z3": "left"})
    show_hidden: bool | None = None
    cl_rmin: float = 1.8
    hide_auto_cl: bool = False
    dims: list[Any] = field(default_factory=list)
    sections: list[SectionSpec] = field(default_factory=list)
    details: list[DetailSpec] = field(default_factory=list)
    balloons: list[BalloonSpec] = field(default_factory=list)
    tables: list[TableCellSpec] = field(default_factory=list)
    extra_schematics: Callable[[Any], None] | None = None
    notes: list[str] = field(default_factory=list)
    table_only: bool = False
    fixed_main_scale: float | None = None


# ---------------------------------------------------------------------------
# Tekst-BBox Register & Kollisionskontrol (QA Check a & b)
# ---------------------------------------------------------------------------
@dataclass
class BBox2D:
    x0: float
    y0: float
    x1: float
    y1: float
    tag: str
    check_overlap: bool = True

    def expanded(self, pad: float) -> "BBox2D":
        return BBox2D(self.x0 - pad, self.y0 - pad, self.x1 + pad, self.y1 + pad, self.tag, self.check_overlap)

    def overlaps(self, other: "BBox2D") -> bool:
        return not (self.x1 <= other.x0 or other.x1 <= self.x0 or self.y1 <= other.y0 or other.y1 <= self.y0)


class SheetCanvas:
    """Opsamler lag, geometri og tekst-bboxes til eksport + streng QA-kontrol."""

    def __init__(self, spec: SheetSpec, total_sheets: int):
        self.spec = spec
        self.total_sheets = total_sheets
        self.frame_edges: list[bd.Edge] = []
        self.frame_fills: list[bd.Face] = []
        self.vis_edges: list[bd.Edge] = []
        self.hid_edges: list[bd.Edge] = []
        self.cl_edges: list[bd.Edge] = []
        self.hatch_edges: list[bd.Edge] = []
        self.dim_edges: list[bd.Edge] = []
        self.dim_fills: list[bd.Face] = []
        self.dim_texts: list[bd.Shape] = []
        self.label_texts: list[bd.Shape] = []
        self.text_boxes: list[BBox2D] = []
        self.zone_contexts: dict[str, dict[str, Any]] = {}

    def line(self, layer: str, p1: tuple[float, float], p2: tuple[float, float]) -> None:
        v1 = bd.Vector(p1[0], p1[1], 0.0)
        v2 = bd.Vector(p2[0], p2[1], 0.0)
        if (v2 - v1).length < 1e-4:
            return
        e = bd.Edge.make_line(v1, v2)
        if layer == "Frame":
            self.frame_edges.append(e)
        elif layer == "Visible":
            self.vis_edges.append(e)
        elif layer == "Hidden":
            self.hid_edges.append(e)
        elif layer == "Centerline":
            self.cl_edges.append(e)
        elif layer == "Hatch":
            self.hatch_edges.append(e)
        elif layer == "Dimensions":
            self.dim_edges.append(e)
        else:
            raise ValueError(f"Ukendt lag: {layer}")

    def rect(self, layer: str, x0: float, y0: float, x1: float, y1: float) -> None:
        self.line(layer, (x0, y0), (x1, y0))
        self.line(layer, (x1, y0), (x1, y1))
        self.line(layer, (x1, y1), (x0, y1))
        self.line(layer, (x0, y1), (x0, y0))

    def fill_poly(self, layer: str, pts: Sequence[tuple[float, float]]) -> None:
        w = bd.Wire.make_polygon([bd.Vector(p[0], p[1], 0.0) for p in pts])
        f = bd.Face(w)
        if layer == "Frame":
            self.frame_fills.append(f)
        elif layer == "Dimensions":
            self.dim_fills.append(f)
        else:
            raise ValueError(f"Fill ikke understøttet for lag {layer}")

    def circle(self, layer: str, cx: float, cy: float, r: float) -> None:
        if r <= 1e-4:
            return
        e = bd.Edge.make_circle(r, bd.Plane(origin=(cx, cy, 0.0), z_dir=(0, 0, 1)))
        if layer == "Frame":
            self.frame_edges.append(e)
        elif layer == "Visible":
            self.vis_edges.append(e)
        elif layer == "Hidden":
            self.hid_edges.append(e)
        elif layer == "Centerline":
            self.cl_edges.append(e)
        elif layer == "Dimensions":
            self.dim_edges.append(e)

    def add_text(
        self,
        text: str,
        x: float,
        y: float,
        *,
        font_size: float = 2.6,
        layer: str = "Labels",
        align: tuple[bd.Align, bd.Align] = (bd.Align.CENTER, bd.Align.CENTER),
        rot_deg: float = 0.0,
        bold: bool = False,
        tag: str = "text",
        check_overlap: bool = True,
        is_dim: bool = False,
    ) -> BBox2D:
        if not text:
            return BBox2D(x, y, x, y, tag, False)
        check_forbidden_text(text, is_dim=is_dim, context=f"{self.spec.code}/{tag}")
        style = bd.FontStyle.BOLD if bold else bd.FontStyle.REGULAR
        t = bd.Text(text, font_size=font_size, font="DejaVu Sans", font_style=style, align=align)
        t = t.moved(bd.Pos(x, y, 0.0) * bd.Rot(0.0, 0.0, rot_deg))
        if layer == "DimLabels":
            self.dim_texts.append(t)
        else:
            self.label_texts.append(t)
        bb = t.bounding_box()
        box = BBox2D(bb.min.X, bb.min.Y, bb.max.X, bb.max.Y, tag, check_overlap)
        self.text_boxes.append(box)
        return box

    def validate_qa(self) -> None:
        """Kører QA check (a), (b), (d) på alle indsamlede tekstbokse."""
        # (a) Ingen tekst-bbox må overlappe en anden tjekket tekst-bbox inden for 0,5 mm margin
        active = [b for b in self.text_boxes if b.check_overlap]
        for i in range(len(active)):
            bi = active[i].expanded(0.25)  # 0.25 + 0.25 = 0.50 mm indbyrdes fri afstand
            for j in range(i + 1, len(active)):
                bj = active[j].expanded(0.25)
                if bi.overlaps(bj):
                    raise ValueError(
                        f"QA(a) tekst-overlap på {self.spec.code}: "
                        f"'{active[i].tag}' {active[i].x0:.1f}..{active[i].x1:.1f}, {active[i].y0:.1f}..{active[i].y1:.1f} "
                        f"vs '{active[j].tag}' {active[j].x0:.1f}..{active[j].x1:.1f}, {active[j].y0:.1f}..{active[j].y1:.1f}"
                    )
        # (b) Alle aktive labels/mål skal holde sig inde i indre ramme og ude af titelblok & noteboks
        title_box = BBox2D(TITLE_MIN_X - 1.5, TITLE_MIN_Y, TITLE_MAX_X, TITLE_MAX_Y + 1.5, "TITLE_BLOCK")
        notes_box = BBox2D(NOTES_MIN_X, NOTES_MIN_Y, NOTES_MAX_X + 1.5, NOTES_MAX_Y + 1.5, "NOTES_BOX")
        for b in active:
            if b.x0 < FRAME_MIN_X + 1.0 or b.x1 > FRAME_MAX_X - 1.0 or b.y0 < FRAME_MIN_Y + 1.0 or b.y1 > FRAME_MAX_Y - 1.0:
                raise ValueError(
                    f"QA(b) uden for A3-ramme på {self.spec.code}: '{b.tag}' ({b.x0:.1f},{b.y0:.1f})..({b.x1:.1f},{b.y1:.1f})"
                )
            if not b.tag.startswith(("title_", "note_", "scalebar_")):
                if b.overlaps(title_box) or b.overlaps(notes_box):
                    raise ValueError(
                        f"QA(b) mål/label overlapper titel-/noteboks på {self.spec.code}: '{b.tag}' ({b.x0:.1f},{b.y0:.1f})..({b.x1:.1f},{b.y1:.1f})"
                    )
        # (a2) Tjek at ingen aktive mål/balloner overlapper tabelceller, tabelceller ikke overlapper indbyrdes, og er inden for A3-rammen
        table_boxes = [b for b in self.text_boxes if b.tag.startswith("tbl_")]
        for i in range(len(table_boxes)):
            tb = table_boxes[i]
            if tb.x0 < FRAME_MIN_X + 0.5 or tb.x1 > FRAME_MAX_X - 0.5 or tb.y0 < FRAME_MIN_Y + 0.5 or tb.y1 > FRAME_MAX_Y - 0.5:
                raise ValueError(
                    f"QA(b) tabeltekst uden for A3-ramme på {self.spec.code}: '{tb.tag}' ({tb.x0:.1f},{tb.y0:.1f})..({tb.x1:.1f},{tb.y1:.1f})"
                )
            for j in range(i + 1, len(table_boxes)):
                if tb.overlaps(table_boxes[j]):
                    raise ValueError(
                        f"QA(a) tabeltekst overlapper tabeltekst på {self.spec.code}: '{tb.tag}' vs '{table_boxes[j].tag}'"
                    )
            for b in active:
                if b.expanded(0.25).overlaps(tb.expanded(0.25)):
                    raise ValueError(
                        f"QA(a) tekst overlapper tabel på {self.spec.code}: '{b.tag}' vs '{tb.tag}'"
                    )


# ---------------------------------------------------------------------------
# ISO 5457 Ramme, Titelblok (Dansk), Notefelt & 50 mm Kontrolskala
# ---------------------------------------------------------------------------
def draw_iso_frame_and_title_block(
    canvas: SheetCanvas,
    scale_label: str,
    volume_cm3: float | None,
) -> None:
    spec = canvas.spec
    # Ydre skærekant A3 (420 x 297)
    canvas.rect("Frame", -210.0, -148.5, 210.0, 148.5)
    # Indre tegningsramme (20 mm indbindingsmargen til venstre, 10 mm øvrige)
    canvas.rect("Frame", FRAME_MIN_X, FRAME_MIN_Y, FRAME_MAX_X, FRAME_MAX_Y)

    # ISO 5457 zoner: 6 kolonner (1..6) og 4 rækker (A..D)
    col_w = (FRAME_MAX_X - FRAME_MIN_X) / 6.0
    for k in range(1, 6):
        xk = FRAME_MIN_X + k * col_w
        canvas.line("Frame", (xk, FRAME_MAX_Y), (xk, FRAME_MAX_Y + 4.5))
        canvas.line("Frame", (xk, FRAME_MIN_Y), (xk, FRAME_MIN_Y - 4.5))
    for k in range(6):
        xc = FRAME_MIN_X + (k + 0.5) * col_w
        canvas.add_text(str(k + 1), xc, FRAME_MAX_Y + 3.2, font_size=2.4, tag=f"grid_t_{k}", check_overlap=False)
        canvas.add_text(str(k + 1), xc, FRAME_MIN_Y - 3.2, font_size=2.4, tag=f"grid_b_{k}", check_overlap=False)

    row_h = (FRAME_MAX_Y - FRAME_MIN_Y) / 4.0
    for k, ch in enumerate(("A", "B", "C", "D")):
        yk = FRAME_MAX_Y - k * row_h
        if k > 0:
            canvas.line("Frame", (FRAME_MIN_X, yk), (FRAME_MIN_X - 4.5, yk))
            canvas.line("Frame", (FRAME_MAX_X, yk), (FRAME_MAX_X + 4.5, yk))
        yc = FRAME_MAX_Y - (k + 0.5) * row_h
        canvas.add_text(ch, FRAME_MIN_X - 3.0, yc, font_size=2.4, tag=f"grid_l_{ch}", check_overlap=False)
        canvas.add_text(ch, FRAME_MAX_X + 3.0, yc, font_size=2.4, tag=f"grid_r_{ch}", check_overlap=False)

    # Midtermærker (centreringspile)
    canvas.line("Frame", (5.0, FRAME_MAX_Y), (5.0, FRAME_MAX_Y - 5.0))
    canvas.line("Frame", (FRAME_MIN_X, 0.0), (FRAME_MIN_X + 5.0, 0.0))
    canvas.line("Frame", (FRAME_MAX_X, 0.0), (FRAME_MAX_X - 5.0, 0.0))

    # --- Titelblok: x in [20, 200], y in [-138.5, -88.5] ---
    canvas.rect("Frame", TITLE_MIN_X, TITLE_MIN_Y, TITLE_MAX_X, TITLE_MAX_Y)
    # Vandrette skillelinjer
    for yy in (-101.5, -113.5, -126.0):
        canvas.line("Frame", (TITLE_MIN_X, yy), (TITLE_MAX_X, yy))
    # Lodrette skillelinjer
    canvas.line("Frame", (150.0, -88.5), (150.0, -101.5))  # Række 1: Titel | Tegningsnr.
    for xx in (72.0, 118.0, 160.0):                       # Række 2
        canvas.line("Frame", (xx, -101.5), (xx, -113.5))
    for xx in (44.0, 78.0, 118.0, 148.0, 168.0):          # Række 3
        canvas.line("Frame", (xx, -113.5), (xx, -126.0))
    for xx in (90.0, 128.0, 160.0):                       # Række 4
        canvas.line("Frame", (xx, -126.0), (xx, -138.5))

    def cell_hdr(lbl: str, x: float, y: float, tag: str) -> None:
        canvas.add_text(lbl, x + 1.5, y - 1.7, font_size=1.8, align=(bd.Align.MIN, bd.Align.CENTER), tag=f"title_h_{tag}", check_overlap=False)

    # Række 1: Titel + Tegningsnr
    cell_hdr("TITEL / EMNE", 20.0, -88.5, "titel")
    canvas.add_text(spec.title, 22.0, -94.2, font_size=3.8, align=(bd.Align.MIN, bd.Align.CENTER), bold=True, tag="title_main", check_overlap=False)
    canvas.add_text(spec.sub_title, 22.0, -99.0, font_size=2.25, align=(bd.Align.MIN, bd.Align.CENTER), tag="title_sub", check_overlap=False)

    cell_hdr("TEGNINGSNR.", 150.0, -88.5, "nr")
    canvas.add_text(f"AAMS-CONV-{spec.code}", 175.0, -96.0, font_size=2.85, bold=True, tag="title_code", check_overlap=False)

    # Række 2: Del, Antal pr kit, Materiale, Print
    cell_hdr("FIL / DEL", 20.0, -101.5, "del")
    del_txt = spec.step_name or spec.custom_builder or spec.code
    if len(del_txt) > 34:
        del_txt = del_txt[:33] + "…"
    canvas.add_text(del_txt, 22.0, -108.5, font_size=1.9, align=(bd.Align.MIN, bd.Align.CENTER), tag="title_part", check_overlap=False)

    cell_hdr("ANTAL PR. KIT (300/450/600)", 72.0, -101.5, "qty")
    canvas.add_text(spec.qty_str, 95.0, -108.5, font_size=2.3, bold=True, tag="title_qty", check_overlap=False)

    cell_hdr("MATERIALE", 118.0, -101.5, "mat")
    canvas.add_text(spec.material, 139.0, -108.5, font_size=2.15, tag="title_mat", check_overlap=False)

    cell_hdr("PRINT", 160.0, -101.5, "print")
    canvas.add_text(spec.print_info, 180.0, -108.5, font_size=2.05, tag="title_print", check_overlap=False)

    # Række 3: Skala, ISO 1.-vinkel symbol, Gen tol, Enhed, Rev, Dato
    cell_hdr("SKALA", 20.0, -113.5, "skala")
    canvas.add_text(scale_label, 32.0, -120.8, font_size=2.8, bold=True, tag="title_scale", check_overlap=False)

    cell_hdr("PROJEKTION (ISO 1.-VINKEL)", 44.0, -113.5, "proj")
    # Vektor ISO 1.-vinkel symbol i [48..74] x [-124.5..-117.5]
    cy_sym = -120.8
    # Afkortet kegle (trapez til venstre: x=49..58)
    canvas.line("Frame", (49.0, cy_sym - 1.6), (57.5, cy_sym - 2.8))
    canvas.line("Frame", (49.0, cy_sym + 1.6), (57.5, cy_sym + 2.8))
    canvas.line("Frame", (49.0, cy_sym - 1.6), (49.0, cy_sym + 1.6))
    canvas.line("Frame", (57.5, cy_sym - 2.8), (57.5, cy_sym + 2.8))
    # Koncentriske cirkler til højre (x=66.5)
    canvas.circle("Frame", 66.5, cy_sym, 1.6)
    canvas.circle("Frame", 66.5, cy_sym, 2.8)
    canvas.line("Centerline", (47.0, cy_sym), (71.5, cy_sym))
    canvas.line("Centerline", (66.5, cy_sym - 3.6), (66.5, cy_sym + 3.6))

    cell_hdr("GEN. TOLERANCE", 78.0, -113.5, "tol")
    canvas.add_text("ISO 2768-m · FDM ±0,20", 98.0, -120.8, font_size=2.05, tag="title_tol", check_overlap=False)

    cell_hdr("ENHED", 118.0, -113.5, "enhed")
    canvas.add_text("Mål i mm", 133.0, -120.8, font_size=2.25, tag="title_unit", check_overlap=False)

    cell_hdr("REV.", 148.0, -113.5, "rev")
    canvas.add_text("Rev L1", 158.0, -120.8, font_size=2.5, bold=True, tag="title_rev", check_overlap=False)

    cell_hdr("DATO", 168.0, -113.5, "dato")
    canvas.add_text("2026-11-30", 184.0, -120.8, font_size=2.2, tag="title_date", check_overlap=False)

    # Række 4: Tegnet, Kontrol (tom til signatur), Volumen, Ark
    cell_hdr("TEGNET AF", 20.0, -126.0, "tegnet")
    canvas.add_text("AAMS OpenSource Robotlab", 55.0, -133.0, font_size=2.2, tag="title_auth", check_overlap=False)

    cell_hdr("KONTROL", 90.0, -126.0, "kontrol")
    # Kontrolfelt efterlades blankt til underviser-/værkstedsunderskrift

    cell_hdr("VOLUMEN", 128.0, -126.0, "vol")
    vol_txt = f"{fmt_num(volume_cm3)} cm³" if volume_cm3 is not None else "-"
    canvas.add_text(vol_txt, 144.0, -133.0, font_size=2.2, tag="title_vol", check_overlap=False)

    cell_hdr("ARK", 160.0, -126.0, "ark")
    canvas.add_text(f"{spec.sheet_num} / {canvas.total_sheets}", 180.0, -133.0, font_size=2.8, bold=True, tag="title_sheet", check_overlap=False)

    # --- Noteboks: x in [-190, 15], y in [-138.5, -88.5] ---
    canvas.rect("Frame", NOTES_MIN_X, NOTES_MIN_Y, NOTES_MAX_X, NOTES_MAX_Y)
    canvas.line("Frame", (NOTES_MIN_X, -95.0), (NOTES_MAX_X, -95.0))
    canvas.add_text(
        "TEKNISKE NOTER & KVALITETSKRAV (LÆS FØR PRINT / SAMLING)",
        NOTES_MIN_X + 3.0,
        -91.8,
        font_size=2.35,
        align=(bd.Align.MIN, bd.Align.CENTER),
        bold=True,
        tag="note_hdr",
        check_overlap=False,
    )
    if len(spec.notes) > 5:
        raise ValueError(f"Ark {spec.code} har {len(spec.notes)} noter (maks 5 tilladt)!")
    for idx, line_txt in enumerate(spec.notes):
        yn = -100.0 - idx * 7.6
        canvas.add_text(
            f"{idx + 1}. {line_txt}",
            NOTES_MIN_X + 3.0,
            yn,
            font_size=2.35,
            align=(bd.Align.MIN, bd.Align.CENTER),
            tag=f"note_{idx}",
            check_overlap=False,
        )

    # --- 50 mm Kontrolskala over noteboks ---
    sx0, sy0 = -188.0, -86.0
    canvas.rect("Frame", sx0, sy0, sx0 + 50.0, sy0 + 3.0)
    for k in range(5):
        bx0 = sx0 + k * 10.0
        canvas.line("Frame", (bx0, sy0), (bx0, sy0 + 3.0))
        if k % 2 == 0:
            canvas.fill_poly("Frame", [(bx0, sy0), (bx0 + 10.0, sy0), (bx0 + 10.0, sy0 + 3.0), (bx0, sy0 + 3.0)])
    canvas.add_text("0", sx0, sy0 + 4.4, font_size=1.9, tag="scalebar_0", check_overlap=False)
    canvas.add_text("50 mm", sx0 + 50.0, sy0 + 4.4, font_size=1.9, tag="scalebar_50", check_overlap=False)
    canvas.add_text(
        "Kontrolmål 50 mm (ved fuld A3-skala)",
        sx0 + 55.0,
        sy0 + 1.5,
        font_size=2.1,
        align=(bd.Align.MIN, bd.Align.CENTER),
        tag="scalebar_lbl",
        check_overlap=False,
    )


# ---------------------------------------------------------------------------
# Auto-Centerlines (DASHDOT) & 3D->2D Projektionshjælpere
# ---------------------------------------------------------------------------
def project_shape_to_2d(
    shape: bd.Shape,
    cam: tuple[float, float, float],
    up: tuple[float, float, float],
    center3: bd.Vector,
    scale: float,
    ox: float,
    oy: float,
    canvas: SheetCanvas,
    *,
    show_hidden: bool = False,
) -> None:
    moved = shape.moved(bd.Pos(-center3))
    vis_edges, hid_edges = moved.project_to_viewport(cam, viewport_up=up, look_at=(0.0, 0.0, 0.0))
    for e in vis_edges:
        canvas.vis_edges.append(e.scale(scale).moved(bd.Pos(ox, oy, 0.0)))
    if show_hidden and hid_edges:
        for e in hid_edges:
            canvas.hid_edges.append(e.scale(scale).moved(bd.Pos(ox, oy, 0.0)))


def add_auto_centerlines(
    shape: bd.Shape,
    view: str,
    center3: bd.Vector,
    scale: float,
    ox: float,
    oy: float,
    canvas: SheetCanvas,
    *,
    cl_rmin: float = 1.8,
) -> None:
    """Tegner ISO DASHDOT centerlinjer/kryds for alle cylindre med radius >= cl_rmin."""
    seen_cross: list[tuple[float, float]] = []
    seen_axes: list[tuple[float, float, float, float]] = []

    for f in shape.faces():
        if f.geom_type != bd.GeomType.CYLINDER or f.radius is None or f.radius < cl_rmin:
            continue
        ax = f.axis_of_rotation
        d = ax.direction.normalized()
        verts = f.vertices()
        if not verts:
            continue
        ts = [(bd.Vector(v.X, v.Y, v.Z) - ax.position).dot(d) for v in verts]
        t_min, t_max = min(ts), max(ts)
        p1_3d = ax.position + d * t_min - center3
        p2_3d = ax.position + d * t_max - center3

        q1 = to_view(view, p1_3d) * scale + bd.Vector(ox, oy, 0.0)
        q2 = to_view(view, p2_3d) * scale + bd.Vector(ox, oy, 0.0)
        vec = q2 - q1
        if vec.length < 0.25:
            # Aksel peger vinkelret på tegneplanet -> tegn centerkryds (+)
            cx, cy = q1.X, q1.Y
            # Opdatér hvis større radius på samme akse
            if any(abs(cx - sx) < 0.25 and abs(cy - sy) < 0.25 for sx, sy in seen_cross):
                continue
            seen_cross.append((cx, cy))
            ext = min(max(f.radius * scale + 1.6, 2.5), 14.0)
            canvas.line("Centerline", (cx - ext, cy), (cx + ext, cy))
            canvas.line("Centerline", (cx, cy - ext), (cx, cy + ext))
        else:
            # Aksel ses fra siden -> forlæng centerlinje med 1,8 mm i papir-mm i begge ender
            u = vec.normalized()
            a1 = q1 - u * 1.8
            a2 = q2 + u * 1.8
            if a1.X > a2.X or (abs(a1.X - a2.X) < 0.1 and a1.Y > a2.Y):
                a1, a2 = a2, a1
            key = (round(a1.X, 1), round(a1.Y, 1), round(a2.X, 1), round(a2.Y, 1))
            if any(sum(abs(k - s) for k, s in zip(key, sk)) < 0.8 for sk in seen_axes):
                continue
            seen_axes.append(key)
            canvas.line("Centerline", (a1.X, a1.Y), (a2.X, a2.Y))


# ---------------------------------------------------------------------------
# Snit (SectionSpec) med 45° Skravering & Delvis Halvsvej / Snitpil
# ---------------------------------------------------------------------------
def draw_section_view(
    sec: SectionSpec,
    raw_shape: bd.Shape,
    main_scale: float,
    parent_center3: bd.Vector,
    parent_zone_def: ZoneDef,
    parent_view: str,
    canvas: SheetCanvas,
) -> dict[str, Any]:
    """Skærer rå 3D-solid langs sec.plane, genererer 45° skravering + baggrundskonturer."""
    zdef = ZONES[sec.zone]
    plane = sec.plane
    work_shape = raw_shape
    if sec.crop_radius is not None:
        r_crop = float(sec.crop_radius)
        crop_loc = bd.Location(plane)
        crop_box = bd.Box(2.0 * r_crop, 2.0 * r_crop, 2.0 * r_crop).moved(crop_loc)
        clipped_raw = raw_shape & crop_box
        if clipped_raw is not None and len(clipped_raw.solids()) > 0:
            work_shape = clipped_raw
    cut_rect = bd.Face.make_rect(900.0, 900.0, plane)
    sec_res = work_shape & cut_rect
    sec_faces = sec_res.faces() if sec_res else []
    if not sec_faces:
        raise ValueError(f"Snit {sec.letter}-{sec.letter} ramte ingen solid-geometri på plan {plane}!")

    # Beregn 2D-udstrækning af snit i plane-koordinater
    pts_2d: list[bd.Vector] = []
    for f in sec_faces:
        for v in f.vertices():
            pts_2d.append(to_plane_2d(plane, (v.X, v.Y, v.Z)))

    keep_mode = bd.Keep.BOTTOM if sec.keep_side.upper() == "BOTTOM" else bd.Keep.TOP
    bg_shape = None
    try:
        bg_res = work_shape.split(plane, keep=keep_mode)
        if isinstance(bg_res, list):
            bg_shape = bd.Compound(bg_res) if bg_res else None
        else:
            bg_shape = bg_res
    except Exception:
        bg_shape = None

    # Center for snitview (enten fra snit eller crop_radius)
    if sec.crop_radius is not None:
        c2 = to_plane_2d(plane, plane.origin)
        raw_w = 2.0 * sec.crop_radius
        raw_h = 2.0 * sec.crop_radius
        center3 = plane.origin
    else:
        xs = [p.X for p in pts_2d]
        ys = [p.Y for p in pts_2d]
        c2 = bd.Vector(0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.0)
        raw_w = max(max(xs) - min(xs), 1.0)
        raw_h = max(max(ys) - min(ys), 1.0)
        if bg_shape is not None:
            bb_bg = bg_shape.bounding_box()
            # Brug hele halve solids bbox hvis den ligger inden for snitplane-visning
            bg_pts = [
                to_plane_2d(plane, (cx, cy, cz))
                for cx in (bb_bg.min.X, bb_bg.max.X)
                for cy in (bb_bg.min.Y, bb_bg.max.Y)
                for cz in (bb_bg.min.Z, bb_bg.max.Z)
            ]
            xs_all = [p.X for p in bg_pts]
            ys_all = [p.Y for p in bg_pts]
            raw_w = max(raw_w, max(xs_all) - min(xs_all))
            raw_h = max(raw_h, max(ys_all) - min(ys_all))
            c2 = bd.Vector(0.5 * (min(xs_all) + max(xs_all)), 0.5 * (min(ys_all) + max(ys_all)), 0.0)
        center3 = plane.origin + plane.x_dir * c2.X + plane.y_dir * c2.Y

    # Vælg skala fra standard skalaer
    scale = sec.scale
    if scale is None:
        usable_w = zdef.w - 20.0
        usable_h = zdef.h - 16.0
        chosen = STANDARD_SCALES[0][0]
        for s_val, _ in STANDARD_SCALES:
            if raw_w * s_val <= usable_w and raw_h * s_val <= usable_h:
                chosen = s_val
        scale = chosen
    scale_lbl = dict(STANDARD_SCALES).get(scale, fmt_num(scale))

    cam_dir = plane.z_dir if sec.keep_side.upper() == "BOTTOM" else -plane.z_dir
    c3v = cam_dir * 1000.0
    cam = (c3v.X, c3v.Y, c3v.Z)
    up = (plane.y_dir.X, plane.y_dir.Y, plane.y_dir.Z)

    # 1. Projektér baggrundssolid bag snittet (med valgfri crop)
    if bg_shape is not None:
        bg_moved = bg_shape.moved(bd.Pos(-center3))
        vis_bg, _ = bg_moved.project_to_viewport(cam, viewport_up=up, look_at=(0.0, 0.0, 0.0))
        for e in vis_bg:
            e2 = e.scale(scale).moved(bd.Pos(zdef.cx, zdef.cy, 0.0))
            if sec.crop_radius is not None:
                c_e = e2.center()
                if math.hypot(c_e.X - zdef.cx, c_e.Y - zdef.cy) > sec.crop_radius * scale:
                    continue
            canvas.vis_edges.append(e2)

    # 2. Projektér snitflade-kanter skarpt + generér 45° skravering på plane
    sec_moved = bd.Compound(sec_faces).moved(bd.Pos(-center3))
    vis_sec, _ = sec_moved.project_to_viewport(cam, viewport_up=up, look_at=(0.0, 0.0, 0.0))
    for e in vis_sec:
        e2 = e.scale(scale).moved(bd.Pos(zdef.cx, zdef.cy, 0.0))
        if sec.crop_radius is not None:
            c_e = e2.center()
            if math.hypot(c_e.X - zdef.cx, c_e.Y - zdef.cy) > sec.crop_radius * scale:
                continue
        canvas.vis_edges.append(e2)

    # 45-graders skraveringslinjer i papir-mm med afstand 2,2 mm
    pitch_3d = 2.2 / max(scale, 0.1)
    u_dir = (plane.x_dir + plane.y_dir).normalized()
    n_dir = (plane.x_dir - plane.y_dir).normalized()
    for f in sec_faces:
        bb_f = f.bounding_box()
        diag = max(bb_f.size.X, bb_f.size.Y, bb_f.size.Z, 10.0) * 1.6
        fc = f.center()
        n_off = (fc - plane.origin).dot(n_dir)
        u_off = (fc - plane.origin).dot(u_dir)
        k_steps = int(diag / pitch_3d) + 2
        for k in range(-k_steps, k_steps + 1):
            base_pt = plane.origin + n_dir * (n_off + k * pitch_3d) + u_dir * u_off
            p_a = base_pt - u_dir * diag
            p_b = base_pt + u_dir * diag
            clipped = f & bd.Edge.make_line(p_a, p_b)
            if clipped is None:
                continue
            x_sign = 1.0 if sec.keep_side.upper() == "BOTTOM" else -1.0
            c2_shift = to_plane_2d(plane, center3)
            for he in clipped.edges():
                p1_2d = to_plane_2d(plane, he.position_at(0.0)) - c2_shift
                p2_2d = to_plane_2d(plane, he.position_at(1.0)) - c2_shift
                v1 = bd.Vector(x_sign * p1_2d.X, p1_2d.Y, 0.0) * scale + bd.Vector(zdef.cx, zdef.cy, 0.0)
                v2 = bd.Vector(x_sign * p2_2d.X, p2_2d.Y, 0.0) * scale + bd.Vector(zdef.cx, zdef.cy, 0.0)
                if sec.crop_radius is not None:
                    mid = 0.5 * (v1 + v2)
                    if math.hypot(mid.X - zdef.cx, mid.Y - zdef.cy) > sec.crop_radius * scale:
                        continue
                canvas.line("Hatch", (v1.X, v1.Y), (v2.X, v2.Y))

    # 3. Zone-titel + QA-verifikation af skala-etiket
    hdr = sec.title or f"SNIT {sec.letter}-{sec.letter} (SKALA {scale_lbl})"
    m_sc = re.search(r"SKALA\s+(\d+:\d+)", hdr)
    if m_sc and m_sc.group(1) != scale_lbl:
        raise ValueError(
            f"QA(e) snit-skala mismatch på {canvas.spec.code}/{sec.zone}: titel siger {m_sc.group(1)}, faktisk skala er {scale_lbl}!"
        )
    canvas.add_text(hdr, zdef.cx, zdef.y_max + 6.0, font_size=2.7, bold=True, tag=f"zhdr_{sec.zone}")

    # 4. Tegn snitlinje + pile på parent-view (ISO 128-40: pile peger i synsretningen -cam_dir)
    cam_parent = bd.Vector(*VIEW_CAMERAS[parent_view][0]).normalized()
    if abs(plane.z_dir.normalized().dot(cam_parent)) > 0.25:
        raise ValueError(
            f"Snit {sec.letter}-{sec.letter}: snitplanets normal {plane.z_dir} er ikke vinkelret på parent_zone {sec.parent_zone} ({parent_view})!"
        )
    p3_on_plane = plane.origin
    p3_far_a = plane.origin + plane.x_dir * 80.0
    p3_far_b = plane.origin - plane.x_dir * 80.0
    pa_2 = to_view(parent_view, p3_far_a - parent_center3)
    pb_2 = to_view(parent_view, p3_far_b - parent_center3)
    # Tjek om x_dir projicerer til en linje (eller brug y_dir hvis x_dir er vinkelret på parent)
    if (pa_2 - pb_2).length < 1.0:
        p3_far_a = plane.origin + plane.y_dir * 80.0
        p3_far_b = plane.origin - plane.y_dir * 80.0
        pa_2 = to_view(parent_view, p3_far_a - parent_center3)
        pb_2 = to_view(parent_view, p3_far_b - parent_center3)
    pctx = canvas.zone_contexts.get(sec.parent_zone)
    if pctx and (pa_2 - pb_2).length > 1.0:
        pscale = pctx["scale"]
        # Bevar linje begrænset til parent-modellens udstrækning + 4 mm
        p_bb = pctx["paper_bbox"]
        u_line = (pa_2 - pb_2).normalized()
        po = to_view(parent_view, p3_on_plane - parent_center3) * pscale + bd.Vector(parent_zone_def.cx, parent_zone_def.cy, 0.0)
        # Projekter parent_bbox hjørner ned på u_line for præcis snitlængde
        corners = [
            bd.Vector(p_bb[0], p_bb[1], 0.0),
            bd.Vector(p_bb[2], p_bb[1], 0.0),
            bd.Vector(p_bb[2], p_bb[3], 0.0),
            bd.Vector(p_bb[0], p_bb[3], 0.0),
        ]
        proj_ts = [(c - po).dot(u_line) for c in corners]
        q_start = po + u_line * (min(proj_ts) - 4.0)
        q_end = po + u_line * (max(proj_ts) + 4.0)
        canvas.line("Centerline", (q_start.X, q_start.Y), (q_end.X, q_end.Y))
        # Tykke endestreger & snitpile (ISO 128-40: synsretning = -cam_dir)
        v_dir_2 = to_view(parent_view, -cam_dir)
        if v_dir_2.length < 0.1:
            v_dir_2 = bd.Vector(-u_line.Y, u_line.X, 0.0)
        v_dir_2 = v_dir_2.normalized()
        for idx_end, q in enumerate((q_start, q_end)):
            tip = q + v_dir_2 * 5.0
            canvas.line("Visible", (q.X, q.Y), (tip.X, tip.Y))
            _draw_arrow_head(canvas, tip, v_dir_2, size=2.4, layer="Dimensions")
            lbl_pos = tip + v_dir_2 * 2.5
            canvas.add_text(sec.letter, lbl_pos.X, lbl_pos.Y, font_size=2.6, bold=True, tag=f"sec_{sec.letter}_{idx_end}")

    return {
        "zone": sec.zone,
        "view": "section",
        "plane": plane,
        "cam_dir": cam_dir,
        "center3": center3,
        "scale": scale,
        "ox": zdef.cx,
        "oy": zdef.cy,
        "paper_bbox": (zdef.cx - 0.5 * raw_w * scale, zdef.cy - 0.5 * raw_h * scale,
                       zdef.cx + 0.5 * raw_w * scale, zdef.cy + 0.5 * raw_h * scale),
    }


# ---------------------------------------------------------------------------
# Detalje-Lup (DetailSpec)
# ---------------------------------------------------------------------------
def draw_detail_view(
    det: DetailSpec,
    raw_shape: bd.Shape,
    parent_center3: bd.Vector,
    parent_zone_def: ZoneDef,
    canvas: SheetCanvas,
) -> dict[str, Any]:
    zdef = ZONES[det.zone]
    c3 = bd.Vector(*det.center_3d)
    crop_box = bd.Box(*det.box_size).moved(bd.Pos(c3))
    cropped = raw_shape & crop_box
    if cropped is None or len(cropped.edges()) == 0:
        raise ValueError(f"Detalje {det.letter} boks {det.box_size} ved {det.center_3d} fangede ingen geometri!")

    scale = det.scale
    scale_lbl = dict(STANDARD_SCALES).get(scale, fmt_num(scale))
    cam, up = VIEW_CAMERAS[det.view]
    project_shape_to_2d(cropped, cam, up, c3, scale, zdef.cx, zdef.cy, canvas, show_hidden=False)
    add_auto_centerlines(cropped, det.view, c3, scale, zdef.cx, zdef.cy, canvas, cl_rmin=1.2)

    hdr = det.title or f"DETALJE {det.letter} (SKALA {scale_lbl})"
    m_sc = re.search(r"SKALA\s+(\d+:\d+)", hdr)
    if m_sc and m_sc.group(1) != scale_lbl:
        raise ValueError(
            f"QA(e) detalje-skala mismatch på {canvas.spec.code}/{det.zone}: titel siger {m_sc.group(1)}, faktisk skala er {scale_lbl}!"
        )
    canvas.add_text(hdr, zdef.cx, zdef.y_max + 6.0, font_size=2.7, bold=True, tag=f"zhdr_{det.zone}")

    # Tegn detalje-cirkel på parent-view
    pctx = canvas.zone_contexts.get(det.parent_zone)
    if pctx:
        p_2d = _map_point_in_ctx(pctx, c3)
        canvas.circle("Centerline", p_2d.X, p_2d.Y, det.circle_r_parent)
        off = det.label_offset_mm or (det.circle_r_parent + 3.0, det.circle_r_parent + 2.5)
        lbl_p = p_2d + bd.Vector(off[0], off[1], 0.0)
        u_dir = (lbl_p - p_2d).normalized()
        rim_p = p_2d + u_dir * det.circle_r_parent
        canvas.line("Dimensions", (rim_p.X, rim_p.Y), (lbl_p.X, lbl_p.Y))
        al = bd.Align.MAX if off[0] < 0 else bd.Align.MIN
        lx = lbl_p.X - 1.0 if off[0] < 0 else lbl_p.X + 1.0
        canvas.add_text(f"DET. {det.letter}", lx, lbl_p.Y, font_size=2.3, align=(al, bd.Align.CENTER), bold=True, tag=f"det_mark_{det.letter}")

    vsize = to_view(det.view, det.box_size)
    pw, ph = abs(vsize.X) * scale, abs(vsize.Y) * scale
    return {
        "zone": det.zone,
        "view": det.view,
        "center3": c3,
        "scale": scale,
        "ox": zdef.cx,
        "oy": zdef.cy,
        "paper_bbox": (zdef.cx - 0.5 * pw, zdef.cy - 0.5 * ph, zdef.cx + 0.5 * pw, zdef.cy + 0.5 * ph),
    }


# ---------------------------------------------------------------------------
# ISO 128 Målsætning (LinDim, DiaDim, AngDim, CenterMark, Balloons, Tables)
# ---------------------------------------------------------------------------
def _draw_arrow_head(canvas: SheetCanvas, tip: bd.Vector, direction: bd.Vector, size: float = 2.3, layer: str = "Dimensions") -> None:
    u = direction.normalized()
    n = bd.Vector(-u.Y, u.X, 0.0)
    b1 = tip - u * size + n * (0.28 * size)
    b2 = tip - u * size - n * (0.28 * size)
    canvas.fill_poly(layer, [(tip.X, tip.Y), (b1.X, b1.Y), (b2.X, b2.Y)])


def _map_point_in_ctx(ctx: dict[str, Any], p3: bd.Vector) -> bd.Vector:
    if ctx["view"] == "section":
        p2 = to_plane_2d(ctx["plane"], p3) - to_plane_2d(ctx["plane"], ctx["center3"])
    else:
        p2 = to_view(ctx["view"], p3 - ctx["center3"])
    return p2 * ctx["scale"] + bd.Vector(ctx["ox"], ctx["oy"], 0.0)


def render_lin_dim(dim: LinDim, raw_shape: bd.Shape, ctx: dict[str, Any], canvas: SheetCanvas, idx: int) -> None:
    p1_3 = resolve_anchor_3d(dim.p1, raw_shape)
    p2_3 = resolve_anchor_3d(dim.p2, raw_shape)
    q1 = _map_point_in_ctx(ctx, p1_3)
    q2 = _map_point_in_ctx(ctx, p2_3)

    bx0, by0, bx1, by1 = ctx["paper_bbox"]
    if dim.direction == "H":
        val_mm = abs(to_view(ctx["view"], p2_3 - p1_3).X) if ctx["view"] != "section" else abs(to_plane_2d(ctx["plane"], p2_3).X - to_plane_2d(ctx["plane"], p1_3).X)
        d_u = bd.Vector(1.0, 0.0, 0.0)
        d_n = bd.Vector(0.0, 1.0, 0.0)
        if dim.ref_side == "local":
            y_base = max(q1.Y, q2.Y) if dim.offset >= 0 else min(q1.Y, q2.Y)
        else:
            y_base = max(q1.Y, q2.Y, by1) if dim.offset >= 0 else min(q1.Y, q2.Y, by0)
        dim_y = y_base + dim.offset
        a1 = bd.Vector(q1.X, dim_y, 0.0)
        a2 = bd.Vector(q2.X, dim_y, 0.0)
    elif dim.direction == "V":
        val_mm = abs(to_view(ctx["view"], p2_3 - p1_3).Y) if ctx["view"] != "section" else abs(to_plane_2d(ctx["plane"], p2_3).Y - to_plane_2d(ctx["plane"], p1_3).Y)
        d_u = bd.Vector(0.0, 1.0, 0.0)
        d_n = bd.Vector(1.0, 0.0, 0.0)
        if dim.ref_side == "local":
            x_base = max(q1.X, q2.X) if dim.offset >= 0 else min(q1.X, q2.X)
        else:
            x_base = max(q1.X, q2.X, bx1) if dim.offset >= 0 else min(q1.X, q2.X, bx0)
        dim_x = x_base + dim.offset
        a1 = bd.Vector(dim_x, q1.Y, 0.0)
        a2 = bd.Vector(dim_x, q2.Y, 0.0)
    else:  # Aligned "A"
        v_raw = (p2_3 - p1_3).length
        val_mm = v_raw
        d_u = (q2 - q1).normalized()
        d_n = bd.Vector(-d_u.Y, d_u.X, 0.0)
        a1 = q1 + d_n * dim.offset
        a2 = q2 + d_n * dim.offset

    if a1.X > a2.X or (abs(a1.X - a2.X) < 1e-3 and a1.Y > a2.Y):
        a1, a2 = a2, a1
        q1, q2 = q2, q1

    # Hjælpelinjer (extension lines) med 0,8 mm luftspalte & 1,4 mm udstik
    for q, a in ((q1, a1), (q2, a2)):
        dv = a - q
        if dv.length > 1.2:
            du = dv.normalized()
            canvas.line("Dimensions", (q.X + du.X * 0.8, q.Y + du.Y * 0.8), (a.X + du.X * 1.4, a.Y + du.Y * 1.4))

    span = (a2 - a1).length
    if dim.label is not None:
        cleaned_lbl = re.sub(r"^\d+\s*[×x]\s*", "", dim.label.strip())
        first_tok = cleaned_lbl.split()[0] if cleaned_lbl else ""
        first_tok = first_tok.lstrip("ØR")
        if re.fullmatch(r"[+-]?\d+(?:,\d+)?", first_tok):
            parsed = float(first_tok.replace(",", "."))
            if abs(parsed - val_mm) > 0.05:
                raise ValueError(
                    f"QA(e) mållabel {dim.label!r} ({parsed:.3f}) matcher ikke målt værdi ({val_mm:.3f}) på {canvas.spec.code}/{dim.zone}!"
                )
    txt_str = dim.label if dim.label is not None else f"{dim.prefix}{fmt_num(val_mm)}{dim.tol_str}"
    if not dim.label and dim.prefix and not dim.prefix.endswith((" ", "×", "Ø", "R")):
        txt_str = f"{dim.prefix}{fmt_num(val_mm)}{dim.tol_str}"

    u_line = (a2 - a1).normalized() if span > 1e-4 else d_u
    n_line = bd.Vector(-u_line.Y, u_line.X, 0.0)
    rot_deg = math.degrees(math.atan2(u_line.Y, u_line.X))
    if rot_deg > 90.0 or rot_deg <= -90.0:
        rot_deg += 180.0
    if dim.direction == "V":
        rot_deg = 90.0

    # Smalt mål (< 8.5 mm i papir): sæt pile udefra + vandret/ekstern hylde med tekst helt fri af hjælpelinjer
    if span < 8.5:
        canvas.line("Dimensions", (a1.X - u_line.X * 4.5, a1.Y - u_line.Y * 4.5), (a2.X + u_line.X * 7.0, a2.Y + u_line.Y * 7.0))
        _draw_arrow_head(canvas, a1, u_line, size=2.1)
        _draw_arrow_head(canvas, a2, -u_line, size=2.1)
        if dim.direction == "V":
            side_x = -1.8 if dim.offset < 0 else 1.8
            al_x = bd.Align.MAX if dim.offset < 0 else bd.Align.MIN
            t_pos = a2 + u_line * 4.8 + bd.Vector(side_x, 0.0, 0.0)
            canvas.add_text(txt_str, t_pos.X, t_pos.Y, font_size=2.4, layer="DimLabels", align=(al_x, bd.Align.CENTER), rot_deg=0.0, tag=f"dim_{dim.zone}_{idx}", is_dim=True)
        else:
            t_pos = a2 + u_line * 6.0 + n_line * 1.6
            canvas.add_text(txt_str, t_pos.X, t_pos.Y, font_size=2.4, layer="DimLabels", align=(bd.Align.MIN, bd.Align.CENTER), rot_deg=rot_deg, tag=f"dim_{dim.zone}_{idx}", is_dim=True)
    else:
        canvas.line("Dimensions", (a1.X, a1.Y), (a2.X, a2.Y))
        _draw_arrow_head(canvas, a1, -u_line, size=2.2)
        _draw_arrow_head(canvas, a2, u_line, size=2.2)
        mid = 0.5 * (a1 + a2) + (bd.Vector(-1.8, 0.0, 0.0) if dim.direction == "V" else bd.Vector(0.0, 1.8, 0.0))
        canvas.add_text(txt_str, mid.X, mid.Y, font_size=2.5, layer="DimLabels", rot_deg=rot_deg, tag=f"dim_{dim.zone}_{idx}", is_dim=True)


def render_dia_dim(dim: DiaDim, raw_shape: bd.Shape, ctx: dict[str, Any], canvas: SheetCanvas, idx: int) -> None:
    if isinstance(dim.ax, Ax):
        pos3, _, dia = dim.ax.resolve(raw_shape)
        r = 0.5 * dia
    else:
        pos3 = bd.Vector(*dim.ax)
        r = dim.radius or 2.0
        dia = 2.0 * r

    c2 = _map_point_in_ctx(ctx, pos3)
    r_paper = r * ctx["scale"]
    ang = math.radians(dim.angle_deg)
    edge_pt = c2 + bd.Vector(math.cos(ang), math.sin(ang), 0.0) * r_paper
    elbow_pt = c2 + bd.Vector(math.cos(ang), math.sin(ang), 0.0) * (r_paper + dim.leader_len)
    shelf_pt = elbow_pt + bd.Vector(8.5 * dim.shelf_dir, 0.0, 0.0)

    canvas.line("Dimensions", (edge_pt.X, edge_pt.Y), (elbow_pt.X, elbow_pt.Y))
    canvas.line("Dimensions", (elbow_pt.X, elbow_pt.Y), (shelf_pt.X, shelf_pt.Y))
    _draw_arrow_head(canvas, edge_pt, (edge_pt - elbow_pt), size=2.1)

    if dim.label is not None:
        cleaned_lbl = re.sub(r"^\d+\s*[×x]\s*", "", dim.label.strip())
        raw_tok = cleaned_lbl.split()[0] if cleaned_lbl else ""
        tok_num = raw_tok.lstrip("ØR").split("×")[0]
        if re.fullmatch(r"[+-]?\d+(?:,\d+)?", tok_num):
            parsed = float(tok_num.replace(",", "."))
            expected_val = r if dim.is_radius else dia
            if abs(parsed - expected_val) > 0.05:
                raise ValueError(
                    f"QA(e) mållabel {dim.label!r} ({parsed:.3f}) matcher ikke målt {'R' if dim.is_radius else 'Ø'} ({expected_val:.3f}) på {canvas.spec.code}/{dim.zone}!"
                )
        txt = dim.label
    else:
        sym = "R" if dim.is_radius else "Ø"
        val = r if dim.is_radius else dia
        txt = f"{dim.prefix}{sym}{fmt_num(val)}{dim.tol_str}"

    tx = 0.5 * (elbow_pt.X + shelf_pt.X)
    canvas.add_text(txt, tx, elbow_pt.Y + 1.8, font_size=2.45, layer="DimLabels", tag=f"dia_{dim.zone}_{idx}", is_dim=True)


def render_ang_dim(dim: AngDim, raw_shape: bd.Shape, ctx: dict[str, Any], canvas: SheetCanvas, idx: int) -> None:
    p3 = resolve_anchor_3d(dim.vertex, raw_shape)
    c2 = _map_point_in_ctx(ctx, p3)
    a1 = math.radians(dim.angle1_deg)
    a2 = math.radians(dim.angle2_deg)
    r = dim.radius_mm
    steps = 18
    pts = [bd.Vector(c2.X + r * math.cos(a1 + (a2 - a1) * k / steps), c2.Y + r * math.sin(a1 + (a2 - a1) * k / steps), 0.0) for k in range(steps + 1)]
    for k in range(steps):
        canvas.line("Dimensions", (pts[k].X, pts[k].Y), (pts[k + 1].X, pts[k + 1].Y))
    # Hjælpeben
    for ang in (a1, a2):
        canvas.line("Dimensions", (c2.X + 2.0 * math.cos(ang), c2.Y + 2.0 * math.sin(ang)), (c2.X + (r + 1.5) * math.cos(ang), c2.Y + (r + 1.5) * math.sin(ang)))
    # Pile i begge ender
    _draw_arrow_head(canvas, pts[0], bd.Vector(math.sin(a1), -math.cos(a1), 0.0) * (1 if a2 > a1 else -1), size=2.0)
    if dim.label is not None:
        m_ang = re.match(r"^\s*(\d+(?:,\d+)?)\s*°?", dim.label)
        if m_ang:
            parsed_ang = float(m_ang.group(1).replace(",", "."))
            expected_ang = abs(dim.angle2_deg - dim.angle1_deg)
            if abs(parsed_ang - expected_ang) > 0.1:
                raise ValueError(
                    f"QA(e) vinkellabel {dim.label!r} ({parsed_ang:.2f}°) matcher ikke målt vinkel ({expected_ang:.2f}°) på {canvas.spec.code}/{dim.zone}!"
                )
    _draw_arrow_head(canvas, pts[-1], bd.Vector(-math.sin(a2), math.cos(a2), 0.0) * (1 if a2 > a1 else -1), size=2.0)

    amid = 0.5 * (a1 + a2)
    deg_val = abs(dim.angle2_deg - dim.angle1_deg)
    txt = dim.label or f"{fmt_num(deg_val)}°"
    canvas.add_text(txt, c2.X + (r + 3.2) * math.cos(amid), c2.Y + (r + 3.2) * math.sin(amid), font_size=2.4, layer="DimLabels", tag=f"ang_{dim.zone}_{idx}", is_dim=True)


def render_balloon(b: BalloonSpec, ctx: dict[str, Any], canvas: SheetCanvas, idx: int) -> None:
    anchor = _map_point_in_ctx(ctx, bd.Vector(*b.target_3d))
    bc = anchor + bd.Vector(b.label_offset_mm[0], b.label_offset_mm[1], 0.0)
    r_b = 3.2
    dir_v = (bc - anchor)
    if dir_v.length > r_b + 0.5:
        u = dir_v.normalized()
        rim = bc - u * r_b
        canvas.line("Dimensions", (anchor.X, anchor.Y), (rim.X, rim.Y))
        canvas.circle("Dimensions", anchor.X, anchor.Y, 0.45)
    canvas.circle("Dimensions", bc.X, bc.Y, r_b)
    canvas.add_text(b.pos, bc.X, bc.Y, font_size=2.1, bold=True, tag=f"bal_{b.zone}_{idx}_{b.pos}")


def render_table(tbl: TableCellSpec, canvas: SheetCanvas, idx: int) -> None:
    total_w = sum(tbl.col_widths)
    x0 = tbl.x
    y = tbl.y_top
    canvas.add_text(tbl.title, x0, y + 3.0, font_size=2.7, align=(bd.Align.MIN, bd.Align.CENTER), bold=True, tag=f"tbl_hdr_{idx}", check_overlap=False)
    # Header row
    canvas.rect("Frame", x0, y - tbl.row_h, x0 + total_w, y)
    cx = x0
    for c_idx, (h, cw) in enumerate(zip(tbl.headers, tbl.col_widths)):
        if c_idx > 0:
            canvas.line("Frame", (cx, y), (cx, y - tbl.row_h))
        canvas.add_text(h, cx + 1.5, y - 0.5 * tbl.row_h, font_size=tbl.font_size, align=(bd.Align.MIN, bd.Align.CENTER), bold=True, tag=f"tbl_{idx}_h_{c_idx}", check_overlap=False)
        cx += cw
    y -= tbl.row_h

    for r_idx, row in enumerate(tbl.rows):
        canvas.rect("Frame", x0, y - tbl.row_h, x0 + total_w, y)
        cx = x0
        for c_idx, (val, cw) in enumerate(zip(row, tbl.col_widths)):
            if c_idx > 0:
                canvas.line("Frame", (cx, y), (cx, y - tbl.row_h))
            canvas.add_text(val, cx + 1.5, y - 0.5 * tbl.row_h, font_size=tbl.font_size, align=(bd.Align.MIN, bd.Align.CENTER), tag=f"tbl_{idx}_r{r_idx}_c{c_idx}", check_overlap=False)
            cx += cw
        y -= tbl.row_h


# ---------------------------------------------------------------------------
# Samlet Rendering af Ét A3-Ark + SVG / DXF / PDF / PNG Eksport
# ---------------------------------------------------------------------------
def build_sheet_canvas(
    spec: SheetSpec,
    raw_shape: bd.Shape | None,
    total_sheets: int,
) -> SheetCanvas:
    canvas = SheetCanvas(spec, total_sheets)
    volume_cm3: float | None = None
    scale_label = "Ikke i skala"

    if raw_shape is not None and not spec.table_only:
        if spec.part_transform is not None:
            raw_shape = raw_shape.moved(spec.part_transform)
        try:
            volume_cm3 = raw_shape.volume / 1000.0
        except Exception:
            volume_cm3 = None

        bb = raw_shape.bounding_box()
        center3 = bb.center()
        dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z

        # Beregn fælles hovedskala for Z1, Z2, Z3
        if spec.fixed_main_scale is not None:
            main_scale = spec.fixed_main_scale
        else:
            def view_wh(v: str) -> tuple[float, float]:
                if v in ("front",):
                    return dx, dz
                if v in ("top", "bottom"):
                    return dx, dy
                return dy, dz

            w1, h1 = view_wh(spec.view_map["Z1"])
            w2, h2 = view_wh(spec.view_map["Z2"])
            w3, h3 = view_wh(spec.view_map["Z3"])
            main_scale = STANDARD_SCALES[0][0]
            for s_val, _ in STANDARD_SCALES:
                if (
                    w1 * s_val <= ZONES["Z1"].w - 12.0 and h1 * s_val <= ZONES["Z1"].h - 12.0
                    and w2 * s_val <= ZONES["Z2"].w - 12.0 and h2 * s_val <= ZONES["Z2"].h - 12.0
                    and w3 * s_val <= ZONES["Z3"].w - 12.0 and h3 * s_val <= ZONES["Z3"].h - 12.0
                ):
                    main_scale = s_val
        scale_label = dict(STANDARD_SCALES).get(main_scale, fmt_num(main_scale))

        use_hidden = spec.show_hidden
        if use_hidden is None:
            use_hidden = (spec.code != "ASM-00") and (main_scale > 0.25)

        # Z1, Z2, Z3 ortografiske projektioner
        for z_name in ("Z1", "Z2", "Z3"):
            zdef = ZONES[z_name]
            v_name = spec.view_map[z_name]
            cam, up = VIEW_CAMERAS[v_name]
            project_shape_to_2d(raw_shape, cam, up, center3, main_scale, zdef.cx, zdef.cy, canvas, show_hidden=use_hidden)
            if not spec.hide_auto_cl:
                add_auto_centerlines(raw_shape, v_name, center3, main_scale, zdef.cx, zdef.cy, canvas, cl_rmin=spec.cl_rmin)
            canvas.add_text(zdef.title, zdef.cx, zdef.y_max + 6.0, font_size=2.7, bold=True, tag=f"zhdr_{z_name}")
            v_bb = to_view(v_name, (dx, dy, dz))
            pw, ph = abs(v_bb.X) * main_scale, abs(v_bb.Y) * main_scale
            canvas.zone_contexts[z_name] = {
                "zone": z_name,
                "view": v_name,
                "center3": center3,
                "scale": main_scale,
                "ox": zdef.cx,
                "oy": zdef.cy,
                "paper_bbox": (zdef.cx - 0.5 * pw, zdef.cy - 0.5 * ph, zdef.cx + 0.5 * pw, zdef.cy + 0.5 * ph),
            }

        # Z6 Isometri (uafhængig skala i 58 x 44 mm)
        z6 = ZONES["Z6"]
        moved = raw_shape.moved(bd.Pos(-center3))
        vis_iso, _ = moved.project_to_viewport(VIEW_CAMERAS["iso"][0], viewport_up=VIEW_CAMERAS["iso"][1], look_at=(0.0, 0.0, 0.0))
        if vis_iso:
            ibb = bd.Compound(vis_iso).bounding_box()
            ic = ibb.center()
            iso_scale = min(56.0 / max(ibb.size.X, 1.0), 42.0 / max(ibb.size.Y, 1.0))
            for e in vis_iso:
                canvas.vis_edges.append(e.moved(bd.Pos(-ic)).scale(iso_scale).moved(bd.Pos(z6.cx, z6.cy, 0.0)))
        canvas.add_text(z6.title, z6.cx, z6.y_max + 6.0, font_size=2.6, bold=True, tag="zhdr_Z6")

        # Z4/Z5 Snit & Detaljer
        for sec in spec.sections:
            ctx_sec = draw_section_view(sec, raw_shape, main_scale, center3, ZONES[sec.parent_zone], spec.view_map[sec.parent_zone], canvas)
            canvas.zone_contexts[sec.zone] = ctx_sec

        for det in spec.details:
            ctx_det = draw_detail_view(det, raw_shape, center3, ZONES[det.parent_zone], canvas)
            canvas.zone_contexts[det.zone] = ctx_det

        # Målsætning & Positionsnumre
        for idx, d in enumerate(spec.dims):
            ctx = canvas.zone_contexts[d.zone]
            if isinstance(d, LinDim):
                render_lin_dim(d, raw_shape, ctx, canvas, idx)
            elif isinstance(d, DiaDim):
                render_dia_dim(d, raw_shape, ctx, canvas, idx)
            elif isinstance(d, AngDim):
                render_ang_dim(d, raw_shape, ctx, canvas, idx)
            elif isinstance(d, CenterMark):
                c3 = bd.Vector(*d.ax) if isinstance(d.ax, tuple) else d.ax.resolve(raw_shape)[0]
                c2 = _map_point_in_ctx(ctx, c3)
                ext = max(d.radius * ctx["scale"] + 1.5, 2.5)
                canvas.line("Centerline", (c2.X - ext, c2.Y), (c2.X + ext, c2.Y))
                canvas.line("Centerline", (c2.X, c2.Y - ext), (c2.X, c2.Y + ext))

        for idx, b in enumerate(spec.balloons):
            render_balloon(b, canvas.zone_contexts[b.zone], canvas, idx)

    # Ramme, Titelblok, Noter, Tabeller & Skematisk Indhold
    draw_iso_frame_and_title_block(canvas, scale_label, volume_cm3)

    for idx, tbl in enumerate(spec.tables):
        render_table(tbl, canvas, idx)

    if spec.extra_schematics is not None:
        spec.extra_schematics(canvas)

    canvas.validate_qa()
    return canvas


def export_canvas_to_files(canvas: SheetCanvas, svg_dir, dxf_dir, drawings_dir) -> tuple[Any, Any]:
    """Eksporterer SheetCanvas til 100% vektor SVG + AutoCAD DXF."""
    stem = canvas.spec.filename_stem
    svg_path = svg_dir / f"{stem}.svg"
    dxf_path = dxf_dir / f"{stem}.dxf"

    svg = bd.ExportSVG(unit=bd.Unit.MM, scale=1.0, margin=0.0)
    svg.add_layer("Frame", line_color=(0.08, 0.12, 0.18), line_weight=0.18)
    svg.add_layer("FrameFill", line_color=(0.08, 0.12, 0.18), fill_color=(0.08, 0.12, 0.18), line_weight=0.04)
    svg.add_layer("Hidden", line_color=(0.55, 0.60, 0.68), line_weight=0.12, line_type=bd.LineType.HIDDEN)
    svg.add_layer("Centerline", line_color=(0.75, 0.14, 0.14), line_weight=0.13, line_type=bd.LineType.DASHDOT)
    svg.add_layer("Hatch", line_color=(0.35, 0.40, 0.48), line_weight=0.11)
    svg.add_layer("Visible", line_color=(0.05, 0.08, 0.14), line_weight=0.32)
    svg.add_layer("Dimensions", line_color=(0.06, 0.31, 0.61), line_weight=0.14)
    svg.add_layer("DimFill", line_color=(0.06, 0.31, 0.61), fill_color=(0.06, 0.31, 0.61), line_weight=0.04)
    svg.add_layer("DimLabels", line_color=(0.06, 0.31, 0.61), fill_color=(0.06, 0.31, 0.61), line_weight=0.04)
    svg.add_layer("Labels", line_color=(0.06, 0.09, 0.16), fill_color=(0.06, 0.09, 0.16), line_weight=0.04)

    if canvas.frame_edges:
        svg.add_shape(canvas.frame_edges, layer="Frame")
    if canvas.frame_fills:
        svg.add_shape(canvas.frame_fills, layer="FrameFill")
    if canvas.hid_edges:
        svg.add_shape(canvas.hid_edges, layer="Hidden")
    if canvas.cl_edges:
        svg.add_shape(canvas.cl_edges, layer="Centerline")
    if canvas.hatch_edges:
        svg.add_shape(canvas.hatch_edges, layer="Hatch")
    if canvas.vis_edges:
        svg.add_shape(canvas.vis_edges, layer="Visible")
    if canvas.dim_edges:
        svg.add_shape(canvas.dim_edges, layer="Dimensions")
    if canvas.dim_fills:
        svg.add_shape(canvas.dim_fills, layer="DimFill")
    if canvas.dim_texts:
        svg.add_shape(canvas.dim_texts, layer="DimLabels")
    if canvas.label_texts:
        svg.add_shape(canvas.label_texts, layer="Labels")
    svg.write(str(svg_path))

    dxf = bd.ExportDXF(unit=bd.Unit.MM)
    dxf.add_layer("FRAME", color=bd.ColorIndex.BLACK, line_weight=0.25)
    dxf.add_layer("HIDDEN", color=bd.ColorIndex.GRAY, line_weight=0.13, line_type=bd.LineType.HIDDEN)
    dxf.add_layer("CENTER", color=bd.ColorIndex.RED, line_weight=0.13, line_type=bd.LineType.DASHDOT)
    dxf.add_layer("HATCH", color=bd.ColorIndex.GRAY, line_weight=0.09)
    dxf.add_layer("VISIBLE", color=bd.ColorIndex.BLACK, line_weight=0.30)
    dxf.add_layer("DIMENSIONS", color=bd.ColorIndex.BLUE, line_weight=0.18)
    if canvas.frame_edges:
        dxf.add_shape(canvas.frame_edges, layer="FRAME")
    if canvas.hid_edges:
        dxf.add_shape(canvas.hid_edges, layer="HIDDEN")
    if canvas.cl_edges:
        dxf.add_shape(canvas.cl_edges, layer="CENTER")
    if canvas.hatch_edges:
        dxf.add_shape(canvas.hatch_edges, layer="HATCH")
    if canvas.vis_edges:
        dxf.add_shape(canvas.vis_edges, layer="VISIBLE")
    if canvas.dim_edges:
        dxf.add_shape(canvas.dim_edges, layer="DIMENSIONS")
    dxf.write(str(dxf_path))

    return svg_path, dxf_path
