// Gizmo-local tests for the immigrant-hr1-coverage calculators and data (vite test.include covers gizmos/*/test).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  IHC,
  IHC_SLUG,
  computeCoverageNeeds,
  computePremiumScenario,
  fmtMoney,
  fmtPeople,
  MA_CURVE,
  maMaxCharge,
  maRetention,
  maRetentionAtShare,
  monthlyIncome,
  povertyRegionFor,
  retentionAt,
  type IhcStatesFile,
  type PremiumCurveFile,
} from "@/config/immigrantCoverage";

const ROOT = process.cwd();
const DATA = join(ROOT, "public", "data", IHC_SLUG);
const INPUTS = join(ROOT, "gizmos", IHC_SLUG, "pipeline", "inputs");
const states: IhcStatesFile = JSON.parse(readFileSync(join(DATA, "states.json"), "utf8"));
const curve: PremiumCurveFile = JSON.parse(readFileSync(join(DATA, "premium_curve.json"), "utf8"));

function csv(name: string): Record<string, string>[] {
  const [head, ...rows] = readFileSync(join(INPUTS, name), "utf8").trim().split("\n");
  const cols = head.split(",");
  return rows.map((r) => {
    const cells: string[] = [];
    let cur = "";
    let q = false;
    for (const ch of r) {
      if (ch === '"') q = !q;
      else if (ch === "," && !q) { cells.push(cur); cur = ""; }
      else cur += ch;
    }
    cells.push(cur);
    return Object.fromEntries(cols.map((c, j) => [c, cells[j] ?? ""]));
  });
}

describe("coverage needs arithmetic", () => {
  const base = { people: 5000, enrollment: "auto" as const, takeupOverride: 1, pmpm: 800, years: 1 as const, adminShare: 0 };

  it("reproduces the paper's Figure 4: 5,000 x $800 x 12 = $48M", () => {
    expect(computeCoverageNeeds(base).mid.annual).toBe(48_000_000);
  });

  it("matches the paper's rule of thumb: 1,000 people for a year at ~$800 is about $10M", () => {
    const r = computeCoverageNeeds({ ...base, people: 1000 }).mid.annual;
    expect(r).toBeGreaterThan(IHC.ruleOfThumbPer1000 * 0.9);
    expect(r).toBeLessThan(IHC.ruleOfThumbPer1000 * 1.1);
  });

  it("zero people costs nothing and does not divide by zero", () => {
    const r = computeCoverageNeeds({ ...base, people: 0 }).mid;
    expect(r.annual).toBe(0);
    expect(r.per1000).toBe(0);
  });

  it("take-up: reapply enrolls fewer people than automatic, and leaves the rest out", () => {
    const auto = computeCoverageNeeds({ ...base, takeupOverride: null }).mid;
    const re = computeCoverageNeeds({ ...base, takeupOverride: null, enrollment: "reapply" }).mid;
    expect(re.enrollees).toBeLessThan(auto.enrollees);
    expect(re.enrollees + re.leftOut).toBeCloseTo(5000);
    expect(re.takeup).toBe(IHC.takeupReapply);
  });

  it("multi-year totals trend at 5% and shrink with people leaving", () => {
    const r = computeCoverageNeeds({ ...base, years: 3 }).mid;
    expect(r.years).toHaveLength(3);
    expect(r.years[1].total / r.years[0].total).toBeCloseTo(1.05);
    const leaving = computeCoverageNeeds({ ...base, years: 3, leavePerYear: 0.2 }).mid;
    expect(leaving.years[1].enrollees).toBeCloseTo(4000);
    expect(leaving.total).toBeLessThan(r.total);
  });

  it("admin, provider rate, lower-cost adjustment and retro months each move cost the right way", () => {
    const a = computeCoverageNeeds(base).mid.annual;
    expect(computeCoverageNeeds({ ...base, adminShare: 0.05 }).mid.annual).toBeCloseTo(a * 1.05);
    expect(computeCoverageNeeds({ ...base, providerRate: 1.2 }).mid.annual).toBeCloseTo(a * 1.2);
    expect(computeCoverageNeeds({ ...base, lowerCost: true }).mid.annual).toBeCloseTo(a * IHC.lowerCostFactor);
    expect(computeCoverageNeeds({ ...base, retroMonths: 3 }).mid.annual).toBeCloseTo(a * 15 / 12);
  });

  it("ranges are ordered low <= mid <= high for every state at its defaults", () => {
    for (const s of states.states) {
      const r = computeCoverageNeeds({
        people: s.people.estimate, peopleLow: s.people.low, peopleHigh: s.people.high, enrollment: "auto",
        pmpm: s.pmpm.mid, pmpmLow: s.pmpm.low, pmpmHigh: s.pmpm.high, years: 3,
      });
      expect(r.low.total, s.abbr).toBeLessThanOrEqual(r.mid.total);
      expect(r.mid.total, s.abbr).toBeLessThanOrEqual(r.high.total);
    }
  });
});

