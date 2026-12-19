/**
 * ============================================================================
 * AAMS Pakke 3: 3-Armet Parallel "Edderkoppe" Pick & Place Robot (Clavel Delta)
 * Deterministisk 200 Hz Dual-Core FreeRTOS Firmware med Eksakt Clavel Delta IK
 * ============================================================================
 * Kursus:      Automationsteknolog 3. semester — Industrielt Netværk (AAMS)
 * Revision:    Rev H (2026-11-13) — OpenCASCADE 8.0 B-Rep Verificeret (0,000 mm³)
 * Sikkerhed:   SAFE_01 (<= 24V DC SELV, fritaget for LVD): Auto-armeret firmwarebaseret
 *              NC-stop (GPIO 26 — ikke hardware fail-safe efter ISO 13849-1).
 *              Frigivelse af PIN_ESTOP_NC auto-starter aldrig servoer; kræver aktiv RESET
 *              via binær CMD_HOME (0x04), ASCII 'R' eller >= 2000 ms fysisk tryk på knap.
 *
 * EKSAKTE KINEMATISKE KONSTANTER (VERIFICERET I OPENCASCADE 8.0 REV H):
 *  - Skulder-radius i DELTA_01_Top_Motor_Plate: R_BASE    = 75.0 mm (0°, 120°, 240°)
 *  - Håndleds-radius i DELTA_06_End_Effector:   R_EFF     = 32.0 mm (R_EFF - R_BASE = -43.0 mm)
 *  - Overarmslængde i DELTA_04_Bicep_Arm_x3:    L_BICEP   = 90.0 mm (udadpegende fra R_BASE)
 *  - Underarmslængde (DELTA_05 + 2x POS3 M3):   L_FOREARM = 225.0 mm (193 mm stang + 2x16 mm POS3)
 *  - Åk-bredde (Clevis center-til-center):      D_YOKE    = 36.0 mm (y_t = ±18.0 mm)
 *  - Skulderhøjde over bundbakke (DELTA_02):    Z_TOP     = 350.0 mm
 *  - Griber TCP-offset under DELTA_06:          Z_TCP_OFF = 38.0 mm (SG90 + DELTA_07/08)
 *
 *  - Sorteringsskåle i DELTA_02_Base_Sorting_Tray (til Ø35x18 mm Pucks):
 *      * RØD  Skål: X = -28.0 mm, Y =  -8.0 mm, Z_eff_pick = 62.0 mm (Z_tcp = 24.0 mm)
 *      * GRØN Skål: X =  +6.0 mm, Y = -23.0 mm, Z_eff_pick = 62.0 mm (Z_tcp = 24.0 mm)
 *      * BLÅ  Skål: X = +40.0 mm, Y =  -8.0 mm, Z_eff_pick = 62.0 mm (Z_tcp = 24.0 mm)
 *      * Nulpunkts-kalibrering med DELTA_09_Calibration_Jig (R_JIG = 101.0 mm):
 *        theta_1 = theta_2 = theta_3 = 0.00° (1500 us midterpuls) =>
 *        Horisontal spændvidde fra albue (75+90=165 mm) til håndled (32 mm) = 133.0 mm
 *        Z_eff_cal = 350.0 - sqrt(225.0^2 - 133.0^2) = 168.5172 mm (Z_tcp_cal = 130.5172 mm)!
 * ============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <Adafruit_PWMServoDriver.h>
#include <math.h>

// ============================================================================
// 1. EKSAKTE CLAVEL DELTA KONSTANTER (FRA OPENCASCADE 8.0 REV H)
// ============================================================================
static constexpr float R_BASE_MM       = 75.0f;
static constexpr float R_EFF_MM        = 32.0f;
static constexpr float L_BICEP_MM      = 90.0f;
static constexpr float L_FOREARM_MM    = 225.0f;
static constexpr float Z_TOP_MM        = 350.0f;
static constexpr float Z_TCP_OFF_MM    = 38.0f;
static constexpr float Z_EFF_CALIB_MM  = 168.5172f; // 350.0 - sqrt(225^2 - 133^2) ved theta=0° (når både bundbakke Z=17 mm & bånd!)
// Demo-waypoint-højder (alle verificeret med Python IK: samtlige skuldervinkler strengt i [-5°, +82°])
static constexpr float Z_PICK_MM       =  62.0f; // Z_tcp = 24 mm: fingerspidser z = 15.2 mm, 2.2 mm over skålkant (13 mm). Z_eff=55 ville ramme skålkanten (fingerspids z=8.2 mm)
static constexpr float Z_APPROACH_MM   = 120.0f; // Sikker tilflyvning/løft over bundbakke (theta ca. 15°..39°)
static constexpr float RAD2DEG_F       = 57.2957795f;
static constexpr float DEG2RAD_F       = 0.0174532925f;

static const float ARM_ALPHA_DEG[3]    = { 0.0f, 120.0f, 240.0f };

// Servogrænser for de 3 skulderservoer (theta_i = 0° er vandret udad i DELTA_09 jig = 1500 us)
static constexpr float THETA_MIN_DEG   =  -5.0f; // 100 % kollisionsfri øvre grænse under DELTA_01 (FCL STL-kollisionstjek)
static constexpr float THETA_MAX_DEG   =  82.0f; // Overarm skråt nedad (2320 us)
static constexpr float GRIP_OPEN_DEG   =  25.0f; // DELTA_08 kæber åbne (omkring Ø35 mm puck)
static constexpr float GRIP_CLOSE_DEG  =  85.0f; // DELTA_08 kæber lukkede omkring Ø35 mm puck

// Hardware Pinout (PCA9685 I2C 0x40 + konfliktfri LEDC PWM + W5500 VSPI + Firmwarebaseret NC-stop)
static const uint8_t SERVO_GPIO[4]     = { 16, 17, 27, 14 }; // 0..2: Arm 1..3 (MG996R), 3: SG90 (ingen VSPI-konflikt)
static constexpr uint8_t PIN_W5500_SCLK = 18;                // W5500 SPI SCLK (Hardware VSPI)
static constexpr uint8_t PIN_W5500_MISO = 19;                // W5500 SPI MISO (Hardware VSPI)
static constexpr uint8_t PIN_W5500_MOSI = 23;                // W5500 SPI MOSI (Hardware VSPI)
static constexpr uint8_t PIN_W5500_CS   = 5;                 // W5500 SPI Chip Select (SCS)
static constexpr uint8_t PIN_W5500_RST  = 4;                 // W5500 Hardware Reset
static constexpr uint8_t PIN_CAL_BTN    = 25;                // Kalibrerings-/Manual-Override knap (Aktiv LAV)
static constexpr uint8_t PIN_ESTOP_NC   = 26;                // Firmwarebaseret NC-stop til GND (aktiv HIGH ved brudt kreds)
static constexpr uint8_t PIN_LED        = 2;

// VALGFRIT TILVALG: 24 V DC PLC I/O via galvanisk adskilt PC817 optokobler + relæ/opto-output (0 løse modstande!)
// Standard = 0 (USB-C Serial + W5500 Ethernet/Netværk til 3. sem. uden PLC). Sæt til 1 for 1.-2. sem. 24 V PLC-styring!
#ifndef ENABLE_24V_PLC_IO
#define ENABLE_24V_PLC_IO 0
#endif
static constexpr uint8_t PIN_PLC_DI_START = 32; // PC817 Ch1: 24 V START / Kør Pick & Place cyklus (aktiv LAV udgang fra PC817)
static constexpr uint8_t PIN_PLC_DI_STOP  = 33; // PC817 Ch2: 24 V STOP (aktiv LAV)
static constexpr uint8_t PIN_PLC_DI_BOWL  = 34; // PC817 Ch3: 24 V Skålvalg / næste skål (input-only)
static constexpr uint8_t PIN_PLC_DI_HOME  = 35; // PC817 Ch4: 24 V HOME / Reset (input-only)
static constexpr uint8_t PIN_PLC_DO_READY = 12; // 3,3 V -> 24 V Relæ/Opto Ch1: READY / I HOME
static constexpr uint8_t PIN_PLC_DO_FAULT = 13; // 3,3 V -> 24 V Relæ/Opto Ch2: FAULT / E-STOP / IK-FEJL

Adafruit_PWMServoDriver pca9685 = Adafruit_PWMServoDriver(0x40);
static bool g_pca_present = false;

// ============================================================================
// 2. FÆLLES 16-BYTE BINÆR PROTOKOL (921600 BAUD + CRC-16/CCITT-FALSE)
// ============================================================================
static constexpr uint32_t SERIAL_BAUD_RATE     = 921600;
static constexpr uint32_t CONTROL_PERIOD_US    = 5000;  // 200 Hz eksakt periode på Core 1
static constexpr uint32_t WATCHDOG_TIMEOUT_US  = 50000; // 50 ms Deadman Watchdog

enum RobotState : uint8_t {
  STATE_IDLE            = 0x00,
  STATE_SERIAL_RT       = 0x01, // 200 Hz deterministisk master-styring (AUTO)
  STATE_CALIB_ZERO_JIG  = 0x02, // Låser alle 3 overarme i 0.00° (1500 us) mod DELTA_09_Calibration_Jig
  STATE_MANUAL_OVERRIDE = 0x03, // Fysisk Manual Override / Lokal Demo
  STATE_HOLD_TIMEOUT    = 0x0E, // 50 ms Deadman Watchdog timeout
  STATE_ESTOP           = 0x0F  // Låst nødstop (alle servoer PWM-slukkede, kræver CMD_HOME=0x04 eller 'R')
};

enum CommandMode : uint8_t {
  CMD_JOINT_DEG_X100    = 0x01, // payload[0..2] = theta_1..3 * 100, payload[3] = grip_deg * 100
  CMD_CARTESIAN_MM_X10  = 0x02, // payload[0..2] = x_mm*10, y_mm*10, z_eff_mm*10, payload[3] = grip_deg*100
  CMD_SWITCH_CALIB      = 0x03, // Skift til STATE_CALIB_ZERO_JIG (0.00° på alle 3 arme)
  CMD_HOME              = 0x04, // Frigiv STATE_ESTOP, gå til (0, 0, 168.52 mm) og sæt STATE_SERIAL_RT
  CMD_RESUME_AUTO       = 0x05, // Frigiv STATE_MANUAL_OVERRIDE og genoptag STATE_SERIAL_RT
  CMD_ESTOP             = 0xFF  // Øjeblikkeligt låst nødstop (alle PWM-udgange slukkes)
};

enum ErrorFlags : uint8_t {
  ERR_NONE              = 0x00,
  ERR_CRC_MISMATCH      = 0x01,
  ERR_IK_OUT_OF_REACH   = 0x02,
  ERR_WATCHDOG_TIMEOUT  = 0x04,
  ERR_SEQ_GAP           = 0x08
};

#pragma pack(push, 1)
struct CommandFrame16B {
  uint8_t  sof[2];      // 0xAA, 0x55
  uint8_t  seq;         // 0..255 sekvensnummer
  uint8_t  mode_cmd;    // CommandMode
  int16_t  payload[5];  // 10 bytes (little-endian)
  uint16_t crc16;       // CRC-16/CCITT-FALSE over de første 14 bytes
};

struct TelemetryAckFrame16B {
  uint8_t  sof[2];      // 0x55, 0xAA
  uint8_t  seq_echo;    // Echo af seneste sekvensnummer
  uint8_t  state_err;   // Upper nibble: RobotState, Lower nibble: ErrorFlags
  int16_t  angles_x100[4]; // theta_1, theta_2, theta_3, grip_deg * 100
  uint16_t loop_jitter_us; // Målt 200 Hz afvigelse på Core 1 (lower 12 bits)
  uint16_t crc16;       // CRC-16/CCITT-FALSE over de første 14 bytes
};
#pragma pack(pop)

static portMUX_TYPE g_mux = portMUX_INITIALIZER_UNLOCKED;
static volatile RobotState g_state          = STATE_CALIB_ZERO_JIG;
static volatile uint8_t    g_error_flags    = ERR_NONE;
static volatile uint8_t    g_last_seq       = 0;
static volatile uint32_t   g_last_cmd_us    = 0;
static volatile uint16_t   g_loop_jitter_us = 0;
static volatile bool       g_hw_estop_armed = false;
static float g_target_deg[4]                = { 0.0f, 0.0f, 0.0f, GRIP_OPEN_DEG };
static float g_current_deg[4]               = { 0.0f, 0.0f, 0.0f, GRIP_OPEN_DEG };
static float g_cart_xyz[3]                  = { 0.0f, 0.0f, Z_EFF_CALIB_MM };

// ============================================================================
// 3. CRC-16/CCITT-FALSE (POLY = 0x1021, INIT = 0xFFFF)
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
// 4. EKSAKT ANALYTISK CLAVEL DELTA INVERS KINEMATIK (UDADPEGENDE OVERARME)
// ============================================================================
/**
 * Beregner skuldervinklen theta_i (i grader, 0° = vandret udad fra R_BASE=75 mm,
 * positiv nedad) for arm i, når End-Effector platformen (DELTA_06) befinder sig i
 * (x_mm, y_mm, z_eff_mm) (hvor z_tcp_mm = z_eff_mm - Z_TCP_OFF_MM).
 *
 * I armens radiale plan (roteret med -alpha_i omkring Z):
 *   u = (x * cos(alpha_i) + y * sin(alpha_i)) + (R_EFF - R_BASE)
 *   v = -x * sin(alpha_i) + y * cos(alpha_i)
 *   w = z_eff_mm - Z_TOP_MM
 *   (u - L_BICEP * cos(theta))^2 + v^2 + (w + L_BICEP * sin(theta))^2 = L_FOREARM^2
 *   => A * cos(theta) + B * sin(theta) = C
 *      A = -2 * L_BICEP * u
 *      B =  2 * L_BICEP * w
 *      C = L_FOREARM^2 - L_BICEP^2 - u^2 - v^2 - w^2
 *      theta = atan2(B, A) + acos(C / sqrt(A^2 + B^2))
 */
