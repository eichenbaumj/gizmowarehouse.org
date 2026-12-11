"""Stage 02: ACS 2020-2024 tract and county tables, and the tract-to-PUMA file.

- B05005 (year of entry by citizenship), tracts, counties, states.
- B05006 (place of birth for the foreign-born), tracts and counties.
- 2020 Census tract to 2020 PUMA relationship file.

Writes raw/acs/{B05005,B05006}_{tract,county,state}.parquet and
raw/geo/2020_Census_Tract_to_2020_PUMA.txt. The Census key is CENSUS_API_KEY
in the repo-root .env.local. If the API is blocked here, Joe runs this stage
locally (python 02_fetch_acs_geo.py) and the rest of the pipeline picks it up.
"""
from __future__ import annotations

import json
import os
import time

import pandas as pd
import requests

import config as C
from lib.download import download


def api_key() -> str:
    for line in C.ENV_FILE.read_text().splitlines():
        if line.startswith("CENSUS_API_KEY"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("CENSUS_API_KEY not found in .env.local")


def variables(group: str) -> list[str]:
    p = C.RAW_ACS / f"{group}_vars.json"
    if not p.exists():
        r = requests.get(f"{C.ACS_API}/groups/{group}.json", timeout=60)
        r.raise_for_status()
        p.write_text(r.text)
    v = json.loads(p.read_text())["variables"]
    return sorted(k for k in v if k.startswith(group + "_") and k.endswith("E"))


def get(vars_: list[str], geo_for: str, geo_in: str | None, key: str) -> pd.DataFrame:
    out = None
    for i in range(0, len(vars_), 45):
        chunk = vars_[i:i + 45]
        params = {"get": ",".join(chunk), "for": geo_for, "key": key}
        if geo_in:
            params["in"] = geo_in
        for attempt in range(5):
            try:
                r = requests.get(C.ACS_API, params=params, timeout=180)
                if r.status_code == 200:
                    break
                err = f"HTTP {r.status_code}: {r.text[:200]}"
            except requests.RequestException as e:
                err = str(e)
            time.sleep(2 ** attempt)
        else:
            raise RuntimeError(f"Census API failed for {geo_for} in {geo_in}: {err}")
        rows = r.json()
        df = pd.DataFrame(rows[1:], columns=rows[0])
        geo_cols = [c for c in df.columns if c not in chunk]
        for c in chunk:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        out = df if out is None else out.merge(df, on=geo_cols, how="outer", validate="1:1")
    return out


def fetch_tables(key: str) -> None:
    for group in ("B05005", "B05006"):
        vs = variables(group)
        dest = C.RAW_ACS / f"{group}_tract.parquet"
        if not dest.exists():
            parts = []
            for fips, abbr in C.STATES.items():
                part_p = C.RAW_ACS / "by_state" / f"{group}_{fips}.parquet"
                if part_p.exists():
                    parts.append(pd.read_parquet(part_p))
                    continue
                part_p.parent.mkdir(parents=True, exist_ok=True)
                df = get(vs, "tract:*", f"state:{fips} county:*", key)
                df.to_parquet(part_p, index=False)
                parts.append(df)
                print(f"  {group} tracts {abbr}: {len(df):,}", flush=True)
            t = pd.concat(parts, ignore_index=True)
            t["geoid"] = t.state + t.county + t.tract
            assert t.geoid.is_unique
            t.to_parquet(dest, index=False)
        dest = C.RAW_ACS / f"{group}_county.parquet"
        if not dest.exists():
            df = get(vs, "county:*", None, key)
            df = df[df.state.isin(C.STATES)]
            df["fips"] = df.state + df.county
            df.to_parquet(dest, index=False)
            print(f"  {group} counties: {len(df):,}")
        dest = C.RAW_ACS / f"{group}_puma.parquet"
        if not dest.exists():
            parts = []
            for fips in C.STATES:
                parts.append(get(vs, "public use microdata area:*", f"state:{fips}", key))
            df = pd.concat(parts, ignore_index=True)
            df = df.rename(columns={"public use microdata area": "puma"})
            df.to_parquet(dest, index=False)
            print(f"  {group} PUMAs: {len(df):,}")
        dest = C.RAW_ACS / f"{group}_state.parquet"
        if not dest.exists():
            df = get(vs, "state:*", None, key)
            df = df[df.state.isin(C.STATES)]
            df.to_parquet(dest, index=False)


def main() -> None:
    C.RAW_ACS.mkdir(parents=True, exist_ok=True)
    C.RAW_GEO.mkdir(parents=True, exist_ok=True)
    download(C.TRACT_PUMA_URL, C.RAW_GEO / "2020_Census_Tract_to_2020_PUMA.txt")
    fetch_tables(api_key())
    t = pd.read_parquet(C.RAW_ACS / "B05005_tract.parquet")
    c = pd.read_parquet(C.RAW_ACS / "B05005_county.parquet")
    pu = pd.read_parquet(C.RAW_ACS / "B05005_puma.parquet")
    rel = pd.read_csv(C.RAW_GEO / "2020_Census_Tract_to_2020_PUMA.txt", dtype=str, encoding="utf-8-sig")
    rel = rel[rel.STATEFP.isin(C.STATES)]
    # Consistency: tract sums equal the county table, except in counties where
    # the ACS API publishes fewer tracts than the 2020 relationship file lists
    # (found 2026-11-30: 14 Suffolk County NY tracts, about 35,000 people, are
    # in the county total but absent from the tract table). Those gaps are
    # logged; stage 06 asserts they sit inside single-county PUMAs.
    tc = t.groupby(t.state + t.county).B05005_001E.sum()
    m = c.set_index("fips").B05005_001E
    diff = (tc.reindex(m.index) - m)
    rel_g = rel.STATEFP + rel.COUNTYFP + rel.TRACTCE
    missing = rel[(rel.STATEFP != "09") & ~rel_g.isin(t.geoid)]
    gap_counties = set(missing.STATEFP + missing.COUNTYFP)
    bad = diff[(diff != 0) & ~diff.index.isin(gap_counties)]
    pd.DataFrame({"fips": diff[diff != 0].index, "tract_minus_county_pop": diff[diff != 0].values}
                 ).to_csv(C.RAW_ACS / "tract_gaps.csv", index=False)
    missing.to_csv(C.RAW_ACS / "tracts_missing_from_acs.csv", index=False)
    print(f"stage 02: {len(t):,} tracts, {len(c):,} counties, {len(pu):,} PUMAs; "
          f"{len(missing)} relationship-file tracts absent from the ACS tract table "
          f"(counties {sorted(gap_counties)}), population gap {-diff.sum():,.0f}")
    assert bad.empty, f"tract sums disagree with county table outside known gaps: {bad.to_dict()}"


if __name__ == "__main__":
    main()
