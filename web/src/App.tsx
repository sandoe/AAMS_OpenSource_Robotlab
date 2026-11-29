import { useMemo, useState, useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  Check,
  Copy,
  Cpu,
  Download,
  ExternalLink,
  FileText,
  Layers,
  Moon,
  Play,
  Plus,
  Printer,
  ShoppingBag,
  Sparkles,
  Sun,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import {
  INITIAL_CONFIG,
  MACHINES,
  REPO,
  computeMachineDetails,
  type ConfigState,
  type MachineId,
  type PriceMode,
  type PrinterId,
} from "./data/machines";
import LiveConfigPreview from "./components/LiveConfigPreview";

interface CartItem {
  uid: string;
  machineId: MachineId;
  title: string;
  tags: string[];
  printer: PrinterId;
  priceExVat: number;
  priceIncVat: number;
}

const PRINTER_LABELS: Record<PrinterId, string> = {
  bambu_orca: "Bambu Lab / OrcaSlicer (250+ mm)",
  prusa: "Prusa MK4 (210–250 mm)",
  creality_generic: "Creality / Generisk",
};

const SPRING = { type: "spring" as const, stiffness: 380, damping: 32 };

export default function App() {
  const [dark, setDark] = useState(true);
  const [activeId, setActiveId] = useState<MachineId>("delta");
  const [printer, setPrinter] = useState<PrinterId>("bambu_orca");
  const [priceMode, setPriceMode] = useState<PriceMode>("student");
  const [config, setConfig] = useState<ConfigState>(INITIAL_CONFIG);
  const [mediaIdx, setMediaIdx] = useState<number>(-1); // -1 = Live Config Preview, 0+ = media[]
  const [copied, setCopied] = useState(false);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [cartOpen, setCartOpen] = useState(false);

  function updateConfig(updater: (prev: ConfigState) => ConfigState) {
    setConfig(updater);
    setMediaIdx(-1); // Auto-switch to Live Preview so user immediately sees visual change!
  }

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    setMediaIdx(-1);
    setCopied(false);
  }, [activeId]);

  const activeMachine = useMemo(
    () => MACHINES.find((m) => m.id === activeId)!,
    [activeId]
  );

  const details = useMemo(
    () => computeMachineDetails(activeId, config, printer, priceMode),
    [activeId, config, printer, priceMode]
  );

  const activeMedia = mediaIdx >= 0 ? (activeMachine.media[mediaIdx] ?? activeMachine.media[0]) : null;

  const cartTotals = useMemo(() => {
    const ex = cart.reduce((acc, i) => acc + i.priceExVat, 0);
    return { ex, inc: ex * 1.25 };
  }, [cart]);

  function addToCart() {
    setCart((prev) => [
      ...prev,
      {
        uid: `${activeId}-${Date.now()}`,
        machineId: activeId,
        title: activeMachine.shortName,
        tags: details.summaryTags,
        printer,
        priceExVat: details.priceExVat,
        priceIncVat: details.priceIncVat,
      },
    ]);
    setCartOpen(true);
  }

  function handleCopyFirmware() {
    navigator.clipboard.writeText(details.firmware);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors duration-300 dark:bg-[#090d14] dark:text-slate-100">
      {/* Subtle Ambient Background Glow */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -top-40 left-1/2 h-[420px] w-[760px] -translate-x-1/2 rounded-full bg-sky-500/15 blur-[120px] dark:bg-sky-500/10" />
        <div className="absolute bottom-0 right-0 h-[320px] w-[480px] rounded-full bg-cyan-400/10 blur-[120px] dark:bg-indigo-500/10" />
      </div>

      {/* Sticky Glass Header */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/75 backdrop-blur-xl dark:border-slate-800/80 dark:bg-[#090d14]/75">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-500 to-indigo-600 text-white shadow-md shadow-sky-500/20">
              <Cpu className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-extrabold tracking-tight sm:text-base">
                  AAMS Open-Source Robotlab
                </span>
                <span className="hidden rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[11px] font-semibold text-sky-600 dark:text-sky-300 sm:inline-block">
                  Konfigurator
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Aarhus Maskinmesterskole · 100 % Eget OpenCASCADE-design
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Printer Select */}
            <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-100/80 px-2.5 py-1.5 text-xs dark:border-slate-800 dark:bg-slate-900/80">
              <Printer className="h-3.5 w-3.5 text-sky-500" />
              <select
                aria-label="Vælg 3D-printer"
                value={printer}
                onChange={(e) => setPrinter(e.target.value as PrinterId)}
                className="bg-transparent font-medium outline-none cursor-pointer"
              >
                {Object.entries(PRINTER_LABELS).map(([k, v]) => (
                  <option
                    key={k}
                    value={k}
                    className="bg-white text-slate-900 dark:bg-slate-900 dark:text-slate-100"
                  >
                    {v}
                  </option>
                ))}
              </select>
            </div>

            {/* Price Tier Toggle */}
            <div className="flex rounded-xl border border-slate-200 bg-slate-100/80 p-0.5 text-xs dark:border-slate-800 dark:bg-slate-900/80">
              {(["student", "lab"] as PriceMode[]).map((mode) => (
                <button
                  key={mode}
                  onClick={() => setPriceMode(mode)}
                  className={`relative rounded-lg px-2.5 py-1 font-semibold transition-colors cursor-pointer ${
                    priceMode === mode
                      ? "text-white"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                  }`}
                >
                  {priceMode === mode && (
                    <motion.span
                      layoutId="pricePill"
                      transition={SPRING}
                      className="absolute inset-0 rounded-lg bg-sky-500 shadow-sm"
                    />
                  )}
                  <span className="relative z-10">
                    {mode === "student" ? "Studenter" : "Lab"}
                  </span>
                </button>
              ))}
            </div>

            {/* Lab Cart Button */}
            <button
              onClick={() => setCartOpen(true)}
              className="relative flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold shadow-sm transition hover:border-sky-500/50 dark:border-slate-800 dark:bg-slate-900 cursor-pointer"
            >
              <ShoppingBag className="h-3.5 w-3.5 text-sky-500" />
              <span>Lab-Kurv</span>
              {cart.length > 0 && (
                <motion.span
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  className="flex h-4 min-w-4 items-center justify-center rounded-full bg-sky-500 px-1 text-[10px] font-bold text-white"
                >
                  {cart.length}
                </motion.span>
              )}
            </button>

            {/* Theme Toggle */}
            <button
              onClick={() => setDark((d) => !d)}
              aria-label="Skift tema"
              className="flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:border-sky-500/50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 cursor-pointer"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="relative z-10 mx-auto max-w-7xl px-4 pt-8 pb-20 sm:px-6">
        {/* Hero Intro */}
        <div className="mb-8 flex flex-col items-start justify-between gap-4 md:flex-row md:items-end">
          <div>
            <div className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-600 dark:text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              0 løse modstande/kondensatorer · Modulære Tools &amp; Sensorer
            </div>
            <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
              Byg og tilpas din egen{" "}
              <span className="bg-gradient-to-r from-sky-500 to-cyan-400 bg-clip-text text-transparent">
                AAMS Robotlab-maskine
              </span>
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-slate-600 dark:text-slate-400 sm:text-base">
              Se showcase-videoen for hver maskine og afkryds frit værktøj (sugekop, elektromagnet,
              pen/plotter), ophæng og transportbåndssensorer. Filer, pris og firmware opdateres i realtid.
            </p>
          </div>

          <a
            href={REPO}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold shadow-sm transition hover:border-sky-500/50 dark:border-slate-800 dark:bg-slate-900"
          >
            Åbn GitHub Repo <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>

        {/* Machine Selector Tabs (Sliding Spring Pill) */}
        <div className="mb-8 flex gap-2 overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/70 p-1.5 backdrop-blur-md dark:border-slate-800/80 dark:bg-slate-900/60">
          {MACHINES.map((m) => {
            const isActive = m.id === activeId;
            return (
              <button
                key={m.id}
                onClick={() => setActiveId(m.id)}
                className={`relative flex-1 min-w-[140px] rounded-xl px-4 py-2.5 text-sm font-semibold transition-colors cursor-pointer ${
                  isActive
                    ? "text-white"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                }`}
              >
                {isActive && (
                  <motion.div
                    layoutId="machineTab"
                    transition={SPRING}
                    className={`absolute inset-0 rounded-xl bg-gradient-to-r ${m.accent} shadow-lg shadow-sky-500/20`}
                  />
                )}
                <span className="relative z-10">{m.shortName}</span>
              </button>
            );
          })}
        </div>

        {/* Master-Detail Configurator */}
        <AnimatePresence mode="wait">
          <motion.div
            key={activeMachine.id}
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="grid grid-cols-1 gap-8 lg:grid-cols-12"
          >
            {/* LEFT: Studio Video & Gallery + Specs */}
            <div className="space-y-5 lg:col-span-6">
              <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl shadow-slate-900/5 dark:border-slate-800 dark:bg-slate-900/70">
                <div className="relative aspect-[16/9] w-full overflow-hidden bg-[#0b1120]">
                  <AnimatePresence mode="wait">
                    {mediaIdx === -1 ? (
                      <motion.div
                        key={`live-${activeMachine.id}`}
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        transition={{ duration: 0.22 }}
                        className="h-full w-full"
                      >
                        <LiveConfigPreview machineId={activeMachine.id} config={config} />
                      </motion.div>
                    ) : activeMedia?.type === "video" ? (
                      <motion.video
                        key={activeMedia.src}
                        src={activeMedia.src}
                        poster={activeMedia.poster}
                        autoPlay
                        loop
                        muted
                        playsInline
                        controls
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        transition={{ duration: 0.25 }}
                        className="h-full w-full object-contain"
                      />
                    ) : (
                      <motion.img
                        key={activeMedia?.src}
                        src={activeMedia?.src}
                        alt={activeMachine.title}
                        initial={{ opacity: 0, scale: 0.97 }}
                        animate={{ opacity: 1, scale: 1 }}
                        exit={{ opacity: 0, scale: 1.02 }}
                        transition={{ duration: 0.25 }}
                        className="h-full w-full object-contain p-3"
                      />
                    )}
                  </AnimatePresence>
                  {mediaIdx >= 0 && activeMedia?.type === "image" && (
                    <div className="absolute top-3 left-3 rounded-full border border-white/20 bg-slate-950/75 px-3 py-1 text-xs font-semibold text-sky-300 backdrop-blur-md">
                      {activeMachine.badge}
                    </div>
                  )}
                </div>

                {/* Gallery Switcher Pills */}
                <div className="flex gap-2 overflow-x-auto border-t border-slate-200/80 p-3 dark:border-slate-800">
                  <button
                    onClick={() => setMediaIdx(-1)}
                    className={`flex items-center gap-1.5 whitespace-nowrap rounded-xl border px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                      mediaIdx === -1
                        ? "border-emerald-500 bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                        : "border-slate-200 text-slate-500 hover:border-slate-300 dark:border-slate-800 dark:text-slate-400"
                    }`}
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Live Visning
                  </button>
                  {activeMachine.media.map((g, i) => (
                    <button
                      key={g.label}
                      onClick={() => setMediaIdx(i)}
                      className={`flex items-center gap-1.5 whitespace-nowrap rounded-xl border px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                        i === mediaIdx
                          ? "border-sky-500 bg-sky-500/10 text-sky-600 dark:text-sky-300"
                          : "border-slate-200 text-slate-500 hover:border-slate-300 dark:border-slate-800 dark:text-slate-400"
                      }`}
                    >
                      {g.type === "video" ? (
                        <Play className="h-3.5 w-3.5 fill-current" />
                      ) : (
                        <Layers className="h-3.5 w-3.5" />
                      )}
                      {g.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Spec Chips */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {activeMachine.specs.map((s) => (
                  <div
                    key={s.label}
                    className="rounded-2xl border border-slate-200/80 bg-white/80 p-3 dark:border-slate-800 dark:bg-slate-900/60"
                  >
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      {s.label}
                    </div>
                    <div className="mt-0.5 text-sm font-bold">{s.value}</div>
                  </div>
                ))}
              </div>

              {/* Direct Docs Buttons */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <a
                  href={activeMachine.guideUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center justify-between rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm font-semibold text-amber-700 transition hover:bg-amber-500/20 dark:text-amber-300"
                >
                  <span className="flex items-center gap-2">
                    <FileText className="h-4 w-4" />
                    Samleguide (IKEA PDF)
                  </span>
                  <ExternalLink className="h-4 w-4" />
                </a>
                <a
                  href={activeMachine.drawingsUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center justify-between rounded-2xl border border-sky-500/30 bg-sky-500/10 px-4 py-3 text-sm font-semibold text-sky-700 transition hover:bg-sky-500/20 dark:text-sky-300"
                >
                  <span className="flex items-center gap-2">
                    <Wrench className="h-4 w-4" />
                    {activeMachine.drawingsLabel}
                  </span>
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>
            </div>

            {/* RIGHT: Live Configurator, Price, Downloads & Firmware */}
            <div className="space-y-5 lg:col-span-6">
              <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xl shadow-slate-900/5 dark:border-slate-800 dark:bg-slate-900/70">
                <div>
                  <h2 className="text-2xl font-extrabold tracking-tight">
                    {activeMachine.title}
                  </h2>
                  <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
                    {activeMachine.tagline}
                  </p>
                </div>

                {/* Live Price Strip */}
                <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3">
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                      Estimeret BOM ({priceMode === "student" ? "Studenter / Klassesæt" : "Lab / Enkeltstk."})
                    </div>
                    <div className="flex items-baseline gap-2">
                      <motion.span
                        key={Math.round(details.priceIncVat)}
                        initial={{ opacity: 0, y: -6 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-300"
                      >
                        {Math.round(details.priceIncVat)} kr.
                      </motion.span>
                      <span className="text-xs text-slate-600 dark:text-slate-400">
                        inkl. moms ({Math.round(details.priceExVat)} kr. ekskl.)
                      </span>
                    </div>
                  </div>
                  <button
                    onClick={addToCart}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-4 py-2.5 text-xs font-bold text-white shadow-md shadow-sky-500/25 transition hover:brightness-110 active:scale-95 cursor-pointer"
                  >
                    <Plus className="h-4 w-4" />
                    Tilføj til Lab-Kurv
                  </button>
                </div>

                {/* Options Panel per Machine */}
                <div className="mt-6 space-y-4">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Tilpas din konfiguration
                  </div>

                  {activeId === "delta" && (
                    <div className="space-y-4">
                      <div>
                        <div className="mb-2 text-xs font-semibold">1. Ophæng / Ramme</div>
                        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                          <OptionCard
                            selected={config.delta.mount === "alu2020"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, delta: { ...c.delta, mount: "alu2020" } }))
                            }
                            title="3× 2020 Alu-profiler"
                            subtitle="Standard 350 mm stativ + DELTA_02 bund"
                            badge="Standard"
                          />
                          <OptionCard
                            selected={config.delta.mount === "overhead"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, delta: { ...c.delta, mount: "overhead" } }))
                            }
                            title="Loft / Bjælke (0 alu!)"
                            subtitle="DELTA_13 (65 mm frihøjde) + DELTA_14 klips"
                            badge="−70 kr."
                            badgeGreen
                          />
                        </div>
                      </div>

                      <div>
                        <div className="mb-2 text-xs font-semibold">
                          2. End-Effector Værktøj (DELTA_06 · 32×18 mm M3-flange)
                        </div>
                        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                          <OptionCard
                            selected={config.delta.tool === "gripper"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, delta: { ...c.delta, tool: "gripper" } }))
                            }
                            title="SG90 Parallelgriber"
                            subtitle="Standard DELTA_07/08 til Ø35 mm pucks"
                            badge="Standard"
                          />
                          <OptionCard
                            selected={config.delta.tool === "suction"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, delta: { ...c.delta, tool: "suction" } }))
                            }
                            title="Sugekop-adapter"
                            subtitle="DELTA_12 til M5 / Ø4 mm PU-vakuumslange"
                            badge="Vakuum"
                          />
                          <OptionCard
                            selected={config.delta.tool === "magnet"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, delta: { ...c.delta, tool: "magnet" } }))
                            }
                            title="Elektromagnet (P20/15)"
                            subtitle="DELTA_15 · 5 V / 24 V løftemagnet til metal"
                            badge="+45 kr."
                          />
                          <OptionCard
                            selected={config.delta.tool === "pen"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, delta: { ...c.delta, tool: "pen" } }))
                            }
                            title="Pen / Plotter-holder"
                            subtitle="DELTA_16 · Ø10–12 mm tusch til kinematik-lab"
                            badge="Gratis STL"
                            badgeGreen
                          />
                        </div>
                      </div>

                      <AnimatePresence>
                        {config.delta.tool === "suction" && (
                          <motion.div
                            initial={{ opacity: 0, height: 0 }}
                            animate={{ opacity: 1, height: "auto" }}
                            exit={{ opacity: 0, height: 0 }}
                            className="overflow-hidden"
                          >
                            <div className="rounded-2xl border border-sky-500/30 bg-sky-500/5 p-3">
                              <div className="mb-2 text-xs font-semibold text-sky-600 dark:text-sky-300">
                                2b. Vælg vakuumkilde til sugekop
                              </div>
                              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                                <OptionCard
                                  selected={config.delta.vacuumSrc === "ejector24v"}
                                  onClick={() =>
                                    updateConfig((c) => ({
                                      ...c,
                                      delta: { ...c.delta, vacuumSrc: "ejector24v" },
                                    }))
                                  }
                                  title="24 V Vakuum-ejektor"
                                  subtitle="Lab trykluft + 24 V ventil (kun slange på robot)"
                                  badge="+25 kr."
                                />
                                <OptionCard
                                  selected={config.delta.vacuumSrc === "pump5v"}
                                  onClick={() =>
                                    updateConfig((c) => ({
                                      ...c,
                                      delta: { ...c.delta, vacuumSrc: "pump5v" },
                                    }))
                                  }
                                  title="5 V Mini-vakuumpumpe"
                                  subtitle="Standalone + 1-ch MOSFET-modul (0 trykluft)"
                                  badge="+60 kr."
                                />
                              </div>
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>

                      <ToggleRow
                        checked={config.delta.plc24v}
                        onChange={(v) =>
                          updateConfig((c) => ({ ...c, delta: { ...c.delta, plc24v: v } }))
                        }
                        title="24 V PLC Side-udvidelse (PC817 optokobler)"
                        subtitle="Boltes direkte på DELTA_10 (180°-søjlen) · W5500 Ethernet bevares altid"
                        delta="+55 kr."
                      />
                    </div>
                  )}

                  {activeId === "dof6" && (
                    <div className="space-y-4">
                      <div>
                        <div className="mb-2 text-xs font-semibold">
                          1. Håndleds-værktøj (J6 Quick-Change Bajonet)
                        </div>
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                          <OptionCard
                            selected={config.dof6.tool === "gripper"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, dof6: { ...c.dof6, tool: "gripper" } }))
                            }
                            title="Servo-griber"
                            subtitle="Standard parallelgriber"
                            badge="Standard"
                          />
                          <OptionCard
                            selected={config.dof6.tool === "suction"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, dof6: { ...c.dof6, tool: "suction" } }))
                            }
                            title="Sugekop-tool"
                            subtitle="DOF6_OPT_01 bajonet"
                            badge="+45 kr."
                          />
                          <OptionCard
                            selected={config.dof6.tool === "pen"}
                            onClick={() =>
                              updateConfig((c) => ({ ...c, dof6: { ...c.dof6, tool: "pen" } }))
                            }
                            title="Pen / Kalibrator"
                            subtitle="DOF6_OPT_02 TCP-pind"
                            badge="Gratis STL"
                            badgeGreen
                          />
                        </div>
                      </div>

                      <ToggleRow
                        checked={config.dof6.mimic}
                        onChange={(v) =>
                          updateConfig((c) => ({ ...c, dof6: { ...c.dof6, mimic: v } }))
                        }
                        title="4-DOF Mimic Master-arm (Plade 4)"
                        subtitle="1:1 håndstyret master-arm til teach/demonstration"
                        delta="Inkl."
                      />
                      <ToggleRow
                        checked={config.dof6.plc24v}
                        onChange={(v) =>
                          updateConfig((c) => ({ ...c, dof6: { ...c.dof6, plc24v: v } }))
                        }
                        title="24 V PLC Side-udvidelse (PC817 optokobler)"
                        subtitle="Boltes direkte på MB1's 2× M3 (40 mm C-C) side-interface · 0 løse modstande"
                        delta="+55 kr."
                      />
                    </div>
                  )}

                  {activeId === "conveyor" && (
                    <div className="space-y-4">
                      <div>
                        <div className="mb-2 text-xs font-semibold">1. Modulær Båndlængde</div>
                        <div className="grid grid-cols-3 gap-2">
                          {(["300", "450", "600"] as const).map((len) => (
                            <OptionCard
                              key={len}
                              selected={config.conveyor.length === len}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, conveyor: { ...c.conveyor, length: len } }))
                              }
                              title={`${len} mm`}
                              subtitle={len === "300" ? "Standard" : len === "450" ? "+1 midter" : "+2 midter"}
                              badge={len === "300" ? "Basis" : len === "450" ? "+40 kr." : "+80 kr."}
                            />
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="mb-2 text-xs font-semibold">
                          2. Valgfrie Sensor-beslag (boltes på 2020-skinnen med M4)
                        </div>
                        <div className="space-y-2">
                          <ToggleRow
                            checked={config.conveyor.sensors.inductiveM12}
                            onChange={(v) =>
                              updateConfig((c) => ({
                                ...c,
                                conveyor: { ...c.conveyor, sensors: { ...c.conveyor.sensors, inductiveM12: v } },
                              }))
                            }
                            title="M12 Induktiv Metalsensor (LJ12A3-4-Z/BX)"
                            subtitle="CONV_OPT_01 · Industriel 24 V metaldetektion (kræver PC817 til ESP32)"
                            delta="+40 kr."
                          />
                          <ToggleRow
                            checked={config.conveyor.sensors.colorTcs}
                            onChange={(v) =>
                              updateConfig((c) => ({
                                ...c,
                                conveyor: { ...c.conveyor, sensors: { ...c.conveyor.sensors, colorTcs: v } },
                              }))
                            }
                            title="TCS34725 RGB Farvesensor (I2C)"
                            subtitle="CONV_OPT_02 · Med lysskærm til sortering af røde/grønne/blå pucks"
                            delta="+35 kr."
                          />
                          <ToggleRow
                            checked={config.conveyor.sensors.tofVl53}
                            onChange={(v) =>
                              updateConfig((c) => ({
                                ...c,
                                conveyor: { ...c.conveyor, sensors: { ...c.conveyor.sensors, tofVl53: v } },
                              }))
                            }
                            title="VL53L0X Laser Time-of-Flight (I2C)"
                            subtitle="CONV_OPT_03 · Præcis laser-afstands- og højdemåling (3,3 V)"
                            delta="+35 kr."
                          />
                          <ToggleRow
                            checked={config.conveyor.sensors.ultrasonic}
                            onChange={(v) =>
                              updateConfig((c) => ({
                                ...c,
                                conveyor: { ...c.conveyor, sensors: { ...c.conveyor.sensors, ultrasonic: v } },
                              }))
                            }
                            title="HC-SR04P Ultralydssensor (3,3 V–5 V)"
                            subtitle="CONV_OPT_04 · Tilstedeværelses- og niveaudetektion uden løse modstande"
                            delta="+20 kr."
                          />
                        </div>
                      </div>

                      <ToggleRow
                        checked={config.conveyor.plc24v}
                        onChange={(v) =>
                          updateConfig((c) => ({ ...c, conveyor: { ...c.conveyor, plc24v: v } }))
                        }
                        title="24 V PLC Side-udvidelse (PC817 optokobler)"
                        subtitle="Boltes på CONV_09 · W5500 Modbus TCP kører fortsat over netværk uden PLC"
                        delta="+55 kr."
                      />
                    </div>
                  )}

                  {activeId === "house" && (
                    <ToggleRow
                      checked={true}
                      disabled
                      onChange={() => {}}
                      title="W5500 Ethernet + MQTT + Modbus TCP + 10 s Termisk Fail-Safe"
                      subtitle="Standardpakke klar til BMS/SCADA på alle 3 fag"
                      delta="Standard"
                    />
                  )}
                </div>

                {/* Smart Engineering Tips (auto-generated for ticked options) */}
                <AnimatePresence>
                  {details.tips.length > 0 && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      className="mt-5 overflow-hidden"
                    >
                      <div className="space-y-2 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-200">
                        <div className="flex items-center gap-1.5 font-bold">
                          <AlertTriangle className="h-4 w-4 text-amber-500" />
                          Teknisk tip til dine valgte moduler
                        </div>
                        <ul className="list-disc space-y-1 pl-5">
                          {details.tips.map((t) => (
                            <li key={t}>{t}</li>
                          ))}
                        </ul>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>

                {/* Dynamic File Downloads */}
                <div className="mt-6">
                  <div className="mb-2.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Dine printfiler ({PRINTER_LABELS[printer].split(" ")[0]})
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {details.downloads.map((d) => (
                      <a
                        key={d.label}
                        href={d.url}
                        target={d.download ? undefined : "_blank"}
                        download={d.download}
                        rel="noreferrer"
                        className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                          d.kind === "addon"
                            ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 hover:bg-emerald-500/20 dark:text-emerald-300"
                            : "border-slate-200 bg-slate-100/80 text-slate-800 hover:border-sky-500/50 hover:text-sky-600 dark:border-slate-800 dark:bg-slate-800/70 dark:text-slate-200 dark:hover:text-sky-300"
                        }`}
                      >
                        <Download className="h-3.5 w-3.5" />
                        <span>{d.label}</span>
                      </a>
                    ))}
                  </div>
                </div>

                {/* Firmware Config Snippet */}
                <div className="mt-6">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Autogenereret Firmware-konfiguration
                    </span>
                    <button
                      onClick={handleCopyFirmware}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-100 px-2.5 py-1 text-[11px] font-semibold transition hover:border-sky-500/50 dark:border-slate-800 dark:bg-slate-800 cursor-pointer"
                    >
                      {copied ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-emerald-500" />
                          Kopieret!
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" />
                          Kopiér
                        </>
                      )}
                    </button>
                  </div>
                  <pre className="overflow-x-auto rounded-2xl border border-slate-200 bg-slate-950 p-4 text-xs leading-relaxed text-sky-200 dark:border-slate-800">
                    <code>{details.firmware}</code>
                  </pre>
                </div>
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Slide-Over Lab Cart Drawer */}
      <AnimatePresence>
        {cartOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setCartOpen(false)}
              className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm"
            />
            <motion.aside
              initial={{ x: "100%" }}
              animate={{ x: 0 }}
              exit={{ x: "100%" }}
              transition={SPRING}
              className="fixed top-0 right-0 z-50 flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-[#0d121b]"
            >
              <div className="flex items-center justify-between border-b border-slate-200 pb-4 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <ShoppingBag className="h-5 w-5 text-sky-500" />
                  <h3 className="text-lg font-bold">Din Lab-Kurv ({cart.length})</h3>
                </div>
                <button
                  onClick={() => setCartOpen(false)}
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="mt-4 flex-1 space-y-3 overflow-y-auto">
                {cart.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
                    Din kurv er tom. Konfigurér en maskine og klik{" "}
                    <strong>Tilføj til Lab-Kurv</strong> for at samle et helt klassesæt.
                  </div>
                ) : (
                  cart.map((item) => (
                    <motion.div
                      key={item.uid}
                      layout
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, x: 20 }}
                      className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="font-bold">{item.title}</div>
                          <div className="mt-1 flex flex-wrap gap-1">
                            {item.tags.map((t) => (
                              <span
                                key={t}
                                className="rounded-md bg-sky-500/10 px-1.5 py-0.5 text-[11px] font-medium text-sky-600 dark:text-sky-300"
                              >
                                {t}
                              </span>
                            ))}
                          </div>
                        </div>
                        <button
                          onClick={() => setCart((c) => c.filter((x) => x.uid !== item.uid))}
                          className="rounded-lg p-1 text-slate-400 hover:text-rose-500 cursor-pointer"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                      <div className="mt-2 text-right text-xs font-bold text-emerald-600 dark:text-emerald-400">
                        {Math.round(item.priceIncVat)} kr. inkl. ({Math.round(item.priceExVat)} ekskl.)
                      </div>
                    </motion.div>
                  ))
                )}
              </div>

              {cart.length > 0 && (
                <div className="mt-4 border-t border-slate-200 pt-4 dark:border-slate-800">
                  <div className="flex justify-between text-sm">
                    <span className="text-slate-500">Total ekskl. moms</span>
                    <span className="font-semibold">{Math.round(cartTotals.ex)} kr.</span>
                  </div>
                  <div className="mt-1 flex justify-between text-lg font-extrabold">
                    <span>Total inkl. moms</span>
                    <span className="text-emerald-600 dark:text-emerald-400">
                      {Math.round(cartTotals.inc)} kr.
                    </span>
                  </div>
                </div>
              )}
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

function OptionCard({
  selected,
  onClick,
  title,
  subtitle,
  badge,
  badgeGreen,
}: {
  selected: boolean;
  onClick: () => void;
  title: string;
  subtitle: string;
  badge: string;
  badgeGreen?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`group relative flex flex-col items-start rounded-2xl border p-3.5 text-left transition-all cursor-pointer ${
        selected
          ? "border-sky-500 bg-sky-500/10 ring-2 ring-sky-500/20"
          : "border-slate-200 bg-slate-50/70 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-950/40 dark:hover:border-slate-700"
      }`}
    >
      <div className="flex w-full items-center justify-between gap-2">
        <span className="text-sm font-bold">{title}</span>
        <span
          className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${
            badgeGreen
              ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
              : "bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
          }`}
        >
          {badge}
        </span>
      </div>
      <span className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtitle}</span>
    </button>
  );
}

