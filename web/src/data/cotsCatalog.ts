import type { PriceMode } from "./machines";

export type SupplierKey = "bitbyg" | "3deksperten" | "rs-dk";

export interface CotsItem {
  id: string;
  name: string;
  supplier: SupplierKey;
  /** Exact live DK retail price in DKK inkl. 25 % moms (checked 2026-12-10) */
  unitPriceDk: number;
  /** Bulk / import estimate (~0.62× DK retail) for 10+ class sets */
  unitPriceBulk: number;
  /** Direct product page URL (or specialized industrial catalog link on RS DK) */
  url: string;
  /** Verified Shopify numeric variant_id for 1-click 3DEksperten cart permalinks */
  shopifyVariantId?: string;
  note: string;
}

const bulk = (dk: number) => Math.round(dk * 0.62 * 100) / 100;

/**
 * AAMS Fælles Standard-Lager — Live-verificeret COTS-katalog (tjekket 10/12-2026).
 * Alle priser er eksakte danske butikspriser inkl. 25 % moms.
 */
export const COTS = {
  // ── 3DEksperten.dk ────────────────────────────────────────────────────────
  nema17: {
    id: "nema17",
    name: "Nema17 1.2A 48mm Stepper Motor",
    supplier: "3deksperten",
    unitPriceDk: 145.0,
    unitPriceBulk: bulk(145.0),
    url: "https://3deksperten.dk/products/nema17-1-2a-48mm-stepper-motor-mulighed-for-tilvalg",
    shopifyVariantId: "43305940877532",
    note: "AAMS standard stepper til Pakke 2 (Transportbånd), Pakke 5 (SCARA) & Pakke 6 (Tank T8)",
  },
  nema17_cable: {
    id: "nema17_cable",
    name: "Nema17 Stepper Cable 1M",
    supplier: "3deksperten",
    unitPriceDk: 24.95,
    unitPriceBulk: bulk(24.95),
    url: "https://3deksperten.dk/products/nema17-stepper-cable-1m",
    shopifyVariantId: "43306352640220",
    note: "1 m standard 4-leder JST-PH til DuPont stepperkabel",
  },
  tmc2209: {
    id: "tmc2209",
    name: "BigTreeTech TMC2209 V1.3",
    supplier: "3deksperten",
    unitPriceDk: 79.0,
    unitPriceBulk: bulk(79.0),
    url: "https://3deksperten.dk/products/bigtreetech-tmc2209-v1-3",
    shopifyVariantId: "43649603207388",
    note: "Lydløs StealthChop2 + UART + StallGuard4 sensorløs homing",
  },
  bearing_608zz: {
    id: "bearing_608zz",
    name: "608ZZ Kugleleje (8×22×7 mm)",
    supplier: "3deksperten",
    unitPriceDk: 15.0,
    unitPriceBulk: bulk(15.0),
    url: "https://3deksperten.dk/products/608zz-miniature-ball-bearings-8-x-22-x-7-mm-premium",
    shopifyVariantId: "43306082861276",
    note: "Standard Ø8 mm akselleje til Transportbånd, SCARA & Hexapod Carrier/Tank",
  },
  bearing_625zz: {
    id: "bearing_625zz",
    name: "Spider 625ZZ Kugleleje (5×16×5 mm)",
    supplier: "3deksperten",
    unitPriceDk: 19.95,
    unitPriceBulk: bulk(19.95),
    url: "https://3deksperten.dk/products/spider-625zz-bearing",
    shopifyVariantId: "47770314735944",
    note: "Standard Ø5 mm modholdsleje til Delta, 6-DOF & Heavy Hexapod",
  },
  coupler_5x8: {
    id: "coupler_5x8",
    name: "Flexible Coupler 5×8 mm",
    supplier: "3deksperten",
    unitPriceDk: 9.0,
    unitPriceBulk: bulk(9.0),
    url: "https://3deksperten.dk/products/flexible-coupler-5x8mm-vaelg-en-farve",
    shopifyVariantId: "43443935674588",
    note: "Kobler Ø5 mm NEMA 17 aksel til Ø8 mm drivaksel / T8 spindel",
  },
  t8_screw: {
    id: "t8_screw",
    name: "Spider T8 Trapezspindel 8mm/2mm/200mm",
    supplier: "3deksperten",
    unitPriceDk: 15.0,
    unitPriceBulk: bulk(15.0),
    url: "https://3deksperten.dk/products/spider-t8-lead-screw-8mm-2mm-200mm",
    shopifyVariantId: "51627864162632",
    note: "T8 trapezspindel til SCARA Z-akse & Hexapod Tank T8 ben",
  },
  t8_nut: {
    id: "t8_nut",
    name: "T8 Messingmøtrik (8mm, 2mm pitch)",
    supplier: "3deksperten",
    unitPriceDk: 20.7,
    unitPriceBulk: bulk(20.7),
    url: "https://3deksperten.dk/products/lead-screw-nut-8mm-2mm-pitch-8mm-lead-brass",
    shopifyVariantId: "43307710742748",
    note: "Messingmøtrik m. flange til T8 trapezspindel",
  },
  petg_1kg: {
    id: "petg_1kg",
    name: "3DE Basic PETG 1.75 mm (1 kg)",
    supplier: "3deksperten",
    unitPriceDk: 169.95,
    unitPriceBulk: bulk(169.95),
    url: "https://3deksperten.dk/products/3de-basic-petg-true-black-1-75-1kg",
    shopifyVariantId: "43307249533148",
    note: "AAMS standard konstruktionsfilament (prorateret efter kg-forbrug)",
  },
  m3_inserts_10: {
    id: "m3_inserts_10",
    name: "Gevindindsats Messing M3 (10 stk.)",
    supplier: "3deksperten",
    unitPriceDk: 29.95,
    unitPriceBulk: bulk(29.95),
    url: "https://3deksperten.dk/products/gevindinsats-messing-10-pcs-kit-pick-a-size",
    shopifyVariantId: "48110213497160",
    note: "M3 smelteindsatse i messing til PETG-print",
  },
  m3_screw_kit: {
    id: "m3_screw_kit",
    name: "SpiderScrew M3 Skruesæt m. møtrikker (80 stk.)",
    supplier: "3deksperten",
    unitPriceDk: 179.95,
    unitPriceBulk: bulk(179.95),
    url: "https://3deksperten.dk/products/spiderscrew-kit-with-nuts-m3-80-pcs",
    shopifyVariantId: "43307233444060",
    note: "Standard M3 skrue- og møtriksæt (80 stk.)",
  },
  m4_screw_kit: {
    id: "m4_screw_kit",
    name: "SpiderScrew M4 Skruesæt m. møtrikker (80 stk.)",
    supplier: "3deksperten",
    unitPriceDk: 50.99,
    unitPriceBulk: bulk(50.99),
    url: "https://3deksperten.dk/products/spiderscrew-kit-with-nuts-m4-80-pcs",
    shopifyVariantId: "43307233771740",
    note: "Standard M4 skrue- og møtriksæt (80 stk.)",
  },
  tnut_m4_2020: {
    id: "tnut_m4_2020",
    name: "Spider T-Nut M4 til 2020",
    supplier: "3deksperten",
    unitPriceDk: 4.95,
    unitPriceBulk: bulk(4.95),
    url: "https://3deksperten.dk/products/t-nut",
    shopifyVariantId: "43306638442716",
    note: "M4 hammer-/T-møtrik til 2020 alu-profiler",
  },

  // ── BitByg.dk ─────────────────────────────────────────────────────────────
  esp32: {
    id: "esp32",
    name: "DOIT ESP32 30P DevKit (CP2102)",
    supplier: "bitbyg",
    unitPriceDk: 67.5,
    unitPriceBulk: bulk(67.5),
    url: "https://bitbyg.dk/shop/doit-esp32-30p-iot-mainboard-cp2102/",
    note: "AAMS standard MCU på tværs af alle 7 maskiner",
  },
  mg996r_180: {
    id: "mg996r_180",
    name: "Digital Servo MG996R 180° (IKKE 360°)",
    supplier: "bitbyg",
    unitPriceDk: 61.25,
    unitPriceBulk: bulk(61.25),
    url: "https://bitbyg.dk/shop/digital-servo-mg996r-180-degrees/",
    note: "AAMS standard 10 kg·cm metal-gear positioneringsservo (180°)",
  },
  mg90s: {
    id: "mg90s",
    name: "MG90S Metal Gear Micro Servo",
    supplier: "bitbyg",
    unitPriceDk: 42.5,
    unitPriceBulk: bulk(42.5),
    url: "https://bitbyg.dk/shop/mg90s-metal-gear-micro-servo/",
    note: "AAMS standard metal-gear mikro-servo (erstatter plastgear SG90 overalt)",
  },
  pca9685: {
    id: "pca9685",
    name: "PCA9685 16-Channel 12-bit PWM I2C Modul",
    supplier: "bitbyg",
    unitPriceDk: 60.63,
    unitPriceBulk: bulk(60.63),
    url: "https://bitbyg.dk/shop/pca9685-16-channel-12-bit-pwm-servo-motor-driver-i2c-modul/",
    note: "AAMS standard 16-kanals I2C servo-/PWM-driver",
  },
  w5500: {
    id: "w5500",
    name: "W5500 SPI Ethernet LAN Modul",
    supplier: "bitbyg",
    unitPriceDk: 48.75,
    unitPriceBulk: bulk(48.75),
    url: "https://bitbyg.dk/shop/w5500-spi-to-lan-ethernet-network-module/",
    note: "Kablet industrielt LAN til Modbus TCP (port 502) & MQTT",
  },
  lm2596s: {
    id: "lm2596s",
    name: "DC-DC Step-Down LM2596S",
    supplier: "bitbyg",
    unitPriceDk: 22.5,
    unitPriceBulk: bulk(22.5),
    url: "https://bitbyg.dk/shop/dc-dc-step-down-lm2596-lm2596s/",
    note: "Justerbar DC-DC step-down regulator (5 V / 6 V fra 12–24 V)",
  },
  pc817c: {
    id: "pc817c",
    name: "Optocoupler PC817C (DIP-4)",
    supplier: "bitbyg",
    unitPriceDk: 1.25,
    unitPriceBulk: bulk(1.25),
    url: "https://bitbyg.dk/shop/optocoupler-pc817c/",
    note: "Galvanisk adskillelse til 24 V PLC I/O (4 stk. til 4-kanals interface)",
  },
  hcsr04p: {
    id: "hcsr04p",
    name: "HC-SR04P Ultralydssensor (3.3V/5V)",
    supplier: "bitbyg",
    unitPriceDk: 22.5,
    unitPriceBulk: bulk(22.5),
    url: "https://bitbyg.dk/shop/hc-sr04p-ultralydssensor-3-3v-5v-afstandsmaaler/",
    note: "3,3 V-kompatibel ultralydssensor direkte til ESP32 uden spændingsdeler",
  },
  vl53l0x: {
    id: "vl53l0x",
    name: "GY-VL53L0XV2 Laser ToF Afstandssensor",
    supplier: "bitbyg",
    unitPriceDk: 32.5,
    unitPriceBulk: bulk(32.5),
    url: "https://bitbyg.dk/shop/distance-sensor-gy-vl53l0xv2-vl53l0x-time-of-flight-module/",
    note: "Præcis I2C 3,3 V laser Time-of-Flight afstandssensor",
  },
  mpu6050: {
    id: "mpu6050",
    name: "GY-521 MPU6050 6-DOF IMU",
    supplier: "bitbyg",
    unitPriceDk: 40.0,
    unitPriceBulk: bulk(40.0),
    url: "https://bitbyg.dk/shop/3-axis-gyroscopeaccelerometer-6dof-gy-521/",
    note: "I2C 0x68 6-DOF gyro & accelerometer til aktiv stabilisering",
  },
  lj12a3_npn: {
    id: "lj12a3_npn",
    name: "LJ12A3-4-Z/BX M12 Induktiv Sensor (NPN NO)",
    supplier: "bitbyg",
    unitPriceDk: 46.25,
    unitPriceBulk: bulk(46.25),
    url: "https://bitbyg.dk/shop/lj12a3-4-zbx-inductive-proximity-sensor-detection-switch-npn-dc6-36v-normally-open/",
    note: "Industriel M12 induktiv metalsensor (6–36 V DC, NPN NO)",
  },
  tcs34725: {
    id: "tcs34725",
    name: "TCS34725 RGB Farvesensor",
    supplier: "bitbyg",
    unitPriceDk: 48.75,
    unitPriceBulk: bulk(48.75),
    url: "https://bitbyg.dk/shop/rgb-color-sensor-module-tcs34725/",
    note: "I2C RGB farvesensor med IR-filter og LED",
  },
  psu_5v_3a: {
    id: "psu_5v_3a",
    name: "DC Strømforsyning 5V 3A",
    supplier: "bitbyg",
    unitPriceDk: 61.25,
    unitPriceBulk: bulk(61.25),
    url: "https://bitbyg.dk/shop/dc-stromforsyning-5v-3a-3000ma-switching-power-supply/",
    note: "5 V / 3 A switching strømforsyning til servo- og ESP32-opstillinger",
  },
  psu_12v_2a: {
    id: "psu_12v_2a",
    name: "Strømforsyning DC 12V 2A",
    supplier: "bitbyg",
    unitPriceDk: 61.25,
    unitPriceBulk: bulk(61.25),
    url: "https://bitbyg.dk/shop/stroemforsyning-dc-12v-2a/",
    note: "12 V / 2 A DC strømforsyning til IoT Smart House, SCARA & Transportbånd",
  },
  psu_24v_3a: {
    id: "psu_24v_3a",
    name: "Strømforsyning 24V 3A (72W)",
    supplier: "bitbyg",
    unitPriceDk: 136.25,
    unitPriceBulk: bulk(136.25),
    url: "https://bitbyg.dk/shop/24v-3a-transformer-72w-power-supply-adapter/",
    note: "24 V / 3 A (72 W) strømforsyning til stepper- og aktuatoropstillinger",
  },
  psu_24v_10a: {
    id: "psu_24v_10a",
    name: "Strømforsyning 24V 10A (240W)",
    supplier: "bitbyg",
    unitPriceDk: 273.75,
    unitPriceBulk: bulk(273.75),
    url: "https://bitbyg.dk/shop/12v-24v-200w-600w-stroemforsyning-16-5a-50a-power-supply/",
    note: "24 V / 10 A (240 W) høj-effekt strømforsyning til Hexapod Tank T8",
  },
  dht22: {
    id: "dht22",
    name: "DHT22 Temp/Fugt Modul",
    supplier: "bitbyg",
    unitPriceDk: 33.75,
    unitPriceBulk: bulk(33.75),
    url: "https://bitbyg.dk/shop/dht22-module-temp-humidity-sensor/",
    note: "Digital temperatur- og luftfugtighedssensor til IoT Smart House",
  },
  bh1750: {
    id: "bh1750",
    name: "Lysføler BH1750",
    supplier: "bitbyg",
    unitPriceDk: 18.75,
    unitPriceBulk: bulk(18.75),
    url: "https://bitbyg.dk/shop/lysfoler-2/",
    note: "I2C digital lux-lyssensor",
  },
  ina219: {
    id: "ina219",
    name: "GY-219 INA219 Strøm-/Effektsensor",
    supplier: "bitbyg",
    unitPriceDk: 31.25,
    unitPriceBulk: bulk(31.25),
    url: "https://bitbyg.dk/shop/gy-219-ina219-i2c-interface-bi-directional-currentpower-monitoring-sensor-module/",
    note: "I2C strøm- og effektmåling (DC)",
  },
  ws2812b_strip: {
    id: "ws2812b_strip",
    name: "WS2812B LED Pixel Strip (1 m)",
    supplier: "bitbyg",
    unitPriceDk: 72.5,
    unitPriceBulk: bulk(72.5),
    url: "https://bitbyg.dk/shop/ws2812b-led-pixel-strip-60-pixels-leds-m-btf-lighting/",
    note: "Adresserbar 60 LED/m RGB-strip til 6-zoners belysning",
  },
  mosfet_irf520: {
    id: "mosfet_irf520",
    name: "IRF520 MOSFET Driver Modul",
    supplier: "bitbyg",
    unitPriceDk: 13.75,
    unitPriceBulk: bulk(13.75),
    url: "https://bitbyg.dk/shop/irf520-mosfet-driver-modul/",
    note: "PWM MOSFET driver-modul til pumpe, elektromagnet, blæser & varme",
  },
  pump_5v: {
    id: "pump_5v",
    name: "Mini Vandpumpe 5V",
    supplier: "bitbyg",
    unitPriceDk: 48.75,
    unitPriceBulk: bulk(48.75),
    url: "https://bitbyg.dk/shop/mini-dykvandspumpe-5v/",
    note: "5 V minipumpe til standalone vakuum- og væskemoduler",
  },
  electromagnet_12v: {
    id: "electromagnet_12v",
    name: "Elektromagnet P20-15 (12V DC)",
    supplier: "bitbyg",
    unitPriceDk: 51.25,
    unitPriceBulk: bulk(51.25),
    url: "https://bitbyg.dk/shop/elektromagnet/",
    note: "Ø20×15 mm løftemagnet til DELTA_15 adapter",
  },
  pot_10k: {
    id: "pot_10k",
    name: "Potentiometer 10K",
    supplier: "bitbyg",
    unitPriceDk: 6.25,
    unitPriceBulk: bulk(6.25),
    url: "https://bitbyg.dk/shop/potentiometer/",
    note: "10 kΩ lineært drejepotentiometer til 4-DOF Mimic Master-arm",
  },
  ds3218_270: {
    id: "ds3218_270",
    name: "DS3218 270° 20 kg·cm Servo",
    supplier: "bitbyg",
    unitPriceDk: 135.0,
    unitPriceBulk: bulk(135.0),
    url: "https://bitbyg.dk/?s=servo&post_type=product",
    note: "Specialiseret Heavy-Duty 270° 20 kg·cm servo til SCARA HD, 6-DOF J2 & Carrier 3:1",
  },

  // ── RS Components DK (specialiseret industri-mekanik & 2020-profiler) ────
  vslot_2020: {
    id: "vslot_2020",
    name: "2020 Alu-profil (20×20 mm)",
    supplier: "rs-dk",
    unitPriceDk: 65.0,
    unitPriceBulk: bulk(65.0),
    url: "https://dk.rs-online.com/web/c/?searchTerm=20x20+aluminium+profile",
    note: "Pris pr. meter · RS Components DK (3DEksperten lagerfører ikke længere 2020-profiler)",
  },
  suction_cup_m5: {
    id: "suction_cup_m5",
    name: "Sugekop M5 + PU-slange",
    supplier: "rs-dk",
    unitPriceDk: 85.0,
    unitPriceBulk: bulk(85.0),
    url: "https://dk.rs-online.com/web/c/?searchTerm=sugekop+M5",
    note: "Industriel M5 silikonesugekop + Ø4 mm PU-vakuumslange",
  },
  mgn12h: {
    id: "mgn12h",
    name: "MGN12H Lineær Skinne + Slæde",
    supplier: "rs-dk",
    unitPriceDk: 285.0,
    unitPriceBulk: bulk(285.0),
    url: "https://dk.rs-online.com/web/c/?searchTerm=MGN12H",
    note: "300 mm præcisionsstålskinne + slæde til SCARA Heavy Duty",
  },
  linear_actuator: {
    id: "linear_actuator",
    name: "12V Lineær Aktuator (50 mm slag)",
    supplier: "rs-dk",
    unitPriceDk: 265.0,
    unitPriceBulk: bulk(265.0),
    url: "https://dk.rs-online.com/web/c/?searchTerm=line%C3%A6r+aktuator",
    note: "Selvlåsende 12 V teleskopisk lineær aktuator til Stewart 6-UPS",
  },
} as const satisfies Record<string, CotsItem>;

