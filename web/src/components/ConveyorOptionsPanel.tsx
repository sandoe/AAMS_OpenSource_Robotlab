import { useId, useMemo, useState } from "react";
import { Check, ChevronDown } from "lucide-react";
import { INITIAL_CONFIG, type ConfigState, type PriceMode } from "../data/machines";
import { buildBomLines } from "../data/bom";

interface ConveyorOptionsPanelProps {
  config: ConfigState["conveyor"];
  priceMode: PriceMode;
  onChange: (next: ConfigState["conveyor"]) => void;
}

type ConveyorConfig = ConfigState["conveyor"];
const base: ConveyorConfig = {
  variant: "standard", length: "300", diverter: false, plc24v: false,
  psu12v: false, w5500: false,
  sensors: { inductiveM12: false, colorTcs: false, tofVl53: false, ultrasonic: false },
};
const v2Base: ConveyorConfig = {
  variant: "v2_gt2", length: "600", diverter: true, plc24v: false,
  psu12v: false, w5500: true,
  sensors: { inductiveM12: true, colorTcs: true, tofVl53: false, ultrasonic: false },
};
const presets: { title: string; subtitle: string; config: ConveyorConfig }[] = [
  { title: "v2 · 500 mm GT2 3:1", subtitle: "Anbefalet · ingen savning af skinner/aksler", config: v2Base },
  { title: "Rev N Simpel Basis", subtitle: "Billigst · 300 mm 1:1 drev", config: base },
  { title: "Rev N PLC & Industri", subtitle: "24 V I/O & Modbus TCP", config: { ...base, length: "450", plc24v: true, w5500: true } },
  { title: "Rev N Heavy Duty 5 kg", subtitle: "3:1 tandhjul til tunge emner", config: { ...base, variant: "heavy_duty", length: "450", diverter: true } },
];
const lengths = {
  "300": { links: 44, alu: 188 },
  "450": { links: 64, alu: 338 },
  "600": { links: 84, alu: 488 },
};
const extrasCount = (c: ConveyorConfig) => [c.diverter, c.psu12v, c.w5500, c.plc24v, ...Object.values(c.sensors)].filter(Boolean).length;
// Skole-genbrug: 300 mm standard-basis fra BOM'en minus NEMA 17 (c-nema) og 2020-alu/mekaniksæt (c-mech).
const REUSED_LINE_IDS = new Set(["c-nema", "c-mech"]);
function schoolReusePrice(priceMode: PriceMode) {
  return buildBomLines("conveyor", { ...INITIAL_CONFIG, conveyor: { ...base, sensors: { ...base.sensors } } }, priceMode)
    .filter(line => !REUSED_LINE_IDS.has(line.id))
    .reduce((sum, line) => sum + line.priceIncVat, 0);
}
function matches(a: ConveyorConfig, b: ConveyorConfig) {
  return a.variant === b.variant && a.length === b.length && a.diverter === b.diverter
    && a.plc24v === b.plc24v && a.psu12v === b.psu12v && a.w5500 === b.w5500
    && (Object.keys(a.sensors) as (keyof ConveyorConfig["sensors"])[]).every(key => a.sensors[key] === b.sensors[key]);
}

