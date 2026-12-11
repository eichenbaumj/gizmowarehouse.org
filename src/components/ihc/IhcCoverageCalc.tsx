// Coverage needs calculator (<ihc-coverage-calc>): what replacement coverage would cost a state, from its own
// numbers. Laid out like the authors' own cost calculator: every input in the gray panel on the left, every result on
// the right (people x share who enroll x monthly cost x 12, grown each later year, plus any administration). Ours
// adds a state picker that loads each state's count and cost, the cost range, and the comparison with the state's
// budget. All math lives in src/config/immigrantCoverage.ts.
import { useMemo } from "react";
import {
  IHC,
  IHC_COLORS as C,
  computeCoverageNeeds,
  fmtDollars,
  fmtMoney,
  fmtMoneyRange,
  fmtPct,
  fmtPeople,
  type YearCost,
  type Years,
} from "@/config/immigrantCoverage";
import { deriveCoverageInputs, useIhcStates } from "@/lib/ihcData";
import { ihcShareUrl, resetIhc, setIhc, useIhc } from "@/lib/ihcState";
import InfoTip from "@/components/InfoTip";
import { CalcGrid, Card, Choices, CopyButton, Disclosure, Eyebrow, Field, NumberBox, Result, Skeleton, Slider, StatePicker, Toggle } from "./IhcChrome";

// The cost benchmark is in 2027 dollars, so year one is 2027.
const FIRST_YEAR = 2027;

const BASIS_NOTE: Record<string, string> = {
  new_adult: "Medicaid expansion adults, MACPAC FY 2023, trended to 2027.",
  other_adult: "Non-expansion state: MACPAC's other-adult group, FY 2023, trended to 2027.",
  kff_expansion: "KFF's CY 2024 spending per expansion adult, trended to 2027, as the authors use for this state.",
  national_fallback: "State figure suppressed; national expansion-adult figure, trended to 2027.",
};

