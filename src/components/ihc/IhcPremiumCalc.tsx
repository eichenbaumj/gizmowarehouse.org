// Affordability calculator (<ihc-premium-calc>): what a monthly premium does to enrollment and state cost. Laid out
// like the authors' own charge calculator: the charge and the enrollee's income in the gray panel on the left, the
// results on the right, the curve below. The line is the Massachusetts curve their calculator uses, read at the income
// the reader picks; the shaded band is the paper's Figure 5 range across studies, and the dots are the other studies'
// own findings. Ours adds what the premium does to the state's cost, from the coverage needs calculator's scenario.
import { useEffect, useMemo, useRef, useState } from "react";
import {
  IHC,
  IHC_COLORS as C,
  MA_LAST_SHARE,
  POVERTY_2026,
  computeCoverageNeeds,
  computePremiumScenario,
  fmtDollars,
  fmtMoney,
  fmtPct,
  fmtPeople,
  maMaxCharge,
  maRetention,
  monthlyIncome,
  povertyRegionFor,
  retentionAt,
  type BandPoint,
  type StudyPoint,
} from "@/config/immigrantCoverage";
import { deriveCoverageInputs, useIhcCurve, useIhcStates } from "@/lib/ihcData";
import { ihcShareUrl, setIhc, useIhc, type PremiumEdge } from "@/lib/ihcState";
import { CalcGrid, Card, Choices, CopyButton, Disclosure, Eyebrow, Field, NumberBox, Result, Skeleton, Slider, StatePicker, Toggle } from "./IhcChrome";

/** The three readings of "share still enrolled" at a premium. The curve is the Massachusetts study at the chosen
 * income. "Fewest" and "most" leave are the outer edges of everything the research shows: the paper's band and the
 * curve together, since at some incomes the curve runs outside the band. */
function readings(band: BandPoint[], premium: number, income: number) {
  const curve = maRetention(premium, income);
  const top = retentionAt(band, premium, "high");
  const bottom = retentionAt(band, premium, "low");
  return { curve, fewest: Math.max(top, curve), most: Math.min(bottom, curve), top, bottom };
}

const DROP_TARGETS = [5, 10, 20, 25];