function Choice({ selected, onClick, title, subtitle, badge, green = false, toggle = false }: {
  selected: boolean; onClick: () => void; title: string; subtitle?: string;
  badge?: string; green?: boolean; toggle?: boolean;
}) {
  return (
    <button type="button" aria-pressed={selected} onClick={onClick}
      className={`flex h-full w-full items-start gap-2 rounded-xl border p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-500 ${selected
        ? "border-sky-500 bg-sky-50 dark:border-sky-400 dark:bg-sky-500/10"
        : "border-slate-200 bg-white hover:border-sky-300 dark:border-slate-700 dark:bg-slate-900/40 dark:hover:border-sky-600"}`}>
      {toggle && <span aria-hidden="true" className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border ${selected ? "border-sky-500 bg-sky-500 text-white" : "border-slate-300 dark:border-slate-600"}`}>{selected && <Check size={12} />}</span>}
      <span className="min-w-0 flex-1">
        <span className="block text-xs font-semibold leading-5 text-slate-800 dark:text-slate-100">{title}</span>
        {subtitle && <span className="mt-0.5 block text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">{subtitle}</span>}
        {badge && <span className={`mt-2 inline-block rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${green ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>{badge}</span>}
      </span>
    </button>
  );
}

export function ConveyorOptionsPanel({ config, priceMode, onChange }: ConveyorOptionsPanelProps) {
  const activeExtrasCount = extrasCount(config);
  const [extrasOpen, setExtrasOpen] = useState(() => activeExtrasCount > 0);
  const extrasId = useId();
  const price = (student: string, lab: string) => priceMode === "student" ? student : lab;
  const setSensor = (key: keyof ConveyorConfig["sensors"]) => onChange({ ...config, sensors: { ...config.sensors, [key]: !config.sensors[key] } });
  const spec = lengths[config.length];
  const reusePrice = useMemo(() => schoolReusePrice(priceMode), [priceMode]);
  const v2TotalPrice = useMemo(
    () => buildBomLines("conveyor", { ...INITIAL_CONFIG, conveyor: config }, priceMode).reduce((sum, line) => sum + line.priceIncVat, 0),
    [config, priceMode]
  );
  const applyPreset = (preset: ConveyorConfig) => {
    onChange({ ...preset, sensors: { ...preset.sensors } });
    // Vis straks de tilvalg presettet slår til, så brugeren kan se hvad der blev valgt.
    if (extrasCount(preset) > 0) setExtrasOpen(true);
  };

  return <div className="space-y-5">
    <section aria-label="Startpakker">
      <h3 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">1-kliks Startpakker</h3>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {presets.map(preset => <Choice key={preset.title} title={preset.title} subtitle={preset.subtitle}
          selected={matches(config, preset.config)} onClick={() => applyPreset(preset.config)} />)}
      </div>
    </section>

    <div>
      <dl className="grid grid-cols-3 gap-2 rounded-xl bg-slate-100/80 p-2 dark:bg-slate-800/60">
        {(config.variant === "v2_gt2" ? [
          ["Drivlinje", "3:1 GT2 (SF_min 3,37)"],
          ["Kæde & alu", "76+2 led · 2×500 mm usavet"],
          ["Print & aksler", "0-support MK4 · 956 g / M8×130"],
        ] : [
          ["Nyttelast", config.variant === "heavy_duty" ? "3–5 kg (3:1 gear)" : "Op til 1 kg (1:1)"],
          ["Kæde & alu", `${spec.links} led · ${spec.alu} mm alu`],
          ["Print & styrke", "0-support MK4 · FEM OK"],
        ]).map(([label, value]) => <div key={label} className="rounded-lg bg-white p-2 dark:bg-slate-900/60">
          <dt className="text-[10px] text-slate-500 dark:text-slate-400">{label}</dt>
          <dd className="mt-1 text-[11px] font-semibold text-slate-800 dark:text-slate-200">{value}</dd>
        </div>)}
      </dl>
      {config.variant === "v2_gt2" ? (
        <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">Aktuel v2-pris (100 % danske butikker): <strong>{v2TotalPrice.toLocaleString("da-DK")} kr.</strong> ekskl. filament (~{(v2TotalPrice + 149).toLocaleString("da-DK")} kr. inkl. 1 kg PETG).</p>
      ) : (
        <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">Skole-genbrug (genbrugt NEMA 17 + 2020-alu/mekaniksæt): ~{reusePrice.toLocaleString("da-DK")} kr. inkl. moms.</p>
      )}
    </div>

    <section aria-label="Drivlinje & Revision">
      <h3 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Drivlinje &amp; Revision</h3>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        <Choice selected={config.variant === "v2_gt2"} onClick={() => onChange({ ...v2Base })} title="v2 · GT2 3:1 (500 mm)" subtitle="Usavede 2020, M8×130 & fast diverter" badge="Ny v2 · Anbefalet" green />
        <Choice selected={config.variant === "standard"} onClick={() => onChange({ ...config, variant: "standard" })} title="Rev N · Standard (1:1)" subtitle="Op til 1 kg · støttefri PETG" badge="Legacy Rev N" />
        <Choice selected={config.variant === "heavy_duty"} onClick={() => onChange({ ...config, variant: "heavy_duty" })} title="Rev N · Heavy Duty 3:1" subtitle="3–5 kg · 17T:51T gearkasse" badge={price("+145 kr.", "+218 kr.")} />
      </div>
    </section>
    {config.variant === "v2_gt2" ? (
      <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs leading-relaxed text-emerald-900 dark:text-emerald-200">
        <strong>v2 Sikkerheds- &amp; Basisramme:</strong> 2× usavede 500 mm 20×20 V-Slot (C=480 mm), 2× stationære ISO 4014 M8×130 bolte m. 4× 608ZZ, GT2-20T → GT2-210 → 60T remdrev, <strong>fuldt fingersikkert GT2-remskjold + ventileret NEMA 17-motorskjold</strong> (ISO 13857) og StallGuard4 blokeringsstop. Sensorer &amp; diverter kan vælges til og fra herunder — prisen opdateres live.
      </div>
    ) : (
      <section aria-label="Båndlængde">
        <h3 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Båndlængde</h3>
        <div className="grid grid-cols-3 gap-2">
          {(["300", "450", "600"] as const).map(length => <Choice key={length} selected={config.length === length} onClick={() => onChange({ ...config, length })} title={`${length} mm`} subtitle={`${lengths[length].links} led`} green={length === "300"} badge={length === "300" ? "Basis" : length === "450" ? price("+32,50 kr.", "+55 kr.") : price("+65 kr.", "+110 kr.")} />)}
        </div>
      </section>
    )}
    <section aria-label="Aktiv sortering">
      <h3 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Aktiv sortering</h3>
      <Choice toggle selected={config.diverter} onClick={() => onChange({ ...config, diverter: !config.diverter })} title="MG996R Sorterings-arm" subtitle={config.variant === "v2_gt2" ? "Aktiv udskydning, 22° sidesliske & separat 6 V buck" : "Aktiv udskydning & 22° sidesliske"} badge={config.variant === "v2_gt2" ? "+120 kr." : price("+109 kr.", "+165 kr.")} />
    </section>

    <section className="rounded-xl border border-slate-200 dark:border-slate-700">
      <button type="button" aria-expanded={extrasOpen} aria-controls={extrasId} onClick={() => setExtrasOpen(open => !open)} className="flex w-full items-center gap-2 rounded-xl p-3 text-left transition-colors hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-500 dark:hover:bg-slate-800/50">
        <span className="flex-1 text-xs font-semibold text-slate-700 dark:text-slate-200">Sensorer, Strøm & PLC</span>
        <span className="rounded-full bg-sky-50 px-2 py-1 text-[10px] font-medium tabular-nums text-sky-700 dark:bg-sky-500/10 dark:text-sky-300">{activeExtrasCount > 0 ? `${activeExtrasCount} aktive` : "Valgfri tilvalg"}</span>
        <ChevronDown aria-hidden="true" size={16} className={`shrink-0 text-slate-500 dark:text-slate-400 transition-transform ${extrasOpen ? "rotate-180" : ""}`} />
      </button>
      <div id={extrasId} hidden={!extrasOpen} className="space-y-4 border-t border-slate-200 p-3 dark:border-slate-700">
        <div>
          <h4 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Ekstra sensorer & 24 V / LAN</h4>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <Choice toggle selected={config.sensors.tofVl53} onClick={() => setSensor("tofVl53")} title="VL53L0X Laser-højdesensor" badge={price("+39 kr.", "+49 kr.")} />
            <Choice toggle selected={config.sensors.ultrasonic} onClick={() => setSensor("ultrasonic")} title="HC-SR04P Ultralydssensor" badge={price("+19 kr.", "+29 kr.")} />
            <Choice toggle selected={config.psu12v} onClick={() => onChange({ ...config, psu12v: !config.psu12v })} title="12 V / 3 A Strømforsyning" badge={price("+95 kr.", "+139 kr.")} />
            <Choice toggle selected={config.w5500} onClick={() => onChange({ ...config, w5500: !config.w5500 })} title="W5500 Ethernet LAN" badge={price("+39 kr.", "+49 kr.")} />
            <Choice toggle selected={config.plc24v} onClick={() => onChange({ ...config, plc24v: !config.plc24v })} title="24 V PLC Optokobler" badge={price("+39 kr.", "+59 kr.")} />
          </div>
        </div>
        <div>
          {config.variant === "v2_gt2" ? (
            <>
              <h4 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Portal-sensorer (V2_11)</h4>
              <div className="grid grid-cols-2 gap-2">
                <Choice toggle selected={config.sensors.inductiveM12} onClick={() => setSensor("inductiveM12")} title="LJ12A3 M12 Metalsensor" subtitle="Induktiv NPN + 5× M6 stålskiver" badge="+65 kr." />
                <Choice toggle selected={config.sensors.colorTcs} onClick={() => setSensor("colorTcs")} title="TCS34725 Farvesensor (RGB)" subtitle="I2C farvegenkendelse" badge="+45 kr." />
              </div>
            </>
          ) : (
            <>
              <h4 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Ekstra 2020-beslag <span className="font-normal text-slate-500 dark:text-slate-400">(0 kr. — M12 &amp; TCS34725 indgår allerede i basis)</span></h4>
              <div className="grid grid-cols-2 gap-2">
                <Choice toggle selected={config.sensors.inductiveM12} onClick={() => setSensor("inductiveM12")} title="M12 Metalsensor-beslag" badge="0 kr. · STL" />
                <Choice toggle selected={config.sensors.colorTcs} onClick={() => setSensor("colorTcs")} title="TCS34725 Farvesensor-beslag" badge="0 kr. · STL" />
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  </div>;
}
