/*
 * =============================================================================
 * AAMS PAKKE 6 — 18-DOF HEXAPOD ROBOT ESP32 FIRMWARE
 * =============================================================================
 * Hardware:
 *   - MCU:            ESP32-WROOM-32 DevKit V1 (30-pin)
 *   - Servo Drivers:  2x PCA9685 16-ch 12-bit I2C PWM (SDA=GPIO21, SCL=GPIO22)
 *                       * 0x40 -> Legs 0..2 (Right: FR, MR, RR), ch 0..8
 *                       * 0x41 -> Legs 3..5 (Left:  FL, ML, RL), ch 0..8
 *   - Optional IMU:   MPU6050 6-DOF I2C IMU (0x68) for body self-leveling
 *   - Optional Range: HC-SR04P Ultrasonic (TRIG=GPIO18, ECHO=GPIO19)
 *                     or VL53L0X ToF (0x29, set USE_VL53L0X 1)
 *
 * Variants (compile-time selector):
 *   - HEXAPOD_VARIANT_HEAVY 0 : Kompakt Lab-Hexapod (18x MG90S)
 *       R=68 mm, Lc=32 mm, Lf=62 mm, Lt=95 mm, R_stand=158 mm, Z_stand=68 mm
 *   - HEXAPOD_VARIANT_HEAVY 1 : Stor Heavy Hexapod (18x MG996R)
 *       R=105 mm, Lc=48 mm, Lf=96 mm, Lt=148 mm, R_stand=255 mm, Z_stand=105 mm
 *
 * Author:  Aarhus Maskinmesterskole (AAMS) — Open-Source Robotlab
 * License: MIT / CERN-OHL-S v2
 * =============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Adafruit_PWMServoDriver.h>
#include <math.h>

// =============================================================================
// 1. COMPILE-TIME VARIANT & FEATURE CONFIGURATION
// =============================================================================
// 0 = Kompakt (18x MG90S), 1 = Stor Heavy (18x MG996R)
#define HEXAPOD_VARIANT_HEAVY 0

// Front distance sensor: 0 = HC-SR04P (GPIO18/19), 1 = VL53L0X (I2C 0x29)
#define USE_VL53L0X 0

#if USE_VL53L0X
  #include <Adafruit_VL53L0X.h>
#endif

// I2C & Sensor Pins
static constexpr int PIN_I2C_SDA    = 21;
static constexpr int PIN_I2C_SCL    = 22;
static constexpr int PIN_US_TRIG    = 18;
static constexpr int PIN_US_ECHO    = 19;
static constexpr int PIN_STATUS_LED = 2;

// I2C Addresses
static constexpr uint8_t PCA_ADDR_RIGHT = 0x40; // Legs 0..2 (FR, MR, RR)
static constexpr uint8_t PCA_ADDR_LEFT  = 0x41; // Legs 3..5 (FL, ML, RL)
static constexpr uint8_t MPU6050_ADDR   = 0x68;

// WiFi Access Point
static const char* WIFI_AP_SSID = "AAMS-HEXAPOD-18DOF";
static const char* WIFI_AP_PASS = "aams2026";

// Kinematics Geometry (from hexapod_params.yaml SSOT)
#if HEXAPOD_VARIANT_HEAVY == 0
  static const char* VARIANT_NAME       = "Kompakt Lab-Hexapod (18x MG90S)";
  static constexpr float R_BODY_MM      = 68.0f;
  static constexpr float L_COXA_MM      = 32.0f;
  static constexpr float L_FEMUR_MM     = 62.0f;
  static constexpr float L_TIBIA_MM     = 95.0f;
  static constexpr float R_STAND_MM     = 158.0f;
  static constexpr float Z_STAND_MM     = 68.0f;
  static constexpr float Z_SIT_MM       = 26.0f;
  static constexpr float STEP_HEIGHT_MM = 22.0f;
  static constexpr float MAX_STEP_X_MM  = 28.0f;
  static constexpr float MAX_STEP_Y_MM  = 32.0f;
  static constexpr float MAX_STEP_YAW_D = 14.0f;
  static constexpr float POSE_MAX_XY_MM = 20.0f;
  static constexpr float POSE_MAX_Z_MM  = 22.0f;
  static constexpr uint16_t SERVO_US_MIN = 550;
  static constexpr uint16_t SERVO_US_MAX = 2450;
#else
  static const char* VARIANT_NAME       = "Stor Heavy Hexapod (18x MG996R)";
  static constexpr float R_BODY_MM      = 105.0f;
  static constexpr float L_COXA_MM      = 48.0f;
  static constexpr float L_FEMUR_MM     = 96.0f;
  static constexpr float L_TIBIA_MM     = 148.0f;
  static constexpr float R_STAND_MM     = 255.0f;
  static constexpr float Z_STAND_MM     = 105.0f;
  static constexpr float Z_SIT_MM       = 42.0f;
  static constexpr float STEP_HEIGHT_MM = 34.0f;
  static constexpr float MAX_STEP_X_MM  = 45.0f;
  static constexpr float MAX_STEP_Y_MM  = 52.0f;
  static constexpr float MAX_STEP_YAW_D = 16.0f;
  static constexpr float POSE_MAX_XY_MM = 32.0f;
  static constexpr float POSE_MAX_Z_MM  = 35.0f;
  static constexpr uint16_t SERVO_US_MIN = 500;
  static constexpr uint16_t SERVO_US_MAX = 2500;
#endif

static constexpr float DEG2RAD = 0.017453292519943295f;
static constexpr float RAD2DEG = 57.29577951308232f;

// Leg mount angles around body center (+X=Right, +Y=Forward, +Z=Up)
// 0:FR, 1:MR, 2:RR (Right -> PCA 0x40) | 3:FL, 4:ML, 5:RL (Left -> PCA 0x41)
static constexpr float LEG_ANGLES_DEG[6] = { 45.0f, 0.0f, -45.0f, 135.0f, 180.0f, -135.0f };
static const char* LEG_NAMES[6]          = { "FR", "MR", "RR", "FL", "ML", "RL" };

// Servo mechanical direction (+1 or -1) & per-joint trim (deg)
// Adjust trim after mechanical assembly so 90 deg = neutral horn alignment.
static constexpr int8_t SERVO_DIR[6][3] = {
  { +1, +1, +1 }, // Leg 0 (FR): Coxa, Femur, Tibia
  { +1, +1, +1 }, // Leg 1 (MR)
  { +1, +1, +1 }, // Leg 2 (RR)
  { +1, -1, -1 }, // Leg 3 (FL): mirrored left side
  { +1, -1, -1 }, // Leg 4 (ML)
  { +1, -1, -1 }  // Leg 5 (RL)
};

static float servoTrimDeg[6][3] = {
  { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 },
  { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 }
};

// Control Loop & Autonomous Obstacle Avoidance Constants
static constexpr uint32_t CONTROL_PERIOD_MS   = 20;    // 50 Hz servo/IK update
static constexpr uint32_t SENSOR_PERIOD_MS    = 60;    // ~16 Hz ultrasonic/ToF
static constexpr float    OBSTACLE_STOP_MM    = 200.0f;
static constexpr float    OBSTACLE_CLEAR_MM   = 280.0f;
static constexpr float    SERVO_MIN_DEG       = 15.0f;
static constexpr float    SERVO_MAX_DEG       = 165.0f;

// =============================================================================
// 2. DATA STRUCTURES & GLOBAL STATE
// =============================================================================
enum GaitType : uint8_t {
  GAIT_TRIPOD = 0,
  GAIT_WAVE   = 1,
  GAIT_RIPPLE = 2
};

enum RobotMode : uint8_t {
  MODE_STAND = 0,
  MODE_SIT   = 1,
  MODE_WALK  = 2,
  MODE_AUTO  = 3,
  MODE_ESTOP = 4
};

struct BodyPose {
  float x_mm     = 0.0f;
  float y_mm     = 0.0f;
  float z_mm     = 0.0f; // Offset relative to Z_STAND_MM (+ = higher body)
  float roll_deg = 0.0f; // Around +Y (forward)
  float pitch_deg= 0.0f; // Around +X (right)
  float yaw_deg  = 0.0f; // Around +Z (up)
};

struct LegAngles {
  float coxa_deg;
  float femur_deg;
  float tibia_deg;
  bool  reachable;
};

struct ImuState {
  bool  present    = false;
  float roll_deg   = 0.0f;
  float pitch_deg  = 0.0f;
  float roll_bias  = 0.0f;
  float pitch_bias = 0.0f;
};

// Hardware Objects
Adafruit_PWMServoDriver pcaRight(PCA_ADDR_RIGHT);
Adafruit_PWMServoDriver pcaLeft(PCA_ADDR_LEFT);
WebServer server(80);
#if USE_VL53L0X
  Adafruit_VL53L0X lox;
  bool vl53Present = false;
#endif

// Runtime State
RobotMode robotMode       = MODE_STAND;
GaitType  currentGait     = GAIT_TRIPOD;
bool      selfLevelActive = false;
bool      pcaRightOk      = false;
bool      pcaLeftOk       = false;

BodyPose targetPose;
BodyPose currentPose;
ImuState imu;

float cmdVx = 0.0f; // Normalized [-1..+1] (+X = Right)
float cmdVy = 0.0f; // Normalized [-1..+1] (+Y = Forward)
float cmdWz = 0.0f; // Normalized [-1..+1] (+Z = CCW Yaw)

float gaitPhase     = 0.0f; // [0, 1)
float gaitFreqHz    = 1.1f; // Cycles per second (Tripod default)
float frontDistMm   = 999.0f;
bool  autoTurning   = false;
int   autoTurnDir   = 1;

uint32_t lastControlMs = 0;
uint32_t lastSensorMs  = 0;
String   serialBuf;

// =============================================================================
// 3. MATH & 6-DOF BODY POSE + 3-DOF ANALYTICAL LEG IK
// =============================================================================
static inline float clampf(float v, float lo, float hi) {
  return (v < lo) ? lo : ((v > hi) ? hi : v);
}

static inline float lerpf(float a, float b, float t) {
  return a + (b - a) * t;
}

/**
 * Transform world-ground foot position (wx, wy, wz) into rotated & translated
 * body frame: p_body = R_body^T * (p_world - b), where R_body = Rz(yaw)*Ry(roll)*Rx(pitch).
 */
