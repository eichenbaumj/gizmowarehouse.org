"""Stage 08: pre-registered validation gates (PREREG.md) and the view decision.

Writes output/validation_results.json (everything, machine-readable) and
VALIDATION.md (plain-language report for Joe and Harrison, regenerated on
every run; hand-written reading notes live in VALIDATION_NOTES.md and are
included verbatim).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import config as C

ADMIN = C.OUT / "admin"


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- A
def state_metrics(pred: pd.Series, truth: pd.Series) -> dict:
    idx = truth.index.intersection(pred.index)
    p = pred[idx] / pred[idx].sum()
    t = truth[idx] / truth[idx].sum()
    lr = np.log(p / t)
    return {"n_states": int(len(idx)), "spearman": float(spearmanr(p, t).statistic),
            "median_abs_log_ratio": float(np.median(np.abs(lr))),
            "per_state": {s: {"key_share": float(p[s]), "truth_share": float(t[s]), "log_ratio": float(lr[s])}
                          for s in idx}}


def gate_a(sc: pd.DataFrame, key: pd.DataFrame) -> dict:
    # Truth label: the structured count_type column in state_counts.csv
    # (coded from each source's own wording by the main pipeline). PREREG's
    # rule is unchanged: reported rows counting people identified, notified
    # or disenrolled; projections and modeled rows out; Florida out.
    if "count_type" not in sc.columns:
        raise SystemExit("STOP: state_counts.csv has no count_type column for Gate A")
    ct = sc.count_type.fillna("").str.strip().str.lower()
    incl = (sc.kind.str.lower() == "reported") & ct.isin(C.GATE_A_INCLUDED_COUNTS)
    truth_all = sc.loc[incl, "estimate"].astype(float)
    truth = truth_all.drop([s for s in C.GATE_A_EXCLUDED_STATES if s in truth_all.index])
    full = key[key.rep == 0].groupby(["spec", "state"]).value.sum()
    b05 = pd.read_parquet(C.RAW_ACS / "B05005_state.parquet")
    b05 = b05.assign(state=b05.state.map(C.STATES)).set_index("state").B05005_006E.astype(float)
    preds = {"key": full["tier1"], "baseline_lowinc_recent": full["baseline_lowinc_recent"],
             "baseline_b05005": b05}
    res = {"truth_states": sorted(truth.index), "excluded_states": C.GATE_A_EXCLUDED_STATES,
           "truth_rows": {s: {"estimate": float(sc.loc[s, "estimate"]), "count_type": sc.loc[s, "count_type"],
                              "counts_what": sc.loc[s, "counts_what"],
                              "source": sc.loc[s, "source"]} for s in truth_all.index}}
    # Unscored, for information: every state whose total is a reported count
    # (whatever it counts), Florida excluded, against the same predictions.
    rep = sc.loc[sc.kind.str.lower() == "reported", "estimate"].astype(float)
    rep = rep.drop([s for s in C.GATE_A_EXCLUDED_STATES if s in rep.index])
    res["unscored_all_reported"] = {
        "note": "Not the pre-registered test: uses every reported state total regardless of what it counts.",
        "n_states": int(len(rep)),
        **{k: state_metrics(v, rep) for k, v in preds.items()}}
    if len(truth) < 5:
        res.update(status="not evaluable", passed=False,
                   reason=f"{len(truth)} states have a reported count labeled identified, notified or "
                          f"disenrolled in state_counts.csv after setting Florida aside (need 5); count_type "
                          f"values on reported rows: {sorted(set(ct[sc.kind.str.lower() == 'reported']))}")
        return res
    m = {k: state_metrics(v, truth) for k, v in preds.items()}
    for spec in C.BAND_SPECS + C.SENSITIVITY_SPECS:
        if spec != "tier1":
            m[f"spec_{spec}"] = state_metrics(full[spec], truth)
    k = m["key"]
    impr = {b: 1 - k["median_abs_log_ratio"] / m[b]["median_abs_log_ratio"]
            for b in ("baseline_lowinc_recent", "baseline_b05005")}
    checks = {
        "spearman": k["spearman"] >= C.GATE_A_SPEARMAN_MIN,
        "median_abs_log_ratio": k["median_abs_log_ratio"] <= C.GATE_A_MEDIAN_ABS_LOG_RATIO_MAX,
        "beats_baselines": all(v >= C.GATE_A_BASELINE_IMPROVEMENT_MIN for v in impr.values()),
    }
    with_fl = None
    if "FL" in truth_all.index:
        with_fl = {kk: {x: y for x, y in state_metrics(v, truth_all).items() if x != "per_state"}
                   for kk, v in preds.items()}
    res.update(status="evaluated", passed=all(checks.values()), checks=checks, improvement=impr,
               metrics=m, with_florida=with_fl)
    return res


# --------------------------------------------------------------------------- B
def dissimilarity(pred: pd.Series, truth: pd.Series) -> float:
    idx = pred.index.union(truth.index)
    p = pred.reindex(idx, fill_value=0.0)
    t = truth.reindex(idx, fill_value=0.0)
    return float(0.5 * (p / p.sum() - t / t.sum()).abs().sum())


def gate_b(draws: pd.DataFrame, nest: pd.DataFrame) -> dict:
    p = ADMIN / "county_truth.csv"
    if not p.exists():
        return {"status": "not evaluable", "passed": False, "reason": "no county arrival truth file"}
    truth = pd.read_csv(p, dtype={"fips": str})
    elig = pd.read_csv(ADMIN / "county_truth_states.csv")
    ref = draws[(draws.spec == "refugee_only") & (draws.draw == 0)].set_index("fips").value
    b05 = pd.read_parquet(C.RAW_ACS / "B05005_county.parquet").set_index("fips").B05005_006E.astype(float)
    nest_tag = nest.set_index("fips").nesting
    states = {}
    for _, row in elig.iterrows():
        st = row.state
        t = truth[truth.state == st].groupby("fips").arrivals.sum()
        fips_st = [f for f in nest.fips if C.STATES.get(f[:2]) == st]
        pr = ref.reindex(fips_st, fill_value=0.0)
        bl = b05.reindex(fips_st, fill_value=0.0)
        t = t.reindex(fips_st, fill_value=0.0)
        d, db = dissimilarity(pr, t), dissimilarity(bl, t)
        sub = {}
        for tag in ("whole_pumas", "inside_multi_county_puma", "split"):
            f = [x for x in fips_st if nest_tag.get(x) == tag]
            if f and t[f].sum() > 0 and pr[f].sum() > 0:
                sub[tag] = {"n_counties": len(f), "truth_share_of_state": float(t[f].sum() / t.sum()),
                            "D_within_subset": dissimilarity(pr[f], t[f]),
                            "baseline_D_within_subset": dissimilarity(bl[f], t[f])}
        ok = bool(row.evaluable) and (d <= C.GATE_B_D_MAX) and (d <= (1 - C.GATE_B_BASELINE_IMPROVEMENT_MIN) * db)
        top = (pd.DataFrame({"truth": t / t.sum(), "model": pr / pr.sum(), "baseline": bl / bl.sum()})
               .sort_values("truth", ascending=False).head(8))
        states[st] = {"evaluated": bool(row.evaluable),
                      "reason_not_scored": row.reason if isinstance(row.reason, str) else "", "D": d, "baseline_D": db, "improvement": 1 - d / db if db > 0 else None,
                      "passed": bool(ok), "truth_arrivals": float(t.sum()), "years": row.years,
                      "categories": row.categories, "flag": row.flag if isinstance(row.flag, str) else "",
                      "by_nesting": sub,
                      "top_counties": {f: {k: float(v) for k, v in r.items()} for f, r in top.iterrows()}}
    ev = [s for s, v in states.items() if v["evaluated"]]
    n_pass = sum(states[s]["passed"] for s in ev)
    if len(ev) < C.GATE_B_MIN_STATES:
        return {"status": "not evaluable", "passed": False, "states": states,
                "reason": f"{len(ev)} evaluable states (need {C.GATE_B_MIN_STATES})"}
    passed = n_pass >= C.GATE_B_MIN_STATES and n_pass / len(ev) >= C.GATE_B_STATE_PASS_SHARE
    return {"status": "evaluated", "passed": bool(passed), "n_evaluated": len(ev), "n_passed": n_pass,
            "states": states}


# ------------------------------------------------------------------------- C, D
def gate_c(est: pd.DataFrame) -> dict:
    rel = (est.p90 - est.p10) / est.p50.where(est.p50 > 0)
    adequate = (est.p50 >= C.GATE_C_P50_MIN) & (rel <= C.GATE_C_REL_WIDTH_MAX)
    share = float(est.p50[adequate].sum() / est.p50.sum())
    by_state = (est.assign(adequate=adequate).groupby("state")
                .apply(lambda g: float(g.p50[g.adequate].sum() / g.p50.sum()) if g.p50.sum() > 0 else None,
                       include_groups=False))
    return {"n_counties": int(len(est)), "n_adequate": int(adequate.sum()),
            "n_suppressed": int((est.p50 < C.SUPPRESS_P50_BELOW).sum()),
            "share_of_people_in_adequate_counties": share,
            "passes_75pct_rule": share >= C.DECISION_ADEQUATE_SHARE_MIN,
            "adequate_share_by_state": {k: v for k, v in by_state.items()},
            "adequate_fips": sorted(est.fips[adequate])}


def gate_d(est: pd.DataFrame) -> dict:
    rank = est.groupby("state").p50.rank(ascending=False, method="min")
    est = est.assign(rank=rank)
    rows = {}
    for fips, label in C.GATE_D_ANCHORS:
        r = est[est.fips == fips]
        if r.empty:
            rows[fips] = {"label": label, "rank": None, "in_top": False, "note": "no estimate"}
            continue
        r = r.iloc[0]
        top = est[est.state == r.state].nsmallest(C.GATE_D_TOP_K, "rank")
        rows[fips] = {"label": label, "rank": int(r["rank"]), "p50": float(r.p50),
                      "in_top": bool(r["rank"] <= C.GATE_D_TOP_K),
                      "state_top": [f"{n} ({p:,.0f})" for n, p in zip(top.name, top.p50)]}
    share = sum(v["in_top"] for v in rows.values()) / len(rows)
    return {"anchors": rows, "share_in_top": share, "passed": share >= C.GATE_D_PASS_SHARE}


def sensitivity(est: pd.DataFrame) -> dict:
    out = {}
    for c in [c for c in est.columns if c.startswith("central_") and c not in
              ("central_low_total", "central_high_total")]:
        spec = c.replace("central_", "")
        ds = []
        for st, g in est.groupby("state"):
            if g[c].sum() > 0:
                ds.append((dissimilarity(g[c], g.central), g.central.sum()))
        if ds:
            d = np.array(ds)
            out[spec] = {"people_weighted_mean_D_vs_main": float((d[:, 0] * d[:, 1]).sum() / d[:, 1].sum()),
                         "max_state_D_vs_main": float(d[:, 0].max())}
    return out


def wa_external(est: pd.DataFrame) -> dict:
    """NOT pre-registered, not scored: Washington's own county split of Apple
    Health customers losing Medicaid after Sept. 30, 2026 (top five only)."""
    p = ADMIN / "wa_coverage_loss.csv"
    if not p.exists() or p.stat().st_size == 0:
        return {}
    wa = pd.read_csv(p, dtype={"fips": str})
    e = est[est.state == "WA"].set_index("fips")
    share = e.p50 / e.p50.sum()
    b05 = pd.read_parquet(C.RAW_ACS / "B05005_county.parquet").set_index("fips").B05005_006E.astype(float)
    b05 = b05[b05.index.str.startswith("53")]
    b05 = b05 / b05.sum()
    rows = {r.fips: {"name": r["name"], "state_share": float(r.share), "model_share": float(share.get(r.fips, 0)),
                     "model_band": [float(e.p10.get(r.fips, 0) / e.p50.sum()), float(e.p90.get(r.fips, 0) / e.p50.sum())],
                     "b05005_share": float(b05.get(r.fips, 0))} for _, r in wa.iterrows()}
    top5 = list(share.sort_values(ascending=False).index[:5])
    return {"source": wa.source.iloc[0], "note": wa.note.iloc[0], "counties": rows,
            "model_top5": [e.loc[f, "name"] for f in top5],
            "abs_error_top5_model": float(sum(abs(v["model_share"] - v["state_share"]) for v in rows.values())),
            "abs_error_top5_b05005": float(sum(abs(v["b05005_share"] - v["state_share"]) for v in rows.values()))}


NYC = {"36005", "36047", "36061", "36081", "36085"}
IMPLIED_SPECS = ["tier1", "tier0", "tier1_gross", "pov138", "hins4"]


def implied_state_totals(sc: pd.DataFrame, key: pd.DataFrame) -> dict:
    """The key's own state totals before anchoring: the paper's national total
    (sum of state_counts.csv) x each state's share of national key mass.
    Also with Florida's reported 177,000 set aside (national total without FL,
    shares among the other states), since Florida's definition is unexplained."""
    k0 = key[key.rep == 0]
    by = k0.groupby(["spec", "state"]).value.sum().unstack(0)
    nat = float(sc.estimate.sum())
    nat_x = nat - float(sc.estimate.get("FL", 0.0))
    out = {"national_total": nat, "national_total_excl_fl": nat_x, "states": {}}
    reps = key[key.spec == "tier1"].pivot_table(index="state", columns="rep", values="value", aggfunc="sum")
    rshare = reps / reps.sum()
    cen = rshare[0] * nat
    dev = rshare.drop(columns=0).mul(nat).sub(cen, axis=0) * C.REPLICATE_SCALE
    q10 = (cen + dev.quantile(0.10, axis=1)).clip(lower=0)  # scaled replicate draws can cross zero
    q90 = cen + dev.quantile(0.90, axis=1)
    ex = by.drop(index="FL", errors="ignore")
    for s in sc.index:
        row = {"paper_estimate": float(sc.loc[s, "estimate"]), "paper_low": float(sc.loc[s, "low"]),
               "paper_high": float(sc.loc[s, "high"]), "paper_kind": sc.loc[s, "kind"],
               "tier1_sampling_p10": float(q10.get(s, np.nan)), "tier1_sampling_p90": float(q90.get(s, np.nan))}
        for spec in IMPLIED_SPECS:
            row[spec] = float(by.loc[s, spec] / by[spec].sum() * nat) if s in by.index else None
        row["tier1_excl_fl"] = None if s == "FL" else float(ex.loc[s, "tier1"] / ex["tier1"].sum() * nat_x)
        out["states"][s] = row
    return out


