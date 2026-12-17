# Rev N · Verifikation af printfiler

Kontrol den 17. december 2026 med CAD-venv, Build123d, OCCT og PrusaSlicer 2.9.6. Maskinmappen vises som usporet i det lokale Git-checkout. Kontrollen gælder filerne på disken.

## Printplader

Alle 16 MK4-plader blev slicet med `prusa-slicer --export-gcode --binary-gcode`. Hver kørsel sluttede med exitkode 0 uden advarsler i CLI-loggen. Projektprofilen er MK4IS, PETG, dyse 0,4 mm, lag og første lag 0,20 mm, support slået fra. BGCODE ligger i `bgcode/` ved siden af den tilhørende 3MF. Sidste kolonne er de første 16 hextegn af den aktuelle BGCODE-fils SHA-256.

Afstand er mindste afstand i mm mellem de konvekse omrids af modellernes kontaktflader ved Z = 0 før brim. Alle plader har plads til to gange brim-bredden. På begge udgaver af standardplade B er den mindste afstand mellem modellernes omsluttende rektangler 7,0 mm på Prusa og Bambu/Orca og 4,0 mm på Creality. Metalstiftpladerne 4A og 4B har et særskilt Creality-layout med 1,5 mm brim. Kontrollen af de 48 3MF-filer dækker inputmodeller, antal, Z = 0, byggeområde og plads til brim. De generiske projekter er geometrisk kontrolleret. Vælg den lokale printerprofil i den pågældende slicer.

| MK4-projekt | Antal | Afstand | BGCODE SHA-256 |
|---|---:|---:|---|
| [Pakke2_Nylon175_HD_Plade3A_31x_HD_Kaedeled_Batch1_PETG](../02_print_files/prusa/nylon_175_belt/Pakke2_Nylon175_HD_Plade3A_31x_HD_Kaedeled_Batch1_PETG.3mf) | 31 | 4,8000 | 9cec72107ab64d24 |
| [Pakke2_Nylon175_HD_Plade3B_15x_HD_Kaedeled_Batch2_PETG](../02_print_files/prusa/nylon_175_belt/Pakke2_Nylon175_HD_Plade3B_15x_HD_Kaedeled_Batch2_PETG.3mf) | 15 | 4,8000 | f77fe8870936f985 |
| [Pakke2_Nylon175_HD_Testplade_2x_HD_Kaedeled_PETG](../02_print_files/prusa/nylon_175_belt/Pakke2_Nylon175_HD_Testplade_2x_HD_Kaedeled_PETG.3mf) | 3 | 12,2000 | e885ed6db0676938 |
| [Pakke2_Nylon175_Plade4A_31x_Kaedeled_Batch1_PETG](../02_print_files/prusa/nylon_175_belt/Pakke2_Nylon175_Plade4A_31x_Kaedeled_Batch1_PETG.3mf) | 31 | 4,8000 | 8c692588612bb527 |
| [Pakke2_Nylon175_Plade4B_15x_Kaedeled_Batch2_PETG](../02_print_files/prusa/nylon_175_belt/Pakke2_Nylon175_Plade4B_15x_Kaedeled_Batch2_PETG.3mf) | 15 | 4,8000 | 567f60daf013916f |
| [Pakke2_Nylon175_Testplade_2x_Kaedeled_PETG](../02_print_files/prusa/nylon_175_belt/Pakke2_Nylon175_Testplade_2x_Kaedeled_PETG.3mf) | 3 | 12,6000 | be8f83b0dd0a75ca |
| [Pakke2_0Support_PladeB_Motor_Sliske_Ben_Strammer_Encoder_PETG](../02_print_files/prusa/standard/Pakke2_0Support_PladeB_Motor_Sliske_Ben_Strammer_Encoder_PETG.3mf) | 18 | 7,2055 | f0d4577d9da0d584 |
| [Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG](../02_print_files/prusa/standard/Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG.3mf) | 17 | 7,2055 | f497277114c5a758 |
| [Pakke2_0Support_RevN_Pasningstest_PETG](../02_print_files/prusa/standard/Pakke2_0Support_RevN_Pasningstest_PETG.3mf) | 4 | 10,0000 | 11ae282fac905495 |
| [Pakke2_2x_2020_Profil_188mm_PETG](../02_print_files/prusa/standard/Pakke2_2x_2020_Profil_188mm_PETG.3mf) | 2 | 16,0000 | 481e9c3df244ceea |
| [Pakke2_RammeSider_Hoejre_0Support_PETG](../02_print_files/prusa/standard/Pakke2_RammeSider_Hoejre_0Support_PETG.3mf) | 14 | 8,2440 | 22164b133231e2be |
| [Pakke2_RammeSider_Venstre_0Support_PETG](../02_print_files/prusa/standard/Pakke2_RammeSider_Venstre_0Support_PETG.3mf) | 11 | 9,8403 | 280f10ed727dd4e0 |
| [Pakke2_Split_Kaedehjul_3del_0Support_PETG](../02_print_files/prusa/standard/Pakke2_Split_Kaedehjul_3del_0Support_PETG.3mf) | 12 | 10,6000 | f862e5f63d170678 |
| [Pakke2_Testplade0_Tolerance_og_Akselslip_250x210](../02_print_files/prusa/standard/Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf) | 7 | 12,8000 | f113cd597b4cb507 |
| [Pakke2_Plade4A_26x_Kaedeled_Batch1](../02_print_files/prusa/standard/Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf) | 26 | 8,1000 | 583c8432834118eb |
| [Pakke2_Plade4B_20x_Kaedeled_Batch2](../02_print_files/prusa/standard/Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf) | 20 | 8,8000 | 92733b8d02b27dab |

