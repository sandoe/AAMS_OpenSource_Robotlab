/*
 * =============================================================================
 * AAMS PAKKE 7 — 6-DOF STEWART PLATFORM (INDUSTRIEL HEXAPOD, REV A)
 * Production ESP32 Firmware: 6-RUS (Servo) & 6-UPS (Linear Actuator)
 * =============================================================================
 * Author:   Aarhus Maskinmesterskole (AAMS)
 * License:  MIT / CERN-OHL-S v2
 * MCU:      ESP32-WROOM-32 DevKit V1 (30-pin)
 *
 * Features:
 *   1. Compile-time mode switch:
 *        STEWART_MODE_LINEAR_UPS == 0 -> 6-RUS Servo (6x MG996R/DS3218 via PCA9685)
 *        STEWART_MODE_LINEAR_UPS == 1 -> 6-UPS Linear Actuators (6x PWM/RC linear)
 *   2. Exact closed-form 6-DOF Stewart Platform Inverse Kinematics:
 *        L_i = T + R(roll, pitch, yaw) * p_i - b_i
 *        with workspace bounds, crank-rod singularity protection, and stroke limits.
 *   3. Active Maritime Wave-Compensation via MPU6050 6-DOF I2C IMU (0x68):
 *        50 Hz complementary filter reading vessel Roll & Pitch and applying
 *        (-roll, -pitch) stabilization in real time.
 *   4. W5500 SPI Ethernet Modbus TCP Server (Port 502, Holding Regs 40001..40010).
 *   5. USB Serial CLI (115200 baud): POSE, WAVE ON|OFF, DEMO, HOME, ESTOP, RESET, STATUS.
 *   6. Built-in WiFi AP ("AAMS-STEWART-6DOF" / "aams2026", http://192.168.4.1)
 *      with live 6-DOF Web-UI sliders, Wave Compensation toggle, and Wave Demo.
 *
 * Required Arduino Libraries:
 *   - Wire (ESP32 core)
 *   - SPI (ESP32 core)
 *   - WiFi (ESP32 core)
 *   - WebServer (ESP32 core)
 *   - Ethernet (Arduino Ethernet v2.x for W5500)
 *   - Adafruit PWM Servo Driver Library (PCA9685)
 * =============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Adafruit_PWMServoDriver.h>
#include <math.h>

// =============================================================================
// 1. COMPILE-TIME CONFIGURATION
// =============================================================================
// 0 = 6-RUS Servo (6x MG996R / DS3218 via PCA9685)
// 1 = 6-UPS Linear Actuators (130..195 mm stroke via PCA9685 RC-PWM channels)
#define STEWART_MODE_LINEAR_UPS 0

// Feature flags (overskrives af web-konfiguratorens autogenererede #define-linjer).
// Placér konfiguratorens linjer FØR denne blok, eller ret værdierne her.
#ifndef USE_MPU6050_WAVE_COMP
#define USE_MPU6050_WAVE_COMP 1   // 1 = MPU6050 IMU + maritim bølgekompensering
#endif
#ifndef ENABLE_W5500_MODBUS
#define ENABLE_W5500_MODBUS   1   // 1 = W5500 Ethernet + Modbus TCP port 502
#endif

#if ENABLE_W5500_MODBUS
#include <Ethernet.h>
#endif

// Hardware Pins (ESP32-WROOM-32 DevKit V1)
#define PIN_I2C_SDA        21
#define PIN_I2C_SCL        22
#define PIN_W5500_CS        5
#define PIN_W5500_RST       4
#define PIN_ESTOP_NC       32   // Active-HIGH when NC E-Stop opens (INPUT_PULLUP)
#define PIN_LED_STATUS      2   // Onboard status LED

// I2C Addresses
#define PCA9685_ADDR     0x40
#define MPU6050_ADDR     0x68

// PCA9685 PWM Configuration (50 Hz standard servo / linear actuator RC signal)
#define SERVO_PWM_FREQ_HZ   50.0f
#define SERVO_MIN_US       500.0f   // 0 deg (MG996R / DS3218)
#define SERVO_MAX_US      2500.0f   // 180 deg
#define LINEAR_MIN_US     1000.0f   // 6-UPS retracted (130.0 mm)
#define LINEAR_MAX_US     2000.0f   // 6-UPS extended  (195.0 mm)

// Control Loop Timing
#define CONTROL_LOOP_HZ    50
#define CONTROL_DT_MS      (1000 / CONTROL_LOOP_HZ)
#define CONTROL_DT_S       (1.0f / (float)CONTROL_LOOP_HZ)

// Network Configuration
static const char* WIFI_AP_SSID = "AAMS-STEWART-6DOF";
static const char* WIFI_AP_PASS = "aams2026";
static byte        ETH_MAC[6]   = { 0xDE, 0xAD, 0xBE, 0xEF, 0x07, 0x6D };
static IPAddress   ETH_IP(192, 168, 1, 107);
static IPAddress   ETH_GW(192, 168, 1, 1);
static IPAddress   ETH_SUBNET(255, 255, 255, 0);
#define MODBUS_TCP_PORT    502

// =============================================================================
// 2. KINEMATIC CONSTANTS (from stewart_params.yaml)
// =============================================================================
static constexpr float BASE_RADIUS_MM            = 92.0f;
static constexpr float PLATFORM_RADIUS_MM        = 72.0f;
static constexpr float BASE_PAIR_HALF_ANGLE_DEG  = 11.0f;
static constexpr float PLAT_PAIR_HALF_ANGLE_DEG  = 14.0f;
// SSOT-spejl (_generator/stewart_params.yaml: z_home_mm, servo_neutral_*). Verificeres af 04_calculations/verify_stewart.py
static constexpr float Z_HOME_MM                 = 155.0f;   // delta_Z mellem nedre/øvre pivotplan
static constexpr float NEUTRAL_HEIGHT_MM         = Z_HOME_MM;
static constexpr float SERVO_NEUTRAL_CRANK_DEG   = 25.19f;   // krankvinkel alpha ved Z_HOME_MM (IK-resultat)
static constexpr float SERVO_NEUTRAL_CMD_DEG_NEG = 90.0f - SERVO_NEUTRAL_CRANK_DEG; // 64.81 deg (SERVO_DIR = -1: ch0,2,4)
static constexpr float SERVO_NEUTRAL_CMD_DEG_POS = 90.0f + SERVO_NEUTRAL_CRANK_DEG; // 115.19 deg (SERVO_DIR = +1: ch1,3,5)

static constexpr float MAX_XY_MM                 = 32.0f;
static constexpr float MAX_Z_OFFSET_MM           = 30.0f;
static constexpr float MAX_TILT_DEG              = 20.0f;
static constexpr float MAX_YAW_DEG               = 28.0f;

// 6-RUS Servo Geometry
static constexpr float RUS_CRANK_MM              = 30.0f;
static constexpr float RUS_ROD_MM                = 148.0f;
static constexpr float RUS_MIN_CRANK_DEG         = -65.0f;
static constexpr float RUS_MAX_CRANK_DEG         =  65.0f;
static constexpr float RUS_SINGULARITY_RATIO_MAX =  0.985f;

// 6-UPS Linear Actuator Geometry
static constexpr float UPS_MIN_LENGTH_MM         = 130.0f;
static constexpr float UPS_MAX_LENGTH_MM         = 195.0f;

static constexpr float DEG_TO_RAD_F              = 0.017453292519943295f;
static constexpr float RAD_TO_DEG_F              = 57.29577951308232f;

// Base anchor angles (3 pairs centered at 0, 120, 240 deg, +/- 11 deg)
static constexpr float BASE_ANGLES_DEG[6] = {
  -11.0f,  11.0f,
  109.0f, 131.0f,
  229.0f, 251.0f
};

// Platform anchor angles (3 pairs centered at 60, 180, 300 deg, +/- 14 deg)
// Matched so each leg spans |delta_theta| = 35 deg symmetrically
static constexpr float PLAT_ANGLES_DEG[6] = {
  -46.0f,  46.0f,
   74.0f, 166.0f,
  194.0f, 286.0f
};

// 6-RUS Servo horn plane azimuth angles beta_i (tangential opposing pairs)
static constexpr float SERVO_BETA_DEG[6] = {
  -90.0f,  90.0f,
   30.0f, 210.0f,
  150.0f, 330.0f
};

// Servo rotation direction (+1 or -1) because paired servos face opposite sides
static constexpr float SERVO_DIR[6] = { -1.0f, 1.0f, -1.0f, 1.0f, -1.0f, 1.0f };

// Per-channel mechanical trim offsets in degrees (adjust during commissioning)
static float servoTrimDeg[6] = { 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f };

// Precomputed anchor coordinates
struct Vec3 {
  float x;
  float y;
  float z;
};

static Vec3 baseAnchors[6];
static Vec3 platAnchors[6];
static float cosBeta[6];
static float sinBeta[6];

// =============================================================================
// 3. DATA STRUCTURES & SYSTEM STATE
// =============================================================================
enum IKErrorCode : uint8_t {
  IK_OK                  = 0,
  IK_ERR_WORKSPACE_LIMIT = 1,
  IK_ERR_UPS_STROKE      = 2,
  IK_ERR_RUS_SINGULARITY = 3,
  IK_ERR_RUS_ANGLE_LIMIT = 4
};

struct Pose6DOF {
  float x;      // mm      [-32, +32]
  float y;      // mm      [-32, +32]
  float z;      // mm      heave offset from NEUTRAL_HEIGHT_MM [-30, +30]
  float roll;   // deg     [-20, +20]
  float pitch;  // deg     [-20, +20]
  float yaw;    // deg     [-28, +28]
};

struct StewartIKResult {
  bool    valid;
  uint8_t errorCode;
  float   strutLen[6];   // ||L_i|| in mm
  float   crankDeg[6];   // 6-RUS alpha_i in deg
  float   servoDeg[6];   // mapped servo command [0..180] deg
};

// Modbus TCP Holding Registers (40001..40010 -> index 0..9)
#define HR_COUNT         10
#define HR_CMD_MODE       0  // 40001: 0=IDLE, 1=POSE, 2=HOME, 3=DEMO, 99=RESET
#define HR_X              1  // 40002: int16 (0.1 mm)
#define HR_Y              2  // 40003: int16 (0.1 mm)
#define HR_Z              3  // 40004: int16 (0.1 mm, heave offset)
#define HR_ROLL           4  // 40005: int16 (0.1 deg)
#define HR_PITCH          5  // 40006: int16 (0.1 deg)
#define HR_YAW            6  // 40007: int16 (0.1 deg)
#define HR_WAVE_COMP_EN   7  // 40008: 0=OFF, 1=ON
#define HR_STATUS_FLAGS   8  // 40009: bitmask
#define HR_ERROR_CODE     9  // 40010: last IK error code

// STATUS_FLAGS bitmask (Holding Register 40009)
#define FLAG_READY            (1U << 0)
#define FLAG_IK_VALID         (1U << 1)
#define FLAG_WAVE_COMP_ACTIVE (1U << 2)
#define FLAG_DEMO_ACTIVE      (1U << 3)
#define FLAG_ESTOP_ACTIVE     (1U << 4)
#define FLAG_IMU_OK           (1U << 5)
#define FLAG_MODE_UPS         (1U << 6)

static uint16_t holdingRegs[HR_COUNT] = { 0 };

// Hardware Objects
static Adafruit_PWMServoDriver pwm(PCA9685_ADDR);
static WebServer               webServer(80);
#if ENABLE_W5500_MODBUS
static EthernetServer          modbusServer(MODBUS_TCP_PORT);
#endif
static bool                    ethernetReady = false;

// Runtime State
static Pose6DOF        targetPose    = { 0, 0, 0, 0, 0, 0 };
static Pose6DOF        smoothedPose  = { 0, 0, 0, 0, 0, 0 };
static Pose6DOF        appliedPose   = { 0, 0, 0, 0, 0, 0 };
static StewartIKResult lastIK;

static bool            waveCompEnabled = false;
static bool            demoActive      = false;
static bool            estopLatched    = false;
static uint32_t        demoStartMs     = 0;
static uint32_t        lastLoopMs      = 0;

// MPU6050 IMU State
static bool            imuReady        = false;
static float           gyroBiasX       = 0.0f;
static float           gyroBiasY       = 0.0f;
static float           imuRollDeg      = 0.0f;
static float           imuPitchDeg     = 0.0f;
static constexpr float IMU_COMP_ALPHA  = 0.96f;
static constexpr float IMU_DEADBAND    = 0.25f;

// Serial input buffer
static String          serialLine;

// =============================================================================
// 4. GEOMETRY INITIALIZATION & CLOSED-FORM 6-DOF INVERSE KINEMATICS
// =============================================================================
static void initGeometry() {
  for (int i = 0; i < 6; i++) {
    float bRad = BASE_ANGLES_DEG[i] * DEG_TO_RAD_F;
    float pRad = PLAT_ANGLES_DEG[i] * DEG_TO_RAD_F;
    float betaRad = SERVO_BETA_DEG[i] * DEG_TO_RAD_F;

    baseAnchors[i] = {
      BASE_RADIUS_MM * cosf(bRad),
      BASE_RADIUS_MM * sinf(bRad),
      0.0f
    };
    platAnchors[i] = {
      PLATFORM_RADIUS_MM * cosf(pRad),
      PLATFORM_RADIUS_MM * sinf(pRad),
      0.0f
    };
    cosBeta[i] = cosf(betaRad);
    sinBeta[i] = sinf(betaRad);
  }
}

/**
 * Exact closed-form 6-DOF Stewart Platform Inverse Kinematics.
 *   x, y:            horizontal surge/sway offset [mm]
 *   z:               vertical heave offset from NEUTRAL_HEIGHT_MM [mm]
 *   rollDeg:         rotation about X-axis (phi) [deg]
 *   pitchDeg:        rotation about Y-axis (theta) [deg]
 *   yawDeg:          rotation about Z-axis (psi) [deg]
 *
 * Computes:
 *   L_i = T + R_z(yaw) * R_y(pitch) * R_x(roll) * p_i - b_i
 *   6-UPS: ||L_i|| checked against [UPS_MIN_LENGTH_MM, UPS_MAX_LENGTH_MM]
 *   6-RUS: alpha_i = asin(g_i / sqrt(e_i^2 + f_i^2)) - atan2(f_i, e_i)
 *          with singularity margin and servo horn limits.
 */
