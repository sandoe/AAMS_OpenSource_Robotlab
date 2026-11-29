export type PrinterId = "bambu_orca" | "prusa" | "creality_generic";
export type PriceMode = "student" | "lab";
export type MachineId = "dof6" | "conveyor" | "delta" | "house";

export const REPO = "https://github.com/sandoe/AAMS_OpenSource_Robotlab";
export const RAW = "https://raw.githubusercontent.com/sandoe/AAMS_OpenSource_Robotlab/main";
export const BLOB = `${REPO}/blob/main`;

export interface ConfigState {
  dof6: {
    mimic: boolean;
    plc24v: boolean;
  };
  conveyor: {
    length: "300" | "450" | "600";
    plc24v: boolean;
  };
  delta: {
    mount: "alu2020" | "overhead";
    tool: "gripper" | "suction";
    vacuumSrc: "ejector24v" | "pump5v";
    plc24v: boolean;
  };
  house: {
    w5500: boolean;
  };
}

export const INITIAL_CONFIG: ConfigState = {
  dof6: { mimic: true, plc24v: false },
  conveyor: { length: "300", plc24v: false },
  delta: { mount: "alu2020", tool: "gripper", vacuumSrc: "ejector24v", plc24v: false },
  house: { w5500: true },
};

export interface DownloadItem {
  label: string;
  sublabel?: string;
  url: string;
  kind: "plate" | "addon" | "doc";
  download?: boolean;
}

export interface GalleryImage {
  label: string;
  src: string;
}