void applyBodyPose(float wx, float wy, float wz, const BodyPose &pose,
                   float &bx, float &by, float &bz) {
  float px = wx - pose.x_mm;
  float py = wy - pose.y_mm;
  float pz = wz - pose.z_mm;

  float p = pose.pitch_deg * DEG2RAD;
  float r = pose.roll_deg  * DEG2RAD;
  float y = pose.yaw_deg   * DEG2RAD;

  float cp = cosf(p), sp = sinf(p);
  float cr = cosf(r), sr = sinf(r);
  float cy = cosf(y), sy = sinf(y);

  // R_body^T = Rx(-pitch) * Ry(-roll) * Rz(-yaw)
  // Step 1: Rz(-yaw)
  float x1 =  cy * px + sy * py;
  float y1 = -sy * px + cy * py;
  float z1 =  pz;

  // Step 2: Ry(-roll)
  float x2 =  cr * x1 - sr * z1;
  float y2 =  y1;
  float z2 =  sr * x1 + cr * z1;

  // Step 3: Rx(-pitch)
  bx =  x2;
  by =  cp * y2 + sp * z2;
  bz = -sp * y2 + cp * z2;
}

/**
 * Exact 3-DOF analytical Inverse Kinematics for leg `legIdx` (0..5).
 * Input:  (fx, fy, fz) foot target in BODY frame (mm).
 * Output: coxa_deg (0 = radial), femur_deg (+ = up), tibia_deg (-90 = right-angle knee down).
 */
