/*
 * =============================================================================
 * AAMS PAKKE 6 — MODULAR 18-DOF HEXAPOD ROBOT ESP32 FIRMWARE (v2.0)
 * =============================================================================
 * Supports all 4 modular AAMS Hexapod Editions via `#define HEXAPOD_VARIANT`:
 *   - 0 = MINI         : Kompakt Lab-Hexapod (18x MG90S)
 *       R=68, Lc=32, Lf=62, Lt=95 mm, R_stand=158, Z_stand=68 mm
 *   - 1 = HEAVY        : Stor Heavy Hexapod (18x MG996R)
 *       R=93.5, Lc=48, Lf=96, Lt=148 mm, R_stand=255, Z_stand=105 mm
 *   - 2 = CARRIER_3TO1 : Carrier v2 3:1 Geared Heavy Hexapod (DS3218 270 deg + 3:1 Femur)
 *       R_pivot=158, R_inner=132, Lc=52, Lf=115, Lt=275 mm, R_stand=320, Z_stand=330 mm
 *       Legs at 30, 90, 150, 210, 270, 330 deg (interleaved 30 deg from Delta biceps)
 *   - 3 = TANK_T8      : Tank T8 Leadscrew Heavy Hexapod (24 V motor PSU)
 *       6x TMC2209 vertical T8x2 leadscrew Z-legs @ 1600 microsteps/mm + StallGuard4 homing
 *       6x PCA9685 horizontal swing servos (1 per leg on 1x PCA9685 @ 0x40 ch 0..5)
 *       R_pivot=158, R_inner=132, L_swing=105+26=131 mm, R_stand=289, Z_stand=330 mm
 *       CYCLE_MS=6000 ms, STEP_H=12 mm -> peak Z-speed ~6.3 mm/s (<= 10 mm/s T8x2 limit)
 *
 * Optional Industrial & Under-Belly Payload Extensions:
 *   - USE_W5500_LAN    : W5500 SPI Ethernet + Modbus TCP Holding Registers 40001..40010
 *   - USE_PLC_24V_PC817: 24 V Industrial PLC optocoupled I/O (E-Stop, Start, Payload Req/Ack)
 *   - UNDER_PAYLOAD    : 0=NONE, 1=DELTA, 2=DOF6, 3=STEWART
 *       Sync handshake (GPIO25/26 on rotary editions; pure I2C 0x51/0x52/0x53 on TANK_T8
 *       to avoid conflict with T8 STEP pins) enforces Park & Lock in Wave/T8 stance
 *       before enabling the under-belly robot, and blocks walking while PAYLOAD_BUSY is HIGH.
 *
 * Hardware:
 *   - MCU:            ESP32-WROOM-32 DevKit V1 (30-pin)
 *   - Servo Drivers:  PCA9685 16-ch 12-bit I2C PWM (SDA=GPIO21, SCL=GPIO22)
 *                       * Rotary editions (0/1/2): 2x PCA9685 (0x40 ch 0..8, 0x41 ch 0..8)
 *                       * TANK_T8 (3):             1x PCA9685 (0x40 ch 0..5 -> 6x swing servos)
 *   - Optional IMU:   MPU6050 6-DOF I2C IMU (0x68) for body self-leveling
 *   - Optional Range: HC-SR04P Ultrasonic (TRIG=GPIO18, ECHO=GPIO19)
 *                     or VL53L0X ToF (0x29, set USE_VL53L0X 1)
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
// 1. COMPILE-TIME VARIANT, PAYLOAD & INDUSTRIAL FEATURE CONFIGURATION
// =============================================================================
#define HEXAPOD_MINI         0
#define HEXAPOD_HEAVY        1
#define HEXAPOD_CARRIER_3TO1 2
#define HEXAPOD_TANK_T8      3

// Primary edition selector (0=MINI, 1=HEAVY, 2=CARRIER_3TO1, 3=TANK_T8)
#ifndef HEXAPOD_VARIANT
  #ifdef HEXAPOD_VARIANT_HEAVY
    #define HEXAPOD_VARIANT HEXAPOD_VARIANT_HEAVY
  #else
    #define HEXAPOD_VARIANT HEXAPOD_MINI
  #endif
#endif

// Under-belly payload selector (0=NONE, 1=DELTA, 2=DOF6, 3=STEWART)
#define PAYLOAD_NONE    0
#define PAYLOAD_DELTA   1
#define PAYLOAD_DOF6    2
#define PAYLOAD_STEWART 3

#ifndef UNDER_PAYLOAD
  #define UNDER_PAYLOAD PAYLOAD_NONE
#endif

// Optional Industrial Ethernet (W5500 SPI + Modbus TCP Holding Regs 40001..40010)
#ifndef USE_W5500_LAN
  #define USE_W5500_LAN 0
#endif

// Optional 24V Industrial PLC I/O via PC817 Optocouplers
#ifndef USE_PLC_24V_PC817
  #define USE_PLC_24V_PC817 0
#endif

// Front distance sensor: 0 = HC-SR04P (GPIO18/19), 1 = VL53L0X (I2C 0x29)
#ifndef USE_VL53L0X
  #define USE_VL53L0X 0
#endif

#if USE_VL53L0X
  #include <Adafruit_VL53L0X.h>
#endif

#if USE_W5500_LAN
  #include <SPI.h>
  #include <Ethernet.h>
#endif

// =============================================================================
// 2. PINOUT & BUS ADDRESSES
// =============================================================================
static constexpr int PIN_I2C_SDA    = 21;
static constexpr int PIN_I2C_SCL    = 22;
static constexpr int PIN_US_TRIG    = 18;
static constexpr int PIN_US_ECHO    = 19;
static constexpr int PIN_STATUS_LED = 2;

// I2C Addresses
static constexpr uint8_t PCA_ADDR_RIGHT      = 0x40; // Legs 0..2
static constexpr uint8_t PCA_ADDR_LEFT       = 0x41; // Legs 3..5
static constexpr uint8_t MPU6050_ADDR        = 0x68;
static constexpr uint8_t PAYLOAD_I2C_DELTA   = 0x51; // Pakke 3 Clavel Delta MCU
static constexpr uint8_t PAYLOAD_I2C_DOF6    = 0x52; // Pakke 1 6-DOF Arm MCU
static constexpr uint8_t PAYLOAD_I2C_STEWART = 0x53; // Pakke 7 Stewart 6-UPS MCU

// Under-belly payload hardware sync handshake pins
// NOTE: On TANK_T8 (HEXAPOD_VARIANT == 3), GPIO25 & GPIO26 are dedicated to T8_STEP_PINS[5]/[4].
// Therefore TANK_T8 uses pure I2C payload handshake (0x51/0x52/0x53 on SDA=21/SCL=22) with zero GPIO conflict.
#if (UNDER_PAYLOAD != PAYLOAD_NONE) && (HEXAPOD_VARIANT != HEXAPOD_TANK_T8)
  #define USE_PAYLOAD_DIRECT_GPIO 1
  static constexpr int PIN_PAYLOAD_EN_OUT  = 25; // HIGH = Carrier parked & locked, payload enabled
  static constexpr int PIN_PAYLOAD_BUSY_IN = 26; // HIGH = Under-belly robot executing motion (walk interlock)
#else
  #define USE_PAYLOAD_DIRECT_GPIO 0
#endif

// Optional 24V PLC PC817 Optocoupler I/O pins (inputs active-LOW through PC817)
#if USE_PLC_24V_PC817
  static constexpr int PIN_PLC_ESTOP_IN       = 34; // NC 24V E-Stop loop (HIGH = E-Stop tripped)
  static constexpr int PIN_PLC_START_IN       = 35; // 24V Walk/Auto permit (LOW = active)
  static constexpr int PIN_PLC_PAYLOAD_REQ_IN = 32; // 24V Request Park & Enable Payload (LOW = active)
  static constexpr int PIN_PLC_READY_OUT      = 33; // 24V Ready status out (HIGH = ready, no fault)
  static constexpr int PIN_PLC_PARKED_OUT     = 27; // 24V Carrier parked & locked in Wave/T8 stance
#endif

// Optional W5500 SPI Ethernet (VSPI: SCK=18, MISO=19, MOSI=23, CS=5)
#if USE_W5500_LAN
  static constexpr int      PIN_W5500_CS        = 5;
  static constexpr uint16_t MODBUS_TCP_PORT     = 502;
  static constexpr uint8_t  MODBUS_UNIT_ID      = 1;
  static constexpr uint8_t  MODBUS_HOLD_COUNT   = 10; // Holding Registers 40001..40010
  static uint8_t W5500_MAC[6] = { 0xAA, 0xA5, 0x06, 0x20, 0x26, 0x01 };
  static IPAddress W5500_IP(192, 168, 10, 60);
#endif

// TANK_T8: 6x TMC2209 Vertical T8x2 Leadscrew Z-Leg Stepper Pins & Parameters
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  // NEMA17 (200 steps/rev) x 16 microsteps = 3200 ustep/rev; T8x2 = 2.0 mm/rev -> 1600 ustep/mm
  static constexpr float    T8_MICROSTEPS_PER_MM = 1600.0f;
  static constexpr float    T8_Z_MAX_TRAVEL_MM   = 140.0f;  // Max vertical leadscrew stroke (mm)
  static constexpr float    T8_Z_MIN_TRAVEL_MM   = 0.0f;    // Upper StallGuard4 home stop
  static constexpr uint32_t T8_STEP_PULSE_US     = 4;
  static constexpr uint32_t T8_HOME_STEP_US      = 320;     // Gentle homing speed (~1.95 mm/s)
  static constexpr uint32_t T8_MAX_STEPS_PER_TICK= 320;     // 320 usteps / 20 ms = 10 mm/s per tick
  static constexpr uint8_t  TMC2209_SGTHRS       = 68;      // StallGuard4 threshold (0..255)
  static constexpr int      PIN_TMC_UART_TX      = 17;      // Shared TMC2209 single-wire UART TX
  static constexpr int      PIN_TMC_UART_RX      = 16;      // Shared TMC2209 single-wire UART RX
  static constexpr int      PIN_TMC_EN           = 15;      // Active-LOW shared driver enable

  // Per-leg STEP, DIR, and StallGuard4 DIAG pins (Legs 0..5)
  static constexpr int T8_STEP_PINS[6] = { 13, 12, 14, 27, 26, 25 };
  static constexpr int T8_DIR_PINS[6]  = {  4,  0, 32, 33,  5, 23 };
  static constexpr int T8_DIAG_PINS[6] = { 36, 39, 34, 35, 19, 18 };
#endif

// WiFi Access Point
static const char* WIFI_AP_SSID = "AAMS-HEXAPOD-18DOF";
static const char* WIFI_AP_PASS = "aams2026";

// =============================================================================
// 3. VARIANT KINEMATICS GEOMETRY (SSOT MATCHING hexapod_master.py)
// =============================================================================
#if HEXAPOD_VARIANT == HEXAPOD_MINI
  static const char* VARIANT_NAME        = "Kompakt Lab-Hexapod (18x MG90S)";
  static const char* VARIANT_CODE        = "MINI";
  static constexpr float R_BODY_MM       = 68.0f;
  static constexpr float R_INNER_MM      = 0.0f;
  static constexpr float L_COXA_MM       = 32.0f;
  static constexpr float L_FEMUR_MM      = 62.0f;
  static constexpr float L_TIBIA_MM      = 95.0f;
  static constexpr float R_STAND_MM      = 158.0f;
  static constexpr float Z_STAND_MM      = 68.0f;
  static constexpr float Z_SIT_MM        = 26.0f;
  static constexpr float STEP_HEIGHT_MM  = 22.0f;
  static constexpr float MAX_STEP_X_MM   = 28.0f;
  static constexpr float MAX_STEP_Y_MM   = 32.0f;
  static constexpr float MAX_STEP_YAW_D  = 14.0f;
  static constexpr float POSE_MAX_XY_MM  = 20.0f;
  static constexpr float POSE_MAX_Z_MM   = 22.0f;
  static constexpr float SERVO_RANGE_DEG = 180.0f;
  static constexpr float SERVO_CENTER_DEG= 90.0f;
  static constexpr float SERVO_MIN_DEG   = 15.0f;
  static constexpr float SERVO_MAX_DEG   = 165.0f;
  static constexpr float FEMUR_GEAR_RATIO= 1.0f;
  static constexpr float FEMUR_NEUTRAL_D = 0.0f;
  static constexpr uint16_t SERVO_US_MIN = 550;
  static constexpr uint16_t SERVO_US_MAX = 2450;
  static constexpr float LEG_ANGLES_DEG[6] = { 45.0f, 0.0f, -45.0f, 135.0f, 180.0f, -135.0f };
  static const char* LEG_NAMES[6]          = { "FR", "MR", "RR", "FL", "ML", "RL" };

#elif HEXAPOD_VARIANT == HEXAPOD_HEAVY
  static const char* VARIANT_NAME        = "Stor Heavy Hexapod (18x MG996R)";
  static const char* VARIANT_CODE        = "HEAVY";
  static constexpr float R_BODY_MM       = 93.5f; // CAD HEAVY_SPEC.r_pivot (Ø211 mm chassis)
  static constexpr float R_INNER_MM      = 0.0f;
  static constexpr float L_COXA_MM       = 48.0f;
  static constexpr float L_FEMUR_MM      = 96.0f;
  static constexpr float L_TIBIA_MM      = 148.0f;
  static constexpr float R_STAND_MM      = 255.0f;
  static constexpr float Z_STAND_MM      = 105.0f;
  static constexpr float Z_SIT_MM        = 42.0f;
  static constexpr float STEP_HEIGHT_MM  = 34.0f;
  static constexpr float MAX_STEP_X_MM   = 45.0f;
  static constexpr float MAX_STEP_Y_MM   = 52.0f;
  static constexpr float MAX_STEP_YAW_D  = 16.0f;
  static constexpr float POSE_MAX_XY_MM  = 32.0f;
  static constexpr float POSE_MAX_Z_MM   = 35.0f;
  static constexpr float SERVO_RANGE_DEG = 180.0f;
  static constexpr float SERVO_CENTER_DEG= 90.0f;
  static constexpr float SERVO_MIN_DEG   = 15.0f;
  static constexpr float SERVO_MAX_DEG   = 165.0f;
  static constexpr float FEMUR_GEAR_RATIO= 1.0f;
  static constexpr float FEMUR_NEUTRAL_D = 0.0f;
  static constexpr uint16_t SERVO_US_MIN = 500;
  static constexpr uint16_t SERVO_US_MAX = 2500;
  static constexpr float LEG_ANGLES_DEG[6] = { 45.0f, 0.0f, -45.0f, 135.0f, 180.0f, -135.0f };
  static const char* LEG_NAMES[6]          = { "FR", "MR", "RR", "FL", "ML", "RL" };

#elif HEXAPOD_VARIANT == HEXAPOD_CARRIER_3TO1
  // Carrier v2: DS3218 270 deg servos + 3:1 (14T:42T) Femur spur gear reduction
  static const char* VARIANT_NAME        = "Carrier v2 3:1 Geared Hexapod (DS3218 270deg)";
  static const char* VARIANT_CODE        = "CARRIER_3TO1";
  static constexpr float R_BODY_MM       = 158.0f; // R_pivot
  static constexpr float R_INNER_MM      = 132.0f; // Hollow belly ring inner radius
  static constexpr float L_COXA_MM       = 52.0f;
  static constexpr float L_FEMUR_MM      = 115.0f;
  static constexpr float L_TIBIA_MM      = 275.0f;
  static constexpr float R_STAND_MM      = 320.0f;
  static constexpr float Z_STAND_MM      = 330.0f; // Z_CHASSIS = 330 mm for under-belly payloads
  static constexpr float Z_SIT_MM        = 210.0f;
  static constexpr float STEP_HEIGHT_MM  = 38.0f;
  static constexpr float MAX_STEP_X_MM   = 42.0f;
  static constexpr float MAX_STEP_Y_MM   = 42.0f;
  static constexpr float MAX_STEP_YAW_D  = 10.0f;
  static constexpr float POSE_MAX_XY_MM  = 28.0f;
  static constexpr float POSE_MAX_Z_MM   = 35.0f;
  static constexpr float SERVO_RANGE_DEG = 270.0f; // DS3218 270 deg across 500..2500 us
  static constexpr float SERVO_CENTER_DEG= 135.0f; // Neutral center @ 1500 us
  static constexpr float SERVO_MIN_DEG   = 15.0f;
  static constexpr float SERVO_MAX_DEG   = 255.0f;
  static constexpr float FEMUR_GEAR_RATIO= 3.0f;   // 14T pinion -> 42T sector (3:1 torque)
  static constexpr float FEMUR_NEUTRAL_D = -26.0f; // Mechanical neutral at Z_STAND=330 mm
  static constexpr uint16_t SERVO_US_MIN = 500;
  static constexpr uint16_t SERVO_US_MAX = 2500;
  // 6 symmetric legs at 30, 90, 150, 210, 270, 330 deg (interleaved with Delta 0/120/240 deg)
  static constexpr float LEG_ANGLES_DEG[6] = { 30.0f, 90.0f, 150.0f, 210.0f, 270.0f, 330.0f };
  static const char* LEG_NAMES[6]          = { "L0_30", "L1_90", "L2_150", "L3_210", "L4_270", "L5_330" };

#elif HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  // Tank T8: 6x TMC2209 T8x2 vertical leadscrew Z-legs (24 V PSU) + 6x horizontal swing servos (1x PCA9685 @ 0x40 ch 0..5)
  static const char* VARIANT_NAME        = "Tank T8 Leadscrew Hexapod (6x TMC2209 + 6x Swing Servo)";
  static const char* VARIANT_CODE        = "TANK_T8";
  static constexpr float R_BODY_MM       = 158.0f; // R_pivot (HEX_CARRIER_01 Coxa pivot circle)
  static constexpr float R_INNER_MM      = 132.0f; // Hollow belly ring inner radius
  static constexpr float L_SWING_MM      = 105.0f; // HEX_TANK_03 horizontal swing arm C-C
  static constexpr float L_LEADSCREW_OFF = 26.0f;  // T8x2 leadscrew offset from 2020 V-Slot on HEX_TANK_01/02
  static constexpr float R_SWING_EFF_MM  = L_SWING_MM + L_LEADSCREW_OFF; // 131.0 mm effective horizontal swing radius
  static constexpr float L_COXA_MM       = L_SWING_MM;
  static constexpr float L_FEMUR_MM      = L_LEADSCREW_OFF;
  static constexpr float L_TIBIA_MM      = 275.0f; // Nominal vertical T8 column length
  static constexpr float R_STAND_MM      = R_BODY_MM + R_SWING_EFF_MM; // 289.0 mm neutral foot radius
  static constexpr float Z_STAND_MM      = 330.0f; // Z_CHASSIS = 330 mm (self-locking T8x2!)
  static constexpr float Z_SIT_MM        = 240.0f;
  static constexpr uint32_t CYCLE_MS     = 6000;   // 6.0 s heavy-duty swing/cycle -> ~6.3 mm/s peak Z-speed (<= 10 mm/s)
  static constexpr float STEP_HEIGHT_MM  = 12.0f;  // Realistic T8x2 lift: pi * 12 / 6.0 = 6.28 mm/s <= 10 mm/s
  static constexpr float TANK_SWING_MAX_D= 35.0f;  // +-35 deg swing around 90 deg center -> 55..125 deg (0 clamping!)
  static constexpr float MAX_STEP_X_MM   = 32.0f;
  static constexpr float MAX_STEP_Y_MM   = 32.0f;
  static constexpr float MAX_STEP_YAW_D  = 8.0f;
  static constexpr float POSE_MAX_XY_MM  = 20.0f;
  static constexpr float POSE_MAX_Z_MM   = 45.0f;
  static constexpr float SERVO_RANGE_DEG = 180.0f;
  static constexpr float SERVO_CENTER_DEG= 90.0f;
  static constexpr float SERVO_MIN_DEG   = 15.0f;
  static constexpr float SERVO_MAX_DEG   = 165.0f;
  static constexpr float FEMUR_GEAR_RATIO= 1.0f;
  static constexpr float FEMUR_NEUTRAL_D = 0.0f;
  static constexpr uint16_t SERVO_US_MIN = 500;
  static constexpr uint16_t SERVO_US_MAX = 2500;
  static constexpr float LEG_ANGLES_DEG[6] = { 30.0f, 90.0f, 150.0f, 210.0f, 270.0f, 330.0f };
  static const char* LEG_NAMES[6]          = { "T0_30", "T1_90", "T2_150", "T3_210", "T4_270", "T5_330" };
#else
  #error "Invalid HEXAPOD_VARIANT (must be 0=MINI, 1=HEAVY, 2=CARRIER_3TO1, 3=TANK_T8)"
#endif

static constexpr float DEG2RAD = 0.017453292519943295f;
static constexpr float RAD2DEG = 57.29577951308232f;

// Servo mechanical direction (+1 or -1) & per-joint trim (deg)
static constexpr int8_t SERVO_DIR[6][3] = {
  { +1, +1, +1 },
  { +1, +1, +1 },
  { +1, +1, +1 },
  { +1, -1, -1 },
  { +1, -1, -1 },
  { +1, -1, -1 }
};

static float servoTrimDeg[6][3] = {
  { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 },
  { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 }
};

// Control Loop & Obstacle Avoidance Constants
static constexpr uint32_t CONTROL_PERIOD_MS = 20;    // 50 Hz servo/IK update
static constexpr uint32_t SENSOR_PERIOD_MS  = 60;    // ~16 Hz ultrasonic/ToF
static constexpr float    OBSTACLE_STOP_MM  = 200.0f;
static constexpr float    OBSTACLE_CLEAR_MM = 280.0f;

// =============================================================================
// 4. DATA STRUCTURES & GLOBAL STATE
// =============================================================================
enum GaitType : uint8_t {
  GAIT_TRIPOD = 0,
  GAIT_WAVE   = 1,
  GAIT_RIPPLE = 2
};

enum RobotMode : uint8_t {
  MODE_STAND        = 0,
  MODE_SIT          = 1,
  MODE_WALK         = 2,
  MODE_AUTO         = 3,
  MODE_ESTOP        = 4,
  MODE_PARK_PAYLOAD = 5  // Carrier parked & locked in Wave/T8 stance for under-belly robot
};

struct BodyPose {
  float x_mm      = 0.0f;
  float y_mm      = 0.0f;
  float z_mm      = 0.0f; // Offset relative to Z_STAND_MM (+ = higher body)
  float roll_deg  = 0.0f;
  float pitch_deg = 0.0f;
  float yaw_deg   = 0.0f;
};

struct LegAngles {
  float coxa_deg;   // For TANK_T8: 1-DOF horizontal swing angle theta_swing (0 deg = 90 deg servo, +-35 deg)
  float femur_deg;  // For TANK_T8: unused (0.0 deg)
  float tibia_deg;  // For TANK_T8: unused (vertical Z is driven by T8x2 leadscrew)
  float z_lead_mm;  // For TANK_T8: target vertical T8x2 leadscrew travel (mm from home)
  bool  reachable;
};

struct ImuState {
  bool  present    = false;
  float roll_deg   = 0.0f;
  float pitch_deg  = 0.0f;
  float roll_bias  = 0.0f;
  float pitch_bias = 0.0f;
};

struct PayloadSyncState {
  bool     parkedAndLocked = false;
  bool     enabledOut      = false;
  bool     busyIn          = false;
  bool     i2cAck          = false;
  uint32_t parkStableMs    = 0;
};

// Hardware Objects
Adafruit_PWMServoDriver pcaRight(PCA_ADDR_RIGHT);
Adafruit_PWMServoDriver pcaLeft(PCA_ADDR_LEFT);
WebServer server(80);
#if USE_VL53L0X
  Adafruit_VL53L0X lox;
  bool vl53Present = false;
#endif
#if USE_W5500_LAN
  EthernetServer modbusServer(MODBUS_TCP_PORT);
  uint16_t modbusHoldingRegs[MODBUS_HOLD_COUNT] = { 0 };
  bool     w5500Ready = false;
#endif

// Runtime State
RobotMode robotMode = MODE_STAND;
#if (HEXAPOD_VARIANT == HEXAPOD_CARRIER_3TO1) || (HEXAPOD_VARIANT == HEXAPOD_TANK_T8)
  GaitType currentGait = GAIT_WAVE;   // Default to Wave gait (5 grounded) for heavy carrier stability
#else
  GaitType currentGait = GAIT_TRIPOD;
#endif

bool selfLevelActive = false;
bool pcaRightOk      = false;
bool pcaLeftOk       = false;
bool t8Homed         = (HEXAPOD_VARIANT != HEXAPOD_TANK_T8);

#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  int32_t t8CurrentSteps[6] = { 0, 0, 0, 0, 0, 0 };
  int32_t t8TargetSteps[6]  = { 0, 0, 0, 0, 0, 0 };
#endif

BodyPose         targetPose;
BodyPose         currentPose;
ImuState         imu;
PayloadSyncState payloadSync;

float cmdVx = 0.0f;
float cmdVy = 0.0f;
float cmdWz = 0.0f;

float gaitPhase   = 0.0f;
float gaitFreqHz  = 1.1f;
float frontDistMm = 999.0f;
bool  autoTurning = false;
int   autoTurnDir = 1;

uint32_t lastControlMs = 0;
uint32_t lastSensorMs  = 0;
String   serialBuf;

// Forward declarations
String handleCommand(String line);

// =============================================================================
// 5. MATH, 6-DOF BODY POSE & LEG IK (3-DOF ROTARY + TANK T8 LEADSCREW)
// =============================================================================
static inline float clampf(float v, float lo, float hi) {
  return (v < lo) ? lo : ((v > hi) ? hi : v);
}

static inline float lerpf(float a, float b, float t) {
  return a + (b - a) * t;
}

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
  float x1 =  cy * px + sy * py;
  float y1 = -sy * px + cy * py;
  float z1 =  pz;

  float x2 =  cr * x1 - sr * z1;
  float y2 =  y1;
  float z2 =  sr * x1 + cr * z1;

  bx =  x2;
  by =  cp * y2 + sp * z2;
  bz = -sp * y2 + cp * z2;
}

/**
 * Exact analytical Leg IK:
 *  - MINI / HEAVY / CARRIER_3TO1: 3-DOF rotary Coxa + Femur + Tibia IK.
 *  - TANK_T8: 1-DOF horizontal swing (L_SWING=105 + 26 mm = 131 mm radius, +-35 deg)
 *             + vertical T8x2 leadscrew Z-stepper (1600 microsteps/mm).
 */
