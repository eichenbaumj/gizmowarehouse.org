"""Build the front end's JSON from the human-editable inputs.

Reads  pipeline/inputs/{state_counts,pmpm_by_state,responses,premium_curve}.csv
       pipeline/raw/macpac_exhibit16_fy2024.txt (state Medicaid spending, state funds)
Writes public/data/immigrant-hr1-coverage/states.json, premium_curve.json

Run build_pmpm.py first if Exhibit 22 or the trend assumptions change. Every number the page shows comes from
these two JSON files or from the constants in src/config/immigrantCoverage.ts; the vitest suite asserts the
JSON matches the CSVs row for row.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "inputs"
REPO = HERE.parents[2]
OUT = REPO / "public" / "data" / "immigrant-hr1-coverage"

RESPONSE_LABELS = {
    "state_funded": "State-funded coverage",
    "bhp_route": "Basic Health Program",
    "marketplace_route": "Marketplace route",
    "partial_help": "Partial help",
    "nothing_found": "Nothing found",
}
HORIZON_LABELS = {
    "standing": "Standing program",
    "through_mid_2027": "Through mid-2027",
    "one_fiscal_year": "One fiscal year",
    "not_published": "Not published",
    "partial": "Limited funding",
    "none": "No coverage funding",
}


def read_csv(name: str) -> list[dict[str, str]]:
    with (INPUTS / name).open() as fh:
        return list(csv.DictReader(fh))


def parse_exhibit16() -> dict[str, int]:
    """State-funded total Medicaid spending, FY 2024, in millions (last column of Exhibit 16)."""
    names = {r["name"]: r["state"] for r in read_csv("state_counts.csv")}
    text = (HERE / "raw" / "macpac_exhibit16_fy2024.txt").read_text()
    out: dict[str, int] = {}
    # Longest names first so "West Virginia" is not read as "Virginia".
    for line in text.splitlines():
        for name in sorted(names, key=len, reverse=True):
            if re.match(rf"^\s*{re.escape(name)}(?![A-Za-z])", line):
                nums = re.findall(r"\$?([\d,]+)", line.split(name, 1)[1])
                if len(nums) >= 9 and names[name] not in out:
                    out[names[name]] = int(nums[-1].replace(",", ""))
                break
    # pdftotext splits Wyoming's row across two lines (totals on one, federal/state on the other). Reassembled from
    # the PDF: total Medicaid $831M = federal $471M + state $360M. Asserted against the text so a new vintage fails loudly.
    if "WY" not in out:
        assert re.search(r"Wyoming\s+420\s+338\s+50\s+22\s+360", text) and re.search(r"\s759\s+72\s+831\s+471", text), \
            "Wyoming layout changed; re-check Exhibit 16 by hand"
        out["WY"] = 360
    missing = set(names.values()) - set(out)
    assert not missing, f"Exhibit 16 rows not parsed: {missing}"
    return out


def num(v: str) -> int | None:
    return int(float(v)) if v not in ("", None) else None


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    counts = read_csv("state_counts.csv")
    pmpm = {r["state"]: r for r in read_csv("pmpm_by_state.csv")}
    resp = {r["state"]: r for r in read_csv("responses.csv")}
    spend = parse_exhibit16()
    budget = {r["state"]: r for r in read_csv("state_budgets.csv")}

    states = []
    for c in counts:
        ab = c["state"]
        p = pmpm[ab]
        r = resp.get(ab)
        states.append({
            "abbr": ab,
            "fips": c["fips"],
            "name": c["name"],
            "people": {
                "estimate": int(c["estimate"]),
                "low": num(c["low"]),
                "high": num(c["high"]),
                "kind": c["kind"],
                # The authors' two proxy models for every state (A: noncitizens with public coverage, ACS 2024;
                # B: ORR refugee arrivals FY2022-23 plus Ukrainian parolees), from their companion workbook.
                "models": {"a": int(c["model_a"]), "b": int(c["model_b"])},
                "countsWhat": c["counts_what"],
                "note": c["note"],
                "source": c["source"],
            },
            "pmpm": {
                "mid": int(p["pmpm_2027"]),
                "low": int(p["pmpm_2027_low"]),
                "high": int(p["pmpm_2027_high"]),
                "basis": p["basis"],
                "fy2023Annual": int(p["fy2023_annual"]),
            },
            "stateMedicaidSpendingM": spend[ab],
            "stateFundsBudgetM": int(budget[ab]["state_funds_m"]),
            "totalBudgetM": int(budget[ab]["total_m"]),
            "response": {
                "key": r["response"] if r else "nothing_found",
                "label": RESPONSE_LABELS[r["response"] if r else "nothing_found"],
                "detail": r["response_detail"] if r else "",
                "horizon": r["horizon"] if r else "none",
                "horizonLabel": HORIZON_LABELS[r["horizon"] if r else "none"],
                "horizonDetail": r["horizon_detail"] if r else "",
                "reportedCountText": r["reported_count_text"] if r else "",
            },
        })

    reported = [s for s in states if s["people"]["kind"] == "reported"]
    doc = {
        "version": 1,
        "asOf": {"counts": "2026-11", "responses": "2026-11-13", "costs": "MACPAC FY 2023, trended to 2027",
                 "budgets": "NASBO State Expenditure Report 2025, actual SFY 2024 (via KFF)"},
        "national": {
            "figure2Total": sum(s["people"]["estimate"] for s in states),
            "reportedTotal": sum(s["people"]["estimate"] for s in reported),
            "reportedStates": len(reported),
            "modeledLow": 521000,
            "modeledHigh": 559000,
        },
        "responseLabels": RESPONSE_LABELS,
        "horizonLabels": HORIZON_LABELS,
        "states": states,
    }
    (OUT / "states.json").write_text(json.dumps(doc, indent=1) + "\n")

    curve = read_csv("premium_curve.csv")
    band = [{"premium": float(r["premium"]), "low": float(r["retention_low"]), "mid": float(r["retention_mid"]),
             "high": float(r["retention_high"])} for r in curve if r["kind"] == "band"]
    studies = [{"premium": float(r["premium"]), "retention": float(r["retention_mid"]), "label": r["label"],
                "source": r["source"], "verified": r["verified_against_source"] == "yes"}
               for r in curve if r["kind"] == "study"]
    (OUT / "premium_curve.json").write_text(json.dumps({"version": 1, "band": band, "studies": studies}, indent=1) + "\n")
    print(f"wrote {len(states)} states; reported total {doc['national']['reportedTotal']:,}; "
          f"figure 2 total {doc['national']['figure2Total']:,}; {len(band)} band points, {len(studies)} studies")


if __name__ == "__main__":
    main()