[Printtider og filamentforbrug før og efter](rev_n_print_estimates.md)

## CAD

Manifestet omfatter 40 STL/STEP-par. Hver STL har lukket geometri med positiv volumen, og hver STEP indeholder én gyldig solid. Kontrollen sammenligner også afgrænsning og volumen.

| Kædeled | STEP-volumen (mm³) | R0,60 på lodrette hjørner | R0,65 på ribbekanter |
|---|---:|---:|---:|
| Standard Nylon175 | 3028,043 | 2 | 6 |
| HD Nylon175 | 3557,283 | 2 | 4 |
| Standard 0Support med metalstift | 3014,849 | 2 | 6 |

STEP-punktprøver på alle tre led bekræftede 0,40 mm × 45° ved bærefladens yderkant mod pladen, 0,35 mm × 45° ved begge drivlommer, 0,80 mm samlet aksial frigang ved det prøvede øje, 0,20 mm radial frigang og 1,50 mm blindstop. D-kronernes eksisterende 45° flader fortsætter til pladen. HD-ribben er lokalt afkortet 0,15 mm ved hver åbning for at give plads til fasen. STL-eksporten bruger `tolerance=0.02` og `angular_tolerance=0.08`.

## Gentag kontrollen

Kør i `_generator` med den angivne CAD-venv. De målrettede generatorer genbruger de øvrige eksisterende STL-filer. Genopbygning af motorhuset er kun nødvendig, hvis grundmodellen mangler eller er ændret. Tilføj `--spare-plate` til motorhusgeneratoren for at regenerere reservedelspladen.

```bash
P=/home/aso/.gemini/antigravity/plugin_data/cad/venv/bin/python
"$P" generate_conveyor_nylon175_belt.py
"$P" generate_conveyor_flat_frames.py --rev-n-only
"$P" generate_conveyor_dfm_0support.py --rev-n-only
"$P" generate_conveyor_split_sprockets.py
"$P" generate_conveyor_fit_test_rev_n.py
"$P" generate_conveyor_2020_profiles.py
"$P" audit_conveyor_rev_n.py --slice
"$P" audit_conveyor_fasteners.py
"$P" verify_conveyor_interferences.py --variant canonical
"$P" verify_conveyor_interferences.py --variant dfm-revn
"$P" verify_conveyor_interferences.py --variant nylon175-revn
"$P" verify_conveyor_hd_interferences.py
```

Udelad `--slice` for at kontrollere eksisterende filer uden ny slicing.

## Fysisk kvalifikation

Start med pasningstestpladen. Prøv derefter to standardled, to HD-led, ét tredelt tandhjul, en forvange, en strammer, de opretstående profiler og Plade B før et komplet 44-leds bånd. Kontrollér varmenitning, bevægelighed og tandfase. 46,60 mm er et prøvemål. Den modellerede nitteform er en nominelt plan keglestub. Beregningen simulerer ikke materialeflow, krympning, vedhæftning eller slid.

