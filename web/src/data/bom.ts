import type { ConfigState, MachineId, PriceMode } from "./machines";
import { COTS, cotsLink, cotsPrice, type CotsId, type SupplierKey } from "./cotsCatalog";

export type { SupplierKey };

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
    tagline: "ESP32, W5500, PCA9685, MG996R 180°, MG90S, PSU & sensorer (DK-lager)",
    badgeClass: "border-sky-500/35 bg-sky-500/10 text-sky-700 dark:text-sky-300",
    searchUrl: (q) => `https://bitbyg.dk/?s=${encodeURIComponent(q)}&post_type=product`,
  },
  "3deksperten": {
    key: "3deksperten",
    name: "3DEksperten.dk",
    tagline: "NEMA 17, TMC2209, T8 spindler, 608ZZ/625ZZ lejer, bolte & PETG (DK-lager)",
    badgeClass: "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    searchUrl: (q) => `https://3deksperten.dk/search?q=${encodeURIComponent(q)}`,
  },
  "rs-dk": {
    key: "rs-dk",
    name: "RS Components DK",
    tagline: "2020 Alu-profiler, MGN12H skinner, lineære aktuatorer & pneumatik",
    badgeClass: "border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    searchUrl: (q) => `https://dk.rs-online.com/web/c/?searchTerm=${encodeURIComponent(q)}`,
  },
};

export interface BomSearchLink {
  label: string;
  query: string;
  /** Direct product URL (takes precedence over searchUrl(query)) */
  url?: string;
}

export interface BomLine {
  id: string;
  name: string;
  spec: string;
  qty: string;
  supplier: SupplierKey;
  searchQuery: string;
  /** Direct product URL for single-item rows */
  url?: string;
  /** Direct product links for bundled rows from the same supplier */
  links?: BomSearchLink[];
  /** Exact integer COTS items for 1-click 3DEksperten Shopify cart permalink */
  cartItems?: { cotsId: CotsId; qty: number }[];
  priceIncVat: number; // Exact live DKK inkl. 25 % moms (or 0.62× bulk estimate)
  isAddon?: boolean;
}

/**
 * AAMS Fælles Standard-Lager — Eksakt qty × live enhedspris (tjekket 10/12-2026).
 * Alle standardiserede komponenter linker direkte til produktsiden hos 3DEksperten.dk / BitByg.dk.
 */
