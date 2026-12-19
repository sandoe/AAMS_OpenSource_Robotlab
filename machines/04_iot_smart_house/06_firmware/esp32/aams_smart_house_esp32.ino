/*
 * =============================================================================
 * AAMS CTS/BMS 6-Rums IoT Smart House — ESP32 Firmware (Rev D)
 * =============================================================================
 * Institution : Aarhus Maskinmesterskole (AAMS) — Automationsteknolog 3. sem.
 * Hardware    : ESP32-WROOM-32D DevKit V1 (30-pin) | 12 V DC SELV + 5,00 V Buck
 * Layout      : 6 Rum (Stue, Køkken, Toilet, Gang + Værelse 1 & 2, 340x180 mm)
 * Model Code  : AAMS-IOT-340
 * License     : MIT License (see LICENSE)
 *
 * I2C Bus (SDA=21, SCL=22):
 *   - BH1750 (0x23) : Ambient Light (Lux) in Værelse 1 roof window
 *   - INA219 (0x40) : 12 V Main Bus Voltage, Current, Power (W)
 *   - BME280 (0x76) : Optional I2C Climate Fallback / Barometric Pressure
 *
 * Actuators & Outputs:
 *   - GPIO25 : 4010 12 V HVAC Fan PWM (AOD4184 MOSFET Ch1, Værelse 1)
 *   - GPIO26 : 27 Ohm 10 W Ceramic Heater PWM (AOD4184 MOSFET Ch2, 5.33 W, Stue)
 *   - GPIO32 : SG90 Roof HVAC Damper Servo (0..90 deg)
 *   - GPIO33 : SG90 Motorized Front Door Servo (0..95 deg, Gang)
 *   - GPIO14 : SG90 Motorized Window Servo (0..65 deg, Stue)
 *   - GPIO16 : 20x WS2812B RGB LEDs (6 independent room zones, 60% brightness cap)
 *              via 330 Ohm series resistor + 470 uF decoupling capacitor
 *   - GPIO17 : Active 3.3 V Piezo Alarm Buzzer (Værelse 2 roof)
 *
 * Sensors & Inputs:
 *   - GPIO4  : DHT22 Temperature & Relative Humidity (Stue, 4.7 kOhm pull-up)
 *   - GPIO34 : Water Leak Sensor (ADC1_CH6 — Wi-Fi safe, Toilet)
 *   - GPIO35 : AM312 Digital PIR Occupancy Sensor (input-only, Stue)
 *   - GPIO27 : Magnetic Door Reed Switch (INPUT_PULLUP, LOW = Closed, Gang)
 *   - GPIO13 : Damper Endstop / Manual Override Microswitch (INPUT_PULLUP)
 *
 * Reserved (NOT implemented in this firmware):
 *   - VSPI: GPIO5 (CS), GPIO18 (SCK), GPIO19 (MISO), GPIO23 (MOSI) are kept free
 *     for an OPTIONAL W5500 SPI Ethernet extension. v1 has NO W5500 driver and NO
 *     Ethernet code path: network = Wi-Fi only.
 *
 * Protocols (v1, Wi-Fi only):
 *   - Wi-Fi + MQTT (`aams/house/#`) + Home Assistant Auto-Discovery
 *   - Modbus TCP Server on Port 502 over Wi-Fi (FC01..FC06) with MBAP length framing
 *
 * Safety architecture (read this):
 *   - Sensor read + thermal/leak failsafe run FIRST in every loop() pass, before any
 *     Modbus/MQTT work. MQTT connect is non-blocking-ish (500 ms TCP probe, 1 s
 *     socket timeout, 5 s backoff) -> worst case ~1.5 s stall every 5 s, far below
 *     the 10 s TEMP_SENSOR_TIMEOUT_MS heater cutoff.
 *   - DHT22 measures ROOM AIR only, not the resistor surface. This software cutoff
 *     does NOT replace an independent hardware over-temperature protection
 *     (50-60 C bimetal / PTC / NTC comparator on the resistor), which is required
 *     before unattended operation.
 *
 * Required Arduino Libraries:
 *   - DHT sensor library (Adafruit) + Adafruit Unified Sensor
 *   - Adafruit BME280 Library (optional I2C fallback / pressure)
 *   - BH1750 (Christopher Laws)
 *   - Adafruit INA219
 *   - Adafruit NeoPixel
 *   - ESP32Servo
 *   - PubSubClient
 * =============================================================================
 */

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <Adafruit_BME280.h>
#include <BH1750.h>
#include <Adafruit_INA219.h>
#include <Adafruit_NeoPixel.h>
#include <ESP32Servo.h>

// -----------------------------------------------------------------------------
// 1. Network & MQTT Configuration (Edit for your lab network)
// -----------------------------------------------------------------------------
static const char* WIFI_SSID       = "AAMS-LAB-WIFI";
static const char* WIFI_PASSWORD   = "CHANGE_ME_PASSWORD";
static const char* MQTT_HOST       = "192.168.1.10";
static const uint16_t MQTT_PORT    = 1883;
static const char* MQTT_USER       = "";
static const char* MQTT_PASS       = "";
static const char* DEVICE_ID       = "aams_house_01";
static const char* MQTT_BASE_TOPIC = "aams/house";
static const uint16_t MODBUS_PORT  = 502;