bool solveLegIK(int legIdx, float fx, float fy, float fz, LegAngles &out) {
  float alpha = LEG_ANGLES_DEG[legIdx] * DEG2RAD;
  float ca = cosf(alpha);
  float sa = sinf(alpha);

  // Vector from hip mount to foot in body frame
  float dx = fx - R_BODY_MM * ca;
  float dy = fy - R_BODY_MM * sa;
  float dz = fz;

  // Rotate into leg-local frame (u = radial outward, v = tangential CCW, w = up)
  float u =  dx * ca + dy * sa;
  float v = -dx * sa + dy * ca;
  float w =  dz;

  // 1. Coxa angle
  float coxaRad = atan2f(v, u);

  // 2. Planar reach from Femur pivot to foot
  float rTotal = sqrtf(u * u + v * v);
  float r      = rTotal - L_COXA_MM;
  float D      = sqrtf(r * r + w * w);

  float minReach = fabsf(L_FEMUR_MM - L_TIBIA_MM) + 1.0f;
  float maxReach = (L_FEMUR_MM + L_TIBIA_MM) - 1.0f;

  bool reachable = true;
  if (D < minReach) {
    D = minReach;
    reachable = false;
  } else if (D > maxReach) {
    D = maxReach;
    reachable = false;
  }

  // 3. Femur & Tibia angles via Law of Cosines (knee-up insectoid solution)
  float beta = atan2f(w, r);

  float cosGamma1 = (L_FEMUR_MM * L_FEMUR_MM + D * D - L_TIBIA_MM * L_TIBIA_MM)
                    / (2.0f * L_FEMUR_MM * D);
  cosGamma1 = clampf(cosGamma1, -1.0f, 1.0f);
  float gamma1 = acosf(cosGamma1);
  float femurRad = beta + gamma1;

  float cosGamma2 = (L_FEMUR_MM * L_FEMUR_MM + L_TIBIA_MM * L_TIBIA_MM - D * D)
                    / (2.0f * L_FEMUR_MM * L_TIBIA_MM);
  cosGamma2 = clampf(cosGamma2, -1.0f, 1.0f);
  float gamma2 = acosf(cosGamma2);
  float tibiaRad = gamma2 - (float)M_PI; // -90 deg = perpendicular downward

  out.coxa_deg  = coxaRad  * RAD2DEG;
  out.femur_deg = femurRad * RAD2DEG;
  out.tibia_deg = tibiaRad * RAD2DEG;
  out.reachable = reachable;
  return reachable;
}

// =============================================================================
// 4. DUAL PCA9685 SERVO OUTPUT
// =============================================================================
bool i2cDevicePresent(uint8_t addr) {
  Wire.beginTransmission(addr);
  return (Wire.endTransmission() == 0);
}

uint16_t angleDegToTicks(float deg) {
  deg = clampf(deg, SERVO_MIN_DEG, SERVO_MAX_DEG);
  float us = SERVO_US_MIN + (deg / 180.0f) * (SERVO_US_MAX - SERVO_US_MIN);
  // 50 Hz -> 20,000 us period -> 4096 ticks
  float ticks = (us / 20000.0f) * 4096.0f;
  return (uint16_t)clampf(ticks, 80.0f, 600.0f);
}

void writeLegServos(int legIdx, const LegAngles &ang) {
  bool isLeft = (legIdx >= 3);
  int  localLeg = isLeft ? (legIdx - 3) : legIdx;
  uint8_t chBase = (uint8_t)(localLeg * 3);

  float sCoxa  = 90.0f + SERVO_DIR[legIdx][0] * ang.coxa_deg           + servoTrimDeg[legIdx][0];
  float sFemur = 90.0f + SERVO_DIR[legIdx][1] * ang.femur_deg          + servoTrimDeg[legIdx][1];
  float sTibia = 90.0f + SERVO_DIR[legIdx][2] * (ang.tibia_deg + 90.0f)+ servoTrimDeg[legIdx][2];

  if (!isLeft && pcaRightOk) {
    pcaRight.setPWM(chBase + 0, 0, angleDegToTicks(sCoxa));
    pcaRight.setPWM(chBase + 1, 0, angleDegToTicks(sFemur));
    pcaRight.setPWM(chBase + 2, 0, angleDegToTicks(sTibia));
  } else if (isLeft && pcaLeftOk) {
    pcaLeft.setPWM(chBase + 0, 0, angleDegToTicks(sCoxa));
    pcaLeft.setPWM(chBase + 1, 0, angleDegToTicks(sFemur));
    pcaLeft.setPWM(chBase + 2, 0, angleDegToTicks(sTibia));
  }
}

void disableAllServos() {
  for (uint8_t ch = 0; ch < 9; ch++) {
    if (pcaRightOk) pcaRight.setPWM(ch, 0, 0);
    if (pcaLeftOk)  pcaLeft.setPWM(ch, 0, 0);
  }
}