StewartIKResult solveStewartIK(float x, float y, float z,
                               float rollDeg, float pitchDeg, float yawDeg) {
  StewartIKResult res;
  res.valid     = false;
  res.errorCode = IK_OK;

  // 1. Cartesian workspace envelope check
  if (fabsf(x) > MAX_XY_MM || fabsf(y) > MAX_XY_MM ||
      fabsf(z) > MAX_Z_OFFSET_MM ||
      fabsf(rollDeg) > MAX_TILT_DEG || fabsf(pitchDeg) > MAX_TILT_DEG ||
      fabsf(yawDeg) > MAX_YAW_DEG) {
    res.errorCode = IK_ERR_WORKSPACE_LIMIT;
    return res;
  }

  // 2. ZYX Tait-Bryan Rotation Matrix R = Rz(psi) * Ry(theta) * Rx(phi)
  const float phi   = rollDeg  * DEG_TO_RAD_F;
  const float theta = pitchDeg * DEG_TO_RAD_F;
  const float psi   = yawDeg   * DEG_TO_RAD_F;

  const float cPhi = cosf(phi),   sPhi = sinf(phi);
  const float cTh  = cosf(theta), sTh  = sinf(theta);
  const float cPsi = cosf(psi),   sPsi = sinf(psi);

  const float r00 = cPsi * cTh;
  const float r01 = cPsi * sTh * sPhi - sPsi * cPhi;
  const float r10 = sPsi * cTh;
  const float r11 = sPsi * sTh * sPhi + cPsi * cPhi;
  const float r20 = -sTh;
  const float r21 = cTh * sPhi;

  const float zAbs = NEUTRAL_HEIGHT_MM + z;
  const float rodSqMinusCrankSq = (RUS_ROD_MM * RUS_ROD_MM) - (RUS_CRANK_MM * RUS_CRANK_MM);

  // 3. Solve all 6 legs
  for (int i = 0; i < 6; i++) {
    const float px = platAnchors[i].x;
    const float py = platAnchors[i].y;

    // Platform anchor in base frame (pz == 0 in platform frame)
    const float qx = x + (r00 * px + r01 * py);
    const float qy = y + (r10 * px + r11 * py);
    const float qz = zAbs + (r20 * px + r21 * py);

    // Strut vector L_i = Q_i - B_i
    const float lx = qx - baseAnchors[i].x;
    const float ly = qy - baseAnchors[i].y;
    const float lz = qz - baseAnchors[i].z;

    const float lenSq = lx * lx + ly * ly + lz * lz;
    const float len   = sqrtf(lenSq);
    res.strutLen[i]   = len;

#if STEWART_MODE_LINEAR_UPS == 1
    // 6-UPS Linear Actuator stroke validation
    if (len < UPS_MIN_LENGTH_MM || len > UPS_MAX_LENGTH_MM) {
      res.errorCode = IK_ERR_UPS_STROKE;
      return res;
    }
    res.crankDeg[i] = 0.0f;
    float normStroke = (len - UPS_MIN_LENGTH_MM) / (UPS_MAX_LENGTH_MM - UPS_MIN_LENGTH_MM);
    res.servoDeg[i]  = constrain(normStroke * 180.0f, 0.0f, 180.0f);
#else
    // 6-RUS Rotary Servo closed-form solution:
    //   e_i * sin(alpha_i) + f_i * cos(alpha_i) = g_i
    const float e = 2.0f * RUS_CRANK_MM * lz;
    const float f = 2.0f * RUS_CRANK_MM * (lx * cosBeta[i] + ly * sinBeta[i]);
    const float g = lenSq - rodSqMinusCrankSq;

    const float denom = hypotf(e, f);
    if (denom < 1e-4f) {
      res.errorCode = IK_ERR_RUS_SINGULARITY;
      return res;
    }
    const float ratio = g / denom;
    if (fabsf(ratio) > RUS_SINGULARITY_RATIO_MAX) {
      res.errorCode = IK_ERR_RUS_SINGULARITY;
      return res;
    }

    const float alphaRad = asinf(ratio) - atan2f(f, e);
    const float alphaDeg = alphaRad * RAD_TO_DEG_F;

    if (alphaDeg < RUS_MIN_CRANK_DEG || alphaDeg > RUS_MAX_CRANK_DEG) {
      res.errorCode = IK_ERR_RUS_ANGLE_LIMIT;
      return res;
    }

    res.crankDeg[i] = alphaDeg;
    float cmdDeg = 90.0f + SERVO_DIR[i] * alphaDeg + servoTrimDeg[i];
    res.servoDeg[i] = constrain(cmdDeg, 10.0f, 170.0f);
#endif
  }

  res.valid     = true;
  res.errorCode = IK_OK;
  return res;
}

