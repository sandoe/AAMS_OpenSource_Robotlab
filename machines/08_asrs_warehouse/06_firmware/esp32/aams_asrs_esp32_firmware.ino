/*
 * ============================================================================
 *  AAMS Machine 8 - AS/RS reolloefter (3x3 reol + I/O-station)
 *  ESP32 Arduino-firmware  -  STEP/DIR/EN (3x NEMA17 + 3x TMC2209)
 * ============================================================================
 *  Revision : Rev E  /  FW 0.1.0  (2026-12-19)  - FOERSTE UDKAST, IKKE TESTET
 *             PAA HARDWARE
 *  Licens   : MIT
 *  Forfatter: Aarhus Maskinmesterskole (AAMS) - Tri-Model Swarm
 *  Kilde    : _generator/asrs_params.yaml (axes, electrical, protocol, rack,
 *             io_station, pallet)
 *
 *  HVAD ER IMPLEMENTERET (i koden)
 *   - Egen trapezprofil (heltals-faseakkumulator) i en 40 kHz hardware-timer-ISR
 *     (kerne 1). Ingen eksterne biblioteker (ingen AccelStepper).
 *   - Noedstop (NC, GPIO33) overvaages i ISR hver 25 us: alle EN-ben gaar high
 *     (driver slukket) straks, aktiv bevaegelse afbrydes, POSITION_UNKNOWN.
 *   - Haard sekventiel interlock X -> Z -> Y i moveAxisExclusive() med
 *     axisBusy-guard: kun EN akse ad gangen; X/Z kun med Y=0 (Y_MIN aktiv);
 *     Y kun paa gyldig slot-pose; Z med Y udstrakt kun som loeft/saenk <= 3 mm.
 *     Regelbrud afvises og giver FAULT.
 *   - Homing Y -> Z -> X: hurtig soegning, tilbagetraekning, langsom soegning,
 *     timeout, endestop paa forkert side = FAULT.
 *   - Soft limits efter homing: X 60..340, Z 73..241, Y 0..66 mm.
 *   - Slot-tabel 3x3 + I/O, PICK/PLACE-sekvenser med IR-palleverifikation.
 *   - Handshake-tilstandsmaskine IDLE/RESERVE/READY/TRANSFER/VERIFY/COMMIT/
 *     RELEASE/FAULT.
 *   - Seriel kommandolinje (115200 baud): HOME, GOTO, PICK, PLACE, STATUS,
 *     ESTOP_RESET (+ HELP).
 *
 *  STUBS / IKKE IMPLEMENTERET
 *   - WiFi, Modbus TCP (502) og MQTT (aams/asrs/#) er KUN stubs (se
 *     networkStubBegin()/networkStubPoll()). De goer INTET.
 *   - TMC2209 UART (strom, StealthChop, stall-detektion) bruges ikke. Mikrotrin
 *     og motorstroem saettes hardwaremaessigt (MS1/MS2, Vref).
 *   - Motorstroem-tab (hovedafbryder) kan KUN detekteres hvis der monteres en
 *     spaendingsdeler paa 12 V til VMOT_SENSE_PIN (ikke i nuvaerende BOM,
 *     VMOT_SENSE_FITTED=0). Uden den kan firmwaren ikke se hovedafbryderen;
 *     brug da kommandoen PWR_LOST, eller (bedre) monter delerne.
 *   - Tabte trin kan ikke detekteres (ingen encoder/stall-detektion).
 *   - En enkelt NC-kontakt kan ikke skelne "aktiveret" fra "traad knaekket".
 *     Kabelbrud fanges kun via plausibilitet (begge endestop aaben, endestop
 *     aktivt paa forkert position, endestop ikke fundet inden timeout).
 *
 *  KRAEVER FYSISK ACCEPT (ikke verificeret af denne fil)
 *   1. Z self-lock-test: < 1 mm nedfald ved stroemsvigt med 250 g last (T8x2).
 *   2. Endestop-polaritet (NC til GND, aaben = udloest) og placering:
 *      X_MIN-kontaktens position (X_MIN_SWITCH_MM = 58 er ANTAGET), Y_MAX-
 *      kontakt (Y_MAX_SWITCH_MM = 68 ANTAGET).
 *   3. Mikrotrin-kalibrering: MS1/MS2 skal give 1/16 (TMC2209 standalone: begge
 *      HIGH = 16 - kontroller mod din boards datablad), maal 100 mm pr. akse og
 *      ret STEPS_PER_MM / DIR_INVERT. Vref/motorstroem indstilles hardwaremaessigt.
 *   4. TRAVEL_Z_MM (100 mm, ANTAGET) skal kontrolleres mod CAD.
 *   5. IR-sensorernes polaritet og raekkevidde (IR_ACTIVE_LEVEL).
 *   6. Z-hastighed 8 mm/s = 12 800 mikrotrin/s er grænsen for denne ISR-
 *      opløsning (se tick-kommentar). Verificer at motoren ikke taber trin.
 *   7. Pull-up (10 k mod 3V3) paa EN-benene, saa drivere er slukket under boot/reset.
 *
 * ----------------------------------------------------------------------------
 *  PIN-TABEL (ESP32 DevKit, 30/38 pin). Undgaaet: strapping 0/2/12/15, flash 6-11.
 * ----------------------------------------------------------------------------
 *   Signal        GPIO  Note
 *   X_STEP         25
 *   X_DIR          26
 *   X_EN           27   aktiv LAV (TMC2209 /EN)
 *   Z_STEP         14
 *   Z_DIR          13
 *   Z_EN           16   (ikke paa WROVER - PSRAM bruger 16/17)
 *   Y_STEP         17   (ikke paa WROVER)
 *   Y_DIR          18
 *   Y_EN           19
 *   X_MIN          21   NC mikroswitch -> GND, INPUT_PULLUP, aaben = udloest
 *   X_MAX          22
 *   Z_MIN          23
 *   Z_MAX           4
 *   Y_MIN          32
 *   Y_MAX           5   NB: GPIO5 er et "svagt" strapping-ben (SDIO-timing); skal
 *                       ikke holdes lavt ved boot for 1.8V-flash - normalt
 *                       uden betydning for DevKit, men noteret.
 *   ESTOP (SAFE_01)33   NC -> GND, INPUT_PULLUP, aaben/afbrudt = NOEDSTOP
 *   IR_FORK        34   input-only, INGEN intern pull-up: brug sensor med
 *                       push-pull udgang eller ekstern 10 k pull-up
 *   IR_IO          35   som ovenfor
 *   VMOT_SENSE     36   (valgfri, input-only) 12 V -> 100k/33k deler -> HIGH=OK
 *   GPIO1/3 = USB-seriel (bruges til kommandolinjen).
 * ============================================================================
 */

