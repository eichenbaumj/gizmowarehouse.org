// Who lost federal Medicaid, SVG version (<ihc-map>): one circle per state, area = people, color = what the state
// has done, solid ring = a count the state reported, dashed = 17A's estimate. Geometry is pre-projected by
// pipeline/build_geo.py (Albers USA with Alaska and Hawaii insets), so this draws with no tiles and no WebGL.
// Clicking a state sets it for the whole page. A modeled county view was built and cut on 2026-12-01: it failed three
// of its four pre-registered checks (pipeline/county/VALIDATION.md).
import { useMemo, useState } from "react";
import { IHC_COLORS as C, fmtPeople, type ResponseKey } from "@/config/immigrantCoverage";
import { useIhcFile, useIhcStates } from "@/lib/ihcData";
import { setIhc, useIhc } from "@/lib/ihcState";
import { Card, Eyebrow, Skeleton, StatePicker } from "./IhcChrome";

interface GeoState { abbr: string; fips: string; d: string; cx: number; cy: number; lon: number; lat: number }
interface GeoFile { version: number; viewBox: number[]; states: GeoState[] }

const FILL: Record<ResponseKey, string> = {
  state_funded: C.covered,
  bhp_route: C.money,
  marketplace_route: C.money,
  partial_help: C.partial,
  nothing_found: C.none,
};
const R_MAX = 52; // radius of the largest state's circle, in viewBox units

