import { useMemo, useState, useEffect, useRef, lazy, Suspense, useTransition } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  Box,
  Check,
  Copy,
  Cpu,
  Download,
  ExternalLink,
  FileText,
  Layers,
  Maximize2,
  Moon,
  Play,
  Printer,
  Sparkles,
  Share2,
  Sun,
  Wrench,
} from "lucide-react";
import {
  BLOB,
  INITIAL_CONFIG,
  MACHINES,
  REPO,
  computeMachineDetails,
  type ConfigState,
  type MachineId,
  type PriceMode,
  type PrinterId,
} from "./data/machines";
import { buildBomLines } from "./data/bom";
import LiveConfigPreview from "./components/LiveConfigPreview";
import BomTable from "./components/BomTable";
import { copyText } from "./utils/clipboard";

const prefetch3D = () => { void import("./components/Interactive3DViewer").catch(() => {}); };

const Interactive3DViewer = lazy(() => import("./components/Interactive3DViewer"));

function SceneLoading() {
  return <div role="status" className="flex h-full min-h-80 items-center justify-center bg-slate-100 text-slate-600 dark:bg-slate-950 dark:text-slate-300">Indlæser interaktiv 3D-scene…</div>;
}

const PRINTER_LABELS: Record<PrinterId, string> = {
  bambu_orca: "Bambu Lab / OrcaSlicer (250+ mm)",
  prusa: "Prusa MK4 (210–250 mm)",
  creality_generic: "Creality / Generisk",
};

const SPRING = { type: "spring" as const, stiffness: 380, damping: 32 };

// Tilladte værdier for alle string-union-felter i ConfigState (ukendte værdier fra URL falder tilbage til default).
const ALLOWED_STRINGS: Record<string, readonly string[]> = {
  "dof6.tool": ["gripper", "suction", "pen"],
  "conveyor.variant": ["standard", "heavy_duty"],
  "conveyor.length": ["300", "450", "600"],
  "delta.mount": ["alu2020", "overhead"],
  "delta.tool": ["gripper", "suction", "magnet", "pen"],
  "delta.vacuumSrc": ["ejector24v", "pump5v"],
  "scara.variant": ["standard", "heavy_duty"],
  "scara.tool": ["gripper", "suction", "magnet", "pen"],
  "stewart.mode": ["linear_ups", "servo_rus"],
  "hexapod.variant": ["mini", "heavy", "carrier", "tank"],
  "hexapod.underPayload": ["none", "delta", "dof6", "stewart"],
  "hexapod.frontSensor": ["none", "ultrasonic", "tof"],
  "hexapod.power": ["lab", "psu5v", "lipo2s"],
};

export function mergeConfig(raw: unknown): ConfigState {
  // Itererer kun over INITIAL_CONFIG's egne nøgler → ingen __proto__/constructor-nøgler kan slippe igennem.
  function merge(base: unknown, value: unknown, path: string): unknown {
    if (base && typeof base === "object") {
      const source = value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
      return Object.fromEntries(Object.entries(base).map(([key, fallback]) => {
        const childPath = path ? `${path}.${key}` : key;
        return [key, merge(fallback, Object.prototype.hasOwnProperty.call(source, key) ? source[key] : undefined, childPath)];
      }));
    }
    if (typeof value !== typeof base) return base;
    const allowed = ALLOWED_STRINGS[path];
    if (typeof value === "string" && allowed && !allowed.includes(value)) return base;
    return value;
  }
  return merge(INITIAL_CONFIG, raw, "") as ConfigState;
}

