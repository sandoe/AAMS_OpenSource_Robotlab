# AAMS Pakke 2: Modulært Kæde-Transportbånd — 6 mm Birkekrydsfiner Laser-Edition (Rev L2, 100 % Limfri)

> **100 % limfri mekanisk samling (press-fit tap-og-slids + M3/M4 captive-nut T-slot boltlåse — INGEN trælim, fuldt adskillelig!) og 100 % kompatibel med eksisterende 3D-printede drivlinje-/bæltedele (`CONV_04`, `CONV_05`, `CONV_06`, `CONV_12`, `CONV_14`, valgfri `CONV_08`) og alt COTS-hardware (`2020 V-Slot`, `608ZZ`, `NEMA 17`, `Ø8×95 mm` aksler, `ESP32`, `TMC2209`, `LJ12A3`, `TCS34725`, `FC-03`).**
>
> **Samle- og idriftsættelsesguide (PDF):** [**samleguide_laser_cut.pdf**](samleguide_laser_cut.pdf) (AAMS-standard, 100 % limfri samling, kerf-testkam, 10-trins samling, pinout og 10-punkts FAT-tjekliste).

![600x400 mm Laser Sheet Preview](sheets/Pakke2_Laser_6mm_Birk_600x400.png)

## 1. Materiale & Laserskæringsparametre

| Parameter | Standardværdi | Bemærkning |
| :--- | :---: | :--- |
| **Materiale** | `6,0 mm` birkekrydsfiner (B/BB) | Generatoren understøtter `--thickness` |
| **Kerf-kompensation** | `0,15 mm` | Tæt press-fit tap-og-slids + captive-nut T-slot boltlåse (`--kerf`) |
| **Kerf-testkam** | `LASER_00_Kerf_Test_Comb` | `5,70 / 5,85 / 6,00 / 6,15 mm` slidser — skær og test pladetykkelse først! |
| **Skærelag (`CUT`)** | Rød `#FF0000` (DXF ACI `1`) | Gennemskæring (lukkede `LWPOLYLINE` + `CIRCLE`) |
| **Graveringslag (`ENGRAVE`)** | Blå `#0000FF` (DXF ACI `5`) | Part-ID'er, monteringsmærker & pladeramme |
| **Skole-laserskærer (`600×400 mm`)** | **1 plade** (`50` emner) | [`Pakke2_Laser_6mm_Birk_600x400.dxf`](sheets/Pakke2_Laser_6mm_Birk_600x400.dxf) / [`.svg`](sheets/Pakke2_Laser_6mm_Birk_600x400.svg) |
| **Kompakt laser (`400×300 mm` K40/xTool)** | **2 plader** (`15 + 35` emner) | [`Plade1.dxf`](sheets/Pakke2_Laser_6mm_Birk_400x300_Plade1.dxf) · [`Plade2.dxf`](sheets/Pakke2_Laser_6mm_Birk_400x300_Plade2.dxf) |

## 2. Hvad laserskæres vs. hvad 3D-printes?

