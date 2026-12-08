// Config, schema, and editorial palette for the State Budget Sankey gizmo.

export type BudgetCycle = "biennial" | "annual";

export type TransitionStatus =
  | "new_gov_2027_flip"
  | "new_gov_2027_open"
  | "new_gov_2026"
  | "incumbent";

export type PolicyAreaId =
  | "health"
  | "k12"
  | "higher_ed"
  | "human_services"
  | "transportation"
  | "public_safety"
  | "natural_econ"
  | "general_gov";

export type FundLens = "all_funds" | "general_fund" | "federal_funds" | "other_funds";

export type DisplayBasis = "enacted" | "annualized" | "per_capita";

export interface PolicyAreaMeta {
  id: PolicyAreaId;
  label: string;
  shortLabel: string;
  color: string;
  tint: string;
  description: string;
}

export const POLICY_AREA_ORDER: PolicyAreaId[] = [
  "health",
  "k12",
  "higher_ed",
  "human_services",
  "transportation",
  "public_safety",
  "natural_econ",
  "general_gov",
];

export const POLICY_AREAS: Record<PolicyAreaId, PolicyAreaMeta> = {
  health: {
    id: "health",
    label: "Medicaid & Health",
    shortLabel: "Health",
    color: "#1F1FD6",
    tint: "#D8DCFA",
    description: "Medicaid, behavioral health, public health, and health insurance regulation.",
  },
  k12: {
    id: "k12",
    label: "K-12 Education",
    shortLabel: "K-12 Ed",
    color: "#21A8E0",
    tint: "#D4EEF9",
    description: "State school aid, local education formulas, special education, and early learning.",
  },
  higher_ed: {
    id: "higher_ed",
    label: "Higher Education",
    shortLabel: "Higher Ed",
    color: "#0E7490",
    tint: "#CFEAF0",
    description: "Public universities, community colleges, student financial aid, and workforce training.",
  },
  human_services: {
    id: "human_services",
    label: "Human Services",
    shortLabel: "Human Svcs",
    color: "#6D28D9",
    tint: "#E5D9FB",
    description: "Child welfare, SNAP/TANF administration, disability services, aging, and housing aid.",
  },
  transportation: {
    id: "transportation",
    label: "Transportation",
    shortLabel: "Transit & Roads",
    color: "#D97706",
    tint: "#FBE7C6",
    description: "Highways, bridges, public transit, motor vehicles, and aviation.",
  },
  public_safety: {
    id: "public_safety",
    label: "Public Safety & Corrections",
    shortLabel: "Public Safety",
    color: "#B91C1C",
    tint: "#F7D6D6",
    description: "Prisons, state police, courts, juvenile justice, and emergency management.",
  },
  natural_econ: {
    id: "natural_econ",
    label: "Natural Resources & Commerce",
    shortLabel: "Econ & Env",
    color: "#15803D",
    tint: "#D4EEDB",
    description: "Agriculture, environment, energy, parks, labor, and economic development.",
  },
  general_gov: {
    id: "general_gov",
    label: "General Government & Debt",
    shortLabel: "Gen Gov",
    color: "#475569",
    tint: "#E2E8F0",
    description: "Executive, legislature, tax collection, pensions, debt service, and local aid.",
  },
};

export const FUND_META: Record<
  Exclude<FundLens, "all_funds">,
  { label: string; shortLabel: string; color: string; tint: string }
> = {
  general_fund: {
    label: "General Fund",
    shortLabel: "General",
    color: "#1E293B",
    tint: "#CBD5E1",
  },
  federal_funds: {
    label: "Federal Funds",
    shortLabel: "Federal",
    color: "#2563EB",
    tint: "#DBEAFE",
  },
  other_funds: {
    label: "Other State & Dedicated Funds",
    shortLabel: "Other State",
    color: "#64748B",
    tint: "#E2E8F0",
  },
};

export interface StateCatalogEntry {
  abbr: string;
  name: string;
  cycle: BudgetCycle;
  years_in_cycle: 1 | 2;
  fiscal_period: string;
  transition_status: TransitionStatus;
  transition_label: string;
  incoming_governor?: string;
  bill: string;
  enactment_status?: "enacted_post_veto" | "enrolled_pre_veto";
  enacted_date: string;
  population: number;
  gf_definition?: string;
  line_fund_splits_estimated?: boolean;
  total_all_funds: number;
  total_general_fund: number;
  total_federal_funds: number;
  total_other_funds: number;
  excluded_passthroughs?: number;
  gross_bill_total?: number;
  offsets_total?: number;
  dept_count: number;
  program_count: number;
  line_item_count: number;
  scope_note: string;
  /** Per-state name for the middle level, e.g. "Fund group" for Ohio. Defaults to "Program". */
  program_label?: string;
  vetoes_applied?: number;
  /** Ledger tag and CSV basis for lines whose shown amount differs from the bill (bill_total). */
  bill_amount_label?: string;
  bill_amount_basis?: string;
  source_name: string;
  source_url: string;
}

export interface BudgetIndex {
  generated_at: string;
  states: StateCatalogEntry[];
}

export interface PolicyAreaSummary {
  id: PolicyAreaId;
  name: string;
  all_funds: number;
  general_fund: number;
  federal_funds: number;
  other_funds: number;
  dept_count: number;
  line_item_count: number;
}

export interface LineItemNode {
  id: string;
  name: string;
  all_funds: number;
  general_fund: number;
  federal_funds: number;
  other_funds: number;
  fy1?: number;
  fy2?: number;
  /** Amounts as printed in the bill, present only when the line above is netted (Texas interagency contracts). */
  bill_fy1?: number;
  bill_fy2?: number;
  bill_total?: number;
  citation?: string;
}