describe("premium arithmetic", () => {
  it("retention is 100% at $0 and falls monotonically on every edge", () => {
    for (const edge of ["low", "mid", "high"] as const) {
      expect(retentionAt(curve.band, 0, edge)).toBe(1);
      let prev = 1;
      for (let p = 1; p <= IHC.premiumMax; p++) {
        const r = retentionAt(curve.band, p, edge);
        expect(r).toBeLessThanOrEqual(prev);
        prev = r;
      }
    }
  });

  it("the band is ordered low <= mid <= high at every premium", () => {
    for (let p = 0; p <= IHC.premiumMax; p += 5) {
      expect(retentionAt(curve.band, p, "low")).toBeLessThanOrEqual(retentionAt(curve.band, p, "mid"));
      expect(retentionAt(curve.band, p, "mid")).toBeLessThanOrEqual(retentionAt(curve.band, p, "high"));
    }
  });

  it("reproduces the paper's $30 example: about 4% of an $800 cost, with roughly 15% to 45% leaving", () => {
    const s = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: 30 });
    expect(s.premiumShareOfCost).toBeCloseTo(0.0375);
    const leaveHigh = 1 - retentionAt(curve.band, 30, "low");
    const leaveLow = 1 - retentionAt(curve.band, 30, "high");
    // Straight lines between Figure 5's points give 18% to 43%; the paper rounds to 15% to 45%.
    expect(leaveLow).toBeGreaterThan(0.1);
    expect(leaveLow).toBeLessThan(0.2);
    expect(leaveHigh).toBeGreaterThan(0.4);
    expect(leaveHigh).toBeLessThan(0.46);
  });

  it("most of a $30 premium's savings come from people leaving (the paper's point)", () => {
    const s = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: 30 });
    expect(s.shareFromLeaving).toBeGreaterThan(0.5);
    expect(s.stay + s.leave).toBeCloseTo(1000);
  });

  it("$0 premium saves nothing and charges no collection cost", () => {
    const s = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: 0, collectionCostPerMember: 5 });
    expect(s.savings).toBe(0);
    expect(s.collectionCost).toBe(0);
  });

  it("adverse selection shrinks the savings from people leaving", () => {
    const a = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: 30 });
    const b = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: 30, leaverCostRatio: 0.5 });
    expect(b.costAvoided).toBeCloseTo(a.costAvoided / 2);
  });
});

describe("data matches inputs", () => {
  it("states.json carries every row of state_counts.csv and pmpm_by_state.csv unchanged", () => {
    const counts = csv("state_counts.csv");
    const pmpm = Object.fromEntries(csv("pmpm_by_state.csv").map((r) => [r.state, r]));
    expect(states.states).toHaveLength(51);
    for (const c of counts) {
      const s = states.states.find((x) => x.abbr === c.state)!;
      expect(s, c.state).toBeTruthy();
      expect(s.people.estimate).toBe(Number(c.estimate));
      expect(s.people.kind).toBe(c.kind);
      expect(s.pmpm.mid).toBe(Number(pmpm[c.state].pmpm_2027));
      expect(s.pmpm.low).toBeLessThanOrEqual(s.pmpm.mid);
      expect(s.pmpm.high).toBeGreaterThanOrEqual(s.pmpm.mid);
    }
  });

  it("the 24 reported counts sum to about 484,000, as the paper says", () => {
    expect(states.national.reportedStates).toBe(24);
    expect(Math.abs(states.national.reportedTotal - 484_000)).toBeLessThan(1_000);
  });

  it("cost benchmarks reproduce the paper's ~$800 median and ~$490 to $1,340 range for expansion states", () => {
    const exp = states.states.filter((s) => s.pmpm.basis === "new_adult").map((s) => s.pmpm.mid).sort((a, b) => a - b);
    const median = exp[Math.floor(exp.length / 2)];
    expect(Math.abs(median - 800)).toBeLessThan(25);
    expect(Math.abs(exp[0] - 490)).toBeLessThan(10);
    expect(Math.abs(exp[exp.length - 1] - 1340)).toBeLessThan(10);
  });

  it("state Medicaid spending sums to MACPAC's printed state subtotal ($335,883M) within rounding", () => {
    const sum = states.states.reduce((a, s) => a + s.stateMedicaidSpendingM, 0);
    expect(Math.abs(sum - 335_883)).toBeLessThan(60);
  });

  it("state budgets equal NASBO's state funds (general + other state + bonds), and sum near KFF's US total", () => {
    const b = Object.fromEntries(csv("state_budgets.csv").map((r) => [r.state, r]));
    for (const s of states.states) {
      const r = b[s.abbr];
      expect(s.stateFundsBudgetM, s.abbr).toBe(Number(r.general_fund_m) + Number(r.other_state_funds_m) + Number(r.bonds_m));
      expect(s.totalBudgetM, s.abbr).toBe(Number(r.total_m));
    }
    const ca = states.states.find((s) => s.abbr === "CA")!;
    expect(ca.stateFundsBudgetM).toBe(303_246);
  });

  it("every state in responses.csv is coded; every other state is 'nothing found'", () => {
    const coded = new Set(csv("responses.csv").map((r) => r.state));
    for (const s of states.states) {
      if (coded.has(s.abbr)) expect(s.response.key, s.abbr).not.toBe("nothing_found");
      else expect(s.response.key, s.abbr).toBe("nothing_found");
    }
  });

  it("study points sit inside or near the band they inform", () => {
    for (const st of curve.studies) {
      expect(st.retention).toBeGreaterThanOrEqual(retentionAt(curve.band, st.premium, "low") - 0.05);
      expect(st.retention).toBeLessThanOrEqual(retentionAt(curve.band, st.premium, "high") + 0.05);
    }
  });
});