function encodeConfig(config: ConfigState): string {
  const bytes = new TextEncoder().encode(JSON.stringify(config));
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

function readConfig(params: URLSearchParams): ConfigState {
  const rawCfg = params.get("cfg");
  if (!rawCfg || rawCfg.length > 8192) return mergeConfig(null);
  try {
    const bin = atob(rawCfg);
    const json = new TextDecoder().decode(Uint8Array.from(bin, (ch) => ch.charCodeAt(0)));
    return mergeConfig(JSON.parse(json));
  } catch { return mergeConfig(null); }
}

export default function App() {
  const sp = new URLSearchParams(window.location.search);
  const v = sp.get("viewer") as MachineId | null;
  if (v && ["delta", "scara", "stewart", "hexapod", "asrs", "dof6", "conveyor", "house"].includes(v)) {
    return <Suspense fallback={<SceneLoading />}><Interactive3DViewer fullscreen machineId={v} config={readConfig(sp)} /></Suspense>;
  }
  return <ConfiguratorApp />;
}

function ConfiguratorApp() {

  const [params] = useState(() => new URLSearchParams(window.location.search));
  const [dark, setDark] = useState(true);
  const [activeId, setActiveId] = useState<MachineId>(() => MACHINES.find(m => m.id === params.get("m"))?.id ?? "delta");
  const [printer, setPrinter] = useState<PrinterId>(() => (["bambu_orca", "prusa", "creality_generic"] as PrinterId[]).find(p => p === params.get("p")) ?? "bambu_orca");
  const [priceMode, setPriceMode] = useState<PriceMode>(() => params.get("tier") === "student" ? "student" : "lab");
  const [config, setConfig] = useState<ConfigState>(() => readConfig(params));
  const [mediaIdx, setMediaIdx] = useState<number>(-1); // -2 = Interactive 3D, -1 = Blender Photo, 0+ = media[]
  const [isPending, startTransition] = useTransition();
  const [copied, setCopied] = useState(false);

  const [shared, setShared] = useState(false);
  const [shareError, setShareError] = useState("");
  const shareTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (shareTimer.current) clearTimeout(shareTimer.current); }, []);
  async function shareConfig() {
    try {
      const url = new URL(window.location.pathname, window.location.origin);
      url.search = new URLSearchParams({ m: activeId, p: printer, tier: priceMode, cfg: encodeConfig(config) }).toString();
      await copyText(url.href);
      setShareError(""); setShared(true);
      if (shareTimer.current) clearTimeout(shareTimer.current);
      shareTimer.current = setTimeout(() => setShared(false), 1800);
    } catch { setShareError("Kunne ikke kopiere linket. Prøv igen."); }
  }

  function updateConfig(updater: (prev: ConfigState) => ConfigState) {
    setConfig(updater);
    if (mediaIdx >= 0) setMediaIdx(-2); // Auto-switch back to live 3D when tweaking options from video/knolling
  }

  function open3DNewWindow() {
    const encoded = encodeConfig(config);
    const url = `${window.location.origin}${window.location.pathname}?viewer=${activeId}&cfg=${encodeURIComponent(encoded)}`;
    window.open(url, "_blank", "noopener,noreferrer");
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

  const bomLines = useMemo(
    () => buildBomLines(activeId, config, priceMode),
    [activeId, config, priceMode]
  );

  const bomTotalInc = useMemo(
    () => bomLines.reduce((acc, l) => acc + l.priceIncVat, 0),
    [bomLines]
  );
  const bomTotalEx = bomTotalInc / 1.25;

  const activeMedia =
    mediaIdx >= 0 ? (activeMachine.media[mediaIdx] ?? activeMachine.media[0]) : null;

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
              {(["lab", "student"] as PriceMode[]).map((mode) => (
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
                    {mode === "student" ? "Klassesæt (10+)" : "Enkelt (DK)"}
                  </span>
                </button>
              ))}
            </div>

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
              0 løse modstande/kondensatorer · Live 3D-billeder &amp; samlet indkøbsliste
            </div>
            <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
              Byg og tilpas din egen{" "}
              <span className="bg-gradient-to-r from-sky-500 to-cyan-400 bg-clip-text text-transparent">
                AAMS Robotlab-maskine
              </span>
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-slate-600 dark:text-slate-400 sm:text-base">
              Vælg værktøj, ophæng og sensorer — 3D-billedet af maskinen opdaterer direkte med dine valg,
              og nedenfor får du den komplette indkøbsliste samlet hos kun 2 danske leverandører.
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
                onClick={() => startTransition(() => setActiveId(m.id))}
                aria-busy={isPending}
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
          >
            <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
              {/* LEFT: Live 3D Blender Photo, Video Showcase & Specs */}
              <div className="space-y-5 lg:col-span-6">
                <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl shadow-slate-900/5 dark:border-slate-800 dark:bg-slate-900/70">
                  <div className="relative aspect-[16/10] w-full overflow-hidden bg-[#0b1120]">
                    <AnimatePresence mode="wait">
                      {mediaIdx === -2 ? (
                        <motion.div
                          key={`3d-${activeMachine.id}`}
                          initial={{ opacity: 0 }}
                          animate={{ opacity: 1 }}
                          exit={{ opacity: 0 }}
                          transition={{ duration: 0.2 }}
                          className="h-full w-full"
                        >
                          <Suspense fallback={<SceneLoading />}><Interactive3DViewer
                            machineId={activeMachine.id}
                            config={config}
                            onOpenNewWindow={open3DNewWindow}
                          /></Suspense>
                        </motion.div>
                      ) : mediaIdx === -1 ? (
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
                          preload="none"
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
                        <motion.picture
                          key={activeMedia?.src} className="block h-full w-full"
                          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                          {activeMedia?.src.startsWith("/renders/") && /\.png$/i.test(activeMedia.src) && <source srcSet={activeMedia.src.replace(/\.png$/i, ".webp")} type="image/webp" />}
                        <motion.img
                          decoding="async" fetchPriority="high"
                          src={activeMedia?.src}
                          alt={activeMachine.title}
                          initial={{ opacity: 0, scale: 0.97 }}
                          animate={{ opacity: 1, scale: 1 }}
                          exit={{ opacity: 0, scale: 1.02 }}
                          transition={{ duration: 0.25 }}
                          className="h-full w-full object-contain p-3"
                        />
                        </motion.picture>
                      )}
                    </AnimatePresence>
                    {mediaIdx === -1 && (
                      <button onMouseEnter={prefetch3D} onFocus={prefetch3D} onClick={() => setMediaIdx(-2)}
                        className="absolute bottom-14 right-4 z-10 inline-flex items-center gap-2 rounded-2xl border border-sky-300/50 bg-sky-600 px-4 py-3 text-sm font-bold text-white shadow-xl transition hover:bg-sky-500 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-sky-300 cursor-pointer">
                        <Box className="h-5 w-5" />Start Interaktiv 3D
                      </button>
                    )}
                  </div>

                  {/* Gallery Switcher Pills */}
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/80 p-3 dark:border-slate-800">
                    <div className="flex gap-1.5 overflow-x-auto">
                      <button
                        onMouseEnter={prefetch3D}
                        onFocus={prefetch3D}
                        onClick={() => setMediaIdx(-2)}
                        className={`flex items-center gap-1.5 whitespace-nowrap rounded-xl border px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                          mediaIdx === -2
                            ? "border-sky-500 bg-sky-500/15 text-sky-600 dark:text-sky-300"
                            : "border-slate-200 text-slate-500 hover:border-slate-300 dark:border-slate-800 dark:text-slate-400"
                        }`}
                      >
                        <Box className="h-3.5 w-3.5" />
                        3D Interaktiv
                      </button>
                      <button
                        onClick={() => setMediaIdx(-1)}
                        className={`flex items-center gap-1.5 whitespace-nowrap rounded-xl border px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                          mediaIdx === -1
                            ? "border-emerald-500 bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                            : "border-slate-200 text-slate-500 hover:border-slate-300 dark:border-slate-800 dark:text-slate-400"
                        }`}
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Blender-Foto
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
                    <button
                      onClick={open3DNewWindow}
                      className="inline-flex items-center gap-1 rounded-xl border border-sky-500/35 bg-sky-500/10 px-2.5 py-1.5 text-xs font-bold text-sky-600 transition hover:bg-sky-500/20 dark:text-sky-300 cursor-pointer"
                    >
                      <Maximize2 className="h-3.5 w-3.5" />
                      3D i nyt vindue ↗
                    </button>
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

                <section className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                  <h3 className="text-sm font-bold">Undervisnings- &amp; byggeoverblik</h3>
                  <div className="my-2 flex flex-wrap gap-2">{activeMachine.education.courses.map(course => <span key={course} className="rounded-full bg-sky-500/10 px-2 py-1 text-xs text-sky-700 dark:text-sky-300">{course}</span>)}</div>
                  <p className="text-xs leading-6">{activeMachine.education.difficulty} · Print: {activeMachine.education.printTime} · Filament: {activeMachine.education.filamentKg} · Samling: {activeMachine.education.buildTime}</p>
                  <p className="mt-1 text-xs text-slate-500">Estimater for basisudgaven; variant, printerprofil og erfaring påvirker forbruget og tiden.</p>
                </section>
                {/* Direct Docs Buttons */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <a
                    href={
                      activeId === "conveyor" && config.conveyor.variant === "heavy_duty"
                        ? `${BLOB}/machines/02_modular_conveyor/05_assembly_guide/samleguide_heavy_duty.pdf`
                        : activeMachine.guideUrl
                    }
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center justify-between rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm font-semibold text-amber-700 transition hover:bg-amber-500/20 dark:text-amber-300"
                  >
                    <span className="flex items-center gap-2">
                      <FileText className="h-4 w-4" />
                      {activeId === "conveyor" && config.conveyor.variant === "heavy_duty"
                        ? "Samleguide Heavy-Duty (PDF)"
                        : "Samleguide (IKEA PDF)"}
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

                  {/* Live Price Strip (Synced 1:1 with BOM Table below) */}
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3">
                    <div>
                      <div className="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                        {priceMode === "lab" ? "Ca. pris for 1 studerende (dansk webshop)" : "Ca. pris pr. sæt ved klassesæt (10+ stk. / bulk)"}
                      </div>
                      <div className="flex items-baseline gap-2">
                        <motion.span
                          key={Math.round(bomTotalInc)}
                          initial={{ opacity: 0, y: -6 }}
                          animate={{ opacity: 1, y: 0 }}
                          className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-300"
                        >
                          ~{Math.round(bomTotalInc)} kr.
                        </motion.span>
                        <span className="text-xs text-slate-600 dark:text-slate-400">
                          inkl. moms (~{Math.round(bomTotalEx)} kr. ekskl.)
                        </span>
                      </div>
                    </div>
                    <button onClick={shareConfig} className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/30 px-3.5 py-2 text-xs font-bold cursor-pointer"><Share2 className="h-4 w-4" />{shared ? "Link kopieret!" : "Del opsætning"}</button>
                    {shareError && <p role="alert" className="text-xs text-red-600">{shareError}</p>}
                    <a
                      href="#indkoebsliste"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-emerald-500"
                    >
                      Se komponentliste ↓
                    </a>
                  </div>

                  {/* Options Panel per Machine */}
                  <div className="mt-6 space-y-4">
                    <div className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Tilpas din konfiguration (opdaterer 3D-billede &amp; indkøbsliste)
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
                              badge="0 alu"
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
                              badge="~69 kr."
                            />
                            <OptionCard
                              selected={config.delta.tool === "pen"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, delta: { ...c.delta, tool: "pen" } }))
                              }
                              title="Pen / Plotter-holder"
                              subtitle="DELTA_16 · Ø10–12 mm tusch til kinematik-lab"
                              badge="~19 kr."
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
                                    title="24 V Lab-ejektor (sugekop + slange)"
                                    subtitle="Til eksist. trykluft-ejektor (ny ejektor +300 kr.)"
                                    badge="~49 kr."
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
                                    badge="~95 kr."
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
                          delta="+49 kr."
                        />
                      </div>
                    )}

                    {activeId === "scara" && (
                      <div className="space-y-4">
                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            1. Udgave / Nyttelast
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <OptionCard
                              selected={config.scara.variant === "standard"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, variant: "standard" } }))
                              }
                              title="Standard (250–500 g)"
                              subtitle="2020 glidevogn · 2× MG996R · SG90 griber"
                              badge="Basis"
                            />
                            <OptionCard
                              selected={config.scara.variant === "heavy_duty"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, variant: "heavy_duty" } }))
                              }
                              title="Heavy Duty (1,5–2,0 kg)"
                              subtitle="MGN12H stålskinne · 2× DS3218 · MG996R griber"
                              badge={priceMode === "student" ? "+302 kr." : "+425 kr."}
                            />
                          </div>
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            2. Værktøj på J4-flange (32×18 mm — 100 % Delta-kompatibel)
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <OptionCard
                              selected={config.scara.tool === "gripper"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, tool: "gripper" } }))
                              }
                              title={
                                config.scara.variant === "heavy_duty"
                                  ? "MG996R Heavy Griber"
                                  : "SG90 Parallelgriber"
                              }
                              subtitle={
                                config.scara.variant === "heavy_duty"
                                  ? "Forstærket SCARA_HD_07 til 1,5–2,0 kg emner"
                                  : "Standard SCARA_07/08 til Ø34 mm pucks"
                              }
                              badge="Standard"
                            />
                            <OptionCard
                              selected={config.scara.tool === "suction"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, tool: "suction" } }))
                              }
                              title="Sugekop-adapter"
                              subtitle="DELTA_12 + 5 V pumpe & M5 silikonesugekop"
                              badge={priceMode === "student" ? "~75 kr." : "~95 kr."}
                            />
                            <OptionCard
                              selected={config.scara.tool === "magnet"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, tool: "magnet" } }))
                              }
                              title="Elektromagnet (P20/15)"
                              subtitle="DELTA_15 · 5 V / 24 V løftemagnet til metal"
                              badge={priceMode === "student" ? "~55 kr." : "~69 kr."}
                            />
                            <OptionCard
                              selected={config.scara.tool === "pen"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, tool: "pen" } }))
                              }
                              title="Pen / Plotter-holder"
                              subtitle="DELTA_16 · Ø10–12 mm tusch til 2D-kinematik"
                              badge={priceMode === "student" ? "~15 kr." : "~19 kr."}
                              badgeGreen
                            />
                          </div>
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            3. Strømforsyning, Netværk &amp; PLC (tilvalg)
                          </div>
                          <div className="space-y-2">
                            <ToggleRow
                              checked={config.scara.psu12v}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, psu12v: v } }))
                              }
                              title="12 V / 3 A Strømforsyning (hvis du ikke har lab-PSU)"
                              subtitle="Udelades hvis robotten forsynes fra værkstedets 12 V / 24 V strømforsyning"
                              delta={priceMode === "student" ? "+79 kr." : "+119 kr."}
                            />
                            <ToggleRow
                              checked={config.scara.w5500}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, w5500: v } }))
                              }
                              title="W5500 Ethernet LAN-modul (kablet Modbus TCP)"
                              subtitle="Udelades hvis ESP32 kører WiFi Teach & Play eller USB Serial"
                              delta={priceMode === "student" ? "+35 kr." : "+49 kr."}
                            />
                            <ToggleRow
                              checked={config.scara.plc24v}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, scara: { ...c.scara, plc24v: v } }))
                              }
                              title="24 V PLC Side-udvidelse (PC817 optokobler)"
                              subtitle="Boltes direkte på SCARA_09's +Y side-interface (2× M3 @ 40 mm C-C)"
                              delta={priceMode === "student" ? "+35 kr." : "+49 kr."}
                            />
                          </div>
                        </div>
                      </div>
                    )}

                    {activeId === "stewart" && (
                      <div className="space-y-4">
                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            1. Aktuator-type (6-DOF Parallel Hexapod)
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <OptionCard
                              selected={config.stewart.mode === "linear_ups"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  stewart: { ...c.stewart, mode: "linear_ups" },
                                }))
                              }
                              title="6-UPS Lineær (PI-type · 3–5 kg)"
                              subtitle="6× teleskopiske lineære aktuatorer + 12× kardan-clevis (selvlåsende)"
                              badge={priceMode === "student" ? "~1.365 kr." : "~1.790 kr."}
                            />
                            <OptionCard
                              selected={config.stewart.mode === "servo_rus"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  stewart: { ...c.stewart, mode: "servo_rus" },
                                }))
                              }
                              title="6-RUS Servo (6× MG996R · Hurtig)"
                              subtitle="Hurtig respons til bølgekompensering · 12× POS3 kugleled"
                              badge={priceMode === "student" ? "~815 kr." : "~1.085 kr."}
                              badgeGreen
                            />
                          </div>
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            2. Sensor &amp; Netværk
                          </div>
                          <div className="space-y-2">
                            <ToggleRow
                              checked={config.stewart.imu}
                              onChange={(v) =>
                                updateConfig((c) => ({
                                  ...c,
                                  stewart: { ...c.stewart, imu: v },
                                }))
                              }
                              title="MPU6050 6-DOF IMU aktiv bølgekompensering"
                              subtitle="50 Hz I2C IMU (0x68) midt i STEW_01 til maritim horisont-stabilisering"
                              delta={priceMode === "student" ? "+25 kr." : "+35 kr."}
                            />
                            <ToggleRow
                              checked={config.stewart.w5500}
                              onChange={(v) =>
                                updateConfig((c) => ({
                                  ...c,
                                  stewart: { ...c.stewart, w5500: v },
                                }))
                              }
                              title="W5500 Ethernet LAN"
                              subtitle="Kablet Modbus TCP (port 502, Holding Regs 40001–40010) til Siemens/WAGO PLC"
                              delta={priceMode === "student" ? "+35 kr." : "+49 kr."}
                            />
                          </div>
                        </div>
                      </div>
                    )}

                    {activeId === "asrs" && (
                      <div className="space-y-4">
                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            1. Energikæde, Netværk, Sensor &amp; Forsyning
                          </div>
                          <div className="space-y-2">
                            <ToggleRow
                              checked={config.asrs.igusChain}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, asrs: { ...c.asrs, igusChain: v } }))
                              }
                              title="Ægte Igus E2 micro R18 e-chain"
                              subtitle="Erstatter 3D-printede kædeled · 1:1 drop-in på CAD-flanger (Serie 045/06, 0,55 m)"
                              delta="+140 kr."
                            />
                            <ToggleRow
                              checked={config.asrs.w5500}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, asrs: { ...c.asrs, w5500: v } }))
                              }
                              title="W5500 Ethernet LAN"
                              subtitle="Kablet Modbus TCP (port 502) uden WiFi-støj i klasselokale"
                              delta="+35 kr."
                            />
                            <ToggleRow
                              checked={config.asrs.tofSlotCheck}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, asrs: { ...c.asrs, tofSlotCheck: v } }))
                              }
                              title="VL53L0X ToF pladstjek"
                              subtitle="Laser-sensor på kran tjekker tom reolplads før indføring"
                              delta={priceMode === "student" ? "+35 kr." : "+45 kr."}
                            />
                            <ToggleRow
                              checked={config.asrs.psu12v}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, asrs: { ...c.asrs, psu12v: v } }))
                              }
                              title="12 V / 3 A SELV strømforsyning"
                              subtitle="Ekstern CE-godkendt 36 W PSU (udelades ved lab-PSU)"
                              delta={priceMode === "student" ? "+79 kr." : "+119 kr."}
                            />
                          </div>
                        </div>
                      </div>
                    )}

                    {activeId === "hexapod" && (
                      <div className="space-y-4">
                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            1. Udgave / Nyttelast (4 modulære platforme)
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <OptionCard
                              selected={config.hexapod.variant === "mini"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, variant: "mini", underPayload: "none" },
                                }))
                              }
                              title="Kompakt (MG90S)"
                              subtitle="Ø 320 mm · 18× MG90S · 4 PETG-plader · lab-PSU"
                              badge={`0,3 kg · ${priceMode === "student" ? "~680 kr." : "~945 kr."}`}
                              badgeGreen
                            />
                            <OptionCard
                              selected={config.hexapod.variant === "heavy"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, variant: "heavy", underPayload: "none" },
                                }))
                              }
                              title="Heavy (MG996R)"
                              subtitle="Ø520 mm fodcirkel (Ø211 chassis) · 18× MG996R · 12× 625ZZ"
                              badge={`1,2 kg · ${priceMode === "student" ? "~1.375 kr." : "~1.840 kr."}`}
                            />
                            <OptionCard
                              selected={config.hexapod.variant === "carrier"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, variant: "carrier" },
                                }))
                              }
                              title="Carrier 3:1 (18× DS3218)"
                              subtitle="Z=330 mm · Ø264 åben ring · 14T:42T gear · 275 mm ben"
                              badge={`2–3 kg · ${priceMode === "student" ? "~1.740 kr." : "~2.310 kr."}`}
                            />
                            <OptionCard
                              selected={config.hexapod.variant === "tank"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, variant: "tank" },
                                }))
                              }
                              title="Tank T8-Spindel (NEMA 17)"
                              subtitle="6× sving-servoer + 6× NEMA 17 T8×2 (24 V) · 0 W holdevarme"
                              badge={`10–15 kg · ${priceMode === "student" ? "~2.175 kr." : "~2.915 kr."}`}
                            />
                          </div>
                        </div>

                        <AnimatePresence>
                          {(config.hexapod.variant === "carrier" || config.hexapod.variant === "tank") && (
                            <motion.div
                              initial={{ opacity: 0, height: 0 }}
                              animate={{ opacity: 1, height: "auto" }}
                              exit={{ opacity: 0, height: 0 }}
                              className="overflow-hidden"
                            >
                              <div className="rounded-2xl border border-amber-500/30 bg-amber-500/5 p-3 space-y-2.5">
                                <div className="text-xs font-semibold text-amber-600 dark:text-amber-300">
                                  2. Under-bug Payload (kompatibel med både Carrier 3:1 &amp; Tank T8)
                                </div>
                                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                                  <OptionCard
                                    selected={config.hexapod.underPayload === "none"}
                                    onClick={() =>
                                      updateConfig((c) => ({
                                        ...c,
                                        hexapod: { ...c.hexapod, underPayload: "none" },
                                      }))
                                    }
                                    title="Ingen"
                                    subtitle="Standard Carrier/Tank med Z=330 mm frihøjde"
                                    badge="Basis"
                                  />
                                  <OptionCard
                                    selected={config.hexapod.underPayload === "delta"}
                                    onClick={() =>
                                      updateConfig((c) => ({
                                        ...c,
                                        hexapod: { ...c.hexapod, underPayload: "delta" },
                                      }))
                                    }
                                    title="Delta (~95–125 mm Z-slag)"
                                    subtitle="Pakke 3 på 3× 48 mm drop-standoffs (Z_DELTA_TOP = 282 mm)"
                                    badge={priceMode === "student" ? "+385 kr." : "+525 kr."}
                                    badgeGreen
                                  />
                                  <OptionCard
                                    selected={config.hexapod.underPayload === "dof6"}
                                    onClick={() =>
                                      updateConfig((c) => ({
                                        ...c,
                                        hexapod: { ...c.hexapod, underPayload: "dof6" },
                                      }))
                                    }
                                    title="6-DOF Arm"
                                    subtitle="Inverteret Pakke 1 på HEX_CARRIER_02 (4× M4 @ ±24 mm)"
                                    badge={priceMode === "student" ? "+495 kr." : "+690 kr."}
                                  />
                                  <OptionCard
                                    selected={config.hexapod.underPayload === "stewart"}
                                    onClick={() =>
                                      updateConfig((c) => ({
                                        ...c,
                                        hexapod: { ...c.hexapod, underPayload: "stewart" },
                                      }))
                                    }
                                    title="Stewart 6-DOF på Topdæk"
                                    subtitle="Præcisions-6-DOF (6× M5 @ R=98,5 mm · 117 mm frihøjde)"
                                    badge={priceMode === "student" ? "+595 kr." : "+815 kr."}
                                  />
                                </div>
                                <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-[11px] leading-relaxed text-amber-800 dark:text-amber-200">
                                  <strong>Åbent Ø264 mm center &amp; universelt mave-interface:</strong>{" "}
                                  Ved <strong>Delta</strong> udelades mavepladen og <code>DELTA_01</code> hænges under bugen i 3× 48 mm drop-standoffs (<code>R=125 mm</code>, <code>Z_DELTA_TOP=282 mm</code>) for ~95–125 mm kollisionsfri Z-vandring. Ved <strong>6-DOF</strong> (<code>4× M4 @ ±24 mm</code> under bugen) og <strong>Stewart 6-DOF</strong> (<strong>ovenpå</strong> <code>HEX_CARRIER_02</code>, <code>6× M5 @ R=98,5 mm</code> til aktiv 6-DOF stabilisering) bruges mave-/toppladen <code>HEX_CARRIER_02</code>. Tank kører <strong>6× sving-servoer + 6× NEMA 17 T8×2</strong> (24 V). Plade 1/1B kræver 220×220 mm printbed.
                                </div>
                              </div>
                            </motion.div>
                          )}
                        </AnimatePresence>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            3. Modulære Tilvalg (Sensorer, Netværk, PLC &amp; Strøm)
                          </div>
                          <div className="space-y-2.5">
                            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                              <OptionCard
                                selected={config.hexapod.frontSensor === "none"}
                                onClick={() =>
                                  updateConfig((c) => ({
                                    ...c,
                                    hexapod: { ...c.hexapod, frontSensor: "none" },
                                  }))
                                }
                                title="Ingen front-sensor"
                                subtitle="Rent chassis uden sensorhoved"
                                badge="0 kr."
                                badgeGreen
                              />
                              <OptionCard
                                selected={config.hexapod.frontSensor === "ultrasonic"}
                                onClick={() =>
                                  updateConfig((c) => ({
                                    ...c,
                                    hexapod: { ...c.hexapod, frontSensor: "ultrasonic" },
                                  }))
                                }
                                title="HC-SR04P Ultralyd"
                                subtitle="Ø16 mm øjne · 3,3 V-kompatibel"
                                badge={priceMode === "student" ? "+19 kr." : "+29 kr."}
                              />
                              <OptionCard
                                selected={config.hexapod.frontSensor === "tof"}
                                onClick={() =>
                                  updateConfig((c) => ({
                                    ...c,
                                    hexapod: { ...c.hexapod, frontSensor: "tof" },
                                  }))
                                }
                                title="VL53L0X Laser ToF"
                                subtitle="Præcis I2C 0x29 laser-afstand"
                                badge={priceMode === "student" ? "+39 kr." : "+69 kr."}
                              />
                            </div>

                            <ToggleRow
                              checked={config.hexapod.imu}
                              onChange={(v) =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, imu: v },
                                }))
                              }
                              title="MPU6050 6-DOF IMU (I2C 0x68)"
                              subtitle="Aktiv pitch/roll selv-nivellering på skråt og ujævnt underlag"
                              delta={priceMode === "student" ? "+25 kr." : "+35 kr."}
                            />

                            <ToggleRow
                              checked={config.hexapod.w5500}
                              onChange={(v) =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, w5500: v },
                                }))
                              }
                              title="W5500 LAN (Modbus TCP)"
                              subtitle="Kablet industrielt Ethernet (port 502) til Siemens / WAGO / Codesys PLC"
                              delta={priceMode === "student" ? "+35 kr." : "+49 kr."}
                            />

                            <ToggleRow
                              checked={config.hexapod.plc24v}
                              onChange={(v) =>
                                updateConfig((c) => ({
                                  ...c,
                                  hexapod: { ...c.hexapod, plc24v: v },
                                }))
                              }
                              title="24 V PLC (PC817)"
                              subtitle="4-kanals 24 V→3,3 V galvanisk adskilt PLC-håndtryk (Start/Stop/Klar/Fejl)"
                              delta={priceMode === "student" ? "+35 kr." : "+49 kr."}
                            />

                            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                              <OptionCard
                                selected={config.hexapod.power === "lab"}
                                onClick={() =>
                                  updateConfig((c) => ({
                                    ...c,
                                    hexapod: { ...c.hexapod, power: "lab" },
                                  }))
                                }
                                title={
                                  config.hexapod.variant === "tank"
                                    ? "Lab 24 V + 5 V (Standard)"
                                    : "Lab-PSU (0 kr.)"
                                }
                                subtitle={
                                  config.hexapod.variant === "tank"
                                    ? "Værkstedets 24 V (NEMA 17) + 5 V (servoer)"
                                    : config.hexapod.variant === "carrier"
                                    ? "Anbefalet 6 V / 15–20 A ved 2–3 kg"
                                    : "Bruger værkstedets 5 V forsyning"
                                }
                                badge="0 kr."
                                badgeGreen
                              />
                              <OptionCard
                                selected={config.hexapod.power === "psu5v"}
                                onClick={() =>
                                  updateConfig((c) => ({
                                    ...c,
                                    hexapod: { ...c.hexapod, power: "psu5v" },
                                  }))
                                }
                                title={
                                  config.hexapod.variant === "tank"
                                    ? "24 V / 5 A PSU + 5 V UBEC"
                                    : "5 V / 10 A PSU"
                                }
                                subtitle={
                                  config.hexapod.variant === "tank"
                                    ? "120 W motor-PSU + 5 V UBEC til 6× servoer"
                                    : config.hexapod.variant === "carrier"
                                    ? "6 V/15–20 A el. dual 5 V/10 A anbefales"
                                    : "Kablet strømforsyning (50 W)"
                                }
                                badge={
                                  config.hexapod.variant === "tank"
                                    ? priceMode === "student"
                                      ? "+195 kr."
                                      : "+259 kr."
                                    : priceMode === "student"
                                    ? "+115 kr."
                                    : "+150 kr."
                                }
                              />
                              <OptionCard
                                selected={config.hexapod.power === "lipo2s"}
                                onClick={() =>
                                  updateConfig((c) => ({
                                    ...c,
                                    hexapod: { ...c.hexapod, power: "lipo2s" },
                                  }))
                                }
                                title={
                                  config.hexapod.variant === "tank"
                                    ? "6S/3S LiPo + 5 V UBEC"
                                    : "2S LiPo + Step-Down"
                                }
                                subtitle={
                                  config.hexapod.variant === "tank"
                                    ? "Trådløs 3S–6S (11–24 V) + 5 V/5 A UBEC"
                                    : "Trådløs drift (2× 5 V/5 A UBEC)"
                                }
                                badge={
                                  config.hexapod.variant === "tank"
                                    ? priceMode === "student"
                                      ? "+215 kr."
                                      : "+289 kr."
                                    : priceMode === "student"
                                    ? "+135 kr."
                                    : "+179 kr."
                                }
                              />
                            </div>
                          </div>
                        </div>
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
                              badge="~95 kr."
                            />
                            <OptionCard
                              selected={config.dof6.tool === "pen"}
                              onClick={() =>
                                updateConfig((c) => ({ ...c, dof6: { ...c.dof6, tool: "pen" } }))
                              }
                              title="Pen / Kalibrator"
                              subtitle="DOF6_OPT_02 TCP-pind"
                              badge="~19 kr."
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
                          delta="+49 kr."
                        />
                      </div>
                    )}

                    {activeId === "conveyor" && (
                      <div className="space-y-4">
                        <p className="text-xs text-slate-500">AAMS skole-genbrug (uden ny motor/alu): ~170 kr. inkl. moms.</p>
                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            1. Udgave / Drivlinje
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <OptionCard
                              selected={config.conveyor.variant === "standard"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  conveyor: { ...c.conveyor, variant: "standard" },
                                }))
                              }
                              title="Standard Rev L1 (Direkte 1:1 · 1 kg)"
                              subtitle="Forstærkede CONV_06 øjer, M3 møtriklommer, M3×16 trækstrammer & CONV_15 tværstivere"
                              badge="Basis"
                              badgeGreen
                            />
                            <OptionCard
                              selected={config.conveyor.variant === "heavy_duty"}
                              onClick={() =>
                                updateConfig((c) => ({
                                  ...c,
                                  conveyor: { ...c.conveyor, variant: "heavy_duty" },
                                }))
                              }
                              title="Heavy Duty 3:1 Gear (3–5 kg)"
                              subtitle="17T:51T lukket 3:1 gearkasse (CONV_HD_06 + 5× 608ZZ + Ø8×125 D-aksel), Ø3 mm kædeled & fuld glidebund"
                              badge={priceMode === "student" ? "+145 kr." : "+218 kr."}
                            />
                          </div>
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">2. Modulær Båndlængde</div>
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
                                badge={
                                  len === "300"
                                    ? "Basis"
                                    : len === "450"
                                    ? (priceMode === "student" ? "+32,50 kr." : "+55 kr.")
                                    : (priceMode === "student" ? "+65 kr." : "+110 kr.")
                                }
                              />
                            ))}
                          </div>
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            3. Aktiv Sortering (tilvalg)
                          </div>
                          <ToggleRow
                            checked={config.conveyor.diverter}
                            onChange={(v) =>
                              updateConfig((c) => ({ ...c, conveyor: { ...c.conveyor, diverter: v } }))
                            }
                            title="MG996R Sorterings-Diverter (CONV_OPT_05)"
                            subtitle="Aktiv metalgear-sorteringsarm (~10 kg·cm) på 25T alu-skivehorn (Ø25×3 mm) & 22° sidesliske"
                            delta={priceMode === "student" ? "+109 kr." : "+165 kr."}
                          />
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            4. Sensorik (M12 &amp; TCS34725 indgår i CONV_07 basis — tilvalg af ekstra beslag/sensorer)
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
                              title="M12 Induktiv Metalsensor — Ekstra 2020-beslag (CONV_OPT_01)"
                              subtitle="LJ12A3-4-Z/BX M12 indgår allerede i CONV_07 basis-kittet (412 / 759 kr.) · tilføjer separat 2020-beslag (.stl)"
                              delta="Inkl. i basis"
                            />
                            <ToggleRow
                              checked={config.conveyor.sensors.colorTcs}
                              onChange={(v) =>
                                updateConfig((c) => ({
                                  ...c,
                                  conveyor: { ...c.conveyor, sensors: { ...c.conveyor.sensors, colorTcs: v } },
                                }))
                              }
                              title="TCS34725 RGB Farvesensor — Ekstra 2020-beslag (CONV_OPT_02)"
                              subtitle="TCS34725 I2C indgår allerede i CONV_07 basis-kittet (412 / 759 kr.) · tilføjer separat 2020-beslag (.stl)"
                              delta="Inkl. i basis"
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
                              delta={priceMode === "student" ? "+39 kr." : "+49 kr."}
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
                              delta={priceMode === "student" ? "+19 kr." : "+29 kr."}
                            />
                          </div>
                        </div>

                        <div>
                          <div className="mb-2 text-xs font-semibold">
                            5. Strømforsyning, Netværk &amp; PLC (tilvalg)
                          </div>
                          <div className="space-y-2">
                            <ToggleRow
                              checked={config.conveyor.psu12v}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, conveyor: { ...c.conveyor, psu12v: v } }))
                              }
                              title="12 V / 3 A Strømforsyning (hvis du ikke har lab-PSU)"
                              subtitle="Udelades hvis båndet forsynes fra værkstedets 12 V / 24 V strømforsyning"
                              delta={priceMode === "student" ? "+95 kr." : "+139 kr."}
                            />
                            <ToggleRow
                              checked={config.conveyor.w5500}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, conveyor: { ...c.conveyor, w5500: v } }))
                              }
                              title="W5500 SPI-LAN Hardware-udvidelse (v1.1 Ethernet-lab)"
                              subtitle="VSPI klargjort på GPIO 18/19/23/5/4 til 3. sem. netværksøvelser (v1.0 kører USB-C 921600 baud)"
                              delta={priceMode === "student" ? "+39 kr." : "+49 kr."}
                            />
                            <ToggleRow
                              checked={config.conveyor.plc24v}
                              onChange={(v) =>
                                updateConfig((c) => ({ ...c, conveyor: { ...c.conveyor, plc24v: v } }))
                              }
                              title="24 V PLC Side-udvidelse (PC817 optokobler)"
                              subtitle="Boltes på CONV_09 til direkte 24 V I/O fra Siemens / WAGO PLC"
                              delta={priceMode === "student" ? "+39 kr." : "+59 kr."}
                            />
                          </div>
                        </div>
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

                  {/* Smart Engineering Tips */}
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
            </div>

            {/* FULL-WIDTH CONSOLIDATED BOM & SUPPLIER TABLE */}
            <div id="indkoebsliste" className="bom-deferred">
              <BomTable machineId={activeId} machineTitle={activeMachine.title} lines={bomLines} />
            </div>
          </motion.div>
        </AnimatePresence>
      </main>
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
