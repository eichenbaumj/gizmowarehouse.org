// <cb-savings-map>: where the cap's dollars land. Left, an SVG map of NYC neighborhoods (2020 NTAs) shaded by median
// household income in three groups of equal population, with a bubble per Citi Bike station sized by the yearly savings
// on member e-bike rides that start there. Right, the same savings lined up against New Yorkers: neighborhoods sorted
// from lowest to highest income, cumulative share of residents across, cumulative share of savings up. Drag the income
// line (or use the slider) and the map lights up the neighborhoods below it. A station's neighborhood is not its
// riders' income; the caption says so.
// Data: public/data/citi-bike-price-cap/map.json (pipeline/06_geo.py + 07_export.py).
import { useEffect, useMemo, useRef, useState, type PointerEvent as RPointerEvent } from "react";
import { CB_COLORS as C, fmtDollars, fmtInt, fmtMillions, fmtMoney, fmtPct, type MapFile, type NtaRow, type StationRow } from "@/config/citiBikeCap";
import { useCbMap } from "@/lib/cbData";
import { Card, Eyebrow, Skeleton, Toggle } from "./CbChrome";

const CW = 360;
const CH = 330;
const CM = { l: 42, r: 12, t: 14, b: 40 };

interface Row {
  nta: NtaRow;
  saving: number;
  rides: number;
  cumPop0: number;
  cumPop1: number;
  cumSav0: number;
  cumSav1: number;
}

function useDerived(file: MapFile | null) {
  return useMemo(() => {
    if (!file) return null;
    const byNta = new Map<string, { saving: number; rides: number }>();
    for (const s of file.stations) {
      const a = byNta.get(s.nta) ?? { saving: 0, rides: 0 };
      a.saving += s.saving;
      a.rides += s.rides;
      byNta.set(s.nta, a);
    }
    const res = file.ntas.filter((n) => n.residential && n.income != null && n.population > 0).sort((a, b) => (a.income as number) - (b.income as number));
    const pop = res.reduce((a, n) => a + n.population, 0);
    const savRes = res.reduce((a, n) => a + (byNta.get(n.id)?.saving ?? 0), 0);
    const ridesRes = res.reduce((a, n) => a + (byNta.get(n.id)?.rides ?? 0), 0);
    // Shares are of ALL savings (parks and other non-residential starts included), matching the prose; the curve
    // therefore tops out just under 100%, and the caption says where the rest starts.
    const totalSaving = file.stations.reduce((a, s) => a + s.saving, 0);
    const totalRides = file.stations.reduce((a, s) => a + s.rides, 0);
    let cp = 0;
    let cs = 0;
    const rows: Row[] = res.map((n) => {
      const v = byNta.get(n.id) ?? { saving: 0, rides: 0 };
      const r = { nta: n, saving: v.saving, rides: v.rides, cumPop0: cp / pop, cumSav0: cs / totalSaving, cumPop1: 0, cumSav1: 0 };
      cp += n.population;
      cs += v.saving;
      r.cumPop1 = cp / pop;
      r.cumSav1 = cs / totalSaving;
      return r;
    });
    const maxSaving = Math.max(...file.stations.map((s) => s.saving));
    const boroughs = ["Manhattan", "Brooklyn", "Queens", "Bronx"].map((b) => {
      const st = file.stations.filter((s) => s.borough === b);
      return { name: b, saving: st.reduce((a, s) => a + s.saving, 0) / totalSaving, rides: st.reduce((a, s) => a + s.rides, 0) / totalRides };
    });
    const nycha = file.stations.filter((s) => s.nycha);
    return {
      byNta,
      rows,
      pop,
      savRes,
      ridesRes,
      totalSaving,
      totalRides,
      maxSaving,
      boroughs,
      nonResShare: 1 - savRes / totalSaving,
      nycha: { stations: nycha.length / file.stations.length, saving: nycha.reduce((a, s) => a + s.saving, 0) / totalSaving },
      incomeMin: rows[0]?.nta.income ?? 0,
      incomeMax: rows[rows.length - 1]?.nta.income ?? 250000,
    };
  }, [file]);
}

