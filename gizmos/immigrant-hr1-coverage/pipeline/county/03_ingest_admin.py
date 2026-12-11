"""Stage 03: administrative inputs, normalized.

Writes to output/admin/:
  ichia.csv               state, child, pregnant (from pipeline/inputs/ichia_states.csv,
                          cross-checked against the saved KFF indicator)
  flows.csv               group, flow, fiscal_year, value, detail, source
                          (national humanitarian flows by nationality -> group)
  county_truth.csv        state, fips, arrivals (Gate B truth, FY2016-FY2024 sum)
  county_truth_states.csv state, evaluable, reason, years, categories, flag
  wa_coverage_loss.csv    unscored external check (not pre-registered)

Stops with instructions (raw/manual/README.md) if a required file is missing.
Never fills a gap.
"""
from __future__ import annotations

import json
import re

import pandas as pd

import config as C

ADMIN_OUT = C.OUT / "admin"
NAT = C.RAW_ADMIN / "national"
CTY = C.RAW_ADMIN / "county_arrivals"


def stop(msg: str) -> None:
    raise SystemExit(f"STOP (stage 03): {msg}\nSee {C.RAW_MANUAL / 'README.md'} for what to fetch by hand.")


# ----------------------------------------------------------------------- ICHIA
NAME_TO_ABBR = None


def ichia() -> pd.DataFrame:
    """ICHIA flags from the gizmo's sourced input file, cross-checked against
    the KFF indicator page saved in raw/kff (stop on any disagreement)."""
    p = C.ICHIA_INPUT_CSV
    if not p.exists():
        stop(f"missing {p} (written by the main gizmo pipeline)")
    d = pd.read_csv(p, dtype={"state": str})
    need = {"state", "children", "pregnant", "source"}
    if need - set(d.columns):
        stop(f"{p.name} lacks columns {sorted(need - set(d.columns))}")
    for c in ("children", "pregnant"):
        if not d[c].isin([0, 1]).all():
            stop(f"{p.name}: {c} must be 0 or 1")
    if d.state.duplicated().any() or set(d.state) != set(C.STATES.values()):
        stop(f"{p.name} must have exactly one row for each of the 50 states and DC")
    out = pd.DataFrame({"state": d.state, "child": d.children.astype(bool), "pregnant": d.pregnant.astype(bool),
                        "as_of": "see source", "source": d.source})
    kff = ichia_kff()
    if kff is not None:
        m = out.merge(kff, on="state", suffixes=("", "_kff"))
        bad = m[(m.child != m.child_kff) | (m.pregnant != m.pregnant_kff)]
        if not bad.empty:
            stop(f"{p.name} disagrees with the saved KFF indicator for {bad.state.tolist()}; "
                 "settle which is current before rerunning")
        out["as_of"] = kff.as_of.iloc[0]
    return out


def ichia_kff() -> pd.DataFrame | None:
    """Cross-check source: the KFF indicator page saved under raw/kff."""
    global NAME_TO_ABBR
    from importlib import import_module
    NAME_TO_ABBR = import_module("07_scale_to_states").NAME_TO_ABBR
    p = C.RAW_KFF / "ichia_indicator.html"
    if not p.exists():
        return None
    h = p.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'"gdocsObject":(\[\[".*?\]\]\]\])', h, re.S)
    if not m:
        stop("KFF ICHIA page format changed: no gdocsObject table")
    obj = json.loads(m.group(1))
    timeframe, rows = obj[0][0], obj[0][1]
    assert "Children" in rows[0][1] and "Pregnant" in rows[0][2], rows[0]
    out = []
    for name, child, preg in rows[3:]:
        if name not in NAME_TO_ABBR:
            continue
        out.append((NAME_TO_ABBR[name], child.strip() == "Yes", preg.strip() == "Yes"))
    df = pd.DataFrame(out, columns=["state", "child", "pregnant"])
    assert set(df.state) == set(C.STATES.values()), "KFF ICHIA table does not cover all 50 states + DC"
    us = rows[2]
    assert us[1] == f"Yes: {df.child.sum()}" and us[2] == f"Yes: {df.pregnant.sum()}", (us, df.child.sum())
    df["as_of"] = timeframe
    df["source"] = C.KFF_ICHIA_URL
    return df


