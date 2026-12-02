// <cb-calc>: what the deal means for one rider. Inputs left (Reduced Fare eligibility, rides a year, ride length,
// e-bike share, Manhattan crossings), results right: the cheapest plan today and from January 19, the yearly
// difference, and cost per ride against the subway. Reduced Fare runs through SNAP, NYCHA, or a participating credit
// union, so one checkbox stands in for an income question (Joe, 2026-12-01: cut income and household size).
// Ride lengths follow the real spread of 2025 member e-bike rides rescaled to the rider's average (durations.json),
// so a 12-minute average still includes some 25-minute rides. All math in computeRider() (src/config/citiBikeCap.ts).
import { useMemo } from "react";
import { CB, CB_COLORS as C, breakEven, computeRider, fmtDollars, fmtMoney, fmtPct, type Plan } from "@/config/citiBikeCap";
import { useCbDurations } from "@/lib/cbData";
import { cbShareUrl, resetCb, setCb, useCb } from "@/lib/cbState";
import { Card, CalcGrid, Choices, CopyButton, Disclosure, Eyebrow, Field, NumberBox, Result, Skeleton, Slider, Toggle } from "./CbChrome";

const PLAN: Record<Plan, string> = { member: "Annual member", reducedFare: "Reduced Fare", payPerRide: "Pay per ride" };
const RIDE_BANDS = [
  { value: "few", label: "0–10", sub: "a year", set: 6 },
  { value: "some", label: "10–100", sub: "a year", set: 50 },
  { value: "lots", label: "100+", sub: "a year", set: 250 },
] as const;

