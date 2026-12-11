// What states have done so far (<ihc-state-responses>): a table of the states that acted, like the paper's Figure 6,
// under a headline that counts states. Choosing a state (here or anywhere on the page) highlights its row. Replaced a
// sankey, then a stacked bar (2026-12-01): both divided by the state figures' sum, which runs above the national
// estimate, so shares of it overweighted the states that report far above the models.
import { useMemo } from "react";
import { IHC_COLORS as C, fmtPeople, type IhcState } from "@/config/immigrantCoverage";
import { useIhcStates } from "@/lib/ihcData";
import { setIhc, useIhc } from "@/lib/ihcState";
import { Card, Eyebrow, Skeleton, StatePicker } from "./IhcChrome";

type Group = "standing" | "by_mid_2027" | "no_end_date" | "short_of_coverage" | "nothing";

// Replacement coverage is shaded by how long the money lasts (darker = more durable); the rest keep the response
// colors the map uses. The two lighter cobalts sit under 3:1 contrast on white, so every segment is labeled in text.
const GROUPS: { key: Group; label: string; color: string }[] = [
  { key: "standing", label: "Standing program", color: C.covered },
  { key: "by_mid_2027", label: "Money runs out by mid-2027", color: "#7C7CEA" },
  { key: "no_end_date", label: "No published end date", color: "#B8B8F3" },
  { key: "short_of_coverage", label: "Help short of coverage", color: C.partial },
  { key: "nothing", label: "Nothing found", color: C.none },
];

/** "Paying to replace it" = state-funded coverage, the Basic Health Program route, and New Mexico's funded marketplace
 * coverage. Illinois's marketplace route carries no state coverage funding, so it counts as help short of coverage. */
function groupOf(s: IhcState): Group {
  const { key, horizon } = s.response;
  if (key === "nothing_found") return "nothing";
  const replacing = key === "state_funded" || key === "bhp_route" || (key === "marketplace_route" && horizon !== "none");
  if (!replacing) return "short_of_coverage";
  if (horizon === "standing") return "standing";
  if (horizon === "through_mid_2027" || horizon === "one_fiscal_year") return "by_mid_2027";
  return "no_end_date";
}

/** The table's funding label: the bar's wording for an unpublished end date, the data's label otherwise. */
function horizonText(s: IhcState): string {
  return s.response.horizon === "not_published" ? "No published end date" : s.response.horizonLabel;
}

