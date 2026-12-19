/**
 * ============================================================================
 * AAMS 6-DOF + Griber Robot (AAMS-6DOF-RT — 100% AAMS OpenCASCADE B-Rep — Rev I)
 * Deterministisk 200 Hz Dual-Core FreeRTOS Firmware til ESP32
 * ============================================================================
 * Kursus:      Automationsteknolog 3. semester — Industrielt Netværk (AAMS)
 * Revision:    Rev I (2026-11-15) — Ægte 6-DOF + Griber (7 servoer), Rinnegan Dual-Mode & J6 Bajonet
 * Sikkerhed:   SAFE_01 (<= 24V DC SELV, fritaget for LVD): 2-kreds NC Nødstop (GPIO 26).
 *              Frigivelse af PIN_ESTOP_NC auto-starter aldrig motorer; kræver aktiv RESET
 *              via binær CMD_HOME (0x04) eller >= 2000 ms fysisk tryk på knap.
 *
 * ARKITEKTUR (REV I):
 *  - Core 0 (SerialProtocolTask):
 *      Håndterer USB-C High-Speed UART @ 921600 baud (8N1) med 20-byte pakkede
 *      binære CommandFrames (int16_t payload[7] = J1..J6 + G1) og CRC-16/CCITT-FALSE
 *      (poly=0x1021, init=0xFFFF) samt JSON-linje-diagnostik (`?`).
 *      Overførselstid pr. 20-byte CommandFrame: 217.0 mikrosekunder (< 0.22 ms).
 *      Returnerer 16-byte binært TelemetryAck-telegram (173.6 us) med aktuel tilstand,
 *      sekvens-echo, fejlbits, aktivt override-led og målt realtids-loop-jitter.
 *
 *  - Core 1 (MotionControlTask, Prioritet 24, 200 Hz / 5000 us via vTaskDelayUntil):
 *      Dedikeret deterministisk bevægelsessløjfe uden netværks- eller Wi-Fi-jitter.
 *      - Automatisk AUTO -> MANUAL_OVERRIDE ("Træk-i-hovedet" detektor):
 *        Overvåger kontinuert de 4 B10K potentiometre på Mimic-armen (ADC1
 *        GPIO 32, 33, 34, 35 -> J1, J2, J3, J4) mod et anker-snapshot (`adc_anchor[4]`).
 *        Hvis en operatør fysisk drejer på Mimic-armen ud over deadbandet på
 *        50 ADC-counts (~2.2°-3.6°) i >= 3 sammenhængende 200 Hz ticks (15 ms),
 *        overtager Mimic-armen øjeblikkeligt og bumpless styringen i tilstanden
 *        `STATE_MANUAL_OVERRIDE` (0x03) og rapporterer hvilket led der udløste den.
 *      - Eksakt Invers Kinematik (IK) målt fra de 27 OpenCASCADE 8.0 Rev I STEP/STL-filer:
 *          * L_BASE          = 76.0 mm (J2 skulderhøjde over bordplan Y=-76.0 mm)
 *          * L1_UPPER_ARM    = 90.0 mm (M1/M2 center-til-center, J2 -> J3)
 *          * L2_FOREARM_EFF  = 90.0002 mm (J3 -> J5: dX=82.703 mm, dY=35.5 mm v. J4=90°)
 *          * ELBOW_OFFSET    = 23.2313 deg (atan2(35.5, 82.703) fast L-vinkeloffset)
 *          * L_WRIST_TCP     = 127.297 mm (J5 Wrist Pitch [-182.703] -> J6 [-236.0] -> TCP [-310.0])
 *      - Konstant-hastigheds Slew-Rate Limiter (lineær hastighedsbegrænser) sikrer
 *        bumpless transfer ved alle tilstandsskift.
 *      - 50 ms Deadman Watchdog bremser sikkert til HOLD ved tab af serielt link.
 *      - Direkte ESP32 16-bit Hardware-PWM (LEDC timere @ 50 Hz, < 2 us write)
 *        på GPIO 16, 17, 18, 19, 27, 14, 23 + 400 kHz I2C PCA9685 (CH 0..6) fallback.
 * ============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <stdint.h>
#include <string.h>

// Sæt til 1 for også at opdatere PCA9685 over 400 kHz Fast-Mode I2C (kanal 0-6 & 15-9)
#define ENABLE_PCA9685_FALLBACK 1

// Sæt til 0 KUN ved midlertidig bordtest uden fysisk NC-jumper/switch (Default 1 = firmwarebaseret NC-stop ved boot; ikke ISO 13849-1 hardware fail-safe)
#ifndef REQUIRE_HW_ESTOP_AT_BOOT
#define REQUIRE_HW_ESTOP_AT_BOOT 1
#endif

// Sæt til 1 for Model 2 (Studenter Budget-Kit m. MG996R på J2): begrænser arm-hastighed til 120 deg/s iht. YAML
#ifndef MODEL_2_STUDENT_BUDGET
#define MODEL_2_STUDENT_BUDGET 0
#endif

#if ENABLE_PCA9685_FALLBACK
#include <Adafruit_PWMServoDriver.h>
Adafruit_PWMServoDriver pca9685 = Adafruit_PWMServoDriver(0x40);
static bool g_pca9685_present = false;
#endif

// ============================================================================
// 1. EKSAKTE KINEMATISKE KONSTANTER (VERIFICERET I OPENCASCADE 8.0 & URDF REV I)
// ============================================================================
// Kinematiske referencemål (URDF/CAD): D1_BASE_TO_J2_Z_MM = 33.0 mm (J1 bundflade -33 til J2 skulder 0),
// L2_DX_MM = 82.703 mm (J3 -100 til J5 -182.703 ved J4=90°), L2_DY_MM = 35.5 mm, ELBOW_OFFSET_DEG = 23.231275°
static constexpr float L_BASE_MM              = 76.0f;       // J2 højde over bordplan (43 + 33 mm)
static constexpr float L1_UPPER_MM            = 90.0f;       // Overarm M1/M2 center-til-center (J2 -> J3)
static constexpr float L2_EFFECTIVE_MM        = 90.000201f;  // hypotf(82.703f, 35.5f)
static constexpr float ALPHA_L2_RAD           = 2.73613063f; // atan2f(35.5f, -82.703f) (URDF J3->J5 ved 90°/90°)
static constexpr float L_WRIST_TCP_MM         = 127.297f;    // J5 (-182.703) -> J6 (-236.0) -> TCP (-310.0)
static constexpr float MIN_TCP_Z_MM             = 0.0f;        // Bordplan i URDF/FK/IK (Y_CAD = -76.0 mm)
static constexpr float TABLE_FLOAT_EPS_MM       = 0.002f;      // Konservativ float32-sikkerhedsmargin mod bordplan
// Maks. vertikal TCP Z-afvigelse fra heltals-puls (1 us) + 16-bit LEDC + 12-bit PCA9685 (inkl. 27 MHz prescale=131 -> 132/27 us/tick):
static constexpr float PWM_OUTPUT_Z_ERR_BOUND_MM = 5.200f;
static constexpr float SAFE_TABLE_Z_MIN_MM       = MIN_TCP_Z_MM + TABLE_FLOAT_EPS_MM + PWM_OUTPUT_Z_ERR_BOUND_MM;
static constexpr float IK_POS_TOL_MM          = 0.05f;       // 2x finere end 0.1 mm CMD_CARTESIAN_MM_X10 opløsning
static constexpr float IK_POS_TOL_SQ_MM2      = IK_POS_TOL_MM * IK_POS_TOL_MM; // 0.0025 mm^2
static constexpr float RAD2DEG_F              = 57.2957795f;
static constexpr float DEG2RAD_F              = 0.0174532925f;

// ============================================================================
// 2. HARDWARE PINOUT (ESP32 HARDWARE-PWM + ADC1 MIMIC CONTROLLER + NC E-STOP)
// ============================================================================
static constexpr uint8_t NUM_ACTUATORS = 7; // 0:J1_TurretYaw, 1:J2_ShoulderPitch, 2:J3_ElbowPitch, 3:J4_ForearmRoll, 4:J5_WristPitch, 5:J6_ToolRoll, 6:G1_Gripper

// Direkte krystalstyret ESP32 Hardware-PWM (LEDC 16-bit @ 50 Hz = 20.000 us periode)
// Bemærk: GPIO 21/22 er reserveret til PCA9685 I2C (SDA/SCL), derfor bruger J5/J6 GPIO 27 & 14.
static const uint8_t SERVO_PWM_GPIO[NUM_ACTUATORS] = { 16, 17, 18, 19, 27, 14, 23 };
static const uint8_t PCA_CH_AAMS[NUM_ACTUATORS]   = {  0,  1,  2,  3,  4,  5,  6 };
static const uint8_t PCA_CH_ALT[NUM_ACTUATORS]    = { 15, 14, 13, 12, 11, 10,  9 };

// Mimic Controller: 4x B10K potmetre på ADC1 (GPIO 32-35) mappet til J1, J2, J3 og J4 (iht. robot_params.yaml)
static const uint8_t MIMIC_ADC_GPIO[4]       = { 32, 33, 34, 35 };
static const uint8_t POT_TO_ACTUATOR_IDX[4]  = {  0,  1,  2,  3 };
static constexpr uint8_t MIMIC_BTN_GPIO  = 25; // Griber toggle-knap (aktiv lav med pull-up)
static constexpr uint8_t PIN_ESTOP_NC    = 26; // Hardware NC Nødstop til GND (Aktiv HIGH ved brudt kreds)
static constexpr uint8_t STATUS_LED_GPIO = 2;  // Indbygget/ekstern blå status-LED

// Konstanter for automatisk AUTO -> MANUAL_OVERRIDE ("Træk-i-hovedet" detektor)
static constexpr float   MIMIC_OVERRIDE_DEADBAND_ADC = 50.0f; // ~2.2-3.6° på B10K potmeter (langt over ADC-støj)
static constexpr uint8_t MIMIC_OVERRIDE_TICKS        = 3;     // 3 sammenhængende 200 Hz ticks (15 ms debounce)

// Pulsbredde- og vinkelgrænser pr. aktuator (5-Gate OpenCASCADE Rev I + robot_params.yaml)
// Round 2: min/max_deg = KOLLISIONSCERTIFICERET område: servo-grad = 90 + CAD-vinkel (J1 +-90, J2 0..+45, J3 -75..0, J4 +-90, J5 -75..+45, J6 +-90),
// jf. verify_pakke1_interferences.py / robot_params.yaml kinematics.certified_workspace_deg. Fortegn skal bekræftes fysisk ved første opstart.
struct ActuatorConfig {
  uint16_t min_us;
  uint16_t max_us;
  float    min_deg;
  float    max_deg;
  float    home_deg;
  float    max_deg_per_sec; // Slew-rate grænse for bumpless transfer
};

static const ActuatorConfig ACTUATOR_CFG[NUM_ACTUATORS] = {
  { 540, 2400,  0.0f, 180.0f, 90.0f, 120.0f }, // J1 Turret Yaw (DS3218) - styrkeberegnet maks. 120 deg/s (LC4)
  { 500, 2500, 90.0f, 135.0f, 90.0f, 120.0f }, // J2 Shoulder Pitch (DS3218) - certificeret CAD 0..+45 deg, maks. 120 deg/s (LC4)
  { 540, 2400, 15.0f,  90.0f, 90.0f, 120.0f }, // J3 Elbow Pitch (DS3218) - certificeret CAD -75..0 deg, maks. 120 deg/s (LC4)
  { 600, 2300,  0.0f, 180.0f, 90.0f, 120.0f }, // J4 Forearm Roll (MG92B @ 6.0 V — Size-S Rinnegan), maks. 120 deg/s (LC4)
  { 600, 2300, 15.0f, 135.0f, 90.0f, 120.0f }, // J5 Wrist Pitch (MG92B @ 6.0 V) - certificeret CAD -75..+45 deg, maks. 120 deg/s (LC4)
  { 600, 2300,  0.0f, 180.0f, 90.0f, 120.0f }, // J6 Tool Roll (MG90S — Size-S Rinnegan Bajonet), maks. 120 deg/s (LC4)
  { 600, 2300, 39.0f,  65.2f, 40.0f, 120.0f }  // G1 Parallel-griber (MG90S, 39.0° lukket..65.2° åben), maks. 120 deg/s (LC4)
};

// ============================================================================
// 3. DETERMINISTISK 20-BYTE BINÆR PROTOKOL (921600 BAUD + CRC-16/CCITT-FALSE)
// ============================================================================
static constexpr uint32_t SERIAL_BAUD_RATE     = 921600;
static constexpr uint32_t CONTROL_PERIOD_US    = 5000;  // 200 Hz eksakt periode
static constexpr uint32_t WATCHDOG_TIMEOUT_US  = 50000; // 50 ms Deadman Watchdog

enum RobotState : uint8_t {
  STATE_IDLE            = 0x00,
  STATE_SERIAL_RT       = 0x01,
  STATE_MIMIC_LOCAL     = 0x02,
  STATE_MANUAL_OVERRIDE = 0x03, // Automatisk fysisk overtagelse via Mimic-potmeter ("Træk-i-hovedet")
  STATE_HOLD_TIMEOUT    = 0x0E,
  STATE_ESTOP           = 0x0F
};

enum CommandMode : uint8_t {
  CMD_JOINT_DEG_X100    = 0x01, // payload[0..5]=J1..J6*100, payload[6]=G1*100
  CMD_CARTESIAN_MM_X10  = 0x02, // payload[0..2]=X,Y,Z*10 (0.1 mm), [3]=J4_Roll*100, [4]=Pitch*100, [5]=J6_Roll*100, [6]=G1*100
  CMD_SWITCH_MIMIC      = 0x03, // Skift til lokal Mimic Controller (med bumpless transfer)
  CMD_HOME              = 0x04, // Gå til sikker Home-position og genoptag AUTO
  CMD_RESUME_AUTO       = 0x05, // Frigiv STATE_MANUAL_OVERRIDE, re-ankr potmetre og genoptag AUTO
  CMD_WRIST6_DEG_X100   = 0x06, // Bakkompatibel: payload[0]=J4_Roll*100, [1]=J5_Pitch*100, [2]=J6_Roll*100, [3]=G1*100
  CMD_PWM_US            = 0x07, // Direkte mikrosekund-pulsbredder for payload[0..6] (J1..J6 + G1)
  CMD_KEEPALIVE         = 0x08, // Fodrer 50 ms watchdog under CMD_HOME / CMD_RESUME_AUTO uden at ændre target
  CMD_ESTOP             = 0xFF  // Øjeblikkeligt nødstop
};

enum ErrorFlags : uint8_t {
  ERR_NONE              = 0x00,
  ERR_CRC_MISMATCH      = 0x01,
  ERR_IK_OUT_OF_REACH   = 0x02,
  ERR_WATCHDOG_TIMEOUT  = 0x04,
  ERR_SEQ_GAP           = 0x08
};

#pragma pack(push, 1)
struct CommandFrame20B {
  uint8_t  sof[2];      // 0xAA, 0x55
  uint8_t  seq;         // 0..255 sekvensnummer
  uint8_t  mode_cmd;    // CommandMode
  int16_t  payload[7];  // 14 bytes little-endian: J1..J6 + G1 (eller X,Y,Z,Roll,Pitch,Yaw,G1)
  uint16_t crc16;       // CRC-16/CCITT-FALSE over de første 18 bytes
};

struct TelemetryAckFrame16B {
  uint8_t  sof[2];         // 0x55, 0xAA
  uint8_t  seq_echo;       // Echo af seneste sekvensnummer
  uint8_t  state_err;      // Upper nibble: RobotState, Lower nibble: ErrorFlags
  int16_t  angles_x100[4]; // J1, J2, J3, J4 aktuelle vinkler * 100 (8 bytes, iht. YAML ADC 32..35)
  uint16_t loop_jitter_us; // Målt afvigelse fra 5000 us på Core 1 + override nibble
  uint16_t crc16;          // CRC-16/CCITT-FALSE over de første 14 bytes
};
#pragma pack(pop)
static_assert(sizeof(CommandFrame20B) == 20, "CommandFrame20B skal vaere praecis 20 bytes");
static_assert(sizeof(TelemetryAckFrame16B) == 16, "TelemetryAckFrame16B skal vaere praecis 16 bytes");

// Delt realtids-tilstand beskyttet af spinlock mellem Core 0 og Core 1
static portMUX_TYPE g_state_mux  = portMUX_INITIALIZER_UNLOCKED;
static portMUX_TYPE g_hw_out_mux = portMUX_INITIALIZER_UNLOCKED;
static volatile RobotState g_robot_state       = STATE_MIMIC_LOCAL;
static volatile uint8_t    g_error_flags       = ERR_NONE;
static volatile uint8_t    g_last_seq          = 0;
static volatile bool       g_has_received_cmd  = false;
static volatile uint32_t   g_last_cmd_us       = 0;
static volatile uint16_t   g_loop_jitter_us    = 0;
static volatile uint32_t   g_max_exec_us       = 0;
static volatile uint32_t   g_stack_hwm_words   = 0;
static volatile int8_t     g_override_joint    = -1;   // -1: ingen, 0..3: J1..J4 potmeter, 6: G1 knap
static volatile bool       g_reanchor_request  = true; // Bed Core 1 om at låse nyt ADC-anker
static volatile bool       g_hw_estop_armed    = (REQUIRE_HW_ESTOP_AT_BOOT != 0);
static volatile bool       g_homing_active     = false;
static volatile bool       g_output_inhibit    = (REQUIRE_HW_ESTOP_AT_BOOT != 0);
static volatile uint32_t   g_state_epoch       = 0;
static volatile uint32_t   g_safety_gen        = 0;
static volatile uint32_t   g_pose_gen          = 0;
static float g_target_deg[NUM_ACTUATORS]  = { 90.0f, 90.0f, 90.0f, 90.0f, 90.0f, 90.0f, 40.0f };
static float g_current_deg[NUM_ACTUATORS] = { 90.0f, 90.0f, 90.0f, 90.0f, 90.0f, 90.0f, 40.0f };

// ============================================================================
// 4. CRC-16/CCITT-FALSE BEREGNING (POLY = 0x1021, INIT = 0xFFFF)
// ============================================================================
static uint16_t calc_crc16_ccitt(const uint8_t* data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; ++i) {
    crc ^= static_cast<uint16_t>(data[i]) << 8;
    for (uint8_t b = 0; b < 8; ++b) {
      if (crc & 0x8000) {
        crc = (crc << 1) ^ 0x1021;
      } else {
        crc <<= 1;
      }
    }
  }
  return crc;
}

// ============================================================================
// 5. EKSAKT 3D URDF/CAD INVERS & FORWARD KINEMATIK (REV I SE(3))
// ============================================================================
static inline float wrap_pi_f(float a) {
  return atan2f(sinf(a), cosf(a));
}

static void forward_kinematics_3d(
    float j1_deg, float j2_deg, float j3_deg, float j4_deg, float j5_deg,
    float& out_x, float& out_y, float& out_z) {
  float q1 = (j1_deg - 90.0f) * DEG2RAD_F;
  float q2 = (j2_deg - 90.0f) * DEG2RAD_F;
  float q3 = (j3_deg - 90.0f) * DEG2RAD_F;
  float q4 = (j4_deg - 90.0f) * DEG2RAD_F;
  float q5 = (j5_deg - 90.0f) * DEG2RAD_F;
  float q23 = q2 + q3;

  float x_j5 = L1_UPPER_MM * cosf(q2) + L2_EFFECTIVE_MM * cosf(q23 + ALPHA_L2_RAD);
  float z_j5 = L_BASE_MM + L1_UPPER_MM * sinf(q2) + L2_EFFECTIVE_MM * sinf(q23 + ALPHA_L2_RAD);

  float vx_f = -L_WRIST_TCP_MM * cosf(q5);
  float vy_f =  L_WRIST_TCP_MM * sinf(q5) * sinf(q4);
  float vz_f = -L_WRIST_TCP_MM * sinf(q5) * cosf(q4);

  float x_rel = x_j5 + (vx_f * cosf(q23) - vz_f * sinf(q23));
  float y_rel = vy_f;
  out_z = z_j5 + (vx_f * sinf(q23) + vz_f * cosf(q23));
  out_x = x_rel * cosf(q1) - y_rel * sinf(q1);
  out_y = x_rel * sinf(q1) + y_rel * cosf(q1);
}

static float forward_kinematics_z(const float deg[NUM_ACTUATORS]) {
  float fx = 0.0f, fy = 0.0f, fz = 0.0f;
  forward_kinematics_3d(deg[0], deg[1], deg[2], deg[3], deg[4], fx, fy, fz);
  return fz;
}

static inline uint16_t angle_to_pulse_us(uint8_t idx, float angle_deg) {
  float clamped = constrain(angle_deg, ACTUATOR_CFG[idx].min_deg, ACTUATOR_CFG[idx].max_deg);
  float norm = clamped / 180.0f;
  return static_cast<uint16_t>(
      ACTUATOR_CFG[idx].min_us + norm * (ACTUATOR_CFG[idx].max_us - ACTUATOR_CFG[idx].min_us));
}

static inline uint32_t pulse_to_ledc_duty(uint16_t pulse_us) {
  return (static_cast<uint32_t>(pulse_us) * 65536UL) / 20000UL;
}

static inline int16_t pulse_to_pca_tick(uint16_t pulse_us) {
  return static_cast<int16_t>((static_cast<uint32_t>(pulse_us) * 4096UL + 10000UL) / 20000UL);
}

static inline float pulse_us_to_nominal_deg(uint8_t idx, float pulse_us) {
  float span_us = static_cast<float>(ACTUATOR_CFG[idx].max_us - ACTUATOR_CFG[idx].min_us);
  if (span_us <= 0.0f) {
    return ACTUATOR_CFG[idx].home_deg;
  }
  float deg = ((pulse_us - static_cast<float>(ACTUATOR_CFG[idx].min_us)) * 180.0f) / span_us;
  return constrain(deg, ACTUATOR_CFG[idx].min_deg, ACTUATOR_CFG[idx].max_deg);
}

static float forward_kinematics_z_pulse_quantized(const float deg[NUM_ACTUATORS]) {
  float q_deg[NUM_ACTUATORS];
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    uint16_t p_us = angle_to_pulse_us(i, deg[i]);
    q_deg[i] = pulse_us_to_nominal_deg(i, static_cast<float>(p_us));
  }
  return forward_kinematics_z(q_deg);
}

static float forward_kinematics_z_ledc_quantized(const float deg[NUM_ACTUATORS]) {
  float q_deg[NUM_ACTUATORS];
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    uint16_t p_us = angle_to_pulse_us(i, deg[i]);
    uint32_t duty = pulse_to_ledc_duty(p_us);
    float eff_us = (static_cast<float>(duty) * 20000.0f) / 65536.0f;
    q_deg[i] = pulse_us_to_nominal_deg(i, eff_us);
  }
  return forward_kinematics_z(q_deg);
}

static float forward_kinematics_z_pca_scaled(const float deg[NUM_ACTUATORS], float us_per_tick) {
  float q_deg[NUM_ACTUATORS];
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    uint16_t p_us = angle_to_pulse_us(i, deg[i]);
    int16_t tick = pulse_to_pca_tick(p_us);
    q_deg[i] = pulse_us_to_nominal_deg(i, static_cast<float>(tick) * us_per_tick);
  }
  return forward_kinematics_z(q_deg);
}

static float forward_kinematics_z_pca_quantized(const float deg[NUM_ACTUATORS]) {
  return forward_kinematics_z_pca_scaled(deg, 20000.0f / 4096.0f);
}

static float forward_kinematics_z_pca_prescale131(const float deg[NUM_ACTUATORS]) {
  // PCA9685 27 MHz intern oscillator med prescale = 131 -> (131 + 1) / 27 MHz = 132 / 27 us/tick
  return forward_kinematics_z_pca_scaled(deg, 132.0f / 27.0f);
}

static float certified_pose_min_z(const float deg[NUM_ACTUATORS]) {
  float z_ideal  = forward_kinematics_z(deg);
  float z_pulse  = forward_kinematics_z_pulse_quantized(deg);
  float z_ledc   = forward_kinematics_z_ledc_quantized(deg);
  float z_pca    = forward_kinematics_z_pca_quantized(deg);
  float z_pca131 = forward_kinematics_z_pca_prescale131(deg);
  return fminf(fminf(fminf(z_ideal, z_pulse), fminf(z_ledc, z_pca)), z_pca131);
}

static bool is_pose_above_table(const float deg[NUM_ACTUATORS]) {
  return (forward_kinematics_z(deg) >= SAFE_TABLE_Z_MIN_MM) &&
         (certified_pose_min_z(deg) >= MIN_TCP_Z_MM + TABLE_FLOAT_EPS_MM);
}

static void pose_at_slew_time(
    const float start_deg[NUM_ACTUATORS], const float end_deg[NUM_ACTUATORS],
    float t_sec, float out_deg[NUM_ACTUATORS]) {
  for (uint8_t a = 0; a < NUM_ACTUATORS; ++a) {
    float diff = end_deg[a] - start_deg[a];
    float step = fminf(fabsf(diff), ACTUATOR_CFG[a].max_deg_per_sec * t_sec);
    out_deg[a] = start_deg[a] + copysignf(step, diff);
  }
}

static bool is_smooth_subinterval_certified(
    const float start_deg[NUM_ACTUATORS], const float end_deg[NUM_ACTUATORS],
    float t_a, float z_a, float t_b, float z_b, float a_max, uint8_t depth) {
  const float z_safe = SAFE_TABLE_Z_MIN_MM;
  float z0 = z_a - z_safe;
  float z1 = z_b - z_safe;
  if (z0 < 0.0f || z1 < 0.0f) {
    return false;
  }
  float dt_sec = t_b - t_a;
  if (dt_sec <= 0.0f) {
    return true;
  }
  float c_bound = 0.5f * a_max * (dt_sec * dt_sec) + ((a_max * dt_sec > 1e-6f) ? 0.001f : 0.0f);
  bool certified = true;
  if (c_bound > 1e-6f) {
    float s_star = 0.5f - (z1 - z0) / (2.0f * c_bound);
    if (s_star > 0.0f && s_star < 1.0f) {
      float lower_min = (1.0f - s_star) * z0 + s_star * z1 - c_bound * s_star * (1.0f - s_star);
      if (lower_min < 0.0f) {
        certified = false;
      }
    }
  }
  if (certified) {
    return true;
  }
  if (depth >= 6 || dt_sec <= 1e-5f) {
    return false;
  }
  float t_m = 0.5f * (t_a + t_b);
  float mid_deg[NUM_ACTUATORS];
  pose_at_slew_time(start_deg, end_deg, t_m, mid_deg);
  if (!is_pose_above_table(mid_deg)) {
    return false;
  }
  float z_m = forward_kinematics_z(mid_deg);
  return is_smooth_subinterval_certified(start_deg, end_deg, t_a, z_a, t_m, z_m, a_max, depth + 1) &&
         is_smooth_subinterval_certified(start_deg, end_deg, t_m, z_m, t_b, z_b, a_max, depth + 1);
}

static bool is_slew_path_above_table(
    const float start_deg[NUM_ACTUATORS], const float end_deg[NUM_ACTUATORS]) {
  if (!is_pose_above_table(start_deg) || !is_pose_above_table(end_deg)) {
    return false;
  }
  float arrival_t[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
  float t_max = 0.0f;
  for (uint8_t idx = 1; idx <= 4; ++idx) {
    float span = fabsf(end_deg[idx] - start_deg[idx]);
    float dps  = ACTUATOR_CFG[idx].max_deg_per_sec;
    float t_i  = (dps > 1e-5f) ? (span / dps) : 0.0f;
    arrival_t[idx - 1] = t_i;
    if (t_i > t_max) {
      t_max = t_i;
    }
  }
  if (t_max <= 0.0f) {
    return true;
  }

  // Sorteret tidsgitter af eksakte ankomst-breakpoints {0, arrival_t[0..3], t_max} uden 1e-6f sammenlægning
  float raw_pts[6];
  uint8_t raw_count = 0;
  raw_pts[raw_count++] = 0.0f;
  raw_pts[raw_count++] = t_max;
  for (uint8_t i = 0; i < 4; ++i) {
    if (arrival_t[i] > 0.0f && arrival_t[i] < t_max) {
      raw_pts[raw_count++] = arrival_t[i];
    }
  }
  for (uint8_t i = 1; i < raw_count; ++i) {
    float key = raw_pts[i];
    int j = static_cast<int>(i) - 1;
    while (j >= 0 && raw_pts[j] > key) {
      raw_pts[j + 1] = raw_pts[j];
      --j;
    }
    raw_pts[j + 1] = key;
  }

  float bp_t[6];
  uint8_t bp_count = 0;
  for (uint8_t i = 0; i < raw_count; ++i) {
    if (bp_count == 0 || raw_pts[i] > bp_t[bp_count - 1]) {
      bp_t[bp_count++] = raw_pts[i];
    }
  }

  for (uint8_t seg = 1; seg < bp_count; ++seg) {
    float seg_a = bp_t[seg - 1];
    float seg_b = bp_t[seg];
    float w2    = (arrival_t[0] >= seg_b) ? (ACTUATOR_CFG[1].max_deg_per_sec * DEG2RAD_F) : 0.0f;
    float w3    = (arrival_t[1] >= seg_b) ? (ACTUATOR_CFG[2].max_deg_per_sec * DEG2RAD_F) : 0.0f;
    float w4    = (arrival_t[2] >= seg_b) ? (ACTUATOR_CFG[3].max_deg_per_sec * DEG2RAD_F) : 0.0f;
    float w5    = (arrival_t[3] >= seg_b) ? (ACTUATOR_CFG[4].max_deg_per_sec * DEG2RAD_F) : 0.0f;
    float w23   = w2 + w3;
    float w2345 = w23 + w4 + w5;
    float a_max = L1_UPPER_MM * (w2 * w2) +
                  L2_EFFECTIVE_MM * (w23 * w23) +
                  L_WRIST_TCP_MM * (w2345 * w2345);

    int nsub = static_cast<int>(ceilf((seg_b - seg_a) / 0.05f));
    if (nsub < 1) {
      nsub = 1;
    }
    float t_prev = seg_a;
    float z_prev = 0.0f;
    if (seg == 1) {
      z_prev = forward_kinematics_z(start_deg);
    } else {
      float p_a[NUM_ACTUATORS];
      pose_at_slew_time(start_deg, end_deg, t_prev, p_a);
      z_prev = forward_kinematics_z(p_a);
    }

    for (int sub = 1; sub <= nsub; ++sub) {
      float t_curr = (sub == nsub) ? seg_b : (seg_a + (seg_b - seg_a) * (static_cast<float>(sub) / static_cast<float>(nsub)));
      float z_curr = 0.0f;
      if (seg == bp_count - 1 && sub == nsub) {
        z_curr = forward_kinematics_z(end_deg);
      } else {
        float p_b[NUM_ACTUATORS];
        pose_at_slew_time(start_deg, end_deg, t_curr, p_b);
        z_curr = forward_kinematics_z(p_b);
      }
      if (!is_smooth_subinterval_certified(start_deg, end_deg, t_prev, z_prev, t_curr, z_curr, a_max, 0)) {
        return false;
      }
      t_prev = t_curr;
      z_prev = z_curr;
    }
  }
  return true;
}

static bool select_safe_homing_waypoint(
    const float cur_deg[NUM_ACTUATORS], float out_target_deg[NUM_ACTUATORS], bool& out_is_final_home) {
  float home_deg[NUM_ACTUATORS];
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    home_deg[i] = ACTUATOR_CFG[i].home_deg;
  }
  if (is_slew_path_above_table(cur_deg, home_deg)) {
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      out_target_deg[i] = home_deg[i];
    }
    out_is_final_home = true;
    return true;
  }

  out_is_final_home = false;
  static const float HIGH_Z_PRESETS[5][3] = {
    {  90.0f,  15.0f,  90.0f },
    {  15.0f,  90.0f,  90.0f },
    {  90.0f,  90.0f,  15.0f },
    { 165.0f,  15.0f,  15.0f },
    {  15.0f,  15.0f,  90.0f }
  };

  float best_lift_z = forward_kinematics_z(cur_deg);
  bool  has_lift = false;
  float best_lift[NUM_ACTUATORS];

  auto eval_candidate = [&](const float wp[NUM_ACTUATORS]) -> bool {
    if (!is_slew_path_above_table(cur_deg, wp)) {
      return false;
    }
    if (is_slew_path_above_table(wp, home_deg)) {
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        out_target_deg[i] = wp[i];
      }
      return true;
    }
    float cz = forward_kinematics_z(wp);
    if (cz > best_lift_z) {
      best_lift_z = cz;
      has_lift = true;
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        best_lift[i] = wp[i];
      }
    }
    return false;
  };

  for (uint8_t p = 0; p < 5; ++p) {
    float wp[NUM_ACTUATORS] = {
      home_deg[0], HIGH_Z_PRESETS[p][0], HIGH_Z_PRESETS[p][1],
      home_deg[3], HIGH_Z_PRESETS[p][2], home_deg[5], home_deg[6]
    };
    if (eval_candidate(wp)) {
      return true;
    }
  }
  for (uint8_t j = 1; j <= 4; ++j) {
    float lo_j = ACTUATOR_CFG[j].min_deg;
    float hi_j = ACTUATOR_CFG[j].max_deg;
    for (uint8_t k = 0; k < 7; ++k) {
      float wp[NUM_ACTUATORS];
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        wp[i] = cur_deg[i];
      }
      wp[0] = home_deg[0];
      wp[5] = home_deg[5];
      wp[6] = home_deg[6];
      wp[j] = lo_j + (hi_j - lo_j) * (static_cast<float>(k) / 6.0f);
      if (eval_candidate(wp)) {
        return true;
      }
    }
  }
  if (has_lift) {
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      out_target_deg[i] = best_lift[i];
    }
    return true;
  }
  return false;
}

struct CircleIKSample {
  float g;
  float q1, q2, q3, q5;
};

static bool circle_eval_ik(
    float q23, float x_mm, float y_mm, float z_mm, float q4, float pitch_rad,
    float reach_sign, CircleIKSample& out) {
  float q5 = pitch_rad - q23;
  float vx_f = -L_WRIST_TCP_MM * cosf(q5);
  float vy_f =  L_WRIST_TCP_MM * sinf(q5) * sinf(q4);
  float vz_f = -L_WRIST_TCP_MM * sinf(q5) * cosf(q4);

  float r_xy_sq = x_mm * x_mm + y_mm * y_mm;
  float rem_sq = r_xy_sq - vy_f * vy_f;
  if (rem_sq < -1e-4f) {
    return false;
  }
  float x_rel = reach_sign * sqrtf((rem_sq > 0.0f) ? rem_sq : 0.0f);
  float q1 = (r_xy_sq < 1e-10f && fabsf(vy_f) < 1e-6f)
                 ? 0.0f
                 : wrap_pi_f(atan2f(y_mm, x_mm) - atan2f(vy_f, x_rel));

  float c23 = cosf(q23), s23 = sinf(q23);
  float x_j5 = x_rel - (vx_f * c23 - vz_f * s23);
  float dz_j5 = (z_mm - L_BASE_MM) - (vx_f * s23 + vz_f * c23);

  float alpha_q23 = q23 + ALPHA_L2_RAD;
  float ux = x_j5 - L2_EFFECTIVE_MM * cosf(alpha_q23);
  float uz = dz_j5 - L2_EFFECTIVE_MM * sinf(alpha_q23);
  float u_sq = ux * ux + uz * uz;
  if (u_sq < 1e-6f) {
    return false;
  }
  out.g = u_sq - L1_UPPER_MM * L1_UPPER_MM;
  out.q1 = q1;
  out.q2 = atan2f(uz, ux);
  out.q3 = wrap_pi_f(q23 - out.q2);
  out.q5 = q5;
  return true;
}

static float bisect_ik_domain_edge(
    float t_valid, float t_invalid,
    float x_mm, float y_mm, float z_mm, float q4, float pitch_rad, float reach_sign) {
  float lo = t_valid, hi = t_invalid;
  CircleIKSample tmp = {};
  for (uint8_t k = 0; k < 28; ++k) {
    float mid = 0.5f * (lo + hi);
    if (circle_eval_ik(mid, x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, tmp)) {
      lo = mid;
    } else {
      hi = mid;
    }
  }
  return lo;
}

static bool bisect_ik_sign_root(
    float t_a, float g_a, float t_b,
    float x_mm, float y_mm, float z_mm, float q4, float pitch_rad, float reach_sign,
    CircleIKSample& out) {
  float lo = t_a, hi = t_b;
  bool has_best = false;
  for (uint8_t k = 0; k < 36; ++k) {
    float mid = 0.5f * (lo + hi);
    CircleIKSample rm = {};
    if (!circle_eval_ik(mid, x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, rm)) {
      hi = mid;
      continue;
    }
    out = rm;
    has_best = true;
    if (fabsf(rm.g) < 1e-5f) {
      return true;
    }
    if ((g_a <= 0.0f && rm.g <= 0.0f) || (g_a >= 0.0f && rm.g >= 0.0f)) {
      lo = mid;
      g_a = rm.g;
    } else {
      hi = mid;
    }
  }
  return has_best;
}

static bool minimize_ik_abs_residual(
    float t_lo, float t_hi, float q23_lo, float q23_hi,
    float x_mm, float y_mm, float z_mm, float q4, float pitch_rad, float reach_sign,
    CircleIKSample& out) {
  constexpr float INV_PHI = 0.6180339887f;
  float a = (t_lo < t_hi) ? t_lo : t_hi;
  float b = (t_lo < t_hi) ? t_hi : t_lo;
  if (b - a < 1e-7f) {
    return circle_eval_ik(0.5f * (a + b), x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, out);
  }

  auto eval_abs = [&](float t, CircleIKSample& s) -> float {
    return circle_eval_ik(t, x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, s) ? fabsf(s.g) : 1e30f;
  };

  float c = b - INV_PHI * (b - a);
  float d = a + INV_PHI * (b - a);
  CircleIKSample rc = {}, rd = {};
  float fc = eval_abs(c, rc);
  float fd = eval_abs(d, rd);
  float best_t = (fc <= fd) ? c : d;
  float best_abs = (fc <= fd) ? fc : fd;
  CircleIKSample best_s = (fc <= fd) ? rc : rd;

  for (uint8_t k = 0; k < 32; ++k) {
    if (fc <= fd) {
      b = d;
      d = c;
      fd = fc;
      rd = rc;
      c = b - INV_PHI * (b - a);
      fc = eval_abs(c, rc);
      if (fc < best_abs) {
        best_t = c;
        best_abs = fc;
        best_s = rc;
      }
    } else {
      a = c;
      c = d;
      fc = fd;
      rc = rd;
      d = a + INV_PHI * (b - a);
      fd = eval_abs(d, rd);
      if (fd < best_abs) {
        best_t = d;
        best_abs = fd;
        best_s = rd;
      }
    }
  }
  if (best_abs >= 1e29f) {
    return false;
  }

  constexpr float EPS = 1e-4f;
  for (uint8_t iter = 0; iter < 5 && fabsf(best_s.g) > 1e-5f; ++iter) {
    CircleIKSample rp = {}, rm = {};
    if (!circle_eval_ik(best_t + EPS, x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, rp) ||
        !circle_eval_ik(best_t - EPS, x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, rm)) {
      break;
    }
    float dg = (rp.g - rm.g) / (2.0f * EPS);
    if (fabsf(dg) < 1e-6f) {
      break;
    }
    float step = -best_s.g / dg;
    bool improved = false;
    const float scales[3] = { 1.0f, 0.5f, 0.25f };
    for (float sc : scales) {
      float cand_t = best_t + sc * step;
      if (cand_t >= q23_lo && cand_t <= q23_hi) {
        CircleIKSample cand_s = {};
        if (circle_eval_ik(cand_t, x_mm, y_mm, z_mm, q4, pitch_rad, reach_sign, cand_s) &&
            fabsf(cand_s.g) < fabsf(best_s.g)) {
          best_t = cand_t;
          best_s = cand_s;
          improved = true;
          break;
        }
      }
    }
    if (!improved) {
      break;
    }
  }
  out = best_s;
  return true;
}

static bool solve_inverse_kinematics(
    float x_mm, float y_mm, float z_mm, float j4_roll_deg, float pitch_deg, float j6_roll_deg,
    float& out_j1_deg, float& out_j2_deg, float& out_j3_deg, float& out_j5_pitch_deg) {
  if (z_mm < MIN_TCP_Z_MM) {
    return false;
  }
  float target_z_mm = fmaxf(z_mm, SAFE_TABLE_Z_MIN_MM + 0.010f);
  if (j4_roll_deg < ACTUATOR_CFG[3].min_deg || j4_roll_deg > ACTUATOR_CFG[3].max_deg) {
    return false;
  }
  if (j6_roll_deg < ACTUATOR_CFG[5].min_deg || j6_roll_deg > ACTUATOR_CFG[5].max_deg) {
    return false;
  }

  float q4 = (j4_roll_deg - 90.0f) * DEG2RAD_F;
  float pitch_rad = pitch_deg * DEG2RAD_F;
  const float q23_lim = 150.0f * DEG2RAD_F + 1e-4f;
  const float q5_lim  =  75.0f * DEG2RAD_F + 1e-4f;
  float q23_lo = (pitch_rad - q5_lim > -q23_lim) ? (pitch_rad - q5_lim) : -q23_lim;
  float q23_hi = (pitch_rad + q5_lim <  q23_lim) ? (pitch_rad + q5_lim) :  q23_lim;
  if (q23_lo > q23_hi) {
    return false;
  }

  const float reach_signs[2] = { -1.0f, 1.0f };
  constexpr int GRID_N = 120;
  float best_score = 1e9f;
  bool found = false;

  auto consider = [&](const CircleIKSample& sol) {
    const uint8_t check_idx[4] = { 0, 1, 2, 4 };
    float j_vals[4] = {
      90.0f + sol.q1 * RAD2DEG_F,
      90.0f + sol.q2 * RAD2DEG_F,
      90.0f + sol.q3 * RAD2DEG_F,
      90.0f + sol.q5 * RAD2DEG_F
    };
    for (uint8_t k = 0; k < 4; ++k) {
      uint8_t idx = check_idx[k];
      if (j_vals[k] < ACTUATOR_CFG[idx].min_deg - 1e-3f || j_vals[k] > ACTUATOR_CFG[idx].max_deg + 1e-3f) {
        return;
      }
      j_vals[k] = constrain(j_vals[k], ACTUATOR_CFG[idx].min_deg, ACTUATOR_CFG[idx].max_deg);
    }
    float cand_pose[NUM_ACTUATORS] = {
      j_vals[0], j_vals[1], j_vals[2], j4_roll_deg, j_vals[3], j6_roll_deg, ACTUATOR_CFG[6].home_deg
    };
    if (!is_pose_above_table(cand_pose)) {
      return;
    }
    float fx = 0.0f, fy = 0.0f, fz = 0.0f;
    forward_kinematics_3d(j_vals[0], j_vals[1], j_vals[2], j4_roll_deg, j_vals[3], fx, fy, fz);
    float err_sq = (x_mm - fx) * (x_mm - fx) + (y_mm - fy) * (y_mm - fy) + (target_z_mm - fz) * (target_z_mm - fz);
    if (err_sq < IK_POS_TOL_SQ_MM2) {
      float score = (j_vals[0] - 90.0f) * (j_vals[0] - 90.0f) +
                    (j_vals[1] - 90.0f) * (j_vals[1] - 90.0f) +
                    (j_vals[2] - 90.0f) * (j_vals[2] - 90.0f) +
                    (j_vals[3] - 90.0f) * (j_vals[3] - 90.0f);
      if (score < best_score) {
        best_score = score;
        out_j1_deg = j_vals[0];
        out_j2_deg = j_vals[1];
        out_j3_deg = j_vals[2];
        out_j5_pitch_deg = j_vals[3];
        found = true;
      }
    }
  };

  for (float rs : reach_signs) {
    float t_prev = 0.0f, t_curr = q23_lo;
    CircleIKSample s_prev = {}, s_curr = {};
    bool v_prev = false;
    bool v_curr = circle_eval_ik(t_curr, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, s_curr);

    for (int i = 0; i <= GRID_N; ++i) {
      float t_next = (i < GRID_N) ? (q23_lo + (q23_hi - q23_lo) * static_cast<float>(i + 1) / static_cast<float>(GRID_N)) : t_curr;
      CircleIKSample s_next = {};
      bool v_next = (i < GRID_N) && circle_eval_ik(t_next, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, s_next);

      if (v_curr && fabsf(s_curr.g) < 1e-4f) {
        consider(s_curr);
      }

      if (i < GRID_N) {
        if (v_curr && v_next) {
          if ((s_curr.g <= 0.0f && s_next.g >= 0.0f) || (s_curr.g >= 0.0f && s_next.g <= 0.0f)) {
            CircleIKSample root = {};
            if (bisect_ik_sign_root(t_curr, s_curr.g, t_next, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, root)) {
              consider(root);
            }
          }
        } else if (v_curr != v_next) {
          float t_val = v_curr ? t_curr : t_next;
          float t_inv = v_curr ? t_next : t_curr;
          CircleIKSample s_val = v_curr ? s_curr : s_next;
          float t_edge = bisect_ik_domain_edge(t_val, t_inv, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs);
          CircleIKSample s_edge = {};
          if (circle_eval_ik(t_edge, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, s_edge)) {
            if ((s_val.g <= 0.0f && s_edge.g >= 0.0f) || (s_val.g >= 0.0f && s_edge.g <= 0.0f)) {
              CircleIKSample root = {};
              if (bisect_ik_sign_root(t_val, s_val.g, t_edge, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, root)) {
                consider(root);
              }
            }
          }
          CircleIKSample min_s = {};
          if (minimize_ik_abs_residual(t_val, t_edge, q23_lo, q23_hi, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, min_s)) {
            consider(min_s);
          }
        }
      }

      if (v_curr) {
        bool min_prev = !v_prev || fabsf(s_curr.g) <= fabsf(s_prev.g);
        bool min_next = !v_next || fabsf(s_curr.g) <= fabsf(s_next.g);
        if (min_prev && min_next) {
          float t_left = v_prev ? t_prev : t_curr;
          float t_right = v_next ? t_next : t_curr;
          CircleIKSample min_s = {};
          if (minimize_ik_abs_residual(t_left, t_right, q23_lo, q23_hi, x_mm, y_mm, target_z_mm, q4, pitch_rad, rs, min_s)) {
            consider(min_s);
          }
        }
      }

      t_prev = t_curr;
      s_prev = s_curr;
      v_prev = v_curr;
      t_curr = t_next;
      s_curr = s_next;
      v_curr = v_next;
    }
  }
  return found;
}

// ============================================================================
// 6. DIREKTE HARDWARE-PWM SKRIVNING (< 2 us REGISTER-OPDATERING) + PCA9685 AUTO-FALLBACK
// ============================================================================
// angle_to_pulse_us(), pulse_to_ledc_duty() og pulse_to_pca_tick() er defineret i sektion 2
static inline void attachServoPwm(uint8_t ch, uint8_t pin) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  (void)ch;
  ledcAttach(pin, 50, 16);
#else
  ledcSetup(ch, 50, 16);
  ledcAttachPin(pin, ch);
#endif
}

static inline void writeServoPwm(uint8_t ch, uint8_t pin, uint32_t duty) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  (void)ch;
  ledcWrite(pin, duty);
#else
  (void)pin;
  ledcWrite(ch, duty);
#endif
}

#if ENABLE_PCA9685_FALLBACK
static int16_t g_last_pca_tick[NUM_ACTUATORS] = { -1, -1, -1, -1, -1, -1, -1 };
static bool    g_pca_all_off = false;
#endif

static void inhibit_pwm_immediately() {
  portENTER_CRITICAL(&g_hw_out_mux);
  g_output_inhibit = true;
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    writeServoPwm(i, SERVO_PWM_GPIO[i], 0);
  }
  portEXIT_CRITICAL(&g_hw_out_mux);
}

// Skals KUN kaldes mens g_state_mux holdes (fast lock-hierarki: g_state_mux -> g_hw_out_mux)
static void latch_estop_locked() {
  g_robot_state   = STATE_ESTOP;
  g_homing_active = false;
  ++g_state_epoch;
  ++g_safety_gen;
  inhibit_pwm_immediately();
}

static bool disable_actuators_hardware(bool require_inhibit = false) {
  // Frakobl PWM-impulser øjeblikkeligt (< 2 us) + PCA9685 sluk uden for spinlock (genprøves ved I2C-fejl).
  // Når require_inhibit=true, afbrydes slukningen straks hvis Core 0 netop har frigivet g_output_inhibit.
  bool aborted_by_clear = false;
  portENTER_CRITICAL(&g_hw_out_mux);
  if (require_inhibit && !g_output_inhibit) {
    aborted_by_clear = true;
  } else {
    g_output_inhibit = true;
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      writeServoPwm(i, SERVO_PWM_GPIO[i], 0);
    }
  }
  portEXIT_CRITICAL(&g_hw_out_mux);
  if (aborted_by_clear) {
    return false;
  }
#if ENABLE_PCA9685_FALLBACK
  if (g_pca9685_present && !g_pca_all_off) {
    bool all_off_ok = true;
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      if (require_inhibit) {
        portENTER_CRITICAL(&g_hw_out_mux);
        aborted_by_clear = !g_output_inhibit;
        portEXIT_CRITICAL(&g_hw_out_mux);
        if (aborted_by_clear) {
          all_off_ok = false;
          break;
        }
      }
      uint8_t rc_a = pca9685.setPWM(PCA_CH_AAMS[i], 0, 4096);
      uint8_t rc_b = pca9685.setPWM(PCA_CH_ALT[i], 0, 4096);
      g_last_pca_tick[i] = -1;
      if (rc_a != 0 || rc_b != 0) {
        all_off_ok = false;
      }
    }
    g_pca_all_off = all_off_ok;
    if (aborted_by_clear) {
      return false;
    }
  }
#endif
  if (require_inhibit) {
    portENTER_CRITICAL(&g_hw_out_mux);
    aborted_by_clear = !g_output_inhibit;
    portEXIT_CRITICAL(&g_hw_out_mux);
    if (aborted_by_clear) {
      return false;
    }
  }
  return true;
}

static void write_actuators_hardware(const float angles_deg[NUM_ACTUATORS]) {
  uint16_t pulses[NUM_ACTUATORS];
  uint32_t duties[NUM_ACTUATORS];
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    pulses[i] = angle_to_pulse_us(i, angles_deg[i]);
    // 16-bit timer @ 50 Hz (20.000 us periode): duty = (pulse_us * 65536) / 20000
    duties[i] = pulse_to_ledc_duty(pulses[i]);
  }

  bool inhibited = false;
  portENTER_CRITICAL(&g_hw_out_mux);
  if (g_output_inhibit) {
    inhibited = true;
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      writeServoPwm(i, SERVO_PWM_GPIO[i], 0);
    }
  } else {
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      writeServoPwm(i, SERVO_PWM_GPIO[i], duties[i]);
    }
  }
  portEXIT_CRITICAL(&g_hw_out_mux);
  if (inhibited) {
    disable_actuators_hardware(true);
    return;
  }

#if ENABLE_PCA9685_FALLBACK
  if (g_pca9685_present) {
    bool aborted_by_inhibit = false;
    g_pca_all_off = false;
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      if (g_output_inhibit) {
        aborted_by_inhibit = true;
        break;
      }
      // 12-bit (4096 ticks) @ 50 Hz (20.000 us): off_tick = round(pulse_us * 4096 / 20000)
      int16_t off_tick = pulse_to_pca_tick(pulses[i]);
      if (off_tick != g_last_pca_tick[i]) {
        uint8_t rc_a = pca9685.setPWM(PCA_CH_AAMS[i], 0, static_cast<uint16_t>(off_tick));
        uint8_t rc_b = pca9685.setPWM(PCA_CH_ALT[i], 0, static_cast<uint16_t>(off_tick));
        if (rc_a == 0 && rc_b == 0) {
          g_last_pca_tick[i] = off_tick;
        } else {
          g_last_pca_tick[i] = -1;
        }
      }
    }
    if (aborted_by_inhibit) {
      disable_actuators_hardware(true);
    }
  }
#endif
}

// ============================================================================
// 7. CORE 1: DEDIKERET 200 Hz HARD REAL-TIME MOTION CONTROL TASK
// ============================================================================
static void MotionControlTask(void* pvParameters) {
  TickType_t last_wake_tick = xTaskGetTickCount();
  const TickType_t period_ticks = pdMS_TO_TICKS(5); // 5.000 ms = 200 Hz
  uint32_t prev_loop_us = micros();

  // EMA-filtre til Mimic Controllerens 4x B10K potentiometre + anker-snapshot til AUTO->MANUAL_OVERRIDE
  float   adc_ema[4]            = { 2048.0f, 2048.0f, 2048.0f, 2048.0f };
  float   adc_anchor[4]         = { 2048.0f, 2048.0f, 2048.0f, 2048.0f };
  uint8_t override_tick_cnt[4]  = { 0, 0, 0, 0 };
  bool    prev_btn_state        = HIGH;
  bool    gripper_closed        = true;
  uint32_t last_btn_debounce_ms = 0;
  uint32_t btn_low_since_ms     = 0;
  bool     btn_hold_reset_fired = false;
  uint16_t hwm_div              = 0;

  // Lokal Mimic-cache så uændrede potmetre (< 0.02°) springer fuld path-søgning over
  bool  has_mimic_cache      = false;
  float cached_mimic_raw[3]  = { 0.0f, 0.0f, 0.0f };
  float cached_mimic_safe[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
  bool  cached_mimic_oob     = false;

  // Initialisér EMA og anker med faktiske ADC-målinger ved opstart
  for (uint8_t i = 0; i < 4; ++i) {
    float init_val = static_cast<float>(analogRead(MIMIC_ADC_GPIO[i]));
    adc_ema[i]    = init_val;
    adc_anchor[i] = init_val;
  }

  for (;;) {
    vTaskDelayUntil(&last_wake_tick, period_ticks);

    uint32_t tick_start_us = micros();
    uint32_t dt_us  = tick_start_us - prev_loop_us;
    prev_loop_us    = tick_start_us;
    int32_t jitter  = static_cast<int32_t>(dt_us) - static_cast<int32_t>(CONTROL_PERIOD_US);
    uint16_t abs_jitter_us = static_cast<uint16_t>(abs(jitter));

    // Læs Mimic Controller ADC1 (GPIO 32-35), trykknap (GPIO 25) & NC Nødstop (GPIO 26)
    bool estop_nc_high = (digitalRead(PIN_ESTOP_NC) == HIGH);
    if (!estop_nc_high) {
      g_hw_estop_armed = true; // Auto-armerer når en fysisk NC-kontakt / GND-jumper er sluttet
    }
    for (uint8_t i = 0; i < 4; ++i) {
      int raw = analogRead(MIMIC_ADC_GPIO[i]);
      adc_ema[i] = 0.15f * static_cast<float>(raw) + 0.85f * adc_ema[i];
    }
    bool btn_state = digitalRead(MIMIC_BTN_GPIO);
    bool btn_pressed_edge = (btn_state == LOW && prev_btn_state == HIGH && (millis() - last_btn_debounce_ms > 180));
    if (btn_pressed_edge) {
      last_btn_debounce_ms = millis();
    }

    portENTER_CRITICAL(&g_state_mux);
    g_loop_jitter_us = abs_jitter_us;
    uint32_t watchdog_now_us = micros();
    int32_t cmd_age_us = static_cast<int32_t>(watchdog_now_us - g_last_cmd_us);

    if (btn_pressed_edge && g_robot_state != STATE_ESTOP) {
      gripper_closed = !gripper_closed;
    } else if (g_robot_state == STATE_ESTOP) {
      btn_pressed_edge = false;
    }

    // Hardware NC E-STOP (GPIO 26) har absolut prioritet over software og Mimic-arm
    if (g_hw_estop_armed && estop_nc_high) {
      latch_estop_locked();
      btn_low_since_ms     = 0;
      btn_hold_reset_fired = false;
    } else if (g_robot_state == STATE_ESTOP && !estop_nc_high) {
      // SAFE_01: Kræv et NYT tryk-og-hold på knappen EFTER NC-kredsen er sluttet (forudgående hold ignoreres)
      if (btn_state == LOW && prev_btn_state == HIGH) {
        btn_low_since_ms     = millis();
        btn_hold_reset_fired = false;
      } else if (btn_state == HIGH) {
        btn_low_since_ms     = 0;
        btn_hold_reset_fired = false;
      } else if (!btn_hold_reset_fired && btn_low_since_ms != 0 &&
                 (millis() - btn_low_since_ms >= 2000UL)) {
        g_robot_state        = STATE_MIMIC_LOCAL;
        g_homing_active      = false;
        g_error_flags        = ERR_NONE;
        g_override_joint     = -1;
        g_reanchor_request   = true;
        btn_hold_reset_fired = true;
        ++g_state_epoch;
        ++g_safety_gen;
        portENTER_CRITICAL(&g_hw_out_mux);
        g_output_inhibit = false;
        portEXIT_CRITICAL(&g_hw_out_mux);
      }
    } else {
      btn_low_since_ms     = 0;
      btn_hold_reset_fired = false;
    }
    prev_btn_state = btn_state;

    // Lås nyt ADC-anker når vi går ind i STATE_SERIAL_RT
    if (g_reanchor_request) {
      for (uint8_t i = 0; i < 4; ++i) {
        adc_anchor[i]        = adc_ema[i];
        override_tick_cnt[i] = 0;
      }
      g_reanchor_request = false;
    }

    // Automatisk AUTO -> MANUAL_OVERRIDE ("Træk-i-hovedet" detektor):
    // Hvis robotten er i STATE_SERIAL_RT eller STATE_HOLD_TIMEOUT og en operatør
    // drejer et Mimic-potmeter ud over MIMIC_OVERRIDE_DEADBAND_ADC (50 counts ~ 3.6°)
    // i >= 3 sammenhængende ticks (15 ms), eller trykker på Mimic-griberknappen,
    // skiftes øjeblikkeligt og bumpless til STATE_MANUAL_OVERRIDE.
    if (g_robot_state == STATE_SERIAL_RT || g_robot_state == STATE_HOLD_TIMEOUT) {
      if (btn_pressed_edge) {
        g_robot_state    = STATE_MANUAL_OVERRIDE;
        g_homing_active  = false;
        g_override_joint = 6; // G1 griberknap udløste override
        ++g_state_epoch;
        ++g_safety_gen;
      } else {
        for (uint8_t i = 0; i < 4; ++i) {
          if (fabsf(adc_ema[i] - adc_anchor[i]) > MIMIC_OVERRIDE_DEADBAND_ADC) {
            if (++override_tick_cnt[i] >= MIMIC_OVERRIDE_TICKS) {
              g_robot_state    = STATE_MANUAL_OVERRIDE;
              g_homing_active  = false;
              g_override_joint = static_cast<int8_t>(POT_TO_ACTUATOR_IDX[i]); // J1, J2, J3 eller J4 udløste override
              ++g_state_epoch;
              ++g_safety_gen;
              break;
            }
          } else {
            override_tick_cnt[i] = 0;
          }
        }
      }
    }

    // Deadman Watchdog i STATE_SERIAL_RT (50 ms timeout, signed sammenligning undgår wrap-around)
    if (g_robot_state == STATE_SERIAL_RT && cmd_age_us > static_cast<int32_t>(WATCHDOG_TIMEOUT_US)) {
      g_robot_state   = STATE_HOLD_TIMEOUT;
      g_homing_active = false;
      g_error_flags  |= ERR_WATCHDOG_TIMEOUT;
      ++g_state_epoch;
      ++g_safety_gen;
    }

    if (g_robot_state == STATE_ESTOP || g_robot_state == STATE_HOLD_TIMEOUT) {
      g_homing_active = false;
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        g_target_deg[i] = g_current_deg[i]; // Hold aktuel position sikkert
      }
    }

    // Tag hurtigt snapshot under spinlock så FK/IK/C^2-certificering kører helt uden for g_state_mux
    RobotState state_snapshot = g_robot_state;
    bool       homing_snapshot = g_homing_active;
    uint32_t   epoch_snapshot  = g_state_epoch;
    float      cur_snapshot[NUM_ACTUATORS];
    float      tgt_snapshot[NUM_ACTUATORS];
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      cur_snapshot[i] = g_current_deg[i];
      tgt_snapshot[i] = g_target_deg[i];
    }
    portEXIT_CRITICAL(&g_state_mux);

    // Beregn Mimic-target, sikker multi-hop homing og 5 ms slew uden for spinlock
    float effective_tgt[NUM_ACTUATORS];
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      effective_tgt[i] = tgt_snapshot[i];
    }
    bool update_tgt    = false;
    bool update_homing = false;
    bool new_homing    = homing_snapshot;
    bool clear_oob     = false;
    bool set_oob       = false;

    if (state_snapshot == STATE_MIMIC_LOCAL || state_snapshot == STATE_MANUAL_OVERRIDE) {
      float mimic_deg[NUM_ACTUATORS];
      mimic_deg[4] = ACTUATOR_CFG[4].home_deg; // J5_WristPitch neutral 90°
      for (uint8_t i = 0; i < 4; ++i) {
        uint8_t act_idx = POT_TO_ACTUATOR_IDX[i];
        float norm = constrain(adc_ema[i] / 4095.0f, 0.0f, 1.0f);
        mimic_deg[act_idx] = ACTUATOR_CFG[act_idx].min_deg +
                             norm * (ACTUATOR_CFG[act_idx].max_deg - ACTUATOR_CFG[act_idx].min_deg);
      }
      mimic_deg[6] = gripper_closed ? ACTUATOR_CFG[6].min_deg : ACTUATOR_CFG[6].max_deg;
      mimic_deg[5] = ACTUATOR_CFG[5].home_deg; // J6_ToolRoll neutral 90°

      effective_tgt[0] = mimic_deg[0];
      effective_tgt[4] = mimic_deg[4];
      effective_tgt[5] = mimic_deg[5];
      effective_tgt[6] = mimic_deg[6];
      update_tgt = true;

      bool cache_hit = has_mimic_cache;
      if (cache_hit) {
        for (uint8_t j = 1; j <= 3; ++j) {
          if (fabsf(mimic_deg[j] - cached_mimic_raw[j - 1]) >= 0.02f) {
            cache_hit = false;
            break;
          }
        }
      }

      if (cache_hit) {
        for (uint8_t j = 1; j <= 4; ++j) {
          effective_tgt[j] = cached_mimic_safe[j - 1];
        }
        if (cached_mimic_oob) {
          set_oob = true;
        } else {
          clear_oob = true;
        }
      } else {
        if (is_slew_path_above_table(cur_snapshot, mimic_deg)) {
          for (uint8_t j = 1; j <= 4; ++j) {
            effective_tgt[j] = mimic_deg[j];
          }
          clear_oob        = true;
          cached_mimic_oob = false;
        } else {
          float lo = 0.0f;
          float hi = 1.0f;
          float cand[NUM_ACTUATORS];
          cand[0] = mimic_deg[0];
          cand[5] = mimic_deg[5];
          cand[6] = mimic_deg[6];
          for (uint8_t iter = 0; iter < 12; ++iter) {
            float mid = 0.5f * (lo + hi);
            for (uint8_t j = 1; j <= 4; ++j) {
              cand[j] = cur_snapshot[j] + mid * (mimic_deg[j] - cur_snapshot[j]);
            }
            if (is_slew_path_above_table(cur_snapshot, cand)) {
              lo = mid;
            } else {
              hi = mid;
            }
          }
          for (uint8_t j = 1; j <= 4; ++j) {
            effective_tgt[j] = cur_snapshot[j] + lo * (mimic_deg[j] - cur_snapshot[j]);
          }
          set_oob          = true;
          cached_mimic_oob = true;
        }
        for (uint8_t j = 1; j <= 3; ++j) {
          cached_mimic_raw[j - 1] = mimic_deg[j];
        }
        for (uint8_t j = 1; j <= 4; ++j) {
          cached_mimic_safe[j - 1] = effective_tgt[j];
        }
        has_mimic_cache = true;
      }
    } else {
      has_mimic_cache = false;
      if (state_snapshot == STATE_SERIAL_RT && homing_snapshot) {
        bool at_waypoint = true;
        for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
          if (fabsf(tgt_snapshot[i] - cur_snapshot[i]) > 0.05f) {
            at_waypoint = false;
            break;
          }
        }
        if (at_waypoint) {
          bool reached_final_home = false;
          if (select_safe_homing_waypoint(cur_snapshot, effective_tgt, reached_final_home)) {
            update_tgt    = true;
            update_homing = true;
            new_homing    = !reached_final_home;
          } else {
            update_homing = true;
            new_homing    = false;
            set_oob       = true;
          }
        }
      }
    }

    // Bumpless Transfer & Konstant-hastigheds Slew-Rate Limiter (5 ms tick)
    float dt_sec = 0.005f;
    float cmd_out[NUM_ACTUATORS];
    float next_cur[NUM_ACTUATORS];
    bool  step_ok = true;
    if (state_snapshot == STATE_ESTOP || state_snapshot == STATE_HOLD_TIMEOUT) {
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        next_cur[i] = cur_snapshot[i];
      }
    } else {
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        float max_step = ACTUATOR_CFG[i].max_deg_per_sec * dt_sec;
        float diff = effective_tgt[i] - cur_snapshot[i];
        if (fabsf(diff) > max_step) {
          next_cur[i] = cur_snapshot[i] + ((diff > 0.0f) ? max_step : -max_step);
        } else {
          next_cur[i] = effective_tgt[i];
        }
      }
      step_ok = is_slew_path_above_table(cur_snapshot, next_cur);
      if (!step_ok) {
        has_mimic_cache = false;
        for (uint8_t j = 1; j <= 4; ++j) {
          next_cur[j]      = cur_snapshot[j];
          effective_tgt[j] = cur_snapshot[j];
        }
        update_tgt = true;
        set_oob    = true;
        clear_oob  = false;
      }
    }

    bool pose_moved = false;
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      if (fabsf(next_cur[i] - cur_snapshot[i]) > 1e-6f) {
        pose_moved = true;
        break;
      }
    }

    portENTER_CRITICAL(&g_state_mux);
    if (g_robot_state == STATE_ESTOP) {
      state_snapshot = STATE_ESTOP;
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        cmd_out[i] = g_current_deg[i];
      }
    } else if (g_state_epoch == epoch_snapshot && g_robot_state == state_snapshot) {
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        g_current_deg[i] = next_cur[i];
        cmd_out[i]       = next_cur[i];
      }
      if (pose_moved) {
        ++g_pose_gen;
      }
      if (update_tgt) {
        for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
          g_target_deg[i] = effective_tgt[i];
        }
      }
      if (update_homing) {
        g_homing_active = new_homing;
      }
      if (clear_oob) {
        g_error_flags &= ~ERR_IK_OUT_OF_REACH;
      }
      if (set_oob) {
        g_error_flags |= ERR_IK_OUT_OF_REACH;
      }
    } else {
      state_snapshot = g_robot_state;
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        cmd_out[i] = g_current_deg[i];
      }
    }
    portEXIT_CRITICAL(&g_state_mux);

    // Core 1 ejer PCA9685 I2C-opdateringer; require_inhibit=true forhindrer forældet STATE_ESTOP efter Core 0 CMD_HOME
    if (state_snapshot == STATE_ESTOP && g_output_inhibit) {
      if (!disable_actuators_hardware(true)) {
        write_actuators_hardware(cmd_out);
      }
    } else {
      write_actuators_hardware(cmd_out);
    }

    uint32_t exec_us = micros() - tick_start_us;
    uint32_t stack_hwm = ((hwm_div++ % 200U) == 0U)
                             ? static_cast<uint32_t>(uxTaskGetStackHighWaterMark(nullptr))
                             : g_stack_hwm_words;
    portENTER_CRITICAL(&g_state_mux);
    if (exec_us > g_max_exec_us) {
      g_max_exec_us = exec_us;
    }
    g_stack_hwm_words = stack_hwm;
    portEXIT_CRITICAL(&g_state_mux);
  }
}

// ============================================================================
// 8. CORE 0: SERIAL PROTOCOL TASK (921600 BAUD BINÆR CRC16 + JSON TELEMETRI)
// ============================================================================
static const char* state_to_str(RobotState s) {
  switch (s) {
    case STATE_IDLE:            return "IDLE";
    case STATE_SERIAL_RT:       return "AUTO_SERIAL_RT";
    case STATE_MIMIC_LOCAL:     return "MIMIC_LOCAL";
    case STATE_MANUAL_OVERRIDE: return "MANUAL_OVERRIDE";
    case STATE_HOLD_TIMEOUT:    return "HOLD_TIMEOUT";
    case STATE_ESTOP:           return "ESTOP";
    default:                    return "UNKNOWN";
  }
}

static void send_json_status() {
  RobotState st;
  uint8_t err;
  int8_t ov_joint;
  uint16_t jitter;
  uint32_t max_exec_us;
  uint32_t stack_hwm_words;
  float ang[NUM_ACTUATORS];

  portENTER_CRITICAL(&g_state_mux);
  st              = g_robot_state;
  err             = g_error_flags;
  ov_joint        = g_override_joint;
  jitter          = g_loop_jitter_us;
  max_exec_us     = g_max_exec_us;
  stack_hwm_words = g_stack_hwm_words;
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    ang[i] = g_current_deg[i];
  }
  portEXIT_CRITICAL(&g_state_mux);

  Serial.printf(
      "{\"rev\":\"I\",\"state\":\"%s\",\"override_joint\":%d,\"err\":%u,\"jitter_us\":%u,"
      "\"max_exec_us\":%lu,\"stack_hwm_words\":%lu,"
      "\"angles_deg\":[%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f]}\r\n",
      state_to_str(st), static_cast<int>(ov_joint), static_cast<unsigned>(err),
      static_cast<unsigned>(jitter), static_cast<unsigned long>(max_exec_us),
      static_cast<unsigned long>(stack_hwm_words),
      ang[0], ang[1], ang[2], ang[3], ang[4], ang[5], ang[6]);
}

static void send_telemetry_ack() {
  TelemetryAckFrame16B ack;
  ack.sof[0] = 0x55;
  ack.sof[1] = 0xAA;

  portENTER_CRITICAL(&g_state_mux);
  ack.seq_echo = g_last_seq;
  ack.state_err = (static_cast<uint8_t>(g_robot_state & 0x0F) << 4) | (g_error_flags & 0x0F);
  for (uint8_t i = 0; i < 4; ++i) {
    ack.angles_x100[i] = static_cast<int16_t>(roundf(g_current_deg[POT_TO_ACTUATOR_IDX[i]] * 100.0f));
  }
  // Upper 4 bits af loop_jitter_us bærer (override_joint + 1) & 0x0F (0 = ingen override, 1..7 = J1..G1),
  // mens lower 12 bits bærer realtids loop-jitter i us (0..4095 us).
  uint16_t ov_code = static_cast<uint16_t>((g_override_joint + 1) & 0x0F);
  uint16_t jit_12b = (g_loop_jitter_us > 0x0FFF) ? 0x0FFF : g_loop_jitter_us;
  ack.loop_jitter_us = (ov_code << 12) | jit_12b;
  portEXIT_CRITICAL(&g_state_mux);

  ack.crc16 = calc_crc16_ccitt(reinterpret_cast<const uint8_t*>(&ack), 14);
  Serial.write(reinterpret_cast<const uint8_t*>(&ack), sizeof(ack));
}

static bool process_command_frame(const CommandFrame20B& frame) {
  uint16_t expected_crc = calc_crc16_ccitt(reinterpret_cast<const uint8_t*>(&frame), 18);
  if (expected_crc != frame.crc16) {
    portENTER_CRITICAL(&g_state_mux);
    g_error_flags |= ERR_CRC_MISMATCH;
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return false;
  }

  const bool is_valid_cmd =
      (frame.mode_cmd == CMD_JOINT_DEG_X100 ||
       frame.mode_cmd == CMD_CARTESIAN_MM_X10 ||
       frame.mode_cmd == CMD_SWITCH_MIMIC ||
       frame.mode_cmd == CMD_HOME ||
       frame.mode_cmd == CMD_RESUME_AUTO ||
       frame.mode_cmd == CMD_WRIST6_DEG_X100 ||
       frame.mode_cmd == CMD_PWM_US ||
       frame.mode_cmd == CMD_KEEPALIVE ||
       frame.mode_cmd == CMD_ESTOP);

  bool hw_estop_open = g_hw_estop_armed && (digitalRead(PIN_ESTOP_NC) == HIGH);

  portENTER_CRITICAL(&g_state_mux);
  uint32_t now_us = micros();

  // Firmwarebaseret NC-stop PRIORITET 1 (ikke ISO 13849-1 hardware fail-safe; før duplikat-seq og MANUAL_OVERRIDE): CMD_ESTOP (0xFF) eller ukendt/korrupt opcode
  if (frame.mode_cmd == CMD_ESTOP || !is_valid_cmd) {
    g_error_flags &= ~ERR_CRC_MISMATCH;
    g_last_seq = frame.seq;
    g_has_received_cmd = true;
    latch_estop_locked();
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }

  // Fysisk NC nødstopskreds brudt -> øjeblikkelig E-STOP (uanset seq)
  if (hw_estop_open) {
    g_error_flags &= ~ERR_CRC_MISMATCH;
    g_last_seq = frame.seq;
    g_has_received_cmd = true;
    latch_estop_locked();
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }

  // Afvis duplikerede/replayede sekvensnumre uden at opdatere watchdog
  bool is_duplicate_seq = g_has_received_cmd && (frame.seq == g_last_seq);
  if (is_duplicate_seq) {
    g_error_flags |= ERR_SEQ_GAP;
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }

  uint8_t expected_seq = static_cast<uint8_t>(g_last_seq + 1);
  if (g_has_received_cmd && frame.seq != expected_seq) {
    g_error_flags |= ERR_SEQ_GAP;
  } else {
    g_error_flags &= ~ERR_SEQ_GAP;
  }
  g_error_flags &= ~ERR_CRC_MISMATCH;
  g_last_seq = frame.seq;
  g_has_received_cmd = true;

  // Latched E-STOP: Kan KUN frigives når NC er sluttet og med CMD_HOME (0x04).
  if (g_robot_state == STATE_ESTOP && frame.mode_cmd != CMD_HOME) {
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }

  // Latched MANUAL_OVERRIDE ("Træk-i-hovedet"): Ignorerer AUTO-frames indtil CMD_RESUME_AUTO / CMD_HOME / CMD_SWITCH_MIMIC
  if (g_robot_state == STATE_MANUAL_OVERRIDE &&
      frame.mode_cmd != CMD_RESUME_AUTO &&
      frame.mode_cmd != CMD_HOME &&
      frame.mode_cmd != CMD_SWITCH_MIMIC) {
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }

  // Hurtige tilstandsskift uden behov for tung kinematik
  if (frame.mode_cmd == CMD_SWITCH_MIMIC) {
    g_robot_state    = STATE_MIMIC_LOCAL;
    g_homing_active  = false;
    g_override_joint = -1;
    g_error_flags   &= ~ERR_WATCHDOG_TIMEOUT;
    ++g_state_epoch;
    ++g_safety_gen;
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }
  if (frame.mode_cmd == CMD_RESUME_AUTO) {
    g_robot_state      = STATE_SERIAL_RT;
    g_homing_active    = false;
    g_override_joint   = -1;
    g_reanchor_request = true;
    g_error_flags     &= ~(ERR_WATCHDOG_TIMEOUT | ERR_IK_OUT_OF_REACH);
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      g_target_deg[i] = g_current_deg[i]; // Bumpless hold indtil næste target ankommer
    }
    g_last_cmd_us = now_us;
    ++g_state_epoch;
    ++g_safety_gen;
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }
  if (frame.mode_cmd == CMD_KEEPALIVE) {
    if (g_robot_state == STATE_SERIAL_RT) {
      g_last_cmd_us  = now_us;
      g_error_flags &= ~ERR_WATCHDOG_TIMEOUT;
    }
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }
  if (frame.mode_cmd == CMD_HOME && g_robot_state == STATE_SERIAL_RT && g_homing_active) {
    // Bevar igangværende multi-hop homing ved gentagne CMD_HOME-telegrammer
    portENTER_CRITICAL(&g_hw_out_mux);
    g_output_inhibit = false;
    portEXIT_CRITICAL(&g_hw_out_mux);
    g_last_cmd_us  = now_us;
    g_error_flags &= ~(ERR_WATCHDOG_TIMEOUT | ERR_IK_OUT_OF_REACH);
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }
  // Snapshot sikkerheds-/tilstandsgeneration ved indgangen; må aldrig krydses under retries (heller ikke CMD_HOME)
  const uint32_t entry_safety_gen  = g_safety_gen;
  const uint32_t entry_state_epoch = g_state_epoch;
  portEXIT_CRITICAL(&g_state_mux);

  // Begrænset 3-forsøgs snapshot/certificer/commit-sløjfe så Core 1 pose-opdateringer kan genberegnes sikkert
  for (uint8_t attempt = 0; attempt < 3; ++attempt) {
    hw_estop_open = g_hw_estop_armed && (digitalRead(PIN_ESTOP_NC) == HIGH);

    portENTER_CRITICAL(&g_state_mux);
    if (hw_estop_open) {
      latch_estop_locked();
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }
    if (g_safety_gen != entry_safety_gen || g_state_epoch != entry_state_epoch) {
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }
    if (g_robot_state == STATE_ESTOP && frame.mode_cmd != CMD_HOME) {
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }
    if (g_robot_state == STATE_MANUAL_OVERRIDE && frame.mode_cmd != CMD_HOME) {
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }
    if (frame.mode_cmd == CMD_HOME && g_robot_state == STATE_SERIAL_RT && g_homing_active) {
      portENTER_CRITICAL(&g_hw_out_mux);
      g_output_inhibit = false;
      portEXIT_CRITICAL(&g_hw_out_mux);
      g_last_cmd_us  = micros();
      g_error_flags &= ~(ERR_WATCHDOG_TIMEOUT | ERR_IK_OUT_OF_REACH);
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }

    uint32_t snap_pose_gen    = g_pose_gen;
    float cur_snapshot[NUM_ACTUATORS];
    float tgt_snapshot[NUM_ACTUATORS];
    for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
      cur_snapshot[i] = g_current_deg[i];
      tgt_snapshot[i] = g_target_deg[i];
    }
    portEXIT_CRITICAL(&g_state_mux);

    float next_deg[NUM_ACTUATORS];
    bool  math_ok = false;
    bool  reached_final_home = false;

    switch (frame.mode_cmd) {
      case CMD_JOINT_DEG_X100: {
        for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
          float deg = static_cast<float>(frame.payload[i]) * 0.01f;
          next_deg[i] = constrain(deg, ACTUATOR_CFG[i].min_deg, ACTUATOR_CFG[i].max_deg);
        }
        math_ok = is_slew_path_above_table(cur_snapshot, next_deg);
        break;
      }
      case CMD_WRIST6_DEG_X100: {
        for (uint8_t i = 0; i < 3; ++i) {
          next_deg[i] = tgt_snapshot[i];
        }
        next_deg[3] = constrain(static_cast<float>(frame.payload[0]) * 0.01f, ACTUATOR_CFG[3].min_deg, ACTUATOR_CFG[3].max_deg);
        next_deg[4] = constrain(static_cast<float>(frame.payload[1]) * 0.01f, ACTUATOR_CFG[4].min_deg, ACTUATOR_CFG[4].max_deg);
        next_deg[5] = constrain(static_cast<float>(frame.payload[2]) * 0.01f, ACTUATOR_CFG[5].min_deg, ACTUATOR_CFG[5].max_deg);
        next_deg[6] = constrain(static_cast<float>(frame.payload[3]) * 0.01f, ACTUATOR_CFG[6].min_deg, ACTUATOR_CFG[6].max_deg);
        math_ok = is_slew_path_above_table(cur_snapshot, next_deg);
        break;
      }
      case CMD_CARTESIAN_MM_X10: {
        float x_mm        = static_cast<float>(frame.payload[0]) * 0.1f;
        float y_mm        = static_cast<float>(frame.payload[1]) * 0.1f;
        float z_mm        = static_cast<float>(frame.payload[2]) * 0.1f;
        float j4_roll_deg = static_cast<float>(frame.payload[3]) * 0.01f;
        float pitch_deg   = static_cast<float>(frame.payload[4]) * 0.01f;
        float j6_roll_deg = static_cast<float>(frame.payload[5]) * 0.01f;
        float grip_deg    = static_cast<float>(frame.payload[6]) * 0.01f;
        float j1 = 90.0f, j2 = 90.0f, j3 = 90.0f, j5 = 90.0f;
        if (solve_inverse_kinematics(x_mm, y_mm, z_mm, j4_roll_deg, pitch_deg, j6_roll_deg, j1, j2, j3, j5)) {
          next_deg[0] = j1;
          next_deg[1] = j2;
          next_deg[2] = j3;
          next_deg[3] = constrain(j4_roll_deg, ACTUATOR_CFG[3].min_deg, ACTUATOR_CFG[3].max_deg);
          next_deg[4] = j5;
          next_deg[5] = constrain(j6_roll_deg, ACTUATOR_CFG[5].min_deg, ACTUATOR_CFG[5].max_deg);
          next_deg[6] = constrain(grip_deg,    ACTUATOR_CFG[6].min_deg, ACTUATOR_CFG[6].max_deg);
          math_ok = is_slew_path_above_table(cur_snapshot, next_deg);
        }
        break;
      }
      case CMD_PWM_US: {
        for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
          float us = static_cast<float>(frame.payload[i]);
          float norm = (us - ACTUATOR_CFG[i].min_us) /
                       static_cast<float>(ACTUATOR_CFG[i].max_us - ACTUATOR_CFG[i].min_us);
          next_deg[i] = constrain(norm * 180.0f, ACTUATOR_CFG[i].min_deg, ACTUATOR_CFG[i].max_deg);
        }
        math_ok = is_slew_path_above_table(cur_snapshot, next_deg);
        break;
      }
      case CMD_HOME: {
        math_ok = select_safe_homing_waypoint(cur_snapshot, next_deg, reached_final_home);
        break;
      }
      default: {
        break;
      }
    }

    portENTER_CRITICAL(&g_state_mux);
    hw_estop_open = g_hw_estop_armed && (digitalRead(PIN_ESTOP_NC) == HIGH);
    if (hw_estop_open) {
      latch_estop_locked();
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }
    if (g_safety_gen != entry_safety_gen || g_state_epoch != entry_state_epoch) {
      portEXIT_CRITICAL(&g_state_mux);
      send_telemetry_ack();
      return true;
    }
    if (g_pose_gen != snap_pose_gen) {
      portEXIT_CRITICAL(&g_state_mux);
      continue;
    }

    if (frame.mode_cmd == CMD_HOME) {
      bool was_estop = (g_robot_state == STATE_ESTOP);
      if (was_estop && !math_ok) {
        g_homing_active = false;
        g_error_flags  |= ERR_IK_OUT_OF_REACH;
      } else {
        g_robot_state      = STATE_SERIAL_RT;
        g_override_joint   = -1;
        g_reanchor_request = true;
        g_error_flags     &= ~(ERR_WATCHDOG_TIMEOUT | ERR_IK_OUT_OF_REACH | ERR_CRC_MISMATCH);
        if (was_estop) {
          ++g_safety_gen;
        }
        portENTER_CRITICAL(&g_hw_out_mux);
        g_output_inhibit = false;
        portEXIT_CRITICAL(&g_hw_out_mux);
        if (math_ok) {
          for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
            g_target_deg[i] = next_deg[i];
          }
          g_homing_active = !reached_final_home;
        } else {
          for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
            g_target_deg[i] = g_current_deg[i];
          }
          g_homing_active = false;
          g_error_flags  |= ERR_IK_OUT_OF_REACH;
        }
        g_last_cmd_us = micros();
        ++g_state_epoch;
      }
    } else if (math_ok) {
      if (g_robot_state != STATE_SERIAL_RT) {
        g_reanchor_request = true;
      }
      g_robot_state   = STATE_SERIAL_RT;
      g_homing_active = false;
      g_error_flags  &= ~(ERR_IK_OUT_OF_REACH | ERR_WATCHDOG_TIMEOUT);
      for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
        g_target_deg[i] = next_deg[i];
      }
      g_last_cmd_us = micros();
      ++g_state_epoch;
    } else {
      g_error_flags |= ERR_IK_OUT_OF_REACH;
    }
    portEXIT_CRITICAL(&g_state_mux);
    send_telemetry_ack();
    return true;
  }

  // Hvis alle 3 forsøg kun blev afbrudt af Core 1 g_pose_gen uden sikkerheds-/tilstandsskift, forny watchdog
  portENTER_CRITICAL(&g_state_mux);
  if (g_safety_gen == entry_safety_gen &&
      g_state_epoch == entry_state_epoch &&
      g_robot_state == STATE_SERIAL_RT) {
    g_last_cmd_us = micros();
  }
  portEXIT_CRITICAL(&g_state_mux);
  send_telemetry_ack();
  return true;
}

static size_t resync_rx_buffer(uint8_t* rx_buf, size_t len) {
  for (size_t i = 1; i < len; ++i) {
    if (rx_buf[i] == 0xAA) {
      if (i + 1 >= len || rx_buf[i + 1] == 0x55) {
        size_t rem = len - i;
        memmove(rx_buf, rx_buf + i, rem);
        return rem;
      }
    }
  }
  return 0;
}

static void SerialProtocolTask(void* pvParameters) {
  uint8_t  rx_buf[sizeof(CommandFrame20B)];
  size_t   rx_idx = 0;
  uint32_t last_rx_byte_us = 0;

  for (;;) {
    if (rx_idx > 0 && static_cast<uint32_t>(micros() - last_rx_byte_us) > 5000UL) {
      rx_idx = 0; // Kasser ukomplet trunkeret frame efter 5 ms inter-byte timeout
    }
    while (Serial.available() > 0) {
      uint8_t b = static_cast<uint8_t>(Serial.read());
      last_rx_byte_us = micros();
      if (rx_idx == 0) {
        if (b == 0xAA) {
          rx_buf[rx_idx++] = b;
        } else if (b == '?') {
          send_json_status();
        }
      } else if (rx_idx == 1) {
        if (b == 0x55) {
          rx_buf[rx_idx++] = b;
        } else if (b == 0xAA) {
          rx_idx = 1; // Bliv på første synk-byte
        } else {
          rx_idx = 0;
        }
      } else {
        rx_buf[rx_idx++] = b;
        if (rx_idx == sizeof(CommandFrame20B)) {
          CommandFrame20B frame;
          memcpy(&frame, rx_buf, sizeof(CommandFrame20B));
          rx_idx = process_command_frame(frame) ? 0 : resync_rx_buffer(rx_buf, sizeof(CommandFrame20B));
        }
      }
    }
    vTaskDelay(pdMS_TO_TICKS(1));
  }
}

// ============================================================================
// 9. SETUP & LOOP
// ============================================================================
void setup() {
  Serial.setRxBufferSize(1024);
  Serial.begin(SERIAL_BAUD_RATE);

  pinMode(STATUS_LED_GPIO, OUTPUT);
  digitalWrite(STATUS_LED_GPIO, HIGH);
  pinMode(MIMIC_BTN_GPIO, INPUT_PULLUP);
  pinMode(PIN_ESTOP_NC, INPUT_PULLUP);
  bool boot_estop_open = (digitalRead(PIN_ESTOP_NC) == HIGH);
#if REQUIRE_HW_ESTOP_AT_BOOT
  g_hw_estop_armed = true;
#else
  g_hw_estop_armed = !boot_estop_open;
#endif
  analogReadResolution(12);

  // Initialisér direkte ESP32 16-bit Hardware-PWM @ 50 Hz på alle 7 servo-pins (J1..J6 + G1)
  for (uint8_t i = 0; i < NUM_ACTUATORS; ++i) {
    attachServoPwm(i, SERVO_PWM_GPIO[i]);
  }

#if ENABLE_PCA9685_FALLBACK
  Wire.begin(21, 22);
  Wire.setClock(400000); // 400 kHz Fast-Mode I2C
  Wire.beginTransmission(0x40);
  if (Wire.endTransmission() == 0) {
    g_pca9685_present = true;
    pca9685.begin();
    pca9685.setOscillatorFrequency(27000000);
    pca9685.setPWMFreq(50);
  }
#endif

  if (g_hw_estop_armed && boot_estop_open) {
    portENTER_CRITICAL(&g_state_mux);
    latch_estop_locked();
    portEXIT_CRITICAL(&g_state_mux);
    disable_actuators_hardware();
  } else {
    portENTER_CRITICAL(&g_hw_out_mux);
    g_output_inhibit = false;
    portEXIT_CRITICAL(&g_hw_out_mux);
    write_actuators_hardware(g_current_deg);
  }

  // Start deterministisk 200 Hz MotionControlTask på Core 1 (højeste prioritet)
  xTaskCreatePinnedToCore(
      MotionControlTask, "MotionRT_200Hz", 8192, nullptr, 24, nullptr, 1);

  // Start SerialProtocolTask på Core 0
  xTaskCreatePinnedToCore(
      SerialProtocolTask, "SerialProto_921k", 8192, nullptr, 10, nullptr, 0);
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}
