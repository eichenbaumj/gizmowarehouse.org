import { Fragment, useEffect, useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ChevronDown, Download, Info, Search, X } from "lucide-react";
import {
  type DisplayBasis,
  POLICY_AREAS,
  type PolicyAreaId,
  type StateBudgetDetail,
  fmtDollars,
  resolveExplain,
  scaleBasis,
} from "@/config/stateBudgetSankey";
import type { ZoomState } from "@/components/sbs/SankeyCanvas";
import ExplainBlock from "@/components/sbs/ExplainBlock";
import { loadExplain } from "@/components/sbs/useExplain";

interface FlatRow {
  deptId: string;
  deptName: string;
  deptShort: string;
  policyArea: PolicyAreaId;
  programId: string;
  programName: string;
  lineId: string;
  lineName: string;
  citation: string;
  /** Amount as printed in the bill, when the line is shown net of an agency-level deduction. */
  billTotal?: number;
  all_funds: number;
  general_fund: number;
  federal_funds: number;
  other_funds: number;
}

interface Props {
  stateData: StateBudgetDetail;
  basis: DisplayBasis;
  zoom: ZoomState;
  onResetZoom: () => void;
  onJumpToLine: (deptId: string, programId: string, lineId: string) => void;
}

type SortKey = "all_funds" | "general_fund" | "federal_funds" | "other_funds" | "lineName";