/** True below Tailwind's sm breakpoint (640px), kept current as the window resizes. */
function useNarrow(): boolean {
  const q = "(max-width: 639px)";
  const [narrow, setNarrow] = useState(() => typeof window !== "undefined" && window.matchMedia(q).matches);
  useEffect(() => {
    const mq = window.matchMedia(q);
    const on = () => setNarrow(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return narrow;
}

/** Dollars and cents, for the cap: $66.50. */
const fmtCents = (v: number) => `$${v.toFixed(2)}`;

export default function IhcPremiumCalc() {
  const { data: file } = useIhcStates();
  const { data: curve } = useIhcCurve();
  const s = useIhc();

  const [dropTarget, setDropTarget] = useState(10);
  const { st, inputs } = deriveCoverageInputs(file, s);
  const cov = useMemo(() => computeCoverageNeeds(inputs).mid, [JSON.stringify(inputs)]);
  if (!file || !curve) return <Card id="affordability" loading><Skeleton h={560} /></Card>;

  const region = povertyRegionFor(s.state);
  const income = monthlyIncome(s.incomeFpl, s.hhSize, region);
  const rd = readings(curve.band, s.premium, income);
  const pick = (e: PremiumEdge) => (e === "high" ? rd.fewest : e === "low" ? rd.most : rd.curve);
  const args = {
    enrollees: cov.enrollees,
    monthly: cov.monthly,
    premium: s.premium,
    leaverCostRatio: s.adverse ? IHC.leaverCostRatioAdverse : IHC.leaverCostRatioDefault,
    collectionCostPerMember: s.collect,
  };
  const r = computePremiumScenario(curve.band, { ...args, retention: pick(s.edge) });
  const fewer = computePremiumScenario(curve.band, { ...args, retention: rd.fewest });
  const more = computePremiumScenario(curve.band, { ...args, retention: rd.most });
  const place = st ? st.name : "the example state";
  const lowConf = s.premium > IHC.premiumLowConfidenceAbove || (income > 0 && s.premium / income > MA_LAST_SHARE);
  const dropPct = Math.round((1 - r.retention) * 100);
  const cap = IHC.medicaidCapShare * income;
  const overCap = s.premium > cap;
  const shareOfIncome = income > 0 ? s.premium / income : 0;
  const hh = s.hhSize === 1 ? "one person" : `a household of ${s.hhSize}`;
  const incomeText = `${s.incomeFpl}% of poverty (${fmtDollars(income)} a month for ${hh})`;
  const curvePos = rd.curve > rd.top + 0.005 ? "above" : rd.curve < rd.bottom - 0.005 ? "below" : null;
  const edgeName = s.edge === "curve" ? "the Massachusetts curve" : s.edge === "high" ? "the research's most hopeful reading" : "the research's least hopeful reading";

  const summary = () =>
    s.premium === 0
      ? `${place}: with no premium, all ${fmtPeople(cov.enrollees)} enrollees stay covered. 17A affordability calculator (draft figures): ${ihcShareUrl("affordability")}`
      : `${place}: for enrollees at ${incomeText}, a $${s.premium} monthly charge is ${fmtPct(shareOfIncome, 1)} of income ` +
        `(${overCap ? "above" : "within"} Medicaid's 5% cap of ${fmtCents(cap)}). On ${edgeName}, about ${dropPct} of every 100 enrollees would drop out ` +
        `(${Math.round((1 - rd.fewest) * 100)} to ${Math.round((1 - rd.most) * 100)} across the research). Compared with free coverage, the state's cost falls about ${fmtMoney(r.savings)} a year: ` +
        `${fmtMoney(r.premiumsCollected)} paid by enrollees and ${fmtMoney(r.costAvoided)} no longer spent on about ${fmtPeople(r.leave)} people who drop out. ` +
        `17A affordability calculator (draft figures): ${ihcShareUrl("affordability")}`;

  const inputsPanel = (
    <>
      <Field label="Monthly charge (premium plus copays)" note={<>The paper's example is ${IHC.premiumExample}. You can also drag along the chart below.</>}>
        <NumberBox label="Monthly charge" value={s.premium} step={1} max={IHC.premiumMax} prefix="$" unit="/mo" onChange={(v) => setIhc({ premium: Math.round(v) })} />
        <input
          type="range"
          min={0}
          max={IHC.premiumMax}
          step={1}
          value={s.premium}
          onChange={(e) => setIhc({ premium: Number(e.target.value) })}
          aria-label="Monthly charge"
          className="mt-2 w-full accent-cobalt"
        />
      </Field>
      <Field label="Enrollee income" note={<>{fmtDollars(income)} a month for {hh}, on the 2026 poverty guideline for {POVERTY_2026[region].label}. Medicaid expansion covers adults up to 138% of poverty.</>}>
        <NumberBox label="Enrollee income, percent of poverty" value={s.incomeFpl} step={5} min={25} max={300} unit="% of poverty" onChange={(v) => setIhc({ incomeFpl: Math.max(25, v) })} />
      </Field>
      <Field label="Household size">
        <Choices<number> label="Household size" value={s.hhSize} onChange={(v) => setIhc({ hhSize: v })} options={[1, 2, 3, 4, 5, 6].map((n) => ({ value: n, label: `${n}` }))} />
      </Field>
    </>
  );

  const resultsPanel = (
    <div className="space-y-6">
      <div className="grid gap-6 sm:grid-cols-2">
        <Result
          label="Estimated drop in enrollment"
          value={`${dropPct}%`}
          note={
            s.premium === 0 ? (
              <>Everyone who would enroll for free stays covered.</>
            ) : (
              <>
                About {dropPct} of every 100 people who would enroll for free would not at this charge ({Math.round((1 - rd.fewest) * 100)} to{" "}
                {Math.round((1 - rd.most) * 100)} across the research).
              </>
            )
          }
        />
        <Result
          label="Federal Medicaid 5% cap"
          value={<span className="text-[24px]">{s.premium === 0 ? "No charge" : overCap ? "Above the cap" : "Within the cap"}</span>}
          valueColor={overCap ? C.left : C.cobalt}
          accent={C.money}
          note={
            <>
              {s.premium > 0 && <>The charge is {fmtPct(shareOfIncome, 1)} of income. </>}The cap allows {fmtCents(cap)} a month here.
              {s.incomeFpl <= IHC.medicaidNoPremiumFpl && <> At or below 150% of poverty, Medicaid cannot charge premiums at all.</>} A state-funded
              program is not bound by either rule.
            </>
          }
        />
      </div>
      <Result
        label={`Change in ${place}'s cost, compared with free coverage`}
        value={s.premium === 0 ? "$0" : `−${fmtMoney(r.savings)}`}
        note={
          s.premium === 0 ? (
            <>For {fmtPeople(cov.enrollees)} enrollees at {fmtDollars(cov.monthly)} a month, from the coverage needs calculator.</>
          ) : (
            <>
              A year, for {fmtPeople(cov.enrollees)} enrollees. Enrollees pay {fmtMoney(r.premiumsCollected)}; the other{" "}
              <b className="text-charcoal">{fmtMoney(r.costAvoided)} is coverage no longer paid for the {fmtPeople(r.leave)} people who drop out</b>.
              {r.collectionCost > 0 && <> Net of {fmtMoney(r.collectionCost)} to collect premiums.</>}
            </>
          )
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <CopyButton label="Copy summary" text={summary} />
        <CopyButton label="Copy link to these settings" text={() => ihcShareUrl("affordability")} done="Link copied" />
      </div>
    </div>
  );

  return (
    <Card id="affordability">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Eyebrow anchor="affordability">Affordability calculator</Eyebrow>
        <StatePicker file={file} />
      </div>

      <CalcGrid inputs={inputsPanel} results={resultsPanel} />

      <div className="mt-8">
        <div className="font-sans text-[13px] font-semibold text-charcoal">How many stay enrolled, by monthly charge</div>
        <CurveChart band={curve.band} studies={curve.studies} premium={s.premium} edge={s.edge} income={income} onPremium={(p) => setIhc({ premium: p })} />
        {((curvePos && s.premium > 0) || lowConf) && (
          <p className="mt-1 font-sans text-[12px] leading-snug text-steel">
            {curvePos && s.premium > 0 && (
              <>
                At this income the Massachusetts curve runs {curvePos} the range across studies: {curvePos === "above" ? "fewer" : "more"} people leave
                than the other research suggests.{" "}
              </>
            )}
            {lowConf && <>The research is thin at this charge; treat it as a rough guide.</>}
          </p>
        )}
      </div>

      <Disclosure title="More assumptions">
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="How many people a charge pushes out">
            <Choices<PremiumEdge>
              label="How many people a charge pushes out"
              value={s.edge}
              onChange={(v) => setIhc({ edge: v })}
              options={[
                { value: "high", label: "Fewest", sub: "edge of the research" },
                { value: "curve", label: "Massachusetts", sub: "the authors' curve" },
                { value: "low", label: "Most", sub: "edge of the research" },
              ]}
            />
          </Field>
          <div className="font-sans text-[12.5px] leading-snug text-charcoal">
            <div className="mb-1.5 text-[13px] font-semibold">Largest charge for a given drop</div>
            To keep the drop in enrollment under{" "}
            <select
              value={dropTarget}
              onChange={(e) => setDropTarget(Number(e.target.value))}
              aria-label="Largest acceptable drop in enrollment"
              className="rounded-md border border-slate-300 bg-white px-1 py-0.5 font-semibold text-cobalt focus:border-cobalt focus:outline-none"
            >
              {DROP_TARGETS.map((t) => (
                <option key={t} value={t}>
                  {t}%
                </option>
              ))}
            </select>
            , the Massachusetts curve says a monthly charge can be no more than <b>{fmtDollars(maMaxCharge(dropTarget / 100, income))}</b> at this income.
          </div>
          <Slider
            label="Cost of collecting premiums"
            value={s.collect}
            min={0}
            max={10}
            step={1}
            onChange={(v) => setIhc({ collect: v })}
            fmt={(v) => (v === 0 ? "not counted" : `$${v} per payer a month`)}
            note="Billing, notices and terminations. No study we found puts a dollar figure on this, so it starts at zero; set your own."
          />
          <Toggle
            label="People who leave are healthier than average"
            checked={s.adverse}
            onChange={(v) => setIhc({ adverse: v })}
            note="In Massachusetts, Finkelstein, Hendren and Shepard (2019) found the people a premium pushes out cost about 43% less than the average enrollee ($208 against $364 a month near a $36 premium), so the savings are smaller than they look."
          />
        </div>
      </Disclosure>

      <Disclosure title="Where the curve comes from">
        <div className="space-y-2 font-sans text-[12.5px] leading-relaxed text-charcoal/85">
          <p>
            The line is the Massachusetts study the authors' charge calculator uses (Finkelstein, Hendren and Shepard 2019). Among adults at 150% of
            poverty in 2011, 94% enrolled when the cheapest plan was free, 70% at $39 a month, 50% at $77 and 36% at $116. Those prices were 2.9%, 5.7%
            and 8.5% of income, so the line reads any charge as a share of the income you pick, and shows how many stay compared with a free plan. Past
            8.5% of income the last segment is extended and drawn dashed.
          </p>
          <p>
            The shaded band is the paper's range across three studies, in dollars, and the dots are the other two studies' own findings. Between the
            paper's points the band is drawn with straight lines. The research covers people near or above the poverty line; people with less income
            may respond more.
          </p>
          <ul className="list-disc space-y-1 pl-5">
            {curve.studies.map((x) => (
              <li key={x.label}>{x.label}</li>
            ))}
          </ul>
          <p>
            Medicaid's own limits (42 CFR 447.55 and 447.56) cap premiums and cost sharing at 5% of family income and bar premiums at or below 150% of
            poverty. Incomes use the 2026 federal poverty guidelines.
          </p>
          <p>
            The drop in state cost, compared with free coverage, is the premiums enrollees pay, plus the cost of covering the people who drop out, minus
            any cost of collecting premiums. Enrollees and cost per person come from the coverage needs calculator above.
          </p>
        </div>
      </Disclosure>
    </Card>
  );
}

function CurveChart({ band, studies, premium, edge, income, onPremium }: { band: BandPoint[]; studies: StudyPoint[]; premium: number; edge: PremiumEdge; income: number; onPremium: (p: number) => void }) {
  // Full card width on desktop; a narrower drawing on phones so its labels stay readable.
  const narrow = useNarrow();
  const W = narrow ? 420 : 680;
  const H = narrow ? 300 : 290;
  const m = { l: 40, r: 10, t: 16, b: 34 };
  const x = (p: number) => m.l + (p / IHC.premiumMax) * (W - m.l - m.r);
  const y = (v: number) => m.t + (1 - v) * (H - m.t - m.b);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragging = useRef(false);

  const ps = Array.from({ length: IHC.premiumMax + 1 }, (_, i) => i);
  const areaPath =
    ps.map((p, i) => `${i ? "L" : "M"}${x(p).toFixed(1)},${y(retentionAt(band, p, "high")).toFixed(1)}`).join("") +
    [...ps].reverse().map((p) => `L${x(p).toFixed(1)},${y(retentionAt(band, p, "low")).toFixed(1)}`).join("") +
    "Z";
  // The Massachusetts curve: solid where the study has data, dashed where the last segment is extended.
  const lastObserved = MA_LAST_SHARE * income;
  const pt = (p: number) => `${x(p).toFixed(1)},${y(maRetention(p, income)).toFixed(1)}`;
  const solidPs = ps.filter((p) => p <= lastObserved);
  const solid = solidPs.map((p, i) => `${i ? "L" : "M"}${pt(p)}`).join("") + (lastObserved < IHC.premiumMax ? `L${pt(lastObserved)}` : "");
  const dashed = lastObserved < IHC.premiumMax ? `M${pt(lastObserved)}` + ps.filter((p) => p > lastObserved).map((p) => `L${pt(p)}`).join("") : "";
  const rd = readings(band, premium, income);
  const rv = edge === "high" ? rd.fewest : edge === "low" ? rd.most : rd.curve;
  const cap = IHC.medicaidCapShare * income;
  // The line is the Massachusetts study itself, so its published dot would only repeat it at 2011 incomes.
  const dots = studies.filter((st) => !/Finkelstein/.test(st.label));

  const setFromEvent = (clientX: number) => {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    const px = ((clientX - rect.left) / rect.width) * W;
    const p = Math.round(((px - m.l) / (W - m.l - m.r)) * IHC.premiumMax);
    onPremium(Math.max(0, Math.min(IHC.premiumMax, p)));
  };

  return (
    <svg
      ref={svgRef}
      viewBox={`0 0 ${W} ${H}`}
      className="block w-full touch-none select-none"
      role="img"
      aria-label="Share still enrolled after 12 months, by monthly charge"
      onPointerDown={(e) => {
        dragging.current = true;
        (e.target as Element).setPointerCapture?.(e.pointerId);
        setFromEvent(e.clientX);
      }}
      onPointerMove={(e) => dragging.current && setFromEvent(e.clientX)}
      onPointerUp={() => (dragging.current = false)}
      style={{ cursor: "ew-resize" }}
    >
      <defs>
        <pattern id="ihc-lowconf" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="6" stroke={C.grid} strokeWidth="2" />
        </pattern>
      </defs>
      {/* low-confidence zone */}
      <rect x={x(IHC.premiumLowConfidenceAbove)} y={m.t} width={x(IHC.premiumMax) - x(IHC.premiumLowConfidenceAbove)} height={H - m.t - m.b} fill="url(#ihc-lowconf)" opacity={0.7} />
      <text x={x(75)} y={m.t + 12} textAnchor="middle" fontSize={10.5} fill={C.muted} fontFamily="Source Sans 3">thinner evidence above $50</text>
      {/* grid */}
      {[0, 0.25, 0.5, 0.75, 1].map((v) => (
        <g key={v}>
          <line x1={m.l} x2={W - m.r} y1={y(v)} y2={y(v)} stroke={C.grid} />
          <text x={m.l - 6} y={y(v) + 4} textAnchor="end" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">{Math.round(v * 100)}%</text>
        </g>
      ))}
      {[0, 25, 50, 75, 100].map((p) => (
        <text key={p} x={x(p)} y={H - m.b + 16} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">${p}</text>
      ))}
      <text x={m.l + (W - m.l - m.r) / 2} y={H - 4} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">Monthly charge</text>
      <text x={12} y={m.t + (H - m.t - m.b) / 2} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3" transform={`rotate(-90 12 ${m.t + (H - m.t - m.b) / 2})`}>Still enrolled after a year</text>
      {/* band + curve */}
      <path d={areaPath} fill={C.covered} opacity={0.12} />
      <path d={solid} fill="none" stroke={C.covered} strokeWidth={2.25} strokeLinejoin="round" strokeLinecap="round" opacity={edge === "curve" ? 1 : 0.4} />
      {dashed && <path d={dashed} fill="none" stroke={C.covered} strokeWidth={2} strokeDasharray="5 4" opacity={edge === "curve" ? 0.8 : 0.35} />}
      {/* Medicaid 5% cap at this income */}
      {cap <= IHC.premiumMax && (
        <g>
          <line x1={x(cap)} x2={x(cap)} y1={m.t + 18} y2={H - m.b} stroke={C.left} strokeWidth={2} />
          <text
            x={cap > IHC.premiumMax * 0.7 ? x(cap) - 5 : x(cap) + 5}
            y={m.t + 30}
            textAnchor={cap > IHC.premiumMax * 0.7 ? "end" : "start"}
            fontSize={10.5}
            fontWeight={600}
            fill={C.ink}
            fontFamily="Source Sans 3"
            stroke="white"
            strokeWidth={3}
            paintOrder="stroke"
          >
            Medicaid 5% cap, {fmtCents(cap)}
          </text>
        </g>
      )}
      {/* studies */}
      {dots.map((st) => (
        <g key={st.label}>
          <circle cx={x(st.premium)} cy={y(st.retention)} r={4.5} fill="white" stroke={C.ink} strokeWidth={1.5}>
            <title>{st.label}</title>
          </circle>
          {/* Stagger neighbors: a study within $6 of the next one to its right labels below its dot. */}
          <text
            x={x(st.premium) + 7}
            y={dots.some((o) => o.premium > st.premium && o.premium - st.premium <= 6) ? y(st.retention) + 15 : y(st.retention) - 7}
            fontSize={10}
            fill={C.muted}
            fontFamily="Source Sans 3"
          >
            {shortCite(st.label)}
          </text>
        </g>
      ))}
      {/* handle */}
      <line x1={x(premium)} x2={x(premium)} y1={m.t} y2={H - m.b} stroke={C.ink} strokeWidth={1} strokeDasharray="3 3" opacity={0.6} />
      <circle cx={x(premium)} cy={y(rv)} r={7} fill={C.covered} stroke="white" strokeWidth={2.5} />
      <g transform={`translate(${Math.min(x(premium) + 10, W - m.r - 92)}, ${Math.min(y(rv) + 12, H - m.b - 26)})`}>
        <rect width={88} height={22} rx={5} fill="white" stroke={C.grid} />
        <text x={44} y={15} textAnchor="middle" fontSize={12} fontWeight={700} fill={C.ink} fontFamily="Source Sans 3">{Math.round(rv * 100)}% stay</text>
      </g>
      {/* legend */}
      <g transform={`translate(${m.l + 8}, ${H - m.b - 40})`} fontFamily="Source Sans 3" fontSize={10.5} fill={C.muted} stroke="white" strokeWidth={3} paintOrder="stroke" style={{ pointerEvents: "none" }}>
        <line x1={0} x2={14} y1={-3} y2={-3} stroke={C.covered} strokeWidth={2.25} />
        <text x={18}>Massachusetts curve at this income</text>
        <rect width={14} height={8} y={9} fill={C.covered} opacity={0.12} />
        <text x={18} y={16}>Range across studies</text>
        <circle cx={130} cy={13} r={4} fill="white" stroke={C.ink} strokeWidth={1.5} />
        <text x={138} y={16}>Other studies</text>
      </g>
    </svg>
  );
}

/** "Wisconsin: ... (Dague 2014)" -> "Dague 2014"; "(McIntyre, Shepard and Layton 2024)" -> "McIntyre et al. 2024". */
function shortCite(label: string): string {
  const m = label.match(/\(([^)]+?)\s(\d{4})\)\s*$/);
  if (!m) return "";
  const first = m[1].split(/,| and /)[0].trim();
  const many = /,| and /.test(m[1]);
  return `${first}${many ? " et al." : ""} ${m[2]}`;
}