describe("formatting", () => {
  it("money and people round to what the inputs support", () => {
    expect(fmtMoney(48_000_000)).toBe("$48M");
    expect(fmtMoney(4_120_000)).toBe("$4.1M");
    expect(fmtMoney(1_234_000_000)).toBe("$1.2B");
    expect(fmtPeople(177_000)).toBe("177,000");
    expect(fmtPeople(47_300)).toBe("47,000");
    expect(fmtPeople(2_350)).toBe("2,400");
    expect(fmtPeople(30)).toBe("30");
  });
});


// The authors' two calculators (Harrison Phelps, December 2026) are the reference for these numbers.
describe("fidelity to the authors' cost calculator", () => {
  it("year one is people x share x $800 x 12, and year two grows the monthly cost 5%", () => {
    // Harrison's calculator has no administration line; the page's 3% default (Sarah, 2026-12-09) is set to 0 here.
    const r = computeCoverageNeeds({ people: 5000, enrollment: "auto", pmpm: 800, years: 2, adminShare: 0 }).mid;
    expect(IHC.takeupAuto).toBe(1);
    expect(r.years[0].total).toBeCloseTo(48_000_000);
    expect(r.years[1].monthly).toBeCloseTo(840);
    expect(r.years[1].total).toBeCloseTo(50_400_000);
    expect(r.total).toBeCloseTo(98_400_000);
  });
  it("offers one to five years", () => {
    const r = computeCoverageNeeds({ people: 1000, enrollment: "auto", pmpm: 800, years: 5 }).mid;
    expect(r.years).toHaveLength(5);
    expect(r.years[4].monthly).toBeCloseTo(800 * 1.05 ** 4);
  });
  it("quick-pick costs match the authors' presets and the cost range in the paper", () => {
    expect([IHC.costLowState, IHC.costCalifornia, IHC.costMedian, IHC.costHighState]).toEqual([490, 544, 800, 1340]);
  });
});

describe("fidelity to the authors' charge calculator (Massachusetts curve)", () => {
  it("reproduces the study's points as shares of 2011 income at 150% of poverty", () => {
    const shares = MA_CURVE.prices.map((p) => p / MA_CURVE.monthlyIncome2011);
    expect(shares.map((x) => Math.round(x * 1000) / 10)).toEqual([0, 2.9, 5.7, 8.5]);
    shares.forEach((x, i) => expect(maRetentionAtShare(x)).toBeCloseTo(MA_CURVE.enrolled[i] / 0.94, 6));
  });
  it("matches the worked example: $30 at 100% of poverty for one person", () => {
    const inc = monthlyIncome(100, 1);
    expect(inc).toBeCloseTo(1330);
    const stay = maRetention(30, inc);
    expect(stay * 0.94).toBeCloseTo(0.751, 3); // 75.1% enrolled
    expect(Math.round((1 - stay) * 100)).toBe(20); // 20% dropoff
    expect(IHC.medicaidCapShare * inc).toBeCloseTo(66.5); // most the 5% cap allows
  });
  it("uses the 2026 poverty guidelines, with Alaska and Hawaii's own", () => {
    expect(monthlyIncome(100, 4) * 12).toBeCloseTo(33000);
    expect(monthlyIncome(100, 1, "AK") * 12).toBeCloseTo(19950);
    expect(monthlyIncome(100, 2, "HI") * 12).toBeCloseTo(24890);
    expect(povertyRegionFor("AK")).toBe("AK");
    expect(povertyRegionFor("NY")).toBe("48");
  });
  it("falls as the charge rises, is 100% at $0, and never goes below zero when extended", () => {
    const inc = monthlyIncome(50, 1);
    expect(maRetention(0, inc)).toBe(1);
    let prev = 1;
    for (let p = 1; p <= 200; p++) {
      const r = maRetention(p, inc);
      expect(r).toBeLessThanOrEqual(prev + 1e-12);
      expect(r).toBeGreaterThanOrEqual(0);
      prev = r;
    }
  });
  it("the largest charge for a given drop is the inverse of the curve", () => {
    for (const fpl of [50, 100, 138]) {
      const inc = monthlyIncome(fpl, 1);
      for (const drop of [0.05, 0.1, 0.2, 0.25, 0.5]) {
        expect(1 - maRetention(maMaxCharge(drop, inc), inc)).toBeCloseTo(drop, 6);
      }
    }
  });
  it("a given retention passed in replaces the band reading", () => {
    const s = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: 30, retention: 0.8 });
    expect(s.stay).toBeCloseTo(800);
    expect(s.premiumsCollected).toBeCloseTo(800 * 30 * 12);
  });
});