#include <Arduino.h>
#include "driver/gpio.h"

// ---------------------------------------------------------------------------
//  Pins
// ---------------------------------------------------------------------------
enum Axis : uint8_t { AX_X = 0, AX_Z = 1, AX_Y = 2, AX_COUNT = 3 };  // raekkefoelge X -> Z -> Y

static const int8_t PIN_STEP[AX_COUNT] = { 25, 14, 17 };
static const int8_t PIN_DIR [AX_COUNT] = { 26, 13, 18 };
static const int8_t PIN_EN  [AX_COUNT] = { 27, 16, 19 };
static const int8_t PIN_MIN [AX_COUNT] = { 21, 23, 32 };
static const int8_t PIN_MAX [AX_COUNT] = { 22,  4,  5 };
static const int8_t PIN_ESTOP   = 33;   // SAFE_01
static const int8_t PIN_IR_FORK = 34;
static const int8_t PIN_IR_IO   = 35;

#define VMOT_SENSE_FITTED 0
static const int8_t PIN_VMOT_SENSE = 36;

static const int ENDSTOP_OPEN_LEVEL = HIGH;   // NC + pull-up: aaben kreds = HIGH = udloest
static const int IR_ACTIVE_LEVEL    = LOW;    // ANTAGET: LOW = palle set (verificer)

// ---------------------------------------------------------------------------
//  Mekanik / drev
// ---------------------------------------------------------------------------
static const float FULL_STEPS_REV = 200.0f;
static const float MICROSTEPS     = 16.0f;
//   X : GT2 20T = 40 mm/omdr  -> 3200/40 = 80 mikrotrin/mm
//   Z : T8x2    =  2 mm/omdr  -> 3200/2  = 1600 mikrotrin/mm
//   Y : GT2 20T = 40 mm/omdr  -> 80 mikrotrin/mm
static const float MM_PER_REV[AX_COUNT]  = { 40.0f, 2.0f, 40.0f };
static const bool  DIR_INVERT[AX_COUNT]  = { false, false, false };   // kalibreres fysisk
static const char* const AX_NAME[AX_COUNT] = { "X", "Z", "Y" };

// Hastigheder / acceleration (fra asrs_params.yaml)
static const float V_MAX[AX_COUNT]   = { 90.0f, 8.0f, 60.0f };        // mm/s
static const float ACC[AX_COUNT]     = { 400.0f, 40.0f, 300.0f };     // mm/s^2
static const float V_START[AX_COUNT] = { 3.0f, 1.0f, 3.0f };          // mm/s (start/slut-hastighed)

/*  Step-rate-udregning (mikrotrin/s):
 *   X: 90 mm/s / 40 mm/omdr = 2.25 omdr/s * 200 * 16 =  7 200 trin/s  (80 trin/mm)
 *   Y: 60 mm/s / 40 mm/omdr = 1.5  omdr/s * 200 * 16 =  4 800 trin/s
 *   Z:  8 mm/s /  2 mm/omdr = 4    omdr/s * 200 = 800 fuldtrin/s * 16 = 12 800 trin/s
 *   Z-acc: 40 mm/s^2 * 1600 = 64 000 trin/s^2.
 *  ISR-tick 40 kHz (25 us). Max ét trin pr. tick, og STEP-pulsen er ét tick bred,
 *  saa teoretisk loft er 20 kHz; vi begraenser til MAX_STEP_RATE = 20 000.
 *  Trin-tidspunkter kvantiseres til 25 us (Z ved 12.8 kHz: periode 78 us =>
 *  synlig jitter, kan give lyd/vibration. Z koeres derfor kun med fuld fart ved
 *  lange fri loeb; loeft/indsaet bruger lavere hastighed).                       */
static const uint32_t TICK_HZ        = 40000;
static const float    MAX_STEP_RATE  = 20000.0f;
static const double   INC_PER_SPS    = 4294967296.0 / (double)TICK_HZ;   // faseinkrement pr. trin/s

static inline float stepsPerMm(uint8_t a) { return FULL_STEPS_REV * MICROSTEPS / MM_PER_REV[a]; }

// Soft limits (efter homing)
static const float SOFT_MIN[AX_COUNT] = { 60.0f, 73.0f, 0.0f };
static const float SOFT_MAX[AX_COUNT] = { 340.0f, 241.0f, 66.0f };
static const float Y_STROKE_MM = 66.0f;

// Endestop-kontaktpositioner (Z fra krav; X/Y ANTAGET)
static const float X_MIN_SWITCH_MM = 58.0f;   // ANTAGET - tilbagetraek til 60
static const float Z_MIN_SWITCH_MM = 72.0f;   //  -> back-off til 73
static const float Z_MAX_SWITCH_MM = 243.0f;  //  -> soft max 241
static const float Y_MAX_SWITCH_MM = 68.0f;   // ANTAGET (kun dokumentation)

// Slot-geometri
static const float SLOT_X[3]      = { 60.0f, 140.0f, 220.0f };
static const float LEVEL_REST_Z[3] = { 80.0f, 155.0f, 230.0f };
static const float IO_X = 340.0f, IO_REST_Z = 114.2f;
static const float Z_ENTRY_OFS = 7.5f;    // gaffelblad inde i palletunnel (1.5 mm under loft)
static const float Z_LIFT_OFS  = 10.5f;   // +3.0 mm loeft => pallen frigoeres 1.5 mm
static const float MAX_LIFT_MM = 3.0f;    // eneste tilladte Z-bevaegelse med Y udstrakt
static const float TRAVEL_Z_MM = 100.0f;  // ANTAGET rejse-Z (Y=0) - kontroller mod CAD
static const float POSE_TOL_MM = 0.1f;
static const float Y_RACK_SPEED = 40.0f;  // mm/s ind/ud af reol
static const float Z_LIFT_SPEED = 3.0f;   // mm/s loeft/saenk

// Homing-parametre pr. akse
struct HomeCfg { float fastV, slowV, backoff, switchMm, restMm, maxSeekMm; };
static const HomeCfg HOME_CFG[AX_COUNT] = {
  /* X */ { 40.0f, 8.0f, 3.0f, X_MIN_SWITCH_MM, 60.0f, 360.0f },
  /* Z */ {  5.0f, 1.5f, 3.0f, Z_MIN_SWITCH_MM, 73.0f, 260.0f },
  /* Y */ { 20.0f, 5.0f, 3.0f, 0.0f,            0.0f,   90.0f },   // Y: stopper PAA kontakten, Y=0 = Y_MIN aktiv
};
static const float Y_ZERO_CREEP_MM = 2.0f;   // max soegning efter retur til Y=0