export function buildBomLines(
  machineId: MachineId,
  config: ConfigState,
  priceMode: PriceMode
): BomLine[] {
  const p = (id: keyof typeof COTS, qty = 1) => cotsPrice(id, qty, priceMode);

  if (machineId === "delta") {
    const c = config.delta;
    const lines: BomLine[] = [
      {
        id: "d-servos",
        name: "3× Digital Servo MG996R 180° (IKKE 360°)",
        spec: "3 × 61,25 kr. · AAMS standard skulder-servo inkl. 25T horn",
        qty: "3 stk.",
        supplier: "bitbyg",
        searchQuery: "MG996R 180",
        url: COTS.mg996r_180.url,
        priceIncVat: p("mg996r_180", 3),
      },
      {
        id: "d-ctrl",
        name: "DOIT ESP32 30P + W5500 SPI LAN + PCA9685 16-ch I2C",
        spec: "67,50 + 48,75 + 60,63 kr. · Plug-and-play standardstyring (0 løse komponenter)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          cotsLink("esp32", "ESP32 30P"),
          cotsLink("w5500", "W5500 LAN"),
          cotsLink("pca9685", "PCA9685"),
        ],
        priceIncVat: p("esp32") + p("w5500") + p("pca9685"),
      },
      {
        id: "d-psu",
        name: "DC Strømforsyning 5V 3A",
        spec: "61,25 kr. · Separat 5 V servoforsyning (alternativt værkstedets 5 V lab-PSU)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "5V 3A strømforsyning",
        url: COTS.psu_5v_3a.url,
        priceIncVat: p("psu_5v_3a"),
      },
      {
        id: "d-bearings",
        name: "3× Spider 625ZZ Kugleleje (5×16×5 mm)",
        spec: "3 × 19,95 kr. · Modholdslejer i skulderled",
        qty: "3 stk.",
        supplier: "3deksperten",
        searchQuery: "625ZZ",
        url: COTS.bearing_625zz.url,
        cartItems: [{ cotsId: "bearing_625zz", qty: 3 }],
        priceIncVat: p("bearing_625zz", 3),
      },
      {
        id: "d-fasteners",
        name: "SpiderScrew M3 Skruesæt (80 stk.) + 2× M3 Gevindindsats (20 stk.)",
        spec: "179,95 + 2 × 29,95 kr. · ISO-skruer, møtrikker & messing-smelteindsatse",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3",
        links: [
          cotsLink("m3_screw_kit", "M3 Skruesæt"),
          cotsLink("m3_inserts_10", "M3 Indsatse"),
        ],
        cartItems: [
          { cotsId: "m3_screw_kit", qty: 1 },
          { cotsId: "m3_inserts_10", qty: 2 },
        ],
        priceIncVat: p("m3_screw_kit") + p("m3_inserts_10", 2),
      },
      {
        id: "d-filament",
        name: "3DE Basic PETG 1.75 mm (~0,5 kg)",
        spec: "0,5 × 169,95 kr./kg · PETG til biceps, 193 mm underarme & styringsboks",
        qty: "0,5 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        url: COTS.petg_1kg.url,
        cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
        priceIncVat: p("petg_1kg", 0.5),
      },
    ];

    if (c.mount === "alu2020") {
      lines.push(
        {
          id: "d-alu",
          name: "3× 2020 Alu-profil (350 mm = 1,05 m)",
          spec: "1,05 m × 65,00 kr./m · Standard 350 mm tårnsøjler (RS Components DK)",
          qty: "1,05 m",
          supplier: "rs-dk",
          searchQuery: "20x20 aluminium profile",
          url: COTS.vslot_2020.url,
          priceIncVat: p("vslot_2020", 1.05),
        },
        {
          id: "d-tnuts",
          name: "12× Spider T-Nut M4 til 2020 + SpiderScrew M4 Skruesæt (80 stk.)",
          spec: "12 × 4,95 + 50,99 kr. · Fastgørelse af top-/bundplade på 2020-søjler",
          qty: "1 sæt",
          supplier: "3deksperten",
          searchQuery: "T-Nut M4",
          links: [
            cotsLink("tnut_m4_2020", "T-Nut M4"),
            cotsLink("m4_screw_kit", "M4 Skruesæt"),
          ],
          cartItems: [
            { cotsId: "tnut_m4_2020", qty: 12 },
            { cotsId: "m4_screw_kit", qty: 1 },
          ],
          priceIncVat: p("tnut_m4_2020", 12) + p("m4_screw_kit"),
        }
      );
    } else {
      lines.push({
        id: "d-overhead",
        name: "SpiderScrew M4 Skruesæt m. møtrikker (til Loft/Bjælke-beslag)",
        spec: "50,99 kr. · Montage til 3× DELTA_13 & DELTA_14 klips (sparer 2020-profiler!)",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M4",
        url: COTS.m4_screw_kit.url,
        cartItems: [{ cotsId: "m4_screw_kit", qty: 1 }],
        priceIncVat: p("m4_screw_kit"),
        isAddon: true,
      });
    }

    if (c.tool === "gripper") {
      lines.push({
        id: "d-mg90s",
        name: "MG90S Metal Gear Micro Servo (Parallelgriber)",
        spec: "42,50 kr. · Metal-gear mikro-servo til DELTA_07/08 parallelgriber",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "MG90S",
        url: COTS.mg90s.url,
        priceIncVat: p("mg90s"),
      });
    } else if (c.tool === "suction") {
      if (c.vacuumSrc === "ejector24v") {
        lines.push({
          id: "d-vac-ej",
          name: "Sugekop M5 + PU-slange (til eksist. 24 V lab-ejektor)",
          spec: "85,00 kr. · Monteres på DELTA_12 (tilkøb af ny 24 V ejektor: +ca. 300 kr.)",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "sugekop M5",
          url: COTS.suction_cup_m5.url,
          priceIncVat: p("suction_cup_m5"),
          isAddon: true,
        });
      } else {
        lines.push(
          {
            id: "d-vac-pump",
            name: "Mini Vandpumpe 5V + IRF520 MOSFET Driver Modul",
            spec: "48,75 + 13,75 kr. · Standalone vakuum uden trykluft til DELTA_12",
            qty: "1 sæt",
            supplier: "bitbyg",
            searchQuery: "mini pumpe 5V",
            links: [
              cotsLink("pump_5v", "Mini Pumpe 5V"),
              cotsLink("mosfet_irf520", "IRF520 MOSFET"),
            ],
            priceIncVat: p("pump_5v") + p("mosfet_irf520"),
            isAddon: true,
          },
          {
            id: "d-vac-cup",
            name: "Sugekop M5 + PU-slange",
            spec: "85,00 kr. · Monteres på DELTA_12 adapter",
            qty: "1 sæt",
            supplier: "rs-dk",
            searchQuery: "sugekop M5",
            url: COTS.suction_cup_m5.url,
            priceIncVat: p("suction_cup_m5"),
            isAddon: true,
          }
        );
      }
    } else if (c.tool === "magnet") {
      lines.push({
        id: "d-mag",
        name: "Elektromagnet P20-15 (12V DC) + IRF520 MOSFET Driver Modul",
        spec: "51,25 + 13,75 kr. · Ø20×15 mm løftemagnet til DELTA_15 adapter",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "elektromagnet",
        links: [
          cotsLink("electromagnet_12v", "Elektromagnet P20-15"),
          cotsLink("mosfet_irf520", "IRF520 MOSFET"),
        ],
        priceIncVat: p("electromagnet_12v") + p("mosfet_irf520"),
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "d-pen",
        name: "Gevindindsats Messing M3 (10 stk.) til DELTA_16 Pen-holder",
        spec: "29,95 kr. · Låseskrue + indsats til Ø10–12 mm standard whiteboard-tusch",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3 gevindindsats",
        url: COTS.m3_inserts_10.url,
        cartItems: [{ cotsId: "m3_inserts_10", qty: 1 }],
        priceIncVat: p("m3_inserts_10"),
        isAddon: true,
      });
    }

    if (c.plc24v) {
      lines.push({
        id: "d-plc",
        name: "4× Optocoupler PC817C (DIP-4) — 24 V→3,3 V PLC-interface",
        spec: "4 × 1,25 kr. · Galvanisk adskilt 4-kanals I/O på DELTA_10 side-interface",
        qty: "4 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817C",
        url: COTS.pc817c.url,
        priceIncVat: p("pc817c", 4),
        isAddon: true,
      });
    }

    return lines;
  }

  if (machineId === "scara") {
    const c = config.scara;
    const isHD = c.variant === "heavy_duty";
    const lines: BomLine[] = [
      {
        id: "s-zdrive",
        name: "Nema17 1.2A 48mm + Stepper Cable 1M + BTT TMC2209 V1.3 + Coupler 5×8 mm",
        spec: "145,00 + 24,95 + 79,00 + 9,00 kr. · Lydløs Z-akse m. StallGuard4",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "Nema17",
        links: [
          cotsLink("nema17", "Nema17 48mm"),
          cotsLink("nema17_cable", "Kabel 1M"),
          cotsLink("tmc2209", "TMC2209 V1.3"),
          cotsLink("coupler_5x8", "Coupler 5×8"),
        ],
        cartItems: [
          { cotsId: "nema17", qty: 1 },
          { cotsId: "nema17_cable", qty: 1 },
          { cotsId: "tmc2209", qty: 1 },
          { cotsId: "coupler_5x8", qty: 1 },
        ],
        priceIncVat: p("nema17") + p("nema17_cable") + p("tmc2209") + p("coupler_5x8"),
      },
      {
        id: "s-t8",
        name: "Spider T8 Trapezspindel (200 mm) + T8 Messingmøtrik + 5× 608ZZ Kuglelejer",
        spec: "15,00 + 20,70 + 5 × 15,00 kr. · Z-spindel & dobbelte 608ZZ-lejer i J1, J2 & top",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "T8",
        links: [
          cotsLink("t8_screw", "T8 Spindel"),
          cotsLink("t8_nut", "T8 Møtrik"),
          cotsLink("bearing_608zz", "608ZZ Lejer"),
        ],
        cartItems: [
          { cotsId: "t8_screw", qty: 1 },
          { cotsId: "t8_nut", qty: 1 },
          { cotsId: "bearing_608zz", qty: 5 },
        ],
        priceIncVat: p("t8_screw") + p("t8_nut") + p("bearing_608zz", 5),
      },
      {
        id: "s-alu",
        name: "2020 Alu-profil (300 mm = 0,3 m vertikal søjle)",
        spec: "0,3 m × 65,00 kr./m · Vertikal søjle (RS Components DK)",
        qty: "0,3 m",
        supplier: "rs-dk",
        searchQuery: "20x20 aluminium profile",
        url: COTS.vslot_2020.url,
        priceIncVat: p("vslot_2020", 0.3),
      },
      isHD
        ? {
            id: "s-servos-hd",
            name: "2× DS3218 270° (20 kg·cm, J1/J2) + 1× Digital Servo MG996R 180° (J4 Roll)",
            spec: "2 × 135,00 + 61,25 kr. · Heavy Duty holdemoment til 1,5–2,0 kg nyttelast",
            qty: "3 stk.",
            supplier: "bitbyg",
            searchQuery: "MG996R 180",
            links: [
              cotsLink("ds3218_270", "DS3218 270°"),
              cotsLink("mg996r_180", "MG996R 180°"),
            ],
            priceIncVat: p("ds3218_270", 2) + p("mg996r_180"),
          }
        : {
            id: "s-servos",
            name: "2× Digital Servo MG996R 180° (J1/J2) + 1× MG90S Metal Gear (J4 Roll)",
            spec: "2 × 61,25 + 42,50 kr. · Inkl. 25T horn til L1=150 mm + L2=130 mm arm",
            qty: "3 stk.",
            supplier: "bitbyg",
            searchQuery: "MG996R 180",
            links: [
              cotsLink("mg996r_180", "MG996R 180°"),
              cotsLink("mg90s", "MG90S"),
            ],
            priceIncVat: p("mg996r_180", 2) + p("mg90s"),
          },
      {
        id: "s-ctrl",
        name: "DOIT ESP32 30P + PCA9685 16-ch I2C + DC-DC Step-Down LM2596S",
        spec: "67,50 + 60,63 + 22,50 kr. · Plug-and-play styring i SCARA_09 (12–24 V lab-PSU)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          cotsLink("esp32", "ESP32 30P"),
          cotsLink("pca9685", "PCA9685"),
          cotsLink("lm2596s", "LM2596S"),
        ],
        priceIncVat: p("esp32") + p("pca9685") + p("lm2596s"),
      },
      {
        id: "s-fasteners",
        name: "SpiderScrew M4 Skruesæt + M3 Gevindindsats (10 stk.) + 6× Spider T-Nut M4",
        spec: "50,99 + 29,95 + 6 × 4,95 kr. · Bolte, messingindsatse & 2020 T-møtrikker",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M4",
        links: [
          cotsLink("m4_screw_kit", "M4 Skruesæt"),
          cotsLink("m3_inserts_10", "M3 Indsatse"),
          cotsLink("tnut_m4_2020", "T-Nut M4"),
        ],
        cartItems: [
          { cotsId: "m4_screw_kit", qty: 1 },
          { cotsId: "m3_inserts_10", qty: 1 },
          { cotsId: "tnut_m4_2020", qty: 6 },
        ],
        priceIncVat: p("m4_screw_kit") + p("m3_inserts_10") + p("tnut_m4_2020", 6),
      },
      {
        id: "s-filament",
        name: "3DE Basic PETG 1.75 mm (~0,55 kg til 11 dele / 4 plader)",
        spec: "0,55 × 169,95 kr./kg · Base, Z-vogn, overarm/underarm, el-boks & griber",
        qty: "0,55 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        url: COTS.petg_1kg.url,
        cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
        priceIncVat: p("petg_1kg", 0.55),
      },
    ];

    if (isHD) {
      lines.push(
        {
          id: "s-hd-rail",
          name: "MGN12H Lineær Skinne + Slæde (300 mm Z-akse opgradering)",
          spec: "285,00 kr. · Boltes på bagsiden (-X) af 2020-søjlen til 1,5–2,0 kg nyttelast",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "MGN12H",
          url: COTS.mgn12h.url,
          priceIncVat: p("mgn12h"),
          isAddon: true,
        },
        {
          id: "s-hd-fil",
          name: "Ekstra 3DE Basic PETG til Heavy Duty boks-arme (~0,35 kg)",
          spec: "0,35 × 169,95 kr./kg · Til SCARA_HD_03, HD_04, HD_05 & HD_07",
          qty: "0,35 kg",
          supplier: "3deksperten",
          searchQuery: "PETG",
          url: COTS.petg_1kg.url,
          cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
          priceIncVat: p("petg_1kg", 0.35),
          isAddon: true,
        }
      );
    }

    if (c.tool === "gripper") {
      lines.push(
        isHD
          ? {
              id: "s-hd-grip",
              name: "Digital Servo MG996R 180° (Heavy Parallelgriber SCARA_HD_07)",
              spec: "61,25 kr. · Forstærket metal-gear griberservo til 1,5–2,0 kg emner",
              qty: "1 stk.",
              supplier: "bitbyg",
              searchQuery: "MG996R 180",
              url: COTS.mg996r_180.url,
              priceIncVat: p("mg996r_180"),
            }
          : {
              id: "s-mg90s",
              name: "MG90S Metal Gear Micro Servo (Parallelgriber)",
              spec: "42,50 kr. · Til SCARA_07/08 parallelgriber på 32 × 18 mm værktøjsflange",
              qty: "1 stk.",
              supplier: "bitbyg",
              searchQuery: "MG90S",
              url: COTS.mg90s.url,
              priceIncVat: p("mg90s"),
            }
      );
    } else if (c.tool === "suction") {
      lines.push(
        {
          id: "s-vac-pump",
          name: "Mini Vandpumpe 5V + IRF520 MOSFET Driver Modul (til DELTA_12)",
          spec: "48,75 + 13,75 kr. · Standalone vakuum uden trykluft via PCA9685 CH4",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "mini pumpe 5V",
          links: [
            cotsLink("pump_5v", "Mini Pumpe 5V"),
            cotsLink("mosfet_irf520", "IRF520 MOSFET"),
          ],
          priceIncVat: p("pump_5v") + p("mosfet_irf520"),
          isAddon: true,
        },
        {
          id: "s-vac-cup",
          name: "Sugekop M5 + PU-slange",
          spec: "85,00 kr. · Monteres på DELTA_12 adapter på SCARA_06 32 × 18 mm flange",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "sugekop M5",
          url: COTS.suction_cup_m5.url,
          priceIncVat: p("suction_cup_m5"),
          isAddon: true,
        }
      );
    } else if (c.tool === "magnet") {
      lines.push({
        id: "s-mag",
        name: "Elektromagnet P20-15 (12V DC) + IRF520 MOSFET Driver Modul",
        spec: "51,25 + 13,75 kr. · Ø20×15 mm løftemagnet til DELTA_15 adapter",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "elektromagnet",
        links: [
          cotsLink("electromagnet_12v", "Elektromagnet P20-15"),
          cotsLink("mosfet_irf520", "IRF520 MOSFET"),
        ],
        priceIncVat: p("electromagnet_12v") + p("mosfet_irf520"),
        isAddon: true,
      });
    } else if (c.tool === "pen") {
      lines.push({
        id: "s-pen",
        name: "Gevindindsats Messing M3 (10 stk.) til DELTA_16 Pen-holder",
        spec: "29,95 kr. · Til Ø10–12 mm whiteboard-tusch på SCARA_06",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3 gevindindsats",
        url: COTS.m3_inserts_10.url,
        cartItems: [{ cotsId: "m3_inserts_10", qty: 1 }],
        priceIncVat: p("m3_inserts_10"),
        isAddon: true,
      });
    }

    if (c.psu12v) {
      lines.push({
        id: "s-psu",
        name: "Strømforsyning DC 12V 2A",
        spec: "61,25 kr. · Kun nødvendig hvis du ikke bruger værkstedets 12 V / 24 V lab-forsyning",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "12V 2A strømforsyning",
        url: COTS.psu_12v_2a.url,
        priceIncVat: p("psu_12v_2a"),
        isAddon: true,
      });
    }
    if (c.w5500) {
      lines.push({
        id: "s-w5500",
        name: "W5500 SPI Ethernet LAN Modul (Modbus TCP port 502)",
        spec: "48,75 kr. · Valgfrit kabelnetværk — udelades ved WiFi / USB",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        url: COTS.w5500.url,
        priceIncVat: p("w5500"),
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "s-plc",
        name: "4× Optocoupler PC817C (DIP-4) — 24 V→3,3 V PLC-interface",
        spec: "4 × 1,25 kr. · Boltes på SCARA_09 +Y side-interface (2× M3 @ 40 mm C-C)",
        qty: "4 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817C",
        url: COTS.pc817c.url,
        priceIncVat: p("pc817c", 4),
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
            name: "6× 12V Lineær Aktuator (50 mm slag)",
            spec: "6 × 265,00 kr. · 6-UPS PI-type høj nyttelast (3–5 kg) til STEW_05/06/07",
            qty: "6 stk.",
            supplier: "rs-dk",
            searchQuery: "lineær aktuator",
            url: COTS.linear_actuator.url,
            priceIncVat: p("linear_actuator", 6),
          }
        : {
            id: "st-rus-servos",
            name: "6× Digital Servo MG996R 180° (IKKE 360°)",
            spec: "6 × 61,25 kr. · 6-RUS hurtig Stewart-platform (10 kg·cm inkl. 25T horn)",
            qty: "6 stk.",
            supplier: "bitbyg",
            searchQuery: "MG996R 180",
            url: COTS.mg996r_180.url,
            priceIncVat: p("mg996r_180", 6),
          },
      {
        id: "st-joints",
        name: "SpiderScrew M3 Skruesæt (80 stk.) + 2× M3 Gevindindsats (20 stk.)",
        spec: "179,95 + 2 × 29,95 kr. · Bolte, møtrikker & messingindsatse til 6-DOF led",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3",
        links: [
          cotsLink("m3_screw_kit", "M3 Skruesæt"),
          cotsLink("m3_inserts_10", "M3 Indsatse"),
        ],
        cartItems: [
          { cotsId: "m3_screw_kit", qty: 1 },
          { cotsId: "m3_inserts_10", qty: 2 },
        ],
        priceIncVat: p("m3_screw_kit") + p("m3_inserts_10", 2),
      },
      {
        id: "st-ctrl",
        name: "DOIT ESP32 30P + PCA9685 16-ch I2C PWM Modul",
        spec: "67,50 + 60,63 kr. · Plug-and-play styring i STEW_01 med 6-DOF IK + WiFi Web-UI",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          cotsLink("esp32", "ESP32 30P"),
          cotsLink("pca9685", "PCA9685"),
        ],
        priceIncVat: p("esp32") + p("pca9685"),
      },
      {
        id: "st-psu",
        name: isLinear
          ? "Strømforsyning DC 12V 2A"
          : "2× DC Strømforsyning 5V 3A (6 A samlet til 6 servoer)",
        spec: isLinear
          ? "61,25 kr. · Stabil 12 V forsyning til de 6 lineære aktuatorer"
          : "2 × 61,25 kr. · Stabil 5 V forsyning til alle 6 MG996R servoer uden spændingsdyk",
        qty: isLinear ? "1 stk." : "2 stk.",
        supplier: "bitbyg",
        searchQuery: isLinear ? "12V 2A strømforsyning" : "5V 3A strømforsyning",
        url: isLinear ? COTS.psu_12v_2a.url : COTS.psu_5v_3a.url,
        priceIncVat: isLinear ? p("psu_12v_2a") : p("psu_5v_3a", 2),
      },
      {
        id: "st-filament",
        name: "3DE Basic PETG 1.75 mm (~0,55 kg til 4 byggeplader)",
        spec: "0,55 × 169,95 kr./kg · STEW_01 Base, STEW_02 Topplatform (Ø50 hul), dæksel & stænger",
        qty: "0,55 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        url: COTS.petg_1kg.url,
        cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
        priceIncVat: p("petg_1kg", 0.55),
      },
    ];

    if (c.imu) {
      lines.push({
        id: "st-imu",
        name: "GY-521 MPU6050 6-DOF IMU (I2C 0x68)",
        spec: "40,00 kr. · 50 Hz komplementærfilter til aktiv maritim bølgekompensering",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "MPU6050",
        url: COTS.mpu6050.url,
        priceIncVat: p("mpu6050"),
        isAddon: true,
      });
    }

    if (c.w5500) {
      lines.push({
        id: "st-w5500",
        name: "W5500 SPI Ethernet LAN Modul (Modbus TCP port 502)",
        spec: "48,75 kr. · Kablet industrielt LAN til Siemens / WAGO / Codesys PLC",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        url: COTS.w5500.url,
        priceIncVat: p("w5500"),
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
            name: "6× Nema17 1.2A 48mm + 6× Kabel 1M + 6× BTT TMC2209 V1.3 + 6× Coupler 5×8",
            spec: "6 × (145,00 + 24,95 + 79,00 + 9,00) kr. · Selvlåsende vertikale Z-spindelben (10–15 kg)",
            qty: "6 sæt",
            supplier: "3deksperten",
            searchQuery: "Nema17",
            links: [
              cotsLink("nema17", "Nema17 48mm"),
              cotsLink("nema17_cable", "Kabel 1M"),
              cotsLink("tmc2209", "TMC2209 V1.3"),
              cotsLink("coupler_5x8", "Coupler 5×8"),
            ],
            cartItems: [
              { cotsId: "nema17", qty: 6 },
              { cotsId: "nema17_cable", qty: 6 },
              { cotsId: "tmc2209", qty: 6 },
              { cotsId: "coupler_5x8", qty: 6 },
            ],
            priceIncVat:
              p("nema17", 6) +
              p("nema17_cable", 6) +
              p("tmc2209", 6) +
              p("coupler_5x8", 6),
          },
          {
            id: "x-tank-t8",
            name: "6× Spider T8 Trapezspindel + 6× T8 Messingmøtrik + 18× 608ZZ Kuglelejer",
            spec: "6 × 15,00 + 6 × 20,70 + 18 × 15,00 kr. · Spindler & endelejer til 6× Z-tårne",
            qty: "1 sæt",
            supplier: "3deksperten",
            searchQuery: "T8",
            links: [
              cotsLink("t8_screw", "T8 Spindel"),
              cotsLink("t8_nut", "T8 Møtrik"),
              cotsLink("bearing_608zz", "608ZZ Lejer"),
            ],
            cartItems: [
              { cotsId: "t8_screw", qty: 6 },
              { cotsId: "t8_nut", qty: 6 },
              { cotsId: "bearing_608zz", qty: 18 },
            ],
            priceIncVat: p("t8_screw", 6) + p("t8_nut", 6) + p("bearing_608zz", 18),
          },
          {
            id: "x-tank-alu",
            name: "6× 2020 Alu-profil (280 mm = 1,7 m samlet)",
            spec: "1,7 m × 65,00 kr./m · 6× vertikale 2020 styreskinner (RS Components DK)",
            qty: "1,7 m",
            supplier: "rs-dk",
            searchQuery: "20x20 aluminium profile",
            url: COTS.vslot_2020.url,
            priceIncVat: p("vslot_2020", 1.7),
          },
          {
            id: "x-tank-servos",
            name: "6× Digital Servo MG996R 180° (Horisontale Sving-Servoer)",
            spec: "6 × 61,25 kr. · 1× horisontal sving-akse pr. ben på HEX_TANK_03 (0 vertikal vægt)",
            qty: "6 stk.",
            supplier: "bitbyg",
            searchQuery: "MG996R 180",
            url: COTS.mg996r_180.url,
            priceIncVat: p("mg996r_180", 6),
          },
          {
            id: "x-tank-ctrl",
            name: "DOIT ESP32 30P + PCA9685 16-ch I2C + DC-DC Step-Down LM2596S",
            spec: "67,50 + 60,63 + 22,50 kr. · Styrer 6× sving-servoer + 6× TMC2209 STEP/DIR",
            qty: "1 sæt",
            supplier: "bitbyg",
            searchQuery: "ESP32",
            links: [
              cotsLink("esp32", "ESP32 30P"),
              cotsLink("pca9685", "PCA9685"),
              cotsLink("lm2596s", "LM2596S"),
            ],
            priceIncVat: p("esp32") + p("pca9685") + p("lm2596s"),
          },
          {
            id: "x-tank-fasteners",
            name: "SpiderScrew M4 Skruesæt + 2× M3 Gevindindsats (20 stk.) + 12× Spider T-Nut M4",
            spec: "50,99 + 2 × 29,95 + 12 × 4,95 kr. · Til Ø320 mm chassisring & 6× Z-tårne",
            qty: "1 sæt",
            supplier: "3deksperten",
            searchQuery: "M4",
            links: [
              cotsLink("m4_screw_kit", "M4 Skruesæt"),
              cotsLink("m3_inserts_10", "M3 Indsatse"),
              cotsLink("tnut_m4_2020", "T-Nut M4"),
            ],
            cartItems: [
              { cotsId: "m4_screw_kit", qty: 1 },
              { cotsId: "m3_inserts_10", qty: 2 },
              { cotsId: "tnut_m4_2020", qty: 12 },
            ],
            priceIncVat: p("m4_screw_kit") + p("m3_inserts_10", 2) + p("tnut_m4_2020", 12),
          },
          {
            id: "x-tank-filament",
            name: "3DE Basic PETG 1.75 mm (~1,6 kg til Chassisring, 6× Z-Tårne & Sving-arme)",
            spec: "1,6 × 169,95 kr./kg · Ø320 mm åben ring (Ø264 mm center), 6× Z-tårne & sliders",
            qty: "1,6 kg",
            supplier: "3deksperten",
            searchQuery: "PETG",
            url: COTS.petg_1kg.url,
            cartItems: [{ cotsId: "petg_1kg", qty: 2 }],
            priceIncVat: p("petg_1kg", 1.6),
          },
        ]
      : [
          isCarrier
            ? {
                id: "x-servos-carrier",
                name: "18× DS3218 270° (20 kg·cm) Metal-Gear Servoer",
                spec: "18 × 135,00 kr. · 6 ben × 3 akser m. 3:1 PETG-tandhjulsdrev (Z=330 mm · 2–3 kg payload)",
                qty: "18 stk.",
                supplier: "bitbyg",
                searchQuery: "DS3218 270 servo",
                url: COTS.ds3218_270.url,
                priceIncVat: p("ds3218_270", 18),
              }
            : isHeavy
            ? {
                id: "x-servos-heavy",
                name: "18× Digital Servo MG996R 180° (IKKE 360°)",
                spec: "18 × 61,25 kr. · 6 ben × 3 akser (Coxa/Femur/Tibia) til Ø520 mm Heavy Hexapod",
                qty: "18 stk.",
                supplier: "bitbyg",
                searchQuery: "MG996R 180",
                url: COTS.mg996r_180.url,
                priceIncVat: p("mg996r_180", 18),
              }
            : {
                id: "x-servos-mini",
                name: "18× MG90S Metal Gear Micro Servo",
                spec: "18 × 42,50 kr. · 6 ben × 3 akser (Coxa/Femur/Tibia) til Kompakt Ø320 mm Hexapod",
                qty: "18 stk.",
                supplier: "bitbyg",
                searchQuery: "MG90S",
                url: COTS.mg90s.url,
                priceIncVat: p("mg90s", 18),
              },
          {
            id: "x-ctrl",
            name: "DOIT ESP32 30P + 2× PCA9685 16-ch I2C PWM Modul",
            spec: "67,50 + 2 × 60,63 kr. · I2C 0x40 (højre 9 servoer) + 0x41 (venstre 9 servoer)",
            qty: "1 sæt",
            supplier: "bitbyg",
            searchQuery: "ESP32",
            links: [
              cotsLink("esp32", "ESP32 30P"),
              cotsLink("pca9685", "2× PCA9685"),
            ],
            priceIncVat: p("esp32") + p("pca9685", 2),
          },
          isCarrier
            ? {
                id: "x-mech-carrier",
                name: "12× 608ZZ Kuglelejer + SpiderScrew M4 Skruesæt + 2× M3 Gevindindsats (20 stk.)",
                spec: "12 × 15,00 + 50,99 + 2 × 29,95 kr. · Dobbelte 608ZZ pr. gearet hofteled",
                qty: "1 sæt",
                supplier: "3deksperten",
                searchQuery: "608ZZ",
                links: [
                  cotsLink("bearing_608zz", "12× 608ZZ"),
                  cotsLink("m4_screw_kit", "M4 Skruesæt"),
                  cotsLink("m3_inserts_10", "M3 Indsatse"),
                ],
                cartItems: [
                  { cotsId: "bearing_608zz", qty: 12 },
                  { cotsId: "m4_screw_kit", qty: 1 },
                  { cotsId: "m3_inserts_10", qty: 2 },
                ],
                priceIncVat: p("bearing_608zz", 12) + p("m4_screw_kit") + p("m3_inserts_10", 2),
              }
            : isHeavy
            ? {
                id: "x-mech-heavy",
                name: "12× Spider 625ZZ Kuglelejer + SpiderScrew M4 Skruesæt + 2× M3 Gevindindsats",
                spec: "12 × 19,95 + 50,99 + 2 × 29,95 kr. · Modholdslejer (5×16×5 mm) i hofte/lår",
                qty: "1 sæt",
                supplier: "3deksperten",
                searchQuery: "625ZZ",
                links: [
                  cotsLink("bearing_625zz", "12× 625ZZ"),
                  cotsLink("m4_screw_kit", "M4 Skruesæt"),
                  cotsLink("m3_inserts_10", "M3 Indsatse"),
                ],
                cartItems: [
                  { cotsId: "bearing_625zz", qty: 12 },
                  { cotsId: "m4_screw_kit", qty: 1 },
                  { cotsId: "m3_inserts_10", qty: 2 },
                ],
                priceIncVat: p("bearing_625zz", 12) + p("m4_screw_kit") + p("m3_inserts_10", 2),
              }
            : {
                id: "x-mech-mini",
                name: "2× M3 Gevindindsats (20 stk.) + SpiderScrew M3 Skruesæt (½ pakke / 40 stk.)",
                spec: "2 × 29,95 + 0,5 × 179,95 kr. · Til standoffs, chassis-plader & elektronik",
                qty: "1 sæt",
                supplier: "3deksperten",
                searchQuery: "M3",
                links: [
                  cotsLink("m3_inserts_10", "M3 Indsatse"),
                  cotsLink("m3_screw_kit", "M3 Skruesæt"),
                ],
                cartItems: [
                  { cotsId: "m3_inserts_10", qty: 2 },
                  { cotsId: "m3_screw_kit", qty: 1 },
                ],
                priceIncVat: p("m3_inserts_10", 2) + p("m3_screw_kit", 0.5),
              },
          {
            id: "x-filament",
            name: isCarrier
              ? "3DE Basic PETG 1.75 mm (~1,5 kg til Carrier + 3:1 tandhjul & 275 mm tibia)"
              : isHeavy
              ? "3DE Basic PETG 1.75 mm (~1,1 kg til 5 Heavy-plader)"
              : "3DE Basic PETG 1.75 mm (~0,45 kg til 4 Mini-plader)",
            spec: isCarrier
              ? "1,5 × 169,95 kr./kg · Ø320 mm åben chassisring, belly-adapter, 14T/42T gear & ben"
              : isHeavy
              ? "1,1 × 169,95 kr./kg · Zero-support Heavy chassis, 6× coxa, femur & tibia"
              : "0,45 × 169,95 kr./kg · Zero-support Mini chassis, 6× coxa, femur & tibia",
            qty: isCarrier ? "1,5 kg" : isHeavy ? "1,1 kg" : "0,45 kg",
            supplier: "3deksperten",
            searchQuery: "PETG",
            url: COTS.petg_1kg.url,
            cartItems: [{ cotsId: "petg_1kg", qty: isCarrier || isHeavy ? 2 : 1 }],
            priceIncVat: isCarrier
              ? p("petg_1kg", 1.5)
              : isHeavy
              ? p("petg_1kg", 1.1)
              : p("petg_1kg", 0.45),
          },
        ];

    if (supportsPayload && c.underPayload === "delta") {
      lines.push(
        {
          id: "x-payload-delta",
          name: "Under-bug Payload: Pakke 3 Delta Elektronik (3× MG996R 180° + 1× MG90S + ESP32 + PCA9685)",
          spec: "3 × 61,25 + 42,50 + 67,50 + 60,63 kr. · I2C 0x51 på 3× 48 mm Drop-Standoffs",
          qty: "1 modul",
          supplier: "bitbyg",
          searchQuery: "MG996R 180",
          links: [
            cotsLink("mg996r_180", "3× MG996R"),
            cotsLink("mg90s", "MG90S"),
            cotsLink("esp32", "ESP32"),
            cotsLink("pca9685", "PCA9685"),
          ],
          priceIncVat: p("mg996r_180", 3) + p("mg90s") + p("esp32") + p("pca9685"),
          isAddon: true,
        },
        {
          id: "x-payload-delta-hw",
          name: "Delta Under-bug Mekanik: 3× Spider 625ZZ + 0,35 kg PETG",
          spec: "3 × 19,95 + 0,35 × 169,95 kr. · Lejer & PETG-arme til DELTA_01 under-bug",
          qty: "1 sæt",
          supplier: "3deksperten",
          searchQuery: "625ZZ",
          links: [
            cotsLink("bearing_625zz", "3× 625ZZ"),
            cotsLink("petg_1kg", "PETG"),
          ],
          cartItems: [
            { cotsId: "bearing_625zz", qty: 3 },
            { cotsId: "petg_1kg", qty: 1 },
          ],
          priceIncVat: p("bearing_625zz", 3) + p("petg_1kg", 0.35),
          isAddon: true,
        }
      );
    } else if (supportsPayload && c.underPayload === "dof6") {
      lines.push({
        id: "x-payload-dof6",
        name: "Under-bug Payload: Pakke 1 6-DOF Elektronik (1× DS3218 + 2× MG996R + 4× MG90S + ESP32 + PCA9685)",
        spec: "135,00 + 2 × 61,25 + 4 × 42,50 + 67,50 + 60,63 kr. · Inverteret på HEX_CARRIER_02",
        qty: "1 modul",
        supplier: "bitbyg",
        searchQuery: "MG996R 180",
        links: [
          cotsLink("ds3218_270", "DS3218"),
          cotsLink("mg996r_180", "2× MG996R"),
          cotsLink("mg90s", "4× MG90S"),
          cotsLink("esp32", "ESP32"),
          cotsLink("pca9685", "PCA9685"),
        ],
        priceIncVat:
          p("ds3218_270") + p("mg996r_180", 2) + p("mg90s", 4) + p("esp32") + p("pca9685"),
        isAddon: true,
      });
    } else if (supportsPayload && c.underPayload === "stewart") {
      lines.push(
        {
          id: "x-payload-stewart",
          name: "Topdæk Payload: Pakke 7 Stewart 6-DOF (6× MG996R 180° + ESP32 + PCA9685)",
          spec: "6 × 61,25 + 67,50 + 60,63 kr. · Boltes ovenpå HEX_CARRIER_02 (I2C 0x53)",
          qty: "1 modul",
          supplier: "bitbyg",
          searchQuery: "MG996R 180",
          links: [
            cotsLink("mg996r_180", "6× MG996R"),
            cotsLink("esp32", "ESP32"),
            cotsLink("pca9685", "PCA9685"),
          ],
          priceIncVat: p("mg996r_180", 6) + p("esp32") + p("pca9685"),
          isAddon: true,
        },
        {
          id: "x-payload-stewart-hw",
          name: "Stewart Montage: 0,5 kg PETG + SpiderScrew M4 Skruesæt",
          spec: "0,5 × 169,95 + 50,99 kr. · Til STEW_01/02 + fastspænding på HEX_CARRIER_02",
          qty: "1 sæt",
          supplier: "3deksperten",
          searchQuery: "PETG",
          links: [
            cotsLink("petg_1kg", "PETG"),
            cotsLink("m4_screw_kit", "M4 Skruesæt"),
          ],
          cartItems: [
            { cotsId: "petg_1kg", qty: 1 },
            { cotsId: "m4_screw_kit", qty: 1 },
          ],
          priceIncVat: p("petg_1kg", 0.5) + p("m4_screw_kit"),
          isAddon: true,
        }
      );
    }

    if (c.power === "psu5v") {
      lines.push(
        isTank
          ? {
              id: "x-power-psu-tank",
              name: "Strømforsyning 24V 10A (240W) + DC-DC Step-Down LM2596S",
              spec: "273,75 + 22,50 kr. · 24 V til 6× NEMA 17 + 5 V step-down til 6× sving-servoer",
              qty: "1 sæt",
              supplier: "bitbyg",
              searchQuery: "24V 10A strømforsyning",
              links: [
                cotsLink("psu_24v_10a", "24V 10A PSU"),
                cotsLink("lm2596s", "LM2596S"),
              ],
              priceIncVat: p("psu_24v_10a") + p("lm2596s"),
              isAddon: true,
            }
          : {
              id: "x-power-psu",
              name: "2× DC Strømforsyning 5V 3A (1 pr. PCA9685-skinne)",
              spec: "2 × 61,25 kr. · Separat 5 V skinne pr. 9 servoer (udelades ved lab-PSU)",
              qty: "2 stk.",
              supplier: "bitbyg",
              searchQuery: "5V 3A strømforsyning",
              url: COTS.psu_5v_3a.url,
              priceIncVat: p("psu_5v_3a", 2),
              isAddon: true,
            }
      );
    } else if (c.power === "lipo2s") {
      lines.push({
        id: "x-power-lipo",
        name: "2× DC-DC Step-Down LM2596S (til trådløs LiPo-drift)",
        spec: isTank
          ? "2 × 22,50 kr. · 5 V step-down til 6× sving-servoer & ESP32 fra eget 3S–6S LiPo-batteri"
          : "2 × 22,50 kr. · 1× step-down pr. PCA9685 (9 servoer pr. regulator) fra eget 2S/3S LiPo",
        qty: "2 stk.",
        supplier: "bitbyg",
        searchQuery: "LM2596S",
        url: COTS.lm2596s.url,
        priceIncVat: p("lm2596s", 2),
        isAddon: true,
      });
    }

    if (c.imu) {
      lines.push({
        id: "x-imu",
        name: "GY-521 MPU6050 6-DOF IMU (I2C 0x68)",
        spec: "40,00 kr. · Realtids pitch/roll-stabilisering på ujævnt underlag",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "MPU6050",
        url: COTS.mpu6050.url,
        priceIncVat: p("mpu6050"),
        isAddon: true,
      });
    }

    if (c.w5500) {
      lines.push({
        id: "x-w5500",
        name: "W5500 SPI Ethernet LAN Modul (Modbus TCP port 502)",
        spec: "48,75 kr. · Kablet industrielt LAN til Siemens / WAGO / Codesys PLC",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        url: COTS.w5500.url,
        priceIncVat: p("w5500"),
        isAddon: true,
      });
    }

    if (c.plc24v) {
      lines.push({
        id: "x-plc24v",
        name: "4× Optocoupler PC817C (DIP-4) — 24 V→3,3 V PLC håndtryk",
        spec: "4 × 1,25 kr. · Galvanisk adskilt Start/Stop/Klar/Fejl håndtryk mod PLC",
        qty: "4 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817C",
        url: COTS.pc817c.url,
        priceIncVat: p("pc817c", 4),
        isAddon: true,
      });
    }

    if (c.frontSensor === "ultrasonic") {
      lines.push({
        id: "x-us",
        name: "HC-SR04P Ultralydssensor (3.3V/5V)",
        spec: "22,50 kr. · Monteres i HEX_07 front-visirets Ø16,4 mm øjne",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "HC-SR04P",
        url: COTS.hcsr04p.url,
        priceIncVat: p("hcsr04p"),
        isAddon: true,
      });
    } else if (c.frontSensor === "tof") {
      lines.push({
        id: "x-tof",
        name: "GY-VL53L0XV2 Laser ToF Afstandssensor (I2C 3,3 V)",
        spec: "32,50 kr. · Monteres i HEX_07 center-vindue · præcis mm-afstand (I2C 0x29)",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "VL53L0X",
        url: COTS.vl53l0x.url,
        priceIncVat: p("vl53l0x"),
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
        name: "1× DS3218 270° (J2) + 2× MG996R 180° (J1/J3) + 4× MG90S Metal Gear (J4–J6 & Griber)",
        spec: "135,00 + 2 × 61,25 + 4 × 42,50 kr. · Komplet metal-gear drivlinje J1–J6 + Griber",
        qty: "7 stk.",
        supplier: "bitbyg",
        searchQuery: "MG996R 180",
        links: [
          cotsLink("ds3218_270", "DS3218 270°"),
          cotsLink("mg996r_180", "2× MG996R 180°"),
          cotsLink("mg90s", "4× MG90S"),
        ],
        priceIncVat: p("ds3218_270") + p("mg996r_180", 2) + p("mg90s", 4),
      },
      {
        id: "r-ctrl",
        name: "DOIT ESP32 30P + PCA9685 16-ch I2C PWM Modul",
        spec: "67,50 + 60,63 kr. · Plug-and-play styring på MB2 skuffe (0 løse komponenter)",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          cotsLink("esp32", "ESP32 30P"),
          cotsLink("pca9685", "PCA9685"),
        ],
        priceIncVat: p("esp32") + p("pca9685"),
      },
      {
        id: "r-psu",
        name: "2× DC Strømforsyning 5V 3A (6 A samlet servoforsyning)",
        spec: "2 × 61,25 kr. · Separat 5 V servoforsyning uden brownouts på ESP32",
        qty: "2 stk.",
        supplier: "bitbyg",
        searchQuery: "5V 3A strømforsyning",
        url: COTS.psu_5v_3a.url,
        priceIncVat: p("psu_5v_3a", 2),
      },
      {
        id: "r-bearings",
        name: "2× Spider 625ZZ Lejer + M3 Gevindindsats (10 stk.) + SpiderScrew M4 Skruesæt",
        spec: "2 × 19,95 + 29,95 + 50,99 kr. · Lejer, bolte & messingindsatse",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "625ZZ",
        links: [
          cotsLink("bearing_625zz", "2× 625ZZ"),
          cotsLink("m3_inserts_10", "M3 Indsatse"),
          cotsLink("m4_screw_kit", "M4 Skruesæt"),
        ],
        cartItems: [
          { cotsId: "bearing_625zz", qty: 2 },
          { cotsId: "m3_inserts_10", qty: 1 },
          { cotsId: "m4_screw_kit", qty: 1 },
        ],
        priceIncVat: p("bearing_625zz", 2) + p("m3_inserts_10") + p("m4_screw_kit"),
      },
      {
        id: "r-filament",
        name: "3DE Basic PETG 1.75 mm (~0,4 kg til 27 dele)",
        spec: "0,4 × 169,95 kr./kg · PETG til B1/B2/M1/M2/MB2 & robotled",
        qty: "0,4 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        url: COTS.petg_1kg.url,
        cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
        priceIncVat: p("petg_1kg", 0.4),
      },
    ];

    if (c.mimic) {
      lines.push({
        id: "r-mimic",
        name: "4× Potentiometer 10K (til 4-DOF Mimic Master-arm)",
        spec: "4 × 6,25 kr. · Lineære drejepotentiometre til Plade 4 Mimic Master-arm",
        qty: "4 stk.",
        supplier: "bitbyg",
        searchQuery: "potentiometer 10K",
        url: COTS.pot_10k.url,
        priceIncVat: p("pot_10k", 4),
      });
    }
    if (c.tool === "suction") {
      lines.push(
        {
          id: "r-suc-pump",
          name: "Mini Vandpumpe 5V + IRF520 MOSFET Driver Modul",
          spec: "48,75 + 13,75 kr. · Standalone vakuum til DOF6_OPT_01 J6 bajonet-værktøj",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "mini pumpe 5V",
          links: [
            cotsLink("pump_5v", "Mini Pumpe 5V"),
            cotsLink("mosfet_irf520", "IRF520 MOSFET"),
          ],
          priceIncVat: p("pump_5v") + p("mosfet_irf520"),
          isAddon: true,
        },
        {
          id: "r-suc-cup",
          name: "Sugekop M5 + PU-slange",
          spec: "85,00 kr. · Passer i DOF6_OPT_01 J6 bajonet-værktøj",
          qty: "1 sæt",
          supplier: "rs-dk",
          searchQuery: "sugekop M5",
          url: COTS.suction_cup_m5.url,
          priceIncVat: p("suction_cup_m5"),
          isAddon: true,
        }
      );
    } else if (c.tool === "pen") {
      lines.push({
        id: "r-pen",
        name: "Gevindindsats Messing M3 (10 stk.) til DOF6_OPT_02 Pen-holder",
        spec: "29,95 kr. · Til Ø10–12 mm whiteboard-tusch TCP-kalibreringspind",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "M3 gevindindsats",
        url: COTS.m3_inserts_10.url,
        cartItems: [{ cotsId: "m3_inserts_10", qty: 1 }],
        priceIncVat: p("m3_inserts_10"),
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "r-plc",
        name: "4× Optocoupler PC817C (DIP-4) — 24 V→3,3 V PLC-interface",
        spec: "4 × 1,25 kr. · Boltes på MB1 side-interface (2× M3 @ 40 mm C-C)",
        qty: "4 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817C",
        url: COTS.pc817c.url,
        priceIncVat: p("pc817c", 4),
        isAddon: true,
      });
    }
    return lines;
  }

  if (machineId === "conveyor") {
    const c = config.conveyor;
    const isHD = c.variant === "heavy_duty";
    const vslotMm = c.length === "300" ? 188 : c.length === "450" ? 338 : 488;
    const vslotMeters = Math.round(((vslotMm * 2) / 1000) * 100) / 100;
    const chainLinks = c.length === "300" ? 44 : c.length === "450" ? 64 : 84;
    const filKg = c.length === "300" ? 0.54 : c.length === "450" ? 0.68 : 0.82;
    const bearingCount = isHD ? 5 : 4;

    const lines: BomLine[] = [
      {
        id: "c-drive",
        name: isHD
          ? "Nema17 1.2A 48mm + Stepper Cable 1M + BTT TMC2209 V1.3"
          : "Nema17 1.2A 48mm + Stepper Cable 1M + BTT TMC2209 V1.3 + Coupler 5×8 mm",
        spec: isHD
          ? "145,00 + 24,95 + 79,00 kr. · StealthChop2 + StallGuard4 (coupler udgår ved 3:1 gear)"
          : "145,00 + 24,95 + 79,00 + 9,00 kr. · AAMS standard stepper-drivlinje m. StallGuard4",
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "Nema17",
        links: [
          cotsLink("nema17", "Nema17 48mm"),
          cotsLink("nema17_cable", "Kabel 1M"),
          cotsLink("tmc2209", "TMC2209 V1.3"),
          ...(!isHD ? [cotsLink("coupler_5x8", "Coupler 5×8")] : []),
        ],
        cartItems: [
          { cotsId: "nema17", qty: 1 },
          { cotsId: "nema17_cable", qty: 1 },
          { cotsId: "tmc2209", qty: 1 },
          ...(!isHD ? [{ cotsId: "coupler_5x8" as const, qty: 1 }] : []),
        ],
        priceIncVat:
          p("nema17") + p("nema17_cable") + p("tmc2209") + (!isHD ? p("coupler_5x8") : 0),
      },
      {
        id: "c-alu",
        name: `2× 2020 Alu-profil (${vslotMm} mm = ${vslotMeters.toFixed(2).replace(".", ",")} m)`,
        spec: `${vslotMeters.toFixed(2).replace(".", ",")} m × 65,00 kr./m · Båndramme til ${c.length} mm længde (RS Components DK)`,
        qty: `${vslotMeters.toFixed(2).replace(".", ",")} m`,
        supplier: "rs-dk",
        searchQuery: "20x20 aluminium profile",
        url: COTS.vslot_2020.url,
        priceIncVat: p("vslot_2020", vslotMeters),
      },
      {
        id: "c-mech",
        name: `${bearingCount}× 608ZZ Kuglelejer + SpiderScrew M4 Skruesæt + 8× Spider T-Nut M4`,
        spec: `${bearingCount} × 15,00 + 50,99 + 8 × 4,95 kr. · Aksellejer, bolte & 2020 T-møtrikker`,
        qty: "1 sæt",
        supplier: "3deksperten",
        searchQuery: "608ZZ",
        links: [
          cotsLink("bearing_608zz", `${bearingCount}× 608ZZ`),
          cotsLink("m4_screw_kit", "M4 Skruesæt"),
          cotsLink("tnut_m4_2020", "8× T-Nut M4"),
        ],
        cartItems: [
          { cotsId: "bearing_608zz", qty: bearingCount },
          { cotsId: "m4_screw_kit", qty: 1 },
          { cotsId: "tnut_m4_2020", qty: 8 },
        ],
        priceIncVat: p("bearing_608zz", bearingCount) + p("m4_screw_kit") + p("tnut_m4_2020", 8),
      },
      {
        id: "c-ctrl",
        name: "DOIT ESP32 30P + DC-DC Step-Down LM2596S",
        spec: "67,50 + 22,50 kr. · Styring & 5,00 V regulering fra 12–24 V lab-PSU",
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "ESP32",
        links: [
          cotsLink("esp32", "ESP32 30P"),
          cotsLink("lm2596s", "LM2596S"),
        ],
        priceIncVat: p("esp32") + p("lm2596s"),
      },
      {
        id: "c-base-sensors",
        name: "Basis-Sensorpakke: LJ12A3-4-Z/BX M12 Induktiv + TCS34725 RGB Farvesensor",
        spec: `46,25 + 48,75 kr. · Indgår i basis-kittet (${c.sensors.inductiveM12 || c.sensors.colorTcs ? "inkl. valgfri OPT_01/02 beslag" : "monteres i CONV_07 sensorportal"})`,
        qty: "1 sæt",
        supplier: "bitbyg",
        searchQuery: "LJ12A3",
        links: [
          cotsLink("lj12a3_npn", "LJ12A3 M12"),
          cotsLink("tcs34725", "TCS34725 RGB"),
        ],
        priceIncVat: p("lj12a3_npn") + p("tcs34725"),
      },
      {
        id: "c-fil",
        name: `3DE Basic PETG 1.75 mm (~${filKg.toFixed(2).replace(".", ",")} kg — struktur, ${chainLinks} kædeled & 5× pucks)`,
        spec: `${filKg.toFixed(2).replace(".", ",")} × 169,95 kr./kg · Skaleret til ${c.length} mm længde`,
        qty: `${filKg.toFixed(2).replace(".", ",")} kg`,
        supplier: "3deksperten",
        searchQuery: "PETG",
        url: COTS.petg_1kg.url,
        cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
        priceIncVat: p("petg_1kg", filKg),
      },
    ];

    if (isHD) {
      lines.push({
        id: "c-hd-fil",
        name: "Ekstra 3DE Basic PETG til 17T:51T Lukket 3:1 Gearkasse, HD-Kædeled & Glidebund (~0,45 kg)",
        spec: "0,45 × 169,95 kr./kg · Modul 1,25 17T:51T gearkasse, CONV_HD_06 dæksel & HD-kæde",
        qty: "0,45 kg",
        supplier: "3deksperten",
        searchQuery: "PETG",
        url: COTS.petg_1kg.url,
        cartItems: [{ cotsId: "petg_1kg", qty: 1 }],
        priceIncVat: p("petg_1kg", 0.45),
        isAddon: true,
      });
    }
    if (c.diverter) {
      lines.push(
        {
          id: "c-diverter-servo",
          name: "Digital Servo MG996R 180° + DC-DC Step-Down LM2596S (CONV_OPT_05 Diverter)",
          spec: "61,25 + 22,50 kr. · Aktiv sorteringsarm på GPIO 13 med dedikeret 6 V regulator",
          qty: "1 sæt",
          supplier: "bitbyg",
          searchQuery: "MG996R 180",
          links: [
            cotsLink("mg996r_180", "MG996R 180°"),
            cotsLink("lm2596s", "LM2596S"),
          ],
          priceIncVat: p("mg996r_180") + p("lm2596s"),
          isAddon: true,
        },
        {
          id: "c-diverter-hw",
          name: "4× Spider T-Nut M4 + 0,15 kg PETG (CONV_OPT_05a/b/c base & sidesliske)",
          spec: "4 × 4,95 + 0,15 × 169,95 kr. · 2020-montage & 22° sidesliske",
          qty: "1 sæt",
          supplier: "3deksperten",
          searchQuery: "T-Nut M4",
          links: [
            cotsLink("tnut_m4_2020", "4× T-Nut M4"),
            cotsLink("petg_1kg", "PETG"),
          ],
          cartItems: [
            { cotsId: "tnut_m4_2020", qty: 4 },
            { cotsId: "petg_1kg", qty: 1 },
          ],
          priceIncVat: p("tnut_m4_2020", 4) + p("petg_1kg", 0.15),
          isAddon: true,
        }
      );
    }
    if (c.sensors.tofVl53) {
      lines.push({
        id: "c-tof",
        name: "GY-VL53L0XV2 Laser ToF Afstandssensor (I2C 3,3 V)",
        spec: "32,50 kr. · Monteres på 2020-skinnen med CONV_OPT_03 til højdemåling",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "VL53L0X",
        url: COTS.vl53l0x.url,
        priceIncVat: p("vl53l0x"),
        isAddon: true,
      });
    }
    if (c.sensors.ultrasonic) {
      lines.push({
        id: "c-us",
        name: "HC-SR04P Ultralydssensor (3.3V/5V)",
        spec: "22,50 kr. · Monteres på 2020-skinnen med CONV_OPT_04 uden løse modstande",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "HC-SR04P",
        url: COTS.hcsr04p.url,
        priceIncVat: p("hcsr04p"),
        isAddon: true,
      });
    }
    if (c.w5500) {
      lines.push({
        id: "c-w5500",
        name: "W5500 SPI Ethernet LAN Modul (Modbus TCP over kabel)",
        spec: "48,75 kr. · Valgfrit kabelnetværk — udelades hvis ESP32 kører WiFi eller USB",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "W5500",
        url: COTS.w5500.url,
        priceIncVat: p("w5500"),
        isAddon: true,
      });
    }
    if (c.psu12v) {
      lines.push({
        id: "c-psu",
        name: "Strømforsyning DC 12V 2A",
        spec: "61,25 kr. · Kun nødvendig hvis du ikke bruger værkstedets 12 V / 24 V lab-forsyning",
        qty: "1 stk.",
        supplier: "bitbyg",
        searchQuery: "12V 2A strømforsyning",
        url: COTS.psu_12v_2a.url,
        priceIncVat: p("psu_12v_2a"),
        isAddon: true,
      });
    }
    if (c.plc24v) {
      lines.push({
        id: "c-plc",
        name: "4× Optocoupler PC817C (DIP-4) — 24 V→3,3 V PLC-interface",
        spec: "4 × 1,25 kr. · Boltes på CONV_09 side-interface (2× M3 @ 40 mm C-C)",
        qty: "4 stk.",
        supplier: "bitbyg",
        searchQuery: "PC817C",
        url: COTS.pc817c.url,
        priceIncVat: p("pc817c", 4),
        isAddon: true,
      });
    }
    return lines;
  }

  // IoT Smart House (Pakke 4)
  return [
    {
      id: "h-ctrl",
      name: "DOIT ESP32 30P + W5500 SPI LAN + Strømforsyning 12V 2A + LM2596S",
      spec: "67,50 + 48,75 + 61,25 + 22,50 kr. · Komplet strøm- og netværkspakke til kældermodul",
      qty: "1 sæt",
      supplier: "bitbyg",
      searchQuery: "ESP32",
      links: [
        cotsLink("esp32", "ESP32 30P"),
        cotsLink("w5500", "W5500 LAN"),
        cotsLink("psu_12v_2a", "12V 2A PSU"),
        cotsLink("lm2596s", "LM2596S"),
      ],
      priceIncVat: p("esp32") + p("w5500") + p("psu_12v_2a") + p("lm2596s"),
    },
    {
      id: "h-sens",
      name: "DHT22 Temp/Fugt + Lysføler BH1750 + GY-219 INA219 Strøm-/Effektsensor",
      spec: "33,75 + 18,75 + 31,25 kr. · Komplet BMS-sensorpakke til temperatur, lys & forbrug",
      qty: "1 sæt",
      supplier: "bitbyg",
      searchQuery: "DHT22",
      links: [
        cotsLink("dht22", "DHT22"),
        cotsLink("bh1750", "BH1750"),
        cotsLink("ina219", "INA219"),
      ],
      priceIncVat: p("dht22") + p("bh1750") + p("ina219"),
    },
    {
      id: "h-act",
      name: "3× MG90S Metal Gear Micro Servo + 2× IRF520 MOSFET + WS2812B LED Strip (1 m)",
      spec: "3 × 42,50 + 2 × 13,75 + 72,50 kr. · Dør, vindue, tagspjæld, HVAC & 6-zoners RGB-lys",
      qty: "1 sæt",
      supplier: "bitbyg",
      searchQuery: "MG90S",
      links: [
        cotsLink("mg90s", "3× MG90S"),
        cotsLink("mosfet_irf520", "2× IRF520"),
        cotsLink("ws2812b_strip", "WS2812B 1m"),
      ],
      priceIncVat: p("mg90s", 3) + p("mosfet_irf520", 2) + p("ws2812b_strip"),
    },
    {
      id: "h-mech",
      name: "3DE Basic PETG 1.75 mm (~0,9 kg) + M3 Gevindindsats (10 stk.)",
      spec: "0,9 × 169,95 + 29,95 kr. · Alle 24 OpenCASCADE-dele & messingindsatse",
      qty: "1 sæt",
      supplier: "3deksperten",
      searchQuery: "PETG",
      links: [
        cotsLink("petg_1kg", "PETG 0,9 kg"),
        cotsLink("m3_inserts_10", "M3 Indsatse"),
      ],
      cartItems: [
        { cotsId: "petg_1kg", qty: 1 },
        { cotsId: "m3_inserts_10", qty: 1 },
      ],
      priceIncVat: p("petg_1kg", 0.9) + p("m3_inserts_10"),
    },
  ];
}
