# Rev N – slicerens estimater for MK4

PrusaSlicer 2.9.6, normal tilstand. Før-kolonnen viser den historiske sammenligning fra før Rev N. For metalstiftpladerne 4A og 4B er udgangspunktet BGCODE lige før kantændringen. Efter-tallene kommer fra de nye filer. Sammenlign batch A og B under ét, da antallet af led på pladerne er ændret.

| Plade | Før | Rev N |
|---|---:|---:|
| Pakke2_Nylon175_HD_Plade3A_31x_HD_Kaedeled_Batch1_PETG | 5h 41m 54s / 88,20 g | 7h 6m 13s / 111,68 g |
| Pakke2_Nylon175_HD_Plade3B_15x_HD_Kaedeled_Batch2_PETG | 5h 13m 8s / 80,86 g | 3h 25m 49s / 54,01 g |
| Pakke2_Nylon175_HD_Testplade_2x_HD_Kaedeled_PETG | 29m 24s / 7,41 g | 41m 24s / 12,33 g |
| Pakke2_Nylon175_Plade4A_31x_Kaedeled_Batch1_PETG | 5h 12m 14s / 83,22 g | 6h 2m 55s / 97,25 g |
| Pakke2_Nylon175_Plade4B_15x_Kaedeled_Batch2_PETG | 4h 0m 15s / 64,03 g | 2h 55m 21s / 47,00 g |
| Pakke2_Nylon175_Testplade_2x_Kaedeled_PETG | 25m 15s / 6,46 g | 37m 22s / 11,39 g |
| Pakke2_0Support_PladeB_Motor_Sliske_Ben_Strammer_Encoder_PETG | — | 8h 47m 17s / 163,59 g |
| Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG | 6h 18m 32s / 120,90 g | 6h 18m 58s / 120,89 g |
| Pakke2_0Support_RevN_Pasningstest_PETG | — | 1h 55m 39s / 36,63 g |
| Pakke2_2x_2020_Profil_188mm_PETG | 6h 54m 54s / 81,64 g | 6h 54m 25s / 81,77 g |
| Pakke2_RammeSider_Hoejre_0Support_PETG | 2h 40m 23s / 58,77 g | 2h 41m 22s / 59,25 g |
| Pakke2_RammeSider_Venstre_0Support_PETG | 2h 34m 58s / 57,35 g | 2h 36m 17s / 57,68 g |
| Pakke2_Split_Kaedehjul_3del_0Support_PETG | 3h 56m 7s / 75,59 g | 3h 56m 12s / 75,57 g |
| Pakke2_Testplade0_Tolerance_og_Akselslip_250x210 | 1h 3m 39s / 16,32 g | 1h 3m 24s / 16,27 g |
| Pakke2_Plade4A_26x_Kaedeled_Batch1 | 5h 39m 6s / 88,18 g | 5h 36m 14s / 87,55 g |
| Pakke2_Plade4B_20x_Kaedeled_Batch2 | 4h 21m 11s / 67,84 g | 4h 18m 56s / 67,36 g |
| Pakke2_Motorhus_1del_0Support_PETG (nu reservedel) | 1h 55m 15s / 36,78 g | indgår i standardplade B |

## To produktionsplader med 46 led (44 monterede og to i reserve)

- HD Nylon175 bruger 10 t 32 min 2 s og 165,69 g.
- Standard Nylon175 bruger 8 t 58 min 16 s og 144,25 g.
- Standard med metalstift bruger 9 t 55 min 10 s og 154,91 g.

Testplader er udeladt af summerne. Den samlede standardplade B sparer én printstart. Motorhuset får samme 25 % gyroid som resten af plade B. Den separate reservedelsplade bruger 15 % adaptive cubic. Estimaterne omfatter maskintid og udelader operatørtid mellem print.
