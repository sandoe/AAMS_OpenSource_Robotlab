import type { ConfigState, MachineId, PriceMode } from "./machines";

export type SupplierKey = "bitbyg" | "3deksperten" | "rs-dk" | "modelhobbyshop" | "let-elektronik";

export interface SupplierInfo {
  key: SupplierKey;
  name: string;
  tagline: string;
  badgeClass: string;
  searchUrl: (q: string) => string;
}

export const SUPPLIERS: Record<SupplierKey, SupplierInfo> = {
  bitbyg: {
    key: "bitbyg",
    name: "BitByg.dk",
    tagline: "NEMA 17, ESP32, LM2596S, sensorer & servoer (DK-lager)",
    badgeClass: "border-sky-500/35 bg-sky-500/10 text-sky-700 dark:text-sky-300",
    searchUrl: (q) => `https://bitbyg.dk/?s=${encodeURIComponent(q)}&post_type=product`,
  },
  "3deksperten": {
    key: "3deksperten",
    name: "3DEksperten.dk",
    tagline: "BTT TMC2209 V1.3, 5×8 mm akselkobling, M3/M4 skruesæt & PETG/PLA+ filament (DK-lager)",
    badgeClass: "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    searchUrl: (q) => `https://3deksperten.dk/search?q=${encodeURIComponent(q)}`,
  },
  "rs-dk": {
    key: "rs-dk",
    name: "RS Components DK",
    tagline: "2020 alu-profiler, 608-2RS lejer, Ø8 mm aksler, M3/M4 skruer & WAGO (Dansk CVR/EAN)",
    badgeClass: "border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    searchUrl: (q) => `https://dk.rs-online.com/web/c/?searchTerm=${encodeURIComponent(q)}`,
  },
  modelhobbyshop: {
    key: "modelhobbyshop",
    name: "ModelhobbyShop.dk",
    tagline: "TowerPro MG92B digitale metalgear-mikroservoer (3,5 kg·cm @ 6,0 V, DK-lager)",
    badgeClass: "border-violet-500/35 bg-violet-500/10 text-violet-700 dark:text-violet-300",
    searchUrl: (q) => `https://www.modelhobbyshop.dk/search?q=${encodeURIComponent(q)}`,
  },
  "let-elektronik": {
    key: "let-elektronik",
    name: "Let-Elektronik.dk",
    tagline: "ESP32, sensorer, DC-DC buck, WAGO, NTC & dansk skolefakturering (DK-lager)",
    badgeClass: "border-cyan-500/35 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300",
    searchUrl: (q) => `https://www.let-elektronik.dk/search?q=${encodeURIComponent(q)}`,
  },
};

export interface BomSearchLink {
  label: string;
  query: string;
}

export interface BomCartItem {
  label: string;
  qty: number;
  productId?: string;
  variantId?: string;
  rsStockNo?: string;
  productUrl?: string;
}

export interface BomLine {
  cartItems?: BomCartItem[];
  id: string;
  name: string;
  spec: string;
  qty: string;
  supplier: SupplierKey;
  searchQuery: string;
  /** Optional split links for bundled rows so every click hits real products (>0 results) */
  links?: BomSearchLink[];
  priceIncVat: number; // Realistisk 2026 DKK inkl. 25 % moms
  isAddon?: boolean;
}