// ---------------------------------------------------------------------------
//  Slots
// ---------------------------------------------------------------------------
static const int SLOT_COUNT = 10;     // 0..8 = reol (col*3+lvl), 9 = I/O-station
static const int SLOT_IO = 9;
struct Slot { float x, restZ; };
static Slot slots[SLOT_COUNT];
static inline float slotEntryZ(int i) { return slots[i].restZ + Z_ENTRY_OFS; }
static inline float slotLiftZ (int i) { return slots[i].restZ + Z_LIFT_OFS; }
enum Occ : uint8_t { OCC_UNKNOWN = 0, OCC_EMPTY, OCC_FULL };
static Occ occupancy[SLOT_COUNT];

// ---------------------------------------------------------------------------
//  Tilstande
// ---------------------------------------------------------------------------
enum HsState : uint8_t { HS_IDLE, HS_RESERVE, HS_READY, HS_TRANSFER, HS_VERIFY, HS_COMMIT, HS_RELEASE, HS_FAULT };
static const char* const HS_NAME[] = { "IDLE","RESERVE","READY","TRANSFER","VERIFY","COMMIT","RELEASE","FAULT" };
static HsState hs = HS_IDLE;

enum FaultCode : uint8_t { F_NONE, F_ESTOP, F_INTERLOCK, F_SOFTLIMIT, F_ENDSTOP, F_TIMEOUT, F_HOMING,
                           F_PALLET, F_CONFIG, F_POWER, F_STATE };
static const char* const FAULT_NAME[] = { "NONE","ESTOP","INTERLOCK","SOFTLIMIT","ENDSTOP","TIMEOUT","HOMING",
                                          "PALLET","CONFIG","POWER","STATE" };
static FaultCode faultCode = F_NONE;
static char faultMsg[96] = "";

static volatile bool posKnown[AX_COUNT] = { false, false, false };   // POSITION_UNKNOWN naar false
static volatile int32_t posSteps[AX_COUNT] = { 0, 0, 0 };
static bool driversEnabled = false;
static bool heldPallet = false;       // sekvens-bogholderi (IR er sandheden)
static int  reservedSlot = -1;

// ---------------------------------------------------------------------------
//  ISR-delt bevaegelsestilstand
// ---------------------------------------------------------------------------
enum MoveResult : uint8_t { R_RUNNING = 0, R_DONE, R_HIT, R_LIMIT, R_ESTOP, R_TIMEOUT };
struct MoveState {
  volatile bool     active;
  volatile bool     pulseHigh;
  volatile uint8_t  result;
  volatile uint8_t  axis;
  volatile int8_t   stepPin, stopPin, fault0, fault1;
  volatile int8_t   dirSign;
  volatile uint32_t phase, inc, incMax, incMin, dInc;
  volatile int32_t  total, done, decStart;
};
static MoveState mv;
static volatile bool estopFlag = false;       // saettes af ISR, nulstilles af ESTOP_RESET
static bool estopHandled = false;
static hw_timer_t* stepTimer = nullptr;
static volatile bool vmotLostFlag = false;

static inline bool IRAM_ATTR rdPin(int8_t p) { return gpio_get_level((gpio_num_t)p) != 0; }

void IRAM_ATTR onStepTick() {
  if (mv.pulseHigh) { gpio_set_level((gpio_num_t)mv.stepPin, 0); mv.pulseHigh = false; }

  if (rdPin(PIN_ESTOP)) {                 // NC aaben = udloest (inkl. kabelbrud)
    if (!estopFlag) {
      for (int i = 0; i < AX_COUNT; i++) gpio_set_level((gpio_num_t)PIN_EN[i], 1);   // drivere fra
      estopFlag = true;
    }
    if (mv.active) { mv.result = R_ESTOP; mv.active = false; }
    return;
  }
#if VMOT_SENSE_FITTED
  if (!rdPin(PIN_VMOT_SENSE)) {
    if (!vmotLostFlag) { vmotLostFlag = true; }
    if (mv.active) { mv.result = R_ESTOP; mv.active = false; }
    return;
  }
#endif
  if (!mv.active) return;

  if (mv.stopPin >= 0 && rdPin(mv.stopPin)) { mv.result = R_HIT; mv.active = false; return; }
  if ((mv.fault0 >= 0 && rdPin(mv.fault0)) || (mv.fault1 >= 0 && rdPin(mv.fault1))) {
    mv.result = R_LIMIT; mv.active = false; return;
  }

  uint32_t ph = mv.phase + mv.inc;
  bool carry = ph < mv.phase;
  mv.phase = ph;
  if (carry) {
    gpio_set_level((gpio_num_t)mv.stepPin, 1);
    mv.pulseHigh = true;
    posSteps[mv.axis] = posSteps[mv.axis] + mv.dirSign;
    mv.done = mv.done + 1;
    if (mv.done >= mv.total) { mv.result = R_DONE; mv.active = false; return; }
  }
  // trapezprofil (heltal): accelerer til decStart, decelerer derefter
  if (mv.done >= mv.decStart) {
    uint32_t i = mv.inc;
    mv.inc = (i > mv.incMin + mv.dInc) ? (i - mv.dInc) : mv.incMin;
  } else if (mv.inc < mv.incMax) {
    uint32_t i = mv.inc + mv.dInc;
    mv.inc = (i > mv.incMax) ? mv.incMax : i;
  }
}

// ---------------------------------------------------------------------------
//  Hjaelpere: endestop, IR, drivere
// ---------------------------------------------------------------------------
static inline bool isOpen(int8_t pin) { return digitalRead(pin) == ENDSTOP_OPEN_LEVEL; }
static inline bool estopPressed()      { return digitalRead(PIN_ESTOP) == ENDSTOP_OPEN_LEVEL; }

static bool irDetect(int8_t pin) {      // debounce: 5 ens aflaesninger over ~20 ms
  for (int attempt = 0; attempt < 10; attempt++) {      // max ~250 ms; ustabil signal => "ikke detekteret"
    int level = digitalRead(pin);
    bool stable = true;
    for (int i = 0; i < 4; i++) { delay(5); if (digitalRead(pin) != level) { stable = false; break; } }
    if (stable) return level == IR_ACTIVE_LEVEL;
    delay(10);
  }
  return false;
}
static bool palletOnFork() { return irDetect(PIN_IR_FORK); }
static bool palletAtIO()   { return irDetect(PIN_IR_IO); }