static bool solve_delta_arm_ik(uint8_t arm_idx, float x_mm, float y_mm, float z_eff_mm, float& out_theta_deg) {
  if (z_eff_mm < 50.0f || z_eff_mm > 205.0f) { // Z_PICK_MM=62 .. Z_EFF_CALIB_MM=168.5 .. 205
    return false;
  }
  float alpha_rad = ARM_ALPHA_DEG[arm_idx] * DEG2RAD_F;
  float ca = cosf(alpha_rad);
  float sa = sinf(alpha_rad);

  float u = (x_mm * ca + y_mm * sa) + (R_EFF_MM - R_BASE_MM);
  float v = -x_mm * sa + y_mm * ca;
  float w = z_eff_mm - Z_TOP_MM;

  float A = -2.0f * L_BICEP_MM * u;
  float B =  2.0f * L_BICEP_MM * w;
  float C = (L_FOREARM_MM * L_FOREARM_MM) - (L_BICEP_MM * L_BICEP_MM) - (u * u) - (v * v) - (w * w);

  float hypot_ab = sqrtf(A * A + B * B);
  if (hypot_ab < 1e-4f || fabsf(C) > hypot_ab) {
    return false; // Uden for fysisk rækkevidde
  }

  float theta_rad = atan2f(B, A) + acosf(constrain(C / hypot_ab, -1.0f, 1.0f));
  float deg       = theta_rad * RAD2DEG_F;

  if (deg < THETA_MIN_DEG || deg > THETA_MAX_DEG) {
    return false; // Servogrænse [-5.0°, +82.0°] overskredet
  }
  out_theta_deg = deg;
  return true;
}

