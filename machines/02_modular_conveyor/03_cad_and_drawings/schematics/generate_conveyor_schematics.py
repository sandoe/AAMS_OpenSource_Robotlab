#!/usr/bin/env python3
"""
AAMS Open-Source Robotlab — A4-Landscape Elektrisk Ledningsplan Generator
Genererer 2 fuld-side A4-landscape (297x210 mm, 1188x840 px @ 4 px/mm) SVG-tegninger
med rigtige IEC-elektroniksymboler, genkendelige fysiske modulkort og 10-12 pt
læsbar skrift til laboratoriebænken (Pakke 2: Transportbånd Rev K1).

Køres reproducerbart i Docker via ./render_wiring_docker.sh
"""

from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1188, 840  # Eksakt A4 landscape (297 x 210 mm @ 4 px/mm)

# Farvepalet (ISO/IEC ledningsfarver + AAMS teknisk stil)
C_NAVY = "#0F294A"
C_BLUE = "#1D4ED8"
C_LIGHT = "#EFF6FF"
C_BG = "#FFFFFF"
C_CARD = "#F8FAFC"
C_BORDER = "#CBD5E1"
C_TEXT = "#0F172A"
C_MUTED = "#475569"

# Ledningsfarver (høj kontrast på hvid baggrund)
W_RED = "#DC2626"      # +12-24V / +3,3V
W_BLK = "#111827"      # 0V / GND
W_ORG = "#EA580C"      # +5,00V / SAFE_01
W_YEL = "#CA8A04"      # STEP / SCL
W_BLU = "#2563EB"      # DIR / SDA / M12 Blå
W_GRY = "#475569"      # EN (hvid/grå)
W_GRN = "#16A34A"      # FC-03 DO / Motor 1B / JOG
W_BRN = "#92400E"      # M12 Brun
W_PUR = "#7C3AED"      # GPIO 35 beskyttet signal


def svg_header(title: str, doc_id: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<defs>',
        '  <style>',
        '    text { font-family: "DejaVu Sans", Arial, sans-serif; }',
        '    .hdr-title { font-size: 19px; font-weight: 700; fill: #FFFFFF; }',
        '    .hdr-sub { font-size: 12px; fill: #DBEAFE; }',
        '    .hdr-id { font-size: 13px; font-weight: 700; fill: #FDE68A; }',
        '    .mod-title { font-size: 14px; font-weight: 700; fill: #FFFFFF; }',
        '    .mod-sub { font-size: 11px; fill: #475569; }',
        '    .pin { font-size: 12.5px; font-weight: 700; fill: #0F172A; }',
        '    .pin-sm { font-size: 11px; font-weight: 700; fill: #0F172A; }',
        '    .lbl { font-size: 12px; font-weight: 700; }',
        '    .note { font-size: 11.5px; fill: #1E293B; }',
        '    .warn { font-size: 11.5px; font-weight: 700; fill: #991B1B; }',
        '    .sym-lbl { font-size: 12px; font-weight: 700; fill: #0F294A; }',
        '  </style>',
        '</defs>',
        # Hvid baggrund + ydre teknisk ramme
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C_BG}"/>',
        f'<rect x="10" y="10" width="{W-20}" height="{H-20}" rx="6" fill="none" stroke="{C_NAVY}" stroke-width="2.5"/>',
        # Top-banner
        f'<rect x="10" y="10" width="{W-20}" height="52" rx="4" fill="{C_NAVY}"/>',
        f'<text x="26" y="34" class="hdr-title">{escape(title)}</text>',
        f'<text x="26" y="52" class="hdr-sub">{escape(subtitle)}</text>',
        f'<text x="{W-26}" y="34" text-anchor="end" class="hdr-id">{escape(doc_id)}</text>',
        f'<text x="{W-26}" y="52" text-anchor="end" class="hdr-sub">AAMS Open-Source Robotlab · Rev K2 · TMC2209 UART/StallGuard4 · 100 % Firmware-synkroniseret</text>',
    ]


def wire(pts: list[tuple[float, float]], color: str, width: float = 3.2, dashed: bool = False) -> str:
    d = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y) in enumerate(pts))
    dash = ' stroke-dasharray="7,5"' if dashed else ""
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{dash}/>'


def dot(x: float, y: float, color: str = C_TEXT, r: float = 4.5) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" stroke="#FFFFFF" stroke-width="1.2"/>'


def label_pill(x: float, y: float, text: str, fg: str, bg: str = "#FFFFFF", anchor: str = "middle") -> str:
    w = max(46, len(text) * 7.2 + 12)
    rx = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
    return (
        f'<rect x="{rx:.1f}" y="{y-12:.1f}" width="{w:.1f}" height="17" rx="3" '
        f'fill="{bg}" stroke="{fg}" stroke-width="1"/>'
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="lbl" fill="{fg}">{escape(text)}</text>'
    )


def module_box(
    x: float, y: float, w: float, h: float, title: str, subtitle: str,
    header_bg: str = C_NAVY, body_bg: str = "#FFFFFF", border: str = C_NAVY
) -> list[str]:
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{body_bg}" stroke="{border}" stroke-width="2"/>',
        f'<rect x="{x}" y="{y}" width="{w}" height="28" rx="5" fill="{header_bg}"/>',
        f'<text x="{x + w/2}" y="{y + 19}" text-anchor="middle" class="mod-title">{escape(title)}</text>',
    ]
    if subtitle:
        out.append(f'<text x="{x + w/2}" y="{y + 44}" text-anchor="middle" class="mod-sub">{escape(subtitle)}</text>')
    return out


def wago_221_415(x: float, y: float, title: str, badge: str, header_col: str, labels: list[str]) -> tuple[list[str], list[tuple[float, float]], list[tuple[float, float]]]:
    """Tegner en genkendelig 5-polet WAGO 221-415 med orange klik-greb og 5 tydelige huller."""
    w, h = 228, 198
    out = [
        # Transparent hus-ramme
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="#F8FAFC" stroke="{header_col}" stroke-width="2.5"/>',
        f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="5" fill="{header_col}"/>',
        f'<text x="{x + 10}" y="{y + 20}" class="mod-title">{escape(title)}</text>',
        f'<text x="{x + w - 10}" y="{y + 20}" text-anchor="end" font-size="11.5" font-weight="700" fill="#FEF08A">{escape(badge)}</text>',
        # Intern kobberskinne i venstre side af WAGO
        f'<rect x="{x + 12}" y="{y + 42}" width="8" height="142" rx="2" fill="#D97706" opacity="0.85"/>',
    ]
    left_pts, right_pts = [], []
    for i, lbl in enumerate(labels):
        py = y + 54 + i * 29
        # Orange WAGO klik-arm
        out.append(f'<rect x="{x + 24}" y="{py - 9}" width="22" height="18" rx="3" fill="#F97316" stroke="#9A3412" stroke-width="1.2"/>')
        out.append(f'<text x="{x + 35}" y="{py + 4}" text-anchor="middle" font-size="11" font-weight="700" fill="#FFFFFF">{i+1}</text>')
        out.append(f'<text x="{x + 54}" y="{py + 4}" class="pin">{escape(lbl)}</text>')
        left_pts.append((x, py))
        right_pts.append((x + w, py))
    return out, left_pts, right_pts