## Befæstelser

`audit_conveyor_fasteners.py` afsluttede med exitkode 0 for begge Rev N-varianter. Ved 300, 450 og 600 mm er der henholdsvis 63, 75 og 87 skruer i basisudgaven. De 67 skruer ved 300 mm inkluderer W5500. De 116 printede dele ved 300 mm omfatter fem todelte pucke og forudsætter købte profiler.

## OCCT-interferens

Interferenskontrollerne for dfm-revn, nylon175-revn og HD sluttede med exitkode 0 og viste 0 mm³ utilsigtet overlap. Resultater for den uændrede klassiske variant (canonical) er fra den tidligere kontrol. Rev N-varianterne læser de printorienterede STEP-filer, fører dem tilbage til montagekoordinater og beregner fælles solidvolumen direkte med OCCT. Det undgår en observeret fejl i Build123d ved snit mellem transformerede importerede modeller.

- Hver Rev N-variant omfatter 27 stillinger fordelt på 44, 64 og 84 led. Ved nominelt akselmål er hjulfaserne 0°, 7,5°, 15°, 22,5° og 30°. Ved 0° er der også kontrolleret −1,00, −0,50, −0,05 og +2,50 mm forskydning.
- Hver stift er kontrolleret mod begge naboled og omgivelserne. Rå nylon dækker Y = −24,80 til +21,80 mm. Den færdige model har separat skaftgeometri og et plant hoved i forsænkningen ved −23,30 mm.
- De to hjul indeholder seks tandhjulsdele, seks printede styrestifter, fire M3×20, otte skiver og fire møtrikker. Kontrollen omfatter også de flade rammer, de indvendige lejeholdere, motorhuset, akslerne, strammerne og encoderens to dele.
- HD-kontrollen omfatter den eksisterende HD-matrix på 495 par og en ekstra 44-leds HD-nylonprøve med Rev N-hjul ved alle fem faser.
- Grænsen for utilsigtet overlap er 0,001 mm³. Berøring uden fælles volumen er ikke et mål for positiv frigang. Målene er stikprøver i specificerede stillinger, ikke en kontinuerlig bevægelsessimulering.

### Kontakt og pasning

Den tilsigtede Ø2,00 mm metalstift i Ø1,95 mm yderøjer har en målbar prespasning. Den klassiske kontrol bruger en reduceret probe på Ø1,94 mm ved dette punkt. Rev N bruger metalstiftens fulde diameter. HD-kontrollens separate indgrebsprøver for pinolskruer viser 3,38–3,89 mm³ indgreb. De indgår ikke som kollisioner i kædeløbet.

### Maksimal fælles volumen pr. gruppe

