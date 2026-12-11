// Static stand-ins for the ihc-* tags (prerender and vitest). Same tag names as ihcEmbeds.ts; no browser APIs, no
// MapLibre. Numbers come from the same JSON and the same compute functions as the live calculators. Spread into
// src/content/embeds.static.tsx in the publish commit only.
import type { ComponentType, ReactNode } from "react";
import statesFile from "../../../public/data/immigrant-hr1-coverage/states.json";
import curveFile from "../../../public/data/immigrant-hr1-coverage/premium_curve.json";
import {
  IHC,
  computeCoverageNeeds,
  computePremiumScenario,
  fmtDollars,
  fmtMoney,
  fmtPct,
  fmtPeople,
  maRetention,
  monthlyIncome,
  type IhcStatesFile,
  type PremiumCurveFile,
} from "@/config/immigrantCoverage";
import { IhcChoices, IhcPaperLink } from "./IhcCards";

const file = statesFile as unknown as IhcStatesFile;
const curve = curveFile as unknown as PremiumCurveFile;

function Fig({ id, anchor, caption, children }: { id: string; anchor: string; caption: string; children: ReactNode }) {
  return (
    <figure id={anchor} data-static-embed={id} className="my-6">
      {children}
      <figcaption className="mt-2 text-sm text-steel">{caption}</figcaption>
    </figure>
  );
}

function StaticMap() {
  const rows = [...file.states].sort((a, b) => b.people.estimate - a.people.estimate);
  return (
    <Fig id="ihc-map" anchor="map" caption="People who lost federal Medicaid by state: a reported count where the state published one, otherwise the midpoint of two 17A models.">
      <table>
        <thead>
          <tr><th>State</th><th>People</th><th>Source</th><th>What the state has done</th></tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.abbr}><td>{s.name}</td><td>{fmtPeople(s.people.estimate)}</td><td>{s.people.kind === "reported" ? "Reported" : "17A estimate"}</td><td>{s.response.label}</td></tr>
          ))}
        </tbody>
      </table>
    </Fig>
  );
}

function StaticStateResponses() {
  const total = file.states.reduce((a, s) => a + s.people.estimate, 0);
  const by = new Map<string, number>();
  for (const s of file.states) by.set(s.response.label, (by.get(s.response.label) ?? 0) + s.people.estimate);
  const acted = file.states.filter((s) => s.response.key !== "nothing_found").sort((a, b) => b.people.estimate - a.people.estimate);
  return (
    <Fig id="ihc-state-responses" anchor="state-responses" caption="People who lost federal Medicaid, by what their state had done as of November 13, 2026.">
      <ul>
        {[...by.entries()].sort((a, b) => b[1] - a[1]).map(([label, n]) => (
          <li key={label}>{label}: {fmtPct(n / total)}</li>
        ))}
      </ul>
      <table>
        <thead>
          <tr><th>State</th><th>People</th><th>What it did</th><th>How long the money lasts</th></tr>
        </thead>
        <tbody>
          {acted.map((s) => (
            <tr key={s.abbr}><td>{s.name}</td><td>{fmtPeople(s.people.estimate)}</td><td>{s.response.label}: {s.response.detail}</td><td>{s.response.horizonDetail}</td></tr>
          ))}
        </tbody>
      </table>
    </Fig>
  );
}

function StaticCoverage() {
  const r = computeCoverageNeeds({ people: 5000, enrollment: "auto", pmpm: 800, years: 2 }).mid;
  return (
    <Fig id="ihc-coverage-calc" anchor="coverage-needs" caption="Coverage needs calculator. Interactive on the live page; choose a state to load its figures.">
      <p>
        Example from the paper: if {fmtPeople(r.enrollees)} of 5,000 people enroll at {fmtDollars(r.monthly)} a month, coverage costs about {fmtMoney(r.annual)} in the
        first year and {fmtMoney(r.total)} over two years, including {fmtPct(IHC.adminShare)} for administration.
      </p>
    </Fig>
  );
}

function StaticPremium() {
  // Same default reading as the live calculator: the Massachusetts curve for one person at 100% of poverty.
  const retention = maRetention(IHC.premiumExample, monthlyIncome(IHC.incomeFplDefault, 1));
  const r = computePremiumScenario(curve.band, { enrollees: 1000, monthly: 800, premium: IHC.premiumExample, retention });
  return (
    <Fig id="ihc-premium-calc" anchor="affordability" caption="Affordability calculator. Interactive on the live page.">
      <p>
        For every 1,000 enrollees at $800 a month with incomes at the poverty line, a ${IHC.premiumExample} premium would cut the state's cost by about {fmtMoney(r.savings)} a year compared
        with free coverage. Enrollees would pay {fmtMoney(r.premiumsCollected)} of that in premiums; the rest is coverage the state stops paying for
        because about {fmtPeople(r.leave)} people drop out.
      </p>
    </Fig>
  );
}

export const ihcEmbedsStatic: Record<string, ComponentType<any>> = {
  "ihc-map": StaticMap,
  "ihc-state-responses": StaticStateResponses,
  "ihc-coverage-calc": StaticCoverage,
  "ihc-premium-calc": StaticPremium,
  "ihc-choices": IhcChoices,
  "ihc-paper-link": IhcPaperLink,
};
