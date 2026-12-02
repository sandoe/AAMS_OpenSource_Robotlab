# Standard-SCARA Rev A: printstop og designgennemgang

**Ikke klar til fuldt print eller motordrift.** Denne gren retter layout og
firmwarelogik. Den ændrer ikke de eksisterende STEP-filer eller tegnings-PDF'er
til en godkendt revision. Tal for rækkevidde, nyttelast og kompatibilitet i det
oprindelige materiale er ikke en fysisk validering. Heavy Duty er ikke gennemgået.

## Designkrav: SCARA Basis til studerende

**Mål:** Et hold af maskinmester- eller automationsteknologstuderende skal selv
kunne printe, samle og idriftsætte én fysisk bordrobot med skolens almindelige
udstyr, uden specialfremstillede metaldele eller en underviser, der retter hver
maskine individuelt. Lav pris må ikke opnås ved at fjerne nødvendig afskærmning
eller sikre stopfunktioner.

- **Tre styrede akser i basis:** J1, J2 og Z samt en simpel griber med fast
  orientering. Første øvelse flytter én let puck mellem to punkter. Drejeligt
  håndled, Ethernet/PLC og transportbånd er senere tilvalg, ikke en del af
  basisstykliste eller første opstart.
- **Dele og værktøj:** Brug 3D-print til beslag, huse og armdele, og
  standardkomponenter til føring, aksler og lejer. Vælg en gennemgående
  fastgørelsesstandard, plugbare stik og løsninger, der kan samles med almindeligt
  værktøj. Sammenlign en enkel standardføring med en MGN12-løsning på pris,
  slør og risiko for at skulle genprinte. Lås ikke føringsvalget før denne kontrol.
- **Robust drivlinje:** Brug motorer og drivere med dokumenterede data, lejer i
  de belastede led og en stiv Z-føring. Dimensionér ud fra det ønskede emne
  ved en angivet rækkevidde inklusive griberens egenvægt, acceleration og
  forventet gentagen drift. Vælg ikke uklassificerede hobbyservoer som standard
  til skulder og albue. Mål slør, gentagelsesnøjagtighed og temperatur under
  belastning; prisen eller controllerens mærke er ikke et kvalitetsmål.
- **Ydelse før hastighed:** Maksimér nyttelast og gentagelsesnøjagtighed
  inden for studentersættets budget. Arbejd foreløbigt med **500 g emne ved
  250 mm fra J1** som første dimensioneringsmål, ved lav hastighed.
  Undersøg **1 kg ved samme rækkevidde** som næste trin, kun hvis målinger
  og stykpris understøtter det. Begge mål er uvaliderede og ekskl. griberens
  vægt; griber, armdele og beslag tælles med i den mekaniske beregning.
- **Præcision skal måles under last:** Brug foreløbigt højst 1 mm afvigelse
  fra det målte middelpunkt i XY ved 30 gentagelser ved 250 mm med
  500 g emne. Mål absolut afvigelse fra den beordrede position og Z separat.
  Test fra begge tilgangsretninger, og registrér hastighed, temperatur,
  nedbøjning og eventuelt tabte skridt. Dette er et forslag til accepttest,
  ikke en garanti for ydelse.
- **Drivlinjekandidat:** NEMA 17-stepmotor med spindel, separat lineærføring
  og fysisk endestop til Z. Til J1/J2 afprøves trinmotorer med tandremstrin og
  separat lejeunderstøttelse; udvekslingen fastlægges først efter beregning
  og prøvning. Undersøg større motor eller feedback dér, hvor testene viser
  behov, ikke som standardopgradering på alle akser.
- **Print og samling:** Giv de studerende én lille pasformstest før store plader.
  Pak plader i den rækkefølge, de skal bruges, med materiale og slicerprofil.
  Mål faktisk printtid og filamentforbrug. Afprøv guiden med et studenterhold,
  der ikke kender konstruktionen, og registrér hvor de går i stå.
- **Første brug:** Vis nulstilling, stop og en enkelt pick-and-place over USB
  uden PLC eller netværk. Tilføj derefter undervisningsøvelser i fx reference,
  gentagelsesnøjagtighed og fejlfinding. Valider fysisk endestop, afskærmning
  og hvad Z-aksen gør, når strømmen afbrydes, før den tages i brug.
- **Prisloft afventer.** Vis stykpris inkl. moms ved ét eksemplar og ved
  klassesæt, med særskilt beløb for det, skolen allerede har på lager.
  Medregn filament, kabler, fastgørelse, nødvendigt sikkerhedsudstyr og fragt.
  Strømforsyningen er uden for prisberegningen i denne fase; spænding,
  strømbehov og sikker integration skal stadig specificeres før idriftsættelse. Undgå at regne lånt udstyr som gratis uden at
  skrive det. Basis og tilvalg prissættes hver for sig.