export default function IhcMapSvg() {
  const { data: file } = useIhcStates();
  const { data: geo } = useIhcFile<GeoFile>("geo-states.json");
  const s = useIhc();
  const [hover, setHover] = useState<string | null>(null);

  const byAbbr = useMemo(() => Object.fromEntries((file?.states ?? []).map((x) => [x.abbr, x])), [file]);

  if (!file || !geo) return <Card id="map" loading><Skeleton h={520} /></Card>;

  const max = Math.max(...file.states.map((x) => x.people.estimate));
  const r = (n: number) => Math.max(2.2, Math.sqrt(n / max) * R_MAX);
  const circles = [...geo.states].sort((a, b) => (byAbbr[b.abbr]?.people.estimate ?? 0) - (byAbbr[a.abbr]?.people.estimate ?? 0));
  const reported = file.states.filter((x) => x.people.kind === "reported");
  const under15 = file.states.filter((x) => x.people.estimate < 15_000).length;
  const hov = hover ? byAbbr[hover] : null;
  const hovGeo = hover ? geo.states.find((g) => g.abbr === hover) : null;
  const [, , W, H] = geo.viewBox;

  return (
    <Card id="map">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Eyebrow anchor="map">Who lost federal Medicaid</Eyebrow>
        <StatePicker file={file} />
      </div>
      <div className="mt-3 font-serif text-[24px] font-bold leading-tight text-cobalt sm:text-[28px]">
        {
          // FL + CA reported ~325,000, 67% of what the 24 reporting states counted. Against the national estimate (520,000 to
          // 560,000) it would read 58% to 63%, but FL's and CA's counts run well above the models, so the share is stated
          // against what states reported, which is what the paper's own two-thirds measures.
          <>Florida and California account for about two-thirds of the people states have reported losing federal Medicaid. {under15} of 51 states have fewer than 15,000 affected immigrants.</>
        }
      </div>

      <div className="relative mt-4">
        <svg viewBox={`0 0 ${W} ${H}`} className="block w-full" role="img" aria-label="Map of people who lost federal Medicaid by state">
          {geo.states.map((g) => (
            <path
              key={g.abbr}
              data-abbr={g.abbr}
              d={g.d}
              fill={s.state === g.abbr ? "#DCDDF7" : "#EEF0F3"}
              stroke="white"
              strokeWidth={1}
              onMouseEnter={() => setHover(g.abbr)}
              onMouseLeave={() => setHover(null)}
              onClick={() => setIhc({ state: g.abbr, people: null, pmpm: null })}
              style={{ cursor: "pointer" }}
            />
          ))}
          {circles.map((g) => {
            const st = byAbbr[g.abbr];
            if (!st) return null;
            const rad = r(st.people.estimate);
            const on = s.state === g.abbr;
            const big = rad >= 15;
            return (
              <g key={g.abbr} onMouseEnter={() => setHover(g.abbr)} onMouseLeave={() => setHover(null)} onClick={() => setIhc({ state: g.abbr, people: null, pmpm: null })} style={{ cursor: "pointer" }}>
                <circle cx={g.cx} cy={g.cy} r={rad + 2} fill="white" opacity={0.9} />
                <circle
                  cx={g.cx}
                  cy={g.cy}
                  r={rad}
                  fill={FILL[st.response.key]}
                  fillOpacity={st.response.key === "nothing_found" ? 0.75 : 0.88}
                  stroke={on ? C.cobalt : C.ink}
                  strokeWidth={on ? 2.5 : 1.1}
                  strokeDasharray={st.people.kind === "reported" ? undefined : "3 2.5"}
                />
                {big && (
                  <text textAnchor="middle" fontFamily="Source Sans 3" fill={st.response.key === "nothing_found" ? C.ink : "white"} style={{ pointerEvents: "none" }}>
                    <tspan x={g.cx} y={rad >= 24 ? g.cy - 1 : g.cy + 4} fontSize={Math.min(17, rad / 2.2)} fontWeight={700}>{g.abbr}</tspan>
                    {rad >= 24 && (
                      <tspan x={g.cx} y={g.cy + Math.min(15, rad / 2.6)} fontSize={Math.min(14, rad / 2.8)}>{kfmt(st.people.estimate)}</tspan>
                    )}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
        {hov && hovGeo && (
          <div
            className="pointer-events-none absolute z-10 w-[240px] rounded-lg bg-white p-3 font-sans text-[12px] leading-snug text-charcoal shadow-xl ring-1 ring-slate-200"
            style={{ left: `${Math.min(70, (hovGeo.cx / W) * 100)}%`, top: `${Math.min(70, (hovGeo.cy / H) * 100)}%`, transform: "translate(12px, 12px)" }}
          >
            <div className="text-[13px] font-semibold">{hov.name}</div>
            <div>
              About <b>{fmtPeople(hov.people.estimate)}</b> people,{" "}
              {hov.people.kind === "reported" ? "reported by the state" : "17A estimate, the midpoint of two models"}
            </div>
            <div className="mt-0.5 text-steel">
              17A's models: {fmtPeople(Math.min(hov.people.models.a, hov.people.models.b))} to {fmtPeople(Math.max(hov.people.models.a, hov.people.models.b))}
            </div>
            <div className="mt-1 flex items-center gap-1.5 text-steel">
              <i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: FILL[hov.response.key] }} />
              {hov.response.label}
            </div>
            <div className="mt-1 text-[11px] text-cobalt">Click to use {hov.abbr} across the page</div>
          </div>
        )}
      </div>

      <Legend max={max} r={r} />
      <p className="mt-3 font-sans text-[12px] leading-snug text-steel">
        {reported.length} states published a count; the rest are the midpoint of two 17A models built from Census and federal refugee data. Reported
        counts mix people identified, notified and disenrolled, so read them as order of magnitude. The state figures add up to about{" "}
        {fmtPeople(file.states.reduce((a, x) => a + x.people.estimate, 0))}, more than the national estimate of 520,000 to 560,000, because California,
        Florida, North Carolina and Arizona report well above what the models predict.
      </p>
    </Card>
  );
}

function kfmt(n: number): string {
  return n >= 1000 ? `${Math.round(n / 1000)}K` : String(n);
}

function Legend({ max, r }: { max: number; r: (n: number) => number }) {
  const sizes = [5_000, 50_000, 150_000].filter((n) => n <= max * 1.05);
  const keys: [string, string][] = [
    ["State-funded coverage", C.covered],
    ["Basic Health Program or marketplace", C.money],
    ["Partial help", C.partial],
    ["Nothing found", C.none],
  ];
  return (
    <div className="mt-3 flex flex-wrap items-end gap-x-8 gap-y-3 font-sans text-[11.5px] text-steel">
      <div className="flex items-end gap-3">
        {sizes.map((n) => {
          const rad = r(n) * 0.62; // legend drawn at the map's on-screen scale (~62% of viewBox units at full width)
          return (
            <div key={n} className="flex flex-col items-center">
              <svg width={rad * 2 + 4} height={rad * 2 + 4}>
                <circle cx={rad + 2} cy={rad + 2} r={rad} fill="none" stroke={C.ink} strokeWidth={1} />
              </svg>
              <span>{fmtPeople(n)}</span>
            </div>
          );
        })}
      </div>
      <div className="flex flex-col gap-1">
        {keys.map(([label, color]) => (
          <span key={label} className="flex items-center gap-1.5">
            <i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: color }} />
            {label}
          </span>
        ))}
      </div>
      <div className="flex flex-col gap-1">
        <span className="flex items-center gap-1.5">
          <svg width="14" height="14"><circle cx="7" cy="7" r="5.5" fill="none" stroke={C.ink} strokeWidth="1.2" /></svg>Count the state reported
        </span>
        <span className="flex items-center gap-1.5">
          <svg width="14" height="14"><circle cx="7" cy="7" r="5.5" fill="none" stroke={C.ink} strokeWidth="1.2" strokeDasharray="3 2.5" /></svg>17A estimate
        </span>
      </div>
    </div>
  );
}

