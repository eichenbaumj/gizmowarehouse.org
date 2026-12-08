import { useEffect, useState } from "react";
import { type ExplainData, dataUrl } from "@/config/stateBudgetSankey";

export type ExplainStatus =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; data: ExplainData };

// One fetch per state per page view, shared by the Sankey inspector, the ledger and the CSV export.
const cache = new Map<string, Promise<ExplainData>>();

export function loadExplain(abbr: string): Promise<ExplainData> {
  const key = abbr.toLowerCase();
  let p = cache.get(key);
  if (!p) {
    p = fetch(dataUrl(`explain/${key}.json`)).then((r) =>
      r.ok ? (r.json() as Promise<ExplainData>) : Promise.reject(new Error(`HTTP ${r.status}`)),
    );
    // A failed fetch is not cached, so the reader can retry.
    p.catch(() => cache.delete(key));
    cache.set(key, p);
  }
  return p;
}

/** Load a state's explanations once `enabled` turns true (first click), then keep them. */
export function useExplain(abbr: string, enabled: boolean): ExplainStatus & { retry: () => void } {
  const [state, setState] = useState<ExplainStatus>({ status: "idle" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    setState({ status: "idle" });
  }, [abbr]);
  useEffect(() => {
    if (!enabled || !abbr) return;
    let live = true;
    setState((s) => (s.status === "ready" && s.data.state === abbr.toUpperCase() ? s : { status: "loading" }));
    loadExplain(abbr)
      .then((data) => live && setState({ status: "ready", data }))
      .catch(() => live && setState({ status: "error" }));
    return () => {
      live = false;
    };
  }, [abbr, enabled, attempt]);
  return { ...state, retry: () => setAttempt((n) => n + 1) };
}
