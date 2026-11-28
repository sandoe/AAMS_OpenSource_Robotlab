# Prototype- & Bordtest-Protokol — Clavel Delta Robot (Rev H)

> **Status:** Rev H er 100 % CAD-verificeret (`0,000 mm³` kollision over 190 par & alle 6 IK-positurer), 77-skruers auditeret og analytisk styrkeberegnet ([`styrkeberegning.pdf`](../04_calculations/styrkeberegning.pdf)). Denne protokol bruges ved **første fysiske print og bordtest**.

---

## Fase 1: `Testplade0` — Pasning & Smelteindsatse (Go / No-Go)

| Kontrolpunkt | CAD-mål | Acceptkriterium (fysisk test) | Målt / OK? |
| :--- | :---: | :--- | :---: |
| **`625ZZ`-tap på `DELTA_04`** | `Ø4,90 mm` | `625ZZ` (`Ø5 mm`) glider rent ind uden slør; ingen revner | `[ ]` |
| **`M3×5×4` smelteindsats i `DELTA_05`** | `Ø4,0 × 5,0 mm` | Sidder plant i enden af stangen; `POS3 (SA3T/K)` M3 skrues let i bund | `[ ]` |
| **`POS3 (SA3T/K)` clevis-gaffel (`DELTA_04`)** | `8,00 mm` gab | `POS3 (SA3T/K)` kugleled roterer helt frit omkring `M3×16` + Nyloc | `[ ]` |
| **T-not griberfinger (`DELTA_08`)** | `0,30 mm` frigang | Glider let frem og tilbage i `DELTA_07` uden at falde ud | `[ ]` |

---

## Fase 2: Mekanisk Samling & `0,00°` Kalibrering

| Test | Fremgangsmåde | Acceptkriterium | Målt / OK? |
| :--- | :--- | :--- | :---: |
| **Parallelstænger (`L = 180,0 mm`)** | Mål C-C afstand mellem de 2 `POS3 (SA3T/K)`-kugler på alle 6 stænger | Alle 6 stænger inden for **`180,0 ± 0,3 mm`** (lås m. kontramøtrik!) | `[ ]` |
| **Kontralejer (`625ZZ`)** | Kontrollér at alle 3 `625ZZ` sidder plant mod `2,60 mm` stopskulder | Nul aksialt slør på biceps | `[ ]` |
| **`DELTA_09` `0,00°` nulpunkt** | Aktivér `STATE_CALIB_ZERO_JIG` (`1500 µs`) og spænd 3× centerbolte | Effektor står vandret ved **`Z_eff = 143,7 mm`** (`Z_tcp = 105,7 mm`) | `[ ]` |
| **Fri arbejdsflade** | Bevæg manuelt til alle 3 skåle (`Rød/Grøn/Blå`) | Ingen kollision mod `2020`-søjler eller `DELTA_10` | `[ ]` |

---

## Fase 3: Elektrisk Bring-Up & Sikkerhedstest (`< 24 V DC SELV`)

| Trin | Test | Forventet måling / acceptkriterium | Målt / OK? |
| :---: | :--- | :--- | :---: |
| **1** | **`LM2596S` 5,00 V kalibrering** | Multimeter på `OUT+/OUT-` **FØR** ESP32/W5500: **`5,00 V ± 0,05 V DC`** | `[ ]` |
| **2** | **`PCA9685` I²C detektion** | Serial monitor bekræfter `PCA9685 @ 0x40 OK` (ellers LEDC fallback) | `[ ]` |
| **3** | **`GPIO 26` NC-nødstop & kabelbrud** | Tryk nødstop / afbryd ledning $\Rightarrow$ øjeblikkelig `STATE_ESTOP` (PWM slukket), kræver aktiv reset (`CMD_HOME` / `R` / 2 s knap) | `[ ]` |
| **4** | **50 ms deadman-watchdog** | Afbryd seriel master $\Rightarrow$ `STATE_HOLD_TIMEOUT` inden `50 ms` | `[ ]` |
| **5** | **Pick & Place 3-skåle-cyklus** | Saml `Ø35×18 mm` puck op fra Rød $\rightarrow$ Grøn $\rightarrow$ Blå (`10` gentagelser, `0` tabte pucks) | `[ ]` |
| **6** | **30 min. temperaturtest** | `T_MG996R < 55 °C`, `T_LM2596S < 60 °C`, nul kryb i `DELTA_04`/`DELTA_10` (PETG) | `[ ]` |
