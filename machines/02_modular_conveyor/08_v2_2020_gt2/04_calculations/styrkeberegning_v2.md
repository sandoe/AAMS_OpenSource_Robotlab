# AAMS Pakke 2 v2 - Styrkeberegning (Fase 2a)

*Modulaert Transportbaand 500 mm (20x20 V-Slot + GT2 3:1) · genereret af `calc_v2_strength.py` fra `conveyor_v2_params.yaml` · alle SF >= 2,0 paakraevet*

## 0. Forudsaetninger

Rev N-konventioner genbruges (1,0 kg nyttelast, 0,5 m/s², mu = 0,25, NEMA 17 17HS4401 T_hold = 0,40 Nm / T_dyn = 0,28 Nm, PETG 32 MPa XY / 20 MPa Z, 608ZZ C = 3.300 N / C0 = 1.350 N). Alle parametre uden kilde i params.yaml eller Rev N er **[ANTAGELSE]** og skal verificeres mod indkoebte komponenter.

| Parameter | Vaerdi | Kilde |
|---|---:|---|
| Gearing 20T → 60T (GT2) | 3,00 : 1 | params gt2_drive.reduction |
| Akselafstand GT2 C | 63,75 mm | params gt2_drive.centre_distance_mm |
| Omslutning paa 20T | 156,96 ° | afledt: 180° − 2·asin((R−r)/C) |
| Kaedeled: delingsradius 12T | 28,978 mm | 15 / (2 sin(π/12)) |
| Kaedeled antal / delt | 76 aktive + 2 reserve, p = 15,0 mm | params belt |
| Foerspaending kaede / rem | 20 N / 40 N pr. traek | [ANTAGELSE] |
| Rembrudlast GT2 6 mm | 580 N | [ANTAGELSE] |
| PU-tand forskydningsstyrke / rodsbredde | 15 MPa / 1,3 mm | [ANTAGELSE] |
| Dynamisk faktor paa nyttelast | 1,5 | [ANTAGELSE] |
| Kraevet lejelevetid | 10.000 h | [ANTAGELSE] |
| Skruer klasse 8.8 | Rp0,2 640 MPa, Rm 800 MPa | ISO 898-1 |
| 6063-T5 flydegraense | 110 MPa | EN 755 (min.) |
| PETG densitet (100 % fyld, konservativ) | 1,27 g/cm³ | [ANTAGELSE] |
| Samlet masse (STL-volumen + COTS) | 3,05 kg | afledt |

## 1. NEMA 17 + GT2 3:1: moment, remtraek og tandforskydning

```
F_drift (kaede)        = (mu·(m_puck + m_kaede·C/L) g + (m_puck + m_kaede)·a) / eta_k = 3,97 N
T_motor,kraevet        = F_drift · r_poly / (i · eta_rem) = 0,040 Nm   (T_dyn = 0,28 Nm)
T_ud,blokering         = T_hold · i · eta_rem = 0,40·3·0,95 = 1,140 Nm
F_kaede,blokering      = T_ud / r_poly = 39,34 N
Te,blokering (rem)     = T_hold / r_20T = 62,83 N;  T1 = 71,4 N, T2 = 8,6 N
Tand i indgreb 20T     = 20·156,96°/360° = 8,72 → regnet 6; 60T: 33,8 → regnet 6
F_puck (tangentiel)    = mu·m·g = 2,45 N → reflekteret remtraek 4,61 N
```

| Kontrol | Formel | Last/Krav | Kapacitet/Graense | Enhed | SF | Status |
|---|---|---:|---:|---|---:|---|
| Motormoment drift | T_dyn / T_motor,kraevet | 0,040 | 0,280 | Nm | **6,93** | PASS |
| GT2-rem max. traek (stall) | F_brud / T1 | 71,417 | 580,000 | N | **8,12** | PASS |
| PU-tand 20T forskydning (stall) | tau_PU / (Te/(z·b·t)) | 1,343 | 15,000 | MPa | **11,17** | PASS |
| PU-tand 20T forskydning (puck-skub) | tau_PU / (Te_puck/(z·b·t)) | 0,098 | 15,000 | MPa | **152,33** | PASS |
| PETG 60T-krans rodforskydning (stall) | tau_xy / (Te/(z·p_rod·b)) | 0,850 | 19,200 | MPa | **22,58** | PASS |
| PETG 60T-krans tandkam 0,47 mm (stall) | tau_xy / (Te/(z·b_kam·b)) | 3,428 | 19,200 | MPa | **5,60** | PASS |
| Puck-skub vs. kaedekraft | F_kaede,stall / F_puck (faktor) | 2,453 | 39,340 | N | **16,04** | PASS |
| Kaedeled oje (PETG XY, K_t 2,2) | 32 / (K_t·F/A_net) | 1,258 | 32,000 | MPa | **25,44** | PASS |
| Kaedestift Ø2 AISI 304 (2 snit) | tau_flyd / (F/2A) | 6,261 | 118,357 | MPa | **18,90** | PASS |
| 12T-tand Lewis (dual-spor) | 32 / (6·F·h/(b·t²)) | 4,233 | 32,000 | MPa | **7,56** | PASS |