bool solveLegIK(int legIdx, float fx, float fy, float fz, LegAngles &out) {
  float alpha = LEG_ANGLES_DEG[legIdx] * DEG2RAD;
  float ca = cosf(alpha);
  float sa = sinf(alpha);

  // Vector from hip pivot to foot in body frame
  float dx = fx - R_BODY_MM * ca;
  float dy = fy - R_BODY_MM * sa;
  float dz = fz;

  // Rotate into leg-local frame (u = radial outward, v = tangential CCW, w = up)
  float u =  dx * ca + dy * sa;
  float v = -dx * sa + dy * ca;
  float w =  dz;

#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  // 1-DOF horizontal swing arm (HEX_TANK_03 L=105 mm + 26 mm leadscrew offset = 131 mm radius)
  // Centered at 0 deg (= 90 deg servo command), +-35 deg range -> 55..125 deg (0 clamping!)
  float rHoriz = sqrtf(u * u + v * v);
  float thetaSwingDeg = atan2f(v, u) * RAD2DEG;
  bool reachable = true;

  if (rHoriz < 1.0f || fabsf(rHoriz - R_SWING_EFF_MM) > 60.0f) {
    reachable = false;
  }
  if (thetaSwingDeg < -TANK_SWING_MAX_D || thetaSwingDeg > TANK_SWING_MAX_D) {
    thetaSwingDeg = clampf(thetaSwingDeg, -TANK_SWING_MAX_D, TANK_SWING_MAX_D);
    reachable = false;
  }

  // Vertical T8x2 leadscrew travel relative to upper StallGuard4 home stop
  // Nominal standing w = -Z_STAND_MM corresponds to mid-stroke (70 mm)
  float zLead = 70.0f + (-w - Z_STAND_MM);
  if (zLead < T8_Z_MIN_TRAVEL_MM || zLead > T8_Z_MAX_TRAVEL_MM) {
    zLead = clampf(zLead, T8_Z_MIN_TRAVEL_MM, T8_Z_MAX_TRAVEL_MM);
    reachable = false;
  }

  out.coxa_deg  = thetaSwingDeg;
  out.femur_deg = 0.0f;
  out.tibia_deg = 0.0f;
  out.z_lead_mm = zLead;
  out.reachable = reachable;
  return reachable;
#else
  // 3-DOF rotary Coxa / Femur / Tibia IK
  float coxaRad = atan2f(v, u);
  float rTotal  = sqrtf(u * u + v * v);
  float r       = rTotal - L_COXA_MM;
  float D       = sqrtf(r * r + w * w);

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

  float beta = atan2f(w, r);

  float cosGamma1 = (L_FEMUR_MM * L_FEMUR_MM + D * D - L_TIBIA_MM * L_TIBIA_MM)
                    / (2.0f * L_FEMUR_MM * D);
  cosGamma1 = clampf(cosGamma1, -1.0f, 1.0f);
  float femurRad = beta + acosf(cosGamma1);

  float cosGamma2 = (L_FEMUR_MM * L_FEMUR_MM + L_TIBIA_MM * L_TIBIA_MM - D * D)
                    / (2.0f * L_FEMUR_MM * L_TIBIA_MM);
  cosGamma2 = clampf(cosGamma2, -1.0f, 1.0f);
  float tibiaRad = acosf(cosGamma2) - (float)M_PI;

  out.coxa_deg  = coxaRad  * RAD2DEG;
  out.femur_deg = femurRad * RAD2DEG;
  out.tibia_deg = tibiaRad * RAD2DEG;
  out.z_lead_mm = 0.0f;
  out.reachable = reachable;
  return reachable;
#endif
}

