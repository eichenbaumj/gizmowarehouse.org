// <cb-price-curve>: what one e-bike ride costs, minute by minute, today versus from January 19, 2027. Pure pricing,
// no data file: every line comes from ebikeFee() in src/config/citiBikeCap.ts, the same engine the analysis uses.
// Hover (or drag on a phone) to read every price at a given minute. Under it, a strip of the member per-minute rate
// since 2022 and the freeze to May 2029.
import { useMemo, useRef, useState } from "react";
import { CB, CB_COLORS as C, breakEven, ebikeFee, fmtMoney, type Plan } from "@/config/citiBikeCap";
import { Card, Eyebrow, Segmented } from "./CbChrome";

const W = 640;
const H = 330;
const M = { l: 46, r: 16, t: 14, b: 34 };
const XMAX = 60;

const PLAN_LABEL: Record<Plan, string> = { member: "Annual member", reducedFare: "Reduced Fare", payPerRide: "Pay per ride" };

export default function CbPriceCurve() {
  const [plan, setPlan] = useState<Plan>("member");
  const [cursor, setCursor] = useState<number>(30);
  const svgRef = useRef<SVGSVGElement>(null);

  const ymax = plan === "payPerRide" ? 30 : plan === "member" ? 17 : 9;
  const x = (m: number) => M.l + (m / XMAX) * (W - M.l - M.r);
  const y = (v: number) => H - M.b - (v / ymax) * (H - M.t - M.b);
  const mins = useMemo(() => Array.from({ length: XMAX * 4 + 1 }, (_, i) => i / 4), []);
  const path = (f: (m: number) => number) => mins.map((m, i) => `${i ? "L" : "M"}${x(m).toFixed(1)},${y(Math.min(f(m), ymax)).toFixed(1)}`).join("");

  const now = (m: number) => ebikeFee(m, plan, "now");
  const deal = (m: number) => ebikeFee(m, plan, "deal");
  const bridgeNow = (m: number) => ebikeFee(m, plan, "now", true);
  const gap =
    plan === "payPerRide"
      ? ""
      : mins.map((m, i) => `${i ? "L" : "M"}${x(m).toFixed(1)},${y(Math.min(now(m), ymax)).toFixed(1)}`).join("") +
        [...mins].reverse().map((m) => `L${x(m).toFixed(1)},${y(Math.min(deal(m), ymax)).toFixed(1)}`).join("") +
        "Z";
  const be = plan === "payPerRide" ? null : breakEven(plan);
  const ticksY = plan === "payPerRide" ? [0, 5, 10, 15, 20, 25, 30] : plan === "member" ? [0, 3, 6, 9, 12, 15] : [0, 2, 4, 6, 8];

  const onMove = (clientX: number) => {
    const r = svgRef.current?.getBoundingClientRect();
    if (!r) return;
    const vx = ((clientX - r.left) / r.width) * W;
    setCursor(Math.round(Math.min(XMAX, Math.max(1, ((vx - M.l) / (W - M.l - M.r)) * XMAX))));
  };

  const m = cursor;
  const save = now(m) - deal(m);
  const saveBridge = bridgeNow(m) - deal(m);

  return (
    <Card id="price-curve">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <Eyebrow>What one e-bike ride costs</Eyebrow>
      </div>
      <div className="mt-2 font-serif text-[22px] font-bold leading-tight text-cobalt sm:text-[26px]">
        From January 19, a member's e-bike ride stops costing more after {fmtMinutes(breakEven("member"))} minutes. A 45-minute ride drops from{" "}
        {fmtMoney(ebikeFee(45, "member", "now"))} to {fmtMoney(CB.dealCap)}.
      </div>
      <div className="mt-4 max-w-md">
        <Segmented
          label="Plan"
          value={plan}
          onChange={(v) => setPlan(v as Plan)}
          options={[
            { value: "member", label: "Annual member", sub: `$${CB.annualFee2026} a year` },
            { value: "reducedFare", label: "Reduced Fare", sub: "$5 a month" },
            { value: "payPerRide", label: "Pay per ride", sub: "$4.99 unlock" },
          ]}
        />
      </div>

      <div className="relative mt-4">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${H}`}
          className="block w-full touch-none select-none"
          role="img"
          aria-label={`Price of an e-bike ride by minute for ${PLAN_LABEL[plan]}, today and from January 19, 2027`}
          onMouseMove={(e) => onMove(e.clientX)}
          onTouchStart={(e) => onMove(e.touches[0].clientX)}
          onTouchMove={(e) => onMove(e.touches[0].clientX)}
        >
          {ticksY.map((t) => (
            <g key={t}>
              <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke={C.grid} />
              <text x={M.l - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
                ${t}
              </text>
            </g>
          ))}
          {[0, 10, 20, 30, 40, 50, 60].map((t) => (
            <text key={t} x={x(t)} y={H - M.b + 18} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
              {t} min
            </text>
          ))}
          {plan !== "payPerRide" && <path d={gap} fill={C.mark} opacity={0.12} />}
          {plan !== "payPerRide" && <line x1={x(45)} x2={x(45)} y1={M.t} y2={H - M.b} stroke={C.muted} strokeDasharray="2 3" />}
          {plan !== "payPerRide" && (
            <text x={x(45) + 4} y={M.t + 10} fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
              45-minute limit
            </text>
          )}
          <line x1={M.l} x2={W - M.r} y1={y(CB.subwayFare)} y2={y(CB.subwayFare)} stroke={C.subway} strokeDasharray="5 4" strokeWidth={1.2} />
          <text x={W - M.r - 2} y={y(CB.subwayFare) - 5} textAnchor="end" fontSize={11} fill={C.subway} fontFamily="Source Sans 3">
            Subway or bus, $3.00
          </text>
          {plan === "member" && <path d={path(bridgeNow)} fill="none" stroke={C.before} strokeWidth={1.5} strokeDasharray="6 4" />}
          <path d={path(now)} fill="none" stroke={C.before} strokeWidth={2.5} />
          <path d={path(deal)} fill="none" stroke={plan === "payPerRide" ? C.casual : C.mark} strokeWidth={3} />
          {be != null && be <= XMAX && (
            <g>
              <circle cx={x(be)} cy={y(CB.dealCap)} r={4.5} fill="white" stroke={C.mark} strokeWidth={2} />
              <text x={x(be) - 6} y={y(CB.dealCap) - 10} textAnchor="end" fontSize={11.5} fill={C.cobalt} fontWeight={600} fontFamily="Source Sans 3">
                Cap reached at {fmtMinutes(be)} min
              </text>
            </g>
          )}
          <line x1={x(m)} x2={x(m)} y1={M.t} y2={H - M.b} stroke={C.ink} strokeOpacity={0.35} />
          <circle cx={x(m)} cy={y(Math.min(now(m), ymax))} r={3.5} fill={C.before} />
          <circle cx={x(m)} cy={y(Math.min(deal(m), ymax))} r={3.5} fill={plan === "payPerRide" ? C.casual : C.mark} />
        </svg>
        <div className="pointer-events-none absolute left-[9%] top-2 rounded-lg bg-white/95 p-2.5 font-sans text-[12.5px] leading-snug text-charcoal shadow-md ring-1 ring-slate-200 sm:left-[10%]">
          <div className="font-semibold">A {m}-minute e-bike ride</div>
          {plan === "payPerRide" ? (
            <div>
              {fmtMoney(now(m))} today and after. <span className="text-steel">The deal doesn't cover pay-per-ride.</span>
            </div>
          ) : (
            <>
              <div>
                Today <b>{fmtMoney(now(m))}</b> · from Jan 19 <b className="text-cobalt">{fmtMoney(deal(m))}</b>
              </div>
              <div className={save > 0.004 ? "text-cobalt" : "text-steel"}>{save > 0.004 ? `Saves ${fmtMoney(save)}` : "Same price"}</div>
              {plan === "member" && m <= 45 && bridgeNow(m) < now(m) && (
                <div className="text-steel">Into or out of Manhattan today {fmtMoney(bridgeNow(m))}, saves {fmtMoney(Math.max(0, saveBridge))}</div>
              )}
            </>
          )}
        </div>
      </div>

      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 font-sans text-[12px] text-steel">
        <Key color={C.before} label="Today (2026 prices)" />
        <Key color={plan === "payPerRide" ? C.casual : C.mark} label={plan === "payPerRide" ? "Today and from Jan 19" : "From Jan 19, 2027"} />
        {plan === "member" && <Key color={C.before} dashed label="Today, rides into or out of Manhattan ($5.40 cap)" />}
      </div>
      <p className="mt-2 font-sans text-[12px] leading-snug text-steel">
        Fees before sales tax. Past 45 minutes the meter runs again at the member rate. Classic bikes stay free for members up to 45 minutes and are not part of
        the deal. Reduced Fare members pay {fmtMoney(CB.rfEbike2026)} a minute, so their cap only matters after {fmtMinutes(breakEven("reducedFare"))} minutes.
      </p>
      <RateHistory />
    </Card>
  );
}

function Key({ color, label, dashed = false }: { color: string; label: string; dashed?: boolean }) {
  return (
    <span className="flex items-center gap-1.5">
      <svg width="22" height="8">
        <line x1="0" x2="22" y1="4" y2="4" stroke={color} strokeWidth={dashed ? 1.5 : 3} strokeDasharray={dashed ? "6 4" : undefined} />
      </svg>
      {label}
    </span>
  );
}

function fmtMinutes(m: number) {
  const r = Math.round(m * 2) / 2;
  return Number.isInteger(r) ? String(r) : `${Math.floor(r)}½`;
}

// Member e-bike rate history. Sources: Streetsblog (Dec 2022, Dec 2023, Jul 2024, Dec 2024), 6sqft and amNY (Jan
// 2025, Jan 2026), citibikenyc.com/pricechange2026; the freeze date from the Mayor's office release of Nov 23 2026.
const HISTORY: { date: string; rate: number; label?: string }[] = [
  { date: "2022-01", rate: 0.15 },
  { date: "2023-01", rate: 0.17 },
  { date: "2024-01", rate: 0.2 },
  { date: "2024-07", rate: 0.24 },
  { date: "2025-01", rate: 0.25 },
  { date: "2026-01", rate: 0.27 },
];
const FEES: { date: string; fee: string }[] = [
  { date: "2022-01", fee: "$185" },
  { date: "2023-02", fee: "$205" },
  { date: "2024-01", fee: "$220" },
  { date: "2026-01", fee: "$239" },
];

function RateHistory() {
  const w = 640;
  const h = 118;
  const m = { l: 46, r: 16, t: 20, b: 24 };
  const t0 = 2022;
  const t1 = 2029.5;
  const tx = (d: string) => {
    const [yy, mm] = d.split("-").map(Number);
    return m.l + ((yy + (mm - 1) / 12 - t0) / (t1 - t0)) * (w - m.l - m.r);
  };
  const ty = (r: number) => h - m.b - ((r - 0.1) / (0.3 - 0.1)) * (h - m.t - m.b);
  const freezeStart = tx("2026-11");
  const freezeEnd = tx("2029-05");
  let d = "";
  HISTORY.forEach((p, i) => {
    const xx = tx(p.date);
    d += i === 0 ? `M${xx},${ty(p.rate)}` : `H${xx}V${ty(p.rate)}`;
  });
  d += `H${freezeEnd}`;
  return (
    <div className="mt-6 border-t border-slate-100 pt-4">
      <div className="font-sans text-[13px] font-semibold text-charcoal">The member e-bike rate went up five times in four years. Now it is frozen until May 2029.</div>
      <svg viewBox={`0 0 ${w} ${h}`} className="mt-1 block w-full" role="img" aria-label="Member e-bike per-minute rate from 2022 to 2029">
        <rect x={freezeStart} y={m.t - 6} width={freezeEnd - freezeStart} height={h - m.t - m.b + 6} fill={C.mark} opacity={0.08} />
        <text x={(freezeStart + freezeEnd) / 2} y={m.t + 4} textAnchor="middle" fontSize={11} fill={C.cobalt} fontWeight={600} fontFamily="Source Sans 3">
          Frozen through May 26, 2029
        </text>
        {[2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029].map((yy) => (
          <text key={yy} x={tx(`${yy}-01`)} y={h - 6} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
            {yy}
          </text>
        ))}
        <path d={d} fill="none" stroke={C.mark} strokeWidth={2.5} />
        {HISTORY.map((p) => (
          <text key={p.date} x={tx(p.date) + 3} y={ty(p.rate) - 6} fontSize={11} fill={C.ink} fontFamily="Source Sans 3">
            {Math.round(p.rate * 100)}¢
          </text>
        ))}
        {FEES.map((f) => (
          <text key={f.date} x={tx(f.date) + 3} y={ty(0.1) + 2} fontSize={10.5} fill={C.muted} fontFamily="Source Sans 3">
            {f.fee}/yr
          </text>
        ))}
      </svg>
      <div className="font-sans text-[11.5px] text-steel">Member e-bike rate per minute (line) and annual membership fee (gray labels).</div>
    </div>
  );
}
