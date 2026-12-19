# Samling og idriftsættelse — AS/RS Rev E

Undervisningsprototype med 250 g nyttelast. CAD-kontrol og beregnet styrke erstatter ikke fysisk accept. Brug ikke automatisk drift før nedenstående prøver er bestået. Akser: X langs reolen, Z op, Y gaffel ind i reolen.

## 1. Print og mekanisk samling

1. Kontrollér stykliste og printtabellen i [printvejledningen](../02_print_files/README.md). Brug PETG, fire perimetre og mindst 25 % gyroid. Fjern support, afgrat føringer og prøv lejer/indsatser på et prøveemne. Ø15,2 mm lommer til Ø15 LM8UU giver nominelt 0,2 mm diametral frigang; fasthold med skruer, ikke antaget prespasning. Pres aldrig gennem kuglerne.
2. Saml E01–E04 bundfliser på en plan plade. Ret samlinger og diagonaler ind; spænd skruer gradvist. Fastgør hele bunden mod glidning/vipning.
3. Montér E05L/E05U reolmoduler til tre søjler. Ret lod og hyldeplaner ind. Montér E06 I/O-stationen. Prøv alle paller uden kranen: de skal hvile plant og kunne løftes fri uden at hænge.
4. Montér X-motor E07 og tomgangshjul E08. Før fire LM8UU i E09 X-vognen og skub de to Ø8 × 394 mm (tilskåret fra 400 mm) stænger gennem lejerne. Fastgør stænger parallelt. Vognen skal glide uden binding over hele vandringen, før remmen monteres.
5. Montér E24L/E24R remklemmer på vognen. Før GT2 6 mm rem omkring 20T motorhjul og løbehjul og fasthold enderne i klemmerne. Ret hjulenes plan ind. Spænd kun nok til at undgå slør; kontrollér sætskruernes greb og fri rempassage.
6. Montér to Ø8 × 265 mm Z-stænger (tilskåret fra 300 mm), E11 topkappe og E12 Z-vogn med fire LM8UU. Montér T8x2 messingmøtrik i vognens flange og 608ZZ bundstøtte. Før 244 mm T8x2-spindlen (tilskåret fra 300 mm) gennem møtrikken og forbind motor via 5→8 mm kobling uden tvang eller aksial forspænding. Kontrollér fri bevægelse ved hånddrejning. Brug T8x2 med 2 mm fremføring pr. omdrejning; en T8x8 giver forkert skalering og andre selvlåsningsegenskaber.
7. Fastgør E15 gaffelbakke på Z-vognen, montér pancake-motor, GT2-hjul/rem og E16 gaffelblad. Fasthold remender i bladets lommer med sætskruer. Kontrollér 0–66 mm Y-vandring uden binding. Bladet skal gå frit ind i pallens tunnel før løft; kontrollér kontakt under tunnelloftet og stabil palle ved 3 mm løft.
8. Montér E17–E20 kabelankre og E13/E14 elektronikboks. E21/E22 er sammenføjede CAD-kæder uden dokumenterede ledhængsler: de må ikke antages at være fungerende bevægelige kabelkæder. Afklar fysisk kabelføring før motorprøve. Hold ledninger fri af remme, spindel, klempunkter og pallebane ved alle yderstillinger.
9. Montér seks NC-endestop med mekanisk overvandring før hårde anslag samt IR på gaffel og I/O. Montér paller og pucks efter kalibrering.

## 2. Strøm og ledningsføring

Arbejd spændingsløst. Brug lukket 12 V / 3 A SELV-forsyning, hovedafbryder og 3 A sikring på 12 V-indgangen. Ingen netspændingsarbejde i modellen. Fordel 12 V til TMC2209 VMOT og buck-indgang. Indstil buck til 5 V med multimeter **før** tilslutning til ESP32 5V/VIN (kontrollér det konkrete boards indgang). Fælles GND mellem ESP32, buck, drivere og sensorer. TMC-logik skal være kompatibel med 3,3 V. Tilfør aldrig 5/12 V til GPIO. Afklar USB/VIN-tilbagefødning på det konkrete DevKit før samtidig USB og ekstern forsyning.

| Akse | STEP | DIR | EN, aktiv lav | MIN | MAX |
|---|---:|---:|---:|---:|---:|
| X | 25 | 26 | 27 | 21 | 22 |
| Z | 14 | 13 | 16 | 23 | 4 |
| Y | 17 | 18 | 19 | 32 | 5 |

Pinout er læst fra `06_firmware/esp32/aams_asrs_esp32_firmware.ino`. Brug klassisk ESP32 DevKit; WROVER bruger 16/17 til PSRAM. GPIO5 er strapping-ben: kontrollér boot med endestop tilsluttet.