// =============================================================================
// 6. DUAL PCA9685 SERVO OUTPUT + TANK T8 TMC2209 LEADSCREW DRIVER
// =============================================================================
bool i2cDevicePresent(uint8_t addr) {
  Wire.beginTransmission(addr);
  return (Wire.endTransmission() == 0);
}

uint16_t angleDegToTicks(float deg) {
  deg = clampf(deg, SERVO_MIN_DEG, SERVO_MAX_DEG);
  float us = SERVO_US_MIN + (deg / SERVO_RANGE_DEG) * (SERVO_US_MAX - SERVO_US_MIN);
  float ticks = (us / 20000.0f) * 4096.0f;
  return (uint16_t)clampf(ticks, 80.0f, 600.0f);
}

#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
// TMC2209 UART Register Addresses
static constexpr uint8_t TMC_REG_GCONF      = 0x00;
static constexpr uint8_t TMC_REG_IHOLD_IRUN = 0x10;
static constexpr uint8_t TMC_REG_TCOOLTHRS  = 0x14;
static constexpr uint8_t TMC_REG_SGTHRS     = 0x40;
static constexpr uint8_t TMC_REG_CHOPCONF   = 0x6C;

// Standard Trinamic CRC8 (x^8 + x^2 + x + 1, LSB-first)
uint8_t tmc2209Crc8(const uint8_t *data, size_t len) {
  uint8_t crc = 0;
  for (size_t i = 0; i < len; i++) {
    uint8_t currentByte = data[i];
    for (int j = 0; j < 8; j++) {
      if ((crc >> 7) ^ (currentByte & 0x01)) {
        crc = (uint8_t)((crc << 1) ^ 0x07);
      } else {
        crc = (uint8_t)(crc << 1);
      }
      currentByte >>= 1;
    }
  }
  return crc;
}

