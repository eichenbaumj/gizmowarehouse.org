"""National humanitarian flows by nationality, mapped to the key's groups.

Reads the tidy CSVs in raw/admin/national/ (built from OHSS yearbook tables,
the OHSS LIAS FY2025 report, RPC/WRAPS PDFs and DHS reports; see that folder's
MANIFEST.md) and writes one long table:
  group, flow, fiscal_year, value, detail, source

Flows
  refugee_arrivals   gross refugee arrivals, FY2012-FY2025
  asylum_grants      affirmative (USCIS, incl. dependents) + defensive (EOIR,
                     principals only) grants, FY2012-FY2024
  lpr_combined       refugees AND asylees adjusting to LPR, by country of birth,
                     FY2012-FY2024 (OHSS publishes the two classes only combined
                     at country level)
  refugee_net        refugee arrivals by FY still not LPR at the end of FY2024
  asylum_net         asylum grants by FY still not LPR at the end of FY2024
  parolee_oaw, parolee_u4u, *_adjusted   special humanitarian parolees

Netting (refugee_net, asylum_net). Refugees and asylees may apply for a green
card after one year. Combined adjustments in FY2013-FY2024 are assigned to the
combined refugee + asylee inflow first-in-first-out from FY2012, and what
remains of each fiscal-year cohort is split between refugees and asylees in
that cohort's own proportions. Known biases, in opposite directions:
adjustments of people who arrived or were granted before FY2012 are charged to
FY2012+ cohorts (over-netting), and FY2025-26 adjustments are not yet
published (under-netting of FY2023-24 cohorts). Defensive grants count
principals only, which also pushes toward over-netting. tier1_gross, which
skips netting, is in the uncertainty band for this reason.
Afghan asylum grants FY2022-FY2024 are dropped from asylum_net after netting:
they are mostly Operation Allies Welcome parolees already counted as parolees.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

import config as C


def group_map() -> dict[str, str]:
    m = {}
    for g in C.GROUPS:
        for name in g["admin"]:
            assert name not in m, f"{name} mapped twice"
            m[name] = g["id"]
    return m


def to_group(names: pd.Series) -> pd.Series:
    m = group_map()
    return names.map(m).fillna(C.OTHER_GROUP)


def fifo_net(inflow_ref: dict[int, float], inflow_asy: dict[int, float],
             adjustments: float) -> tuple[dict[int, float], dict[int, float]]:
    years = sorted(set(inflow_ref) | set(inflow_asy))
    pool = max(0.0, adjustments)
    ref_left, asy_left = {}, {}
    for fy in years:
        r, a = inflow_ref.get(fy, 0.0), inflow_asy.get(fy, 0.0)
        tot = r + a
        take = min(pool, tot)
        pool -= take
        keep = (tot - take) / tot if tot > 0 else 0.0
        ref_left[fy], asy_left[fy] = r * keep, a * keep
    return ref_left, asy_left


def _parolees(nat: Path) -> list[dict]:
    p = pd.read_csv(nat / "parolee_counts.csv")
    out = []
    # OAW: the latest DHS count of Afghans paroled under P.L. 117-43 sec. 2502(a).
    oaw = p[p.metric == "afghan_parolees_eligible_2502a"].sort_values("as_of_date")
    if oaw.empty:
        raise SystemExit("STOP: no OAW parolee count in parolee_counts.csv")
    r = oaw.iloc[-1]
    out.append(dict(group="AFG", flow="parolee_oaw", fiscal_year=None, value=float(r.value),
                    detail=f"{r.metric} as of {r.as_of_date}", source=r.source_url))
    for _, r in p[p.metric == "afghan_parolees_adjusted_to_lpr"].sort_values("as_of_date").tail(1).iterrows():
        out.append(dict(group="AFG", flow="parolee_oaw_adjusted", fiscal_year=None, value=float(r.value),
                        detail=f"{r.metric} as of {r.as_of_date}", source=r.source_url))
    u = p[p.metric == "ukrainian_parolees_eligible"].sort_values("as_of_date")
    if not u.empty:
        r = u.iloc[-1]
        out.append(dict(group="UKR", flow="parolee_u4u", fiscal_year=None, value=float(r.value),
                        detail=f"{r.metric} as of {r.as_of_date}", source=r.source_url))
    return out


def build_flows(nat: Path) -> pd.DataFrame:
    need = ["refugee_arrivals_by_nationality.csv", "asylum_grants_by_nationality.csv",
            "lpr_adjustments_refugee_asylee.csv", "parolee_counts.csv"]
    for f in need:
        if not (nat / f).exists():
            raise SystemExit(f"STOP (stage 03): missing {nat / f}")
    ra = pd.read_csv(nat / "refugee_arrivals_by_nationality.csv")
    ag = pd.read_csv(nat / "asylum_grants_by_nationality.csv")
    lp = pd.read_csv(nat / "lpr_adjustments_refugee_asylee.csv")
    ra["group"] = to_group(ra.nationality)
    ag["group"] = to_group(ag.nationality)
    lp["group"] = to_group(lp.country)
    rows = []
    for _, r in ra.groupby(["group", "fiscal_year"]).arrivals.sum().reset_index().iterrows():
        rows.append(dict(group=r.group, flow="refugee_arrivals", fiscal_year=int(r.fiscal_year),
                         value=float(r.arrivals), detail="", source="refugee_arrivals_by_nationality.csv"))
    for _, r in ag.groupby(["group", "fiscal_year", "type"]).grants.sum().reset_index().iterrows():
        rows.append(dict(group=r.group, flow="asylum_grants", fiscal_year=int(r.fiscal_year),
                         value=float(r.grants), detail=r.type, source="asylum_grants_by_nationality.csv"))
    lpc = lp[lp["class"] == "combined"]
    for _, r in lpc.groupby(["group", "fiscal_year"])["count"].sum().reset_index().iterrows():
        rows.append(dict(group=r.group, flow="lpr_combined", fiscal_year=int(r.fiscal_year),
                         value=float(r["count"]), detail="refugees and asylees, country of birth",
                         source="lpr_adjustments_refugee_asylee.csv"))
    fl = pd.DataFrame(rows)
    net_rows = []
    for g in fl.group.unique():
        f = fl[fl.group == g]
        ref = f[(f.flow == "refugee_arrivals") & f.fiscal_year.between(2012, 2024)].groupby("fiscal_year").value.sum()
        asy = f[(f.flow == "asylum_grants") & f.fiscal_year.between(*C.ASYLUM_FY)].groupby("fiscal_year").value.sum()
        adj = f[(f.flow == "lpr_combined") & f.fiscal_year.between(2013, 2024)].value.sum()
        rl, al = fifo_net(ref.to_dict(), asy.to_dict(), adj)
        for fy, v in rl.items():
            net_rows.append(dict(group=g, flow="refugee_net", fiscal_year=int(fy), value=v,
                                 detail="FIFO net of combined LPR adjustments FY2013-24", source="derived"))
        for fy, v in al.items():
            if g == "AFG" and fy >= 2022:
                continue
            net_rows.append(dict(group=g, flow="asylum_net", fiscal_year=int(fy), value=v,
                                 detail="FIFO net of combined LPR adjustments FY2013-24", source="derived"))
    out = pd.concat([fl, pd.DataFrame(net_rows), pd.DataFrame(_parolees(nat))], ignore_index=True)
    return out
