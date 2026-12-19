# Package 1 drawing and Prusa plate repair verification

Run with the user-specified Python venv. Drawing dependencies: numpy, matplotlib,
trimesh, PyYAML, pypdf, Pillow; command-line latexmk, pdflatex, pdftoppm.
3MF verification (Rev J) uses xml.etree and needs no lxml.

## Drawings

`rebuild_drawings.py` generates parallel front/top/isometric views from the 27
package STL exports, grouped by `robot_params.yaml`, plus an exploded parts
layout (NTS). Existing dimensioned vector drawings are retained. The corrected
image path is relative to the TeX source directory. Compile using latexmk,
an explicit extra pdflatex pass, then latexmk convergence before copying PDFs.
The combined PDF is assembled from those converged individual sheets.

All 7 pages are landscape A4 (841.89 x 595.276 PDF points). Pixel counts below
use pdftoppm at 100 dpi, grayscale < 128. Each separate sheet has the same count
as its corresponding page in the combined PDF. All seven rendered sheets were
visually inspected in a contact sheet, with the base sheet also inspected at
full rendered size. Frames and content are inside the page.

| Page | Sheet | Dark pixels |
|---|---|---:|
| 1 | AAMS-BSS-ASM-00_Assembly.pdf | 160970 |
| 2 | AAMS-BSS-PART-01_Base.pdf | 68540 |
| 3 | AAMS-BSS-PART-02_Shoulder_Tower.pdf | 61515 |
| 4 | AAMS-BSS-PART-03_Upper_Arm.pdf | 81494 |
| 5 | AAMS-BSS-PART-04_Forearm_Link.pdf | 81671 |
| 6 | AAMS-BSS-PART-05_Rinnegan_Joints.pdf | 81213 |
| 7 | AAMS-BSS-PART-06_Gripper.pdf | 96970 |

## Prusa plates

All five archives pass ZIP CRC checks and reload with trimesh. Edge counts
are computed per mesh after merging coincident vertices, using edge incidence
(1 = open, >2 = non-manifold); every mesh is watertight. Bounds include 3MF
build transforms and fit X=0..250, Y=0..210, Z=0..220 mm.

Both `Metadata/PrusaSlicer_config.ini` and native `Metadata/Slic3r_PE.config`
are embedded. The latter follows Package 2's semicolon-prefixed format.
Settings: MK4, 0.4 mm nozzle, 0.20 mm layers, PETG, 240/245 C first/other
layers, 80 C bed, 4 perimeters, 25% gyroid, snug (support_material_style = snug), whole-plate
support. Existing plate geometry and placement are unchanged. Plate 1 retains
its legacy PLA filename but now embeds PETG as requested. This is archive and
mesh validation; PrusaSlicer GUI loading or physical printing was not tested.

| Plate | Objects | Triangles | Size X x Y x Z (mm) | Open / non-manifold edges |
|---|---:|---:|---|---|
| Pakke1_Plade1_Base_og_Daeksler_PETG.3mf (omdøbt) | 4 | 111518 | 208.3336 x 175.9998 x 79.0000 | 0 / 0 |
| Pakke1_Plade2_Taarn_Overarm_og_MB2_PETG.3mf | 9 | 242520 | 205.5000 x 183.4997 x 46.0000 | 0 / 0 |
| Pakke1_Plade3_Underarm_Rinnegan_Haandled_og_Griber.3mf | 9 | 177092 | 205.7027 x 121.9989 x 41.0000 | 0 / 0 |
| Pakke1_Plade4_4DOF_Mimic_Master_Robot.3mf | 5 | 41710 | 125.1997 x 74.4268 x 64.3294 | 0 / 0 |
| Pakke1_Testplade0_Tolerance_Lejer_og_Bajonet.3mf | 4 | 54776 | 114.6500 x 30.0000 x 41.0000 | 0 / 0 |

Exact bounds and counts are saved in `prusa_verification.json` and `drawing_verification.json`.

## Rev J (manuelle ændringer – status)
- Plade-geometri/gap ændret (PLATE_GAP_MM = 10, Round 2); tabellen ovenfor er historisk, aktuelle tal står i `prusa_verification.json`.
- Plader indeholder nu support-krav (snug, hele pladen, 46°) - se `02_print_files/README.md`.
- Hvis `audit_pakke1_fasteners_report.txt` viser "ÅBEN POST", er det ikke-omdesignede dele med vægge < 1,60 mm.