// -----------------------------------------------------------------------------
// 2. Pinout Definitions (Matches house_params.yaml — VSPI 5/18/19/23 FREE!)
// -----------------------------------------------------------------------------
constexpr int PIN_I2C_SDA        = 21;
constexpr int PIN_I2C_SCL        = 22;
constexpr int PIN_DHT22          = 4;   // DHT22 Temp & RH% in Stue (4.7 kOhm pull-up)
constexpr int PIN_FAN_PWM        = 25;  // AOD4184 Ch1 (4010 Fan)
constexpr int PIN_HEATER_PWM     = 26;  // AOD4184 Ch2 (27 Ohm 10W Heater)
constexpr int PIN_SERVO_DAMPER   = 32;  // SG90 Roof Damper (0..90 deg)
constexpr int PIN_SERVO_DOOR     = 33;  // SG90 Front Door in Gang (0..95 deg)
constexpr int PIN_SERVO_WINDOW   = 14;  // SG90 Window in Stue (0..65 deg)
constexpr int PIN_WS2812B        = 16;  // 20x WS2812B via 330 Ohm + 470 uF
constexpr int PIN_BUZZER         = 17;  // Active 3.3 V Piezo
constexpr int PIN_WATER_ADC      = 34;  // ADC1_CH6 (Wi-Fi safe, Toilet)
constexpr int PIN_PIR_OCCUPANCY  = 35;  // AM312 PIR (Stue)
constexpr int PIN_DOOR_REED      = 27;  // INPUT_PULLUP (Gang)
constexpr int PIN_DAMPER_ENDSTOP = 13;  // INPUT_PULLUP (Roof Damper)

constexpr uint8_t DHT_TYPE       = DHT22;
constexpr uint8_t ADDR_BME280    = 0x76;
constexpr uint8_t ADDR_BH1750    = 0x23;
constexpr uint8_t ADDR_INA219    = 0x40;

// 20x WS2812B mapped to 6 independent room zones
// Zone 0: Stue (0..3) | Zone 1: Køkken (4..6) | Zone 2: Toilet (7..8)
// Zone 3: Gang (9..11) | Zone 4: Værelse 1 (12..15) | Zone 5: Værelse 2 (16..19)
constexpr uint8_t NUM_LEDS           = 20;
constexpr uint8_t NUM_ROOMS          = 6;
constexpr uint8_t LED_MAX_BRIGHTNESS = 153;  // 60% firmware cap (153/255) -> <= 0.72 A @ 5V

struct RoomLedZone {
  uint8_t startIdx;
  uint8_t count;
};

constexpr RoomLedZone ROOM_LED_ZONES[NUM_ROOMS] = {
  {  0, 4 },  // Zone 0: Stue (LEDs 0..3)
  {  4, 3 },  // Zone 1: Køkken (LEDs 4..6)
  {  7, 2 },  // Zone 2: Toilet (LEDs 7..8)
  {  9, 3 },  // Zone 3: Gang (LEDs 9..11)
  { 12, 4 },  // Zone 4: Værelse 1 (LEDs 12..15)
  { 16, 4 }   // Zone 5: Værelse 2 (LEDs 16..19)
};

// PWM settings (ESP32 Core 2.x & 3.x compatible)
constexpr uint32_t PWM_FREQ_HZ   = 1000;
constexpr uint8_t  PWM_RES_BITS  = 8;
constexpr uint8_t  CH_FAN_PWM    = 6;   // Timer 3 — avoid timers 0..2 used by ESP32Servo
constexpr uint8_t  CH_HEATER_PWM = 7;

// -----------------------------------------------------------------------------
// 3. Safety & Control Constants
// -----------------------------------------------------------------------------
constexpr float    FAILSAFE_MAX_TEMP_C    = 55.0f;  // Hard thermal shutdown
constexpr uint32_t TEMP_SENSOR_TIMEOUT_MS = 10000;  // Heater cutoff if no valid temp for > 10 s
constexpr uint16_t WATER_LEAK_THRESHOLD   = 1200;   // ADC1 12-bit (0..4095)
constexpr uint32_t CONTROL_PERIOD_MS     = 500;    // 2 Hz PID & sensor loop
// INA219 load shedding: 12 V / 2 A PSU is at its limit with 3 servos stalled at once.
constexpr float    INA_OVERCURRENT_MA     = 1900.0f; // heater forced OFF while exceeded
// Heater duty cap (applies to PID AND manual MQTT/Modbus commands). 60 % = 3.2 W keeps the HOUSE_12a PETG
// support at ~50 C (calc: 04_calculations). 100 % would reach ~69 C (PETG HDT 75 C) — never bypass this cap;
// the independent 60 C thermal fuse on the holder is still REQUIRED for unattended operation.
constexpr uint8_t  HEATER_MAX_PCT        = 60;
constexpr uint32_t DHT_MIN_PERIOD_MS     = 2000;   // DHT22 max 0.5 Hz sampling rate
constexpr uint32_t TELEMETRY_PERIOD_MS   = 2000;   // 0.5 Hz MQTT publish

// PID Parameters for Living Zone / Stue (~1.25 L, 5.33 W heater; tau: see 04_calculations)
struct PidController {
  float kp = 18.0f;
  float ki = 0.25f;
  float kd = 6.0f;
  float integral = 0.0f;
  float prevError = 0.0f;
  float outMin = 0.0f;
  float outMax = static_cast<float>(HEATER_MAX_PCT);

  void reset() {
    integral = 0.0f;
    prevError = 0.0f;
  }

  // Computes heater output [0..100 %] with clamping anti-windup
  float compute(float setpoint, float measured, float dtSec) {
    if (dtSec <= 0.001f) return 0.0f;
    float error = setpoint - measured;
    float pTerm = kp * error;
    float dTerm = kd * (error - prevError) / dtSec;

    // Candidate integral update
    float nextIntegral = integral + (ki * error * dtSec);
    float rawOut = pTerm + nextIntegral + dTerm;

    // Anti-windup clamping: only integrate if not saturating further
    if (rawOut > outMax) {
      rawOut = outMax;
      if (error < 0.0f) integral = nextIntegral;
    } else if (rawOut < outMin) {
      rawOut = outMin;
      if (error > 0.0f) integral = nextIntegral;
    } else {
      integral = nextIntegral;
    }

    prevError = error;
    return rawOut;
  }
};

