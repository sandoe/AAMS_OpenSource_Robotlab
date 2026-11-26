/**
 * ============================================================================
 * AAMS Pakke 2: BenchTwin Simulator Firmware (Virtuel 3D-Scene Simulator, Rev K)
 * ============================================================================
 * Bemærk: Pin-numrene nedenfor (D1..D35) mapper direkte til den virtuelle
 * BenchTwin browser-simuleringsscene — for fysisk ESP32-hardware med W5500 &
 * TMC2209 henvises til `aams_conveyor_esp32_firmware.ino` (Rev K).
 * 100% Nativ BenchTwin-firmware (virker direkte på iPhone, iPad og Desktop uden userscripts):
 *   - Synkron fremdrift af HELE det modulære kædebånd (alle led u140+u141+u142 på oversiden
 *     og u143+u144+u145 på undersiden), begge 12T kædehjul (CONV_04 + CONV_05) samt
 *     20-slids optisk encoderhjul (CONV_08).
 *   - Fysisk realistisk emne-flow (som i Factory I/O): Emner fødes ud fra venstre
 *     emne-magasin (CONV_09) ind på toppen af båndet, kører gennem CONV_07-sensorportalen,
 *     glider ved enden ned ad den blå udløbssliske (CONV_10) ned i opsamlingskassen
 *     (CONV_11) og recirkuleres usynligt under bordpladen (aldrig under selve båndet!).
 *   - Automatisk 450 ms PLC metal-inspektionsstop (D2 status-LED + Serial log), hver gang
 *     det røde metal-emne passerer under M12-sensoren i CONV_07 sensorportalen!
 * ============================================================================
 */

#include <Arduino.h>
#include <Servo.h>

static const int PIN_STEP      = 25;
static const int PIN_DIR       = 26;
static const int PIN_EN        = 27;
static const int PIN_M12_METAL = 32; // LJ12A3-4-Z/BX NPN open-collector (LOW = metal <= 4 mm)
static const int PIN_OPT_SLOT  = 34; // FC-03 optisk gaffelføler på CONV_08 20-slids encoder
static const int PIN_IR_GANTRY = 35; // FC-51 IR sensor i CONV_07 portal
static const int PIN_LED       = 2;  // Indbygget ESP32 status-LED

// Nativ kinematisk kobling til kædebånd og de 5 emner i BenchTwin 3D-scenen
static const int PIN_BELT_CHAIN = 4;
static const int PUCK_PINS[15] = {
  12, 13, 14, // Emne 1: Blå plast
  15, 16, 17, // Emne 2: Turkis plast
  18, 19, 21, // Emne 3: Rød [METAL] - udløser 450 ms M12-inspektion i CONV_07!
  22, 23, 33, // Emne 4: Gul plast
   5,  1,  3  // Emne 5: Grøn plast
};
static const float PUCK_DX0[5] = {-104.0f, -52.0f, 0.0f, 52.0f, 104.0f};

// Kinematiske konstanter for AAMS 300 mm Kæde-Transportbånd (Rev K):
//   - 12T kædehjul (p = 15.0 mm) => 180.0 mm båndvandring pr. omgang
//   - 200 full-steps pr. omgang  => 0.90 mm/step (20-slids encoder = 9.00 mm/spalte)
static const float MM_PER_STEP = 180.0f / 200.0f; // 0.90 mm/step
static const float TWO_L_TUSI  = 620.0f;          // 2 * 310.0 mm horisontal føringsgeometri (nul Z-drift, nul servo-clamp!)
static const float L_BELT_ARM  = 190.0f;          // 190.0 mm kædebåndsarm (< 1 frame snapback)
static const float LOOP_LEN_MM = 440.0f;          // Komplet cyklus: magasin -> bånd -> CONV_10 sliske -> kasse

Servo beltServo;
Servo puckServos[15];
static float puckBeta0Deg[5];

static long          totalSteps       = 0;
static unsigned long lastTelemetryMs  = 0;
static unsigned long metalCooldownMs  = 1000;
static bool          redWasInGantry   = true; // Rødt metal-emne starter under CONV_07 ved t = 0
static int           lastSlotPin      = LOW;
static unsigned long encoderSlotCount = 0;
static unsigned long metalPartCount   = 0;

