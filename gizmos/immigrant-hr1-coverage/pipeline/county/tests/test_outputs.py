"""Output contract and invariants (plan: Tests). Skipped until the pipeline has run."""
import json
import re

import numpy as np
import pandas as pd
import pytest

import config as C

FULL = C.OUT / "county_estimates_full.csv"
pytestmark = pytest.mark.skipif(not (C.OUT / "validation_results.json").exists(),
                                reason="pipeline has not run end to end")


@pytest.fixture(scope="module")
def est():
    if not FULL.exists():
        pytest.skip("pipeline has not run")
    return pd.read_csv(FULL, dtype={"fips": str})


@pytest.fixture(scope="module")
def sc():
    s = pd.read_csv(C.STATE_COUNTS_CSV, dtype={"state": str})
    return s.set_index("state")


def test_counties_sum_to_state_totals(est, sc):
    got = est.groupby("state").p50.sum()
    want = sc.estimate.astype(float).reindex(got.index)
    assert np.allclose(got, want, rtol=1e-9)


def test_published_rounded_sums_within_rounding(est, sc):
    vals = pd.DataFrame(json.loads((C.PUBLIC_DIR / "county-values.json").read_text()))
    full = est.set_index("fips")
    for st, g in vals.groupby("state"):
        shown = g.p50.fillna(0).sum()
        suppressed_mass = full.loc[g.fips[g.suppressed], "p50"].sum()
        total = float(sc.loc[st, "estimate"])
        # rounding to 10 moves each county by at most 5
        assert abs(shown + suppressed_mass - total) <= 5 * len(g) + 1e-6, st


def test_bands_ordered(est):
    assert (est.p10 <= est.p50 + 1e-9).all() and (est.p50 <= est.p90 + 1e-9).all()
    assert (est.p10 >= 0).all()


def test_suppressed_exactly_when_p50_under_50(est):
    vals = pd.DataFrame(json.loads((C.PUBLIC_DIR / "county-values.json").read_text()))
    m = vals.merge(est[["fips", "p50"]].rename(columns={"p50": "raw"}), on="fips")
    assert (m.suppressed == (m.raw < C.SUPPRESS_P50_BELOW)).all()
    assert m.loc[m.suppressed, ["p10", "p50", "p90"]].isna().all().all()
    assert m.loc[~m.suppressed, ["p10", "p50", "p90"]].notna().all().all()


def test_contract_fields():
    vals = json.loads((C.PUBLIC_DIR / "county-values.json").read_text())
    need = {"fips", "state", "name", "p10", "p50", "p90", "nesting", "confidence", "suppressed"}
    assert all(need <= set(v) for v in vals)
    assert {v["nesting"] for v in vals} <= {"whole_pumas", "inside_multi_county_puma", "split"}
    assert {v["confidence"] for v in vals} <= {"adequate", "low"}
    gj = json.loads((C.PUBLIC_DIR / "county-geometry.geojson").read_text())
    assert {f["properties"]["fips"] for f in gj["features"]} == {v["fips"] for v in vals}


def test_shares_sum_to_one_and_nonnegative():
    d = pd.read_parquet(C.OUT / "county_draws.parquet")
    d["state"] = d.fips.str[:2]
    assert (d.value >= 0).all()
    s = d.groupby(["spec", "draw", "state"]).value.transform("sum")
    sh = d.value / s
    tot = sh.groupby([d.spec, d.draw, d.state]).sum()
    assert np.allclose(tot, 1.0)


def test_puma_factors_sum_to_one():
    f = pd.read_csv(C.OUT / "puma_county_factors.csv", dtype={"fips": str, "puma": str})
    assert np.allclose(f.groupby(["state", "puma"]).factor.sum(), 1.0)
    assert (f.factor >= 0).all()


def test_connecticut_join_complete():
    import importlib
    m = importlib.import_module("06_puma_to_county")
    _, _, ct_match = m.tract_puma()
    assert ct_match == 1.0


def test_h_bounds_and_keepers():
    h = pd.read_csv(C.OUT / "h_table.csv")
    assert h.h.between(0, 1).all()
    assert (h[h.group.isin(C.KEEPS_ELIGIBILITY)].h == 0).all()


def test_ichia_states_have_no_key_mass_under_19():
    ic = pd.read_csv(C.OUT / "admin" / "ichia.csv")
    import importlib
    s05 = importlib.import_module("05_build_puma_key")
    from lib.key import assign_groups
    h = pd.read_csv(C.OUT / "h_table.csv")
    plim = s05.parent_limits()
    icx = ic.set_index("state")
    for abbr in ic.state[ic.child][:6]:  # a sample keeps the test fast; stage 05 asserts every state
        d = pd.read_parquet(C.OUT / "pums" / f"{abbr}.parquet")
        d["group"] = assign_groups(d).values
        m = s05.multipliers(d, abbr, h, icx, plim)
        for spec in C.BAND_SPECS + ["hins4", "pov138", "no_fy25"]:
            assert (m[spec][d.AGEP.to_numpy() < 19] == 0).all(), (abbr, spec)


def test_no_tract_geoids_in_public_folder():
    pat = re.compile(r"(?<!\d)\d{11}(?!\d)")
    for p in C.PUBLIC_DIR.iterdir():
        if p.name in ("county-values.json", "validation-summary.json", "county-estimates.csv",
                      "county-geometry.geojson"):
            assert not pat.search(p.read_text()), p.name


def test_view_mode_agrees_with_gates():
    res = json.loads((C.OUT / "validation_results.json").read_text())
    summ = json.loads((C.PUBLIC_DIR / "validation-summary.json").read_text())
    a, b, c, d = (res[k] for k in ("gate_a", "gate_b", "gate_c", "gate_d"))
    county = a["passed"] and b["passed"] and d["passed"] and c["passes_75pct_rule"]
    assert summ["default_view"] == ("county" if county else "state")
    assert summ["county_view_shows"] == ("all" if b["passed"] else "whole_pumas_only")
    vals = pd.DataFrame(json.loads((C.PUBLIC_DIR / "county-values.json").read_text()))
    if not b["passed"]:
        assert (vals.shown == (vals.nesting == "whole_pumas")).all()


def test_adequate_definition(est):
    res = json.loads((C.OUT / "validation_results.json").read_text())
    rel = (est.p90 - est.p10) / est.p50.where(est.p50 > 0)
    adequate = set(est.fips[(est.p50 >= C.GATE_C_P50_MIN) & (rel <= C.GATE_C_REL_WIDTH_MAX)])
    assert adequate == set(res["gate_c"]["adequate_fips"])


def test_ichia_flags_come_from_the_input_file():
    src = pd.read_csv(C.ICHIA_INPUT_CSV).set_index("state")
    used = pd.read_csv(C.OUT / "admin" / "ichia.csv").set_index("state")
    assert set(src.index) == set(used.index) == set(C.STATES.values())
    assert (src.children.astype(bool) == used.child.reindex(src.index)).all()
    assert (src.pregnant.astype(bool) == used.pregnant.reindex(src.index)).all()
