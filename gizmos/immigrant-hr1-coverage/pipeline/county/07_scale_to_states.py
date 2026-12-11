"""Stage 07: county share of the state key x state total, with an uncertainty band.

State totals come from pipeline/inputs/state_counts.csv (maintained by the
main gizmo pipeline: the paper's reported or modeled count with its range).
They never change here; the key only decides where people are within a state.

Central (reported as P50): Tier 1, full-sample weights, state estimate.
Band: every replicate draw of every band spec (3 x 80 = 240 draws), each
scaled to a state total drawn from triangular(low, estimate, high). The same
total draw is used for every county of a state within a draw, so county
values stay consistent with one another. P10/P90 are the 10th/90th
percentiles; if the central value falls outside them the band is widened to
include it (counted and reported, never hidden).

Output: output/county_estimates_full.csv (internal, unsuppressed).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C

NAME_TO_ABBR = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
    "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
    "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
    "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}


def read_state_counts() -> pd.DataFrame:
    if not C.STATE_COUNTS_CSV.exists():
        raise SystemExit(f"STOP: {C.STATE_COUNTS_CSV} does not exist yet. It is written by the main gizmo "
                         "pipeline; stage 07 waits for it rather than inventing totals.")
    s = pd.read_csv(C.STATE_COUNTS_CSV, dtype=str)
    need = {"state", "estimate", "low", "high", "kind", "counts_what", "source"}
    missing = need - set(s.columns)
    if missing:
        raise SystemExit(f"STOP: state_counts.csv lacks columns {sorted(missing)}")
    st = s.state.str.strip()
    s["abbr"] = np.where(st.isin(C.ABBR_TO_FIPS), st, st.map(NAME_TO_ABBR))
    if s.abbr.isna().any():
        raise SystemExit(f"STOP: unrecognized states in state_counts.csv: {st[s.abbr.isna()].tolist()}")
    for c in ("estimate", "low", "high"):
        s[c] = pd.to_numeric(s[c].str.replace(",", ""), errors="coerce")
    if s.abbr.duplicated().any():
        raise SystemExit(f"STOP: duplicate states in state_counts.csv: {s.abbr[s.abbr.duplicated()].tolist()}")
    if s.estimate.isna().any():
        raise SystemExit(f"STOP: states without an estimate: {s.abbr[s.estimate.isna()].tolist()}")
    s["low"] = s.low.fillna(s.estimate)
    s["high"] = s.high.fillna(s.estimate)
    bad = s[(s.low > s.estimate) | (s.high < s.estimate)]
    if not bad.empty:
        raise SystemExit(f"STOP: low <= estimate <= high fails for {bad.abbr.tolist()}")
    return s.set_index("abbr")


def main() -> None:
    sc = read_state_counts()
    nest = pd.read_csv(C.OUT / "county_nesting.csv", dtype={"fips": str})
    draws = pd.read_parquet(C.OUT / "county_draws.parquet")
    draws["state"] = draws.fips.str[:2].map(C.STATES)
    no_total = sorted(set(draws.state) - set(sc.index))
    if no_total:
        print(f"  note: no state total for {no_total}; their counties carry no estimate")
    draws = draws[draws.state.isin(sc.index)]
    ssum = draws.groupby(["spec", "draw", "state"]).value.transform("sum")
    assert (ssum > 0).all(), "a state has zero key mass in some draw"
    draws["share"] = draws.value / ssum

    rng = np.random.default_rng(C.RANDOM_SEED + 7)
    band = draws[draws.spec.isin(C.BAND_SPECS) & (draws.draw > 0)].copy()
    keys = band[["spec", "draw"]].drop_duplicates().reset_index(drop=True)
    tot = []
    for abbr, r in sc.iterrows():
        lo, mode, hi = r.low, r.estimate, r.high
        t = rng.triangular(lo, mode, hi, len(keys)) if hi > lo else np.full(len(keys), mode)
        tot.append(keys.assign(state=abbr, total=t))
    tot = pd.concat(tot)
    band = band.merge(tot, on=["spec", "draw", "state"])
    band["est"] = band.share * band.total
    q = band.groupby("fips").est.quantile([0.10, 0.90]).unstack()
    q.columns = ["q10", "q90"]

    cen = draws[(draws.spec == C.SPEC_MAIN) & (draws.draw == 0)].copy()
    cen["central"] = cen.share * cen.state.map(sc.estimate)
    cen["central_low_total"] = cen.share * cen.state.map(sc.low)
    cen["central_high_total"] = cen.share * cen.state.map(sc.high)
    out = cen[["fips", "state", "share", "central", "central_low_total", "central_high_total"]].merge(
        q, left_on="fips", right_index=True, how="left")
    out["p50"] = out.central
    out["p10"] = np.minimum(out.q10, out.central)
    out["p90"] = np.maximum(out.q90, out.central)
    out["band_widened"] = (out.q10 > out.central) | (out.q90 < out.central)
    # Central values of every other spec, for sensitivity reporting.
    for spec in sorted(set(draws.spec) - {C.SPEC_MAIN}):
        d = draws[(draws.spec == spec) & (draws.draw == 0)]
        out = out.merge(d.assign(**{f"central_{spec}": d.share * d.state.map(sc.estimate)})
                        [["fips", f"central_{spec}"]], on="fips", how="left")
    out = out.merge(nest[["fips", "name", "nesting", "n_pumas"]], on="fips", how="left")
    out["state_kind"] = out.state.map(sc.kind)
    # Sums: counties reproduce the state total exactly (before rounding).
    chk = out.groupby("state").central.sum() - sc.estimate.reindex(out.state.unique())
    assert (chk.abs() < 1e-6 * sc.estimate.reindex(chk.index).clip(lower=1)).all(), chk
    out.to_csv(C.OUT / "county_estimates_full.csv", index=False)
    print(f"stage 07: {len(out):,} counties in {out.state.nunique()} states; "
          f"band widened to include the central value in {int(out.band_widened.sum())} counties")


if __name__ == "__main__":
    main()
