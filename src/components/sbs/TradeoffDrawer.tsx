import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Info, SlidersHorizontal } from "lucide-react";
import {
  type DisplayBasis,
  type StateBudgetDetail,
  fmtDollars,
} from "@/config/stateBudgetSankey";

interface Props {
  stateData: StateBudgetDetail;
  basis: DisplayBasis;
  tradeoffTargetDeptId: string;
  onTargetDeptChange: (id: string) => void;
}

export default function TradeoffDrawer({
  stateData,
  basis,
  tradeoffTargetDeptId,
  onTargetDeptChange,
}: Props) {
  const meta = stateData.meta;

  // Tradeoff calculator state
  const [addMillions, setAddMillions] = useState<number>(250);
  const [offsetMode, setOffsetMode] = useState<string>("all_other"); // "all_other" | "non_k12_medicaid" | dept.id

  useEffect(() => {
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

  return (
    <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <h3 className="inline-flex items-center gap-1.5 font-serif text-sm font-semibold text-charcoal">
          <SlidersHorizontal className="h-4 w-4 text-cobalt" />
          General Fund Tradeoff Calculator
        </h3>
        <span className="text-[11px] text-slate-500">
          Test what a General Fund increase requires from other agencies
        </span>
      </div>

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
    </div>
  );
}