## Hvad CAD viser

| Sted | Fund | Før næste fysiske build |
|---|---|---|
| `SCARA_01` / `ASM-00` | 20×20-søjlen ved X=0 og en 42 mm bred NEMA 17 ved X=26 overlapper 5 mm i X, når de optager samme højde som i basen. De modellerede udsparinger overlapper også. | Giv søjle og motor separate fastgørelser og modellér motorhus, skruehoveder, søjle og kobling som fysiske dele. |
| `SCARA_02` / `ASM-00` | Reference-T8 er tegnet til Z=295; det øvre lejesæde starter ved Z=300,8. Der er 5,8 mm mellem dem i samlingstegningen. | Fastlæg spindellængden fra motorens montageplan via den konkrete kobling til øvre støtte. Kontrollér både aksial fastholdelse og mulighed for montagetolerance. Køb ikke en længere spindel alene ud fra de 5,8 mm. |
| `SCARA_03–06` | Der er lejeakser ved J1/J2/J4 og separate servolommer; samleguiden siger direkte forbindelse, men viser ikke en monterbar momentvej mellem servo og den separate lejeaksel. J1-lommen er bl.a. ved Y=+29 mm og J1-aksen ved Y=0. | Dokumentér udgangsspline, horn, momentoverførsel, leje/axial lås og servicetilgængelighed omkring hvert led. Kontrollér også plads til kabler over hele ledvandringen. |
| `SCARA_05` / BOM | STEP har to Ø22,15-sæder ved J4, guiden omtaler ét 608ZZ dér, mens styklisten har fem i alt (de rækker til topstøtte, J1 og J2). | Vælg først korrekt J4-ophæng; ret derefter snittegning, samletrin og antal. |
| `ASM-00` | Med 150/130 mm arme og J2 begrænset til ±135° er den ideelle mindste radius ca. 109 mm fra J1, ikke 45 mm. Virkelig frigang kan gøre den større. | Kontrollér arbejdsområdet med den faktiske mekanik og værktøj. Brug ikke de gamle mål som krav eller bevis på, at overdragelse ved båndet virker. |

## Den løsning jeg ville bygge

- **Behold SCARA-princippet og 150/130 mm som første kandidatmål.** Gør første
  opsætning til en langsom, afskærmet pick-and-place. Start med en let puck som
  funktionsprøve, og gå derfra til de målbare lasttrin; transportbåndet er tilvalg.
- **Gør Z-aksen til et separat modul.** Brug et beslag til stepmotoren,
  en stiv profil med lineær føring (fx MGN12 som kandidat), og lad spindlen
  drive vognen, ikke styre den. Dimensionér topstøtte og kobling til de målte
  indkøbsdele, og vælg fysisk endestop til repeterbar reference. Afklar hvordan
  Z holdes ved strømsvigt, før der hænger en arm eller last på den.
- **Gør J1/J2 mekanisk simple og J4 valgfri i første prototype.** Førstevalg:
  servoens udgang koaksial med lejets akse, med en separat understøttet aksel,
  så servohornet overfører moment og ikke bærer armen alene. Hvis pladsen ikke
  tillader det, vælg et dokumenteret tandremstrin og opdatér vinkler og
  udveksling i styringen. Brug en fast griber, indtil J1/J2/Z er verificeret.
- **Valider i rækkefølge:** samlet CAD med faktiske indkøbsdele og kollisionscheck
  gennem bevægelsesområdet; korte pasformskuponer; håndbevægelse uden strøm;
  sikret el-test af én akse ad gangen; derefter ét let emne. Fastlæg nyttelast
  efter målinger af moment, temperatur, slør og gentagelsesnøjagtighed.

## Print- og firmwareændringer på denne gren

Prusa MK4-layoutet er delt i 1A (basen) og 1B (vogn/topkappe).
Begge er test-slicet med organisk støtte og et MK4 0,4 mm-preset.
Det er **kun en layoutrettelse**, ikke en rettelse af den blokerede mekanik.
Plade 2 blev også test-slicet uden advarsler med organisk støtte; se
[printnoterne](../02_print_files/README.md).

Firmware afviser HOME ved manglende eller tvetydigt DIAG-signal, parkerer ikke
automatisk og kræver en gyldig reference til normal bevægelse og afspilning.
Det er testet med simuleret I/O på en værtscomputer, ikke på ESP32 eller maskine.
Det er ikke et sikkerhedskredsløb, og DIAG kan ikke skelne et mekanisk stop fra
en anden blokering. Kør ikke den viste Rev A-samling med motorstrøm.