def ny_detail(sc: pd.DataFrame, key: pd.DataFrame, implied: dict) -> dict:
    nat = implied["national_total"]
    k0 = key[key.rep == 0]
    by = k0.groupby(["spec", "state"]).value.sum().unstack(0).fillna(0)
    f = pd.read_csv(C.OUT / "puma_county_factors.csv", dtype={"fips": str, "puma": str})
    f = f[f.state == "NY"]
    f["nyc"] = f.fips.isin(NYC)
    nyc_share = f.groupby("puma").apply(lambda g: (g.factor * g.nyc).sum(), include_groups=False)
    ny = k0[k0.state == "NY"].copy()
    ny["nyc_part"] = ny.value * ny.puma.map(nyc_share).fillna(0)
    out = {"implied_tier1": implied["states"]["NY"]["tier1"], "paper": implied["states"]["NY"]}
    comps = {}
    for sp in ("tier1", "tier1_gross"):
        for comp in ("refugee", "parolee", "asylee"):
            col = f"{sp}_{comp}"
            v = ny[ny.spec == col]
            comps[col] = {"implied": float(by.loc["NY", col] / by[sp].sum() * nat),
                          "ny_share_of_national_piece": float(by.loc["NY", col] / by[col].sum()),
                          "nyc_share_within_ny": float(v.nyc_part.sum() / v.value.sum()) if v.value.sum() > 0 else None}
    out["components"] = comps
    t1 = ny[ny.spec == "tier1"]
    out["nyc_share_tier1"] = float(t1.nyc_part.sum() / t1.value.sum())
    gm = pd.read_csv(C.OUT / "group_mass.csv")
    g = gm[(gm.spec == "tier1") & (gm.state == "NY")].set_index("group").value
    out["top_groups"] = {k: float(v) for k, v in (g / g.sum()).sort_values(ascending=False).head(8).items()}
    # Check 1: granted asylees by state of residence (OHSS Tables 10-11, FY2022-24).
    a = pd.read_csv(ADMIN / "asylum_grants_by_state.csv")
    tot = a[a.state == "Total"].groupby("type").grants.sum()
    nyg = a[a.state == "New York"].groupby("type").grants.sum()
    share_grants = float(nyg.sum() / tot.sum())
    out["asylum_grants_fy22_24"] = {"ny_affirmative": float(nyg["affirmative"]), "ny_defensive": float(nyg["defensive"]),
                                    "us_affirmative": float(tot["affirmative"]), "us_defensive": float(tot["defensive"]),
                                    "ny_share": share_grants,
                                    "ny_share_affirmative": float(nyg["affirmative"] / tot["affirmative"]),
                                    "ny_share_defensive": float(nyg["defensive"] / tot["defensive"])}
    # Alternative: asylee piece allocated by NY's share of FY2022-24 grants.
    for sp in ("tier1", "tier1_gross"):
        ny_rp = by.loc["NY", f"{sp}_refugee"] + by.loc["NY", f"{sp}_parolee"]
        alt = (ny_rp + share_grants * by[f"{sp}_asylee"].sum()) / by[sp].sum() * nat
        out[f"implied_{sp}_asylees_by_grants"] = float(alt)
    # Check 2: refugee arrivals by state (WRAPS FY2021, 2023, 2025).
    r = pd.read_csv(ADMIN / "refugee_arrivals_by_state.csv")
    rs = r.groupby("state").arrivals.sum()
    out["refugee_arrivals_share_fy21_23_25"] = float(rs.get("New York", 0) / rs.sum())
    # Check 3: pending asylum seekers. NY's share of all noncitizens who entered
    # 2022-2024 (cohort-weighted PUMS) vs its share of grants and of the key.
    rec = {}
    from lib.key import cohort_factors
    for s in C.STATES.values():
        d = pd.read_parquet(C.OUT / "pums" / f"{s}.parquet", columns=["CIT", "YOEP", "PWGTP"])
        d = d[(d.CIT == C.CIT_NONCITIZEN) & d.YOEP.between(2022, 2024)]
        rec[s] = float((d.PWGTP * cohort_factors(d.YOEP)).sum())
    rec = pd.Series(rec)
    out["ny_share_recent_noncitizens_2022_24"] = float(rec["NY"] / rec.sum())
    out["ny_share_tier1"] = float(by.loc["NY", "tier1"] / by["tier1"].sum())
    h = pd.read_csv(C.OUT / "h_table.csv")
    t = h[h.spec == "tier1"].groupby("group")[["numerator", "stock"]].sum()
    low = set((t.numerator / t.stock)[lambda x: x < 0.10].index)
    out["low_h_groups_share_of_tier1"] = {"NY": float(g[g.index.isin(low)].sum() / g.sum()),
                                          "US": float(gm[(gm.spec == "tier1") & gm.group.isin(low)].value.sum()
                                                      / gm[gm.spec == "tier1"].value.sum())}
    # Check 4: Essential Plan. 138-200% FPL people in NY were on the Essential
    # Plan (Basic Health Program), not Medicaid; the pov138 version drops them.
    out["implied_pov138"] = implied["states"]["NY"]["pov138"]
    out["implied_hins4"] = implied["states"]["NY"]["hins4"]
    out["ny_mass_share_138_200"] = float(1 - by.loc["NY", "pov138"] / by.loc["NY", "tier1"])
    out["us_mass_share_138_200"] = float(1 - by["pov138"].sum() / by["tier1"].sum())
    return out


