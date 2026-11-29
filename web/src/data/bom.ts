import type { ConfigState, MachineId, PriceMode } from "./machines";

export type SupplierKey = "elektronik-lavpris" | "3deksperten" | "rs-dk";

export interface SupplierInfo {
  key: SupplierKey;
  name: string;
  tagline: string;
  badgeClass: string;
  searchUrl: (q: string) => string;
}

export const SUPPLIERS: Record<SupplierKey, SupplierInfo> = {
  "elektronik-lavpris": {
    key: "elektronik-lavpris",
    name: "Elektronik-Lavpris.dk",
    tagline: "Al elektronik, MCU, servoer, sensorer & 24 V moduler (DK-lager)",
    badgeClass:
      "border-sky-500/35 bg-sky-500/10 text-sky-700 dark:text-sky-300",
    searchUrl: (q) =>
      `https://elektronik-lavpris.dk/search?q=${encodeURIComponent(q)}`,
  },
  "3deksperten": {
    key: "3deksperten",
    name: "3DEksperten.dk",
    tagline: "Alu-profiler, lejer, bolte, NEMA 17 & PETG/PLA+ (DK-lager)",
    badgeClass:
      "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    searchUrl: (q) =>
      `https://3deksperten.dk/catalogsearch/result/?q=${encodeURIComponent(q)}`,
  },
  "rs-dk": {
    key: "rs-dk",
    name: "RS Components DK",
    tagline: "Industriel 24 V pneumatik / trykluft-vakuumejektor",
    badgeClass:
      "border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    searchUrl: (q) =>
      `https://dk.rs-online.com/web/c/?searchTerm=${encodeURIComponent(q)}`,
  },
};

export interface BomLine {
  id: string;
  name: string;
  spec: string;
  qty: string;
  supplier: SupplierKey;
  searchQuery: string;
  priceIncVat: number; // DKK inkl. moms
  isAddon?: boolean;
}

