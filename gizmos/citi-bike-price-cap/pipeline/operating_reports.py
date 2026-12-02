"""Parse Citi Bike monthly operating reports (raw/operating-reports/*.txt).

The reports are the operator's contractually required monthly filings to DOT.
Revenue figures are preliminary and unaudited (each report says so); trip and
membership counts are what the trip-file QA reconciles against.
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIR = HERE / "raw" / "operating-reports"


def _num(s: str) -> float:
    return float(s.replace(",", "").replace("$", ""))


def parse(path: Path) -> dict:
    t = re.sub(r"\s+", " ", path.read_text())
    ym = re.search(r"operating_report_(\d{4}-\d{2})", path.name).group(1)
    out: dict = {"month": ym}
    m = re.search(r"There were ([\d,]+) trips in", t)
    out["trips"] = int(_num(m.group(1))) if m else None
    m = re.search(r"Annual members completed .*? recording ([\d,]+) trips, compared to ([\d,]+) trips by casual", t)
    out["member_trips"] = int(_num(m.group(1))) if m else None
    out["casual_trips"] = int(_num(m.group(2))) if m else None
    m = re.search(r"Total annual membership stands at ([\d,]+)", t)
    out["annual_members"] = int(_num(m.group(1))) if m else None
    m = re.search(r"average trip lasted (\d+) minutes (\d+) seconds", t)
    out["avg_trip_s"] = int(m.group(1)) * 60 + int(m.group(2)) if m else None
    for key, label in [
        ("ebike_surcharges_ytd", r"Ebike Surcharges & Other Fees"),
        ("memberships_ytd", r"Memberships"),
        ("casual_ytd", r"Casual Ridership"),
        ("lyft_pink_ytd", r"Lyft Pink"),
        ("sponsorship_ytd", r"Sponsorship"),
        ("tax_ytd", r"Tax"),
        ("total_ytd", r"TOTAL"),
    ]:
        m = re.search(label + r" -?\$?(-?[\d,]+\.\d\d) -?\$?(-?[\d,]+\.\d\d)", t)
        out[key] = _num(m.group(2)) if m else None
    return out


def load() -> list[dict]:
    return [parse(p) for p in sorted(DIR.glob("operating_report_*.txt"))]


if __name__ == "__main__":
    for r in load():
        print(r)
