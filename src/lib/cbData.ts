// Module-cached loader for public/data/citi-bike-price-cap/*.json: one fetch per file per page, shared by every
// embed. Bump CB_DATA_VERSION whenever pipeline/07_export.py re-exports.
import { useEffect, useState } from "react";
import { CB_DATA, type DurationsFile, type LedgerFile, type MapFile } from "@/config/citiBikeCap";

export const CB_DATA_VERSION = 1;

const cache = new Map<string, Promise<unknown>>();
const resolved = new Map<string, unknown>();

function load<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    const p = fetch(`${CB_DATA}/${file}?v=${CB_DATA_VERSION}`)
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

export function useCbFile<T>(file: string): { data: T | null; error: string | null } {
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

export const useCbDurations = () => useCbFile<DurationsFile>("durations.json");
export const useCbMap = () => useCbFile<MapFile>("map.json");
export const useCbLedger = () => useCbFile<LedgerFile>("ledger.json");