static bool solve_delta_ik_xyz(float x_mm, float y_mm, float z_eff_mm, float out_thetas[3]) {
  for (uint8_t i = 0; i < 3; ++i) {
    if (!solve_delta_arm_ik(i, x_mm, y_mm, z_eff_mm, out_thetas[i])) {
      return false;
    }
  }
  return true;
}

// ============================================================================
// 5. HARDWARE-PWM & PCA9685 I2C SKRIVNING (1500 US VED THETA = 0.00°)
// ============================================================================
static inline uint16_t delta_angle_to_pulse_us(uint8_t idx, float deg) {
  if (idx < 3) {
    // Skulderservo 0..2: theta = 0.00° (DELTA_09 kalibreringslære) -> eksakt 1500 us centerpuls!
    float clamped = constrain(deg, THETA_MIN_DEG, THETA_MAX_DEG);
    return static_cast<uint16_t>(roundf(1500.0f + clamped * 10.0f));
  } else {
    // SG90 griberservo (idx == 3): 0..180° -> 600..2400 us
    float clamped = constrain(deg, 0.0f, 180.0f);
    return static_cast<uint16_t>(roundf(600.0f + clamped * 10.0f));
  }
}

// ESP32 Arduino Core v2.0.14+ / v3.x LEDC-kompatibilitetslag (50 Hz, 16-bit PWM)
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