// -----------------------------------------------------------------------------
// 4. Hardware Objects & Global State
// -----------------------------------------------------------------------------
DHT               dht(PIN_DHT22, DHT_TYPE);
Adafruit_BME280   bme;
BH1750            lightMeter(ADDR_BH1750);
Adafruit_INA219   ina219(ADDR_INA219);
Adafruit_NeoPixel leds(NUM_LEDS, PIN_WS2812B, NEO_GRB + NEO_KHZ800);
Servo             servoDamper;
Servo             servoDoor;
Servo             servoWindow;

WiFiClient        wifiClient;
PubSubClient      mqtt(wifiClient);
WiFiServer        modbusServer(MODBUS_PORT);
WiFiClient        modbusClient;

PidController     heaterPid;

struct HouseState {
  // Sensor availability
  bool dhtOk    = false;
  bool bmeOk    = false;
  bool bh1750Ok = false;
  bool inaOk    = false;

  // Measured process values
  float    tempC = 22.0f;
  float    humidityPct = 45.0f;
  float    pressureHpa = 1013.2f;
  float    lux = 0.0f;
  float    busVoltageV = 12.0f;
  float    currentMa = 0.0f;
  float    powerW = 0.0f;
  uint16_t waterAdc = 0;

  // Digital inputs
  bool pirOccupied = false;
  bool doorClosed = true;
  bool damperEndstopHit = false;

  // Control setpoints & manual overrides
  bool    autoClimate = true;
  bool    autoLighting = true;
  float   tempSetpointC = 26.0f;
  float   luxSetpoint = 250.0f;
  uint8_t fanPct = 0;          // 0..100 %
  uint8_t heaterPct = 0;       // 0..100 %
  uint8_t damperAngle = 0;     // 0..90 deg
  uint8_t doorAngle = 0;       // 0..95 deg (0=closed, 95=open)
  uint8_t windowAngle = 0;     // 0..65 deg (0=closed, 65=open)
  uint8_t ledRoomPct[NUM_ROOMS] = { 0, 0, 0, 0, 0, 0 };  // 0..100 % per room
  bool    buzzerCmd = false;

  // Failsafe & Alarms
  bool          hasValidTemp    = false;
  unsigned long lastValidTempMs = 0;
  bool          tempSensorFault = true;   // Failsafe: block heater until first valid temp reading
  bool          overTempAlarm   = false;
  bool          waterLeakAlarm  = false;
  bool          failsafeLatched = false;
} st;

unsigned long lastControlMs   = 0;
unsigned long lastDhtReadMs   = 0;
unsigned long lastTelemetryMs = 0;
unsigned long lastMqttRetryMs = 0;
bool          haDiscoverySent = false;

// -----------------------------------------------------------------------------
// 5. PWM Helper (ESP32 Arduino Core 2.x & 3.x compatible)
// -----------------------------------------------------------------------------
void setupPwmPin(int pin, uint8_t channel) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcAttachChannel(pin, PWM_FREQ_HZ, PWM_RES_BITS, channel);
#else
  ledcSetup(channel, PWM_FREQ_HZ, PWM_RES_BITS);
  ledcAttachPin(pin, channel);
#endif
}

void writePwmPct(int pin, uint8_t channel, uint8_t pct) {
  if (pct > 100) pct = 100;
  uint32_t duty = (static_cast<uint32_t>(pct) * 255U) / 100U;
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcWrite(pin, duty);
#else
  ledcWrite(channel, duty);
#endif
}

// -----------------------------------------------------------------------------
// 6. Sensor Reading & Failsafe Logic
// -----------------------------------------------------------------------------
void readSensors() {
  unsigned long now = millis();

  // Primary climate sensor: DHT22 on GPIO4 (sampled at <= 0.5 Hz)
  if (now - lastDhtReadMs >= DHT_MIN_PERIOD_MS) {
    lastDhtReadMs = now;
    float t = dht.readTemperature();
    float h = dht.readHumidity();
    bool validT = !isnan(t) && t > -40.0f && t < 125.0f;
    bool validH = !isnan(h) && h >= 0.0f && h <= 100.0f;
    if (validT) {
      st.tempC = t;
      st.hasValidTemp = true;
      st.lastValidTempMs = now;
    }
    if (validH) st.humidityPct = h;
    st.dhtOk = (validT && validH);
  }

  // Optional I2C BME280 (0x76): provides barometric pressure + fallback if DHT22 absent
  if (st.bmeOk) {
    float p = bme.readPressure() / 100.0f;
    if (!isnan(p) && p > 300.0f && p < 1200.0f) st.pressureHpa = p;
    if (!st.dhtOk) {
      float t = bme.readTemperature();
      float h = bme.readHumidity();
      if (!isnan(t) && t > -40.0f && t < 125.0f) {
        st.tempC = t;
        st.hasValidTemp = true;
        st.lastValidTempMs = now;
      }
      if (!isnan(h) && h >= 0.0f && h <= 100.0f) st.humidityPct = h;
    }
  }

  if (st.bh1750Ok) {
    float lx = lightMeter.readLightLevel();
    if (lx >= 0.0f) st.lux = lx;
  }

  if (st.inaOk) {
    st.busVoltageV = ina219.getBusVoltage_V();
    st.currentMa   = ina219.getCurrent_mA();
    st.powerW      = ina219.getPower_mW() / 1000.0f;
  }

  // ADC1_CH6 (GPIO34) is 100% Wi-Fi safe on ESP32
  st.waterAdc         = static_cast<uint16_t>(analogRead(PIN_WATER_ADC));
  st.pirOccupied      = (digitalRead(PIN_PIR_OCCUPANCY) == HIGH);
  st.doorClosed       = (digitalRead(PIN_DOOR_REED) == LOW);
  st.damperEndstopHit = (digitalRead(PIN_DAMPER_ENDSTOP) == LOW);

  // Evaluate hard safety conditions (including temperature sensor loss/timeout)
  st.tempSensorFault = (!st.hasValidTemp) || ((now - st.lastValidTempMs) > TEMP_SENSOR_TIMEOUT_MS);
  st.overTempAlarm   = st.hasValidTemp && (st.tempC > FAILSAFE_MAX_TEMP_C);
  st.waterLeakAlarm  = (st.waterAdc >= WATER_LEAK_THRESHOLD);

  if (st.overTempAlarm || st.waterLeakAlarm) {
    st.failsafeLatched = true;
  }
}