export default function CbCalc() {
  const s = useCb();
  const { data } = useCbDurations();
  const ratios = data?.ratios ?? [];
  const r = useMemo(
    () =>
      computeRider(
        {
          reducedFareEligible: s.snapOrNycha,
          ridesPerYear: s.rides,
          avgMinutes: s.avgMinutes,
          ebikeShare: s.ebikePct / 100,
          crossesManhattan: s.crosses,
          sameLength: s.sameLength,
        },
        ratios,
      ),
    [s, ratios],
  );
  if (!data) return <Card id="calculator"><Skeleton h={520} /></Card>;

  const band = s.rides <= 10 ? "few" : s.rides < 100 ? "some" : "lots";
  const typical = Math.round(data.meanMinutes);
  const saved = r.savings > 0.5;
  const lost = r.savings < -0.5; // short-ride members: the cap rarely applies and the free minutes go away
  const sameAnyway = !saved && !lost && s.rides > 0;
  // Every savings figure is net of the 60 free e-bike minutes members give up; say so wherever it applies.
  const freeMinutes = r.bonusLost >= 0.5 ? fmtDollars(r.bonusLost) : null;

  const inputs = (
    <>
      <Toggle
        label="I get SNAP, live in NYCHA housing, or bank with a participating credit union"
        checked={s.snapOrNycha}
        onChange={(v) => setCb({ snapOrNycha: v })}
        note="Any of these qualifies you for Reduced Fare: $5 a month and 14 cents a minute on e-bikes."
      />
      <Field label="Citi Bike rides a year" note={`Members averaged about ${Math.round(data.totals.ridesPerMember / 10) * 10} rides each in 2025.`}>
        <Choices label="Rides a year" value={band} onChange={(v) => setCb({ rides: RIDE_BANDS.find((b) => b.value === v)!.set })} options={RIDE_BANDS.map((b) => ({ value: b.value, label: b.label, sub: b.sub }))} />
        <div className="mt-2">
          <NumberBox label="Exact rides a year" value={s.rides} onChange={(v) => setCb({ rides: Math.round(v) })} unit="rides" step={5} max={3000} />
        </div>
      </Field>
      <Slider
        label="Average ride length"
        value={s.avgMinutes}
        min={3}
        max={60}
        step={1}
        onChange={(v) => setCb({ avgMinutes: v })}
        fmt={(v) => `${v} min`}
        ticks={[
          { at: typical, label: `typical ${typical}` },
          { at: 30, label: "30" },
          { at: 45, label: "45" },
        ]}
      />
      <Slider label="Share of rides on an e-bike" value={s.ebikePct} min={0} max={100} step={5} onChange={(v) => setCb({ ebikePct: v })} fmt={(v) => `${v}%`} ticks={[{ at: 70, label: "typical 70%" }]} />
      <Toggle label="Most of my rides go into or out of Manhattan" checked={s.crosses} onChange={(v) => setCb({ crosses: v })} note="Those rides already have a $5.40 cap today." />
      <Toggle label="My rides are all about the same length" checked={s.sameLength} onChange={(v) => setCb({ sameLength: v })} note="Off by default: real riders mix short and long rides." />
    </>
  );

  const saveNote =
    s.rides === 0
      ? "Nothing changes for people who don't ride."
      : r.bestNow.plan === "reducedFare"
        ? `Reduced Fare e-bike rides cost 14 cents a minute, so the $3.65 cap only matters past 26 minutes.`
        : lost
          ? `Your e-bike rides are short enough that the $3.65 cap rarely applies, and members lose their 60 free e-bike minutes, worth ${freeMinutes ?? fmtDollars(-r.savings)} to you.`
          : sameAnyway
            ? r.bestDeal.plan === "payPerRide"
              ? "Pay-per-ride prices don't change, and at your number of rides a membership still doesn't pay off."
              : freeMinutes
                ? `What the cap saves on your longer rides about cancels out the 60 free e-bike minutes members lose, worth ${freeMinutes} to you.`
                : "Your e-bike rides are short enough that the $3.65 cap rarely applies."
            : `${r.bestNow.plan === r.bestDeal.plan ? `${PLAN[r.bestDeal.plan]} is your cheapest plan either way.` : `${PLAN[r.bestNow.plan]} today, ${PLAN[r.bestDeal.plan].toLowerCase()} from January 19.`} ${fmtPct(r.ebikeRidesCapped)} of your e-bike rides hit the cap.${freeMinutes ? ` That's after the ${freeMinutes} in free e-bike minutes members lose.` : ""}`;

  const results = (
    <div className="space-y-5">
      <Result
        big
        label={s.rides === 0 ? "With no rides" : lost ? "What you lose in a year from January 19" : "What you save in a year from January 19"}
        value={saved ? fmtDollars(r.savings) : lost ? `−${fmtDollars(-r.savings)}` : "$0"}
        note={saveNote}
      />
      {s.rides > 0 && (
        <div className="rounded-xl bg-vellum p-4">
          <div className="font-sans text-[13px] text-charcoal">Your Citi Bike year from January 19, all in</div>
          <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <span className="font-serif text-[36px] font-bold leading-none tabular-nums text-cobalt">{fmtDollars(r.bestDeal.total)}</span>
            <span className="font-sans text-[15px] font-semibold text-cobalt">about {fmtDollars(r.bestDeal.total / 12)} a month</span>
          </div>
          <div className="mt-2 font-sans text-[12.5px] leading-snug text-charcoal">
            {PLAN[r.bestDeal.plan]}:{" "}
            {r.bestDeal.fee > 0
              ? `${fmtDollars(r.bestDeal.fee)} membership plus ${fmtDollars(r.bestDeal.total - r.bestDeal.fee)} in ride fees`
              : `${fmtDollars(r.bestDeal.total)} in ride fees`}{" "}
            for {s.rides.toLocaleString("en-US")} rides, a bike and a place to dock it each time. The same riding costs {fmtDollars(r.bestNow.total)} today.
          </div>
        </div>
      )}
      {s.rides > 0 && (
        <div className="grid grid-cols-2 gap-4">
          <Result label="Per ride, from January 19" value={fmtMoney(r.perRideDeal)} note={`Subway or bus: ${fmtMoney(CB.subwayFare)}.`} accent={C.carolina} />
          <Result
            label="E-bike rides that hit the cap"
            value={r.bestDeal.plan === "payPerRide" ? "None" : fmtPct(r.ebikeRidesCapped)}
            note={r.bestDeal.plan === "payPerRide" ? "The cap is for members only." : "Of your e-bike rides, on your cheapest plan."}
            accent={C.carolina}
          />
        </div>
      )}
      <PlanTable r={r} />
      <div className="flex flex-wrap gap-2">
        <CopyButton label="Copy link to these settings" text={() => cbShareUrl("calculator")} />
        <button type="button" onClick={resetCb} className="rounded-full px-3 py-1 font-sans text-[12px] font-semibold text-steel hover:text-cobalt">
          Reset
        </button>
      </div>
    </div>
  );

  return (
    <Card id="calculator">
      <Eyebrow>Your rides</Eyebrow>
      <div className="mt-2 font-serif text-[22px] font-bold leading-tight text-cobalt sm:text-[26px]">Put in how you ride, and see which plan is cheapest before and after January 19.</div>
      <CalcGrid inputs={inputs} results={results} />
      <Disclosure title="How this is calculated">
        <div className="space-y-2 font-sans text-[12.5px] leading-snug text-charcoal">
          <p>
            Prices are Citi Bike's posted fees before sales tax: today's (the {fmtMoney(CB.memberEbike2026)} member e-bike rate, the ${CB.annualFee2026} membership, $4.99
            pay-per-ride unlocks at {fmtMoney(CB.casualPerMin2026)} a minute) and the deal's, which freezes those and caps member e-bike rides at {fmtMoney(CB.dealCap)} up to 45
            minutes. For each plan the calculator adds the membership fee to a year of rides and picks the cheapest. Today's member total subtracts the 60 free e-bike minutes the
            deal takes away. Day passes and Lyft Pink are left out.
          </p>
          <p>
            Your rides take the shape of all 2025 member e-bike rides, stretched or shrunk to your average, and each partial minute is assumed to bill as a full one (Citi Bike doesn't publish the rule). The cap starts to
            matter at {breakEven("member").toFixed(1)} minutes for annual members and {breakEven("reducedFare").toFixed(1)} for Reduced Fare. Reduced Fare is open to SNAP
            recipients, NYCHA residents, and low-income members of three participating community development credit unions. It has no income test of its own.
          </p>
        </div>
      </Disclosure>
    </Card>
  );
}

function PlanTable({ r }: { r: ReturnType<typeof computeRider> }) {
  return (
    <table className="w-full font-sans text-[12.5px]">
      <thead>
        <tr className="text-left text-steel">
          <th className="py-1 font-semibold">Plan, for a year</th>
          <th className="py-1 text-right font-semibold">Today</th>
          <th className="py-1 text-right font-semibold">From Jan 19</th>
        </tr>
      </thead>
      <tbody>
        {r.now.map((p, i) => {
          const d = r.deal[i];
          const best = d.plan === r.bestDeal.plan;
          return (
            <tr key={p.plan} className={"border-t border-slate-100 " + (best ? "font-semibold text-cobalt" : "text-charcoal")}>
              <td className="py-1.5">{PLAN[p.plan]}</td>
              <td className="py-1.5 text-right tabular-nums">{fmtDollars(p.total)}</td>
              <td className="py-1.5 text-right tabular-nums">{fmtDollars(d.total)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
