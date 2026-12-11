// Constants, data types and the arithmetic for the immigrant-hr1-coverage gizmo: the coverage needs calculator,
// the affordability (premium) calculator, the state-responses chart and table, and the map.
//
// Analysis: Sarah Esty, Zack Wortman and Harrison Phelps (17A), "Covering refugees and asylees after H.R. 1"
// (WIP, November 2026). Every number here is provisional until the authors sign off; each PLACEHOLDER below is
// listed in gizmos/immigrant-hr1-coverage/ASSUMPTIONS.md with the question that will settle it.
//
// Keep IHC values as plain numeric literals on single lines so a claims check can read them by regex. The
// compute functions are pure: the live calculators and the static (prerender) stand-ins call the same code, so
// they cannot disagree.

export const IHC_SLUG = "immigrant-hr1-coverage";
export const IHC_DATA = `/data/${IHC_SLUG}`;
// The live page, for the per-tool links (the "Link to this tool" buttons copy IHC_PUBLIC_URL#<anchor>).
export const IHC_PUBLIC_URL = `https://gizmowarehouse.org/gizmo/${IHC_SLUG}`;
// Every tool's anchor on the page. Stable: these go into the authors' PDF, so never rename one.
export const IHC_ANCHORS = ["map", "state-responses", "coverage-needs", "affordability", "choices"] as const;
// The authors' final paper. Set when they publish it; null shows "coming with the final version".
export const IHC_PAPER_URL: string | null = "/assets/immigrant-hr1-coverage/covering-refugees-and-asylees-after-hr1.pdf"; // final paper, December 2026

export const IHC = {
  // Share of people who lost coverage who end up enrolled.
  takeupReapply: 0.56, // New Jersey: 44% of people sent a records-review letter did not respond (WIP paper p. 7)
  takeupAuto: 1, // Authors' cost calculator (Harrison Phelps, Dec 2026): "Automatic enrollment keeps this close to 100%."
  // Administrative cost as a share of benefit cost. The paper does not estimate it. Default 3%, the low end of the 3% to 4%
  // Sarah Esty asked for on 2026-12-09 ("0% is unrealistic"); the authors' own calculator had left it at 0. The state
  // replaces it with its own figure (systems, notices, a helpline, navigation help).
  adminShare: 0.03,
  // Years of funding the calculator offers; the paper recommends at least two.
  yearsMax: 5,
  // Annual medical cost trend for years two and three (WIP paper p. 9; CBO and CMS Actuary projections).
  trendMid: 0.05,
  trendLow: 0.044,
  trendHigh: 0.067,
  // California's estimate runs about 23% below its expansion-adult benchmark ($544 vs. the benchmark; p. 9).
  lowerCostFactor: 0.77,
  // Monthly cost quick picks, from the authors' cost calculator: lowest state, California's own estimate, the
  // national median, highest state (2027 dollars).
  costLowState: 490,
  costCalifornia: 544,
  costMedian: 800,
  costHighState: 1340,
  // Retroactive coverage months back to October 1, 2026 Default off.
  retroMonthsMax: 3,
  // Premium slider range and the paper's worked example.
  premiumMax: 100,
  premiumExample: 30,
  premiumLowConfidenceAbove: 50, // the paper: "Confidence is low for premiums above $50"
  // People who leave over a premium cost this share of an average enrollee 1 = no adverse selection.
  leaverCostRatioDefault: 1,
  leaverCostRatioAdverse: 0.57, // Finkelstein, Hendren and Shepard (2019), Table 2: near a $36 premium the marginal enrollee costs $208/month vs. a $364 average
  // Paper's rule of thumb: covering 1,000 people for a year costs about $10 million (p. 1).
  ruleOfThumbPer1000: 10_000_000,
  // Enrollee income for the premium calculator, as a share of the poverty guideline (authors' charge calculator default).
  incomeFplDefault: 100,
  // Federal Medicaid limits, used as a benchmark: premiums plus cost sharing may not exceed 5% of family income
  // (42 CFR 447.56(f)); no premiums at or below 150% of poverty (42 CFR 447.55).
  medicaidCapShare: 0.05,
  medicaidNoPremiumFpl: 150,
} as const;

// 2026 HHS poverty guidelines, 91 FR 1797 (January 15, 2026): one person, plus each added person.
export const POVERTY_2026 = {
  "48": { first: 15960, added: 5680, label: "48 states and DC" },
  AK: { first: 19950, added: 7100, label: "Alaska" },
  HI: { first: 18360, added: 6530, label: "Hawaii" },
} as const;
export type PovertyRegion = keyof typeof POVERTY_2026;

export function povertyRegionFor(stateAbbr: string): PovertyRegion {
  return stateAbbr === "AK" ? "AK" : stateAbbr === "HI" ? "HI" : "48";
}

