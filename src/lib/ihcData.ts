// Module-cached loader for the immigrant-hr1-coverage JSON (public/data/immigrant-hr1-coverage/). One fetch per
// file per page, shared by every embed. DATA_VERSION busts browser caches when the pipeline re-exports.
import { useEffect, useState } from "react";
import { IHC, IHC_DATA, type CoverageInputs, type IhcState, type IhcStatesFile, type PremiumCurveFile } from "@/config/immigrantCoverage";
import type { IhcScenario } from "@/lib/ihcState";

export const IHC_DATA_VERSION = 1;

const cache = new Map<string, Promise<unknown>>();
const resolved = new Map<string, unknown>();

function load<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    const base = typeof window !== "undefined" && (window as any).__IHC_DATA_BASE__ ? (window as any).__IHC_DATA_BASE__ : IHC_DATA;
    const p = fetch(`${base}/${file}?v=${IHC_DATA_VERSION}`)
      .then((r) => {
        if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`);
        return r.json();
      })
      .then((j) => {
        resolved.set(file, j);
        return j;
      });
    cache.set(file, p);
  }
  return cache.get(file) as Promise<T>;
}

export function useIhcFile<T>(file: string): { data: T | null; error: string | null } {
  const [data, setData] = useState<T | null>((resolved.get(file) as T) ?? null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (data) return;
    let live = true;
    load<T>(file).then((d) => live && setData(d)).catch((e) => live && setError(String(e)));
    return () => {
      live = false;
    };
  }, [file, data]);
  return { data, error };
}

export const useIhcStates = () => useIhcFile<IhcStatesFile>("states.json");
export const useIhcCurve = () => useIhcFile<PremiumCurveFile>("premium_curve.json");

/** The paper's Figure 4 example, used before a state is chosen. */
export const EXAMPLE_STATE = {
  abbr: "",
  name: "An example state",
  people: { estimate: 5000, low: null, high: null, kind: "modeled" as const, countsWhat: "illustrative", note: "", source: "WIP paper Fig. 4" },
  // $800 with the same 4.4% / 6.7% trend band the state benchmarks carry: 800 x (1.044/1.05)^4, 800 x (1.067/1.05)^4.
  pmpm: { mid: 800, low: 775, high: 853, basis: "new_adult" as const, fy2023Annual: 0 },
};

export function findState(file: IhcStatesFile | null, abbr: string): IhcState | null {
  if (!file || !abbr) return null;
  return file.states.find((s) => s.abbr === abbr) ?? null;
}

/** One derivation of calculator inputs from the page scenario, shared by both calculators so they never disagree. */
export function deriveCoverageInputs(file: IhcStatesFile | null, s: IhcScenario): { st: IhcState | null; inputs: CoverageInputs; usingStatePeople: boolean; usingStateCost: boolean } {
  const st = findState(file, s.state);
  const base = st ?? EXAMPLE_STATE;
  const people = s.people ?? base.people.estimate;
  const pmpm = s.pmpm ?? base.pmpm.mid;
  const usingStatePeople = s.people == null;
  const usingStateCost = s.pmpm == null;
  const inputs: CoverageInputs = {
    people,
    peopleLow: usingStatePeople ? base.people.low : null,
    peopleHigh: usingStatePeople ? base.people.high : null,
    enrollment: s.enrollment,
    takeupOverride: s.enrollPct != null ? s.enrollPct / 100 : null,
    pmpm,
    pmpmLow: usingStateCost ? base.pmpm.low : pmpm * (base.pmpm.low / base.pmpm.mid),
    pmpmHigh: usingStateCost ? base.pmpm.high : pmpm * (base.pmpm.high / base.pmpm.mid),
    years: s.years,
    trend: s.growthPct / 100,
    adminShare: s.adminPct != null ? s.adminPct / 100 : IHC.adminShare,
    providerRate: s.ratePct / 100,
    lowerCost: s.lowerCost,
    retroMonths: s.retroMonths,
    leavePerYear: s.leavePct / 100,
  };
  return { st, inputs, usingStatePeople, usingStateCost };
}