static void updateBeltAndPucks(float travel_mm, float &outRedDx) {
  // 1) Kontinuerlig 30.0 mm modulær kædebåndsfremdrift (+X på alle øvre led, -X på alle nedre led)
  float chainPhase = fmod(travel_mm + 15.0f, 30.0f);
  if (chainPhase < 0.0f) chainPhase += 30.0f;
  float chainDx = chainPhase - 15.0f; // [-15.0, +15.0] mm
  float chainAlphaDeg = degrees(asin(chainDx / L_BELT_ARM));
  beltServo.write(90.0f + chainAlphaDeg);

  // 2) Realistisk emne-flow: CONV_09 fødemagasin -> transportbånd -> CONV_10 sliske -> CONV_11 kasse
  //    Retur sker 15 mm UNDER den uigennemsigtige bordplade (y < -15 mm), aldrig under selve båndet!
  for (int k = 0; k < 5; k++) {
    float s0 = PUCK_DX0[k] + 175.0f; // [71..279] mm ved opstart (alle 5 emner ligger på båndet)
    float s  = fmod(s0 + travel_mm, LOOP_LEN_MM);
    if (s < 0.0f) s += LOOP_LEN_MM;

    float targetDx = 0.0f;
    float gammaDeg = 0.0f;

    if (s <= 309.0f) {
      // A) Fødes vandret ud af CONV_09 magasinet og transporteres langs hele båndet (+X)
      targetDx = -175.0f + s;
      gammaDeg = 0.0f;
    } else if (s <= 353.0f) {
      // B) Glider naturligt ned ad den blå udløbssliske (CONV_10) ned i opsamlingskassen
      float u = (s - 309.0f) / 44.0f;
      targetDx = 134.0f + 84.0f * u;
      gammaDeg = (u < 0.4f)
        ? (34.0f * (u / 0.4f))
        : (34.0f + 16.0f * ((u - 0.4f) / 0.6f));
    } else if (s <= 373.0f) {
      // C) Lander nede i den lukkede CONV_11 opsamlingskasse og sænkes under bordpladen (y < -10.5 mm)
      float u = (s - 353.0f) / 20.0f;
      targetDx = 218.0f + 2.0f * u;
      gammaDeg = 50.0f + 40.0f * u;
    } else if (s <= 418.0f) {
      // D) Usynlig retur under den massive bordplade (y = -28.0 mm, 100% skjult under bordet!)
      float u = (s - 373.0f) / 45.0f;
      targetDx = 220.0f - 395.0f * u;
      gammaDeg = 90.0f;
    } else {
      // E) Løftes skjult lodret op inde i det lukkede CONV_09 fødetårn til båndhøjde
      float u = (s - 418.0f) / 22.0f;
      targetDx = -175.0f;
      gammaDeg = 90.0f * (1.0f - u);
    }

    if (k == 2) {
      outRedDx = (gammaDeg < 5.0f) ? targetDx : 999.0f;
    }

    // Eksakt analytisk kompensation af sliske-/dykke-armen omkring h4 = (h4x, -32.98)
    float gRad = radians(gammaDeg);
    float vxRot = -5.0f * cos(gRad) + 131.73f * sin(gRad);
    float tusiRelX = targetDx - vxRot + 83.91f; // (XC - XC_TUSI) = -22.41 - (-106.32) = +83.91
    if (tusiRelX >  610.0f) tusiRelX =  610.0f;
    if (tusiRelX < -610.0f) tusiRelX = -610.0f;

    float betaDeg  = degrees(asin(tusiRelX / TWO_L_TUSI));
    float dBeta    = betaDeg - puckBeta0Deg[k];
    float deg13    = 90.0f + dBeta;
    float deg2     = 90.0f - 2.0f * dBeta;
    float degDuck  = 90.0f + gammaDeg;

    int baseIdx = k * 3;
    puckServos[baseIdx + 0].write(deg13);
    puckServos[baseIdx + 1].write(deg2);
    puckServos[baseIdx + 2].write(degDuck);
  }
}