// =============================================================================
// 5. ACTUATOR OUTPUT (PCA9685)
// =============================================================================
static uint16_t usToPwmTicks(float pulseUs) {
  // 12-bit PCA9685 @ 50 Hz -> 20,000 us per 4096 ticks
  float ticks = (pulseUs / 20000.0f) * 4096.0f;
  return (uint16_t)constrain((int)lroundf(ticks), 0, 4095);
}

static void writeActuators(const StewartIKResult& ik) {
  if (!ik.valid || estopLatched) return;

  for (int i = 0; i < 6; i++) {
#if STEWART_MODE_LINEAR_UPS == 1
    float frac = (ik.strutLen[i] - UPS_MIN_LENGTH_MM) /
                 (UPS_MAX_LENGTH_MM - UPS_MIN_LENGTH_MM);
    frac = constrain(frac, 0.0f, 1.0f);
    float us = LINEAR_MIN_US + frac * (LINEAR_MAX_US - LINEAR_MIN_US);
#else
    float us = SERVO_MIN_US + (ik.servoDeg[i] / 180.0f) * (SERVO_MAX_US - SERVO_MIN_US);
#endif
    pwm.setPWM(i, 0, usToPwmTicks(us));
  }
}

static void disableActuators() {
  for (int i = 0; i < 6; i++) {
    pwm.setPWM(i, 0, 0);  // Release PWM torque
  }
}