/** Monthly household income at a share of the 2026 poverty guideline. */
export function monthlyIncome(fplPct: number, householdSize: number, region: PovertyRegion = "48"): number {
  const g = POVERTY_2026[region];
  const n = Math.max(1, Math.round(householdSize));
  return ((g.first + (n - 1) * g.added) * Math.max(0, fplPct)) / 100 / 12;
}

// The Massachusetts curve the authors' charge calculator uses: Finkelstein, Hendren and Shepard (AER 2019; NBER WP
// 23668, Figure 10). CommCare enrollees at 150% of poverty, FY2011. The cheapest plan cost $0, $39, $77 and $116 a
// month, and 94%, 70%, 50% and 36% enrolled. Prices become shares of income with the 2011 one-person guideline
// ($10,890) at 150% of poverty, so the curve can be read at any income. Straight lines between points; past the last
// point the last line continues (the authors' choice), and the chart draws that stretch dashed.
export const MA_CURVE = {
  prices: [0, 39, 77, 116],
  enrolled: [0.94, 0.7, 0.5, 0.36],
  monthlyIncome2011: (10890 * 1.5) / 12,
} as const;
const MA_SHARES = MA_CURVE.prices.map((p) => p / MA_CURVE.monthlyIncome2011);
/** Highest charge, as a share of income, the Massachusetts data reach (about 8.5%). */
export const MA_LAST_SHARE = MA_SHARES[MA_SHARES.length - 1];

/** Share still enrolled, relative to a $0 charge, when the charge is `share` of monthly income. */
export function maRetentionAtShare(share: number): number {
  const x = Math.max(0, share);
  const e = MA_CURVE.enrolled;
  let j = 1;
  while (j < MA_SHARES.length - 1 && x > MA_SHARES[j]) j++;
  const t = (x - MA_SHARES[j - 1]) / (MA_SHARES[j] - MA_SHARES[j - 1]);
  const v = e[j - 1] + t * (e[j] - e[j - 1]);
  return clamp(v / e[0], 0, 1);
}

/** Massachusetts curve read at a monthly charge for a given monthly income. */
export function maRetention(premium: number, income: number): number {
  return income > 0 ? maRetentionAtShare(premium / income) : premium > 0 ? 0 : 1;
}

/** Largest monthly charge that keeps the drop in enrollment at or under `maxDrop`, on the Massachusetts curve. */
export function maMaxCharge(maxDrop: number, income: number): number {
  const target = MA_CURVE.enrolled[0] * (1 - clamp(maxDrop, 0, 1));
  const e = MA_CURVE.enrolled;
  for (let j = 1; j < e.length; j++) {
    if (target >= e[j] || j === e.length - 1) {
      const t = (target - e[j - 1]) / (e[j] - e[j - 1]);
      return Math.max(0, (MA_SHARES[j - 1] + t * (MA_SHARES[j] - MA_SHARES[j - 1])) * income);
    }
  }
  return 0;
}

// Chart colors. Validated with the dataviz palette checker (light surface): lightness band, chroma, CVD and
// normal-vision separation all pass. Fills use a one-step-lighter cobalt; brand cobalt (#1F1FD6) stays for text.
// Carolina sits under 3:1 contrast on white, so every Carolina mark carries a visible label.
export const IHC_COLORS = {
  covered: "#3B3BE0", // people with coverage
  money: "#21A8E0", // state dollars
  left: "#EA6784", // people left out or leaving, and the money "saved" because they left
  partial: "#673093", // help short of coverage (state responses)
  none: "#C3C7CF", // nothing found (neutral, always labeled)
  ink: "#3B3B3B",
  muted: "#6E6E6D",
  grid: "#E5E7EB",
  cobalt: "#1F1FD6",
} as const;

// ---------------------------------------------------------------------------
// Data contract: public/data/immigrant-hr1-coverage/*.json (built by pipeline/build_data.py)
// ---------------------------------------------------------------------------

export type ResponseKey = "state_funded" | "bhp_route" | "marketplace_route" | "partial_help" | "nothing_found";
export type HorizonKey = "standing" | "through_mid_2027" | "one_fiscal_year" | "not_published" | "partial" | "none";

export interface IhcState {
  abbr: string;
  fips: string;
  name: string;
  people: {
    estimate: number;
    low: number | null;
    high: number | null;
    kind: "reported" | "modeled";
    models: { a: number; b: number }; // the authors' two proxy models (A: ACS public coverage; B: ORR arrivals)
    countsWhat: string;
    note: string;
    source: string;
  };
  pmpm: { mid: number; low: number; high: number; basis: "new_adult" | "other_adult" | "kff_expansion" | "national_fallback"; fy2023Annual: number };
  stateMedicaidSpendingM: number; // state's own funds, MACPAC Exhibit 16, FY 2024
  stateFundsBudgetM: number; // all state-funded spending (general + other state funds + bonds), NASBO SFY 2024
  totalBudgetM: number; // including federal funds, NASBO SFY 2024
  response: {
    key: ResponseKey;
    label: string;
    detail: string;
    horizon: HorizonKey;
    horizonLabel: string;
    horizonDetail: string;
    reportedCountText: string;
  };
}