export default function IhcCoverageCalc() {
  const { data: file } = useIhcStates();
  const s = useIhc();

  const { st, inputs, usingStatePeople, usingStateCost } = deriveCoverageInputs(file, s);
  const people = inputs.people;
  const pmpm = inputs.pmpm;
  const r = useMemo(() => computeCoverageNeeds(inputs), [JSON.stringify(inputs)]);
  const other = useMemo(
    () => computeCoverageNeeds({ ...inputs, enrollment: s.enrollment === "auto" ? "reapply" : "auto" }).mid,
    [JSON.stringify(inputs)],
  );

  if (!file) return <Card id="coverage-needs" loading><Skeleton h={560} /></Card>;

  const m = r.mid;
  const adminShare = inputs.adminShare ?? IHC.adminShare;
  const placeName = st ? st.name : "an example state";
  const spendShare = st ? m.annual / (st.stateMedicaidSpendingM * 1e6) : null;
  const budgetShare = st ? m.annual / (st.stateFundsBudgetM * 1e6) : null;
  const gap = Math.abs(m.enrollees - other.enrollees);
  const gapUsd = Math.abs(m.annual - other.annual);
  const months = 12 + s.retroMonths;

  const peopleNote = !usingStatePeople ? (
    <>
      Your number.{" "}
      <button type="button" onClick={() => setIhc({ people: null })} className="font-semibold text-cobalt hover:underline">
        Use {st ? `${st.abbr}'s figure (${fmtPeople(st.people.estimate)})` : "the example (5,000)"}
      </button>
    </>
  ) : !st ? (
    <>The paper's example. Choose a state above to load its figure, or type your state's own count.</>
  ) : st.people.kind === "reported" ? (
    <>
      Reported by {st.name}
      {st.people.low != null ? ` (published figures run ${fmtPeople(st.people.low)} to ${fmtPeople(st.people.high!)})` : ""}. 17A's two models put it at{" "}
      {fmtPeople(Math.min(st.people.models.a, st.people.models.b))} to {fmtPeople(Math.max(st.people.models.a, st.people.models.b))}. Use your own count
      if you have a better one.
    </>
  ) : (
    <>
      17A estimate, the midpoint of two models ({fmtPeople(Math.min(st.people.models.a, st.people.models.b))} to{" "}
      {fmtPeople(Math.max(st.people.models.a, st.people.models.b))}). {st.name} has not published a count; use your own if you have one.
    </>
  );

  // Monthly cost quick picks: the chosen state's benchmark, then the authors' four presets.
  type CostKey = "state" | "low" | "ca" | "median" | "high";
  const costOptions: { value: CostKey; label: string; sub: string; v: number }[] = [
    ...(st ? [{ value: "state" as const, label: fmtDollars(st.pmpm.mid), sub: `${st.abbr} benchmark`, v: st.pmpm.mid }] : []),
    { value: "low", label: fmtDollars(IHC.costLowState), sub: "Lowest state", v: IHC.costLowState },
    { value: "ca", label: fmtDollars(IHC.costCalifornia), sub: "California", v: IHC.costCalifornia },
    { value: "median", label: fmtDollars(IHC.costMedian), sub: "Median", v: IHC.costMedian },
    { value: "high", label: fmtDollars(IHC.costHighState), sub: "Highest state", v: IHC.costHighState },
  ];
  const costPicked: CostKey | null = usingStateCost && st ? "state" : (costOptions.find((o) => o.value !== "state" && Math.round(o.v) === Math.round(pmpm))?.value ?? null);

  const summary = () =>
    `${placeName}: if ${fmtPeople(m.enrollees)} of the ${fmtPeople(people)} people who lost federal Medicaid enroll ` +
    `(${s.enrollPct != null ? `${fmtPct(m.takeup)} enrolling` : s.enrollment === "auto" ? "moved over automatically" : "asked to reapply"}), state-funded coverage at about ` +
    `${fmtDollars(m.monthly)} a month each would cost about ${fmtMoney(m.annual)} in the first year ` +
    `(${fmtMoneyRange(r.low.annual, r.high.annual)})` +
    (s.years > 1 ? ` and ${fmtMoney(m.total)} over ${s.years} years at ${s.growthPct}% yearly cost growth` : "") +
    (adminShare > 0 ? `, including ${fmtPct(adminShare)} for administration. ` : `, for coverage alone, before administration. `) +
    `Estimate from the 17A coverage needs calculator (draft figures): ${ihcShareUrl("coverage-needs")}`;

  const changed =
    s.people != null || s.enrollPct != null || s.pmpm != null || s.adminPct != null || s.ratePct !== 100 || s.lowerCost || s.retroMonths || s.leavePct || s.enrollment !== "auto" || s.years !== 2 || s.growthPct !== 5;

  const inputsPanel = (
    <>
      <Field label="People who lost federal Medicaid" note={peopleNote}>
        <NumberBox label="People who lost federal Medicaid" value={Math.round(people)} step={100} unit="people" onChange={(v) => setIhc({ people: v })} />
      </Field>

      <Field
        label="How people get coverage"
        note={
          s.enrollPct != null ? (
            <>Automatic enrollment keeps this close to 100%. In New Jersey, 44% of people sent a records-review letter did not respond.</>
          ) : s.enrollment === "auto" ? (
            <>Asking people to reapply would cover about {fmtPeople(gap)} fewer people and spend {fmtMoney(gapUsd)} less in the first year. In New Jersey, 44% of people sent a records-review letter did not respond.</>
          ) : (
            <>Moving people over automatically would cover about {fmtPeople(gap)} more people for {fmtMoney(gapUsd)} more in the first year.</>
          )
        }
      >
        <Choices
          label="How people get coverage"
          value={s.enrollPct == null ? s.enrollment : null}
          onChange={(v) => setIhc({ enrollment: v, enrollPct: null })}
          options={[
            { value: "auto", label: "Moved automatically", sub: IHC.takeupAuto >= 0.99 ? "close to 100% enroll" : `about ${fmtPct(IHC.takeupAuto)} enroll` },
            { value: "reapply", label: "Must reapply", sub: `about ${fmtPct(IHC.takeupReapply)} enroll` },
          ]}
        />
      </Field>

      <Field label="Share who enroll" note={s.enrollPct == null ? "Set by the choice above, or type your own." : "Your number. Pick a choice above to go back to its default."}>
        <NumberBox label="Share who enroll" value={Math.round(m.takeup * 1000) / 10} step={1} max={100} unit="%" onChange={(v) => setIhc({ enrollPct: v })} />
      </Field>

      <Field label="Monthly cost per enrollee (2027)" note={<>{st && usingStateCost ? BASIS_NOTE[st.pmpm.basis] : "Medicaid expansion adult benchmark. Replace it with your state's own per-member cost."}</>}>
        <Choices<CostKey>
          label="Monthly cost quick picks"
          value={costPicked}
          onChange={(k) => setIhc({ pmpm: k === "state" ? null : costOptions.find((o) => o.value === k)!.v })}
          options={costOptions.map(({ value, label, sub }) => ({ value, label, sub }))}
        />
        <div className="mt-2">
          <NumberBox label="Monthly cost per enrollee" value={Math.round(pmpm)} step={5} prefix="$" unit="/mo" onChange={(v) => setIhc({ pmpm: v })} />
        </div>
      </Field>

      <Field label="Years of funding" note="The paper recommends at least two years, since a federal reversal before 2029 is unlikely.">
        <Choices<Years> label="Years of funding" value={s.years} onChange={(v) => setIhc({ years: v })} options={([1, 2, 3, 4, 5] as Years[]).map((y) => ({ value: y, label: `${y}` }))} />
      </Field>

      <Field label="Yearly cost growth">
        <Choices<number>
          label="Yearly cost growth"
          value={s.growthPct}
          onChange={(v) => setIhc({ growthPct: v })}
          options={[
            { value: 4.4, label: "4.4%", sub: "Low case" },
            { value: 5, label: "5.0%", sub: "Base case" },
            { value: 6.7, label: "6.7%", sub: "High case" },
          ]}
        />
      </Field>

      <Field label="Administration and outreach" note="Not estimated in the paper; the authors suggest 3% to 4%. Replace it with your state's figure for eligibility systems, notices, a helpline and navigation help.">
        <NumberBox label="Administration and outreach" value={Math.round(adminShare * 1000) / 10} step={1} max={50} unit="% of coverage cost" onChange={(v) => setIhc({ adminPct: v })} />
      </Field>
    </>
  );

  const resultsPanel = (
    <div className="space-y-6">
      <Result
        big
        label={s.years === 1 ? "Total cost for one year" : `Total cost over ${s.years} years`}
        value={fmtMoney(m.total)}
        note={
          <>
            {fmtPeople(m.enrollees)} enrollees in {placeName}. Range {fmtMoneyRange(r.low.total, r.high.total)}
            <InfoTip label="What the range includes" align="center">
              Cost growth of 4.4% to 6.7% a year and, where 17A published one, the state's range of people affected. It does not include
              uncertainty about how many people enroll; that is the choice on the left.
            </InfoTip>
            .{" "}
            {adminShare > 0 ? <>Includes {fmtPct(adminShare)} for administration.</> : <>Coverage only; add administration if you have an estimate.</>}
          </>
        }
      />
      <div className="grid gap-6 sm:grid-cols-2">
        <Result
          label="First-year cost"
          value={fmtMoney(m.annual)}
          note={
            <>
              {fmtDollars(m.monthly)} a month × {months} months × {fmtPeople(m.enrollees)} people{adminShare > 0 ? `, plus ${fmtPct(adminShare)}` : ""}.
            </>
          }
        />
        <Result label="Per 1,000 enrollees, first year" value={fmtMoney(m.per1000)} accent={C.money} note="A quick yardstick for comparing states." />
      </div>
      {spendShare != null && budgetShare != null ? (
        <p className="font-sans text-[13px] leading-snug text-charcoal">
          The first year is <b>{shareText(spendShare)}</b> of what {st!.name} spends of its own money on Medicaid and <b>{shareText(budgetShare)}</b> of
          everything it spends from state funds (${Math.round(st!.stateFundsBudgetM / 1000).toLocaleString("en-US")} billion in fiscal 2024).
        </p>
      ) : (
        <p className="font-sans text-[13px] leading-snug text-steel">Choose a state to load its count and cost, and to compare the cost with its budget.</p>
      )}
      <YearTable rows={m.years} />
      <div className="flex flex-wrap items-center gap-2">
        <CopyButton label="Copy summary" text={summary} />
        <CopyButton label="Copy link to these settings" text={() => ihcShareUrl("coverage-needs")} done="Link copied" />
      </div>
    </div>
  );

  return (
    <Card id="coverage-needs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Eyebrow anchor="coverage-needs">Coverage needs calculator</Eyebrow>
        <div className="flex items-center gap-2">
          <StatePicker file={file} />
          {changed && (
            <button type="button" onClick={() => resetIhc(["state", "premium", "edge", "adverse", "collect", "incomeFpl", "hhSize"])} className="font-sans text-[12px] text-steel underline-offset-2 hover:text-cobalt hover:underline">
              Reset
            </button>
          )}
        </div>
      </div>

      <CalcGrid inputs={inputsPanel} results={resultsPanel} />

      <Disclosure title="More assumptions">
        <div className="grid gap-5 sm:grid-cols-2">
          <Slider
            label="Provider payment rates"
            value={s.ratePct}
            min={100}
            max={130}
            step={5}
            onChange={(v) => setIhc({ ratePct: v })}
            fmt={(v) => `${v}% of Medicaid`}
            note="The paper advises not paying below Medicaid rates; higher rates can help where networks are thin."
          />
          <Slider
            label="People regaining federal coverage each year"
            value={s.leavePct}
            min={0}
            max={40}
            step={5}
            onChange={(v) => setIhc({ leavePct: v })}
            fmt={(v) => `${v}%`}
            note="Green cards restore federal Medicaid, but completed refugee and asylee green cards fell 85% to 90% in the first three quarters of FY2026, with 275,737 applications pending (KFF, October 2026). Default 0%."
          />
          <Slider
            label="Retroactive months of coverage"
            value={s.retroMonths}
            min={0}
            max={IHC.retroMonthsMax}
            step={1}
            onChange={(v) => setIhc({ retroMonths: v })}
            fmt={(v) => (v === 0 ? "none" : `${v} months`)}
            note="Covering the gap back to October 1, 2026 protects people from medical debt."
          />
          <Toggle
            label="This group may cost less than the average expansion adult"
            checked={s.lowerCost}
            onChange={(v) => setIhc({ lowerCost: v })}
            note={`California's estimate runs about ${fmtPct(1 - IHC.lowerCostFactor)} below its benchmark; a younger, healthier group is one plausible reason.`}
          />
        </div>
      </Disclosure>

      <Disclosure title="How this is calculated">
        <div className="space-y-2 font-sans text-[12.5px] leading-relaxed text-charcoal/85">
          <p className="rounded-lg bg-vellum px-3 py-2 font-mono text-[12px] text-charcoal">
            {fmtPeople(people)} × {fmtPct(m.takeup)} × {fmtDollars(m.monthly)} × {months}
            {adminShare > 0 && <> × (1 + {fmtPct(adminShare)})</>} = {fmtMoney(m.annual)}
          </p>
          <p>
            Expected enrollees are the people who lost federal Medicaid times the share who enroll. The first year is enrollees times the monthly cost
            times 12; each later year grows the monthly cost by the yearly rate you pick (the range runs from 4.4% to 6.7%) and, if you set one, shrinks
            enrollment by the share regaining federal coverage. Administration is added as a share of coverage cost. Monthly cost starts from MACPAC's
            FY 2023 Medicaid spending per expansion adult in each state, trended to 2027, which reproduces the paper's national $800 and its $490 to
            $1,340 spread.
          </p>
        </div>
      </Disclosure>
    </Card>
  );
}

