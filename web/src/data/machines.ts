export type PrinterId = "bambu_orca" | "prusa" | "creality_generic";
export type PriceMode = "student" | "lab";
export type MachineId = "dof6" | "conveyor" | "delta" | "scara" | "house";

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
    length: "300" | "450" | "600";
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
  house: {
    w5500: boolean;
  };
}

export const INITIAL_CONFIG: ConfigState = {
  dof6: { mimic: true, tool: "gripper", plc24v: false },
  conveyor: {
    length: "300",
    plc24v: false,
    psu12v: false,
    w5500: false,
    sensors: {
      inductiveM12: false,
      colorTcs: false,
      tofVl53: false,
      ultrasonic: false,
    },
  },
  delta: { mount: "alu2020", tool: "gripper", vacuumSrc: "ejector24v", plc24v: false },
  scara: { variant: "standard", tool: "gripper", elbowRight: true, psu12v: false, w5500: false, plc24v: false },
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
  specs: { label: string; value: string }[];
  media: MediaItem[];
  guideUrl: string;
  drawingsUrl: string;
  drawingsLabel: string;
}

export const MACHINES: MachineSpec[] = [
  {
    id: "delta",
    badge: "Pakke 3 · 350 mm Clavel Delta",
    shortName: "Delta Robot",
    title: "3-Armet Parallel Delta Pick & Place",
    tagline:
      "Lynhurtig Pick & Place med modulært værktøjsinterface (parallelgriber, sugekop, elektromagnet eller pen/plotter) og valgfrit loft-/bjælkeophæng uden alu-profiler.",
    accent: "from-sky-500 to-cyan-400",
    specs: [
      { label: "Arbejdshøjde", value: "Z = 350 mm" },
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
    badge: "Pakke 5 · 4-Akset RRPR SCARA",
    shortName: "SCARA Robot",
    title: "4-Akset SCARA Pick & Place Robot",
    tagline:
      "Hurtig horisontal RRPR Pick & Place-robot med 280 mm rækkevidde, lydløs T8×8 Z-spindel (TMC2209 StallGuard4), analytisk IK og 100 % Delta-kompatibel 32 × 18 mm værktøjsflange.",
    accent: "from-violet-500 to-fuchsia-400",
    specs: [
      { label: "Rækkevidde", value: "R = 280 mm" },
      { label: "Z-løft", value: "15–175 mm (T8)" },
      { label: "Værktøjsflange", value: "32 × 18 mm (Delta)" },
      { label: "Styring", value: "TMC2209 + PCA9685" },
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
    guideUrl: `${BLOB}/machines/05_scara_robot/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/05_scara_robot/03_cad_and_drawings/2d_pdf/AAMS_SCARA_Robot_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (12 ark)",
  },
  {
    id: "dof6",
    badge: "Pakke 1 · Max-Strength + Teach & Play",
    shortName: "6-DOF Robot",
    title: "6-DOF Industrirobotarm",
    tagline:
      "Lukket torsionsboks i skulderen, massiv PETG-overarm, kvart-omgangs bajonet-værktøjsskift (J6) og indbygget AR4/UR-style Teach & Play.",
    accent: "from-indigo-500 to-sky-400",
    specs: [
      { label: "Frihedsgrader", value: "6 Akser + J6 Bajonet" },
      { label: "Printdele", value: "27 STEP / STL" },
      { label: "Teach & Play", value: "Indbygget Web-UI" },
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
    badge: "Pakke 2 · Rev K2 TMC2209",
    shortName: "Transportbånd",
    title: "Modulært Transportbånd (300–600 mm)",
    tagline:
      "360° split-clamp drivhjul, fjederbelastet strammer, lydløs TMC2209 UART med StallGuard4, W5500 Modbus TCP og valgfrie industrielle sensor-beslag.",
    accent: "from-emerald-500 to-teal-400",
    specs: [
      { label: "Længde", value: "300 / 450 / 600 mm" },
      { label: "Driver", value: "TMC2209 UART" },
      { label: "Sensor-skinne", value: "2020 M4 Modulær" },
      { label: "Protokol", value: "Modbus TCP / USB" },
    ],
    media: [
      {
        label: "Video Showcase",
        src: "/videos/conveyor_showcase.mp4",
        type: "video",
        poster: "/renders/conveyor_base.png",
      },
      { label: "Kun 3D-print", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_all_stls_knolling.png?v=20261129v4`, type: "image" },
      { label: "Alle komponenter", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_all_components_knolling.png?v=20261129v4`, type: "image" },
    ],
    guideUrl: `${BLOB}/machines/02_modular_conveyor/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/02_modular_conveyor/03_cad_and_drawings/2d_pdf/AAMS_Conveyor_300mm_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (31 ark)",
  },
  {
    id: "house",
    badge: "Pakke 4 · BMS / SCADA / MQTT",
    shortName: "IoT Smart House",
    title: "IoT Smart House (Bygningsautomatik)",
    tagline:
      "Komplet modelhus til regulering, HVAC/varmestyring med 10 s termisk fail-safe, adgangskontrol og realtids-SCADA over W5500 Ethernet.",
    accent: "from-amber-500 to-orange-400",
    specs: [
      { label: "Controller", value: "ESP32 + W5500" },
      { label: "Printdele", value: "24 STEP / STL" },
      { label: "Sikkerhed", value: "10 s Varme-Cutoff" },
      { label: "Protokoller", value: "MQTT & Modbus TCP" },
    ],
    media: [
      {
        label: "Video Showcase",
        src: "/videos/house_showcase.mp4",
        type: "video",
        poster: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/house_assembled_hero.png`,
      },
      { label: "Samlet Modelhus", src: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/house_assembled_hero.png`, type: "image" },
      { label: "Fotorealistisk", src: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/house_photoreal_hero.png`, type: "image" },
      { label: "Sensor-atlas", src: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/comp_atlas_sensors.png`, type: "image" },
    ],
    guideUrl: `${BLOB}/machines/04_iot_smart_house/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/04_iot_smart_house/03_cad_and_drawings/2d_pdf/AAMS_IoT_Smart_House_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (25 ark)",
  },
];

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

    const downloads: DownloadItem[] = [
      {
        label: printer === "prusa" ? "Plade 1A (Topplade Del A — MK4)" : "DELTA_01 Topplade (hel)",
        url:
          printer === "prusa"
            ? `${RAW}/machines/03_delta_robot/02_print_files/${printer}/Pakke3_Plade1A_Topplade_PartA.3mf`
            : `${RAW}/machines/03_delta_robot/02_print_files/stl/DELTA_01_Top_Motor_Plate.stl`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Biceps & Underarme PETG)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/${printer}/Pakke3_Plade3_Biceps_og_Underarme_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 5 (DELTA_10/11 Styringsboks)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/${printer}/Pakke3_Plade5_Elektronikboks_og_Laag_PETG.3mf`,
        kind: "plate",
        download: true,
      },
    ];

    if (printer === "prusa") {
      downloads.splice(1, 0, {
        label: "Plade 1B (Topplade Del B — MK4)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/${printer}/Pakke3_Plade1B_Topplade_PartB.3mf`,
        kind: "plate",
        download: true,
      });
    }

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
      downloads.push({
        label: "DELTA_02 Bundplade & Sorteringsbakke",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/DELTA_02_Base_Sorting_Tray.stl`,
        kind: "plate",
        download: true,
      });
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
        label: "Plade 4 (Effektor, Griber & Jig)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/${printer}/Pakke3_Plade4_Effektor_Griber_og_Kalibreringsjig.3mf`,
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

    const downloads: DownloadItem[] = [
      {
        label: "Plade 1 (Base, Top-Cap & Z-Vogn PETG)",
        url: `${RAW}/machines/05_scara_robot/02_print_files/${printer}/Pakke5_Plade1_Base_og_Z_Vogn_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2 (Overarm L1 & Underarm L2 PETG)",
        url: `${RAW}/machines/05_scara_robot/02_print_files/${printer}/Pakke5_Plade2_Overarm_og_Underarm_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Elektronikboks & Griber PETG)",
        url: `${RAW}/machines/05_scara_robot/02_print_files/${printer}/Pakke5_Plade3_Elektronikboks_og_Griber_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 4 (Sorteringsbakke PLA+)",
        url: `${RAW}/machines/05_scara_robot/02_print_files/${printer}/Pakke5_Plade4_Sorteringsbakke_PLA.3mf`,
        kind: "plate",
        download: true,
      },
    ];

    if (isHD) {
      downloads.push({
        label: "Heavy Duty 2 kg · MGN12H Opgradering (PETG)",
        url: `${RAW}/machines/05_scara_robot/02_print_files/${printer}/Pakke5_HeavyDuty_2kg_MGN12H_Opgradering_PETG.3mf`,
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

    const downloads: DownloadItem[] = [
      {
        label: "Plade 1 (Base & MB1 Styringsboks)",
        url: `${RAW}/machines/01_6dof_robot/02_print_files/${printer}/Pakke1_Plade1_Base_og_Daeksler_PLA.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2 (Tårn & Overarm PETG)",
        url: `${RAW}/machines/01_6dof_robot/02_print_files/${printer}/Pakke1_Plade2_Taarn_Overarm_og_MB2_PETG.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Underarm & Griber)",
        url: `${RAW}/machines/01_6dof_robot/02_print_files/${printer}/Pakke1_Plade3_Underarm_Rinnegan_Haandled_og_Griber.3mf`,
        kind: "plate",
        download: true,
      },
    ];
    if (c.mimic) {
      downloads.push({
        label: "Plade 4 (4-DOF Mimic Master-arm)",
        url: `${RAW}/machines/01_6dof_robot/02_print_files/${printer}/Pakke1_Plade4_4DOF_Mimic_Master_Robot.3mf`,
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
    const baseEx = priceMode === "student" ? 136.0 : 329.6;
    const lenAdd = c.length === "300" ? 0 : c.length === "450" ? 32.0 : 64.0;
    const sensorAdd =
      (s.inductiveM12 ? 32.0 : 0) +
      (s.colorTcs ? 28.0 : 0) +
      (s.tofVl53 ? 28.0 : 0) +
      (s.ultrasonic ? 16.0 : 0);
    const priceExVat = baseEx + lenAdd + sensorAdd + (c.plc24v ? 44.0 : 0);

    const activeSensors: string[] = [];
    if (s.inductiveM12) activeSensors.push("M12 Induktiv");
    if (s.colorTcs) activeSensors.push("TCS34725 Farve");
    if (s.tofVl53) activeSensors.push("VL53L0X ToF");
    if (s.ultrasonic) activeSensors.push("HC-SR04P Ultralyd");

    const summaryTags = [
      `${c.length} mm længde`,
      activeSensors.length ? activeSensors.join(" + ") : "Standard IR + Encoder",
      c.plc24v ? "24 V PLC (PC817)" : "W5500 Ethernet / USB",
    ];

    if (s.inductiveM12) {
      tips.push("M12 induktiv (6–36 V) må ALDRIG forbindes direkte til ESP32 3,3 V — kør signalet gennem PC817 optokobler-modulet!");
    }
    if (s.colorTcs && s.tofVl53) {
      tips.push("I2C-adressekonflikt undgået: Både TCS34725 og VL53L0X bruger 0x29 som standard — firmwaren remapper VL53L0X til 0x30 via XSHUT-pinnen.");
    }
    if (s.ultrasonic) {
      tips.push("Vælg 3,3 V-kompatibel HC-SR04P / RCWL-1601, så den kobles direkte på ESP32 uden løse spændingsdeler-modstande.");
    }

    const downloads: DownloadItem[] = [
      {
        label: "Plade 1 (Ramme V & Strammere)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/Pakke2_Plade1_Ramme_Venstre_Ben_og_Strammere_250x210.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 2 (Ramme H & Drivlinje)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/Pakke2_Plade2_Ramme_Hoejre_Drivlinje_og_Sliske.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 3 (Gantry & CONV_09 Boks)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/Pakke2_Plade3_Gantry_og_ElBoks.3mf`,
        kind: "plate",
        download: true,
      },
      {
        label: "Plade 4A (26× Kædeled)",
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/${printer}/Pakke2_Plade4A_26x_Kaedeled_Batch1.3mf`,
        kind: "plate",
        download: true,
      },
    ];
    if (c.length !== "300") {
      downloads.push({
        label: `Midtersektion 150 mm (${c.length === "450" ? "×1" : "×2"})`,
        url: `${RAW}/machines/02_modular_conveyor/02_print_files/stl/CONV_01M_Frame_Side_L_Mid_150mm.stl`,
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

    const fwLines = [
      `// AAMS Pakke 2: Modulært Transportbånd Rev K2`,
      `#define CONVEYOR_LENGTH_MM   ${c.length}`,
      `#define TMC2209_UART_NATIVE  1`,
      `#define ENABLE_W5500_MODBUS  1`,
      `#define ENABLE_24V_PLC_IO    ${c.plc24v ? 1 : 0}`,
      `#define SENSOR_INDUCTIVE_M12 ${s.inductiveM12 ? 1 : 0}  // Via PC817 optokobler`,
      `#define SENSOR_COLOR_TCS3472 ${s.colorTcs ? 1 : 0}  // I2C 0x29`,
      `#define SENSOR_TOF_VL53L0X   ${s.tofVl53 ? 1 : 0}  // ${s.colorTcs && s.tofVl53 ? "Remap til 0x30 via XSHUT!" : "I2C 0x29"}`,
      `#define SENSOR_ULTRASONIC    ${s.ultrasonic ? 1 : 0}  // 3.3V HC-SR04P`,
    ];

    return {
      priceExVat,
      priceIncVat: priceExVat * 1.25,
      summaryTags,
      tips,
      downloads,
      firmware: fwLines.join("\n"),
    };
  }

  // IoT Smart House
  const priceExVat = priceMode === "student" ? 396.0 : 672.0;
  return {
    priceExVat,
    priceIncVat: priceExVat * 1.25,
    summaryTags: ["W5500 Ethernet", "MQTT & Modbus TCP", "10 s Termisk Fail-Safe"],
    tips: [],
    downloads: [
      {
        label: `Alle 17 .3mf Printplader (${printer})`,
        url: `${BLOB}/machines/04_iot_smart_house/02_print_files/${printer}`,
        kind: "plate",
      },
    ],
    firmware: [
      `// AAMS Pakke 4: IoT Smart House`,
      `#define ENABLE_W5500_ETHERNET 1`,
      `#define HEATER_SENSOR_LOSS_MS 10000UL  // P0 sikkerhedsstop ved DHT22-tab`,
    ].join("\n"),
  };
}
