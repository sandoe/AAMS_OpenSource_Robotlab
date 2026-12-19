# Printvejledning — Rev E

PrusaSlicer 2.9.6+UNKNOWN, MK4 0,4 mm, 0,20 mm QUALITY, PETG, fire perimetre, 25 % gyroid. Snug support kun fra byggepladen. `support_material_threshold=46` måles fra vandret og svarer til overhæng >44° fra lodret. Profilen er indlejret i alle 41 Prusa-3MF-filer og findes også i `prusa/MK4_PETG_ASRS.ini`.

Alle nedenstående filer er faktisk slicet enkeltvis med eksplicit G-code-output i `/tmp/prusa_asrs_test/`, uden ekstern `--load`, så den indlejrede profil blev prøvet. G-code blev kontrolleret for MK4, PETG, fire perimetre, gyroid og byggepladesupport. Alle 41 G-code-filer blev kontrolleret mod ni profilindstillinger. SHA256 for plader og G-code er gemt i `slicing_results.json`. Den midlertidige slicemappe er fjernet efter kontrollen. Tid er slicerens normal-mode-estimat, vægt er slicerens filamentforbrug inkl. genereret support, ikke en fysisk vejning.

| Plade | g | Tid |
|---|---:|---|
| Pakke8_01_ASRS_E01_Crane_Base_L_RevE.3mf | 193.44 | 12h 58m 53s |
| Pakke8_02_ASRS_E02_Crane_Base_R_RevE.3mf | 193.44 | 12h 58m 34s |
| Pakke8_03_ASRS_E03_Rack_Base_L_RevE.3mf | 193.44 | 12h 58m 34s |
| Pakke8_04_ASRS_E04_Rack_Base_R_RevE.3mf | 193.44 | 12h 58m 53s |
| Pakke8_05_ASRS_E05L_Rack_Col1_RevE.3mf | 149.21 | 11h 39m 59s |
| Pakke8_06_ASRS_E05U_Rack_Col1_RevE.3mf | 181.55 | 13h 35m 39s |
| Pakke8_07_ASRS_E05L_Rack_Col2_RevE.3mf | 149.21 | 11h 39m 59s |
| Pakke8_08_ASRS_E05U_Rack_Col2_RevE.3mf | 181.55 | 13h 35m 39s |
| Pakke8_09_ASRS_E05L_Rack_Col3_RevE.3mf | 149.21 | 11h 39m 59s |
| Pakke8_10_ASRS_E05U_Rack_Col3_RevE.3mf | 181.55 | 13h 35m 39s |
| Pakke8_11_ASRS_E06_IO_Station_RevE.3mf | 139.94 | 10h 30m 22s |
| Pakke8_12_ASRS_E13_EBox_Body_RevE.3mf | 115.66 | 8h 43m 23s |
| Pakke8_13_ASRS_E14_EBox_Lid_RevE.3mf | 90.03 | 6h 59m 56s |
| Pakke8_14_ASRS_E07_X_Motor_Mount_RevE.3mf | 49.66 | 3h 50m 51s |
| Pakke8_15_ASRS_E08_X_Idler_Mount_RevE.3mf | 49.65 | 3h 50m 52s |
| Pakke8_16_ASRS_E09_X_Carriage_RevE.3mf | 60.58 | 4h 34m 39s |
| Pakke8_17_ASRS_E11_Z_Top_Cap_RevE.3mf | 28.54 | 2h 14m 58s |
| Pakke8_18_ASRS_E12_Z_Carriage_RevE.3mf | 33.18 | 2h 52m 11s |
| Pakke8_19_ASRS_E15_Fork_Tray_RevE.3mf | 31.45 | 2h 14m 10s |
| Pakke8_20_ASRS_E16_Fork_Blade_RevE.3mf | 6.89 | 27m 25s |
| Pakke8_21_ASRS_E17_XChain_Fixed_Anchor_RevE.3mf | 2.81 | 19m 19s |
| Pakke8_22_ASRS_E18_XChain_Moving_Anchor_RevE.3mf | 2.11 | 14m 3s |
| Pakke8_23_ASRS_E19_ZChain_Fixed_Anchor_RevE.3mf | 1.69 | 13m 34s |
| Pakke8_24_ASRS_E20_ZChain_Moving_Anchor_RevE.3mf | 3.13 | 13m 30s |
| Pakke8_25_Pallet_C1L1_RevE.3mf | 24.57 | 1h 45m 57s |
| Pakke8_26_Puck_C1L1_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_27_Pallet_C2L1_RevE.3mf | 24.59 | 1h 46m 6s |
| Pakke8_28_Puck_C2L1_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_29_Pallet_C3L1_RevE.3mf | 24.59 | 1h 46m 6s |
| Pakke8_30_Puck_C3L1_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_31_Pallet_C1L2_RevE.3mf | 24.57 | 1h 45m 57s |
| Pakke8_32_Puck_C1L2_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_33_Pallet_C3L2_RevE.3mf | 24.59 | 1h 46m 6s |
| Pakke8_34_Puck_C3L2_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_35_Pallet_C2L3_RevE.3mf | 24.59 | 1h 46m 6s |
| Pakke8_36_Puck_C2L3_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_37_Pallet_IO_RevE.3mf | 24.60 | 1h 46m 11s |
| Pakke8_38_Puck_IO_RevE.3mf | 10.00 | 45m 12s |
| Pakke8_39_ASRS_E24L_X_Belt_Clamp_RevE.3mf | 1.87 | 15m 40s |
| Pakke8_40_ASRS_E24R_X_Belt_Clamp_RevE.3mf | 1.87 | 15m 37s |
| Pakke8_Chain_Sample_Link_RevE.3mf | 0.71 | 8m 34s |

**Sum: 2627.91 g; 193h 19m 45s (695985 s).** Én kopi af hver plade, inklusive prøveled og de to E24-klemmer. Filament ved 200 kr./kg: 525.58 kr. inkl. moms.

Dette er pladesættets subtotal: syv paller/pucks, ikke ti. E21/E22 er ikke med i pladerne: deres sammenføjede CAD-former har ingen dokumenterede fungerende hængsler. Prøveleddet er ikke dokumentation for en komplet kæde. En komplet fysisk maskines kæder og eventuelle ekstra paller kræver afklaring og yderligere slicing. BOM inkluderer derfor et særskilt 10 % filamentbudget ud over det målte pladesæt; dette er reserve, ikke målt kædeforbrug.

CAD-gaten er bestået: 51/51 forbundne dele, 0 statiske interferenser over 0,5 mm³, 0 kollisioner i 34 testpositioner og bestået kontakt ved syv modellerede paller. Dette er diskrete positioner, ikke et matematisk bevis for hele den kontinuerte bane. P1: fungerende kædemekanik, kontaktprøve med palle i de tre tomme reolpositioner samt fysisk kontrol af printorientering, supportadgang, lejetolerancer og samling mangler. Slicing alene er ikke fysisk printaccept.
