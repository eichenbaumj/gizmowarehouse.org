"""Stage 04: h, the share of each group's recent noncitizen stock that is
humanitarian and not yet a green-card holder, by entry year.

Inputs
  output/admin/flows.csv   (stage 03): group, flow, fiscal_year, value
  output/pums/*.parquet    (stage 01)
Output
  output/h_table.csv: spec, group, yoep, h, h_uncapped, numerator, stock

Tier 1, for group g and entry year y (2012-2024):
  h = min(1, h_ref(y) + h_par(y) + h_asy)
  h_ref(y)  refugee piece, y in 2021-2024 only. Numerator: refugee arrivals in
            FY y still not LPR (refugee_net, netted first-in-first-out against
            combined refugee + asylee green cards; see lib/admin_flows.py).
            FY2025 arrivals (after the ACS
            window) are added to the 2024 slot: they are placed where the
            group's 2024 entrants live (the post-2024 arrivals rule).
  h_par(y)  special humanitarian parolees (OAW Afghans 2021-2022; Ukrainians
            paroled Feb 2022-Sep 2024), net of those known to have adjusted,
            spread over the parole window in proportion to the ACS stock.
  h_asy     asylum grants FY2012-2024 still not LPR (asylum_net), spread
            evenly over entry years 2012-2024 (YOEP is the year of entry, not of
            the grant). Afghan grants FY2022-2024 are left out: they are mostly
            OAW parolees already counted in h_par.
  Denominator: ACS noncitizen stock of the group by YOEP, cohort-reweighted
  (config.cohort_factor) so 2023-2024 entrants are not undercounted.
Cuban, Haitian and COFA groups have h = 0 (they keep eligibility). SIVs are
not in any numerator (LPRs on arrival).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from lib.key import assign_groups, cohort_factors

YEARS = list(range(C.ENTRY_WINDOW[0], C.ENTRY_WINDOW[1] + 1))
U4U_RULE_USED: list = []
PAROLE_WINDOWS = {"parolee_oaw": ("AFG", (2021, 2022)), "parolee_u4u": ("UKR", (2022, 2024))}


def stocks() -> pd.DataFrame:
    rows = []
    for abbr in C.STATES.values():
        d = pd.read_parquet(C.OUT / "pums" / f"{abbr}.parquet",
                            columns=["CIT", "YOEP", "POBP", "ANC1P", "ANC2P", "LANP", "PWGTP"])
        d = d[d.CIT.isin([C.CIT_NONCITIZEN, C.CIT_NATURALIZED]) & d.YOEP.between(2000, C.ENTRY_WINDOW[1])]
        d = d.assign(group=assign_groups(d).values, w=d.PWGTP * cohort_factors(d.YOEP))
        d["yoep"] = d.YOEP.astype(int)
        g = d.groupby(["group", "yoep", "CIT"]).w.sum().reset_index()
        rows.append(g)
    s = pd.concat(rows).groupby(["group", "yoep", "CIT"]).w.sum().unstack("CIT", fill_value=0)
    s.columns = ["fb_naturalized" if c == C.CIT_NATURALIZED else "noncitizen" for c in s.columns]
    s["foreign_born"] = s.sum(axis=1)
    return s.reset_index()


def flow(fl: pd.DataFrame, g: str, name: str, fys: tuple[int, int] | None = None) -> pd.Series:
    x = fl[(fl.group == g) & (fl.flow == name)]
    if fys:
        x = x[x.fiscal_year.between(*fys)]
    return x.groupby("fiscal_year").value.sum() if fys else x.value


def build(fl: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    groups = [g["id"] for g in C.GROUPS] + [C.OTHER_GROUP]
    out = []
    for g in groups:
        sg = st[st.group == g].set_index("yoep")
        nc = sg.noncitizen.reindex(range(2000, 2025), fill_value=0.0)
        fb = sg.foreign_born.reindex(range(2000, 2025), fill_value=0.0)
        if g in C.KEEPS_ELIGIBILITY:
            for spec in ("tier1", "tier1_gross", "no_fy25", "refugee_only"):
                for y in YEARS if spec != "refugee_only" else range(C.GATE_B_ENTRY_WINDOW[0], C.GATE_B_ENTRY_WINDOW[1] + 1):
                    out.append(dict(spec=spec, group=g, yoep=y, h=0.0, h_uncapped=0.0, numerator=0.0,
                                    stock=float(nc[y] if spec != "refugee_only" else fb[y])))
            continue
        arr = flow(fl, g, "refugee_arrivals", (2012, 2025)).to_dict()
        net = flow(fl, g, "refugee_net", (2012, 2024)).to_dict()
        fy25 = arr.get(2025, 0.0)
        asy_net = flow(fl, g, "asylum_net", C.ASYLUM_FY).sum()
        stock_window = nc[YEARS].sum()
        h_asy = asy_net / stock_window if stock_window > 0 else 0.0
        asy_gross = flow(fl, g, "asylum_grants", C.ASYLUM_FY)
        if g == "AFG":
            asy_gross = asy_gross[asy_gross.index < 2022]
        h_asy_gross = asy_gross.sum() / stock_window if stock_window > 0 else 0.0

        par_num = {}
        par_gross = {}
        for pname, (pg, (y0, y1)) in PAROLE_WINDOWS.items():
            if pg != g:
                continue
            gross = flow(fl, g, pname).sum()
            if gross == 0 and pname == "parolee_u4u":
                # No official count of Ukrainian humanitarian parolees was
                # obtainable (raw/manual/README.md). Rule used until one is saved:
                # Ukrainian noncitizens who entered 2022-2024 are taken to be
                # humanitarian parolees (h = 1), as in Tier 0.
                for y in range(y0, y1 + 1):
                    par_num[y] = par_num.get(y, 0.0) + nc[y]
                    par_gross[y] = par_gross.get(y, 0.0) + nc[y]
                U4U_RULE_USED.append(True)
                continue
            adj_p = flow(fl, g, pname + "_adjusted").sum()
            sw = nc[list(range(y0, y1 + 1))]
            for y in range(y0, y1 + 1):
                share = sw[y] / sw.sum() if sw.sum() > 0 else 0.0
                par_num[y] = par_num.get(y, 0.0) + max(0.0, gross - adj_p) * share
                par_gross[y] = par_gross.get(y, 0.0) + gross * share

        for spec in ("tier1", "tier1_gross", "no_fy25"):
            for y in YEARS:
                if y >= C.REFUGEE_ENTRY_WINDOW[0]:
                    if spec == "tier1_gross":
                        r = arr.get(y, 0.0) + (fy25 if y == 2024 else 0.0)
                        p = par_gross.get(y, 0.0)
                    else:
                        r = net.get(y, 0.0) + (fy25 if (y == 2024 and spec != "no_fy25") else 0.0)
                        p = par_num.get(y, 0.0)
                else:
                    r, p = 0.0, 0.0
                a_part = (h_asy_gross if spec == "tier1_gross" else h_asy) * nc[y]
                num = r + p + a_part
                hu = num / nc[y] if nc[y] > 0 else 0.0
                out.append(dict(spec=spec, group=g, yoep=y, h=min(1.0, hu), h_uncapped=hu,
                                numerator=num, stock=float(nc[y]),
                                num_refugee=r, num_parolee=p, num_asylee=a_part))
        for y in range(C.GATE_B_ENTRY_WINDOW[0], C.GATE_B_ENTRY_WINDOW[1] + 1):
            num = arr.get(y, 0.0)
            hu = num / fb[y] if fb[y] > 0 else 0.0
            out.append(dict(spec="refugee_only", group=g, yoep=y, h=min(1.0, hu), h_uncapped=hu,
                            numerator=num, stock=float(fb[y])))
    h = pd.DataFrame(out)
    # Tier 0: yes/no list.
    t0 = h[h.spec == "tier1"].copy()
    t0["spec"] = "tier0"
    t0["h"] = t0.group.isin(C.TIER0_YES).astype(float)
    t0["h_uncapped"] = t0.h
    t0["numerator"] = t0.h * t0.stock
    return pd.concat([h, t0], ignore_index=True)


def main() -> None:
    fl = pd.read_csv(C.OUT / "admin" / "flows.csv")
    st = stocks()
    st.to_csv(C.OUT / "group_stock.csv", index=False)
    h = build(fl, st)
    assert h.h.between(0, 1).all()
    assert (h[h.group.isin(C.KEEPS_ELIGIBILITY)].h == 0).all()
    h.to_csv(C.OUT / "h_table.csv", index=False)
    t1 = h[h.spec == "tier1"]
    capped = t1[t1.h_uncapped > 1]
    summ = (t1.groupby("group").agg(numerator=("numerator", "sum"), stock=("stock", "sum")))
    summ["h_avg"] = summ.numerator / summ.stock
    print(summ.sort_values("numerator", ascending=False).round(3).head(25).to_string())
    if U4U_RULE_USED:
        print("  NOTE: no Ukrainian parolee count on file; UKR entrants 2022-2024 given h = 1 (see raw/manual/README.md)")
    print(f"stage 04: Tier 1 numerator total {t1.numerator.sum():,.0f}; "
          f"{len(capped)} group-years capped at h = 1 ({capped.group.unique().tolist()})")


if __name__ == "__main__":
    main()
