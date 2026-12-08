import { useEffect, useMemo, useState } from "react";
import { ArrowRight, ChevronRight, RotateCcw, SlidersHorizontal } from "lucide-react";
import {
  type DepartmentNode,
  type DisplayBasis,
  type ExplainRef,
  type FundLens,
  FUND_META,
  type LineItemNode,
  POLICY_AREAS,
  type PolicyAreaId,
  type ProgramNode,
  type StateBudgetDetail,
  fmtDollars,
  fmtPct,
  fundAmount,
  scaleBasis,
} from "@/config/stateBudgetSankey";
import ExplainBlock from "@/components/sbs/ExplainBlock";

export type ZoomState =
  | { level: "statewide" }
  | { level: "policy"; policyId: PolicyAreaId }
  | { level: "department"; deptId: string }
  | { level: "program"; deptId: string; programId: string };

export interface InspectableNode {
  id: string;
  kind: "fund" | "policy" | "department" | "program" | "line" | "rollup";
  name: string;
  subtitle?: string;
  policyArea: PolicyAreaId;
  all_funds: number;
  general_fund: number;
  federal_funds: number;
  other_funds: number;
  fy1?: number;
  fy2?: number;
  citation?: string;
  deptId?: string;
  programId?: string;
  color: string;
}

/**
 * Which official description an inspected node gets. Rollups ("Other programs in X") have no
 * text of their own, so they resolve to the program or agency they sit in, labeled "Part of".
 */
export function toExplainRef(node: InspectableNode | null): ExplainRef | null {
  if (!node) return null;
  const isRollup = node.id.startsWith("rollup-");
  if (node.kind === "line") return { kind: "line", id: node.id, deptId: node.deptId, programId: node.programId };
  if (node.kind === "program") {
    return isRollup
      ? { kind: "line", id: node.id, deptId: node.deptId, programId: node.programId }
      : { kind: "program", id: node.id, deptId: node.deptId, programId: node.id };
  }
  if (node.kind === "department" && node.deptId) {
    return isRollup
      ? { kind: "program", id: node.id, deptId: node.deptId }
      : { kind: "department", id: node.deptId, deptId: node.deptId };
  }
  return null;
}

interface Props {
  stateData: StateBudgetDetail;
  lens: FundLens;
  basis: DisplayBasis;
  zoom: ZoomState;
  onZoomChange: (next: ZoomState) => void;
  highlightedLineId?: string | null;
  onModelTradeoff: (deptId: string) => void;
  onResetLens?: () => void;
}

interface ColNode {
  id: string;
  label: string;
  fullName: string;
  value: number; // scaled value for current lens
  rawAll: number;
  rawGf: number;
  rawFed: number;
  rawOth: number;
  color: string;
  tint: string;
  top: number;
  bot: number;
  labelY: number;
  meta: InspectableNode;
}

interface RibbonLink {
  id: string;
  srcId: string;
  tgtId: string;
  srcCol: 1 | 2 | 3;
  srcTop: number;
  srcBot: number;
  tgtTop: number;
  tgtBot: number;
  color: string;
  value: number;
  label: string;
}

const COL_TOP = 58;
const COL_BOT_3 = 716;
const COL_BOT_4 = 816;
const CHARCOAL = "#3B3B3B";

function useIsWideDesktop(): boolean {
  const [wide, setWide] = useState(() =>
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia("(min-width: 1024px)").matches
      : true,
  );
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(min-width: 1024px)");
    const onChange = () => setWide(mq.matches);
    setWide(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);
  return wide;
}

function bandPath(x1: number, x2: number, srcTop: number, srcBot: number, tgtTop: number, tgtBot: number): string {
  const cx = x1 + (x2 - x1) * 0.5;
  return [
    `M ${x1} ${srcTop}`,
    `C ${cx} ${srcTop} ${cx} ${tgtTop} ${x2} ${tgtTop}`,
    `L ${x2} ${tgtBot}`,
    `C ${cx} ${tgtBot} ${cx} ${srcBot} ${x1} ${srcBot}`,
    "Z",
  ].join(" ");
}

function truncateText(s: string, maxLen: number): string {
  if (s.length <= maxLen) return s;
  return s.slice(0, maxLen - 1).trimEnd() + "…";
}

function slotLabels(
  bars: Array<{ top: number; bot: number }>,
  minGap: number,
  topBound: number,
  botBound: number,
): number[] {
  if (bars.length === 0) return [];
  const ys = bars.map((b) => (b.top + b.bot) / 2);
  for (let i = 1; i < ys.length; i++) {
    if (ys[i] < ys[i - 1] + minGap) {
      ys[i] = ys[i - 1] + minGap;
    }
  }
  if (ys[ys.length - 1] > botBound) {
    ys[ys.length - 1] = botBound;
    for (let i = ys.length - 2; i >= 0; i--) {
      if (ys[i] > ys[i + 1] - minGap) {
        ys[i] = ys[i + 1] - minGap;
      }
    }
  }
  if (ys[0] < topBound) {
    ys[0] = topBound;
    for (let i = 1; i < ys.length; i++) {
      if (ys[i] < ys[i - 1] + minGap) {
        ys[i] = Math.min(botBound, ys[i - 1] + minGap);
      }
    }
  }
  return ys;
}

function layoutColumnStack(
  items: Array<Omit<ColNode, "top" | "bot" | "labelY">>,
  gap: number,
  minLabelGap: number,
  colBot = COL_BOT_3,
): ColNode[] {
  if (items.length === 0) return [];
  const total = items.reduce((s, x) => s + x.value, 0);
  if (total <= 0) return [];
  const colH = colBot - COL_TOP;
  const usableH = Math.max(40, colH - (items.length - 1) * gap);
  let y = COL_TOP;
  const rawBars = items.map((item) => {
    const h = Math.max(2, (item.value / total) * usableH);
    const top = y;
    const bot = y + h;
    y = bot + gap;
    return { ...item, top, bot };
  });
  // Normalize last bar if min-height clamping pushed past colBot
  const overflow = rawBars[rawBars.length - 1].bot - colBot;
  if (overflow > 0.5) {
    const scale = usableH / (rawBars[rawBars.length - 1].bot - COL_TOP - (items.length - 1) * gap);
    let cy = COL_TOP;
    for (const b of rawBars) {
      const h = (b.bot - b.top) * scale;
      b.top = cy;
      b.bot = cy + h;
      cy = b.bot + gap;
    }
  }
  const maxFitGap = items.length > 1 ? (colBot - COL_TOP - 18) / (items.length - 1) : minLabelGap;
  const effectiveMinGap = Math.min(minLabelGap, maxFitGap);
  const labelYs = slotLabels(rawBars, effectiveMinGap, COL_TOP + 10, colBot - 8);
  return rawBars.map((b, i) => ({ ...b, labelY: labelYs[i] }));
}

