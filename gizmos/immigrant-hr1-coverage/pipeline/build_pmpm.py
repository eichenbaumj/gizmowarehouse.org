"""Rebuild the paper's per-person monthly cost benchmark from MACPAC MACStats Exhibit 22 (FY 2023).

Method, as the WIP paper states it (p. 9): start from Medicaid benefit spending per full-year-equivalent
expansion adult ("new adult group", full-benefit enrollees), trend forward 5% a year (4.4% low, 6.7% high),
divide by 12. The paper reports a national figure of $8,099 and a 2027 benchmark of about $800 per month in
the median expansion state, ranging about $490 to $1,340 across states. This script reproduces those numbers
independently and records every judgment call in the output.

Judgment calls (all flagged per state in `basis`):
- Trend periods: FY2023 to 2027 = 4 years. Chosen because it reproduces the paper's published min ($490,
  Rhode Island) and max ($1,340, Washington). Recorded as TREND_YEARS.
- Non-expansion states have no new adult group. They use the "other adult" full-benefit figure (parents,
  caretakers, pregnancy), flagged `other_adult`. The authors' companion workbook does the same (confirmed 2026-12-01).
- Texas reports a $67,810 "new adult" figure for a tiny group despite not expanding; treated as non-expansion.
- North Carolina expanded in December 2023, too late for a usable FY 2023 new adult figure, and Vermont's row is
  suppressed. Both use KFF's CY 2024 spending per full-benefit expansion adult, trended 3 years to 2027, flagged
  `kff_expansion`, exactly as the authors' workbook does (Cost benchmarks tab).

Usage: python3 build_pmpm.py   (reads raw/macpac_exhibit22_fy2023.txt, writes inputs/pmpm_by_state.csv)
"""
from __future__ import annotations

import csv
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw" / "macpac_exhibit22_fy2023.txt"
OUT = HERE / "inputs" / "pmpm_by_state.csv"

TREND_MID = 0.05
TREND_LOW = 0.044
TREND_HIGH = 0.067
TREND_YEARS = 4
SOURCE = "MACPAC MACStats Exhibit 22, FY 2023 (Feb 2026 data book)"

# States that had not expanded Medicaid as of FY 2023 (MACPAC shows a dash for their new adult group).
NON_EXPANSION = {"AL", "FL", "GA", "KS", "MS", "SC", "TN", "TX", "WI", "WY"}
# KFF, "Medicaid Spending per Full-Benefit Enrollee," CY 2024, expansion adults ($ per year), as the authors'
# workbook uses them for these two states; trended from 2024, so 3 years to 2027.
KFF_CY2024_EXPANSION = {"NC": 6092.9, "VT": 6848.9}
KFF_TREND_YEARS = 3
KFF_SOURCE = "KFF Medicaid spending per full-benefit enrollee, CY 2024, expansion adults (as in the authors' workbook)"

NAMES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
    "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
    "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
    "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
COLS = ["total_all", "total_full", "child_all", "child_full", "newadult_all", "newadult_full",
        "otheradult_all", "otheradult_full", "disabled_all", "disabled_full", "aged_all", "aged_full"]
NUM = r"\$?([\d,]+|–)"


def parse() -> tuple[dict[str, dict[str, float | None]], dict[str, float | None]]:
    """Return {abbr: {col: value}} and the national Total row. pdftotext sometimes puts a state's name and a
    footnote marker on one line and its numbers on the next, so names are matched, then the next 12 numbers."""
    text = RAW.read_text()
    rows: dict[str, dict[str, float | None]] = {}
    national: dict[str, float | None] = {}
    lines = text.splitlines()
    names_sorted = sorted(list(NAMES) + ["Total"], key=len, reverse=True)
    i = 0
    while i < len(lines):
        line = lines[i]
        hit = next((n for n in names_sorted if re.match(rf"^\s*{re.escape(n)}(?![A-Za-z])", line)), None)
        if hit:
            rest = line.split(hit, 1)[1]
            nums = re.findall(NUM, rest)
            # Footnote markers (single digits right after the name) are not data.
            if len(nums) < 12 and i + 1 < len(lines):
                nums = re.findall(NUM, lines[i + 1])
                i += 1
            if len(nums) >= 12:
                vals = [None if v == "–" else float(v.replace(",", "")) for v in nums[-12:]]
                rec = dict(zip(COLS, vals))
                if hit == "Total":
                    national = rec
                else:
                    rows[NAMES[hit]] = rec
            elif hit == "Vermont":
                rows["VT"] = {c: None for c in COLS}
        i += 1
    return rows, national


def main() -> None:
    rows, national = parse()
    assert national.get("newadult_full") == 8099, f"national new adult full-benefit should be $8,099, got {national}"
    # Vermont's row is suppressed (footnote 10 values); force it to fallback.
    rows["VT"] = {c: None for c in COLS}
    missing = set(NAMES.values()) - set(rows)
    assert not missing, f"states not parsed: {missing}"

    f_mid, f_lo, f_hi = ((1 + r) ** TREND_YEARS for r in (TREND_MID, TREND_LOW, TREND_HIGH))
    out = []
    for ab in sorted(rows):
        r = rows[ab]
        if ab in KFF_CY2024_EXPANSION:
            base = KFF_CY2024_EXPANSION[ab]
            g_mid, g_lo, g_hi = ((1 + r) ** KFF_TREND_YEARS for r in (TREND_MID, TREND_LOW, TREND_HIGH))
            out.append({
                "state": ab, "basis": "kff_expansion", "fy2023_annual": int(base),
                "pmpm_2027": round(base * g_mid / 12), "pmpm_2027_low": round(base * g_lo / 12),
                "pmpm_2027_high": round(base * g_hi / 12), "source": KFF_SOURCE,
            })
            continue
        if ab in NON_EXPANSION:
            annual, basis = r["otheradult_full"], "other_adult"
        else:
            annual, basis = r["newadult_full"], "new_adult"
        assert annual and annual > 0, (ab, r)
        out.append({
            "state": ab, "basis": basis, "fy2023_annual": int(annual),
            "pmpm_2027": round(annual * f_mid / 12), "pmpm_2027_low": round(annual * f_lo / 12),
            "pmpm_2027_high": round(annual * f_hi / 12), "source": SOURCE,
        })
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    exp = [o["pmpm_2027"] for o in out if o["basis"] == "new_adult"]
    print(f"national: ${national['newadult_full']:,.0f}/yr -> ${national['newadult_full'] * f_mid / 12:,.0f}/mo in 2027")
    print(f"expansion states (n={len(exp)}): median ${statistics.median(exp):,.0f}, min ${min(exp):,}, max ${max(exp):,}")
    lo = min(out, key=lambda o: o["pmpm_2027"]); hi = max(out, key=lambda o: o["pmpm_2027"])
    print(f"all states: min {lo['state']} ${lo['pmpm_2027']}, max {hi['state']} ${hi['pmpm_2027']}")
    print("non-expansion (other adult):", {o["state"]: o["pmpm_2027"] for o in out if o["basis"] == "other_adult"})


if __name__ == "__main__":
    main()