def footer_notes(notes: list[str]) -> list[str]:
    y0 = H - 108
    out = [
        f'<rect x="24" y="{y0}" width="{W-48}" height="86" rx="6" fill="#FEF2F2" stroke="#DC2626" stroke-width="1.8"/>',
        f'<rect x="24" y="{y0}" width="175" height="24" rx="4" fill="#DC2626"/>',
        f'<text x="34" y="{y0 + 16}" font-size="12" font-weight="700" fill="#FFFFFF">VIGTIGE BÆNK-REGLER</text>',
    ]
    for i, n in enumerate(notes):
        out.append(f'<text x="36" y="{y0 + 40 + i * 19}" class="note">{escape(n)}</text>')
    return out


# =============================================================================
# ARK 1: STRØMFORSYNING, WAGO 221-415, LM2596S, 100 uF, TMC2209 & NEMA 17
# =============================================================================
def build_sheet1() -> str:
    s = svg_header(
        "ARK 1: Strømforsyning, WAGO 221-415, LM2596S Buck, TMC2209 & NEMA 17",
        "AAMS-CONV-WIR-01A",
        "Pakke 2: Modulært Kæde-Transportbånd — Højspændings-/motor- og 5,00 V regulatordel (A4-skema)"
    )

    # --- 1. LAB PSU (venstre) ---
    s += module_box(28, 120, 170, 165, "Lab-PSU (SELV)", "12–24 V DC · min. 2 A", header_bg="#1E293B")
    s.append('<rect x="44" y="176" width="138" height="36" rx="4" fill="#0F172A"/>')
    s.append('<text x="113" y="200" text-anchor="middle" font-size="17" font-weight="700" fill="#4ADE80">24.0 V  2.0 A</text>')
    # Terminal-bøsninger
    s.append('<circle cx="182" cy="236" r="8" fill="#DC2626" stroke="#7F1D1D" stroke-width="2"/>')
    s.append('<text x="166" y="241" text-anchor="end" class="pin">+12–24 V</text>')
    s.append('<circle cx="182" cy="268" r="8" fill="#111827" stroke="#475569" stroke-width="2"/>')
    s.append('<text x="166" y="273" text-anchor="end" class="pin">0 V (GND)</text>')

    # --- 2. IEC SIKRING (3A) + HOVEDAFBRYDER ---
    # Sikring x=230..275, y=132
    s.append(wire([(190, 236), (212, 236), (212, 132), (226, 132)], W_RED, 3.6))
    # IEC sikringssymbol (rektangel med linje igennem)
    s.append('<rect x="226" y="121" width="46" height="22" fill="#FEF9C3" stroke="#0F294A" stroke-width="2.2"/>')
    s.append(wire([(226, 132), (272, 132)], C_NAVY, 2.0))
    s.append('<text x="249" y="113" text-anchor="middle" class="sym-lbl">3 A Sikring</text>')
    # Afbryder-symbol x=292..330, y=132
    s.append(wire([(272, 132), (294, 132)], W_RED, 3.6))
    s.append('<circle cx="294" cy="132" r="4" fill="#0F294A"/>')
    s.append('<line x1="294" y1="132" x2="328" y2="115" stroke="#0F294A" stroke-width="2.8" stroke-linecap="round"/>')
    s.append('<circle cx="330" cy="132" r="4" fill="#0F294A"/>')
    s.append('<text x="312" y="156" text-anchor="middle" class="sym-lbl">Hovedafbryder</text>')
    s.append(wire([(330, 132), (358, 132)], W_RED, 3.6))

    # --- 3. WAGO #1 (+12-24V) & WAGO #2 (0V / GND) ---
    w1_svg, w1_L, w1_R = wago_221_415(
        358, 78, "WAGO #1 (+V)", "4/5 pladser", "#B91C1C",
        ["PSU +V (via 3 A)", "LM2596S IN+", "TMC2209 VMOT", "M12 Brun (Ark 2)", "(Plads 5: Ledig)"]
    )
    w2_svg, w2_L, w2_R = wago_221_415(
        358, 305, "WAGO #2 (0 V)", "5/5 pladser", "#1E293B",
        ["PSU 0 V (GND)", "LM2596S IN-", "TMC2209 GND_MOT", "M12 Blå (Ark 2)", "ESP32 GND (Power)"]
    )
    s += w1_svg + w2_svg
    # PSU 0V til WAGO #2 plads 1
    s.append(wire([(190, 268), (235, 268), (235, 359), (358, 359)], W_BLK, 3.6))
    s.append(label_pill(275, 351, "22 AWG Sort (0 V)", W_BLK))

    # --- 4. 100 uF AFKOBLINGSKONDENSATOR (IEC polariseret symbol) ---
    # Placeret på VMOT/GND_MOT bussen mellem WAGO og TMC2209 (x=665)
    # VMOT fra WAGO #1 plads 3 (y=190) -> TMC2209 VMOT (x=760, y=132)
    s.append(wire([w1_R[2], (620, w1_R[2][1]), (620, 132), (760, 132)], W_RED, 3.6))
    # GND_MOT fra WAGO #2 plads 3 (y=417) -> op til x=636, y=162 -> TMC2209 GND_MOT (x=760, y=162)
    s.append(wire([w2_R[2], (636, w2_R[2][1]), (636, 162), (760, 162)], W_BLK, 3.6))

    # 100 uF symbol ved x=695 mellem y=132 (+VMOT) og y=162 (-GND_MOT) -> trækker ned under bussen ved x=695
    s.append(wire([(695, 132), (695, 198)], W_RED, 2.5))
    s.append(dot(695, 132, W_RED))
    # Kondensator-plader (+ rektangel øverst, fyldt sort - plade nederst)
    s.append('<rect x="679" y="198" width="32" height="7" fill="#FFFFFF" stroke="#0F294A" stroke-width="2"/>')
    s.append('<rect x="679" y="213" width="32" height="7" fill="#0F294A"/>')
    s.append('<text x="671" y="205" text-anchor="end" font-size="14" font-weight="700" fill="#DC2626">+</text>')
    s.append('<text x="671" y="222" text-anchor="end" font-size="15" font-weight="700" fill="#0F172A">−</text>')
    s.append(wire([(695, 220), (695, 236), (636, 236)], W_BLK, 2.5))
    s.append(dot(636, 236, W_BLK))
    # Boks/tekst til 100 uF
    s.append('<rect x="646" y="244" width="106" height="44" rx="4" fill="#FEF9C3" stroke="#CA8A04" stroke-width="1.4"/>')
    s.append('<text x="699" y="261" text-anchor="middle" font-size="12" font-weight="700" fill="#854D0E">100 µF Lav-ESR</text>')
    s.append('<text x="699" y="278" text-anchor="middle" font-size="11" font-weight="700" fill="#854D0E">≥35V (anb. 50V)</text>')

    # --- 5. LM2596S BUCK CONVERTER (midt-bund, x=646, y=322) ---
    s += module_box(28, 525, 250, 175, "LM2596S Buck (Zone 3)", "12–24 V → 5,00 V ± 0,05 V DC", header_bg="#0369A1", body_bg="#F0F9FF", border="#0369A1")
    # Blå trimmer-potentiometer ikon
    s.append('<rect x="196" y="582" width="24" height="24" rx="2" fill="#0284C7" stroke="#0C4A6E" stroke-width="1.5"/>')
    s.append('<circle cx="208" cy="594" r="6" fill="#FACC15" stroke="#854D0E" stroke-width="1.2"/>')
    s.append('<line x1="204" y1="594" x2="212" y2="594" stroke="#854D0E" stroke-width="1.5"/>')
    s.append('<text x="208" y="619" text-anchor="middle" font-size="10" font-weight="700" fill="#0C4A6E">Trim 5,00V</text>')
    # LM2596S pins
    s.append('<text x="40" y="592" class="pin">IN+ (12–24V)</text>')
    s.append('<text x="40" y="622" class="pin">IN− (0 V)</text>')
    s.append('<text x="266" y="655" text-anchor="end" class="pin" fill="#EA580C">OUT+ (5,00 V)</text>')
    s.append('<text x="266" y="683" text-anchor="end" class="pin-sm" fill="#475569">OUT− (internt fælles m. IN−)</text>')
    # Ledninger WAGO #1 plads 2 -> LM2596S IN+, WAGO #2 plads 2 -> LM2596S IN-
    # WAGO #1 plads 2 (y=161) går ud til højre -> ned til y=514 -> ind fra venstre til LM2596S? Endnu renere: WAGO #1 plads 2 venstre/højre!
    # Lad os lægge LM2596S i midten under WAGO'erne? Nej, venstre er ledig (y=525)! Træk pænt langs x=315 og x=332!
    s.append(wire([w1_R[1], (604, w1_R[1][1]), (604, 514), (16, 514), (16, 588), (28, 588)], W_RED, 3.0))
    s.append(wire([w2_R[1], (594, w2_R[1][1]), (594, 520), (22, 520), (22, 618), (28, 618)], W_BLK, 3.0))
    # HOV — endnu pænere: lad os placere LM2596S ved x=358, y=528 (lige under WAGO #2!) og ESP32 ved x=646, y=460!
    # Stop — lad os se: vi bygger hele layoutet rent uden krydsende kabler!
    return ""