def decide(a, b, c, d) -> dict:
    county_default = a["passed"] and b["passed"] and d["passed"] and c["passes_75pct_rule"]
    return {"default_view": "county" if county_default else "state",
            "county_toggle": "standard" if county_default else "lower_confidence",
            "county_view_shows": "all" if b["passed"] else "whole_pumas_only",
            "suppress_p50_below": C.SUPPRESS_P50_BELOW}


def main() -> None:
    import importlib
    s07 = importlib.import_module("07_scale_to_states")
    sc = s07.read_state_counts()
    key = pd.read_parquet(C.OUT / "puma_key.parquet")
    draws = pd.read_parquet(C.OUT / "county_draws.parquet")
    nest = pd.read_csv(C.OUT / "county_nesting.csv", dtype={"fips": str})
    est = pd.read_csv(C.OUT / "county_estimates_full.csv", dtype={"fips": str})
    a, b = gate_a(sc, key), gate_b(draws, nest)
    c, d = gate_c(est), gate_d(est)
    dec = decide(a, b, c, d)
    fits = pd.read_csv(C.OUT / "fh_fit.csv").to_dict(orient="records")
    res = {"run_date": date.today().isoformat(), "vintage": C.VINTAGE,
           "prereg_sha256": sha256(C.HERE / "PREREG.md"),
           "gate_a": a, "gate_b": b, "gate_c": c, "gate_d": d, "decision": dec,
           "implied_state_totals": (imp := implied_state_totals(sc, key)),
           "new_york": ny_detail(sc, key, imp),
           "sensitivity": sensitivity(est), "external_check_wa_unscored": wa_external(est), "fay_herriot": fits,
           "band_widened_counties": int(est.band_widened.sum())}
    (C.OUT / "validation_results.json").write_text(json.dumps(res, indent=2, default=float))
    import importlib as _il
    _il.import_module("lib.report").write_validation_md(res, est, sc)
    print(f"stage 08: A {'PASS' if a['passed'] else 'FAIL'} ({a['status']}), "
          f"B {'PASS' if b['passed'] else 'FAIL'} ({b['status']}), "
          f"C adequate share {c['share_of_people_in_adequate_counties']:.1%}, "
          f"D {d['share_in_top']:.0%} {'PASS' if d['passed'] else 'FAIL'} -> default view: {dec['default_view']}")


if __name__ == "__main__":
    main()