export interface ProgramNode {
  id: string;
  name: string;
  all_funds: number;
  general_fund: number;
  federal_funds: number;
  other_funds: number;
  lines: LineItemNode[];
}

export interface DepartmentNode {
  id: string;
  name: string;
  short_name: string;
  policy_area: PolicyAreaId;
  all_funds: number;
  general_fund: number;
  federal_funds: number;
  other_funds: number;
  programs: ProgramNode[];
}

export interface StateBudgetDetail {
  meta: StateCatalogEntry & {
    notes: string[];
  };
  policy_areas: PolicyAreaSummary[];
  departments: DepartmentNode[];
}

export function dataUrl(path: string): string {
  return `/data/state-budget-sankey/${path.replace(/^\/+/, "")}`;
}

export function fundAmount(
  item: {
    all_funds: number;
    general_fund: number;
    federal_funds: number;
    other_funds: number;
  },
  lens: FundLens,
): number {
  if (lens === "general_fund") return item.general_fund;
  if (lens === "federal_funds") return item.federal_funds;
  if (lens === "other_funds") return item.other_funds;
  return item.all_funds;
}

export function scaleBasis(
  amount: number,
  meta: Pick<StateCatalogEntry, "years_in_cycle" | "population">,
  basis: DisplayBasis,
): number {
  if (basis === "annualized") return amount / meta.years_in_cycle;
  if (basis === "per_capita") return (amount / meta.years_in_cycle) / Math.max(1, meta.population);
  return amount;
}

export function fmtDollars(amount: number, basis: DisplayBasis = "enacted"): string {
  const abs = Math.abs(amount);
  const sign = amount < 0 ? "-" : "";
  if (basis === "per_capita") {
    if (abs >= 1000) return `${sign}$${Math.round(abs).toLocaleString("en-US")}`;
    if (abs >= 10) return `${sign}$${abs.toFixed(0)}`;
    if (abs >= 0.01) return `${sign}$${abs.toFixed(2)}`;
    return "$0";
  }
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(abs >= 1e11 ? 1 : 2)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(abs >= 1e8 ? 0 : 1)}M`;
  if (abs >= 1e3) return `${sign}$${Math.round(abs / 1e3).toLocaleString("en-US")}K`;
  return `${sign}$${Math.round(abs).toLocaleString("en-US")}`;
}

export function fmtPct(part: number, whole: number): string {
  if (!whole || whole <= 0) return "0%";
  const pct = (part / whole) * 100;
  if (pct >= 10) return `${pct.toFixed(1)}%`;
  if (pct >= 0.5) return `${pct.toFixed(1)}%`;
  if (pct > 0) return `${pct.toFixed(2)}%`;
  return "0%";
}

// ---------------------------------------------------------------------------
// Click-to-explain: official descriptions per agency / program / line item.
// Built by gizmos/state-budget-sankey/scripts/explain/compose.py into
// public/data/state-budget-sankey/explain/<st>.json and loaded on first click.
// ---------------------------------------------------------------------------

export interface ExplainEntry {
  /** One plain-English sentence summarized from `quote`. */
  plain: string;
  /** Official text, verbatim from the source document. */
  quote: string;
  src: string;
  loc: string;
}

export interface ExplainData {
  state: string;
  sources: Record<string, { doc: string; url: string }>;
  abbrev: Record<string, { x: string; src: string }>;
  nodes: Record<string, ExplainEntry>;
}

export type ExplainKind = "department" | "program" | "line";

export interface ExplainRef {
  kind: ExplainKind;
  id: string;
  deptId?: string;
  programId?: string;
}

export interface ResolvedExplain {
  entry: ExplainEntry | null;
  /** Which level the text describes: the item itself, or the program / agency it belongs to. */
  level: "own" | "program" | "department" | null;
  parentName?: string;
  source?: { doc: string; url: string };
  abbrevs: Array<{ term: string; x: string; doc?: string; url?: string }>;
}

export function explainKey(kind: ExplainKind, id: string): string {
  return `${kind === "department" ? "d" : kind === "program" ? "p" : "l"}:${id}`;
}

/** Find the description for a node, falling back to its program, then its agency. */
export function resolveExplain(
  data: ExplainData,
  ref: ExplainRef,
  stateData: StateBudgetDetail,
  name: string,
): ResolvedExplain {
  const dept = ref.deptId ? stateData.departments.find((d) => d.id === ref.deptId) : undefined;
  const prog = ref.programId ? dept?.programs.find((p) => p.id === ref.programId) : undefined;
  const chain: Array<{ key: string; level: ResolvedExplain["level"]; parentName?: string }> = [
    { key: explainKey(ref.kind, ref.id), level: "own" },
  ];
  if (ref.kind === "line" && prog) chain.push({ key: explainKey("program", prog.id), level: "program", parentName: prog.name });
  if (ref.kind !== "department" && dept) chain.push({ key: explainKey("department", dept.id), level: "department", parentName: dept.name });

  let entry: ExplainEntry | null = null;
  let level: ResolvedExplain["level"] = null;
  let parentName: string | undefined;
  for (const c of chain) {
    const e = data.nodes[c.key];
    if (e) {
      entry = e;
      level = c.level;
      parentName = c.parentName;
      break;
    }
  }
  const abbrevs: ResolvedExplain["abbrevs"] = [];
  const hay = [name, parentName ?? ""].join(" ");
  for (const [term, a] of Object.entries(data.abbrev)) {
    const re = new RegExp(`\\b${term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`);
    if (re.test(hay)) {
      const s = data.sources[a.src];
      abbrevs.push({ term, x: a.x, doc: s?.doc, url: s?.url });
    }
  }
  return {
    entry,
    level,
    parentName,
    source: entry ? data.sources[entry.src] : undefined,
    abbrevs,
  };
}