static void driversOff() { for (int i = 0; i < AX_COUNT; i++) digitalWrite(PIN_EN[i], HIGH); driversEnabled = false; }
static bool driversOn() {
  if (estopFlag || estopPressed()) return false;
  for (int i = 0; i < AX_COUNT; i++) digitalWrite(PIN_EN[i], LOW);
  driversEnabled = true;
  delay(100);                    // driver-settling
  return true;
}
static inline float posMm(uint8_t a) { return (float)posSteps[a] / stepsPerMm(a); }
static inline long  mmToSteps(uint8_t a, float mm) { return lroundf(mm * stepsPerMm(a)); }
static inline bool  allKnown() { return posKnown[AX_X] && posKnown[AX_Z] && posKnown[AX_Y]; }

// ---------------------------------------------------------------------------
//  FAULT
// ---------------------------------------------------------------------------
static void invalidatePositions() { for (int i = 0; i < AX_COUNT; i++) posKnown[i] = false; }

static void setFault(FaultCode code, const char* msg) {
  mv.active = false;                       // stop step-generering
  driversOff();
  invalidatePositions();                   // konservativt: efter FAULT kraeves re-homing
  if (hs != HS_FAULT) {
    faultCode = code;
    snprintf(faultMsg, sizeof(faultMsg), "%s", msg);
    hs = HS_FAULT;
    reservedSlot = -1;
    Serial.printf("!FAULT %s: %s\n", FAULT_NAME[code], msg);
  }
}

// ---------------------------------------------------------------------------
//  Stubs: WiFi / Modbus TCP / MQTT  (IKKE IMPLEMENTERET)
// ---------------------------------------------------------------------------
static void networkStubBegin() {
  // STUB: Her skal WiFi (klasse-AP), Modbus TCP port 502 (holding registers) og
  // MQTT aams/asrs/# initialiseres. Intet af dette er implementeret.
  Serial.println("[STUB] WiFi/Modbus TCP/MQTT er IKKE implementeret - kun seriel kommandolinje.");
}
static void networkStubPoll() { /* STUB: ingen netvaerks-service */ }

// ---------------------------------------------------------------------------
//  Interlock-hjaelp
// ---------------------------------------------------------------------------
enum MoveKind : uint8_t {
  MK_TRAVEL,          // X eller Z med Y=0
  MK_LIFT,            // Z <= 3 mm med Y udstrakt (entry<->lift)
  MK_Y_EXTEND_EMPTY,  // Y 0->66 ved Z_entry (pick)
  MK_Y_EXTEND_LOADED, // Y 0->66 ved Z_lift (place, palle paa gaffel)
  MK_Y_RETRACT,       // Y 66->0
  MK_HOME_SEEK,       // relativ soegning mod MIN-kontakt
  MK_HOME_BACKOFF     // relativ bevaegelse vaek fra kontakt
};

static bool yRetracted() {
  return posKnown[AX_Y] && labs(posSteps[AX_Y]) <= 4 && isOpen(PIN_MIN[AX_Y]);   // Y_MIN aktiv (NC aaben)
}
static bool yExtended() {
  return posKnown[AX_Y] && labs(posSteps[AX_Y] - mmToSteps(AX_Y, Y_STROKE_MM)) <= 4;
}

// Finder slot hvor X og Z staar stille paa gyldig pose. zIsLift=true hvis Z=lift.
static int slotAtPose(bool* zIsLift) {
  if (!posKnown[AX_X] || !posKnown[AX_Z]) return -1;
  float x = posMm(AX_X), z = posMm(AX_Z);
  for (int i = 0; i < SLOT_COUNT; i++) {
    if (fabsf(x - slots[i].x) > POSE_TOL_MM) continue;
    if (fabsf(z - slotEntryZ(i)) <= POSE_TOL_MM) { *zIsLift = false; return i; }
    if (fabsf(z - slotLiftZ(i))  <= POSE_TOL_MM) { *zIsLift = true;  return i; }
  }
  return -1;
}

// Returnerer nullptr hvis tilladt, ellers aarsag.
static const char* checkInterlock(uint8_t ax, MoveKind k, float arg) {
  const bool homing = (k == MK_HOME_SEEK || k == MK_HOME_BACKOFF);
  if (!homing && !allKnown()) return "POSITION_UNKNOWN - HOME kraeves";

  if (ax == AX_Y) {
    if (homing) return nullptr;     // Y homes FOERST; ingen anden akse kan bevaege sig (axisBusy)
    bool zLift = false;
    int s = slotAtPose(&zLift);
    if (s < 0) return "Y kun naar X og Z staar paa gyldig slot-pose";
    switch (k) {
      case MK_Y_EXTEND_EMPTY:
        if (fabsf(arg - Y_STROKE_MM) > 0.001f) return "Y-udstraek skal vaere 66 mm";
        if (!yRetracted()) return "Y-udstraek kraever Y=0 og Y_MIN aktiv";
        if (zLift) return "Y-udstraek (pick) kun ved Z_entry";
        return nullptr;
      case MK_Y_EXTEND_LOADED:
        if (fabsf(arg - Y_STROKE_MM) > 0.001f) return "Y-udstraek skal vaere 66 mm";
        if (!yRetracted()) return "Y-udstraek kraever Y=0 og Y_MIN aktiv";
        if (!zLift) return "Y-udstraek (place) kun ved Z_lift";
        if (!palletOnFork()) return "Y-udstraek (place) kraever palle paa gaffel (IR)";
        return nullptr;
      case MK_Y_RETRACT:
        if (fabsf(arg) > 0.001f) return "Y-retur skal til 0";
        if (!yExtended()) return "Y-retur kraever Y udstrakt";
        return nullptr;
      default: return "ugyldig Y-bevaegelsestype";
    }
  }

  // X eller Z
  if (homing) {
    if (!posKnown[AX_Y]) return "Y skal homes foer X/Z";
    if (!yRetracted()) return "X/Z-homing kraever Y=0 (Y_MIN aktiv)";
    return nullptr;
  }
  if (k == MK_TRAVEL) {
    if (!yRetracted()) return "X/Z flyttes kun naar Y er fuldt tilbagetrukket (Y_MIN aktiv)";
    return nullptr;
  }
  if (k == MK_LIFT && ax == AX_Z) {
    if (!yExtended()) return "Z-loeft kraever Y udstrakt (ellers brug TRAVEL)";
    bool zLift = false;
    int s = slotAtPose(&zLift);
    if (s < 0) return "Z-loeft kun fra gyldig slot-pose";
    float want = zLift ? slotEntryZ(s) : slotLiftZ(s);
    if (fabsf(arg - want) > POSE_TOL_MM) return "Z-loeft kun mellem Z_entry og Z_lift";
    if (fabsf(arg - posMm(AX_Z)) > MAX_LIFT_MM + 0.001f) return "Z-loeft > 3 mm med Y udstrakt";
    return nullptr;
  }
  return "bevaegelse ville bryde X->Z->Y-interlock";
}

