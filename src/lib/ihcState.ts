// Page-wide scenario for the immigrant-hr1-coverage gizmo. Embeds are separate markdown components with no common
// React parent, so they share one small external store (useSyncExternalStore) instead of a context. The scenario
// mirrors into the URL query (replaceState, no history spam), so any setting is a link someone can send.
// Lives in src/lib, not a .tsx file, so exporting consts here doesn't break hot reload.

import { useEffect, useSyncExternalStore } from "react";
import { IHC, IHC_PUBLIC_URL, type Enrollment, type Years } from "@/config/immigrantCoverage";

/** Which retention reading the premium calculator uses: the Massachusetts curve at the chosen income (the authors'
 * method), or the top or bottom of the paper's range across studies. */
export type PremiumEdge = "curve" | "low" | "high";

export interface IhcScenario {
  state: string; // two-letter abbreviation, "" = not chosen
  people: number | null; // override of the state's count
  enrollment: Enrollment;
  enrollPct: number | null; // typed share who enroll, percent; replaces the enrollment default
  pmpm: number | null; // override of the state's monthly cost
  years: Years;
  growthPct: number; // yearly cost growth, percent: 4.4, 5 or 6.7
  adminPct: number | null; // override, percent of benefit cost
  ratePct: number; // provider rate, percent of Medicaid
  lowerCost: boolean;
  retroMonths: number;
  leavePct: number; // percent of enrollees regaining federal coverage each year
  premium: number;
  edge: PremiumEdge;
  incomeFpl: number; // enrollee income, percent of the 2026 poverty guideline
  hhSize: number; // household size for that guideline
  adverse: boolean;
  collect: number; // monthly cost of billing a paying member
}

export const IHC_DEFAULTS: IhcScenario = {
  state: "",
  people: null,
  enrollment: "auto",
  enrollPct: null,
  pmpm: null,
  years: 2,
  growthPct: 5,
  adminPct: null,
  ratePct: 100,
  lowerCost: false,
  retroMonths: 0,
  leavePct: 0,
  premium: 0,
  edge: "curve",
  incomeFpl: IHC.incomeFplDefault,
  hhSize: 1,
  adverse: false,
  collect: 0,
};

// Short URL keys. Only non-default values are written, so a fresh visit has a clean URL.
const KEYS: Record<keyof IhcScenario, string> = {
  state: "state",
  people: "people",
  enrollment: "enroll",
  enrollPct: "share",
  pmpm: "cost",
  years: "years",
  growthPct: "growth",
  adminPct: "admin",
  ratePct: "rate",
  lowerCost: "lower",
  retroMonths: "retro",
  leavePct: "leave",
  premium: "premium",
  edge: "edge",
  incomeFpl: "fpl",
  hhSize: "hh",
  adverse: "adverse",
  collect: "collect",
};

function parse(search: string): IhcScenario {
  const q = new URLSearchParams(search);
  const s: IhcScenario = { ...IHC_DEFAULTS };
  const n = (k: string) => {
    const v = q.get(k);
    if (v == null || v === "") return null;
    const x = Number(v);
    return Number.isFinite(x) ? x : null;
  };
  const st = q.get(KEYS.state);
  if (st && /^[A-Za-z]{2}$/.test(st)) s.state = st.toUpperCase();
  s.people = n(KEYS.people);
  if (q.get(KEYS.enrollment) === "reapply") s.enrollment = "reapply";
  const sh = n(KEYS.enrollPct);
  if (sh != null && sh >= 0 && sh <= 100) s.enrollPct = sh;
  s.pmpm = n(KEYS.pmpm);
  const y = n(KEYS.years);
  if (y != null && Number.isInteger(y) && y >= 1 && y <= IHC.yearsMax) s.years = y as Years;
  const g = n(KEYS.growthPct);
  if (g === 4.4 || g === 5 || g === 6.7) s.growthPct = g;
  s.adminPct = n(KEYS.adminPct);
  s.ratePct = n(KEYS.ratePct) ?? s.ratePct;
  s.lowerCost = q.get(KEYS.lowerCost) === "1";
  s.retroMonths = n(KEYS.retroMonths) ?? 0;
  s.leavePct = n(KEYS.leavePct) ?? 0;
  s.premium = n(KEYS.premium) ?? 0;
  const e = q.get(KEYS.edge);
  if (e === "low" || e === "high") s.edge = e;
  const f = n(KEYS.incomeFpl);
  if (f != null && f >= 25 && f <= 300) s.incomeFpl = f;
  const h = n(KEYS.hhSize);
  if (h != null && Number.isInteger(h) && h >= 1 && h <= 8) s.hhSize = h;
  s.adverse = q.get(KEYS.adverse) === "1";
  s.collect = n(KEYS.collect) ?? 0;
  return s;
}

