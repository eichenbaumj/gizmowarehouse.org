"""Stage 09: outputs in the front end's format (output contract). Since 2026-12-01 they stay in output/published/;
the county view is not on the page.

public/data/immigrant-hr1-coverage/
  county-values.json      array of {fips, state, name, p10, p50, p90, nesting,
                          confidence, suppressed, shown}
                          values rounded to the nearest 10; suppressed counties
                          (P50 < 50) carry null values; `shown` says whether
                          the county view may draw the county (false when Gate B
                          failed and the county is not made of whole PUMAs).
  validation-summary.json gates, decision (default view), labels for the UI
  county-estimates.csv    the same, for download, with the state total it was scaled to
  county-geometry.geojson lon/lat county outlines (cb_2024, 1:500k), simplified as a
                          coverage so neighbouring counties keep shared edges;
                          properties fips, state, name only
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import config as C


def r10(x):
    return None if pd.isna(x) else int(round(float(x) / 10.0) * 10)


def geometry() -> dict:
    import geopandas as gpd
    import shapely
    g = gpd.read_file(C.COUNTY_GEOJSON)
    g = g[g.STATEFP.isin(C.STATES)][["GEOID", "STUSPS", "NAMELSAD", "geometry"]].reset_index(drop=True)
    geoms = shapely.make_valid(g.geometry.values)
    simp = shapely.coverage_simplify(geoms, tolerance=0.02)  # degrees, about 2 km
    g["geometry"] = shapely.set_precision(simp, 0.001)  # about 100 m
    assert not shapely.is_empty(g.geometry.values).any() and shapely.is_valid(g.geometry.values).all()
    g = g.rename(columns={"GEOID": "fips", "STUSPS": "state", "NAMELSAD": "name"})
    gj = json.loads(g.to_json(drop_id=True))
    return gj


def main() -> None:
    est = pd.read_csv(C.OUT / "county_estimates_full.csv", dtype={"fips": str})
    res = json.loads((C.OUT / "validation_results.json").read_text())
    dec = res["decision"]
    adequate = set(res["gate_c"]["adequate_fips"])
    est["suppressed"] = est.p50 < C.SUPPRESS_P50_BELOW
    est["confidence"] = np.where(est.fips.isin(adequate), "adequate", "low")
    est["shown"] = (dec["county_view_shows"] == "all") | (est.nesting == "whole_pumas")

    vals = []
    for r in est.sort_values("fips").itertuples():
        sup = bool(r.suppressed)
        vals.append({"fips": r.fips, "state": r.state, "name": r.name,
                     "p10": None if sup else r10(r.p10), "p50": None if sup else r10(r.p50),
                     "p90": None if sup else r10(r.p90), "nesting": r.nesting,
                     "confidence": r.confidence, "suppressed": sup, "shown": bool(r.shown)})
    C.PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    (C.PUBLIC_DIR / "county-values.json").write_text(json.dumps(vals, separators=(",", ":")))

    sc = pd.read_csv(C.STATE_COUNTS_CSV, dtype=str)
    csv = est.sort_values("fips").assign(
        county=est.name,
        estimate=[None if s else r10(v) for s, v in zip(est.suppressed, est.p50)],
        low=[None if s else r10(v) for s, v in zip(est.suppressed, est.p10)],
        high=[None if s else r10(v) for s, v in zip(est.suppressed, est.p90)],
        state_total=est.state.map(sc.set_index("state").estimate),
        state_total_kind=est.state_kind,
        shown_in_county_view=est.shown)
    csv[["fips", "state", "county", "estimate", "low", "high", "confidence", "suppressed", "nesting",
         "shown_in_county_view", "state_total", "state_total_kind"]].to_csv(
        C.PUBLIC_DIR / "county-estimates.csv", index=False)

    a, b, c, d = res["gate_a"], res["gate_b"], res["gate_c"], res["gate_d"]
    summary = {
        "run_date": res["run_date"], "vintage": f"ACS {C.VINTAGE} 5-year",
        "default_view": dec["default_view"], "county_toggle": dec["county_toggle"],
        "county_view_shows": dec["county_view_shows"], "suppress_p50_below": C.SUPPRESS_P50_BELOW,
        "gates": {
            "A_between_states": {"status": a["status"], "passed": a["passed"]},
            "B_within_states": {"status": b["status"], "passed": b["passed"],
                                "states_scored": [s for s, v in b.get("states", {}).items() if v.get("evaluated")]},
            "C_precision": {"share_of_people_in_adequate_counties": round(c["share_of_people_in_adequate_counties"], 3),
                            "threshold": C.DECISION_ADEQUATE_SHARE_MIN, "passed": c["passes_75pct_rule"]},
            "D_known_concentrations": {"share_in_top3": round(d["share_in_top"], 3), "passed": d["passed"]},
        },
        "counts": {"counties": len(est), "suppressed": int(est.suppressed.sum()),
                   "adequate": int((est.confidence == "adequate").sum()), "shown": int(est.shown.sum())},
        "labels": {
            "modeled": "County figures are modeled. Census does not record refugee or asylee status.",
            "state_view_reason": None if dec["default_view"] == "county" else
            "County estimates did not pass every pre-registered check, so the state view is the default.",
            "hollow": "Hollow counties have wide uncertainty.",
            "suppressed": f"Counties under {C.SUPPRESS_P50_BELOW} people are not shown.",
        },
        "prereg_sha256": res["prereg_sha256"],
    }
    (C.PUBLIC_DIR / "validation-summary.json").write_text(json.dumps(summary, indent=1))

    gj = geometry()
    (C.PUBLIC_DIR / "county-geometry.geojson").write_text(json.dumps(gj, separators=(",", ":")))
    sizes = {p.name: p.stat().st_size for p in C.PUBLIC_DIR.iterdir()
             if p.name in ("county-values.json", "validation-summary.json", "county-estimates.csv",
                           "county-geometry.geojson")}
    print(f"stage 09: wrote {', '.join(f'{k} ({v / 1e6:.2f} MB)' for k, v in sizes.items())}")


if __name__ == "__main__":
    main()