/** True when a detail only repeats its label ("No state coverage funding" under "No coverage funding"). */
function sameWords(detail: string, label: string): boolean {
  const norm = (t: string) => t.toLowerCase().replace(/\bstate\s+/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  return norm(detail) === norm(label);
}

const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
const numWord = (n: number) => WORDS[n] ?? String(n);
const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
/** "New York and Oregon"; "California, New Mexico and Texas". */
function names(list: IhcState[]): string {
  const n = list.map((x) => x.name);
  return n.length <= 1 ? (n[0] ?? "none") : `${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}`;
}

export default function IhcStateResponses() {
  const { data: file } = useIhcStates();
  const s = useIhc();

  const L = useMemo(() => {
    if (!file) return null;
    const acted = [...file.states].filter((x) => x.response.key !== "nothing_found").sort((a, b) => b.people.estimate - a.people.estimate);
    const by = (g: Group) => acted.filter((x) => groupOf(x) === g);
    return { acted, standing: by("standing"), byMid: by("by_mid_2027"), noEnd: by("no_end_date"), short: by("short_of_coverage") };
  }, [file]);

  if (!file || !L) return <Card id="state-responses" loading><Skeleton h={420} /></Card>;

  const sel = file.states.find((x) => x.abbr === s.state) ?? null;
  // Counts of states, not shares of people: the state figures add up to more than the national estimate, so shares
  // of their sum would overweight the states that report far above the models.
  const paying = L.standing.length + L.byMid.length + L.noEnd.length;
  const present = GROUPS.filter((g) => g.key !== "nothing" && L.acted.some((x) => groupOf(x) === g.key));

  return (
    <Card id="state-responses">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Eyebrow anchor="state-responses">What states have done so far</Eyebrow>
        <StatePicker file={file} />
      </div>
      <div className="mt-3 font-serif text-[24px] font-bold leading-tight text-cobalt sm:text-[28px]">
        {cap(numWord(L.acted.length))} states in the paper's table had acted by mid-November, and {numWord(paying)} pay for replacement coverage. Only{" "}
        {names(L.standing)} {L.standing.length === 1 ? "runs a standing program" : "run standing programs"}; in {names(L.byMid)}, the money runs out by
        mid-2027.
      </div>
      <p className="mt-2 font-sans text-[13px] leading-snug text-steel">As of November 13, 2026, from the paper's table of state responses.</p>

      {sel && (
        <div className="mt-4 rounded-lg bg-vellum px-4 py-3 font-sans text-[13px] leading-snug text-charcoal">
          <b>{sel.name}</b>: about {fmtPeople(sel.people.estimate)} people ({sel.people.kind === "reported" ? "reported" : "17A estimate"}).{" "}
          {sel.response.key === "nothing_found" ? (
            <>No state action found as of November 13, 2026.</>
          ) : (
            <>
              {sel.response.detail}. {sel.response.horizonDetail}.
            </>
          )}
        </div>
      )}

      <div className="mt-5 flex flex-wrap gap-x-5 gap-y-1.5 font-sans text-[12px] text-charcoal">
        {present.map((g) => (
          <span key={g.key} className="flex items-center gap-1.5">
            <i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: g.color }} />
            {g.label}
          </span>
        ))}
      </div>

      {/* The states that acted */}
      <div className="mt-3">
        <div className="font-sans text-[12px] font-semibold text-charcoal">The {L.acted.length} states that acted, largest first</div>
        <div className="mt-2 hidden grid-cols-[8.5rem_8rem_1fr_1fr] gap-x-4 border-b-2 pb-1.5 font-sans text-[11px] font-semibold uppercase tracking-wide text-steel sm:grid" style={{ borderColor: C.cobalt }}>
          <span>State</span>
          <span className="text-right">People</span>
          <span>What it did</span>
          <span>How long the money lasts</span>
        </div>
        <ul>
          {L.acted.map((x) => {
            const g = GROUPS.find((gg) => gg.key === groupOf(x))!;
            const on = sel?.abbr === x.abbr;
            const range = x.people.low != null && x.people.high != null && x.people.low !== x.people.high;
            return (
              <li key={x.abbr} className="border-b border-slate-200">
                <button
                  type="button"
                  onClick={() => setIhc({ state: on ? "" : x.abbr, people: null, pmpm: null })}
                  aria-pressed={on}
                  className={
                    "grid w-full grid-cols-[1fr_auto] gap-x-4 gap-y-1 px-2 py-2.5 text-left font-sans transition-colors sm:grid-cols-[8.5rem_8rem_1fr_1fr] " +
                    (on ? "bg-vellum" : "hover:bg-slate-50")
                  }
                >
                  <span className="flex items-center gap-2 text-[14px] font-semibold text-charcoal">
                    <i className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: g.color }} />
                    {x.name}
                  </span>
                  <span className="text-right text-[13px] leading-tight text-charcoal">
                    <b className="tabular-nums">{fmtPeople(x.people.estimate)}</b>
                    <span className="block text-[11px] text-steel">
                      {x.people.kind === "reported" ? (range ? `reported ${fmtPeople(x.people.low!)} to ${fmtPeople(x.people.high!)}` : "reported") : "17A estimate"}
                    </span>
                  </span>
                  <span className="col-span-2 text-[12.5px] leading-snug text-charcoal sm:col-span-1">
                    <b>{x.response.label}.</b> <span className="text-charcoal/80">{x.response.detail}.</span>
                  </span>
                  <span className="col-span-2 text-[12.5px] leading-snug text-charcoal sm:col-span-1">
                    <b>{horizonText(x)}.</b>{" "}
                    {!sameWords(x.response.horizonDetail, x.response.horizonLabel) && <span className="text-charcoal/80">{x.response.horizonDetail}.</span>}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <p className="mt-2 font-sans text-[11.5px] leading-snug text-steel">
          Every other state: nothing found as of November 13, 2026. Click a row to load that state across the page.
        </p>
      </div>
    </Card>
  );
}