// =============================================================================
// 6. MPU6050 6-DOF IMU & ACTIVE MARITIME WAVE-COMPENSATION
// =============================================================================
#if USE_MPU6050_WAVE_COMP
static bool mpuWriteReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(reg);
  Wire.write(val);
  return (Wire.endTransmission() == 0);
}

static bool mpuReadRaw(int16_t& ax, int16_t& ay, int16_t& az,
                       int16_t& gx, int16_t& gy, int16_t& gz) {
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((uint8_t)MPU6050_ADDR, (uint8_t)14, (uint8_t)true) != 14) {
    return false;
  }
  ax = (Wire.read() << 8) | Wire.read();
  ay = (Wire.read() << 8) | Wire.read();
  az = (Wire.read() << 8) | Wire.read();
  Wire.read(); Wire.read(); // temperature (ignored)
  gx = (Wire.read() << 8) | Wire.read();
  gy = (Wire.read() << 8) | Wire.read();
  gz = (Wire.read() << 8) | Wire.read();
  return true;
}

static bool initMPU6050() {
  // Wake up MPU6050 (PWR_MGMT_1 = 0x00), +/- 2g accel, +/- 250 deg/s gyro, DLPF 42 Hz
  if (!mpuWriteReg(0x6B, 0x00)) return false;
  delay(20);
  mpuWriteReg(0x1A, 0x03); // CONFIG: DLPF ~44 Hz
  mpuWriteReg(0x1B, 0x00); // GYRO_CONFIG: +/- 250 deg/s (131 LSB/deg/s)
  mpuWriteReg(0x1C, 0x00); // ACCEL_CONFIG: +/- 2g (16384 LSB/g)

  // Quick stationary gyro bias calibration (100 samples ~ 200 ms)
  long sumGx = 0, sumGy = 0;
  int validSamples = 0;
  for (int k = 0; k < 100; k++) {
    int16_t ax, ay, az, gx, gy, gz;
    if (mpuReadRaw(ax, ay, az, gx, gy, gz)) {
      sumGx += gx;
      sumGy += gy;
      validSamples++;
    }
    delay(2);
  }
  if (validSamples < 20) return false;

  gyroBiasX = ((float)sumGx / (float)validSamples) / 131.0f;
  gyroBiasY = ((float)sumGy / (float)validSamples) / 131.0f;
  imuRollDeg  = 0.0f;
  imuPitchDeg = 0.0f;
  return true;
}

static void updateIMU(float dt) {
  if (!imuReady) return;
  int16_t ax, ay, az, gx, gy, gz;
  if (!mpuReadRaw(ax, ay, az, gx, gy, gz)) return;

  const float axG = (float)ax / 16384.0f;
  const float ayG = (float)ay / 16384.0f;
  const float azG = (float)az / 16384.0f;

  const float gxDps = ((float)gx / 131.0f) - gyroBiasX;
  const float gyDps = ((float)gy / 131.0f) - gyroBiasY;

  const float accRollDeg  = atan2f(ayG, azG) * RAD_TO_DEG_F;
  const float accPitchDeg = atan2f(-axG, sqrtf(ayG * ayG + azG * azG)) * RAD_TO_DEG_F;

  // Complementary filter (50 Hz)
  imuRollDeg  = IMU_COMP_ALPHA * (imuRollDeg  + gxDps * dt) + (1.0f - IMU_COMP_ALPHA) * accRollDeg;
  imuPitchDeg = IMU_COMP_ALPHA * (imuPitchDeg + gyDps * dt) + (1.0f - IMU_COMP_ALPHA) * accPitchDeg;
}
#else
// Bølgekompensering deaktiveret ved kompilering: ingen IMU-kode, imuReady forbliver false.
static bool initMPU6050() { return false; }
static void updateIMU(float) {}
#endif

// =============================================================================
// 7. MODBUS TCP SERVER (W5500 SPI ETHERNET, PORT 502)
// =============================================================================
static void syncHoldingRegsFromState() {
  holdingRegs[HR_X]            = (uint16_t)(int16_t)lroundf(targetPose.x * 10.0f);
  holdingRegs[HR_Y]            = (uint16_t)(int16_t)lroundf(targetPose.y * 10.0f);
  holdingRegs[HR_Z]            = (uint16_t)(int16_t)lroundf(targetPose.z * 10.0f);
  holdingRegs[HR_ROLL]         = (uint16_t)(int16_t)lroundf(targetPose.roll * 10.0f);
  holdingRegs[HR_PITCH]        = (uint16_t)(int16_t)lroundf(targetPose.pitch * 10.0f);
  holdingRegs[HR_YAW]          = (uint16_t)(int16_t)lroundf(targetPose.yaw * 10.0f);
  holdingRegs[HR_WAVE_COMP_EN] = waveCompEnabled ? 1 : 0;

  uint16_t flags = 0;
  if (!estopLatched)    flags |= FLAG_READY;
  if (lastIK.valid)     flags |= FLAG_IK_VALID;
  if (waveCompEnabled)  flags |= FLAG_WAVE_COMP_ACTIVE;
  if (demoActive)       flags |= FLAG_DEMO_ACTIVE;
  if (estopLatched)     flags |= FLAG_ESTOP_ACTIVE;
  if (imuReady)         flags |= FLAG_IMU_OK;
#if STEWART_MODE_LINEAR_UPS == 1
  flags |= FLAG_MODE_UPS;
#endif
  holdingRegs[HR_STATUS_FLAGS] = flags;
  holdingRegs[HR_ERROR_CODE]   = lastIK.errorCode;
}