export interface MachineSpec {
  id: MachineId;
  badge: string;
  shortName: string;
  title: string;
  tagline: string;
  accent: string;
  specs: { label: string; value: string }[];
  gallery: GalleryImage[];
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
      "Lynhurtig Pick & Place med modulært værktøjsinterface (parallelgriber eller sugekop) og valgfrit loft-/bjælkeophæng helt uden alu-profiler.",
    accent: "from-sky-500 to-cyan-400",
    specs: [
      { label: "Arbejdshøjde", value: "Z = 350 mm" },
      { label: "Søjlevinkler", value: "60° · 180° · 300°" },
      { label: "Værktøjsflange", value: "32 × 18 mm (4× M3)" },
      { label: "Netværk", value: "W5500 + USB" },
    ],
    gallery: [
      { label: "Samlet Robot", src: `${RAW}/machines/03_delta_robot/05_assembly_guide/images/delta_assembled_hero.png` },
      { label: "Alle Printdele", src: `${RAW}/machines/03_delta_robot/05_assembly_guide/images/delta_all_stls_knolling.png` },
      { label: "Effektor & Griber", src: `${RAW}/machines/03_delta_robot/05_assembly_guide/images/macro_delta_3_effector_gripper_sg90.png` },
      { label: "Topplade & 625ZZ", src: `${RAW}/machines/03_delta_robot/05_assembly_guide/images/macro_delta_1_top_servo_625zz.png` },
    ],
    guideUrl: `${BLOB}/machines/03_delta_robot/05_assembly_guide/samleguide.pdf`,
    drawingsUrl: `${BLOB}/machines/03_delta_robot/03_cad_and_drawings/2d_pdf/AAMS_Delta_Robot_Tegningssaet_Komplet.pdf`,
    drawingsLabel: "2D A3 Tegninger (18 ark)",
  },
  {
    id: "dof6",
    badge: "Pakke 1 · Max-Strength + Teach & Play",
    shortName: "6-DOF Robot",
    title: "6-DOF Industrirobotarm",
    tagline:
      "Lukket torsionsboks i skulderen, massiv PETG-overarm, kalibreringshakker på F1 og indbygget AR4/UR-style Teach & Play simulator.",
    accent: "from-indigo-500 to-sky-400",
    specs: [
      { label: "Frihedsgrader", value: "6 Akser + Griber" },
      { label: "Printdele", value: "27 STEP / STL" },
      { label: "Teach & Play", value: "Indbygget Web-UI" },
      { label: "PLC-interface", value: "MB1 24 V Side-Port" },
    ],
    gallery: [
      { label: "Samlet 6-DOF", src: `${RAW}/machines/01_6dof_robot/05_assembly_guide/images/authentic_robot_assembled_hero.png` },
      { label: "Alle 27 STL-dele", src: `${RAW}/machines/01_6dof_robot/05_assembly_guide/images/aams_pakke1_all_27_stls_knolling.png` },
      { label: "Elektronik & Master", src: `${RAW}/machines/01_6dof_robot/05_assembly_guide/images/aams_pakke1_electronics_and_master_arm_macro.png` },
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
      "360° split-clamp drivhjul, fjederbelastet strammer, lydløs TMC2209 1-wire UART med StallGuard4 og fuld Modbus TCP over W5500 Ethernet.",
    accent: "from-emerald-500 to-teal-400",
    specs: [
      { label: "Længde", value: "300 / 450 / 600 mm" },
      { label: "Driver", value: "TMC2209 UART" },
      { label: "Sensorer", value: "IR + FC-03 Encoder" },
      { label: "Protokol", value: "Modbus TCP / USB" },
    ],
    gallery: [
      { label: "Samlet Bånd", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_assembled_hero.png` },
      { label: "300 / 450 / 600 mm", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_300_450_600_versions_showcase.png` },
      { label: "Alle Printdele", src: `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_all_stls_knolling.png` },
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
    gallery: [
      { label: "Samlet Modelhus", src: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/house_assembled_hero.png` },
      { label: "Fotorealistisk", src: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/house_photoreal_hero.png` },
      { label: "Sensor-atlas", src: `${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/comp_atlas_sensors.png` },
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
  downloads: DownloadItem[];
  firmware: string;
} {
  if (id === "delta") {
    const c = config.delta;
    const baseEx = priceMode === "student" ? 174.4 : 419.2;
    const mountDelta = c.mount === "overhead" ? -56.0 : 0;
    const toolDelta = c.tool === "suction" ? (c.vacuumSrc === "ejector24v" ? 20.0 : 48.0) : 0;
    const plcDelta = c.plc24v ? 44.0 : 0;
    const priceExVat = Math.max(80, baseEx + mountDelta + toolDelta + plcDelta);

    const summaryTags = [
      c.mount === "overhead" ? "Loft/Bjælke (0 alu)" : "3× 2020 Alu (350 mm)",
      c.tool === "suction"
        ? `Sugekop (${c.vacuumSrc === "ejector24v" ? "24 V Ejektor" : "5 V Pumpe"})`
        : "SG90 Parallelgriber",
      c.plc24v ? "24 V PLC (PC817) + W5500" : "W5500 Ethernet / USB",
    ];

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
          sublabel: "Printes liggende på siden · 65 mm frihøjde",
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
        sublabel: "Boltes på DELTA_06 (32×18 mm M3)",
        url: `${RAW}/machines/03_delta_robot/02_print_files/stl/optional_addons/DELTA_12_Suction_Cup_Tool_Adapter.stl`,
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

    const firmware = [
      `// AAMS Pakke 3: Delta Robot — Autogenereret Konfiguration`,
      `#define Z_TOP_MM          ${c.mount === "overhead" ? "350.0f  // Mål faktisk afstand til bord ved loftophæng!" : "350.0f  // Standard 350 mm 2020 V-Slot søjler"}`,
      `#define Z_TCP_OFF         ${c.tool === "suction" ? "28.0f   // DELTA_12 Sugekop-adapter + 10 mm bælg" : "38.0f   // Standard DELTA_07/08 SG90 Parallelgriber"}`,
      `#define TOOL_MODE_SUCTION ${c.tool === "suction" ? 1 : 0}`,
      `#define ENABLE_W5500_LAN  1       // Ethernet / Modbus TCP altid tilgængelig`,
      `#define ENABLE_24V_PLC_IO ${c.plc24v ? 1 : 0}       // ${c.plc24v ? "PC817 24V->3.3V optokobler på DELTA_10" : "Kører uden PLC over USB / Ethernet"}`,
    ].join("\n");

    return { priceExVat, priceIncVat: priceExVat * 1.25, summaryTags, downloads, firmware };
  }

  if (id === "dof6") {
    const c = config.dof6;
    const baseEx = priceMode === "student" ? 182.4 : 683.2;
    const priceExVat = baseEx + (c.plc24v ? 44.0 : 0);
    const summaryTags = [
      c.mimic ? "Inkl. 4-DOF Mimic Master" : "Uden Mimic Master",
      c.plc24v ? "24 V PLC (PC817 på MB1)" : "USB / Teach & Play",
    ];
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
    const firmware = [
      `// AAMS Pakke 1: 6-DOF Industrirobot`,
      `#define ENABLE_MIMIC_MASTER ${c.mimic ? 1 : 0}`,
      `#define ENABLE_TEACH_PLAY   1`,
      `#define ENABLE_24V_PLC_IO   ${c.plc24v ? 1 : 0}  // ${c.plc24v ? "PC817 24V optokobler på MB1 side-interface" : "Standard USB / Web-simulator"}`,
    ].join("\n");
    return { priceExVat, priceIncVat: priceExVat * 1.25, summaryTags, downloads, firmware };
  }

  if (id === "conveyor") {
    const c = config.conveyor;
    const baseEx = priceMode === "student" ? 136.0 : 329.6;
    const lenAdd = c.length === "300" ? 0 : c.length === "450" ? 32.0 : 64.0;
    const priceExVat = baseEx + lenAdd + (c.plc24v ? 44.0 : 0);
    const summaryTags = [
      `${c.length} mm længde`,
      "TMC2209 UART + W5500",
      c.plc24v ? "24 V PLC (PC817 på CONV_09)" : "Ethernet / USB uden PLC",
    ];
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
    const firmware = [
      `// AAMS Pakke 2: Modulært Transportbånd Rev K2`,
      `#define CONVEYOR_LENGTH_MM  ${c.length}`,
      `#define TMC2209_UART_NATIVE 1  // 0-dep StealthChop2 + StallGuard4`,
      `#define ENABLE_W5500_MODBUS 1  // Modbus TCP til alle 3 fag`,
      `#define ENABLE_24V_PLC_IO   ${c.plc24v ? 1 : 0}`,
    ].join("\n");
    return { priceExVat, priceIncVat: priceExVat * 1.25, summaryTags, downloads, firmware };
  }

  // IoT Smart House
  const priceExVat = priceMode === "student" ? 396.0 : 672.0;
  return {
    priceExVat,
    priceIncVat: priceExVat * 1.25,
    summaryTags: ["W5500 Ethernet", "MQTT & Modbus TCP", "10 s Termisk Fail-Safe"],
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