/**
 * Write a 32-bit register to a TMC2209 driver over single-wire UART (Serial2) with CRC8.
 * Note: Native TMC2209 MS1/MS2 supports 4 node addresses (0..3) per UART bus;
 * for 6 drivers, wire drivers 4..5 via a 74HC4052/CD74HC4051 UART mux or separate TX pin.
 */
void tmc2209WriteReg(uint8_t addr, uint8_t reg, uint32_t val) {
  uint8_t frame[8];
  frame[0] = 0x05;                   // Sync nibble (0b0101)
  frame[1] = (uint8_t)(addr & 0x03); // Node address 0..3
  frame[2] = (uint8_t)(reg | 0x80);  // Write flag (bit 7 = 1)
  frame[3] = (uint8_t)((val >> 24) & 0xFF);
  frame[4] = (uint8_t)((val >> 16) & 0xFF);
  frame[5] = (uint8_t)((val >>  8) & 0xFF);
  frame[6] = (uint8_t)( val        & 0xFF);
  frame[7] = tmc2209Crc8(frame, 7);
  Serial2.write(frame, sizeof(frame));
  Serial2.flush();
  delay(2);
}

void initTankT8Steppers() {
  pinMode(PIN_TMC_EN, OUTPUT);
  digitalWrite(PIN_TMC_EN, LOW); // Enable TMC2209 drivers (active-LOW)
  for (int i = 0; i < 6; i++) {
    pinMode(T8_STEP_PINS[i], OUTPUT);
    pinMode(T8_DIR_PINS[i], OUTPUT);
    pinMode(T8_DIAG_PINS[i], INPUT);
    digitalWrite(T8_STEP_PINS[i], LOW);
    digitalWrite(T8_DIR_PINS[i], LOW);
    t8CurrentSteps[i] = 0;
    t8TargetSteps[i]  = 0;
  }
  // Configure all 6 TMC2209 drivers over UART (115200 baud, 24 V motor PSU)
  // NOTE: Mechanical NC limit-switch endstops can be wired directly to T8_DIAG_PINS[6]
  //       (HIGH on contact) as a drop-in fallback if StallGuard4 sensitivity drifts with load.
  Serial2.begin(115200, SERIAL_8N1, PIN_TMC_UART_RX, PIN_TMC_UART_TX);
  delay(10);
  // IHOLD=8, IRUN=18 (~1.0 A RMS @ 0.11 Ohm), IHOLDDELAY=6
  const uint32_t iholdIrun = ((uint32_t)6 << 16) | ((uint32_t)18 << 8) | 8U;
  // CHOPCONF: MRES=4 (16 microsteps -> 1600 usteps/mm on T8x2), intpol=1 (256x), TOFF=3, HSTRT=5, TBL=2
  const uint32_t chopconf16 = 0x14010053UL;
  // GCONF: pdn_disable=1, mstep_reg_select=1, StealthChop enabled (required for StallGuard4)
  const uint32_t gconfVal   = 0x000000C0UL;

  for (uint8_t drv = 0; drv < 6; drv++) {
    tmc2209WriteReg(drv, TMC_REG_GCONF,      gconfVal);
    tmc2209WriteReg(drv, TMC_REG_IHOLD_IRUN, iholdIrun);
    tmc2209WriteReg(drv, TMC_REG_TCOOLTHRS,  0x000FFFFFUL);
    tmc2209WriteReg(drv, TMC_REG_CHOPCONF,   chopconf16);
    tmc2209WriteReg(drv, TMC_REG_SGTHRS,     (uint32_t)TMC2209_SGTHRS);
  }
}