// ---------------------------------------------------------------------------
//  Lav-niveau: planlaeg og koer ét trapezprofil (kun kaldt fra moveAxisExclusive)
// ---------------------------------------------------------------------------
static void serviceBackground();

static uint8_t runRaw(uint8_t ax, long delta, float vMaxMmS, float vStartMmS,
                      int8_t stopPin, int8_t f0, int8_t f1) {
  const float spm = stepsPerMm(ax);
  float vm = fminf(vMaxMmS * spm, MAX_STEP_RATE);                 // trin/s
  float vs = fminf(vStartMmS * spm, vm);
  float a  = ACC[ax] * spm;                                       // trin/s^2
  long total = labs(delta);
  long accSteps = (long)((vm * vm - vs * vs) / (2.0f * a));
  if (total < 2 * accSteps) accSteps = total / 2;                 // trekantprofil

  float dist = (float)total / spm;
  uint32_t timeoutMs = (uint32_t)((dist / (vm / spm) + 2.0f * (vm / spm) / ACC[ax]) * 1500.0f + 2000.0f);

  digitalWrite(PIN_DIR[ax], ((delta > 0) != DIR_INVERT[ax]) ? HIGH : LOW);
  delayMicroseconds(50);

  mv.active = false;
  mv.axis = ax; mv.stepPin = PIN_STEP[ax]; mv.dirSign = (delta > 0) ? 1 : -1;
  mv.stopPin = stopPin; mv.fault0 = f0; mv.fault1 = f1;
  mv.phase = 0;
  mv.incMin = (uint32_t)(vs * INC_PER_SPS);
  mv.incMax = (uint32_t)(vm * INC_PER_SPS);
  mv.inc    = mv.incMin;
  mv.dInc   = (uint32_t)((double)a * INC_PER_SPS / (double)TICK_HZ);
  mv.total = (int32_t)total; mv.done = 0; mv.decStart = (int32_t)(total - accSteps);
  mv.result = R_RUNNING;
  __sync_synchronize();
  mv.active = true;

  uint32_t t0 = millis();
  while (mv.active) {
    if (millis() - t0 > timeoutMs) { mv.active = false; return R_TIMEOUT; }
    serviceBackground();           // seriel + noedstop-flag; WiFi-watchdog fodres via vTaskDelay
    vTaskDelay(1);
  }
  __sync_synchronize();
  return mv.result;
}

static portMUX_TYPE axisMux = portMUX_INITIALIZER_UNLOCKED;
static volatile bool axisBusy = false;     // mutex-agtig guard: kun ÉN akse ad gangen, nogensinde
static volatile uint8_t busyAxis = 0;
static bool lastHit = false;               // sidste HOME_SEEK / Y_RETRACT ramte kontakten

static bool moveLocked(uint8_t ax, MoveKind k, float arg, float vMax);

/*  moveAxisExclusive: ENESTE vej til bevaegelse. Blokerer til faerdig/fejl.
 *   TRAVEL/LIFT/Y_*: arg = absolut maal [mm].  HOME_*: arg = relativ afstand [mm].
 *   Returnerer false (og saetter FAULT) ved interlock-/limit-/timeout-fejl.      */
static bool moveAxisExclusive(uint8_t ax, MoveKind k, float arg, float vMax = 0.0f) {
  if (hs == HS_FAULT) return false;
  if (!driversEnabled) { setFault(F_STATE, "drivere slukket (HOME kraeves)"); return false; }
  bool got = false;
  portENTER_CRITICAL(&axisMux);
  if (!axisBusy) { axisBusy = true; busyAxis = ax; got = true; }
  portEXIT_CRITICAL(&axisMux);
  if (!got) { setFault(F_INTERLOCK, "axisBusy: forsoeg paa samtidig akse-bevaegelse"); return false; }
  bool ok = moveLocked(ax, k, arg, vMax);
  axisBusy = false;
  if (ok) vTaskDelay(pdMS_TO_TICKS(100));     // mekanisk beroligelse foer naeste akse
  return ok;
}

static bool moveLocked(uint8_t ax, MoveKind k, float arg, float vMax) {
  const bool homing = (k == MK_HOME_SEEK || k == MK_HOME_BACKOFF);
  char buf[96];

  if (estopFlag || estopPressed()) { setFault(F_ESTOP, "noedstop udloest"); return false; }
  if (isOpen(PIN_MIN[ax]) && isOpen(PIN_MAX[ax]) && ax != AX_Y) {
    setFault(F_ENDSTOP, "MIN og MAX begge aabne (kabelbrud/kortslutning)"); return false;
  }
  const char* why = checkInterlock(ax, k, arg);
  if (why) { snprintf(buf, sizeof(buf), "%s: %s", AX_NAME[ax], why); setFault(F_INTERLOCK, buf); return false; }

  long delta;
  if (homing) {
    delta = mmToSteps(ax, arg);
  } else {
    if (arg < SOFT_MIN[ax] - 0.001f || arg > SOFT_MAX[ax] + 0.001f) {
      snprintf(buf, sizeof(buf), "%s maal %.2f uden for %.1f..%.1f", AX_NAME[ax], arg, SOFT_MIN[ax], SOFT_MAX[ax]);
      setFault(F_SOFTLIMIT, buf); return false;
    }
    delta = mmToSteps(ax, arg) - posSteps[ax];
  }
  if (delta == 0) return true;

  int8_t stopPin = -1, f0 = -1, f1 = -1;
  float v0 = V_START[ax];
  float v = (vMax > 0.0f) ? fminf(vMax, V_MAX[ax]) : V_MAX[ax];
  switch (k) {
    case MK_TRAVEL: case MK_LIFT:
      f0 = PIN_MIN[ax]; f1 = PIN_MAX[ax]; break;
    case MK_Y_EXTEND_EMPTY: case MK_Y_EXTEND_LOADED:
      f1 = PIN_MAX[AX_Y]; break;                     // Y_MIN er aktiv ved start
    case MK_Y_RETRACT:
      stopPin = PIN_MIN[AX_Y]; f1 = PIN_MAX[AX_Y]; break;
    case MK_HOME_SEEK:
      stopPin = PIN_MIN[ax]; f1 = PIN_MAX[ax]; break;   // MAX = forkert side
    case MK_HOME_BACKOFF:
      f1 = PIN_MAX[ax]; break;
  }

  uint8_t r = runRaw(ax, delta, v, v0, stopPin, f0, f1);
  lastHit = (r == R_HIT);
  switch (r) {
    case R_DONE:
      if (k == MK_HOME_SEEK) { setFault(F_HOMING, "endestop ikke fundet paa max. soegeafstand"); return false; }
      break;
    case R_HIT:
      if (k != MK_HOME_SEEK && k != MK_Y_RETRACT) { setFault(F_ENDSTOP, "uventet endestop"); return false; }
      break;
    case R_LIMIT:
      snprintf(buf, sizeof(buf), "haardt endestop paa %s under bevaegelse", AX_NAME[ax]);
      setFault(F_ENDSTOP, buf); return false;
    case R_ESTOP:
      setFault(vmotLostFlag ? F_POWER : F_ESTOP, vmotLostFlag ? "motorstroem tabt" : "noedstop udloest"); return false;
    case R_TIMEOUT:
      snprintf(buf, sizeof(buf), "%s bevaegelse timeout", AX_NAME[ax]);
      setFault(F_TIMEOUT, buf); return false;
    default:
      setFault(F_STATE, "ukendt bevaegelsesresultat"); return false;
  }

  if (k == MK_Y_RETRACT) {
    // Y skal ende med Y_MIN aktiv ved Y=0. Hit foer maal: max 2 mm afvigelse -> gen-nul.
    if (lastHit) {
      if (posMm(AX_Y) > Y_ZERO_CREEP_MM) { setFault(F_ENDSTOP, "Y_MIN ramt for tidligt (tabte trin?)"); return false; }
      posSteps[AX_Y] = 0;
    } else {
      uint8_t r2 = runRaw(AX_Y, -mmToSteps(AX_Y, Y_ZERO_CREEP_MM), 3.0f, 1.0f, PIN_MIN[AX_Y], -1, PIN_MAX[AX_Y]);
      if (r2 != R_HIT) { setFault(F_ENDSTOP, "Y_MIN ikke aktiv ved Y=0 (kontakt/tabte trin)"); return false; }
      posSteps[AX_Y] = 0;
    }
  }
  return true;
}

