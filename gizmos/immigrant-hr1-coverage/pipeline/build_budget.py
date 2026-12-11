"""State budget context for the coverage needs calculator.

Source: NASBO State Expenditure Report (2025 edition), actual state fiscal year 2024, as republished by KFF's state
indicator "Total State Expenditures by Fund (in millions)". NASBO's own state tables need a paid account; KFF embeds
the same table in its page. Saved copy: raw/kff_total_state_expenditures_by_fund.html. Re-download with:

  curl -sSL -A "Mozilla/5.0" -o raw/kff_total_state_expenditures_by_fund.html \
    "https://www.kff.org/state-health-policy-data/state-indicator/total-state-expenditures-by-fund-in-millions/"

Columns (millions): general fund, other state funds, federal funds, bonds, total. "State funds" = general + other
state funds + bonds, i.e. everything except federal money; replacement coverage is paid from state money, so the
calculator compares against that.

Writes inputs/state_budgets.csv.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw" / "kff_total_state_expenditures_by_fund.html"
OUT = HERE / "inputs" / "state_budgets.csv"


def main() -> None:
    html = RAW.read_text()
    assert "SFY 2024" in html, "expected the SFY 2024 table; the KFF page has moved to another year, re-check columns"
    names = {r["name"]: r["state"] for r in csv.DictReader((HERE / "inputs" / "state_counts.csv").open())}
    rows = []
    for name, ab in names.items():
        m = re.search(r'\["' + re.escape(name) + r'",(?:"[^"]*",){5}"(\d+)","(\d+)","(\d+)","(\d+)","(\d+)"\]', html)
        assert m, f"no row for {name}"
        gf, other, fed, bonds, total = map(int, m.groups())
        assert abs(gf + other + fed + bonds - total) <= 3, (name, gf, other, fed, bonds, total)
        rows.append({"state": ab, "general_fund_m": gf, "other_state_funds_m": other, "federal_funds_m": fed,
                     "bonds_m": bonds, "total_m": total, "state_funds_m": gf + other + bonds,
                     "source": "NASBO State Expenditure Report 2025 (actual SFY 2024) via KFF state indicator"})
    rows.sort(key=lambda r: r["state"])
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    us = sum(r["total_m"] for r in rows)
    ca = next(r for r in rows if r["state"] == "CA")
    print(f"wrote {len(rows)} states; total ${us:,}M; CA state funds ${ca['state_funds_m']:,}M of ${ca['total_m']:,}M total")


if __name__ == "__main__":
    main()
