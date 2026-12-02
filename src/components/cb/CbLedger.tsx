// <cb-ledger>: who pays for the cap, and the yardstick from the grocery pieces (benefit reaching people per public
// dollar: cash 1.0x, the five city-owned grocery stores 0.69x). Data: public/data/citi-bike-price-cap/ledger.json
// (pipeline/05_ledger.py). Ranges, not points: the city has not published the amended contract.
import { CB_COLORS as C, fmtMillions, fmtTimes, type LedgerFile } from "@/config/citiBikeCap";
import { useCbLedger } from "@/lib/cbData";
import { Card, Eyebrow, Skeleton } from "./CbChrome";

export default function CbLedger() {
  const { data: L } = useCbLedger();
  if (!L) return <Card id="who-pays"><Skeleton h={420} /></Card>;
  return <LedgerBody L={L} />;
}

/** The whole card from a ledger file; no fetch, so the static stand-in renders the same thing. */
export function LedgerBody({ L }: { L: LedgerFile }) {
  return (
    <Card id="who-pays">
      <Eyebrow>Who pays, and what each public dollar buys</Eyebrow>
      <div className="mt-2 font-serif text-[22px] font-bold leading-tight text-cobalt sm:text-[26px]">
        The city gives up about {fmtMillions(L.publicCost.mid)} a year to deliver about {fmtMillions(L.benefit.mid)} to riders, roughly {L.ratio.mid.toFixed(1)} dollars for every
        public dollar.
      </div>
      <WhoPays L={L} />
      <Yardstick L={L} />
      <p className="mt-4 font-sans text-[12px] leading-snug text-steel">
        Rider benefit is a year of cap savings at today's prices, {fmtMillions(L.savingsRealized)} to {fmtMillions(L.savingsList)} depending on how far below list price riders really
        paid, minus the 60 bonus e-bike minutes members lose (up to {fmtMillions(L.bonusLostMax)}). The public cost is the revenue share the city stops collecting (it was{" "}
        {fmtMillions(L.revenueShare2025, 2)} in 2025) plus Lyft's $1 million a year for parking meters the docks replaced (the State Comptroller found no evidence it was deposited in four of the years it checked). Ads on station
        panels and help with charging stations also go to Lyft, unpriced here. The price freeze is worth another {fmtMillions(L.freezeValue.low, 0)} to{" "}
        {fmtMillions(L.freezeValue.high, 0)} to members through May 2029 if prices would otherwise have kept rising, left out of the ratio.
      </p>
    </Card>
  );
}

function WhoPays({ L }: { L: LedgerFile }) {
  const total = L.savingsList;
  const city = L.publicCost.revenueShare;
  const parking = L.publicCost.parking;
  const lyft = total - city - parking;
  const seg = [
    { label: "City: revenue share it stops collecting", v: city, color: C.city, op: 0.9 },
    { label: "City: parking reimbursement", v: parking, color: C.city, op: 0.45 },
    { label: "Lyft: its own margin", v: lyft, color: C.lyft, op: 0.85 },
  ];
  return (
    <div className="mt-5">
      <div className="font-sans text-[13px] font-semibold text-charcoal">Who covers a year of cheaper rides ({fmtMillions(total)} at list prices)</div>
      <div className="mt-2 flex h-11 w-full overflow-hidden rounded-md ring-1 ring-slate-200">
        {seg.map((s) => (
          <div
            key={s.label}
            className="flex items-center justify-center font-sans text-[12px] font-semibold text-white"
            style={{ width: `${(s.v / total) * 100}%`, background: s.color, opacity: s.op }}
            title={`${s.label}: ${fmtMillions(s.v)}`}
          >
            {s.v / total > 0.1 ? fmtMillions(s.v) : ""}
          </div>
        ))}
      </div>
      <div className="mt-2 grid gap-x-6 gap-y-1 font-sans text-[12px] text-charcoal sm:grid-cols-3">
        {seg.map((s) => (
          <span key={s.label} className="flex items-start gap-1.5">
            <i className="mt-1 inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: s.color, opacity: s.op }} />
            <span>
              {s.label}, {fmtMillions(s.v)}
            </span>
          </span>
        ))}
      </div>
      <div className="mt-2 font-sans text-[12px] text-steel">
        For scale: Lyft reported {fmtMillions(L.lyftOperatingIncome2025)} in operating income from Citi Bike in 2025.
      </div>
    </div>
  );
}

function Yardstick({ L }: { L: LedgerFile }) {
  const W = 640;
  const rowH = 46;
  const M = { l: 190, r: 40, t: 10, b: 28 };
  const max = 3;
  const x = (v: number) => M.l + (v / max) * (W - M.l - M.r);
  const rows = [
    { label: "Five city-owned grocery stores", sub: "the August 2026 piece", v: L.yardstick.groceryStores, color: C.before },
    { label: "Plain cash", sub: "a dollar is a dollar", v: L.yardstick.cash, color: C.ink },
    { label: "Citi Bike cap", sub: "range, middle estimate marked", v: L.ratio.mid, lo: L.ratio.low, hi: L.ratio.high, color: C.mark },
  ];
  const H = M.t + rows.length * rowH + M.b;
  return (
    <div className="mt-7">
      <div className="font-sans text-[13px] font-semibold text-charcoal">Dollars of benefit that reach people, per public dollar</div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 block w-full" role="img" aria-label="Benefit per public dollar: grocery stores, cash, and the Citi Bike cap">
        {[0, 1, 2, 3].map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={M.t} y2={H - M.b} stroke={t === 1 ? C.muted : C.grid} strokeDasharray={t === 1 ? "4 3" : undefined} />
            <text x={x(t)} y={H - 8} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
              {t}×
            </text>
          </g>
        ))}
        {rows.map((r, i) => {
          const cy = M.t + i * rowH + rowH / 2;
          return (
            <g key={r.label}>
              <text x={M.l - 10} y={cy - 2} textAnchor="end" fontSize={13} fontWeight={600} fill={C.ink} fontFamily="Source Sans 3">
                {r.label}
              </text>
              <text x={M.l - 10} y={cy + 13} textAnchor="end" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
                {r.sub}
              </text>
              <rect x={x(0)} y={cy - 9} width={x(r.v) - x(0)} height={18} rx={3} fill={r.color} opacity={r.lo != null ? 0.85 : 0.75} />
              {r.lo != null && r.hi != null && (
                <g>
                  <line x1={x(r.lo)} x2={x(r.hi)} y1={cy} y2={cy} stroke={C.ink} strokeWidth={1.5} />
                  <line x1={x(r.lo)} x2={x(r.lo)} y1={cy - 7} y2={cy + 7} stroke={C.ink} strokeWidth={1.5} />
                  <line x1={x(r.hi)} x2={x(r.hi)} y1={cy - 7} y2={cy + 7} stroke={C.ink} strokeWidth={1.5} />
                </g>
              )}
              <text x={x(r.hi ?? r.v) + 6} y={cy + 4} fontSize={12.5} fontWeight={700} fill={r.lo != null ? C.cobalt : C.ink} fontFamily="Source Sans 3">
                {r.lo != null ? `${fmtTimes(r.lo)} to ${fmtTimes(r.hi as number)}` : `${r.v.toFixed(2)}×`}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