// ---------------------------------------------------------------------------
//  Homing: Y -> Z -> X
// ---------------------------------------------------------------------------
static bool homeAxis(uint8_t ax) {
  const HomeCfg& h = HOME_CFG[ax];
  char buf[96];
  posKnown[ax] = false;

  bool minOpen = isOpen(PIN_MIN[ax]), maxOpen = isOpen(PIN_MAX[ax]);
  if (maxOpen) {
    snprintf(buf, sizeof(buf), "%s_MAX aktiv under homing mod MIN (forkert side / kabelbrud)", AX_NAME[ax]);
    setFault(F_HOMING, buf); return false;
  }
  if (minOpen) {   // staar paa kontakten: koer fri
    if (!moveAxisExclusive(ax, MK_HOME_BACKOFF, h.backoff + 3.0f, h.slowV)) return false;
    if (isOpen(PIN_MIN[ax])) {
      snprintf(buf, sizeof(buf), "%s_MIN stadig aaben efter fri-koersel (klemt/kabelbrud)", AX_NAME[ax]);
      setFault(F_HOMING, buf); return false;
    }
  }
  if (!moveAxisExclusive(ax, MK_HOME_SEEK, -h.maxSeekMm, h.fastV)) return false;           // hurtig
  if (!moveAxisExclusive(ax, MK_HOME_BACKOFF, h.backoff, h.slowV)) return false;           // tilbagetraek
  if (isOpen(PIN_MIN[ax])) { setFault(F_HOMING, "endestop slap ikke efter tilbagetraekning"); return false; }
  if (!moveAxisExclusive(ax, MK_HOME_SEEK, -(h.backoff + 2.0f), h.slowV)) return false;    // langsom
  posSteps[ax] = mmToSteps(ax, h.switchMm);
  posKnown[ax] = true;
  if (fabsf(h.restMm - h.switchMm) > 0.001f) {
    if (!moveAxisExclusive(ax, MK_HOME_BACKOFF, h.restMm - h.switchMm, h.slowV)) { posKnown[ax] = false; return false; }
    if (isOpen(PIN_MIN[ax])) { setFault(F_HOMING, "endestop stadig aktiv efter back-off"); return false; }
  }
  Serial.printf("HOMED %s = %.2f mm\n", AX_NAME[ax], posMm(ax));
  return true;
}

static bool homeAll() {
  if (hs == HS_FAULT) { Serial.println("ERR: FAULT aktiv - ESTOP_RESET foerst"); return false; }
  if (!driversOn()) { setFault(F_ESTOP, "kan ikke aktivere drivere (noedstop aabent)"); return false; }
  invalidatePositions();
  hs = HS_TRANSFER;
  bool ok = homeAxis(AX_Y) && homeAxis(AX_Z) && homeAxis(AX_X);
  if (ok) { hs = HS_IDLE; for (int i = 0; i < SLOT_COUNT; i++) occupancy[i] = OCC_UNKNOWN; heldPallet = false; Serial.println("OK HOME"); }
  return ok;
}

// ---------------------------------------------------------------------------
//  Sekvenser
// ---------------------------------------------------------------------------
static bool needReady() {
  if (hs == HS_FAULT) { Serial.println("ERR: FAULT"); return false; }
  if (!allKnown())    { Serial.println("ERR: POSITION_UNKNOWN - HOME"); return false; }
  return true;
}
// X derefter Z (Y er 0). toLift=true => Z_lift, ellers Z_entry.
static bool gotoSlot(int s, bool toLift) {
  return moveAxisExclusive(AX_X, MK_TRAVEL, slots[s].x) &&
         moveAxisExclusive(AX_Z, MK_TRAVEL, toLift ? slotLiftZ(s) : slotEntryZ(s));
}
static bool verifyFork(bool wantPallet, const char* what) {
  hs = HS_VERIFY;
  delay(300);                          // beroligelse inden IR laeses
  if (palletOnFork() != wantPallet) {
    char b[96]; snprintf(b, sizeof(b), "IR gaffel: %s (%s)", wantPallet ? "ingen palle" : "palle stadig paa gaffel", what);
    setFault(F_PALLET, b); return false;
  }
  return true;
}

