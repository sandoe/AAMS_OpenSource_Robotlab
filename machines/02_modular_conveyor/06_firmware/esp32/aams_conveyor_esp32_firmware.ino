/**
 * ============================================================================
 * AAMS Pakke 2: Modulært "Smart Factory" Kæde-Transportbånd (300/450/600 mm, Rev L1)
 * Deterministisk 200 Hz Dual-Core FreeRTOS Firmware til ESP32 (USB-C Serial + W5500 SPI Hardware)
 * ============================================================================
 * Kursus:      Automationsteknolog 3. semester — Industrielt Netværk (AAMS)
 * Revision:    Rev L1 — 300/450/600 mm (C=240/390/540 mm) OpenCASCADE 8.0 B-Rep
 * Sikkerhed:   SAFE_01 (<= 24V DC SELV, fritaget for LVD): 2-kreds NC Nødstop (GPIO 33).
 *              Firmwarebaseret NC-stop fra opstart (ikke ISO 13849-1 hardware fail-safe): åben PIN_ESTOP_NC (HIGH) holder STATE_ESTOP fra tick 0
 *              (kræver sluttet NC-kontakt eller GND-jumper på testbænk). Frigivelse auto-starter
 *              aldrig båndet; kræver aktiv RESET via CMD_HOME (0x04), ASCII 'R' (STATE_IDLE)
 *              eller ny >= 2000 ms hold på Jog-knap efter sluttet NC-kreds (STATE_IDLE).
 *
 * MEKANISKE & KINEMATISKE KONSTANTER (VERIFICERET I OPENCASCADE 8.0 REV L1):
 *  - Samlet rammelængde (CONV_01/02):            L_TOTAL      = 300.0 / 450.0 / 600.0 mm
 *  - Center-til-center akselafstand:             L_CC         = 240.0 / 390.0 / 540.0 mm
 *  - Kæde (CONV_06_Chain_Link, 44/64/84 led):    p_chain      = 15.0 mm (lukket loop = 660/960/1260 mm)
 *  - Driv-/Medløbertandhjul (CONV_04/05):        Z = 12T, R_pitch = 28.98 mm (p / (2*sin(15°)))
 *  - Båndvandring pr. kædehjulomdrejning:        C_pitch      = 12 * 15.0 = 180.0 mm/omdr
 *  - Stepper-opløsning (NEMA17 1.8° + TMC2209 16x microstepping):
 *      Standard 1:1 (GEAR_RATIO=1.0f): 3200 / 180.0 = 17.7778 microsteps pr. mm båndvandring!
 *      Heavy-Duty 3:1 (17T:51T, GEAR_RATIO=3.0f): (3200 / 180.0) * 3.0 = 53.3333 microsteps/mm!
 *  - Sensorbro (CONV_07_Sensor_Gantry) ved X_local = +120.0 mm (centreret langs Y = 0.0 mm):
 *      25.0 mm C-C sensorpar: TCS34725 I2C RGB-farvesensor (X=110.0 mm) opstrøms ->
 *      M12 Induktiv sensor (LJ12A3-4-Z/BX, X=135.0 mm) nedstrøms (pipelined i +X fremdrift).
 *  - 20-slids Optisk Encoder (CONV_08_Encoder_Wheel_20Slot) på medløberaksel i FC-03 gaffel:
 *      20 spalter pr. kædehjulomdrejning (altid 1:1 med kæden!) => 180.0 / 20 = 9.00 mm pr. spalte.
 *  - 4-Zone Styreboks (CONV_09_Electronics_Box_ESP32):
 *      ESP32 DevKit V1 (X=-49.0 mm) | W5500 SPI Hardware Res. (X=-17.0 mm) | LM2596S | TMC2209
 *
 * DETERMINISTISK 16-BYTE BINÆR PROTOKOL (921600 BAUD USB-C + CRC-16/CCITT-FALSE):
 *  - Aktiv transport i Rev L1 er 921600 baud USB-C Serial (W5500 VSPI ben/reset er initieret
 *    og reserveret til 3. sem. studenterøvelser i Ethernet/Modbus TCP).
 *  - 50 ms Deadman Watchdog i STATE_SERIAL_RT (0x01) -> STATE_HOLD_TIMEOUT (0x0E).
 *  - Lukket-sløjfe kædeslip-lås: |cmd_dist_mm - enc_dist_mm| > 27.0 mm udløser ERR_BELT_SLIP
 *    (kræver eksplicit CMD_RESUME_AUTO=0x05, CMD_HOME=0x04 eller ASCII 'R').
 * ============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <math.h>

// ============================================================================
// 1. HARDWARE PINOUT & EKSAKTE REV L1 KONSTANTER (0 PIN-KONFLIKTER MED W5500 VSPI)
// ============================================================================
static constexpr uint8_t  PIN_STEP              = 25; // TMC2209 STEP (Hardware LEDC Tone Generator, Kanal 0 / Timer 0)
static constexpr uint8_t  PIN_DIR               = 26; // TMC2209 DIR
static constexpr uint8_t  PIN_EN                = 27; // TMC2209 EN (Aktiv LAV + ekstern 10k pull-up til 3,3V -> sikker ved boot/reset!)
static constexpr uint8_t  PIN_TMC_UART_RX       = 16; // TMC2209 PDN_UART 1-tråds UART2 RX (115200 baud)
static constexpr uint8_t  PIN_TMC_UART_TX       = 17; // TMC2209 PDN_UART 1-tråds UART2 TX via 1 kOhm seriemodstand
static constexpr uint8_t  PIN_TMC_DIAG          = 14; // TMC2209 DIAG (StallGuard4 øjeblikkelig hardware jam-interrupt, RISING)
static constexpr uint8_t  PIN_DIVERTER_PWM      = 13; // Valgfri MG996R Diverter 50 Hz PWM (LEDC Kanal 2 / Timer 1, separat 6V BEC)
static constexpr uint8_t  PIN_W5500_SCLK        = 18; // W5500 SPI SCLK (Hardware VSPI)
static constexpr uint8_t  PIN_W5500_MISO        = 19; // W5500 SPI MISO (Hardware VSPI)
static constexpr uint8_t  PIN_W5500_MOSI        = 23; // W5500 SPI MOSI (Hardware VSPI)
static constexpr uint8_t  PIN_W5500_CS          = 5;  // W5500 SPI Chip Select (SCS)
static constexpr uint8_t  PIN_W5500_RST         = 4;  // W5500 Hardware Reset
static constexpr uint8_t  PIN_ENC_OPTICAL       = 34; // FC-03/LM393 Gaffel-Fotodiode mod CONV_08 (20 spalter)
static constexpr uint8_t  PIN_M12_INDUCT        = 35; // GPIO 35 input-only: 10k til 3.3V + Schottky BAT85/1N5819 anode@GPIO35, katode@M12-sort + fælles GND (VIL<=0.825V)
static constexpr uint8_t  PIN_OVERRIDE_BTN      = 32; // Fysisk Manual Override / Jog knap (Aktiv LAV)
static constexpr uint8_t  PIN_ESTOP_NC          = 33; // Hardware NC Nødstop til GND (Aktiv HIGH ved brudt kreds)
static constexpr uint8_t  PIN_STATUS_LED        = 2;  // Status-LED

// Valgbar modulær båndlængde & tilvalg (100 % makro-paritet med web/src/data/machines.ts & docs/index.html)
#if defined(CONVEYOR_LENGTH_MM) && !defined(CONVEYOR_VERSION_MM)
#define CONVEYOR_VERSION_MM CONVEYOR_LENGTH_MM
#endif
#ifndef CONVEYOR_VERSION_MM
#define CONVEYOR_VERSION_MM 300
#endif
#ifndef CONVEYOR_LENGTH_MM
#define CONVEYOR_LENGTH_MM CONVEYOR_VERSION_MM
#endif
#ifndef CONVEYOR_HEAVY_DUTY_3TO1
#define CONVEYOR_HEAVY_DUTY_3TO1 0
#endif
#ifndef GEAR_RATIO
#define GEAR_RATIO (CONVEYOR_HEAVY_DUTY_3TO1 ? 3.0f : 1.0f)
#endif
#ifndef USE_MG996R_DIVERTER
#define USE_MG996R_DIVERTER 0
#endif
#ifndef TMC2209_UART_NATIVE
#define TMC2209_UART_NATIVE 1
#endif

// Eksakte kinematiske konstanter for Rev L1 300 / 450 / 600 mm kædebåndet
static constexpr float    CONV_TOTAL_LEN_MM     = static_cast<float>(CONVEYOR_VERSION_MM);
static constexpr float    CONV_CC_MM            = static_cast<float>(CONVEYOR_VERSION_MM - 60); // 240 / 390 / 540 mm
static constexpr uint8_t  CONV_CHAIN_LINKS      = static_cast<uint8_t>((2 * (CONVEYOR_VERSION_MM - 60)) / 15 + 12); // 44 / 64 / 84 led
static constexpr uint8_t  SPROCKET_TEETH        = 12;
static constexpr float    CHAIN_PITCH_MM        = 15.0f;
static constexpr float    SPROCKET_PITCH_MM_REV = SPROCKET_TEETH * CHAIN_PITCH_MM; // 180.0 mm/omdr
static constexpr float    MICROSTEPS_PER_REV    = 3200.0f;                         // 200 * 16 microsteps
static constexpr float    CONV_GEAR_RATIO       = (CONVEYOR_HEAVY_DUTY_3TO1 && (static_cast<float>(GEAR_RATIO) <= 1.001f))
                                                      ? 3.0f
                                                      : static_cast<float>(GEAR_RATIO); // 1.0f (Std) eller 3.0f (HD 17T:51T)
static constexpr float    STEPS_PER_MM          = (MICROSTEPS_PER_REV / SPROCKET_PITCH_MM_REV) * CONV_GEAR_RATIO; // 17.777778f (1:1) / 53.333333f (3:1 HD)
static constexpr uint8_t  ENCODER_SLOTS_PER_REV = 20;
static constexpr float    MM_PER_ENC_SLOT       = SPROCKET_PITCH_MM_REV / ENCODER_SLOTS_PER_REV; // 9.00 mm/spalte (CONV_08 på 1:1 medløberaksel!)
static constexpr float    SLIP_THRESHOLD_MM     = 27.0f; // > 3.0 encoder-spalter (27.0 mm) udløser ERR_BELT_SLIP
static constexpr float    MAX_SPEED_MM_S        = 150.0f;
static constexpr float    LOCAL_JOG_MM_S        = 60.0f;

// 25.0 mm C-C sensorafstand på CONV_07_Sensor_Gantry (TCS34725 @ X=110.0 -> M12 @ X=135.0 -> valgfri Diverter @ X=175.0)
static constexpr float    SENSOR_TCS_X_MM       = 110.0f;
static constexpr float    SENSOR_M12_X_MM       = 135.0f;
static constexpr float    DIVERTER_SERVO_X_MM   = 175.0f; // CONV_OPT_05 MG996R akselcenter (+40.0 mm nedstrøms M12)
static constexpr float    DIVERTER_GATE_DEG     = 65.0f;  // Skrå afvisningsport (65°): båndet fører pucken langs armen ud i OPT_05c (1722 us)
static constexpr float    DIVERTER_CLOSE_AFTER_M12_MM = 5.0f;   // Port lukkes 5 mm efter M12-trigger (pucken er stadig ~45 mm opstrøms armkontakt)
static constexpr float    DIVERTER_OPEN_AFTER_M12_MM  = 320.0f; // Port holdes lukket i 320 mm båndvandring (> 303 mm worst-case 2D Coulomb-transport v. mu_w <= 0,30)
static constexpr float    SENSOR_SPACING_MM     = SENSOR_M12_X_MM - SENSOR_TCS_X_MM; // 25.0 mm C-C
static constexpr float    SENSOR_CORR_MIN_MM    = 12.0f; // Tidligste gyldige M12-flanke efter RGB
static constexpr float    SENSOR_CORR_MAX_MM    = 38.0f; // Seneste gyldige M12-flanke før RGB-kø udløber
static constexpr uint32_t BTN_DEBOUNCE_MS       = 30UL;
static constexpr uint32_t ESTOP_RESET_HOLD_MS   = 2000UL;

// TCS34725 I2C adresse på CONV_07_Sensor_Gantry (X_local = 120.0 mm)
static constexpr uint8_t  TCS34725_I2C_ADDR     = 0x29;

// ============================================================================
// 2. FÆLLES 16-BYTE BINÆR PROTOKOL (921600 BAUD + CRC-16/CCITT-FALSE)
// ============================================================================
static constexpr uint32_t SERIAL_BAUD_RATE      = 921600;
static constexpr uint32_t CONTROL_PERIOD_US     = 5000;  // 200 Hz eksakt periode på Core 1
static constexpr uint32_t WATCHDOG_TIMEOUT_US   = 50000; // 50 ms Deadman Watchdog

enum RobotState : uint8_t {
  STATE_IDLE            = 0x00,
  STATE_SERIAL_RT       = 0x01, // 200 Hz deterministisk master-styring (AUTO)
  STATE_LOCAL_JOG       = 0x02, // Lokal autonom drift uden seriel master
  STATE_MANUAL_OVERRIDE = 0x03, // Fysisk Manual Override udløst på PIN_OVERRIDE_BTN
  STATE_HOLD_TIMEOUT    = 0x0E, // 50 ms Watchdog timeout eller kædeslip-stop
  STATE_ESTOP           = 0x0F  // Låst nødstop (kræver CMD_HOME=0x04 eller 'R')
};

enum CommandMode : uint8_t {
  CMD_JOINT_DEG_X100    = 0x01, // Alias for hastighedskommando: payload[0] = mm/s * 100
  CMD_SWITCH_LOCAL      = 0x03, // Skift til lokal autonom bånddrift
  CMD_HOME              = 0x04, // Nulstil fejl/E-STOP/slip og gå til STATE_SERIAL_RT
  CMD_RESUME_AUTO       = 0x05, // Frigiv STATE_MANUAL_OVERRIDE og genoptag STATE_SERIAL_RT
  CMD_CONVEYOR_SPEED    = 0x06, // payload[0] = target_mm_s * 100, payload[1] = stop_on_detect (0/1)
  CMD_ESTOP             = 0xFF  // Øjeblikkeligt låst nødstop (TMC2209 EN=HIGH)
};

enum ErrorFlags : uint8_t {
  ERR_NONE              = 0x00,
  ERR_CRC_MISMATCH      = 0x01,
  ERR_BELT_SLIP         = 0x02, // Afvigelse mellem stepper og 20-slids encoder > 27.0 mm
  ERR_WATCHDOG_TIMEOUT  = 0x04, // > 50 ms uden gyldigt 16-byte frame i STATE_SERIAL_RT
  ERR_SEQ_GAP           = 0x08
};

enum PuckColor : uint8_t {
  COLOR_NONE            = 0,
  COLOR_RED             = 1,
  COLOR_GREEN           = 2,
  COLOR_BLUE            = 3,
  COLOR_METAL           = 4
};

#pragma pack(push, 1)
struct CommandFrame16B {
  uint8_t  sof[2];      // 0xAA, 0x55
  uint8_t  seq;         // 0..255 sekvensnummer
  uint8_t  mode_cmd;    // CommandMode
  int16_t  payload[5];  // [0]=target_mm_s*100, [1]=stop_on_detect, [2..4]=reserveret
  uint16_t crc16;       // CRC-16/CCITT-FALSE over de første 14 bytes
};

struct TelemetryAckFrame16B {
  uint8_t  sof[2];      // 0x55, 0xAA
  uint8_t  seq_echo;    // Echo af seneste sekvensnummer
  uint8_t  state_err;   // Upper nibble: RobotState, Lower nibble: ErrorFlags
  int16_t  telem[4];    // [0]=actual_mm_s*100, [1]=enc_slots, [2]=trig_slot, [3]=(m12_corr<<9)|(metal<<8)|color
  uint16_t loop_jitter_us; // Målt 200 Hz afvigelse på Core 1 (lower 12 bits)
  uint16_t crc16;       // CRC-16/CCITT-FALSE over de første 14 bytes
};
#pragma pack(pop)

// Delt tilstand beskyttet af spinlock mellem Core 0 og Core 1 + separat ISR-spinlock til encoder
static portMUX_TYPE g_mux     = portMUX_INITIALIZER_UNLOCKED;
static portMUX_TYPE g_enc_mux = portMUX_INITIALIZER_UNLOCKED;
static portMUX_TYPE g_div_mux = portMUX_INITIALIZER_UNLOCKED;

static volatile RobotState g_state            = STATE_IDLE;
static volatile uint8_t    g_error_flags      = ERR_NONE;
static volatile uint8_t    g_last_seq         = 0;
static volatile uint32_t   g_last_cmd_us      = 0;
static volatile uint16_t   g_loop_jitter_us   = 0;     // Seneste 5 ms ticks jitter
static volatile uint16_t   g_peak_jitter_us   = 0;     // Maksimal jitter over ALLE mellemliggende 5 ms ticks!

static volatile float      g_target_mm_s      = 0.0f;
static volatile float      g_current_mm_s     = 0.0f;
static volatile float      g_actual_mm_s      = 0.0f;
static volatile uint32_t   g_enc_pulses       = 0;
static volatile uint32_t   g_trigger_slot     = 0;
static volatile uint32_t   g_last_enc_us      = 0;
static volatile float      g_cmd_dist_mm      = 0.0f;
static volatile float      g_belt_travel_mm   = 0.0f;
static volatile bool       g_stop_on_detect     = false;
static volatile bool       g_m12_metal_trig     = false;
static volatile bool       g_m12_rgb_correlated = false;
static volatile bool       g_sensor_occupied    = false;
static volatile bool       g_pipeline_reset_req = false;
static volatile PuckColor  g_last_puck          = COLOR_NONE;

// Rev L1: TMC2209 1-tråds UART (StealthChop2 + StallGuard4 DIAG hardware jam-interrupt + Predictive Maintenance)
static volatile bool       g_tmc_uart_ok        = false;
static volatile bool       g_tmc_stall_latched  = false;
static volatile uint8_t    g_tmc_sgthrs         = 45;    // StallGuard4 tærskel [0..255] (empirisk tune ved fuld last)
static volatile uint16_t   g_tmc_sg_result      = 0;     // Live motorbelastning [0..510] (lavere = højere belastning)
static volatile bool       g_tmc_otpw           = false; // Overtemperatur-forvarsel fra DRV_STATUS (bit 0)
static volatile uint32_t   g_motor_start_ms     = 0;     // 250 ms opstarts-blanking mod breakaway-spids

// Valgfri MG996R aktiv sorterings-diverter (CONV_OPT_05 ved X = 175.0 mm, +40.0 mm nedstrøms M12)
static volatile bool       g_diverter_pending      = false;
static volatile bool       g_diverter_active       = false;
static volatile float      g_diverter_trig_pos_mm  = 0.0f;
static volatile bool       g_diverter_estop_locked = false;

#if USE_MG996R_DIVERTER
static inline void write_diverter_pwm_raw(uint32_t duty) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcWrite(PIN_DIVERTER_PWM, duty);
#else
  ledcWrite(2, duty);
#endif
}

static void disable_diverter_pwm() {
  // Atomisk tvær-kerne lås + øjeblikkelig PWM-afbrydelse (duty = 0) under g_div_mux,
  // så en igangværende Core 0 sensor-opgave ALDRIG kan genaktivere PWM efter nødstop!
  portENTER_CRITICAL(&g_div_mux);
  g_diverter_estop_locked = true;
  write_diverter_pwm_raw(0);
  portEXIT_CRITICAL(&g_div_mux);
}

static void release_diverter_estop_to_home() {
  if (digitalRead(PIN_ESTOP_NC) == HIGH) {
    disable_diverter_pwm();
    return;
  }
  const uint32_t home_duty = static_cast<uint32_t>(roundf((1000.0f / 20000.0f) * 16384.0f));
  portENTER_CRITICAL(&g_div_mux);
  if (g_state == STATE_ESTOP || digitalRead(PIN_ESTOP_NC) == HIGH) {
    g_diverter_estop_locked = true;
    write_diverter_pwm_raw(0);
  } else {
    g_diverter_estop_locked = false;
    write_diverter_pwm_raw(home_duty);
  }
  portEXIT_CRITICAL(&g_div_mux);
}

static void set_diverter_angle_deg(float deg) {
  float clamped = constrain(deg, 0.0f, 90.0f);
  float pulse_us = 1000.0f + (clamped / 90.0f) * 1000.0f; // 0° = 1000 us (hvile mod +X langs -Y-vangen), 65° = 1722 us (lukket skrå afvisningsport)
  uint32_t duty = static_cast<uint32_t>(roundf((pulse_us / 20000.0f) * 16384.0f));
  // Hele sikkerhedstjekket og selve hardware-skrivningen udføres atomisk under samme spinlock (g_div_mux)!
  portENTER_CRITICAL(&g_div_mux);
  if (g_diverter_estop_locked || g_state == STATE_ESTOP || digitalRead(PIN_ESTOP_NC) == HIGH) {
    g_diverter_estop_locked = true;
    write_diverter_pwm_raw(0);
  } else {
    write_diverter_pwm_raw(duty);
  }
  portEXIT_CRITICAL(&g_div_mux);
}
#endif

static uint8_t tmc2209_crc8(const uint8_t* data, size_t len) {
  uint8_t crc = 0;
  for (size_t i = 0; i < len; ++i) {
    uint8_t cur = data[i];
    for (uint8_t b = 0; b < 8; ++b) {
      if ((crc >> 7) ^ (cur & 0x01)) {
        crc = static_cast<uint8_t>((crc << 1) ^ 0x07);
      } else {
        crc <<= 1;
      }
      cur >>= 1;
    }
  }
  return crc;
}

static void tmc2209_write_reg(uint8_t reg, uint32_t val) {
  uint8_t buf[8] = {
    0x05, 0x00, static_cast<uint8_t>(reg | 0x80),
    static_cast<uint8_t>((val >> 24) & 0xFF),
    static_cast<uint8_t>((val >> 16) & 0xFF),
    static_cast<uint8_t>((val >> 8) & 0xFF),
    static_cast<uint8_t>(val & 0xFF),
    0x00
  };
  buf[7] = tmc2209_crc8(buf, 7);
  Serial2.write(buf, 8);
  Serial2.flush();
  delay(2);
  while (Serial2.available() > 0) { (void)Serial2.read(); } // Tøm 1-tråds ekko
}

static bool tmc2209_read_reg(uint8_t reg, uint32_t& out_val) {
  while (Serial2.available() > 0) { (void)Serial2.read(); }
  uint8_t req[4] = { 0x05, 0x00, static_cast<uint8_t>(reg & 0x7F), 0x00 };
  req[3] = tmc2209_crc8(req, 3);
  Serial2.write(req, 4);
  Serial2.flush();
  uint8_t rx[12];
  size_t got = 0;
  uint32_t t0 = millis();
  while (got < 12 && (millis() - t0) < 12) {
    if (Serial2.available() > 0) {
      rx[got++] = static_cast<uint8_t>(Serial2.read());
    }
  }
  if (got < 12) return false;
  // De første 4 bytes er vores eget ekko; svar-datagram er rx[4..11]
  const uint8_t* rep = &rx[4];
  if (rep[0] != 0x05 || rep[1] != 0xFF || rep[2] != (reg & 0x7F)) return false;
  if (tmc2209_crc8(rep, 7) != rep[7]) return false;
  out_val = (static_cast<uint32_t>(rep[3]) << 24) | (static_cast<uint32_t>(rep[4]) << 16) |
            (static_cast<uint32_t>(rep[5]) << 8)  | static_cast<uint32_t>(rep[6]);
  return true;
}

static void init_tmc2209_uart() {
  Serial2.begin(115200, SERIAL_8N1, PIN_TMC_UART_RX, PIN_TMC_UART_TX);
  delay(5);
  uint32_t ioin = 0;
  if (tmc2209_read_reg(0x06, ioin) && ((ioin >> 24) == 0x21)) {
    g_tmc_uart_ok = true;
    // GCONF (0x00): pdn_disable=1 (bit6), mstep_reg_select=1 (bit7), multistep_filt=1 (bit8), en_SpreadCycle=0 (StealthChop2!)
    tmc2209_write_reg(0x00, 0x000001C0UL);
    // IHOLD_IRUN (0x10): IHOLD=6 (~280 mA kold holdestrøm), IRUN=16 (~750 mA RMS), IHOLDDELAY=6
    tmc2209_write_reg(0x10, (6UL << 16) | (16UL << 8) | 6UL);
    // TPWMTHRS (0x13) = 0 -> bliv i lydløs StealthChop2 (påkrævet for StallGuard4!)
    tmc2209_write_reg(0x13, 0UL);
    // TCOOLTHRS (0x14) = 0xFFFFF -> aktivér StallGuard4 DIAG ved bevægelse
    tmc2209_write_reg(0x14, 0x000FFFFFUL);
    // COOLCONF (0x42) = 0 -> hold CoolStep FRA (semin=0), så SGTHRS aldrig drifter under jam-overvågning!
    tmc2209_write_reg(0x42, 0UL);
    // SGTHRS (0x40): StallGuard4 jam-tærskel
    tmc2209_write_reg(0x40, static_cast<uint32_t>(g_tmc_sgthrs));
    // CHOPCONF (0x6C): 16x microstepping (MRES=4 -> bits 24..27) + 256x intpol (bit 28) + TOFF=3
    tmc2209_write_reg(0x6C, 0x14000053UL);
  } else {
    g_tmc_uart_ok = false; // Falder problemfrit tilbage til klassisk STEP/DIR/Vref hvis UART ikke er forbundet
  }
}

void IRAM_ATTR on_tmc_stall_isr() {
  // Ignorér 250 ms opstarts-transient ved motor-breakaway
  if ((millis() - g_motor_start_ms) < 250UL) {
    return;
  }
  if (fabsf(g_current_mm_s) >= 15.0f && g_state != STATE_ESTOP) {
    digitalWrite(PIN_EN, HIGH); // Øjeblikkeligt hardware-stop af TMC2209!
    g_tmc_stall_latched = true;
  }
}

// Ringbuffer til 25.0 mm pipelined RGB (X=110.0) -> M12 (X=135.0) emnekorrelation
struct PuckPipelineEntry {
  bool      valid;
  uint32_t  rgb_slot;
  float     rgb_pos_mm;
  PuckColor color;
};

struct PuckPipelineQueue {
  static constexpr size_t CAP = 8;
  PuckPipelineEntry entries[CAP];
  size_t            head;
  size_t            count;
  bool              prev_rgb_active;
  bool              prev_m12_active;
};

static PuckPipelineQueue g_puck_pipeline = {};

static void reset_puck_pipeline(PuckPipelineQueue& pq) {
  for (size_t i = 0; i < PuckPipelineQueue::CAP; ++i) {
    pq.entries[i] = {false, 0, 0.0f, COLOR_NONE};
  }
  pq.head            = 0;
  pq.count           = 0;
  pq.prev_rgb_active = false;
  pq.prev_m12_active = false;
}

static void push_puck_pipeline(PuckPipelineQueue& pq, uint32_t slot, float pos_mm, PuckColor color) {
  if (pq.count == PuckPipelineQueue::CAP) {
    pq.entries[pq.head].valid = false;
    pq.head = (pq.head + 1) % PuckPipelineQueue::CAP;
    pq.count--;
  }
  size_t tail = (pq.head + pq.count) % PuckPipelineQueue::CAP;
  pq.entries[tail] = {true, slot, pos_mm, color};
  pq.count++;
}

static uint32_t read_enc_snapshot(float* actual_mm_s_out = nullptr, uint32_t* last_enc_us_out = nullptr) {
  portENTER_CRITICAL(&g_enc_mux);
  uint32_t slots = g_enc_pulses;
  if (actual_mm_s_out != nullptr) {
    *actual_mm_s_out = g_actual_mm_s;
  }
  if (last_enc_us_out != nullptr) {
    *last_enc_us_out = g_last_enc_us;
  }
  portEXIT_CRITICAL(&g_enc_mux);
  return slots;
}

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
// 4. INTERRUPT SERVICE ROUTINE FOR 20-SLIDS ENCODER (CONV_08)
// ============================================================================
void IRAM_ATTR on_encoder_slot_isr() {
  uint32_t now_us = micros();
  portENTER_CRITICAL_ISR(&g_enc_mux);
  uint32_t dt_us  = now_us - g_last_enc_us;
  if (dt_us > 4000) { // Debounce (> 4.0 ms svarer til < 2250 mm/s ved 9.00 mm/spalte)
    g_enc_pulses++;
    g_last_enc_us = now_us;
    g_actual_mm_s = (MM_PER_ENC_SLOT * 1000000.0f) / static_cast<float>(dt_us);
  }
  portEXIT_CRITICAL_ISR(&g_enc_mux);
}

// ============================================================================
// 5. TCS34725 RGB FARVESENSOR PÅ CONV_07 SENSORBRO (X_LOCAL = 110.0 MM)
// ============================================================================
static bool     g_tcs_present = false;
static uint16_t g_tcs_c_black = 180;
static float    g_tcs_r_scale = 1.0f;
static float    g_tcs_g_scale = 1.0f;
static float    g_tcs_b_scale = 1.0f;

static void tcs_write8(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(TCS34725_I2C_ADDR);
  Wire.write(0x80 | reg);
  Wire.write(val);
  Wire.endTransmission();
}

static uint16_t tcs_read16(uint8_t reg, bool* ok = nullptr) {
  Wire.beginTransmission(TCS34725_I2C_ADDR);
  Wire.write(0xA0 | reg); // 0x80 CMD + 0x20 Auto-Increment protocol (TCS34725 datasheet p. 21)
  if (Wire.endTransmission(false) != 0) {
    if (ok != nullptr) {
      *ok = false;
    }
    return 0;
  }
  uint8_t got = Wire.requestFrom(TCS34725_I2C_ADDR, static_cast<uint8_t>(2));
  if (got < 2 || Wire.available() < 2) {
    while (Wire.available() > 0) {
      (void)Wire.read();
    }
    if (ok != nullptr) {
      *ok = false;
    }
    return 0;
  }
  uint16_t lo = static_cast<uint16_t>(Wire.read());
  uint16_t hi = static_cast<uint16_t>(Wire.read());
  if (ok != nullptr) {
    *ok = true;
  }
  return static_cast<uint16_t>((hi << 8) | lo);
}

static void init_tcs34725() {
  Wire.beginTransmission(TCS34725_I2C_ADDR);
  if (Wire.endTransmission() == 0) {
    g_tcs_present = true;
    tcs_write8(0x01, 0xEB); // ATIME = 50 ms integration time
    tcs_write8(0x0F, 0x01); // CONTROL = 4x gain
    tcs_write8(0x00, 0x03); // ENABLE = PON | AEN
  }
}

static void calibrate_tcs_white_reference() {
  if (!g_tcs_present) {
    return;
  }
  bool ok_c = false, ok_r = false, ok_g = false, ok_b = false;
  uint16_t c = tcs_read16(0x14, &ok_c);
  uint16_t r = tcs_read16(0x16, &ok_r);
  uint16_t g = tcs_read16(0x18, &ok_g);
  uint16_t b = tcs_read16(0x1A, &ok_b);
  if (ok_c && ok_r && ok_g && ok_b && c > 200 && r > 0 && g > 0 && b > 0) {
    float mean_rgb = (static_cast<float>(r) + static_cast<float>(g) + static_cast<float>(b)) / 3.0f;
    g_tcs_r_scale  = mean_rgb / static_cast<float>(r);
    g_tcs_g_scale  = mean_rgb / static_cast<float>(g);
    g_tcs_b_scale  = mean_rgb / static_cast<float>(b);
  }
}

static PuckColor classify_rgb_sensor() {
  if (!g_tcs_present) {
    return COLOR_NONE;
  }
  bool ok_c = false, ok_r = false, ok_g = false, ok_b = false;
  uint16_t c = tcs_read16(0x14, &ok_c);
  uint16_t r = tcs_read16(0x16, &ok_r);
  uint16_t g = tcs_read16(0x18, &ok_g);
  uint16_t b = tcs_read16(0x1A, &ok_b);
  if (!ok_c || !ok_r || !ok_g || !ok_b || c < g_tcs_c_black) {
    return COLOR_NONE; // Ingen puck under sensorbroen (eller I2C-læsefejl)
  }
  float rf = static_cast<float>(r) * g_tcs_r_scale;
  float gf = static_cast<float>(g) * g_tcs_g_scale;
  float bf = static_cast<float>(b) * g_tcs_b_scale;
  if (rf > gf * 1.35f && rf > bf * 1.35f) return COLOR_RED;
  if (gf > rf * 1.25f && gf > bf * 1.20f) return COLOR_GREEN;
  if (bf > rf * 1.25f && bf > gf * 1.15f) return COLOR_BLUE;
  return COLOR_NONE;
}

// ============================================================================
// 6. CORE 1: 200 HZ HARD REAL-TIME STEPPER HARDWARE-TIMER & SLIP-DETEKTOR
// ============================================================================
struct MotionButtonContext {
  bool     initialized          = false;
  bool     prev_raw_btn         = HIGH;
  bool     debounced_btn        = HIGH;
  uint32_t last_raw_change_ms   = 0;
  uint32_t btn_low_since_ms     = 0;
  bool     btn_hold_reset_fired = false;
  bool     btn_armed_for_reset  = false;
};

static void step_motion_control_tick(
    uint32_t now_us,
    uint32_t now_ms,
    uint16_t abs_jitter_us,
    bool estop_nc_high,
    bool raw_btn,
    MotionButtonContext& ctx,
    RobotState& st_snap,
    float& speed_snap) {
  if (!ctx.initialized) {
    ctx.prev_raw_btn       = raw_btn;
    ctx.debounced_btn      = raw_btn;
    ctx.last_raw_change_ms = now_ms;
    ctx.initialized        = true;
  }
  if (raw_btn != ctx.prev_raw_btn) {
    ctx.prev_raw_btn       = raw_btn;
    ctx.last_raw_change_ms = now_ms;
  }
  bool prev_debounced = ctx.debounced_btn;
  if ((now_ms - ctx.last_raw_change_ms) >= BTN_DEBOUNCE_MS) {
    ctx.debounced_btn = ctx.prev_raw_btn;
  }
  bool btn_edge = (ctx.debounced_btn == LOW && prev_debounced == HIGH);

  // Læs encoder-snapshot sikkert under g_enc_mux (ingen indlejrede spinlocks)
  portENTER_CRITICAL(&g_enc_mux);
  if (now_us - g_last_enc_us > 350000UL) {
    g_actual_mm_s = 0.0f;
  }
  uint32_t enc_slots_snap = g_enc_pulses;
  portEXIT_CRITICAL(&g_enc_mux);

  portENTER_CRITICAL(&g_mux);
  g_loop_jitter_us = abs_jitter_us;
  if (abs_jitter_us > g_peak_jitter_us) {
    g_peak_jitter_us = abs_jitter_us;
  }
  int32_t cmd_age_us = static_cast<int32_t>(now_us - g_last_cmd_us);

  // Firmwarebaseret NC-stop (GPIO 33, ikke ISO 13849-1 hardware fail-safe): ubetinget overvåget fra tick 0; forud-holdt knap kan aldrig nulstille
  if (estop_nc_high) {
    g_state                  = STATE_ESTOP;
    g_current_mm_s           = 0.0f;
    ctx.btn_armed_for_reset  = false;
    ctx.btn_low_since_ms     = 0;
    ctx.btn_hold_reset_fired = false;
  } else if (g_state == STATE_ESTOP) {
    g_current_mm_s = 0.0f;
    if (ctx.debounced_btn == HIGH) {
      // Kræv at knappen er set sluppet (HIGH) mens NC-kredsen er sluttet før >= 2000 ms reset kan armeres
      ctx.btn_armed_for_reset  = true;
      ctx.btn_low_since_ms     = 0;
      ctx.btn_hold_reset_fired = false;
    } else if (ctx.btn_armed_for_reset) {
      if (ctx.btn_low_since_ms == 0) {
        ctx.btn_low_since_ms = now_ms;
      } else if (!ctx.btn_hold_reset_fired && (now_ms - ctx.btn_low_since_ms >= ESTOP_RESET_HOLD_MS)) {
        // SAFE_01: Reset til sikker STATE_IDLE (0.0 mm/s — aldrig auto-start ved E-STOP frigivelse)
        g_state                  = STATE_IDLE;
        g_target_mm_s            = 0.0f;
        g_current_mm_s           = 0.0f;
        g_error_flags            = ERR_NONE;
        g_tmc_stall_latched      = false;
        g_cmd_dist_mm            = static_cast<float>(enc_slots_snap) * MM_PER_ENC_SLOT;
        ctx.btn_hold_reset_fired = true;
        ctx.btn_armed_for_reset  = false;
      }
    }
  } else {
    ctx.btn_armed_for_reset  = false;
    ctx.btn_low_since_ms     = 0;
    ctx.btn_hold_reset_fired = false;
  }

  // Fysisk Manual Override må ALDRIG omgå et låst STATE_ESTOP (0x0F) eller låst båndslip-fejl (ERR_BELT_SLIP)
  if (btn_edge && g_state != STATE_ESTOP &&
      !(g_state == STATE_HOLD_TIMEOUT && (g_error_flags & ERR_BELT_SLIP) != 0)) {
    if (g_state == STATE_IDLE || g_state == STATE_SERIAL_RT ||
        g_state == STATE_LOCAL_JOG || g_state == STATE_HOLD_TIMEOUT) {
      g_state = STATE_MANUAL_OVERRIDE;
    } else if (g_state == STATE_MANUAL_OVERRIDE) {
      g_state = (fabsf(g_target_mm_s) > 0.1f) ? STATE_LOCAL_JOG : STATE_IDLE;
    }
  }

  // 50 ms Deadman Watchdog i STATE_SERIAL_RT (0x01)
  if (g_state == STATE_SERIAL_RT && cmd_age_us > static_cast<int32_t>(WATCHDOG_TIMEOUT_US)) {
    g_state        = STATE_HOLD_TIMEOUT;
    g_error_flags |= ERR_WATCHDOG_TIMEOUT;
  }

  // Bestem ønsket båndhastighed ud fra aktuel tilstand
  float desired_mm_s = 0.0f;
  if (g_state == STATE_SERIAL_RT || g_state == STATE_LOCAL_JOG) {
    desired_mm_s = g_target_mm_s;
    if (g_stop_on_detect && g_sensor_occupied) {
      desired_mm_s = 0.0f;
    }
  } else if (g_state == STATE_MANUAL_OVERRIDE) {
    desired_mm_s = LOCAL_JOG_MM_S;
  }

  // Trapez-accelerationsrampe (150 mm/s^2 = 0.75 mm/s pr. 5 ms tick) for bumpless transfer
  if (g_state == STATE_ESTOP) {
    g_current_mm_s = 0.0f;
  } else {
    float diff = desired_mm_s - g_current_mm_s;
    if (fabsf(diff) > 0.75f) {
      g_current_mm_s += (diff > 0.0f) ? 0.75f : -0.75f;
    } else {
      g_current_mm_s = desired_mm_s;
    }
  }

  g_belt_travel_mm += g_current_mm_s * 0.005f;
  if (g_current_mm_s < -0.5f) {
    g_pipeline_reset_req = true; // 25.0 mm RGB->M12 pipeline er kun defineret ved +X fremdrift
  }

  // Rev L1: Hardware TMC2209 StallGuard4 DIAG-interrupt (fastklemning / jam)
  if (g_tmc_stall_latched && g_state != STATE_ESTOP) {
    g_state        = STATE_HOLD_TIMEOUT;
    g_error_flags |= ERR_BELT_SLIP;
    g_current_mm_s = 0.0f;
  }

  // Lukket-sløjfe slip-/blokeringsdetektion mellem TMC2209 stepper og 20-slids encoder (CONV_08)
  float abs_speed = fabsf(g_current_mm_s);
  if (abs_speed >= 1.0f && g_state != STATE_ESTOP && g_state != STATE_HOLD_TIMEOUT) {
    if (g_motor_start_ms == 0) {
      g_motor_start_ms = now_ms;
    }
    g_cmd_dist_mm += abs_speed * 0.005f;
    float enc_dist_mm = static_cast<float>(enc_slots_snap) * MM_PER_ENC_SLOT;
    if (fabsf(g_cmd_dist_mm - enc_dist_mm) > SLIP_THRESHOLD_MM) {
      g_state        = STATE_HOLD_TIMEOUT;
      g_error_flags |= ERR_BELT_SLIP;
      g_current_mm_s = 0.0f;
    }
  } else {
    g_motor_start_ms = 0;
  }

  st_snap    = g_state;
  speed_snap = g_current_mm_s;
  portEXIT_CRITICAL(&g_mux);
}

static void ConveyorMotionTask(void* pvParameters) {
  (void)pvParameters;
  TickType_t last_wake_tick = xTaskGetTickCount();
  const TickType_t period_ticks = pdMS_TO_TICKS(5); // Eksakt 5.000 ms = 200 Hz
  uint32_t prev_loop_us = micros();
  MotionButtonContext btn_ctx;

  for (;;) {
    vTaskDelayUntil(&last_wake_tick, period_ticks);

    uint32_t now_us = micros();
    uint32_t now_ms = millis();
    uint32_t dt_us  = now_us - prev_loop_us;
    prev_loop_us    = now_us;
    int32_t jitter  = static_cast<int32_t>(dt_us) - static_cast<int32_t>(CONTROL_PERIOD_US);
    // Beregn |jitter| i 32-bit og MÆT før indsnævring til uint16_t (ingen wrap-around: 70.536 µs -> 0xFFFF, ikke 0 µs!)
    const uint32_t abs_jitter_u32 = static_cast<uint32_t>(jitter < 0 ? -static_cast<int64_t>(jitter) : static_cast<int64_t>(jitter));
    uint16_t abs_jitter_us = (abs_jitter_u32 > 0xFFFFu) ? static_cast<uint16_t>(0xFFFFu) : static_cast<uint16_t>(abs_jitter_u32);

    bool estop_nc_high = (digitalRead(PIN_ESTOP_NC) == HIGH);
    bool raw_btn       = (digitalRead(PIN_OVERRIDE_BTN) == HIGH);

    RobotState st_snap = STATE_IDLE;
    float speed_snap   = 0.0f;
    step_motion_control_tick(
        now_us, now_ms, abs_jitter_us, estop_nc_high, raw_btn, btn_ctx, st_snap, speed_snap);

    // Krystalstabil hardware-timer step-generering via ESP32 LEDC periferi (kun opdater ved frekvensskift -> 0 jitter!)
    static uint32_t prev_step_hz = 0;
    static bool prev_motion_estop = false;
    uint32_t target_hz = 0;
    if (st_snap == STATE_ESTOP || fabsf(speed_snap) < 0.5f) {
      target_hz = 0;
      digitalWrite(PIN_EN, (st_snap == STATE_ESTOP) ? HIGH : LOW);
    } else {
      digitalWrite(PIN_EN, LOW);
      digitalWrite(PIN_DIR, (speed_snap >= 0.0f) ? HIGH : LOW);
      target_hz = static_cast<uint32_t>(roundf(fabsf(speed_snap) * STEPS_PER_MM));
    }
#if USE_MG996R_DIVERTER
    // Ubetinget atomisk hardware-afbrydelse på hvert 5 ms tick under STATE_ESTOP + sikker frigivelse ved aktiv reset
    if (st_snap == STATE_ESTOP) {
      disable_diverter_pwm();
      prev_motion_estop = true;
    } else if (prev_motion_estop) {
      release_diverter_estop_to_home();
      prev_motion_estop = false;
    }
#endif
    if (target_hz != prev_step_hz) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
      ledcWriteTone(PIN_STEP, target_hz);
#else
      ledcWriteTone(0, target_hz);
#endif
      prev_step_hz = target_hz;
    }
  }
}

// ============================================================================
// 7. CORE 0: SENSORBRO (X=110/135 MM, 25 MM C-C) & 16-BYTE BINÆR + JSON PROTOKOL
// ============================================================================
static const char* color_to_str(PuckColor c) {
  switch (c) {
    case COLOR_RED:   return "RED";
    case COLOR_GREEN: return "GREEN";
    case COLOR_BLUE:  return "BLUE";
    case COLOR_METAL: return "METAL";
    default:          return "NONE";
  }
}

static const char* state_to_str(RobotState s) {
  switch (s) {
    case STATE_IDLE:            return "IDLE";
    case STATE_SERIAL_RT:       return "AUTO_SERIAL_RT";
    case STATE_LOCAL_JOG:       return "LOCAL_JOG";
    case STATE_MANUAL_OVERRIDE: return "MANUAL_OVERRIDE";
    case STATE_HOLD_TIMEOUT:    return "HOLD_TIMEOUT_OR_SLIP";
    case STATE_ESTOP:           return "ESTOP_LATCHED";
    default:                    return "UNKNOWN";
  }
}

static void send_json_status() {
  RobotState st;
  uint8_t err;
  uint16_t jitter;
  float tgt, act = 0.0f, slip_mm;
  uint32_t slots = read_enc_snapshot(&act), trig;
  bool metal, corr;
  PuckColor puck;

  bool div_act;

  portENTER_CRITICAL(&g_mux);
  st      = g_state;
  err     = g_error_flags;
  jitter  = g_loop_jitter_us;
  tgt     = g_target_mm_s;
  slip_mm = fabsf(g_cmd_dist_mm - static_cast<float>(slots) * MM_PER_ENC_SLOT);
  trig    = g_trigger_slot;
  metal   = g_m12_metal_trig;
  corr    = g_m12_rgb_correlated;
  puck    = g_last_puck;
  div_act = g_diverter_active;
  portEXIT_CRITICAL(&g_mux);

  Serial.printf(
      "{\"rev\":\"L1\",\"pkg\":\"Conveyor_%dmm_C%d\",\"chain_links\":%u,\"gear_ratio\":%.1f,\"state\":\"%s\",\"err\":%u,\"jitter_us\":%u,"
      "\"target_mm_s\":%.2f,\"actual_mm_s\":%.2f,\"slip_mm\":%.2f,\"enc_slots\":%lu,\"trig_slot\":%lu,"
      "\"m12_metal\":%s,\"m12_correlated\":%s,\"puck\":\"%s\",\"diverter\":%s,"
      "\"tmc_uart\":%s,\"tmc_sg_load\":%u,\"tmc_sgthrs\":%u,\"tmc_stall\":%s,\"tmc_otpw\":%s}\r\n",
      static_cast<int>(CONVEYOR_VERSION_MM), static_cast<int>(CONVEYOR_VERSION_MM - 60),
      static_cast<unsigned>(CONV_CHAIN_LINKS), static_cast<double>(CONV_GEAR_RATIO),
      state_to_str(st), static_cast<unsigned>(err), static_cast<unsigned>(jitter),
      tgt, act, slip_mm, static_cast<unsigned long>(slots), static_cast<unsigned long>(trig),
      metal ? "true" : "false", corr ? "true" : "false", color_to_str(puck), div_act ? "true" : "false",
      g_tmc_uart_ok ? "true" : "false", static_cast<unsigned>(g_tmc_sg_result),
      static_cast<unsigned>(g_tmc_sgthrs), g_tmc_stall_latched ? "true" : "false",
      g_tmc_otpw ? "true" : "false");
}

static void send_telemetry_ack() {
  TelemetryAckFrame16B ack;
  ack.sof[0] = 0x55;
  ack.sof[1] = 0xAA;

  float act = 0.0f;
  uint32_t slots = read_enc_snapshot(&act);

  portENTER_CRITICAL(&g_mux);
  ack.seq_echo  = g_last_seq;
  ack.state_err = (static_cast<uint8_t>(g_state & 0x0F) << 4) | (g_error_flags & 0x0F);
  ack.telem[0]  = static_cast<int16_t>(roundf(act * 100.0f));
  ack.telem[1]  = static_cast<int16_t>(slots & 0x7FFF);
  ack.telem[2]  = static_cast<int16_t>(g_trigger_slot & 0x7FFF);
  ack.telem[3]  = static_cast<int16_t>((g_m12_rgb_correlated ? 0x0200 : 0x0000) |
                                       (g_m12_metal_trig ? 0x0100 : 0x0000) |
                                       (static_cast<uint8_t>(g_last_puck) & 0xFF));
  // Rapportér worst-case maksimal jitter på tværs af SAMTLIGE 5 ms kontrolticks siden forrige ACK, og nulstil til aktuel tick!
  uint16_t worst_jitter = (g_peak_jitter_us > g_loop_jitter_us) ? g_peak_jitter_us : g_loop_jitter_us;
  g_peak_jitter_us = g_loop_jitter_us;
  ack.loop_jitter_us = (worst_jitter > 0x0FFF) ? 0x0FFF : worst_jitter;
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

  bool hw_estop_open = (digitalRead(PIN_ESTOP_NC) == HIGH);

  if (frame.mode_cmd == CMD_HOME && !hw_estop_open) {
    portENTER_CRITICAL(&g_enc_mux);
    g_enc_pulses  = 0;
    g_actual_mm_s = 0.0f;
    g_last_enc_us = 0;
    portEXIT_CRITICAL(&g_enc_mux);
  }
  uint32_t enc_slots_snap = read_enc_snapshot();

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
      g_state            = STATE_ESTOP;
      g_current_mm_s     = 0.0f;
      g_diverter_pending = false;
      g_diverter_active  = false;
    }
    portEXIT_CRITICAL(&g_mux);
#if USE_MG996R_DIVERTER
    disable_diverter_pwm();
#endif
    send_telemetry_ack();
    return;
  }

  // Låst båndslip-fejl (ERR_BELT_SLIP): bloker ALLE kørsels-frames (inkl. CMD_SWITCH_LOCAL) indtil CMD_RESUME_AUTO, CMD_HOME eller CMD_ESTOP
  if (g_state == STATE_HOLD_TIMEOUT && (g_error_flags & ERR_BELT_SLIP) != 0 &&
      frame.mode_cmd != CMD_RESUME_AUTO &&
      frame.mode_cmd != CMD_HOME &&
      frame.mode_cmd != CMD_ESTOP) {
    portEXIT_CRITICAL(&g_mux);
    send_telemetry_ack();
    return;
  }

  // Latched MANUAL_OVERRIDE (0x03): Ignorerer AUTO-frames indtil CMD_RESUME_AUTO (0x05), CMD_HOME (0x04) eller CMD_ESTOP (0xFF)
  if (g_state == STATE_MANUAL_OVERRIDE &&
      frame.mode_cmd != CMD_RESUME_AUTO &&
      frame.mode_cmd != CMD_HOME &&
      frame.mode_cmd != CMD_SWITCH_LOCAL &&
      frame.mode_cmd != CMD_ESTOP) {
    portEXIT_CRITICAL(&g_mux);
    send_telemetry_ack();
    return;
  }

  switch (frame.mode_cmd) {
    case CMD_JOINT_DEG_X100:
    case CMD_CONVEYOR_SPEED: {
      if (g_state != STATE_SERIAL_RT) {
        g_cmd_dist_mm = static_cast<float>(enc_slots_snap) * MM_PER_ENC_SLOT;
      }
      g_state          = STATE_SERIAL_RT;
      float req_mm_s   = static_cast<float>(frame.payload[0]) * 0.01f;
      g_target_mm_s    = constrain(req_mm_s, -MAX_SPEED_MM_S, MAX_SPEED_MM_S);
      g_stop_on_detect = (frame.payload[1] != 0);
      break;
    }
    case CMD_SWITCH_LOCAL: {
      g_state       = STATE_LOCAL_JOG;
      g_cmd_dist_mm = static_cast<float>(enc_slots_snap) * MM_PER_ENC_SLOT;
      break;
    }
    case CMD_RESUME_AUTO: {
      g_state             = STATE_SERIAL_RT;
      g_error_flags       &= ~ERR_BELT_SLIP;
      g_tmc_stall_latched = false;
      g_cmd_dist_mm       = static_cast<float>(enc_slots_snap) * MM_PER_ENC_SLOT;
      break;
    }
    case CMD_HOME: {
      g_state              = STATE_SERIAL_RT;
      g_error_flags        = ERR_NONE;
      g_tmc_stall_latched  = false;
      g_peak_jitter_us     = 0;
      g_target_mm_s        = 0.0f;
      g_current_mm_s       = 0.0f;
      g_trigger_slot       = 0;
      g_cmd_dist_mm        = 0.0f;
      g_belt_travel_mm     = 0.0f;
      g_sensor_occupied    = false;
      g_m12_metal_trig     = false;
      g_m12_rgb_correlated = false;
      g_last_puck          = COLOR_NONE;
      g_diverter_pending   = false;
      g_diverter_active    = false;
      g_pipeline_reset_req = false;
      reset_puck_pipeline(g_puck_pipeline);
      break;
    }
    case CMD_ESTOP:
    default: {
      g_state            = STATE_ESTOP;
      g_current_mm_s     = 0.0f;
      g_diverter_pending = false;
      g_diverter_active  = false;
      break;
    }
  }
  const bool entered_estop = (g_state == STATE_ESTOP);
  const bool entered_home  = (frame.mode_cmd == CMD_HOME && !entered_estop);
  portEXIT_CRITICAL(&g_mux);

#if USE_MG996R_DIVERTER
  if (entered_estop) {
    disable_diverter_pwm();
  } else if (entered_home) {
    release_diverter_estop_to_home();
  }
#else
  (void)entered_estop;
  (void)entered_home;
#endif

  send_telemetry_ack();
}

static void process_sensor_pipeline_tick(bool metal_detected, PuckColor rgb_color, PuckPipelineQueue& pq) {
  uint32_t enc_slots_snap = read_enc_snapshot();
  bool diverter_sweep_now = false;

  portENTER_CRITICAL(&g_mux);
  if (g_pipeline_reset_req || g_current_mm_s < -0.5f) {
    reset_puck_pipeline(pq);
    g_diverter_pending   = false;
    g_diverter_active    = false;
    g_pipeline_reset_req = false;
  }
  float belt_pos_mm = g_belt_travel_mm;
  float enc_floor_mm = static_cast<float>(enc_slots_snap) * MM_PER_ENC_SLOT;
  // Encoder-baseret fremdrift bruges kun ved stille/manuel +X test (aldrig under motor-bak)
  if (g_state == STATE_IDLE && g_current_mm_s >= 0.0f && enc_floor_mm > belt_pos_mm + MM_PER_ENC_SLOT) {
    belt_pos_mm      = enc_floor_mm;
    g_belt_travel_mm = belt_pos_mm;
  }

  // 1. Fjern forældede RGB-pucks der har passeret M12 (> 38.0 mm fra X=110.0 uden metaldetektion)
  while (pq.count > 0 && (belt_pos_mm - pq.entries[pq.head].rgb_pos_mm) > SENSOR_CORR_MAX_MM) {
    pq.entries[pq.head].valid = false;
    pq.head = (pq.head + 1) % PuckPipelineQueue::CAP;
    pq.count--;
  }

  // 2. Registrer ny opstrøms RGB-puck ved TCS34725 (X=110.0 mm) i 25.0 mm FIFO-ringbuffer (kun i +X retning)
  bool rgb_active = (rgb_color != COLOR_NONE);
  if (rgb_active && !pq.prev_rgb_active) {
    if (g_current_mm_s >= -0.5f) {
      push_puck_pipeline(pq, enc_slots_snap, belt_pos_mm, rgb_color);
    }
    g_trigger_slot       = enc_slots_snap;
    g_last_puck          = rgb_color;
    g_m12_metal_trig     = false;
    g_m12_rgb_correlated = false;
  }
  pq.prev_rgb_active = rgb_active;

  // 3. Nedstrøms M12 induktiv flanke (X=135.0 mm): korreler med RGB-puck rejst 12.0..38.0 mm (nom. 25.0 mm)
  if (metal_detected && !pq.prev_m12_active) {
    size_t matched_offset = PuckPipelineQueue::CAP;
    for (size_t i = 0; i < pq.count; ++i) {
      size_t idx = (pq.head + i) % PuckPipelineQueue::CAP;
      float traveled_mm = belt_pos_mm - pq.entries[idx].rgb_pos_mm;
      if (pq.entries[idx].valid && traveled_mm >= SENSOR_CORR_MIN_MM && traveled_mm <= SENSOR_CORR_MAX_MM) {
        matched_offset = i;
        break;
      }
    }
    if (matched_offset < PuckPipelineQueue::CAP) {
      for (size_t k = 0; k <= matched_offset && pq.count > 0; ++k) {
        pq.entries[pq.head].valid = false;
        pq.head = (pq.head + 1) % PuckPipelineQueue::CAP;
        pq.count--;
      }
      g_m12_rgb_correlated = true;
    } else {
      g_m12_rgb_correlated = false; // Standalone / ukorreleret M12-event
    }
    g_m12_metal_trig = true;
    g_trigger_slot   = enc_slots_snap;
    g_last_puck      = COLOR_METAL;
    if (USE_MG996R_DIVERTER && g_current_mm_s >= 0.0f && g_state != STATE_ESTOP) {
      g_diverter_pending     = true;
      g_diverter_trig_pos_mm = belt_pos_mm;
    }
  } else if (!metal_detected && !rgb_active) {
    g_m12_metal_trig     = false;
    g_m12_rgb_correlated = false;
  }
  pq.prev_m12_active = metal_detected;
  g_sensor_occupied  = (metal_detected || rgb_active);

  // 4. Valgfri MG996R Diverter (CONV_OPT_05 ved X = 175.0 mm, +40.0 mm nedstrøms M12)
  const bool in_estop = (g_state == STATE_ESTOP);
  if (in_estop || !USE_MG996R_DIVERTER) {
    g_diverter_pending = false;
    g_diverter_active  = false;
  } else if (g_diverter_pending) {
    // Skrå 65° afvisningsport (IKKE en tværgående bom): lukkes FØR pucken når armens svingfelt (X >= 175 mm),
    // og holdes lukket mens båndet fører pucken langs armen til spidsen (216, +26) og ud over OPT_05c-indløbet.
    float dist_after_m12 = belt_pos_mm - g_diverter_trig_pos_mm;
    if (dist_after_m12 >= DIVERTER_CLOSE_AFTER_M12_MM && dist_after_m12 <= DIVERTER_OPEN_AFTER_M12_MM) {
      diverter_sweep_now = true;
    } else if (dist_after_m12 > DIVERTER_OPEN_AFTER_M12_MM) {
      g_diverter_pending = false;
    }
    g_diverter_active = diverter_sweep_now;
  } else {
    g_diverter_active = false;
  }
  portEXIT_CRITICAL(&g_mux);

#if USE_MG996R_DIVERTER
  static bool prev_diverter_sweep = false;
  static bool prev_diverter_estop = false;
  if (in_estop) {
    if (!prev_diverter_estop) {
      disable_diverter_pwm();
      prev_diverter_estop = true;
    }
    prev_diverter_sweep = false;
  } else {
    if (prev_diverter_estop || (diverter_sweep_now != prev_diverter_sweep)) {
      set_diverter_angle_deg(diverter_sweep_now ? DIVERTER_GATE_DEG : 0.0f);
      prev_diverter_sweep = diverter_sweep_now;
      prev_diverter_estop = false;
    }
  }
#else
  (void)diverter_sweep_now;
  (void)in_estop;
#endif
}

static void SensorAndCommsTask(void* pvParameters) {
  (void)pvParameters;
  uint8_t rx_buf[sizeof(CommandFrame16B)];
  size_t  rx_idx = 0;
  uint32_t last_sensor_ms = 0;
  uint32_t last_tmc_diag_ms = 0;
  reset_puck_pipeline(g_puck_pipeline);

  for (;;) {
    // 1. Poll M12 (X=135.0 mm) og TCS34725 RGB (X=110.0 mm) hvert 20 ms med 25.0 mm pipeline
    uint32_t now_ms = millis();
    if (now_ms - last_sensor_ms >= 20) {
      last_sensor_ms = now_ms;
      bool metal_detected = (digitalRead(PIN_M12_INDUCT) == LOW);
      PuckColor rgb_color = classify_rgb_sensor();
      process_sensor_pipeline_tick(metal_detected, rgb_color, g_puck_pipeline);
    }

    // 1b. Rev L1: 1 Hz ikke-blokerende Predictive Maintenance telemetri fra TMC2209 UART (SG_RESULT & DRV_STATUS)
    if (g_tmc_uart_ok && (now_ms - last_tmc_diag_ms >= 1000)) {
      last_tmc_diag_ms = now_ms;
      uint32_t sg = 0, drv = 0;
      if (tmc2209_read_reg(0x41, sg)) {
        g_tmc_sg_result = static_cast<uint16_t>(sg & 0x3FF);
      }
      if (tmc2209_read_reg(0x6F, drv)) {
        g_tmc_otpw = ((drv & 0x01UL) != 0);
      }
    }

    // 2. Højhastigheds 16-Byte Binær CRC16 + ASCII Diagnostik Parser (921600 baud)
    while (Serial.available() > 0) {
      uint8_t b = static_cast<uint8_t>(Serial.read());
      if (rx_idx == 0) {
        if (b == 0xAA) {
          rx_buf[rx_idx++] = b;
        } else if (b == '?') {
          send_json_status();
        } else if (b == 'E') {
          portENTER_CRITICAL(&g_mux);
          g_state            = STATE_ESTOP;
          g_current_mm_s     = 0.0f;
          g_diverter_pending = false;
          g_diverter_active  = false;
          portEXIT_CRITICAL(&g_mux);
#if USE_MG996R_DIVERTER
          disable_diverter_pwm();
#endif
          send_json_status();
        } else if (b == 'R') {
          // Eksplicit Reset af Latched E-STOP og slip-fejl til sikker STATE_IDLE (0.0 mm/s)
          if (digitalRead(PIN_ESTOP_NC) != HIGH) {
            uint32_t slots_snap = read_enc_snapshot();
            portENTER_CRITICAL(&g_mux);
            g_state             = STATE_IDLE;
            g_target_mm_s       = 0.0f;
            g_current_mm_s      = 0.0f;
            g_error_flags       = ERR_NONE;
            g_tmc_stall_latched = false;
            g_diverter_pending  = false;
            g_diverter_active   = false;
            g_cmd_dist_mm       = static_cast<float>(slots_snap) * MM_PER_ENC_SLOT;
            portEXIT_CRITICAL(&g_mux);
#if USE_MG996R_DIVERTER
            release_diverter_estop_to_home();
#endif
          }
          send_json_status();
        } else if (b == 'A') {
          // Skift til lokal AUTO, men omgå ALDRIG et låst STATE_ESTOP eller låst ERR_BELT_SLIP
          uint32_t slots_snap = read_enc_snapshot();
          portENTER_CRITICAL(&g_mux);
          if (g_state != STATE_ESTOP &&
              !(g_state == STATE_HOLD_TIMEOUT && (g_error_flags & ERR_BELT_SLIP) != 0)) {
            g_state       = STATE_LOCAL_JOG;
            if (fabsf(g_target_mm_s) < 0.5f) {
              g_target_mm_s = LOCAL_JOG_MM_S;
            }
            g_cmd_dist_mm = static_cast<float>(slots_snap) * MM_PER_ENC_SLOT;
          }
          portEXIT_CRITICAL(&g_mux);
          send_json_status();
        } else if (b == '+') {
          portENTER_CRITICAL(&g_mux);
          g_target_mm_s = constrain(g_target_mm_s + 10.0f, 0.0f, MAX_SPEED_MM_S);
          portEXIT_CRITICAL(&g_mux);
        } else if (b == '-') {
          portENTER_CRITICAL(&g_mux);
          g_target_mm_s = constrain(g_target_mm_s - 10.0f, 0.0f, MAX_SPEED_MM_S);
          portEXIT_CRITICAL(&g_mux);
        } else if (b == 'C') {
          calibrate_tcs_white_reference();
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

  pinMode(PIN_DIR, OUTPUT);
  digitalWrite(PIN_EN, HIGH);
  pinMode(PIN_EN, OUTPUT);

  // Krystalstabil hardware-timer til TMC2209 STEP-pulser (ESP32 Core v2.x & v3.x kompatibel)
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcAttach(PIN_STEP, 1000, 8);
  ledcWriteTone(PIN_STEP, 0);
#else
  ledcSetup(0, 1000, 8);
  ledcAttachPin(PIN_STEP, 0);
  ledcWriteTone(0, 0);
#endif

  pinMode(PIN_ENC_OPTICAL, INPUT);
  pinMode(PIN_M12_INDUCT, INPUT); // GPIO 35 input-only: 10k til 3.3V + Schottky BAT85/1N5819 (V_F ~0.25V) anode@GPIO35, katode@M12-sort + fælles GND
  pinMode(PIN_TMC_DIAG, INPUT);   // Rev L1: TMC2209 DIAG (StallGuard4 hardware jam-interrupt)
  pinMode(PIN_OVERRIDE_BTN, INPUT_PULLUP);
  pinMode(PIN_ESTOP_NC, INPUT_PULLUP);
  if (digitalRead(PIN_ESTOP_NC) == HIGH) {
    portENTER_CRITICAL(&g_mux);
    g_state        = STATE_ESTOP;
    g_current_mm_s = 0.0f;
    portEXIT_CRITICAL(&g_mux);
    digitalWrite(PIN_EN, HIGH);
  }
  pinMode(PIN_STATUS_LED, OUTPUT);
  digitalWrite(PIN_STATUS_LED, HIGH);

#if USE_MG996R_DIVERTER
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcAttachChannel(PIN_DIVERTER_PWM, 50, 14, 2);
#else
  ledcSetup(2, 50, 14);
  ledcAttachPin(PIN_DIVERTER_PWM, 2);
#endif
  if (g_state == STATE_ESTOP) {
    disable_diverter_pwm();
  } else {
    set_diverter_angle_deg(0.0f);
  }
#endif

  attachInterrupt(digitalPinToInterrupt(PIN_ENC_OPTICAL), on_encoder_slot_isr, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_TMC_DIAG), on_tmc_stall_isr, RISING);
#if TMC2209_UART_NATIVE
  init_tmc2209_uart();
#endif

  Wire.begin(21, 22);
  Wire.setClock(400000);
  init_tcs34725();

  // Hardware VSPI-initialisering af W5500-modul (pin/reset klargjort til 3. sem. Ethernet-lab; seriel aktiv)
  pinMode(PIN_W5500_CS, OUTPUT);
  digitalWrite(PIN_W5500_CS, HIGH);
  pinMode(PIN_W5500_RST, OUTPUT);
  digitalWrite(PIN_W5500_RST, LOW);
  delay(2);
  digitalWrite(PIN_W5500_RST, HIGH);
  SPI.begin(PIN_W5500_SCLK, PIN_W5500_MISO, PIN_W5500_MOSI, PIN_W5500_CS);

  xTaskCreatePinnedToCore(ConveyorMotionTask, "ConvMotion200Hz", 4096, nullptr, 24, nullptr, 1);
  xTaskCreatePinnedToCore(SensorAndCommsTask, "ConvSerial921k",  4096, nullptr, 10, nullptr, 0);
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}