# ------------------------------------------------------------------ Gate B truth
def county_truth() -> tuple[pd.DataFrame, pd.DataFrame]:
    p = CTY / "county_arrivals.csv"
    if not p.exists():
        stop(f"missing {p}")
    d = pd.read_csv(p, dtype={"fips": str})
    d["year"] = d.fiscal_year.str.extract(r"(\d{4})").astype(float)
    d["year_type"] = d.fiscal_year.str[:2]
    lo, hi = C.GATE_B_FY
    rows, states = [], []
    for st, g in d.groupby("state"):
        cats = sorted(g.category.unique())
        detail = "; ".join(sorted(g.category_detail.dropna().unique()))[:300]
        if "refugee" in cats:
            use = g[g.category == "refugee"]
            categories, flag = "refugee", ""
        else:
            use = g[g.category == "all_humanitarian"]
            categories = "all_humanitarian"
            flag = "mixed humanitarian categories"
        use = use[use.year.between(lo, hi)]
        years = sorted(use.year.dropna().astype(int).unique())
        ytypes = sorted(use.year_type.unique())
        mixes_entrants = categories != "refugee" and "cuban/haitian" in detail.lower()
        reason = ""
        evaluable = True
        if len(years) < C.GATE_B_MIN_YEARS:
            evaluable, reason = False, f"{len(years)} of FY{lo}-FY{hi} covered (need {C.GATE_B_MIN_YEARS})"
        elif mixes_entrants:
            evaluable, reason = False, "mixes in Cuban/Haitian entrants without a split (PREREG Gate B rule)"
        if "applicant" in detail.lower():
            evaluable = False
            reason = (reason + "; " if reason else "") + "counts applicants for state services, not arrivals"
        if "CY" in ytypes:
            flag = (flag + "; " if flag else "") + "calendar years, not federal fiscal years"
        u = use.dropna(subset=["fips", "arrivals"])
        u = u[u.fips.str.len() == 5]
        dropped = float(use.arrivals.fillna(0).sum() - u.arrivals.sum())
        agg = u.groupby("fips").arrivals.sum().reset_index().assign(state=st)
        rows.append(agg)
        states.append(dict(state=st, evaluable=evaluable, reason=reason,
                           years=",".join(str(y) for y in years), categories=categories, flag=flag,
                           arrivals_total=float(u.arrivals.sum()), arrivals_dropped_no_county=dropped,
                           source=";".join(sorted(use.source_url.dropna().unique()))[:500]))
    return pd.concat(rows, ignore_index=True), pd.DataFrame(states)


def wa_check() -> pd.DataFrame:
    """Washington Health Benefit Exchange slide in the DSHS Refugee Advisory
    Council deck of 2026-09-17: county split of Apple Health customers losing
    Medicaid after Sept. 30, 2026 (top five counties only). Parsed from the
    saved PDF text, never typed in."""
    import subprocess
    pdf = CTY / "originals" / "WA" / "RAC_Public_Forum_09-17-2026.pdf"
    if not pdf.exists():
        return pd.DataFrame()
    txt = subprocess.run(["pdftotext", "-raw", str(pdf), "-"], capture_output=True, text=True).stdout
    i = txt.find("Supporting customers losing Medicaid after Sept. 30, 2026")
    seg = txt[i:i + 600] if i >= 0 else ""
    pairs = re.findall(r"(King|Snohomish|Spokane|Clark|Pierce)\s*\((\d+)%\)", seg)
    fips = {"King": "53033", "Snohomish": "53061", "Spokane": "53063", "Clark": "53011", "Pierce": "53053"}
    assert len(pairs) == 5, f"WA slide parse found {pairs}"
    return pd.DataFrame([(fips[n], f"{n} County", int(p) / 100) for n, p in pairs],
                        columns=["fips", "name", "share"]).assign(
        source=str(pdf.relative_to(C.HERE)), note="Washington Health Benefit Exchange slide, DSHS RAC forum 2026-09-17")


