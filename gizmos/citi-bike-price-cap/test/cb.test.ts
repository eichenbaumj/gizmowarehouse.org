// Gates for the Citi Bike price cap gizmo (DRAFT): the TypeScript price engine against the Python fixtures, calculator
// invariants, every number the prose quotes against the pipeline's context.json, the 780-word cap (Joe, 2026-12-01:
// "total in piece outside calculator and graphs"), style rules, embed registration, and static stand-ins.
import { describe, expect, it } from "vitest";
import fixtures from "../pipeline/fixtures/prices.json";
import context from "../../../public/data/citi-bike-price-cap/context.json";
import ledger from "../../../public/data/citi-bike-price-cap/ledger.json";
import durations from "../../../public/data/citi-bike-price-cap/durations.json";
import int656 from "../pipeline/out/int656.json";
import methodology from "../../../public/assets/citi-bike-price-cap-methodology.md?raw";
import content from "@/content/citi-bike-price-cap";
import groceryNew from "@/content/nyc-public-grocery-new-math";
import { cbEmbeds } from "@/components/cb/cbEmbeds";
import { CB, breakEven, classicFee, computeRider, ebikeFee, type RiderInputs } from "@/config/citiBikeCap";

type Fx = { schedule: string; minutes: number; crossesManhattan: boolean; reducedFare: boolean; memberEbike: number; memberClassic: number; casualEbike: number; casualClassic: number };

describe("price engine matches pricing.py", () => {
  const fx = (fixtures as Fx[]).filter((f) => f.schedule === "2026" || f.schedule === "deal");
  it("has fixtures", () => expect(fx.length).toBeGreaterThan(100));
  for (const f of fx) {
    const era = f.schedule === "deal" ? "deal" : "now";
    it(`${f.schedule} ${f.minutes}m cross=${f.crossesManhattan} rf=${f.reducedFare}`, () => {
      expect(ebikeFee(f.minutes, f.reducedFare ? "reducedFare" : "member", era, f.crossesManhattan)).toBeCloseTo(f.memberEbike, 6);
      expect(classicFee(f.minutes, "member")).toBeCloseTo(f.memberClassic, 6);
      if (f.schedule === "2026") {
        expect(ebikeFee(f.minutes, "payPerRide", "now")).toBeCloseTo(f.casualEbike, 6);
        expect(classicFee(f.minutes, "payPerRide")).toBeCloseTo(f.casualClassic, 6);
      }
    });
  }
  it("break-evens", () => {
    expect(breakEven("member")).toBeCloseTo(13.52, 2);
    expect(breakEven("reducedFare")).toBeCloseTo(26.07, 2);
  });
});