/**
 * Verificerede 2026 danske løssalgspriser (Lab / Enkeltstk., inkl. moms)
 * vs. realistiske 10+ stk. klassesæt-/bulk-priser (Studenter / Klassesæt).
 * Alle søgelinks er live-verificerede på BitByg.dk, 3DEksperten.dk og RS DK (>0 produkter).
 */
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
        name: "3× Skulder-servoer (DS3218 20 kg·cm Digital Metal-Gear)",
        spec: "Standard i styrkeberegning (28/28 kriterier SF ≥ 1,50 · 5,96 @ 100 g / 6 m/s², 2,22 @ 1 kg hook / 2 m/s²)",
        qty: "3 stk.",
        supplier: "rs-dk",
        searchQuery: "DS3218",
        priceIncVat: s ? 299 : 345,
      },
      {
        id: "d-ctrl",
        name: "ESP32 DevKit + W5500 Ethernet + PCA9685 PWM",
        spec: "Plug-and-play moduler (0 løse modstande/kondensatorer)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          { label: "ESP32", query: "ESP32" },
          { label: "W5500", query: "W5500" },
          { label: "PCA9685", query: "PCA9685" },
        ],
        priceIncVat: s ? 142 : 189,
      },
      {
        id: "d-psu",
        name: "5 V / 8–10 A (50 W) Switching Strømforsyning",
        spec: "Direkte på PCA9685 V+ (IKKE gennem 2–3 A LM2596S!) · stabil strøm til 3× DS3218",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "strømforsyning",
        priceIncVat: s ? 109 : 129,
      },
      {
        id: "d-bearings",
        name: "3× 625ZZ Kuglelejer + 12× POS3 M3 Kugleled (225 mm C-C)",
        spec: "3× 625ZZ + 12× POS3 han-gevind fiskøjer til 193 mm printstænger (225 mm C-C)",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "625ZZ",
        priceIncVat: s ? 158 : 210,
      },
      {
        id: "d-fasteners",
        name: "M3/M4 Skruesæt + M3 Smelteindsatse + Servoforlængere",
        spec: "12× M3×5×4 messingindsatse, bolte, strips & 4× 22 AWG JR-forlængere",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "gevindindsats",
        links: [
          { label: "Gevindindsats", query: "gevindindsats" },
          { label: "M3 skruer", query: "M3" },
        ],
        priceIncVat: s ? 55 : 75,
      },
      {
        id: "d-filament",
        name: "PETG Filament (856 g inkl. Testplade 0 · 30 % gyroid)",
        spec: "PrusaSlicer 2.9.6: 807 g produktion / 856 g inkl. Testplade 0 (+266 g hvis printede demo-søjler)",
        qty: "0,86 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        priceIncVat: s ? 139 : 172,
      },
    ];

    if (c.mount === "alu2020") {
      lines.push({
        id: "d-alu",
        name: "3× 2020 V-Slot Alu-profiler (350 mm) + Hjørnebeslag & T-møtrikker",
        spec: "1,05 m 2020-profil (~75 kr.) + 6× hjørnebeslag & 13× M4 T-møtrikker",
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "2020 aluminium profil",
        priceIncVat: s ? 99 : 135,
      });
    } else {
      lines.push({
        id: "d-overhead",
        name: "M5 Montagebolte / Træskruer til Loft/Bjælke",
        spec: "6× M5-bolte til 3× DELTA_13 + 2× skruer til DELTA_14 (sparer 3× alu-profiler!)",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M5",
        priceIncVat: s ? 15 : 19,
        isAddon: true,
      });
    }

    if (c.tool === "gripper") {
      lines.push({
        id: "d-sg90",
        name: "SG90 / MG90S Mikro-Servo (Parallelgriber)",
        spec: "Til DELTA_07/08 parallelgriber",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "SG90",
        priceIncVat: s ? 21 : 28,
      });
    } else if (c.tool === "suction") {
      if (c.vacuumSrc === "ejector24v") {
        lines.push({
          id: "d-vac-ej",
          name: "Silikone-sugekop (M5) + Ø4 mm PU-slange (til eksist. 24 V lab-ejektor)",
          spec: "Monteres på DELTA_12 (tilkøb af ny 24 V Festo/SMC ejektor: +ca. 300 kr.)",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "sugekop M5",
          priceIncVat: s ? 39 : 49,
          isAddon: true,
        });
      } else {
        lines.push({
          id: "d-vac-pump",
          name: "5 V Mini-Vakuumpumpe + MOSFET-modul + Sugekop (M5)",
          spec: "Standalone uden trykluft · monteres på DELTA_12",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "pumpe",
          links: [
            { label: "Pumpe", query: "pumpe" },
            { label: "MOSFET", query: "MOSFET" },
          ],
          priceIncVat: s ? 75 : 95,
          isAddon: true,
        });
      }
    } else if (c.tool === "magnet") {
      lines.push({
        id: "d-mag",
        name: "P20/15 Holdemagnet (5 V/24 V) + MOSFET m. flyback-diode",
        spec: "Ø20×15 mm løftemagnet til DELTA_15 adapter",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "elektromagnet",
        links: [
          { label: "Elektromagnet", query: "elektromagnet" },
          { label: "MOSFET", query: "MOSFET" },
        ],
        priceIncVat: s ? 55 : 69,
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "d-pen",
        name: "Standard Whiteboard-tusch (Ø10–12 mm) + M3 Fingerskrue",
        spec: "Spændes i DELTA_16",
        qty: "1 stk.",
        supplier: "3deksperten",
        searchQuery: "M3",
        priceIncVat: s ? 15 : 19,
        isAddon: true,
      });
    }

    if (c.plc24v) {
      lines.push({
        id: "d-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul",
        spec: "Boltes på DELTA_10 side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817",
        priceIncVat: s ? 39 : 49,
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "scara") {
    const c = config.scara;
    const lines: BomLine[] = [
      {
        id: "s-zdrive",
        name: "NEMA 17 (17HS4401) + BTT TMC2209 V1.3 + 5×8 mm Flex Coupler",
        spec: "Lydløs Z-akse m. StallGuard4 sensorløs homing (0,05 mm opløsning)",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "NEMA 17",
        links: [
          { label: "NEMA 17", query: "NEMA 17" },
          { label: "TMC2209", query: "TMC2209" },
          { label: "Coupler", query: "coupler" },
        ],
        priceIncVat: s ? 65 : 148,
      },
      {
        id: "s-column",
        name: "2020 V-Slot Alu-profil (300 mm) + T8×8 Spindel (300 mm) + 1× 608ZZ",
        spec: "Vertikal søjle + T8 messingmøtrik + 1× 608ZZ i topkappen (koaksial direkte-drev J1/J2/J4)",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "2020 aluminium profil",
        links: [
          { label: "2020 Alu", query: "2020 aluminium profil" },
          { label: "608ZZ", query: "608-2RS" },
          { label: "T8 Spindel", query: "T8" },
        ],
        priceIncVat: s ? 35 : 90,
      },
      {
        id: "s-servos",
        name: "2× MG996R (J1+J2) + 2× SG90 (J4+Griber) + 2× 25T Alu-Horn",
        spec: "Koaksial direkte-drev L1=150 mm + L2=130 mm (J1 ±90°, J2 −135..+30°, J4 ±90°) · tjek MG996R vandring (~159–180°)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "MG996R",
        links: [
          { label: "MG996R", query: "MG996R" },
          { label: "SG90", query: "SG90" },
          { label: "25T alu horn", query: "25T alu horn" },
        ],
        priceIncVat: s ? 119 : 189,
      },
      {
        id: "s-ctrl",
        name: "ESP32 DevKit V1 + PCA9685 16-ch PWM + LM2596S 5 V Buck + WAGO 221",
        spec: "Analytisk SCARA IK + Wi-Fi/USB (IP 192.168.10.55) · W5500 SPI er valgfri udvidelse",
        qty: "1 sæt",
        supplier: "let-elektronik",
        searchQuery: "ESP32",
        links: [
          { label: "ESP32", query: "ESP32" },
          { label: "PCA9685", query: "PCA9685" },
          { label: "LM2596", query: "LM2596" },
        ],
        priceIncVat: s ? 45 : 95,
      },
      {
        id: "s-fasteners",
        name: "M2/M3/M4/M5 Skruesæt + Ø7 skiver + M3 Smelteindsatse + T-møtrikker",
        spec: "4× M3 gennem Ø3,3 i PETG ind i 25T alu-horn · 4× M2 selvskærende til J4 SG90-horn (ingen akselstifter)",
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "M3 ISO 4762",
        links: [
          { label: "Gevindindsats", query: "gevindindsats" },
          { label: "M3 skruer", query: "M3" },
        ],
        priceIncVat: s ? 15 : 38,
      },
      {
        id: "s-filament",
        name: "PETG & PLA+ Filament (789 g slicet til 11 dele / 4 plader)",
        spec: "PrusaSlicer MK4 (4 perim., 30 % gyroid, 62 t 40 m · budget 200 kr./kg inkl. moms)",
        qty: "0,79 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        priceIncVat: s ? 68 : 158,
      },
    ];

    if (c.variant === "heavy_duty") {
      lines.push(
        {
          id: "s-hd-rail",
          name: "MGN12H 300 mm Lineær Stålskinne + Vogn (Z-akse opgradering)",
          spec: "Boltes på bagsiden (-X) af 2020-søjlen · eliminerer vrid ved 1,5–2,0 kg nyttelast",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "MGN12H",
          priceIncVat: s ? 145 : 195,
          isAddon: true,
        },
        {
          id: "s-hd-servos",
          name: "Opgradering: 2× DS3218 (20 kg) J1/J2 + 2× MG996R (J4 & Heavy Griber)",
          spec: "Merpris ift. standard-servoer · højt holdemoment til 1,5–2,0 kg nyttelast",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "servo",
          links: [
            { label: "20 kg Servoer", query: "servo" },
            { label: "MG996R", query: "MG996R" },
          ],
          priceIncVat: s ? 115 : 165,
          isAddon: true,
        },
        {
          id: "s-hd-fil",
          name: "Ekstra PETG til Heavy Duty forstærkede boks-arme (~0,35 kg)",
          spec: "Til SCARA_HD_03, HD_04, HD_05 & HD_07 (Heavy Duty opgraderingsplade)",
          qty: "0,35 kg",
          supplier: "3deksperten",
          searchQuery: "PETG",
          priceIncVat: s ? 42 : 65,
          isAddon: true,
        }
      );
    }

    if (c.tool === "gripper") {
      lines.push({
        id: "s-sg90",
        name: "SG90 / MG90S Mikro-Servo (Parallelgriber)",
        spec: "Til SCARA_07/08 parallelgriber på 32 × 18 mm værktøjsflange",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "SG90",
        priceIncVat: s ? 21 : 28,
      });
    } else if (c.tool === "suction") {
      lines.push(
        {
          id: "s-vac-pump",
          name: "5 V Mini-Vakuumpumpe + MOSFET-modul (til DELTA_12)",
          spec: "Standalone vakuum uden trykluft · styres fra PCA9685 CH4",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "pumpe",
          links: [
            { label: "Pumpe", query: "pumpe" },
            { label: "MOSFET", query: "MOSFET" },
          ],
          priceIncVat: s ? 55 : 69,
          isAddon: true,
        },
        {
          id: "s-vac-cup",
          name: "Silikone-sugekop (M5) + Ø4 mm PU-slange",
          spec: "Monteres på DELTA_12 adapter på SCARA_06 32 × 18 mm flange",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "sugekop M5",
          priceIncVat: s ? 20 : 26,
          isAddon: true,
        }
      );
    } else if (c.tool === "magnet") {
      lines.push({
        id: "s-mag",
        name: "P20/15 Holdemagnet (5 V/24 V) + MOSFET m. flyback-diode",
        spec: "Ø20×15 mm løftemagnet til DELTA_15 adapter (32 × 18 mm flange)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "elektromagnet",
        links: [
          { label: "Elektromagnet", query: "elektromagnet" },
          { label: "MOSFET", query: "MOSFET" },
        ],
        priceIncVat: s ? 55 : 69,
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "s-pen",
        name: "Standard Whiteboard-tusch (Ø10–12 mm) + M3 Fingerskrue",
        spec: "Spændes i DELTA_16 pen-holder på SCARA_06",
        qty: "1 stk.",
        supplier: "3deksperten",
        searchQuery: "M3",
        priceIncVat: s ? 15 : 19,
        isAddon: true,
      });
    }

    if (c.psu12v) {
      lines.push({
        id: "s-psu",
        name: "12 V / 3 A (36 W) Switching Strømforsyning",
        spec: "Kun nødvendig hvis du ikke bruger værkstedets 12 V / 24 V lab-forsyning",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "strømforsyning",
        priceIncVat: s ? 79 : 119,
        isAddon: true,
      });
    }
    if (c.w5500) {
      lines.push({
        id: "s-w5500",
        name: "W5500 SPI Ethernet LAN-modul (Modbus TCP port 502)",
        spec: "Valgfrit kabelnetværk — udelades hvis ESP32 kører WiFi eller USB",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        priceIncVat: s ? 35 : 49,
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "s-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul",
        spec: "Boltes på SCARA_09 +Y side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817",
        priceIncVat: s ? 35 : 49,
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "stewart") {
    const c = config.stewart;
    const isLinear = c.mode === "linear_ups";
    const lines: BomLine[] = [
      isLinear
        ? {
            id: "st-ups-actuators",
            name: "6× Mikro Lineære Aktuatorer (koncept / valgfri 6-UPS)",
            spec: "STEW_05/06/07 er kun printede huse/stempler/kardanled — motor/spindel skal designes særskilt",
            qty: "6 stk.",
            supplier: "rs-dk",
            searchQuery: "lineær aktuator",
            priceIncVat: s ? 898 : 1170,
          }
        : {
            id: "st-rus-servos",
            name: "6× MG996R Metal-Gear Servoer (uden metalhorn — se separat linje)",
            spec: "6-RUS hurtig Stewart-platform (SF_min = 2,85 @ 0,5 kg nyttelast, 1,4 A stall pr. servo)",
            qty: "6 stk.",
            supplier: "bitbyg",
            searchQuery: "MG996R",
            links: [
              { label: "MG996R", query: "MG996R" },
              { label: "Servoer", query: "servo" },
            ],
            priceIncVat: s ? 348 : 465,
          },
      {
        id: "st-horns",
        name: "6× Ø25 mm 25T Aluminium-servohorn + 24× M3 hornbolte",
        spec: "4× M3 på Ø16 mm BCD (45/135/225/315°) + rustfri A2 bolte 8–10 mm",
        qty: "6 + 24 stk.",
        supplier: "bitbyg",
        searchQuery: "25T servohorn",
        priceIncVat: 234,
      },
      {
        id: "st-estop",
        name: "Nødstopknap (NC, rød svamp Ø22 mm, til GPIO 32)",
        spec: "Softwarenødstop tjekkes FØR opstart/HOME (ikke PL-certificeret)",
        qty: "1 stk.",
        supplier: "rs-dk",
        searchQuery: "22 mm nødstop NC",
        priceIncVat: 149,
      },
      {
        id: "st-joints",
        name: "12× POS3 M3 Sfæriske Kugleled + M3 Bolte & Messingindsatse",
        spec: "6 stænger × 2 kugleled / Cardan-led = 0 slør i alle 6 frihedsgrader",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3",
        links: [
          { label: "M3 bolte", query: "M3" },
          { label: "Gevindindsats", query: "gevindindsats" },
        ],
        priceIncVat: s ? 145 : 195,
      },
      {
        id: "st-ctrl",
        name: "ESP32 DevKit V1 + PCA9685 16-ch I2C PWM-driver",
        spec: "Plug-and-play styring i STEW_01 elektronikbrønd · indbygget 6-DOF IK + WiFi Web-UI",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          { label: "ESP32", query: "ESP32" },
          { label: "PCA9685", query: "PCA9685" },
        ],
        priceIncVat: s ? 120 : 160,
      },
      {
        id: "st-psu",
        name: isLinear
          ? "12 V / 5 A (60 W) Switching Strømforsyning"
          : "5 V / 10 A (50 W) Switching Strømforsyning + WAGO 221 + 1,5/0,75 mm² ledning & 10 A sikring",
        spec: isLinear
          ? "Stabil 12 V forsyning til 6-UPS koncept"
          : "Servo V+ via WAGO 221 (IKKE gennem PCA9685 PCB!) · ΔU 2,6 % ved 9,1 A fejltilstand",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "strømforsyning",
        priceIncVat: s ? 204 : 239,
      },
      {
        id: "st-filament",
        name: isLinear
          ? "PETG Filament (1.000,61 g slicet, alle 5 plader)"
          : "PETG Filament (656,84 g slicet, 6-RUS plade 1, 2a, 2b, 3)",
        spec: "PrusaSlicer 2.9.6 · 5 perimetre · snug support (kun på plade 4)",
        qty: isLinear ? "1,00 kg" : "0,66 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        priceIncVat: isLinear ? (s ? 159 : 190) : (s ? 125 : 150),
      },
    ];

    if (c.imu) {
      lines.push({
        id: "st-imu",
        name: "MPU6050 6-DOF I2C IMU (I2C 0x68)",
        spec: "50 Hz komplementærfilter til aktiv maritim bølgekompensering / horisont-stabilisering",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "MPU6050",
        priceIncVat: s ? 25 : 35,
        isAddon: true,
      });
    }

    if (c.w5500) {
      lines.push({
        id: "st-w5500",
        name: "W5500 SPI Ethernet LAN-modul (Modbus TCP port 502)",
        spec: "Kablet industrielt LAN til Siemens / WAGO / Codesys PLC (Holding Regs 40001–40010)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        priceIncVat: s ? 35 : 49,
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "asrs") {
    const c = config.asrs;
    // Priser fra machines/08_asrs_warehouse/01_bom/bom_priser_dkk.csv (Rev E — 100 % danske leverandører):
    // 1.397,14 kr. inkl. moms / 1.117,71 kr. ekskl. moms (inkl. 2.628 g slicet PETG + 10 % reserve + NC-stop).
    const lines: BomLine[] = [
      {
        id: "as-filament",
        name: "PETG filament (2.628 g slicet + 10 % reserve = 2,89 kg @ 200 kr./kg)",
        spec: "41 Prusa MK4-plader (193,3 t · 0 mm 2020-aluprofil · alle 53 STL watertight)",
        qty: "2,89 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        priceIncVat: 578,
      },
      {
        id: "as-rods",
        name: "4× Ø8 mm hærdet stålstang (2× 400 mm X + 2× 300 mm Z) + 8× LM8UU lineærlejer",
        spec: "Hybrid kranføring mod bøjning og slør (prespasning i printet X/Z-vogn)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "LM8UU",
        links: [
          { label: "Ø8 Stålstang", query: "8mm aksel" },
          { label: "LM8UU", query: "LM8UU" },
        ],
        priceIncVat: 136,
      },
      {
        id: "as-drive",
        name: "2× NEMA 17 (X+Z) + 1× NEMA 17 pancake 17HS08-1004S (gaffel)",
        spec: "Sekventiel X → Z → Y · Pancake 42×42×20 mm · SF_min = 1,67",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "NEMA 17",
        links: [
          { label: "NEMA 17", query: "NEMA 17" },
          { label: "NEMA 17 pancake", query: "NEMA 17 pancake" },
        ],
        priceIncVat: 225,
      },
      {
        id: "as-z",
        name: "T8×2 300 mm (skæres til 244 mm) + messingmøtrik + 5→8 + 608ZZ + GT2 6 mm rem/trisser",
        spec: "Topmonteret Z-motor + T8×2 spindel + lukket GT2-rem på X og gaffel",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "T8",
        links: [
          { label: "T8 Spindel", query: "T8" },
          { label: "GT2 Rem", query: "GT2" },
        ],
        priceIncVat: 100,
      },
      {
        id: "as-ctrl",
        name: "ESP32 DevKit + 3× TMC2209 + LM2596S 5 V buck",
        spec: "Monteres i printet elektronikboks på reolens bagside (Y=240..282 mm)",
        qty: "1 sæt",
        supplier: "let-elektronik",
        searchQuery: "ESP32",
        links: [
          { label: "ESP32", query: "ESP32" },
          { label: "TMC2209", query: "TMC2209" },
          { label: "LM2596", query: "LM2596" },
        ],
        priceIncVat: 131,
      },
      {
        id: "as-sensors",
        name: "6× mikroswitch endestop (X/Z/Y MIN/MAX) + 2× IR pallesensor",
        spec: "Fysiske endestop på alle 3 akser · Y_HOME → Z_MIN → X_MIN homing",
        qty: "1 sæt",
        supplier: "let-elektronik",
        searchQuery: "endestop",
        priceIncVat: 42,
      },
      {
        id: "as-fasteners",
        name: "12 V 3 A SELV PSU + WAGO 221-415 + NC-stop, pull-ups, VMOT-afkobling & M3/M4 skruer",
        spec: "12 V / 3 A SELV (maks 36 W) · inkl. påkrævet NC-stopkontakt & sikkerhedsreserver",
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "WAGO 221-415",
        links: [
          { label: "M3 bolte", query: "M3" },
          { label: "WAGO 221-415", query: "WAGO" },
        ],
        priceIncVat: 185,
      },
    ];

    if (c.igusChain) {
      lines.push({
        id: "as-igus",
        name: "Ægte Igus E2 micro (Serie 045/06, R18, 0,55 m inkl. 4× endebeslag)",
        spec: "1:1 drop-in på CAD-flanger — erstatter de 3D-printede kædeled",
        qty: "1 stk.",
        supplier: "rs-dk",
        searchQuery: "igus e-chain",
        priceIncVat: 140,
        isAddon: true,
      });
    }
    if (c.w5500) {
      lines.push({
        id: "as-w5500",
        name: "W5500 SPI Ethernet LAN-modul (Modbus TCP port 502)",
        spec: "Kablet LAN uden WiFi-støj i klasselokale · anbefalet ved >15 maskiner",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        priceIncVat: 35,
        isAddon: true,
      });
    }
    if (c.tofSlotCheck) {
      lines.push({
        id: "as-tof",
        name: "VL53L0X Laser Time-of-Flight sensor",
        spec: "Monteres på kran · tjekker tom reolplads før indføring",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "VL53L0X",
        priceIncVat: s ? 35 : 45,
        isAddon: true,
      });
    }
    if (c.psu12v) {
      lines.push({
        id: "as-psu",
        name: "12 V / 3 A (36 W) Ekstern CE SELV Strømforsyning",
        spec: "Valgfrit tilkøb — udelades ved lab-PSU",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "strømforsyning 12V",
        priceIncVat: s ? 79 : 119,
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "hexapod") {
    const c = config.hexapod;
    const isHeavy = c.variant === "heavy";
    const isCarrier = c.variant === "carrier";
    const isTank = c.variant === "tank";
    const supportsPayload = isCarrier || isTank;

    const lines: BomLine[] = isTank
      ? [
          {
            id: "x-tank-steppers",
            name: "6× NEMA 17 (17HS4401) + 6× TMC2209 UART + 6× 5×8 mm Coupler",
            spec: "Selvlåsende vertikale Z-spindelben (10–15 kg nyttelast · 0 W holdevarme ved stilstand)",
            qty: "6 sæt",
            supplier: "3deksperten",
            searchQuery: "NEMA 17",
            links: [
              { label: "NEMA 17", query: "NEMA 17" },
              { label: "TMC2209", query: "TMC2209" },
              { label: "Coupler", query: "coupler" },
            ],
            priceIncVat: s ? 795 : 1090,
          },
          {
            id: "x-tank-rails",
            name: "6× T8×2 Spindel (280 mm) + 6× 2020 V-Slot (280 mm) + 18× 608ZZ",
            spec: "Trapezspindler m. messingmøtrik, 2020 styreskinner & 608ZZ endelejer til 6× Z-tårne",
            qty: "1 sæt",
            supplier: "rs-dk",
            searchQuery: "T8",
            links: [
              { label: "T8 Spindel", query: "T8" },
              { label: "2020 Alu", query: "2020 aluminium profil" },
              { label: "608ZZ", query: "608-2RS" },
            ],
            priceIncVat: s ? 545 : 735,
          },
          {
            id: "x-tank-servos",
            name: "6× MG996R / DS3218 Horisontale Sving-Servoer (inkl. 25T horn)",
            spec: "1× horisontal sving-akse pr. ben på HEX_TANK_03 (bærer nul vertikal vægt — al last ligger i T8×2-spindlerne!)",
            qty: "6 stk.",
            supplier: "bitbyg",
            searchQuery: "MG996R",
            links: [
              { label: "MG996R", query: "MG996R" },
              { label: "Servoer", query: "servo" },
            ],
            priceIncVat: s ? 325 : 430,
          },
          {
            id: "x-tank-ctrl",
            name: "ESP32 DevKit V1 + 1× PCA9685 16-ch PWM + LM2596S 5 V Buck",
            spec: "Styrer 6× horisontale sving-servoer (CH0..CH5) via I2C + 6× TMC2209 STEP/DIR · WiFi Web-UI + IK (bruger 24 V lab-forsyning ved Lab-PSU)",
            qty: "1 sæt",
            supplier: "bitbyg",
            searchQuery: "ESP32",
            links: [
              { label: "ESP32", query: "ESP32" },
              { label: "PCA9685", query: "PCA9685" },
              { label: "LM2596", query: "LM2596" },
            ],
            priceIncVat: s ? 145 : 195,
          },
          {
            id: "x-tank-fasteners",
            name: "M3/M4/M5 Skruesæt + M3 Smelteindsatse + 8 mm Aksel/Bolte",
            spec: "M4 (flanger/tibia-lap-joint) + M3/M5 bolte, messingindsatse & 8 mm aksel/bolte til Ø320 mm chassisring, 6× Z-tårne & T-møtrikker",
            qty: "1 sæt",
            supplier: "3deksperten",
            searchQuery: "gevindindsats",
            links: [
              { label: "Gevindindsats", query: "gevindindsats" },
              { label: "M3", query: "M3" },
              { label: "M5", query: "M5" },
            ],
            priceIncVat: s ? 85 : 115,
          },
          {
            id: "x-tank-filament",
            name: "PETG Filament (~1,6 kg til Chassisring, 6× Z-Tårne, Sliders & Sving-arme)",
            spec: "Ø320 mm åben ring (Ø264 mm center), HEX_CARRIER_02/07, 6× Z-tårne, sliders & sving-arme",
            qty: "1,6 kg",
            supplier: "3deksperten",
            searchQuery: "PETG",
            priceIncVat: s ? 280 : 350,
          },
        ]
      : [
          isCarrier
            ? {
                id: "x-servos-carrier",
                name: "18× DS3218 270° (20 kg·cm) Metal-Gear Servoer (inkl. 25T horn)",
                spec: "6 ben × 3 akser m. 3:1 PETG-tandhjulsdrev (14T:42T) · Z=330 mm · 2–3 kg payload (kræver 270° vandring)",
                qty: "18 stk.",
                supplier: "bitbyg",
                searchQuery: "servo",
                priceIncVat: s ? 1095 : 1465,
              }
            : isHeavy
            ? {
                id: "x-servos-heavy",
                name: "18× MG996R Metal-Gear Standard-Servoer (inkl. 25T horn)",
                spec: "6 ben × 3 akser (Coxa/Femur/Tibia) · højt moment til Ø 520 mm Heavy Hexapod",
                qty: "18 stk.",
                supplier: "bitbyg",
                searchQuery: "MG996R",
                priceIncVat: s ? 970 : 1309,
              }
            : {
                id: "x-servos-mini",
                name: "18× MG90S Metal-Gear Mikro-Servoer (inkl. horn & skruer)",
                spec: "6 ben × 3 akser (Coxa/Femur/Tibia) · helt skrabet Ø 320 mm skrivebords-hexapod",
                qty: "18 stk.",
                supplier: "bitbyg",
                searchQuery: "MG90S",
                priceIncVat: s ? 425 : 589,
              },
          {
            id: "x-ctrl",
            name: "ESP32 DevKit V1 + 2× PCA9685 16-ch I2C PWM-drivere",
            spec: "I2C 0x40 (højre 9 servoer) + 0x41 (venstre 9 servoer) · WiFi Web-UI + IK",
            qty: "1 sæt",
            supplier: "bitbyg",
            searchQuery: "ESP32",
            links: [
              { label: "ESP32", query: "ESP32" },
              { label: "PCA9685", query: "PCA9685" },
            ],
            priceIncVat: s ? 135 : 189,
          },
          isCarrier
            ? {
                id: "x-mech-carrier",
                name: "12× 608ZZ Kuglelejer + M3/M4/M5 Skruesæt + M3 Smelteindsatse + 8 mm Aksler",
                spec: "Dobbelte 608ZZ (8×22×7 mm) pr. gearet hofteled · M4 (flanger/tibia-lap-joint) + M3/M5 + 8 mm aksel/bolte til Ø320 mm åben ring",
                qty: "1 sæt",
                supplier: "rs-dk",
                searchQuery: "608-2RS",
                links: [
                  { label: "608ZZ", query: "608-2RS" },
                  { label: "Gevindindsats", query: "gevindindsats" },
                  { label: "M3", query: "M3" },
                  { label: "M5", query: "M5" },
                ],
                priceIncVat: s ? 245 : 326,
              }
            : isHeavy
            ? {
                id: "x-mech-heavy",
                name: "12× 625ZZ Kuglelejer + M3 Skruesæt + M3 Smelteindsatse",
                spec: "Modholdslejer (5×16×5 mm) i hofte/lår + ISO 4762 bolte & messingindsatse",
                qty: "1 sæt",
                supplier: "3deksperten",
                searchQuery: "625ZZ",
                links: [
                  { label: "625ZZ", query: "625ZZ" },
                  { label: "Gevindindsats", query: "gevindindsats" },
                  { label: "M3", query: "M3" },
                ],
                priceIncVat: s ? 125 : 162,
              }
            : {
                id: "x-mech-mini",
                name: "M3 Skruesæt + M3 Smelteindsatse",
                spec: "Til 6× standoffs, chassis-plader, front-hoved & elektronik-montering",
                qty: "1 sæt",
                supplier: "3deksperten",
                searchQuery: "gevindindsats",
                links: [
                  { label: "Gevindindsats", query: "gevindindsats" },
                  { label: "M3", query: "M3" },
                ],
                priceIncVat: s ? 55 : 79,
              },
          {
            id: "x-filament",
            name: isTank
              ? "PETG Filament (1.731 g slicet — 7 Tank-kørsler, 128,1 t)"
              : isCarrier
              ? "PETG Filament (1.276 g slicet — 9 Carrier-kørsler, 95,5 t)"
              : isHeavy
              ? "PETG Filament (796 g slicet — 5 Heavy-plader, 58,6 t)"
              : "PETG Filament (349 g slicet — 4 Mini-plader, 27,1 t)",
            spec: "PrusaSlicer MK4 (4 perim., 30 % gyroid, snug buildplate-only support på 10/17 plader)",
            qty: isTank ? "1,73 kg" : isCarrier ? "1,28 kg" : isHeavy ? "0,80 kg" : "0,35 kg",
            supplier: "3deksperten",
            searchQuery: "PETG",
            priceIncVat: isTank ? 346 : isCarrier ? 255 : isHeavy ? 159 : 70,
          },
        ];

    if (supportsPayload && c.underPayload === "delta") {
      lines.push({
        id: "x-payload-delta",
        name: "Under-bug Payload: Pakke 3 Delta Add-on Kit (på 3× 48 mm Drop-Standoffs)",
        spec: "Add-on kit til eksisterende Pakke 3-modul (medbringer egen ESP32 + PCA9685 over I2C 0x51; tilkøb ESP32 ved standalone) · 0–35 mm kollisionsfri Z-vandring (0–70 mm center) · 3× MG996R + 1× MG90S",
        qty: "1 modul",
        supplier: "bitbyg",
        searchQuery: "MG996R",
        links: [
          { label: "MG996R", query: "MG996R" },
          { label: "MG90S", query: "MG90S" },
          { label: "ESP32", query: "ESP32" },
        ],
        priceIncVat: s ? 385 : 525,
        isAddon: true,
      });
    } else if (supportsPayload && c.underPayload === "dof6") {
      lines.push({
        id: "x-payload-dof6",
        name: "Under-bug Payload: Pakke 1 6-DOF Arm Add-on Kit (inverteret på HEX_CARRIER_02)",
        spec: "Add-on kit til eksisterende Pakke 1-modul (medbringer egen ESP32 + PCA9685 over I2C 0x52; tilkøb ESP32 ved standalone) · boltes under HEX_CARRIER_02 (4× M4 @ ±24 mm + 10× M3 MB2/MB3)",
        qty: "1 modul",
        supplier: "bitbyg",
        searchQuery: "MG996R",
        links: [
          { label: "MG996R", query: "MG996R" },
          { label: "MG90S", query: "MG90S" },
          { label: "ESP32", query: "ESP32" },
        ],
        priceIncVat: s ? 495 : 690,
        isAddon: true,
      });
    } else if (supportsPayload && c.underPayload === "stewart") {
      lines.push(
        {
          id: "x-payload-stewart",
          name: "Under-bug Payload: Pakke 7 6-DOF Stewart Add-on Kit (6× MG996R + PCA9685)",
          spec: "Add-on kit til eksisterende Pakke 7-modul (medbringer egen ESP32 + PCA9685 over I2C 0x53; tilkøb ESP32 ved standalone) · 6× M5 @ R=98,5 mm · 117 mm gulvfrihøjde",
          qty: "1 modul",
          supplier: "bitbyg",
          searchQuery: "MG996R",
          links: [
            { label: "MG996R", query: "MG996R" },
            { label: "PCA9685", query: "PCA9685" },
            { label: "ESP32", query: "ESP32" },
          ],
          priceIncVat: s ? 495 : 685,
          isAddon: true,
        },
        {
          id: "x-payload-stewart-hw",
          name: "Stewart Under-bug Montage: PETG + 6× M5 Bolte & 12× M3 Kugleled",
          spec: "Til STEW_01/02 + fastspænding på HEX_CARRIER_02 (R=98,5 mm)",
          qty: "1 sæt",
          supplier: "3deksperten",
          searchQuery: "PETG",
          links: [
            { label: "PETG", query: "PETG" },
            { label: "M5", query: "M5" },
            { label: "M3", query: "M3" },
          ],
          priceIncVat: s ? 100 : 130,
          isAddon: true,
        }
      );
    }

    if (c.power === "psu5v") {
      lines.push(
        isTank
          ? {
              id: "x-power-psu-tank",
              name: "24 V / 5 A (120 W) Motor-Strømforsyning + 5 V / 5 A Step-Down UBEC",
              spec: "1× 24 V / 5 A PSU til 6× NEMA 17 + TMC2209 samt 5 V step-down/UBEC til 6× horisontale sving-servoer (udelades ved 24 V lab-forsyning)",
              qty: "1 sæt",
              supplier: "bitbyg",
              searchQuery: "strømforsyning",
              links: [
                { label: "Strømforsyning", query: "strømforsyning" },
                { label: "Step-Down", query: "step down" },
              ],
              priceIncVat: s ? 195 : 259,
              isAddon: true,
            }
          : {
              id: "x-power-psu",
              name: isCarrier
                ? "5–6 V / 15–20 A Strømforsyning (el. dual 5 V / 10 A skinner)"
                : "5 V / 10 A (50 W) Switching Strømforsyning",
              spec: isCarrier
                ? "Anbefalet dimensionering ved fuld 2–3 kg nyttelast: 6 V / 15–20 A eller dual 5 V / 10 A skinner (én pr. PCA9685) — udelades ved lab-PSU"
                : "Valgfri strømforsyning (udelades hvis du bruger værkstedets 5 V lab-PSU)",
              qty: "1 stk.",
              supplier: "bitbyg",
              searchQuery: "strømforsyning",
              priceIncVat: s ? 115 : 150,
              isAddon: true,
            }
      );
    } else if (c.power === "lipo2s") {
      lines.push(
        isTank
          ? {
              id: "x-power-lipo-tank",
              name: "6S / 3S LiPo Batteri (11,1–22,2 V) + 5 V / 5 A Step-Down UBEC (trådløs drift)",
              spec: "Direkte 3S–6S (11–24 V) til 6× NEMA 17 + TMC2209 samt separat 5 V / 5 A step-down UBEC til 6× horisontale sving-servoer (1× PCA9685)",
              qty: "1 sæt",
              supplier: "bitbyg",
              searchQuery: "step down",
              priceIncVat: s ? 215 : 289,
              isAddon: true,
            }
          : {
              id: "x-power-lipo",
              name: "2S 7,4 V LiPo Batteri + 2× 5 V / 5 A Step-Down UBEC (trådløs drift)",
              spec: isCarrier
                ? "1× Step-Down UBEC pr. PCA9685 (9 servoer pr. regulator) · ved fuld 2–3 kg payload anbefales 6 V / 15–20 A (eller dual 5 V / 10 A skinner)"
                : "1× Step-Down pr. PCA9685 (9 servoer pr. regulator) til helt trådløs drift",
              qty: "1 sæt",
              supplier: "bitbyg",
              searchQuery: "step down",
              priceIncVat: s ? 135 : 179,
              isAddon: true,
            }
      );
    }

    if (c.imu) {
      lines.push({
        id: "x-imu",
        name: "MPU6050 6-DOF Gyro & Accelerometer (I2C 0x68)",
        spec: "Realtids pitch/roll-stabilisering og selv-nivellering på ujævnt underlag",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "MPU6050",
        priceIncVat: s ? 25 : 35,
        isAddon: true,
      });
    }

    if (c.w5500) {
      lines.push({
        id: "x-w5500",
        name: "W5500 SPI Ethernet LAN-modul (Modbus TCP port 502)",
        spec: "Kablet industrielt LAN til Siemens / WAGO / Codesys PLC-integration",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        priceIncVat: s ? 35 : 49,
        isAddon: true,
      });
    }

    if (c.plc24v) {
      lines.push({
        id: "x-plc24v",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul (PLC håndtryk)",
        spec: "Galvanisk adskilt 24 V Start/Stop/Klar/Fejl håndtryk mod industriel PLC",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817",
        priceIncVat: s ? 35 : 49,
        isAddon: true,
      });
    }

    if (c.frontSensor === "ultrasonic") {
      lines.push({
        id: "x-us",
        name: "HC-SR04P Ultralydssensor (3,3 V–5 V udgave)",
        spec: "Monteres i HEX_07 front-visirets Ø16,4 mm øjne til forhindringsundgåelse",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "HC-SR04",
        priceIncVat: s ? 19 : 29,
        isAddon: true,
      });
    } else if (c.frontSensor === "tof") {
      lines.push({
        id: "x-tof",
        name: "VL53L0X Laser Time-of-Flight Sensor (I2C 3,3 V)",
        spec: "Monteres i HEX_07 center-vindue · præcis mm-afstandsmåling (I2C 0x29)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "VL53L0X",
        priceIncVat: s ? 39 : 69,
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "dof6") {
    const c = config.dof6;
    const lines: BomLine[] = [
      {
        id: "r-servos-main",
        name: "3× DS3218 20 kg·cm digital metalgear-servo (J1/J2/J3)",
        spec: "Verificeret i calc_strength.py (SF ≥ 2,54 @ 50 g nyttelast, 1,5 m/s²)",
        qty: "3 stk.",
        supplier: "rs-dk",
        searchQuery: "DS3218",
        priceIncVat: s ? 299 : 345,
      },
      {
        id: "r-servos-mg92b",
        name: "2× TowerPro MG92B digital metalgear-mikroservo (J4/J5)",
        spec: "3,5 kg·cm @ 6,0 V · 13,8 g · SF = 1,99 (J4) / 1,68 (J5) @ 50 g nyttelast, 120 °/s",
        qty: "2 stk.",
        supplier: "modelhobbyshop",
        searchQuery: "MG92B",
        cartItems: [
          {
            label: "TowerPro MG92B Digital Servo 13,8 g",
            qty: 2,
            productUrl: "https://www.modelhobbyshop.dk/products/mg92b-digital-servo-13-8-gram-med-metalgear",
          },
        ],
        priceIncVat: 232,
      },
      {
        id: "r-servos-micro",
        name: "2× MG90S metalgear-mikroservo (J6 Tool-Roll & G1 Griber)",
        spec: "1,8 kg·cm · SF ≥ 7,24 (J6/G1) · inkl. horn",
        qty: "2 stk.",
        supplier: "3deksperten",
        searchQuery: "MG90S",
        priceIncVat: s ? 75 : 90,
      },
      {
        id: "r-ctrl",
        name: "ESP32-DevKitC + PCA9685 16-ch I2C PWM",
        spec: "Plug-and-play styring på MB2-skuffe · maks. 120 °/s i standardfirmware",
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "PCA9685",
        links: [
          { label: "ESP32", query: "ESP32" },
          { label: "PCA9685", query: "PCA9685" },
        ],
        priceIncVat: s ? 119 : 154,
      },
      {
        id: "r-psu",
        name: "6,0 V / 8 A Switching PSU + XT60 + 1000 µF buffer",
        spec: "Direkte 6,0 V til PCA9685 V+ (ikke gennem 3 A LM2596S!) · ESP32 via separat 5 V USB-C m. fælles GND",
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "6V power supply",
        priceIncVat: s ? 159 : 200,
      },
      {
        id: "r-bearings",
        name: "2× 6704ZZ + 2× 625ZZ lejer + Ø2,8/Ø3,0 mm stålkugler",
        spec: "Rinnegan-kapsler + tyndrings-/aksellejer (bæres af M5 stålbolt)",
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "6704ZZ",
        links: [
          { label: "6704ZZ", query: "6704ZZ" },
          { label: "625ZZ", query: "625ZZ" },
          { label: "Stålkugler Ø3 mm", query: "steel ball 3mm" },
        ],
        priceIncVat: s ? 119 : 150,
      },
      {
        id: "r-fasteners",
        name: "2× M5×16 8.8 + ISO 4032 M5 + M3×10 bajonetlås + M2/M3/M4 skruesæt",
        spec: "M5×16 momentkobling i J2/J3 · captive M3 bajonetlås · M2×8/M2×10 til horn & G2",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "M3",
        links: [
          { label: "M5 bolte", query: "M5" },
          { label: "M3 bolte", query: "M3" },
        ],
        priceIncVat: s ? 85 : 110,
      },
      {
        id: "r-filament",
        name: "PETG filament (674,69 g slicet inkl. snug support, 5 plader)",
        spec: "Alle 29 dele ≥ 1,60 mm strengt · PrusaSlicer 2.9.6 (52 t 00 m, 0 path conflicts)",
        qty: "0,68 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        priceIncVat: s ? 89 : 101,
      },
    ];
    if (c.mimic) {
      lines.push({
        id: "r-mimic",
        name: "4× 10 kΩ Potentiometre (WH148) + 1× Taktil Knap",
        spec: "Til 4-DOF Mimic Master-arm (Plade 4)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "potentiometer",
        priceIncVat: s ? 45 : 59,
      });
    }
    if (c.tool === "suction") {
      lines.push({
        id: "r-suc",
        name: "5 V Mini-Vakuumpumpe + MOSFET + Sugekop (M5) + Slange",
        spec: "Passer i DOF6_OPT_01 J6 bajonet-værktøj",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "pumpe",
        links: [
          { label: "Pumpe", query: "pumpe" },
          { label: "MOSFET", query: "MOSFET" },
        ],
        priceIncVat: s ? 75 : 95,
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "r-pen",
        name: "Whiteboard-tusch (Ø10–12 mm) + M3 Fingerskrue",
        spec: "Til DOF6_OPT_02 TCP-kalibreringspind",
        qty: "1 stk.",
        supplier: "3deksperten",
        searchQuery: "M3",
        priceIncVat: s ? 15 : 19,
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "r-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul",
        spec: "Boltes på MB1 side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817",
        priceIncVat: s ? 39 : 49,
        isAddon: true,
      });
    }
    return lines;
  }

  if (machineId === "conveyor") {
    const c = config.conveyor;
    if (c.variant === "v2_gt2") {
      const v2Lines: BomLine[] = [
        {
          id: "cv2-nema",
          cartItems: [{ label: "NEMA 17 JK42HS40-1704", qty: 1, productId: "86753", productUrl: "https://bitbyg.dk/shop/jk42hs40-1704-stepmotor-nema-17/" }],
          name: "NEMA 17 Steppermotor (17HS4401 / JK42HS40-1704, Ø5×24 mm)",
          spec: "Pos 1 · monteres parallelt i dobbelt-skinne motorhus V2_06 (under begge 20×20-profiler, 4× M3×10, ±2 mm remstrammer)",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "NEMA 17",
          priceIncVat: 108,
        },
        {
          id: "cv2-gt2",
          name: "GT2-20T Alu Tandremshjul (Ø5 mm) + GT2-210 Lukket Tandrem (6 mm)",
          spec: "Pos 2+3 · C=63,75 mm → 3,00:1 nedgiring direkte ind på V2_04A 60T-krans (erstatter 5×8 kobling!)",
          qty: "1 sæt",
          supplier: "3deksperten",
          searchQuery: "GT2 20T",
          links: [
            { label: "GT2-20T", query: "20T GT2" },
            { label: "GT2-210 rem", query: "GT2 210" },
          ],
          priceIncVat: 60,
        },
        {
          id: "cv2-rails-axles",
          cartItems: [
            { label: "RS PRO 20×20 mm Stiverprofil (1 m)", qty: 1, rsStockNo: "850-8476", productUrl: "https://dk.rs-online.com/web/p/aluminium-strut-profiles/8508476" },
            { label: "RS PRO 608-2RS Kugleleje (8×22×7 mm)", qty: 4, rsStockNo: "618-9957", productUrl: "https://dk.rs-online.com/web/c/?searchTerm=618-9957" },
            { label: "RS PRO M4 T-glidemøtrik (20 mm)", qty: 40, rsStockNo: "180-9103", productUrl: "https://dk.rs-online.com/web/p/products/1809103/" },
            { label: "WAGO 221-415 5-polet Klemme (10 stk.)", qty: 1, rsStockNo: "883-7557", productUrl: "https://dk.rs-online.com/web/c/?searchTerm=883-7557" },
          ],
          name: "2× 500 mm 20×20 V-Slot (0 savning), 2× M8×130 (8.8) + 4× 608ZZ + 78× Ø2×45 stifter & 64 skruer/T-nuts",
          spec: "Pos 4–10 · 2× ISO 4014 M8×130 + 4× DIN 125 + 2× M8 nyloc, 42× M4×10, 40× T-nuts (inkl. 2× til V2_17 motorskjold), 12× M3×10, 6× M3×20, 8× M3 møt., 4× ISO 7089 M3 + 4× DIN 9021 M3 skive, 2× M2,5×6",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "ISO 4014 M8 130",
          links: [
            { label: "M8×130 bolt", query: "ISO 4014 M8 130" },
            { label: "608ZZ", query: "608-2RS" },
            { label: "Ø2×45 stifter", query: "2mm 45mm dowel pin" },
          ],
          priceIncVat: 353,
        },
        {
          id: "cv2-tmc2209",
          cartItems: [{ label: "BTT TMC2209 V1.3", qty: 1, variantId: "43649603207388", productUrl: "https://3deksperten.dk/products/bigtreetech-tmc2209-v1-3" }],
          name: "BigTreeTech TMC2209 V1.3 Stepperdriver (UART2 + StallGuard4)",
          spec: "Pos 12 · sensorløs blokeringsovervågning i V2_09 (erstatter FC-03 gaffel!)",
          qty: "1 stk.",
          supplier: "3deksperten",
          searchQuery: "TMC2209",
          priceIncVat: 79,
        },
        {
          id: "cv2-ctrl",
          cartItems: [
            { label: "DOIT ESP32 30P", qty: 1, productId: "84454", productUrl: "https://bitbyg.dk/shop/doit-esp32-30p-iot-mainboard-cp2102/" },
            { label: "LM2596S Buck #1 (5V)", qty: 1, productId: "515", productUrl: "https://bitbyg.dk/shop/dc-step-down-adjustable-regulator-lm2596-low-ripple/" },
          ],
          name: "ESP32 DevKit V1 + LM2596S 5,00 V Buck + 2× WAGO 221-415, sikring & BAT85",
          spec: "Pos 11 · monteret i Zone 1–4 i V2_09 elektronikboks",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "ESP32",
          priceIncVat: 130,
        },
        {
          id: "cv2-fil",
          cartItems: [{ label: "3DE Basic PETG 1kg (Sort)", qty: 1, variantId: "43307249533148" }],
          name: "PETG Filament (956 g slicet over 10 MK4-plader · tilkøb ~149 kr.)",
          spec: "Pos 16 · ikke medregnet i hardwarepris (ren mekanik + elektronik; inkl. V2_07 remskjold & V2_17 motorskjold)",
          qty: "956 g (egen)",
          supplier: "3deksperten",
          searchQuery: "PETG",
          priceIncVat: 0,
          isAddon: true,
        },
      ];
      if (c.sensors.inductiveM12) {
        v2Lines.push({
          id: "cv2-m12",
          cartItems: [
            { label: "LJ12A3-4-Z/BX M12 NPN", qty: 1, productId: "23417", productUrl: "https://bitbyg.dk/shop/lj12a3-4-zbx-inductive-proximity-sensor-detection-switch-npn-dc6-36v-normally-open/" },
          ],
          name: "LJ12A3-4-Z/BX M12 NPN Metalsensor + 5× DIN 9021 M6 kulstofstålskiver",
          spec: "Pos 14a · monteres i V2_11 sensorportal (X=222)",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "LJ12A3",
          priceIncVat: 65,
          isAddon: true,
        });
      }
      if (c.sensors.colorTcs) {
        v2Lines.push({
          id: "cv2-tcs",
          cartItems: [
            { label: "TCS34725 RGB", qty: 1, productId: "47599", productUrl: "https://bitbyg.dk/shop/rgb-color-sensor-module-tcs34725/" },
          ],
          name: "TCS34725 RGB Farvesensor (I2C)",
          spec: "Pos 14b · monteres under V2_11 sensorportal (X=198, 2× M2,5×6)",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "TCS34725",
          priceIncVat: 45,
          isAddon: true,
        });
      }
      if (c.diverter) {
        v2Lines.push({
          id: "cv2-diverter",
          cartItems: [
            { label: "MG996R 180° Servo", qty: 1, productId: "2211", productUrl: "https://bitbyg.dk/shop/digital-servo-mg996r-180-degrees/" },
            { label: "LM2596S Buck #2 (6V Servo)", qty: 1, productId: "515", productUrl: "https://bitbyg.dk/shop/dc-step-down-adjustable-regulator-lm2596-low-ripple/" },
          ],
          name: "MG996R Metal-Gear Servo + 25T Alu Skivehorn (Ø25×3) + Separat 6V LM2596S Buck #2",
          spec: "Pos 15 · fast plads i V2_12/13/14 (-Y sideskakt X=322..409). Separat 6 V buck m. fælles GND!",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "MG996R",
          priceIncVat: 120,
          isAddon: true,
        });
      }
      if (c.sensors.tofVl53) {
        v2Lines.push({
          id: "cv2-tof",
          cartItems: [
            { label: "VL53L0X ToF Sensor", qty: 1, productId: "23295", productUrl: "https://bitbyg.dk/shop/distance-sensor-gy-vl53l0xv2-vl53l0x-time-of-flight-module/" },
          ],
          name: "VL53L0X Laser-højdesensor (ToF I2C 3,3 V)",
          spec: "Valgfrit tilvalg · monteres på 20×20-skinne m. CONV_OPT_03 til højdemåling",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "VL53L0X",
          priceIncVat: s ? 39 : 49,
          isAddon: true,
        });
      }
      if (c.sensors.ultrasonic) {
        v2Lines.push({
          id: "cv2-ultrasonic",
          cartItems: [
            { label: "HC-SR04P Ultralyd", qty: 1, productId: "108226", productUrl: "https://bitbyg.dk/shop/hc-sr04p-ultralydssensor-3-3v-5v-afstandsmaaler/" },
          ],
          name: "HC-SR04P Ultralydssensor (3,3–5 V)",
          spec: "Valgfrit tilvalg · monteres på 20×20-skinne m. CONV_OPT_04 uden løse modstande",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "HC-SR04",
          priceIncVat: s ? 19 : 29,
          isAddon: true,
        });
      }
      if (c.w5500) {
        v2Lines.push({
          id: "cv2-w5500",
          cartItems: [{ label: "W5500 SPI-LAN", qty: 1, productId: "84868", productUrl: "https://bitbyg.dk/shop/w5500-spi-to-lan-ethernet-network-module/" }],
          name: "W5500 SPI Ethernet LAN-modul (Modbus TCP port 502)",
          spec: `Pos 13 · fast plads i V2_09 Zone 2 (+${s ? 39 : 49} kr.)`,
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "W5500",
          priceIncVat: s ? 39 : 49,
          isAddon: true,
        });
      }
      if (c.psu12v) {
        v2Lines.push({
          id: "cv2-psu",
          name: "12 V / 3 A (36 W) Ekstern CE SELV Strømforsyning",
          spec: "Valgfrit tilkøb (udelades ved lab-PSU)",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "strømforsyning 12V",
          priceIncVat: s ? 95 : 139,
          isAddon: true,
        });
      }
      if (c.plc24v) {
        v2Lines.push({
          id: "cv2-plc",
          name: "24 V PLC Side-Udvidelse (4-ch PC817 optokobler)",
          spec: "Valgfrit tilkøb til Siemens/WAGO 24 V styring",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "optocoupler",
          priceIncVat: s ? 39 : 59,
          isAddon: true,
        });
      }
      return v2Lines;
    }

    const isHD = c.variant === "heavy_duty";
    const vslotMm = c.length === "300" ? 188 : c.length === "450" ? 338 : 488;
    const chainLinks = c.length === "300" ? 44 : c.length === "450" ? 64 : 84;
    const lenMechAdd = c.length === "300" ? 0 : c.length === "450" ? (s ? 16.5 : 30) : (s ? 33 : 60);
    const lenFilAdd = c.length === "300" ? 0 : c.length === "450" ? (s ? 16 : 25) : (s ? 32 : 50);
    const lines: BomLine[] = [
      {
        id: "c-nema",
        cartItems: [
          { label: "NEMA 17 JK42HS40-1704", qty: 1, productId: "86753", productUrl: "https://bitbyg.dk/shop/jk42hs40-1704-stepmotor-nema-17/" },
        ],
        name: "NEMA 17 Steppermotor (17HS4401, 1,7 A / 40 mm, Ø5×24 mm D-aksel)",
        spec: "Pos 1 i bom_priser_dkk.csv · 85 kr. i klassesæt / 108 kr. enkeltstk.",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "NEMA 17",
        priceIncVat: s ? 85 : 108,
      },
      ...(!isHD
        ? [
            {
              id: "c-coupler",
        cartItems: [
          { label: "Flexible Coupler 5×8 mm", qty: 1, variantId: "43443935674588", productUrl: "https://3deksperten.dk/products/flexible-coupler-5x8mm-vaelg-en-farve" },
        ],
              name: "5×8 mm Fleksibel Aluminium Akselkobling (Ø19×25 mm)",
              spec: "Pos 2 · kobler Ø5 mm NEMA 17 til Ø8×95 mm drivaksel (udgår ved Heavy-Duty 3:1)",
              qty: "1 stk.",
              supplier: "3deksperten" as const,
              searchQuery: "coupler",
              priceIncVat: s ? 9 : 12,
            },
          ]
        : []),
      {
        id: "c-mech",
        cartItems: [
          { label: "RS PRO 20×20 mm Stiverprofil (1 m)", qty: c.length === "600" ? 2 : 1, rsStockNo: "850-8476", productUrl: "https://dk.rs-online.com/web/p/aluminium-strut-profiles/8508476" },
          { label: "RS PRO M4 T-glidemøtrik (20 mm)", qty: c.length === "300" ? 20 : c.length === "450" ? 24 : 28, rsStockNo: "180-9103", productUrl: "https://dk.rs-online.com/web/p/products/1809103/" },
          { label: "RS PRO 608-2RS Kugleleje (8×22×7 mm)", qty: 4, rsStockNo: "618-9957", productUrl: "https://dk.rs-online.com/web/c/?searchTerm=618-9957" },
          { label: "RS PRO 8 mm Akselflange / Stopring", qty: 2, rsStockNo: "823-6941", productUrl: "https://dk.rs-online.com/web/p/products/8236941/" },
          { label: "RS PRO Ø8 mm Rustfri Aksel (1,5 m)", qty: 1, rsStockNo: "764-222", productUrl: "https://dk.rs-online.com/web/p/products/764222/" },
          { label: "WAGO 221-415 5-polet Klemme (10 stk.)", qty: 1, rsStockNo: "883-7557", productUrl: "https://dk.rs-online.com/web/c/?searchTerm=883-7557" },
        ],
        name: isHD
          ? `2× 2020 V-Slot (${vslotMm} mm) + 4× Basis-608ZZ + DIN 705 A8 + 1× Ø8×95 Medløberaksel & Basis-Skruer/T-nuts`
          : `2× 2020 V-Slot (${vslotMm} mm) + 4× 608ZZ + DIN 705 A8 + 2× Ø8×95 Aksler, Ø2×45 Stifter & 59 Skruer/T-nuts`,
        spec: isHD
          ? `Pos 3+4+5+8 (genbrugt i HD) · 1× Ø8×95 mm bagaksel, M3×16 trækstrammere, Ø12/Ø20 skiver, 15× strips & ISO 4762/DIN 916 skruer (foraksel & Ø2-stifter erstattes af HD-sættet herunder!)`
          : `Pos 3+4+5+8 · 2× ${vslotMm} mm 2020-profiler, M3×16 trækstrammere, Ø12/Ø20 skiver, Ø2×45 kædestifter, 15× strips & ISO 4762/DIN 916 skruesæt`,
        qty: "1 sæt",
        supplier: "rs-dk",
        searchQuery: "2020 aluminium profil",
        links: [
          { label: "2020 Alu", query: "2020 aluminium profil" },
          { label: "608ZZ", query: "608-2RS" },
          { label: "M3 skruer", query: "M3" },
        ],
        priceIncVat: (s ? 116 : 195) + lenMechAdd,
      },
      {
        id: "c-tmc2209",
        name: "BTT TMC2209 V1.3",
        spec: "UART2 / StallGuard4 stepperdriver",
        qty: "1 stk.",
        supplier: "3deksperten",
        searchQuery: "TMC2209",
        cartItems: [{ label: "BTT TMC2209 V1.3", qty: 1, variantId: "43649603207388", productUrl: "https://3deksperten.dk/products/bigtreetech-tmc2209-v1-3" }],
        priceIncVat: s ? 35 : 79,
      },
      {
        id: "c-ctrl",
        cartItems: [
          { label: "DOIT ESP32 30P", qty: 1, productId: "84454", productUrl: "https://bitbyg.dk/shop/doit-esp32-30p-iot-mainboard-cp2102/" },
          { label: "LM2596S Buck 5V", qty: 1, productId: "515", productUrl: "https://bitbyg.dk/shop/dc-step-down-adjustable-regulator-lm2596-low-ripple/" },
        ],
        name: "ESP32 DevKit V1 + LM2596S 5,00 V Buck + Sikring/Stop",
        spec: "Pos 6 · StealthChop2, StallGuard4 jam-stop, 100 µF kond., 3A/5A rørsikring, hovedafbryder, NC-stop/NO-jog knap, 10 kΩ/1 kΩ & BAT85 Schottky",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          { label: "ESP32", query: "ESP32" },
          { label: "LM2596", query: "LM2596" },
        ],
        priceIncVat: s ? 45 : 130,
      },
      {
        id: "c-base-sensors",
        cartItems: [
          { label: "LJ12A3-4-Z/BX M12 NPN", qty: 1, productId: "23417", productUrl: "https://bitbyg.dk/shop/lj12a3-4-zbx-inductive-proximity-sensor-detection-switch-npn-dc6-36v-normally-open/" },
          { label: "TCS34725 RGB", qty: 1, productId: "47599", productUrl: "https://bitbyg.dk/shop/rgb-color-sensor-module-tcs34725/" },
          { label: "FC-03 Optocoupler", qty: 1, productId: "497", productUrl: "https://bitbyg.dk/shop/slot-type-optocoupler-module-optocoupler-module/" },
        ],
        name: "Basis-Sensorpakke: LJ12A3-4-Z/BX M12 + TCS34725 RGB (I²C) + FC-03 Encoder + 5× M6 Stålskiver",
        spec: `Pos 7 · indgår i 300 mm basis-kittet (${c.sensors.inductiveM12 || c.sensors.colorTcs ? "inkl. valgfri OPT_01/02 beslag til 0 kr." : "monteres direkte i CONV_07 sensorportal"})`,
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "LJ12A3",
        links: [
          { label: "LJ12A3 M12", query: "LJ12A3" },
          { label: "TCS34725", query: "TCS34725" },
          { label: "FC-03", query: "optocoupler" },
        ],
        priceIncVat: s ? 62 : 140,
      },
      {
        id: "c-fil",
        cartItems: [
          { label: "3DE Basic PETG 1kg (Sort)", qty: 1, variantId: "43307249533148" },
        ],
        name: `PETG & Mat PLA Filament (~${c.length === "300" ? "0,54" : c.length === "450" ? "0,68" : "0,82"} kg — struktur, ${chainLinks} kædeled & 5× pucks)`,
        spec: `Pos 9 · skaleret til ${c.length} mm længde (${chainLinks} kædeled + 5× CONV_12 M601 pucks)`,
        qty: c.length === "300" ? "0,54 kg" : c.length === "450" ? "0,68 kg" : "0,82 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        priceIncVat: (s ? 60 : 95) + lenFilAdd,
      },
    ];
    if (isHD) {
      lines.push(
        {
          id: "c-hd-mech",
        cartItems: [
          { label: "RS PRO 608-2RS (5. HD-leje)", qty: 1, rsStockNo: "618-9957" },
        ],
          name: "Ø8×125 mm Drivaksel (m. 0,5 mm D-flade) + 5. 608ZZ Leje + Ø3×45 mm Stifter + HD Skruesæt",
          spec: "Dobbelt-lejret Ø8×125 mm AISI 304 drivaksel (0,5 mm D-flade), 5× 608ZZ totalt, 44/64/84× Ø3×45 mm stifter, 6× M4×20, 4× M3×16 & møtrikker (erstatter Pos 2 kobling, 1× Ø8×95 foraksel & Ø2×45 stifter)",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "608-2RS",
          links: [
            { label: "608ZZ", query: "608-2RS" },
            { label: "M3", query: "M3" },
            { label: "M4", query: "M4" },
          ],
          priceIncVat: s ? 74 : 130,
          isAddon: true,
        },
        {
          id: "c-hd-fil",
        cartItems: [
          { label: "3DE Basic PETG 1kg (HD ekstra)", qty: 1, variantId: "43307249533148" },
        ],
          name: "Ekstra PETG til 17T:51T Lukket 3:1 Gearkasse (CONV_HD_01 + HD_06), HD-Kædeled & Fuld Glidebund (~0,45 kg)",
          spec: "Modul 1,25 17T:51T tandhjulsdrev, CONV_HD_06_Gearbox_Cover yderskal, forstærkede Ø3 mm kædeled, CONV_HD_05 glidebund & CONV_15 tværstivere",
          qty: "0,45 kg",
          supplier: "3deksperten",
          searchQuery: "PETG",
          priceIncVat: s ? 80 : 100,
          isAddon: true,
        }
      );
    }
    if (c.diverter) {
      lines.push(
        {
          id: "c-diverter-servo",
        cartItems: [
          { label: "MG996R 180° Servo", qty: 1, productId: "2211", productUrl: "https://bitbyg.dk/shop/digital-servo-mg996r-180-degrees/" },
        ],
          name: "1× MG996R Metal-Gear Servo (~10 kg·cm, til CONV_OPT_05 Sorterings-Diverter)",
          spec: "Aktiv metalgear-sorteringsarm på GPIO 13 (50 Hz PWM) ved X = 175 mm",
          qty: "1 stk.",
          supplier: "bitbyg",
          searchQuery: "MG996R",
          priceIncVat: s ? 59 : 85,
          isAddon: true,
        },
        {
          id: "c-diverter-buck",
        cartItems: [
          { label: "LM2596S Buck #2", qty: 1, productId: "515", productUrl: "https://bitbyg.dk/shop/dc-step-down-adjustable-regulator-lm2596-low-ripple/" },
        ],
          name: "Separat 6,0 V / 3 A DC-DC Buck Converter (LM2596S HV / XL4015) + 2× Ekstra WAGO 221-415",
          spec: "Obligatorisk dedikeret 6,0 V servo-forsyning m. fælles GND + ekstra WAGO-laskeklemmer (isolerer 2,5 A spidsstrøm fra ESP32 5,00 V)",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "LM2596",
          priceIncVat: s ? 20 : 35,
          isAddon: true,
        },
        {
          id: "c-diverter-hw",
          name: "25T Alu-Skivehorn (Ø25×3 mm) + M4×8 / M4×10 / M3×12 / M3×20 + 4× T-nuts & PETG (CONV_OPT_05a/b/c)",
          spec: "CNC 25T aluminium-skivehorn (BCD r = 7,0 mm) på CONV_OPT_05b arm, 2020 M4 T-nuts & PETG til base og 22° sidesliske",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "PETG",
          links: [
            { label: "M3 skruer", query: "M3" },
            { label: "PETG", query: "PETG" },
          ],
          priceIncVat: s ? 30 : 45,
          isAddon: true,
        }
      );
    }
    if (c.sensors.tofVl53) {
      lines.push({
        id: "c-tof",
        cartItems: [
          { label: "VL53L0X ToF Sensor", qty: 1, productId: "23295", productUrl: "https://bitbyg.dk/shop/distance-sensor-gy-vl53l0xv2-vl53l0x-time-of-flight-module/" },
        ],
        name: "VL53L0X Laser Time-of-Flight Sensor (I2C 3,3 V)",
        spec: "Monteres på 2020-skinnen med CONV_OPT_03 til højdemåling",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "VL53L0X",
        priceIncVat: s ? 39 : 49,
        isAddon: true,
      });
    }
    if (c.sensors.ultrasonic) {
      lines.push({
        id: "c-us",
        cartItems: [
          { label: "HC-SR04P Ultralyd", qty: 1, productId: "108226", productUrl: "https://bitbyg.dk/shop/hc-sr04p-ultralydssensor-3-3v-5v-afstandsmaaler/" },
        ],
        name: "HC-SR04P Ultralydssensor (3,3 V–5 V udgave)",
        spec: "Monteres på 2020-skinnen med CONV_OPT_04 uden løse modstande",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "HC-SR04",
        priceIncVat: s ? 19 : 29,
        isAddon: true,
      });
    }
    if (c.w5500) {
      lines.push({
        id: "c-w5500",
        cartItems: [
          { label: "W5500 SPI-LAN", qty: 1, productId: "84868", productUrl: "https://bitbyg.dk/shop/w5500-spi-to-lan-ethernet-network-module/" },
        ],
        name: "W5500 SPI Ethernet LAN-modul (Modbus TCP over kabel)",
        spec: "Valgfrit kabelnetværk — udelades hvis ESP32 kører WiFi eller USB",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        priceIncVat: s ? 39 : 49,
        isAddon: true,
      });
    }
    if (c.psu12v) {
      lines.push({
        id: "c-psu",
        name: "12 V / 3 A (36 W) Switching Strømforsyning",
        spec: "Kun nødvendig hvis du ikke bruger værkstedets 12 V / 24 V lab-forsyning",
        qty: "1 stk.",
        supplier: "rs-dk",
        searchQuery: "12V 3A strømforsyning",
        priceIncVat: s ? 95 : 139,
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "c-plc",
        name: "PC817 4-ch 24 V→3,3 V Optokobler-modul",
        spec: "Boltes på CONV_09 side-interface (2× M3 @ 40 mm C-C)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "optokobler",
        priceIncVat: s ? 39 : 59,
        isAddon: true,
      });
    }
    return lines;
  }

  // IoT Smart House (Rev D — 100 % danske leverandører, matcher bom_priser_dkk.csv 1:1)
  // Enkelt-enhed: 1.091 kr. inkl. moms (872,80 kr. ekskl.) · Klassesæt 10+ (genbrug): 713 kr. inkl. moms (570,40 kr. ekskl.)
  return [
    {
      id: "h-ctrl",
      name: "ESP32 DevKit + 12 V/2 A SELV PSU + 2× LM2596S + 3× WAGO 221-415",
      spec: "Power- og logikkælder (VSPI fri til valgfri W5500; Wi-Fi MQTT + Modbus TCP i v1)",
      qty: "1 sæt",
      supplier: "let-elektronik",
      searchQuery: "ESP32",
      links: [
        { label: "ESP32", query: "ESP32" },
        { label: "LM2596S", query: "LM2596" },
        { label: "WAGO 221", query: "WAGO 221" },
        { label: "12V PSU", query: "12V strømforsyning" },
      ],
      priceIncVat: s ? 122 : 235,
    },
    {
      id: "h-sens",
      name: "DHT22 + BH1750 + INA219 + AM312 PIR + Reed + Endstop + Vandlækage",
      spec: "Komplet BMS-sensorpakke til 6 rum inkl. overstrøms- og lækagesikring",
      qty: "1 sæt",
      supplier: "bitbyg",
      searchQuery: "DHT22",
      links: [
        { label: "DHT22", query: "DHT22" },
        { label: "BH1750", query: "BH1750" },
        { label: "INA219", query: "INA219" },
        { label: "PIR", query: "AM312" },
      ],
      priceIncVat: s ? 89 : 182,
    },
    {
      id: "h-act",
      name: "3× SG90 + 2-ch AOD4184 + 4010 Blæser + 27 Ω/10 W Varmer + 20× WS2812B + Buzzer",
      spec: "Dør (0–95°), vindue (0–65°), spjæld (0–90°), HVAC (60 % cap) & 6-zoners RGB",
      qty: "1 sæt",
      supplier: "bitbyg",
      searchQuery: "SG90",
      links: [
        { label: "SG90", query: "SG90" },
        { label: "AOD4184", query: "MOSFET" },
        { label: "WS2812B", query: "WS2812B" },
      ],
      priceIncVat: s ? 119 : 234,
    },
    {
      id: "h-safe",
      name: "60 °C NC Bimetal Termosikring (KSD9700) + NTC + 10 kΩ Pulldown",
      spec: "PÅKRÆVET uafhængig hardware-sikring på PETG-støtten HOUSE_12a (ikke på modstandslegemet)",
      qty: "1 sæt",
      supplier: "rs-dk",
      searchQuery: "KSD9700",
      links: [
        { label: "Termosikring", query: "termosikring 60" },
        { label: "NTC 10k", query: "NTC 10k" },
      ],
      priceIncVat: s ? 12 : 25,
    },
    {
      id: "h-wire",
      name: "DuPont + 0,5 mm² silikoneledning + M3/M2 skruesortiment & fingerskruer",
      spec: "Kabelskakter, X=0 samling & værktøjsfri frontplader (02L/02R)",
      qty: "1 sæt",
      supplier: "rs-dk",
      searchQuery: "M3 skruer",
      links: [
        { label: "M3 skruer", query: "M3 ISO 4762" },
        { label: "Silikoneledning", query: "silikoneledning 0,5" },
      ],
      priceIncVat: s ? 45 : 89,
    },
    {
      id: "h-mech",
      name: "PETG (460 g) + PLA+ (1.168 g) Filament — 1.628 g slicet inkl. support",
      spec: "24 OpenCASCADE-dele på 18 MK4-plader (PrusaSlicer 0,20 mm, 25 % gyroid, 166,6 t)",
      qty: "1 sæt",
      supplier: "3deksperten",
      searchQuery: "PETG",
      links: [
        { label: "PETG", query: "PETG" },
        { label: "PLA+", query: "PLA+" },
      ],
      priceIncVat: 326,
    },
  ];
}
