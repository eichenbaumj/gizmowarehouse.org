// <cb-durations>: every 2025 member e-bike ride by billed minute. Bars left of the break-even are rides the cap
// doesn't touch; bars right of it get cheaper. A second panel stacks where the dollars come from. Hover a bar for
// its count and savings. Data: public/data/citi-bike-price-cap/durations.json (pipeline/04_savings.py).
import { useState } from "react";
import { CB_COLORS as C, breakEven, fmtInt, fmtMillions, fmtMoney, fmtPct } from "@/config/citiBikeCap";
import { useCbDurations } from "@/lib/cbData";
import { Card, Eyebrow, Skeleton } from "./CbChrome";

const W = 640;
const H = 250;
const M = { l: 48, r: 12, t: 12, b: 30 };

export default function CbDurations() {
  const { data } = useCbDurations();
  const [hover, setHover] = useState<number | null>(null);
  if (!data) return <Card id="ride-lengths"><Skeleton h={360} /></Card>;

  const bins = data.bins.filter((b) => b.minute >= 1);
  const maxRides = Math.max(...bins.map((b) => b.rides));
  const n = bins.length;
  const bw = (W - M.l - M.r) / n;
  const x = (i: number) => M.l + i * bw;
  const y = (v: number) => H - M.b - (v / maxRides) * (H - M.t - M.b);
  const be = breakEven("member");
  const t = data.totals;
  const shareSaving = t.ridesSaving / t.rides;
  const hb = hover != null ? bins[hover] : null;
  const ticks = niceTicks(maxRides);

  // Where the dollars come from: rides of 14-30 and over 30 minutes (the second band is the headline's share).
  const bands = [
    { label: "14 to 30 min", lo: 14, hi: 30 },
    { label: "Over 30 min", lo: 31, hi: 999 },
  ].map((b) => {
    const sel = bins.filter((x) => x.minute >= b.lo && x.minute <= b.hi);
    return { ...b, rides: sel.reduce((a, x) => a + x.rides, 0), savings: sel.reduce((a, x) => a + x.savings, 0) };
  });

  return (
    <Card id="ride-lengths">
      <Eyebrow>Who gets a cheaper ride</Eyebrow>
      <div className="mt-2 font-serif text-[22px] font-bold leading-tight text-cobalt sm:text-[26px]">
        {fmtPct(shareSaving)} of member e-bike rides in 2025 ran long enough to get cheaper under the cap. Most rides are short and pay the same.
      </div>
      <div className="relative mt-4">
        <svg viewBox={`0 0 ${W} ${H}`} className="block w-full" role="img" aria-label="Member e-bike rides in 2025 by length in minutes">
          {ticks.map((v) => (
            <g key={v}>
              <line x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} stroke={C.grid} />
              <text x={M.l - 6} y={y(v) + 4} textAnchor="end" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
                {v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : `${Math.round(v / 1000)}K`}
              </text>
            </g>
          ))}
          {bins.map((b, i) => {
            const saves = b.savings > 0.5;
            return (
              <rect
                key={b.minute}
                x={x(i) + 0.4}
                y={y(b.rides)}
                width={Math.max(0.5, bw - 0.8)}
                height={H - M.b - y(b.rides)}
                fill={saves ? C.mark : C.before}
                opacity={hover == null || hover === i ? 1 : 0.55}
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
              />
            );
          })}
          <line x1={M.l + (be - 0.5) * bw} x2={M.l + (be - 0.5) * bw} y1={M.t} y2={H - M.b} stroke={C.cobalt} strokeDasharray="3 3" />
          <text x={M.l + (be - 0.5) * bw + 5} y={M.t + 12} fontSize={11.5} fill={C.cobalt} fontWeight={600} fontFamily="Source Sans 3">
            Cheaper from here
          </text>
          {[1, 10, 20, 30, 40, 50, 61].map((mm) => (
            <text key={mm} x={x(mm - 1) + bw / 2} y={H - M.b + 18} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
              {mm === 61 ? "61+" : mm}
            </text>
          ))}
          <text x={W - M.r} y={H - 2} textAnchor="end" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
            billed minutes
          </text>
        </svg>
        {hb && (
          <div className="pointer-events-none absolute right-2 top-2 rounded-lg bg-white/95 p-2.5 font-sans text-[12.5px] leading-snug text-charcoal shadow-md ring-1 ring-slate-200">
            <div className="font-semibold">{hb.minute === 61 ? "61 minutes or more" : `${hb.minute}-minute rides`}</div>
            <div>{fmtInt(hb.rides)} rides in 2025</div>
            <div className={hb.savings > 0.5 ? "text-cobalt" : "text-steel"}>
              {hb.savings > 0.5 ? `Save ${fmtMoney(hb.savings / hb.rides)} each, ${fmtMillions(hb.savings, 2)} in all` : "Price unchanged"}
            </div>
          </div>
        )}
      </div>

      <div className="mt-6 font-sans text-[11px] font-semibold uppercase tracking-[0.1em] text-steel">Where the {fmtMillions(t.savings)} a year comes from</div>
      <div className="mt-1 font-serif text-[20px] font-bold leading-tight text-cobalt sm:text-[24px]">
        Rides over half an hour are {fmtPct(t.ridesOver30 / t.rides)} of rides and {fmtPct(t.savingsOver30 / t.savings)} of the savings.
      </div>
      <div className="mt-2 flex h-9 w-full overflow-hidden rounded-md ring-1 ring-slate-200">
        {bands.map((b, i) => (
          <div
            key={b.label}
            className="flex items-center justify-center font-sans text-[13px] font-semibold text-white"
            style={{ width: `${(b.savings / t.savings) * 100}%`, background: C.mark, opacity: i === bands.length - 1 ? 1 : 0.45 + i * 0.15 }}
            title={`${b.label}: ${fmtMillions(b.savings, 2)}`}
          >
            {b.savings / t.savings > 0.12 ? fmtPct(b.savings / t.savings) : ""}
          </div>
        ))}
      </div>
      <div className="mt-1 flex w-full font-sans text-[11.5px] text-steel">
        {bands.map((b) => (
          <div key={b.label} className="min-w-0 pr-2" style={{ width: `${(b.savings / t.savings) * 100}%` }}>
            <div className="font-semibold text-charcoal">{b.label}</div>
            {fmtPct(b.rides / t.rides, 1)} of rides
          </div>
        ))}
      </div>
      <p className="mt-3 font-sans text-[12px] leading-snug text-steel">
        All {fmtInt(t.rides)} member e-bike rides that started in NYC in 2025, priced at today's rates against the deal, counting each partial minute as a full one.
        Rides into or out of Manhattan already had a $5.40 cap, so they save less.
      </p>
    </Card>
  );
}

function niceTicks(max: number): number[] {
  const step = max > 2e6 ? 1e6 : max > 1e6 ? 5e5 : max > 4e5 ? 2e5 : 1e5;
  const out = [];
  for (let v = 0; v <= max; v += step) out.push(v);
  return out;
}