describe("calculator", () => {
  const base: RiderInputs = { reducedFareEligible: false, ridesPerYear: 150, avgMinutes: 14, ebikeShare: 0.7, crossesManhattan: false, sameLength: false };
  const ratios = durations.ratios;
  it("no rides, no savings", () => expect(computeRider({ ...base, ridesPerYear: 0 }, ratios).savings).toBeCloseTo(0, 9));
  it("classic-only riders save nothing (and lose nothing)", () => expect(computeRider({ ...base, ebikeShare: 0 }, ratios).savings).toBeCloseTo(0, 9));
  it("a few rides a year: pay per ride both times, no change", () => {
    const r = computeRider({ ...base, ridesPerYear: 6 }, ratios);
    expect(r.bestNow.plan).toBe("payPerRide");
    expect(r.savings).toBeCloseTo(0, 9);
  });
  it("short same-length rides lose only the free minutes", () => {
    const r = computeRider({ ...base, ridesPerYear: 300, avgMinutes: 8, sameLength: true, ebikeShare: 1 }, ratios);
    expect(r.bestNow.plan).toBe("member");
    expect(r.savings).toBeCloseTo(-CB.bonusEbikeMinutes * CB.memberEbike2026, 6);
  });
  it("long same-length rides save $8.50 a ride, less the free minutes", () => {
    const r = computeRider({ ...base, ridesPerYear: 100, avgMinutes: 45, sameLength: true, ebikeShare: 1 }, ratios);
    expect(r.savings).toBeCloseTo(100 * 8.5 - CB.bonusEbikeMinutes * CB.memberEbike2026, 6);
  });
  it("reports the free minutes a member gives up, and none for pay-per-ride riders", () => {
    const member = computeRider({ ...base, ridesPerYear: 100, avgMinutes: 45, sameLength: true, ebikeShare: 1 }, ratios);
    expect(member.bonusLost).toBeCloseTo(CB.bonusEbikeMinutes * CB.memberEbike2026, 6);
    expect(member.savings + member.bonusLost).toBeCloseTo(100 * 8.5, 6);
    expect(computeRider({ ...base, ridesPerYear: 6 }, ratios).bonusLost).toBe(0);
    expect(computeRider({ ...base, ebikeShare: 0 }, ratios).bonusLost).toBe(0);
  });
  it("savings stop growing past 45 minutes", () => {
    const a = computeRider({ ...base, avgMinutes: 46, sameLength: true, ebikeShare: 1 }, ratios).savings;
    const b = computeRider({ ...base, avgMinutes: 70, sameLength: true, ebikeShare: 1 }, ratios).savings;
    expect(b).toBeCloseTo(a, 6);
  });
  it("offers Reduced Fare only to eligible riders", () => {
    expect(computeRider(base, ratios).now.map((p) => p.plan)).not.toContain("reducedFare");
    expect(computeRider({ ...base, reducedFareEligible: true }, ratios).now.map((p) => p.plan)).toContain("reducedFare");
  });
  it("Reduced Fare beats membership for an eligible frequent rider", () => {
    const r = computeRider({ ...base, reducedFareEligible: true, ridesPerYear: 200 }, ratios);
    expect(r.bestDeal.plan).toBe("reducedFare");
  });
});

describe("data files agree", () => {
  it("ledger ranges are ordered", () => {
    expect(ledger.ratio.low).toBeLessThan(ledger.ratio.mid);
    expect(ledger.ratio.mid).toBeLessThan(ledger.ratio.high);
    expect(ledger.publicCost.low).toBeLessThan(ledger.publicCost.high);
  });
  it("duration bins sum to the totals", () => {
    const sum = durations.bins.reduce((a, b) => a + b.rides, 0);
    expect(sum).toBe(durations.totals.rides);
    expect(durations.totals.rides).toBe(context.member_ebike_rides_2025);
  });
  it("the grocery yardstick still says 0.69", () => {
    expect(ledger.yardstick.groceryStores).toBe(0.69);
    expect(groceryNew.includes("0.69&times;")).toBe(true);
  });
});