// Harrison Phelps's test cases (2026-12-01), sent so the gizmo and the authors' calculators can be checked against
// each other. Any change on either side that breaks one of these fails the build.
describe("the authors' test cases", () => {
  it("coverage: 5,000 / 100% / $800 / 2 years / 5% -> $48.0M + $50.4M = $98.4M", () => {
    const r = computeCoverageNeeds({ people: 5000, enrollment: "auto", takeupOverride: 1, pmpm: 800, years: 2, trend: 0.05, adminShare: 0 }).mid;
    expect(r.years[0].total).toBeCloseTo(48_000_000, 0);
    expect(r.years[1].total).toBeCloseTo(50_400_000, 0);
    expect(r.total).toBeCloseTo(98_400_000, 0);
  });
  it("coverage: 3,200 / 80% / $544 / 3 years / 4.4% / 5% admin -> $54,992,002", () => {
    const r = computeCoverageNeeds({ people: 3200, enrollment: "auto", takeupOverride: 0.8, pmpm: 544, years: 3, trend: 0.044, adminShare: 0.05 }).mid;
    expect(Math.floor(r.total)).toBe(54_992_002);
  });
  const charge = (premium: number, fpl: number, hh: number) => {
    const inc = monthlyIncome(fpl, hh);
    return { share: premium / inc, drop: 1 - maRetention(premium, inc), cap: IHC.medicaidCapShare * inc };
  };
  it("charge: $30, 100% FPL, 1 person -> 2.26% of income, 20.1% dropoff, cap $66.50", () => {
    const c = charge(30, 100, 1);
    expect(c.share * 100).toBeCloseTo(2.26, 2);
    expect(c.drop * 100).toBeCloseTo(20.1, 1);
    expect(c.cap).toBeCloseTo(66.5, 2);
  });
  it("charge: $100, 100% FPL, 1 person -> 7.52% of income, 56.5% dropoff, above cap", () => {
    const c = charge(100, 100, 1);
    expect(c.share * 100).toBeCloseTo(7.52, 2);
    expect(c.drop * 100).toBeCloseTo(56.5, 1);
    expect(100).toBeGreaterThan(c.cap);
  });
  it("charge: $30, 100% FPL, 4 people -> 1.09% of income, 9.7% dropoff, cap $137.50", () => {
    const c = charge(30, 100, 4);
    expect(c.share * 100).toBeCloseTo(1.09, 2);
    expect(c.drop * 100).toBeCloseTo(9.7, 1);
    expect(c.cap).toBeCloseTo(137.5, 2);
  });
});

describe("administration default (Sarah Esty, 2026-12-09: 3% or 4%, since 0% is unrealistic)", () => {
  it("defaults to 3% of coverage cost and adds it to every year", () => {
    expect(IHC.adminShare).toBe(0.03);
    const r = computeCoverageNeeds({ people: 5000, enrollment: "auto", pmpm: 800, years: 2 }).mid;
    expect(r.years[0].admin).toBeCloseTo(48_000_000 * 0.03);
    expect(r.years[0].total).toBeCloseTo(49_440_000);
    expect(r.total).toBeCloseTo(98_400_000 * 1.03);
  });
  it("still lets a state set it to zero", () => {
    expect(computeCoverageNeeds({ people: 5000, enrollment: "auto", pmpm: 800, years: 1, adminShare: 0 }).mid.total).toBeCloseTo(48_000_000);
  });
});