## 2. Stationaer M8x130 (8.8): forskydning, boejning og nedboejning over 112 mm

```
Lejecentre drev: y = -30,7 / 21,7 mm; idler: y = -21,7 / 21,7 mm; understoetninger y = ±56 mm (L = 112 mm)
Remresultant paa drivaksel (blokering) = (15,0; -78,0) N (X;Z), |F| = 79,4 N
Kaede-resultant drev/idler = 2·F0 + F_kaede = 79,3 N;  W_boejn = π d³/32 = 50,3 mm³;  A = 50,3 mm²
```

| Kontrol | Formel | Last/Krav | Kapacitet/Graense | Enhed | SF | Status |
|---|---|---:|---:|---|---:|---|
| M8x130 drivaksel (X=0): von Mises (boejning + 2-snit forsk.) | Rp0,2 / sqrt(σ_b² + 3τ²) | 39,255 | 640,000 | MPa | **16,30** | PASS |
| M8x130 drivaksel (X=0): forskydning (brud) | 0,6·Rm / (max(V, F/2)/A) | 1,548 | 480,000 | MPa | **310,08** | PASS |
| M8x130 drivaksel (X=0): nedboejning (L/500) | (L/500) / delta_max | 0,060 | 0,224 | mm | **3,75** | PASS |
| M8x130 idleraksel (X=480): von Mises (boejning + 2-snit forsk.) | Rp0,2 / sqrt(σ_b² + 3τ²) | 27,105 | 640,000 | MPa | **23,61** | PASS |
| M8x130 idleraksel (X=480): forskydning (brud) | 0,6·Rm / (max(V, F/2)/A) | 0,789 | 480,000 | MPa | **608,20** | PASS |
| M8x130 idleraksel (X=480): nedboejning (L/500) | (L/500) / delta_max | 0,045 | 0,224 | mm | **4,95** | PASS |