def build_sheet1_clean() -> str:
    """Rent 4-kolonne A4-landscape layout helt uden kabel-omveje."""
    s = svg_header(
        "ARK 1: Strømforsyning, WAGO 221-415, LM2596S Buck, TMC2209 & NEMA 17",
        "AAMS-CONV-WIR-01A",
        "Pakke 2: Modulært Kæde-Transportbånd — Strøm, motor og 5,00 V forsyning (1:1 A4-skema)"
    )

    # === KOLONNE 1 (x=24..210): LAB-PSU + SIKRING/AFBRYDER ===
    s += module_box(24, 96, 178, 175, "Lab-PSU (SELV)", "12–24 V DC · min. 2 A", header_bg="#1E293B")
    s.append('<rect x="40" y="152" width="146" height="36" rx="4" fill="#0F172A"/>')
    s.append('<text x="113" y="176" text-anchor="middle" font-size="16" font-weight="700" fill="#4ADE80">24.0 V  2.0 A</text>')
    s.append('<circle cx="186" cy="214" r="7.5" fill="#DC2626" stroke="#7F1D1D" stroke-width="2"/>')
    s.append('<text x="170" y="219" text-anchor="end" class="pin">+12–24 V</text>')
    s.append('<circle cx="186" cy="248" r="7.5" fill="#111827" stroke="#475569" stroke-width="2"/>')
    s.append('<text x="170" y="253" text-anchor="end" class="pin">0 V (GND)</text>')

    # IEC 3A Sikring + Hovedafbryder i egen boks (x=24..202, y=296..412)
    s += module_box(24, 298, 178, 114, "Sikring + Afbryder", "Serie på +12–24 V", header_bg="#B45309", body_bg="#FFFBEB", border="#B45309")
    # IEC sikring
    s.append('<rect x="46" y="362" width="44" height="20" fill="#FEF08A" stroke="#0F294A" stroke-width="2"/>')
    s.append(wire([(34, 372), (102, 372)], C_NAVY, 2.0))
    s.append('<text x="68" y="398" text-anchor="middle" font-size="11" font-weight="700" fill="#0F294A">3 A</text>')
    # Afbryder
    s.append('<circle cx="122" cy="372" r="4" fill="#0F294A"/>')
    s.append('<line x1="122" y1="372" x2="156" y2="355" stroke="#0F294A" stroke-width="2.8" stroke-linecap="round"/>')
    s.append('<circle cx="160" cy="372" r="4" fill="#0F294A"/>')
    s.append(wire([(102, 372), (122, 372)], W_RED, 3.0))
    s.append(wire([(160, 372), (190, 372)], W_RED, 3.0))
    s.append('<text x="142" y="398" text-anchor="middle" font-size="11" font-weight="700" fill="#0F294A">Afbryder</text>')

    # PSU +V -> Sikring IN (x=24, y=372? Nej, toppen/venstre -> ind via x=216 -> ned til sikring)
    s.append(wire([(194, 214), (218, 214), (218, 286), (14, 286), (14, 372), (34, 372)], W_RED, 3.4))

    # === KOLONNE 2 (x=244..472): WAGO #1 (+V), WAGO #2 (0V), LM2596S BUCK ===
    w1_svg, w1_L, w1_R = wago_221_415(
        244, 78, "WAGO #1 (+V)", "4/5", "#B91C1C",
        ["PSU +V (via 3 A)", "LM2596S IN+", "TMC2209 VMOT", "M12 Brun (Ark 2)", "(Plads 5: Ledig)"]
    )
    w2_svg, w2_L, w2_R = wago_221_415(
        244, 296, "WAGO #2 (0 V)", "5/5", "#1E293B",
        ["PSU 0 V (GND)", "LM2596S IN-", "TMC2209 GND_MOT", "M12 Blå (Ark 2)", "ESP32 GND (Power)"]
    )
    s += w1_svg + w2_svg

    # Sikring OUT -> WAGO #1 plads 1
    s.append(wire([(190, 372), (222, 372), (222, w1_L[0][1]), w1_L[0]], W_RED, 3.4))
    # PSU 0V -> WAGO #2 plads 1
    s.append(wire([(194, 248), (212, 248), (212, w2_L[0][1]), w2_L[0]], W_BLK, 3.4))

    # LM2596S Buck (under WAGO #2, x=244..472, y=516..710)
    s += module_box(244, 518, 228, 194, "LM2596S Buck (Zone 3)", "12–24 V → 5,00 V ± 0,05 V", header_bg="#0369A1", body_bg="#F0F9FF", border="#0369A1")
    # Blå trimmer + gul skrue
    s.append('<rect x="336" y="570" width="24" height="24" rx="2" fill="#0284C7" stroke="#0C4A6E" stroke-width="1.5"/>')
    s.append('<circle cx="348" cy="582" r="6" fill="#FACC15" stroke="#854D0E" stroke-width="1.2"/>')
    s.append('<line x1="344" y1="582" x2="352" y2="582" stroke="#854D0E" stroke-width="1.5"/>')
    s.append('<text x="348" y="608" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0C4A6E">Trim 5,00 V</text>')
    # Pins på LM2596S
    s.append('<text x="256" y="586" class="pin">IN+</text>')
    s.append('<text x="256" y="618" class="pin">IN−</text>')
    s.append('<text x="460" y="652" text-anchor="end" class="pin" fill="#EA580C">OUT+ (5,00 V)</text>')
    s.append('<text x="460" y="678" text-anchor="end" font-size="11" font-weight="700" fill="#475569">OUT− (internt fælles m. IN−)</text>')
    s.append('<text x="358" y="700" text-anchor="middle" font-size="10" font-weight="700" fill="#991B1B">Mål 5,00 V (OUT+/OUT−) FØR ESP32!</text>')

    # WAGO #1 plads 2 -> LM2596S IN+ (ned langs x=496 og ind? Nej, ned langs venstre x=230!)
    # Vi har plads på venstre side af WAGO (x=222..244) -> endnu renere: WAGO #1 plads 2 (højre) til x=500 -> ned -> ind i LM2596S højre?
    # Nej, sæt IN+ og IN- i VENSTRE side og træk fra WAGO #1/2 venstre eller højre:
    # WAGO #1 plads 2 (w1_R[1] y=161) -> x=494 -> ned til y=506 -> hen til x=228 -> ind i LM2596S IN+ (244, 582)
    s.append(wire([w1_R[1], (492, w1_R[1][1]), (492, 502), (226, 502), (226, 582), (244, 582)], W_RED, 3.0))
    # WAGO #2 plads 2 (w2_R[1] y=379) -> x=504 -> ned til y=509 -> hen til x=234 -> ind i LM2596S IN- (244, 614)
    s.append(wire([w2_R[1], (504, w2_R[1][1]), (504, 509), (234, 509), (234, 614), (244, 614)], W_BLK, 3.0))

    # === KOLONNE 3 (x=545..880): 100 uF + TMC2209 (øverst) & ESP32 (nederst) ===
    # TMC2209 v1.2 (x=660..896, y=78..388)
    s += module_box(660, 78, 236, 310, "TMC2209 v1.2 (Zone 4)", "UART StealthChop2 · StallGuard4", header_bg="#5B21B6", body_bg="#FAF5FF", border="#5B21B6")
    # Sølv køleprofil-ikon midt i TMC2209
    s.append('<rect x="752" y="138" width="52" height="52" rx="3" fill="#CBD5E1" stroke="#475569" stroke-width="1.5"/>')
    for fx in range(758, 804, 7):
        s.append(f'<line x1="{fx}" y1="140" x2="{fx}" y2="188" stroke="#64748B" stroke-width="1.5"/>')
    s.append('<text x="778" y="206" text-anchor="middle" font-size="10.5" font-weight="700" fill="#475569">Køleprofil</text>')
    # MS1 / MS2 jumper-boks
    s.append('<rect x="750" y="216" width="136" height="44" rx="4" fill="#EDE9FE" stroke="#7C3AED" stroke-width="1.3"/>')
    s.append('<text x="818" y="234" text-anchor="middle" font-size="10.5" font-weight="700" fill="#5B21B6">MS1 = MS2 = VIO (3,3V)</text>')
    s.append('<text x="818" y="251" text-anchor="middle" font-size="10" fill="#5B21B6">→ 16× (3.200 p/omdr.)</text>')

    # TMC2209 venstre pins (VMOT, GND_MOT, VIO, GND_IO, STEP, DIR, EN)
    tmc_left = [
        ("VMOT", 136, W_RED),
        ("GND_MOT", 168, W_BLK),
        ("VIO (3,3V)", 218, W_RED),
        ("GND_IO", 246, W_BLK),
        ("STEP", 282, W_YEL),
        ("DIR", 314, W_BLU),
        ("EN (LOW)", 346, W_GRY),
    ]
    for name, py, col in tmc_left:
        s.append(dot(660, py, col, 4.2))
        s.append(f'<text x="670" y="{py+4}" class="pin">{escape(name)}</text>')

    # TMC2209 højre pins (1A, 1B, 2A, 2B)
    tmc_right = [("1A", 282, W_BLK), ("1B", 310, W_GRN), ("2A", 338, W_RED), ("2B", 366, W_BLU)]
    for name, py, col in tmc_right:
        s.append(dot(896, py, col, 4.2))
        s.append(f'<text x="886" y="{py+4}" text-anchor="end" class="pin">{escape(name)}</text>')

    # VMOT & GND_MOT fra WAGO #1/#2 plads 3 + 100 uF kondensator (boks OVER VMOT så 0 kabel-overlap!)
    s.append(wire([w1_R[2], (534, w1_R[2][1]), (534, 136), (660, 136)], W_RED, 3.6))
    s.append(wire([w2_R[2], (546, w2_R[2][1]), (546, 168), (660, 168)], W_BLK, 3.6))
    # 100 uF label-boks rent placeret OVER VMOT (y=78..122)
    s.append('<rect x="528" y="78" width="122" height="42" rx="4" fill="#FEF9C3" stroke="#CA8A04" stroke-width="1.4"/>')
    s.append('<text x="589" y="95" text-anchor="middle" font-size="11.5" font-weight="700" fill="#854D0E">100 µF Lav-ESR</text>')
    s.append('<text x="589" y="112" text-anchor="middle" font-size="10.5" font-weight="700" fill="#854D0E">≥35V (anb. 50V)</text>')
    # 100 uF polariseret kondensator på bussen ved x=588 (mellem y=136 og y=224, frit for signal-ledninger!)
    s.append(wire([(578, 136), (578, 186)], W_RED, 2.5))
    s.append(dot(578, 136, W_RED))
    s.append('<rect x="564" y="186" width="28" height="6" fill="#FFFFFF" stroke="#0F294A" stroke-width="2"/>')
    s.append('<rect x="564" y="199" width="28" height="6" fill="#0F294A"/>')
    s.append('<text x="558" y="194" text-anchor="end" font-size="13" font-weight="700" fill="#DC2626">+</text>')
    s.append('<text x="558" y="208" text-anchor="end" font-size="14" font-weight="700" fill="#0F172A">−</text>')
    s.append(wire([(578, 205), (578, 222), (546, 222)], W_BLK, 2.5))
    s.append(dot(546, 222, W_BLK))

    # ESP32 DevKit V1 (x=660..896, y=424..712)
    s += module_box(660, 424, 236, 288, "ESP32 DevKit V1 (Zone 1)", "Power + Stepper-styring (Rev K1)", header_bg="#1D4ED8", body_bg="#EFF6FF", border="#1D4ED8")
    # USB-C port nederst til højre
    s.append('<rect x="786" y="662" width="96" height="36" rx="4" fill="#1E293B" stroke="#0F172A" stroke-width="1.5"/>')
    s.append('<text x="834" y="678" text-anchor="middle" font-size="11" font-weight="700" fill="#FFFFFF">USB-C (921600)</text>')
    s.append('<text x="834" y="692" text-anchor="middle" font-size="9.5" font-weight="700" fill="#FDE047">Sluk PSU v/ USB!</text>')

    esp_pins = [
        ("3V3 (Logik)", 480, W_RED),
        ("GND (Logik)", 508, W_BLK),
        ("GPIO 25 (STEP)", 542, W_YEL),
        ("GPIO 26 (DIR)", 572, W_BLU),
        ("GPIO 27 (EN)", 602, W_GRY),
        ("VIN (5,00 V)", 648, W_ORG),
        ("GND (Power)", 680, W_BLK),
    ]
    for name, py, col in esp_pins:
        s.append(dot(660, py, col, 4.2))
        s.append(f'<text x="670" y="{py+4}" class="pin">{escape(name)}</text>')

    # LM2596S OUT+ (5,00 V) -> ESP32 VIN
    s.append(wire([(472, 648), (660, 648)], W_ORG, 3.6))
    s.append(label_pill(588, 639, "5,00 V DC (Orange)", W_ORG))
    # WAGO #2 plads 5 (y=466) -> ESP32 GND (Power) (y=680)
    s.append(wire([w2_R[4], (512, w2_R[4][1]), (512, 680), (660, 680)], W_BLK, 3.4))
    s.append(label_pill(588, 673, "Stjerne-GND (22 AWG)", W_BLK))

    # ESP32 3V3, GND, STEP(25), DIR(26), EN(27) -> TMC2209 (rene lodrette kanaler x=562..644)
    sig_routes = [
        (480, 218, 642, W_RED),   # 3V3 -> VIO
        (508, 246, 630, W_BLK),   # GND -> GND_IO
        (542, 282, 616, W_YEL),   # GP25 -> STEP
        (572, 314, 602, W_BLU),   # GP26 -> DIR
        (602, 346, 588, W_GRY),   # GP27 -> EN
    ]
    for y_from, y_to, vx, col in sig_routes:
        s.append(wire([(660, y_from), (vx, y_from), (vx, y_to), (660, y_to)], col, 2.8))
    s.append(label_pill(598, 405, "26 AWG Signaler (3,3 V)", C_NAVY, "#EFF6FF"))

    # === KOLONNE 4 (x=956..1164): NEMA 17 STEPPERMOTOR ===
    s += module_box(956, 210, 208, 250, "NEMA 17 (17HS4401)", "1,7 A · CONV_03 (PETG)", header_bg="#0F766E", body_bg="#F0FDFA", border="#0F766E")
    # Spole A og Spole B symboler inde i NEMA 17
    s.append('<rect x="1012" y="274" width="142" height="44" rx="4" fill="#FFFFFF" stroke="#0F766E" stroke-width="1.5"/>')
    s.append('<text x="1083" y="294" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0F766E">Spole A (1,5–2,5 Ω)</text>')
    s.append('<text x="1083" y="310" text-anchor="middle" font-size="10.5" fill="#475569">Sort (1A) + Grøn (1B)</text>')
    s.append('<rect x="1012" y="330" width="142" height="44" rx="4" fill="#FFFFFF" stroke="#0F766E" stroke-width="1.5"/>')
    s.append('<text x="1083" y="350" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0F766E">Spole B (1,5–2,5 Ω)</text>')
    s.append('<text x="1083" y="366" text-anchor="middle" font-size="10.5" fill="#475569">Rød (2A) + Blå (2B)</text>')
    s.append('<text x="1060" y="404" text-anchor="middle" font-size="11" font-weight="700" fill="#0F294A">JST-PH stik nedad (−Z)</text>')
    s.append('<text x="1060" y="424" text-anchor="middle" font-size="11" font-weight="700" fill="#991B1B">ALDRIG afbryd motor</text>')
    s.append('<text x="1060" y="440" text-anchor="middle" font-size="11" font-weight="700" fill="#991B1B">mens VMOT er tændt!</text>')

    for name, py, col in tmc_right:
        s.append(wire([(896, py), (956, py)], col, 3.4))
        s.append(dot(956, py, col, 4.2))
        s.append(f'<text x="966" y="{py+4}" class="pin">{escape(name)}</text>')
    s.append(label_pill(926, 260, "22 AWG", C_NAVY, "#F0FDFA"))

    # Ekstra note-boks i højre bund (under NEMA 17)
    s += module_box(956, 488, 208, 224, "Målepunkter (Før Drift)", "Multimeter-tjek", header_bg="#334155", body_bg="#F8FAFC", border="#334155")
    checks = [
        "1. Gennemgang IN− ↔ OUT−",
        "   på LM2596S (fælles 0 V).",
        "2. OUT+ / OUT− = 5,00 V",
        "   ± 0,05 V (UDEN ESP32!).",
        "3. TMC2209 UART: GPIO16/17 (1kΩ) + DIAG→GPIO14 + 10kΩ pull-up på EN",
        "   (målt pot.-skrue til GND).",
        "4. Spole A (1A/1B) & B (2A/2B)",
        "   = 1,5–2,5 Ω hver.",
    ]
    for i, line in enumerate(checks):
        s.append(f'<text x="968" y="{556 + i * 19}" font-size="11.5" fill="#0F172A">{escape(line)}</text>')

    s += footer_notes([
        "1) OBLIGATORISK: Kalibrér LM2596S til 5,00 V ± 0,05 V (målt mellem OUT+ og OUT−) FØR ESP32 tilsluttes! WAGO #1 (+V, 4/5) og WAGO #2 (0 V, 5/5) må ALDRIG blandes.",
        "2) LM2596S IN− og OUT− er internt forbundet på standardmodulet (mål gennemgang!). Der skal derfor IKKE trækkes en 6. leder til WAGO #2.",
        "3) Sluk altid hovedafbryderen (PSU fra), når USB-C tilsluttes PC, så ekstern 5 V på ESP32 VIN ikke føres baglæns i PC'ens USB-port.",
    ])

    s.append("</svg>")
    return "\n".join(s)