def asylum_grants_by_state() -> pd.DataFrame:
    """OHSS FY2024 asylee flow report, Tables 10 (affirmative) and 11
    (defensive): grants by state of residence, FY2022-FY2024, top ten states
    plus "Other, including unknown". Cells rounded to 10; defensive counts
    principals only; follow-to-join asylees excluded."""
    import io
    p = NAT / "originals" / "ohss_asylees_annual_flow_report_fy2024.html"
    if not p.exists():
        return pd.DataFrame()
    h = p.read_text(encoding="utf-8", errors="replace")
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))
    caps = re.findall(r"Table (\d+)\. Individuals Granted Asylum (Affirmatively|Defensively) by State of Residence", plain)
    assert [c[1] for c in caps] == ["Affirmatively", "Defensively"], caps
    tabs = [t for t in pd.read_html(io.StringIO(h)) if t.columns[0] == "State of residence"]
    assert len(tabs) == 2
    rows = []
    for (num, kind), tb in zip(caps, tabs):
        for _, r in tb.iterrows():
            for fy in (2022, 2023, 2024):
                rows.append(dict(state=r["State of residence"], type="affirmative" if kind == "Affirmatively" else "defensive",
                                 fiscal_year=fy, grants=float(str(r[f"{fy} Number"]).replace(",", "")),
                                 source=f"OHSS Asylees Annual Flow Report FY2024, Table {num}"))
    out = pd.DataFrame(rows)
    tot = out[out.state == "Total"].groupby(["type", "fiscal_year"]).grants.sum()
    parts = out[out.state != "Total"].groupby(["type", "fiscal_year"]).grants.sum()
    assert ((parts - tot).abs() <= 60).all(), "state rows do not add to the printed total (beyond rounding)"
    return out


def refugee_arrivals_by_state() -> pd.DataFrame:
    p = NAT / "refugee_arrivals_by_state_nationality.csv"
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p)
    return d.groupby(["fiscal_year", "state"]).arrivals.sum().reset_index()


# -------------------------------------------------------------- national flows
def flows() -> pd.DataFrame:
    from lib.admin_flows import build_flows  # parser for the national tidy CSVs
    return build_flows(NAT)


def main() -> None:
    ADMIN_OUT.mkdir(parents=True, exist_ok=True)
    ic = ichia()
    ic.to_csv(ADMIN_OUT / "ichia.csv", index=False)
    print(f"  ICHIA ({ic.as_of.iloc[0]}): children {ic.child.sum()}, pregnant {ic.pregnant.sum()} (incl. DC)")
    t, ts = county_truth()
    t.to_csv(ADMIN_OUT / "county_truth.csv", index=False)
    ts.to_csv(ADMIN_OUT / "county_truth_states.csv", index=False)
    print("  Gate B truth:")
    print(ts[["state", "evaluable", "years", "categories", "flag", "reason"]].to_string(index=False))
    wa = wa_check()
    wa.to_csv(ADMIN_OUT / "wa_coverage_loss.csv", index=False)
    ag = asylum_grants_by_state()
    ag.to_csv(ADMIN_OUT / "asylum_grants_by_state.csv", index=False)
    ra = refugee_arrivals_by_state()
    ra.to_csv(ADMIN_OUT / "refugee_arrivals_by_state.csv", index=False)
    fl = flows()
    fl.to_csv(ADMIN_OUT / "flows.csv", index=False)
    print("  flows by kind (national totals):")
    print(fl.groupby("flow").value.sum().round(0).to_string())
    print(f"stage 03: done")


if __name__ == "__main__":
    main()