function serialize(s: IhcScenario): URLSearchParams {
  const q = typeof window === "undefined" ? new URLSearchParams() : new URLSearchParams(window.location.search);
  (Object.keys(KEYS) as (keyof IhcScenario)[]).forEach((k) => {
    const v = s[k];
    const d = IHC_DEFAULTS[k];
    if (v === d || v === null) q.delete(KEYS[k]);
    else q.set(KEYS[k], typeof v === "boolean" ? (v ? "1" : "0") : String(v));
  });
  return q;
}

let current: IhcScenario | null = null;
const listeners = new Set<() => void>();

function get(): IhcScenario {
  if (current) return current;
  current = typeof window === "undefined" ? IHC_DEFAULTS : parse(window.location.search);
  return current;
}

export function setIhc(patch: Partial<IhcScenario>): void {
  current = { ...get(), ...patch };
  if (typeof window !== "undefined") {
    const q = serialize(current).toString();
    const url = `${window.location.pathname}${q ? `?${q}` : ""}${window.location.hash}`;
    try {
      window.history.replaceState(window.history.state, "", url);
    } catch {
      // Sandboxed previews can refuse history writes; the scenario still works in memory.
    }
  }
  listeners.forEach((l) => l());
}

export function resetIhc(keep: (keyof IhcScenario)[] = ["state"]): void {
  const s = get();
  const next: IhcScenario = { ...IHC_DEFAULTS };
  for (const k of keep) (next as any)[k] = s[k];
  setIhc(next);
}

function subscribe(l: () => void): () => void {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useIhc(): IhcScenario {
  return useSyncExternalStore(subscribe, get, () => IHC_DEFAULTS);
}

/** The scenario as a full URL, for "Copy link". */
export function ihcShareUrl(anchor?: string): string {
  if (typeof window === "undefined") return "";
  const q = serialize(get()).toString();
  return `${window.location.origin}${window.location.pathname}${q ? `?${q}` : ""}${anchor ? `#${anchor}` : ""}`;
}

/**
 * A clean link to one tool, with no scenario in it: the address the authors put in their PDF. On localhost it points
 * at the dev server; everywhere else (the live site, the review preview) at the public page.
 */
export function ihcToolUrl(anchor: string): string {
  const local = typeof window !== "undefined" && /^(localhost|127\.0\.0\.1|\[::1\])$/.test(window.location.hostname);
  return local ? `${window.location.origin}${window.location.pathname}#${anchor}` : `${IHC_PUBLIC_URL}#${anchor}`;
}

const anchored = new Set<string>();
/**
 * Land on a tool when the page opens at its #anchor. The embeds render after their data loads, and the ones above keep
 * changing height as they do, so the browser's own jump misses. Once the tool is ready this scrolls to it and holds it
 * in place while the layout settles (up to 3 seconds), letting go the moment the reader scrolls, clicks or types.
 */
export function useIhcAnchor(id: string | undefined, ready: boolean): void {
  useEffect(() => {
    if (!id || !ready || typeof window === "undefined" || anchored.has(id)) return;
    if (decodeURIComponent(window.location.hash.slice(1)) !== id) return;
    const el = document.getElementById(id);
    if (!el) return;
    anchored.add(id);
    const go = () => el.scrollIntoView({ block: "start" });
    go();
    const events = ["wheel", "touchstart", "keydown", "mousedown"] as const;
    let done = false;
    const stop = () => {
      if (done) return;
      done = true;
      ro?.disconnect();
      clearTimeout(timer);
      events.forEach((e) => window.removeEventListener(e, stop));
    };
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => !done && go());
    ro?.observe(document.body);
    const timer = setTimeout(stop, 3000);
    events.forEach((e) => window.addEventListener(e, stop, { passive: true }));
    return () => {
      // An unmount before the hold ends (React's dev double-mount) leaves the anchor free for the next mount.
      if (!done) anchored.delete(id);
      stop();
    };
  }, [id, ready]);
}

/** Scroll to an embed and optionally set part of the scenario (the "Try it" buttons). */
export function ihcTry(anchor: string, patch: Partial<IhcScenario> = {}): void {
  setIhc(patch);
  if (typeof document === "undefined") return;
  document.getElementById(anchor)?.scrollIntoView({ behavior: "smooth", block: "start" });
}