function ToggleRow({
  checked,
  disabled,
  onChange,
  title,
  subtitle,
  delta,
}: {
  checked: boolean;
  disabled?: boolean;
  onChange: (val: boolean) => void;
  title: string;
  subtitle: string;
  delta: string;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => !disabled && onChange(!checked)}
      className={`flex w-full items-center justify-between gap-4 rounded-2xl border p-3.5 text-left transition ${
        disabled ? "cursor-default opacity-80" : "cursor-pointer"
      } ${
        checked
          ? "border-sky-500/60 bg-sky-500/10"
          : "border-slate-200 bg-slate-50/70 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-950/40"
      }`}
    >
      <div className="flex items-start gap-3">
        <div
          className={`mt-0.5 flex h-5 w-9 shrink-0 items-center rounded-full p-0.5 transition-colors ${
            checked ? "bg-sky-500" : "bg-slate-300 dark:bg-slate-700"
          }`}
        >
          <motion.div
            layout
            transition={SPRING}
            className={`h-4 w-4 rounded-full bg-white shadow ${checked ? "ml-auto" : "mr-auto"}`}
          />
        </div>
        <div>
          <div className="text-sm font-bold">{title}</div>
          <div className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</div>
        </div>
      </div>
      <span className="shrink-0 rounded-full bg-slate-200/80 px-2.5 py-0.5 text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
        {delta}
      </span>
    </button>
  );
}