// =============================================================================
// 5. OPTIONAL MPU6050 6-DOF IMU (COMPLEMENTARY FILTER)
// =============================================================================
void initMPU6050() {
  if (!i2cDevicePresent(MPU6050_ADDR)) {
    imu.present = false;
    return;
  }
  // Wake up MPU6050 (PWR_MGMT_1 = 0x6B -> 0x00)
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x6B);
  Wire.write(0x00);
  Wire.endTransmission(true);

  // Set DLPF to ~44 Hz (CONFIG = 0x1A -> 0x03)
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x1A);
  Wire.write(0x03);
  Wire.endTransmission(true);

  imu.present = true;
  // Quick static bias average
  float rSum = 0.0f, pSum = 0.0f;
  for (int i = 0; i < 20; i++) {
    Wire.beginTransmission(MPU6050_ADDR);
    Wire.write(0x3B);
    Wire.endTransmission(false);
    Wire.requestFrom(MPU6050_ADDR, (uint8_t)6, (uint8_t)true);
    if (Wire.available() == 6) {
      int16_t ax = (Wire.read() << 8) | Wire.read();
      int16_t ay = (Wire.read() << 8) | Wire.read();
      int16_t az = (Wire.read() << 8) | Wire.read();
      rSum += atan2f((float)ax, (float)az) * RAD2DEG;
      pSum += atan2f((float)ay, sqrtf((float)ax * ax + (float)az * az)) * RAD2DEG;
    }
    delay(5);
  }
  imu.roll_bias  = rSum / 20.0f;
  imu.pitch_bias = pSum / 20.0f;
}

void updateMPU6050(float dtSec) {
  if (!imu.present) return;

  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return;

  Wire.requestFrom(MPU6050_ADDR, (uint8_t)14, (uint8_t)true);
  if (Wire.available() < 14) return;

  int16_t ax = (Wire.read() << 8) | Wire.read();
  int16_t ay = (Wire.read() << 8) | Wire.read();
  int16_t az = (Wire.read() << 8) | Wire.read();
  (void)((Wire.read() << 8) | Wire.read()); // temperature
  int16_t gx = (Wire.read() << 8) | Wire.read();
  int16_t gy = (Wire.read() << 8) | Wire.read();
  (void)((Wire.read() << 8) | Wire.read()); // gz

  float accRoll  = atan2f((float)ax, (float)az) * RAD2DEG - imu.roll_bias;
  float accPitch = atan2f((float)ay, sqrtf((float)ax * ax + (float)az * az)) * RAD2DEG - imu.pitch_bias;

  // Gyro sensitivity at default +-250 deg/s = 131.0 LSB/(deg/s)
  float gyroPitchRate = (float)gx / 131.0f;
  float gyroRollRate  = (float)gy / 131.0f;

  // Complementary filter (96% gyro, 4% accel)
  const float alpha = 0.96f;
  imu.roll_deg  = alpha * (imu.roll_deg  + gyroRollRate  * dtSec) + (1.0f - alpha) * accRoll;
  imu.pitch_deg = alpha * (imu.pitch_deg + gyroPitchRate * dtSec) + (1.0f - alpha) * accPitch;
}

// =============================================================================
// 6. OPTIONAL FRONT DISTANCE SENSOR (HC-SR04P / VL53L0X)
// =============================================================================
void initDistanceSensor() {
#if USE_VL53L0X
  vl53Present = lox.begin();
#else
  pinMode(PIN_US_TRIG, OUTPUT);
  pinMode(PIN_US_ECHO, INPUT);
  digitalWrite(PIN_US_TRIG, LOW);
#endif
}

void updateDistanceSensor() {
#if USE_VL53L0X
  if (!vl53Present) { frontDistMm = 999.0f; return; }
  VL53L0X_RangingMeasurementData_t measure;
  lox.rangingTest(&measure, false);
  if (measure.RangeStatus != 4) {
    frontDistMm = (float)measure.RangeMilliMeter;
  } else {
    frontDistMm = 999.0f;
  }
#else
  digitalWrite(PIN_US_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);
  // Timeout 15 ms (~2.5 m max) so we never stall the control loop
  unsigned long dur = pulseIn(PIN_US_ECHO, HIGH, 15000UL);
  if (dur == 0) {
    frontDistMm = 999.0f;
  } else {
    float rawMm = (float)dur * 0.1715f; // speed of sound 343 m/s / 2
    frontDistMm = lerpf(frontDistMm, clampf(rawMm, 20.0f, 2500.0f), 0.35f);
  }
#endif
}

// =============================================================================
// 7. GAIT ENGINE (TRIPOD / WAVE / RIPPLE)
// =============================================================================
struct GaitConfig {
  float dutyFactor;     // Fraction of cycle spent in stance
  float freqHz;         // Default gait frequency
  float phaseOffset[6]; // Phase offset per leg [0..5]
};

static constexpr GaitConfig GAIT_CONFIGS[3] = {
  // GAIT_TRIPOD: 3 swing / 3 stance -> fast & balanced
  { 0.5000f, 1.15f, { 0.0000f, 0.5000f, 0.0000f, 0.5000f, 0.0000f, 0.5000f } },
  // GAIT_WAVE: 1 swing / 5 stance -> maximum stability
  { 0.8333f, 0.65f, { 0.3333f, 0.1667f, 0.0000f, 0.8333f, 0.6667f, 0.5000f } },
  // GAIT_RIPPLE: 2 swing staggered / 4 stance -> smooth all-terrain
  { 0.6667f, 0.90f, { 0.0000f, 0.3333f, 0.6667f, 0.5000f, 0.8333f, 0.1667f } }
};