*Stivhedskrav L/500 = 0,224 mm over maksimal frit understoettet laengde L = 112 mm (ved blokering). Max akselhaeldning ved 608ZZ svarer til < 6 bueminutter (< 10' graense for C0-leje).*

## 3. 4 × 608ZZ: statisk belastning og ISO 281 L10h

```
Radiallast pr. leje (blokering) = 88,3, 47,2, 39,7, 39,7 N → max 88,3 N
Radiallast pr. leje (drift)     = 78,0, 26,1, 22,0, 22,0 N → max 78,0 N
L10 = (C/P)³ = (3.300/78,0)³ = 75.593 mio. omdr.;  L10h = 10⁶/(60·n)·L10 = 20.998.194 h @ 60 o/min
```

| Kontrol | Formel | Last/Krav | Kapacitet/Graense | Enhed | SF | Status |
|---|---|---:|---:|---|---:|---|
| 608ZZ statisk (blokering) | C0 / P0 | 88,293 | 1.350,000 | N | **15,29** | PASS |
| 608ZZ dynamisk (drift) | C / P | 78,046 | 3.300,000 | N | **42,28** | PASS |
| 608ZZ L10h vs. kraevet levetid | L10h / 10.000 h | 10.000,000 | 20.998.194,409 | h | **2.099,82** | PASS |

## 4. 2 × 500 mm 20x20 V-Slot (6063-T5): boejning og nedboejning

```
Understoettelser (fod-centre) X = 100,0 / 380,0 mm → spaend 280 mm, overhaeng 110 / 110 mm
Masser: drev-ende 0,564 kg (+ remtraek stall 78,0 N), idler-ende 0,220 kg, midte 1,633 kg, profiler 0,50 kg
Nyttelast 1,0 kg × g × 1,5 paa vaerste X = 44 mm; EI(2 profiler) = 0,966 kNm²
```

| Kontrol | Formel | Last/Krav | Kapacitet/Graense | Enhed | SF | Status |
|---|---|---:|---:|---|---:|---|
| V-Slot boejningsspaending (2 profiler) | Rp0,2 / (M_max / 2W) | 6,640 | 110,000 | MPa | **16,57** | PASS |
| V-Slot midterfelt nedboejning | (L/500) / delta | 0,046 | 0,560 | mm | **12,20** | PASS |
| V-Slot overhaeng nedboejning (spids) | (2·a/500) / delta | 0,131 | 0,440 | mm | **3,36** | PASS |

## 5. M4 Series-20 T-moetrik, M4x10 og PETG-vaegge (lag-/Z-retning)

```
T-moetrik-laebe: t = 1,8 mm, aktiv laengde 5,0 mm (50 %), arm 0,97 mm → udtraek boejning 609 N, gennemforskydning 1.188 N → F_T-moetrik = 609 N
M4x10 (8.8): traek-flyd 5.619 N, forskydningsbrud 4.214 N
```

| Kontrol | Formel | Last/Krav | Kapacitet/Graense | Enhed | SF | Status |
|---|---|---:|---:|---|---:|---|
| T-moetrik udtraek V2_02 drevblok (kaede + GT2, vaerste skrue) | F_T-moetrik / (|Pd1_x|·h/Δx) | 79,903 | 609,231 | N | **7,62** | PASS |
| T-moetrik udtraek V2_03 spaenderblok (kaedekraft) | F_T-moetrik / (|Pi1_x|·h/Δx) | 72,729 | 609,231 | N | **8,38** | PASS |
| T-moetrik udtraek V2_06 motorhus (remtraek, 4 skruer på begge skinner) | F_T-moetrik / (F_rem/4) | 20,533 | 609,231 | N | **29,67** | PASS |
| T-moetrik udtraek V2_11 portal (20 N sidelast) | F_T-moetrik / F_traek | 50,000 | 609,231 | N | **12,18** | PASS |
| T-moetrik udtraek V2_12 diverterbeslag (servo stall) | F_T-moetrik / F_traek | 25,347 | 609,231 | N | **24,04** | PASS |
| T-moetrik V2_09 oere (boks + elektronik, 4 skruer) | F_T-moetrik / (m·g·1,5/4) | 1,488 | 609,231 | N | **409,31** | PASS |
| T-moetrik V2_01 fod (hele maskinen, 4 skruer) | F_T-moetrik / (m·g·1,5/4) | 11,238 | 609,231 | N | **54,21** | PASS |
| T-moetrik V2_08 dæk-ben (halvdel + puck, 4 skruer) | F_T-moetrik / F | 2,423 | 609,231 | N | **251,40** | PASS |
| T-moetrik V2_14 skakt (diverter-sidekraft) | F_T-moetrik / F | 16,531 | 609,231 | N | **36,85** | PASS |
| M4x10 forskydning V2_02 (kombineret kaede + GT2) | F_forsk / (|Pd1|/2) | 44,147 | 4.214,400 | N | **95,46** | PASS |
| M4x10 traek V2_02 (vaerste skrue, kaede + GT2) | F_flyd / F | 79,903 | 5.619,200 | N | **70,33** | PASS |
| M4x10 traekskrue V2_03L/R (100 N haandspaending) | F_flyd / F_ps | 100,000 | 5.619,200 | N | **56,19** | PASS |
| V2_03L/R vaeg 1,7 mm: PETG Z-lagstraek | 20 MPa / (F_ps / (1,7·(7,2+3,4))) | 5,549 | 20,000 | MPa | **3,60** | PASS |
| V2_04A/05A sekskantlomme 1,65 mm: vaegforskydning | tau_xy / (F_hjoerne/(1,65·2,8)) | 2,576 | 19,200 | MPa | **7,45** | PASS |
| V2_04A/05A moetrikflade mod 2,0 mm bund (tryk) | 30 MPa / (F_for/A_moetrik) | 8,713 | 30,000 | MPa | **3,44** | PASS |
| V2_06 plade 5,5 mm netto traek (in-plane) | 32 MPa / (F/(b_netto·t)) | 0,474 | 32,000 | MPa | **67,50** | PASS |
| V2_06 M3-hul bærende tryk (4 × M3x10) | 32 MPa / (F/4 + T/(4r))/(d·t) | 1,521 | 32,000 | MPa | **21,04** | PASS |
| V2_06 motor M3x10 forskydning (4 skruer) | F_forsk / (F/4 + T/(4r)) | 25,095 | 2.414,400 | N | **96,21** | PASS |
| V2_11 portalben boejning (50 × 9,2 mm, PETG XY) | 32 MPa / (F·h/2 / W) | 1,276 | 32,000 | MPa | **25,08** | PASS |
| V2_12 servoflange M3x10 forskydning (4 skruer) | F_forsk / F_bolt | 10,905 | 2.414,400 | N | **221,41** | PASS |
| V2_12 flange PETG baerende tryk | 32 MPa / (F/(d·t)) | 0,909 | 32,000 | MPa | **35,21** | PASS |

## 6. Resume

| Gruppe | Antal kontroller | Min. SF | Status |
|---|---:|---:|---|
| 1. NEMA 17 + GT2 3:1 + kaede | 10 | 5,60 | PASS (SF >= 2,0) |
| 2. M8x130 aksler | 6 | 3,75 | PASS (SF >= 2,0) |
| 3. 608ZZ | 3 | 15,29 | PASS (SF >= 2,0) |
| 4. V-Slot 6063-T5 | 3 | 3,36 | PASS (SF >= 2,0) |
| 5. M4 / T-moetrik / PETG | 21 | 3,44 | PASS (SF >= 2,0) |

**Mindste sikkerhedsfaktor: SF_min = 3,36** (V-Slot overhaeng nedboejning (spids)).  **PASS (SF >= 2,0) for alle 43 kontroller.**

Bemaerkning: SF paa nedboejning/levetid er forhold mellem graense og beregnet vaerdi; SF paa styrke er forhold mellem kapacitet og spaending/kraft. Belastningen er det vaerste af driftslast og motorblokering (T_hold). [ANTAGELSE]-vaerdier skal bekraeftes ved indkoeb af rem, kugleleje og T-moetrikker.