void acknowledgeAlarms() {
  // Only clear latched failsafe if active hazards have returned to safe range
  if (!st.overTempAlarm && !st.waterLeakAlarm) {
    st.failsafeLatched = false;
    st.buzzerCmd = false;
    heaterPid.reset();
  }
}

// -----------------------------------------------------------------------------
// 7. Climate PID, 6-Room Lighting & Actuator Output Stage
// -----------------------------------------------------------------------------
void updateControlAndActuators(float dtSec) {
  if (st.failsafeLatched) {
    // HARD FAILSAFE SHUTDOWN: Heater OFF, Cooling Fan ON (if overtemp), Damper OPEN
    st.heaterPct   = 0;
    heaterPid.reset();
    st.damperAngle = 90;
    st.fanPct      = st.overTempAlarm ? 100 : 0;
    if (st.overTempAlarm) {
      st.windowAngle = 65;
    }
    digitalWrite(PIN_BUZZER, HIGH);

    // Visual red alarm across all 20 WS2812B LEDs (capped at 60% brightness)
    for (uint8_t i = 0; i < NUM_LEDS; ++i) {
      leds.setPixelColor(i, leds.Color(180, 0, 0));
    }
    leds.show();
  } else {
    // Normal Operation
    if (st.autoClimate) {
      float pidOut = heaterPid.compute(st.tempSetpointC, st.tempC, dtSec);
      st.heaterPct = static_cast<uint8_t>(roundf(pidOut));

      // Active cooling & proportional roof damper if above setpoint + 1.0 C
      float overC = st.tempC - st.tempSetpointC;
      if (overC > 1.0f) {
        st.heaterPct = 0;
        float coolRatio = constrain((overC - 1.0f) / 4.0f, 0.0f, 1.0f);
        st.fanPct      = static_cast<uint8_t>(30 + coolRatio * 70.0f);
        st.damperAngle = static_cast<uint8_t>(20 + coolRatio * 70.0f);
      } else {
        st.fanPct      = 0;
        st.damperAngle = 0;
      }
    }

    if (st.autoLighting) {
      if (st.pirOccupied && st.lux < st.luxSetpoint) {
        float deficit = constrain((st.luxSetpoint - st.lux) / st.luxSetpoint, 0.15f, 1.0f);
        st.ledRoomPct[0] = static_cast<uint8_t>(deficit * 100.0f);  // Stue
        st.ledRoomPct[1] = static_cast<uint8_t>(deficit * 80.0f);   // Køkken
        st.ledRoomPct[2] = static_cast<uint8_t>(deficit * 50.0f);   // Toilet
        st.ledRoomPct[3] = static_cast<uint8_t>(deficit * 80.0f);   // Gang
        st.ledRoomPct[4] = static_cast<uint8_t>(deficit * 70.0f);   // Værelse 1
        st.ledRoomPct[5] = static_cast<uint8_t>(deficit * 70.0f);   // Værelse 2
      } else {
        for (uint8_t r = 0; r < NUM_ROOMS; ++r) {
          st.ledRoomPct[r] = 0;
        }
      }
    }

    digitalWrite(PIN_BUZZER, st.buzzerCmd ? HIGH : LOW);

    // Warm white lighting across all 6 independent room zones (60% brightness cap active)
    for (uint8_t r = 0; r < NUM_ROOMS; ++r) {
      uint8_t pct = min<uint8_t>(st.ledRoomPct[r], 100);
      uint8_t b   = static_cast<uint8_t>((pct * 255U) / 100U);
      uint32_t col = leds.Color(b, static_cast<uint8_t>(b * 0.85f), static_cast<uint8_t>(b * 0.65f));
      for (uint8_t i = 0; i < ROOM_LED_ZONES[r].count; ++i) {
        leds.setPixelColor(ROOM_LED_ZONES[r].startIdx + i, col);
      }
    }
    leds.show();
  }

  // Duty cap (PID output is already limited; this also clamps manual Modbus/MQTT heater commands)
  if (st.heaterPct > HEATER_MAX_PCT) st.heaterPct = HEATER_MAX_PCT;

  // INA219 overcurrent load shedding: drop the heater (largest switchable 12 V load) while above limit
  if (st.inaOk && st.currentMa > INA_OVERCURRENT_MA) {
    st.heaterPct = 0;
    heaterPid.reset();
  }

  // Failsafe heater cutoff on temperature sensor loss (overrides both auto PID and manual commands)
  if (st.tempSensorFault) {
    st.heaterPct = 0;
    heaterPid.reset();
  }

  // Clamp and drive physical actuators
  st.damperAngle = constrain(st.damperAngle, 0, 90);
  st.doorAngle   = constrain(st.doorAngle, 0, 95);
  st.windowAngle = constrain(st.windowAngle, 0, 65);

  writePwmPct(PIN_FAN_PWM, CH_FAN_PWM, st.fanPct);
  writePwmPct(PIN_HEATER_PWM, CH_HEATER_PWM, st.heaterPct);
  servoDamper.write(st.damperAngle);
  servoDoor.write(st.doorAngle);
  servoWindow.write(st.windowAngle);
}

