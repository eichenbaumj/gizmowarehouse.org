// Page-wide state for the Citi Bike cap gizmo (DRAFT). Embeds are separate markdown components with no common React
// parent, so they share one small external store (useSyncExternalStore), mirrored into the URL query so any
// calculator setting is a link someone can send. Same pattern as src/lib/ihcState.ts.
import { useSyncExternalStore } from "react";

export interface CbScenario {
  snapOrNycha: boolean; // Reduced Fare eligible: SNAP, NYCHA, or a participating credit union
  rides: number;
  avgMinutes: number;
  ebikePct: number; // 0..100
  crosses: boolean;
  sameLength: boolean;
}

export const CB_DEFAULTS: CbScenario = {
  snapOrNycha: false,
  rides: 150,
  avgMinutes: 14,
  ebikePct: 70,
  crosses: false,
  sameLength: false,
};

const KEYS: Record<keyof CbScenario, string> = {
  snapOrNycha: "snap",
  rides: "rides",
  avgMinutes: "min",
  ebikePct: "ebike",
  crosses: "bridge",
  sameLength: "same",
};

function clamp(v: number, lo: number, hi: number) {
  return Math.min(hi, Math.max(lo, v));
}

function parse(search: string): CbScenario {
  const q = new URLSearchParams(search);
  const s: CbScenario = { ...CB_DEFAULTS };
  const n = (k: string) => {
    const v = q.get(k);
    if (v == null || v === "") return null;
    const x = Number(v);
    return Number.isFinite(x) ? x : null;
  };
  s.snapOrNycha = q.get(KEYS.snapOrNycha) === "1";
  s.rides = clamp(Math.round(n(KEYS.rides) ?? s.rides), 0, 3000);
  s.avgMinutes = clamp(n(KEYS.avgMinutes) ?? s.avgMinutes, 1, 90);
  s.ebikePct = clamp(n(KEYS.ebikePct) ?? s.ebikePct, 0, 100);
  s.crosses = q.get(KEYS.crosses) === "1";
  s.sameLength = q.get(KEYS.sameLength) === "1";
  return s;
}

function serialize(s: CbScenario): URLSearchParams {
  const q = typeof window === "undefined" ? new URLSearchParams() : new URLSearchParams(window.location.search);
  (Object.keys(KEYS) as (keyof CbScenario)[]).forEach((k) => {
    const v = s[k];
    if (v === CB_DEFAULTS[k]) q.delete(KEYS[k]);
    else q.set(KEYS[k], typeof v === "boolean" ? (v ? "1" : "0") : String(v));
  });
  return q;
}

let current: CbScenario | null = null;
const listeners = new Set<() => void>();

function get(): CbScenario {
  if (current) return current;
  current = typeof window === "undefined" ? CB_DEFAULTS : parse(window.location.search);
  return current;
}

export function setCb(patch: Partial<CbScenario>): void {
  current = { ...get(), ...patch };
  if (typeof window !== "undefined") {
    const q = serialize(current).toString();
    try {
      window.history.replaceState(window.history.state, "", `${window.location.pathname}${q ? `?${q}` : ""}${window.location.hash}`);
    } catch {
      // Sandboxed previews can refuse history writes; the state still works in memory.
    }
  }
  listeners.forEach((l) => l());
}

export function resetCb(): void {
  setCb({ ...CB_DEFAULTS });
}

function subscribe(l: () => void): () => void {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useCb(): CbScenario {
  return useSyncExternalStore(subscribe, get, () => CB_DEFAULTS);
}

export function cbShareUrl(anchor?: string): string {
  if (typeof window === "undefined") return "";
  const q = serialize(get()).toString();
  return `${window.location.origin}${window.location.pathname}${q ? `?${q}` : ""}${anchor ? `#${anchor}` : ""}`;
}
