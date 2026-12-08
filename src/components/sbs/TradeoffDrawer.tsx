import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, GitCompare, Info, Plus, SlidersHorizontal, X } from "lucide-react";
import {
  type DisplayBasis,
  FUND_META,
  POLICY_AREAS,
  type StateBudgetDetail,
  fmtDollars,
  fmtPct,
  scaleBasis,
} from "@/config/stateBudgetSankey";
import type { InspectableNode } from "@/components/sbs/SankeyCanvas";

interface Props {
  stateData: StateBudgetDetail;
  basis: DisplayBasis;
  activeTab: "compare" | "tradeoff";
  onTabChange: (tab: "compare" | "tradeoff") => void;
  pinnedItems: InspectableNode[];
  pinLimitMsg?: boolean;
  onAddPin: (item: InspectableNode) => void;
  onRemovePin: (id: string) => void;
  onClearPins: () => void;
  tradeoffTargetDeptId: string;
  onTargetDeptChange: (id: string) => void;
}

export default function TradeoffDrawer({
  stateData,
  basis,
  activeTab,
  onTabChange,
  pinnedItems,
  pinLimitMsg = false,
  onAddPin,
  onRemovePin,
  onClearPins,
  tradeoffTargetDeptId,
  onTargetDeptChange,
}: Props) {
  const meta = stateData.meta;
  const fmt = (raw: number) => fmtDollars(scaleBasis(raw, meta, basis), basis);

  // Quick picker inside Compare tab
  const [pickerDeptId, setPickerDeptId] = useState<string>(
    stateData.departments[0]?.id ?? "",
  );

  // Tradeoff calculator state
  const [addMillions, setAddMillions] = useState<number>(250);
  const [offsetMode, setOffsetMode] = useState<string>("all_other"); // "all_other" | "non_k12_medicaid" | dept.id

  useEffect(() => {
    setPickerDeptId(stateData.departments[0]?.id ?? "");
    setOffsetMode("all_other");
  }, [stateData.meta.abbr, stateData.departments]);

  const gfDepts = useMemo(
    () =>
      [...stateData.departments]
        .filter((d) => d.general_fund > 0)
        .sort((a, b) => b.general_fund - a.general_fund),
    [stateData.departments],
  );

  const targetDept = useMemo(
    () =>
      gfDepts.find((d) => d.id === tradeoffTargetDeptId) ??
      gfDepts[0] ??
      stateData.departments[0],
    [gfDepts, tradeoffTargetDeptId, stateData.departments],
  );

  // Prevent an agency from offsetting itself
  useEffect(() => {
    if (targetDept && offsetMode === targetDept.id) {
      setOffsetMode("all_other");
    }
  }, [targetDept?.id, offsetMode]);

  // Smart presets for cross-department comparison based on actual state departments
  const presets = useMemo(() => {
    const depts = stateData.departments;
    const findFirst = (area: string) => depts.find((d) => d.policy_area === area);
    const med = findFirst("health");
    const k12 = findFirst("k12");
    const safety = findFirst("public_safety");
    const trans = findFirst("transportation");
    const high = findFirst("higher_ed");

    const toInspectable = (d: (typeof depts)[number]): InspectableNode => ({
      id: d.id,
      kind: "department",
      name: d.name,
      subtitle: POLICY_AREAS[d.policy_area].label,
      policyArea: d.policy_area,
      deptId: d.id,
      all_funds: d.all_funds,
      general_fund: d.general_fund,
      federal_funds: d.federal_funds,
      other_funds: d.other_funds,
      color: POLICY_AREAS[d.policy_area].color,
    });

    const out: Array<{ label: string; items: InspectableNode[] }> = [];
    if (med && safety && high) {
      out.push({
        label: `${med.short_name} vs. ${safety.short_name} vs. ${high.short_name}`,
        items: [toInspectable(med), toInspectable(safety), toInspectable(high)],
      });
    }
    if (k12 && trans) {
      out.push({
        label: `${k12.short_name} vs. ${trans.short_name} (All vs. General Fund)`,
        items: [toInspectable(k12), toInspectable(trans)],
      });
    }
    // Intra-department preset: top 3 programs inside largest department
    const topDept = depts[0];
    if (topDept && topDept.programs.length >= 2) {
      out.push({
        label: `Inside ${topDept.short_name}: top ${Math.min(3, topDept.programs.length)} ${(stateData.meta.program_label ?? "Program").toLowerCase()}s`,
        items: topDept.programs.slice(0, 3).map((pr) => ({
          id: pr.id,
          kind: "program",
          name: pr.name,
          subtitle: topDept.short_name,
          policyArea: topDept.policy_area,
          deptId: topDept.id,
          programId: pr.id,
          all_funds: pr.all_funds,
          general_fund: pr.general_fund,
          federal_funds: pr.federal_funds,
          other_funds: pr.other_funds,
          color: POLICY_AREAS[topDept.policy_area].color,
        })),
      });
    }
    return out;
  }, [stateData.departments]);

  const compareMaxAll = Math.max(1, ...pinnedItems.map((p) => p.all_funds));
  const compareMaxGf = Math.max(1, ...pinnedItems.map((p) => p.general_fund));

  // Scale slider bounds to the state's General Fund
  const maxAddMillions = useMemo(() => {
    const gfB = meta.total_general_fund / 1e9;
    if (gfB >= 100) return 5000;
    if (gfB >= 50) return 2500;
    return 1500;
  }, [meta.total_general_fund]);

  const effectiveAddMillions = Math.min(addMillions, maxAddMillions);
  const addDollarsTotal = effectiveAddMillions * 1_000_000;

  const tradeoffCalc = useMemo(() => {
    if (!targetDept) return null;
    let offsetPoolGf = 0;
    let offsetLabel = "";
    let includesMedicaidOffset = false;
    if (offsetMode === "all_other") {
      offsetPoolGf = gfDepts
        .filter((d) => d.id !== targetDept.id)
        .reduce((s, d) => s + d.general_fund, 0);
      offsetLabel = `All other ${gfDepts.length - 1} General Fund agencies proportionally`;
      includesMedicaidOffset = gfDepts.some((d) => d.id !== targetDept.id && d.policy_area === "health");
    } else if (offsetMode === "non_k12_medicaid") {
      offsetPoolGf = gfDepts
        .filter(
          (d) =>
            d.id !== targetDept.id &&
            d.policy_area !== "k12" &&
            d.policy_area !== "health",
        )
        .reduce((s, d) => s + d.general_fund, 0);
      offsetLabel = "General Fund agencies outside K-12 and Medicaid & Health";
    } else {
      const src = gfDepts.find((d) => d.id === offsetMode && d.id !== targetDept.id);
      if (src) {
        offsetPoolGf = src.general_fund;
        offsetLabel = src.name;
        includesMedicaidOffset = src.policy_area === "health";
      }
    }
    const cutPct = offsetPoolGf > 0 ? (addDollarsTotal / offsetPoolGf) * 100 : Infinity;
    const targetGrowthPct =
      targetDept.general_fund > 0 ? (addDollarsTotal / targetDept.general_fund) * 100 : Infinity;
    return {
      offsetPoolGf,
      offsetLabel,
      cutPct,
      targetGrowthPct,
      exceedsPool: addDollarsTotal > offsetPoolGf,
      involvesFmap: targetDept.policy_area === "health" || includesMedicaidOffset,
    };
  }, [targetDept, offsetMode, gfDepts, addDollarsTotal]);

  const isPickerPinned = pinnedItems.some((p) => p.id === pickerDeptId);
  const atPinLimit = pinnedItems.length >= 4;

  return (
    <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
      {/* Header tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onTabChange("compare")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              activeTab === "compare"
                ? "bg-cobalt text-white shadow-sm"
                : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            }`}
          >
            <GitCompare className="h-3.5 w-3.5" />
            Side-by-Side Scale Compare ({pinnedItems.length})
          </button>
          <button
            type="button"
            onClick={() => onTabChange("tradeoff")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              activeTab === "tradeoff"
                ? "bg-cobalt text-white shadow-sm"
                : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            General Fund Tradeoff Calculator
          </button>
        </div>

        <span className="text-[11px] text-slate-500">
          {activeTab === "compare"
            ? "Compare any agencies or programs in both All Funds and General Fund"
            : "Test what a General Fund increase requires from other agencies"}
        </span>
      </div>

      {activeTab === "compare" ? (
        <div className="mt-4 space-y-4">
          {/* Add department / presets */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 w-full flex-wrap items-center gap-2 sm:w-auto">
              <select
                value={pickerDeptId}
                onChange={(e) => setPickerDeptId(e.target.value)}
                className="w-full min-w-0 max-w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-charcoal focus:border-cobalt focus:outline-none sm:max-w-xs"
              >
                {stateData.departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({fmt(d.all_funds)})
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={isPickerPinned || atPinLimit}
                onClick={() => {
                  const d = stateData.departments.find((x) => x.id === pickerDeptId);
                  if (!d) return;
                  onAddPin({
                    id: d.id,
                    kind: "department",
                    name: d.name,
                    subtitle: POLICY_AREAS[d.policy_area].label,
                    policyArea: d.policy_area,
                    deptId: d.id,
                    all_funds: d.all_funds,
                    general_fund: d.general_fund,
                    federal_funds: d.federal_funds,
                    other_funds: d.other_funds,
                    color: POLICY_AREAS[d.policy_area].color,
                  });
                }}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-xs font-semibold ring-1 transition-colors ${
                  isPickerPinned || atPinLimit
                    ? "cursor-not-allowed bg-slate-100 text-slate-400 ring-slate-200"
                    : "bg-white text-cobalt ring-cobalt/40 hover:bg-cobalt/5"
                }`}
              >
                <Plus className="h-3.5 w-3.5" />
                {isPickerPinned ? "Already pinned" : atPinLimit ? "Compare full (4 max)" : "Add to compare"}
              </button>
            </div>

            <div className="flex items-center gap-3">
              {(pinLimitMsg || atPinLimit) && (
                <span className="text-[11px] font-medium text-amber-700">
                  Max 4 pinned items reached. Remove one to add another.
                </span>
              )}
              {pinnedItems.length > 0 && (
                <button
                  type="button"
                  onClick={onClearPins}
                  className="text-[11px] font-medium text-slate-500 hover:text-charcoal hover:underline"
                >
                  Clear pinned
                </button>
              )}
            </div>
          </div>

          {/* Preset pills */}
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span className="font-semibold uppercase tracking-wider text-slate-400">Presets:</span>
            {presets.map((pr) => (
              <button
                key={pr.label}
                type="button"
                onClick={() => {
                  onClearPins();
                  pr.items.forEach((it) => onAddPin(it));
                }}
                className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 font-medium text-slate-600 hover:border-cobalt/50 hover:text-cobalt"
              >
                {pr.label}
              </button>
            ))}
          </div>

          {pinnedItems.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-white px-4 py-6 text-center text-xs text-slate-500">
              Click a preset above, pick an agency from the dropdown, or click any bar on the Sankey and press <strong>Pin to Compare</strong>.
            </div>
          ) : (
            <div className="space-y-3">
              {pinnedItems.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-slate-200 bg-white p-3.5"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span
                          className="inline-block h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: item.color }}
                        />
                        <span className="font-serif text-sm font-semibold text-charcoal">
                          {item.name}
                        </span>
                        {item.subtitle && (
                          <span className="text-[11px] text-slate-500">{item.subtitle}</span>
                        )}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => onRemovePin(item.id)}
                      aria-label={`Remove ${item.name}`}
                      className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="mt-2.5 grid gap-2.5 sm:grid-cols-2">
                    <div>
                      <div className="flex justify-between text-[11px] text-slate-600 tabular-nums">
                        <span>All Funds ({fmtPct(item.all_funds, meta.total_all_funds)} of state)</span>
                        <strong className="text-charcoal">{fmt(item.all_funds)}</strong>
                      </div>
                      <div className="mt-1 h-2.5 w-full overflow-hidden rounded bg-slate-100">
                        <div
                          className="h-full rounded"
                          style={{
                            width: `${Math.max(2, (item.all_funds / compareMaxAll) * 100)}%`,
                            backgroundColor: item.color,
                          }}
                        />
                      </div>
                    </div>
                    <div>
                      <div className="flex justify-between text-[11px] text-slate-600 tabular-nums">
                        <span>General Fund ({fmtPct(item.general_fund, meta.total_general_fund)} of state GF)</span>
                        <strong className="text-charcoal">{fmt(item.general_fund)}</strong>
                      </div>
                      <div className="mt-1 h-2.5 w-full overflow-hidden rounded bg-slate-100">
                        <div
                          className="h-full rounded"
                          style={{
                            width: `${item.general_fund > 0 ? Math.max(2, (item.general_fund / compareMaxGf) * 100) : 0}%`,
                            backgroundColor: FUND_META.general_fund.color,
                          }}
                        />
                      </div>
                    </div>
                  </div>
                </div>
              ))}

              {pinnedItems.length >= 2 && (
                <div className="rounded-lg bg-white px-3.5 py-2 text-xs text-slate-700 ring-1 ring-slate-200 tabular-nums">
                  {(() => {
                    const sortedAll = [...pinnedItems].sort((a, b) => b.all_funds - a.all_funds);
                    const big = sortedAll[0];
                    const small = sortedAll[sortedAll.length - 1];
                    const allRatio = small.all_funds > 0 ? (big.all_funds / small.all_funds).toFixed(1) : "n/a";
                    const sortedGf = [...pinnedItems].sort((a, b) => b.general_fund - a.general_fund);
                    const bigGf = sortedGf[0];
                    const smallGf = sortedGf[sortedGf.length - 1];
                    const gfRatio =
                      smallGf.general_fund > 0
                        ? `${(bigGf.general_fund / smallGf.general_fund).toFixed(1)}x`
                        : "infinite (smallest has $0 GF)";
                    return (
                      <span>
                        Ratio in this comparison: <strong>{big.name}</strong> is{" "}
                        <strong className="text-cobalt">{allRatio}x</strong> larger than{" "}
                        <strong>{small.name}</strong> in All Funds, while{" "}
                        <strong>{bigGf.name}</strong> is{" "}
                        <strong className="text-cobalt">{gfRatio}</strong> larger than{" "}
                        <strong>{smallGf.name}</strong> in General Fund dollars.
                      </span>
                    );
                  })()}
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {/* Controls */}
          <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <div>
              <label className="block text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                1. Agency to expand (General Fund)
              </label>
              <select
                value={targetDept?.id ?? ""}
                onChange={(e) => onTargetDeptChange(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-charcoal focus:border-cobalt focus:outline-none"
              >
                {gfDepts.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} (GF: {fmtDollars(d.general_fund, "enacted")})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-baseline justify-between text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                <span>
                  2. New General Fund added ({meta.cycle === "biennial" ? `2-year ${meta.fiscal_period}` : meta.fiscal_period})
                </span>
                <span className="font-serif text-sm font-bold text-cobalt tabular-nums">
                  +{fmtDollars(addDollarsTotal, "enacted")}
                </span>
              </div>
              <input
                type="range"
                min={25}
                max={maxAddMillions}
                step={25}
                value={effectiveAddMillions}
                onChange={(e) => setAddMillions(Number(e.target.value))}
                className="mt-2 w-full accent-cobalt"
              />
              <div className="mt-1 flex justify-between text-[10px] text-slate-400 tabular-nums">
                <span>+$25M</span>
                <span>+{fmtDollars(maxAddMillions * 500_000, "enacted")}</span>
                <span>+{fmtDollars(maxAddMillions * 1_000_000, "enacted")}</span>
              </div>
            </div>

            <div>
              <label className="block text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                3. Offset from (General Fund pool)
              </label>
              <select
                value={offsetMode}
                onChange={(e) => setOffsetMode(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-charcoal focus:border-cobalt focus:outline-none"
              >
                <option value="all_other">All other General Fund agencies proportionally</option>
                <option value="non_k12_medicaid">
                  Agencies outside K-12 &amp; Medicaid/Health proportionally
                </option>
                <optgroup label="Single agency offset">
                  {gfDepts
                    .filter((d) => d.id !== targetDept?.id)
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name} (GF: {fmtDollars(d.general_fund, "enacted")})
                      </option>
                    ))}
                </optgroup>
              </select>
            </div>
          </div>

          {/* Result card */}
          {tradeoffCalc && targetDept && (
            <div className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4">
              <div>
                <div className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                  Required General Fund offset
                </div>
                <div className="mt-1 font-serif text-3xl font-bold text-charcoal tabular-nums">
                  {Number.isFinite(tradeoffCalc.cutPct)
                    ? `-${tradeoffCalc.cutPct.toFixed(tradeoffCalc.cutPct >= 10 ? 1 : 2)}%`
                    : "n/a"}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">
                  Adding <strong className="text-cobalt">+{fmtDollars(addDollarsTotal, "enacted")}</strong>{" "}
                  ({Number.isFinite(tradeoffCalc.targetGrowthPct)
                    ? `+${tradeoffCalc.targetGrowthPct.toFixed(1)}%`
                    : ""}) to <strong>{targetDept.name}</strong> requires cutting{" "}
                  <strong>{tradeoffCalc.offsetLabel}</strong> by{" "}
                  <strong>
                    {Number.isFinite(tradeoffCalc.cutPct)
                      ? `${tradeoffCalc.cutPct.toFixed(2)}%`
                      : "more than 100%"}
                  </strong>{" "}
                  (out of a {fmtDollars(tradeoffCalc.offsetPoolGf, "enacted")} General Fund base).
                </p>

                {tradeoffCalc.exceedsPool && (
                  <div className="mt-3 flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    <span>
                      This increase exceeds 100% of the selected offset pool&apos;s entire General Fund appropriation. You would have to eliminate that agency completely and still find{" "}
                      <strong>{fmtDollars(addDollarsTotal - tradeoffCalc.offsetPoolGf, "enacted")}</strong> elsewhere.
                    </span>
                  </div>
                )}

                {tradeoffCalc.involvesFmap && (
                  <div className="mt-3 flex items-start gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-700">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cobalt" />
                    <span>
                      Note on federal match: changing General Fund dollars inside Medicaid &amp; Health agencies typically adds or forfeits federal FMAP matching dollars on top of the state General Fund shift shown here.
                    </span>
                  </div>
                )}
              </div>

              <div className="mt-4 space-y-2 border-t border-slate-100 pt-3 text-[11px] text-slate-600 tabular-nums">
                <div className="flex justify-between">
                  <span>{targetDept.short_name} GF before / after</span>
                  <strong>
                    {fmtDollars(targetDept.general_fund, "enacted")} -&gt;{" "}
                    {fmtDollars(targetDept.general_fund + addDollarsTotal, "enacted")}
                  </strong>
                </div>
                <div className="flex justify-between">
                  <span>Offset pool GF remaining</span>
                  <strong>
                    {fmtDollars(Math.max(0, tradeoffCalc.offsetPoolGf - addDollarsTotal), "enacted")}
                  </strong>
                </div>
                <div className="flex justify-between">
                  <span>Annualized impact</span>
                  <strong>
                    {fmtDollars(addDollarsTotal / meta.years_in_cycle, "enacted")}/yr
                  </strong>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