# =============================================================================
# ARK 2: SENSORER, GPIO 35 SCHOTTKY-BESKYTTELSE & FRONTPANEL
# =============================================================================
def build_sheet2() -> str:
    s = svg_header(
        "ARK 2: Sensorer, GPIO 35 Schottky-beskyttelse & Frontpanel (3,3 V Logik)",
        "AAMS-CONV-WIR-01B",
        "Pakke 2: Modulært Kæde-Transportbånd — M12 Induktiv, TCS34725 RGB, FC-03 Encoder & SAFE_01 (1:1 A4-skema)"
    )

    # === VENSTRE: WAGO REF + M12 SENSOR + SCHOTTKY BAT85/1N5819 + 10k PULL-UP ===
    s += module_box(24, 84, 210, 114, "Fra Ark 1 (WAGO)", "Kun til M12-forsyning", header_bg="#334155", body_bg="#F8FAFC", border="#334155")
    s.append('<text x="34" y="148" font-size="11.5" font-weight="700" fill="#B91C1C">WAGO #1 plads 4 (+12–24V)</text>')
    s.append('<text x="34" y="178" font-size="11.5" font-weight="700" fill="#0F172A">WAGO #2 plads 4 (0V/GND)</text>')
    s.append(dot(234, 144, W_BRN, 4.2))
    s.append(dot(234, 174, W_BLU, 4.2))

    # M12 Induktiv Sensor (x=24..234, y=236..440)
    s += module_box(24, 236, 210, 200, "M12 LJ12A3-4-Z/BX", "Induktiv NPN NO · X = 135 mm", header_bg="#0F294A", body_bg="#F8FAFC", border="#0F294A")
    # Sensor-ikon (gevind + orange spids + rød LED)
    s.append('<rect x="44" y="294" width="84" height="24" rx="3" fill="#94A3B8" stroke="#334155" stroke-width="1.5"/>')
    s.append('<rect x="128" y="296" width="14" height="20" rx="2" fill="#F97316" stroke="#9A3412" stroke-width="1.3"/>')
    s.append('<circle cx="54" cy="306" r="4.5" fill="#EF4444" stroke="#7F1D1D" stroke-width="1"/>')
    s.append('<text x="150" y="310" font-size="11" font-weight="700" fill="#475569">1,5–2,0 mm</text>')
    s.append('<text x="222" y="352" text-anchor="end" class="pin" fill="#92400E">BRUN (+12–24 V)</text>')
    s.append('<text x="222" y="384" text-anchor="end" class="pin" fill="#2563EB">BLÅ (0 V / GND)</text>')
    s.append('<text x="222" y="416" text-anchor="end" class="pin">SORT (NPN OUT)</text>')
    s.append(dot(234, 348, W_BRN, 4.2))
    s.append(dot(234, 380, W_BLU, 4.2))
    s.append(dot(234, 412, W_BLK, 4.2))

    # Forbind WAGO -> M12 Brun & Blå
    s.append(wire([(234, 144), (272, 144), (272, 348), (234, 348)], W_BRN, 3.2))
    s.append(wire([(234, 174), (258, 174), (258, 380), (234, 380)], W_BLU, 3.2))

    # === BESKYTTELSESKREDSLØB (x=290..495, y=236..480) ===
    s.append('<rect x="288" y="236" width="212" height="248" rx="6" fill="#FFFBEB" stroke="#D97706" stroke-width="2" stroke-dasharray="6,4"/>')
    s.append('<text x="394" y="258" text-anchor="middle" font-size="13" font-weight="700" fill="#92400E">GPIO 35 Beskyttelse</text>')
    s.append('<text x="394" y="275" text-anchor="middle" font-size="11" fill="#92400E">Schottky BAT85/1N5819 + 10 kΩ</text>')

    # Linje fra M12 SORT (234, 412) -> Katode (x=330, y=412)
    s.append(wire([(234, 412), (332, 412)], W_BLK, 3.2))
    # Schottky-diode symbol (Katode-streg ved x=332 med S-kroge, trekant peger mod VENSTRE fra x=364 til x=332!)
    s.append('<path d="M 326 396 L 332 396 L 332 428 L 338 428" fill="none" stroke="#0F294A" stroke-width="3"/>')
    s.append('<polygon points="364,398 364,426 332,412" fill="#DBEAFE" stroke="#0F294A" stroke-width="2.2"/>')
    s.append('<text x="348" y="388" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0F294A">BAT85 / 1N5819</text>')
    s.append('<text x="328" y="446" text-anchor="middle" font-size="10.5" font-weight="700" fill="#DC2626">Katode</text>')
    s.append('<text x="372" y="446" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0F766E">Anode</text>')

    # Anode (364, 412) -> Knudepunkt (424, 412) -> ned til y=444 -> ESP32 GPIO 35 (526, 444) (ingen overlap m. GPIO 22!)
    s.append(wire([(364, 412), (488, 412), (488, 444), (526, 444)], W_PUR, 3.2))
    s.append(dot(424, 412, C_NAVY, 5.0))

    # 10 kOhm IEC pull-up modstand fra knudepunkt (424, 412) op til 3V3 (y=298)
    s.append(wire([(424, 412), (424, 370)], C_NAVY, 2.5))
    s.append('<rect x="413" y="324" width="22" height="46" fill="#FEF3C7" stroke="#0F294A" stroke-width="2"/>')
    s.append('<text x="442" y="346" font-size="12" font-weight="700" fill="#0F294A">10 kΩ</text>')
    s.append('<text x="442" y="362" font-size="10.5" fill="#475569">Pull-up</text>')
    # Top af 10k -> 3V3 på ESP32 (y=298)
    s.append(wire([(424, 324), (424, 298), (526, 298)], W_RED, 3.0))
    s.append(label_pill(474, 290, "+3,3 V", W_RED))
    s.append('<text x="394" y="472" text-anchor="middle" font-size="11" font-weight="700" fill="#0F294A">Ej metal: 3,30 V | Metal: &lt; 0,55 V</text>')

    # Valgfri W5500 & Status-LED info-boks (venstre bund, x=24..498, y=506..710)
    s += module_box(24, 506, 476, 204, "Valgfri W5500 Ethernet (Zone 2) & Status-LED", "Klargjort i firmware til 3. semester Industri-LAN", header_bg="#475569", body_bg="#F8FAFC", border="#475569")
    w5500_lines = [
        "• W5500 VCC / GND  →  ESP32 3V3 / GND (kun 3,3 V logik)",
        "• W5500 SCLK / MISO / MOSI  →  ESP32 GPIO 18 / 19 / 23 (VSPI)",
        "• W5500 CS (SCS) / RST  →  ESP32 GPIO 5 / GPIO 4 (INT er fri)",
        "• Onboard Status-LED på ESP32: GPIO 2 (lyser fast HIGH når firmware kører)",
        "• Bemærk: GPIO 34 og GPIO 35 er Input-Only UDEN intern pull-up!",
        "• SAFE_01 (GPIO 33) og JOG (GPIO 32) bruger intern INPUT_PULLUP.",
    ]
    for i, line in enumerate(w5500_lines):
        s.append(f'<text x="38" y="{572 + i * 22}" font-size="12" fill="#0F172A">{escape(line)}</text>')

    # === MIDTE: ESP32 DEVKIT V1 (x=526..782, y=140..660) ===
    s += module_box(526, 140, 256, 540, "ESP32 DevKit V1 (Zone 1)", "3,3 V Logik · Firmware Rev K2 (200 Hz)", header_bg="#1D4ED8", body_bg="#EFF6FF", border="#1D4ED8")
    # ESP32 chip-ikon midt i kortet
    s.append('<rect x="612" y="200" width="84" height="68" rx="4" fill="#334155" stroke="#0F172A" stroke-width="2"/>')
    s.append('<text x="654" y="232" text-anchor="middle" font-size="11.5" font-weight="700" fill="#E2E8F0">ESP-WROOM</text>')
    s.append('<text x="654" y="248" text-anchor="middle" font-size="11" fill="#94A3B8">32D</text>')

    # Venstre pins på ESP32 (til GPIO 35 beskyttelse — forskudt fra højre side så 0 overlap!)
    s.append(dot(526, 298, W_RED, 4.5))
    s.append('<text x="538" y="302" class="pin">3V3 (til 10 kΩ)</text>')
    s.append(dot(526, 444, W_PUR, 4.5))
    s.append('<text x="538" y="448" class="pin" fill="#7C3AED">GPIO 35 (M12 IN)</text>')
    s.append('<text x="538" y="466" font-size="10.5" fill="#475569">Input-only · ej pull-up</text>')

    # Højre pins på ESP32 (til 3,3 V sensorer & frontpanel — god vertikal luft mellem alle busser!)
    esp_right = [
        ("3V3 (Logik-bus)", 298, W_RED),
        ("GND (Logik-bus)", 328, W_BLK),
        ("GPIO 21 (I2C SDA)", 356, W_BLU),
        ("GPIO 22 (I2C SCL)", 384, W_YEL),
        ("GPIO 34 (FC-03 DO)", 492, W_GRN),
        ("GPIO 33 (SAFE_01 NC)", 562, W_ORG),
        ("GPIO 32 (JOG NO)", 624, W_GRN),
    ]
    for name, py, col in esp_right:
        s.append(dot(782, py, col, 4.5))
        s.append(f'<text x="770" y="{py+4}" text-anchor="end" class="pin">{escape(name)}</text>')

    # Lodrette 3V3- og GND-fordelingsskinner (x=814 = 3V3, x=834 = GND til y=656!)
    s.append(wire([(782, 298), (814, 298)], W_RED, 3.2))
    s.append(wire([(814, 138), (814, 404)], W_RED, 3.2))
    s.append(dot(814, 298, W_RED, 4.8))

    s.append(wire([(782, 328), (834, 328)], W_BLK, 3.2))
    s.append(wire([(834, 166), (834, 656)], W_BLK, 3.2))
    s.append(dot(834, 328, W_BLK, 4.8))

    # === HØJRE KOLONNE (x=896..1164): TCS34725, FC-03, SAFE_01 + JOG ===
    # 1. TCS34725 RGB (x=896..1164, y=84..272)
    s += module_box(896, 84, 268, 186, "TCS34725 RGB (I2C 0x29)", "Farvesensor · CONV_07 · X = 110 mm", header_bg="#7E22CE", body_bg="#FAF5FF", border="#7E22CE")
    # RGB sensor + LED ikon
    s.append('<rect x="1096" y="146" width="46" height="46" rx="4" fill="#581C87" stroke="#3B0764" stroke-width="1.5"/>')
    s.append('<circle cx="1119" cy="169" r="10" fill="#FEF08A" stroke="#CA8A04" stroke-width="1.5"/>')
    s.append('<text x="1119" y="208" text-anchor="middle" font-size="10" font-weight="700" fill="#581C87">Hvid LED</text>')
    rgb_pins = [("VIN (3,3 V)", 138, W_RED), ("GND", 166, W_BLK), ("SDA (I2C)", 198, W_BLU), ("SCL (I2C)", 230, W_YEL)]
    for name, py, col in rgb_pins:
        s.append(dot(896, py, col, 4.2))
        s.append(f'<text x="908" y="{py+4}" class="pin">{escape(name)}</text>')
    # Ledninger til TCS34725 (helt fri af FC-03 3V3/GND!)
    s.append(wire([(814, 138), (896, 138)], W_RED, 3.0))
    s.append(wire([(834, 166), (896, 166)], W_BLK, 3.0))
    s.append(wire([(782, 356), (854, 356), (854, 198), (896, 198)], W_BLU, 3.0))
    s.append(wire([(782, 384), (868, 384), (868, 230), (896, 230)], W_YEL, 3.0))

    # 2. FC-03 Optisk Gaffel-Encoder (x=896..1164, y=312..490)
    s += module_box(896, 312, 268, 178, "FC-03 Optisk Encoder", "20-slids skive · CONV_08 · 9,00 mm/slids", header_bg="#0F766E", body_bg="#F0FDFA", border="#0F766E")
    # U-gaffel ikon
    s.append('<path d="M 1096 376 L 1096 428 L 1146 428 L 1146 376 L 1132 376 L 1132 412 L 1110 412 L 1110 376 Z" fill="#1E293B"/>')
    s.append('<text x="1121" y="446" text-anchor="middle" font-size="10" font-weight="700" fill="#0F766E">Opto-gaffel</text>')
    s.append('<text x="908" y="408" class="pin" fill="#DC2626">VCC (KUN 3,3 V!)</text>')
    s.append('<text x="908" y="434" class="pin">GND</text>')
    s.append('<text x="908" y="460" class="pin" fill="#16A34A">DO (RISING IRQ)</text>')
    s.append('<text x="1030" y="481" text-anchor="middle" font-size="11" font-weight="700" fill="#991B1B">ALDRIG 5 V på FC-03!</text>')
    s.append(dot(896, 404, W_RED, 4.2))
    s.append(dot(896, 430, W_BLK, 4.2))
    s.append(dot(896, 456, W_GRN, 4.2))
    # Ledninger til FC-03 (20 px under SCL y=384 — 0 risiko for forveksling!)
    s.append(wire([(814, 404), (896, 404)], W_RED, 3.0))
    s.append(dot(814, 404, W_RED, 4.2))
    s.append(wire([(834, 430), (896, 430)], W_BLK, 3.0))
    s.append(dot(834, 430, W_BLK, 4.2))
    s.append(wire([(782, 492), (868, 492), (868, 456), (896, 456)], W_GRN, 3.0))

    # 3. SAFE_01 NC-Stop & Manuel Jog NO (x=896..1164, y=508..710)
    s += module_box(896, 508, 268, 202, "SAFE_01 NC + Manuel Jog", "Frontpanel · Firmwarebaseret NC-stop", header_bg="#B91C1C", body_bg="#FEF2F2", border="#B91C1C")
    # SAFE_01 NC-kontaktsymbol forbundet direkte til terminalerne (x=896, y=562 og y=594)!
    s.append('<text x="908" y="576" class="pin" fill="#991B1B">SAFE_01</text>')
    s.append(wire([(896, 562), (1016, 562), (1016, 580), (1032, 580)], W_ORG, 2.2))
    s.append(wire([(896, 594), (1088, 594), (1088, 580), (1076, 580)], W_BLK, 2.2))
    s.append('<circle cx="1032" cy="580" r="3.5" fill="#0F294A"/>')
    s.append('<circle cx="1076" cy="580" r="3.5" fill="#0F294A"/>')
    s.append('<line x1="1032" y1="580" x2="1076" y2="580" stroke="#0F294A" stroke-width="2.5"/>')
    s.append('<line x1="1072" y1="574" x2="1072" y2="588" stroke="#0F294A" stroke-width="2.2"/>')
    s.append('<line x1="1054" y1="565" x2="1054" y2="580" stroke="#DC2626" stroke-width="2" stroke-dasharray="3,2"/>')
    s.append('<path d="M 1044 565 A 10 8 0 0 1 1064 565 Z" fill="#DC2626"/>')
    s.append('<text x="1126" y="584" text-anchor="middle" font-size="11.5" font-weight="700" fill="#991B1B">NC</text>')

    # JOG NO-kontaktsymbol forbundet direkte til terminalerne (x=896, y=624 og y=656)!
    s.append('<text x="908" y="644" class="pin" fill="#166534">JOG / Reset</text>')
    s.append(wire([(896, 624), (1016, 624), (1016, 646), (1032, 646)], W_GRN, 2.2))
    s.append(wire([(896, 656), (1088, 656), (1088, 646), (1076, 646)], W_BLK, 2.2))
    s.append('<circle cx="1032" cy="646" r="3.5" fill="#0F294A"/>')
    s.append('<circle cx="1076" cy="646" r="3.5" fill="#0F294A"/>')
    s.append('<line x1="1032" y1="646" x2="1072" y2="632" stroke="#0F294A" stroke-width="2.5"/>')
    s.append('<rect x="1044" y="622" width="18" height="7" rx="2" fill="#16A34A"/>')
    s.append('<text x="1126" y="650" text-anchor="middle" font-size="11.5" font-weight="700" fill="#166534">NO</text>')
    s.append('<text x="1030" y="697" text-anchor="middle" font-size="10" font-weight="700" fill="#991B1B">Ej ISO 13849 fail-safe (VMOT forsynet)</text>')

    # Ledninger til SAFE_01 & JOG (GND-skinne går nu helt ned til y=656 med knudepunkt!)
    s.append(dot(896, 562, W_ORG, 4.2))
    s.append(dot(896, 594, W_BLK, 4.2))
    s.append(dot(896, 624, W_GRN, 4.2))
    s.append(dot(896, 656, W_BLK, 4.2))
    s.append(wire([(782, 562), (896, 562)], W_ORG, 3.0))
    s.append(wire([(834, 594), (896, 594)], W_BLK, 3.0))
    s.append(dot(834, 594, W_BLK, 4.2))
    s.append(wire([(782, 624), (896, 624)], W_GRN, 3.0))
    s.append(wire([(834, 656), (896, 656)], W_BLK, 3.0))
    s.append(dot(834, 656, W_BLK, 4.2))

    s += footer_notes([
        "1) ALLE 3,3 V-sensorer (TCS34725, FC-03) og 10 kΩ pull-up forsynes fra ESP32 3V3 / GND. Tilslut ALDRIG 5 V til FC-03, da DO ellers kan overstige 3,6 V på GPIO 34.",
        "2) MÅL GPIO 35 FØR OPSTART: Uden metal = 3,30 V; med kulstofstål-puck (1,5–2,0 mm spalte) = under 0,55 V (Schottky BAT85/1N5819 katode-streg mod M12 Sort).",
        "3) SAFE_01 (GPIO 33) er et firmwarebaseret NC-stop (åben kreds → STATE_ESTOP, EN=HIGH). Slut NC-kreds, slip JOG, hold derefter JOG i 2 s (eller send 'R') for reset.",
    ])

    s.append("</svg>")
    return "\n".join(s)


def main() -> None:
    out_dir = Path("/work") if Path("/work").exists() else Path(__file__).resolve().parent
    (out_dir / "conveyor_a4_sheet1_power_motor.svg").write_text(build_sheet1_clean(), encoding="utf-8")
    (out_dir / "conveyor_a4_sheet2_sensors_io.svg").write_text(build_sheet2(), encoding="utf-8")
    print("Genererede A4-landscape skemaer:")
    print("  -", out_dir / "conveyor_a4_sheet1_power_motor.svg")
    print("  -", out_dir / "conveyor_a4_sheet2_sensors_io.svg")


if __name__ == "__main__":
    main()