// -----------------------------------------------------------------------------
// 8. Modbus TCP Server (Port 502) — Register & Coil Maps (Rev D)
// -----------------------------------------------------------------------------
// Input Registers (FC04, Read-Only):
//   0: Temp (x10, signed int16, 0.1 C)
//   1: Humidity (x10, 0.1 %)
//   2: Pressure (x10, 0.1 hPa — valid when optional BME280 present)
//   3: Lux (uint16, lx)
//   4: Bus Voltage (mV)
//   5: Current (mA, signed int16)
//   6: Power (mW)
//   7: Water Leak ADC (0..4095)
//   8: Active Heater PWM (%)
//   9: Active Fan PWM (%)
//
// Holding Registers (FC03/FC06, Read/Write):
//    0: Temp Setpoint (x10, 0.1 C, clamped 15.0..45.0 C)
//    1: Lux Setpoint (lx, 0..2000)
//    2: Manual Fan PWM (0..100 %)
//    3: Manual Heater PWM (0..100 %)
//    4: Damper Angle (0..90 deg)
//    5: Door Angle (0..95 deg)
//    6: LED Stue / Room 1 (0..100 %)
//    7: LED Køkken / Room 2 (0..100 %)
//    8: Window Angle (0..65 deg)
//    9: LED Toilet / Room 3 (0..100 %)
//   10: LED Gang / Room 4 (0..100 %)
//   11: LED Værelse 1 / Room 5 (0..100 %)
//   12: LED Værelse 2 / Room 6 (0..100 %)
//
// Discrete Inputs (FC02, Read-Only):
//   0: PIR Occupancy | 1: Door Closed (Reed) | 2: Damper Endstop
//   3: Over-Temp Alarm | 4: Water Leak Alarm | 5: Failsafe Latched
//
// Coils (FC01/FC05, Read/Write):
//   0: Auto Climate Enable | 1: Auto Lighting Enable | 2: Door Open Cmd
//   3: Buzzer Cmd          | 4: Alarm Acknowledge (write 1 to ack)

uint16_t getInputRegister(uint16_t addr) {
  switch (addr) {
    case 0: return static_cast<uint16_t>(static_cast<int16_t>(roundf(st.tempC * 10.0f)));
    case 1: return static_cast<uint16_t>(roundf(st.humidityPct * 10.0f));
    case 2: return static_cast<uint16_t>(roundf(st.pressureHpa * 10.0f));
    case 3: return static_cast<uint16_t>(constrain(roundf(st.lux), 0.0f, 65535.0f));
    case 4: return static_cast<uint16_t>(constrain(roundf(st.busVoltageV * 1000.0f), 0.0f, 65535.0f));
    case 5: return static_cast<uint16_t>(static_cast<int16_t>(constrain(roundf(st.currentMa), -32768.0f, 32767.0f)));
    case 6: return static_cast<uint16_t>(constrain(roundf(st.powerW * 1000.0f), 0.0f, 65535.0f));
    case 7: return st.waterAdc;
    case 8: return st.heaterPct;
    case 9: return st.fanPct;
    default: return 0;
  }
}

uint16_t getHoldingRegister(uint16_t addr) {
  switch (addr) {
    case  0: return static_cast<uint16_t>(roundf(st.tempSetpointC * 10.0f));
    case  1: return static_cast<uint16_t>(roundf(st.luxSetpoint));
    case  2: return st.fanPct;
    case  3: return st.heaterPct;
    case  4: return st.damperAngle;
    case  5: return st.doorAngle;
    case  6: return st.ledRoomPct[0];  // Stue
    case  7: return st.ledRoomPct[1];  // Køkken
    case  8: return st.windowAngle;    // Vindue (0..65 deg)
    case  9: return st.ledRoomPct[2];  // Toilet
    case 10: return st.ledRoomPct[3];  // Gang
    case 11: return st.ledRoomPct[4];  // Værelse 1
    case 12: return st.ledRoomPct[5];  // Værelse 2
    default: return 0;
  }
}

bool setHoldingRegister(uint16_t addr, uint16_t val) {
  switch (addr) {
    case  0: st.tempSetpointC = constrain(val / 10.0f, 15.0f, 45.0f); return true;
    case  1: st.luxSetpoint   = constrain(static_cast<float>(val), 0.0f, 2000.0f); return true;
    case  2: st.autoClimate = false; st.fanPct = min<uint16_t>(val, 100); return true;
    case  3: st.autoClimate = false; st.heaterPct = min<uint16_t>(val, 100); return true;
    case  4: st.autoClimate = false; st.damperAngle = min<uint16_t>(val, 90); return true;
    case  5: st.doorAngle   = min<uint16_t>(val, 95); return true;
    case  6: st.autoLighting = false; st.ledRoomPct[0] = min<uint16_t>(val, 100); return true;
    case  7: st.autoLighting = false; st.ledRoomPct[1] = min<uint16_t>(val, 100); return true;
    case  8: st.windowAngle  = min<uint16_t>(val, 65); return true;
    case  9: st.autoLighting = false; st.ledRoomPct[2] = min<uint16_t>(val, 100); return true;
    case 10: st.autoLighting = false; st.ledRoomPct[3] = min<uint16_t>(val, 100); return true;
    case 11: st.autoLighting = false; st.ledRoomPct[4] = min<uint16_t>(val, 100); return true;
    case 12: st.autoLighting = false; st.ledRoomPct[5] = min<uint16_t>(val, 100); return true;
    default: return false;
  }
}

bool getDiscreteInput(uint16_t addr) {
  switch (addr) {
    case 0: return st.pirOccupied;
    case 1: return st.doorClosed;
    case 2: return st.damperEndstopHit;
    case 3: return st.overTempAlarm;
    case 4: return st.waterLeakAlarm;
    case 5: return st.failsafeLatched;
    default: return false;
  }
}

bool getCoil(uint16_t addr) {
  switch (addr) {
    case 0: return st.autoClimate;
    case 1: return st.autoLighting;
    case 2: return (st.doorAngle > 45);
    case 3: return st.buzzerCmd;
    case 4: return false;
    default: return false;
  }
}

bool setCoil(uint16_t addr, bool val) {
  switch (addr) {
    case 0: st.autoClimate  = val; return true;
    case 1: st.autoLighting = val; return true;
    case 2: st.doorAngle    = val ? 95 : 0; return true;
    case 3: st.buzzerCmd    = val; return true;
    case 4: if (val) acknowledgeAlarms(); return true;
    default: return false;
  }
}

