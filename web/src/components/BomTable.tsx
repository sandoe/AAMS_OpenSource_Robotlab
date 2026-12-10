import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Check,
  Copy,
  Download,
  ExternalLink,
  Package,
  ShoppingCart,
  Store,
} from "lucide-react";
import { SUPPLIERS, type BomLine, type SupplierKey } from "../data/bom";
import { build3dekspertenCartUrl } from "../data/cotsCatalog";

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

  const cartUrl3de = useMemo(() => {
    const items = lines
      .filter((l) => l.supplier === "3deksperten" && l.cartItems?.length)
      .flatMap((l) => l.cartItems!);
    return build3dekspertenCartUrl(items);
  }, [lines]);

  function getLineUrls(l: BomLine): string {
    const sup = SUPPLIERS[l.supplier];
    return l.links?.length
      ? l.links.map((lk) => `${lk.label}: ${lk.url ?? sup.searchUrl(lk.query)}`).join(" | ")
      : l.url ?? sup.searchUrl(l.searchQuery);
  }

  function copyBom() {
    const header = `Komponent\tAntal\tLeverandør\tPris inkl. moms (DKK)\tDirekte Link`;
    const rows = lines.map((l) => {
      const sup = SUPPLIERS[l.supplier];
      return `${l.name} (${l.spec})\t${l.qty}\t${sup.name}\t${Math.round(l.priceIncVat)} kr.\t${getLineUrls(l)}`;
    });
    const text = [
      `# Indkøbsliste — ${machineTitle}`,
      `# AAMS Fælles Standard-Lager · Direkte produktlinks · Live DK-priser tjekket 10/12-2026`,
      header,
      ...rows,
      `TOTAL\t\t\t${Math.round(totalInc)} kr. inkl. moms (${Math.round(totalEx)} kr. ekskl.)`,
    ].join("\n");
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  function downloadCsv() {
    const esc = (val: string | number) => `"${String(val).replace(/"/g, '""')}"`;
    const header = [
      "Komponent",
      "Spec",
      "Antal",
      "Leverandør",
      "Pris inkl. moms (DKK)",
      "Direkte Link",
    ];
    const rows = lines.map((l) => {
      const sup = SUPPLIERS[l.supplier];
      return [
        l.name,
        l.spec,
        l.qty,
        sup.name,
        Math.round(l.priceIncVat),
        getLineUrls(l),
      ];
    });
    const csv =
      "\uFEFF" +
      [header, ...rows].map((row) => row.map(esc).join(",")).join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const slug = machineTitle
      .toLowerCase()
      .replace(/[^a-z0-9æøå]+/gi, "-")
      .replace(/^-|-$/g, "");
    const a = document.createElement("a");
    a.href = url;
    a.download = `indkoebsliste-${slug || "aams"}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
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
            AAMS Fælles Standard-Lager · Direkte produktlinks · Live DK-priser tjekket 10/12-2026
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {cartUrl3de && (
            <a
              href={cartUrl3de}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-md shadow-emerald-600/20 transition hover:bg-emerald-500 active:scale-[0.99]"
            >
              <ShoppingCart className="h-3.5 w-3.5" />
              Læg alt i 3DEksperten-kurv (1 klik)
            </a>
          )}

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

          <button
            onClick={downloadCsv}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2 text-xs font-semibold transition hover:border-sky-500/50 dark:border-slate-800 dark:bg-slate-800 cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            Download CSV
          </button>
        </div>
      </div>

      {/* Consolidated Supplier Summary Cards */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {grouped.map(([key, stats]) => {
          const sup = SUPPLIERS[key];
          return (
            <div
              key={key}
              className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200/80 bg-slate-50/80 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/50"
            >
              <div className="flex items-center justify-between gap-3">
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
                    {Math.round(stats.totalInc)} kr.
                  </div>
                  <div className="text-[10px] text-slate-400">inkl. moms</div>
                </div>
              </div>

              {key === "3deksperten" && cartUrl3de && (
                <a
                  href={cartUrl3de}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white shadow-sm shadow-emerald-600/20 transition hover:bg-emerald-500"
                >
                  <ShoppingCart className="h-3.5 w-3.5" />
                  Læg alt i 3DEksperten-kurv (1 klik)
                </a>
              )}

              {key === "bitbyg" && (
                <div className="space-y-1.5">
                  <a
                    href="https://bitbyg.dk/cart/"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-sky-500/35 bg-sky-500/10 px-3 py-1.5 text-xs font-semibold text-sky-700 transition hover:bg-sky-500/20 dark:text-sky-300"
                  >
                    <ShoppingCart className="h-3.5 w-3.5" />
                    Åbn BitByg-kurv
                    <ExternalLink className="h-3 w-3" />
                  </a>
                  <p className="text-[11px] leading-snug text-slate-500 dark:text-slate-400">
                    BitByg blokerer eksterne 1-klik kurv-links — klik på hvert direkte varelink nedenfor og tryk Tilføj til kurv.
                  </p>
                </div>
              )}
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
              <th className="py-2.5 pl-3 text-right">Pris (inkl. moms)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
            <AnimatePresence initial={false}>
              {lines.map((line) => {
                const sup = SUPPLIERS[line.supplier];
                const rowCartUrl3de =
                  line.supplier === "3deksperten" && line.cartItems?.length
                    ? build3dekspertenCartUrl(line.cartItems)
                    : null;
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
                      <div className="flex flex-wrap items-center gap-1.5">
                        {rowCartUrl3de && (
                          <a
                            href={rowCartUrl3de}
                            target="_blank"
                            rel="noopener noreferrer"
                            title="Læg denne post direkte i 3DEksperten-indkøbskurven"
                            className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow-sm shadow-emerald-600/20 transition hover:bg-emerald-500"
                          >
                            <ShoppingCart className="h-3 w-3" />
                            Læg i kurv
                          </a>
                        )}
                        {line.links && line.links.length > 0 ? (
                          line.links.map((lk) => (
                            <a
                              key={lk.label}
                              href={lk.url ?? sup.searchUrl(lk.query)}
                              target="_blank"
                              rel="noreferrer"
                              title={lk.url ? `Direkte produktside hos ${sup.name}: ${lk.label}` : `Søg "${lk.query}" hos ${sup.name}`}
                              className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold transition hover:brightness-110 ${sup.badgeClass}`}
                            >
                              {sup.name.replace(".dk", "")}: {lk.label}
                              <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          ))
                        ) : (
                          <a
                            href={line.url ?? sup.searchUrl(line.searchQuery)}
                            target="_blank"
                            rel="noreferrer"
                            title={line.url ? `Direkte produktside hos ${sup.name}` : `Søg "${line.searchQuery}" hos ${sup.name}`}
                            className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-semibold transition hover:brightness-110 ${sup.badgeClass}`}
                          >
                            {sup.name}
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </td>
                    <td className="whitespace-nowrap py-3 pl-3 text-right font-bold tabular-nums">
                      {Math.round(line.priceIncVat)} kr.
                    </td>
                  </motion.tr>
                );
              })}
            </AnimatePresence>
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-slate-200 dark:border-slate-700">
              <td colSpan={3} className="pt-3.5 text-sm font-bold">
                Samlet komponentpris ({lines.length} poster)
              </td>
              <td className="pt-3.5 text-right">
                <div className="text-lg font-extrabold text-emerald-600 dark:text-emerald-400 tabular-nums">
                  {Math.round(totalInc)} kr. inkl. moms
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 tabular-nums">
                  ({Math.round(totalEx)} kr. ekskl. moms)
                </div>
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  );
}