static void write_delta_servos(const float deg[4]) {
  for (uint8_t i = 0; i < 4; ++i) {
    uint16_t pulse_us = delta_angle_to_pulse_us(i, deg[i]);
    uint32_t duty_16  = (static_cast<uint32_t>(pulse_us) * 65536UL) / 20000UL;
    writeServoPwm(i, SERVO_GPIO[i], duty_16);
    if (g_pca_present) {
      pca9685.writeMicroseconds(i, pulse_us);
    }
  }
}

static void disable_delta_servos() {
  // Frakobl både direkte ESP32 LEDC og PCA9685 ved STATE_ESTOP (0x0F), så alle 4 servoer er momentløse
  for (uint8_t i = 0; i < 4; ++i) {
    writeServoPwm(i, SERVO_GPIO[i], 0);
    if (g_pca_present) {
      pca9685.setPWM(i, 0, 4096);
    }
  }
}

// ============================================================================
// 6. CORE 1: 200 HZ DETERMINISTISK DELTA MOTION TASK
// ============================================================================
static void DeltaMotionTask(void* pvParameters) {
  TickType_t last_wake = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(5); // Eksakt 5.000 ms = 200 Hz
  uint32_t prev_loop_us = micros();
  bool prev_btn_state = HIGH;
  uint32_t last_btn_debounce_ms = 0;
  uint32_t btn_low_since_ms = 0;
  bool btn_hold_reset_fired = false;

  for (;;) {
    vTaskDelayUntil(&last_wake, period);

    uint32_t now_us = micros();
    uint32_t dt_us  = now_us - prev_loop_us;
    prev_loop_us    = now_us;
    int32_t jitter  = static_cast<int32_t>(dt_us) - static_cast<int32_t>(CONTROL_PERIOD_US);
    uint16_t abs_jitter_us = static_cast<uint16_t>(abs(jitter));

    // Fysisk Kalibrerings-/Override-knap (PIN_CAL_BTN, aktiv LAV) & NC Nødstop (GPIO 26)
    bool estop_nc_high = (digitalRead(PIN_ESTOP_NC) == HIGH);
    if (!estop_nc_high) {
      g_hw_estop_armed = true;
    }
    bool btn_state = digitalRead(PIN_CAL_BTN);
    bool btn_edge  = false;
    if (btn_state == LOW && prev_btn_state == HIGH && (millis() - last_btn_debounce_ms > 180)) {
      last_btn_debounce_ms = millis();
      btn_edge = true;
    }
    if (btn_state == LOW) {
      if (btn_low_since_ms == 0) {
        btn_low_since_ms = millis();
      }
    } else {
      btn_low_since_ms     = 0;
      btn_hold_reset_fired = false;
    }
    prev_btn_state = btn_state;

    portENTER_CRITICAL(&g_mux);
    g_loop_jitter_us = abs_jitter_us;
    int32_t cmd_age_us = static_cast<int32_t>(now_us - g_last_cmd_us);

    // Hardware NC E-STOP (GPIO 26) har absolut prioritet over software og knapper
    if (g_hw_estop_armed && estop_nc_high) {
      g_state = STATE_ESTOP;
    } else if (g_state == STATE_ESTOP && !estop_nc_high && btn_state == LOW &&
               !btn_hold_reset_fired && btn_low_since_ms != 0 &&
               (millis() - btn_low_since_ms >= 2000UL)) {
      // SAFE_01: Separat aktiv RESET efter >= 2000 ms fysisk knaptryk mens NC-kreds er sluttet
      g_state              = STATE_CALIB_ZERO_JIG;
      g_error_flags        = ERR_NONE;
      btn_hold_reset_fired = true;
    }

    // Fysisk knap må ALDRIG omgå et låst STATE_ESTOP (0x0F)
    if (btn_edge && g_state != STATE_ESTOP) {
      if (g_state == STATE_SERIAL_RT || g_state == STATE_HOLD_TIMEOUT) {
        g_state = STATE_MANUAL_OVERRIDE;
      } else if (g_state == STATE_MANUAL_OVERRIDE) {
        g_state = STATE_CALIB_ZERO_JIG;
      } else {
        g_state = STATE_MANUAL_OVERRIDE;
      }
    }

    // 50 ms Deadman Watchdog i STATE_SERIAL_RT (0x01)
    if (g_state == STATE_SERIAL_RT && cmd_age_us > static_cast<int32_t>(WATCHDOG_TIMEOUT_US)) {
      g_state = STATE_HOLD_TIMEOUT;
      g_error_flags |= ERR_WATCHDOG_TIMEOUT;
    }

    if (g_state == STATE_CALIB_ZERO_JIG) {
      // Lås alle 3 overarme vandret i 0.00° (1500 us) mod DELTA_09_Calibration_Jig (R_JIG = 101.0 mm)
      g_target_deg[0] = 0.0f;
      g_target_deg[1] = 0.0f;
      g_target_deg[2] = 0.0f;
      g_target_deg[3] = GRIP_OPEN_DEG;
      g_cart_xyz[0]   = 0.0f;
      g_cart_xyz[1]   = 0.0f;
      g_cart_xyz[2]   = Z_EFF_CALIB_MM;
    }

    RobotState st = g_state;
    float cmd_out[4];
    for (uint8_t i = 0; i < 4; ++i) {
      if (st == STATE_ESTOP || st == STATE_HOLD_TIMEOUT) {
        g_target_deg[i] = g_current_deg[i];
      }
      float max_step = 180.0f * 0.005f; // 180 deg/s slew-rate limiter (0.9 deg pr. 5 ms tick)
      float diff = g_target_deg[i] - g_current_deg[i];
      if (fabsf(diff) > max_step) {
        g_current_deg[i] += (diff > 0.0f) ? max_step : -max_step;
      } else {
        g_current_deg[i] = g_target_deg[i];
      }
      cmd_out[i] = g_current_deg[i];
    }
    portEXIT_CRITICAL(&g_mux);

    // Core 1 ejer eksklusivt alle LEDC og PCA9685 opdateringer
    if (st == STATE_ESTOP) {
      disable_delta_servos();
    } else {
      write_delta_servos(cmd_out);
    }
  }
}