// ==BEGIN MBAP FRAMING (pure logic, host-tested)==
constexpr uint16_t MBAP_BUF_SZ = 260;

// Validates range [start, start+count) against size; count already checked 1..16
static bool mbapRangeOk(uint16_t start, uint16_t count, uint16_t size) {
  return start < size && count <= size && start <= size - count;
}

static uint16_t mbapException(const uint8_t* req, uint8_t* resp, uint8_t fc, uint8_t code) {
  resp[0] = req[0]; resp[1] = req[1]; resp[2] = 0; resp[3] = 0;
  resp[4] = 0; resp[5] = 3;
  resp[6] = req[6]; resp[7] = fc | 0x80; resp[8] = code;
  return 9;
}

// Handles ONE complete frame (total = 6 + MBAP length). Returns response bytes (<= 6+3+32).
static uint16_t mbapHandleFrame(const uint8_t* req, uint16_t total, uint8_t* resp) {
  uint8_t fc = req[7];
  bool known = (fc >= 1 && fc <= 6);
  if (!known) return mbapException(req, resp, fc, 0x01);
  if (total != 12) return mbapException(req, resp, fc, 0x03);  // FC01-06 all carry 4 data bytes

  uint16_t start = (static_cast<uint16_t>(req[8]) << 8) | req[9];
  uint16_t param = (static_cast<uint16_t>(req[10]) << 8) | req[11];
  resp[0] = req[0]; resp[1] = req[1]; resp[2] = 0; resp[3] = 0; resp[6] = req[6]; resp[7] = fc;
  uint16_t pduLen = 0;

  if (fc <= 0x04) {
    if (param < 1 || param > 16) return mbapException(req, resp, fc, 0x03);
    uint16_t size = (fc == 0x01) ? 5 : (fc == 0x02) ? 6 : (fc == 0x03) ? 13 : 10;
    if (!mbapRangeOk(start, param, size)) return mbapException(req, resp, fc, 0x02);
    if (fc <= 0x02) {
      uint8_t byteCount = (param + 7) / 8;
      resp[8] = byteCount;
      for (uint8_t b = 0; b < byteCount; ++b) resp[9 + b] = 0;
      for (uint16_t i = 0; i < param; ++i) {
        bool v = (fc == 0x01) ? getCoil(start + i) : getDiscreteInput(start + i);
        if (v) resp[9 + (i / 8)] |= (1U << (i % 8));
      }
      pduLen = 2 + byteCount;
    } else {
      resp[8] = static_cast<uint8_t>(param * 2);
      for (uint16_t i = 0; i < param; ++i) {
        uint16_t r = (fc == 0x03) ? getHoldingRegister(start + i) : getInputRegister(start + i);
        resp[9 + i * 2] = static_cast<uint8_t>(r >> 8);
        resp[10 + i * 2] = static_cast<uint8_t>(r & 0xFF);
      }
      pduLen = 2 + param * 2;
    }
  } else if (fc == 0x05) {
    if (param != 0x0000 && param != 0xFF00) return mbapException(req, resp, fc, 0x03);
    if (start > 4) return mbapException(req, resp, fc, 0x02);
    setCoil(start, param == 0xFF00);
    memcpy(&resp[8], &req[8], 4);
    pduLen = 5;
  } else {  // 0x06
    if (start > 12) return mbapException(req, resp, fc, 0x02);
    setHoldingRegister(start, param);
    memcpy(&resp[8], &req[8], 4);
    pduLen = 5;
  }
  // MBAP length = unitId(1) + PDU (fc + data)
  uint16_t mbapLen = 1 + pduLen;
  resp[4] = static_cast<uint8_t>(mbapLen >> 8);
  resp[5] = static_cast<uint8_t>(mbapLen & 0xFF);
  return 6 + mbapLen;
}

// Consumes complete frames from rxBuf (handles merged + fragmented TCP data).
// Returns -1 => protocol violation, caller must drop the connection. Otherwise #frames handled.
// Responses are appended to out (outLen); out must hold >= maxFrames * 41 bytes.
static int mbapPump(uint8_t* rxBuf, uint16_t& rxLen, uint8_t* out, uint16_t& outLen, uint8_t maxFrames) {
  int handled = 0;
  outLen = 0;
  while (handled < maxFrames && rxLen >= 7) {
    if (rxBuf[2] != 0 || rxBuf[3] != 0) return -1;
    uint16_t L = (static_cast<uint16_t>(rxBuf[4]) << 8) | rxBuf[5];
    if (L < 2 || L > 254) return -1;
    uint16_t total = 6 + L;
    if (rxLen < total) break;  // wait for the rest of the frame
    outLen += mbapHandleFrame(rxBuf, total, out + outLen);
    rxLen -= total;
    if (rxLen > 0) memmove(rxBuf, rxBuf + total, rxLen);
    ++handled;
  }
  return handled;
}
// ==END MBAP FRAMING==

uint8_t       mbRx[MBAP_BUF_SZ];
uint16_t      mbRxLen = 0;
unsigned long mbLastActivityMs = 0;

void handleModbusTcp() {
  if (!modbusClient || !modbusClient.connected()) {
    modbusClient = modbusServer.available();
    mbRxLen = 0;
    mbLastActivityMs = millis();
    if (!modbusClient) return;
  }
  if (millis() - mbLastActivityMs > 30000UL) {  // idle timeout
    modbusClient.stop();
    mbRxLen = 0;
    return;
  }
  int avail = modbusClient.available();
  if (avail > 0) {
    int room = MBAP_BUF_SZ - mbRxLen;
    if (room > 0) {
      int n = modbusClient.read(mbRx + mbRxLen, min(avail, room));
      if (n > 0) { mbRxLen += n; mbLastActivityMs = millis(); }
    }
  }
  uint8_t out[4 * 41];
  uint16_t outLen = 0;
  int r = mbapPump(mbRx, mbRxLen, out, outLen, 4);
  if (outLen > 0) modbusClient.write(out, outLen);
  if (r < 0 || (mbRxLen >= MBAP_BUF_SZ)) {  // bad framing or buffer full without a complete frame
    modbusClient.stop();
    mbRxLen = 0;
  }
}

