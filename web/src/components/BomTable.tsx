import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Copy, ExternalLink, Package, Store } from "lucide-react";
import { SUPPLIERS, type BomLine, type SupplierKey } from "../data/bom";

interface Props {
  machineTitle: string;
  lines: BomLine[];
}

export default function BomTable({ machineTitle, lines }: Props) {
  const [copied, setCopied] = useState(false);

  const grouped = useMemo(() => {
    const map = new Map<SupplierKey, { count: number; totalInc: number }>();
    for (const line of lines) {
      const cur = map.get(line.supplier) ?? { count: 0, totalInc: 0 };
      cur.count += 1;
      cur.totalInc += line.priceIncVat;
      map.set(line.supplier, cur);
    }
    return Array.from(map.entries());
  }, [lines]);

  const totalInc = useMemo(
    () => lines.reduce((acc, l) => acc + l.priceIncVat, 0),
    [lines]
  );
  const totalEx = totalInc / 1.25;

  function copyBom() {
    const header = `Komponent\tAntal\tLeverandør\tCa. pris inkl. moms (DKK)\tLink`;
    const rows = lines.map((l) => {
      const sup = SUPPLIERS[l.supplier];
      const urls = l.links?.length
        ? l.links.map((lk) => `${lk.label}: ${sup.searchUrl(lk.query)}`).join(" | ")
        : sup.searchUrl(l.searchQuery);
      return `${l.name} (${l.spec})\t${l.qty}\t${sup.name}\t${Math.round(l.priceIncVat)} kr.\t${urls}`;
    });
    const text = [
      `# Indkøbsliste — ${machineTitle}`,
      header,
      ...rows,
      `TOTAL\t\t\t${Math.round(totalInc)} kr. inkl. moms (${Math.round(totalEx)} kr. ekskl.)`,
    ].join("\n");
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <section className="mt-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-xl shadow-slate-900/5 dark:border-slate-800 dark:bg-slate-900/70">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-sky-600 dark:text-sky-400">
            <Package className="h-4 w-4" />
            Komponent- &amp; Indkøbsliste (opdateres live efter dine tilvalg)
          </div>
          <h3 className="mt-1 text-xl font-extrabold tracking-tight">
            Samlet hos kun {grouped.length} danske leverandører
          </h3>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Vi har samlet elektronik og mekanik så få steder som muligt, så du sparer fragt og hurtigt kan bestille hele sættet.
          </p>
        </div>

        <button
          onClick={copyBom}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2 text-xs font-semibold transition hover:border-sky-500/50 dark:border-slate-800 dark:bg-slate-800 cursor-pointer"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-500" />
              Indkøbsliste kopieret!
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              Kopiér indkøbsliste
            </>
          )}
        </button>
      </div>

      {/* Consolidated Supplier Summary Cards */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {grouped.map(([key, stats]) => {
          const sup = SUPPLIERS[key];
          return (
            <div
              key={key}
              className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-slate-50/80 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/50"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 text-sm font-bold">
                  <Store className="h-4 w-4 shrink-0 text-sky-500" />
                  <span className="truncate">{sup.name}</span>
                </div>
                <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                  {stats.count} {stats.count === 1 ? "linje" : "linjer"} · {sup.tagline}
                </div>
              </div>
              <div className="shrink-0 text-right">
                <div className="text-sm font-extrabold text-emerald-600 dark:text-emerald-400">
                  ~{Math.round(stats.totalInc)} kr.
                </div>
                <div className="text-[10px] text-slate-400">inkl. moms</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Responsive Table */}
      <div className="mt-5 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <th className="py-2.5 pr-4">Komponent</th>
              <th className="py-2.5 px-3">Antal</th>
              <th className="py-2.5 px-3">Hvor kan det købes</th>
              <th className="py-2.5 pl-3 text-right">Ca. pris (inkl. moms)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
            <AnimatePresence initial={false}>
              {lines.map((line) => {
                const sup = SUPPLIERS[line.supplier];
                return (
                  <motion.tr
                    key={line.id}
                    layout
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    className="group transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/40"
                  >
                    <td className="py-3 pr-4">
                      <div className="flex items-center gap-2 font-semibold">
                        <span>{line.name}</span>
                        {line.isAddon && (
                          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-600 dark:text-emerald-300">
                            Tilvalg
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400">
                        {line.spec}
                      </div>
                    </td>
                    <td className="whitespace-nowrap py-3 px-3 text-xs font-medium text-slate-600 dark:text-slate-300">
                      {line.qty}
                    </td>
                    <td className="py-3 px-3">
                      {line.links && line.links.length > 0 ? (
                        <div className="flex flex-wrap items-center gap-1.5">
                          {line.links.map((lk) => (
                            <a
                              key={lk.label}
                              href={sup.searchUrl(lk.query)}
                              target="_blank"
                              rel="noreferrer"
                              title={`Søg "${lk.query}" hos ${sup.name}`}
                              className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold transition hover:brightness-110 ${sup.badgeClass}`}
                            >
                              {sup.name.replace(".dk", "")}: {lk.label}
                              <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          ))}
                        </div>
                      ) : (
                        <a
                          href={sup.searchUrl(line.searchQuery)}
                          target="_blank"
                          rel="noreferrer"
                          className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-semibold transition hover:brightness-110 ${sup.badgeClass}`}
                        >
                          {sup.name}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </td>
                    <td className="whitespace-nowrap py-3 pl-3 text-right font-bold tabular-nums">
                      ~{Math.round(line.priceIncVat)} kr.
                    </td>
                  </motion.tr>
                );
              })}
            </AnimatePresence>
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-slate-200 dark:border-slate-700">
              <td colSpan={3} className="pt-3.5 text-sm font-bold">
                Samlet estimeret indkøbspris ({lines.length} poster)
              </td>
              <td className="pt-3.5 text-right">
                <div className="text-lg font-extrabold text-emerald-600 dark:text-emerald-400 tabular-nums">
                  ~{Math.round(totalInc)} kr. inkl. moms
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 tabular-nums">
                  (~{Math.round(totalEx)} kr. ekskl. moms)
                </div>
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  );
}