export interface IhcStatesFile {
  version: number;
  asOf: { counts: string; responses: string; costs: string; budgets: string };
  national: { figure2Total: number; reportedTotal: number; reportedStates: number; modeledLow: number; modeledHigh: number };
  responseLabels: Record<ResponseKey, string>;
  horizonLabels: Record<HorizonKey, string>;
  states: IhcState[];
}

export interface BandPoint { premium: number; low: number; mid: number; high: number }
export interface StudyPoint { premium: number; retention: number; label: string; source: string; verified: boolean }
export interface PremiumCurveFile { version: number; band: BandPoint[]; studies: StudyPoint[] }

export type Edge = "low" | "mid" | "high";

// ---------------------------------------------------------------------------
// Coverage needs
// ---------------------------------------------------------------------------

export type Enrollment = "auto" | "reapply";
export type Years = 1 | 2 | 3 | 4 | 5;

export interface CoverageInputs {
  people: number; // people who lost coverage (central)
  peopleLow?: number | null; // range ends; default = people
  peopleHigh?: number | null;
  enrollment: Enrollment;
  takeupOverride?: number | null; // share enrolling, replaces the enrollment default
  pmpm: number; // monthly cost per enrollee, 2027 dollars (central)
  pmpmLow?: number;
  pmpmHigh?: number;
  years: Years;
  trend?: number; // yearly cost growth for the central case; default IHC.trendMid
  adminShare?: number;
  providerRate?: number; // 1 = Medicaid rates
  lowerCost?: boolean; // apply the California-style adjustment
  retroMonths?: number;
  leavePerYear?: number; // share of enrollees regaining federal coverage each year
}

export interface YearCost {
  year: number; // 1-based
  enrollees: number;
  monthly: number; // effective monthly cost per enrollee
  benefit: number;
  admin: number;
  retro: number;
  total: number;
}

export interface CoverageScenario {
  takeup: number;
  enrollees: number; // year-one enrollees
  leftOut: number; // people who lost coverage and do not enroll
  monthly: number; // year-one effective monthly cost per enrollee
  years: YearCost[];
  annual: number; // year-one total
  total: number; // all funded years
  per1000: number; // year-one cost per 1,000 enrollees
}

export function takeupFor(enrollment: Enrollment, override?: number | null): number {
  if (override != null) return clamp(override, 0, 1);
  return enrollment === "auto" ? IHC.takeupAuto : IHC.takeupReapply;
}

function scenario(i: CoverageInputs, people: number, pmpm: number, trend: number): CoverageScenario {
  const takeup = takeupFor(i.enrollment, i.takeupOverride);
  const admin = i.adminShare ?? IHC.adminShare;
  const rate = i.providerRate ?? 1;
  const adj = i.lowerCost ? IHC.lowerCostFactor : 1;
  const leave = clamp(i.leavePerYear ?? 0, 0, 1);
  const retroMonths = Math.max(0, i.retroMonths ?? 0);
  const enrollees = Math.max(0, people) * takeup;
  const monthly = Math.max(0, pmpm) * rate * adj;
  const years: YearCost[] = [];
  for (let k = 0; k < i.years; k++) {
    const e = enrollees * (1 - leave) ** k;
    const m = monthly * (1 + trend) ** k;
    const benefit = e * m * 12;
    const retro = k === 0 ? e * m * retroMonths : 0;
    const adminCost = (benefit + retro) * admin;
    years.push({ year: k + 1, enrollees: e, monthly: m, benefit, admin: adminCost, retro, total: benefit + retro + adminCost });
  }
  const annual = years[0]?.total ?? 0;
  return {
    takeup,
    enrollees,
    leftOut: Math.max(0, people) - enrollees,
    monthly,
    years,
    annual,
    total: years.reduce((a, y) => a + y.total, 0),
    per1000: enrollees > 0 ? (annual / enrollees) * 1000 : 0,
  };
}

/** Central scenario plus a low and high scenario. The range combines the state's people range, its cost range
 * (MACPAC benchmark trended at 4.4% to 6.7%) and the same trend range for later years. */
