# 3D-Printfiler — Prusa, Bambu Lab / OrcaSlicer, Creality & Universelle STL

Kontrollér byggeplade og printerprofil for din konkrete printer. Den opdaterede Prusa Plade 2 nedenfor er lagt ud til MK4 (250 × 210 mm); layoutet er ikke beregnet til en 220 × 220 mm byggeplade.

## Basis 300 (standard, uden Heavy Duty)

Start med 300 mm-standardrammen, 1:1 direkte drev, encoder, kædestrammer og 2020-profiler. RGB/M12-sortering, W5500 og sorteringsarmen er tilvalg og er ikke nødvendige for den første bevægelsestest. W5500-tilvalget betyder ikke, at denne firmware understøtter Modbus TCP.

[Beregningen i konfiguratoren](../../../web/src/data/bom.ts#L1070) er **368 kr. inkl. moms pr. bånd ved klasseindkøb** uden tilvalg. Med en egnet NEMA 17 fra lageret (85 kr. sparet) er estimatet **283 kr.**, før fragt og med skolens strømforsyning. Det er ikke en løssalgspris. Behold afskærmning og en valideret stopfunktion.

### Prusa Plade 2 til Basis 300

[Åbn Plade 2 til MK4](./prusa/Pakke2_Plade2_Ramme_Hoejre_Drivlinje_og_Sliske.3mf). Den indeholder højre vange (02A/02B), motorhus (03), begge kædehjul (04/05), encoderhjul (08) og endesliske (10), opbygget fra de aktuelle standard-STL'er. Geometri, byggeflade og PETG-profil er kontrolleret i filen; hverken slicer-output eller fysisk pasning er valideret. Kontrollér støtte og første lag i PrusaSlicer med den faktiske printer- og filamentprofil. Andre printermapper er ikke opdateret af denne rettelse.

## Vælg din printermappe

| Mappe | Printere / Slicere | Indhold |
| :--- | :--- | :--- |
| [`prusa/`](./prusa/) | **Prusa MK4 / Core One / PrusaSlicer** | 7 komplette `.3mf`-projektfiler (inkl. indlejret `M601 Z=17,20 mm` pause på Plade 5) + 2 `.ini`-profiler |
| [`bambu_orca/`](./bambu_orca/) | **Bambu Lab A1 / P1S / X1C · Bambu Studio / OrcaSlicer** | 7 rene plade-`.3mf`-filer (rigtig orientering og antal pr. plade — vælg blot egen printer/filamentprofil!) |
| [`creality_generic/`](./creality_generic/) | **Creality K1 / Ender-3 V3 / Anycubic / Elegoo** | 7 generiske `220×220 mm` plade-`.3mf`-filer (åbnes direkte i Creality Print / Cura / OrcaSlicer) |
| [`stl/`](./stl/) | **Alle 3D-printere** | Alle 24 individuelle `.stl`-filer (inkl. 1-styk 300/450/600 mm vanger til storformat-printere `≥ 350 mm`) |

## Fælles slicer-indstillinger (anbefalet på alle printere)
- **Laghøjde:** `0,20 mm` · **Dyse:** `0,40 mm`
- **Vægge (Perimeters):** `4` · **Top/Bund:** `5` lag · **Infill:** `25–30 % Gyroid`
- **Støttemateriale:** **Ingen** på Plade 0, 1, 4A, 4B og 5. Kun **organisk/tree-støtte fra byggeplade** på `CONV_02B`, `CONV_03`, `CONV_04` og `CONV_05`.
- **Varmekrav (PETG `240 °C / 80 °C`):** Delene **`CONV_03`**, **`CONV_04`**, **`CONV_05`** og **`CONV_09`** **SKAL printes i PETG** pga. varme fra NEMA 17 (`55–65 °C`) og TMC2209/LM2596S.

> **VIGTIGT OM BLANDEDE MATERIALER PÅ PLADE 2 & PLADE 3:**
> Plade 2 indeholder både PLA+-dele (`CONV_02A/02B`, `08`, `10`) og PETG-dele (`CONV_03`, `04`, `05`). Plade 3 indeholder både PLA+-dele (`CONV_07`, `13`) og PETG (`CONV_09`).
> **Vælg én af to nemme veje:**
> 1. **Nemmeste vej (anbefalet):** Print **hele Plade 2 og hele Plade 3 i PETG** (alle dele tåler PETG fint).
> 2. **Opdelt i slicer:** Skjul/slet PETG-delene når du printer PLA+, og omvendt — eller hent enkeltdelene i [`stl/`](./stl/).

> Ved Plade 2: kontrollér at begge kædehjul har de to 90° forskudte M3-låsepunkter, som Rev L1-guiden viser. Åbn med en korrekt MK4/PETG-profil og kontrollér lag, støtte og pasninger før et fuldt print. Ældre projekter kan åbne med PLA-profil; genbrug ikke den profil til motorhus eller kædehjul.

- **Plade 5 (`5× CONV_12` pucks — vigtig pause!):** Sæt printerpause (`M601` / *Add Pause*) ved **`Z = 17,20 mm` (lag 86)** i Bambu Studio / Creality Print (er allerede indlejret i `prusa/`). Ilæg **`5× DIN 9021 M6` skiver i kulstofstål/forzinket stål** (**IKKE A2/A4 rustfri!**), og lad printeren lukke `0,80 mm` mat PLA hen over.

## Anbefalet printrækkefølge & Go/No-Go på `Testplade0`

1. **`Testplade0`** *(ca. 25 g / ~45 min)* — **Print denne FØRST!** Tjek følgende inden du printer resten (se også [`PROTOTYPE_TEST_PROTOCOL.md`](../05_assembly_guide/PROTOTYPE_TEST_PROTOCOL.md)):
   - `608ZZ` (`Ø22 mm`): Fast tommelfingerpres i `CONV_14`-sædet (`Ø22,15 mm`).
   - `Ø8,0 mm` aksel: Glider let i `CONV_04/05/08` (`Ø8,16 mm`) uden at binde.
   - `Ø2,0 mm` kædestift: Prøv to led fra samme revision som kædepladerne. Stiften skal kunne monteres uden at revne øjerne, ikke vandre ud og lade leddene bevæge sig frit. Brug mål og tolerancer fra den matchende Rev L1-tegning.
   - *For stram/løs?* Justér **`XY Hole Compensation`** (PrusaSlicer / Bambu Studio / OrcaSlicer) i trin på `±0,05 mm` — **ændr ikke STL-filerne**.
   - Saml to kædeled med den faktiske Ø2 mm stift, kontrollér at leddene artikulerer frit og at stiften bliver siddende, og prøv leje og aksel fysisk før begge kædeplader printes.
2. **`Plade 1`** *(PLA+, ~150 g / ~3,5 t)* — Venstre vange `01A/01B`, `2×` støtteben `11`, `2×` strammerslæder `14`.
3. **`Plade 2`** *(PETG anbefalet, ~165 g / ~4,0 t)* — Højre vange `02A/02B`, `CONV_03/04/05` (**PETG**), encoder `08` & sliske `10`.
4. **`Plade 3`** *(PETG anbefalet, ~140 g / ~3,5 t)* — Sensorportal `07`, styreboks `09` (**PETG**) & låg `13`.
5. **`Plade 4A` + `Plade 4B`** *(PLA+ eller PETG, ~2× 95 g / ~2× 3,0 t)* — `26 + 20 = 46×` kædeled (`44` monteret + `2` reserve).
6. **`Plade 5`** *(Mat PLA, ~55 g / ~1,5 t)* — `5×` farvekodede pucks med pause ved `Z = 17,20 mm`.