```text
canonical
  Taut-0.00mm running peak 0.0 mm³
  Phase-7.5deg running peak 0.0 mm³
  Phase-15deg running peak 0.0 mm³
  Phase-22.5deg running peak 0.0 mm³
  OpSag-3.0mm running peak 0.0 mm³
  MaxSag-4.7mm running peak 0.0 mm³
  Slack-0.50mm running peak 0.0 mm³
  Tens+2.50mm running peak 0.0 mm³
dfm-revn
  44/0/0 max pitch error 2.842170943040401e-14
  44/0/7.5 max pitch error 5.859285502108464e-14
  44/0/15 max pitch error 0.0011984635772692674
  44/0/22.5 max pitch error 5.684341886080802e-14
  44/0/30 max pitch error 2.842170943040401e-14
  44/-1/0 max pitch error 8.819392567223197e-14
  44/-0.5/0 max pitch error 1.1457157353758233e-13
  44/-0.05/0 max pitch error 3.9105679848651714e-13
  44/2.5/0 max pitch error 0.1562500000000071
  64/0/0 max pitch error 5.859285502108464e-14
  64/0/7.5 max pitch error 5.859285502108464e-14
  64/0/15 max pitch error 0.0011984635773047917
  64/0/22.5 max pitch error 5.684341886080802e-14
  64/0/30 max pitch error 5.859285502108464e-14
  64/-1/0 max pitch error 3.8323226363450544e-13
  64/-0.5/0 max pitch error 3.4135644425146874e-13
  64/-0.05/0 max pitch error 1.3855583347321954e-13
  64/2.5/0 max pitch error 0.09615384615392486
  84/0/0 max pitch error 1.1457157353758233e-13
  84/0/7.5 max pitch error 1.1457157353758233e-13
  84/0/15 max pitch error 0.0011984635773047917
  84/0/22.5 max pitch error 1.1368683772161603e-13
  84/0/30 max pitch error 1.1457157353758233e-13
  84/-1/0 max pitch error 3.5102267441278086e-13
  84/-0.5/0 max pitch error 3.981576164199481e-13
  84/-0.05/0 max pitch error 1.924634065822086e-12
  84/2.5/0 max pitch error 0.06944444444445708
  gear internal max 0 mm³ 04ToothDisc_L/CenterHub
  fixed max 0 mm³ motor/01A0
  moving/fixed max 0.0 mm³ 44/0/0gear0/motor
  moving max 0 mm³ 44/0/0gear0/shaft0
  neighbours max 0 mm³ 44/0/0 #0
  chain max 0.0 mm³ 44/0/0 #0 motor
  metal outer max 1.551161372710327 mm³ 84/0/22.5 #45
  metal inner max 0 mm³ 44/0/0 #0
  metal external max 0.0 mm³ 44/0/0 #0 motor
nylon175-revn
  44/0/0 max pitch error 2.842170943040401e-14
  44/0/7.5 max pitch error 5.859285502108464e-14
  44/0/15 max pitch error 0.0011984635772692674
  44/0/22.5 max pitch error 5.684341886080802e-14
  44/0/30 max pitch error 2.842170943040401e-14
  44/-1/0 max pitch error 8.819392567223197e-14
  44/-0.5/0 max pitch error 1.1457157353758233e-13
  44/-0.05/0 max pitch error 3.9105679848651714e-13
  44/2.5/0 max pitch error 0.1562500000000071
  64/0/0 max pitch error 5.859285502108464e-14
  64/0/7.5 max pitch error 5.859285502108464e-14
  64/0/15 max pitch error 0.0011984635773047917
  64/0/22.5 max pitch error 5.684341886080802e-14
  64/0/30 max pitch error 5.859285502108464e-14
  64/-1/0 max pitch error 3.8323226363450544e-13
  64/-0.5/0 max pitch error 3.4135644425146874e-13
  64/-0.05/0 max pitch error 1.3855583347321954e-13
  64/2.5/0 max pitch error 0.09615384615392486
  84/0/0 max pitch error 1.1457157353758233e-13
  84/0/7.5 max pitch error 1.1457157353758233e-13
  84/0/15 max pitch error 0.0011984635773047917
  84/0/22.5 max pitch error 1.1368683772161603e-13
  84/0/30 max pitch error 1.1457157353758233e-13
  84/-1/0 max pitch error 3.5102267441278086e-13
  84/-0.5/0 max pitch error 3.981576164199481e-13
  84/-0.05/0 max pitch error 1.924634065822086e-12
  84/2.5/0 max pitch error 0.06944444444445708
  gear internal max 0 mm³ 04ToothDisc_L/CenterHub
  fixed max 0 mm³ motor/01A0
  moving/fixed max 0.0 mm³ 44/0/0gear0/motor
  moving max 0 mm³ 44/0/0gear0/shaft0
  neighbours max 0 mm³ 44/0/0 #0
  chain max 0.0 mm³ 44/0/0 #0 motor
  raw outer max 0 mm³ 44/0/0 #0
  raw inner max 0 mm³ 44/0/0 #0
  raw external max 0.0 mm³ 44/0/0 #0 motor
  formed outer max 0 mm³ 44/0/0 #0
  formed inner max 0 mm³ 44/0/0 #0
  formed external max 0.0 mm³ 44/0/0 #0 motor
hd
  HD nylon 0 max 0.0 mm³
  HD nylon 7.5 max 0.0 mm³
  HD nylon 15 max 0.0 mm³
  HD nylon 22.5 max 0.0 mm³
  HD nylon 30 max 0.0 mm³
  [Gate-3-Swing] OPT_05b swing 10..65 deg vs all 29 solids: max clash=0.000 mm³  : PASS
```