static void applyModbusWrite(uint16_t regIdx) {
  if (regIdx == HR_CMD_MODE) {
    uint16_t cmd = holdingRegs[HR_CMD_MODE];
    if (cmd == 1) {
      demoActive = false;
      targetPose.x     = ((int16_t)holdingRegs[HR_X]) / 10.0f;
      targetPose.y     = ((int16_t)holdingRegs[HR_Y]) / 10.0f;
      targetPose.z     = ((int16_t)holdingRegs[HR_Z]) / 10.0f;
      targetPose.roll  = ((int16_t)holdingRegs[HR_ROLL]) / 10.0f;
      targetPose.pitch = ((int16_t)holdingRegs[HR_PITCH]) / 10.0f;
      targetPose.yaw   = ((int16_t)holdingRegs[HR_YAW]) / 10.0f;
    } else if (cmd == 2) {
      demoActive = false;
      targetPose = { 0, 0, 0, 0, 0, 0 };
    } else if (cmd == 3) {
      demoActive  = true;
      demoStartMs = millis();
    } else if (cmd == 99) {
      if (digitalRead(PIN_ESTOP_NC) == LOW) {
        estopLatched = false;
      }
    }
  } else if (regIdx >= HR_X && regIdx <= HR_YAW) {
    demoActive = false;
    targetPose.x     = ((int16_t)holdingRegs[HR_X]) / 10.0f;
    targetPose.y     = ((int16_t)holdingRegs[HR_Y]) / 10.0f;
    targetPose.z     = ((int16_t)holdingRegs[HR_Z]) / 10.0f;
    targetPose.roll  = ((int16_t)holdingRegs[HR_ROLL]) / 10.0f;
    targetPose.pitch = ((int16_t)holdingRegs[HR_PITCH]) / 10.0f;
    targetPose.yaw   = ((int16_t)holdingRegs[HR_YAW]) / 10.0f;
  } else if (regIdx == HR_WAVE_COMP_EN) {
    waveCompEnabled = (holdingRegs[HR_WAVE_COMP_EN] != 0) && imuReady;
  }
}

#if ENABLE_W5500_MODBUS
static void pollModbusTCP() {
  if (!ethernetReady) return;
  EthernetClient client = modbusServer.available();
  if (!client || client.available() < 12) return;

  uint8_t req[260];
  int n = client.read(req, sizeof(req));
  if (n < 12) return;

  const uint16_t txId   = (req[0] << 8) | req[1];
  const uint8_t  unitId = req[6];
  const uint8_t  fc     = req[7];
  const uint16_t addr   = (req[8] << 8) | req[9];
  const uint16_t valQty = (req[10] << 8) | req[11];

  uint8_t resp[260];
  resp[0] = (txId >> 8) & 0xFF;
  resp[1] = txId & 0xFF;
  resp[2] = 0x00;
  resp[3] = 0x00;
  resp[6] = unitId;

  if (fc == 0x03) {
    // Read Holding Registers
    if (addr + valQty > HR_COUNT || valQty == 0) {
      resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x02;
      client.write(resp, 9);
      return;
    }
    syncHoldingRegsFromState();
    uint8_t byteCount = valQty * 2;
    uint16_t pduLen = 3 + byteCount;
    resp[4] = (pduLen >> 8) & 0xFF;
    resp[5] = pduLen & 0xFF;
    resp[7] = 0x03;
    resp[8] = byteCount;
    for (uint16_t i = 0; i < valQty; i++) {
      uint16_t v = holdingRegs[addr + i];
      resp[9 + 2 * i]     = (v >> 8) & 0xFF;
      resp[9 + 2 * i + 1] = v & 0xFF;
    }
    client.write(resp, 9 + byteCount);
  } else if (fc == 0x06) {
    // Write Single Register
    if (addr >= HR_STATUS_FLAGS) {
      resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x02;
      client.write(resp, 9);
      return;
    }
    holdingRegs[addr] = valQty;
    applyModbusWrite(addr);
    resp[4] = 0; resp[5] = 6;
    memcpy(&resp[7], &req[7], 5);
    client.write(resp, 12);
  } else if (fc == 0x10) {
    // Write Multiple Registers
    if (addr + valQty > HR_STATUS_FLAGS || valQty == 0 || n < 13 + valQty * 2) {
      resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x02;
      client.write(resp, 9);
      return;
    }
    for (uint16_t i = 0; i < valQty; i++) {
      holdingRegs[addr + i] = (req[13 + 2 * i] << 8) | req[14 + 2 * i];
    }
    for (uint16_t i = 0; i < valQty; i++) {
      applyModbusWrite(addr + i);
    }
    resp[4] = 0; resp[5] = 6;
    resp[7] = 0x10;
    resp[8] = req[8]; resp[9] = req[9];
    resp[10] = req[10]; resp[11] = req[11];
    client.write(resp, 12);
  } else {
    resp[4] = 0; resp[5] = 3; resp[7] = fc | 0x80; resp[8] = 0x01;
    client.write(resp, 9);
  }
}
#else
static void pollModbusTCP() {}  // Modbus TCP deaktiveret ved kompilering (ENABLE_W5500_MODBUS=0)
#endif

