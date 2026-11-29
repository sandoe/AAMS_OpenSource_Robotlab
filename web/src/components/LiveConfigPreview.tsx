import { AnimatePresence, motion } from "framer-motion";
import { Cpu, Radio, Ruler, Sparkles, Wrench } from "lucide-react";
import { RAW, type ConfigState, type MachineId } from "../data/machines";

const SPRING = { type: "spring" as const, stiffness: 420, damping: 30 };

interface Props {
  machineId: MachineId;
  config: ConfigState;
}

export default function LiveConfigPreview({ machineId, config }: Props) {
  if (machineId === "delta") return <DeltaLivePreview config={config.delta} />;
  if (machineId === "dof6") return <Dof6LivePreview config={config.dof6} />;
  if (machineId === "conveyor") return <ConveyorLivePreview config={config.conveyor} />;
  return <HouseLivePreview />;
}

function DeltaLivePreview({ config }: { config: ConfigState["delta"] }) {
  const toolMeta =
    config.tool === "suction"
      ? {
          title: "DELTA_12 Sugekop",
          sub: config.vacuumSrc === "ejector24v" ? "24 V Ejektor · Ø4 mm PU" : "5 V Pumpe + MOSFET",
          img: "/previews/DELTA_12_Suction_Cup_Tool_Adapter.png",
          color: "border-sky-400/60 bg-sky-950/85 text-sky-200",
          dot: "bg-sky-400",
        }
      : config.tool === "magnet"
      ? {
          title: "DELTA_15 Elektromagnet",
          sub: "P20/15 (5 V / 24 V) · Metal",
          img: "/previews/DELTA_15_Electromagnet_Tool_Adapter.png",
          color: "border-amber-400/60 bg-amber-950/85 text-amber-200",
          dot: "bg-amber-400",
        }
      : config.tool === "pen"
      ? {
          title: "DELTA_16 Pen / Plotter",
          sub: "Ø10–12 mm tusch · Kinematik",
          img: "/previews/DELTA_16_Pen_Plotter_Tool_Adapter.png",
          color: "border-violet-400/60 bg-violet-950/85 text-violet-200",
          dot: "bg-violet-400",
        }
      : null;

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-gradient-to-b from-slate-900 to-[#070b13]">
      <img
        src={`${RAW}/machines/03_delta_robot/05_assembly_guide/images/delta_assembled_hero.png`}
        alt="Delta Robot Live Preview"
        className="h-full w-full object-contain p-3 transition-all duration-300"
      />

      {/* Overhead / Ceiling Beam Visual Indicator */}
      <AnimatePresence mode="wait">
        {config.mount === "overhead" ? (
          <motion.div
            key="overhead"
            initial={{ opacity: 0, y: -16, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -12, scale: 0.9 }}
            transition={SPRING}
            className="absolute top-3 left-3 flex items-center gap-2.5 rounded-2xl border border-emerald-400/60 bg-emerald-950/85 p-2 pr-3 shadow-xl backdrop-blur-md"
          >
            <img
              src="/previews/DELTA_13_Overhead_Mount_Bracket_x3.png"
              alt="DELTA_13 Loft/Bjælke beslag"
              className="h-14 w-14 rounded-xl bg-slate-900/80 object-contain p-1"
            />
            <div className="text-left">
              <div className="flex items-center gap-1.5 text-[11px] font-bold text-emerald-300">
                <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
                Loft / Bjælke-ophæng (0 alu!)
              </div>
              <div className="text-[10px] text-emerald-100/80">
                3× DELTA_13 (65 mm frihøjde) + DELTA_14
              </div>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="alu2020"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="absolute top-3 left-3 rounded-full border border-white/15 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-slate-200 backdrop-blur-md"
          >
            Ramme: 3× 2020 Alu-profiler (350 mm)
          </motion.div>
        )}
      </AnimatePresence>

      {/* Active Tool 3D Card (Bottom Right) + Pulsing Hotspot on Effector */}
      <div className="pointer-events-none absolute left-[49%] top-[62%] -translate-x-1/2 -translate-y-1/2">
        <span
          className={`block h-4 w-4 rounded-full ring-4 ring-white/25 ${
            toolMeta ? toolMeta.dot : "bg-sky-400"
          } animate-pulse shadow-lg`}
        />
      </div>

      <AnimatePresence mode="wait">
        {toolMeta ? (
          <motion.div
            key={config.tool}
            initial={{ opacity: 0, x: 20, scale: 0.88 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: 16, scale: 0.88 }}
            transition={SPRING}
            className={`absolute right-3 bottom-3 flex items-center gap-2.5 rounded-2xl border p-2 pr-3 shadow-2xl backdrop-blur-md ${toolMeta.color}`}
          >
            <img
              src={toolMeta.img}
              alt={toolMeta.title}
              className="h-16 w-16 rounded-xl bg-slate-950/70 object-contain p-1"
            />
            <div className="text-left">
              <div className="flex items-center gap-1 text-[11px] font-extrabold">
                <Wrench className="h-3 w-3" />
                {toolMeta.title}
              </div>
              <div className="text-[10px] opacity-85">{toolMeta.sub}</div>
              <div className="mt-1 inline-block rounded bg-white/10 px-1.5 py-0.5 text-[9px] font-semibold">
                Monteres på DELTA_06 (4× M3)
              </div>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="gripper"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            className="absolute right-3 bottom-3 rounded-full border border-sky-400/40 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md"
          >
            Tool: Standard SG90 Parallelgriber
          </motion.div>
        )}
      </AnimatePresence>

      {/* 24V PLC Side Expansion Badge */}
      <AnimatePresence>
        {config.plc24v && (
          <motion.div
            initial={{ opacity: 0, x: -16, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -16, scale: 0.9 }}
            transition={SPRING}
            className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-xl border border-amber-400/60 bg-amber-950/85 px-3 py-1.5 text-[11px] font-bold text-amber-200 shadow-lg backdrop-blur-md"
          >
            <Cpu className="h-3.5 w-3.5 text-amber-400" />
            + 24 V PLC (PC817) på DELTA_10
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Dof6LivePreview({ config }: { config: ConfigState["dof6"] }) {
  const toolMeta =
    config.tool === "suction"
      ? {
          title: "DOF6_OPT_01 Sugekop",
          sub: "J6 Kvart-omgangs Bajonet",
          img: "/previews/DOF6_OPT_01_Suction_Cup_Tool.png",
          color: "border-sky-400/60 bg-sky-950/85 text-sky-200",
        }
      : config.tool === "pen"
      ? {
          title: "DOF6_OPT_02 Pen / TCP",
          sub: "J6 Bajonet · Kalibrering",
          img: "/previews/DOF6_OPT_02_Pen_Calibration_Tool.png",
          color: "border-violet-400/60 bg-violet-950/85 text-violet-200",
        }
      : null;

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-gradient-to-b from-slate-900 to-[#070b13]">
      <img
        src={`${RAW}/machines/01_6dof_robot/05_assembly_guide/images/authentic_robot_assembled_hero.png`}
        alt="6-DOF Robot Live Preview"
        className="h-full w-full object-contain p-3"
      />

      {/* Mimic Master Badge */}
      <AnimatePresence>
        {config.mimic && (
          <motion.div
            initial={{ opacity: 0, y: -12, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -12, scale: 0.9 }}
            transition={SPRING}
            className="absolute top-3 left-3 flex items-center gap-1.5 rounded-full border border-emerald-400/50 bg-emerald-950/80 px-3 py-1 text-[11px] font-bold text-emerald-200 backdrop-blur-md"
          >
            <Sparkles className="h-3 w-3 text-emerald-400" />
            Inkl. 4-DOF Mimic Master-arm (Plade 4)
          </motion.div>
        )}
      </AnimatePresence>

      {/* Wrist Tool 3D Card */}
      <AnimatePresence mode="wait">
        {toolMeta ? (
          <motion.div
            key={config.tool}
            initial={{ opacity: 0, x: 20, scale: 0.88 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: 16, scale: 0.88 }}
            transition={SPRING}
            className={`absolute top-3 right-3 flex items-center gap-2.5 rounded-2xl border p-2 pr-3 shadow-2xl backdrop-blur-md ${toolMeta.color}`}
          >
            <img
              src={toolMeta.img}
              alt={toolMeta.title}
              className="h-16 w-16 rounded-xl bg-slate-950/70 object-contain p-1"
            />
            <div>
              <div className="text-[11px] font-extrabold">{toolMeta.title}</div>
              <div className="text-[10px] opacity-85">{toolMeta.sub}</div>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="gripper"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute top-3 right-3 rounded-full border border-sky-400/40 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md"
          >
            J6 Tool: Servo-griber
          </motion.div>
        )}
      </AnimatePresence>

      {/* 24V PLC Badge */}
      <AnimatePresence>
        {config.plc24v && (
          <motion.div
            initial={{ opacity: 0, y: 12, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.9 }}
            transition={SPRING}
            className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-xl border border-amber-400/60 bg-amber-950/85 px-3 py-1.5 text-[11px] font-bold text-amber-200 shadow-lg backdrop-blur-md"
          >
            <Cpu className="h-3.5 w-3.5 text-amber-400" />
            + 24 V PLC (PC817) på MB1
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function ConveyorLivePreview({ config }: { config: ConfigState["conveyor"] }) {
  const s = config.sensors;
  const activeSensors = [
    s.inductiveM12 && {
      key: "m12",
      name: "M12 Induktiv",
      sub: "24 V Metal",
      img: "/previews/CONV_OPT_01_Inductive_M12_Mount.png",
      ring: "border-amber-400/60 bg-amber-950/85 text-amber-200",
    },
    s.colorTcs && {
      key: "tcs",
      name: "TCS34725 RGB",
      sub: "Farvesortering",
      img: "/previews/CONV_OPT_02_TCS34725_Color_Sensor_Mount.png",
      ring: "border-emerald-400/60 bg-emerald-950/85 text-emerald-200",
    },
    s.tofVl53 && {
      key: "tof",
      name: "VL53L0X ToF",
      sub: "Laser-højde",
      img: "/previews/CONV_OPT_03_VL53L0X_ToF_Laser_Mount.png",
      ring: "border-sky-400/60 bg-sky-950/85 text-sky-200",
    },
    s.ultrasonic && {
      key: "us",
      name: "HC-SR04P",
      sub: "Ultralyd 3,3 V",
      img: "/previews/CONV_OPT_04_HCSR04_Ultrasonic_Mount.png",
      ring: "border-indigo-400/60 bg-indigo-950/85 text-indigo-200",
    },
  ].filter(Boolean) as {
    key: string;
    name: string;
    sub: string;
    img: string;
    ring: string;
  }[];

  const baseImg =
    config.length === "300"
      ? `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_assembled_hero.png`
      : `${RAW}/machines/02_modular_conveyor/05_assembly_guide/images/conveyor_300_450_600_versions_showcase.png`;

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-gradient-to-b from-slate-900 to-[#070b13]">
      <AnimatePresence mode="wait">
        <motion.img
          key={baseImg}
          src={baseImg}
          alt="Modular Conveyor Live Preview"
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25 }}
          className="h-full w-full object-contain p-3"
        />
      </AnimatePresence>

      {/* Dynamic Sensor Dock Strip (Top) — Every ticked sensor pops right in! */}
      <div className="absolute top-2.5 right-2.5 left-2.5 flex flex-wrap items-start gap-2">
        <AnimatePresence>
          {activeSensors.map((sen) => (
            <motion.div
              key={sen.key}
              layout
              initial={{ opacity: 0, y: -14, scale: 0.8 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -10, scale: 0.8 }}
              transition={SPRING}
              className={`flex items-center gap-2 rounded-xl border p-1.5 pr-2.5 shadow-xl backdrop-blur-md ${sen.ring}`}
            >
              <img
                src={sen.img}
                alt={sen.name}
                className="h-11 w-11 rounded-lg bg-slate-950/75 object-contain p-0.5"
              />
              <div>
                <div className="flex items-center gap-1 text-[10px] font-extrabold leading-tight">
                  <Radio className="h-2.5 w-2.5 animate-pulse" />
                  {sen.name}
                </div>
                <div className="text-[9px] opacity-80">{sen.sub}</div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>

      {/* Animated Length Pill (Bottom Right) */}
      <motion.div
        key={config.length}
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        className="absolute right-3 bottom-3 flex items-center gap-1.5 rounded-full border border-emerald-400/50 bg-slate-950/85 px-3 py-1 text-[11px] font-bold text-emerald-300 backdrop-blur-md"
      >
        <Ruler className="h-3.5 w-3.5" />
        Længde: {config.length} mm
        {config.length !== "300" && ` (${config.length === "450" ? "+1 midter" : "+2 midter"})`}
      </motion.div>

      {/* 24V PLC Badge */}
      <AnimatePresence>
        {config.plc24v && (
          <motion.div
            initial={{ opacity: 0, x: -16, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -16, scale: 0.9 }}
            transition={SPRING}
            className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-xl border border-amber-400/60 bg-amber-950/85 px-3 py-1.5 text-[11px] font-bold text-amber-200 shadow-lg backdrop-blur-md"
          >
            <Cpu className="h-3.5 w-3.5 text-amber-400" />
            + 24 V PLC (PC817) på CONV_09
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function HouseLivePreview() {
  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-gradient-to-b from-slate-900 to-[#070b13]">
      <img
        src={`${RAW}/machines/04_iot_smart_house/05_assembly_guide/images/house_assembled_hero.png`}
        alt="IoT Smart House Live Preview"
        className="h-full w-full object-contain p-3"
      />
      <div className="absolute bottom-3 left-3 rounded-full border border-amber-400/40 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-amber-300 backdrop-blur-md">
        ESP32 + W5500 Ethernet · 10 s Termisk Fail-Safe
      </div>
    </div>
  );
}
