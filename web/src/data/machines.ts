import { buildBomLines } from "./bom";

export type PrinterId = "bambu_orca" | "prusa" | "creality_generic";
export type PriceMode = "student" | "lab";
export type MachineId = "dof6" | "conveyor" | "delta" | "scara" | "stewart" | "hexapod" | "asrs" | "house";

export const REPO = "https://github.com/sandoe/AAMS_OpenSource_Robotlab";
export const RAW = "https://raw.githubusercontent.com/sandoe/AAMS_OpenSource_Robotlab/main";
export const BLOB = `${REPO}/blob/main`;

export interface ConfigState {
  dof6: {
    mimic: boolean;
    tool: "gripper" | "suction" | "pen";
    plc24v: boolean;
  };
  conveyor: {
    variant: "v2_gt2" | "standard" | "heavy_duty";
    length: "300" | "450" | "600";
    diverter: boolean;
    plc24v: boolean;
    psu12v: boolean;
    w5500: boolean;
    sensors: {
      inductiveM12: boolean;
      colorTcs: boolean;
      tofVl53: boolean;
      ultrasonic: boolean;
    };
  };
  delta: {
    mount: "alu2020" | "overhead";
    tool: "gripper" | "suction" | "magnet" | "pen";
    vacuumSrc: "ejector24v" | "pump5v";
    plc24v: boolean;
  };
  scara: {
    variant: "standard" | "heavy_duty";
    tool: "gripper" | "suction" | "magnet" | "pen";
    elbowRight: boolean;
    psu12v: boolean;
    w5500: boolean;
    plc24v: boolean;
  };
  stewart: {
    mode: "linear_ups" | "servo_rus";
    imu: boolean;
    w5500: boolean;
  };
  asrs: {
    igusChain: boolean; // false = 3D-printet Igus E2-komp. e-chain (0 kr.), true = Ægte Igus E2 micro R18 (+140 kr.)
    w5500: boolean; // false = ESP32 WiFi, true = W5500 SPI Ethernet LAN (+35 kr.)
    tofSlotCheck: boolean; // false = lukket driftsprincip, true = VL53L0X ToF pladstjek (+45 kr.)
    psu12v: boolean; // false = lab-PSU, true = 12V/3A SELV PSU (+119 kr.)
  };
  hexapod: {
    variant: "mini" | "heavy" | "carrier" | "tank";
    underPayload: "none" | "delta" | "dof6" | "stewart";
    imu: boolean;
    frontSensor: "none" | "ultrasonic" | "tof";
    w5500: boolean;
    plc24v: boolean;
    power: "lab" | "psu5v" | "lipo2s";
  };
  house: {
    w5500: boolean;
  };
}

export const INITIAL_CONFIG: ConfigState = {
  dof6: { mimic: true, tool: "gripper", plc24v: false },
  conveyor: {
    variant: "v2_gt2",
    length: "600",
    diverter: true,
    plc24v: false,
    psu12v: false,
    w5500: true,
    sensors: {
      inductiveM12: true,
      colorTcs: true,
      tofVl53: false,
      ultrasonic: false,
    },
  },
  delta: { mount: "alu2020", tool: "gripper", vacuumSrc: "ejector24v", plc24v: false },
  scara: { variant: "standard", tool: "gripper", elbowRight: true, psu12v: false, w5500: false, plc24v: false },
  stewart: { mode: "servo_rus", imu: false, w5500: false },
  asrs: { igusChain: false, w5500: false, tofSlotCheck: false, psu12v: false },
  hexapod: { variant: "mini", underPayload: "none", imu: false, frontSensor: "none", w5500: false, plc24v: false, power: "lab" },
  house: { w5500: true },
};

export interface DownloadItem {
  label: string;
  sublabel?: string;
  url: string;
  kind: "plate" | "addon" | "doc";
  download?: boolean;
}

export interface MediaItem {
  label: string;
  src: string;
  type: "video" | "image";
  poster?: string;
}

export interface MachineSpec {
  id: MachineId;
  badge: string;
  shortName: string;
  title: string;
  tagline: string;
  accent: string;
  education: {
    courses: string[];
    difficulty: "Begynder" | "Mellem" | "Avanceret";
    buildTime: string;
    printTime: string;
    filamentKg: string;
  };
  specs: { label: string; value: string }[];
  media: MediaItem[];
  guideUrl: string;
  drawingsUrl: string;
  drawingsLabel: string;
}

