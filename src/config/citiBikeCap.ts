// Citi Bike price cap gizmo (DRAFT): constants, the ride-price engine, the personal calculator, palette, formatters.
// Prices mirror gizmos/citi-bike-price-cap/pipeline/pricing.py exactly; a vitest checks every value against the
// Python fixtures (pipeline/fixtures/prices.json), so the page and the analysis can't disagree.
// Every price is a posted fee before NYC sales tax. One-line numeric literals so the tests can read them.

export const CB_DATA = "/data/citi-bike-price-cap";

export const CB = {
  dealCap: 3.65, // $ per-minute fees, member e-bike rides of 45 minutes or less, from Jan 19 2027
  dealCapMinutes: 45,
  memberEbike2026: 0.27, // $/min, annual members, from Jan 5 2026 (frozen through May 26 2029)
  rfEbike2026: 0.14, // $/min, Reduced Fare Bike Share members
  memberOverage2026: 0.27, // $/min past 45 classic minutes (members and Reduced Fare)
  casualPerMin2026: 0.41, // $/min, single ride and day pass, e-bike and classic overage
  casualUnlock: 4.99, // single ride unlock; covers 30 classic minutes
  casualClassicIncluded: 30,
  memberClassicIncluded: 45,
  manhattanCap2026: 5.4, // member e-bike rides of 45 minutes or less that enter or exit Manhattan, until Jan 19 2027
  annualFee2026: 239, // from Jan 28 2026, frozen through May 26 2029
  rfMonthly: 5, // Reduced Fare Bike Share, $5 a month
  bonusEbikeMinutes: 60, // per annual membership, ends Jan 19 2027
  subwayFare: 3.0, // MTA base fare since Jan 4 2026
  taxRate: 0.08875,
  dealStart: "2027-01-19",
  freezeEnd: "2029-05-26",
} as const;

// ---------------------------------------------------------------------------------------------------------------
// Ride prices

export type Plan = "member" | "reducedFare" | "payPerRide";
export type Era = "now" | "deal";

/** Per-minute fees for one e-bike ride on a plan, today (2026 prices) or under the deal. Minutes are billed minutes. */
export function ebikeFee(minutes: number, plan: Plan, era: Era, crossesManhattan = false): number {
  if (plan === "payPerRide") return CB.casualUnlock + CB.casualPerMin2026 * minutes;
  const rate = plan === "reducedFare" ? CB.rfEbike2026 : CB.memberEbike2026;
  const full = rate * minutes;
  if (era === "deal") return minutes <= CB.dealCapMinutes ? Math.min(full, CB.dealCap) : CB.dealCap + rate * (minutes - CB.dealCapMinutes);
  if (crossesManhattan && minutes <= CB.dealCapMinutes) return Math.min(full, CB.manhattanCap2026);
  return full;
}

/** Per-minute fees for one classic-bike ride. The deal doesn't touch classic bikes. */
export function classicFee(minutes: number, plan: Plan): number {
  if (plan === "payPerRide") return CB.casualUnlock + Math.max(0, minutes - CB.casualClassicIncluded) * CB.casualPerMin2026;
  return Math.max(0, minutes - CB.memberClassicIncluded) * CB.memberOverage2026;
}

export const breakEven = (plan: Exclude<Plan, "payPerRide">) => CB.dealCap / (plan === "reducedFare" ? CB.rfEbike2026 : CB.memberEbike2026);

// ---------------------------------------------------------------------------------------------------------------
// Personal calculator

export interface RiderInputs {
  reducedFareEligible: boolean; // SNAP, NYCHA, or a participating credit union: Reduced Fare's actual eligibility rule
  ridesPerYear: number;
  avgMinutes: number;
  ebikeShare: number; // 0..1
  crossesManhattan: boolean;
  sameLength: boolean; // every ride the same length, instead of the real spread of member ride lengths
}

export interface PlanCost {
  plan: Plan;
  fee: number; // membership for the year
  rides: number; // per-ride fees for the year
  bonusCredit: number; // value of the 60 bonus e-bike minutes (today only, annual members)
  total: number;
}

export interface RiderResult {
  now: PlanCost[];
  deal: PlanCost[];
  bestNow: PlanCost;
  bestDeal: PlanCost;
  savings: number; // net of the free minutes an annual member gives up
  bonusLost: number; // value of the 60 free e-bike minutes this rider gives up (0 unless a member today)
  perRideDeal: number;
  ebikeRidesCapped: number; // share of the rider's e-bike rides that hit the cap under the deal, on their best plan
  minutesGrid: number[]; // billed minutes for each modeled ride
}

/** Billed minutes for a rider's typical rides: the real spread of 2025 member e-bike ride lengths (quantiles of
 * minutes / mean) rescaled to their average, or every ride at the average when sameLength is on. */
export function minutesGrid(avgMinutes: number, ratios: readonly number[], sameLength: boolean): number[] {
  if (sameLength || ratios.length === 0) return [Math.max(1, Math.ceil(avgMinutes))];
  return ratios.map((r) => Math.max(1, Math.ceil(r * avgMinutes)));
}