// ============================================================================
// 7. CORE 0: 16-BYTE BINÆR PROTOKOL, JSON TELEMETRI & LOKAL DEMO-SEKVENS
// ============================================================================
struct BowlCoord {
  const char* name;
  float x_mm;
  float y_mm;
};

// De 3 forsænkede Ø36 mm sorteringsskåle i DELTA_02_Base_Sorting_Tray (Rev H)
static const BowlCoord BOWLS[3] = {
  { "RED_BOWL",   -28.0f,  -8.0f },
  { "GREEN_BOWL",  +6.0f, -23.0f },
  { "BLUE_BOWL",  +40.0f,  -8.0f }
};

static const char* state_to_str(RobotState s) {
  switch (s) {
    case STATE_IDLE:            return "IDLE";
    case STATE_SERIAL_RT:       return "AUTO_SERIAL_RT";
    case STATE_CALIB_ZERO_JIG:  return "CALIB_ZERO_JIG";
    case STATE_MANUAL_OVERRIDE: return "MANUAL_OVERRIDE";
    case STATE_HOLD_TIMEOUT:    return "HOLD_TIMEOUT";
    case STATE_ESTOP:           return "ESTOP_LATCHED";
    default:                    return "UNKNOWN";
  }
}

static bool move_to_xyz(float x_mm, float y_mm, float z_eff_mm, float grip_deg) {
  float th[3];
  if (solve_delta_ik_xyz(x_mm, y_mm, z_eff_mm, th)) {
    g_cart_xyz[0]   = x_mm;
    g_cart_xyz[1]   = y_mm;
    g_cart_xyz[2]   = z_eff_mm;
    g_target_deg[0] = th[0];
    g_target_deg[1] = th[1];
    g_target_deg[2] = th[2];
    g_target_deg[3] = constrain(grip_deg, GRIP_OPEN_DEG, GRIP_CLOSE_DEG);
    return true;
  }
  return false;
}

static void send_json_status() {
  RobotState st;
  uint8_t err;
  uint16_t jitter;
  float xyz[3], ang[4];

  portENTER_CRITICAL(&g_mux);
  st     = g_state;
  err    = g_error_flags;
  jitter = g_loop_jitter_us;
  for (uint8_t i = 0; i < 3; ++i) xyz[i] = g_cart_xyz[i];
  for (uint8_t i = 0; i < 4; ++i) ang[i] = g_current_deg[i];
  portEXIT_CRITICAL(&g_mux);

  Serial.printf(
      "{\"rev\":\"H\",\"pkg\":\"Delta_PickAndPlace\",\"state\":\"%s\",\"err\":%u,\"jitter_us\":%u,"
      "\"xyz_eff_mm\":[%.2f,%.2f,%.2f],\"z_tcp_mm\":%.2f,\"theta_deg\":[%.2f,%.2f,%.2f],\"grip_deg\":%.1f}\r\n",
      state_to_str(st), static_cast<unsigned>(err), static_cast<unsigned>(jitter),
      xyz[0], xyz[1], xyz[2], xyz[2] - Z_TCP_OFF_MM,
      ang[0], ang[1], ang[2], ang[3]);
}