export const MACHINES: MachineSpec[] = [
  {
    id: "delta",
    education: {"courses": ["Robotkinematik", "Pick & Place", "Automation"], "difficulty": "Avanceret", "buildTime": "8–12 t", "printTime": "57 t 12 m", "filamentKg": "0,86 kg"},
    badge: "Pakke 3 · 350 mm Clavel Delta · 3× DS3218",
    shortName: "Delta Robot",
    title: "3-Armet Parallel Delta Pick & Place",
    tagline:
      "28/28 styrkekriterier bestået (SF ≥ 2,22) med 3× DS3218, 225 mm POS3-underarme, 100 g nominel / 1 kg hook-variant og modulært værktøjsinterface.",
    accent: "from-sky-500 to-cyan-400",
    specs: [
      { label: "Arbejdshøjde", value: "Z = 350 mm" },
      { label: "Nyttelast", value: "100 g (1 kg hook)" },
      { label: "Print", value: "856 g PETG · 30 %" },
      { label: "Søjlevinkler", value: "60° · 180° · 300°" },
      { label: "Værktøjsflange", value: "32 × 18 mm (4× M3)" },
      { label: "Netværk", value: "W5500 + USB" },
    ],
    media: [
      {
        label: "Video Showcase",
        src: "/videos/delta_showcase.mp4",
        type: "video",
        poster: "/renders/delta_alu2020_gripper.png",
      },
      { label: "Kun 3D-print", src: `${RAW}/machines/03_delta_robot/05_assembly_guide/images/delta_all_stls_knolling.png?v=20261129v4`, type: "image" },
      { label: "Alle komponenter", src: `${RAW}/machines/03_delta_robot/05_assembly_guide/images/delta_all_components_knolling.png?v=20261129v4`, type: "image" },
    ],
    guideUrl: `${BLOB}/machines/03_delta_robot/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/03_delta_robot/03_cad_and_drawings/2d_pdf/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (18 ark)",
  },
  {
    id: "scara",
    education: {"courses": ["Robotkinematik", "PLC", "Motion control"], "difficulty": "Mellem", "buildTime": "8–12 t", "printTime": "62,7 t", "filamentKg": "0,79 kg"},
    badge: "Pakke 5 · 4-Akset RRPR SCARA",
    shortName: "SCARA Robot",
    title: "4-Akset SCARA Pick & Place Robot",
    tagline:
      "Direkte-drevet RRPR Pick & Place-robot (R = 108,7–280 mm, L1=150/L2=130 mm), T8×8 Z-spindel (300 mm, StallGuard4 fail-safe homing), 25T alu-horn & 32×18 mm værktøjsflange. SF_min = 2,84 @ 100 g.",
    accent: "from-violet-500 to-fuchsia-400",
    specs: [
      { label: "Rækkevidde", value: "108,7–280 mm" },
      { label: "Z-løft", value: "32–150 mm (118 mm slag)" },
      { label: "Styrke / Accel", value: "SF ≥ 2,84 · ≤ 1,39 m/s²" },
      { label: "Filament / Tid", value: "789 g / 62,7 t" },
    ],
    media: [
      {
        label: "Kun 3D-print",
        src: `${RAW}/machines/05_scara_robot/05_assembly_guide/images/scara_all_stls_knolling.png?v=20261130v1`,
        type: "image",
      },
      {
        label: "Alle komponenter",
        src: `${RAW}/machines/05_scara_robot/05_assembly_guide/images/scara_all_components_knolling.png?v=20261130v1`,
        type: "image",
      },
    ],
    guideUrl: "/downloads/scara/samleguide.pdf",
    drawingsUrl: "/downloads/scara/AAMS_SCARA_Robot_Tegningssaet_Komplet.pdf",
    drawingsLabel: "2D A3 Tegninger (12 ark)",
  },
  {
    id: "stewart",
    education: {"courses": ["Parallelkinematik", "Regulering", "Sensorik"], "difficulty": "Avanceret", "buildTime": "10–16 t", "printTime": "67 t 24 m", "filamentKg": "0,66 kg"},
    badge: "Pakke 7 · 6-DOF Stewart · SF_min = 2,85",
    shortName: "Stewart Hexapod",
    title: "6-DOF Stewart Platform (Industriel Hexapod)",
    tagline:
      "6-akset parallelplatform (X, Y, Z, Roll, Pitch, Yaw) med Ø50 mm centerhul, nødstop før HOME, alle 8 STL ≥ 1,65 mm, SF_min = 2,85 @ 0,5 kg og valgfri MPU6050/W5500.",
    accent: "from-cyan-500 to-blue-500",
    specs: [
      { label: "Frihedsgrader", value: "6-DOF Parallel" },
      { label: "Nyttelast", value: "0,5 kg (SF ≥ 2,85)" },
      { label: "Print (6-RUS)", value: "657 g PETG · 5 per." },
      { label: "Neutralhøjde", value: "Z = 202 mm (155 piv.)" },
    ],
    media: [
      {
        label: "Kun 3D-print",
        src: `${RAW}/machines/07_stewart_hexapod/05_assembly_guide/images/stewart_all_stls_knolling.png?v=20261130v1`,
        type: "image",
      },
      {
        label: "Alle komponenter",
        src: `${RAW}/machines/07_stewart_hexapod/05_assembly_guide/images/stewart_all_components_knolling.png?v=20261130v1`,
        type: "image",
      },
    ],
    guideUrl: `${BLOB}/machines/07_stewart_hexapod/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/07_stewart_hexapod/03_cad_and_drawings/2d_pdf/AAMS_Stewart_Hexapod_6DOF_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (9 ark)",
  },
  {
    id: "asrs",
    education: {"courses": ["PLC", "Sekvensstyring", "Logistik"], "difficulty": "Avanceret", "buildTime": "12–18 t", "printTime": "193,3 t", "filamentKg": "2,63 kg"},
    badge: "Pakke 8 · 3x3 AS/RS Rev E · 53/53 Watertight & 4-Gate PASS",
    shortName: "AS/RS Højlager",
    title: "Automatiseret 3x3 Højlager (AS/RS) med I/O-station",
    tagline:
      "Rev E (0 mm 2020-aluprofil): 100 % 3D-printet modulær 3×3 reol, hybrid Ø8 mm + LM8UU, topmonteret T8×2 (SF ≥ 1,67), lukket GT2-rem gaffelslæde og I/O-station (Z=114,2 mm). 53/53 watertight STL, 4/4 OpenCASCADE-gates PASS (51/51 forbundne, 0 interferens, 7/7 pallekontakt). Budget 1.397 kr. inkl. / 1.118 kr. ekskl. moms.",
    accent: "from-orange-500 to-amber-400",
    specs: [
      { label: "Reol / STL", value: "3×3 + I/O · 53/53 watertight" },
      { label: "Styrke / Gate", value: "SF ≥ 1,67 · 4/4 PASS" },
      { label: "Filament / Tid", value: "2.628 g / 193,3 t (41 pl.)" },
      { label: "Styring", value: "ESP32 + 3× TMC2209" },
    ],
    media: [
      {
        label: "3D Preview Rev E",
        src: "/renders/asrs_hero.png",
        type: "image",
      },
    ],
    guideUrl: "/downloads/asrs/samleguide.md",
    drawingsUrl: "/downloads/asrs/AAMS_ASRS_Warehouse_2D_Koncepttegninger_RevE.pdf",
    drawingsLabel: "2D Koncepttegninger Rev E",
  },
  {
    id: "hexapod",
    education: {"courses": ["Robotkinematik", "Gangarter", "Sensorik"], "difficulty": "Avanceret", "buildTime": "12–20 t", "printTime": "35–60 t", "filamentKg": "1,0–1,8 kg"},
    badge: "Pakke 6 · 4 Udgaver × 4 Under-Bug Payloads",
    shortName: "Hexapod 18-DOF",
    title: "Gående Hexapod Robot (Kompakt · Heavy · Carrier 3:1 · Tank T8)",
    tagline:
      "6-benet gående robot i 4 modulære udgaver — fra skrabet Kompakt (MG90S) og Heavy (MG996R) til Carrier 3:1 Gear (DS3218, 2–3 kg) og selvlåsende Tank T8-Spindel (6× NEMA 17 + T8×2, 10–15 kg) med Delta/6-DOF under bugen eller Stewart 6-DOF ovenpå topdækket.",
    accent: "from-rose-500 to-orange-400",
    specs: [
      { label: "Udgaver", value: "Mini · Heavy · Carrier · Tank" },
      { label: "Nyttelast", value: "0,3 → 15 kg (T8)" },
      { label: "Under-bug", value: "Delta · 6-DOF · Stewart" },
      { label: "Frihøjde", value: "Z = 330 mm (Ø264 åben)" },
    ],
    media: [
      {
        label: "Kun 3D-print",
        src: `${RAW}/machines/06_hexapod_robot/05_assembly_guide/images/hexapod_all_stls_knolling.png?v=20261130e`,
        type: "image",
      },
      {
        label: "Alle komponenter",
        src: `${RAW}/machines/06_hexapod_robot/05_assembly_guide/images/hexapod_all_components_knolling.png?v=20261130e`,
        type: "image",
      },
    ],
    guideUrl: "/downloads/hexapod/samleguide.pdf",
    drawingsUrl: "/downloads/hexapod/AAMS_Hexapod_18DOF_Tegningssaet_Komplet.pdf",
    drawingsLabel: "2D A3 Tegninger (10 ark)",
  },
  {
    id: "dof6",
    education: {"courses": ["Robotprogrammering", "Teach & Play", "PLC"], "difficulty": "Avanceret", "buildTime": "10–16 t", "printTime": "52 t 00 m", "filamentKg": "0,68 kg"},
    badge: "Pakke 1 · Max-Strength + MG92B @ 6 V",
    shortName: "6-DOF Robot",
    title: "6-DOF Industrirobotarm",
    tagline:
      "Lukket torsionsboks i skulderen, massiv PETG-overarm (alle 29 dele ≥ 1,60 mm), kvart-omgangs bajonet med M3×10 lås (J6), 3× DS3218 + 2× MG92B @ 6,0 V og Teach & Play.",
    accent: "from-indigo-500 to-sky-400",
    specs: [
      { label: "Frihedsgrader", value: "6 Akser + J6 Bajonet" },
      { label: "Nyttelast", value: "50 g (SF ≥ 1,68)" },
      { label: "Print", value: "675 g PETG · snug" },
      { label: "PLC-interface", value: "MB1 24 V Side-Port" },
    ],
    media: [
      {
        label: "Video Showcase",
        src: "/videos/dof6_showcase.mp4",
        type: "video",
        poster: "/renders/dof6_gripper.png",
      },
      { label: "Kun 3D-print", src: `${RAW}/machines/01_6dof_robot/05_assembly_guide/images/aams_pakke1_all_27_stls_knolling.png?v=20261129v4`, type: "image" },
      { label: "Alle komponenter", src: `${RAW}/machines/01_6dof_robot/05_assembly_guide/images/dof6_all_components_knolling.png?v=20261129v4`, type: "image" },
    ],
    guideUrl: `${BLOB}/machines/01_6dof_robot/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/01_6dof_robot/03_cad_and_drawings/2d_pdf/AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (7 ark)",
  },
  {
    id: "conveyor",
    education: {"courses": ["PLC", "Sensorik", "Sortering"], "difficulty": "Begynder", "buildTime": "4–6 t", "printTime": "45 t 09 m", "filamentKg": "0,96 kg"},
    badge: "Pakke 2 · v2 (500 mm V-Slot + GT2 3:1) & Rev N",
    shortName: "Transportbånd",
    title: "Modulært Transportbånd (v2 500 mm + Rev N)",
    tagline:
      "Ny v2-udgave uden oversavning: 2× usavede 500 mm 20×20 V-Slot skinner, stationære M8×130 bolte m. 608ZZ, GT2 3:1 paralleldrev i dobbelt-skinne motorhus, integreret MG996R diverter & fuldt OCCT-verificeret.",
    accent: "from-emerald-500 to-teal-400",
    specs: [
      { label: "Drivlinje", value: "v2 GT2 3:1 (SF_min 3,37)" },
      { label: "Alu & Aksler", value: "2×500 mm (0 sav) · M8×130" },
      { label: "3D-Print", value: "0-Support MK4 (956 g)" },
      { label: "Tilvalg", value: "v2 Komplett · Rev N 1:1 / HD" },
    ],
    media: [
      {
        label: "v2 Samlet + Drev Nærskud (GT2 3:1)",
        src: "/renders/conveyor_v2_assembly.png",
        type: "image",
      },
      {
        label: "v2 Eksploderet Samling (22 V2-dele)",
        src: "/renders/conveyor_v2_exploded.png",
        type: "image",
      },
      {
        label: "Video Showcase (Rev N)",
        src: "/videos/conveyor_showcase.mp4",
        type: "video",
        poster: "/renders/conveyor_base.png",
      },
      {
        label: "FEM Styrkeanalyse (Von Mises)",
        src: "/renders/conveyor_fea_von_mises.png",
        type: "image",
      },
      {
        label: "3D Samlingsvideo (Trin-for-Trin)",
        src: "/videos/conveyor_assembly.mp4",
        type: "video",
        poster: "/renders/conveyor_assembly_poster.png",
      },
      { label: "Kun 3D-print (Rev N)", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_all_stls_knolling.png?v=20261129v4`, type: "image" },
      { label: "HD & Diverter Print", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_hd_all_stls_knolling.png?v=20261201`, type: "image" },
      { label: "Alle komponenter", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_all_components_knolling.png?v=20261129v4`, type: "image" },
    ],
    guideUrl: `${BLOB}/machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (42 ark)",
  },
  {
    id: "house",
    education: {"courses": ["IoT", "MQTT", "Modbus TCP", "Regulering"], "difficulty": "Mellem", "buildTime": "8–12 t", "printTime": "166,6 t", "filamentKg": "1,63 kg"},
    badge: "Pakke 4 · BMS / SCADA / MQTT (Rev D)",
    shortName: "IoT Smart House",
    title: "IoT Smart House (Bygningsautomatik)",
    tagline:
      "Komplet 6-rums modelhus (340×180×228 mm) til regulering, HVAC med 60 % software-cap + påkrævet 60 °C termosikring, adgangskontrol og Wi-Fi MQTT/Modbus TCP (VSPI fri til valgfri W5500).",
    accent: "from-amber-500 to-orange-400",
    specs: [
      { label: "Controller", value: "ESP32 Wi-Fi (VSPI fri)" },
      { label: "Printdele", value: "24 STL · 18 plader" },
      { label: "Sikkerhed", value: "60 % Cap + 60 °C Sikring" },
      { label: "Filament / Tid", value: "1.628 g / 166,6 t" },
    ],
    media: [
      {
        label: "Video Showcase",
        src: "/videos/house_showcase.mp4",
        type: "video",
        poster: "/renders/house_hero.png",
      },
      { label: "Samlet Modelhus (Rev D)", src: "/renders/house_hero.png", type: "image" },
      { label: "Fotorealistisk", src: "/renders/house_photoreal_hero.png", type: "image" },
      { label: "Sensor-atlas", src: "/renders/house_sensors_atlas.png", type: "image" },
    ],
    guideUrl: "/downloads/house/samleguide.pdf",
    drawingsUrl: "/downloads/house/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf",
    drawingsLabel: "2D A3 Tegninger (25 ark)",
  },
];

// Single source of truth: prices are ALWAYS derived from buildBomLines() so UI and BOM agree 1:1.
export function computeMachineDetails(
  id: MachineId,
  config: ConfigState,
  printer: PrinterId,
  priceMode: PriceMode
): {
  priceExVat: number;
  priceIncVat: number;
  summaryTags: string[];
  tips: string[];
  downloads: DownloadItem[];
  firmware: string;
} {
  const raw = computeMachineDetailsRaw(id, config, printer, priceMode);
  const priceIncVat = buildBomLines(id, config, priceMode).reduce((acc, l) => acc + l.priceIncVat, 0);
  return { ...raw, priceIncVat, priceExVat: priceIncVat / 1.25 };
}

function computeMachineDetailsRaw(
  id: MachineId,
  config: ConfigState,
  printer: PrinterId,
  priceMode: PriceMode
): {
  priceExVat: number;
  priceIncVat: number;
  summaryTags: string[];
  tips: string[];
  downloads: DownloadItem[];
  firmware: string;
} {
  const tips: string[] = [];

  if (id === "delta") {
    const c = config.delta;
    const baseEx = priceMode === "student" ? 174.4 : 419.2;
    const mountDelta = c.mount === "overhead" ? -56.0 : 0;
    const toolDelta =
      c.tool === "suction"
        ? c.vacuumSrc === "ejector24v"
          ? 20.0
          : 48.0
        : c.tool === "magnet"
        ? 36.0
        : 0;
    const plcDelta = c.plc24v ? 44.0 : 0;
    const priceExVat = Math.max(80, baseEx + mountDelta + toolDelta + plcDelta);

    const toolLabel =
      c.tool === "gripper"
        ? "SG90 Parallelgriber"
        : c.tool === "suction"
        ? `Sugekop (${c.vacuumSrc === "ejector24v" ? "24 V Ejektor" : "5 V Pumpe"})`
        : c.tool === "magnet"
        ? "P20/15 Elektromagnet"
        : "Pen / Plotter";

    const summaryTags = [
      c.mount === "overhead" ? "Loft/Bjælke (0 alu)" : "3× 2020 Alu (350 mm)",
      toolLabel,
      c.plc24v ? "24 V PLC (PC817) + W5500" : "W5500 Ethernet / USB",
    ];

    if (c.mount === "overhead") {
      tips.push("Print DELTA_13 liggende på siden i PETG for maksimal lagstyrke, og mål ny Z_TOP ned til bordet.");
    }
    if (c.tool === "magnet") {
      tips.push("P20/15 elektromagnet er en induktiv last: brug et færdigt MOSFET-/relæ-modul med indbygget flyback-diode.");
    }
    if (c.tool === "pen") {
      tips.push("Brug lav Z-hastighed ved pen-plotning, eller sæt en blød filtspids / lille fjeder i pennen for jævnt tryk.");
    }

    const plateBase =
      printer === "prusa"
        ? "/downloads/delta/prusa"
        : `${RAW}/machines/03_delta_robot/02_print_files/${printer}`;
    const downloads: DownloadItem[] = [
      {
        label: "Testplade 0 (Tolerance, Indsats & Leje · 48,85 g)",
        url: `${plateBase}/Pakke3_Testplade0_Tolerance_Indsats_og_Leje.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 1A (Topplade Del A — MK4 · 93,35 g)",
        url: `${plateBase}/Pakke3_Plade1A_Topplade_PartA.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 1B (Topplade Del B — MK4, uden support · 122,14 g)",
        url: `${plateBase}/Pakke3_Plade1B_Topplade_PartB.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Biceps & Underarme · PETG 30 % · 137,50 g)",
        url: `${plateBase}/Pakke3_Plade3_Biceps_og_Underarme_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 5 (DELTA_10/11 Styringsboks · 175,31 g)",
        url: `${plateBase}/Pakke3_Plade5_Elektronikboks_og_Laag_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 7 (Kalibreringsjig · 56,45 g)",
        url: `${plateBase}/Pakke3_Plade7_Kalibreringsjig.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "2D A3 Tegningssæt Komplet (18 ark PDF)",
        url: "/downloads/delta/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf",
        kind: "doc",
        download: true,
      },
      {
        label: "Stykliste & priser (CSV, 100 % danske butikker)",
        url: "/downloads/delta/bom_priser_dkk.csv",
        kind: "doc",
        download: true,
      },
    ];

    if (c.mount === "overhead") {
      downloads.push(
        {
          label: "DELTA_13 Loft/Bjælke-beslag (×3)",
          url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_13_Overhead_Mount_Bracket_x3.stl`,
          kind: "addon",
          download: true,
        },
        {
          label: "DELTA_14 Boks-vægklips (×1)",
          url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_14_ControlBox_Wall_Clip.stl`,
          kind: "addon",
          download: true,
        }
      );
    } else {
      downloads.push(
        {
          label: "Plade 2A (Bundbakke Del A · 65,96 g)",
          url: `${plateBase}/Pakke3_Plade2A_Bundbakke_PartA.3mf`,
          kind: "plate",
          download: true,
        },
        {
          label: "Plade 2B (Bundbakke Del B · 112,24 g)",
          url: `${plateBase}/Pakke3_Plade2B_Bundbakke_PartB.3mf`,
          kind: "plate",
          download: true,
        },
        {
          label: "Plade 6 (Valgfri printede demo-søjler ≤ 50 g · 265,68 g)",
          url: `${plateBase}/Pakke3_Plade6_Valgfri_3x_Printede_Soejler.3mf`,
          kind: "addon",
          download: true,
        }
      );
    }

    if (c.tool === "suction") {
      downloads.push({
        label: "DELTA_12 Sugekop-adapter (M5 / Ø4 mm)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_12_Suction_Cup_Tool_Adapter.stl`,
        kind: "addon",
        download: true,
      });
    } else if (c.tool === "magnet") {
      downloads.push({
        label: "DELTA_15 Elektromagnet-adapter (P20/15)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_15_Electromagnet_Tool_Adapter.stl`,
        kind: "addon",
        download: true,
      });
    } else if (c.tool === "pen") {
      downloads.push({
        label: "DELTA_16 Pen / Plotter-holder (Ø10–12 mm)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_16_Pen_Plotter_Tool_Adapter.stl`,
        kind: "addon",
        download: true,
      });
    } else {
      downloads.push({
        label: "Plade 4 (Effektor & Griber · 45,51 g)",
        url: `${plateBase}/Pakke3_Plade4_Effektor_Griber_og_Kalibreringsjig.3mf`,
        kind: "plate",
        download: true,
      });
    }

    const zTcp =
      c.tool === "suction"
        ? "28.0f   // DELTA_12 Sugekop + 10 mm bælg"
        : c.tool === "magnet"
        ? "27.0f   // DELTA_15 P20/15 Elektromagnet"
        : c.tool === "pen"
        ? "45.0f   // DELTA_16 Pen-spids (kalibrér mod papir)"
        : "38.0f   // Standard DELTA_07/08 SG90 Parallelgriber";

    const firmware = [
      `// AAMS Pakke 3: Delta Robot — Autogenereret Konfiguration`,
      `#define Z_TOP_MM          ${c.mount === "overhead" ? "350.0f  // Opdatér til målt højde over bord!" : "350.0f  // Standard 350 mm 2020 V-Slot"}`,
      `#define Z_TCP_OFF         ${zTcp}`,
      `#define DELTA_TOOL_MODE   "${c.tool.toUpperCase()}"`,
      `#define ENABLE_W5500_LAN  1       // Ethernet / Modbus TCP altid aktiv`,
      `#define ENABLE_24V_PLC_IO ${c.plc24v ? 1 : 0}`,
    ].join("\n");

    return { priceExVat, priceIncVat: priceExVat * 1.25, summaryTags, tips, downloads, firmware };
  }

  if (id === "scara") {
    const c = config.scara;
    const isHD = c.variant === "heavy_duty";
    const baseEx = priceMode === "student" ? 472.0 : 796.0;
    const variantDelta = isHD ? (priceMode === "student" ? 241.6 : 340.0) : 0;
    const toolDelta =
      c.tool === "suction"
        ? priceMode === "student"
          ? 60.0
          : 76.0
        : c.tool === "magnet"
        ? priceMode === "student"
          ? 44.0
          : 55.2
        : c.tool === "pen"
        ? priceMode === "student"
          ? 12.0
          : 15.2
        : 0;
    const psuDelta = c.psu12v ? (priceMode === "student" ? 63.2 : 95.2) : 0;
    const w5500Delta = c.w5500 ? (priceMode === "student" ? 28.0 : 39.2) : 0;
    const plcDelta = c.plc24v ? (priceMode === "student" ? 28.0 : 39.2) : 0;
    const priceExVat = baseEx + variantDelta + toolDelta + psuDelta + w5500Delta + plcDelta;

    const toolLabel =
      c.tool === "gripper"
        ? isHD
          ? "MG996R Heavy Griber (SCARA_HD_07)"
          : "SG90 Parallelgriber (SCARA_07/08)"
        : c.tool === "suction"
        ? "DELTA_12 Sugekop (5 V Pumpe)"
        : c.tool === "magnet"
        ? "DELTA_15 Elektromagnet (P20/15)"
        : "DELTA_16 Pen / Plotter";

    const summaryTags = [
      isHD ? "Heavy Duty · MGN12H (1,5–2,0 kg)" : "Standard (250–500 g)",
      toolLabel,
      c.elbowRight ? "Albue-højre (IK)" : "Albue-venstre (IK)",
      c.w5500 ? "W5500 Modbus TCP" : "WiFi Web-UI / USB",
      ...(c.plc24v ? ["24 V PLC (PC817)"] : []),
    ];

    if (isHD) {
      tips.push("Heavy Duty (1,5–2,0 kg): MGN12H 300 mm stålskinnen boltes på bagsiden (-X) af 2020-søjlen, og 2× DS3218 (20 kg) servoer giver højt holdemoment i J1/J2.");
    }
    if (c.tool === "magnet") {
      tips.push("P20/15 elektromagnet er en induktiv last: tilslut altid via MOSFET-modul med indbygget flyback-diode på PCA9685 CH4.");
    }
    if (c.tool === "suction") {
      tips.push("DELTA_12 sugekop-adapteren passer 1:1 på SCARA_06's 32 × 18 mm (4× M3) værktøjsflange uden ekstra adapterplade.");
    }
    if (c.tool === "pen") {
      tips.push("SCARA's plane XY-bevægelse med T8-spindel gør DELTA_16 pen-plotteren ideel til kinematik- og IK-verificering på A4-papir.");
    }
    if (c.plc24v) {
      tips.push("PC817 4-ch 24 V→3,3 V optokobler boltes direkte på SCARA_09's +Y side-interface (2× M3 @ 40 mm C-C).");
    }
    tips.push("Direkte-drev begrænsning: MG996R's interne udgangsleje bærer hele armlasten (ukendt producent-bøjningsmoment) — hold nyttelast ≤ 100 g. MG996R-vandring kan variere ~159°–180° mellem batches; verificér ved indkøb.");

    const downloads: DownloadItem[] = [
      {
        label: "Plade 1 (Base, Top-Cap & Z-Vogn · PETG 366 g)",
        url: "/downloads/scara/prusa/Pakke5_Plade1_Base_og_Z_Vogn_PETG.3mf",
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2 (Overarm L1 & Underarm L2 · PETG 199 g)",
        url: "/downloads/scara/prusa/Pakke5_Plade2_Overarm_og_Underarm_PETG.3mf",
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Elektronikboks & Griber · PETG 135 g)",
        url: "/downloads/scara/prusa/Pakke5_Plade3_Elektronikboks_og_Griber_PETG.3mf",
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 4 (Sorteringsbakke · PLA+ 89 g)",
        url: "/downloads/scara/prusa/Pakke5_Plade4_Sorteringsbakke_PLA.3mf",
        kind: "plate",
        download: true,
      },
      {
        label: "Samleguide (PDF)",
        url: "/downloads/scara/samleguide.pdf",
        kind: "doc",
      },
      {
        label: "2D Tegningssæt (PDF)",
        url: "/downloads/scara/AAMS_SCARA_Robot_Tegningssaet_Komplet.pdf",
        kind: "doc",
      },
      {
        label: "Dansk Stykliste BOM (CSV)",
        url: "/downloads/scara/bom_priser_dkk.csv",
        kind: "doc",
      },
    ];

    if (isHD) {
      downloads.push({
        label: "Heavy Duty 2 kg · MGN12H Opgradering (PETG 543 g)",
        url: "/downloads/scara/prusa/Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf",
        kind: "addon",
        download: true,
      });
    }

    if (c.tool === "suction") {
      downloads.push({
        label: "DELTA_12 Sugekop-adapter (32×18 mm)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_12_Suction_Cup_Tool_Adapter.stl`,
        kind: "addon",
        download: true,
      });
    } else if (c.tool === "magnet") {
      downloads.push({
        label: "DELTA_15 Elektromagnet-adapter (P20/15)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_15_Electromagnet_Tool_Adapter.stl`,
        kind: "addon",
        download: true,
      });
    } else if (c.tool === "pen") {
      downloads.push({
        label: "DELTA_16 Pen / Plotter-holder (Ø10–12 mm)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_16_Pen_Plotter_Tool_Adapter.stl`,
        kind: "addon",
        download: true,
      });
    }

    downloads.push({
      label: "ESP32 Firmware (.ino)",
      url: `${BLOB}/machines/05_scara_robot/06_firmware/esp32/aams_scara_esp32_firmware.ino`,
      kind: "doc",
    });

    const firmware = [
      `// AAMS Pakke 5: 4-Akset SCARA Robot (RRPR, Rev A)`,
      `#define SCARA_L1_MM          150.0f  // Overarm (J1 -> J2)`,
      `#define SCARA_L2_MM          130.0f  // Underarm (J2 -> J4)`,
      `#define SCARA_J1_OFFSET_X    62.0f   // Søjlecenter -> J1`,
      ...(isHD ? [`#define SCARA_HEAVY_DUTY_2KG 1       // MGN12H + 2x DS3218 (1,5-2,0 kg)`] : []),
      `#define SCARA_TOOL_MODE      "${c.tool.toUpperCase()}"`,
      `#define SCARA_ELBOW_RIGHT    ${c.elbowRight ? 1 : 0}`,
      `#define ENABLE_W5500_MODBUS  ${c.w5500 ? 1 : 0}`,
      `#define ENABLE_24V_PLC_IO    ${c.plc24v ? 1 : 0}`,
    ].join("\n");

    return { priceExVat, priceIncVat: priceExVat * 1.25, summaryTags, tips, downloads, firmware };
  }

  if (id === "stewart") {
    const c = config.stewart;
    const isLinear = c.mode === "linear_ups";
    const baseInc = isLinear
      ? priceMode === "student"
        ? 1365
        : 1790
      : priceMode === "student"
      ? 815
      : 1085;
    const imuDelta = c.imu ? 0 : priceMode === "student" ? -25 : -35;
    const w5500Inc = c.w5500 ? (priceMode === "student" ? 35 : 49) : 0;
    const priceIncVat = baseInc + imuDelta + w5500Inc;
    const priceExVat = priceIncVat / 1.25;

    const summaryTags = [
      isLinear ? "6-UPS Lineær (Koncept · ej designet drev)" : "6-RUS Servo (6× MG996R · 0,5 kg)",
      "Ø 50 mm Centerhul",
      ...(c.imu ? ["MPU6050 Bølgekompensering"] : ["Uden IMU"]),
      c.w5500 ? "W5500 Modbus TCP + WiFi" : "WiFi Web-UI + USB",
    ];

    if (isLinear) {
      tips.push(
        "6-UPS PI-type er dokumenteret som koncept (STEW_05/06/07 huse/stempler/kardanled); motor/spindel-integrering er endnu ikke færdigdesignet."
      );
    } else {
      tips.push(
        "6-RUS udgaven bruger 6× MG996R servoer (L_crank = 30 mm) og 6× STEW_04 ottekantede stænger med 12× POS3 M3 kugleled (148 mm C-C). Før servo-V+ via WAGO 221 + 10 A sikring (IKKE gennem PCA9685 PCB!)."
      );
    }
    if (c.imu) {
      tips.push(
        "MPU6050 (I2C 0x68) sidder midt i STEW_01 elektronikbrønden og leverer 50 Hz roll/pitch-kompensation (-roll, -pitch) til aktiv horisont-stabilisering."
      );
    }
    if (c.w5500) {
      tips.push(
        "W5500 Ethernet-modulet eksponerer alle 6 frihedsgrader (X, Y, Z, Roll, Pitch, Yaw) på Modbus TCP port 502 (Holding Regs 40001–40010) til Siemens/WAGO PLC."
      );
    }

    const stewPlateBase =
      printer === "prusa"
        ? "/downloads/stewart/prusa"
        : `${RAW}/machines/07_stewart_hexapod/02_print_files/${printer}`;
    const downloads: DownloadItem[] = [
      {
        label: "Plade 1 (STEW_01 Base Plate · PETG · 319,29 g)",
        url: `${stewPlateBase}/Pakke7_Plade1_Base_Plate_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2a (STEW_02 Topplatform · PETG · 195,75 g)",
        url: `${stewPlateBase}/Pakke7_Plade2a_Topplatform_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2b (STEW_08 Elektronikdæksel · PETG · 53,60 g)",
        url: `${stewPlateBase}/Pakke7_Plade2b_Elektronikdaeksel_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      isLinear
        ? {
            label: "Plade 4 (6-UPS Aktuator-koncept · PETG · 343,77 g)",
            url: `${stewPlateBase}/Pakke7_Plade4_6UPS_Lineaer_Aktuatorer_PETG.3mf`,
            kind: "plate",
            download: true,
          }
        : {
            label: "Plade 3 (6-RUS Servoarme & Stænger · PETG · 88,20 g)",
            url: `${stewPlateBase}/Pakke7_Plade3_6RUS_Servoarme_og_Staenger_PETG.3mf`,
            kind: "plate",
            download: true,
          },
      {
        label: "2D A3 Tegningssæt Komplet (9 ark PDF)",
        url: "/downloads/stewart/AAMS_Stewart_Hexapod_6DOF_Tegningssaet_Komplet.pdf",
        kind: "doc",
        download: true,
      },
      {
        label: "Stykliste & priser (CSV, 100 % danske butikker)",
        url: "/downloads/stewart/bom_priser_dkk.csv",
        kind: "doc",
        download: true,
      },
      {
        label: "ESP32 Firmware (6-DOF IK + Nødstop før HOME)",
        url: `${BLOB}/machines/07_stewart_hexapod/06_firmware/esp32/aams_stewart_esp32_firmware.ino`,
        kind: "doc",
      },
    ];

    const firmware = [
      `// AAMS Pakke 7: 6-DOF Stewart Platform — Autogenereret Konfiguration`,
      `#define STEWART_MODE_LINEAR_UPS ${isLinear ? 1 : 0}   // ${isLinear ? "6-UPS Koncept (ej færdigdesignet drev)" : "6-RUS Servo (6x MG996R, 0.5 kg, SF_min=2.85)"}`,
      `#define USE_MPU6050_WAVE_COMP   ${c.imu ? 1 : 0}   // 50 Hz I2C IMU (0x68) maritim bølgekompensering`,
      `#define ENABLE_W5500_MODBUS     ${c.w5500 ? 1 : 0}   // Modbus TCP port 502 (Holding Regs 40001-40010)`,
      `#define PCA9685_ADDR            0x40 // 6x aktuatorkanaler (CH0..CH5)`,
      `#define MPU6050_ADDR            0x68 // I2C SDA=GPIO21, SCL=GPIO22`,
    ].join("\n");

    return { priceExVat, priceIncVat, summaryTags, tips, downloads, firmware };
  }

  if (id === "asrs") {
    const c = config.asrs;
    const student = priceMode === "student";
    const baseInc = 1397; // Rev E (bom_priser_dkk.csv: 1.397,14 kr. inkl. / 1.117,71 kr. ekskl. moms)
    const igusInc = c.igusChain ? 140 : 0;
    const w5500Inc = c.w5500 ? 35 : 0;
    const tofInc = c.tofSlotCheck ? (student ? 35 : 45) : 0;
    const psuInc = c.psu12v ? (student ? 79 : 119) : 0;
    const priceIncVat = baseInc + igusInc + w5500Inc + tofInc + psuInc;
    const priceExVat = priceIncVat / 1.25;

    const summaryTags = [
      "Rev E · 0 mm alu · 100 % printet reol",
      "Hybrid Ø8 mm stålstænger + LM8UU",
      "3×3 Reol (9 pladser) + I/O",
      c.w5500 ? "W5500 Modbus TCP LAN" : "ESP32 WiFi Modbus TCP",
      ...(c.tofSlotCheck ? ["VL53L0X ToF Pladstjek"] : []),
      c.psu12v ? "12 V / 3 A SELV PSU" : "Lab-PSU (12 V)",
    ];

    tips.push(
      "Sekventiel drift X → Z → Y med fysiske endestop. Homing: Y_HOME først, derefter Z_MIN og X_MIN — aldrig X/Z før gaflen er fuldt inde."
    );
    tips.push("Fysisk accepttest krævet på Z-aksen: < 1 mm nedfald ved strømsvigt med 250 g last (T8×2 selvlåsning).");
    if (c.igusChain) {
      tips.push("Ægte Igus E2 micro 045/06 (R18) kan tilvælges som opgradering til kabelføring.");
    }
    if (c.w5500) {
      tips.push("W5500 LAN giver Modbus TCP (port 502) uden WiFi-støj i klasselokalet — anbefalet ved >15 maskiner i samme lokale.");
    }
    if (c.tofSlotCheck) {
      tips.push("VL53L0X ToF på kranen tjekker at reolpladsen er tom før indføring og forhindrer kollision ved manuelt indsat palle.");
    }
    if (c.psu12v) {
      tips.push("12 V / 3 A (36 W) SELV-forsyning dækker sekventiel peak på ca. 18 W med god margin.");
    }

    const plate = (label: string, file: string): DownloadItem => ({
      label,
      url: `/downloads/asrs/prusa/${file}.3mf`,
      kind: "plate",
      download: true,
    });

    const downloads: DownloadItem[] = [
      plate("Plade 01 (Kranbund L · PETG)", "Pakke8_01_ASRS_E01_Crane_Base_L_RevE"),
      plate("Plade 02 (Kranbund R · PETG)", "Pakke8_02_ASRS_E02_Crane_Base_R_RevE"),
      plate("Plade 03 (Reolbund L · PETG)", "Pakke8_03_ASRS_E03_Rack_Base_L_RevE"),
      plate("Plade 04 (Reolbund R · PETG)", "Pakke8_04_ASRS_E04_Rack_Base_R_RevE"),
      plate("Plade 11 (I/O-Station · PETG)", "Pakke8_11_ASRS_E06_IO_Station_RevE"),
      {
        label: `Alle 41 MK4 .3mf-plader (${printer})`,
        url: `${BLOB}/machines/08_asrs_warehouse/02_print_files/${printer}`,
        kind: "plate",
      },
      {
        label: "2D Koncepttegninger Rev E (PDF)",
        url: "/downloads/asrs/AAMS_ASRS_Warehouse_2D_Koncepttegninger_RevE.pdf",
        kind: "doc",
      },
      {
        label: "Samleguide & Kalibrering (MD)",
        url: "/downloads/asrs/samleguide.md",
        kind: "doc",
      },
      {
        label: "Dansk Stykliste BOM (CSV)",
        url: "/downloads/asrs/bom_priser_dkk.csv",
        kind: "doc",
      },
    ];

    const firmware = [
      `// AAMS Pakke 8: 3x3 AS/RS Højlager (Rev E — 100% 3D-Printet Reol) — Autogenereret Konfiguration`,
      `#define ASRS_COLUMNS            3`,
      `#define ASRS_LEVELS             3`,
      `#define ASRS_SUPPLY_V           12   // SELV, 3 A sikring`,
      `#define ASRS_FORK_DRIVER_TMC2209  1    // NEMA 17 pancake + TMC2209 lukket GT2 gaffelslæde`,
      `#define ENABLE_W5500_MODBUS     ${c.w5500 ? 1 : 0}   // Modbus TCP port 502 (${c.w5500 ? "W5500 LAN" : "ESP32 WiFi"})`,
      `#define USE_VL53L0X_SLOT_CHECK  ${c.tofSlotCheck ? 1 : 0}   // ToF front-tjek af tom reolplads`,
      `#define HOMING_ORDER            "Y_HOME,Z_MIN,X_MIN"`,
    ].join("\n");

    return { priceExVat, priceIncVat, summaryTags, tips, downloads, firmware };
  }

  if (id === "hexapod") {
    const c = config.hexapod;
    const isHeavy = c.variant === "heavy";
    const isCarrier = c.variant === "carrier";
    const isTank = c.variant === "tank";
    const supportsPayload = isCarrier || isTank;

    const baseInc = isTank
      ? priceMode === "student"
        ? 2175
        : 2915
      : isCarrier
      ? priceMode === "student"
        ? 1740
        : 2310
      : isHeavy
      ? priceMode === "student"
        ? 1375
        : 1840
      : priceMode === "student"
      ? 680
      : 945;

    const payloadInc = supportsPayload
      ? c.underPayload === "delta"
        ? priceMode === "student"
          ? 385
          : 525
        : c.underPayload === "dof6"
        ? priceMode === "student"
          ? 495
          : 690
        : c.underPayload === "stewart"
        ? priceMode === "student"
          ? 595
          : 815
        : 0
      : 0;
    const imuInc = c.imu ? (priceMode === "student" ? 25 : 35) : 0;
    const w5500Inc = c.w5500 ? (priceMode === "student" ? 35 : 49) : 0;
    const plcInc = c.plc24v ? (priceMode === "student" ? 35 : 49) : 0;
    const sensorInc =
      c.frontSensor === "ultrasonic"
        ? priceMode === "student"
          ? 19
          : 29
        : c.frontSensor === "tof"
        ? priceMode === "student"
          ? 39
          : 69
        : 0;
    const powerInc =
      c.power === "psu5v"
        ? isTank
          ? priceMode === "student"
            ? 195
            : 259
          : priceMode === "student"
          ? 115
          : 150
        : c.power === "lipo2s"
        ? isTank
          ? priceMode === "student"
            ? 215
            : 289
          : priceMode === "student"
          ? 135
          : 179
        : 0;
    const priceIncVat = baseInc + payloadInc + imuInc + w5500Inc + plcInc + sensorInc + powerInc;
    const priceExVat = priceIncVat / 1.25;

    const sensorLabel =
      c.frontSensor === "ultrasonic"
        ? "HC-SR04P Ultralyd"
        : c.frontSensor === "tof"
        ? "VL53L0X Laser ToF"
        : "Uden front-sensor";

    const powerLabel = isTank
      ? c.power === "lipo2s"
        ? "6S/3S LiPo + 5 V UBEC"
        : c.power === "psu5v"
        ? "24 V / 5 A PSU + 5 V UBEC"
        : "Lab 24 V + 5 V (0 kr.)"
      : c.power === "lipo2s"
      ? "2S LiPo + 2× Step-Down"
      : c.power === "psu5v"
      ? "5 V / 10 A PSU"
      : "Lab-PSU (0 kr.)";

    const payloadTag =
      supportsPayload && c.underPayload === "delta"
        ? "+ Delta (0–35 mm Z-slag)"
        : supportsPayload && c.underPayload === "dof6"
        ? "+ 6-DOF under bugen"
        : supportsPayload && c.underPayload === "stewart"
        ? "+ Stewart 6-DOF på topdæk (Pakke 7 · aktiv stabilisering)"
        : null;

    const summaryTags = [
      isTank
        ? "Tank T8-Spindel (6× NEMA 17 + T8×2 + 6× sving-servoer · 10–15 kg)"
        : isCarrier
        ? "Carrier 3:1 Gear (18× DS3218 270° · Z=330 mm · 2–3 kg)"
        : isHeavy
        ? "Stor Heavy (18× MG996R · Ø520 mm fodcirkel / Ø211 mm chassis)"
        : "Kompakt / Skrabet (18× MG90S · Ø 320 mm)",
      ...(payloadTag ? [payloadTag] : []),
      sensorLabel,
      ...(c.imu ? ["MPU6050 6-DOF IMU"] : []),
      ...(c.w5500 ? ["W5500 Modbus TCP"] : []),
      ...(c.plc24v ? ["24 V PLC (PC817)"] : []),
      powerLabel,
    ];

    if (isTank) {
      tips.push(
        "Tank T8-Spindel bruger 6× horisontale sving-servoer (1× PCA9685) + 6× NEMA 17 på 24 V (TMC2209 UART + T8×2 vertikale spindelben, 10–15 kg selvlåsende ved 0 W holdevarme) på den åbne Ø264 mm chassisring (Z = 330 mm)."
      );
      tips.push(
        "17/17 plader passer Prusa MK4 (250×210 mm inkl. brim · 10/17 m. snug buildplate-only support). Tank total: 1.731 g PETG (7 kørsler, 128,1 t). Svingtid 6,0 s (12 s Tripod, 36 s Wave, 18 s Ripple)."
      );
    } else if (isCarrier) {
      tips.push(
        "Carrier 3:1 Gear v2 bruger 14T/42T PETG-tandhjul (m=1,5), 275 mm høje tibia-ben (Z = 330 mm frihøjde) og 18× DS3218 270° (20 kg·cm) servoer + 12× 608ZZ-lejer til 2–3 kg payload (anbefalet strømforsyning: 6 V / 15–20 A eller dual 5 V / 10 A skinner)."
      );
      tips.push(
        "17/17 plader passer Prusa MK4 (250×210 mm inkl. brim · 10/17 m. snug buildplate-only support). Carrier total: 1.276 g PETG (9 kørsler, 95,5 t)."
      );
    } else if (isHeavy) {
      tips.push(
        "Heavy-udgaven (Ø520 mm fodcirkel · Ø211 mm chassis) bruger 12× 625ZZ-kuglelejer som modhold i hofte- og lårled for nul slør ved høj vægt, og chassiset passer på en standard 220×220 mm printplade."
      );
    } else {
      tips.push(
        "Kompakt 18× MG90S (Ø 320 mm) er helt skrabet og billig som standard — bruger værkstedets 5 V lab-PSU og fordeler alle 18 servoer 9+9 på de to PCA9685-moduler (0x40 og 0x41)."
      );
    }

    if (supportsPayload) {
      if (c.underPayload === "delta") {
        tips.push(
          "Åbent Ø264 mm center: HEX_CARRIER_02 udelades, og Pakke 3 Delta-modulet (DELTA_01) ophænges i 3× 48 mm drop-standoffs (HEX_CARRIER_07 @ R=125 mm, 60°/180°/300°) — giver 0–35 mm verificeret kollisionsfri Z-vandring i cylinder R≤65 mm (0–70 mm i center, L_forearm = 225 mm)."
        );
      } else if (c.underPayload === "dof6") {
        tips.push(
          "Pakke 1 6-DOF robotarmen (MB1) boltes direkte omvendt under HEX_CARRIER_02 (4× M4 @ ±24 mm + 10× M3 MB2/MB3) med centralt Ø36 mm kabelhul."
        );
      } else if (c.underPayload === "stewart") {
        tips.push(
          "Pakke 7 6-DOF Stewart Platform (STEW_01) boltes OVENPÅ HEX_CARRIER_02 (6× M5 @ R=98,5 mm, forsænket i Ø264 mm ringen) til aktiv 6-DOF bølge- og gangstabilisering af kamera, laser eller arbejdsplatform ovenpå!"
        );
      }
    }
    if (c.imu) {
      tips.push("MPU6050 (I2C 0x68) sidder på chassiset og giver realtids pitch/roll-kompensation ved ujævnt underlag.");
    }
    if (c.w5500) {
      tips.push("W5500 SPI Ethernet-modulet eksponerer gangart, hastighed og payload-kommandoer på Modbus TCP port 502 til Siemens/WAGO PLC.");
    }
    if (c.plc24v) {
      tips.push("PC817 4-kanals 24 V→3,3 V optokobler giver galvanisk adskilt PLC-håndtryk (Start/Stop/Klar/Fejl) ved celle-integration.");
    }
    if (c.frontSensor === "ultrasonic") {
      tips.push("Brug 3,3 V-kompatibel HC-SR04P i HEX_07 front-visiret, så Echo-signalet kan kobles direkte til ESP32 uden spændingsdeler.");
    } else if (c.frontSensor === "tof") {
      tips.push("VL53L0X deler I2C-bussen med de 2× PCA9685 (0x40/0x41) og MPU6050 (0x68) uden adressekonflikt (VL53L0X = 0x29).");
    }
    if (c.power === "lipo2s") {
      tips.push(
        isTank
          ? "Ved 6S/3S LiPo-drift på Tank forsynes 6× horisontale sving-servoer (1× PCA9685) via 5 V / 5 A Step-Down UBEC + 6× NEMA 17 på 24 V (3S–6S) direkte uden ESP32-brownout."
          : "Ved 2S LiPo-drift forsynes hver PCA9685 fra sin egen 5 V / 5 A Step-Down UBEC (9 servoer pr. UBEC) for helt stabil 5 V uden ESP32-brownout."
      );
    }

    const downloads: DownloadItem[] = isTank
      ? [
          {
            label: "Chassis Plade 1A (Belly Adapter Halvdel A & 3× Delta Standoffs PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade1a_Belly_Adapter_Halvdel_A_og_3x_Standoffs_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Chassis Plade 1B (Ø320 mm Åben Chassis Arc 120° ×3 PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Chassis Plade 1C (Belly Adapter Halvdel B & 4× Splejsning PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade1c_Belly_Adapter_Halvdel_B_og_4x_Splejsning_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Tank Plade 1 (6× Vertikale Z-Tårne, EndCaps & Sliders PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Tank_Plade1_6x_ZTower_og_Sliders_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Tank Plade 2 (6× Horisontale Sving-Arme PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Tank_Plade2_6x_SwingArme_PETG.3mf`,
            kind: "plate",
            download: true,
          },
        ]
      : isCarrier
      ? [
          {
            label: "Carrier Plade 1A (Belly Adapter Halvdel A & 3× Delta Standoffs PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade1a_Belly_Adapter_Halvdel_A_og_3x_Standoffs_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Carrier Plade 1B (Ø320 mm Åben Chassis Arc 120° ×3 PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade1b_Chassis_Arc_x3_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Carrier Plade 1C (Belly Adapter Halvdel B & 4× Splejsning PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade1c_Belly_Adapter_Halvdel_B_og_4x_Splejsning_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Carrier Plade 2 (6× Gearet Coxa & 14T Tandhjul PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade2_6x_Coxa_og_14T_Tandhjul_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Carrier Plade 3 (6× Gearet Femur 42T PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade3_6x_Gearet_Femur_42T_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Carrier Plade 4 (6× Lang Tibia 275 mm PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Carrier_Plade4_6x_Lang_Tibia_PETG.3mf`,
            kind: "plate",
            download: true,
          },
        ]
      : isHeavy
      ? [
          {
            label: "Heavy Plade 1 (Chassis Bund & 6× Standoffs PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Heavy_Plade1_Chassis_Bund_og_Standoffs_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Heavy Plade 2 (Chassis Top m. 625ZZ-sæder PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Heavy_Plade2_Chassis_Top_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Heavy Plade 3A (6× Coxa & Sensorhoved PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Heavy_Plade3a_6x_Coxa_og_Hoved_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Heavy Plade 3B (6× Femur-arme PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Heavy_Plade3b_6x_Femur_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Heavy Plade 4 (6× Tibia-ben PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Heavy_Plade4_6x_Tibia_Ben_PETG.3mf`,
            kind: "plate",
            download: true,
          },
        ]
      : [
          {
            label: "Mini Plade 1 (Chassis Bund, Standoffs & Hoved PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Mini_Plade1_Chassis_og_Hoved_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Mini Plade 1B (Chassis Topplade PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Mini_Plade1b_Chassis_Top_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Mini Plade 2 (6× Coxa & 6× Femur PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Mini_Plade2_6x_Coxa_og_Femur_PETG.3mf`,
            kind: "plate",
            download: true,
          },
          {
            label: "Mini Plade 3 (6× Tibia-ben PETG)",
            url: `/downloads/hexapod/prusa/Pakke6_Mini_Plade3_6x_Tibia_Ben_PETG.3mf`,
            kind: "plate",
            download: true,
          },
        ];

    downloads.push({
      label: "ESP32 Firmware (.ino)",
      url: `${BLOB}/machines/06_hexapod_robot/06_firmware/esp32/aams_hexapod_esp32_firmware.ino`,
      kind: "doc",
    });

    const frontSensorMacro =
      c.frontSensor === "ultrasonic"
        ? "SENSOR_ULTRASONIC"
        : c.frontSensor === "tof"
        ? "SENSOR_VL53L0X"
        : "SENSOR_NONE";

    const payloadMacro = supportsPayload
      ? c.underPayload === "delta"
        ? "PAYLOAD_DELTA"
        : c.underPayload === "dof6"
        ? "PAYLOAD_DOF6"
        : c.underPayload === "stewart"
        ? "PAYLOAD_STEWART"
        : "PAYLOAD_NONE"
      : "PAYLOAD_NONE";

    const firmware = [
      `// AAMS Pakke 6: Hexapod Robot (4 Editions x 4 Payloads) — Autogenereret Konfiguration`,
      `#define HEXAPOD_TANK_T8       ${isTank ? 1 : 0}   // ${isTank ? "Tank T8-Spindel (6x NEMA 17 + TMC2209 + T8x2 + 6x sving-servoer, 10-15 kg)" : "Standard / Servo-ben"}`,
      `#define HEXAPOD_CARRIER_3TO1  ${isCarrier ? 1 : 0}   // ${isCarrier ? "Carrier 3:1 PETG Gear v2 (18x DS3218 270°, Z=330 mm, 2-3 kg)" : "Standard direkte drev"}`,
      `#define HEXAPOD_VARIANT_HEAVY ${isHeavy ? 1 : 0}   // ${isHeavy ? "Stor Heavy 18x MG996R (Ø520 mm fodcirkel / Ø211 mm chassis)" : isTank ? "Tank T8 aktiv" : isCarrier ? "Carrier 3:1 aktiv" : "Kompakt 18x MG90S (Ø 320 mm)"}`,
      `#define UNDER_PAYLOAD         ${payloadMacro}`,
      `#define USE_MPU6050           ${c.imu ? 1 : 0}   // 6-DOF I2C IMU (0x68) selv-nivellering`,
      `#define ENABLE_W5500_MODBUS   ${c.w5500 ? 1 : 0}   // Modbus TCP port 502 (Siemens/WAGO PLC)`,
      `#define ENABLE_24V_PLC_IO     ${c.plc24v ? 1 : 0}   // PC817 4-ch 24V->3.3V PLC håndtryk`,
      `#define FRONT_SENSOR          ${frontSensorMacro}`,
      `#define POWER_LIPO_2S         ${c.power === "lipo2s" ? 1 : 0}   // ${powerLabel}`,
      ...(isTank
        ? [`#define PCA9685_SWING_ADDR    0x40 // 1x PCA9685: 6x horisontale sving-servoer (CH0..CH5)`]
        : [
            `#define PCA9685_RIGHT_ADDR    0x40 // Ben 0..2`,
            `#define PCA9685_LEFT_ADDR     0x41 // Ben 3..5`,
          ]),
    ].join("\n");

    return { priceExVat, priceIncVat, summaryTags, tips, downloads, firmware };
  }

  if (id === "dof6") {
    const c = config.dof6;
    const baseEx = priceMode === "student" ? 182.4 : 683.2;
    const toolAdd = c.tool === "suction" ? 36.0 : 0;
    const priceExVat = baseEx + toolAdd + (c.plc24v ? 44.0 : 0);

    const toolName =
      c.tool === "gripper"
        ? "Servo-griber"
        : c.tool === "suction"
        ? "J6 Sugekop-værktøj"
        : "J6 Pen / TCP-kalibrator";

    const summaryTags = [
      toolName,
      c.mimic ? "4-DOF Mimic Master" : "Uden Mimic Master",
      c.plc24v ? "24 V PLC (PC817 på MB1)" : "USB / Teach & Play",
    ];

    if (c.tool === "suction") {
      tips.push("Klikker direkte ind i 6-DOF håndleddets kvart-omgangs bajonet (J6 Quick-Change) og sikres med én M3-skrue.");
    }
    if (c.tool === "pen") {
      tips.push("Perfekt til 4-punkts TCP-kalibrering og Teach & Play bane-verificering direkte på et A4-ark.");
    }

    const plateBase =
      printer === "prusa"
        ? "/downloads/dof6/prusa"
        : `${RAW}/machines/01_6dof_robot/02_print_files/${printer}`;
    const downloads: DownloadItem[] = [
      {
        label: "Testplade 0 (Tolerance, Lejer & Bajonet · 44,58 g)",
        url: `${plateBase}/Pakke1_Testplade0_Tolerance_Lejer_og_Bajonet.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 1 (Base & MB1 Styringsboks · PETG · 210,21 g)",
        url: `${plateBase}/Pakke1_Plade1_Base_og_Daeksler_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2 (Tårn & Overarm · PETG · 171,04 g)",
        url: `${plateBase}/Pakke1_Plade2_Taarn_Overarm_og_MB2_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Underarm & Griber · PETG · 194,96 g)",
        url: `${plateBase}/Pakke1_Plade3_Underarm_Rinnegan_Haandled_og_Griber.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "2D A3 Tegningssæt Komplet (7 ark PDF)",
        url: "/downloads/dof6/AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf",
        kind: "doc",
        download: true,
      },
      {
        label: "Stykliste & priser (CSV, 100 % danske butikker)",
        url: "/downloads/dof6/bom_priser_dkk.csv",
        kind: "doc",
        download: true,
      },
    ];
    if (c.mimic) {
      downloads.push({
        label: "Plade 4 (4-DOF Mimic Master-arm · PETG · 53,90 g)",
        url: `${plateBase}/Pakke1_Plade4_4DOF_Mimic_Master_Robot.3mf`,
        kind: "addon",
        download: true,
      });
    }
    if (c.tool === "suction") {
      downloads.push({
        label: "DOF6_OPT_01 J6 Sugekop-værktøj",
        url: `${RAW}/machines/01_6dof_robot/02_print_files/stl/optional_addons/DOF6_OPT_01_Suction_Cup_Tool.stl`,
        kind: "addon",
        download: true,
      });
    } else if (c.tool === "pen") {
      downloads.push({
        label: "DOF6_OPT_02 J6 Pen / TCP-kalibrator",
        url: `${RAW}/machines/01_6dof_robot/02_print_files/stl/optional_addons/DOF6_OPT_02_Pen_Calibration_Tool.stl`,
        kind: "addon",
        download: true,
      });
    }

    const firmware = [
      `// AAMS Pakke 1: 6-DOF Industrirobot`,
      `#define DOF6_TOOL_MODE      "${c.tool.toUpperCase()}"`,
      `#define ENABLE_MIMIC_MASTER ${c.mimic ? 1 : 0}`,
      `#define ENABLE_TEACH_PLAY   1`,
      `#define ENABLE_24V_PLC_IO   ${c.plc24v ? 1 : 0}`,
    ].join("\n");
    return { priceExVat, priceIncVat: priceExVat * 1.25, summaryTags, tips, downloads, firmware };
  }

  if (id === "conveyor") {
    const c = config.conveyor;
    const s = c.sensors;
    const isV2 = c.variant === "v2_gt2";
    const isHD = c.variant === "heavy_duty";
    const sMode = priceMode === "student";

    if (isV2) {
      // BOM v2 (100% danske butikker, ekskl. PETG): dynamisk via buildBomLines() (fuld pakke = 960 kr. WiFi / 1.009 kr. W5500 LAN i lab-pris).
      const priceIncVat = 960 + (c.w5500 ? 49 : 0) + (c.psu12v ? 119 : 0) + (c.plc24v ? 59 : 0);
      const priceExVat = priceIncVat / 1.25;
      const summaryTags = [
        "v2 · GT2 3:1 + ISO 13857 Skjold",
        "2× 500 mm 20×20 V-Slot (0 savning)",
        "2× M8×130 + 4× 608ZZ",
        c.diverter ? "MG996R Diverter" : "Uden diverter",
        c.sensors.inductiveM12 && c.sensors.colorTcs
          ? "M12 + TCS34725"
          : c.sensors.inductiveM12
            ? "M12 Metalsensor"
            : c.sensors.colorTcs
              ? "TCS34725 Farvesensor"
              : "StallGuard4 basis",
        c.w5500 ? "ESP32 + W5500 LAN + TMC2209" : "ESP32 WiFi + TMC2209",
      ];
      const v2Tips: string[] = [
        "v2 erstatter 5×8 mm kobling, Ø8 mm afskårne akselstænger, DIN 705 stopringe, FC-03 og savning af 20×20-profiler med 2× usavede 500 mm profiler, gennemgående M8×130 bolte og GT2-210 remtræk (3,00 : 1).",
        "Sikkerhed (ISO 13857): Fuldhøjde GT2-remskjold (V2_07) dækker begge remstrenge og 60T-klemstedet op til Y=-25,4 mm. Det ventilerede NEMA 17-motorskjold (V2_17) har 3,6 mm finger-sikre køleslidser og 2× M4×10 på ydersiden af skinnerne; TMC2209 StallGuard4 giver sensorløst blokeringsstop.",
        "NEMA 17 sidder i dobbelt-skinne motorhuset V2_06 spændt under begge 20×20-skinner (X=2, Z=28,28) med ±2,0 mm lodret remstrammer-slids. Brug separat 6,0 V / 3 A LM2596S buck til MG996R diverteren med fælles GND.",
        "LJ12A3-4-Z/BX M12 NPN sensor (X=222) og TCS34725 RGB (X=198) monteres direkte i V2_11 sensorportal; V2_14 sideskakt sidder på -Y skinner ved X=322..409 mm (indløb X≈347).",
      ];
      const plateNames = [
        ["Plade 1 · Stel, Drevblokke & Beslag", "Plate_01_Frame_And_Mounts.3mf", "Plate_01_Frame_And_Mounts.bgcode"],
        ["Plade 2 · Ventileret Motorskjold, Remskjold & Strammere", "Plate_02_Frame_And_Mounts_Del2.3mf", "Plate_02_Frame_And_Mounts_Del2.bgcode"],
        ["Plade 3 · Drev- & Strammertandhjul (60T GT2)", "Plate_03_Drive_Sprockets_GT2.3mf", "Plate_03_Drive_Sprockets_GT2.bgcode"],
        ["Plade 4 · 6× Ø3 mm Tandhjulsstifter (3 mm Brim)", "Plate_04_Sprocket_Pins_Brim.3mf", "Plate_04_Sprocket_Pins_Brim.bgcode"],
        ["Plade 5 · 2× Glidebund Halvdel (V2_08)", "Plate_05_Glide_Deck.3mf", "Plate_05_Glide_Deck.bgcode"],
        ["Plade 6 · Elektronikboks, Låg & Diverterarm", "Plate_06_Electronics_Sensors_Diverter.3mf", "Plate_06_Electronics_Sensors_Diverter.bgcode"],
        ["Plade 7 · Sensorportal, MG996R Beslag & Skakt", "Plate_07_Electronics_Sensors_Diverter_Del2.3mf", "Plate_07_Electronics_Sensors_Diverter_Del2.bgcode"],
        ["Plade 8 · 26× Kædeled Batch 1", "Plate_08_Chain_Links_x26_Batch1.3mf", "Plate_08_Chain_Links_x26_Batch1.bgcode"],
        ["Plade 9 · 26× Kædeled Batch 2", "Plate_09_Chain_Links_x26_Batch2.3mf", "Plate_09_Chain_Links_x26_Batch2.bgcode"],
        ["Plade 10 · 26× Kædeled Batch 3 (76 + 2 reserve)", "Plate_10_Chain_Links_x26_Batch3.3mf", "Plate_10_Chain_Links_x26_Batch3.bgcode"],
      ];
      const v2Downloads: DownloadItem[] = [
        ...plateNames.map(([label, mf]) => ({
          label,
          url: `/downloads/conveyor_v2/${printer}/${mf}`,
          kind: "plate" as const,
          download: true,
        })),
        ...(printer === "prusa"
          ? plateNames.map(([label, , bg]) => ({
              label: `${label} (Prusa .bgcode)`,
              url: `/downloads/conveyor_v2/prusa/bgcode/${bg}`,
              kind: "plate" as const,
              download: true,
            }))
          : []),
        {
          label: "2D Arbejdstegninger v2 Komplett (23 ark A3 PDF)",
          url: `/downloads/conveyor_v2/AAMS_Pakke2_v2_Tekniske_Tegninger.pdf`,
          kind: "doc",
        },
        {
          label: "Styrkeberegning v2 (43/43 kontroller, SF_min = 3,37)",
          url: `/downloads/conveyor_v2/styrkeberegning_v2.md`,
          kind: "doc",
        },
        {
          label: "Stykliste v2 (100% Danske butikker · MD & CSV)",
          url: `/downloads/conveyor_v2/stykliste_v2.md`,
          kind: "doc",
        },
        {
          label: "BOM Prisoversigt CSV (bom_v2_dkk.csv)",
          url: `/downloads/conveyor_v2/bom_v2_dkk.csv`,
          kind: "doc",
          download: true,
        },
      ];
      const v2Fw = [
        `// AAMS Pakke 2 v2 — 500 mm 20x20 V-Slot + GT2 3:1 (C=480 mm, 76 led)`,
        `#define CONVEYOR_V2_GT2_3TO1     1      // GT2 20T -> 60T (i = 3.00:1, C_GT2 = 63.75 mm)`,
        `#define CONVEYOR_C_DIST_MM       480.0f // 32 x 15.0 mm = 480.0 mm`,
        `#define GEAR_RATIO               3.0f`,
        `#define TMC2209_UART_NATIVE      1      // StealthChop2 + StallGuard4 (ingen FC-03)`,
        `#define PIN_INDUCTIVE_M12        35     // LJ12A3-4-Z/BX @ X=222 (10k + BAT85!)`,
        `#define TCS34725_I2C_ADDR        0x29   // @ X=198 i V2_11`,
        `#define PIN_DIVERTER_SERVO       13     // MG996R @ +Y X=322 (0..-65 deg mod -Y sliske X=347)`,
        `#define ENABLE_W5500_LAN         ${c.w5500 ? 1 : 0}`,
        `#define ENABLE_24V_PLC_IO        ${c.plc24v ? 1 : 0}`,
      ].join("\n");
      return { priceExVat, priceIncVat, summaryTags, tips: v2Tips, downloads: v2Downloads, firmware: v2Fw };
    }

    const baseInc = sMode ? 412 : 759;
    const lenInc = c.length === "300" ? 0 : c.length === "450" ? (sMode ? 32.5 : 55) : (sMode ? 65 : 110);
    const hdInc = isHD ? (sMode ? 145 : 218) : 0;
    const diverterInc = c.diverter ? (sMode ? 109 : 165) : 0;
    // LJ12A3-4-Z/BX M12 + TCS34725 RGB + FC-03 indgår allerede i 300 mm basis-kittet (412 / 759 kr. inkl. moms);
    // kun reelle tilkøbssensorer (VL53L0X ToF & HC-SR04P Ultralyd) lægges til prisen (OPT_01/02 er 0 kr. beslag-downloads):
    const sensorInc =
      (s.tofVl53 ? (sMode ? 39 : 49) : 0) +
      (s.ultrasonic ? (sMode ? 19 : 29) : 0);
    const elecInc =
      (c.w5500 ? (sMode ? 39 : 49) : 0) +
      (c.psu12v ? (sMode ? 95 : 139) : 0) +
      (c.plc24v ? (sMode ? 39 : 59) : 0);
    const priceIncVat = baseInc + lenInc + hdInc + diverterInc + sensorInc + elecInc;
    const priceExVat = priceIncVat / 1.25;

    const extraSensorTags: string[] = [];
    if (s.tofVl53) extraSensorTags.push("VL53L0X ToF");
    if (s.ultrasonic) extraSensorTags.push("HC-SR04P Ultralyd");
    if (s.inductiveM12) extraSensorTags.push("OPT_01 Beslag");
    if (s.colorTcs) extraSensorTags.push("OPT_02 Beslag");

    const summaryTags = [
      isHD ? "Heavy Duty 3:1 Gear (3–5 kg)" : "Standard Rev L1 (Direkte 1:1 · 1 kg)",
      `${c.length} mm længde`,
      ...(c.diverter ? ["MG996R Sorterings-Diverter"] : []),
      extraSensorTags.length ? `M12 + TCS34725 + ${extraSensorTags.join(" + ")}` : "M12 + TCS34725 + Encoder (Basis)",
      c.plc24v ? "24 V PLC (PC817)" : c.w5500 ? "W5500 VSPI LAN (v1.1)" : "USB-C 921600 baud",
    ];

    if (isHD) {
      tips.push(
        "Heavy Duty 17T:51T lukket 3:1 gearkasse (Modul 1,25 PETG i CONV_HD_01 + CONV_HD_06_Gearbox_Cover m. inspektionsvindue, 4× M3×16 lukkeskruer, 5× 608ZZ dobbelt-lejret Ø8×125 mm drivaksel m. 0,5 mm D-flade) tredobler drejningsmomentet til 3–5 kg nyttelast med 0 fritliggende tandhjul og Ø3 mm kædeled over den fulde CONV_HD_05 glidebund."
      );
    }
    if (c.diverter) {
      tips.push(
        "MG996R Sorterings-Diverter (CONV_OPT_05) monteres på 2020-skinnen nedstrøms sensor-gantryet (X = 175 mm) med 25T aluminium-skivehorn og sidesliske — skubber automatisk metal- eller farvesorterede emner af båndet."
      );
    }
    if (s.inductiveM12) {
      tips.push(
        "M12 induktiv NPN (LJ12A3-4-Z/BX, 12–24 V, inkl. i CONV_07 basis-kit) må ALDRIG forbindes ubeskyttet til ESP32 GPIO 35 (max 3,6 V) — brug 10 kΩ pull-up til 3,3 V + BAT85/1N5819 Schottky-spærrediode (eller PC817 optokobler)!"
      );
    }
    if (s.tofVl53) {
      tips.push(
        "OBS på I2C-adresse (0x29): Både basis-kittets TCS34725 og tilvalget VL53L0X bruger 0x29 som standard. V1.0 basis-firmwaren initialiserer kun TCS34725 — i en v1.1 udvidelsessketch skal VL53L0X remappes til 0x30 via en ledig XSHUT-GPIO ved opstart!"
      );
    }
    if (s.ultrasonic) {
      tips.push("Vælg 3,3 V-kompatibel HC-SR04P / RCWL-1601, så den kobles direkte på ESP32 uden løse spændingsdeler-modstande.");
    }

    const nylonPrusa = printer === "prusa";
    const downloads: DownloadItem[] = [
      {
        label: "Testplade 0 (Tolerance, 0-Support & Akselpasning)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Testplade0_Tolerance_og_Akselslip_250x210.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Rev N Pasningstest (0-Support PETG · print før hovedpladerne)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_0Support_RevN_Pasningstest_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      ...(printer === "prusa"
        ? [
            {
              label: "Rev N Pasningstest (Prusa .bgcode · MK4/MK4S/Core One)",
              url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/bgcode/Pakke2_0Support_RevN_Pasningstest_PETG.bgcode`,
              kind: "plate" as const,
              download: true,
            },
          ]
        : []),
      {
        label: "Rammesider Venstre (0-Support · Svalehale + Laske)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_RammeSider_Venstre_0Support_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Rammesider Højre (0-Support · FC03 + Laske)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_RammeSider_Hoejre_0Support_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Split Kædehjul 3-del (0-Support · 12T Driv & Medløber)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Split_Kaedehjul_3del_0Support_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Motorhus 2-del (0-Support · Oplukkeligt Låg)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Motorhus_2del_0Support_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "0-Support Plade A (Portal, ESP32-Boks & Låg)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_0Support_PladeA_Portal_Boks_Laag_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      isHD
        ? {
            label: "0-Support Plade B (Sliske, Ben, Strammer, Encoder & Tværstivere · motorfri HD)",
            url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_0Support_PladeB_Sliske_Ben_Strammer_Encoder_PETG.3mf`,
            kind: "plate" as const,
            download: true,
          }
        : {
            label: "0-Support Plade B (Motor, Sliske, Ben, Strammer & Encoder · samlet Rev N)",
            url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_0Support_PladeB_Motor_Sliske_Ben_Strammer_Encoder_PETG.3mf`,
            kind: "plate" as const,
            download: true,
          },
      {
        label: "2× 2020 Profiler 188 mm (PETG · Stående 0-Support)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_2x_2020_Profil_188mm_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      ...(!isHD
        ? [
            {
              label: "Plade 4A (26× Kædeled Metalstift Batch 1)",
              url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf`,
              kind: "plate" as const,
              download: true,
            },
            {
              label: "Plade 4B (20× Kædeled Metalstift Batch 2)",
              url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Plade4B_20x_Kaedeled_Batch2.3mf`,
              kind: "plate" as const,
              download: true,
            },
            {
              label: "Nylon 1,75 mm Testplade (2× Kædeled · Ingen metalstifter)",
              url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_Testplade_2x_Kaedeled_PETG.3mf`,
              kind: "addon" as const,
              download: true,
            },
            {
              label: nylonPrusa
                ? "Nylon 1,75 mm Plade 4A (31× Kædeled Batch 1 · Prusa)"
                : "Nylon 1,75 mm Plade 4A (26× Kædeled Batch 1)",
              url: nylonPrusa
                ? `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_Plade4A_31x_Kaedeled_Batch1_PETG.3mf`
                : `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_Plade4A_26x_Kaedeled_Batch1_PETG.3mf`,
              kind: "addon" as const,
              download: true,
            },
            {
              label: nylonPrusa
                ? "Nylon 1,75 mm Plade 4B (15× Kædeled Batch 2 · Prusa)"
                : "Nylon 1,75 mm Plade 4B (20× Kædeled Batch 2)",
              url: nylonPrusa
                ? `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_Plade4B_15x_Kaedeled_Batch2_PETG.3mf`
                : `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_Plade4B_20x_Kaedeled_Batch2_PETG.3mf`,
              kind: "addon" as const,
              download: true,
            },
          ]
        : []),
      {
        label: "Plade 5 (5× 2-dels Pucks · 0-Support)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Plade5_5x_Pucks_M601_Z17_2mm.3mf`,
        kind: "plate",
        download: true,
      },
    ];
    if (isHD) {
      downloads.push(
        {
          label: "HD Plade 1 (17T:51T Lukket 3:1 Gearkasse, CONV_HD_06 Dæksel & Hus PETG)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_HeavyDuty_Plade1_3to1_Gear_og_Hus_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: "HD Plade 2 (2-dels Glidebund & Tværstivere 0-Support PETG)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_HeavyDuty_Plade2_Glidebund_og_Tvaerstivere_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: "HD Plade 3A (12× HD Ø3 mm Kædeled 0-Support PETG)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_HeavyDuty_Plade3A_12x_HD_Kaedeled_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: "HD Plade 3B (12× HD Ø3 mm Kædeled 0-Support PETG)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_HeavyDuty_Plade3B_12x_HD_Kaedeled_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: "HD Plade 3C (11× HD Ø3 mm Kædeled 0-Support PETG)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_HeavyDuty_Plade3C_11x_HD_Kaedeled_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label:
            c.length === "300"
              ? "HD Plade 3D (11× HD Ø3 mm Kædeled 0-Support PETG)"
              : c.length === "450"
              ? "HD Plade 3D (11× HD led · print 3× i alt til 450 mm = 68 led)"
              : "HD Plade 3D (11× HD led · print 5× i alt til 600 mm = 90 led)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_HeavyDuty_Plade3D_11x_HD_Kaedeled_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: nylonPrusa
            ? "Nylon 1,75 mm HD Plade 3A (31× HD led Batch 1 · Prusa · Ingen metalstifter)"
            : "Nylon 1,75 mm HD Plade 3A (24× HD led Batch 1 · Ingen metalstifter)",
          url: nylonPrusa
            ? `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_HD_Plade3A_31x_HD_Kaedeled_Batch1_PETG.3mf`
            : `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_HD_Plade3A_24x_HD_Kaedeled_Batch1_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: nylonPrusa
            ? "Nylon 1,75 mm HD Plade 3B (15× HD led Batch 2 · Prusa · Ingen metalstifter)"
            : "Nylon 1,75 mm HD Plade 3B (22× HD led Batch 2 · Ingen metalstifter)",
          url: nylonPrusa
            ? `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_HD_Plade3B_15x_HD_Kaedeled_Batch2_PETG.3mf`
            : `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/nylon_175_belt/Pakke2_Nylon175_HD_Plade3B_22x_HD_Kaedeled_Batch2_PETG.3mf`,
          kind: "addon",
          download: true,
        }
      );
    }
    if (c.diverter) {
      downloads.push(
        {
          label: "Opt Plade 4A (MG996R Diverter Base & Arm 0-Support)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_Opt_Plade4A_MG996R_Diverter_Base_og_Arm_PETG.3mf`,
          kind: "addon",
          download: true,
        },
        {
          label: "Opt Plade 4B (MG996R Sidesliske 0-Support)",
          url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/heavy_duty/Pakke2_Opt_Plade4B_MG996R_Side_Exit_Chute_PETG.3mf`,
          kind: "addon",
          download: true,
        }
      );
    }
    if (c.length !== "300") {
      downloads.push({
        label: isHD
          ? `Plade 6 · 0-Support Forlængermoduler 150 mm (${c.length === "450" ? "×1 + ekstra HD Plade 3C/3D" : "×2 + ekstra HD Plade 3A/3B"})`
          : `Plade 6 · 0-Support Forlængermoduler 150 mm (${c.length === "450" ? "×1 + 1× ekstra Plade 4B" : "×2 + 2× ekstra Plade 4B"})`,
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_Plade6_450_600mm_Forlaengermoduler_PETG.3mf`,
        kind: "addon",
        download: true,
      });
    }
    if (s.inductiveM12 || s.colorTcs || s.tofVl53 || s.ultrasonic) {
      downloads.push({
        label: "0-Support Plade C (Samlet Sensorbeslag OPT01–04 PETG)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/standard/Pakke2_0Support_PladeC_Sensorbeslag_OPT01-04_PETG.3mf`,
        kind: "addon",
        download: true,
      });
    }
    if (s.inductiveM12) {
      downloads.push({
        label: "CONV_OPT_01 M12 Induktiv Beslag",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/stl/optional_addons/CONV_OPT_01_Inductive_M12_Mount.stl`,
        kind: "addon",
        download: true,
      });
    }
    if (s.colorTcs) {
      downloads.push({
        label: "CONV_OPT_02 TCS34725 Farve-Beslag",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/stl/optional_addons/CONV_OPT_02_TCS34725_Color_Sensor_Mount.stl`,
        kind: "addon",
        download: true,
      });
    }
    if (s.tofVl53) {
      downloads.push({
        label: "CONV_OPT_03 VL53L0X Laser-ToF Beslag",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/stl/optional_addons/CONV_OPT_03_VL53L0X_ToF_Laser_Mount.stl`,
        kind: "addon",
        download: true,
      });
    }
    if (s.ultrasonic) {
      downloads.push({
        label: "CONV_OPT_04 HC-SR04P Ultralyd-Beslag",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/stl/optional_addons/CONV_OPT_04_HCSR04_Ultrasonic_Mount.stl`,
        kind: "addon",
        download: true,
      });
    }

    const hdGuideItem: DownloadItem = {
      label: "Samleguide Heavy-Duty 3:1 & Diverter (PDF)",
      url: `${BLOB}/machines/02_modular_conveyor/05_assembly_guide/samleguide_heavy_duty.pdf`,
      kind: "doc",
    };
    const stdGuideItem: DownloadItem = {
      label: "Samleguide Standard 1:1 (PDF)",
      url: `${BLOB}/machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf`,
      kind: "doc",
    };
    const laserGuideItem: DownloadItem = {
      label: "Samleguide Laserskåret 6 mm Birk (PDF)",
      url: `${BLOB}/machines/02_modular_conveyor/07_laser_cut_edition/samleguide_laser_cut.pdf`,
      kind: "doc",
    };
    const assemblyVideoItem: DownloadItem = {
      label: "3D Samlingsvideo (0-Support Trin-for-Trin MP4)",
      url: `${BLOB}/machines/02_modular_conveyor/05_assembly_guide/conveyor_samling_0support.mp4`,
      kind: "doc",
    };
    downloads.push(...(isHD ? [hdGuideItem, stdGuideItem, laserGuideItem, assemblyVideoItem] : [stdGuideItem, hdGuideItem, laserGuideItem, assemblyVideoItem]));

    const fwLines = [
      `// AAMS Pakke 2: Modulært Transportbånd ${isHD ? "Heavy Duty 3:1" : "Rev L1"}`,
      `#define CONVEYOR_LENGTH_MM       ${c.length}`,
      `#define CONVEYOR_HEAVY_DUTY_3TO1 ${isHD ? 1 : 0}  // ${isHD ? "17T:51T lukket 3:1 gearkasse (m=1.25 PETG, 5x 608ZZ, 3-5 kg)" : "Direkte 1:1 drev (1 kg)"}`,
      `#define GEAR_RATIO               (CONVEYOR_HEAVY_DUTY_3TO1 ? 3.0f : 1.0f)  // Aktuel: ${isHD ? "3.0f (53.33 steps/mm)" : "1.0f (17.78 steps/mm)"}`,
      `#define USE_MG996R_DIVERTER      ${c.diverter ? 1 : 0}  // CONV_OPT_05 aktiv sorteringsarm (GPIO 13, 6V BEC)`,
      `#define TMC2209_UART_NATIVE      1`,
      ...(c.w5500 ? [`// W5500 Tilvalg: VSPI hardware klargjort på GPIO 18/19/23/5/4 (v1.1 LAN-øvelser)`] : []),
      ...(c.plc24v ? [`// 24 V PLC Tilvalg: PC817 optokobler på GPIO 32 (Jog) & GPIO 33 (NC-Stop)`] : []),
      ...(s.tofVl53 ? [`// VL53L0X Tilvalg (CONV_OPT_03, ikke aktiv i v1.0 firmware): kræver egen I2C-kode + XSHUT-remap til 0x30 pga. TCS34725 på 0x29`] : []),
      ...(s.ultrasonic ? [`// HC-SR04P Tilvalg (CONV_OPT_04, ikke aktiv i v1.0 firmware): 3,3 V kompatibel ultralydssensor`] : []),
    ];

    return {
      priceExVat,
      priceIncVat,
      summaryTags,
      tips,
      downloads,
      firmware: fwLines.join("\n"),
    };
  }

  // IoT Smart House (Rev D — single source of truth derived from bom.ts)
  const priceExVat = priceMode === "student" ? 570.4 : 872.8;
  return {
    priceExVat,
    priceIncVat: priceExVat * 1.25,
    summaryTags: ["Wi-Fi MQTT & Modbus TCP", "VSPI fri til W5500", "60 % Cap + 60 °C Sikring"],
    tips: [
      "Før ubemandet drift kræves en uafhængig 60 °C NC bimetal-termosikring (KSD9700) monteret på PETG-støtten HOUSE_12a — ikke på selve modstandslegemet (~101 °C ved 60 % duty).",
      "9 af 18 Prusa MK4-plader (Plate 00, 05, 06, 10–15) printes med snug support (kun fra byggeplade). Total slicet: 460 g PETG + 1.168 g PLA+ = 1.628 g (166,6 t).",
    ],
    downloads: [
      { label: "Plate_00 Tolerance Test (PETG, .3mf)", url: "/downloads/house/prusa/Plate_00_Tolerance_Test.3mf", kind: "plate" },
      { label: "Plate_01 Kælder Power L (PETG, .3mf)", url: "/downloads/house/prusa/Plate_01_PETG_Basement_Power_L.3mf", kind: "plate" },
      { label: "Plate_02 Kælder Logik R (PETG, .3mf)", url: "/downloads/house/prusa/Plate_02_PETG_Basement_Logic_R.3mf", kind: "plate" },
      { label: "Plate_17 CTS Frontplader (PETG, .3mf)", url: "/downloads/house/prusa/Plate_17_PETG_CTS_Fronts.3mf", kind: "plate" },
      { label: `Alle 18 .3mf Printplader (${printer})`, url: `${BLOB}/machines/04_iot_smart_house/02_print_files/${printer}`, kind: "plate" },
      { label: "Samleguide Rev D (PDF)", url: "/downloads/house/samleguide.pdf", kind: "doc" },
      { label: "2D A3 Tegningssæt — 25 ark (PDF)", url: "/downloads/house/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf", kind: "doc" },
      { label: "Termisk & Styrkeberegning (PDF)", url: "/downloads/house/styrkeberegning.pdf", kind: "doc" },
      { label: "Dansk Stykliste BOM (CSV)", url: "/downloads/house/bom_priser_dkk.csv", kind: "doc" },
    ],
    firmware: [
      `// AAMS Pakke 4: IoT Smart House (Rev D — Wi-Fi MQTT & Modbus TCP)`,
      `// VSPI (GPIO 5/18/19/23) holdes fri til valgfri W5500-udvidelse (ikke aktiv i v1)`,
      `#define HEATER_MAX_PCT        60      // PETG HOUSE_12a ≈ 50,1 °C (HDT 75 °C)`,
      `#define HEATER_SENSOR_LOSS_MS 10000UL // software-cutoff ved DHT22-tab`,
      `// PÅKRÆVET: uafhængig 60 °C NC termosikring på HOUSE_12a-støtten`,
    ].join("\n"),
  };
}