static bool seqPick(int s) {
  hs = HS_RESERVE;
  if (occupancy[s] == OCC_EMPTY) { Serial.println("ERR: slot kendt tom"); hs = HS_IDLE; return false; }
  if (palletOnFork()) { setFault(F_PALLET, "gaffel er allerede belagt"); return false; }
  if (s == SLOT_IO && !palletAtIO()) { setFault(F_PALLET, "ingen palle paa I/O-station (IR_IO)"); return false; }
  reservedSlot = s;
  hs = HS_READY;
  if (!gotoSlot(s, false)) return false;
  hs = HS_TRANSFER;
  if (!moveAxisExclusive(AX_Y, MK_Y_EXTEND_EMPTY, Y_STROKE_MM, Y_RACK_SPEED)) return false;
  if (!moveAxisExclusive(AX_Z, MK_LIFT, slotLiftZ(s), Z_LIFT_SPEED)) return false;
  if (!verifyFork(true, "efter loeft")) return false;
  hs = HS_TRANSFER;
  if (!moveAxisExclusive(AX_Y, MK_Y_RETRACT, 0.0f, Y_RACK_SPEED)) return false;
  if (!moveAxisExclusive(AX_Z, MK_TRAVEL, TRAVEL_Z_MM)) return false;
  if (!verifyFork(true, "efter retur")) return false;
  if (s == SLOT_IO && palletAtIO()) { setFault(F_PALLET, "IR_IO viser stadig palle efter pick"); return false; }
  hs = HS_COMMIT; occupancy[s] = OCC_EMPTY; heldPallet = true;
  hs = HS_RELEASE; reservedSlot = -1; hs = HS_IDLE;
  return true;
}

static bool seqPlace(int s) {
  hs = HS_RESERVE;
  if (occupancy[s] == OCC_FULL) { Serial.println("ERR: slot kendt fuld"); hs = HS_IDLE; return false; }
  if (!palletOnFork()) { setFault(F_PALLET, "ingen palle paa gaffel til PLACE"); return false; }
  if (s == SLOT_IO && palletAtIO()) { setFault(F_PALLET, "I/O-station optaget (IR_IO)"); return false; }
  reservedSlot = s;
  hs = HS_READY;
  if (!gotoSlot(s, true)) return false;
  hs = HS_TRANSFER;
  if (!moveAxisExclusive(AX_Y, MK_Y_EXTEND_LOADED, Y_STROKE_MM, Y_RACK_SPEED)) return false;
  if (!moveAxisExclusive(AX_Z, MK_LIFT, slotEntryZ(s), Z_LIFT_SPEED)) return false;
  if (!verifyFork(false, "efter saenk")) return false;
  hs = HS_TRANSFER;
  if (!moveAxisExclusive(AX_Y, MK_Y_RETRACT, 0.0f, Y_RACK_SPEED)) return false;
  if (!moveAxisExclusive(AX_Z, MK_TRAVEL, TRAVEL_Z_MM)) return false;
  if (!verifyFork(false, "efter retur")) return false;
  if (s == SLOT_IO && !palletAtIO()) { setFault(F_PALLET, "IR_IO viser ingen palle efter place"); return false; }
  hs = HS_COMMIT; occupancy[s] = OCC_FULL; heldPallet = false;
  hs = HS_RELEASE; reservedSlot = -1; hs = HS_IDLE;
  return true;
}

// ---------------------------------------------------------------------------
//  Seriel kommandolinje
// ---------------------------------------------------------------------------
static char lineBuf[64];
static uint8_t lineLen = 0;
static bool cmdRunning = false;

static int parseSlot(char* t1, char* t2) {
  if (t1 && !strcmp(t1, "IO")) return SLOT_IO;
  if (!t1 || !t2) return -1;
  if (t1[0] != 'C' || t2[0] != 'L' || strlen(t1) != 2 || strlen(t2) != 2) return -1;
  int c = t1[1] - '1', l = t2[1] - '1';
  if (c < 0 || c > 2 || l < 0 || l > 2) return -1;
  return c * 3 + l;
}

static void printStatus() {
  Serial.printf("STATUS hs=%s fault=%s(%s) estop=%s drivers=%s axisBusy=%d homed=%d%d%d\n",
                HS_NAME[hs], FAULT_NAME[faultCode], faultMsg, (estopFlag || estopPressed()) ? "UDLOEST" : "ok",
                driversEnabled ? "ON" : "OFF", (int)axisBusy,
                posKnown[AX_X], posKnown[AX_Z], posKnown[AX_Y]);
  if (allKnown()) Serial.printf("  pos X=%.2f Z=%.2f Y=%.2f mm\n", posMm(AX_X), posMm(AX_Z), posMm(AX_Y));
  else            Serial.println("  POSITION_UNKNOWN");
  Serial.printf("  endestop(aaben=1) X:%d/%d Z:%d/%d Y:%d/%d  IR fork=%d io=%d  held=%d\n",
                isOpen(PIN_MIN[AX_X]), isOpen(PIN_MAX[AX_X]), isOpen(PIN_MIN[AX_Z]), isOpen(PIN_MAX[AX_Z]),
                isOpen(PIN_MIN[AX_Y]), isOpen(PIN_MAX[AX_Y]),
                digitalRead(PIN_IR_FORK) == IR_ACTIVE_LEVEL, digitalRead(PIN_IR_IO) == IR_ACTIVE_LEVEL, heldPallet);
}

static void handleLine(char* line) {
  for (char* p = line; *p; p++) *p = toupper((unsigned char)*p);
  char* tok[4] = { nullptr, nullptr, nullptr, nullptr };
  int n = 0;
  for (char* t = strtok(line, " \t\r\n"); t && n < 4; t = strtok(nullptr, " \t\r\n")) tok[n++] = t;
  if (n == 0) return;
  const char* c = tok[0];

  if (!strcmp(c, "STATUS")) { printStatus(); return; }
  if (!strcmp(c, "HELP"))   { Serial.println("HOME | GOTO C<1-3> L<1-3>|IO | PICK .. | PLACE .. | STATUS | ESTOP_RESET | PWR_LOST"); return; }
  if (!strcmp(c, "PWR_LOST")) { setFault(F_POWER, "motorstroem tabt (manuelt meldt)"); return; }
  if (!strcmp(c, "ESTOP_RESET") || !strcmp(c, "RESET")) {
    if (cmdRunning) { Serial.println("ERR: BUSY"); return; }
    if (estopPressed()) { Serial.println("ERR: noedstop stadig aaben (NC-kreds ikke sluttet)"); return; }
    estopFlag = false; estopHandled = false; vmotLostFlag = false;
    faultCode = F_NONE; faultMsg[0] = 0; hs = HS_IDLE; invalidatePositions();
    Serial.println("OK RESET - drivere slukket, POSITION_UNKNOWN, kraever HOME");
    return;
  }
  if (cmdRunning) { Serial.println("ERR: BUSY"); return; }   // ingen nye bevaegelseskommandoer midt i en sekvens

  cmdRunning = true;
  bool ok = false;
  if (!strcmp(c, "HOME")) {
    ok = homeAll();
  } else if (!strcmp(c, "GOTO") || !strcmp(c, "PICK") || !strcmp(c, "PLACE")) {
    int s = parseSlot(tok[1], tok[2]);
    if (s < 0) Serial.println("ERR: slot (C1..C3 L1..L3 eller IO)");
    else if (needReady()) {
      if (!strcmp(c, "GOTO")) ok = gotoSlot(s, false);
      else if (!strcmp(c, "PICK")) ok = seqPick(s);
      else ok = seqPlace(s);
      if (ok) Serial.printf("OK %s\n", c);
    }
  } else {
    Serial.println("ERR: ukendt kommando (HELP)");
  }
  if (!ok && hs == HS_FAULT) Serial.println("ERR: FAULT - se STATUS");
  cmdRunning = false;
}

