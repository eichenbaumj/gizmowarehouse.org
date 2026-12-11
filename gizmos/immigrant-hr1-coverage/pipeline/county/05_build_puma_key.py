"""Stage 05: key mass by PUMA, for every specification and replicate weight.

Person key weight (specification s, weight column w = PWGTP or PWGTPr):
  w x cohort_factor(YOEP) x h_s(group, YOEP) x eligibility x [screens]
Screens by spec:
  tier1, tier0, tier1_gross, no_fy25: noncitizen, YOEP 2012-2024, POVPIP <= 200
  hins4:    tier1 and HINS4 = 1 (reports Medicaid / means-tested coverage)
  pov138:   tier1 with POVPIP <= 138
  refugee_only (Gate B): noncitizen or naturalized, YOEP 2016-2024, h from
            refugee arrivals FY16-24, no income or eligibility rule
  baseline_lowinc_recent (Gate A): noncitizen, YOEP 2012-2024, POVPIP <= 200,
            plain weights, no h, no eligibility, no cohort factor
Rate bases (denominators for the Fay-Herriot rate): noncitizens for all specs
except refugee_only, whose base is the foreign-born (noncitizens + naturalized).

Output: output/puma_key.parquet, columns state, puma, spec, rep (0 = full
sample, 1-80 replicates), value; output/puma_base.parquet (same for bases,
plus unweighted respondent counts); output/group_mass.csv (national key mass
by spec and group, full sample, for the synthetic covariate).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from lib.key import assign_groups, cohort_factors, eligibility_weight

WCOLS = ["PWGTP"] + [f"PWGTP{i}" for i in range(1, C.N_REPLICATES + 1)]
SPECS = C.BAND_SPECS + C.SENSITIVITY_SPECS + C.GATE_SPECS


def load_ichia() -> pd.DataFrame:
    return pd.read_csv(C.OUT / "admin" / "ichia.csv", dtype={"state": str}).set_index("state")


def parent_limits() -> dict[str, float]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("medicaid_config", C.MEDICAID_CONFIG)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return {C.STATES[f]: float(v) for f, v in m.SECTION_1931_PARENT_THRESHOLD_PCT_FPL.items() if f in C.STATES}


def h_lookup(h: pd.DataFrame, spec: str, groups: np.ndarray, yoep: np.ndarray, col: str = "h") -> np.ndarray:
    hs = h[h.spec == spec]
    if col.startswith("share_"):
        comp = col.replace("share_", "num_")
        vals = np.where(hs.numerator > 0, hs[comp] / hs.numerator.where(hs.numerator > 0, 1), 0.0) * hs.h
    else:
        vals = hs[col]
    table = {(g, int(y)): v for g, y, v in zip(hs.group, hs.yoep, vals)}
    return np.array([table.get((g, int(y)), 0.0) for g, y in zip(groups, yoep)])


def multipliers(d: pd.DataFrame, abbr: str, h: pd.DataFrame, ichia, plim) -> dict[str, np.ndarray]:
    nc = (d.CIT == C.CIT_NONCITIZEN).to_numpy()
    fbn = d.CIT.isin([C.CIT_NONCITIZEN, C.CIT_NATURALIZED]).to_numpy()
    yo = d.YOEP.fillna(0).astype(int).to_numpy()
    pov = d.POVPIP.fillna(9999).to_numpy()
    in_win = (yo >= C.ENTRY_WINDOW[0]) & (yo <= C.ENTRY_WINDOW[1])
    cf = cohort_factors(d.YOEP)
    grp = d.group.to_numpy()
    elig = eligibility_weight(d, abbr, bool(ichia.loc[abbr, "child"]), bool(ichia.loc[abbr, "pregnant"]),
                              plim[abbr])
    base = nc & in_win & (pov <= C.KEY_POVPIP_MAX)
    m = {}
    for spec in ("tier1", "tier0", "tier1_gross", "no_fy25"):
        m[spec] = base * cf * h_lookup(h, spec, grp, yo) * elig
    # Tier 1 mass split by where h came from (refugee, parolee, asylee piece),
    # in proportion to each piece's share of the group-year numerator. Used
    # only to explain state figures (VALIDATION.md); they sum to tier1.
    for comp in ("refugee", "parolee", "asylee"):
        for sp in ("tier1", "tier1_gross"):
            m[f"{sp}_{comp}"] = base * cf * h_lookup(h, sp, grp, yo, f"share_{comp}") * elig
    m["hins4"] = m["tier1"] * (d.HINS4.to_numpy() == C.HINS4_YES)
    m["pov138"] = m["tier1"] * (pov <= 138)
    rwin = (yo >= C.GATE_B_ENTRY_WINDOW[0]) & (yo <= C.GATE_B_ENTRY_WINDOW[1])
    m["refugee_only"] = fbn * rwin * cf * h_lookup(h, "refugee_only", grp, yo)
    m["baseline_lowinc_recent"] = (base).astype(float)
    m["_base_nc"] = nc.astype(float)
    m["_base_fb"] = fbn.astype(float)
    return m


def main() -> None:
    h = pd.read_csv(C.OUT / "h_table.csv")
    ichia = load_ichia()
    plim = parent_limits()
    key_rows, base_rows, gm_rows, checks = [], [], [], []
    for fips, abbr in C.STATES.items():
        d = pd.read_parquet(C.OUT / "pums" / f"{abbr}.parquet")
        d["group"] = assign_groups(d).values
        m = multipliers(d, abbr, h, ichia, plim)
        W = d[WCOLS].to_numpy(dtype=float)                      # persons x 81
        puma = d.PUMA.to_numpy()
        pumas, inv = np.unique(puma, return_inverse=True)
        for spec, mult in m.items():
            contrib = W * mult[:, None]
            agg = np.zeros((len(pumas), W.shape[1]))
            np.add.at(agg, inv, contrib)
            target = base_rows if spec.startswith("_base") else key_rows
            name = spec.replace("_base_", "") if spec.startswith("_base") else spec
            for i, p in enumerate(pumas):
                for r in range(W.shape[1]):
                    target.append((abbr, p, name, r, agg[i, r]))
            if spec.startswith("_base"):
                n = np.bincount(inv, weights=(mult > 0).astype(float), minlength=len(pumas))
                for i, p in enumerate(pumas):
                    target.append((abbr, p, f"n_{name}", 0, n[i]))
            else:
                # Sum of w * m^2 (full sample): with the mass sum w * m it gives
                # q = mean contribution per unit of mass, which drives the
                # sampling variance of a sparse weighted rate (stage 06b).
                sq = np.bincount(inv, weights=W[:, 0] * mult ** 2, minlength=len(pumas))
                carriers = np.bincount(inv, weights=(mult > 0).astype(float), minlength=len(pumas))
                for i, p in enumerate(pumas):
                    target.append((abbr, p, f"{spec}__sq", 0, sq[i]))
                    target.append((abbr, p, f"{spec}__carriers", 0, carriers[i]))
                gsum = pd.Series(contrib[:, 0]).groupby(d.group.to_numpy()).sum()
                for g, v in gsum.items():
                    gm_rows.append((spec, abbr, g, v))
        # ICHIA check: no key mass under 19 in ICHIA-children states.
        if ichia.loc[abbr, "child"]:
            under = float((W[:, 0] * m["tier1"] * (d.AGEP.to_numpy() < 19)).sum())
            checks.append((abbr, under))
            assert under == 0, f"{abbr}: key mass under 19 in an ICHIA-children state"
        print(f"  {abbr}: {len(pumas)} PUMAs, tier1 mass {float((W[:, 0] * m['tier1']).sum()):,.0f}", flush=True)
    key = pd.DataFrame(key_rows, columns=["state", "puma", "spec", "rep", "value"])
    base = pd.DataFrame(base_rows, columns=["state", "puma", "spec", "rep", "value"])
    key.to_parquet(C.OUT / "puma_key.parquet", index=False)
    base.to_parquet(C.OUT / "puma_base.parquet", index=False)
    gm = pd.DataFrame(gm_rows, columns=["spec", "state", "group", "value"])
    gm.to_csv(C.OUT / "group_mass.csv", index=False)
    full = key[(key.rep == 0) & ~key.spec.str.contains("__")].groupby("spec").value.sum()
    print("stage 05: national key mass by spec (full sample):")
    print(full.round(0).to_string())
    print(f"  PUMAs: {key[['state', 'puma']].drop_duplicates().shape[0]:,}")


if __name__ == "__main__":
    main()