export function computeCoverageNeeds(i: CoverageInputs): { mid: CoverageScenario; low: CoverageScenario; high: CoverageScenario } {
  const pLo = i.peopleLow ?? i.people;
  const pHi = i.peopleHigh ?? i.people;
  return {
    mid: scenario(i, i.people, i.pmpm, i.trend ?? IHC.trendMid),
    low: scenario(i, Math.min(pLo, i.people), i.pmpmLow ?? i.pmpm, IHC.trendLow),
    high: scenario(i, Math.max(pHi, i.people), i.pmpmHigh ?? i.pmpm, IHC.trendHigh),
  };
}

// ---------------------------------------------------------------------------
// Premiums
// ---------------------------------------------------------------------------

/** Share still enrolled after 12 months at a monthly premium, read off the paper's Figure 5 band by straight
 * lines between its points. Premiums above the last point hold the last value. */
export function retentionAt(band: BandPoint[], premium: number, edge: Edge = "mid"): number {
  const pts = [...band].sort((a, b) => a.premium - b.premium);
  if (!pts.length) return 1;
  const p = Math.max(0, premium);
  if (p <= pts[0].premium) return pts[0][edge];
  for (let j = 1; j < pts.length; j++) {
    const a = pts[j - 1];
    const b = pts[j];
    if (p <= b.premium) {
      const t = (p - a.premium) / (b.premium - a.premium);
      return a[edge] + t * (b[edge] - a[edge]);
    }
  }
  return pts[pts.length - 1][edge];
}

export interface PremiumInputs {
  retention?: number; // share still enrolled; when given, replaces the band reading
  enrollees: number; // enrolled before any premium
  monthly: number; // monthly cost per enrollee
  premium: number;
  edge?: Edge;
  leaverCostRatio?: number; // cost of a person who leaves relative to the average enrollee
  collectionCostPerMember?: number; // monthly cost of billing a paying member
}

export interface PremiumScenario {
  retention: number;
  stay: number;
  leave: number;
  premiumsCollected: number; // per year
  costAvoided: number; // per year, because people left
  collectionCost: number; // per year
  savings: number; // net, per year
  baselineCost: number; // per year with no premium
  shareFromLeaving: number; // of gross savings
  premiumShareOfCost: number; // premium as a share of the monthly cost
}

export function computePremiumScenario(band: BandPoint[], i: PremiumInputs): PremiumScenario {
  const retention = i.retention != null ? clamp(i.retention, 0, 1) : retentionAt(band, i.premium, i.edge ?? "mid");
  const enrollees = Math.max(0, i.enrollees);
  const stay = enrollees * retention;
  const leave = enrollees - stay;
  const ratio = i.leaverCostRatio ?? IHC.leaverCostRatioDefault;
  const premiumsCollected = stay * i.premium * 12;
  const costAvoided = leave * i.monthly * ratio * 12;
  const collectionCost = i.premium > 0 ? stay * (i.collectionCostPerMember ?? 0) * 12 : 0;
  const gross = premiumsCollected + costAvoided;
  return {
    retention,
    stay,
    leave,
    premiumsCollected,
    costAvoided,
    collectionCost,
    savings: gross - collectionCost,
    baselineCost: enrollees * i.monthly * 12,
    shareFromLeaving: gross > 0 ? costAvoided / gross : 0,
    premiumShareOfCost: i.monthly > 0 ? i.premium / i.monthly : 0,
  };
}

// ---------------------------------------------------------------------------
// Formatting
// ---------------------------------------------------------------------------

export function clamp(v: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, v));
}

/** Dollars, rounded to what the inputs can support: $48M, $4.1M, $860K, $1.2B. */
export function fmtMoney(v: number): string {
  const a = Math.abs(v);
  const s = v < 0 ? "-" : "";
  if (a >= 1e9) return `${s}$${(a / 1e9).toFixed(a >= 1e10 ? 0 : 1)}B`;
  if (a >= 1e6) return `${s}$${(a / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, "")}M`;
  if (a >= 1e3) return `${s}$${Math.round(a / 1e3)}K`;
  return `${s}$${Math.round(a)}`;
}

export function fmtMoneyRange(lo: number, hi: number): string {
  const a = fmtMoney(lo);
  const b = fmtMoney(hi);
  return a === b ? a : `${a} to ${b}`;
}

/** People, rounded so modeled counts don't read as exact: two significant figures from 1,000, three from 100,000. */
export function fmtPeople(v: number): string {
  const n = Math.max(0, v);
  if (n >= 1000) {
    const mag = 10 ** (Math.floor(Math.log10(n)) - (n >= 100_000 ? 2 : 1));
    return (Math.round(n / mag) * mag).toLocaleString("en-US");
  }
  if (n >= 100) return (Math.round(n / 10) * 10).toLocaleString("en-US");
  return String(Math.round(n));
}

export function fmtPct(v: number, digits = 0): string {
  return `${(v * 100).toFixed(digits)}%`;
}

export function fmtDollars(v: number): string {
  return `$${Math.round(v).toLocaleString("en-US")}`;
}