static void pollSerial() {
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (lineLen) { lineBuf[lineLen] = 0; lineLen = 0; handleLine(lineBuf); }
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = ch;
    } else {
      lineLen = 0;       // for lang linje: kasseres
    }
  }
}

// Plausibilitet naar ingen akse bevaeger sig
static void checkIdleEndstops() {
  if (axisBusy || hs == HS_FAULT) return;
  for (int a = 0; a < AX_COUNT; a++) {
    bool mn = isOpen(PIN_MIN[a]), mx = isOpen(PIN_MAX[a]);
    if (mn && mx) { setFault(F_ENDSTOP, "MIN og MAX begge aabne (kabelbrud)"); return; }
    if (!posKnown[a]) continue;
    float p = posMm(a);
    if (a == AX_Y) {
      if (p < 0.2f && !mn) { setFault(F_ENDSTOP, "Y=0 men Y_MIN ikke aktiv"); return; }
      if (p > 1.0f && mn)  { setFault(F_ENDSTOP, "Y_MIN aktiv men Y>1 mm"); return; }
      if (mx) { setFault(F_ENDSTOP, "Y_MAX aktiv"); return; }
    } else if (mn || mx) {
      setFault(F_ENDSTOP, "endestop aktivt paa kendt midtposition"); return;
    }
  }
}

static void serviceBackground() {
  if (estopFlag && !estopHandled) { estopHandled = true; setFault(F_ESTOP, "NC-noedstop udloest"); }
  if (vmotLostFlag && hs != HS_FAULT) setFault(F_POWER, "motorstroem tabt (VMOT) - POSITION_UNKNOWN");
  pollSerial();
  networkStubPoll();
}

// ---------------------------------------------------------------------------
//  Arduino
// ---------------------------------------------------------------------------
void setup() {
  for (int i = 0; i < AX_COUNT; i++) {                     // drivere SLUKKET foerst
    pinMode(PIN_EN[i], OUTPUT);  digitalWrite(PIN_EN[i], HIGH);
    pinMode(PIN_STEP[i], OUTPUT); digitalWrite(PIN_STEP[i], LOW);
    pinMode(PIN_DIR[i], OUTPUT);  digitalWrite(PIN_DIR[i], LOW);
    pinMode(PIN_MIN[i], INPUT_PULLUP);
    pinMode(PIN_MAX[i], INPUT_PULLUP);
  }
  pinMode(PIN_ESTOP, INPUT_PULLUP);
  pinMode(PIN_IR_FORK, INPUT);       // GPIO34-39: ingen intern pull-up
  pinMode(PIN_IR_IO, INPUT);
#if VMOT_SENSE_FITTED
  pinMode(PIN_VMOT_SENSE, INPUT);
#endif
  Serial.begin(115200);
  delay(200);

  for (int c = 0; c < 3; c++) for (int l = 0; l < 3; l++) { slots[c * 3 + l].x = SLOT_X[c]; slots[c * 3 + l].restZ = LEVEL_REST_Z[l]; }
  slots[SLOT_IO].x = IO_X; slots[SLOT_IO].restZ = IO_REST_Z;
  for (int i = 0; i < SLOT_COUNT; i++) occupancy[i] = OCC_UNKNOWN;

  Serial.println("AAMS ASRS ESP32 FW 0.1.0 (Rev E)");
  Serial.printf("steps/mm X=%.0f Z=%.0f Y=%.0f | max step-rate X=%.0f Z=%.0f Y=%.0f /s\n",
                stepsPerMm(AX_X), stepsPerMm(AX_Z), stepsPerMm(AX_Y),
                V_MAX[AX_X] * stepsPerMm(AX_X), V_MAX[AX_Z] * stepsPerMm(AX_Z), V_MAX[AX_Y] * stepsPerMm(AX_Y));

  // Konfigurations-selvtjek: alle slot-poser skal ligge inden for soft limits
  bool cfgOk = true;
  for (int i = 0; i < SLOT_COUNT; i++) {
    if (slotEntryZ(i) < SOFT_MIN[AX_Z] || slotLiftZ(i) > SOFT_MAX[AX_Z] ||
        slots[i].x < SOFT_MIN[AX_X] || slots[i].x > SOFT_MAX[AX_X]) cfgOk = false;
  }
  if (TRAVEL_Z_MM < SOFT_MIN[AX_Z] || TRAVEL_Z_MM > SOFT_MAX[AX_Z]) cfgOk = false;
  for (int a = 0; a < AX_COUNT; a++) if (V_MAX[a] * stepsPerMm(a) > MAX_STEP_RATE) cfgOk = false;

  mv.active = false; mv.pulseHigh = false; mv.stepPin = PIN_STEP[0]; mv.stopPin = -1; mv.fault0 = -1; mv.fault1 = -1;
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  stepTimer = timerBegin(1000000);                        // 1 MHz
  timerAttachInterrupt(stepTimer, &onStepTick);
  timerAlarm(stepTimer, 1000000 / TICK_HZ, true, 0);
#else
  stepTimer = timerBegin(0, 80, true);                    // 80 MHz/80 = 1 MHz
  timerAttachInterrupt(stepTimer, &onStepTick, true);
  timerAlarmWrite(stepTimer, 1000000 / TICK_HZ, true);
  timerAlarmEnable(stepTimer);
#endif

  networkStubBegin();
  if (!cfgOk) setFault(F_CONFIG, "konfigurations-selvtjek fejlede (slot/limit/step-rate)");
  else if (estopPressed()) { estopFlag = true; }          // boot med aaben noedstop => FAULT via serviceBackground
  Serial.println("Klar. POSITION_UNKNOWN - kraever HOME. HELP for kommandoer.");
}

void loop() {
  serviceBackground();
  checkIdleEndstops();
  vTaskDelay(1);
}