void computeLegFootTarget(int legIdx, float phase, float vx, float vy, float wz,
                          float &fx, float &fy, float &fz) {
  float alpha = LEG_ANGLES_DEG[legIdx] * DEG2RAD;
  float fx0 = R_STAND_MM * cosf(alpha);
  float fy0 = R_STAND_MM * sinf(alpha);
  float fz0 = -Z_STAND_MM;

  float speedMag = fabsf(vx) + fabsf(vy) + fabsf(wz);
  if (speedMag < 0.03f) {
    fx = fx0;
    fy = fy0;
    fz = fz0;
    return;
  }

  const GaitConfig &gc = GAIT_CONFIGS[currentGait];
  float p = fmodf(phase + gc.phaseOffset[legIdx], 1.0f);
  float swingFrac = 1.0f - gc.dutyFactor;

  float uSweep = 0.0f;
  float zLift  = 0.0f;

  if (p < swingFrac) {
    // Swing phase: cosine horizontal ease + sinusoidal vertical lift arc
    float s = p / swingFrac;
    uSweep  = -0.5f * cosf((float)M_PI * s);
    zLift   = STEP_HEIGHT_MM * sinf((float)M_PI * s);
  } else {
    // Stance phase: constant ground contact velocity
    float s = (p - swingFrac) / gc.dutyFactor;
    uSweep  = 0.5f - s;
    zLift   = 0.0f;
  }

  float dxLin = vx * MAX_STEP_X_MM * uSweep;
  float dyLin = vy * MAX_STEP_Y_MM * uSweep;

  float dTheta = wz * (MAX_STEP_YAW_D * DEG2RAD) * uSweep;
  float cdt = cosf(dTheta);
  float sdt = sinf(dTheta);
  float dxRot = fx0 * (cdt - 1.0f) - fy0 * sdt;
  float dyRot = fx0 * sdt + fy0 * (cdt - 1.0f);

  fx = fx0 + dxLin + dxRot;
  fy = fy0 + dyLin + dyRot;
  fz = fz0 + zLift;
}

// =============================================================================
// 8. CONTROL STEP (50 Hz)
// =============================================================================
void stepRobotControl(float dtSec) {
  if (robotMode == MODE_ESTOP) {
    disableAllServos();
    digitalWrite(PIN_STATUS_LED, (millis() / 150) % 2);
    return;
  }
  digitalWrite(PIN_STATUS_LED, HIGH);

  // Autonomous obstacle avoidance mode
  float effVx = cmdVx;
  float effVy = cmdVy;
  float effWz = cmdWz;

  if (robotMode == MODE_AUTO) {
    if (!autoTurning && frontDistMm < OBSTACLE_STOP_MM) {
      autoTurning = true;
      autoTurnDir = (millis() & 1) ? 1 : -1;
    } else if (autoTurning && frontDistMm > OBSTACLE_CLEAR_MM) {
      autoTurning = false;
    }

    if (autoTurning) {
      effVx = 0.0f;
      effVy = 0.0f;
      effWz = 0.75f * (float)autoTurnDir;
    } else {
      effVx = 0.0f;
      effVy = 0.75f;
      effWz = 0.0f;
    }
  } else if (robotMode == MODE_STAND || robotMode == MODE_SIT) {
    effVx = 0.0f;
    effVy = 0.0f;
    effWz = 0.0f;
  }

  // Target Z height for SIT vs STAND/WALK
  BodyPose goalPose = targetPose;
  if (robotMode == MODE_SIT) {
    goalPose.x_mm = 0.0f;
    goalPose.y_mm = 0.0f;
    goalPose.z_mm = -(Z_STAND_MM - Z_SIT_MM);
    goalPose.roll_deg = 0.0f;
    goalPose.pitch_deg = 0.0f;
    goalPose.yaw_deg = 0.0f;
  }

  // Optional IMU body self-leveling compensation
  if (selfLevelActive && imu.present && robotMode != MODE_SIT) {
    goalPose.roll_deg  = clampf(goalPose.roll_deg  - 0.70f * imu.roll_deg,  -15.0f, 15.0f);
    goalPose.pitch_deg = clampf(goalPose.pitch_deg - 0.70f * imu.pitch_deg, -15.0f, 15.0f);
  }

  // Smoothly interpolate body pose
  float blend = clampf(dtSec * 8.0f, 0.05f, 1.0f);
  currentPose.x_mm      = lerpf(currentPose.x_mm,      goalPose.x_mm,      blend);
  currentPose.y_mm      = lerpf(currentPose.y_mm,      goalPose.y_mm,      blend);
  currentPose.z_mm      = lerpf(currentPose.z_mm,      goalPose.z_mm,      blend);
  currentPose.roll_deg  = lerpf(currentPose.roll_deg,  goalPose.roll_deg,  blend);
  currentPose.pitch_deg = lerpf(currentPose.pitch_deg, goalPose.pitch_deg, blend);
  currentPose.yaw_deg   = lerpf(currentPose.yaw_deg,   goalPose.yaw_deg,   blend);

  // Advance gait phase when walking
  float speedMag = fabsf(effVx) + fabsf(effVy) + fabsf(effWz);
  if ((robotMode == MODE_WALK || robotMode == MODE_AUTO) && speedMag >= 0.03f) {
    gaitFreqHz = GAIT_CONFIGS[currentGait].freqHz;
    gaitPhase = fmodf(gaitPhase + gaitFreqHz * dtSec, 1.0f);
  }

  // Solve 6-DOF pose + 3-DOF leg IK for all 6 legs and update dual PCA9685
  for (int leg = 0; leg < 6; leg++) {
    float wx, wy, wz;
    computeLegFootTarget(leg, gaitPhase, effVx, effVy, effWz, wx, wy, wz);

    float bx, by, bz;
    applyBodyPose(wx, wy, wz, currentPose, bx, by, bz);

    LegAngles ang;
    solveLegIK(leg, bx, by, bz, ang);
    writeLegServos(leg, ang);
  }
}

// =============================================================================
// 9. COMMAND PARSER (SHARED BY USB SERIAL & WEB API)
// =============================================================================
const char* modeToStr(RobotMode m) {
  switch (m) {
    case MODE_STAND: return "STAND";
    case MODE_SIT:   return "SIT";
    case MODE_WALK:  return "WALK";
    case MODE_AUTO:  return "AUTO";
    case MODE_ESTOP: return "ESTOP";
    default:         return "UNKNOWN";
  }
}

