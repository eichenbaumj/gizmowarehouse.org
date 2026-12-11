"""Stage 06: PUMA-to-county split factors and county nesting tags.

A PUMA's estimate is split across the counties it touches in proportion to
tract-level counts of noncitizens who entered in 2010 or later (B05005_006E).
Tracts nest in both PUMAs and counties, so they are exact building blocks;
they are used as weights only and never drawn. If a PUMA has no such
noncitizens at all, the split falls back to all noncitizens, then population.

Connecticut: the 2020 relationship file uses the old county codes, ACS 2024
uses planning regions (09110-09190), so the join is on state + 6-digit tract.
The only CT tract codes that repeat across old counties are 990000 and 990100
(Long Island Sound water tracts, population 0); populated CT tracts must match
100%, one to one.

Nesting tag per county:
  whole_pumas               every PUMA touching it lies entirely inside it
  inside_multi_county_puma  it touches one PUMA, and that PUMA spans other counties
  split                     anything else (several PUMAs, at least one shared)
"""
from __future__ import annotations

import json

import pandas as pd

import config as C

NC_COLS = ["B05005_006E", "B05005_011E", "B05005_016E", "B05005_021E"]


def tract_puma() -> pd.DataFrame:
    rel = pd.read_csv(C.RAW_GEO / "2020_Census_Tract_to_2020_PUMA.txt", dtype=str, encoding="utf-8-sig")
    rel = rel[rel.STATEFP.isin(C.STATES)].copy()
    acs = pd.read_parquet(C.RAW_ACS / "B05005_tract.parquet")
    acs["recent_nc"] = acs.B05005_006E.fillna(0)
    acs["nc"] = acs[NC_COLS].fillna(0).sum(axis=1)
    acs["pop"] = acs.B05005_001E.fillna(0)

    non = rel[rel.STATEFP != "09"].copy()
    non["geoid"] = non.STATEFP + non.COUNTYFP + non.TRACTCE
    m = non.merge(acs[["geoid", "recent_nc", "nc", "pop"]], on="geoid", how="left", indicator=True)
    missing = m[m._merge == "left_only"]
    m = m[m._merge == "both"].drop(columns="_merge")

    # Connecticut: state + 6-digit tract.
    ct_rel = rel[rel.STATEFP == "09"].copy()
    ct_acs = acs[acs.state == "09"].copy()
    ct_acs_pop = ct_acs[ct_acs["pop"] > 0]
    water = {"990000", "990100"}
    assert set(ct_rel.TRACTCE[ct_rel.TRACTCE.duplicated(keep=False)]) <= water
    assert set(ct_acs.tract[ct_acs.tract.duplicated(keep=False)]) <= water
    assert ct_acs.loc[ct_acs.tract.isin(water), "pop"].sum() == 0
    assert ct_acs_pop.tract.is_unique
    ct_rel_pop = ct_rel[~ct_rel.TRACTCE.isin(water)]
    ct = ct_rel_pop.merge(ct_acs_pop[["tract", "geoid", "recent_nc", "nc", "pop"]],
                          left_on="TRACTCE", right_on="tract", how="outer", indicator=True)
    # Match rate over populated ACS tracts (the ones that carry weight).
    ct_match = ct_acs_pop.tract.isin(ct.loc[ct._merge == "both", "TRACTCE"]).mean()
    unmatched_pop = ct.loc[ct._merge != "both", "pop"].fillna(0).sum()
    assert ct_match == 1.0 and unmatched_pop == 0 and ct.loc[ct._merge == "right_only"].empty, \
        f"Connecticut join: {ct_match:.4%} matched, unmatched population {unmatched_pop}"
    ct = ct[ct._merge == "both"].drop(columns=["_merge", "tract"])
    out = pd.concat([m, ct], ignore_index=True)
    out["county"] = out.geoid.str[:5]
    out["puma"] = out.PUMA5CE
    out["state"] = out.STATEFP.map(C.STATES)
    return out, missing, ct_match


def main() -> None:
    tp, missing, ct_match = tract_puma()
    # Tracts missing from the ACS table must sit in PUMAs wholly inside one county.
    pc = tp.groupby(["state", "puma"]).county.nunique()
    for _, r in missing.iterrows():
        st = C.STATES[r.STATEFP]
        assert pc.loc[(st, r.PUMA5CE)] == 1, f"missing tract {r.TRACTCE} sits in a multi-county PUMA"
    w = tp.groupby(["state", "puma", "county"])[["recent_nc", "nc", "pop"]].sum().reset_index()
    tot = w.groupby(["state", "puma"])[["recent_nc", "nc", "pop"]].transform("sum")
    basis = pd.Series("recent_nc", index=w.index)
    basis[tot.recent_nc == 0] = "nc"
    basis[(tot.recent_nc == 0) & (tot.nc == 0)] = "pop"
    w["basis"] = basis
    w["weight"] = [w.at[i, b] for i, b in zip(w.index, basis)]
    w["factor"] = w.weight / w.groupby(["state", "puma"]).weight.transform("sum")
    w = w.rename(columns={"county": "fips"})
    assert (w.groupby(["state", "puma"]).factor.sum().sub(1).abs() < 1e-9).all()

    # Nesting tags.
    p_ncounty = w.groupby(["state", "puma"]).fips.nunique().rename("p_ncounty")
    w = w.merge(p_ncounty, on=["state", "puma"])
    rows = []
    for fips, g in w.groupby("fips"):
        if (g.p_ncounty == 1).all():
            tag = "whole_pumas"
        elif len(g) == 1:
            tag = "inside_multi_county_puma"
        else:
            tag = "split"
        rows.append((fips, g.state.iloc[0], tag, len(g)))
    nest = pd.DataFrame(rows, columns=["fips", "state", "nesting", "n_pumas"])

    geo = json.loads(C.COUNTY_GEOJSON.read_text())
    names = {}
    for f in geo["features"]:
        p = f["properties"]
        fid = p.get("GEOID") or (p.get("STATEFP", "") + p.get("COUNTYFP", ""))
        names[fid] = p.get("NAMELSAD") or p.get("NAME")
    nest["name"] = nest.fips.map(names)
    geo_counties = {k for k in names if k[:2] in C.STATES}
    assert set(nest.fips) == geo_counties, (
        f"county sets differ: only in factors {sorted(set(nest.fips) - geo_counties)[:5]}, "
        f"only in geometry {sorted(geo_counties - set(nest.fips))[:5]}")

    w.to_csv(C.OUT / "puma_county_factors.csv", index=False)
    nest.to_csv(C.OUT / "county_nesting.csv", index=False)
    print(f"stage 06: {w[['state', 'puma']].drop_duplicates().shape[0]:,} PUMAs -> {len(nest):,} counties; "
          f"nesting {nest.nesting.value_counts().to_dict()}; CT populated-tract join {ct_match:.2%}; "
          f"split basis {w.groupby(['state', 'puma']).basis.first().value_counts().to_dict()}")


if __name__ == "__main__":
    main()