export default function SankeyCanvas({
  stateData,
  lens,
  basis,
  zoom,
  onZoomChange,
  highlightedLineId,
  onModelTradeoff,
  onResetLens,
}: Props) {
  const [hoverNodeId, setHoverNodeId] = useState<string | null>(null);
  const [hoverRibbonId, setHoverRibbonId] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<InspectableNode | null>(null);
  const selectedExplainRef = useMemo(() => toExplainRef(selectedNode), [selectedNode]);
  const [showAllTail, setShowAllTail] = useState(false);

  const isWideDesktop = useIsWideDesktop();
  const use4Col = isWideDesktop && (zoom.level === "statewide" || zoom.level === "policy");

  useEffect(() => {
    setHoverNodeId(null);
    setHoverRibbonId(null);
  }, [zoom, stateData.meta.abbr, lens, use4Col]);

  useEffect(() => {
    setSelectedNode(null);
  }, [stateData.meta.abbr]);

  // A line reached from quick search or the ledger opens in the inspector, so its
  // "What this is" text is right there without a second click.
  useEffect(() => {
    if (!highlightedLineId) return;
    for (const d of stateData.departments) {
      for (const pr of d.programs) {
        const ln = pr.lines.find((x) => x.id === highlightedLineId);
        if (!ln) continue;
        const pm = POLICY_AREAS[d.policy_area];
        setSelectedNode({
          id: ln.id,
          kind: "line",
          name: ln.name,
          subtitle: `${d.short_name} › ${pr.name}`,
          policyArea: d.policy_area,
          deptId: d.id,
          programId: pr.id,
          citation: ln.citation,
          all_funds: ln.all_funds,
          general_fund: ln.general_fund,
          federal_funds: ln.federal_funds,
          other_funds: ln.other_funds,
          fy1: ln.fy1,
          fy2: ln.fy2,
          color: pm.color,
        });
        return;
      }
    }
  }, [highlightedLineId, stateData]);

  const meta = stateData.meta;
  // Ohio's middle level is the fund group (GRF, FED, DPF), not a program; label it honestly.
  const programsLabel = meta.program_label ? `${meta.program_label}s` : "Programs";
  const programsWord = programsLabel.toLowerCase();
  const valOf = (obj: { all_funds: number; general_fund: number; federal_funds: number; other_funds: number }) =>
    fundAmount(obj, lens);
  const fmt = (raw: number) => fmtDollars(scaleBasis(raw, meta, basis), basis);

  const sortedDepts = useMemo(
    () =>
      [...stateData.departments].sort(
        (a, b) => fundAmount(b, lens) - fundAmount(a, lens),
      ),
    [stateData.departments, lens],
  );

  const activeDept: DepartmentNode | undefined = useMemo(() => {
    if (zoom.level === "department" || zoom.level === "program") {
      return stateData.departments.find((d) => d.id === zoom.deptId);
    }
    return undefined;
  }, [stateData.departments, zoom]);

  const activeProg: ProgramNode | undefined = useMemo(() => {
    if (zoom.level === "program" && activeDept) {
      return activeDept.programs.find((p) => p.id === zoom.programId);
    }
    return undefined;
  }, [activeDept, zoom]);

  // Build 3-column Sankey graph for the active zoom level & fund lens
  const graph = useMemo(() => {
    const lensTitle =
      lens === "all_funds"
        ? "All Funds"
        : FUND_META[lens].label;

    type PreNode = Omit<ColNode, "top" | "bot" | "labelY">;
    let col1Title = "Fund Sources";
    let col2Title = "Policy Areas";
    let col3Title = "Departments";
    let col4Title = "Top Enacted Line Items";

    let col1Items: PreNode[] = [];
    let col2Items: PreNode[] = [];
    let col3Items: PreNode[] = [];
    let col4Items: PreNode[] = [];

    // Flows between col1 -> col2, col2 -> col3, and col3 -> col4 keyed as `${srcId}__${tgtId}`
    const flow12 = new Map<string, number>();
    const flow23 = new Map<string, number>();
    const flow34 = new Map<string, number>();

    const makeFundCol1 = (
      scopeLabel: string,
      totAll: number,
      totGf: number,
      totFed: number,
      totOth: number,
      policyHint: PolicyAreaId = "general_gov",
    ): PreNode[] => {
      if (lens === "all_funds") {
        const list: PreNode[] = [];
        if (totGf > 0) {
          list.push({
            id: "fund-gf",
            label: "General Fund",
            fullName: `General Fund (${scopeLabel})`,
            value: totGf,
            rawAll: totGf,
            rawGf: totGf,
            rawFed: 0,
            rawOth: 0,
            color: FUND_META.general_fund.color,
            tint: FUND_META.general_fund.tint,
            meta: {
              id: "fund-gf",
              kind: "fund",
              name: "General Fund",
              subtitle: `State revenue with the fewest legal limits in ${scopeLabel}`,
              policyArea: policyHint,
              all_funds: totGf,
              general_fund: totGf,
              federal_funds: 0,
              other_funds: 0,
              color: FUND_META.general_fund.color,
            },
          });
        }
        if (totFed > 0) {
          list.push({
            id: "fund-fed",
            label: "Federal Funds",
            fullName: `Federal Funds (${scopeLabel})`,
            value: totFed,
            rawAll: totFed,
            rawGf: 0,
            rawFed: totFed,
            rawOth: 0,
            color: FUND_META.federal_funds.color,
            tint: FUND_META.federal_funds.tint,
            meta: {
              id: "fund-fed",
              kind: "fund",
              name: "Federal Funds",
              subtitle: `Federal grants, including the federal share of Medicaid, in ${scopeLabel}`,
              policyArea: policyHint,
              all_funds: totFed,
              general_fund: 0,
              federal_funds: totFed,
              other_funds: 0,
              color: FUND_META.federal_funds.color,
            },
          });
        }
        if (totOth > 0) {
          list.push({
            id: "fund-oth",
            label: "Other State Funds",
            fullName: `Other State & Dedicated Funds (${scopeLabel})`,
            value: totOth,
            rawAll: totOth,
            rawGf: 0,
            rawFed: 0,
            rawOth: totOth,
            color: FUND_META.other_funds.color,
            tint: FUND_META.other_funds.tint,
            meta: {
              id: "fund-oth",
              kind: "fund",
              name: "Other State & Dedicated Funds",
              subtitle: `Dedicated fees, fuel taxes, lottery, tuition & trusts in ${scopeLabel}`,
              policyArea: policyHint,
              all_funds: totOth,
              general_fund: 0,
              federal_funds: 0,
              other_funds: totOth,
              color: FUND_META.other_funds.color,
            },
          });
        }
        return list;
      }
      const singleVal =
        lens === "general_fund" ? totGf : lens === "federal_funds" ? totFed : totOth;
      const fm = FUND_META[lens];
      return singleVal > 0
        ? [
            {
              id: `fund-${lens}`,
              label: fm.shortLabel,
              fullName: `${fm.label} (${scopeLabel})`,
              value: singleVal,
              rawAll: totAll,
              rawGf: totGf,
              rawFed: totFed,
              rawOth: totOth,
              color: fm.color,
              tint: fm.tint,
              meta: {
                id: `fund-${lens}`,
                kind: "fund",
                name: fm.label,
                subtitle: `${scopeLabel} under ${fm.label} lens`,
                policyArea: policyHint,
                all_funds: totAll,
                general_fund: totGf,
                federal_funds: totFed,
                other_funds: totOth,
                color: fm.color,
              },
            },
          ]
        : [];
    };

    if (zoom.level === "statewide") {
      const visibleDepts = stateData.departments.filter((d) => valOf(d) > 0);
      const totAll = visibleDepts.reduce((s, d) => s + d.all_funds, 0);
      const totGf = visibleDepts.reduce((s, d) => s + d.general_fund, 0);
      const totFed = visibleDepts.reduce((s, d) => s + d.federal_funds, 0);
      const totOth = visibleDepts.reduce((s, d) => s + d.other_funds, 0);

      col1Items = makeFundCol1(meta.name, totAll, totGf, totFed, totOth);

      // Group departments by Policy Area sorted largest policy area -> bottom
      const deptsByPolicy = new Map<PolicyAreaId, DepartmentNode[]>();
      for (const d of visibleDepts) {
        const list = deptsByPolicy.get(d.policy_area) ?? [];
        list.push(d);
        deptsByPolicy.set(d.policy_area, list);
      }

      const sortedPolicies = [...stateData.policy_areas]
        .filter((p) => valOf(p) > 0)
        .sort((a, b) => valOf(b) - valOf(a));

      // Allocate individual department slots globally while keeping policy-area grouping so ZERO ribbons cross
      const totalVal = sortedPolicies.reduce((s, p) => s + valOf(p), 0);
      const maxIndividual = use4Col ? (showAllTail ? 16 : 11) : (showAllTail ? 34 : 18);
      const globalTopIds = new Set(
        [...visibleDepts]
          .sort((a, b) => valOf(b) - valOf(a))
          .slice(0, maxIndividual)
          .map((d) => d.id),
      );

      // First determine shown depts & per-policy tails across all policy areas
      const policyBundles = sortedPolicies.map((pa) => {
        const pDepts = [...(deptsByPolicy.get(pa.id) ?? [])].sort((a, b) => valOf(b) - valOf(a));
        const shown: DepartmentNode[] = [];
        const tail: DepartmentNode[] = [];
        for (const d of pDepts) {
          if (globalTopIds.has(d.id) || (pDepts.length <= 2 && valOf(d) / totalVal > 0.005)) {
            shown.push(d);
          } else {
            tail.push(d);
          }
        }
        if (shown.length === 0 && tail.length > 0) {
          shown.push(tail.shift()!);
        }
        return { pa, pDepts, shown, tail };
      });

      // In 4-column desktop mode, select top enacted line items across shown departments
      const selectedLineKeys = new Set<string>();
      if (use4Col) {
        const allCandidateLines: Array<{ d: DepartmentNode; pr: ProgramNode; ln: LineItemNode; v: number }> = [];
        for (const { shown } of policyBundles) {
          for (const d of shown) {
            let bestForDept: { pr: ProgramNode; ln: LineItemNode; v: number } | null = null;
            for (const pr of d.programs) {
              for (const ln of pr.lines) {
                const lv = valOf(ln);
                if (lv <= 0) continue;
                allCandidateLines.push({ d, pr, ln, v: lv });
                if (!bestForDept || lv > bestForDept.v) {
                  bestForDept = { pr, ln, v: lv };
                }
              }
            }
            if (bestForDept) {
              selectedLineKeys.add(`${d.id}::${bestForDept.pr.id}::${bestForDept.ln.id}`);
            }
          }
        }
        allCandidateLines
          .sort((a, b) => b.v - a.v)
          .slice(0, showAllTail ? 24 : 16)
          .forEach((x) => selectedLineKeys.add(`${x.d.id}::${x.pr.id}::${x.ln.id}`));
      }

      for (const { pa, pDepts, shown, tail } of policyBundles) {
        const pm = POLICY_AREAS[pa.id];
        const pVal = valOf(pa);
        const pId = `pa-${pa.id}`;
        col2Items.push({
          id: pId,
          label: pm.label,
          fullName: pm.label,
          value: pVal,
          rawAll: pa.all_funds,
          rawGf: pa.general_fund,
          rawFed: pa.federal_funds,
          rawOth: pa.other_funds,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: pId,
            kind: "policy",
            name: pm.label,
            subtitle: `${pa.dept_count} agencies · ${pa.line_item_count.toLocaleString()} line items`,
            policyArea: pa.id,
            all_funds: pa.all_funds,
            general_fund: pa.general_fund,
            federal_funds: pa.federal_funds,
            other_funds: pa.other_funds,
            color: pm.color,
          },
        });

        // Flows Col1 -> Col2
        if (lens === "all_funds") {
          if (pa.general_fund > 0) flow12.set(`fund-gf__${pId}`, pa.general_fund);
          if (pa.federal_funds > 0) flow12.set(`fund-fed__${pId}`, pa.federal_funds);
          if (pa.other_funds > 0) flow12.set(`fund-oth__${pId}`, pa.other_funds);
        } else {
          flow12.set(`fund-${lens}__${pId}`, pVal);
        }

        for (const d of shown) {
          const dv = valOf(d);
          col3Items.push({
            id: d.id,
            label: d.short_name,
            fullName: d.name,
            value: dv,
            rawAll: d.all_funds,
            rawGf: d.general_fund,
            rawFed: d.federal_funds,
            rawOth: d.other_funds,
            color: pm.color,
            tint: pm.tint,
            meta: {
              id: d.id,
              kind: "department",
              name: d.name,
              subtitle: `${pm.label} · ${d.programs.length} ${programsWord}`,
              policyArea: pa.id,
              deptId: d.id,
              all_funds: d.all_funds,
              general_fund: d.general_fund,
              federal_funds: d.federal_funds,
              other_funds: d.other_funds,
              color: pm.color,
            },
          });
          flow23.set(`${pId}__${d.id}`, dv);

          if (use4Col) {
            const deptLines = d.programs
              .flatMap((pr) =>
                pr.lines
                  .filter((ln) => valOf(ln) > 0)
                  .map((ln) => ({ pr, ln, v: valOf(ln) })),
              )
              .sort((a, b) => b.v - a.v);

            const lShown = deptLines.filter((x) =>
              selectedLineKeys.has(`${d.id}::${x.pr.id}::${x.ln.id}`),
            );
            const lTail = deptLines.filter(
              (x) => !selectedLineKeys.has(`${d.id}::${x.pr.id}::${x.ln.id}`),
            );
            if (lTail.length === 1) {
              lShown.push(lTail.pop()!);
            }

            for (const { pr, ln, v: lv } of lShown) {
              const lNodeId = `ln4-${d.id}-${pr.id}-${ln.id}`;
              col4Items.push({
                id: lNodeId,
                label: truncateText(ln.name, 36),
                fullName: ln.name,
                value: lv,
                rawAll: ln.all_funds,
                rawGf: ln.general_fund,
                rawFed: ln.federal_funds,
                rawOth: ln.other_funds,
                color: pm.color,
                tint: pm.tint,
                meta: {
                  id: ln.id,
                  kind: "line",
                  name: ln.name,
                  subtitle: `${d.short_name} › ${pr.name}`,
                  policyArea: pa.id,
                  deptId: d.id,
                  programId: pr.id,
                  citation: ln.citation,
                  all_funds: ln.all_funds,
                  general_fund: ln.general_fund,
                  federal_funds: ln.federal_funds,
                  other_funds: ln.other_funds,
                  fy1: ln.fy1,
                  fy2: ln.fy2,
                  color: pm.color,
                },
              });
              flow34.set(`${d.id}__${lNodeId}`, lv);
            }

            if (lTail.length > 0) {
              const tv = lTail.reduce((s, x) => s + x.v, 0);
              const tAll = lTail.reduce((s, x) => s + x.ln.all_funds, 0);
              const tGf = lTail.reduce((s, x) => s + x.ln.general_fund, 0);
              const tFed = lTail.reduce((s, x) => s + x.ln.federal_funds, 0);
              const tOth = lTail.reduce((s, x) => s + x.ln.other_funds, 0);
              const rId = `rollup-dept-lines-${d.id}`;
              col4Items.push({
                id: rId,
                label: `Other ${truncateText(d.short_name, 18)} lines (${lTail.length})`,
                fullName: `${lTail.length} other line items in ${d.name}`,
                value: tv,
                rawAll: tAll,
                rawGf: tGf,
                rawFed: tFed,
                rawOth: tOth,
                color: pm.color,
                tint: pm.tint,
                meta: {
                  id: rId,
                  kind: "department",
                  name: `All line items in ${d.short_name}`,
                  subtitle: `Click to zoom into ${d.name} and inspect all ${deptLines.length} lines`,
                  policyArea: pa.id,
                  deptId: d.id,
                  all_funds: tAll,
                  general_fund: tGf,
                  federal_funds: tFed,
                  other_funds: tOth,
                  color: pm.color,
                },
              });
              flow34.set(`${d.id}__${rId}`, tv);
            }
          }
        }

        if (tail.length > 0) {
          const tVal = tail.reduce((s, d) => s + valOf(d), 0);
          const tAll = tail.reduce((s, d) => s + d.all_funds, 0);
          const tGf = tail.reduce((s, d) => s + d.general_fund, 0);
          const tFed = tail.reduce((s, d) => s + d.federal_funds, 0);
          const tOth = tail.reduce((s, d) => s + d.other_funds, 0);
          const rId = `rollup-pa-${pa.id}`;
          col3Items.push({
            id: rId,
            label: `Other ${pm.shortLabel} (${tail.length})`,
            fullName: `${tail.length} smaller agencies in ${pm.label}`,
            value: tVal,
            rawAll: tAll,
            rawGf: tGf,
            rawFed: tFed,
            rawOth: tOth,
            color: pm.color,
            tint: pm.tint,
            meta: {
              id: rId,
              kind: "rollup",
              name: `Other ${pm.label} agencies (${tail.length})`,
              subtitle: `Click to zoom into ${pm.label} and inspect all ${pDepts.length} agencies`,
              policyArea: pa.id,
              all_funds: tAll,
              general_fund: tGf,
              federal_funds: tFed,
              other_funds: tOth,
              color: pm.color,
            },
          });
          flow23.set(`${pId}__${rId}`, tVal);

          if (use4Col) {
            const r4Id = `rollup4-pa-${pa.id}`;
            col4Items.push({
              id: r4Id,
              label: `Other ${pm.shortLabel} agencies (${tail.length})`,
              fullName: `${tail.length} smaller agencies in ${pm.label}`,
              value: tVal,
              rawAll: tAll,
              rawGf: tGf,
              rawFed: tFed,
              rawOth: tOth,
              color: pm.color,
              tint: pm.tint,
              meta: {
                id: r4Id,
                kind: "rollup",
                name: `Other ${pm.label} agencies (${tail.length})`,
                subtitle: `Click to zoom into ${pm.label} and inspect all ${pDepts.length} agencies`,
                policyArea: pa.id,
                all_funds: tAll,
                general_fund: tGf,
                federal_funds: tFed,
                other_funds: tOth,
                color: pm.color,
              },
            });
            flow34.set(`${rId}__${r4Id}`, tVal);
          }
        }
      }
    } else if (zoom.level === "policy") {
      const pm = POLICY_AREAS[zoom.policyId];
      col2Title = "Departments";
      col3Title = use4Col ? programsLabel : `Top ${programsLabel}`;
      col4Title = "Enacted Line Items";

      const pDepts = stateData.departments
        .filter((d) => d.policy_area === zoom.policyId && valOf(d) > 0)
        .sort((a, b) => valOf(b) - valOf(a));

      const totAll = pDepts.reduce((s, d) => s + d.all_funds, 0);
      const totGf = pDepts.reduce((s, d) => s + d.general_fund, 0);
      const totFed = pDepts.reduce((s, d) => s + d.federal_funds, 0);
      const totOth = pDepts.reduce((s, d) => s + d.other_funds, 0);

      col1Items = makeFundCol1(pm.label, totAll, totGf, totFed, totOth, zoom.policyId);

      const maxDepts = use4Col ? (showAllTail ? 14 : 9) : (showAllTail ? 24 : 12);
      const shownDepts = pDepts.slice(0, maxDepts);
      const tailDepts = pDepts.slice(maxDepts);

      // Budget program slots across shown depts
      const allShownProgs = shownDepts.flatMap((d) =>
        d.programs.filter((p) => valOf(p) > 0).map((p) => ({ d, p, v: valOf(p) })),
      );
      const topProgIds = new Set(
        [...allShownProgs]
          .sort((a, b) => b.v - a.v)
          .slice(0, use4Col ? (showAllTail ? 18 : 13) : (showAllTail ? 28 : 18))
          .map((x) => x.p.id),
      );

      // In 4-column policy mode, pick top enacted line items across the shown programs
      const selectedPolicyLineKeys = new Set<string>();
      if (use4Col) {
        const candidates: Array<{ pr: ProgramNode; ln: LineItemNode; v: number }> = [];
        for (const d of shownDepts) {
          const dProgs = d.programs.filter((p) => valOf(p) > 0).sort((a, b) => valOf(b) - valOf(a));
          const pShown = dProgs.filter((p) => topProgIds.has(p.id));
          if (pShown.length === 0 && dProgs.length > 0) pShown.push(dProgs[0]);
          for (const pr of pShown) {
            let bestLn: LineItemNode | null = null;
            let bestV = -1;
            for (const ln of pr.lines) {
              const lv = valOf(ln);
              if (lv <= 0) continue;
              candidates.push({ pr, ln, v: lv });
              if (lv > bestV) {
                bestV = lv;
                bestLn = ln;
              }
            }
            if (bestLn) {
              selectedPolicyLineKeys.add(`${pr.id}::${bestLn.id}`);
            }
          }
        }
        candidates
          .sort((a, b) => b.v - a.v)
          .slice(0, showAllTail ? 26 : 18)
          .forEach((x) => selectedPolicyLineKeys.add(`${x.pr.id}::${x.ln.id}`));
      }

      for (const d of shownDepts) {
        const dv = valOf(d);
        col2Items.push({
          id: d.id,
          label: d.short_name,
          fullName: d.name,
          value: dv,
          rawAll: d.all_funds,
          rawGf: d.general_fund,
          rawFed: d.federal_funds,
          rawOth: d.other_funds,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: d.id,
            kind: "department",
            name: d.name,
            subtitle: `${pm.label} · ${d.programs.length} ${programsWord}`,
            policyArea: pm.id,
            deptId: d.id,
            all_funds: d.all_funds,
            general_fund: d.general_fund,
            federal_funds: d.federal_funds,
            other_funds: d.other_funds,
            color: pm.color,
          },
        });
        if (lens === "all_funds") {
          if (d.general_fund > 0) flow12.set(`fund-gf__${d.id}`, d.general_fund);
          if (d.federal_funds > 0) flow12.set(`fund-fed__${d.id}`, d.federal_funds);
          if (d.other_funds > 0) flow12.set(`fund-oth__${d.id}`, d.other_funds);
        } else {
          flow12.set(`fund-${lens}__${d.id}`, dv);
        }

        const dProgs = d.programs.filter((p) => valOf(p) > 0).sort((a, b) => valOf(b) - valOf(a));
        const pShown = dProgs.filter((p) => topProgIds.has(p.id));
        const pTail = dProgs.filter((p) => !topProgIds.has(p.id));
        if (pShown.length === 0 && pTail.length > 0) pShown.push(pTail.shift()!);

        for (const pr of pShown) {
          const pv = valOf(pr);
          col3Items.push({
            id: pr.id,
            label: truncateText(pr.name, use4Col ? 24 : 30),
            fullName: `${d.short_name}: ${pr.name}`,
            value: pv,
            rawAll: pr.all_funds,
            rawGf: pr.general_fund,
            rawFed: pr.federal_funds,
            rawOth: pr.other_funds,
            color: pm.color,
            tint: pm.tint,
            meta: {
              id: pr.id,
              kind: "program",
              name: pr.name,
              subtitle: `${d.name} · ${pr.lines.length} line items`,
              policyArea: pm.id,
              deptId: d.id,
              programId: pr.id,
              all_funds: pr.all_funds,
              general_fund: pr.general_fund,
              federal_funds: pr.federal_funds,
              other_funds: pr.other_funds,
              color: pm.color,
            },
          });
          flow23.set(`${d.id}__${pr.id}`, pv);

          if (use4Col) {
            const pLines = pr.lines.filter((ln) => valOf(ln) > 0).sort((a, b) => valOf(b) - valOf(a));
            const lShown = pLines.filter((ln) => selectedPolicyLineKeys.has(`${pr.id}::${ln.id}`));
            const lTail = pLines.filter((ln) => !selectedPolicyLineKeys.has(`${pr.id}::${ln.id}`));
            if (lTail.length === 1) {
              lShown.push(lTail.pop()!);
            }

            for (const ln of lShown) {
              const lv = valOf(ln);
              const lNodeId = `ln4-${pr.id}-${ln.id}`;
              col4Items.push({
                id: lNodeId,
                label: truncateText(ln.name, 36),
                fullName: ln.name,
                value: lv,
                rawAll: ln.all_funds,
                rawGf: ln.general_fund,
                rawFed: ln.federal_funds,
                rawOth: ln.other_funds,
                color: pm.color,
                tint: pm.tint,
                meta: {
                  id: ln.id,
                  kind: "line",
                  name: ln.name,
                  subtitle: `${d.short_name} › ${pr.name}`,
                  policyArea: pm.id,
                  deptId: d.id,
                  programId: pr.id,
                  citation: ln.citation,
                  all_funds: ln.all_funds,
                  general_fund: ln.general_fund,
                  federal_funds: ln.federal_funds,
                  other_funds: ln.other_funds,
                  fy1: ln.fy1,
                  fy2: ln.fy2,
                  color: pm.color,
                },
              });
              flow34.set(`${pr.id}__${lNodeId}`, lv);
            }

            if (lTail.length > 0) {
              const tv = lTail.reduce((s, x) => s + valOf(x), 0);
              const tAll = lTail.reduce((s, x) => s + x.all_funds, 0);
              const tGf = lTail.reduce((s, x) => s + x.general_fund, 0);
              const tFed = lTail.reduce((s, x) => s + x.federal_funds, 0);
              const tOth = lTail.reduce((s, x) => s + x.other_funds, 0);
              const rId = `rollup4-lines-${pr.id}`;
              col4Items.push({
                id: rId,
                label: `Other ${truncateText(pr.name, 16)} (${lTail.length})`,
                fullName: `${lTail.length} smaller line items in ${pr.name}`,
                value: tv,
                rawAll: tAll,
                rawGf: tGf,
                rawFed: tFed,
                rawOth: tOth,
                color: pm.color,
                tint: pm.tint,
                meta: {
                  id: rId,
                  kind: "program",
                  name: `Other line items in ${pr.name} (${lTail.length})`,
                  subtitle: `Click to zoom into ${pr.name} and view all ${pLines.length} lines`,
                  policyArea: pm.id,
                  deptId: d.id,
                  programId: pr.id,
                  all_funds: tAll,
                  general_fund: tGf,
                  federal_funds: tFed,
                  other_funds: tOth,
                  color: pm.color,
                },
              });
              flow34.set(`${pr.id}__${rId}`, tv);
            }
          }
        }
        if (pTail.length > 0) {
          const tv = pTail.reduce((s, x) => s + valOf(x), 0);
          const tAll = pTail.reduce((s, x) => s + x.all_funds, 0);
          const tGf = pTail.reduce((s, x) => s + x.general_fund, 0);
          const tFed = pTail.reduce((s, x) => s + x.federal_funds, 0);
          const tOth = pTail.reduce((s, x) => s + x.other_funds, 0);
          const rId = `rollup-dept-${d.id}`;
          const rMeta: InspectableNode = {
            id: rId,
            kind: "department",
            name: `Other ${programsWord} in ${d.name}`,
            subtitle: `Click to inspect all ${dProgs.length} ${programsWord} in ${d.short_name}`,
            policyArea: pm.id,
            deptId: d.id,
            all_funds: tAll,
            general_fund: tGf,
            federal_funds: tFed,
            other_funds: tOth,
            color: pm.color,
          };
          col3Items.push({
            id: rId,
            label: `Other ${truncateText(d.short_name, 16)} (${pTail.length})`,
            fullName: `${pTail.length} smaller ${programsWord} in ${d.name}`,
            value: tv,
            rawAll: tAll,
            rawGf: tGf,
            rawFed: tFed,
            rawOth: tOth,
            color: pm.color,
            tint: pm.tint,
            meta: rMeta,
          });
          flow23.set(`${d.id}__${rId}`, tv);

          if (use4Col) {
            const r4Id = `${rId}-out4`;
            col4Items.push({
              id: r4Id,
              label: `Other ${truncateText(d.short_name, 16)} ${programsWord} (${pTail.length})`,
              fullName: `${pTail.length} smaller ${programsWord} in ${d.name}`,
              value: tv,
              rawAll: tAll,
              rawGf: tGf,
              rawFed: tFed,
              rawOth: tOth,
              color: pm.color,
              tint: pm.tint,
              meta: rMeta,
            });
            flow34.set(`${rId}__${r4Id}`, tv);
          }
        }
      }

      if (tailDepts.length > 0) {
        const tv = tailDepts.reduce((s, d) => s + valOf(d), 0);
        const tAll = tailDepts.reduce((s, d) => s + d.all_funds, 0);
        const tGf = tailDepts.reduce((s, d) => s + d.general_fund, 0);
        const tFed = tailDepts.reduce((s, d) => s + d.federal_funds, 0);
        const tOth = tailDepts.reduce((s, d) => s + d.other_funds, 0);
        const rId = `tail-depts-${pm.id}`;
        const rNode: PreNode = {
          id: rId,
          label: `Other agencies (${tailDepts.length})`,
          fullName: `${tailDepts.length} smaller agencies in ${pm.label}`,
          value: tv,
          rawAll: tAll,
          rawGf: tGf,
          rawFed: tFed,
          rawOth: tOth,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: rId,
            kind: "rollup",
            name: `Other ${pm.label} agencies (${tailDepts.length})`,
            subtitle: tailDepts.slice(0, 6).map((d) => d.short_name).join(", "),
            policyArea: pm.id,
            all_funds: tAll,
            general_fund: tGf,
            federal_funds: tFed,
            other_funds: tOth,
            color: pm.color,
          },
        };
        col2Items.push(rNode);
        if (lens === "all_funds") {
          if (tGf > 0) flow12.set(`fund-gf__${rId}`, tGf);
          if (tFed > 0) flow12.set(`fund-fed__${rId}`, tFed);
          if (tOth > 0) flow12.set(`fund-oth__${rId}`, tOth);
        } else {
          flow12.set(`fund-${lens}__${rId}`, tv);
        }
        const rOutId = `${rId}-out`;
        col3Items.push({ ...rNode, id: rOutId });
        flow23.set(`${rId}__${rOutId}`, tv);
        if (use4Col) {
          const r4OutId = `${rId}-out4`;
          col4Items.push({ ...rNode, id: r4OutId });
          flow34.set(`${rOutId}__${r4OutId}`, tv);
        }
      }
    } else if (zoom.level === "department" && activeDept) {
      const pm = POLICY_AREAS[activeDept.policy_area];
      col2Title = programsLabel;
      col3Title = "Enacted Line Items";

      col1Items = makeFundCol1(
        activeDept.short_name,
        activeDept.all_funds,
        activeDept.general_fund,
        activeDept.federal_funds,
        activeDept.other_funds,
        activeDept.policy_area,
      );

      const dProgs = activeDept.programs
        .filter((p) => valOf(p) > 0)
        .sort((a, b) => valOf(b) - valOf(a));
      const maxProgs = showAllTail ? 20 : 10;
      const shownProgs = dProgs.slice(0, maxProgs);
      const tailProgs = dProgs.slice(maxProgs);

      const allShownLines = shownProgs.flatMap((pr) =>
        pr.lines.filter((ln) => valOf(ln) > 0).map((ln) => ({ pr, ln, v: valOf(ln) })),
      );
      const topLineIds = new Set(
        [...allShownLines]
          .sort((a, b) => b.v - a.v)
          .slice(0, showAllTail ? 32 : 20)
          .map((x) => `${x.pr.id}::${x.ln.id}`),
      );
      if (highlightedLineId) {
        const match = allShownLines.find((x) => x.ln.id === highlightedLineId);
        if (match) topLineIds.add(`${match.pr.id}::${match.ln.id}`);
      }

      for (const pr of shownProgs) {
        const pv = valOf(pr);
        col2Items.push({
          id: pr.id,
          label: truncateText(pr.name, 26),
          fullName: pr.name,
          value: pv,
          rawAll: pr.all_funds,
          rawGf: pr.general_fund,
          rawFed: pr.federal_funds,
          rawOth: pr.other_funds,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: pr.id,
            kind: "program",
            name: pr.name,
            subtitle: `${activeDept.name} · ${pr.lines.length} line items`,
            policyArea: activeDept.policy_area,
            deptId: activeDept.id,
            programId: pr.id,
            all_funds: pr.all_funds,
            general_fund: pr.general_fund,
            federal_funds: pr.federal_funds,
            other_funds: pr.other_funds,
            color: pm.color,
          },
        });
        if (lens === "all_funds") {
          if (pr.general_fund > 0) flow12.set(`fund-gf__${pr.id}`, pr.general_fund);
          if (pr.federal_funds > 0) flow12.set(`fund-fed__${pr.id}`, pr.federal_funds);
          if (pr.other_funds > 0) flow12.set(`fund-oth__${pr.id}`, pr.other_funds);
        } else {
          flow12.set(`fund-${lens}__${pr.id}`, pv);
        }

        const pLines = pr.lines.filter((ln) => valOf(ln) > 0).sort((a, b) => valOf(b) - valOf(a));
        const lShown = pLines.filter((ln) => topLineIds.has(`${pr.id}::${ln.id}`));
        const lTail = pLines.filter((ln) => !topLineIds.has(`${pr.id}::${ln.id}`));
        if (lShown.length === 0 && lTail.length > 0) lShown.push(lTail.shift()!);

        for (const ln of lShown) {
          const lv = valOf(ln);
          const lNodeId = `ln-${pr.id}-${ln.id}`;
          col3Items.push({
            id: lNodeId,
            label: truncateText(ln.name, 30),
            fullName: ln.name,
            value: lv,
            rawAll: ln.all_funds,
            rawGf: ln.general_fund,
            rawFed: ln.federal_funds,
            rawOth: ln.other_funds,
            color: pm.color,
            tint: pm.tint,
            meta: {
              id: ln.id,
              kind: "line",
              name: ln.name,
              subtitle: `${activeDept.short_name} › ${pr.name}`,
              policyArea: activeDept.policy_area,
              deptId: activeDept.id,
              programId: pr.id,
              citation: ln.citation,
              all_funds: ln.all_funds,
              general_fund: ln.general_fund,
              federal_funds: ln.federal_funds,
              other_funds: ln.other_funds,
              fy1: ln.fy1,
              fy2: ln.fy2,
              color: pm.color,
            },
          });
          flow23.set(`${pr.id}__${lNodeId}`, lv);
        }
        if (lTail.length > 0) {
          const tv = lTail.reduce((s, x) => s + valOf(x), 0);
          const rId = `rollup-lines-${pr.id}`;
          col3Items.push({
            id: rId,
            label: `Other ${truncateText(pr.name, 14)} (${lTail.length})`,
            fullName: `${lTail.length} smaller line items in ${pr.name}`,
            value: tv,
            rawAll: lTail.reduce((s, x) => s + x.all_funds, 0),
            rawGf: lTail.reduce((s, x) => s + x.general_fund, 0),
            rawFed: lTail.reduce((s, x) => s + x.federal_funds, 0),
            rawOth: lTail.reduce((s, x) => s + x.other_funds, 0),
            color: pm.color,
            tint: pm.tint,
            meta: {
              id: rId,
              kind: "program",
              name: `Other line items in ${pr.name} (${lTail.length})`,
              subtitle: `Click to zoom into ${pr.name} and view all ${pLines.length} lines`,
              policyArea: activeDept.policy_area,
              deptId: activeDept.id,
              programId: pr.id,
              all_funds: lTail.reduce((s, x) => s + x.all_funds, 0),
              general_fund: lTail.reduce((s, x) => s + x.general_fund, 0),
              federal_funds: lTail.reduce((s, x) => s + x.federal_funds, 0),
              other_funds: lTail.reduce((s, x) => s + x.other_funds, 0),
              color: pm.color,
            },
          });
          flow23.set(`${pr.id}__${rId}`, tv);
        }
      }

      if (tailProgs.length > 0) {
        const tv = tailProgs.reduce((s, x) => s + valOf(x), 0);
        const tAll = tailProgs.reduce((s, x) => s + x.all_funds, 0);
        const tGf = tailProgs.reduce((s, x) => s + x.general_fund, 0);
        const tFed = tailProgs.reduce((s, x) => s + x.federal_funds, 0);
        const tOth = tailProgs.reduce((s, x) => s + x.other_funds, 0);
        const rId = `tail-progs-${activeDept.id}`;
        const rNode: PreNode = {
          id: rId,
          label: `Other ${programsWord} (${tailProgs.length})`,
          fullName: `${tailProgs.length} smaller ${programsWord} in ${activeDept.name}`,
          value: tv,
          rawAll: tAll,
          rawGf: tGf,
          rawFed: tFed,
          rawOth: tOth,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: rId,
            kind: "rollup",
            name: `Other programs in ${activeDept.short_name} (${tailProgs.length})`,
            subtitle: tailProgs.slice(0, 5).map((p) => p.name).join(", "),
            policyArea: activeDept.policy_area,
            deptId: activeDept.id,
            all_funds: tAll,
            general_fund: tGf,
            federal_funds: tFed,
            other_funds: tOth,
            color: pm.color,
          },
        };
        col2Items.push(rNode);
        if (lens === "all_funds") {
          if (tGf > 0) flow12.set(`fund-gf__${rId}`, tGf);
          if (tFed > 0) flow12.set(`fund-fed__${rId}`, tFed);
          if (tOth > 0) flow12.set(`fund-oth__${rId}`, tOth);
        } else {
          flow12.set(`fund-${lens}__${rId}`, tv);
        }
        const rOutId = `${rId}-out`;
        col3Items.push({ ...rNode, id: rOutId });
        flow23.set(`${rId}__${rOutId}`, tv);
      }
    } else if (zoom.level === "program" && activeDept && activeProg) {
      const pm = POLICY_AREAS[activeDept.policy_area];
      col2Title = "Program";
      col3Title = "Enacted Line Items";

      col1Items = makeFundCol1(
        activeProg.name,
        activeProg.all_funds,
        activeProg.general_fund,
        activeProg.federal_funds,
        activeProg.other_funds,
        activeDept.policy_area,
      );

      const pv = valOf(activeProg);
      col2Items = [
        {
          id: activeProg.id,
          label: truncateText(activeProg.name, 26),
          fullName: activeProg.name,
          value: pv,
          rawAll: activeProg.all_funds,
          rawGf: activeProg.general_fund,
          rawFed: activeProg.federal_funds,
          rawOth: activeProg.other_funds,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: activeProg.id,
            kind: "program",
            name: activeProg.name,
            subtitle: `${activeDept.name} · ${activeProg.lines.length} line items`,
            policyArea: activeDept.policy_area,
            deptId: activeDept.id,
            programId: activeProg.id,
            all_funds: activeProg.all_funds,
            general_fund: activeProg.general_fund,
            federal_funds: activeProg.federal_funds,
            other_funds: activeProg.other_funds,
            color: pm.color,
          },
        },
      ];
      if (lens === "all_funds") {
        if (activeProg.general_fund > 0) flow12.set(`fund-gf__${activeProg.id}`, activeProg.general_fund);
        if (activeProg.federal_funds > 0) flow12.set(`fund-fed__${activeProg.id}`, activeProg.federal_funds);
        if (activeProg.other_funds > 0) flow12.set(`fund-oth__${activeProg.id}`, activeProg.other_funds);
      } else {
        flow12.set(`fund-${lens}__${activeProg.id}`, pv);
      }

      const linesSorted = activeProg.lines.filter((ln) => valOf(ln) > 0).sort((a, b) => valOf(b) - valOf(a));
      const maxLines = showAllTail ? 34 : 22;
      const shownLines = linesSorted.slice(0, maxLines);
      const tailLines = linesSorted.slice(maxLines);
      if (highlightedLineId) {
        const tailIdx = tailLines.findIndex((ln) => ln.id === highlightedLineId);
        if (tailIdx >= 0) {
          shownLines.push(tailLines.splice(tailIdx, 1)[0]);
        }
      }

      for (const ln of shownLines) {
        const lv = valOf(ln);
        const lNodeId = `ln-${activeProg.id}-${ln.id}`;
        col3Items.push({
          id: lNodeId,
          label: truncateText(ln.name, 32),
          fullName: ln.name,
          value: lv,
          rawAll: ln.all_funds,
          rawGf: ln.general_fund,
          rawFed: ln.federal_funds,
          rawOth: ln.other_funds,
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: ln.id,
            kind: "line",
            name: ln.name,
            subtitle: `${activeDept.short_name} › ${activeProg.name}`,
            policyArea: activeDept.policy_area,
            deptId: activeDept.id,
            programId: activeProg.id,
            citation: ln.citation,
            all_funds: ln.all_funds,
            general_fund: ln.general_fund,
            federal_funds: ln.federal_funds,
            other_funds: ln.other_funds,
            fy1: ln.fy1,
            fy2: ln.fy2,
            color: pm.color,
          },
        });
        flow23.set(`${activeProg.id}__${lNodeId}`, lv);
      }
      if (tailLines.length > 0) {
        const tv = tailLines.reduce((s, x) => s + valOf(x), 0);
        const rId = `tail-lines-${activeProg.id}`;
        col3Items.push({
          id: rId,
          label: `Remaining lines (${tailLines.length})`,
          fullName: `${tailLines.length} smaller line items in ${activeProg.name}`,
          value: tv,
          rawAll: tailLines.reduce((s, x) => s + x.all_funds, 0),
          rawGf: tailLines.reduce((s, x) => s + x.general_fund, 0),
          rawFed: tailLines.reduce((s, x) => s + x.federal_funds, 0),
          rawOth: tailLines.reduce((s, x) => s + x.other_funds, 0),
          color: pm.color,
          tint: pm.tint,
          meta: {
            id: rId,
            kind: "rollup",
            name: `${tailLines.length} smaller line items`,
            subtitle: "Search, or open the Line-Item Ledger below, to inspect every line.",
            policyArea: activeDept.policy_area,
            deptId: activeDept.id,
            programId: activeProg.id,
            all_funds: tailLines.reduce((s, x) => s + x.all_funds, 0),
            general_fund: tailLines.reduce((s, x) => s + x.general_fund, 0),
            federal_funds: tailLines.reduce((s, x) => s + x.federal_funds, 0),
            other_funds: tailLines.reduce((s, x) => s + x.other_funds, 0),
            color: pm.color,
          },
        });
        flow23.set(`${activeProg.id}__${rId}`, tv);
      }
    }

    const hasCol4 = col4Items.length > 0;
    const colBot = hasCol4 ? COL_BOT_4 : COL_BOT_3;
    const vbW = hasCol4 ? 1520 : 1240;
    const vbH = hasCol4 ? 840 : 740;
    const col1X = hasCol4 ? 180 : 188;
    const col1W = hasCol4 ? 20 : 22;
    const col2X = hasCol4 ? 470 : 532;
    const col2W = hasCol4 ? 18 : 20;
    const col3X = hasCol4 ? 790 : 875;
    const col3W = hasCol4 ? 16 : 16;
    const col4X = 1080;
    const col4W = 14;
    const labelRightX = hasCol4 ? 1110 : 905;

    const col1 = layoutColumnStack(col1Items, 16, 44, colBot);
    const col2 = layoutColumnStack(col2Items, zoom.level === "program" ? 16 : 12, 32, colBot);
    const col3 = layoutColumnStack(
      col3Items,
      hasCol4 ? 8 : 5,
      hasCol4 ? 18 : 24,
      colBot,
    );
    const col4 = hasCol4 ? layoutColumnStack(col4Items, 5, 20, colBot) : [];

    const col1Map = new Map(col1.map((n) => [n.id, n]));
    const col2Map = new Map(col2.map((n) => [n.id, n]));
    const col3Map = new Map(col3.map((n) => [n.id, n]));
    const col4Map = new Map(col4.map((n) => [n.id, n]));

    // Build ribbons Col1 -> Col2 (slice sequentially top-to-bottom on both source and target!)
    const ribbons: RibbonLink[] = [];
    const srcCursor1 = new Map(col1.map((n) => [n.id, n.top]));
    const tgtCursor2 = new Map(col2.map((n) => [n.id, n.top]));

    for (const sNode of col1) {
      for (const tNode of col2) {
        const fv = flow12.get(`${sNode.id}__${tNode.id}`) ?? 0;
        if (fv <= 0) continue;
        const sH = ((sNode.bot - sNode.top) * fv) / sNode.value;
        const tH = ((tNode.bot - tNode.top) * fv) / tNode.value;
        const sTop = srcCursor1.get(sNode.id)!;
        const tTop = tgtCursor2.get(tNode.id)!;
        srcCursor1.set(sNode.id, sTop + sH);
        tgtCursor2.set(tNode.id, tTop + tH);
        ribbons.push({
          id: `r12-${sNode.id}-${tNode.id}`,
          srcId: sNode.id,
          tgtId: tNode.id,
          srcCol: 1,
          srcTop: sTop,
          srcBot: sTop + sH,
          tgtTop: tTop,
          tgtBot: tTop + tH,
          color: tNode.tint,
          value: fv,
          label: `${sNode.label} -> ${tNode.label}`,
        });
      }
    }

    // Build ribbons Col2 -> Col3
    const srcCursor2 = new Map(col2.map((n) => [n.id, n.top]));
    const tgtCursor3 = new Map(col3.map((n) => [n.id, n.top]));
    for (const sNode of col2) {
      for (const tNode of col3) {
        const fv = flow23.get(`${sNode.id}__${tNode.id}`) ?? 0;
        if (fv <= 0) continue;
        const sH = ((sNode.bot - sNode.top) * fv) / sNode.value;
        const tH = ((tNode.bot - tNode.top) * fv) / tNode.value;
        const sTop = srcCursor2.get(sNode.id)!;
        const tTop = tgtCursor3.get(tNode.id)!;
        srcCursor2.set(sNode.id, sTop + sH);
        tgtCursor3.set(tNode.id, tTop + tH);
        ribbons.push({
          id: `r23-${sNode.id}-${tNode.id}`,
          srcId: sNode.id,
          tgtId: tNode.id,
          srcCol: 2,
          srcTop: sTop,
          srcBot: sTop + sH,
          tgtTop: tTop,
          tgtBot: tTop + tH,
          color: tNode.tint,
          value: fv,
          label: `${sNode.label} -> ${tNode.label}`,
        });
      }
    }

    // Build ribbons Col3 -> Col4 (when 4-column desktop mode is active)
    if (hasCol4) {
      const srcCursor3 = new Map(col3.map((n) => [n.id, n.top]));
      const tgtCursor4 = new Map(col4.map((n) => [n.id, n.top]));
      for (const sNode of col3) {
        for (const tNode of col4) {
          const fv = flow34.get(`${sNode.id}__${tNode.id}`) ?? 0;
          if (fv <= 0) continue;
          const sH = ((sNode.bot - sNode.top) * fv) / sNode.value;
          const tH = ((tNode.bot - tNode.top) * fv) / tNode.value;
          const sTop = srcCursor3.get(sNode.id)!;
          const tTop = tgtCursor4.get(tNode.id)!;
          srcCursor3.set(sNode.id, sTop + sH);
          tgtCursor4.set(tNode.id, tTop + tH);
          ribbons.push({
            id: `r34-${sNode.id}-${tNode.id}`,
            srcId: sNode.id,
            tgtId: tNode.id,
            srcCol: 3,
            srcTop: sTop,
            srcBot: sTop + sH,
            tgtTop: tTop,
            tgtBot: tTop + tH,
            color: tNode.tint,
            value: fv,
            label: `${sNode.label} -> ${tNode.label}`,
          });
        }
      }
    }

    const totalScopeVal = col1.reduce((s, n) => s + n.value, 0);
    return {
      hasCol4,
      vbW,
      vbH,
      col1X,
      col1W,
      col2X,
      col2W,
      col3X,
      col3W,
      col4X,
      col4W,
      labelRightX,
      col1Title,
      col2Title,
      col3Title,
      col4Title,
      lensTitle,
      col1,
      col2,
      col3,
      col4,
      col1Map,
      col2Map,
      col3Map,
      col4Map,
      ribbons,
      totalScopeVal,
    };
  }, [stateData, lens, zoom, activeDept, activeProg, highlightedLineId, showAllTail, meta.name, use4Col]);

  // Compute connected node/ribbon sets across 3 or 4 columns for hover path tracing
  const activeTrace = useMemo(() => {
    if (!hoverNodeId && !hoverRibbonId) return null;
    const nodeIds = new Set<string>();
    const ribbonIds = new Set<string>();
    let upFrontier = new Set<string>();
    let downFrontier = new Set<string>();

    if (hoverRibbonId) {
      const r = graph.ribbons.find((x) => x.id === hoverRibbonId);
      if (r) {
        ribbonIds.add(r.id);
        nodeIds.add(r.srcId);
        nodeIds.add(r.tgtId);
        upFrontier.add(r.srcId);
        downFrontier.add(r.tgtId);
      }
    } else if (hoverNodeId) {
      nodeIds.add(hoverNodeId);
      upFrontier.add(hoverNodeId);
      downFrontier.add(hoverNodeId);
    }

    for (let hop = 0; hop < 3 && upFrontier.size > 0; hop++) {
      const nextUp = new Set<string>();
      for (const r of graph.ribbons) {
        if (upFrontier.has(r.tgtId)) {
          ribbonIds.add(r.id);
          nodeIds.add(r.srcId);
          nextUp.add(r.srcId);
        }
      }
      upFrontier = nextUp;
    }

    for (let hop = 0; hop < 3 && downFrontier.size > 0; hop++) {
      const nextDown = new Set<string>();
      for (const r of graph.ribbons) {
        if (downFrontier.has(r.srcId)) {
          ribbonIds.add(r.id);
          nodeIds.add(r.tgtId);
          nextDown.add(r.tgtId);
        }
      }
      downFrontier = nextDown;
    }

    return { nodeIds, ribbonIds };
  }, [hoverNodeId, hoverRibbonId, graph]);

  const hoveredNodeObj = useMemo(() => {
    if (!hoverNodeId) return null;
    return (
      graph.col1Map.get(hoverNodeId) ??
      graph.col2Map.get(hoverNodeId) ??
      graph.col3Map.get(hoverNodeId) ??
      graph.col4Map.get(hoverNodeId) ??
      null
    );
  }, [hoverNodeId, graph]);

  const hoveredRibbonObj = useMemo(() => {
    if (!hoverRibbonId) return null;
    return graph.ribbons.find((r) => r.id === hoverRibbonId) ?? null;
  }, [hoverRibbonId, graph]);

  const resolveRibbonTarget = (r: RibbonLink | null): ColNode | null => {
    if (!r) return null;
    if (r.srcCol === 1) return graph.col2Map.get(r.tgtId) ?? null;
    if (r.srcCol === 2) return graph.col3Map.get(r.tgtId) ?? null;
    return graph.col4Map.get(r.tgtId) ?? null;
  };

  const hoveredRibbonTarget = useMemo(
    () => resolveRibbonTarget(hoveredRibbonObj),
    [hoveredRibbonObj, graph],
  );

  const isDrillableKind = (kind: InspectableNode["kind"]) =>
    kind === "policy" || kind === "department" || kind === "program" || kind === "rollup";

  const drillPromptForNode = (node: ColNode | null): string | null => {
    if (!node) return null;
    const k = node.meta.kind;
    if (k === "policy" || k === "department") {
      return `Click to zoom into ${node.label}`;
    }
    if (k === "program" && zoom.level !== "program") {
      return `Click to zoom into ${node.label}`;
    }
    if (k === "rollup") {
      return zoom.level === "statewide"
        ? `Click to explore ${POLICY_AREAS[node.meta.policyArea].label}`
        : showAllTail
          ? "Click to collapse extra rows"
          : "Click to expand more rows";
    }
    return null;
  };

  const handleNodeClick = (node: ColNode) => {
    setSelectedNode(node.meta);
    const k = node.meta.kind;
    if (k === "policy") {
      onZoomChange({ level: "policy", policyId: node.meta.policyArea });
    } else if (k === "department" && node.meta.deptId) {
      onZoomChange({ level: "department", deptId: node.meta.deptId });
    } else if (k === "program" && node.meta.deptId && node.meta.programId) {
      onZoomChange({ level: "program", deptId: node.meta.deptId, programId: node.meta.programId });
    } else if (k === "rollup") {
      if (zoom.level === "statewide") {
        onZoomChange({ level: "policy", policyId: node.meta.policyArea });
      } else {
        setShowAllTail((v) => !v);
      }
    }
  };

  const handleRibbonClick = (r: RibbonLink) => {
    const tgtNode = resolveRibbonTarget(r);
    if (tgtNode) {
      handleNodeClick(tgtNode);
    }
  };

  // Mobile items for stacked list fallback
  const mobileNodes = zoom.level === "statewide" ? graph.col2 : graph.col3;

  return (
    <div>
      {/* Breadcrumb + zoom bar */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3.5 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-1.5 font-sans">
          <button
            type="button"
            onClick={() => {
              onZoomChange({ level: "statewide" });
              setSelectedNode(null);
            }}
            className={`rounded px-1.5 py-0.5 font-semibold transition-colors ${
              zoom.level === "statewide"
                ? "bg-cobalt text-white"
                : "text-cobalt hover:bg-cobalt/10"
            }`}
          >
            {meta.name} (All Agencies)
          </button>

          {(zoom.level === "policy" || zoom.level === "department" || zoom.level === "program") && (
            <>
              <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
              <button
                type="button"
                onClick={() => {
                  const pId =
                    zoom.level === "policy"
                      ? zoom.policyId
                      : activeDept?.policy_area ?? "general_gov";
                  onZoomChange({ level: "policy", policyId: pId });
                }}
                className={`rounded px-1.5 py-0.5 font-semibold transition-colors ${
                  zoom.level === "policy"
                    ? "bg-cobalt text-white"
                    : "text-slate-700 hover:bg-slate-200/70"
                }`}
              >
                {POLICY_AREAS[
                  zoom.level === "policy"
                    ? zoom.policyId
                    : activeDept?.policy_area ?? "general_gov"
                ].label}
              </button>
            </>
          )}

          {(zoom.level === "department" || zoom.level === "program") && activeDept && (
            <>
              <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
              <button
                type="button"
                onClick={() => onZoomChange({ level: "department", deptId: activeDept.id })}
                className={`rounded px-1.5 py-0.5 font-semibold transition-colors ${
                  zoom.level === "department"
                    ? "bg-cobalt text-white"
                    : "text-slate-700 hover:bg-slate-200/70"
                }`}
              >
                {activeDept.short_name}
              </button>
            </>
          )}

          {zoom.level === "program" && activeProg && (
            <>
              <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
              <span className="rounded bg-cobalt px-1.5 py-0.5 font-semibold text-white">
                {truncateText(activeProg.name, 40)}
              </span>
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
          {zoom.level !== "statewide" && (
            <button
              type="button"
              onClick={() => {
                onZoomChange({ level: "statewide" });
                setSelectedNode(null);
              }}
              className="inline-flex items-center gap-1 font-semibold text-cobalt hover:underline"
            >
              <RotateCcw className="h-3 w-3" />
              Reset to statewide
            </button>
          )}
          <select
            aria-label="Jump directly to a department or agency"
            value={activeDept?.id ?? ""}
            onChange={(e) => {
              const id = e.target.value;
              if (!id) {
                onZoomChange({ level: "statewide" });
                setSelectedNode(null);
                return;
              }
              const deptObj = stateData.departments.find((d) => d.id === id);
              onZoomChange({ level: "department", deptId: id });
              if (deptObj) {
                const pm = POLICY_AREAS[deptObj.policy_area];
                setSelectedNode({
                  id: deptObj.id,
                  kind: "department",
                  name: deptObj.name,
                  subtitle: `${pm.label} · ${deptObj.programs.length} programs`,
                  policyArea: deptObj.policy_area,
                  deptId: deptObj.id,
                  all_funds: deptObj.all_funds,
                  general_fund: deptObj.general_fund,
                  federal_funds: deptObj.federal_funds,
                  other_funds: deptObj.other_funds,
                  color: pm.color,
                });
              }
            }}
            className="max-w-[235px] rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-charcoal focus:border-cobalt focus:outline-none"
          >
            <option value="">Jump to agency ({stateData.departments.length})...</option>
            {sortedDepts.map((d) => (
              <option key={d.id} value={d.id}>
                {d.short_name} ({fmt(fundAmount(d, lens))})
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setShowAllTail((v) => !v)}
            className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-slate-400"
          >
            {showAllTail ? "Compact view" : "Expand more rows"}
          </button>
        </div>
      </div>

      {/* Fixed-height live readout strip (never overlaps top-right SVG labels) */}
      <div
        data-testid="sankey-readout-strip"
        className="mb-2 hidden min-h-[38px] items-center justify-between gap-4 rounded-lg border border-slate-200/80 bg-white px-3.5 py-1.5 text-xs sm:flex"
      >
        {hoveredNodeObj ? (
          <>
            <div className="flex min-w-0 items-center gap-2">
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: hoveredNodeObj.color }}
              />
              <span className="truncate font-semibold text-charcoal">{hoveredNodeObj.fullName}</span>
              {drillPromptForNode(hoveredNodeObj) && (
                <span className="shrink-0 rounded bg-cobalt/10 px-1.5 py-0.5 text-[10.5px] font-semibold text-cobalt">
                  {drillPromptForNode(hoveredNodeObj)} ›
                </span>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-3 text-[11px] text-slate-600 tabular-nums">
              <span>
                Shown: <strong className="text-cobalt">{fmt(hoveredNodeObj.value)}</strong> (
                {fmtPct(hoveredNodeObj.value, graph.totalScopeVal)})
              </span>
              <span>All Funds: {fmt(hoveredNodeObj.rawAll)}</span>
              <span>GF: {fmt(hoveredNodeObj.rawGf)} ({fmtPct(hoveredNodeObj.rawGf, hoveredNodeObj.rawAll)})</span>
            </div>
          </>
        ) : hoveredRibbonObj ? (
          <>
            <div className="flex min-w-0 items-center gap-2">
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: hoveredRibbonTarget?.color ?? "#1F1FD6" }}
              />
              <span className="truncate font-semibold text-charcoal">{hoveredRibbonObj.label}</span>
              {drillPromptForNode(hoveredRibbonTarget) && (
                <span className="shrink-0 rounded bg-cobalt/10 px-1.5 py-0.5 text-[10.5px] font-semibold text-cobalt">
                  {drillPromptForNode(hoveredRibbonTarget)} ›
                </span>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-3 text-[11px] text-slate-600 tabular-nums">
              <span>
                Flow: <strong className="text-cobalt">{fmt(hoveredRibbonObj.value)}</strong> (
                {fmtPct(hoveredRibbonObj.value, graph.totalScopeVal)} of view)
              </span>
            </div>
          </>
        ) : (
          <>
            <span className="text-slate-500">
              Hover any ribbon or bar to trace dollars across columns, or click any flow band, bar, or label to zoom deeper.
            </span>
            <span className="shrink-0 text-[11px] font-medium text-slate-400">
              {graph.col1Title} › {graph.col2Title} › {graph.col3Title}
              {graph.hasCol4 ? ` › ${graph.col4Title}` : ""}
            </span>
          </>
        )}
      </div>

      {/* Desktop SVG Sankey */}
      <div className="relative hidden sm:block">
        {graph.totalScopeVal <= 0 || graph.col1.length === 0 ? (
          <div
            data-testid="sankey-empty-state"
            className="flex min-h-[260px] flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center text-sm"
          >
            <div className="font-serif text-base font-semibold text-charcoal">
              No {graph.lensTitle} dollars recorded in this selection
            </div>
            <p className="max-w-md text-xs text-slate-600">
              This agency or program is financed entirely from other fund sources in the enacted budget.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-2">
              {onResetLens && lens !== "all_funds" && (
                <button
                  type="button"
                  onClick={onResetLens}
                  className="rounded-md bg-cobalt px-3 py-1.5 text-xs font-semibold text-white hover:bg-cobalt/90"
                >
                  Switch to All Funds
                </button>
              )}
              {zoom.level !== "statewide" && (
                <button
                  type="button"
                  onClick={() => onZoomChange({ level: "statewide" })}
                  className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-cobalt hover:text-cobalt"
                >
                  Reset to statewide
                </button>
              )}
            </div>
          </div>
        ) : (
        <svg
          viewBox={`0 0 ${graph.vbW} ${graph.vbH}`}
          width="100%"
          preserveAspectRatio="xMidYMid meet"
          role="img"
          aria-label={`Interactive Sankey diagram of ${meta.name} enacted budget`}
          style={{ fontFamily: "Source Sans 3, system-ui, sans-serif" }}
          onMouseLeave={() => {
            setHoverNodeId(null);
            setHoverRibbonId(null);
          }}
        >
          {/* Column headers */}
          <text x={graph.col1X + graph.col1W / 2} y={32} textAnchor="middle" fontSize={11} fontWeight={700} fill="#64748B" letterSpacing="0.09em">
            {graph.col1Title.toUpperCase()}
          </text>
          <text x={graph.col2X + graph.col2W / 2} y={32} textAnchor="middle" fontSize={11} fontWeight={700} fill="#64748B" letterSpacing="0.09em">
            {graph.col2Title.toUpperCase()}
          </text>
          <text x={graph.col3X + graph.col3W / 2} y={32} textAnchor="middle" fontSize={11} fontWeight={700} fill="#64748B" letterSpacing="0.09em">
            {graph.col3Title.toUpperCase()}
          </text>
          {graph.hasCol4 && (
            <text x={graph.col4X + graph.col4W / 2} y={32} textAnchor="middle" fontSize={11} fontWeight={700} fill="#64748B" letterSpacing="0.09em">
              {graph.col4Title.toUpperCase()}
            </text>
          )}

          {/* Left big serif headline stat callout for active view */}
          <text
            x={graph.col1X - 16}
            y={lens === "all_funds" ? 112 : 340}
            textAnchor="end"
            fill={lens === "all_funds" ? "#1F1FD6" : FUND_META[lens].color}
            fontFamily="Source Serif 4, Georgia, serif"
          >
            <tspan x={graph.col1X - 16} dy="0" fontSize={graph.hasCol4 ? 32 : 36} fontWeight={700} style={{ fontVariantNumeric: "tabular-nums" }}>
              {fmt(graph.totalScopeVal)}
            </tspan>
            <tspan
              x={graph.col1X - 16}
              dy="1.5em"
              fontSize={12}
              fontWeight={600}
              fill={CHARCOAL}
              fontFamily="Source Sans 3, system-ui, sans-serif"
            >
              {graph.lensTitle}
            </tspan>
            <tspan
              x={graph.col1X - 16}
              dy="1.25em"
              fontSize={11}
              fontWeight={400}
              fill="#64748B"
              fontFamily="Source Sans 3, system-ui, sans-serif"
            >
              {basis === "annualized"
                ? "annualized per year"
                : basis === "per_capita"
                  ? "per resident / yr"
                  : meta.fiscal_period}
            </tspan>
          </text>

          {/* Ribbons */}
          {graph.ribbons.map((r) => {
            const x1 =
              r.srcCol === 1
                ? graph.col1X + graph.col1W
                : r.srcCol === 2
                  ? graph.col2X + graph.col2W
                  : graph.col3X + graph.col3W;
            const x2 =
              r.srcCol === 1
                ? graph.col2X
                : r.srcCol === 2
                  ? graph.col3X
                  : graph.col4X;
            const isHighlighted = activeTrace ? activeTrace.ribbonIds.has(r.id) : false;
            const opacity = activeTrace ? (isHighlighted ? 0.92 : 0.14) : 0.78;
            return (
              <path
                key={r.id}
                data-ribbon-id={r.id}
                d={bandPath(x1, x2, r.srcTop, r.srcBot, r.tgtTop, r.tgtBot)}
                fill={r.color}
                opacity={opacity}
                style={{ transition: "opacity 120ms ease", cursor: "pointer" }}
                onMouseEnter={() => {
                  setHoverRibbonId(r.id);
                  setHoverNodeId(null);
                }}
                onMouseLeave={() => setHoverRibbonId(null)}
                onClick={() => handleRibbonClick(r)}
              />
            );
          })}

          {/* Column 1 blocks & labels */}
          {graph.col1.map((n) => {
            const isLit = !activeTrace || activeTrace.nodeIds.has(n.id);
            const mid = (n.top + n.bot) / 2;
            return (
              <g
                key={n.id}
                style={{ cursor: "pointer" }}
                opacity={isLit ? 1 : 0.3}
                onMouseEnter={() => {
                  setHoverNodeId(n.id);
                  setHoverRibbonId(null);
                }}
                onClick={() => handleNodeClick(n)}
              >
                <rect x={graph.col1X} y={n.top} width={graph.col1W} height={n.bot - n.top} rx={2} fill={n.color} />
                {lens === "all_funds" && (
                  <>
                    <text
                      x={graph.col1X - 16}
                      y={Math.max(210, n.labelY - 5)}
                      textAnchor="end"
                      fontSize={12.5}
                      fontWeight={700}
                      fill={n.color}
                    >
                      {n.label}
                    </text>
                    <text
                      x={graph.col1X - 16}
                      y={Math.max(210, n.labelY - 5) + 15}
                      textAnchor="end"
                      fontSize={11.5}
                      fill={CHARCOAL}
                      style={{ fontVariantNumeric: "tabular-nums" }}
                    >
                      {fmt(n.value)} ({fmtPct(n.value, graph.totalScopeVal)})
                    </text>
                  </>
                )}
                {lens === "all_funds" && Math.abs(Math.max(210, n.labelY - 5) - mid) > 25 && (
                  <path
                    d={`M ${graph.col1X - 12} ${Math.max(210, n.labelY - 5)} L ${graph.col1X - 2} ${mid}`}
                    stroke={n.color}
                    strokeWidth={1}
                    opacity={0.45}
                  />
                )}
              </g>
            );
          })}

          {/* Column 2 blocks & labels (to the LEFT of Col 2 bar, crisp white halo over ribbons) */}
          {graph.col2.map((n) => {
            const isLit = !activeTrace || activeTrace.nodeIds.has(n.id);
            const mid = (n.top + n.bot) / 2;
            return (
              <g
                key={n.id}
                style={{ cursor: "pointer" }}
                opacity={isLit ? 1 : 0.32}
                onMouseEnter={() => {
                  setHoverNodeId(n.id);
                  setHoverRibbonId(null);
                }}
                onClick={() => handleNodeClick(n)}
              >
                <rect x={graph.col2X} y={n.top} width={graph.col2W} height={n.bot - n.top} rx={2} fill={n.color} />
                {Math.abs(n.labelY - mid) > 4 && (
                  <path
                    d={`M ${graph.col2X - 8} ${n.labelY} L ${graph.col2X - 1} ${mid}`}
                    stroke={n.color}
                    strokeWidth={1}
                    opacity={0.6}
                  />
                )}
                <text
                  x={graph.col2X - 10}
                  y={n.labelY - 5}
                  textAnchor="end"
                  fontSize={12}
                  fontWeight={700}
                  fill={n.color}
                  stroke="#FFFFFF"
                  strokeWidth={4}
                  paintOrder="stroke"
                >
                  {truncateText(n.label, graph.hasCol4 ? 26 : 32)}
                  {hoverNodeId === n.id && isDrillableKind(n.meta.kind) && (
                    <tspan dx="4" fill="#1F1FD6">
                      ›
                    </tspan>
                  )}
                </text>
                <text
                  x={graph.col2X - 10}
                  y={n.labelY + 10}
                  textAnchor="end"
                  fontSize={11}
                  fill={CHARCOAL}
                  stroke="#FFFFFF"
                  strokeWidth={3.5}
                  paintOrder="stroke"
                  style={{ fontVariantNumeric: "tabular-nums" }}
                >
                  {fmt(n.value)} ({fmtPct(n.value, graph.totalScopeVal)})
                </text>
              </g>
            );
          })}

          {/* Column 3 blocks: middle column with left halo labels in 4-col mode, or terminal right labels in 3-col mode */}
          {graph.col3.map((n) => {
            const isLit = !activeTrace || activeTrace.nodeIds.has(n.id);
            const isMatchedLine = highlightedLineId && n.meta.id === highlightedLineId;
            const isDirectlyHovered = hoverNodeId === n.id || hoveredRibbonObj?.tgtId === n.id;
            const mid = (n.top + n.bot) / 2;
            const labelY = n.labelY;
            if (graph.hasCol4) {
              return (
                <g
                  key={n.id}
                  data-node-id={n.id}
                  style={{ cursor: "pointer" }}
                  opacity={isLit ? 1 : 0.3}
                  onMouseEnter={() => {
                    setHoverNodeId(n.id);
                    setHoverRibbonId(null);
                  }}
                  onClick={() => handleNodeClick(n)}
                >
                  <rect
                    x={graph.col3X - 210}
                    y={labelY - 9}
                    width={210 + graph.col3W + 6}
                    height={18}
                    fill="transparent"
                  />
                  <rect
                    x={graph.col3X - 4}
                    y={Math.min(n.top, mid - 7)}
                    width={graph.col3W + 8}
                    height={Math.max(n.bot - n.top, 14)}
                    fill="transparent"
                  />
                  <rect
                    x={graph.col3X}
                    y={n.top}
                    width={graph.col3W}
                    height={n.bot - n.top}
                    rx={1.5}
                    fill={n.color}
                  />
                  {Math.abs(labelY - mid) > 3 && (
                    <path
                      d={`M ${graph.col3X - 8} ${labelY} L ${graph.col3X - 1} ${mid}`}
                      stroke={n.color}
                      strokeWidth={1}
                      opacity={0.55}
                    />
                  )}
                  <text
                    x={graph.col3X - 10}
                    y={labelY}
                    textAnchor="end"
                    dominantBaseline="middle"
                    fontSize={11}
                    fontWeight={isDirectlyHovered ? 700 : 600}
                    fill={isDirectlyHovered && isDrillableKind(n.meta.kind) ? "#1F1FD6" : CHARCOAL}
                    stroke="#FFFFFF"
                    strokeWidth={3.8}
                    paintOrder="stroke"
                  >
                    <tspan>{truncateText(n.label, 24)}</tspan>
                    <tspan
                      dx="5"
                      fontSize={10.5}
                      fontWeight={500}
                      fill="#475569"
                      style={{ fontVariantNumeric: "tabular-nums" }}
                    >
                      {fmt(n.value)}
                    </tspan>
                    {isDirectlyHovered && isDrillableKind(n.meta.kind) && (
                      <tspan dx="4" fontWeight={700} fill="#1F1FD6">
                        ›
                      </tspan>
                    )}
                  </text>
                </g>
              );
            }
            return (
              <g
                key={n.id}
                data-node-id={n.id}
                style={{ cursor: "pointer" }}
                opacity={isLit ? 1 : 0.3}
                onMouseEnter={() => {
                  setHoverNodeId(n.id);
                  setHoverRibbonId(null);
                }}
                onClick={() => handleNodeClick(n)}
              >
                <rect
                  x={graph.col3X - 4}
                  y={Math.min(n.top, mid - 7)}
                  width={graph.col3W + 10}
                  height={Math.max(n.bot - n.top, 14)}
                  fill="transparent"
                />
                <rect
                  x={graph.labelRightX - 4}
                  y={labelY - 10}
                  width={graph.vbW - graph.labelRightX}
                  height={20}
                  fill="transparent"
                />
                <rect
                  x={graph.col3X}
                  y={n.top}
                  width={graph.col3W}
                  height={n.bot - n.top}
                  rx={1.5}
                  fill={n.color}
                  stroke={isMatchedLine ? "#0F172A" : "none"}
                  strokeWidth={isMatchedLine ? 2 : 0}
                />
                {Math.abs(labelY - mid) > 1.5 && (
                  <path
                    d={`M ${graph.col3X + graph.col3W} ${mid} L ${graph.col3X + graph.col3W + 8} ${mid} L ${graph.labelRightX - 6} ${labelY} L ${graph.labelRightX - 2} ${labelY}`}
                    fill="none"
                    stroke={n.color}
                    strokeWidth={1}
                    opacity={0.65}
                  />
                )}
                <text
                  x={graph.labelRightX}
                  y={labelY}
                  dominantBaseline="middle"
                  fontSize={11.5}
                  fontWeight={isMatchedLine || isDirectlyHovered ? 700 : 600}
                  fill={isMatchedLine || (isDirectlyHovered && isDrillableKind(n.meta.kind)) ? "#1F1FD6" : CHARCOAL}
                >
                  <tspan>{n.label}</tspan>
                  <tspan
                    dx="7"
                    fontSize={11}
                    fontWeight={500}
                    fill="#475569"
                    style={{ fontVariantNumeric: "tabular-nums" }}
                  >
                    {fmt(n.value)} ({fmtPct(n.value, graph.totalScopeVal)})
                  </tspan>
                  {isDirectlyHovered && isDrillableKind(n.meta.kind) && (
                    <tspan dx="5" fontSize={12} fontWeight={700} fill="#1F1FD6">
                      ›
                    </tspan>
                  )}
                </text>
              </g>
            );
          })}

          {/* Column 4 blocks & slotted right-side labels (wide desktop default 4-column depth) */}
          {graph.col4.map((n) => {
            const isLit = !activeTrace || activeTrace.nodeIds.has(n.id);
            const isMatchedLine = highlightedLineId && n.meta.id === highlightedLineId;
            const isDirectlyHovered = hoverNodeId === n.id || hoveredRibbonObj?.tgtId === n.id;
            const mid = (n.top + n.bot) / 2;
            const labelY = n.labelY;
            return (
              <g
                key={n.id}
                data-node-id={n.id}
                style={{ cursor: "pointer" }}
                opacity={isLit ? 1 : 0.3}
                onMouseEnter={() => {
                  setHoverNodeId(n.id);
                  setHoverRibbonId(null);
                }}
                onClick={() => handleNodeClick(n)}
              >
                <rect
                  x={graph.col4X - 4}
                  y={Math.min(n.top, mid - 7)}
                  width={graph.col4W + 10}
                  height={Math.max(n.bot - n.top, 14)}
                  fill="transparent"
                />
                <rect
                  x={graph.labelRightX - 4}
                  y={labelY - 10}
                  width={graph.vbW - graph.labelRightX}
                  height={20}
                  fill="transparent"
                />
                <rect
                  x={graph.col4X}
                  y={n.top}
                  width={graph.col4W}
                  height={n.bot - n.top}
                  rx={1.5}
                  fill={n.color}
                  stroke={isMatchedLine ? "#0F172A" : "none"}
                  strokeWidth={isMatchedLine ? 2 : 0}
                />
                {Math.abs(labelY - mid) > 1.5 && (
                  <path
                    d={`M ${graph.col4X + graph.col4W} ${mid} L ${graph.col4X + graph.col4W + 8} ${mid} L ${graph.labelRightX - 6} ${labelY} L ${graph.labelRightX - 2} ${labelY}`}
                    fill="none"
                    stroke={n.color}
                    strokeWidth={1}
                    opacity={0.65}
                  />
                )}
                <text
                  x={graph.labelRightX}
                  y={labelY}
                  dominantBaseline="middle"
                  fontSize={11.5}
                  fontWeight={isMatchedLine || isDirectlyHovered ? 700 : 600}
                  fill={isMatchedLine || (isDirectlyHovered && isDrillableKind(n.meta.kind)) ? "#1F1FD6" : CHARCOAL}
                >
                  <tspan>{n.label}</tspan>
                  <tspan
                    dx="7"
                    fontSize={11}
                    fontWeight={500}
                    fill="#475569"
                    style={{ fontVariantNumeric: "tabular-nums" }}
                  >
                    {fmt(n.value)} ({fmtPct(n.value, graph.totalScopeVal)})
                  </tspan>
                  {isDirectlyHovered && isDrillableKind(n.meta.kind) && (
                    <tspan dx="5" fontSize={12} fontWeight={700} fill="#1F1FD6">
                      ›
                    </tspan>
                  )}
                </text>
              </g>
            );
          })}
        </svg>
        )}
      </div>

      {/* Mobile responsive breakdown */}
      <div className="space-y-2 sm:hidden">
        {graph.totalScopeVal <= 0 || graph.col1.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-6 text-center text-xs text-slate-600">
            <div className="font-semibold text-charcoal">
              No {graph.lensTitle} dollars in this view
            </div>
            {onResetLens && lens !== "all_funds" && (
              <button
                type="button"
                onClick={onResetLens}
                className="mt-2 rounded-md bg-cobalt px-3 py-1 font-semibold text-white"
              >
                Switch to All Funds
              </button>
            )}
          </div>
        ) : (
        <>
        <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
          Showing <strong className="text-charcoal">{fmt(graph.totalScopeVal)}</strong> ({graph.lensTitle})
        </div>
        {mobileNodes.map((n) => (
          <button
            key={n.id}
            type="button"
            onClick={() => handleNodeClick(n)}
            className="w-full rounded-lg border border-slate-200 bg-white p-3 text-left hover:border-cobalt/40"
          >
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-sm font-semibold text-charcoal">{n.fullName}</span>
              <span className="shrink-0 font-semibold text-cobalt tabular-nums">
                {fmt(n.value)}
              </span>
            </div>
            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.max(2, (n.value / Math.max(1, graph.totalScopeVal)) * 100)}%`,
                  backgroundColor: n.color,
                }}
              />
            </div>
            <div className="mt-1 flex justify-between text-[11px] text-slate-500 tabular-nums">
              <span>{fmtPct(n.value, graph.totalScopeVal)} of view</span>
              <span>GF {fmtPct(n.rawGf, n.rawAll)}</span>
            </div>
          </button>
        ))}
        </>
        )}
      </div>

      {/* Selected Node Inspector Strip */}
      {selectedNode && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-slate-50/80 px-4 py-3 text-xs">
          <div className="min-w-0 flex-1 basis-72">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: selectedNode.color }}
              />
              <span className="font-serif text-sm font-semibold text-charcoal">
                {selectedNode.name}
              </span>
              {selectedNode.citation && (
                <span className="rounded bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-slate-200">
                  {selectedNode.citation}
                </span>
              )}
            </div>
            {selectedNode.subtitle && (
              <div className="mt-0.5 text-[11.5px] text-slate-600">{selectedNode.subtitle}</div>
            )}
            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-slate-700 tabular-nums">
              <span>
                All Funds: <strong>{fmt(selectedNode.all_funds)}</strong> ({fmtPct(selectedNode.all_funds, meta.total_all_funds)} of state)
              </span>
              <span>
                General Fund: <strong>{fmt(selectedNode.general_fund)}</strong> ({fmtPct(selectedNode.general_fund, selectedNode.all_funds)} of item)
              </span>
              <span>Federal: <strong>{fmt(selectedNode.federal_funds)}</strong></span>
              <span>Other State: <strong>{fmt(selectedNode.other_funds)}</strong></span>
              <span>
                Per resident / yr:{" "}
                <strong>{fmtDollars(selectedNode.all_funds / meta.years_in_cycle / meta.population, "per_capita")}</strong>
              </span>
              {selectedNode.fy1 !== undefined && selectedNode.fy2 !== undefined && (
                <span>
                  Enacted split: Year 1 <strong>{fmtDollars(selectedNode.fy1, "enacted")}</strong> · Year 2{" "}
                  <strong>{fmtDollars(selectedNode.fy2, "enacted")}</strong>
                </span>
              )}
            </div>
            {selectedExplainRef && (
              <div className="mt-2.5 border-t border-slate-200 pt-2.5">
                <ExplainBlock
                  key={selectedNode.id}
                  stateData={stateData}
                  explainRef={selectedExplainRef}
                  name={selectedNode.name}
                />
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {selectedNode.deptId && zoom.level !== "department" && (
              <button
                type="button"
                onClick={() => onZoomChange({ level: "department", deptId: selectedNode.deptId! })}
                className="inline-flex items-center gap-1 rounded-md bg-cobalt px-2.5 py-1.5 font-semibold text-white hover:bg-cobalt/90"
              >
                Zoom into agency
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
            {selectedNode.deptId && selectedNode.programId && zoom.level !== "program" && (
              <button
                type="button"
                onClick={() =>
                  onZoomChange({
                    level: "program",
                    deptId: selectedNode.deptId!,
                    programId: selectedNode.programId!,
                  })
                }
                className="inline-flex items-center gap-1 rounded-md bg-cobalt px-2.5 py-1.5 font-semibold text-white hover:bg-cobalt/90"
              >
                Zoom into program
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
            {selectedNode.deptId && (
              <button
                type="button"
                onClick={() => onModelTradeoff(selectedNode.deptId!)}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-semibold text-slate-700 hover:border-slate-400"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                Model GF tradeoff
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