const char* gaitToStr(GaitType g) {
  switch (g) {
    case GAIT_TRIPOD: return "tripod";
    case GAIT_WAVE:   return "wave";
    case GAIT_RIPPLE: return "ripple";
    default:          return "tripod";
  }
}

String buildStatusJson() {
  String s = "{";
  s += "\"variant\":\"" + String(VARIANT_NAME) + "\",";
  s += "\"mode\":\"" + String(modeToStr(robotMode)) + "\",";
  s += "\"gait\":\"" + String(gaitToStr(currentGait)) + "\",";
  s += "\"vx\":" + String(cmdVx, 2) + ",";
  s += "\"vy\":" + String(cmdVy, 2) + ",";
  s += "\"wz\":" + String(cmdWz, 2) + ",";
  s += "\"pose\":{\"x\":" + String(currentPose.x_mm, 1) +
       ",\"y\":" + String(currentPose.y_mm, 1) +
       ",\"z\":" + String(currentPose.z_mm, 1) +
       ",\"r\":" + String(currentPose.roll_deg, 1) +
       ",\"p\":" + String(currentPose.pitch_deg, 1) +
       ",\"yaw\":" + String(currentPose.yaw_deg, 1) + "},";
  s += "\"imu\":{\"ok\":" + String(imu.present ? "true" : "false") +
       ",\"roll\":" + String(imu.roll_deg, 1) +
       ",\"pitch\":" + String(imu.pitch_deg, 1) +
       ",\"level\":" + String(selfLevelActive ? "true" : "false") + "},";
  s += "\"dist_mm\":" + String(frontDistMm, 0) + ",";
  s += "\"pca\":{\"right\":" + String(pcaRightOk ? "true" : "false") +
       ",\"left\":" + String(pcaLeftOk ? "true" : "false") + "}";
  s += "}";
  return s;
}

String handleCommand(String line) {
  line.trim();
  if (line.length() == 0) return "";

  String upper = line;
  upper.toUpperCase();

  if (upper.startsWith("WALK")) {
    float vx = 0, vy = 0, wz = 0;
    int n = sscanf(line.c_str() + 4, "%f %f %f", &vx, &vy, &wz);
    if (n >= 2) {
      cmdVx = clampf(vx, -1.0f, 1.0f);
      cmdVy = clampf(vy, -1.0f, 1.0f);
      cmdWz = (n >= 3) ? clampf(wz, -1.0f, 1.0f) : 0.0f;
      if (robotMode != MODE_ESTOP) {
        robotMode = (fabsf(cmdVx) + fabsf(cmdVy) + fabsf(cmdWz) >= 0.03f) ? MODE_WALK : MODE_STAND;
      }
      return "OK WALK " + String(cmdVx, 2) + " " + String(cmdVy, 2) + " " + String(cmdWz, 2);
    }
    return "ERR Usage: WALK vx vy wz";
  }

  if (upper.startsWith("GAIT")) {
    if (upper.indexOf("TRIPOD") >= 0)      { currentGait = GAIT_TRIPOD; return "OK GAIT tripod"; }
    else if (upper.indexOf("WAVE") >= 0)   { currentGait = GAIT_WAVE;   return "OK GAIT wave"; }
    else if (upper.indexOf("RIPPLE") >= 0) { currentGait = GAIT_RIPPLE; return "OK GAIT ripple"; }
    return "ERR Usage: GAIT tripod|wave|ripple";
  }

  if (upper.startsWith("POSE")) {
    float x = 0, y = 0, z = 0, r = 0, p = 0, yaw = 0;
    int n = sscanf(line.c_str() + 4, "%f %f %f %f %f %f", &x, &y, &z, &r, &p, &yaw);
    if (n == 6) {
      targetPose.x_mm      = clampf(x,   -POSE_MAX_XY_MM, POSE_MAX_XY_MM);
      targetPose.y_mm      = clampf(y,   -POSE_MAX_XY_MM, POSE_MAX_XY_MM);
      targetPose.z_mm      = clampf(z,   -POSE_MAX_Z_MM,  POSE_MAX_Z_MM);
      targetPose.roll_deg  = clampf(r,   -18.0f, 18.0f);
      targetPose.pitch_deg = clampf(p,   -18.0f, 18.0f);
      targetPose.yaw_deg   = clampf(yaw, -20.0f, 20.0f);
      return "OK POSE";
    }
    return "ERR Usage: POSE x y z r p y";
  }

  if (upper == "STAND" || upper == "RESUME") {
    cmdVx = cmdVy = cmdWz = 0.0f;
    targetPose = BodyPose();
    robotMode = MODE_STAND;
    return "OK STAND";
  }

  if (upper == "SIT") {
    cmdVx = cmdVy = cmdWz = 0.0f;
    robotMode = MODE_SIT;
    return "OK SIT";
  }

  if (upper == "AUTO") {
    if (robotMode == MODE_ESTOP) return "ERR ESTOP active - send STAND to resume";
    autoTurning = false;
    robotMode = MODE_AUTO;
    return "OK AUTO";
  }

  if (upper.startsWith("LEVEL")) {
    if (upper.indexOf("ON") >= 0 || upper.indexOf("1") >= 0) {
      selfLevelActive = true;
      return "OK LEVEL ON";
    }
    selfLevelActive = false;
    return "OK LEVEL OFF";
  }

  if (upper == "ESTOP") {
    cmdVx = cmdVy = cmdWz = 0.0f;
    robotMode = MODE_ESTOP;
    disableAllServos();
    return "OK ESTOP";
  }

  if (upper == "STATUS") {
    return buildStatusJson();
  }

  if (upper == "HELP") {
    return "Commands: WALK vx vy wz | GAIT tripod|wave|ripple | POSE x y z r p y | STAND | SIT | AUTO | LEVEL ON|OFF | ESTOP | STATUS";
  }

  return "ERR Unknown command: " + line;
}

