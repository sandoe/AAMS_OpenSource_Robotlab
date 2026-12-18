import { AnimatePresence, motion } from "framer-motion";
import { Cpu, Ruler } from "lucide-react";
import { RAW, type ConfigState, type MachineId } from "../data/machines";

const SPRING = { type: "spring" as const, stiffness: 420, damping: 32 };

interface Props {
  machineId: MachineId;
  config: ConfigState;
}

export default function LiveConfigPreview({ machineId, config }: Props) {
  if (machineId === "delta") return <DeltaLivePreview config={config.delta} />;
  if (machineId === "scara") return <ScaraLivePreview config={config.scara} />;
  if (machineId === "stewart") return <StewartLivePreview config={config.stewart} />;
  if (machineId === "asrs") return <AsrsLivePreview config={config.asrs} />;
  if (machineId === "hexapod") return <HexapodLivePreview config={config.hexapod} />;
  if (machineId === "dof6") return <Dof6LivePreview config={config.dof6} />;
  if (machineId === "conveyor") return <ConveyorLivePreview config={config.conveyor} />;
  return <HouseLivePreview />;
}

function DeltaLivePreview({ config }: { config: ConfigState["delta"] }) {
  const renderSrc = `/renders/delta_${config.mount}_${config.tool}.png`;

  const mountLabel =
    config.mount === "overhead" ? "Loft / Bjælke (0 alu)" : "3× 2020 Alu (350 mm)";
  const toolLabel =
    config.tool === "gripper"
      ? "SG90 Parallelgriber"
      : config.tool === "suction"
      ? `DELTA_12 Sugekop (${config.vacuumSrc === "ejector24v" ? "24 V Ejektor" : "5 V Pumpe"})`
      : config.tool === "magnet"
      ? "DELTA_15 Elektromagnet (P20/15)"
      : "DELTA_16 Pen / Plotter";

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt={`Delta Robot — ${mountLabel} + ${toolLabel}`}
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      {/* Clean subtle config caption pills */}
      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span className="rounded-full border border-white/15 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md">
          {mountLabel}
        </span>
        <span className="rounded-full border border-emerald-400/35 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
          {toolLabel}
        </span>
      </div>

      <AnimatePresence>
        {config.plc24v && (
          <motion.div
            initial={{ opacity: 0, x: -14, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -14, scale: 0.9 }}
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
  const renderSrc = `/renders/dof6_${config.tool}.png`;
  const toolLabel =
    config.tool === "gripper"
      ? "J6 Servo-griber"
      : config.tool === "suction"
      ? "DOF6_OPT_01 Sugekop (Bajonet)"
      : "DOF6_OPT_02 Pen / TCP-kalibrator";

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt={`6-DOF Robot — ${toolLabel}`}
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span className="rounded-full border border-emerald-400/35 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
          {toolLabel}
        </span>
        {config.mimic && (
          <span className="rounded-full border border-white/15 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md">
            + 4-DOF Mimic Master
          </span>
        )}
      </div>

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
  const isV2 = config.variant === "v2_gt2";
  const isHD = config.variant === "heavy_duty";
  const activeCount =
    Number(s.inductiveM12) +
    Number(s.colorTcs) +
    Number(s.tofVl53) +
    Number(s.ultrasonic);

  let renderSrc = isV2 ? `/renders/conveyor_v2_assembly.png` : `/renders/conveyor_base.png`;
  if (isV2) {
    renderSrc = `/renders/conveyor_v2_assembly.png`;
  } else if (isHD && config.diverter) {
    renderSrc = `/renders/conveyor_hd_diverter.png`;
  } else if (isHD) {
    renderSrc = `/renders/conveyor_hd_base.png`;
  } else if (config.diverter) {
    renderSrc = `/renders/conveyor_diverter.png`;
  } else if (activeCount > 1) {
    renderSrc = `/renders/conveyor_all_sensors.png`;
  } else if (s.inductiveM12) {
    renderSrc = `/renders/conveyor_m12.png`;
  } else if (s.colorTcs) {
    renderSrc = `/renders/conveyor_color.png`;
  } else if (s.tofVl53) {
    renderSrc = `/renders/conveyor_tof.png`;
  } else if (s.ultrasonic) {
    renderSrc = `/renders/conveyor_ultrasonic.png`;
  }

  const activeNames = [
    s.inductiveM12 && "M12 Induktiv",
    s.colorTcs && "TCS34725 Farve",
    s.tofVl53 && "VL53L0X Laser",
    s.ultrasonic && "HC-SR04P Ultralyd",
  ].filter(Boolean) as string[];

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt="Modulært Transportbånd Live 3D Render"
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span
          className={`rounded-full border px-3 py-1 text-[11px] font-semibold backdrop-blur-md ${
            isHD
              ? "border-amber-400/60 bg-amber-950/85 text-amber-200"
              : "border-white/15 bg-slate-950/75 text-slate-200"
          }`}
        >
          {isHD ? "Heavy Duty 3:1 (3–5 kg)" : "Standard Rev L (1:1 · 1 kg)"}
        </span>
        {config.diverter && (
          <span className="rounded-full border border-orange-400/55 bg-orange-950/85 px-2.5 py-1 text-[11px] font-bold text-orange-200 backdrop-blur-md">
            + MG996R Diverter
          </span>
        )}
        {activeNames.length === 0 ? (
          <span className="rounded-full border border-white/15 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-slate-200 backdrop-blur-md">
            Standard IR + FC-03 Encoder
          </span>
        ) : (
          activeNames.map((n) => (
            <span
              key={n}
              className="rounded-full border border-emerald-400/40 bg-slate-950/80 px-2.5 py-1 text-[11px] font-bold text-emerald-300 backdrop-blur-md"
            >
              + {n}
            </span>
          ))
        )}
      </div>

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

      <AnimatePresence>
        {config.plc24v && (
          <motion.div
            initial={{ opacity: 0, x: -14, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -14, scale: 0.9 }}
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
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <img decoding="async" fetchPriority="high"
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

function ScaraLivePreview({ config }: { config: ConfigState["scara"] }) {
  const isHD = config.variant === "heavy_duty";
  const renderSrc = `/renders/${isHD ? "scara_hd" : "scara"}_${config.tool}.png`;
  const toolLabel =
    config.tool === "gripper"
      ? isHD
        ? "SCARA_HD_07 MG996R Heavy Griber"
        : "SCARA_07/08 Parallelgriber"
      : config.tool === "suction"
      ? "DELTA_12 Sugekop (5 V Pumpe)"
      : config.tool === "magnet"
      ? "DELTA_15 Elektromagnet (P20/15)"
      : "DELTA_16 Pen / Plotter";

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt={`SCARA Robot (${isHD ? "Heavy Duty" : "Standard"}) — ${toolLabel}`}
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span
          className={`rounded-full border px-3 py-1 text-[11px] font-semibold backdrop-blur-md ${
            isHD
              ? "border-rose-400/50 bg-rose-950/80 text-rose-200"
              : "border-violet-400/40 bg-slate-950/75 text-violet-300"
          }`}
        >
          {isHD ? "Heavy Duty · MGN12H (1,5–2,0 kg)" : "Standard (250–500 g)"}
        </span>
        <span className="rounded-full border border-emerald-400/35 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
          {toolLabel}
        </span>
        {config.w5500 && (
          <span className="rounded-full border border-sky-400/35 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md">
            + W5500 LAN
          </span>
        )}
      </div>

      <AnimatePresence>
        {config.plc24v && (
          <motion.div
            initial={{ opacity: 0, x: -14, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -14, scale: 0.9 }}
            transition={SPRING}
            className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-xl border border-amber-400/60 bg-amber-950/85 px-3 py-1.5 text-[11px] font-bold text-amber-200 shadow-lg backdrop-blur-md"
          >
            <Cpu className="h-3.5 w-3.5 text-amber-400" />
            + 24 V PLC (PC817) på SCARA_09
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function HexapodLivePreview({ config }: { config: ConfigState["hexapod"] }) {
  const isHeavy = config.variant === "heavy";
  const isCarrier = config.variant === "carrier";
  const isTank = config.variant === "tank";
  const supportsPayload = isCarrier || isTank;
  const renderSrc = isTank
    ? `/renders/hexapod_tank_${config.underPayload}.png`
    : isCarrier
    ? `/renders/hexapod_carrier_${config.underPayload}.png`
    : `/renders/hexapod_${config.variant}_${config.frontSensor !== "none" ? "sensors" : "base"}.png`;

  const variantLabel = isTank
    ? "Tank T8-Spindel · 6× NEMA 17 (10–15 kg)"
    : isCarrier
    ? "Carrier 3:1 Gear · DS3218 (2–3 kg · Z=330 mm)"
    : isHeavy
    ? "Stor Heavy · 18× MG996R (Ø 520 mm)"
    : "Kompakt · 18× MG90S (Ø 320 mm)";
  const payloadLabel =
    config.underPayload === "delta"
      ? "+ Delta (125 mm Z-slag)"
      : config.underPayload === "dof6"
      ? "+ 6-DOF under bugen"
      : config.underPayload === "stewart"
      ? "+ Stewart 6-DOF (Pakke 7)"
      : "Standard Carrier (Ingen payload)";
  const sensorLabel =
    config.frontSensor === "ultrasonic"
      ? "HC-SR04P Ultralyd"
      : config.frontSensor === "tof"
      ? "VL53L0X Laser ToF"
      : "Uden front-sensor";
  const powerLabel =
    config.power === "lipo2s"
      ? "2S LiPo + 2× UBEC"
      : config.power === "psu5v"
      ? "5 V / 10 A PSU"
      : "Lab-PSU (0 kr.)";

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt={`Hexapod 18-DOF — ${variantLabel} + ${supportsPayload ? payloadLabel : sensorLabel}`}
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span
          className={`rounded-full border px-3 py-1 text-[11px] font-semibold backdrop-blur-md ${
            isTank
              ? "border-cyan-400/60 bg-cyan-950/85 text-cyan-200"
              : isCarrier
              ? "border-amber-400/60 bg-amber-950/85 text-amber-200"
              : isHeavy
              ? "border-rose-400/50 bg-rose-950/80 text-rose-200"
              : "border-orange-400/40 bg-slate-950/75 text-orange-300"
          }`}
        >
          {variantLabel}
        </span>
        {supportsPayload && (
          <span className="rounded-full border border-emerald-400/45 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
            {payloadLabel}
          </span>
        )}
        {config.frontSensor !== "none" && (
          <span className="rounded-full border border-emerald-400/35 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
            {sensorLabel}
          </span>
        )}
        {config.imu && (
          <span className="rounded-full border border-sky-400/35 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md">
            + MPU6050 IMU
          </span>
        )}
        {config.w5500 && (
          <span className="rounded-full border border-sky-400/45 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md">
            + W5500 LAN
          </span>
        )}
        {config.plc24v && (
          <span className="rounded-full border border-amber-400/50 bg-amber-950/80 px-3 py-1 text-[11px] font-semibold text-amber-200 backdrop-blur-md">
            + 24 V PLC (PC817)
          </span>
        )}
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-1.5 rounded-full border border-white/15 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-slate-200 backdrop-blur-md">
        <Cpu className="h-3.5 w-3.5 text-orange-400" />
        {isTank ? "ESP32 + 6× TMC2209 + PCA9685" : "ESP32 + 2× PCA9685"} · {powerLabel}
      </div>
    </div>
  );
}

function AsrsLivePreview({ config }: { config: ConfigState["asrs"] }) {
  const renderSrc = `${RAW}/machines/08_asrs_warehouse/03_cad_and_drawings/ASRS_00_3D_Preview_RevE.png`;
  const chainLabel = "Rev E · 100 % 3D-printet reol + Ø8 mm kran";

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt={`3x3 AS/RS Højlager Rev E — ${chainLabel}`}
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span className="rounded-full border border-orange-400/50 bg-orange-950/80 px-3 py-1 text-[11px] font-semibold text-orange-200 backdrop-blur-md">
          3×3 AS/RS Højlager · {chainLabel}
        </span>
        {config.w5500 && (
          <span className="rounded-full border border-amber-400/45 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-amber-300 backdrop-blur-md">
            + W5500 Modbus TCP
          </span>
        )}
        {config.tofSlotCheck && (
          <span className="rounded-full border border-emerald-400/40 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
            + VL53L0X Pladstjek
          </span>
        )}
        {config.psu12v && (
          <span className="rounded-full border border-sky-400/40 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-sky-300 backdrop-blur-md">
            + 12 V / 3 A PSU
          </span>
        )}
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-1.5 rounded-full border border-white/15 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-slate-200 backdrop-blur-md">
        <Cpu className="h-3.5 w-3.5 text-orange-400" />
        ESP32 + 3× TMC2209 · 420 × 260 × 360 mm · 12 V / 3 A
      </div>
    </div>
  );
}

function StewartLivePreview({ config }: { config: ConfigState["stewart"] }) {
  const isLinear = config.mode === "linear_ups";
  const renderSrc = `/renders/stewart_${isLinear ? "linear" : "servo"}.png`;
  const modeLabel = isLinear
    ? "6-UPS Lineær (PI-type · 3–5 kg)"
    : "6-RUS Servo (6× MG996R · Hurtig)";

  return (
    <div className="relative h-full w-full select-none overflow-hidden bg-[#0b1120]">
      <AnimatePresence mode="wait">
        <motion.picture key={renderSrc} className="block h-full w-full"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {renderSrc.startsWith("/renders/") && /\.png$/i.test(renderSrc) && <source srcSet={renderSrc.replace(/\.png$/i, ".webp")} type="image/webp" />}
        <motion.img
          decoding="async" fetchPriority="high"
          src={renderSrc}
          alt={`6-DOF Stewart Platform — ${modeLabel}`}
          initial={{ opacity: 0, scale: 0.985 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 1.01 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
          className="h-full w-full object-contain"
        />
        </motion.picture>
      </AnimatePresence>

      <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap gap-1.5">
        <span
          className={`rounded-full border px-3 py-1 text-[11px] font-semibold backdrop-blur-md ${
            isLinear
              ? "border-cyan-400/50 bg-cyan-950/80 text-cyan-200"
              : "border-sky-400/40 bg-slate-950/75 text-sky-300"
          }`}
        >
          {modeLabel}
        </span>
        {config.imu && (
          <span className="rounded-full border border-emerald-400/40 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-emerald-300 backdrop-blur-md">
            + MPU6050 Bølgekompensering
          </span>
        )}
        {config.w5500 && (
          <span className="rounded-full border border-amber-400/45 bg-slate-950/75 px-3 py-1 text-[11px] font-semibold text-amber-300 backdrop-blur-md">
            + W5500 Modbus TCP
          </span>
        )}
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-1.5 rounded-full border border-white/15 bg-slate-950/80 px-3 py-1 text-[11px] font-semibold text-slate-200 backdrop-blur-md">
        <Cpu className="h-3.5 w-3.5 text-cyan-400" />
        ESP32 + PCA9685 · Ø 50 mm Centerhul · {isLinear ? "12 V / 5 A" : "5 V / 10 A"}
      </div>
    </div>
  );
}
