/*
 * =============================================================================
 * AAMS Pakke 5 — 4-Akset SCARA Robot (RRPR, Rev A) — ESP32 Firmware
 * =============================================================================
 * Aarhus Maskinmesterskole (AAMS) · OpenSource Robotlab
 * Licens: MIT / CERN-OHL-S v2
 *
 * Funktioner:
 *  - Eksakt analytisk 2-leddet SCARA Invers Kinematik (solveScaraIK) med
 *    albue-venstre / albue-højre, håndledskompensation (theta4 = phi - t1 - t2)
 *    og arbejdsområde-/ledgrænsebeskyttelse.
 *  - TMC2209 UART (StealthChop2) + StallGuard4 sensorløs Z-akse homing
 *    (T8x8 trapezspindel = 400 microsteps/mm ved 16x microstepping).
 *  - PCA9685 16-kanals I2C PWM (0x40) med blød 5.-ordens S-kurve
 *    (minimum-jerk) interpolation for J1, J2, J4, griber og MOSFET-værktøj.
 *  - W5500 SPI Ethernet Modbus TCP Server (port 502, registre 40001..40010).
 *  - USB Serial CLI (115200 baud): MOVE, HOME, GRIP, AUX, DEMO, STATUS, WP.
 *  - Indbygget WiFi Web-UI Teach & Play (gem/afspil waypoints i NVS).
 *
 * Krævede biblioteker (Arduino Library Manager):
 *  - Adafruit PWM Servo Driver Library (>= 3.0.0)
 *  - TMCStepper (>= 0.7.3)
 *  - Ethernet (>= 2.0.2, til W5500)
 *  - Indbygget i ESP32 Core: Wire, SPI, WiFi, WebServer, Preferences
 * =============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Preferences.h>
#include <Ethernet.h>
#include <Adafruit_PWMServoDriver.h>
#include <TMCStepper.h>
#include <math.h>

// =============================================================================
// 1. KINEMATISKE & MEKANISKE KONSTANTER (SSOT: scara_params.yaml)
// =============================================================================
constexpr float L1_MM              = 150.0f;  // Overarm (J1 -> J2)
constexpr float L2_MM              = 130.0f;  // Underarm (J2 -> TCP)
constexpr float J1_OFFSET_X_MM     = 62.0f;   // X-offset fra søjlecenter til J1-akse
constexpr float MIN_REACH_MM       = 108.7f;   // Indre sikkerhedsradius om J1
constexpr float MAX_REACH_MM       = 280.0f;  // Ydre rækkevidde (L1 + L2)

constexpr float Z_MIN_MM           = 32.0f;   // Laveste TCP Z (z_carr = 72 mm, fri af Ø19x25 5x8 kobling)
constexpr float Z_MAX_MM           = 150.0f;  // Højeste TCP Z (z_carr = 190 mm, fri af SCARA_02 topkappe; 118 mm slag)
constexpr float Z_SAFE_PARK_MM     = 150.0f;  // Sikker parkeringshøjde efter homing

// Direkte servoled: MG996R (J1/J2) og SG90 (J4) har ærligt kun 0..180 deg mekanisk vandring.
// J1 og J4: +/-90 deg om neutral (servo 90 deg = led 0 deg).
// J2: 165 deg vandring (-135..+30 deg, kun albue-HØJRE); horn indekseres så servo 0 deg = -135 deg.
constexpr float J1_MIN_DEG         = -90.0f;
constexpr float J1_MAX_DEG         =  90.0f;
constexpr float J2_MIN_DEG         = -135.0f;
constexpr float J2_MAX_DEG         =   30.0f;
constexpr float J4_MIN_DEG         = -90.0f;
constexpr float J4_MAX_DEG         =  90.0f;
constexpr float SERVO_MAX_TRAVEL_DEG = 180.0f; // Hardware-grænse for 25T MG996R / SG90
static_assert((J1_MAX_DEG - J1_MIN_DEG) <= SERVO_MAX_TRAVEL_DEG, "J1 overskrider servovandring");
static_assert((J2_MAX_DEG - J2_MIN_DEG) <= SERVO_MAX_TRAVEL_DEG, "J2 overskrider servovandring");
static_assert((J4_MAX_DEG - J4_MIN_DEG) <= SERVO_MAX_TRAVEL_DEG, "J4 overskrider servovandring");

// T8x8 trapezspindel: 200 full steps/rev * 16 microsteps / 8 mm/rev = 400 steps/mm
constexpr float Z_STEPS_PER_MM     = 400.0f;
constexpr float Z_MAX_SPEED_MM_S   = 35.0f;   // Maks. lineær Z-hastighed (mm/s)
constexpr float Z_HOME_SPEED_MM_S  = 18.0f;   // Sensorløs homing-hastighed (mm/s)
constexpr float Z_HOME_BACKOFF_MM  = 2.0f;    // Tilbagetrækning fra topstop

// =============================================================================
// 2. PINOUT (ESP32-WROOM-32 DevKit V1 — 30-pin)
// =============================================================================
// TMC2209 Z-akse Stepper Driver
constexpr uint8_t PIN_Z_STEP       = 25;
constexpr uint8_t PIN_Z_DIR        = 26;
constexpr uint8_t PIN_Z_EN         = 27;      // Aktiv LAV
constexpr uint8_t PIN_TMC_RX       = 16;      // UART2 RX
constexpr uint8_t PIN_TMC_TX       = 17;      // UART2 TX
constexpr uint8_t PIN_TMC_DIAG     = 14;      // StallGuard4 DIAG (HØJ ved stall)

// PCA9685 I2C PWM Driver
constexpr uint8_t PIN_I2C_SDA      = 21;
constexpr uint8_t PIN_I2C_SCL      = 22;
constexpr uint8_t PCA9685_ADDR     = 0x40;

// PCA9685 Kanaler
constexpr uint8_t CH_J1_SHOULDER   = 0;       // MG996R Skulder (J1)
constexpr uint8_t CH_J2_ELBOW      = 1;       // MG996R Albue (J2)
constexpr uint8_t CH_J4_WRIST      = 2;       // SG90/MG90S Håndled (J4)
constexpr uint8_t CH_GRIPPER       = 3;       // SG90 Parallelgriber
constexpr uint8_t CH_AUX_MOSFET    = 4;       // Sugekop / Elektromagnet MOSFET

// W5500 SPI Ethernet (VSPI: SCK=18, MISO=19, MOSI=23)
constexpr uint8_t PIN_ETH_CS       = 5;
constexpr uint8_t PIN_ETH_RST      = 4;

// Status-LED & valgfrit NC-nødstop (auto-armeret)
constexpr uint8_t PIN_STATUS_LED   = 2;
constexpr uint8_t PIN_ESTOP_NC     = 32;      // Valgfri NC til GND (auto-armeret)

// TMC2209 Driver-parametre
constexpr float   TMC_R_SENSE      = 0.11f;
constexpr uint8_t TMC_DRIVER_ADDR  = 0b00;
constexpr uint16_t TMC_RUN_MA      = 800;     // RMS motorstrøm (mA)
constexpr uint8_t TMC_SG_THRS      = 65;      // StallGuard4 følsomhed (0..255, højere = mere følsom)

// =============================================================================
// 3. NETVÆRKSKONFIGURATION (W5500 Modbus TCP + WiFi Teach & Play)
// =============================================================================
byte ETH_MAC[] = { 0xDE, 0xAD, 0xBE, 0xEF, 0x05, 0x0A };
IPAddress ETH_IP(192, 168, 10, 55);
IPAddress ETH_DNS(192, 168, 10, 1);
IPAddress ETH_GW(192, 168, 10, 1);
IPAddress ETH_SUBNET(255, 255, 255, 0);
constexpr uint16_t MODBUS_TCP_PORT = 502;

const char* WIFI_AP_SSID = "AAMS-SCARA-RevA";
const char* WIFI_AP_PASS = "aams2026";

// =============================================================================
// 4. SERVO-KALIBRERING (PCA9685 @ 50 Hz -> 1 tick ~ 4.88 us)
// =============================================================================
constexpr float PCA_FREQ_HZ = 50.0f;

struct ServoCal {
  float minDeg;
  float maxDeg;
  uint16_t minUs;
  uint16_t maxUs;
  bool invert;
};

// 500..2500 us = 0..180 deg servovandring (11,11 us/deg). Tilpas ved finjustering af hornet.
// J1: -90..+90 deg -> 500..2500 us (neutral 1500 us)
// J2: -135..+30 deg (165 deg) -> 500..2333 us (servo 0 deg = -135 deg)
// J4: -90..+90 deg -> 500..2500 us
const ServoCal CAL_J1 = {  -90.0f,  90.0f, 500, 2500, false };
const ServoCal CAL_J2 = { -135.0f,  30.0f, 500, 2333, false };
const ServoCal CAL_J4 = {  -90.0f,  90.0f, 500, 2500, false };
constexpr uint16_t GRIP_OPEN_US   = 1100;     // 0 % (åben)
constexpr uint16_t GRIP_CLOSED_US = 1950;     // 100 % (lukket)

// =============================================================================
// 5. MODBUS TCP HOLDING REGISTERS (40001..40010 -> indeks 0..9)
// =============================================================================
enum ModbusReg : uint8_t {
  REG_CMD_MODE       = 0,  // 40001: 0=IDLE, 1=MOVE, 2=HOME, 3=DEMO, 4=ESTOP, 5=RESET, 6=PLAY_WP
  REG_TARGET_X_MM    = 1,  // 40002: int16 mål X (mm)
  REG_TARGET_Y_MM    = 2,  // 40003: int16 mål Y (mm)
  REG_TARGET_Z_MM    = 3,  // 40004: int16 mål Z (mm)
  REG_TARGET_PHI_DEG = 4,  // 40005: int16 mål Phi (grader)
  REG_TOOL_CMD       = 5,  // 40006: bits 0..7 = Gripper 0..100%, bit 8 = Aux MOSFET ON/OFF
  REG_ELBOW_CFG      = 6,  // 40007: 0 = Elbow Left, 1 = Elbow Right
  REG_STATUS_FLAGS   = 7,  // 40008: Status bitmaske (R)
  REG_ACTUAL_X_MM    = 8,  // 40009: int16 aktuel TCP X (mm, R)
  REG_ACTUAL_Z_MM    = 9,  // 40010: int16 aktuel TCP Z (mm, R)
  REG_COUNT          = 10
};

enum StatusBits : uint16_t {
  ST_HOMED           = (1u << 0),
  ST_MOVING          = (1u << 1),
  ST_IN_POSITION     = (1u << 2),
  ST_IK_ERROR        = (1u << 3),
  ST_STALL_DETECTED  = (1u << 4),
  ST_ESTOP_ACTIVE    = (1u << 5),
  ST_TOOL_ACTIVE     = (1u << 6),
  ST_DEMO_RUNNING    = (1u << 7)
};

// =============================================================================
// 6. DATASTRUKTURER (IK, BEVÆGELSE, WAYPOINTS)
// =============================================================================
struct ScaraIKResult {
  bool valid;
  float theta1Deg;
  float theta2Deg;
  float zMm;
  float theta4Deg;
  const char* errorMsg;
};

struct Pose {
  float x;
  float y;
  float z;
  float phi;
  uint8_t grip;
  bool auxOn;
  bool elbowRight;
};

struct Waypoint {
  float x;
  float y;
  float z;
  float phi;
  uint8_t grip;
  bool auxOn;
  bool elbowRight;
  uint16_t dwellMs;
};

constexpr size_t MAX_WAYPOINTS = 32;

// =============================================================================
// 7. GLOBALE OBJEKTER & TILSTAND
// =============================================================================
Adafruit_PWMServoDriver pwm(PCA9685_ADDR);
TMC2209Stepper tmcDriver(&Serial2, TMC_R_SENSE, TMC_DRIVER_ADDR);
EthernetServer modbusServer(MODBUS_TCP_PORT);
WebServer webServer(80);
Preferences prefs;

bool g_pcaReady       = false;
bool g_ethReady       = false;
bool g_homed          = false;
bool g_estopActive    = false;
bool g_estopArmed     = false;
bool g_ikError        = false;
bool g_stallDetected  = false;
bool g_demoRunning    = false;
bool g_wpPlaying      = false;

// Aktuelle led- og TCP-værdier
float g_curJ1         = 0.0f;
float g_curJ2         = 0.0f;
float g_curJ4         = 0.0f;
float g_curZ          = Z_SAFE_PARK_MM;
long  g_curZSteps     = (long)(Z_SAFE_PARK_MM * Z_STEPS_PER_MM);
uint8_t g_curGrip     = 0;
bool  g_curAux        = false;
bool  g_curElbowRight = true;

float g_curX          = J1_OFFSET_X_MM + L1_MM + L2_MM;
float g_curY          = 0.0f;
float g_curPhi        = 0.0f;

// S-kurve interpolator (5.-ordens minimum-jerk)
struct MotionState {
  bool active;
  uint32_t startMs;
  uint32_t durationMs;
  float j1Start, j1Target;
  float j2Start, j2Target;
  float j4Start, j4Target;
  float zStart,  zTarget;
  float gripStart, gripTarget;
  bool auxTarget;
  bool elbowRight;
} g_motion = { false, 0, 0, 0, 0, 0, 0, 0, 0, Z_SAFE_PARK_MM, Z_SAFE_PARK_MM, 0, 0, false, true };

// Stepper step-scheduler
uint32_t g_lastStepUs = 0;
bool g_zDirUp         = true;

// Holding registers
uint16_t g_mbRegs[REG_COUNT] = { 0 };

// Waypoints & sekvens-afspiller (bruges både til Teach & Play og 3-puck DEMO)
Waypoint g_waypoints[MAX_WAYPOINTS];
size_t g_wpCount = 0;

const Waypoint* g_seqPtr = nullptr;
size_t g_seqLen          = 0;
size_t g_seqIdx          = 0;
uint32_t g_seqDwellUntil = 0;
bool g_seqWaitingDwell   = false;

// Indbygget 3-puck Pick & Place demo (SCARA_11 sorteringsbakke ved Z = 17 mm)
const Waypoint DEMO_SEQUENCE[] = {
  // { x,     y,     z,     phi, grip, aux, elbowR, dwellMs } — alle Z strengt i [32..150 mm] (z_carr [72..190])
  { 210.0f,   0.0f, 150.0f,  0.0f,   0, false, true,  300 }, // Sikker start
  // Puck 1: hent fra venstre, læg på højre
  { 200.0f, -70.0f,  90.0f,  0.0f,   0, false, true,  150 },
  { 200.0f, -70.0f,  32.0f,  0.0f,   0, false, true,  200 },
  { 200.0f, -70.0f,  32.0f,  0.0f,  85, false, true,  300 },
  { 200.0f, -70.0f, 100.0f,  0.0f,  85, false, true,  150 },
  { 200.0f,  70.0f, 100.0f, 40.0f,  85, false, true,  150 },
  { 200.0f,  70.0f,  32.0f, 40.0f,  85, false, true,  200 },
  { 200.0f,  70.0f,  32.0f, 40.0f,   0, false, true,  250 },
  { 200.0f,  70.0f, 100.0f,  0.0f,   0, false, true,  150 },
  // Puck 2: hent fra midt-front, læg på venstre-bag (albue-HØJRE; J2 kun -135..+30 deg)
  { 245.0f,   0.0f,  90.0f,  0.0f,   0, false, true,  150 },
  { 245.0f,   0.0f,  32.0f,  0.0f,   0, false, true,  200 },
  { 245.0f,   0.0f,  32.0f,  0.0f,  85, false, true,  300 },
  { 245.0f,   0.0f, 100.0f,  0.0f,  85, false, true,  150 },
  { 190.0f,  60.0f, 100.0f, 20.0f,  85, false, true,  150 },
  { 190.0f,  60.0f,  32.0f, 20.0f,  85, false, true,  200 },
  { 190.0f,  60.0f,  32.0f, 20.0f,   0, false, true,  250 },
  { 190.0f,  60.0f, 110.0f, 20.0f,   0, false, true,  150 },
  // Puck 3: hent fra Conveyor Rev K2 højde (Z = 136 mm), læg ved min. sikker Z (32 mm)
  { 220.0f, -90.0f, 150.0f,  0.0f,   0, false, true,  150 },
  { 220.0f, -90.0f, 136.0f,  0.0f,   0, false, true,  200 },
  { 220.0f, -90.0f, 136.0f,  0.0f,  85, false, true,  300 },
  { 220.0f, -90.0f, 150.0f,  0.0f,  85, false, true,  150 },
  { 230.0f,  45.0f, 150.0f,  0.0f,  85, false, true,  150 },
  { 230.0f,  45.0f,  32.0f,  0.0f,  85, false, true,  200 },
  { 230.0f,  45.0f,  32.0f,  0.0f,   0, false, true,  250 },
  { 210.0f,   0.0f, 150.0f,  0.0f,   0, false, true,  200 }  // Retur til park
};
constexpr size_t DEMO_SEQUENCE_LEN = sizeof(DEMO_SEQUENCE) / sizeof(DEMO_SEQUENCE[0]);

// Serial input buffer
String g_serialLine;

// =============================================================================
// 8. ANALYTISK SCARA INVERS & FREMADRETTET KINEMATIK
// =============================================================================
static float wrapAngle180(float deg) {
  while (deg >  180.0f) deg -= 360.0f;
  while (deg < -180.0f) deg += 360.0f;
  return deg;
}

ScaraIKResult solveScaraIK(float x, float y, float z, float phiDeg, bool elbowRight) {
  ScaraIKResult res = { false, 0.0f, 0.0f, z, 0.0f, "OK" };

  // 1. Z-grænser
  if (z < Z_MIN_MM || z > Z_MAX_MM) {
    res.errorMsg = "Z out of range [32..150 mm]";
    return res;
  }

  // 2. Relativ vektor fra J1-drejeled (J1_OFFSET_X_MM, 0) til TCP
  float dx = x - J1_OFFSET_X_MM;
  float dy = y;
  float r2 = dx * dx + dy * dy;
  float r  = sqrtf(r2);

  // 3. Arbejdsområde (indre/ydre rækkevidde)
  if (r < MIN_REACH_MM || r > MAX_REACH_MM) {
    res.errorMsg = "XY out of reach [108.7..280 mm from J1]";
    return res;
  }

  // 4. Cosinusrelation for albuevinkel theta2
  float cosT2 = (r2 - L1_MM * L1_MM - L2_MM * L2_MM) / (2.0f * L1_MM * L2_MM);
  if (cosT2 < -1.0001f || cosT2 > 1.0001f) {
    res.errorMsg = "IK unreachable (cos(theta2) out of bounds)";
    return res;
  }
  cosT2 = constrain(cosT2, -1.0f, 1.0f);
  float sinT2Abs = sqrtf(fmaxf(0.0f, 1.0f - cosT2 * cosT2));

  // elbowRight = true -> albue bøjer med uret (negativ theta2)
  float theta2Rad = elbowRight ? -atan2f(sinT2Abs, cosT2) : atan2f(sinT2Abs, cosT2);

  // 5. Skuldervinkel theta1
  float k1 = L1_MM + L2_MM * cosf(theta2Rad);
  float k2 = L2_MM * sinf(theta2Rad);
  float theta1Rad = atan2f(dy, dx) - atan2f(k2, k1);

  float theta1Deg = wrapAngle180(theta1Rad * 180.0f / PI);
  float theta2Deg = wrapAngle180(theta2Rad * 180.0f / PI);

  // 6. Håndledskompensation (bevarer global TCP-orientering phiDeg)
  float theta4Deg = wrapAngle180(phiDeg - theta1Deg - theta2Deg);

  // 7. Ledgrænsebeskyttelse
  if (theta1Deg < J1_MIN_DEG || theta1Deg > J1_MAX_DEG) {
    res.errorMsg = "J1 limit exceeded [-90..+90 deg]";
    return res;
  }
  if (theta2Deg < J2_MIN_DEG || theta2Deg > J2_MAX_DEG) {
    res.errorMsg = "J2 limit exceeded [-135..+30 deg]";
    return res;
  }
  if (theta4Deg < J4_MIN_DEG || theta4Deg > J4_MAX_DEG) {
    res.errorMsg = "J4 limit exceeded [-90..+90 deg]";
    return res;
  }

  res.valid     = true;
  res.theta1Deg = theta1Deg;
  res.theta2Deg = theta2Deg;
  res.zMm       = z;
  res.theta4Deg = theta4Deg;
  return res;
}

void solveScaraFK(float j1Deg, float j2Deg, float j4Deg, float& outX, float& outY, float& outPhi) {
  float t1 = j1Deg * PI / 180.0f;
  float t12 = (j1Deg + j2Deg) * PI / 180.0f;
  outX   = J1_OFFSET_X_MM + L1_MM * cosf(t1) + L2_MM * cosf(t12);
  outY   = L1_MM * sinf(t1) + L2_MM * sinf(t12);
  outPhi = wrapAngle180(j1Deg + j2Deg + j4Deg);
}

// =============================================================================
// 9. PCA9685 SERVO & MOSFET STYRING
// =============================================================================
static uint16_t usToPcaTicks(uint16_t us) {
  float ticks = (float)us * 4096.0f * PCA_FREQ_HZ / 1000000.0f;
  return (uint16_t)constrain((int)lroundf(ticks), 0, 4095);
}

static void writeServoDeg(uint8_t channel, float deg, const ServoCal& cal) {
  if (!g_pcaReady || g_estopActive) return;
  float clamped = constrain(deg, cal.minDeg, cal.maxDeg);
  float norm = (clamped - cal.minDeg) / (cal.maxDeg - cal.minDeg);
  if (cal.invert) norm = 1.0f - norm;
  uint16_t us = (uint16_t)lroundf(cal.minUs + norm * (cal.maxUs - cal.minUs));
  pwm.setPWM(channel, 0, usToPcaTicks(us));
}

static void writeGripperPct(uint8_t pct) {
  if (!g_pcaReady || g_estopActive) return;
  uint8_t c = constrain(pct, 0, 100);
  uint16_t us = (uint16_t)lroundf(GRIP_OPEN_US + ((float)c / 100.0f) * (GRIP_CLOSED_US - GRIP_OPEN_US));
  pwm.setPWM(CH_GRIPPER, 0, usToPcaTicks(us));
}

static void writeAuxMosfet(bool on) {
  if (!g_pcaReady) return;
  if (g_estopActive || !on) {
    pwm.setPWM(CH_AUX_MOSFET, 0, 4096);  // Fuld SLUK
  } else {
    pwm.setPWM(CH_AUX_MOSFET, 4096, 0);  // Fuld TÆND
  }
}

static void disableAllOutputs() {
  digitalWrite(PIN_Z_EN, HIGH);          // Deaktivér TMC2209 (aktiv LAV)
  if (g_pcaReady) {
    for (uint8_t ch = 0; ch < 5; ch++) {
      pwm.setPWM(ch, 0, 4096);           // Sluk PWM-udgange
    }
  }
}

// =============================================================================
// 10. TMC2209 UART STEALTHCHOP2 & STALLGUARD4 SENSORLØS Z-HOMING
// =============================================================================
static void initTmc2209() {
  pinMode(PIN_Z_STEP, OUTPUT);
  pinMode(PIN_Z_DIR, OUTPUT);
  pinMode(PIN_Z_EN, OUTPUT);
  pinMode(PIN_TMC_DIAG, INPUT);
  digitalWrite(PIN_Z_STEP, LOW);
  digitalWrite(PIN_Z_DIR, HIGH);
  digitalWrite(PIN_Z_EN, HIGH);          // Deaktiveret under opsætning

  Serial2.begin(115200, SERIAL_8N1, PIN_TMC_RX, PIN_TMC_TX);
  delay(20);

  tmcDriver.begin();
  tmcDriver.toff(4);                     // Aktivér driver
  tmcDriver.blank_time(24);
  tmcDriver.rms_current(TMC_RUN_MA);
  tmcDriver.microsteps(16);              // 16x -> 400 steps/mm på T8x8
  tmcDriver.en_spreadCycle(false);       // StealthChop2 (støjsvag drift)
  tmcDriver.pwm_autoscale(true);
  tmcDriver.TCOOLTHRS(0xFFFFF);          // Aktivér StallGuard4 i hele hastighedsområdet
  tmcDriver.SGTHRS(TMC_SG_THRS);         // StallGuard4 tærskel
  tmcDriver.semin(0);                    // Deaktivér CoolStep under homing

  digitalWrite(PIN_Z_EN, LOW);           // Aktivér motor-hold
  Serial.printf("[TMC2209] Init OK (IFCNT=%u, SGTHRS=%u, 400 steps/mm)\n",
                tmcDriver.IFCNT(), TMC_SG_THRS);
}

static void stepZOnce(bool moveUp) {
  if (g_zDirUp != moveUp) {
    g_zDirUp = moveUp;
    digitalWrite(PIN_Z_DIR, moveUp ? HIGH : LOW);
    delayMicroseconds(2);
  }
  digitalWrite(PIN_Z_STEP, HIGH);
  delayMicroseconds(3);
  digitalWrite(PIN_Z_STEP, LOW);
  g_curZSteps += (moveUp ? 1L : -1L);
  g_curZ = (float)g_curZSteps / Z_STEPS_PER_MM;
}

bool homeZAxisSensorless() {
  if (g_estopActive) {
    Serial.println("[HOME] Afvist: E-STOP aktiv");
    return false;
  }

  Serial.println("[HOME] Starter TMC2209 StallGuard4 sensorløs Z-homing mod topstop...");
  g_motion.active = false;
  g_demoRunning   = false;
  g_wpPlaying     = false;
  g_stallDetected = false;
  g_homed         = false;   // Ugyldiggør reference indtil homing faktisk lykkes

  digitalWrite(PIN_Z_EN, LOW);
  tmcDriver.SGTHRS(TMC_SG_THRS);

  const uint32_t stepIntervalUs = (uint32_t)(1000000.0f / (Z_HOME_SPEED_MM_S * Z_STEPS_PER_MM));
  const long maxSteps = (long)((Z_MAX_MM - Z_MIN_MM + 25.0f) * Z_STEPS_PER_MM);
  const long ignoreStallInitialSteps = (long)(3.0f * Z_STEPS_PER_MM); // Ignorér start-strømspids

  bool stalled = false;
  for (long s = 0; s < maxSteps; s++) {
    // Tjek NC nødstop under homing
    if (g_estopArmed && digitalRead(PIN_ESTOP_NC) == HIGH) {
      g_estopActive = true;
      disableAllOutputs();
      Serial.println("[HOME] AFBRUDT AF E-STOP!");
      return false;
    }

    stepZOnce(true); // Kør opad mod øvre mekaniske stop
    delayMicroseconds(stepIntervalUs);

    if (s > ignoreStallInitialSteps && digitalRead(PIN_TMC_DIAG) == HIGH) {
      stalled = true;
      g_stallDetected = true;
      break;
    }
  }

  if (!stalled) {
    // FAIL-SAFE: ingen stall inden for den fulde søgning => Z-referencen er ukendt.
    g_homed = false;
    g_stallDetected = false;
    digitalWrite(PIN_Z_EN, HIGH);   // Frakobl Z-driver (aktiv LAV) så akslen ikke kører videre
    Serial.println("[HOME] FEJL: Ingen StallGuard4-stop inden for søgeafstand — Z IKKE homet (g_homed=false).");
    return false;
  }
  Serial.println("[HOME] StallGuard4 topstop detekteret!");

  // Sæt øvre reference og kør 2 mm fri af stoppet
  g_curZSteps = (long)((Z_MAX_MM + Z_HOME_BACKOFF_MM) * Z_STEPS_PER_MM);
  long backoffSteps = (long)(Z_HOME_BACKOFF_MM * Z_STEPS_PER_MM);
  for (long s = 0; s < backoffSteps; s++) {
    stepZOnce(false);
    delayMicroseconds(stepIntervalUs);
  }

  g_curZSteps = (long)(Z_MAX_MM * Z_STEPS_PER_MM);
  g_curZ = Z_MAX_MM;
  g_homed = true;
  g_stallDetected = false;
  g_ikError = false;

  // Sæt servoer i sikker neutral startposition og sænk Z til parkeringshøjde
  g_motion.j1Start = g_curJ1; g_motion.j1Target = 0.0f;
  g_motion.j2Start = g_curJ2; g_motion.j2Target = 0.0f;
  g_motion.j4Start = g_curJ4; g_motion.j4Target = 0.0f;
  g_motion.zStart  = g_curZ;  g_motion.zTarget  = Z_SAFE_PARK_MM;
  g_motion.gripStart = g_curGrip; g_motion.gripTarget = 0;
  g_motion.auxTarget = false;
  g_motion.elbowRight = true;
  g_motion.startMs = millis();
  g_motion.durationMs = 1000;
  g_motion.active = true;

  Serial.printf("[HOME] Færdig! Z=%.1f mm -> parkerer ved Z=%.1f mm\n", g_curZ, Z_SAFE_PARK_MM);
  return true;
}

// =============================================================================
// 11. BLØD 5.-ORDENS S-KURVE INTERPOLATION (SERVO + Z-STEPPER)
// =============================================================================
static float smoothstep5(float u) {
  u = constrain(u, 0.0f, 1.0f);
  float u3 = u * u * u;
  return u3 * (10.0f + u * (-15.0f + 6.0f * u));
}

bool commandMoveCartesian(float x, float y, float z, float phiDeg, bool elbowRight,
                          int16_t gripOpt = -1, int8_t auxOpt = -1) {
  if (g_estopActive) {
    Serial.println("[ERR] E-STOP aktiv — nulstil med RESET først");
    return false;
  }
  if (!g_homed) {
    Serial.println("[ERR] Afvist: Z er ikke homet (g_homed=false) — kør HOME først");
    return false;
  }

  ScaraIKResult ik = solveScaraIK(x, y, z, phiDeg, elbowRight);
  if (!ik.valid) {
    g_ikError = true;
    Serial.printf("[IK ERR] (%.1f, %.1f, %.1f, %.1f): %s\n", x, y, z, phiDeg, ik.errorMsg);
    return false;
  }
  g_ikError = false;

  float dj1 = fabsf(ik.theta1Deg - g_curJ1);
  float dj2 = fabsf(ik.theta2Deg - g_curJ2);
  float dj4 = fabsf(ik.theta4Deg - g_curJ4);
  float dz  = fabsf(ik.zMm - g_curZ);

  // Beregn harmonisk varighed baseret på største led- og Z-bevægelse
  float maxJointDeg = fmaxf(dj1, fmaxf(dj2, dj4 * 0.7f));
  // Matematik: quintic smoothstep har a_max = 5,7735*dTheta/T^2 -> ved R = 280 mm og 1350 ms pr. 90 deg
  // er a_tan = 5,7735*(pi/2)/1,35^2*0,28 = 1,39 m/s^2 <= 1,50 m/s^2 (gammel 650 ms gav 6,01 m/s^2).
  // Lineaer 1350 ms/90 deg alene overskrider grænsen ved små bevægelser (a ~ 1/dTheta), så der tages
  // max med konstant-acceleration-loven T = sqrt(5,7735*dTheta*R/A_TCP_MAX) (= 1,35 s ved 90 deg).
  const float A_TCP_DESIGN = 1.40f;          // m/s^2 (<= 1,50 inkl. centripetal-margin)
  float dThetaRad = maxJointDeg * (float)M_PI / 180.0f;
  float tLinMs  = (maxJointDeg / 90.0f) * 1350.0f;
  float tAccMs  = sqrtf(5.7735f * dThetaRad * 0.280f / A_TCP_DESIGN) * 1000.0f;
  float tJointMs = fmaxf(tLinMs, tAccMs);
  float tZMs     = (dz / (Z_MAX_SPEED_MM_S * 0.75f)) * 1000.0f;
  uint32_t durMs = (uint32_t)constrain((int)lroundf(fmaxf(tJointMs, tZMs)), 220, 4500);

  g_motion.j1Start    = g_curJ1;
  g_motion.j1Target   = ik.theta1Deg;
  g_motion.j2Start    = g_curJ2;
  g_motion.j2Target   = ik.theta2Deg;
  g_motion.j4Start    = g_curJ4;
  g_motion.j4Target   = ik.theta4Deg;
  g_motion.zStart     = g_curZ;
  g_motion.zTarget    = ik.zMm;
  g_motion.gripStart  = (float)g_curGrip;
  g_motion.gripTarget = (gripOpt >= 0) ? (float)constrain(gripOpt, 0, 100) : (float)g_curGrip;
  g_motion.auxTarget  = (auxOpt >= 0) ? (auxOpt != 0) : g_curAux;
  g_motion.elbowRight = elbowRight;
  g_motion.startMs    = millis();
  g_motion.durationMs = durMs;
  g_motion.active     = true;

  g_curElbowRight = elbowRight;
  digitalWrite(PIN_Z_EN, LOW);
  return true;
}

static void updateMotionLoop() {
  if (g_estopActive) return;

  float targetZMm = g_curZ;

  if (g_motion.active) {
    uint32_t elapsed = millis() - g_motion.startMs;
    float u = (g_motion.durationMs > 0) ? ((float)elapsed / (float)g_motion.durationMs) : 1.0f;
    float s = smoothstep5(u);

    g_curJ1   = g_motion.j1Start   + s * (g_motion.j1Target   - g_motion.j1Start);
    g_curJ2   = g_motion.j2Start   + s * (g_motion.j2Target   - g_motion.j2Start);
    g_curJ4   = g_motion.j4Start   + s * (g_motion.j4Target   - g_motion.j4Start);
    targetZMm = g_motion.zStart    + s * (g_motion.zTarget    - g_motion.zStart);
    g_curGrip = (uint8_t)lroundf(g_motion.gripStart + s * (g_motion.gripTarget - g_motion.gripStart));
    g_curAux  = g_motion.auxTarget;

    writeServoDeg(CH_J1_SHOULDER, g_curJ1, CAL_J1);
    writeServoDeg(CH_J2_ELBOW,    g_curJ2, CAL_J2);
    writeServoDeg(CH_J4_WRIST,    g_curJ4, CAL_J4);
    writeGripperPct(g_curGrip);
    writeAuxMosfet(g_curAux);

    solveScaraFK(g_curJ1, g_curJ2, g_curJ4, g_curX, g_curY, g_curPhi);

    if (u >= 1.0f && labs(lroundf(g_motion.zTarget * Z_STEPS_PER_MM) - g_curZSteps) <= 2) {
      g_motion.active = false;
    }
  } else {
    targetZMm = g_motion.zTarget;
  }

  // Opdatér Z-stepper ikke-blokerende mod targetZMm
  long desiredSteps = lroundf(constrain(targetZMm, Z_MIN_MM, Z_MAX_MM) * Z_STEPS_PER_MM);
  long diff = desiredSteps - g_curZSteps;
  if (diff != 0) {
    const uint32_t minStepPeriodUs = (uint32_t)(1000000.0f / (Z_MAX_SPEED_MM_S * Z_STEPS_PER_MM));
    uint32_t nowUs = micros();
    if ((uint32_t)(nowUs - g_lastStepUs) >= minStepPeriodUs) {
      g_lastStepUs = nowUs;
      stepZOnce(diff > 0);
    }
  }
}

// =============================================================================
// 12. WAYPOINT-LAGRING (NVS) & SEKVENS-AFSPILLER (DEMO / TEACH & PLAY)
// =============================================================================
static void saveWaypointsToNVS() {
  prefs.begin("scara_wp", false);
  prefs.putUInt("count", (uint32_t)g_wpCount);
  if (g_wpCount > 0) {
    prefs.putBytes("data", g_waypoints, g_wpCount * sizeof(Waypoint));
  }
  prefs.end();
}

static void loadWaypointsFromNVS() {
  prefs.begin("scara_wp", true);
  uint32_t cnt = prefs.getUInt("count", 0);
  if (cnt > MAX_WAYPOINTS) cnt = 0;
  if (cnt > 0) {
    size_t got = prefs.getBytes("data", g_waypoints, cnt * sizeof(Waypoint));
    g_wpCount = (got == cnt * sizeof(Waypoint)) ? cnt : 0;
  } else {
    g_wpCount = 0;
  }
  prefs.end();
}

static void startSequence(const Waypoint* seq, size_t len, bool isDemo) {
  if (g_estopActive || len == 0 || seq == nullptr) return;
  g_seqPtr          = seq;
  g_seqLen          = len;
  g_seqIdx          = 0;
  g_seqWaitingDwell = false;
  g_demoRunning     = isDemo;
  g_wpPlaying       = !isDemo;
  const Waypoint& wp = g_seqPtr[0];
  commandMoveCartesian(wp.x, wp.y, wp.z, wp.phi, wp.elbowRight, wp.grip, wp.auxOn ? 1 : 0);
}

static void updateSequenceLoop() {
  if (!g_demoRunning && !g_wpPlaying) return;
  if (g_estopActive) {
    g_demoRunning = false;
    g_wpPlaying   = false;
    return;
  }
  if (g_motion.active) return;

  if (!g_seqWaitingDwell) {
    g_seqDwellUntil   = millis() + g_seqPtr[g_seqIdx].dwellMs;
    g_seqWaitingDwell = true;
    return;
  }

  if ((int32_t)(millis() - g_seqDwellUntil) < 0) return;

  g_seqWaitingDwell = false;
  g_seqIdx++;
  if (g_seqIdx >= g_seqLen) {
    g_demoRunning = false;
    g_wpPlaying   = false;
    Serial.println("[SEQ] Sekvens afsluttet.");
    return;
  }

  const Waypoint& wp = g_seqPtr[g_seqIdx];
  if (!commandMoveCartesian(wp.x, wp.y, wp.z, wp.phi, wp.elbowRight, wp.grip, wp.auxOn ? 1 : 0)) {
    g_demoRunning = false;
    g_wpPlaying   = false;
  }
}

// =============================================================================
// 13. MODBUS TCP SERVER (W5500, FC03 / FC06 / FC16, 40001..40010)
// =============================================================================
static uint16_t buildStatusFlags() {
  uint16_t st = 0;
  if (g_homed)                          st |= ST_HOMED;
  if (g_motion.active)                  st |= ST_MOVING;
  if (!g_motion.active && !g_ikError)   st |= ST_IN_POSITION;
  if (g_ikError)                        st |= ST_IK_ERROR;
  if (g_stallDetected)                  st |= ST_STALL_DETECTED;
  if (g_estopActive)                    st |= ST_ESTOP_ACTIVE;
  if (g_curGrip > 50 || g_curAux)       st |= ST_TOOL_ACTIVE;
  if (g_demoRunning || g_wpPlaying)     st |= ST_DEMO_RUNNING;
  return st;
}

static void syncModbusReadRegisters() {
  g_mbRegs[REG_STATUS_FLAGS] = buildStatusFlags();
  g_mbRegs[REG_ACTUAL_X_MM]  = (uint16_t)(int16_t)lroundf(g_curX);
  g_mbRegs[REG_ACTUAL_Z_MM]  = (uint16_t)(int16_t)lroundf(g_curZ);
}

static void executeModbusCommand(uint16_t cmd) {
  switch (cmd) {
    case 0: // IDLE
      break;
    case 1: { // MOVE_ABS
      float x   = (float)(int16_t)g_mbRegs[REG_TARGET_X_MM];
      float y   = (float)(int16_t)g_mbRegs[REG_TARGET_Y_MM];
      float z   = (float)(int16_t)g_mbRegs[REG_TARGET_Z_MM];
      float phi = (float)(int16_t)g_mbRegs[REG_TARGET_PHI_DEG];
      uint8_t grip = (uint8_t)(g_mbRegs[REG_TOOL_CMD] & 0x00FF);
      bool aux     = (g_mbRegs[REG_TOOL_CMD] & 0x0100) != 0;
      bool elbowR  = (g_mbRegs[REG_ELBOW_CFG] != 0);
      commandMoveCartesian(x, y, z, phi, elbowR, grip, aux ? 1 : 0);
      break;
    }
    case 2: // HOME_Z
      homeZAxisSensorless();
      break;
    case 3: // DEMO_3PUCK
      startSequence(DEMO_SEQUENCE, DEMO_SEQUENCE_LEN, true);
      break;
    case 4: // ESTOP
      g_estopActive = true;
      g_motion.active = false;
      g_demoRunning = false;
      g_wpPlaying = false;
      disableAllOutputs();
      break;
    case 5: // CLEAR_FAULT / RESET
      if (!g_estopArmed || digitalRead(PIN_ESTOP_NC) == LOW) {
        g_estopActive = false;
        g_ikError = false;
        g_stallDetected = false;
        digitalWrite(PIN_Z_EN, LOW);
      }
      break;
    case 6: // REPLAY_WAYPOINTS
      if (g_wpCount > 0) startSequence(g_waypoints, g_wpCount, false);
      break;
    default:
      break;
  }
  g_mbRegs[REG_CMD_MODE] = 0; // Auto-clear kommando efter udførelse
}

static void handleModbusClient() {
  if (!g_ethReady) return;
  EthernetClient client = modbusServer.available();
  if (!client || !client.connected() || client.available() < 12) return;

  uint8_t req[260];
  int len = client.read(req, sizeof(req));
  if (len < 12) return;

  uint16_t txId    = (req[0] << 8) | req[1];
  uint16_t protoId = (req[2] << 8) | req[3];
  uint8_t  unitId  = req[6];
  uint8_t  fc      = req[7];
  if (protoId != 0) return;

  syncModbusReadRegisters();

  uint8_t resp[260];
  resp[0] = (txId >> 8) & 0xFF;
  resp[1] = txId & 0xFF;
  resp[2] = 0x00;
  resp[3] = 0x00;
  resp[6] = unitId;

  if (fc == 0x03) { // Read Holding Registers
    uint16_t startAddr = (req[8] << 8) | req[9];
    uint16_t qty       = (req[10] << 8) | req[11];
    if (qty == 0 || startAddr + qty > REG_COUNT) {
      resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x02;
      client.write(resp, 9);
      return;
    }
    uint8_t byteCount = (uint8_t)(qty * 2);
    uint16_t pduLen = 3 + byteCount;
    resp[4] = (pduLen >> 8) & 0xFF;
    resp[5] = pduLen & 0xFF;
    resp[7] = 0x03;
    resp[8] = byteCount;
    for (uint16_t i = 0; i < qty; i++) {
      uint16_t val = g_mbRegs[startAddr + i];
      resp[9 + i * 2]     = (val >> 8) & 0xFF;
      resp[9 + i * 2 + 1] = val & 0xFF;
    }
    client.write(resp, 9 + byteCount);
  }
  else if (fc == 0x06) { // Write Single Register
    uint16_t addr = (req[8] << 8) | req[9];
    uint16_t val  = (req[10] << 8) | req[11];
    if (addr >= REG_STATUS_FLAGS) {
      resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x02;
      client.write(resp, 9);
      return;
    }
    g_mbRegs[addr] = val;
    if (addr == REG_TOOL_CMD) {
      g_curGrip = (uint8_t)(val & 0x00FF);
      g_curAux  = (val & 0x0100) != 0;
      writeGripperPct(g_curGrip);
      writeAuxMosfet(g_curAux);
    } else if (addr == REG_CMD_MODE && val != 0) {
      executeModbusCommand(val);
    }
    memcpy(resp, req, 12);
    client.write(resp, 12);
  }
  else if (fc == 0x10) { // Write Multiple Registers
    uint16_t startAddr = (req[8] << 8) | req[9];
    uint16_t qty       = (req[10] << 8) | req[11];
    uint8_t  byteCnt   = req[12];
    if (qty == 0 || byteCnt != qty * 2 || startAddr + qty > REG_STATUS_FLAGS || len < 13 + byteCnt) {
      resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x02;
      client.write(resp, 9);
      return;
    }
    bool triggerCmd = false;
    uint16_t pendingCmd = 0;
    for (uint16_t i = 0; i < qty; i++) {
      uint16_t val = (req[13 + i * 2] << 8) | req[13 + i * 2 + 1];
      g_mbRegs[startAddr + i] = val;
      if (startAddr + i == REG_CMD_MODE && val != 0) {
        triggerCmd = true;
        pendingCmd = val;
      }
    }
    if (triggerCmd) executeModbusCommand(pendingCmd);

    resp[4] = 0; resp[5] = 6;
    resp[7] = 0x10;
    resp[8] = req[8]; resp[9] = req[9];
    resp[10] = req[10]; resp[11] = req[11];
    client.write(resp, 12);
  }
  else {
    resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x01; // Illegal function
    client.write(resp, 9);
  }
}

// =============================================================================
// 14. USB SERIAL CLI (115200 BAUD)
// =============================================================================
static void printStatusJson() {
  Serial.printf(
    "{\"x\":%.1f,\"y\":%.1f,\"z\":%.1f,\"phi\":%.1f,"
    "\"j1\":%.1f,\"j2\":%.1f,\"j4\":%.1f,"
    "\"grip\":%u,\"aux\":%d,\"elbow\":\"%s\","
    "\"homed\":%d,\"moving\":%d,\"ik_err\":%d,\"estop\":%d,"
    "\"wp_count\":%u,\"status_flags\":%u}\n",
    g_curX, g_curY, g_curZ, g_curPhi,
    g_curJ1, g_curJ2, g_curJ4,
    g_curGrip, g_curAux ? 1 : 0, g_curElbowRight ? "R" : "L",
    g_homed ? 1 : 0, g_motion.active ? 1 : 0, g_ikError ? 1 : 0, g_estopActive ? 1 : 0,
    (unsigned)g_wpCount, buildStatusFlags()
  );
}

static void processSerialCommand(String line) {
  line.trim();
  if (line.length() == 0) return;

  String upper = line;
  upper.toUpperCase();

  if (upper == "STATUS") {
    printStatusJson();
  }
  else if (upper == "HOME") {
    bool ok = homeZAxisSensorless();
    Serial.println(ok ? "OK HOME" : "ERR HOME");
  }
  else if (upper == "DEMO") {
    startSequence(DEMO_SEQUENCE, DEMO_SEQUENCE_LEN, true);
    Serial.println("OK DEMO");
  }
  else if (upper == "ESTOP") {
    g_estopActive = true;
    g_motion.active = false;
    g_demoRunning = false;
    g_wpPlaying = false;
    disableAllOutputs();
    Serial.println("OK ESTOP");
  }
  else if (upper == "RESET") {
    if (!g_estopArmed || digitalRead(PIN_ESTOP_NC) == LOW) {
      g_estopActive = false;
      g_ikError = false;
      g_stallDetected = false;
      digitalWrite(PIN_Z_EN, LOW);
      Serial.println("OK RESET");
    } else {
      Serial.println("ERR NC-ESTOP OPEN");
    }
  }
  else if (upper.startsWith("GRIP ")) {
    int pct = constrain(line.substring(5).toInt(), 0, 100);
    g_curGrip = (uint8_t)pct;
    writeGripperPct(g_curGrip);
    Serial.printf("OK GRIP %u\n", g_curGrip);
  }
  else if (upper.startsWith("AUX ") || upper.startsWith("MAGNET ") || upper.startsWith("SUCTION ")) {
    int idx = line.indexOf(' ');
    bool on = line.substring(idx + 1).toInt() != 0;
    g_curAux = on;
    writeAuxMosfet(g_curAux);
    Serial.printf("OK AUX %d\n", g_curAux ? 1 : 0);
  }
  else if (upper.startsWith("MOVE ")) {
    float x = 0, y = 0, z = 0, phi = 0;
    char cfg = g_curElbowRight ? 'R' : 'L';
    int n = sscanf(line.c_str() + 5, "%f %f %f %f %c", &x, &y, &z, &phi, &cfg);
    if (n < 3) {
      Serial.println("ERR USAGE: MOVE x y z [phi] [L|R]");
      return;
    }
    bool elbowR = (cfg == 'R' || cfg == 'r');
    if (commandMoveCartesian(x, y, z, phi, elbowR)) {
      Serial.printf("OK MOVE %.1f %.1f %.1f %.1f %c\n", x, y, z, phi, elbowR ? 'R' : 'L');
    } else {
      Serial.println("ERR IK");
    }
  }
  else if (upper == "WP ADD") {
    if (g_wpCount < MAX_WAYPOINTS) {
      g_waypoints[g_wpCount++] = { g_curX, g_curY, g_curZ, g_curPhi, g_curGrip, g_curAux, g_curElbowRight, 250 };
      saveWaypointsToNVS();
      Serial.printf("OK WP ADD #%u\n", (unsigned)g_wpCount);
    } else {
      Serial.println("ERR WP FULL");
    }
  }
  else if (upper == "WP PLAY") {
    if (g_wpCount > 0) {
      startSequence(g_waypoints, g_wpCount, false);
      Serial.printf("OK WP PLAY (%u)\n", (unsigned)g_wpCount);
    } else {
      Serial.println("ERR WP EMPTY");
    }
  }
  else if (upper == "WP CLEAR") {
    g_wpCount = 0;
    saveWaypointsToNVS();
    Serial.println("OK WP CLEAR");
  }
  else if (upper == "WP LIST") {
    for (size_t i = 0; i < g_wpCount; i++) {
      const Waypoint& w = g_waypoints[i];
      Serial.printf("#%u: X=%.1f Y=%.1f Z=%.1f PHI=%.1f GRIP=%u AUX=%d %c\n",
                    (unsigned)(i + 1), w.x, w.y, w.z, w.phi, w.grip, w.auxOn ? 1 : 0, w.elbowRight ? 'R' : 'L');
    }
  }
  else if (upper == "HELP") {
    Serial.println("Kommandoer: MOVE x y z [phi] [L|R] | HOME | GRIP 0..100 | AUX 0|1 | DEMO | STATUS | WP ADD|LIST|PLAY|CLEAR | ESTOP | RESET");
  }
  else {
    Serial.println("ERR UNKNOWN CMD (skriv HELP)");
  }
}

// =============================================================================
// 15. INDBYGGET WEB-UI (TEACH & PLAY)
// =============================================================================
const char WEB_UI_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html><html lang="da"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AAMS SCARA Rev A — Teach &amp; Play</title>
<style>
body{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:16px}
.wrap{max-width:760px;margin:auto}
h1{font-size:1.35rem;color:#38bdf8;margin:0 0 12px}
.card{background:#1e293b;border-radius:10px;padding:14px;margin-bottom:14px;border:1px solid #334155}
.row{display:flex;align-items:center;gap:10px;margin:8px 0}
.row label{width:110px;font-size:.9rem}
.row input[type=range]{flex:1}
.val{width:64px;text-align:right;font-family:monospace}
.btns{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
button{background:#0284c7;color:#fff;border:0;border-radius:6px;padding:8px 14px;font-weight:600;cursor:pointer}
button.warn{background:#dc2626} button.ok{background:#16a34a} button.sec{background:#475569}
pre{background:#020617;padding:10px;border-radius:6px;overflow:auto;font-size:.82rem}
</style></head><body><div class="wrap">
<h1>AAMS 4-Akset SCARA Robot (RRPR, Rev A) — Teach &amp; Play</h1>
<div class="card">
  <div class="row"><label>X (mm)</label><input id="x" type="range" min="110" max="340" value="220"><span class="val" id="xv">220</span></div>
  <div class="row"><label>Y (mm)</label><input id="y" type="range" min="-240" max="240" value="0"><span class="val" id="yv">0</span></div>
  <div class="row"><label>Z (mm)</label><input id="z" type="range" min="32" max="150" value="120"><span class="val" id="zv">120</span></div>
  <div class="row"><label>Phi (deg)</label><input id="phi" type="range" min="-180" max="180" value="0"><span class="val" id="phiv">0</span></div>
  <div class="row"><label>Griber (%)</label><input id="grip" type="range" min="0" max="100" value="0"><span class="val" id="gripv">0</span></div>
  <div class="row">
    <label>Konfig</label>
    <label><input id="elbow" type="checkbox" checked> Albue Højre</label>
    <label><input id="aux" type="checkbox"> Magnet/Sug</label>
  </div>
  <div class="btns">
    <button onclick="sendMove()">Flyt (IK)</button>
    <button class="ok" onclick="api('/api/home')">Home Z</button>
    <button onclick="api('/api/demo')">3-Puck Demo</button>
    <button class="warn" onclick="api('/api/estop')">E-STOP</button>
    <button class="sec" onclick="api('/api/reset')">Reset</button>
  </div>
</div>
<div class="card">
  <strong>Teach &amp; Play Waypoints</strong>
  <div class="btns">
    <button class="ok" onclick="api('/api/wp/add')">+ Gem Waypoint</button>
    <button onclick="api('/api/wp/play')">Afspil Sekvens</button>
    <button class="sec" onclick="api('/api/wp/clear')">Ryd Alle</button>
  </div>
  <pre id="wplist">Indlæser waypoints...</pre>
</div>
<div class="card"><strong>Live Status</strong><pre id="st">Forbinder...</pre></div>
</div>
<script>
['x','y','z','phi','grip'].forEach(id=>{
  const el=document.getElementById(id), v=document.getElementById(id+'v');
  el.oninput=()=>v.textContent=el.value;
});
async function api(u){const r=await fetch(u,{method:'POST'});refresh();}
async function sendMove(){
  const q=`?x=${x.value}&y=${y.value}&z=${z.value}&phi=${phi.value}&grip=${grip.value}&aux=${aux.checked?1:0}&elbow=${elbow.checked?1:0}`;
  await fetch('/api/move'+q,{method:'POST'});refresh();
}
async function refresh(){
  try{
    const s=await (await fetch('/api/status')).json();
    st.textContent=JSON.stringify(s,null,2);
    const w=await (await fetch('/api/wp/list')).text();
    wplist.textContent=w||'(Ingen waypoints gemt endnu)';
  }catch(e){}
}
setInterval(refresh,1200);refresh();
</script></body></html>
)rawliteral";

static void setupWebServer() {
  webServer.on("/", HTTP_GET, []() {
    webServer.send_P(200, "text/html", WEB_UI_HTML);
  });

  webServer.on("/api/status", HTTP_GET, []() {
    char buf[260];
    snprintf(buf, sizeof(buf),
      "{\"x\":%.1f,\"y\":%.1f,\"z\":%.1f,\"phi\":%.1f,"
      "\"j1\":%.1f,\"j2\":%.1f,\"j4\":%.1f,"
      "\"grip\":%u,\"aux\":%d,\"homed\":%d,\"moving\":%d,\"ik_err\":%d,\"estop\":%d,\"wp\":%u}",
      g_curX, g_curY, g_curZ, g_curPhi,
      g_curJ1, g_curJ2, g_curJ4,
      g_curGrip, g_curAux ? 1 : 0, g_homed ? 1 : 0, g_motion.active ? 1 : 0,
      g_ikError ? 1 : 0, g_estopActive ? 1 : 0, (unsigned)g_wpCount);
    webServer.send(200, "application/json", buf);
  });

  webServer.on("/api/move", HTTP_POST, []() {
    float x   = webServer.arg("x").toFloat();
    float y   = webServer.arg("y").toFloat();
    float z   = webServer.arg("z").toFloat();
    float phi = webServer.arg("phi").toFloat();
    int grip  = webServer.hasArg("grip") ? webServer.arg("grip").toInt() : -1;
    int aux   = webServer.hasArg("aux")  ? webServer.arg("aux").toInt()  : -1;
    bool elb  = !webServer.hasArg("elbow") || (webServer.arg("elbow").toInt() != 0);
    bool ok   = commandMoveCartesian(x, y, z, phi, elb, grip, aux);
    webServer.send(ok ? 200 : 400, "text/plain", ok ? "OK" : "IK_ERROR");
  });

  webServer.on("/api/home", HTTP_POST, []() {
    bool ok = homeZAxisSensorless();
    webServer.send(ok ? 200 : 500, "text/plain", ok ? "OK" : "ERR");
  });

  webServer.on("/api/demo", HTTP_POST, []() {
    startSequence(DEMO_SEQUENCE, DEMO_SEQUENCE_LEN, true);
    webServer.send(200, "text/plain", "OK");
  });

  webServer.on("/api/estop", HTTP_POST, []() {
    g_estopActive = true; g_motion.active = false; g_demoRunning = false; g_wpPlaying = false;
    disableAllOutputs();
    webServer.send(200, "text/plain", "ESTOP");
  });

  webServer.on("/api/reset", HTTP_POST, []() {
    if (!g_estopArmed || digitalRead(PIN_ESTOP_NC) == LOW) {
      g_estopActive = false; g_ikError = false; g_stallDetected = false;
      digitalWrite(PIN_Z_EN, LOW);
      webServer.send(200, "text/plain", "OK");
    } else {
      webServer.send(409, "text/plain", "NC_OPEN");
    }
  });

  webServer.on("/api/wp/add", HTTP_POST, []() {
    if (g_wpCount < MAX_WAYPOINTS) {
      g_waypoints[g_wpCount++] = { g_curX, g_curY, g_curZ, g_curPhi, g_curGrip, g_curAux, g_curElbowRight, 250 };
      saveWaypointsToNVS();
      webServer.send(200, "text/plain", "ADDED");
    } else {
      webServer.send(400, "text/plain", "FULL");
    }
  });

  webServer.on("/api/wp/play", HTTP_POST, []() {
    if (g_wpCount > 0) {
      startSequence(g_waypoints, g_wpCount, false);
      webServer.send(200, "text/plain", "PLAYING");
    } else {
      webServer.send(400, "text/plain", "EMPTY");
    }
  });

  webServer.on("/api/wp/clear", HTTP_POST, []() {
    g_wpCount = 0;
    saveWaypointsToNVS();
    webServer.send(200, "text/plain", "CLEARED");
  });

  webServer.on("/api/wp/list", HTTP_GET, []() {
    String out;
    for (size_t i = 0; i < g_wpCount; i++) {
      const Waypoint& w = g_waypoints[i];
      char line[96];
      snprintf(line, sizeof(line), "#%u: X=%.1f Y=%.1f Z=%.1f PHI=%.1f G=%u A=%d %c\n",
               (unsigned)(i + 1), w.x, w.y, w.z, w.phi, w.grip, w.auxOn ? 1 : 0, w.elbowRight ? 'R' : 'L');
      out += line;
    }
    webServer.send(200, "text/plain", out);
  });

  webServer.begin();
}

// =============================================================================
// 16. SETUP & LOOP
// =============================================================================
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== AAMS Pakke 5 — 4-Akset SCARA Robot (RRPR, Rev A) ===");

  pinMode(PIN_STATUS_LED, OUTPUT);
  pinMode(PIN_ESTOP_NC, INPUT_PULLUP);
  if (digitalRead(PIN_ESTOP_NC) == LOW) {
    g_estopArmed = true;
    Serial.println("[SAFE] Firmware NC-stop detekteret og armeret på GPIO32.");
  }

  // 1. PCA9685 I2C PWM
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.beginTransmission(PCA9685_ADDR);
  if (Wire.endTransmission() == 0) {
    pwm.begin();
    pwm.setOscillatorFrequency(27000000);
    pwm.setPWMFreq(PCA_FREQ_HZ);
    g_pcaReady = true;
    Serial.println("[PCA9685] Fundet på I2C 0x40 (50 Hz).");
  } else {
    Serial.println("[PCA9685] ADVARSEL: Ikke fundet på 0x40!");
  }

  // 2. TMC2209 UART Z-akse
  initTmc2209();

  // 3. Indlæs gemte Teach & Play waypoints fra NVS
  loadWaypointsFromNVS();
  Serial.printf("[NVS] Indlæst %u gemte waypoints.\n", (unsigned)g_wpCount);

  // 4. W5500 SPI Ethernet -> Modbus TCP (port 502)
  pinMode(PIN_ETH_RST, OUTPUT);
  digitalWrite(PIN_ETH_RST, LOW);  delay(10);
  digitalWrite(PIN_ETH_RST, HIGH); delay(50);
  Ethernet.init(PIN_ETH_CS);
  Ethernet.begin(ETH_MAC, ETH_IP, ETH_DNS, ETH_GW, ETH_SUBNET);
  if (Ethernet.hardwareStatus() != EthernetNoHardware) {
    modbusServer.begin();
    g_ethReady = true;
    Serial.print("[W5500] Modbus TCP aktiv på ");
    Serial.print(Ethernet.localIP());
    Serial.printf(":%u\n", MODBUS_TCP_PORT);
  } else {
    Serial.println("[W5500] Ikke tilsluttet — kører uden Modbus TCP.");
  }

  // 5. WiFi AP + Teach & Play Web-UI
  WiFi.mode(WIFI_AP);
  WiFi.softAP(WIFI_AP_SSID, WIFI_AP_PASS);
  setupWebServer();
  Serial.print("[WiFi] Teach & Play Web-UI på http://");
  Serial.println(WiFi.softAPIP());

  solveScaraFK(g_curJ1, g_curJ2, g_curJ4, g_curX, g_curY, g_curPhi);
  Serial.println("[READY] Skriv HELP for USB Serial CLI.");
}

void loop() {
  // Auto-armeret NC-nødstop (kun til laboratorieundervisning < 24 V DC SELV)
  int estopPin = digitalRead(PIN_ESTOP_NC);
  if (!g_estopArmed && estopPin == LOW) {
    g_estopArmed = true;
  }
  if (g_estopArmed && estopPin == HIGH && !g_estopActive) {
    g_estopActive = true;
    g_motion.active = false;
    g_demoRunning = false;
    g_wpPlaying = false;
    disableAllOutputs();
    Serial.println("[SAFE] E-STOP UDLØST!");
  }

  // 1. Bevægelses- og sekvensopdatering
  updateMotionLoop();
  updateSequenceLoop();

  // 2. Modbus TCP (W5500)
  handleModbusClient();

  // 3. Web-UI (WiFi)
  webServer.handleClient();

  // 4. USB Serial CLI
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (g_serialLine.length() > 0) {
        processSerialCommand(g_serialLine);
        g_serialLine = "";
      }
    } else if (g_serialLine.length() < 120) {
      g_serialLine += c;
    }
  }

  // 5. Status-LED heartbeat (hurtig blink ved fejl/E-STOP, langsom i drift)
  static uint32_t lastLedMs = 0;
  uint32_t period = g_estopActive ? 120 : (g_motion.active ? 250 : 1000);
  if (millis() - lastLedMs >= period) {
    lastLedMs = millis();
    digitalWrite(PIN_STATUS_LED, !digitalRead(PIN_STATUS_LED));
  }
}