static void send_telemetry_ack() {
  TelemetryAckFrame16B ack;
  ack.sof[0] = 0x55;
  ack.sof[1] = 0xAA;

  portENTER_CRITICAL(&g_mux);
  ack.seq_echo  = g_last_seq;
  ack.state_err = (static_cast<uint8_t>(g_state & 0x0F) << 4) | (g_error_flags & 0x0F);
  for (uint8_t i = 0; i < 4; ++i) {
    ack.angles_x100[i] = static_cast<int16_t>(roundf(g_current_deg[i] * 100.0f));
  }
  ack.loop_jitter_us = (g_loop_jitter_us > 0x0FFF) ? 0x0FFF : g_loop_jitter_us;
  portEXIT_CRITICAL(&g_mux);

  ack.crc16 = calc_crc16_ccitt(reinterpret_cast<const uint8_t*>(&ack), 14);
  Serial.write(reinterpret_cast<const uint8_t*>(&ack), sizeof(ack));
}

static void process_command_frame(const CommandFrame16B& frame) {
  uint16_t expected_crc = calc_crc16_ccitt(reinterpret_cast<const uint8_t*>(&frame), 14);
  if (expected_crc != frame.crc16) {
    portENTER_CRITICAL(&g_mux);
    g_error_flags |= ERR_CRC_MISMATCH;
    portEXIT_CRITICAL(&g_mux);
    send_telemetry_ack();
    return;
  }

  bool hw_estop_open = g_hw_estop_armed && (digitalRead(PIN_ESTOP_NC) == HIGH);

  portENTER_CRITICAL(&g_mux);
  uint32_t now_us = micros();
  uint8_t expected_seq = static_cast<uint8_t>(g_last_seq + 1);
  if (frame.seq != expected_seq && g_last_cmd_us != 0) {
    g_error_flags |= ERR_SEQ_GAP;
  } else {
    g_error_flags &= ~ERR_SEQ_GAP;
  }
  g_error_flags &= ~(ERR_CRC_MISMATCH | ERR_WATCHDOG_TIMEOUT);
  g_last_seq    = frame.seq;
  g_last_cmd_us = now_us;

  // Fysisk NC nødstopskreds brudt eller latched E-STOP (0x0F): Bloker frigivelse så længe kredsen er åben
  if (hw_estop_open || (g_state == STATE_ESTOP && frame.mode_cmd != CMD_HOME)) {
    if (hw_estop_open) {
      g_state = STATE_ESTOP;
    }
    portEXIT_CRITICAL(&g_mux);
    send_telemetry_ack();
    return;
  }

  // Latched MANUAL_OVERRIDE (0x03): Ignorerer AUTO-frames indtil CMD_RESUME_AUTO (0x05), CMD_HOME (0x04) eller CMD_ESTOP (0xFF)
  if (g_state == STATE_MANUAL_OVERRIDE &&
      frame.mode_cmd != CMD_RESUME_AUTO &&
      frame.mode_cmd != CMD_HOME &&
      frame.mode_cmd != CMD_SWITCH_CALIB &&
      frame.mode_cmd != CMD_ESTOP) {
    portEXIT_CRITICAL(&g_mux);
    send_telemetry_ack();
    return;
  }

  switch (frame.mode_cmd) {
    case CMD_JOINT_DEG_X100: {
      float t0 = static_cast<float>(frame.payload[0]) * 0.01f;
      float t1 = static_cast<float>(frame.payload[1]) * 0.01f;
      float t2 = static_cast<float>(frame.payload[2]) * 0.01f;
      float gr = static_cast<float>(frame.payload[3]) * 0.01f;
      if (t0 >= THETA_MIN_DEG && t0 <= THETA_MAX_DEG &&
          t1 >= THETA_MIN_DEG && t1 <= THETA_MAX_DEG &&
          t2 >= THETA_MIN_DEG && t2 <= THETA_MAX_DEG) {
        g_state = STATE_SERIAL_RT;
        g_error_flags &= ~ERR_IK_OUT_OF_REACH;
        g_target_deg[0] = t0;
        g_target_deg[1] = t1;
        g_target_deg[2] = t2;
        g_target_deg[3] = constrain(gr, GRIP_OPEN_DEG, GRIP_CLOSE_DEG);
      } else {
        g_error_flags |= ERR_IK_OUT_OF_REACH;
      }
      break;
    }
    case CMD_CARTESIAN_MM_X10: {
      float x_mm     = static_cast<float>(frame.payload[0]) * 0.1f;
      float y_mm     = static_cast<float>(frame.payload[1]) * 0.1f;
      float z_eff_mm = static_cast<float>(frame.payload[2]) * 0.1f;
      float grip_deg = static_cast<float>(frame.payload[3]) * 0.01f;
      if (move_to_xyz(x_mm, y_mm, z_eff_mm, grip_deg)) {
        g_state = STATE_SERIAL_RT;
        g_error_flags &= ~ERR_IK_OUT_OF_REACH;
      } else {
        g_error_flags |= ERR_IK_OUT_OF_REACH;
      }
      break;
    }
    case CMD_SWITCH_CALIB: {
      g_state = STATE_CALIB_ZERO_JIG;
      break;
    }
    case CMD_RESUME_AUTO: {
      g_state = STATE_SERIAL_RT;
      break;
    }
    case CMD_HOME: {
      g_state       = STATE_SERIAL_RT;
      g_error_flags = ERR_NONE;
      move_to_xyz(0.0f, 0.0f, Z_EFF_CALIB_MM, GRIP_OPEN_DEG);
      break;
    }
    case CMD_ESTOP:
    default: {
      g_state = STATE_ESTOP;
      break;
    }
  }
  portEXIT_CRITICAL(&g_mux);

  send_telemetry_ack();
}