export default function CbSavingsMap() {
  const { data: file } = useCbMap();
  const d = useDerived(file);
  const [threshold, setThreshold] = useState<number | null>(null);
  const [showNycha, setShowNycha] = useState(false);
  const [hoverStation, setHoverStation] = useState<StationRow | null>(null);
  const [hoverNta, setHoverNta] = useState<string | null>(null);
  const curveRef = useRef<SVGSVGElement>(null);
  const [dragging, setDragging] = useState(false);

  // Zoom and pan: the map's viewBox is the camera. Pinch (trackpad pinch arrives as ctrl+wheel), ctrl/cmd + scroll,
  // double-click, or the +/- buttons zoom around a point; drag pans once zoomed. Plain scrolling still scrolls the page.
  const mapRef = useRef<SVGSVGElement>(null);
  const [vb, setVb] = useState<[number, number, number, number] | null>(null);
  const viewRef = useRef<[number, number, number, number]>([0, 0, 640, 640]);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinchDist = useRef<number | null>(null);
  const fullW = file?.viewBox[2] ?? 640;
  const fullH = file?.viewBox[3] ?? 640;
  const clampView = (x: number, y: number, w: number): [number, number, number, number] => {
    const ww = Math.min(fullW, Math.max(fullW / 16, w));
    const hh = (ww * fullH) / fullW;
    return [Math.min(fullW - ww, Math.max(0, x)), Math.min(fullH - hh, Math.max(0, y)), ww, hh];
  };
  const toView = (clientX: number, clientY: number): [number, number] => {
    const r = mapRef.current?.getBoundingClientRect();
    const v = viewRef.current;
    if (!r) return [v[0] + v[2] / 2, v[1] + v[3] / 2];
    return [v[0] + ((clientX - r.left) / r.width) * v[2], v[1] + ((clientY - r.top) / r.height) * v[3]];
  };
  const zoomAt = (px: number, py: number, factor: number) => {
    const v = viewRef.current;
    const w = v[2] / factor;
    const next = clampView(px - (px - v[0]) * (w / v[2]), py - (py - v[1]) * (w / v[2]), w);
    viewRef.current = next;
    setVb(next[2] >= fullW - 0.01 ? null : next);
  };
  useEffect(() => {
    const el = mapRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const [px, py] = toView(e.clientX, e.clientY);
      zoomAt(px, py, Math.exp(-e.deltaY * 0.01));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [file]);

  if (!file || !d) return <Card id="where-it-lands"><Skeleton h={560} /></Card>;

  const [b1, b2] = file.incomeBreaks;
  const thr = threshold ?? b1;
  const shade = (n: NtaRow) => (!n.residential || n.income == null ? "#F6F7F9" : n.income <= b1 ? C.inc[0] : n.income <= b2 ? C.inc[1] : C.inc[2]);
  const below = d.rows.filter((r) => (r.nta.income as number) <= thr);
  const popBelow = below.length ? below[below.length - 1].cumPop1 : 0;
  const savBelow = below.reduce((a, r) => a + r.saving, 0) / d.totalSaving;
  const ridesBelow = below.reduce((a, r) => a + r.rides, 0) / d.totalRides;
  const perRideBelow = below.reduce((a, r) => a + r.saving, 0) / Math.max(1, below.reduce((a, r) => a + r.rides, 0));
  const above = d.rows.filter((r) => (r.nta.income as number) > thr);
  const perRideAbove = above.reduce((a, r) => a + r.saving, 0) / Math.max(1, above.reduce((a, r) => a + r.rides, 0));
  const belowSet = new Set(below.map((r) => r.nta.id));
  const lowThird = d.rows.filter((r) => (r.nta.income as number) <= b1).reduce((a, r) => a + r.saving, 0) / d.totalSaving;
  const highThird = d.rows.filter((r) => (r.nta.income as number) > b2).reduce((a, r) => a + r.saving, 0) / d.totalSaving;
  const [, , W, H] = file.viewBox;
  const view = vb ?? ([0, 0, W, H] as [number, number, number, number]);
  viewRef.current = view;
  const k = W / view[2];
  // Bubbles shrink as you zoom (by zoom^0.75), so zoomed-in Manhattan separates into stations instead of one blob.
  const rad = (v: number) => Math.max(0.7, Math.sqrt(v / d.maxSaving) * 9) / Math.pow(k, 0.75);
  const onPointerDown = (e: RPointerEvent<SVGSVGElement>) => {
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      pinchDist.current = Math.hypot(a.x - b.x, a.y - b.y);
    }
    if (k > 1 || pointers.current.size === 2) (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
  };
  const onPointerMove = (e: RPointerEvent<SVGSVGElement>) => {
    const prev = pointers.current.get(e.pointerId);
    if (!prev) return;
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const r = mapRef.current?.getBoundingClientRect();
    if (!r) return;
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      const dist = Math.hypot(a.x - b.x, a.y - b.y);
      if (pinchDist.current) {
        const [px, py] = toView((a.x + b.x) / 2, (a.y + b.y) / 2);
        zoomAt(px, py, dist / pinchDist.current);
      }
      pinchDist.current = dist;
    } else if (k > 1) {
      const v = viewRef.current;
      const next = clampView(v[0] - ((e.clientX - prev.x) / r.width) * v[2], v[1] - ((e.clientY - prev.y) / r.height) * v[3], v[2]);
      viewRef.current = next;
      setVb(next);
    }
  };
  const onPointerEnd = (e: RPointerEvent<SVGSVGElement>) => {
    pointers.current.delete(e.pointerId);
    if (pointers.current.size < 2) pinchDist.current = null;
  };

  // Curve geometry
  const cx = (p: number) => CM.l + p * (CW - CM.l - CM.r);
  const cy = (s: number) => CH - CM.b - s * (CH - CM.t - CM.b);
  const curve = "M" + cx(0) + "," + cy(0) + d.rows.map((r) => `L${cx(r.cumPop1).toFixed(1)},${cy(r.cumSav1).toFixed(1)}`).join("");
  const thrX = cx(popBelow);
  const setFromX = (clientX: number) => {
    const rect = curveRef.current?.getBoundingClientRect();
    if (!rect) return;
    const p = Math.min(1, Math.max(0, (((clientX - rect.left) / rect.width) * CW - CM.l) / (CW - CM.l - CM.r)));
    const row = d.rows.find((r) => r.cumPop1 >= p) ?? d.rows[d.rows.length - 1];
    setThreshold(row.nta.income as number);
  };
  const hovN = hoverNta ? file.ntas.find((n) => n.id === hoverNta) : null;

  return (
    <Card id="where-it-lands">
      <Eyebrow>Savings by where the ride starts</Eyebrow>
      <div className="mt-2 font-serif text-[22px] font-bold leading-tight text-cobalt sm:text-[26px]">
        Rides from the highest-income third of New York's neighborhoods get {fmtPct(highThird)} of the savings. The lowest-income third gets {fmtPct(lowThird)}.
      </div>

      <div className="mt-4 grid gap-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
        <div className="relative">
          <svg
            ref={mapRef}
            viewBox={view.join(" ")}
            className={"block w-full select-none " + (k > 1 ? "cursor-grab active:cursor-grabbing" : "")}
            style={{ touchAction: k > 1 ? "none" : "pan-y" }}
            role="img"
            aria-label="Map of yearly cap savings by Citi Bike station over neighborhood income"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerEnd}
            onPointerCancel={onPointerEnd}
            onDoubleClick={(e) => {
              const [px, py] = toView(e.clientX, e.clientY);
              zoomAt(px, py, 2);
            }}
          >
            {file.ntas.map((n) => (
              <path
                key={n.id}
                d={n.d}
                fill={shade(n)}
                stroke="white"
                strokeWidth={0.8}
                vectorEffect="non-scaling-stroke"
                opacity={threshold == null || !n.residential || n.income == null ? 1 : belowSet.has(n.id) ? 1 : 0.35}
                onMouseEnter={() => setHoverNta(n.id)}
                onMouseLeave={() => setHoverNta(null)}
              />
            ))}
            {file.boroughs.map((b) => (
              <path key={b.name} d={b.d} fill="none" stroke={C.muted} strokeWidth={1} vectorEffect="non-scaling-stroke" strokeOpacity={0.6} pointerEvents="none" />
            ))}
            {file.stations.map((s) => {
              const dim = threshold != null && !belowSet.has(s.nta);
              const ny = showNycha && s.nycha;
              return (
                <circle
                  key={s.id}
                  cx={s.x}
                  cy={s.y}
                  r={rad(s.saving)}
                  fill={ny ? C.carolina : C.mark}
                  fillOpacity={dim ? 0.15 : showNycha && !s.nycha ? 0.25 : 0.7}
                  stroke="white"
                  strokeWidth={0.5}
                  vectorEffect="non-scaling-stroke"
                  onMouseEnter={() => setHoverStation(s)}
                  onMouseLeave={() => setHoverStation(null)}
                />
              );
            })}
          </svg>
          <div className="absolute right-2 top-2 flex flex-col overflow-hidden rounded-lg bg-white/95 shadow-md ring-1 ring-slate-200">
            {[
              { label: "+", title: "Zoom in", on: () => zoomAt(view[0] + view[2] / 2, view[1] + view[3] / 2, 1.6) },
              { label: "−", title: "Zoom out", on: () => zoomAt(view[0] + view[2] / 2, view[1] + view[3] / 2, 1 / 1.6) },
              { label: "⟲", title: "Show all of NYC", on: () => { viewRef.current = [0, 0, W, H]; setVb(null); } },
            ].map((b) => (
              <button
                key={b.title}
                type="button"
                title={b.title}
                aria-label={b.title}
                onClick={b.on}
                className="h-8 w-8 border-b border-slate-100 font-sans text-[17px] font-semibold text-cobalt last:border-b-0 hover:bg-vellum disabled:text-slate-300"
                disabled={b.title === "Zoom out" || b.title === "Show all of NYC" ? k <= 1.001 : false}
              >
                {b.label}
              </button>
            ))}
          </div>
          {(hoverStation || hovN) && (
            <div className="pointer-events-none absolute left-2 top-2 max-w-[250px] rounded-lg bg-white/95 p-2.5 font-sans text-[12px] leading-snug text-charcoal shadow-md ring-1 ring-slate-200">
              {hoverStation ? (
                <>
                  <div className="font-semibold">{hoverStation.name}</div>
                  <div>{fmtInt(hoverStation.rides)} member e-bike rides started here in 2025</div>
                  <div className="text-cobalt">Cap saves riders about {fmtDollars(hoverStation.saving)} a year</div>
                  {hoverStation.nycha && <div className="text-steel">Within a quarter mile of NYCHA housing</div>}
                </>
              ) : hovN ? (
                <>
                  <div className="font-semibold">{hovN.name}</div>
                  <div>{hovN.income != null ? `Median household income about ${fmtDollars(hovN.income)}` : "Park, airport, or other non-residential area"}</div>
                  <div className="text-cobalt">{fmtDollars(d.byNta.get(hovN.id)?.saving ?? 0)} a year in cap savings from rides starting here</div>
                </>
              ) : null}
            </div>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 font-sans text-[11.5px] text-steel">
            {[
              [C.inc[0], `Under ${fmtK(b1)}`],
              [C.inc[1], `${fmtK(b1)} to ${fmtK(b2)}`],
              [C.inc[2], `Over ${fmtK(b2)}`],
            ].map(([c, l]) => (
              <span key={l} className="flex items-center gap-1.5">
                <i className="inline-block h-3 w-3 rounded-sm ring-1 ring-slate-200" style={{ background: c }} />
                {l}
              </span>
            ))}
            <span className="flex items-center gap-1.5">
              <i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: C.mark, opacity: 0.7 }} />
              Yearly savings, by start station
            </span>
          </div>
          <div className="mt-1 font-sans text-[11px] text-steel">Neighborhood median household income; each shade holds a third of New Yorkers. Pinch, Ctrl or ⌘ + scroll, double-click, or use the buttons to zoom, then drag to move around.</div>
        </div>

        <div>
          <div className="font-sans text-[13px] font-semibold text-charcoal">Savings against New Yorkers, lowest-income neighborhoods first</div>
          <svg
            ref={curveRef}
            viewBox={`0 0 ${CW} ${CH}`}
            className="mt-1 block w-full touch-none select-none"
            role="img"
            aria-label="Cumulative share of cap savings against cumulative share of New Yorkers, neighborhoods sorted by income"
            onPointerDown={(e) => {
              setDragging(true);
              (e.target as Element).setPointerCapture?.(e.pointerId);
              setFromX(e.clientX);
            }}
            onPointerMove={(e) => dragging && setFromX(e.clientX)}
            onPointerUp={() => setDragging(false)}
          >
            {[0, 0.25, 0.5, 0.75, 1].map((t) => (
              <g key={t}>
                <line x1={cx(0)} x2={cx(1)} y1={cy(t)} y2={cy(t)} stroke={C.grid} />
                <text x={cx(0) - 6} y={cy(t) + 4} textAnchor="end" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
                  {t * 100}%
                </text>
                <text x={cx(t)} y={CH - CM.b + 16} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
                  {t * 100}%
                </text>
              </g>
            ))}
            <text x={(cx(0) + cx(1)) / 2} y={CH - 6} textAnchor="middle" fontSize={11} fill={C.muted} fontFamily="Source Sans 3">
              share of New Yorkers →
            </text>
            <line x1={cx(0)} y1={cy(0)} x2={cx(1)} y2={cy(1)} stroke={C.muted} strokeDasharray="4 4" />
            <text x={cx(0.62)} y={cy(0.62) - 8} fontSize={11} fill={C.muted} fontFamily="Source Sans 3" transform={`rotate(-41 ${cx(0.62)} ${cy(0.62) - 8})`}>
              savings in step with residents
            </text>
            <path d={curve} fill="none" stroke={C.mark} strokeWidth={3} />
            <line x1={thrX} x2={thrX} y1={CM.t} y2={CH - CM.b} stroke={C.cobalt} strokeWidth={1.5} />
            <circle cx={thrX} cy={cy(savBelow)} r={6} fill="white" stroke={C.cobalt} strokeWidth={2.5} style={{ cursor: "ew-resize" }} />
          </svg>
          <input
            type="range"
            aria-label="Neighborhood income threshold"
            min={d.incomeMin}
            max={d.incomeMax}
            step={1000}
            value={thr}
            onChange={(e) => setThreshold(Number(e.target.value))}
            className="w-full accent-cobalt"
          />
          <div className="rounded-xl bg-vellum p-3 font-sans text-[13px] leading-snug text-charcoal">
            Neighborhoods with a median income under <b className="text-cobalt">{fmtDollars(thr)}</b> are home to <b>{fmtPct(popBelow)}</b> of New Yorkers. Rides starting
            there are <b>{fmtPct(ridesBelow)}</b> of member e-bike rides and get <b className="text-cobalt">{fmtPct(savBelow)}</b> of the savings,{" "}
            {fmtMoney(perRideBelow)} a ride against {fmtMoney(perRideAbove)} in higher-income neighborhoods.
          </div>
          {threshold != null && (
            <button type="button" onClick={() => setThreshold(null)} className="mt-2 font-sans text-[12px] font-semibold text-cobalt hover:underline">
              Clear the highlight
            </button>
          )}
        </div>
      </div>

      <div className="mt-5 grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <div>
          <div className="font-sans text-[12.5px] font-semibold text-charcoal">By borough where the ride starts</div>
          <div className="mt-2 space-y-1.5">
            {d.boroughs.map((b) => (
              <div key={b.name} className="grid grid-cols-[84px_minmax(0,1fr)_44px] items-center gap-2 font-sans text-[12px]">
                <span className="text-charcoal">{b.name}</span>
                <div className="h-3 rounded-sm bg-slate-100">
                  <div className="h-3 rounded-sm" style={{ width: `${b.saving * 100}%`, background: C.mark }} />
                </div>
                <span className="tabular-nums text-cobalt">{fmtPct(b.saving)}</span>
              </div>
            ))}
          </div>
          <div className="mt-1 font-sans text-[11px] text-steel">Citi Bike has no stations on Staten Island.</div>
        </div>
        <div className="font-sans text-[12.5px] leading-snug text-charcoal">
          <Toggle label="Highlight stations near NYCHA" checked={showNycha} onChange={setShowNycha} />
          <p className="mt-2">
            Stations within a quarter mile of a NYCHA building are {fmtPct(d.nycha.stations)} of stations and get {fmtPct(d.nycha.saving)} of the savings.
          </p>
        </div>
      </div>
      <p className="mt-4 font-sans text-[12px] leading-snug text-steel">
        Savings are a year of 2025 member e-bike rides priced at today's rates against the deal ({fmtMillions(d.totalSaving)} in all), credited to the station
        where each ride started. A station's neighborhood tells you where riders start, not what they earn. Commuters riding home from Midtown count as
        Midtown. The other {fmtPct(d.nonResShare)} of savings start in parks and other places with no residents, which is why the curve stops short of 100%.
      </p>
    </Card>
  );
}

function fmtK(v: number) {
  return `$${Math.round(v / 1000)}K`;
}