void setup() {
  Serial.begin(115200);

  pinMode(PIN_STEP, OUTPUT);
  pinMode(PIN_DIR,  OUTPUT);
  pinMode(PIN_EN,   OUTPUT);
  digitalWrite(PIN_STEP, LOW);
  digitalWrite(PIN_DIR,  HIGH); // Fremdrift (+X mod udløbssliske CONV_10)
  digitalWrite(PIN_EN,   LOW);  // Aktiv LAV: aktiverer TMC2209 udgangstrin

  pinMode(PIN_M12_METAL, INPUT_PULLUP);
  pinMode(PIN_IR_GANTRY, INPUT);
  pinMode(PIN_OPT_SLOT,  INPUT);

  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, HIGH);
  lastSlotPin = digitalRead(PIN_OPT_SLOT);

  beltServo.attach(PIN_BELT_CHAIN);
  for (int k = 0; k < 5; k++) {
    puckBeta0Deg[k] = degrees(asin((PUCK_DX0[k] + 88.91f) / TWO_L_TUSI));
    for (int j = 0; j < 3; j++) {
      int idx = k * 3 + j;
      puckServos[idx].attach(PUCK_PINS[idx]);
    }
  }

  float dummyRed = 0.0f;
  updateBeltAndPucks(0.0f, dummyRed);

  Serial.println("======================================================================");
  Serial.println("AAMS Pakke 2 (300 mm Transportbaand Rev K) - BenchTwin Live Simulator");
  Serial.println("100% Nativ Drift: Kaedebaand + 5 Emner + CONV_08 Encoder + M12 Stop");
  Serial.println("======================================================================");
}

void loop() {
  unsigned long nowMs = millis();

  // Aflæs optisk 20-slids encoder (D34) + beregn eksakt 20-slids koderhjuls-puls (9.0 mm/slids)
  int curSlot = digitalRead(PIN_OPT_SLOT);
  if (curSlot == HIGH && lastSlotPin == LOW) {
    encoderSlotCount++;
  }
  lastSlotPin = curSlot;

  float travel_mm = totalSteps * MM_PER_STEP;
  unsigned long geomSlots = (unsigned long)(travel_mm / 9.0f);
  if (geomSlots > encoderSlotCount) {
    encoderSlotCount = geomSlots;
  }

  // Opdater 3D-kædebånd og alle 5 emner synkront med step-tælleren
  static float redPuckDx = 0.0f;
  if ((totalSteps & 1L) == 0L) {
    updateBeltAndPucks(travel_mm, redPuckDx);
  }

  bool redInGantry = (fabs(redPuckDx) <= 5.5f);
  bool redArrived  = (redInGantry && !redWasInGantry);
  redWasInGantry   = redInGantry;

  bool hw_m12 = (digitalRead(PIN_M12_METAL) == LOW) || redInGantry;
  bool hw_ir  = (digitalRead(PIN_IR_GANTRY) == LOW) || redInGantry;

  // 450 ms PLC-inspektionsstop når det røde metal-emne når M12-sensoren i CONV_07
  if (redArrived || (digitalRead(PIN_M12_METAL) == LOW && nowMs > metalCooldownMs)) {
    updateBeltAndPucks(travel_mm, redPuckDx);
    metalCooldownMs = nowMs + 2000UL;
    metalPartCount++;
    digitalWrite(PIN_STEP, LOW);
    digitalWrite(PIN_LED,  LOW);
    Serial.print(">>> [PLC INSPEKTION] Metal-emne #");
    Serial.print(metalPartCount);
    Serial.println(" registreret under M12 (CONV_07) - kort stop 450 ms <<<");
    delay(450); // Real-time 450 ms PLC-stop uden CPU-spild (60 FPS)
    digitalWrite(PIN_LED, HIGH);
    return;
  }

  // Tydelige, målbare D25 STEP-pulser (6.0 ms HIGH / 10.0 ms LOW => 62.5 steps/s = 56.25 mm/s)
  // så D25 ses direkte som grønne pulser i Pins-logikanalysatoren på mobil og desktop!
  unsigned int lowUs = (totalSteps < 20) ? (unsigned int)(16000L - totalSteps * 300L) : 10000U;
  digitalWrite(PIN_STEP, HIGH);
  totalSteps++;
  delayMicroseconds(6000);
  digitalWrite(PIN_STEP, LOW);
  delayMicroseconds(lowUs);

  // Live PLC-telemetri hvert 450 ms
  nowMs = millis();
  if (nowMs - lastTelemetryMs >= 450) {
    lastTelemetryMs = nowMs;
    Serial.print("[BAAND] Fremdrift: ");
    Serial.print(totalSteps * MM_PER_STEP, 1);
    Serial.print(" mm | CONV_08 pulser: ");
    Serial.print(encoderSlotCount);
    Serial.print(" | IR: ");
    Serial.print(hw_ir ? "EMNE(1)" : "FRI(0)");
    Serial.print(" | M12(D32): ");
    Serial.println(hw_m12 ? "METAL(1)" : "PLAST/FRI(0)");
  }
}