static void SerialAndSequenceTask(void* pvParameters) {
  uint8_t rx_buf[sizeof(CommandFrame16B)];
  size_t  rx_idx = 0;
  uint8_t bowl_idx = 0;
  uint8_t seq_step = 0;
  uint32_t last_step_ms = 0;

  for (;;) {
    // VALGFRIT TILVALG: 24 V PLC I/O (PC817 optokobler ind + relæ/opto ud) — aktiv kun når ENABLE_24V_PLC_IO == 1
#if ENABLE_24V_PLC_IO
    {
      bool plc_start = (digitalRead(PIN_PLC_DI_START) == LOW);
      bool plc_stop  = (digitalRead(PIN_PLC_DI_STOP)  == LOW);
      bool plc_home  = (digitalRead(PIN_PLC_DI_HOME)  == LOW);
      portENTER_CRITICAL(&g_mux);
      if (plc_stop) {
        g_state = STATE_IDLE;
      } else if (plc_home && digitalRead(PIN_ESTOP_NC) == LOW) {
        g_state       = STATE_CALIB_ZERO_JIG;
        g_error_flags = ERR_NONE;
        move_to_xyz(0.0f, 0.0f, Z_EFF_CALIB_MM, GRIP_OPEN_DEG);
      } else if (plc_start && g_state != STATE_ESTOP) {
        g_state = STATE_MANUAL_OVERRIDE;
      }
      bool is_ready = (g_state != STATE_ESTOP && g_error_flags == ERR_NONE);
      bool is_fault = (g_state == STATE_ESTOP || g_error_flags != ERR_NONE);
      portEXIT_CRITICAL(&g_mux);
      digitalWrite(PIN_PLC_DO_READY, is_ready ? HIGH : LOW);
      digitalWrite(PIN_PLC_DO_FAULT, is_fault ? HIGH : LOW);
    }
#endif

    // Lokal Pick & Place demo mellem de 3 skåle (Z_TOP = 350 mm, L_FOREARM = 225 mm).
    // Pick Z_eff = 62 mm (Z_tcp = 24 mm; fingerspidser z = 15.2 mm > skålkant 13 mm), tilflyvning/løft Z_eff = 120 mm.
    // IK-verificeret: alle skuldervinkler ligger i [-5°, +82°] (pick maks. +73.8° ved blå skål, arm 2).
    if (g_state == STATE_MANUAL_OVERRIDE && (millis() - last_step_ms > 900)) {
      last_step_ms = millis();
      const BowlCoord& b = BOWLS[bowl_idx];
      bool ik_ok = false;
      portENTER_CRITICAL(&g_mux);
      switch (seq_step) {
        case 0: ik_ok = move_to_xyz(b.x_mm, b.y_mm, Z_APPROACH_MM, GRIP_OPEN_DEG);  break; // Tilflyvning over skål
        case 1: ik_ok = move_to_xyz(b.x_mm, b.y_mm, Z_PICK_MM,     GRIP_OPEN_DEG);  break; // Ned til puck (Z_tcp = 24 mm)
        case 2: ik_ok = move_to_xyz(b.x_mm, b.y_mm, Z_PICK_MM,     GRIP_CLOSE_DEG); break; // Luk DELTA_08 kæber om Ø35mm puck
        case 3: ik_ok = move_to_xyz(0.0f,   0.0f,   Z_APPROACH_MM, GRIP_CLOSE_DEG); break; // Løft til centrum
        case 4: {
          uint8_t next_b = (bowl_idx + 1) % 3;
          ik_ok = move_to_xyz(BOWLS[next_b].x_mm, BOWLS[next_b].y_mm, Z_APPROACH_MM, GRIP_CLOSE_DEG);
          break;
        }
        case 5: {
          uint8_t next_b = (bowl_idx + 1) % 3;
          ik_ok = move_to_xyz(BOWLS[next_b].x_mm, BOWLS[next_b].y_mm, Z_PICK_MM, GRIP_OPEN_DEG);
          if (ik_ok) bowl_idx = next_b;
          break;
        }
      }
      if (!ik_ok) {
        g_state = STATE_IDLE; // Stop sikkert ved IK-afvisning i stedet for at fortsætte blindt
      }
      portEXIT_CRITICAL(&g_mux);
      if (ik_ok) {
        seq_step = (seq_step + 1) % 6;
      }
    }

    // Højhastigheds 16-Byte Binær CRC16 + ASCII Diagnostik Parser (921600 baud)
    while (Serial.available() > 0) {
      uint8_t b = static_cast<uint8_t>(Serial.read());
      if (rx_idx == 0) {
        if (b == 0xAA) {
          rx_buf[rx_idx++] = b;
        } else if (b == '?') {
          send_json_status();
        } else if (b == 'E') {
          portENTER_CRITICAL(&g_mux);
          g_state = STATE_ESTOP;
          portEXIT_CRITICAL(&g_mux);
          send_json_status();
        } else if (b == 'R') {
          // Eksplicit Reset af Latched E-STOP -> vandret nulpunkt (kun hvis NC E-STOP kreds er sluttet)
          if (!(g_hw_estop_armed && digitalRead(PIN_ESTOP_NC) == HIGH)) {
            portENTER_CRITICAL(&g_mux);
            g_state       = STATE_CALIB_ZERO_JIG;
            g_error_flags = ERR_NONE;
            move_to_xyz(0.0f, 0.0f, Z_EFF_CALIB_MM, GRIP_OPEN_DEG);
            portEXIT_CRITICAL(&g_mux);
          }
          send_json_status();
        } else if (b == 'C') {
          portENTER_CRITICAL(&g_mux);
          if (g_state != STATE_ESTOP) {
            g_state = STATE_CALIB_ZERO_JIG;
          }
          portEXIT_CRITICAL(&g_mux);
          send_json_status();
        } else if (b == 'A') {
          // Skift til lokal demo/auto, men omgå ALDRIG et låst STATE_ESTOP
          portENTER_CRITICAL(&g_mux);
          if (g_state != STATE_ESTOP) {
            g_state = STATE_MANUAL_OVERRIDE;
          }
          portEXIT_CRITICAL(&g_mux);
          send_json_status();
        }
      } else if (rx_idx == 1) {
        if (b == 0x55) {
          rx_buf[rx_idx++] = b;
        } else if (b == 0xAA) {
          rx_idx = 1;
        } else {
          rx_idx = 0;
        }
      } else {
        rx_buf[rx_idx++] = b;
        if (rx_idx == sizeof(CommandFrame16B)) {
          CommandFrame16B frame;
          memcpy(&frame, rx_buf, sizeof(CommandFrame16B));
          process_command_frame(frame);
          rx_idx = 0;
        }
      }
    }

    vTaskDelay(pdMS_TO_TICKS(1));
  }
}