export function computeRider(i: RiderInputs, ratios: readonly number[]): RiderResult {
  const grid = minutesGrid(i.avgMinutes, ratios, i.sameLength);
  const n = Math.max(0, i.ridesPerYear);
  const eb = n * i.ebikeShare;
  const cl = n - eb;
  const mean = (f: (m: number) => number) => grid.reduce((a, m) => a + f(m), 0) / grid.length;
  const ebMinutes = eb * mean((m) => m);

  const plans: Plan[] = i.reducedFareEligible ? ["payPerRide", "member", "reducedFare"] : ["payPerRide", "member"];
  const cost = (plan: Plan, era: Era): PlanCost => {
    const fee = plan === "member" ? CB.annualFee2026 : plan === "reducedFare" ? CB.rfMonthly * 12 : 0;
    const rides = eb * mean((m) => ebikeFee(m, plan, era, i.crossesManhattan)) + cl * mean((m) => classicFee(m, plan));
    // Today annual members get 60 free e-bike minutes a year; the deal replaces them with the cap.
    const bonusCredit = plan === "member" && era === "now" ? Math.min(CB.bonusEbikeMinutes, ebMinutes) * CB.memberEbike2026 : 0;
    const ebFees = eb * mean((m) => ebikeFee(m, plan, era, i.crossesManhattan));
    const credit = Math.min(bonusCredit, ebFees);
    return { plan, fee, rides, bonusCredit: credit, total: fee + rides - credit };
  };
  const now = plans.map((p) => cost(p, "now"));
  const deal = plans.map((p) => cost(p, "deal"));
  const best = (xs: PlanCost[]) => xs.reduce((a, b) => (b.total < a.total - 1e-9 ? b : a));
  const bestNow = best(now);
  const bestDeal = best(deal);
  const capped = bestDeal.plan === "payPerRide" ? 0 : mean((m) => (ebikeFee(m, bestDeal.plan, "now") > CB.dealCap + 1e-9 ? 1 : 0));
  return {
    now,
    deal,
    bestNow,
    bestDeal,
    savings: bestNow.total - bestDeal.total,
    bonusLost: bestNow.plan === "member" ? bestNow.bonusCredit : 0,
    perRideDeal: n > 0 ? bestDeal.total / n : 0,
    ebikeRidesCapped: capped,
    minutesGrid: grid,
  };
}

// ---------------------------------------------------------------------------------------------------------------
// Data files (public/data/citi-bike-price-cap/)

export interface DurationsFile {
  version: number;
  meanMinutes: number; // 2025 member e-bike rides
  ratios: number[]; // 200 quantiles of minutes / mean
  bins: { minute: number; rides: number; savings: number }[]; // billed minute (61 = 61+), 2025 rides, savings at 2026 prices vs the deal
  totals: { rides: number; ridesSaving: number; savings: number; ridesOver30: number; savingsOver30: number; ridesPerMember: number };
}

export interface StationRow {
  id: string;
  name: string;
  x: number;
  y: number;
  nta: string;
  borough: string;
  nycha: boolean;
  rides: number; // member e-bike rides starting here, 2025
  saving: number; // $ a year at 2026 prices vs the deal
}

export interface NtaRow {
  id: string;
  name: string;
  borough: string;
  residential: boolean;
  income: number | null;
  population: number;
  servedPopulation: number;
  d: string;
}

export interface MapFile {
  version: number;
  viewBox: number[];
  boroughs: { name: string; d: string }[];
  ntas: NtaRow[];
  stations: StationRow[];
  incomeBreaks: number[]; // NTA income cut points giving three equal-population groups
}

export interface LedgerFile {
  version: number;
  savingsList: number;
  savingsRealized: number;
  bonusLostMax: number;
  benefit: { low: number; mid: number; high: number };
  publicCost: { low: number; mid: number; high: number; revenueShare: number; parking: number };
  ratio: { low: number; mid: number; high: number };
  yardstick: { cash: number; groceryStores: number };
  lyftOperatingIncome2025: number;
  revenueShare2025: number;
  freezeValue: { low: number; high: number };
  dealYears: number;
  replication: { savings: number; ridesSaving: number; cityClaim: number; cityRides: number };
}

export interface HistoryPoint {
  date: string;
  rate: number;
  fee: number;
}

// ---------------------------------------------------------------------------------------------------------------
// Palette (validated against white; Carolina marks always carry a label)

export const CB_COLORS = {
  ink: "#3B3B3B",
  muted: "#6E6E6D",
  grid: "#E5E7EB",
  cobalt: "#1F1FD6", // text
  mark: "#3B3BE0", // the deal
  before: "#9A9AA0", // today's prices
  carolina: "#21A8E0",
  rf: "#0E8A6A", // Reduced Fare
  casual: "#C2410C", // pay per ride
  subway: "#3B3B3B",
  inc: ["#F4F0E6", "#E3D7BF", "#CBB78F"], // neighborhood income, low -> high; a warm hue so the cobalt savings bubbles stay distinct
  city: "#B45309",
  lyft: "#3B3BE0",
} as const;

// ---------------------------------------------------------------------------------------------------------------
// Formatters

export const fmtMoney = (v: number, digits = 2) => `$${v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const fmtDollars = (v: number) => `$${Math.round(v).toLocaleString("en-US")}`;
export const fmtMillions = (v: number, d = 1) => `$${(v / 1e6).toFixed(d)}M`;
export const fmtPct = (v: number, d = 0) => `${(v * 100).toFixed(d)}%`;
export const fmtTimes = (v: number) => `${v.toFixed(1)}×`;
export const fmtInt = (v: number) => Math.round(v).toLocaleString("en-US");