export type CotsId = keyof typeof COTS;

export function cotsPrice(id: CotsId, qty: number, priceMode: PriceMode): number {
  const item = COTS[id];
  const unit = priceMode === "student" ? item.unitPriceBulk : item.unitPriceDk;
  return Math.round(unit * qty * 100) / 100;
}

export function cotsLink(id: CotsId, label?: string) {
  const item = COTS[id];
  return {
    label: label ?? item.name,
    query: item.name,
    url: item.url,
  };
}

/**
 * Builds a live Shopify 1-click Cart Permalink for 3DEksperten.dk.
 * Aggregates duplicate Shopify variant IDs by summing `Math.max(1, Math.ceil(qty))`.
 */
export function build3dekspertenCartUrl(
  items: { cotsId: CotsId; qty: number }[]
): string | null {
  const counts = new Map<string, number>();
  for (const { cotsId, qty } of items) {
    const item: CotsItem = COTS[cotsId];
    if (item.supplier !== "3deksperten" || !item.shopifyVariantId) continue;
    const intQty = Math.max(1, Math.ceil(qty));
    counts.set(
      item.shopifyVariantId,
      (counts.get(item.shopifyVariantId) ?? 0) + intQty
    );
  }
  if (counts.size === 0) return null;
  const pairs = Array.from(counts.entries()).map(([vid, q]) => `${vid}:${q}`);
  return `https://3deksperten.dk/cart/${pairs.join(",")}?storefront=true`;
}