/**
 * Sensorless StallGuard4 Z-homing for all 6 T8x2 leadscrew legs.
 * Retracts each vertical leg upward until its TMC2209 DIAG pin pulses HIGH
 * (torque stall at upper mechanical hard-stop), then backs off 2.0 mm.
 */
bool homeTankT8StallGuard4() {
  digitalWrite(PIN_TMC_EN, LOW);
  bool legHomed[6] = { false, false, false, false, false, false };
  const int32_t maxHomeSteps = (int32_t)((T8_Z_MAX_TRAVEL_MM + 10.0f) * T8_MICROSTEPS_PER_MM);

  // Set direction UP (retract)
  for (int i = 0; i < 6; i++) {
    digitalWrite(T8_DIR_PINS[i], LOW);
  }

  for (int32_t step = 0; step < maxHomeSteps; step++) {
    bool allDone = true;
    for (int i = 0; i < 6; i++) {
      if (legHomed[i]) continue;
      if (digitalRead(T8_DIAG_PINS[i]) == HIGH) {
        legHomed[i] = true;
        t8CurrentSteps[i] = 0;
        t8TargetSteps[i]  = 0;
        continue;
      }
      allDone = false;
      digitalWrite(T8_STEP_PINS[i], HIGH);
    }
    if (allDone) break;
    delayMicroseconds(T8_STEP_PULSE_US);
    for (int i = 0; i < 6; i++) {
      digitalWrite(T8_STEP_PINS[i], LOW);
    }
    delayMicroseconds(T8_HOME_STEP_US);
    if ((step & 0x3FF) == 0) yield(); // Feed ESP32 WDT
  }

  // Back off 2.0 mm (3200 usteps) from hard-stop to clear StallGuard4 latch
  const int32_t backoffSteps = (int32_t)(2.0f * T8_MICROSTEPS_PER_MM);
  for (int i = 0; i < 6; i++) digitalWrite(T8_DIR_PINS[i], HIGH);
  for (int32_t s = 0; s < backoffSteps; s++) {
    for (int i = 0; i < 6; i++) digitalWrite(T8_STEP_PINS[i], HIGH);
    delayMicroseconds(T8_STEP_PULSE_US);
    for (int i = 0; i < 6; i++) digitalWrite(T8_STEP_PINS[i], LOW);
    delayMicroseconds(T8_HOME_STEP_US);
    if ((s & 0x3FF) == 0) yield();
  }

  t8Homed = true;
  for (int i = 0; i < 6; i++) {
    t8CurrentSteps[i] = backoffSteps;
    t8TargetSteps[i]  = backoffSteps;
    if (!legHomed[i]) t8Homed = false;
  }
  return t8Homed;
}

void stepTankT8Leadscrews() {
  for (int i = 0; i < 6; i++) {
    int32_t diff = t8TargetSteps[i] - t8CurrentSteps[i];
    if (diff == 0) continue;
    bool dirDown = (diff > 0);
    digitalWrite(T8_DIR_PINS[i], dirDown ? HIGH : LOW);
    uint32_t steps = (uint32_t)abs(diff);
    if (steps > T8_MAX_STEPS_PER_TICK) steps = T8_MAX_STEPS_PER_TICK;

    for (uint32_t s = 0; s < steps; s++) {
      digitalWrite(T8_STEP_PINS[i], HIGH);
      delayMicroseconds(T8_STEP_PULSE_US);
      digitalWrite(T8_STEP_PINS[i], LOW);
      delayMicroseconds(18);
    }
    t8CurrentSteps[i] += dirDown ? (int32_t)steps : -(int32_t)steps;
  }
}
#endif

void writeLegActuators(int legIdx, const LegAngles &ang) {
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  // 6x PCA9685 horizontal swing servos (1 per leg: ch 0..5 on single PCA9685 @ 0x40)
  // theta_swing = 0 deg -> 90 deg servo center, +-35 deg -> 55..125 deg (0 clamping!)
  float sSwing = SERVO_CENTER_DEG + SERVO_DIR[legIdx][0] * ang.coxa_deg + servoTrimDeg[legIdx][0];
  if (pcaRightOk) {
    pcaRight.setPWM((uint8_t)legIdx, 0, angleDegToTicks(sSwing));
  }
  // Vertical T8x2 leadscrew target in microsteps (1600 microsteps/mm)
  t8TargetSteps[legIdx] = (int32_t)lroundf(ang.z_lead_mm * T8_MICROSTEPS_PER_MM);

#else
  bool isLeft   = (legIdx >= 3);
  int  localLeg = isLeft ? (legIdx - 3) : legIdx;
  // 18x PCA9685 servos (3 per leg: ch 0..8 on each PCA)
  // For CARRIER_3TO1: DS3218 270 deg (center 135 deg) + 3:1 Femur gear scaling!
  uint8_t chBase = (uint8_t)(localLeg * 3);
  float sCoxa  = SERVO_CENTER_DEG + SERVO_DIR[legIdx][0] * ang.coxa_deg + servoTrimDeg[legIdx][0];
  float sFemur = SERVO_CENTER_DEG
               + SERVO_DIR[legIdx][1] * FEMUR_GEAR_RATIO * (ang.femur_deg - FEMUR_NEUTRAL_D)
               + servoTrimDeg[legIdx][1];
  float sTibia = SERVO_CENTER_DEG + SERVO_DIR[legIdx][2] * (ang.tibia_deg + 90.0f) + servoTrimDeg[legIdx][2];

  if (!isLeft && pcaRightOk) {
    pcaRight.setPWM(chBase + 0, 0, angleDegToTicks(sCoxa));
    pcaRight.setPWM(chBase + 1, 0, angleDegToTicks(sFemur));
    pcaRight.setPWM(chBase + 2, 0, angleDegToTicks(sTibia));
  } else if (isLeft && pcaLeftOk) {
    pcaLeft.setPWM(chBase + 0, 0, angleDegToTicks(sCoxa));
    pcaLeft.setPWM(chBase + 1, 0, angleDegToTicks(sFemur));
    pcaLeft.setPWM(chBase + 2, 0, angleDegToTicks(sTibia));
  }
#endif
}

void disableAllActuators() {
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  for (uint8_t ch = 0; ch < 6; ch++) {
    if (pcaRightOk) pcaRight.setPWM(ch, 0, 0);
  }
  // Note: T8x2 leadscrews remain mechanically self-locked even when drivers are disabled
  digitalWrite(PIN_TMC_EN, HIGH);
#else
  for (uint8_t ch = 0; ch < 9; ch++) {
    if (pcaRightOk) pcaRight.setPWM(ch, 0, 0);
    if (pcaLeftOk)  pcaLeft.setPWM(ch, 0, 0);
  }
#endif
}

// =============================================================================
// 7. UNDER-BELLY PAYLOAD SYNC HANDSHAKE (DELTA / DOF6 / STEWART)
// =============================================================================
const char* payloadToStr() {
#if UNDER_PAYLOAD == PAYLOAD_DELTA
  return "DELTA";
#elif UNDER_PAYLOAD == PAYLOAD_DOF6
  return "DOF6";
#elif UNDER_PAYLOAD == PAYLOAD_STEWART
  return "STEWART";
#else
  return "NONE";
#endif
}

uint8_t payloadI2cAddr() {
#if UNDER_PAYLOAD == PAYLOAD_DELTA
  return PAYLOAD_I2C_DELTA;
#elif UNDER_PAYLOAD == PAYLOAD_DOF6
  return PAYLOAD_I2C_DOF6;
#elif UNDER_PAYLOAD == PAYLOAD_STEWART
  return PAYLOAD_I2C_STEWART;
#else
  return 0x00;
#endif
}

void initPayloadHandshake() {
#if USE_PAYLOAD_DIRECT_GPIO
  pinMode(PIN_PAYLOAD_EN_OUT, OUTPUT);
  pinMode(PIN_PAYLOAD_BUSY_IN, INPUT_PULLDOWN);
  digitalWrite(PIN_PAYLOAD_EN_OUT, LOW);
#endif
}