// =============================================================================
// 10. BUILT-IN WIFI AP WEB-UI (HTML5 JOYSTICK + GAIT + POSE + TELEMETRY)
// =============================================================================
static const char WEB_UI_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="da">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>AAMS 18-DOF Hexapod</title>
<style>
  :root { --bg:#0f172a; --card:#1e293b; --accent:#38bdf8; --ok:#22c55e; --warn:#f59e0b; --err:#ef4444; --txt:#f1f5f9; }
  * { box-sizing:border-box; font-family:system-ui,-apple-system,sans-serif; }
  body { margin:0; padding:12px; background:var(--bg); color:var(--txt); max-width:720px; margin:auto; }
  h1 { font-size:1.2rem; margin:4px 0 10px; color:var(--accent); display:flex; justify-content:space-between; align-items:center; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
  @media(max-width:600px){ .grid{ grid-template-columns:1fr; } }
  .card { background:var(--card); border-radius:12px; padding:12px; box-shadow:0 4px 12px rgba(0,0,0,.3); }
  .card h2 { font-size:.9rem; margin:0 0 8px; color:#94a3b8; text-transform:uppercase; letter-spacing:.05em; }
  .row { display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px; }
  button { flex:1; padding:10px 8px; border:none; border-radius:8px; background:#334155; color:var(--txt); font-weight:600; cursor:pointer; }
  button.active { background:var(--accent); color:#0f172a; }
  button.ok { background:var(--ok); color:#052e16; }
  button.warn { background:var(--warn); color:#451a03; }
  button.err { background:var(--err); color:#fff; }
  canvas { display:block; margin:auto; background:#0b1220; border-radius:50%; border:2px solid #334155; touch-action:none; }
  label { display:flex; justify-content:space-between; font-size:.85rem; margin-top:6px; }
  input[type=range] { width:100%; accent-color:var(--accent); }
  .stat { font-family:monospace; font-size:.85rem; background:#0b1220; padding:8px; border-radius:8px; line-height:1.5; }
</style>
</head>
<body>
  <h1><span>AAMS 18-DOF Hexapod</span><span id="badge" style="font-size:.8rem;color:#22c55e;">STAND</span></h1>
  <div class="grid">
    <div class="card">
      <h2>Joystick (Vx / Vy) &amp; Yaw</h2>
      <canvas id="joy" width="210" height="210"></canvas>
      <label>Yaw (Wz) <span id="wzVal">0.00</span></label>
      <input id="wz" type="range" min="-1" max="1" step="0.05" value="0">
      <div class="row" style="margin-top:8px;">
        <button class="ok" onclick="sendCmd('STAND')">STAND</button>
        <button onclick="sendCmd('SIT')">SIT</button>
        <button class="warn" onclick="sendCmd('AUTO')">AUTO</button>
        <button class="err" onclick="sendCmd('ESTOP')">E-STOP</button>
      </div>
    </div>
    <div class="card">
      <h2>Gait &amp; Body Pose</h2>
      <div class="row">
        <button id="g_tripod" class="active" onclick="setGait('tripod')">Tripod</button>
        <button id="g_wave" onclick="setGait('wave')">Wave</button>
        <button id="g_ripple" onclick="setGait('ripple')">Ripple</button>
      </div>
      <label>Height Z (mm) <span id="pzVal">0</span></label>
      <input id="pz" type="range" min="-20" max="20" step="1" value="0" oninput="sendPose()">
      <label>Pitch (deg) <span id="ppVal">0</span></label>
      <input id="pp" type="range" min="-15" max="15" step="1" value="0" oninput="sendPose()">
      <label>Roll (deg) <span id="prVal">0</span></label>
      <input id="pr" type="range" min="-15" max="15" step="1" value="0" oninput="sendPose()">
      <div class="row" style="margin-top:8px;">
        <button id="btnLvl" onclick="toggleLevel()">IMU Self-Level: OFF</button>
      </div>
      <h2>Live Telemetry</h2>
      <div class="stat" id="tel">Indlæser...</div>
    </div>
  </div>
<script>
let jx=0, jy=0, lvl=false, lastWalk=0;
const cv=document.getElementById('joy'), ctx=cv.getContext('2d'), R=105;

function sendCmd(c){ fetch('/api/cmd?c='+encodeURIComponent(c)).catch(()=>{}); }
function setGait(g){
  ['tripod','wave','ripple'].forEach(k=>document.getElementById('g_'+k).classList.toggle('active',k===g));
  sendCmd('GAIT '+g);
}
function sendPose(){
  const z=document.getElementById('pz').value, p=document.getElementById('pp').value, r=document.getElementById('pr').value;
  document.getElementById('pzVal').textContent=z;
  document.getElementById('ppVal').textContent=p;
  document.getElementById('prVal').textContent=r;
  sendCmd(`POSE 0 0 ${z} ${r} ${p} 0`);
}
function toggleLevel(){
  lvl=!lvl;
  document.getElementById('btnLvl').textContent='IMU Self-Level: '+(lvl?'ON':'OFF');
  document.getElementById('btnLvl').classList.toggle('active',lvl);
  sendCmd('LEVEL '+(lvl?'ON':'OFF'));
}
function drawJoy(){
  ctx.clearRect(0,0,210,210);
  ctx.strokeStyle='#334155'; ctx.beginPath(); ctx.moveTo(R,10); ctx.lineTo(R,200); ctx.moveTo(10,R); ctx.lineTo(200,R); ctx.stroke();
  ctx.fillStyle='#38bdf8'; ctx.beginPath(); ctx.arc(R+jx*75, R-jy*75, 22, 0, Math.PI*2); ctx.fill();
}
function pushWalk(force){
  const now=Date.now();
  if(!force && now-lastWalk<90) return;
  lastWalk=now;
  const wz=parseFloat(document.getElementById('wz').value);
  document.getElementById('wzVal').textContent=wz.toFixed(2);
  sendCmd(`WALK ${jx.toFixed(2)} ${jy.toFixed(2)} ${wz.toFixed(2)}`);
}
function setJoyFromEvent(e){
  const rect=cv.getBoundingClientRect();
  const pt=e.touches?e.touches[0]:e;
  let dx=(pt.clientX-rect.left-R)/75, dy=-(pt.clientY-rect.top-R)/75;
  const m=Math.hypot(dx,dy); if(m>1){dx/=m; dy/=m;}
  jx=dx; jy=dy; drawJoy(); pushWalk(false);
}
let dragging=false;
cv.addEventListener('pointerdown',e=>{dragging=true; cv.setPointerCapture(e.pointerId); setJoyFromEvent(e);});
cv.addEventListener('pointermove',e=>{if(dragging) setJoyFromEvent(e);});
cv.addEventListener('pointerup',()=>{dragging=false; jx=0; jy=0; drawJoy(); pushWalk(true);});
document.getElementById('wz').addEventListener('input',()=>pushWalk(false));
document.getElementById('wz').addEventListener('change',()=>{document.getElementById('wz').value=0; pushWalk(true);});
drawJoy();

setInterval(()=>{
  fetch('/api/status').then(r=>r.json()).then(d=>{
    document.getElementById('badge').textContent=d.mode;
    document.getElementById('tel').innerHTML=
      `Variant: ${d.variant}<br>`+
      `Gait: ${d.gait} | Vel: (${d.vx}, ${d.vy}, ${d.wz})<br>`+
      `IMU (${d.imu.ok?'OK':'N/A'}): Roll ${d.imu.roll}&deg; | Pitch ${d.imu.pitch}&deg;<br>`+
      `Front Dist: ${d.dist_mm} mm | PCA: R=${d.pca.right?'OK':'--'} L=${d.pca.left?'OK':'--'}`;
  }).catch(()=>{});
}, 300);
</script>
</body>
</html>
)rawliteral";

void setupWebServer() {
  WiFi.mode(WIFI_AP);
  WiFi.softAP(WIFI_AP_SSID, WIFI_AP_PASS);

  server.on("/", HTTP_GET, []() {
    server.send_P(200, "text/html", WEB_UI_HTML);
  });

  server.on("/api/status", HTTP_GET, []() {
    server.send(200, "application/json", buildStatusJson());
  });

  server.on("/api/cmd", HTTP_GET, []() {
    if (!server.hasArg("c")) {
      server.send(400, "text/plain", "ERR missing c param");
      return;
    }
    String resp = handleCommand(server.arg("c"));
    server.send(200, "text/plain", resp);
  });

  server.begin();
}

// =============================================================================
// 11. SETUP & MAIN LOOP
// =============================================================================
void setup() {
  Serial.begin(115200);
  delay(200);

  pinMode(PIN_STATUS_LED, OUTPUT);
  digitalWrite(PIN_STATUS_LED, LOW);

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);

  Serial.println();
  Serial.println(F("================================================="));
  Serial.print(F("AAMS 18-DOF Hexapod Firmware — "));
  Serial.println(VARIANT_NAME);
  Serial.println(F("================================================="));

  // Initialize Dual PCA9685
  pcaRightOk = i2cDevicePresent(PCA_ADDR_RIGHT);
  pcaLeftOk  = i2cDevicePresent(PCA_ADDR_LEFT);

  if (pcaRightOk) {
    pcaRight.begin();
    pcaRight.setOscillatorFrequency(27000000);
    pcaRight.setPWMFreq(50);
    Serial.println(F("[OK] PCA9685 Right (0x40) — Legs 0..2"));
  } else {
    Serial.println(F("[WARN] PCA9685 Right (0x40) not detected"));
  }

  if (pcaLeftOk) {
    pcaLeft.begin();
    pcaLeft.setOscillatorFrequency(27000000);
    pcaLeft.setPWMFreq(50);
    Serial.println(F("[OK] PCA9685 Left  (0x41) — Legs 3..5"));
  } else {
    Serial.println(F("[WARN] PCA9685 Left  (0x41) not detected"));
  }

  // Optional IMU & Distance Sensor
  initMPU6050();
  Serial.println(imu.present ? F("[OK] MPU6050 IMU (0x68)") : F("[INFO] MPU6050 not detected (optional)"));

  initDistanceSensor();
  Serial.println(F("[OK] Front distance sensor initialized"));

  // Start WiFi AP + Web-UI
  setupWebServer();
  Serial.print(F("[OK] WiFi AP: "));
  Serial.print(WIFI_AP_SSID);
  Serial.print(F(" | URL: http://"));
  Serial.println(WiFi.softAPIP());
  Serial.println(F("Type HELP for USB Serial CLI commands."));

  lastControlMs = millis();
  lastSensorMs  = millis();
}

void loop() {
  server.handleClient();

  // USB Serial CLI
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (serialBuf.length() > 0) {
        String resp = handleCommand(serialBuf);
        if (resp.length() > 0) Serial.println(resp);
        serialBuf = "";
      }
    } else if (serialBuf.length() < 120) {
      serialBuf += c;
    }
  }

  uint32_t now = millis();

  // Distance sensor poll (~16 Hz)
  if (now - lastSensorMs >= SENSOR_PERIOD_MS) {
    lastSensorMs = now;
    updateDistanceSensor();
  }

  // Main 50 Hz IK / Gait / IMU control tick
  if (now - lastControlMs >= CONTROL_PERIOD_MS) {
    float dtSec = (now - lastControlMs) * 0.001f;
    lastControlMs = now;
    updateMPU6050(dtSec);
    stepRobotControl(dtSec);
  }
}