- Endestop: COM til GND, NC til GPIO. Normal lukket = LOW, aktiveret/afbrudt = HIGH via intern pull-up. Kontrollér hvert signal med `STATUS` og manuel aktivering før bevægelse. En enkelt NC-kreds kan ikke skelne aktivering fra kabelbrud.
- NC-stop SAFE_01: GPIO33 til GND gennem NC-kontakt. Firmware deaktiverer drivere ved åben kreds. Softwarestoppet er ikke en certificeret sikkerhedsfunktion. Giv operatøren let adgang til fysisk afbrydelse af motoreffekt, og afskærm klemsteder.
- IR_FORK = GPIO34, IR_IO = GPIO35. Ingen interne pull-ups: brug 3,3 V-kompatibel push-pull eller ekstern 10 kΩ pull-up til 3V3. Firmware antager LOW ved palle. Verificér med/uden palle.
- Montér 10 kΩ pull-up fra hver EN til 3V3, så drivere er slukket under reset. Forbind motorernes to spolepar efter driverens mærkning; afbryd aldrig motorstik med spænding på.
- TMC2209 anvendes uden UART. Indstil motorstrøm og 1/16 mikrotrin efter det konkrete drivers datablad før drift. Montér driverens anbefalede lokale VMOT-afkobling.
- GPIO36 VMOT-sense er valgfri og deaktiveret (`VMOT_SENSE_FITTED=0`). En eventuel 100 kΩ/33 kΩ deler fra 12 V kræver kontrol af spændingstolerancer og aktivering i kilden. Uden sense ved firmwaren ikke, at motorstrøm er afbrudt: brug `PWR_LOST`, og kræv ny HOME. Genoptag aldrig med gamle koordinater.

## 3. Kalibrering og sekventiel interlock

1. Understøt Z og fjern last. Kontrollér manuelt alle akser, kontaktplaceringer og motorretninger. Tilpas `DIR_INVERT` før homing, hvis nødvendigt. Stop straks ved forkert retning.
2. Tilslut seriel terminal 115200 baud. Kør `STATUS`. Prøv NC-stop: alle drivere skal slippe; understøt Z. `ESTOP_RESET` må ikke udløse bevægelse, og positionen skal blive ukendt.
3. `HOME` kører **Y → Z → X**, én akse ad gangen, med søgning, tilbagetræk og langsom gentagelse. Start kun med fri returvej for gaflen. Y=0 står på aktiv Y_MIN; X hviler ved 60 mm, Z ved 73 mm. X_MIN=58 mm og Y_MAX=68 mm er firmwareantagelser. Z_MIN=72 mm, Z_MAX=243 mm. Indstil kontakter fysisk før forsøg, og bevar reserve til hårde anslag.
4. Kontrollér skalering: X/Y 80 mikrotrin/mm, Z 1600 mikrotrin/mm ved 200 fuldtrin/omdr. og 1/16. Mål fx 100 mm på X/Z og højst 50 mm på Y (Y-vandring er kun 66 mm). Firmware har ingen fri jogkommando: brug kontrolleret testprogram under opsyn ved skalering, og genindlæs derefter driftsfirmware. Ret `MM_PER_REV`/`MICROSTEPS` efter målingen og gentag HOME.
5. Mål reolen fra samme koordinatnul som homing. Firmware: søjler X = 60/140/220 mm; pallehvile Z = 80/155/230 mm; I/O X=340 mm og Z=114,2 mm. Ret `SLOT_X`, `LEVEL_REST_Z`, `IO_X`, `IO_REST_Z` i kilden ved afvigelser; der er ingen gemt kalibreringskommando.
6. Prøv `GOTO C1 L1` og derefter alle ni pladser samt `GOTO IO` uden last. Kontrollér indgangshøjde = hvile +7,5 mm og løftehøjde = hvile +10,5 mm. Bladet skal passere frit og få kontakt før pallen løftes fri. Kontrollér transporthøjden `TRAVEL_Z_MM=100` over hele banen; den er markeret som en antagelse i firmwaren.
7. Normal positionering følger **X → Z → Y**. X/Z må kun transportere med Y helt inde og Y_MIN aktiv. Y må kun gå ud ved en gyldig slotposition. Med Y ude er kun det kontrollerede 3 mm Z-løft/sænk tilladt; ingen X-transport. En fælles lås forhindrer samtidige aksebevægelser.
8. Prøv `PICK C1 L1`: X, Z til indgang, Y ud 66 mm, Z op 3 mm, IR-kontrol, Y ind, Z til transporthøjde. Prøv `PLACE C1 L1`: X, Z til løft, Y ud, Z ned 3 mm, IR-kontrol, Y ind, Z til transport. Gentag ved alle pladser og I/O med tom palle, derefter gradvist op til 250 g nyttelast. Hold hænder ude af arbejdsområdet.

## 4. Fysisk accept før elevdrift

Registrér måling, dato og ansvarlig: fuld vandring uden binding/kabeltræk, hver MIN/MAX og afbrudt ledning, stop under bevægelse, genstart med krav om HOME, korrekt IR-polaritet, stabil pallekontakt og gentagne PICK/PLACE på alle positioner. Prøv kontrolleret strømsvigt med understøtning og 250 g last: Z-nedfald skal være under 1 mm. Selvlåsning må ikke antages alene ud fra T8-betegnelsen eller beregningen. Kontrollér motor-/drivertemperatur og tabte trin ved gentagne cyklusser; firmwaren har ingen encoder. WiFi, MQTT og Modbus er stubs og kan ikke bruges til styring. Firmware er ikke hardwareafprøvet eller kompileringsverificeret i denne afslutning.

## Digital verifikation ved afslutning

Alle 53 STL-filer er watertight med 0 åbne og 0 non-manifold-kanter. STEP består OpenCASCADE-validitet (144 solids). Rev E-gaten består alle fire gates: 51/51 forbundne dele, 0 statiske interferenser over 0,5 mm³, 0 kollisioner i 34 diskrete positioner og kontaktprøve på syv demo-paller. C2L2, C1L3 og C3L3 har ingen demo-palle og springes over i kontaktprøven. De 34 positioner er ikke et bevis for kollisionsfrihed mellem positionerne. Beregnet SF_min = 1,67 mod krav 1,50. Fysisk accept ovenfor er fortsat påkrævet.
