# GODKENDT REV D

Dato: 2026-12-06. Godkendelsen omfatter den eksporterede konceptgeometris kontaktforbindelser og kontinuerte translationssweeps.

- Gate: `verify_asrs_revd_connectivity_and_sweep.py`, exit code **0**.
- Solids: **69**; fysiske kontakter: **127**.
- Svævende solids: **0**. Manglende krævede komponenter: **0**.
- Sweep-kollisioner: **0**, over **108** bevægelsessegmenter og **62064** parkontroller.
- Mål: **10** (9 reolpladser og I/O). Kontaktgrænse: **0,01 mm**.
- Alle scene-STEP-filers SHA-256 er kontrolleret mod gate-rapporten.

Bjælketop ligger 8 mm under pallehvileplanet; pallevangerne hviler oven på bjælkerne. Tværarm/tandstang og den faste Y-guide holder sig ved eller bag Y=160 mm. Y-skinnen er stadig 200 mm lang.

Montagekomponenter er forenklede design-solids med fysisk kontakt. Pinionen har 16 forenklede tænder; tandindgreb/involutprofil og gearrotation er ikke kvalificeret. Kæderne er forenklede føringsvolumener; kædeartikulation er ikke kvalificeret. Kontaktgaten dokumenterer ikke boltesamlinger, rullelejer, statiske indbyrdes pasninger eller styrke. Fysisk kvalifikation mangler fortsat.

Evidens: `revd_connectivity_report.json`, `revd_sweep_report.json` og `../03_cad_and_drawings/step/revd_scene.json`.
