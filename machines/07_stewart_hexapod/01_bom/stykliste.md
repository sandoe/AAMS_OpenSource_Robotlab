# Stykliste (BOM) — AAMS Pakke 7: 6-DOF Stewart Platform (Industriel Hexapod, Rev A)

Designet til præcisionspositionering (X, Y, Z, Roll, Pitch, Yaw) og **aktiv maritim bølgekompensering** (`MPU6050` IMU) på Aarhus Maskinmesterskole (AAMS).

| Variant | Aktuatorer (6 stk.) | Klassesæt (10+ inkl. moms) | Enkeltstk. DK (inkl. moms) | Anvendelse |
|---|---|---:|---:|---|
| **1. `6-RUS` Servo-Stewart** | 6× `MG996R` + 12× `POS3` kugleled | **~815 kr.** *(652 kr. ekskl.)* | **~1.085 kr.** *(868 kr. ekskl.)* | Lynhurtig bølgekompensering, flysim & bold-balancering |
| **2. `6-UPS` Lineær-Stewart** | 6× Teleskopiske lineære aktuatorer + kardanled | **~1.365 kr.** *(1.092 kr. ekskl.)* | **~1.790 kr.** *(1.432 kr. ekskl.)* | Tung industriel PI-type præcisionsplatform (op til 3–5 kg!) |


6-UPS datum: delta_Z = 155,0 mm mellem pivotplanerne (Z = 34 og 189 mm), L_neutral = 163,77 mm; toppladens underside er Z = 202 mm. Aktuatorinterval 130–195 mm, midtpunkt 162,5 mm. YAML neutral_height_mm er geometrisk autoritet.

6-RUS kræver 6 separate 25T aluminium-skivehorn: Ø25 mm fladt sæde, 4 M3 gevindhuller på Ø16 mm BCD ved 45/135/225/315°, samt servoskrue. STEW_03 har 4× Ø3,2 mm gennemgående huller og Ø7,4 mm centerfrigang; ingen printet spline. Indkøbsmønsteret skal passe præcist; 25T alene specificerer kun servointerfacet. Brug 24 M3 bolte med længde tilpasset hornets gevinddybde. Horn og bolte er ikke prissat i de tidligere totaler.