export function buildBomLines(
  machineId: MachineId,
  config: ConfigState,
  priceMode: PriceMode
): BomLine[] {
  const s = priceMode === "student";

  if (machineId === "delta") {
    const c = config.delta;
    const lines: BomLine[] = [
      {
        id: "d-servos",
        name: "3× Skulder-servoer (MG996R / DS3218)",
        spec: "Metal-gear 180° inkl. 25T alu-horn",
        qty: "3 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "MG996R servo",
        priceIncVat: s ? 60 : 135,
      },
      {
        id: "d-ctrl",
        name: "ESP32 + W5500 LAN + PCA9685 + 5 V PSU",
        spec: "Plug-and-play moduler (0 løse modstande/kondensatorer)",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "ESP32 W5500 PCA9685",
        priceIncVat: s ? 60 : 120,
      },
      {
        id: "d-bearings",
        name: "625ZZ Kuglelejer + 12× POS3 M3 Kugleled",
        spec: "3× 625ZZ (5×16×5 mm) + 12× POS3 han-gevind fiskøjer",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "625ZZ kugleleje",
        priceIncVat: s ? 55 : 114,
      },
      {
        id: "d-fasteners",
        name: "M3/M4 Skruesæt + M3 Smelteindsatse + Forlængere",
        spec: "12× M3×5×4 messingindsatse, M3/M4 bolte, strips & servoforlængere",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3 gevindindsats",
        priceIncVat: s ? 8 : 25,
      },
      {
        id: "d-filament",
        name: "PETG / PLA+ Filament (~465 g)",
        spec: "Alle printede dele (PETG til arme & styringsboks)",
        qty: "0,5 kg",
        supplier: "3deksperten",
        searchQuery: "PETG filament 1.75",
        priceIncVat: s ? 25 : 40,
      },
    ];

    if (c.mount === "alu2020") {
      lines.push({
        id: "d-alu",
        name: "3× 2020 V-Slot Alu-profiler (350 mm) + Hjørnebeslag",
        spec: "Inkl. 6× hjørnebeslag & 13× M4 T-møtrikker",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "2020 V-slot profil",
        priceIncVat: s ? 0 : 65,
      });
    } else {
      lines.push({
        id: "d-overhead",
        name: "M5 Montagebolte / Træskruer til Loft/Bjælke",
        spec: "6× M5-bolte til 3× DELTA_13 + 2× skruer til DELTA_14 (0 alu-profiler!)",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M5 skrue",
        priceIncVat: 12,
        isAddon: true,
      });
    }

    if (c.tool === "gripper") {
      lines.push({
        id: "d-sg90",
        name: "SG90 / MG90S Mikro-Servo (Parallelgriber)",
        spec: "Til DELTA_07/08 parallelgriber",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "SG90 servo",
        priceIncVat: s ? 10 : 25,
      });
    } else if (c.tool === "suction") {
      if (c.vacuumSrc === "ejector24v") {
        lines.push({
          id: "d-vac-ej",
          name: "Silikone-sugekop (M5) + Ø4 mm PU-slange + 24 V Ejektor",
          spec: "Tilsluttes lab-trykluft (kun slange på DELTA_12)",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "vakuum sugekop M5",
          priceIncVat: 45,
          isAddon: true,
        });
      } else {
        lines.push({
          id: "d-vac-pump",
          name: "5 V Mini-Vakuumpumpe + MOSFET-modul + Sugekop (M5)",
          spec: "Standalone uden trykluft · monteres på DELTA_12",
          qty: "1 sæt",
          supplier: "elektronik-lavpris",
          searchQuery: "5V mini luftpumpe MOSFET",
          priceIncVat: 75,
          isAddon: true,
        });
      }
    } else if (c.tool === "magnet") {
      lines.push({
        id: "d-mag",
        name: "P20/15 Holdemagnet (5 V/24 V) + MOSFET m. flyback-diode",
        spec: "Ø20×15 mm løftemagnet til DELTA_15 adapter",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "elektromagnet 20x15 MOSFET",
        priceIncVat: 45,
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "d-pen",
        name: "Standard Whiteboard-tusch (Ø10–12 mm)",
        spec: "Spændes i DELTA_16 med M3 fingerskrue",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "M3 fingerskrue",
        priceIncVat: 10,
        isAddon: true,
      });
    }

    if (c.plc24v) {
      lines.push({
        id: "d-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler + 4-ch Udgangsmodul",
        spec: "Boltes på DELTA_10 side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "PC817 4 kanal optokobler 24V",
        priceIncVat: 55,
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "dof6") {
    const c = config.dof6;
    const lines: BomLine[] = [
      {
        id: "r-servos",
        name: s ? "4× MG996R + 4× SG90/MG90S Servoer" : "1× DS3218 + 2× MG996R + 4× MG90S",
        spec: "Komplet drivlinje J1–J6 + Griber",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "MG996R MG90S servo",
        priceIncVat: s ? 77 : 285,
      },
      {
        id: "r-ctrl",
        name: "ESP32 DevKit + PCA9685 + 5 V / 8 A PSU",
        spec: "Plug-and-play styring på MB2 skuffe (0 løse komponenter)",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "ESP32 PCA9685 5V strømforsyning",
        priceIncVat: s ? 56 : 314,
      },
      {
        id: "r-bearings",
        name: "2× 6704ZZ + 2× 625ZZ Lejer + Stålkugler + Skruesæt",
        spec: "Rinnegan stålkugler (Ø3 mm) + M3/M4 bolte & skiver",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "625ZZ 6704ZZ kugleleje",
        priceIncVat: s ? 55 : 125,
      },
      {
        id: "r-filament",
        name: "PETG & PLA+ Filament (~362 g)",
        spec: "PETG til B1/B2/M1/M2/MB2 + PLA+ til øvrige 27 dele",
        qty: "0,5 kg",
        supplier: "3deksperten",
        searchQuery: "PETG filament 1.75",
        priceIncVat: s ? 28 : 75,
      },
    ];
    if (c.mimic) {
      lines.push({
        id: "r-mimic",
        name: "4× B10K Potentiometre (WH148) + 1× Taktil Knap",
        spec: "Til 4-DOF Mimic Master-arm (Plade 4)",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "B10K potentiometer WH148",
        priceIncVat: s ? 12 : 55,
      });
    }
    if (c.tool === "suction") {
      lines.push({
        id: "r-suc",
        name: "5 V Mini-Vakuumpumpe + Sugekop (M5) + Ø4 mm Slange",
        spec: "Passer i DOF6_OPT_01 J6 bajonet-værktøj",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "5V mini luftpumpe",
        priceIncVat: 60,
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "r-pen",
        name: "Whiteboard-tusch (Ø10–12 mm) + M3 Fingerskrue",
        spec: "Til DOF6_OPT_02 TCP-kalibreringspind",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "M3 fingerskrue",
        priceIncVat: 10,
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "r-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul",
        spec: "Boltes på MB1 side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "PC817 4 kanal optokobler 24V",
        priceIncVat: 55,
        isAddon: true,
      });
    }
    return lines;
  }

  if (machineId === "conveyor") {
    const c = config.conveyor;
    const lenFactor = c.length === "300" ? 0 : c.length === "450" ? 40 : 80;
    const lines: BomLine[] = [
      {
        id: "c-nema",
        name: "NEMA 17 Steppermotor (17HS4401, 1,7 A / 40 mm)",
        spec: "Ny standard NEMA 17 med Ø5 mm aksel",
        qty: "1 stk.",
        supplier: "3deksperten",
        searchQuery: "NEMA 17 17HS4401",
        priceIncVat: s ? 149 : 169,
      },
      {
        id: "c-coupler",
        name: "5×8 mm Fleksibel Aluminium Akselkobling",
        spec: "Kobler Ø5 mm NEMA 17 til Ø8 mm drivaksel",
        qty: "1 stk.",
        supplier: "3deksperten",
        searchQuery: "akselkobling 5x8",
        priceIncVat: s ? 19 : 25,
      },
      {
        id: "c-mech",
        name: `2× 2020 V-Slot Alu (${c.length} mm) + 4× 608ZZ + Ø8 mm Aksler + Skruer`,
        spec: "Inkl. kædestifter, fjedre til strammer & M3/M4 skruesæt",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "2020 V-slot 608ZZ",
        priceIncVat: (s ? 32 : 93) + lenFactor,
      },
      {
        id: "c-fil",
        name: "PETG / PLA+ Filament (Rev K2 kædeled & vanger)",
        spec: "PETG til kædeled, split-clamp drivhjul & styringsboks",
        qty: "0,7 kg",
        supplier: "3deksperten",
        searchQuery: "PETG filament 1.75",
        priceIncVat: s ? 38 : 72,
      },
      {
        id: "c-ctrl",
        name: "ESP32 + TMC2209 UART + W5500 LAN + FC-03 Encoder",
        spec: "Plug-and-play moduler i CONV_09 (Modbus TCP + StallGuard4)",
        qty: "1 sæt",
        supplier: "elektronik-lavpris",
        searchQuery: "ESP32 TMC2209 W5500",
        priceIncVat: s ? 75 : 144,
      },
    ];
    if (c.sensors.inductiveM12) {
      lines.push({
        id: "c-m12",
        name: "LJ12A3-4-Z/BX M12 Induktiv Metalsensor (6–36 V)",
        spec: "Monteres i CONV_OPT_01 · kobles via PC817 til ESP32",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "LJ12A3-4-Z/BX induktiv sensor",
        priceIncVat: 40,
        isAddon: true,
      });
    }
    if (c.sensors.colorTcs) {
      lines.push({
        id: "c-tcs",
        name: "TCS34725 RGB Farvesensor-modul (I2C)",
        spec: "Monteres i CONV_OPT_02 m. indbygget lysskærm",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "TCS34725 farvesensor",
        priceIncVat: 35,
        isAddon: true,
      });
    }
    if (c.sensors.tofVl53) {
      lines.push({
        id: "c-tof",
        name: "VL53L0X Laser Time-of-Flight Sensor (I2C 3,3 V)",
        spec: "Monteres i CONV_OPT_03 til afstands-/højdemåling",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "VL53L0X laser sensor",
        priceIncVat: 35,
        isAddon: true,
      });
    }
    if (c.sensors.ultrasonic) {
      lines.push({
        id: "c-us",
        name: "HC-SR04P Ultralydssensor (3,3 V–5 V udgave)",
        spec: "Monteres i CONV_OPT_04 uden løse spændingsdelere",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "HC-SR04P ultralyd",
        priceIncVat: 20,
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "c-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul",
        spec: "Boltes på CONV_09 side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 stk.",
        supplier: "elektronik-lavpris",
        searchQuery: "PC817 4 kanal optokobler 24V",
        priceIncVat: 55,
        isAddon: true,
      });
    }
    return lines;
  }

  // IoT Smart House
  return [
    {
      id: "h-ctrl",
      name: "ESP32 + W5500 LAN + 12 V/2 A PSU + LM2596S + WAGO 221",
      spec: "Komplet strøm- og netværkspakke til kældermodul",
      qty: "1 sæt",
      supplier: "elektronik-lavpris",
      searchQuery: "ESP32 LM2596S WAGO 221",
      priceIncVat: s ? 102 : 195,
    },
    {
      id: "h-sens",
      name: "DHT22 + BH1750 Lux + INA219 + AM312 PIR + Reed + Vand",
      spec: "Komplet BMS-sensorpakke (6 rum)",
      qty: "1 sæt",
      supplier: "elektronik-lavpris",
      searchQuery: "DHT22 BH1750 INA219",
      priceIncVat: s ? 89 : 182,
    },
    {
      id: "h-act",
      name: "3× SG90 + 2-ch MOSFET + 4010 Blæser + Varmer + WS2812B",
      spec: "Dør, vindue, tagspjæld, HVAC & 6-zoners RGB-lys",
      qty: "1 sæt",
      supplier: "elektronik-lavpris",
      searchQuery: "SG90 WS2812B 4010 blæser",
      priceIncVat: s ? 139 : 279,
    },
    {
      id: "h-mech",
      name: "PETG + PLA+ Filament (~890 g) + M3 Skruesæt",
      spec: "Alle 24 OpenCASCADE-dele + M3 skruer/fingerskruer",
      qty: "1 sæt",
      supplier: "3deksperten",
      searchQuery: "PLA+ PETG filament M3 skruer",
      priceIncVat: s ? 165 : 184,
    },
  ];
}