bool sendPayloadI2cTrigger(bool enable) {
#if UNDER_PAYLOAD != PAYLOAD_NONE
  uint8_t addr = payloadI2cAddr();
  if (addr == 0x00) return false;
  // 4-byte sync packet: [0xA5, UNDER_PAYLOAD, enable?0x01:0x00, checksum]
  uint8_t cmd = enable ? 0x01 : 0x00;
  uint8_t chk = (uint8_t)(0xA5 ^ (uint8_t)UNDER_PAYLOAD ^ cmd);
  Wire.beginTransmission(addr);
  Wire.write(0xA5);
  Wire.write((uint8_t)UNDER_PAYLOAD);
  Wire.write(cmd);
  Wire.write(chk);
  payloadSync.i2cAck = (Wire.endTransmission() == 0);
  return payloadSync.i2cAck;
#else
  (void)enable;
  return false;
#endif
}

#if (UNDER_PAYLOAD != PAYLOAD_NONE) && (!USE_PAYLOAD_DIRECT_GPIO)
bool pollPayloadI2cBusy() {
  uint8_t addr = payloadI2cAddr();
  if (addr == 0x00) return false;
  if (Wire.requestFrom(addr, (uint8_t)1, (uint8_t)true) == 1) {
    uint8_t statusByte = Wire.read();
    return (statusByte & 0x01) != 0; // Bit 0 = PAYLOAD_BUSY
  }
  return false;
}
#endif

void setPayloadOutputEnable(bool enable) {
  payloadSync.enabledOut = enable;
#if USE_PAYLOAD_DIRECT_GPIO
  digitalWrite(PIN_PAYLOAD_EN_OUT, enable ? HIGH : LOW);
#endif
#if UNDER_PAYLOAD != PAYLOAD_NONE
  sendPayloadI2cTrigger(enable);
#endif
}

void updatePayloadHandshake() {
#if UNDER_PAYLOAD != PAYLOAD_NONE
  #if USE_PAYLOAD_DIRECT_GPIO
    payloadSync.busyIn = (digitalRead(PIN_PAYLOAD_BUSY_IN) == HIGH);
  #else
    // TANK_T8: pure I2C busy polling (avoids GPIO25/26 T8 STEP pin conflict)
    payloadSync.busyIn = pollPayloadI2cBusy();
  #endif

  // Carrier must be in MODE_PARK_PAYLOAD, zero velocity, leveled, and stable for >= 350 ms
  bool stanceReady = (robotMode == MODE_PARK_PAYLOAD)
                  && (fabsf(cmdVx) + fabsf(cmdVy) + fabsf(cmdWz) < 0.01f)
                  && (fabsf(currentPose.roll_deg) < 1.5f)
                  && (fabsf(currentPose.pitch_deg) < 1.5f)
                  && t8Homed;

  if (stanceReady) {
    if (payloadSync.parkStableMs == 0) payloadSync.parkStableMs = millis();
    if (!payloadSync.parkedAndLocked && (millis() - payloadSync.parkStableMs >= 350)) {
      payloadSync.parkedAndLocked = true;
      setPayloadOutputEnable(true);
    }
  } else {
    payloadSync.parkStableMs    = 0;
    payloadSync.parkedAndLocked = false;
    if (payloadSync.enabledOut) {
      setPayloadOutputEnable(false);
    }
  }
#endif
}

// =============================================================================
// 8. OPTIONAL 24V PLC I/O (PC817 OPTOCOUPLERS)
// =============================================================================
void initPlcIo() {
#if USE_PLC_24V_PC817
  pinMode(PIN_PLC_ESTOP_IN, INPUT);
  pinMode(PIN_PLC_START_IN, INPUT);
  pinMode(PIN_PLC_PAYLOAD_REQ_IN, INPUT);
  pinMode(PIN_PLC_READY_OUT, OUTPUT);
  pinMode(PIN_PLC_PARKED_OUT, OUTPUT);
  digitalWrite(PIN_PLC_READY_OUT, LOW);
  digitalWrite(PIN_PLC_PARKED_OUT, LOW);
#endif
}

void updatePlcIo() {
#if USE_PLC_24V_PC817
  bool estopTripped = (digitalRead(PIN_PLC_ESTOP_IN) == HIGH); // NC loop broken
  bool payloadReq   = (digitalRead(PIN_PLC_PAYLOAD_REQ_IN) == LOW);

  if (estopTripped && robotMode != MODE_ESTOP) {
    cmdVx = cmdVy = cmdWz = 0.0f;
    robotMode = MODE_ESTOP;
    setPayloadOutputEnable(false);
    disableAllActuators();
  } else if (!estopTripped && payloadReq && robotMode != MODE_ESTOP && robotMode != MODE_PARK_PAYLOAD) {
    cmdVx = cmdVy = cmdWz = 0.0f;
    currentGait = GAIT_WAVE;
    targetPose = BodyPose();
    robotMode = MODE_PARK_PAYLOAD;
  }

  digitalWrite(PIN_PLC_READY_OUT, (robotMode != MODE_ESTOP && t8Homed) ? HIGH : LOW);
  digitalWrite(PIN_PLC_PARKED_OUT, payloadSync.parkedAndLocked ? HIGH : LOW);
#endif
}

// =============================================================================
// 9. OPTIONAL W5500 ETHERNET + MODBUS TCP (HOLDING REGISTERS 40001..40010)
// =============================================================================
#if USE_W5500_LAN
void initW5500Modbus() {
  Ethernet.init(PIN_W5500_CS);
  Ethernet.begin(W5500_MAC, W5500_IP);
  if (Ethernet.hardwareStatus() != EthernetNoHardware) {
    modbusServer.begin();
    w5500Ready = true;
    Serial.print(F("[OK] W5500 Modbus TCP Server @ "));
    Serial.print(Ethernet.localIP());
    Serial.println(F(":502 (Regs 40001..40010)"));
  } else {
    w5500Ready = false;
    Serial.println(F("[WARN] W5500 Ethernet shield not detected"));
  }
}

void syncModbusTelemetryRegs() {
  uint16_t statusWord = (uint16_t)robotMode
                      | (t8Homed ? 0x0010 : 0)
                      | (payloadSync.parkedAndLocked ? 0x0020 : 0)
                      | (payloadSync.enabledOut ? 0x0040 : 0)
                      | (payloadSync.busyIn ? 0x0080 : 0);
  modbusHoldingRegs[7] = statusWord;                         // 40008: Status Word
  modbusHoldingRegs[8] = (uint16_t)clampf(frontDistMm, 0, 65535); // 40009: Front Dist mm
  modbusHoldingRegs[9] = (uint16_t)((HEXAPOD_VARIANT << 8) | UNDER_PAYLOAD); // 40010: Variant/Payload ID
}

void applyModbusCommandRegs() {
  uint16_t cmdWord = modbusHoldingRegs[0]; // 40001
  uint16_t gaitReg = modbusHoldingRegs[1]; // 40002
  if (gaitReg <= 2) currentGait = (GaitType)gaitReg;

  int16_t vxRaw = (int16_t)modbusHoldingRegs[2]; // 40003
  int16_t vyRaw = (int16_t)modbusHoldingRegs[3]; // 40004
  int16_t wzRaw = (int16_t)modbusHoldingRegs[4]; // 40005
  int16_t zRaw  = (int16_t)modbusHoldingRegs[5]; // 40006 (mm x10)
  uint16_t payReg = modbusHoldingRegs[6];        // 40007

  targetPose.z_mm = clampf(zRaw * 0.1f, -POSE_MAX_Z_MM, POSE_MAX_Z_MM);

  if (cmdWord == 99) {
    handleCommand("ESTOP");
  } else if (payReg == 1 || cmdWord == 5) {
    handleCommand("PAYLOAD PARK");
  } else if (cmdWord == 1) {
    handleCommand("STAND");
  } else if (cmdWord == 2) {
    handleCommand("SIT");
  } else if (cmdWord == 3) {
    cmdVx = clampf(vxRaw * 0.001f, -1.0f, 1.0f);
    cmdVy = clampf(vyRaw * 0.001f, -1.0f, 1.0f);
    cmdWz = clampf(wzRaw * 0.001f, -1.0f, 1.0f);
    if (robotMode != MODE_ESTOP && !payloadSync.busyIn) {
      robotMode = MODE_WALK;
    }
  } else if (cmdWord == 4) {
    handleCommand("AUTO");
  } else if (cmdWord == 6) {
    handleCommand("HOME");
  }
}

