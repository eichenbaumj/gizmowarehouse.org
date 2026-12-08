import { useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  ExternalLink,
  GitCompare,
  Info,
  Search,
} from "lucide-react";
import {
  type BudgetIndex,
  type DisplayBasis,
  type FundLens,
  POLICY_AREAS,
  type StateBudgetDetail,
  type StateCatalogEntry,
  dataUrl,
  fmtDollars,
  fmtPct,
  fundAmount,
  scaleBasis,
} from "@/config/stateBudgetSankey";
import SankeyCanvas, {
  type InspectableNode,
  type ZoomState,
} from "@/components/sbs/SankeyCanvas";
import TradeoffDrawer from "@/components/sbs/TradeoffDrawer";
import LineItemLedger from "@/components/sbs/LineItemLedger";

interface QuickHit {
  key: string;
  kind: "Department" | "Program" | "Line item";
  label: string;
  sublabel: string;
  amount: number;
  deptId: string;
  programId?: string;
  lineId?: string;
  color: string;
}

export default function StateBudgetSankey() {
  const [indexData, setIndexData] = useState<BudgetIndex | null>(null);
  const [activeAbbr, setActiveAbbr] = useState<string>("OH");
  const [stateCache, setStateCache] = useState<Record<string, StateBudgetDetail>>({});
  const [loadingState, setLoadingState] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [lens, setLens] = useState<FundLens>("all_funds");
  const [basis, setBasis] = useState<DisplayBasis>("enacted");
  const [zoom, setZoom] = useState<ZoomState>({ level: "statewide" });
  const [highlightedLineId, setHighlightedLineId] = useState<string | null>(null);

  // Quick search
  const [quickQuery, setQuickQuery] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const [activeSearchIdx, setActiveSearchIdx] = useState(0);

  // Tradeoff workbench state
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTab, setDrawerTab] = useState<"compare" | "tradeoff">("compare");
  const [pinnedItems, setPinnedItems] = useState<InspectableNode[]>([]);
  const [pinLimitMsg, setPinLimitMsg] = useState(false);
  const [tradeoffTargetDeptId, setTradeoffTargetDeptId] = useState<string>("");

  // Notes / caveats disclosure
  const [notesOpen, setNotesOpen] = useState(false);

  const topRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    fetch(dataUrl("index.json"))
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((j: BudgetIndex) => {
        setIndexData(j);
        if (j.states.length > 0 && !j.states.some((s) => s.abbr === activeAbbr)) {
          setActiveAbbr(j.states[0].abbr);
        }
      })
      .catch(() => setErrorMsg("Unable to load state budget catalog."));
  }, []);

  useEffect(() => {
    if (!activeAbbr) return;
    if (stateCache[activeAbbr]) return;
    setLoadingState(true);
    setErrorMsg(null);
    fetch(dataUrl(`states/${activeAbbr.toLowerCase()}.json`))
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((detail: StateBudgetDetail) => {
        setStateCache((prev) => ({ ...prev, [activeAbbr]: detail }));
      })
      .catch(() => setErrorMsg(`Unable to load ${activeAbbr} budget data.`))
      .finally(() => setLoadingState(false));
  }, [activeAbbr, stateCache]);

  const stateData = stateCache[activeAbbr] ?? null;

  // Reset zoom, compare pins, search, and incompatible basis when switching states
  const handleSelectState = (abbr: string) => {
    if (abbr === activeAbbr) return;
    const nextMeta = indexData?.states.find((s) => s.abbr === abbr);
    setActiveAbbr(abbr);
    setZoom({ level: "statewide" });
    setHighlightedLineId(null);
    setPinnedItems([]);
    setPinLimitMsg(false);
    setTradeoffTargetDeptId("");
    setQuickQuery("");
    setActiveSearchIdx(0);
    if (basis === "annualized" && nextMeta?.years_in_cycle === 1) {
      setBasis("enacted");
    }
  };

  useEffect(() => {
    if (stateData && stateData.departments.length > 0) {
      setTradeoffTargetDeptId(stateData.departments[0].id);
    }
  }, [stateData?.meta.abbr]);

  useEffect(() => {
    setActiveSearchIdx(0);
  }, [quickQuery, activeAbbr, lens]);

  // Quick search index across departments, programs, and line items (ranked by active lens)
  const quickHits = useMemo<QuickHit[]>(() => {
    const q = quickQuery.trim().toLowerCase();
    if (!q || !stateData) return [];
    const hits: Array<QuickHit & { allFunds: number }> = [];
    for (const d of stateData.departments) {
      const color = POLICY_AREAS[d.policy_area].color;
      if (d.name.toLowerCase().includes(q) || d.short_name.toLowerCase().includes(q)) {
        hits.push({
          key: `d-${d.id}`,
          kind: "Department",
          label: d.name,
          sublabel: POLICY_AREAS[d.policy_area].label,
          amount: fundAmount(d, lens),
          allFunds: d.all_funds,
          deptId: d.id,
          color,
        });
      }
      for (const p of d.programs) {
        if (p.name.toLowerCase().includes(q)) {
          hits.push({
            key: `p-${p.id}`,
            kind: "Program",
            label: p.name,
            sublabel: d.short_name,
            amount: fundAmount(p, lens),
            allFunds: p.all_funds,
            deptId: d.id,
            programId: p.id,
            color,
          });
        }
        for (const ln of p.lines) {
          if (
            ln.name.toLowerCase().includes(q) ||
            (ln.citation && ln.citation.toLowerCase().includes(q))
          ) {
            hits.push({
              key: `l-${p.id}-${ln.id}`,
              kind: "Line item",
              label: ln.name,
              sublabel: `${d.short_name} › ${p.name}`,
              amount: fundAmount(ln, lens),
              allFunds: ln.all_funds,
              deptId: d.id,
              programId: p.id,
              lineId: ln.id,
              color,
            });
          }
        }
      }
    }
    return hits
      .sort((a, b) => (b.amount !== a.amount ? b.amount - a.amount : b.allFunds - a.allFunds))
      .slice(0, 12);
  }, [quickQuery, stateData, lens]);

  const handleJumpToHit = (deptId: string, programId?: string, lineId?: string) => {
    if (programId && lineId) {
      setZoom({ level: "program", deptId, programId });
      setHighlightedLineId(lineId);
    } else if (programId) {
      setZoom({ level: "program", deptId, programId });
      setHighlightedLineId(null);
    } else {
      setZoom({ level: "department", deptId });
      setHighlightedLineId(null);
    }
    setQuickQuery("");
    setSearchFocused(false);
    setActiveSearchIdx(0);
    topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  // Toggle used by the Sankey Inspector button ("Pin to Compare" / "Pinned to Compare")
  const handleTogglePin = (node: InspectableNode) => {
    setPinnedItems((prev) => {
      if (prev.some((x) => x.id === node.id)) {
        setPinLimitMsg(false);
        return prev.filter((x) => x.id !== node.id);
      }
      if (prev.length >= 4) {
        setPinLimitMsg(true);
        return prev;
      }
      setPinLimitMsg(false);
      return [...prev, node];
    });
    setDrawerTab("compare");
    setDrawerOpen(true);
  };

  // Non-toggling add used by presets and "Add to compare" dropdown (never unpins or silently evicts)
  const handleAddPin = (node: InspectableNode) => {
    setPinnedItems((prev) => {
      if (prev.some((x) => x.id === node.id)) return prev;
      if (prev.length >= 4) {
        setPinLimitMsg(true);
        return prev;
      }
      setPinLimitMsg(false);
      return [...prev, node];
    });
    setDrawerTab("compare");
    setDrawerOpen(true);
  };

  const handleModelTradeoff = (deptId: string) => {
    setTradeoffTargetDeptId(deptId);
    setDrawerTab("tradeoff");
    setDrawerOpen(true);
  };

  const pinnedIds = useMemo(() => new Set(pinnedItems.map((p) => p.id)), [pinnedItems]);

  const groupedStates = useMemo(() => {
    if (!indexData) return [];
    const groups: Array<{ label: string; states: StateCatalogEntry[] }> = [
      {
        label: "New Governor Jan 2027 · Biennial",
        states: indexData.states.filter(
          (s) => s.cycle === "biennial" && s.transition_status.startsWith("new_gov_2027"),
        ),
      },
      {
        label: "New Governor Jan 2027 · Annual",
        states: indexData.states.filter(
          (s) => s.cycle === "annual" && s.transition_status.startsWith("new_gov_2027"),
        ),
      },
      {
        label: "2026 Transition · Biennial",
        states: indexData.states.filter((s) => s.transition_status === "new_gov_2026"),
      },
    ];
    return groups.filter((g) => g.states.length > 0);
  }, [indexData]);

  if (errorMsg && !stateData) {
    return (
      <div className="not-prose my-8 rounded-xl border border-rose-200 bg-rose-50 px-6 py-8 text-sm text-rose-800">
        {errorMsg}
      </div>
    );
  }

  if (!indexData || !stateData) {
    return (
      <div className="not-prose my-8 rounded-xl border border-slate-200 bg-slate-50 px-6 py-12 text-center text-sm text-slate-500">
        Loading enacted state budget flows...
      </div>
    );
  }

  const meta = stateData.meta;
  const fmt = (raw: number) => fmtDollars(scaleBasis(raw, meta, basis), basis);

  return (
    <div
      ref={topRef}
      className="not-prose relative my-8 min-w-0 overflow-x-hidden rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6 lg:p-7"
      style={{
        width: "min(100vw - 1.5rem, 94rem)",
        marginLeft: "calc(50% - min(50vw - 0.75rem, 47rem))",
        marginRight: "calc(50% - min(50vw - 0.75rem, 47rem))",
      }}
    >
      {/* Top State Selector Header */}
      <div className="flex flex-col gap-3 border-b border-slate-200 pb-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <div className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-slate-400">
              State Appropriations Explorer
            </div>
            <h2 className="font-serif text-xl font-bold text-charcoal sm:text-2xl">
              {meta.name} {meta.fiscal_period}{" "}
              {meta.enactment_status === "enrolled_pre_veto" ? "Enrolled Budget" : "Enacted Budget"}
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span
              className={`rounded-full px-2.5 py-0.5 font-semibold ${
                meta.enactment_status === "enrolled_pre_veto"
                  ? "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
                  : "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
              }`}
            >
              {meta.enactment_status === "enrolled_pre_veto" ? "Enrolled (pre-veto)" : "Post-veto enacted"}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 font-semibold ${
                meta.cycle === "biennial"
                  ? "bg-cobalt/10 text-cobalt"
                  : "bg-sky-100 text-sky-800"
              }`}
            >
              {meta.cycle === "biennial" ? "Biennial (2-Year)" : "Annual (1-Year)"}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 font-semibold ${
                meta.transition_status === "new_gov_2027_flip"
                  ? "bg-amber-100 text-amber-900"
                  : "bg-slate-100 text-slate-700"
              }`}
            >
              {meta.transition_label}
            </span>
          </div>
        </div>

        {/* Grouped state pills */}
        <div className="flex flex-wrap gap-x-5 gap-y-2.5">
          {groupedStates.map((grp) => (
            <div key={grp.label} className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-slate-400">
                {grp.label}
              </span>
              {grp.states.map((s) => {
                const isActive = s.abbr === activeAbbr;
                return (
                  <button
                    key={s.abbr}
                    type="button"
                    onClick={() => handleSelectState(s.abbr)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-all ${
                      isActive
                        ? "bg-cobalt text-white shadow-sm"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    {s.name}
                  </button>
                );
              })}
            </div>
          ))}
        </div>

        {/* Headline KPI Strip */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 px-3.5 py-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1 tabular-nums">
            <span>
              {meta.excluded_passthroughs && meta.excluded_passthroughs > 0 ? "Net total" : "Total"}:{" "}
              <strong className="text-cobalt">{fmt(meta.total_all_funds)}</strong>
            </span>
            <span>
              General Fund: <strong className="text-charcoal">{fmt(meta.total_general_fund)}</strong>{" "}
              ({fmtPct(meta.total_general_fund, meta.total_all_funds)})
            </span>
            <span>
              Federal: <strong>{fmt(meta.total_federal_funds)}</strong> (
              {fmtPct(meta.total_federal_funds, meta.total_all_funds)})
            </span>
            {meta.excluded_passthroughs && meta.excluded_passthroughs > 0 ? (
              <span className="text-slate-500">
                Gross bill: {fmt(meta.gross_bill_total ?? meta.total_all_funds + meta.excluded_passthroughs)} (
                {fmt(meta.excluded_passthroughs)} not counted; see notes)
              </span>
            ) : null}
            <span>
              <strong>{meta.dept_count}</strong> agencies ·{" "}
              <strong>{meta.line_item_count.toLocaleString()}</strong> line items
            </span>
          </div>

          <a
            href={meta.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-semibold text-cobalt hover:underline"
          >
            {meta.bill}
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>

      {/* Control Strip: Fund Lens + Basis + Quick Search + Tradeoff Drawer Button */}
      <div className="my-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          {/* Fund Lens */}
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(
              [
                ["all_funds", "All Funds"],
                ["general_fund", "General Fund Only"],
                ["federal_funds", "Federal"],
                ["other_funds", "Other State"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setLens(key)}
                className={`rounded-md px-2.5 py-1 font-semibold transition-colors ${
                  lens === key
                    ? "bg-white text-cobalt shadow-sm ring-1 ring-slate-200"
                    : "text-slate-600 hover:text-charcoal"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Basis */}
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(
              [
                ["enacted", meta.cycle === "biennial" ? "2-Yr Total" : "Enacted"],
                ...(meta.cycle === "biennial" ? ([["annualized", "Annualized / yr"]] as const) : []),
                ["per_capita", "Per Resident / yr"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setBasis(key)}
                className={`rounded-md px-2.5 py-1 font-semibold transition-colors ${
                  basis === key
                    ? "bg-white text-charcoal shadow-sm ring-1 ring-slate-200"
                    : "text-slate-600 hover:text-charcoal"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Quick Jump Search (keyboard-navigable, lens-ranked) */}
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              role="combobox"
              aria-expanded={searchFocused && quickHits.length > 0}
              aria-label={`Jump to any agency, program, or line item in ${meta.name}`}
              value={quickQuery}
              onFocus={() => setSearchFocused(true)}
              onBlur={() => setTimeout(() => setSearchFocused(false), 180)}
              onChange={(e) => setQuickQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown" && quickHits.length > 0) {
                  e.preventDefault();
                  setSearchFocused(true);
                  setActiveSearchIdx((i) => Math.min(quickHits.length - 1, i + 1));
                } else if (e.key === "ArrowUp" && quickHits.length > 0) {
                  e.preventDefault();
                  setActiveSearchIdx((i) => Math.max(0, i - 1));
                } else if (e.key === "Enter" && quickHits.length > 0) {
                  e.preventDefault();
                  const hit = quickHits[activeSearchIdx] ?? quickHits[0];
                  if (hit) handleJumpToHit(hit.deptId, hit.programId, hit.lineId);
                } else if (e.key === "Escape") {
                  setSearchFocused(false);
                  (e.target as HTMLInputElement).blur();
                }
              }}
              placeholder={`Jump to any line item in ${meta.abbr}...`}
              className="w-56 rounded-lg border border-slate-300 bg-white py-1.5 pl-8 pr-3 text-xs text-charcoal placeholder:text-slate-400 focus:w-72 focus:border-cobalt focus:outline-none sm:transition-all"
            />
            {searchFocused && quickHits.length > 0 && (
              <div
                role="listbox"
                className="absolute right-0 top-9 z-30 w-80 max-w-[90vw] rounded-lg border border-slate-200 bg-white py-1.5 shadow-xl"
              >
                {quickHits.map((h, idx) => (
                  <button
                    key={h.key}
                    type="button"
                    role="option"
                    aria-selected={idx === activeSearchIdx}
                    onMouseEnter={() => setActiveSearchIdx(idx)}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      handleJumpToHit(h.deptId, h.programId, h.lineId);
                    }}
                    onClick={() => handleJumpToHit(h.deptId, h.programId, h.lineId)}
                    className={`flex w-full items-baseline justify-between gap-3 px-3 py-1.5 text-left text-xs ${
                      idx === activeSearchIdx ? "bg-cobalt/[0.08]" : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-charcoal">{h.label}</div>
                      <div className="truncate text-[10.5px] text-slate-500">
                        <span
                          className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full"
                          style={{ backgroundColor: h.color }}
                        />
                        {h.kind} · {h.sublabel}
                      </div>
                    </div>
                    <span className="shrink-0 font-semibold text-cobalt tabular-nums">
                      {fmt(h.amount)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setDrawerOpen((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
              drawerOpen
                ? "border-cobalt bg-cobalt text-white"
                : "border-slate-300 bg-white text-charcoal hover:border-cobalt hover:text-cobalt"
            }`}
          >
            <GitCompare className="h-3.5 w-3.5" />
            Compare &amp; Tradeoffs
            {pinnedItems.length > 0 && (
              <span
                className={`rounded-full px-1.5 py-0.2 text-[10px] ${
                  drawerOpen ? "bg-white/20 text-white" : "bg-cobalt/10 text-cobalt"
                }`}
              >
                {pinnedItems.length}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* Per-state General Fund definition disclosure */}
      {meta.gf_definition && (
        <div className="mb-3 rounded-lg border border-slate-200/70 bg-slate-50/70 px-3 py-1.5 text-[11px] text-slate-600">
          <strong className="text-charcoal">{meta.abbr} General Fund definition:</strong>{" "}
          {meta.gf_definition}
        </div>
      )}

      {/* Main Sankey Canvas */}
      <div className={loadingState ? "opacity-50 transition-opacity" : ""}>
        <SankeyCanvas
          stateData={stateData}
          lens={lens}
          basis={basis}
          zoom={zoom}
          onZoomChange={(next) => {
            setZoom(next);
            setHighlightedLineId(null);
          }}
          highlightedLineId={highlightedLineId}
          onPinCompare={handleTogglePin}
          onModelTradeoff={handleModelTradeoff}
          onResetLens={() => setLens("all_funds")}
          pinnedIds={pinnedIds}
        />
      </div>

      {/* Policy-Area Color Legend */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-600">
        <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1">
          {Object.values(POLICY_AREAS).map((pa) => (
            <button
              key={pa.id}
              type="button"
              onClick={() => setZoom({ level: "policy", policyId: pa.id })}
              className="inline-flex items-center gap-1.5 hover:text-charcoal"
              title={pa.description}
            >
              <span
                className="inline-block h-2.5 w-2.5 rounded-sm"
                style={{ backgroundColor: pa.color }}
              />
              <span>{pa.label}</span>
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setNotesOpen((v) => !v)}
          className="inline-flex items-center gap-1 font-medium text-slate-500 hover:text-cobalt"
        >
          <Info className="h-3.5 w-3.5" />
          {meta.abbr} scope &amp; notes
          {notesOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
        </button>
      </div>

      {notesOpen && (
        <div className="mt-2.5 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
          <div className="font-semibold text-charcoal">
            {meta.scope_note} ({meta.source_name})
          </div>
          <ul className="mt-1.5 list-disc space-y-1 pl-4">
            {meta.notes.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
            {meta.offsets_total && meta.offsets_total < -1 ? (
              <li>
                Excluded negative statewide offsets/reversions: {fmtDollars(meta.offsets_total, "enacted")}.
              </li>
            ) : null}
          </ul>
        </div>
      )}

      {/* Collapsible Cross-Department & Tradeoff Workbench */}
      {drawerOpen && (
        <TradeoffDrawer
          stateData={stateData}
          basis={basis}
          activeTab={drawerTab}
          onTabChange={setDrawerTab}
          pinnedItems={pinnedItems}
          pinLimitMsg={pinLimitMsg}
          onAddPin={handleAddPin}
          onRemovePin={(id) => {
            setPinLimitMsg(false);
            setPinnedItems((prev) => prev.filter((x) => x.id !== id));
          }}
          onClearPins={() => {
            setPinLimitMsg(false);
            setPinnedItems([]);
          }}
          tradeoffTargetDeptId={tradeoffTargetDeptId}
          onTargetDeptChange={setTradeoffTargetDeptId}
        />
      )}

      {/* Full Searchable Line-Item Ledger */}
      <LineItemLedger
        stateData={stateData}
        basis={basis}
        zoom={zoom}
        onResetZoom={() => setZoom({ level: "statewide" })}
        onJumpToLine={(deptId, progId, lineId) => {
          if (progId) {
            setZoom({ level: "program", deptId, programId: progId });
          } else {
            setZoom({ level: "department", deptId });
          }
          setHighlightedLineId(lineId);
          topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        }}
      />
    </div>
  );
}