const prose = content.replace(/<[^>]+>/g, " ").replace(/[#*_\[\]()]/g, " ");
const words = prose.split(/\s+/).filter((w) => /[A-Za-z0-9]/.test(w));
const M = (v: number, d = 1) => `$${(v / 1e6).toFixed(d)} million`;
const P = (v: number) => `${Math.round(v * 100)}%`;

describe("prose", () => {
  it("is under 780 words outside the calculator and graphs (Joe, 2026-12-01; 760 raised to 780 for the Int. 656 line, 2026-12-02)", () => expect(words.length).toBeLessThan(780));
  it("has no em dashes or semicolons", () => {
    expect(content.includes("—")).toBe(false);
    expect(content.includes(";")).toBe(false);
  });
  it("avoids flagged AI-tell words", () => {
    for (const w of ["leverage", "robust", "seamless", "holistic", "delve", "load-bearing", "quieter", "worth staring at", "Here is what", "not just"]) {
      expect(content.toLowerCase().includes(w.toLowerCase()), w).toBe(false);
    }
  });
  it("registers every cb-* tag it uses, with closing tags", () => {
    const tags = [...content.matchAll(/<(cb-[a-z-]+)>/g)].map((m) => m[1]);
    expect(new Set(tags)).toEqual(new Set(Object.keys(cbEmbeds)));
    for (const t of tags) expect(content.includes(`</${t}>`), t).toBe(true);
  });
  it("quotes the pipeline's numbers", async () => {
    const c = context as any;
    const want = [
      `${(c.member_ebike_rides_2025 / 1e6).toFixed(1)} million member e-bike rides`,
      `${P(c.share_rides_saving)} of member e-bike rides`,
      `${P(c.durations.ridesOver30 / c.durations.rides)} of rides and ${P(c.durations.savingsOver30 / c.durations.savings)} of the savings`,
      `about ${M(c.forward_savings)} a year`,
      `about ${P(1 - c.realization)} less`,
      `closer to ${M(c.forward_savings * c.realization)}`,
      `up to ${M(c.ledger.bonusLostMax)}`,
      `${P(c.savings_share_by_borough.Manhattan)} start in Manhattan and ${P(c.savings_share_by_borough.Bronx)} in the Bronx`,
      `get ${P(c.savings_share_high_income_third)} of the savings, and the lowest-income third get ${P(c.savings_share_low_income_third)}`,
      `${M(c.ledger.revenueShare2025)} in 2025`,
      `$${Math.round(c.ledger.publicCost.low / 1e6)} million to $${Math.round(c.ledger.publicCost.high / 1e6)} million a year`,
      `about $${Math.round(c.ledger.ratio.mid)} for every $1`,
      `${M(c.ledger.lyftOperatingIncome2025)} in 2025`,
      `$10,932,958`,
      `rush hours carry ${P(c.commute.rush_ride_share)} of member e-bike rides and ${P(c.commute.rush_savings_share)} of the savings`,
      `saves $${c.bridge_saving_at_45.toFixed(2)} a ride, not $8.50`,
      `$${(c.replication_exact_seconds / 1e6).toFixed(1)} million to $${(c.replication.savings / 1e6).toFixed(1)} million`,
    ];
    for (const w of want) expect(content.includes(w), w).toBe(true);
    // "Rides that stay in Manhattan get the most": within-Manhattan rides hold the largest share of savings of any
    // kind of trip (Joe, 2026-12-02: rush hours get about their share, the biggest block is rides within Manhattan).
    const kinds = c.commute.by_kind as Record<string, { savings_share: number }>;
    expect(content.includes(`Rides that stay in Manhattan get the most, ${P(kinds.within_manhattan.savings_share)} of the savings`)).toBe(true);
    for (const [k, v] of Object.entries(kinds)) if (k !== "within_manhattan") expect(v.savings_share, k).toBeLessThan(kinds.within_manhattan.savings_share);
    // "Nearly six in ten New Yorkers now live within a quarter mile of a station": just under 60%.
    expect(c.population_share_served).toBeGreaterThan(0.55);
    expect(c.population_share_served).toBeLessThan(0.6);
    expect(content.includes("Nearly six in ten New Yorkers now live within a quarter mile of a station")).toBe(true);
    // "that's 20,000 to 50,000 members saving more than $100": the range must contain every scenario's count, the
    // stress cases (far more concentrated riding, a smaller rides-per-member average) included. "That's" points back to
    // the average member's ~290 rides, so the rides needed to clear $100 must sit within 15% of that average.
    expect(content.includes("By my estimate, that's 20,000 to 50,000 members saving more than $100 a year.")).toBe(true);
    expect(c.members_saving_over_100.stress_low).toBeGreaterThanOrEqual(20_000);
    expect(c.members_saving_over_100.stress_high).toBeLessThanOrEqual(50_000);
    expect(Math.abs(c.members_saving_over_100.rides_needed / durations.totals.ridesPerMember - 1)).toBeLessThan(0.15);
    // The homepage card repeats the range (Joe, 2026-12-02).
    const { gizmos } = await import("@/data/gizmos");
    const card = gizmos.find((g) => g.slug === "citi-bike-price-cap");
    expect(card?.summary.includes("an estimated 20,000 to 50,000 members more than $100 a year")).toBe(true);
    // The average-riding member: the calculator itself, at the 2025 member averages, rounds to the quoted figure.
    const memberRides = c.mix_2025.filter((r: any) => r.member_casual === "member").reduce((a: number, r: any) => a + r.n, 0);
    const avg = computeRider(
      { reducedFareEligible: false, ridesPerYear: durations.totals.ridesPerMember, avgMinutes: durations.meanMinutes, ebikeShare: c.member_ebike_rides_2025 / memberRides, crossesManhattan: false, sameLength: false },
      durations.ratios,
    );
    expect(content.includes(`about ${Math.round(durations.totals.ridesPerMember / 10) * 10} rides a year`)).toBe(true);
    expect(content.includes(`about $${Math.round(avg.savings / 10) * 10} a year ahead`), `calculator says ${avg.savings}`).toBe(true);
    expect(c.members_saving_over_100.low).toBeGreaterThanOrEqual(25_000);
    expect(c.members_saving_over_100.high).toBeLessThanOrEqual(55_000);
    expect(content.includes(`lose about $${Math.round(c.bonus_value_per_member)} a year`)).toBe(true);
    // "The median member saves around $15 to $65": every scenario's median sits in the rounded-out range.
    expect(content.includes("The median member saves around $15 to $65 a year")).toBe(true);
    expect(c.median_member_net.low).toBeGreaterThanOrEqual(15);
    expect(c.median_member_net.high).toBeLessThanOrEqual(65);
    // City Hall's figure sits inside the rebuilt range.
    expect(c.replication_exact_seconds).toBeLessThan(10_932_958);
    expect(c.replication.savings).toBeGreaterThan(10_932_958);
  });
});

describe("static stand-ins", () => {
  it("cover every live tag and render without a browser", async () => {
    const { cbEmbedsStatic } = await import("@/components/cb/cb.static");
    const { renderToStaticMarkup } = await import("react-dom/server");
    const { createElement } = await import("react");
    for (const t of Object.keys(cbEmbeds)) {
      expect(cbEmbedsStatic[t], t).toBeTruthy();
      expect(() => renderToStaticMarkup(createElement(cbEmbedsStatic[t]))).not.toThrow();
    }
  });
});

describe("prose: Int. 656 line", () => {
  // "would save members about $4 million to $6 million a year more than the deal does": the rounded range must hold
  // every fare scenario's realized-to-list span in pipeline/out/int656.json, and the link must land on that section.
  const f = (int656 as any).fares;
  it("matches the pipeline and links to the priced section", () => {
    expect(content.includes("Int. 656, a bill before the Council, would cap member rides at the subway fare for up to an hour.")).toBe(true);
    expect(content.includes("[about $4 million to $6 million a year](/gizmo/citi-bike-price-cap/methodology#what-int-656-would-add) more than the deal does")).toBe(true);
    for (const r of Object.values(f) as any[]) {
      expect(r.total_extra_realized).toBeGreaterThan(3.5e6);
      expect(r.total_extra_list).toBeLessThan(6.5e6);
    }
    expect(methodology.includes("### What Int. 656 would add")).toBe(true);
  });
});

describe("methodology: Int. 656", () => {
  // Every figure in the "What Int. 656 would add" section, against pipeline/out/int656.json (08_int656.py).
  const f = (int656 as any).fares;
  const [a, b] = [f["3.00"], f["3.15"]];
  const M1 = (v: number) => `$${(v / 1e6).toFixed(1)} million`;
  const M2 = (v: number) => `$${(v / 1e6).toFixed(2)} million`;
  const n = (v: number) => Math.round(v).toLocaleString("en-US");
  it("quotes the pipeline's numbers", () => {
    const want = [
      `| E-bike rides, list price | ${M1(a.ebike_extra_over_deal)} | ${M1(b.ebike_extra_over_deal)} |`,
      `| E-bike rides, scaled to what riders paid (x ${(int656 as any).realization.toFixed(2)}) | ${M1(a.ebike_extra_over_deal_realized)} | ${M1(b.ebike_extra_over_deal_realized)} |`,
      `| Classic rides past the free 45 minutes | ${M2(a.classic_extra)} | ${M2(b.classic_extra)} |`,
      `| Total | $${(a.total_extra_realized / 1e6).toFixed(1)} million to ${M1(a.total_extra_list)} | $${(b.total_extra_realized / 1e6).toFixed(1)} million to ${M1(b.total_extra_list)} |`,
      `it would be worth ${M1(a.ebike_saving_alone_vs_today)} a year at list price`,
      `${(a.ebike.rides_cheaper_than_deal / 1e6).toFixed(1)} million member e-bike rides (${P(a.ebike.rides_cheaper_than_deal / a.ebike.rides)})`,
      `against ${(durations.totals.ridesSaving / 1e6).toFixed(1)} million (${P(durations.totals.ridesSaving / durations.totals.rides)})`,
      `${P(a.ebike.extra_45_or_less / a.ebike_extra_over_deal)} of the extra savings come from rides of 45 minutes or less`,
      `only ${n(a.ebike.rides_46_to_60)} of them`,
      `${n(a.classic.rides_cheaper)} member classic rides`,
      `${n(a.ebike.rides_over_60)} member e-bike rides ran past an hour`,
    ];
    for (const w of want) expect(methodology.includes(w), w).toBe(true);
    // "about $4 million to $6 million a year": the rounded range holds every column's realized-to-list span.
    expect(methodology.includes("about $4 million to $6 million a year to members beyond the deal")).toBe(true);
    expect(Math.min(a.total_extra_realized, b.total_extra_realized)).toBeGreaterThan(3.5e6);
    expect(Math.max(a.total_extra_list, b.total_extra_list)).toBeLessThan(6.5e6);
    // The deal's own range quoted alongside comes from context.json.
    const c = context as any;
    expect(methodology.includes(`which is itself worth ${M(c.forward_savings * c.realization)} to ${M(c.forward_savings)}`)).toBe(true);
  });
  it("who-pays figures follow the ledger and the pipeline", () => {
    const c = context as any;
    const L = c.ledger;
    const lo = Math.min(a.total_extra_realized, b.total_extra_realized);
    const hi = Math.max(a.total_extra_list, b.total_extra_list);
    // Lyft's net from the deal: savings (realized to list) less the city's side (high to low).
    const lyftLo = c.forward_savings * c.realization - L.publicCost.high;
    const lyftHi = c.forward_savings - L.publicCost.low;
    expect(methodology.includes(`Lyft's net cost from the deal, ${M(lyftLo)} to ${M(lyftHi)} a year before ad revenue`)).toBe(true);
    expect(methodology.includes(`would rise to roughly $${Math.round((lyftLo + lo) / 1e6)} million to $${Math.round((lyftHi + hi) / 1e6)} million, against ${M(L.lyftOperatingIncome2025)}`)).toBe(true);
    // Per annual member: the bill's whole range spread over the September 2026 member count.
    expect(methodology.includes(`Spread over the ${n(c.members_2026_09)} annual members, ${M(lo)} to ${M(hi)} a year is about $${Math.round(lo / c.members_2026_09)} to $${Math.round(hi / c.members_2026_09)} per member`)).toBe(true);
  });
  it("the per-ride examples follow the price engine", () => {
    expect(ebikeFee(60, "member", "deal")).toBeCloseTo(7.7, 6);
    expect(methodology.includes("up to $4.70 on a 60-minute ride")).toBe(true);
    expect(ebikeFee(61, "member", "deal")).toBeCloseTo(7.97, 6);
    expect(methodology.includes("a 61-minute ride $7.97 under the deal's terms")).toBe(true);
  });
  it("has no em dashes", () => expect(methodology.includes("—")).toBe(false));
});