// -----------------------------------------------------------------------------
// 9. MQTT & Home Assistant Auto-Discovery
// -----------------------------------------------------------------------------
void publishHaSensor(const char* objId, const char* name, const char* devClass,
                     const char* unit, const char* valTpl) {
  char topic[128];
  snprintf(topic, sizeof(topic), "homeassistant/sensor/%s/%s/config", DEVICE_ID, objId);

  char payload[384];
  snprintf(payload, sizeof(payload),
           "{\"name\":\"%s\",\"uniq_id\":\"%s_%s\",\"stat_t\":\"%s/telemetry\","
           "\"val_tpl\":\"%s\",\"unit_of_meas\":\"%s\",\"dev_cla\":\"%s\","
           "\"dev\":{\"ids\":[\"%s\"],\"name\":\"AAMS 6-Rums IoT Smart House\",\"mf\":\"AAMS\",\"mdl\":\"AAMS-IOT-340\"}}",
           name, DEVICE_ID, objId, MQTT_BASE_TOPIC, valTpl, unit, devClass, DEVICE_ID);
  mqtt.publish(topic, payload, true);
}

void sendHomeAssistantDiscovery() {
  publishHaSensor("temp",  "House Temperature", "temperature", "°C", "{{ value_json.temp_c }}");
  publishHaSensor("rh",    "House Humidity",    "humidity",    "%",  "{{ value_json.rh_pct }}");
  publishHaSensor("lux",   "House Illuminance", "illuminance", "lx", "{{ value_json.lux }}");
  publishHaSensor("power", "House 12V Power",   "power",       "W",  "{{ value_json.power_w }}");
  haDiscoverySent = true;
}

void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  char msg[64];
  unsigned int copyLen = min<unsigned int>(length, sizeof(msg) - 1);
  memcpy(msg, payload, copyLen);
  msg[copyLen] = '\0';

  String t(topic);
  String v(msg);
  v.trim();

  if (t == "aams/house/cmd/temp_setpoint") {
    st.tempSetpointC = constrain(v.toFloat(), 15.0f, 45.0f);
  } else if (t == "aams/house/cmd/lux_setpoint") {
    st.luxSetpoint = constrain(v.toFloat(), 0.0f, 2000.0f);
  } else if (t == "aams/house/cmd/auto_climate") {
    st.autoClimate = (v == "1" || v.equalsIgnoreCase("true") || v.equalsIgnoreCase("ON"));
  } else if (t == "aams/house/cmd/auto_lighting") {
    st.autoLighting = (v == "1" || v.equalsIgnoreCase("true") || v.equalsIgnoreCase("ON"));
  } else if (t == "aams/house/cmd/fan_pct") {
    st.autoClimate = false;
    st.fanPct = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/heater_pct") {
    st.autoClimate = false;
    st.heaterPct = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/damper_angle") {
    st.autoClimate = false;
    st.damperAngle = static_cast<uint8_t>(constrain(v.toInt(), 0, 90));
  } else if (t == "aams/house/cmd/door_angle") {
    st.doorAngle = static_cast<uint8_t>(constrain(v.toInt(), 0, 95));
  } else if (t == "aams/house/cmd/window_angle") {
    st.windowAngle = static_cast<uint8_t>(constrain(v.toInt(), 0, 65));
  } else if (t == "aams/house/cmd/led_room_1" || t == "aams/house/cmd/led_zone1") {
    st.autoLighting = false;
    st.ledRoomPct[0] = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/led_room_2" || t == "aams/house/cmd/led_zone2") {
    st.autoLighting = false;
    st.ledRoomPct[1] = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/led_room_3") {
    st.autoLighting = false;
    st.ledRoomPct[2] = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/led_room_4") {
    st.autoLighting = false;
    st.ledRoomPct[3] = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/led_room_5") {
    st.autoLighting = false;
    st.ledRoomPct[4] = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/led_room_6") {
    st.autoLighting = false;
    st.ledRoomPct[5] = static_cast<uint8_t>(constrain(v.toInt(), 0, 100));
  } else if (t == "aams/house/cmd/alarm_ack") {
    acknowledgeAlarms();
  }
}

// MQTT connect with 5 s backoff and 500 ms TCP pre-probe.
// NOTE: PubSubClient's socketTimeout is per-byte (not whole-packet), and
// mqtt.connect() opens a new TCP socket after the probe closes, so a slow/broken
// broker can theoretically stall longer than 1.5 s. Therefore the independent
// 60 C hardware thermal fuse on HOUSE_12a is REQUIRED for unattended operation.
// MQTT_HOST MUST be an IP address (a DNS lookup could block for seconds).
void ensureMqttConnected() {
  if (WiFi.status() != WL_CONNECTED || mqtt.connected()) return;
  unsigned long now = millis();
  if (now - lastMqttRetryMs < 5000) return;
  lastMqttRetryMs = now;

  WiFiClient probe;
  if (!probe.connect(MQTT_HOST, MQTT_PORT, 500 /*ms*/)) return;  // broker down: skip, retry in 5 s
  probe.stop();

  bool ok = (strlen(MQTT_USER) > 0)
                ? mqtt.connect(DEVICE_ID, MQTT_USER, MQTT_PASS)
                : mqtt.connect(DEVICE_ID);
  if (ok) {
    mqtt.subscribe("aams/house/cmd/#");
    if (!haDiscoverySent) {
      sendHomeAssistantDiscovery();
    }
  }
}