/** Shares of a budget: never "0.0%"; two decimals under 1%. */
function shareText(v: number): string {
  if (v < 0.0001) return "less than 0.01%";
  return fmtPct(v, v < 0.01 ? 2 : 1);
}

/** Year-by-year figures as a table, with a tab-separated copy that pastes straight into a spreadsheet or memo. */
function YearTable({ rows }: { rows: YearCost[] }) {
  const coverage = (y: YearCost) => y.benefit + y.retro;
  const anyAdmin = rows.some((y) => y.admin > 0);
  const sum = (f: (y: YearCost) => number) => rows.reduce((a, y) => a + f(y), 0);
  const tsv = () =>
    [
      ["Year", "Enrollees", "Per month", "Coverage", "Administration", "Total"].join("\t"),
      ...rows.map((y) => [FIRST_YEAR + y.year - 1, Math.round(y.enrollees), Math.round(y.monthly), Math.round(coverage(y)), Math.round(y.admin), Math.round(y.total)].join("\t")),
      ["Total", "", "", Math.round(sum(coverage)), Math.round(sum((y) => y.admin)), Math.round(sum((y) => y.total))].join("\t"),
    ].join("\n");
  // Columns that carry nothing are hidden on screen (the copied table keeps them all).
  const showEnrollees = rows.some((y) => Math.round(y.enrollees) !== Math.round(rows[0].enrollees));
  const th = "whitespace-nowrap px-2 py-2 text-right font-semibold first:text-left";
  const td = "whitespace-nowrap px-2 py-1.5 text-right tabular-nums first:text-left";
  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-sans text-[12px] font-semibold text-charcoal">Year by year</div>
        <CopyButton label="Copy table" text={tsv} done="Table copied" />
      </div>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full border-collapse font-sans text-[13px] text-charcoal">
          <thead>
            <tr className="text-white" style={{ background: C.cobalt }}>
              <th className={th}>Year</th>
              {showEnrollees && <th className={th}>Enrollees</th>}
              <th className={th}>Per month</th>
              <th className={th}>Coverage</th>
              {anyAdmin && <th className={th}>Admin</th>}
              <th className={th}>Total</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((y) => (
              <tr key={y.year} className="border-b border-slate-200">
                <td className={td}>
                  {FIRST_YEAR + y.year - 1}
                </td>
                {showEnrollees && <td className={td}>{fmtPeople(y.enrollees)}</td>}
                <td className={td}>{fmtDollars(y.monthly)}</td>
                <td className={td}>{fmtMoney(coverage(y))}</td>
                {anyAdmin && <td className={td + " text-steel"}>{fmtMoney(y.admin)}</td>}
                <td className={td + " font-semibold"}>{fmtMoney(y.total)}</td>
              </tr>
            ))}
            {rows.length > 1 && (
              <tr className="border-t-2 font-bold text-cobalt" style={{ borderColor: C.cobalt }}>
                <td className={td}>Total</td>
                {showEnrollees && <td className={td} />}
                <td className={td} />
                <td className={td}>{fmtMoney(sum(coverage))}</td>
                {anyAdmin && <td className={td}>{fmtMoney(sum((y) => y.admin))}</td>}
                <td className={td}>{fmtMoney(sum((y) => y.total))}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