void pollW5500Modbus() {
  if (!w5500Ready) return;
  syncModbusTelemetryRegs();
  EthernetClient client = modbusServer.available();
  if (!client || client.available() < 12) return;

  uint8_t req[64];
  int len = client.read(req, sizeof(req));
  if (len < 12) return;

  uint8_t  fc    = req[7];
  uint16_t start = ((uint16_t)req[8] << 8) | req[9];
  uint16_t qty   = ((uint16_t)req[10] << 8) | req[11];

  uint8_t resp[64];
  memcpy(resp, req, 7); // Copy MBAP header + Unit ID

  if (fc == 0x03 && start + qty <= MODBUS_HOLD_COUNT) {
    // FC03: Read Holding Registers (40001..40010)
    uint8_t byteCnt = (uint8_t)(qty * 2);
    uint16_t pduLen = (uint16_t)(3 + byteCnt);
    resp[4] = (uint8_t)(pduLen >> 8);
    resp[5] = (uint8_t)(pduLen & 0xFF);
    resp[7] = 0x03;
    resp[8] = byteCnt;
    for (uint16_t i = 0; i < qty; i++) {
      uint16_t v = modbusHoldingRegs[start + i];
      resp[9 + i * 2]     = (uint8_t)(v >> 8);
      resp[9 + i * 2 + 1] = (uint8_t)(v & 0xFF);
    }
    client.write(resp, 9 + byteCnt);
  } else if (fc == 0x06 && start < 7) {
    // FC06: Write Single Holding Register (40001..40007)
    modbusHoldingRegs[start] = qty; // qty holds value in FC06
    applyModbusCommandRegs();
    client.write(req, 12);
  }
}
#endif

// =============================================================================
// 10. OPTIONAL MPU6050 6-DOF IMU & FRONT DISTANCE SENSOR
// =============================================================================
void initMPU6050() {
  if (!i2cDevicePresent(MPU6050_ADDR)) {
    imu.present = false;
    return;
  }
  Wire.beginTransmission(MPU6050_ADDR); Wire.write(0x6B); Wire.write(0x00); Wire.endTransmission(true);
  Wire.beginTransmission(MPU6050_ADDR); Wire.write(0x1A); Wire.write(0x03); Wire.endTransmission(true);
  imu.present = true;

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
  (void)((Wire.read() << 8) | Wire.read());
  int16_t gx = (Wire.read() << 8) | Wire.read();
  int16_t gy = (Wire.read() << 8) | Wire.read();
  (void)((Wire.read() << 8) | Wire.read());

  float accRoll  = atan2f((float)ax, (float)az) * RAD2DEG - imu.roll_bias;
  float accPitch = atan2f((float)ay, sqrtf((float)ax * ax + (float)az * az)) * RAD2DEG - imu.pitch_bias;

  float gyroPitchRate = (float)gx / 131.0f;
  float gyroRollRate  = (float)gy / 131.0f;

  const float alpha = 0.96f;
  imu.roll_deg  = alpha * (imu.roll_deg  + gyroRollRate  * dtSec) + (1.0f - alpha) * accRoll;
  imu.pitch_deg = alpha * (imu.pitch_deg + gyroPitchRate * dtSec) + (1.0f - alpha) * accPitch;
}

void initDistanceSensor() {
#if USE_VL53L0X
  vl53Present = lox.begin();
#elif (HEXAPOD_VARIANT != HEXAPOD_TANK_T8) && (!USE_W5500_LAN)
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
  frontDistMm = (measure.RangeStatus != 4) ? (float)measure.RangeMilliMeter : 999.0f;
#elif (HEXAPOD_VARIANT != HEXAPOD_TANK_T8) && (!USE_W5500_LAN)
  digitalWrite(PIN_US_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);
  unsigned long dur = pulseIn(PIN_US_ECHO, HIGH, 15000UL);
  if (dur == 0) {
    frontDistMm = 999.0f;
  } else {
    float rawMm = (float)dur * 0.1715f;
    frontDistMm = lerpf(frontDistMm, clampf(rawMm, 20.0f, 2500.0f), 0.35f);
  }
#else
  frontDistMm = 999.0f;
#endif
}

// =============================================================================
// 11. GAIT ENGINE (TRIPOD / WAVE / RIPPLE)
// =============================================================================
struct GaitConfig {
  float dutyFactor;
  float freqHz;
  float phaseOffset[6];
};

static constexpr GaitConfig GAIT_CONFIGS[3] = {
  // GAIT_TRIPOD: 3 swing / 3 stance
  { 0.5000f, 1.15f, { 0.0000f, 0.5000f, 0.0000f, 0.5000f, 0.0000f, 0.5000f } },
  // GAIT_WAVE: 1 swing / 5 stance (recommended for CARRIER_3TO1 & TANK_T8)
  { 0.8333f, 0.65f, { 0.3333f, 0.1667f, 0.0000f, 0.8333f, 0.6667f, 0.5000f } },
  // GAIT_RIPPLE: 2 swing staggered / 4 stance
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
    fx = fx0; fy = fy0; fz = fz0;
    return;
  }

  const GaitConfig &gc = GAIT_CONFIGS[currentGait];
  float p = fmodf(phase + gc.phaseOffset[legIdx], 1.0f);
  float swingFrac = 1.0f - gc.dutyFactor;

  float uSweep = 0.0f;
  float zLift  = 0.0f;

  if (p < swingFrac) {
    float s = p / swingFrac;
    uSweep  = -0.5f * cosf((float)M_PI * s);
    zLift   = STEP_HEIGHT_MM * sinf((float)M_PI * s);
  } else {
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
// 12. CONTROL STEP (50 Hz)
// =============================================================================
void stepRobotControl(float dtSec) {
  updatePlcIo();
  updatePayloadHandshake();

  if (robotMode == MODE_ESTOP) {
    setPayloadOutputEnable(false);
    disableAllActuators();
    digitalWrite(PIN_STATUS_LED, (millis() / 150) % 2);
    return;
  }
  digitalWrite(PIN_STATUS_LED, HIGH);

  // Safety interlock: block walking if under-belly payload is actively moving
  float effVx = cmdVx;
  float effVy = cmdVy;
  float effWz = cmdWz;

  if (robotMode == MODE_PARK_PAYLOAD || payloadSync.busyIn) {
    effVx = effVy = effWz = 0.0f;
  } else if (robotMode == MODE_AUTO) {
    if (!autoTurning && frontDistMm < OBSTACLE_STOP_MM) {
      autoTurning = true;
      autoTurnDir = (millis() & 1) ? 1 : -1;
    } else if (autoTurning && frontDistMm > OBSTACLE_CLEAR_MM) {
      autoTurning = false;
    }
    if (autoTurning) {
      effVx = 0.0f; effVy = 0.0f; effWz = 0.75f * (float)autoTurnDir;
    } else {
      effVx = 0.0f; effVy = 0.75f; effWz = 0.0f;
    }
  } else if (robotMode == MODE_STAND || robotMode == MODE_SIT) {
    effVx = effVy = effWz = 0.0f;
  }

  BodyPose goalPose = targetPose;
  if (robotMode == MODE_SIT) {
    goalPose = BodyPose();
    goalPose.z_mm = -(Z_STAND_MM - Z_SIT_MM);
  } else if (robotMode == MODE_PARK_PAYLOAD) {
    // Locked level stance at exact Z_STAND_MM (330 mm for Carrier/Tank T8)
    goalPose = BodyPose();
  }

  if (selfLevelActive && imu.present && robotMode != MODE_SIT) {
    goalPose.roll_deg  = clampf(goalPose.roll_deg  - 0.70f * imu.roll_deg,  -15.0f, 15.0f);
    goalPose.pitch_deg = clampf(goalPose.pitch_deg - 0.70f * imu.pitch_deg, -15.0f, 15.0f);
  }

  float blend = clampf(dtSec * 8.0f, 0.05f, 1.0f);
  currentPose.x_mm      = lerpf(currentPose.x_mm,      goalPose.x_mm,      blend);
  currentPose.y_mm      = lerpf(currentPose.y_mm,      goalPose.y_mm,      blend);
  currentPose.z_mm      = lerpf(currentPose.z_mm,      goalPose.z_mm,      blend);
  currentPose.roll_deg  = lerpf(currentPose.roll_deg,  goalPose.roll_deg,  blend);
  currentPose.pitch_deg = lerpf(currentPose.pitch_deg, goalPose.pitch_deg, blend);
  currentPose.yaw_deg   = lerpf(currentPose.yaw_deg,   goalPose.yaw_deg,   blend);

  float speedMag = fabsf(effVx) + fabsf(effVy) + fabsf(effWz);
  if ((robotMode == MODE_WALK || robotMode == MODE_AUTO) && speedMag >= 0.03f) {
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
    // Realistic heavy-duty Tank T8 gait: swing duration = CYCLE_MS (6000 ms), STEP_H = 12 mm
    // -> peak vertical Z-speed = pi * 12 / 6.0 = 6.28 mm/s (<= 10.0 mm/s T8x2 max speed!)
    float swingFrac = 1.0f - GAIT_CONFIGS[currentGait].dutyFactor;
    gaitFreqHz = swingFrac / ((float)CYCLE_MS * 0.001f);
#else
    gaitFreqHz = GAIT_CONFIGS[currentGait].freqHz;
#endif
    gaitPhase  = fmodf(gaitPhase + gaitFreqHz * dtSec, 1.0f);
  }

  for (int leg = 0; leg < 6; leg++) {
    float wx, wy, wz;
    computeLegFootTarget(leg, gaitPhase, effVx, effVy, effWz, wx, wy, wz);

    float bx, by, bz;
    applyBodyPose(wx, wy, wz, currentPose, bx, by, bz);

    LegAngles ang;
    solveLegIK(leg, bx, by, bz, ang);
    writeLegActuators(leg, ang);
  }

#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  if (t8Homed) {
    stepTankT8Leadscrews();
  }
#endif
}

