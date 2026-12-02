// Static stand-ins for the cb-* tags (prerender and vitest). Same tag names as cbEmbeds.ts; no browser APIs, no fetch.
// Numbers come from the same JSON and the same price engine as the live embeds. Spread into
// src/content/embeds.static.tsx in the publish commit only.
import type { ComponentType, ReactNode } from "react";
import durationsFile from "../../../public/data/citi-bike-price-cap/durations.json";
import mapFile from "../../../public/data/citi-bike-price-cap/map.json";
import ledgerFile from "../../../public/data/citi-bike-price-cap/ledger.json";
import { CB, breakEven, ebikeFee, fmtInt, fmtMillions, fmtMoney, fmtPct, type DurationsFile, type LedgerFile, type MapFile, type Plan } from "@/config/citiBikeCap";
import { LedgerBody } from "./CbLedger";

const durations = durationsFile as unknown as DurationsFile;
const map = mapFile as unknown as MapFile;
const ledger = ledgerFile as unknown as LedgerFile;

function Fig({ id, caption, children }: { id: string; caption: string; children: ReactNode }) {
  return (
    <figure data-static-embed={id} className="my-6">
      {children}
      <figcaption className="mt-2 text-sm text-steel">{caption}</figcaption>
    </figure>
  );
}

function StaticPriceCurve() {
  const mins = [10, 14, 20, 30, 45, 60];
  const plans: Plan[] = ["member", "reducedFare", "payPerRide"];
  const label: Record<Plan, string> = { member: "Annual member", reducedFare: "Reduced Fare", payPerRide: "Pay per ride" };
  return (
    <Fig id="cb-price-curve" caption={`Price of one e-bike ride, before sales tax, today and from January 19, 2027. The member cap starts to matter at ${breakEven("member").toFixed(1)} minutes.`}>
      <table>
        <thead>
          <tr>
            <th>Plan</th>
            {mins.map((m) => (
              <th key={m}>{m} min</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {plans.map((p) => (
            <tr key={p}>
              <td>{label[p]}</td>
              {mins.map((m) => (
                <td key={m}>
                  {fmtMoney(ebikeFee(m, p, "now"))} → {fmtMoney(ebikeFee(m, p, "deal"))}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </Fig>
  );
}

function StaticDurations() {
  const t = durations.totals;
  return (
    <Fig id="cb-durations" caption="Member e-bike rides that started in NYC in 2025, priced at today's rates against the deal.">
      <p>
        {fmtPct(t.ridesSaving / t.rides)} of {fmtInt(t.rides)} member e-bike rides would get cheaper, saving {fmtMillions(t.savings)} a year. Rides over 30 minutes are{" "}
        {fmtPct(t.ridesOver30 / t.rides)} of rides and {fmtPct(t.savingsOver30 / t.savings)} of the savings. The cap starts to matter at {breakEven("member").toFixed(1)} minutes; the
        average member e-bike ride ran {durations.meanMinutes.toFixed(1)} minutes.
      </p>
    </Fig>
  );
}

function StaticSavingsMap() {
  const [b1, b2] = map.incomeBreaks;
  const inc = new Map(map.ntas.map((n) => [n.id, n]));
  const groups = [
    { label: `Neighborhood median income under $${Math.round(b1 / 1000)}K`, test: (v: number) => v <= b1 },
    { label: `$${Math.round(b1 / 1000)}K to $${Math.round(b2 / 1000)}K`, test: (v: number) => v > b1 && v <= b2 },
    { label: `Over $${Math.round(b2 / 1000)}K`, test: (v: number) => v > b2 },
  ];
  const total = map.stations.reduce((a, s) => a + s.saving, 0);
  const rides = map.stations.reduce((a, s) => a + s.rides, 0);
  return (
    <Fig id="cb-savings-map" caption="Yearly cap savings by the neighborhood where the ride starts. Each income group holds a third of New Yorkers.">
      <table>
        <thead>
          <tr>
            <th>Where rides start</th>
            <th>Share of member e-bike rides</th>
            <th>Share of savings</th>
          </tr>
        </thead>
        <tbody>
          {groups.map((g) => {
            const st = map.stations.filter((s) => {
              const n = inc.get(s.nta);
              return n?.residential && n.income != null && g.test(n.income);
            });
            return (
              <tr key={g.label}>
                <td>{g.label}</td>
                <td>{fmtPct(st.reduce((a, s) => a + s.rides, 0) / rides)}</td>
                <td>{fmtPct(st.reduce((a, s) => a + s.saving, 0) / total)}</td>
              </tr>
            );
          })}
          {["Manhattan", "Brooklyn", "Queens", "Bronx"].map((b) => {
            const st = map.stations.filter((s) => s.borough === b);
            return (
              <tr key={b}>
                <td>{b}</td>
                <td>{fmtPct(st.reduce((a, s) => a + s.rides, 0) / rides)}</td>
                <td>{fmtPct(st.reduce((a, s) => a + s.saving, 0) / total)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Fig>
  );
}

function StaticCalc() {
  return (
    <Fig id="cb-calc" caption="Interactive calculator: enter household income, rides a year, and ride length to see the cheapest plan today and from January 19.">
      <p>
        Members pay at most {fmtMoney(CB.dealCap)} for an e-bike ride of up to 45 minutes from January 19, 2027, against {fmtMoney(CB.memberEbike2026)} a minute today. The
        membership stays at ${CB.annualFee2026} a year through May 2029.
      </p>
    </Fig>
  );
}

export const cbEmbedsStatic: Record<string, ComponentType<any>> = {
  "cb-price-curve": StaticPriceCurve,
  "cb-durations": StaticDurations,
  "cb-savings-map": StaticSavingsMap,
  "cb-ledger": () => <LedgerBody L={ledger} />,
  "cb-calc": StaticCalc,
};