### Laserskårne strukturdele (`25` unikke filer / `50` emner i `dxf/` & `svg/`)
| Gruppe | Dele | Antal | Funktion (SSOT `conveyor_params.yaml`, 100 % limfri) |
| :--- | :--- | :---: | :--- |
| **Kalibrering** | `LASER_00_Kerf_Test_Comb` | `1` | Kerf- og tykkelsestest (`5,70 / 5,85 / 6,00 / 6,15 mm`) |
| **Sidevanger** | `LASER_01_Frame_Side_L`, `LASER_02_Frame_Side_R` | `2` | `330×45 mm` vanger (`C = 240 mm`, åben `CONV_14` lomme `X = 224..263 mm` + `3,5 mm` M3 spændeskruekanal til `X = 281,5 mm`, glideplade-slots, `LASER_03`/`10`/`20`/`21`/`24` samlinger) |
| **Bæltestøtte** | `LASER_16_Belt_Glide_Deck` + `2× LASER_17_Return_Guide_Rail` | `3` | Øvre glideplade (top `Z = 107,15 mm`, bærer hele `48 mm` `CONV_06`) + returløbs-glideskinner (`Y = ±18,8 mm`, top `Z = 37,5 mm`) |
| **Leje- & spænderlåse** | `4× LASER_18_Bearing_Retainer`, `4× LASER_19_Tensioner_Cheek`, `2× LASER_20_Tensioner_EndBlock` | `10` | Boltede `608ZZ` yderring-holdeskiver (`Ø16 mm` boring + `0,5 mm` M3-skive pr. side = eksakt `7,0 mm` hulrum), C-formede `LASER_19` føringsplader (`X = 212..254 mm` fri af kæde & `LASER_24`, åben `22,4 mm` slids til `CONV_08B` & `DIN 705`) & tappet/T-slot-låst `LASER_20` (`16,00 mm` tap efter kerf, **X-akse `Ø3,4 mm`** hul til `M3×30`, `M3` T-slot lås) |
| **2020 V-Slot flanger** | `2× LASER_21_Rail_VSlot_Flange`, `4× LASER_22_Leg_VSlot_Flange`, `4× LASER_23_Leg_Table_Foot` | `10` | Vandrette tap-og-slids flanger med **Z-akse `Ø4,3 mm`** bolthuller i `Y = ±36 mm` (top/bund T-slot) samt vandrette bordfødder |
| **Motorbeslag** | `LASER_03_Motor_Mount_Plate` + `2× LASER_03_Motor_Mount_Gusset` | `3` | `NEMA 17` plade ved eksakt `Y = -73,5 mm` (`3,0 mm` akselgab) + 2× gussets med `0 mm` gab og T-slot boltlåse i både `LASER_01` og motorplade |
| **Encoder-hylde** | `LASER_24_Encoder_Shelf` | `1` | Udhængende vandret hylde (`Z = 76,6 mm`, ud til `Y = 60 mm`) med X-rettede justeringsslidser (`X = 204,2..214,2 mm` ved `Y = 45 & 55 mm`) til `FC-03` |
| **Sensorportal** | `LASER_07_Gantry_Bridge` + `2× LASER_07_Gantry_Leg` | `3` | Ben flyttet udvendigt til `|Y| = 46..52 mm` (Y-akse bolte ved `Z = 56 mm`); `TCS34725` @ `X = 110 mm` (`Ø10 mm` optisk åbning + `M2,5×12`), `LJ12A3` M12 @ `X = 135 mm` (spids ved `Z = 136 mm`, `3 mm` over puck, låst med M12 kontramøtrikker) |
| **Styreboks & låg** | `LASER_09_EBox_Bottom`, `2× Long`, `2× Short`, `4× LASER_09_VSlot_Ear`, `LASER_13_Lid` | `10` | Fingersamlet boks under `2020 V-Slot` med 4× udvendige Z-akse V-Slot monteringsører (`X = 55, 185 mm`, `Y = ±36 mm`) + låg med returløbsskinne-slots |
| **Udløbssliske** | `LASER_10_Chute_Floor` + `2× LASER_10_Chute_Cheek` | `3` | `22°` udløbssliske med forlængede kindplader boltet direkte i `LASER_01/02` (`0 mm` luftgab) |
| **Støtteben & stivere** | `2× LASER_11_Support_Leg`, `2× LASER_15_Cross_Brace` | `4` | For-/bagben @ `X = 35 / 205 mm` med åben returløbs-udskæring (`Z = 38..66 mm, |Y| <= 26 mm`), `13 mm` søjler (`LASER_22` T-slot ved `|Y| = 52 mm`) og tværstivere @ `X = 65 / 176 mm` med T-slot låse |

### Fortsat 3D-printede dele (fra [`../02_print_files/`](../02_print_files/))
1. **`CONV_04_Drive_Sprocket_12T`** (`1×`, PETG) — 12T drivkædehjul
2. **`CONV_05_Idler_Sprocket_12T`** (`1×`, PETG) — 12T medløberkædehjul
3. **`CONV_06_Chain_Link`** (`44 + 2×`, PLA/PETG) — `15 mm` kædeled (`48 mm` bred)
4. **`CONV_12_Workpiece_Puck_35mm`** (`5×`, PLA) — `Ø35×18 mm` sorterings-pucks
5. **`CONV_14_Tensioner_Slider_x2`** (`2×`, PETG) — `608ZZ` kædestrammer-slæder
*(Valgfri: **`CONV_08_Encoder_Wheel_20Slot`** (`1×`) til optisk `FC-03` lukket-sløjfe encoder.)*

## 3. Hardware & 100 % Limfri Samlingsrækkefølge