void publishTelemetry() {
  if (!mqtt.connected()) return;

  char json[576];
  snprintf(json, sizeof(json),
           "{\"temp_c\":%.2f,\"rh_pct\":%.1f,\"press_hpa\":%.1f,\"lux\":%.1f,"
           "\"bus_v\":%.2f,\"current_ma\":%.1f,\"power_w\":%.2f,\"water_adc\":%u,"
           "\"pir\":%s,\"door_closed\":%s,\"damper_endstop\":%s,"
           "\"temp_sp\":%.1f,\"heater_pct\":%u,\"fan_pct\":%u,"
           "\"damper_deg\":%u,\"door_deg\":%u,\"window_deg\":%u,"
           "\"led_rooms\":[%u,%u,%u,%u,%u,%u],\"auto_climate\":%s,"
           "\"alarm_overtemp\":%s,\"alarm_water\":%s,\"failsafe\":%s}",
           st.tempC, st.humidityPct, st.pressureHpa, st.lux,
           st.busVoltageV, st.currentMa, st.powerW, st.waterAdc,
           st.pirOccupied ? "true" : "false",
           st.doorClosed ? "true" : "false",
           st.damperEndstopHit ? "true" : "false",
           st.tempSetpointC, st.heaterPct, st.fanPct,
           st.damperAngle, st.doorAngle, st.windowAngle,
           st.ledRoomPct[0], st.ledRoomPct[1], st.ledRoomPct[2],
           st.ledRoomPct[3], st.ledRoomPct[4], st.ledRoomPct[5],
           st.autoClimate ? "true" : "false",
           st.overTempAlarm ? "true" : "false",
           st.waterLeakAlarm ? "true" : "false",
           st.failsafeLatched ? "true" : "false");

  mqtt.publish("aams/house/telemetry", json);
}

// -----------------------------------------------------------------------------
// 10. Setup & Main Loop
// -----------------------------------------------------------------------------
void setup() {
  // FIRST action: heater and fan OFF before anything else can fail.
  // Hardware: fit a 10 kOhm pull-down on each AOD4184 gate so outputs stay OFF during
  // reset / flashing / ESP32 boot (GPIO26 floats briefly otherwise).
  pinMode(PIN_HEATER_PWM, OUTPUT);
  digitalWrite(PIN_HEATER_PWM, LOW);
  pinMode(PIN_FAN_PWM, OUTPUT);
  digitalWrite(PIN_FAN_PWM, LOW);

  Serial.begin(115200);
  delay(200);
  Serial.println(F("\n=== AAMS CTS/BMS 6-Rums IoT Smart House (Rev D) ==="));

  // Digital I/O (VSPI 5/18/19/23 untouched)
  pinMode(PIN_PIR_OCCUPANCY, INPUT);
  pinMode(PIN_DOOR_REED, INPUT_PULLUP);
  pinMode(PIN_DAMPER_ENDSTOP, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);

  analogReadResolution(12);

  // PWM for 4010 Fan & 27 Ohm Heater
  setupPwmPin(PIN_FAN_PWM, CH_FAN_PWM);
  setupPwmPin(PIN_HEATER_PWM, CH_HEATER_PWM);
  writePwmPct(PIN_FAN_PWM, CH_FAN_PWM, 0);
  writePwmPct(PIN_HEATER_PWM, CH_HEATER_PWM, 0);

  // 3x SG90 Servos (Damper, Door, Window)
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  servoDamper.setPeriodHertz(50);
  servoDoor.setPeriodHertz(50);
  servoWindow.setPeriodHertz(50);
  servoDamper.attach(PIN_SERVO_DAMPER, 500, 2400);
  servoDoor.attach(PIN_SERVO_DOOR, 500, 2400);
  servoWindow.attach(PIN_SERVO_WINDOW, 500, 2400);
  servoDamper.write(0);
  servoDoor.write(0);
  servoWindow.write(0);

  // 20x WS2812B LEDs (6 room zones, 60% brightness cap -> <= 0.72 A @ 5V)
  leds.begin();
  leds.setBrightness(LED_MAX_BRIGHTNESS);
  leds.clear();
  leds.show();

  // Climate & I2C Sensors
  dht.begin();
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  st.bmeOk    = bme.begin(ADDR_BME280);
  st.bh1750Ok = lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, ADDR_BH1750, &Wire);
  st.inaOk    = ina219.begin();

  Serial.printf("Sensors -> DHT22(GPIO4):INIT | BME280(0x76 opt):%s | BH1750(0x23):%s | INA219(0x40):%s\n",
                st.bmeOk ? "OK" : "NONE",
                st.bh1750Ok ? "OK" : "FAIL",
                st.inaOk ? "OK" : "FAIL");

  // Wi-Fi, MQTT & Modbus TCP
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(640);
  mqtt.setSocketTimeout(1);  // seconds: bounds CONNACK wait
  mqtt.setCallback(onMqttMessage);
  modbusServer.begin();

  lastControlMs   = millis();
  lastDhtReadMs   = 0;
  lastTelemetryMs = millis();
}

// Safety-critical: sensors + failsafe + actuators. Must never wait on the network.
void safetyAndControlStep() {
  unsigned long now = millis();
  if (now - lastControlMs >= CONTROL_PERIOD_MS) {
    float dtSec = (now - lastControlMs) / 1000.0f;
    lastControlMs = now;
    readSensors();
    updateControlAndActuators(dtSec);
  }
}

void loop() {
  // 1. Safety FIRST (sensor read, thermal/leak cutoff, heater output)
  safetyAndControlStep();

  // 2. Communications (backoff 5 s + 500 ms TCP probe; see note above on PubSubClient timeout)
  handleModbusTcp();
  ensureMqttConnected();
  mqtt.loop();

  // 3. Telemetry Publish (0.5 Hz)
  unsigned long now = millis();
  if (now - lastTelemetryMs >= TELEMETRY_PERIOD_MS) {
    lastTelemetryMs = now;
    publishTelemetry();
  }
}