// =============================================================================
// 13. COMMAND PARSER (SHARED BY USB SERIAL, WEB API & MODBUS TCP)
// =============================================================================
const char* modeToStr(RobotMode m) {
  switch (m) {
    case MODE_STAND:        return "STAND";
    case MODE_SIT:          return "SIT";
    case MODE_WALK:         return "WALK";
    case MODE_AUTO:         return "AUTO";
    case MODE_ESTOP:        return "ESTOP";
    case MODE_PARK_PAYLOAD: return "PARK_PAYLOAD";
    default:                return "UNKNOWN";
  }
}

const char* gaitToStr(GaitType g) {
  switch (g) {
    case GAIT_TRIPOD: return "tripod";
    case GAIT_WAVE:   return "wave";
    case GAIT_RIPPLE: return "ripple";
    default:          return "wave";
  }
}

String buildStatusJson() {
  String s = "{";
  s += "\"variant\":\"" + String(VARIANT_NAME) + "\",";
  s += "\"variant_code\":\"" + String(VARIANT_CODE) + "\",";
  s += "\"payload\":\"" + String(payloadToStr()) + "\",";
  s += "\"payload_locked\":" + String(payloadSync.parkedAndLocked ? "true" : "false") + ",";
  s += "\"payload_busy\":" + String(payloadSync.busyIn ? "true" : "false") + ",";
  s += "\"t8_homed\":" + String(t8Homed ? "true" : "false") + ",";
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
    if (payloadSync.busyIn) return "ERR PAYLOAD_BUSY interlock active";
    float vx = 0, vy = 0, wz = 0;
    int n = sscanf(line.c_str() + 4, "%f %f %f", &vx, &vy, &wz);
    if (n >= 2) {
      cmdVx = clampf(vx, -1.0f, 1.0f);
      cmdVy = clampf(vy, -1.0f, 1.0f);
      cmdWz = (n >= 3) ? clampf(wz, -1.0f, 1.0f) : 0.0f;
      if (robotMode != MODE_ESTOP) {
        setPayloadOutputEnable(false);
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

  if (upper.startsWith("PAYLOAD")) {
    if (robotMode == MODE_ESTOP) return "ERR ESTOP active";
    if (upper.indexOf("PARK") >= 0 || upper.indexOf("ENABLE") >= 0) {
      cmdVx = cmdVy = cmdWz = 0.0f;
      currentGait = GAIT_WAVE;
      targetPose = BodyPose();
      robotMode = MODE_PARK_PAYLOAD;
      return "OK PAYLOAD PARK_LOCK (" + String(payloadToStr()) + ")";
    }
    if (upper.indexOf("DISABLE") >= 0 || upper.indexOf("OFF") >= 0) {
      setPayloadOutputEnable(false);
      payloadSync.parkedAndLocked = false;
      robotMode = MODE_STAND;
      return "OK PAYLOAD DISABLED";
    }
    return "ERR Usage: PAYLOAD PARK|ENABLE|DISABLE";
  }

  if (upper == "HOME") {
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
    bool ok = homeTankT8StallGuard4();
    return ok ? "OK HOME T8 STALLGUARD4" : "WARN HOME T8 INCOMPLETE";
#else
    return "OK HOME (rotary servos)";
#endif
  }

  if (upper == "STAND" || upper == "RESUME") {
    cmdVx = cmdVy = cmdWz = 0.0f;
    targetPose = BodyPose();
    setPayloadOutputEnable(false);
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
    digitalWrite(PIN_TMC_EN, LOW);
#endif
    robotMode = MODE_STAND;
    return "OK STAND";
  }

  if (upper == "SIT") {
    if (payloadSync.busyIn) return "ERR PAYLOAD_BUSY interlock active";
    cmdVx = cmdVy = cmdWz = 0.0f;
    setPayloadOutputEnable(false);
    robotMode = MODE_SIT;
    return "OK SIT";
  }

  if (upper == "AUTO") {
    if (robotMode == MODE_ESTOP) return "ERR ESTOP active - send STAND to resume";
    if (payloadSync.busyIn) return "ERR PAYLOAD_BUSY interlock active";
    setPayloadOutputEnable(false);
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
    setPayloadOutputEnable(false);
    disableAllActuators();
    return "OK ESTOP";
  }

  if (upper == "STATUS") {
    return buildStatusJson();
  }

  if (upper == "HELP") {
    return "Commands: WALK vx vy wz | GAIT tripod|wave|ripple | POSE x y z r p y | PAYLOAD PARK|DISABLE | HOME | STAND | SIT | AUTO | LEVEL ON|OFF | ESTOP | STATUS";
  }

  return "ERR Unknown command: " + line;
}

// =============================================================================
// 14. BUILT-IN WIFI AP WEB-UI (HTML5 JOYSTICK + GAIT + POSE + PAYLOAD)
// =============================================================================
static const char WEB_UI_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="da">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>AAMS 18-DOF Hexapod v2</title>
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
  .stat { font-family:monospace; font-size:.82rem; background:#0b1220; padding:8px; border-radius:8px; line-height:1.5; }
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
      <div class="row">
        <button onclick="sendCmd('PAYLOAD PARK')">PARK &amp; LOCK PAYLOAD</button>
        <button onclick="sendCmd('HOME')">T8 HOME</button>
      </div>
    </div>
    <div class="card">
      <h2>Gait &amp; Body Pose</h2>
      <div class="row">
        <button id="g_tripod" onclick="setGait('tripod')">Tripod</button>
        <button id="g_wave" class="active" onclick="setGait('wave')">Wave</button>
        <button id="g_ripple" onclick="setGait('ripple')">Ripple</button>
      </div>
      <label>Height Z (mm) <span id="pzVal">0</span></label>
      <input id="pz" type="range" min="-30" max="30" step="1" value="0" oninput="sendPose()">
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
      `Variant: ${d.variant_code} | Payload: ${d.payload} (${d.payload_locked?'LOCKED':'IDLE'})<br>`+
      `Gait: ${d.gait} | Vel: (${d.vx}, ${d.vy}, ${d.wz})<br>`+
      `IMU (${d.imu.ok?'OK':'N/A'}): Roll ${d.imu.roll}&deg; | Pitch ${d.imu.pitch}&deg;<br>`+
      `Dist: ${d.dist_mm} mm | PCA: R=${d.pca.right?'OK':'--'} L=${d.pca.left?'OK':'--'} | T8=${d.t8_homed?'HOMED':'--'}`;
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
    server.send(200, "text/plain", handleCommand(server.arg("c")));
  });

  server.begin();
}

// =============================================================================
// 15. SETUP & MAIN LOOP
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
  Serial.print(F("AAMS 18-DOF Hexapod Firmware v2 — "));
  Serial.println(VARIANT_NAME);
  Serial.print(F("Under-Belly Payload: "));
  Serial.println(payloadToStr());
  Serial.println(F("================================================="));

  // Initialize PCA9685 servo driver(s)
  pcaRightOk = i2cDevicePresent(PCA_ADDR_RIGHT);
#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  pcaLeftOk = false; // TANK_T8 uses 1x PCA9685 (0x40, ch 0..5) for all 6 horizontal swing servos
  if (pcaRightOk) {
    pcaRight.begin();
    pcaRight.setOscillatorFrequency(27000000);
    pcaRight.setPWMFreq(50);
    Serial.println(F("[OK] PCA9685 (0x40) — 6x Tank Horizontal Swing Servos (ch 0..5)"));
  } else {
    Serial.println(F("[WARN] PCA9685 (0x40) not detected"));
  }
#else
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
#endif

#if HEXAPOD_VARIANT == HEXAPOD_TANK_T8
  initTankT8Steppers();
  Serial.println(F("[OK] Tank T8: 6x TMC2209 Z-leadscrews @ 1600 usteps/mm ready (send HOME for StallGuard4)"));
#endif

  initPayloadHandshake();
  initPlcIo();
#if USE_W5500_LAN
  initW5500Modbus();
#endif

  initMPU6050();
  Serial.println(imu.present ? F("[OK] MPU6050 IMU (0x68)") : F("[INFO] MPU6050 not detected (optional)"));

  initDistanceSensor();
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
#if USE_W5500_LAN
  pollW5500Modbus();
#endif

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

  if (now - lastSensorMs >= SENSOR_PERIOD_MS) {
    lastSensorMs = now;
    updateDistanceSensor();
  }

  if (now - lastControlMs >= CONTROL_PERIOD_MS) {
    float dtSec = (now - lastControlMs) * 0.001f;
    lastControlMs = now;
    updateMPU6050(dtSec);
    stepRobotControl(dtSec);
  }
}