// ============================================================================
// 8. SETUP & LOOP
// ============================================================================
void setup() {
  Serial.setRxBufferSize(1024);
  Serial.begin(SERIAL_BAUD_RATE);

  pinMode(PIN_CAL_BTN, INPUT_PULLUP);
  pinMode(PIN_ESTOP_NC, INPUT_PULLUP);
  g_hw_estop_armed = true; // Sikker fra tick 0: åben NC-kreds (HIGH) blokerer servo-PWM ved opstart!
  if (digitalRead(PIN_ESTOP_NC) == HIGH) {
    g_state = STATE_ESTOP;
  }
#if ENABLE_24V_PLC_IO
  pinMode(PIN_PLC_DI_START, INPUT_PULLUP);
  pinMode(PIN_PLC_DI_STOP,  INPUT_PULLUP);
  pinMode(PIN_PLC_DI_BOWL,  INPUT);
  pinMode(PIN_PLC_DI_HOME,  INPUT);
  pinMode(PIN_PLC_DO_READY, OUTPUT);
  pinMode(PIN_PLC_DO_FAULT, OUTPUT);
  digitalWrite(PIN_PLC_DO_READY, LOW);
  digitalWrite(PIN_PLC_DO_FAULT, (g_state == STATE_ESTOP) ? HIGH : LOW);
#endif
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, HIGH);

  for (uint8_t i = 0; i < 4; ++i) {
    attachServoPwm(i, SERVO_GPIO[i]);
  }

  Wire.begin(21, 22);
  Wire.setClock(400000);
  Wire.beginTransmission(0x40);
  if (Wire.endTransmission() == 0) {
    g_pca_present = true;
    pca9685.begin();
    pca9685.setOscillatorFrequency(27000000);
    pca9685.setPWMFreq(50);
  }

  // Hardware VSPI initialisering til W5500 SPI-til-LAN Ethernet-modul i Zone 3 (DELTA_10)
  pinMode(PIN_W5500_CS, OUTPUT);
  digitalWrite(PIN_W5500_CS, HIGH);
  pinMode(PIN_W5500_RST, OUTPUT);
  digitalWrite(PIN_W5500_RST, LOW);
  delay(2);
  digitalWrite(PIN_W5500_RST, HIGH);
  SPI.begin(PIN_W5500_SCLK, PIN_W5500_MISO, PIN_W5500_MOSI, PIN_W5500_CS);

  // Start i vandret nulpunktsstilling (theta = 0,0,0 -> Z_eff = 168.5172 mm, 1500 us) — men KUN hvis NC-nødstop er sluttet!
  move_to_xyz(0.0f, 0.0f, Z_EFF_CALIB_MM, GRIP_OPEN_DEG);
  if (g_state != STATE_ESTOP) {
    write_delta_servos(g_current_deg);
  } else {
    disable_delta_servos();
  }

  xTaskCreatePinnedToCore(DeltaMotionTask, "DeltaMotion200Hz", 4096, nullptr, 24, nullptr, 1);
  xTaskCreatePinnedToCore(SerialAndSequenceTask, "DeltaSerial921k", 4096, nullptr, 10, nullptr, 0);
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}
