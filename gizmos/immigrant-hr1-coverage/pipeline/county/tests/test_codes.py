"""Every PUMS code used in config.py exists in the official 2020-2024 dictionary
with the expected meaning. Never guess codes."""
import csv

import pytest

import config

DICT = config.RAW_DOCS / "PUMS_Data_Dictionary_2020-2024.csv"


@pytest.fixture(scope="module")
def vals():
    if not DICT.exists():
        pytest.skip("data dictionary not downloaded yet (stage 01)")
    out = {}
    for r in csv.reader(open(DICT, encoding="latin-1")):
        if r[0] == "VAL":
            lo, hi = r[4], r[5]
            if not (lo.isdigit() and hi.isdigit()):
                continue
            out.setdefault(r[1], []).append((int(lo), int(hi), r[6]))
    return out


def label(vals, var, code):
    for lo, hi, lab in vals[var]:
        if lo <= code <= hi:
            return lab
    raise AssertionError(f"{var}={code} not in the data dictionary")


def test_scalar_codes(vals):
    assert label(vals, "CIT", config.CIT_NONCITIZEN) == "Not a citizen of the U.S."
    assert label(vals, "CIT", config.CIT_NATURALIZED) == "U.S. citizen by naturalization"
    assert label(vals, "FER", config.FER_GAVE_BIRTH) == "Yes"
    assert label(vals, "DIS", config.DIS_WITH) == "With a disability"
    assert label(vals, "HINS4", config.HINS4_YES) == "Yes"
    assert label(vals, "RELSHIPP", 20) == "Reference person"
    assert label(vals, "RELSHIPP", config.REL_GRANDCHILD) == "Grandchild"
    for c in config.REL_CHILD:
        assert "son or daughter" in label(vals, "RELSHIPP", c).lower() or "stepson" in label(vals, "RELSHIPP", c).lower()
    assert "law" in label(vals, "RELSHIPP", 32).lower()


EXPECTED_POBP = {
    327: "Cuba", 332: "Haiti", 511: "Marshall Islands", 512: "Micronesia", 200: "Afghanistan",
    205: "Myanmar", 203: "Bhutan", 448: "Somalia", 417: "Eritrea", 459: "Democratic Republic of the Congo",
    164: "Ukraine", 239: "Syria", 213: "Iraq", 212: "Iran", 451: "Sudan", 416: "Ethiopia",
    407: "Cameroon", 442: "Rwanda", 412: "Congo", 423: "Guinea", 444: "Senegal", 414: "Egypt",
    248: "Yemen", 163: "Russia", 160: "Belarus", 243: "Turkey", 207: "China", 209: "Hong Kong",
    210: "India", 229: "Nepal", 231: "Pakistan", 202: "Bangladesh", 246: "Uzbekistan",
    219: "Kyrgyzstan", 218: "Kazakhstan", 158: "Armenia", 159: "Azerbaijan", 161: "Georgia",
    162: "Moldova", 373: "Venezuela", 315: "Nicaragua", 313: "Guatemala", 314: "Honduras",
    312: "El Salvador", 364: "Colombia", 365: "Ecuador", 370: "Peru", 303: "Mexico",
}


def test_group_pobp_codes(vals):
    for code, name in EXPECTED_POBP.items():
        assert label(vals, "POBP", code) == name, code
    assert "South Sudan" in label(vals, "POBP", 464)
    assert "Oceania" in label(vals, "POBP", 554)
    for g in config.GROUPS:
        for c in g["pobp"] + g.get("third_country_pobp", []):
            label(vals, "POBP", c)  # exists


def test_group_ancestry_language_codes(vals):
    anc = {600: "Afghan", 700: "Burmese", 607: "Bhutanese", 568: "Somali", 523: "Eritrean",
           515: "Congolese", 171: "Ukrainian", 429: "Syrian", 417: "Iraqi", 483: "Assyrian", 484: "Chaldean"}
    for c, n in anc.items():
        assert label(vals, "ANC1P", c) == n
    lan = {1292: "Dari", 2160: "Burmese", 2270: "Chin languages", 2350: "Karen languages",
           4840: "Somali", 1260: "Ukrainian", 4560: "Assyrian Neo-Aramaic", 4565: "Chaldean Neo-Aramaic"}
    for c, n in lan.items():
        assert label(vals, "LANP", c) == n
    for g in config.GROUPS:
        for c in g.get("anc", []):
            assert c in anc, (g["id"], c)
        for c in g.get("lanp", []):
            assert c in lan, (g["id"], c)


def test_cohort_factor():
    assert config.cohort_factor(2024) == 10.0
    assert abs(config.cohort_factor(2023) - 5 / 1.5) < 1e-12
    assert abs(config.cohort_factor(2020) - 5 / 4.5) < 1e-12
    assert config.cohort_factor(2015) == 1.0


def test_b05006_leaf_labels():
    import json
    p = config.RAW_ACS / "B05006_vars.json"
    if not p.exists():
        pytest.skip("B05006 variables not fetched yet (stage 02)")
    v = json.loads(p.read_text())["variables"]
    seen = set()
    for g, leaves in config.B05006_LEAVES.items():
        assert g in {x["id"] for x in config.GROUPS}
        for var, name in leaves.items():
            assert v[var]["label"].split("!!")[-1] == name, (var, v[var]["label"])
            assert var not in seen
            seen.add(var)