- **Standard COTS-kit:** Identisk med [`../01_bom/stykliste.md`](../01_bom/stykliste.md) (`2× 188 mm 2020 V-Slot`, `4× 608ZZ`, `2× Ø8×95 mm` aksler, `NEMA 17`, `ESP32`, `TMC2209`, `W5500`, `LM2596S`, `LJ12A3`, `TCS34725`, `FC-03`, `M4`/`M3`/`M2,5×12` skruer + møtrikker + T-møtrikker — **0 ml trælim!**).
- **Samlingsrækkefølge:**
  1. Skær først `LASER_00_Kerf_Test_Comb` og verificer tæt press-fit mod din faktiske birkekrydsfiner.
  2. Klik og bolt `LASER_16_Belt_Glide_Deck`, `2× LASER_15_Cross_Brace`, `2× LASER_21_Rail_VSlot_Flange`, `2× LASER_20_Tensioner_EndBlock` og `LASER_24_Encoder_Shelf` fast i `LASER_01`/`02` med M3 captive-nut T-slot bolte.
  3. Indsæt `2× 608ZZ` i `LASER_01`/`02` driv-lejesæder og fastlås yderringen aksialt med `4× LASER_18_Bearing_Retainer` (`2× M3` pr. side). Indsæt `2× CONV_14` (med `608ZZ`) i de udvidede lommer, monter `4× LASER_19_Tensioner_Cheek` (`2× M3` ved `X = 218 mm`) og iskru `M3×30` spændeskruen gennem `LASER_20_Tensioner_EndBlock` (`M3×16` T-slot boltlås).
  4. Klik `LASER_22`/`23` på `LASER_11_Support_Leg`, bolt rammen ned på `2× 188 mm 2020 V-Slot` (Z-akse M4 bolte i `Y = ±36 mm`), monter `LASER_03` motorbeslag (`0 mm` gab, `Y = -73,5 mm` flange) + `NEMA 17`, `LASER_07` sensorportal (udvendigt ved `|Y| = 46 mm`), `LASER_10` udløbssliske (`2× M4` direkte i vangerne) og `LASER_09`/`13` styreboks med `LASER_17` returløbsskinner.

## 4. Regenerering & Verifikation

```bash
python _generator/generate_conveyor_laser_cut.py --thickness 6.0 --kerf 0.15
python _generator/verify_laser_cut_assembly.py
```

---

## English Summary

- **What it is:** **100% Glue-Free** (press-fit tab-and-slot + captive-nut M3/M4 T-slot locks) **6.0 mm Birch Plywood Laser-Cutter Edition** of AAMS Package 2 (`300 mm`, Rev L2), 100% compatible with the 5 remaining 3D-printed drivetrain/belt parts (`CONV_04`, `CONV_05`, `CONV_06`, `CONV_12`, `CONV_14`, plus optional `CONV_08`) and all COTS hardware.
- **Ready-to-cut sheets (`kerf = 0.15 mm`, `CUT` red `#FF0000`, `ENGRAVE` blue `#0000FF`):**
  - Single **`600 × 400 mm`** school laser sheet (`50` parts, incl. `LASER_00_Kerf_Test_Comb`): [`Pakke2_Laser_6mm_Birk_600x400.dxf`](sheets/Pakke2_Laser_6mm_Birk_600x400.dxf) / [`.svg`](sheets/Pakke2_Laser_6mm_Birk_600x400.svg)
  - Compact **`400 × 300 mm`** K40/xTool sheets (`15 + 35` parts): [`Plade1`](sheets/Pakke2_Laser_6mm_Birk_400x300_Plade1.dxf) & [`Plade2`](sheets/Pakke2_Laser_6mm_Birk_400x300_Plade2.dxf)
- **Verified:** `25/25` individual DXFs & `3/3` nested sheets (`600×400` + `400×300 Plade1/2`) pass `ezdxf` audit (inner shapes first CAM ordering, 0 errors, closed `CUT` contours, 0 self-intersections, `>= 3.65 mm` min wood wall / `>= 5.0 mm` on `LASER_11` & rail bottom edge, 0 overlap) and OpenCASCADE (`build123d`) 3D assembly check against actual `CONV_03_Motor_Mount_0Support.step`, `CONV_05`, `CONV_06`, `CONV_08B`, and `CONV_14` (`0.000 mm³` unintended collision across 400+ non-mating pairs incl. `LASER_11` return chain + sag envelope, `LASER_19` wrapping idler chain/collars/`LASER_24`, `LASER_20` mortise, `CONV_03` vs `LASER_01`, and full `[-1.0, +2.5] mm` tensioner travel; `16/16` keyed joints positively engaged).
