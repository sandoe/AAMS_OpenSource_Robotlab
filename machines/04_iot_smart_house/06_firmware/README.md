# Firmware & SCADA/BMS Integration — AAMS 6-Rums IoT Smart House (`Rev C`)

Denne mappe indeholder komplet ESP32-firmware ([`esp32/aams_smart_house_esp32.ino`](esp32/aams_smart_house_esp32.ino)) samt klar-til-import Node-RED CTS/BMS dashboard-flow ([`nodered/aams_smart_house_nodered_flow.json`](nodered/aams_smart_house_nodered_flow.json)).

## 1. ESP32 Pinout (`house_params.yaml` Rev C SSOT)

| ESP32 GPIO | Retning / Bus | Komponent | Placering / Note |
| :---: | :--- | :--- | :--- |
| **`GPIO4`** | Digital In | **`DHT22`** Temperatur & Fugtighed (`4,7 kΩ` pull-up) | **Stue** (`HOUSE_05L`, primær klimaføler) |
| **`GPIO21 / 22`** | I2C `SDA / SCL` | `BH1750 (0x23)`, `INA219 (0x40)`, opt. `BME280 (0x76)` | Fælles `3,3 V` I2C-bus (opt. `SGP30 0x58`) |
| **`GPIO25`** | PWM Out | `4010` `12 V` HVAC-blæser (`AOD4184` Ch1) | **Værelse 1** (`HOUSE_04L`), `1 kHz` PWM `0–100 %` |
| **`GPIO26`** | PWM Out | `27 Ω / 10 W` keramisk varmeelement (`AOD4184` Ch2) | **Stue** (`HOUSE_12a`), `5,33 W @ 12 V`, PID anti-windup |
| **`GPIO32`** | Servo PWM | `SG90/MG90S` skorstens-spjæld (`HOUSE_10L/12b`) | **Værelse 1 tag**, `0°` (lukket) – `90°` (åbent) |
| **`GPIO33`** | Servo PWM | `SG90/MG90S` motoriseret hoveddør (`HOUSE_07/11`) | **Gang**, `0°` (lukket) – `95°` (åben) |
| **`GPIO14`** | Servo PWM | `SG90/MG90S` oplukkeligt vindue (`HOUSE_06/13`) | **Stue**, `0°` (lukket) – `65°` (kip udad) |
| **`GPIO16`** | Data Out | **`20× WS2812B`** RGB LEDs (`330 Ω` + `470 µF`) | **6 rum-zoner:** Stue `0–3`, Køkken `4–6`, Toilet `7–8`, Gang `9–11`, V1 `12–15`, V2 `16–19` (60 % strøm-cap) |
| **`GPIO17`** | Digital Out | Aktiv `3,3 V` piezo alarm-buzzer (`HOUSE_10R`) | **Værelse 2 tag**, `HIGH` = aktiv alarmtone |
| **`GPIO34`** | `ADC1_CH6` | Analog vandlækagesensor (`HOUSE_03R`) | **Toilet**, `ADC1` er **100 % Wi-Fi-sikker** (`≥ 1200` = alarm) |
| **`GPIO35`** | Digital In | `AM312` mini-PIR tilstedeværelsessensor (`HOUSE_05L`) | **Stue**, `3,3 V` digital `HIGH` ved bevægelse |
| **`GPIO27`** | `INPUT_PULLUP` | Magnetisk Reed-dørkontakt (`HOUSE_07/11`) | **Gang**, `LOW` = dør lukket |
| **`GPIO13`** | `INPUT_PULLUP` | Tagspjæld-endstop statusinput (mikroswitch) | **Værelse 1 tag (`HOUSE_10L`)**, `LOW` = spjæld lukket |
| **`GPIO5, 18, 19, 23`** | **RESERVERET** | **100 % fri VSPI-bus til valgfri `W5500` Ethernet** | Må ikke anvendes til øvrige sensorer |

## 2. Software-sikkerhedsstop / Termisk & lækage-nedlukning
> **Bemærk:** Sikkerhedsstoppet er **software-baseret i ESP32-firmwaren** — der er ingen separat hardware-termostat eller sikkerhedsrelæ på `12 V`-forsyningen.

Firmwaren overvåger løbende med `2 Hz` (`500 ms`):
- **Overtemperatur (`> 55,0 °C`):** Varme (`GPIO26`) = `0 %`, spjæld (`GPIO32`) = `90°`, blæser (`GPIO25`) = `100 %`, buzzer `ON` og alle 20 `WS2812B` lyser rødt.
- **Vandlækage i Toilet (`ADC1 GPIO34 ≥ 1200`):** Varme afbrydes (`0 %`), buzzer og røde LEDs aktiveres.
- **Kvittering:** Kun via MQTT (`aams/house/cmd/alarm_ack`) eller Modbus Coil `4`, når faren er væk.

## 3. MQTT Topic-træ & Home Assistant Discovery (`AAMS-IOT-340`)
- **Telemetri (`0,5 Hz`, hvert `2 s`):** `aams/house/telemetry` (JSON inkl. `temp_c`, `rh_pct`, `lux`, `power_w`, `window_deg`, `door_deg`, `damper_deg`, `led_rooms[6]`, alarmer).
- **Kommandoer:** `aams/house/cmd/{temp_setpoint, lux_setpoint, auto_climate, auto_lighting, fan_pct, heater_pct, damper_angle, door_angle, window_angle, led_room_1..6, led_zone1, led_zone2, alarm_ack}`.
- **Home Assistant Discovery:** `homeassistant/sensor/aams_house_01/*/config` (model `"AAMS-IOT-340"`).

## 4. Native Modbus TCP Registerkort (Port `502`, `FC01–FC06`)
- **Input Registers (`FC04`):** `0`: Temp (`×10`), `1`: RH (`×10`), `2`: Tryk (`×10`), `3`: Lux, `4`: Bus V (`mV`), `5`: Strøm (`mA`), `6`: Effekt (`mW`), `7`: Vandlækage ADC, `8`: Varme %, `9`: Blæser %.
- **Holding Registers (`FC03/06`):** `0`: Temp SP (`×10`), `1`: Lux SP, `2`: Blæser %, `3`: Varme %, `4`: Spjæld (`0–90°`), `5`: Dør (`0–95°`), `6`: LED Stue %, `7`: LED Køkken %, `8`: Vindue (`0–65°`), `9`: LED Toilet %, `10`: LED Gang %, `11`: LED Værelse 1 %, `12`: LED Værelse 2 %.
- **Discrete Inputs (`FC02`):** `0`: PIR, `1`: Reed, `2`: Endstop, `3`: OverTemp, `4`: WaterLeak, `5`: Failsafe.
- **Coils (`FC01/05`):** `0`: AutoClimate, `1`: AutoLight, `2`: DoorOpen, `3`: Buzzer, `4`: AlarmAck.

## 5. Upload & Ibrugtagning (Arduino IDE 2.x)
1. Installer **`esp32` by Espressif Systems** og vælg **`ESP32 Dev Module`**.
2. Installer bibliotekerne: `DHT sensor library` (+ `Adafruit Unified Sensor`), `Adafruit BME280 Library` (valgfri), `BH1750`, `Adafruit INA219`, `Adafruit NeoPixel`, `ESP32Servo`, `PubSubClient`.
3. Ret `WIFI_SSID`, `WIFI_PASSWORD` og `MQTT_HOST` i [`esp32/aams_smart_house_esp32.ino`](esp32/aams_smart_house_esp32.ino) og upload (`115200 baud`).
4. **Før strøm til ESP32:** Kontrollér med multimeter at `LM2596S` er eksakt **`5,00 V DC`**.