export default function LineItemLedger({ stateData, basis, zoom, onResetZoom, onJumpToLine }: Props) {
  const [query, setQuery] = useState("");
  const [policyFilter, setPolicyFilter] = useState<string>("all");
  const [deptFilter, setDeptFilter] = useState<string>("all");
  const [programFilter, setProgramFilter] = useState<string>("all");
  const [fundFilter, setFundFilter] = useState<"all" | "gf" | "fed" | "oth">("all");
  const [sortKey, setSortKey] = useState<SortKey>("all_funds");
  const [sortAsc, setSortAsc] = useState(false);
  const [pageSize, setPageSize] = useState(40);
  const [openRow, setOpenRow] = useState<string | null>(null);
  // Collapsed by default (Joe, 2026-12-08): the Sankey is the main event; the ledger is a click away.
  const [ledgerOpen, setLedgerOpen] = useState(false);

  useEffect(() => {
    setPageSize(40);
    if (zoom.level === "statewide") {
      setPolicyFilter("all");
      setDeptFilter("all");
      setProgramFilter("all");
    } else if (zoom.level === "policy") {
      setPolicyFilter(zoom.policyId);
      setDeptFilter("all");
      setProgramFilter("all");
    } else if (zoom.level === "department") {
      const d = stateData.departments.find((x) => x.id === zoom.deptId);
      setPolicyFilter(d?.policy_area ?? "all");
      setDeptFilter(zoom.deptId);
      setProgramFilter("all");
    } else if (zoom.level === "program") {
      const d = stateData.departments.find((x) => x.id === zoom.deptId);
      setPolicyFilter(d?.policy_area ?? "all");
      setDeptFilter(zoom.deptId);
      setProgramFilter(zoom.programId);
    }
  }, [zoom, stateData.departments, stateData.meta.abbr]);

  useEffect(() => setOpenRow(null), [stateData.meta.abbr]);

  const meta = stateData.meta;
  const fmt = (raw: number) => fmtDollars(scaleBasis(raw, meta, basis), basis);

  const allRows: FlatRow[] = useMemo(() => {
    const out: FlatRow[] = [];
    for (const d of stateData.departments) {
      for (const p of d.programs) {
        for (const ln of p.lines) {
          out.push({
            deptId: d.id,
            deptName: d.name,
            deptShort: d.short_name,
            policyArea: d.policy_area,
            programId: p.id,
            programName: p.name,
            lineId: ln.id,
            lineName: ln.name,
            citation: ln.citation ?? "",
            billTotal: ln.bill_total,
            all_funds: ln.all_funds,
            general_fund: ln.general_fund,
            federal_funds: ln.federal_funds,
            other_funds: ln.other_funds,
          });
        }
      }
    }
    return out;
  }, [stateData.departments]);

  const deptOptions = useMemo(() => {
    return stateData.departments
      .filter((d) => policyFilter === "all" || d.policy_area === policyFilter)
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [stateData.departments, policyFilter]);

  const activeProgLabel = useMemo(() => {
    if (programFilter === "all") return null;
    const d = stateData.departments.find((x) => x.id === deptFilter);
    const p = d?.programs.find((x) => x.id === programFilter);
    return p?.name ?? null;
  }, [stateData.departments, deptFilter, programFilter]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = allRows.filter((r) => {
      if (policyFilter !== "all" && r.policyArea !== policyFilter) return false;
      if (deptFilter !== "all" && r.deptId !== deptFilter) return false;
      if (programFilter !== "all" && r.programId !== programFilter) return false;
      if (fundFilter === "gf" && r.general_fund <= 0) return false;
      if (fundFilter === "fed" && r.federal_funds <= 0) return false;
      if (fundFilter === "oth" && r.other_funds <= 0) return false;
      if (q) {
        const hay = `${r.deptName} ${r.programName} ${r.lineName} ${r.citation}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (sortKey === "lineName") {
        return sortAsc
          ? a.lineName.localeCompare(b.lineName)
          : b.lineName.localeCompare(a.lineName);
      }
      const diff = a[sortKey] - b[sortKey];
      return sortAsc ? diff : -diff;
    });
    return list;
  }, [allRows, query, policyFilter, deptFilter, programFilter, fundFilter, sortKey, sortAsc]);

  const visible = filtered.slice(0, pageSize);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc((v) => !v);
    else {
      setSortKey(key);
      setSortAsc(key === "lineName");
    }
  };

  const handleDownloadCsv = async () => {
    // Descriptions ride along when they load; the CSV still downloads if they don't.
    const explain = await loadExplain(meta.abbr).catch(() => null);
    const esc = (v: string | number) => {
      const s = String(v);
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const header = [
      "State",
      "FiscalPeriod",
      "PolicyArea",
      "Department",
      "Program",
      "LineItem",
      "Citation",
      "AllFundsUSD",
      "GeneralFundUSD",
      "FederalFundsUSD",
      "OtherStateFundsUSD",
      "FundSplitBasis",
      "BillAmountUSD",
      "AmountBasis",
      "Description",
      "DescribedLevel",
      "DescriptionSource",
    ].join(",");
    const splitBasisLabel = meta.line_fund_splits_estimated
      ? "Agency-ratio estimate (SB 1 MOF)"
      : "Enacted line fund";
    const body = filtered
      .map((r) => {
        const ex = explain
          ? resolveExplain(explain, { kind: "line", id: r.lineId, deptId: r.deptId, programId: r.programId }, stateData, r.lineName)
          : null;
        const exSrc = ex?.entry ? `${ex.source?.doc ?? ex.entry.src}${ex.entry.loc ? `, ${ex.entry.loc}` : ""}` : "";
        return [
          meta.abbr,
          meta.fiscal_period,
          POLICY_AREAS[r.policyArea].label,
          r.deptName,
          r.programName,
          r.lineName,
          r.citation,
          Math.round(r.all_funds),
          Math.round(r.general_fund),
          Math.round(r.federal_funds),
          Math.round(r.other_funds),
          splitBasisLabel,
          Math.round(r.billTotal ?? r.all_funds),
          r.billTotal !== undefined ? (meta.bill_amount_basis ?? "Adjusted; BillAmountUSD is the bill amount") : "As enacted",
          ex?.entry?.plain ?? "",
          ex?.level === "own" ? "Line item" : ex?.level === "program" ? "Program" : ex?.level === "department" ? "Agency" : "",
          exSrc,
        ]
          .map(esc)
          .join(",");
      })
      .join("\n");
    const blob = new Blob(["\uFEFF" + header + "\n" + body], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${meta.abbr.toLowerCase()}-enacted-budget-lines.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const SortIcon = ({ col }: { col: SortKey }) =>
    sortKey === col ? (
      sortAsc ? (
        <ArrowUp className="inline h-3 w-3" />
      ) : (
        <ArrowDown className="inline h-3 w-3" />
      )
    ) : null;

  return (
    <div className="mt-6 border-t border-slate-200 pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-serif text-base font-semibold text-charcoal">
              <button
                type="button"
                aria-expanded={ledgerOpen}
                aria-controls="sbs-ledger-body"
                onClick={() => setLedgerOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 text-left hover:text-cobalt"
              >
                <ChevronDown
                  className={`h-4 w-4 shrink-0 transition-transform ${ledgerOpen ? "" : "-rotate-90"}`}
                />
                Enacted Line-Item Ledger ({filtered.length.toLocaleString()} of{" "}
                {allRows.length.toLocaleString()} items)
              </button>
            </h3>
            {(policyFilter !== "all" || deptFilter !== "all" || programFilter !== "all") && (
              <button
                type="button"
                onClick={() => {
                  setPolicyFilter("all");
                  setDeptFilter("all");
                  setProgramFilter("all");
                  onResetZoom();
                }}
                className="inline-flex items-center gap-1 rounded-full border border-cobalt/30 bg-cobalt/5 px-2.5 py-0.5 text-[11px] font-semibold text-cobalt hover:bg-cobalt/10"
              >
                {activeProgLabel
                  ? `Scoped to ${activeProgLabel}`
                  : deptFilter !== "all"
                    ? `Scoped to ${stateData.departments.find((d) => d.id === deptFilter)?.short_name ?? "agency"}`
                    : `Scoped to ${POLICY_AREAS[policyFilter as PolicyAreaId]?.label ?? policyFilter}`}
                <X className="h-3 w-3" />
                Show all statewide
              </button>
            )}
          </div>
          <p className="text-xs text-slate-500">
            {ledgerOpen ? (
              <>
            Click any row to zoom the Sankey into that program and highlight the line. Click the{" "}
            <Info className="inline h-3 w-3 align-[-2px]" /> to see what a line pays for.
              </>
            ) : (
              "Every line in the bill, searchable and sortable, with what each one pays for. Click to open."
            )}
          </p>
        </div>
        <button
          type="button"
          onClick={handleDownloadCsv}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-cobalt hover:text-cobalt"
        >
          <Download className="h-3.5 w-3.5" />
          Download CSV ({filtered.length.toLocaleString()} rows)
        </button>
      </div>

      {ledgerOpen && (
      <div id="sbs-ledger-body">
      {/* Filters */}
      {meta.line_fund_splits_estimated && (
        <div className="mt-3 rounded-md border border-amber-200 bg-amber-50/70 px-3 py-1.5 text-[11px] text-amber-900">
          Note: {meta.name} publishes Method of Financing at the agency level, so the General Fund, Federal, and Other State columns below are prorated across each agency&apos;s strategies.
          {allRows.some((r) => r.billTotal !== undefined) &&
            " Where an agency is partly funded by contracts with other agencies, its lines are shown net of that share (as LBB's statewide totals are), with the amount printed in the bill beside the citation where the two differ."}
        </div>
      )}
      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative min-w-0">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPageSize(40);
            }}
            placeholder="Filter line items, agencies, citations..."
            className="w-full min-w-0 rounded-md border border-slate-300 bg-white py-1.5 pl-8 pr-2.5 text-xs text-charcoal placeholder:text-slate-400 focus:border-cobalt focus:outline-none"
          />
        </div>

        <select
          value={policyFilter}
          onChange={(e) => {
            setPolicyFilter(e.target.value);
            setDeptFilter("all");
            setProgramFilter("all");
            setPageSize(40);
          }}
          className="w-full min-w-0 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-charcoal focus:border-cobalt focus:outline-none"
        >
          <option value="all">All policy areas</option>
          {stateData.policy_areas.map((pa) => (
            <option key={pa.id} value={pa.id}>
              {pa.name}
            </option>
          ))}
        </select>

        <select
          value={deptFilter}
          onChange={(e) => {
            setDeptFilter(e.target.value);
            setProgramFilter("all");
            setPageSize(40);
          }}
          className="w-full min-w-0 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-charcoal focus:border-cobalt focus:outline-none"
        >
          <option value="all">All departments ({deptOptions.length})</option>
          {deptOptions.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>

        <select
          value={fundFilter}
          onChange={(e) => {
            setFundFilter(e.target.value as any);
            setPageSize(40);
          }}
          className="w-full min-w-0 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-charcoal focus:border-cobalt focus:outline-none"
        >
          <option value="all">All fund sources</option>
          <option value="gf">Has General Fund (&gt;$0)</option>
          <option value="fed">Has Federal Funds (&gt;$0)</option>
          <option value="oth">Has Other State Funds (&gt;$0)</option>
        </select>
      </div>

      {/* Table */}
      <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
              <th className="px-3 py-2">
                <button type="button" onClick={() => toggleSort("lineName")} className="hover:text-charcoal">
                  Line item &amp; program <SortIcon col="lineName" />
                </button>
              </th>
              <th className="px-3 py-2">Department</th>
              <th className="px-3 py-2 text-right">
                <button type="button" onClick={() => toggleSort("all_funds")} className="hover:text-charcoal">
                  All Funds <SortIcon col="all_funds" />
                </button>
              </th>
              <th className="px-3 py-2 text-right">
                <button type="button" onClick={() => toggleSort("general_fund")} className="hover:text-charcoal">
                  General Fund <SortIcon col="general_fund" />
                </button>
              </th>
              <th className="px-3 py-2 text-right">
                <button type="button" onClick={() => toggleSort("federal_funds")} className="hover:text-charcoal">
                  Federal <SortIcon col="federal_funds" />
                </button>
              </th>
              <th className="px-3 py-2 text-right">
                <button type="button" onClick={() => toggleSort("other_funds")} className="hover:text-charcoal">
                  Other <SortIcon col="other_funds" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {visible.map((r) => {
              const rowKey = `${r.programId}-${r.lineId}`;
              const isOpen = openRow === rowKey;
              return (
              <Fragment key={rowKey}>
              <tr
                onClick={() => onJumpToLine(r.deptId, r.programId, r.lineId)}
                className={`cursor-pointer transition-colors hover:bg-cobalt/[0.04] ${isOpen ? "bg-cobalt/[0.03]" : ""}`}
              >
                <td className="px-3 py-2">
                  <div className="flex items-start gap-1.5">
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      aria-label={`${isOpen ? "Hide" : "Show"} what ${r.lineName} pays for`}
                      title="What is this?"
                      onClick={(e) => {
                        e.stopPropagation();
                        setOpenRow(isOpen ? null : rowKey);
                      }}
                      className={`mt-px shrink-0 rounded-full p-0.5 transition-colors ${isOpen ? "text-cobalt" : "text-slate-400 hover:text-cobalt"}`}
                    >
                      <Info className="h-3.5 w-3.5" />
                    </button>
                    <div className="min-w-0">
                  <div className="font-medium text-charcoal">{r.lineName}</div>
                  <div className="text-[11px] text-slate-500">
                    {r.programName}
                    {r.citation ? ` · ${r.citation}` : ""}
                    {r.billTotal !== undefined &&
                      fmt(r.billTotal) !== fmt(r.all_funds) &&
                      ` (${meta.bill_amount_label ?? "bill"}: ${fmt(r.billTotal)})`}
                  </div>
                    </div>
                  </div>
                </td>
                <td className="px-3 py-2">
                  <span
                    className="mr-1.5 inline-block h-2 w-2 rounded-full"
                    style={{ backgroundColor: POLICY_AREAS[r.policyArea].color }}
                  />
                  <span className="text-slate-700">{r.deptShort}</span>
                </td>
                <td className="px-3 py-2 text-right font-semibold text-charcoal tabular-nums">
                  {fmt(r.all_funds)}
                </td>
                <td className="px-3 py-2 text-right text-slate-700 tabular-nums">
                  {r.general_fund > 0 ? fmt(r.general_fund) : "0"}
                </td>
                <td className="px-3 py-2 text-right text-slate-600 tabular-nums">
                  {r.federal_funds > 0 ? fmt(r.federal_funds) : "0"}
                </td>
                <td className="px-3 py-2 text-right text-slate-600 tabular-nums">
                  {r.other_funds > 0 ? fmt(r.other_funds) : "0"}
                </td>
              </tr>
              {isOpen && (
                <tr className="bg-cobalt/[0.03]">
                  <td colSpan={6} className="px-3 pb-3 pt-0 sm:pl-9">
                    <ExplainBlock
                      compact
                      stateData={stateData}
                      explainRef={{ kind: "line", id: r.lineId, deptId: r.deptId, programId: r.programId }}
                      name={r.lineName}
                    />
                  </td>
                </tr>
              )}
              </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {filtered.length > visible.length && (
        <div className="mt-3 flex items-center justify-center gap-3">
          <button
            type="button"
            onClick={() => setPageSize((n) => n + 60)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-cobalt hover:text-cobalt"
          >
            Show 60 more ({filtered.length - visible.length} remaining)
          </button>
        </div>
      )}
      </div>
      )}
    </div>
  );
}
