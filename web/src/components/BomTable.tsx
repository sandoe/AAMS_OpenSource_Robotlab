import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Copy, ExternalLink, Package, Store } from "lucide-react";
import { copyText } from "../utils/clipboard";
import { SUPPLIERS, type BomCartItem, type BomLine, type SupplierKey } from "../data/bom";

interface Props {
  machineId: string;
  machineTitle: string;
  lines: BomLine[];
}

export default function BomTable({ machineId, machineTitle, lines }: Props) {
  const [checked, setChecked] = useState<Record<string, string[]>>(() => {
    try {
      const value: unknown = JSON.parse(localStorage.getItem("aams-bom-checked-v1") ?? "{}");
      if (!value || typeof value !== "object" || Array.isArray(value)) return {};
      return Object.fromEntries(Object.entries(value).filter(([, ids]) => Array.isArray(ids) && ids.every(id => typeof id === "string")));
    } catch { return {}; }
  });
  useEffect(() => {
    try { localStorage.setItem("aams-bom-checked-v1", JSON.stringify(checked)); } catch { /* Storage is optional. */ }
  }, [checked]);
  const checkedIds = checked[machineId] ?? [];
  const checkedCount = lines.filter(line => checkedIds.includes(line.id)).length;
  function toggleLine(id: string) {
    setChecked(prev => {
      const ids = prev[machineId] ?? [];
      return { ...prev, [machineId]: ids.includes(id) ? ids.filter(item => item !== id) : [...ids, id] };
    });
  }
  const [copied, setCopied] = useState(false);
  const [copiedSupplier, setCopiedSupplier] = useState<SupplierKey | null>(null);
  const [copyError, setCopyError] = useState("");
  const copyTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => {
    if (copyTimer.current) clearTimeout(copyTimer.current);
  }, []);

  async function copySupplier(key: SupplierKey, text: string) {
    try {
      await copyText(text);
      setCopyError("");
      setCopied(false);
      setCopiedSupplier(key);
      if (copyTimer.current) clearTimeout(copyTimer.current);
      copyTimer.current = setTimeout(() => setCopiedSupplier(null), 1800);
    } catch {
      setCopyError("Kunne ikke kopiere. Tillad adgang til udklipsholderen og prøv igen.");
    }
  }

  function openAll(urls: string[]) {
    let blocked = 0;
    for (const url of urls) {
      const w = window.open(url, "_blank");
      if (w) w.opener = null;
      else blocked += 1;
    }
    setCopyError(blocked > 0 ? `Browseren blokerede ${blocked} af ${urls.length} faner. Tillad pop-ups for siden og prøv igen.` : "");
  }


  const grouped = useMemo(() => {
    const map = new Map<SupplierKey, { count: number; totalInc: number; items: BomCartItem[]; grams: number }>();
    for (const line of lines) {
      const cur = map.get(line.supplier) ?? { count: 0, totalInc: 0, items: [], grams: 0 };
      cur.items.push(...(line.cartItems ?? []));
      if (line.cartItems?.some((item) => item.variantId === "43307249533148")) {
        cur.grams += Number(line.qty.replace(" kg", "").replace(",", ".")) * 1000;
      }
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

  async function copyBom() {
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
    try {
      await copyText(text);
      setCopyError(""); setCopiedSupplier(null); setCopied(true);
      if (copyTimer.current) clearTimeout(copyTimer.current);
      copyTimer.current = setTimeout(() => setCopied(false), 1800);
    } catch { setCopyError("Kunne ikke kopiere indkøbslisten. Prøv igen."); }
  }

  function downloadCsv() {
    // RFC 4180-escaping + værn mod CSV/formel-injektion i Excel (celler der starter med = + - @ tab CR).
    const cell = (value: string) => {
      const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
      return `"${safe.replace(/"/g, '""')}"`;
    };
    const rows = lines.map(line => {
      const sup = SUPPLIERS[line.supplier];
      const links = line.cartItems?.map(item => item.productUrl ?? item.rsStockNo ?? "").filter(Boolean).join(" | ")
        || (line.links?.map(link => sup.searchUrl(link.query)).join(" | ") ?? sup.searchUrl(line.searchQuery));
      return [`${line.name} (${line.spec})`, line.qty, sup.name, line.priceIncVat.toFixed(2).replace(".", ","), links].map(cell).join(";");
    });
    const csv = ["Komponent;Antal;Leverandør;Pris_DKK_inkl_moms;Link_eller_Varenr", ...rows].join("\r\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `aams-bom-${machineTitle.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")}.csv`;
    document.body.appendChild(anchor); anchor.click(); anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <section className="mt-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-xl shadow-slate-900/5 dark:border-slate-800 dark:bg-slate-900/70">
      <div className="mb-3 flex items-center gap-3">
        <span role="status" className="rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-600 dark:text-emerald-300">{checkedCount} / {lines.length} dele klar</span>
        {checkedCount > 0 && <button className="text-xs underline cursor-pointer" onClick={() => setChecked(prev => ({ ...prev, [machineId]: [] }))}>Nulstil tjekliste</button>}
      </div>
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

        <div className="flex flex-wrap gap-2">
        <button onClick={downloadCsv} className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold dark:border-slate-700 cursor-pointer">Download CSV</button>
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
      </div>
      <p className="mt-3 text-[11px] text-slate-500">Priser verificeret dec. 2026 · 100 % danske leverandører</p>

      {/* Consolidated Supplier Summary Cards */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {grouped.map(([key, stats]) => {
          const sup = SUPPLIERS[key];
          const variants = new Map<string, number>();
          const stocks = new Map<string, number>();
          for (const item of stats.items) {
            if (item.variantId) variants.set(item.variantId, (variants.get(item.variantId) ?? 0) + item.qty);
            if (item.rsStockNo) stocks.set(item.rsStockNo, (stocks.get(item.rsStockNo) ?? 0) + item.qty);
          }
          if (variants.has("43307249533148")) {
            variants.set("43307249533148", Math.max(1, Math.ceil(stats.grams / 1000)));
          }
          const urls = [...new Set(stats.items.flatMap((item) => item.productUrl ? [item.productUrl] : []))];
          const actionClass = "inline-flex rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 cursor-pointer";

          return (
            <div
              key={key}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-slate-50/80 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/50"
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
              <div className="flex w-full flex-wrap gap-2">
                {key === "3deksperten" && variants.size > 0 && (
                  <a className={actionClass} href={`https://3deksperten.dk/cart/${[...variants].map(([id, qty]) => `${id}:${qty}`).join(",")}`} target="_blank" rel="noreferrer">Åbn samlet kurv</a>
                )}
                {key === "rs-dk" && stocks.size > 0 && <>
                  <button className={actionClass} onClick={() => copySupplier(key, "RS-varenr.,Antal\n" + [...stocks].map(([id, qty]) => `${id},${qty}`).join("\n"))}>{copiedSupplier === key ? "Kopieret!" : "Kopiér RS Hurtigbestilling"}</button>
                  <a className={actionClass} href="https://dk.rs-online.com/web/ca/bom/" target="_blank" rel="noreferrer">Åbn RS BOM-upload</a>
                </>}
                {key === "bitbyg" && urls.length > 0 && <>
                  <button className={actionClass} onClick={() => copySupplier(key, stats.items.filter((item) => item.productUrl).map((item) => `${item.qty}× ${item.label} — ${item.productUrl}`).join("\n"))}>{copiedSupplier === key ? "Kopieret!" : "Kopiér BitByg-liste"}</button>
                  <button className={actionClass} onClick={() => openAll(urls)}>Åbn alle BitByg-varer</button>
                </>}
              </div>
            </div>
          );
        })}
      </div>

      {copyError && <p role="alert" className="mt-2 text-xs text-red-600">{copyError}</p>}
      {/* Responsive Table */}
      <div className="mt-5 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <th className="py-2.5 pr-3"><span className="sr-only">Klar</span></th>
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
                    className={`group transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/40 ${checkedIds.includes(line.id) ? "opacity-60" : ""}`}
                  >
                    <td className="py-3 pr-3"><input type="checkbox" aria-label={`${line.name} klar`} checked={checkedIds.includes(line.id)} onChange={() => toggleLine(line.id)} className="h-4 w-4 accent-emerald-600 cursor-pointer" /></td>
                    <td className="py-3 pr-4">
                      <div className="flex items-center gap-2 font-semibold">
                        <span className={checkedIds.includes(line.id) ? "line-through" : ""}>{line.name}</span>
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
                      {line.cartItems?.some((item) => item.productUrl || item.rsStockNo) ? (
                        <div className="flex flex-wrap gap-1.5">
                          {line.cartItems.filter((item) => item.productUrl || item.rsStockNo).map((item, index) => (
                            <a key={index} href={item.productUrl ?? SUPPLIERS["rs-dk"].searchUrl(item.rsStockNo!)} target="_blank" rel="noreferrer" className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold ${sup.badgeClass}`}>
                              {item.rsStockNo ? `RS ${item.rsStockNo}` : item.label} →
                            </a>
                          ))}
                        </div>
                      ) : line.links && line.links.length > 0 ? (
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
              <td colSpan={4} className="pt-3.5 text-sm font-bold">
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
