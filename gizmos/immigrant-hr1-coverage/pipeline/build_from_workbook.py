"""Rebuild inputs/state_counts.csv from the authors' companion workbook, so the gizmo draws on their numbers directly.

The workbook ("Immigrant Coverage White Paper.xlsx", 17A, November 13, 2026, shared by Harrison Phelps on
2026-12-01) is marked confidential, so it is read from pipeline/raw/authors/ (gitignored) and never committed. The
numbers it produces are the ones the paper publishes; they ship in inputs/state_counts.csv like every other input.

Per state, from the State counts tab:
- Reported states (column J = Y, plus California and Florida, which report but are left out of calibration): the
  calibration point is the figure. Its range is the reported low and high where the state gave two numbers.
- Every other state: the midpoint of the two proxy models (column "Range midpoint"), with the min and max of the two
  models as its range.
- Both proxy estimates (A: share of noncitizens with public coverage, ACS 2024; B: share of ORR refugee arrivals
  FY2022-23 plus Ukrainian parolees) for every state, so the page can show what the models say next to a report.

Harrison's answers of 2026-12-01 override the workbook where they differ (OVERRIDES below). Columns this script does
not own (counts_what, public_check, public_source, count_type and so on) are kept from the existing CSV.

Usage: python3 build_from_workbook.py [path/to/workbook.xlsx]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
DEFAULT_XLSX = HERE / "raw" / "authors" / "companion_workbook_2026-11-13.xlsx"
CSV_PATH = HERE / "inputs" / "state_counts.csv"
SOURCE = "17A companion workbook, State counts tab (2026-11-13)"

# Harrison Phelps, 2026-12-01: "MA 2,500, IL 9,300, NM 2,350 and AZ 29,000. NC is unresolved (14K-29K), and VT needs
# a dated source. CT stays at 3,200." MA, AZ and CT already match the workbook.
OVERRIDES = {"IL": 9300, "NM": 2350}
NOTES = {
    "IL": "9,300 per Harrison Phelps (2026-12-01); published figures run 8,500 to 10,000.",
    "NM": "2,350 per Harrison Phelps (2026-12-01).",
    "NC": "Unresolved per the authors: 29,000 identified (KFF Health News) against ~14,000 (NC Newsline).",
    "VT": "Needs a dated source per the authors; 500 to 600 from undated press.",
    "CT": "3,200 per the state and the authors; a ~4,000 figure was not located.",
}
REPORTED_OUTSIDE_CALIBRATION = {"California", "Florida"}


def num(v) -> float | None:
    if v is None or v == "":
        return None
    return float(v)


def read_workbook(path: Path) -> dict[str, dict]:
    ws = openpyxl.load_workbook(path, data_only=True)["State counts"]
    rows = list(ws.iter_rows(values_only=True))
    head_i = next(i for i, r in enumerate(rows) if r[0] == "State")
    head = list(rows[head_i])
    col = {name: head.index(name) for name in head if name}
    need = ["State", "Calibration point", "Use in calibration (Y/N)", "Reported low", "Reported high",
            "Proxy A estimate", "Proxy B estimate", "Range low", "Range high", "Range midpoint"]
    missing = [n for n in need if n not in col]
    if missing:
        raise SystemExit(f"STOP: workbook State counts tab lacks columns {missing}; has it changed shape?")
    out = {}
    for r in rows[head_i + 1:]:
        name = r[col["State"]]
        if not name or str(name).startswith(("Total", "Method", "Each", "Range", "Limits", "Verification")):
            continue
        out[str(name)] = {k: r[col[k]] for k in need}
    if len(out) != 51:
        raise SystemExit(f"STOP: expected 51 states and DC in the workbook, found {len(out)}")
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_XLSX
    if not path.exists():
        raise SystemExit(f"STOP: {path} not found. Put the authors' workbook there (it is gitignored).")
    wb = read_workbook(path)
    with CSV_PATH.open() as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    for extra in ("model_a", "model_b"):
        if extra not in fields:
            fields.insert(fields.index("kind"), extra)

    changes = []
    for row in rows:
        w = wb.get(row["name"])
        if w is None:
            raise SystemExit(f"STOP: {row['name']} is not in the workbook")
        reported = w["Use in calibration (Y/N)"] == "Y" or row["name"] in REPORTED_OUTSIDE_CALIBRATION
        if reported:
            est = num(w["Calibration point"])
            lo, hi = num(w["Reported low"]), num(w["Reported high"])
        else:
            est = num(w["Range midpoint"])
            lo, hi = num(w["Range low"]), num(w["Range high"])
        est = float(OVERRIDES.get(row["state"], est))
        if lo is not None and hi is not None:
            lo, hi = min(lo, est), max(hi, est)
        keep_range = lo is not None and hi is not None and round(lo) != round(hi)
        new = {
            "estimate": str(round(est)),
            "low": str(round(lo)) if keep_range else "",
            "high": str(round(hi)) if keep_range else "",
            "kind": "reported" if reported else "modeled",
            "model_a": str(round(num(w["Proxy A estimate"]) or 0)),
            "model_b": str(round(num(w["Proxy B estimate"]) or 0)),
            "source": SOURCE,
            "as_of": "2026-11-13",
        }
        if row["state"] in NOTES:
            new["note"] = NOTES[row["state"]]
        if row.get("kind") and row["kind"] != new["kind"]:
            raise SystemExit(f"STOP: {row['name']} changes kind ({row['kind']} -> {new['kind']}); check by hand")
        if row.get("estimate") != new["estimate"]:
            changes.append(f"{row['state']}: {row.get('estimate')} -> {new['estimate']}")
        row.update(new)

    with CSV_PATH.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    total = sum(float(r["estimate"]) for r in rows)
    print(f"wrote {CSV_PATH.name}: {len(rows)} states, total {total:,.0f}; {len(changes)} estimates changed")
    for c in changes:
        print("  ", c)


if __name__ == "__main__":
    main()