// =============================================================================
// 8. BUILT-IN WIFI AP WEB-UI (http://192.168.4.1)
// =============================================================================
static const char WEB_UI_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="da">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AAMS 6-DOF Stewart Platform</title>
<style>
  body{font-family:system-ui,-apple-system,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:16px}
  .wrap{max-width:760px;margin:0 auto}
  h1{font-size:1.35rem;margin:0 0 4px;color:#38bdf8}
  .sub{color:#94a3b8;font-size:.85rem;margin-bottom:14px}
  .card{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:14px;margin-bottom:12px}
  .row{display:flex;align-items:center;gap:10px;margin:8px 0}
  .row label{width:76px;font-weight:600;font-size:.9rem}
  .row input[type=range]{flex:1;accent-color:#38bdf8}
  .row span{width:74px;text-align:right;font-family:monospace;font-size:.9rem}
  .btns{display:flex;flex-wrap:wrap;gap:8px}
  button{border:none;border-radius:7px;padding:10px 14px;font-weight:700;cursor:pointer;color:#0f172a;background:#38bdf8}
  button.sec{background:#475569;color:#f8fafc}
  button.ok{background:#22c55e}
  button.warn{background:#f59e0b}
  button.danger{background:#ef4444;color:#fff}
  .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-family:monospace;font-size:.82rem}
  .pill{background:#0f172a;border:1px solid #334155;border-radius:6px;padding:6px 8px}
</style>
</head>
<body>
<div class="wrap">
  <h1>AAMS Pakke 7 &mdash; 6-DOF Stewart Platform</h1>
  <div class="sub">Industriel Hexapod (6-RUS / 6-UPS) &middot; MPU6050 B&oslash;lgekompensering &middot; Modbus TCP :502</div>

  <div class="card">
    <div class="row"><label>X (mm)</label><input id="x" type="range" min="-25" max="25" step="0.5" value="0" oninput="sendPose()"><span id="vx">0.0</span></div>
    <div class="row"><label>Y (mm)</label><input id="y" type="range" min="-25" max="25" step="0.5" value="0" oninput="sendPose()"><span id="vy">0.0</span></div>
    <div class="row"><label>Z (mm)</label><input id="z" type="range" min="-25" max="15" step="0.5" value="0" oninput="sendPose()"><span id="vz">0.0</span></div>
    <div class="row"><label>Roll (&deg;)</label><input id="r" type="range" min="-15" max="15" step="0.5" value="0" oninput="sendPose()"><span id="vr">0.0</span></div>
    <div class="row"><label>Pitch (&deg;)</label><input id="p" type="range" min="-15" max="15" step="0.5" value="0" oninput="sendPose()"><span id="vp">0.0</span></div>
    <div class="row"><label>Yaw (&deg;)</label><input id="w" type="range" min="-20" max="20" step="0.5" value="0" oninput="sendPose()"><span id="vw">0.0</span></div>
    <div class="btns" style="margin-top:12px">
      <button onclick="cmd('home')">HOME</button>
      <button class="ok" id="btnWave" onclick="toggleWave()">B&Oslash;LGEKOMP: OFF</button>
      <button class="warn" onclick="cmd('demo')">WAVE DEMO</button>
      <button class="danger" onclick="cmd('estop')">E-STOP</button>
      <button class="sec" onclick="cmd('reset')">RESET</button>
    </div>
  </div>

  <div class="card">
    <div class="grid" id="telemetry">Indl&aelig;ser telemetri...</div>
  </div>
</div>
<script>
let waveOn = false;
function sendPose(){
  const x=xEl.value,y=yEl.value,z=zEl.value,r=rEl.value,p=pEl.value,w=wEl.value;
  vx.textContent=Number(x).toFixed(1); vy.textContent=Number(y).toFixed(1); vz.textContent=Number(z).toFixed(1);
  vr.textContent=Number(r).toFixed(1); vp.textContent=Number(p).toFixed(1); vw.textContent=Number(w).toFixed(1);
  fetch(`/api/pose?x=${x}&y=${y}&z=${z}&r=${r}&p=${p}&w=${w}`);
}
function cmd(c){
  if(c==='home'){[xEl,yEl,zEl,rEl,pEl,wEl].forEach(e=>e.value=0);sendPose();}
  fetch(`/api/cmd?c=${c}`);
}
function toggleWave(){
  waveOn = !waveOn;
  fetch(`/api/cmd?c=${waveOn?'wave_on':'wave_off'}`);
}
const xEl=document.getElementById('x'),yEl=document.getElementById('y'),zEl=document.getElementById('z'),
      rEl=document.getElementById('r'),pEl=document.getElementById('p'),wEl=document.getElementById('w');
async function poll(){
  try{
    const d = await (await fetch('/api/status')).json();
    waveOn = d.wave;
    document.getElementById('btnWave').textContent = 'BØLGEKOMP: ' + (d.wave ? 'ON' : 'OFF');
    let html = `
      <div class="pill">Mode: <b>${d.mode}</b></div>
      <div class="pill">IK: <b>${d.ik_valid?'OK':'ERR '+d.ik_err}</b></div>
      <div class="pill">E-STOP: <b>${d.estop?'AKTIV':'OK'}</b></div>
      <div class="pill">IMU Roll: <b>${d.imu_roll.toFixed(1)}&deg;</b></div>
      <div class="pill">IMU Pitch: <b>${d.imu_pitch.toFixed(1)}&deg;</b></div>
      <div class="pill">Demo: <b>${d.demo?'ON':'OFF'}</b></div>`;
    for(let i=0;i<6;i++){
      html += `<div class="pill">Ben ${i+1}: ${d.len[i].toFixed(1)} mm (${d.crank[i].toFixed(1)}&deg;)</div>`;
    }
    document.getElementById('telemetry').innerHTML = html;
  }catch(e){}
}
setInterval(poll, 250);
poll();
</script>
</body>
</html>
)rawliteral";

static String buildStatusJson() {
  String s = "{";
  s += "\"mode\":\"";
#if STEWART_MODE_LINEAR_UPS == 1
  s += "6-UPS";
#else
  s += "6-RUS";
#endif
  s += "\",\"ik_valid\":" + String(lastIK.valid ? "true" : "false");
  s += ",\"ik_err\":" + String(lastIK.errorCode);
  s += ",\"wave\":" + String(waveCompEnabled ? "true" : "false");
  s += ",\"demo\":" + String(demoActive ? "true" : "false");
  s += ",\"estop\":" + String(estopLatched ? "true" : "false");
  s += ",\"imu_ok\":" + String(imuReady ? "true" : "false");
  s += ",\"imu_roll\":" + String(imuRollDeg, 2);
  s += ",\"imu_pitch\":" + String(imuPitchDeg, 2);
  s += ",\"pose\":[" + String(appliedPose.x, 2) + "," + String(appliedPose.y, 2) + ","
     + String(appliedPose.z, 2) + "," + String(appliedPose.roll, 2) + ","
     + String(appliedPose.pitch, 2) + "," + String(appliedPose.yaw, 2) + "]";
  s += ",\"len\":[";
  for (int i = 0; i < 6; i++) {
    if (i) s += ",";
    s += String(lastIK.strutLen[i], 2);
  }
  s += "],\"crank\":[";
  for (int i = 0; i < 6; i++) {
    if (i) s += ",";
    s += String(lastIK.crankDeg[i], 2);
  }
  s += "]}";
  return s;
}

static void setupWebServer() {
  webServer.on("/", HTTP_GET, []() {
    webServer.send_P(200, "text/html", WEB_UI_HTML);
  });
  webServer.on("/api/status", HTTP_GET, []() {
    webServer.send(200, "application/json", buildStatusJson());
  });
  webServer.on("/api/pose", HTTP_GET, []() {
    demoActive = false;
    if (webServer.hasArg("x")) targetPose.x     = webServer.arg("x").toFloat();
    if (webServer.hasArg("y")) targetPose.y     = webServer.arg("y").toFloat();
    if (webServer.hasArg("z")) targetPose.z     = webServer.arg("z").toFloat();
    if (webServer.hasArg("r")) targetPose.roll  = webServer.arg("r").toFloat();
    if (webServer.hasArg("p")) targetPose.pitch = webServer.arg("p").toFloat();
    if (webServer.hasArg("w")) targetPose.yaw   = webServer.arg("w").toFloat();
    webServer.send(200, "text/plain", "OK");
  });
  webServer.on("/api/cmd", HTTP_GET, []() {
    String c = webServer.arg("c");
    if (c == "home") {
      demoActive = false;
      targetPose = { 0, 0, 0, 0, 0, 0 };
    } else if (c == "wave_on") {
      waveCompEnabled = imuReady;
    } else if (c == "wave_off") {
      waveCompEnabled = false;
    } else if (c == "demo") {
      demoActive  = true;
      demoStartMs = millis();
    } else if (c == "estop") {
      estopLatched = true;
      demoActive   = false;
      disableActuators();
    } else if (c == "reset") {
      if (digitalRead(PIN_ESTOP_NC) == LOW) estopLatched = false;
    }
    webServer.send(200, "text/plain", "OK");
  });
  webServer.begin();
}

// =============================================================================
// 9. USB SERIAL CLI (115200 BAUD)
// =============================================================================
static void handleSerialCommand(String line) {
  line.trim();
  if (line.length() == 0) return;
  String upper = line;
  upper.toUpperCase();

  if (upper.startsWith("POSE ")) {
    float x, y, z, r, p, w;
    if (sscanf(line.c_str() + 5, "%f %f %f %f %f %f", &x, &y, &z, &r, &p, &w) == 6) {
      StewartIKResult check = solveStewartIK(x, y, z, r, p, w);
      if (check.valid) {
        demoActive = false;
        targetPose = { x, y, z, r, p, w };
        Serial.println("OK POSE");
      } else {
        Serial.printf("ERR IK %u\n", check.errorCode);
      }
    } else {
      Serial.println("ERR USAGE: POSE <x> <y> <z> <roll> <pitch> <yaw>");
    }
  } else if (upper == "WAVE ON") {
    if (imuReady) {
      waveCompEnabled = true;
      Serial.println("OK WAVE ON");
    } else {
      Serial.println("ERR IMU_NOT_FOUND");
    }
  } else if (upper == "WAVE OFF") {
    waveCompEnabled = false;
    Serial.println("OK WAVE OFF");
  } else if (upper == "DEMO") {
    demoActive  = true;
    demoStartMs = millis();
    Serial.println("OK DEMO");
  } else if (upper == "HOME") {
    demoActive = false;
    targetPose = { 0, 0, 0, 0, 0, 0 };
    Serial.println("OK HOME");
  } else if (upper == "ESTOP") {
    estopLatched = true;
    demoActive   = false;
    disableActuators();
    Serial.println("OK ESTOP");
  } else if (upper == "RESET") {
    if (digitalRead(PIN_ESTOP_NC) == LOW) {
      estopLatched = false;
      Serial.println("OK RESET");
    } else {
      Serial.println("ERR HW_ESTOP_OPEN");
    }
  } else if (upper == "STATUS") {
    Serial.println(buildStatusJson());
  } else {
    Serial.println("ERR UNKNOWN_CMD (POSE|WAVE ON|WAVE OFF|DEMO|HOME|ESTOP|RESET|STATUS)");
  }
}

static void pollSerialCLI() {
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (serialLine.length() > 0) {
        handleSerialCommand(serialLine);
        serialLine = "";
      }
    } else if (serialLine.length() < 128) {
      serialLine += ch;
    }
  }
}

// =============================================================================
// 10. SETUP & 50 HZ REAL-TIME CONTROL LOOP
// =============================================================================
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== AAMS Pakke 7: 6-DOF Stewart Platform (Rev A) ===");
#if STEWART_MODE_LINEAR_UPS == 1
  Serial.println("Mode: 6-UPS Linear Actuators");
#else
  Serial.println("Mode: 6-RUS Rotary Servos (PCA9685)");
#endif

  pinMode(PIN_ESTOP_NC, INPUT_PULLUP);
  pinMode(PIN_LED_STATUS, OUTPUT);
  digitalWrite(PIN_LED_STATUS, LOW);

  // SIKKERHED: Aflæs hardware-nødstop (GPIO 32) FØR noget aktuatorudgang sættes.
  // NC-kontakt åben (eller afbrudt ledning) -> HIGH -> nødstop aktivt.
  // Debounce: 5 læsninger á 2 ms; hvis ÉN er HIGH betragtes nødstop som aktivt (fail-safe).
  for (int k = 0; k < 5; k++) {
    if (digitalRead(PIN_ESTOP_NC) == HIGH) estopLatched = true;
    delay(2);
  }

  initGeometry();

  // I2C Bus: PCA9685 + MPU6050
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);

  pwm.begin();
  pwm.setOscillatorFrequency(27000000);
  pwm.setPWMFreq(SERVO_PWM_FREQ_HZ);
  disableActuators();  // Alle 6 kanaler OFF indtil nødstop er kontrolleret og IK er gyldig
  if (estopLatched) {
    Serial.println("! HW E-STOP AKTIV VED OPSTART — ingen bevægelse. Luk NC-kontakt og send RESET.");
  }

#if USE_MPU6050_WAVE_COMP
  imuReady = initMPU6050();
  Serial.printf("MPU6050 IMU (0x68): %s\n", imuReady ? "READY" : "NOT FOUND");
#else
  imuReady = false;
  Serial.println("MPU6050 IMU: DISABLED (USE_MPU6050_WAVE_COMP=0)");
#endif

#if ENABLE_W5500_MODBUS
  // W5500 SPI Ethernet + Modbus TCP (Port 502)
  pinMode(PIN_W5500_RST, OUTPUT);
  digitalWrite(PIN_W5500_RST, LOW);
  delay(20);
  digitalWrite(PIN_W5500_RST, HIGH);
  delay(50);

  Ethernet.init(PIN_W5500_CS);
  Ethernet.begin(ETH_MAC, ETH_IP, ETH_GW, ETH_GW, ETH_SUBNET);
  if (Ethernet.hardwareStatus() != EthernetNoHardware) {
    modbusServer.begin();
    ethernetReady = true;
    Serial.print("Modbus TCP Server: ");
    Serial.print(Ethernet.localIP());
    Serial.printf(":%d\n", MODBUS_TCP_PORT);
  } else {
    Serial.println("W5500 Ethernet: NOT FOUND (Serial + WiFi still active)");
  }
#else
  Serial.println("W5500 Modbus TCP: DISABLED (ENABLE_W5500_MODBUS=0)");
#endif

  // WiFi AP + Web-UI
  WiFi.mode(WIFI_AP);
  WiFi.softAP(WIFI_AP_SSID, WIFI_AP_PASS);
  setupWebServer();
  Serial.print("WiFi AP Web-UI: http://");
  Serial.println(WiFi.softAPIP());

  // Move to neutral Home pose (z_home_mm) — KUN hvis nødstop er frit (genlæses her, efter WiFi/Ethernet-init)
  if (digitalRead(PIN_ESTOP_NC) == HIGH) estopLatched = true;
  lastIK = solveStewartIK(0, 0, 0, 0, 0, 0);
  if (estopLatched) {
    disableActuators();
    Serial.println("HOME afbrudt: nødstop aktivt — udgange holdt OFF.");
  } else if (lastIK.valid) {
    writeActuators(lastIK);
    Serial.printf("HOME: z_home=%.1f mm, servo-neutral %.2f/%.2f deg\n",
                  Z_HOME_MM, SERVO_NEUTRAL_CMD_DEG_NEG, SERVO_NEUTRAL_CMD_DEG_POS);
  } else {
    disableActuators();
    Serial.printf("HOME ugyldig (IK err %u) — udgange holdt OFF.\n", lastIK.errorCode);
  }
  lastLoopMs = millis();
}

void loop() {
  pollSerialCLI();
  pollModbusTCP();
  webServer.handleClient();

  // Hardware E-Stop monitoring (NC switch opens -> HIGH)
  if (digitalRead(PIN_ESTOP_NC) == HIGH) {
    if (!estopLatched) {
      estopLatched = true;
      demoActive   = false;
      disableActuators();
      Serial.println("! HW E-STOP TRIGGERED !");
    }
  }

  const uint32_t nowMs = millis();
  if (nowMs - lastLoopMs < CONTROL_DT_MS) return;
  lastLoopMs = nowMs;

  // 1. Update MPU6050 Complementary Filter @ 50 Hz
  updateIMU(CONTROL_DT_S);

  // 2. Demo wave trajectory generator (maritime heave + pitch/roll + yaw figure)
  if (demoActive && !estopLatched) {
    const float t = (nowMs - demoStartMs) * 0.001f;
    targetPose.x     = 10.0f * sinf(0.8f * t);
    targetPose.y     = 10.0f * cosf(0.8f * t);
    targetPose.z     = -6.0f + 8.0f * sinf(0.5f * t);
    targetPose.roll  = 8.0f  * sinf(1.1f * t);
    targetPose.pitch = 8.0f  * cosf(0.9f * t);
    targetPose.yaw   = 12.0f * sinf(0.4f * t);
  }

  // 3. Exponential smoothing on operator setpoint (prevents step current spikes)
  const float alphaSmooth = 0.25f;
  smoothedPose.x     += alphaSmooth * (targetPose.x     - smoothedPose.x);
  smoothedPose.y     += alphaSmooth * (targetPose.y     - smoothedPose.y);
  smoothedPose.z     += alphaSmooth * (targetPose.z     - smoothedPose.z);
  smoothedPose.roll  += alphaSmooth * (targetPose.roll  - smoothedPose.roll);
  smoothedPose.pitch += alphaSmooth * (targetPose.pitch - smoothedPose.pitch);
  smoothedPose.yaw   += alphaSmooth * (targetPose.yaw   - smoothedPose.yaw);

  // 4. Superimpose Active Maritime Wave-Compensation (-imuRoll, -imuPitch)
  appliedPose = smoothedPose;
  if (waveCompEnabled && imuReady) {
    float compRoll  = (fabsf(imuRollDeg)  > IMU_DEADBAND) ? -imuRollDeg  : 0.0f;
    float compPitch = (fabsf(imuPitchDeg) > IMU_DEADBAND) ? -imuPitchDeg : 0.0f;
    appliedPose.roll  = constrain(appliedPose.roll  + compRoll,  -MAX_TILT_DEG, MAX_TILT_DEG);
    appliedPose.pitch = constrain(appliedPose.pitch + compPitch, -MAX_TILT_DEG, MAX_TILT_DEG);
  }

  // 5. Solve 6-DOF Closed-Form IK & drive actuators
  if (!estopLatched) {
    StewartIKResult ik = solveStewartIK(
      appliedPose.x, appliedPose.y, appliedPose.z,
      appliedPose.roll, appliedPose.pitch, appliedPose.yaw
    );
    if (ik.valid) {
      lastIK = ik;
      writeActuators(lastIK);
      digitalWrite(PIN_LED_STATUS, HIGH);
    } else {
      lastIK.valid     = false;
      lastIK.errorCode = ik.errorCode;
      digitalWrite(PIN_LED_STATUS, (nowMs / 200) % 2);
    }
  } else {
    digitalWrite(PIN_LED_STATUS, (nowMs / 100) % 2);
  }

  syncHoldingRegsFromState();
}
