"""Stage 03b: build state_current_ex_parte.json from CMS renewal data.

Observed share of completed Medicaid/CHIP renewals done ex parte (automatically),
per state, from CMS's "State Medicaid and CHIP Eligibility Processing Data"
(data.medicaid.gov). This is the Score A input to stage 04d.

Method (unchanged from the 2026-05-30 hand build this script replaces):
  - one row per (state, reporting period); the "Updated" (U) record is preferred
    over the "Original" (O) when it carries both renewed counts, else the O row;
  - rows missing either renewed-total or renewed-ex-parte are dropped;
  - rate = sum(renewed ex parte) / sum(renewed total), volume-weighted across
    every reporting period in the file (2023-03 onward).

Check: run against the 2026-05-30 window (--through 202602) on the September
2026 release, this reproduces the committed rates to within ~1 point per state.
The residual is CMS revising Updated counts between releases.

Run:
  python 03b_build_observed_ex_parte.py                 # download + rebuild
  python 03b_build_observed_ex_parte.py --csv path.csv  # use a local copy
  python 03b_build_observed_ex_parte.py --through 202602
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import date

import pandas as pd

import config

# The release CMS published on 2026-09-25 (reporting periods through 2026-06).
# Bump this when a newer release lands; the file name carries the release month.
RELEASE_URL = "https://download.medicaid.gov/data/renewal-dataset-september-2026-release.csv"
RAW_CSV = config.RAW_DIR / "cms_renewal_dataset_2026-09.csv"
OUT_JSON = config.PIPELINE_DIR / "state_current_ex_parte.json"

COL_RENEWED = "Beneficiaries Whose Coverage Was Renewed (Total)"
COL_EX_PARTE = "Beneficiaries Whose Coverage Was Renewed on an Ex Parte Basis"


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", "", regex=False), errors="coerce")


def build(csv_path, through: int | None) -> dict:
    df = pd.read_csv(csv_path, dtype=str)
    needed = {"State Abbreviation", "Reporting Period", "Original or Updated", COL_RENEWED, COL_EX_PARTE}
    missing = needed - set(df.columns)
    if missing:
        sys.exit(f"CMS renewal file is missing columns {sorted(missing)}; schema changed, stop and inspect.")

    df = df.rename(columns={
        "State Abbreviation": "abbr", "Reporting Period": "period",
        "Original or Updated": "ou", COL_RENEWED: "renewed", COL_EX_PARTE: "ex_parte",
    })
    df["period"] = pd.to_numeric(df["period"], errors="coerce").astype("Int64")
    df["renewed"] = _num(df["renewed"])
    df["ex_parte"] = _num(df["ex_parte"])
    if through is not None:
        df = df[df["period"] <= through]
    df = df.dropna(subset=["renewed", "ex_parte"])
    df = df[df["renewed"] > 0]
    df["prefer"] = (df["ou"].str.upper() == "U").astype(int)
    df = df.sort_values("prefer", ascending=False).drop_duplicates(["abbr", "period"])

    abbr_to_fips = {v["abbr"]: k for k, v in config.STATE_INFO.items()}
    g = df.groupby("abbr").agg(
        renewed_total=("renewed", "sum"), renewed_ex_parte=("ex_parte", "sum"),
        months_reported=("period", "count"),
    )
    states = {}
    for abbr, r in g.iterrows():
        fips = abbr_to_fips.get(abbr)
        if fips is None:
            continue  # territories etc.
        states[fips] = {
            "abbr": abbr,
            "observed_ex_parte_rate": round(float(r.renewed_ex_parte / r.renewed_total), 4),
            "renewed_total": int(r.renewed_total),
            "renewed_ex_parte": int(r.renewed_ex_parte),
            "months_reported": int(r.months_reported),
        }
    absent = sorted(set(abbr_to_fips) - set(g.index))
    if absent:
        print(f"  no renewal rows for: {', '.join(absent)}", file=sys.stderr)

    lo, hi = int(df["period"].min()), int(df["period"].max())
    nat = float(g.renewed_ex_parte.sum() / g.renewed_total.sum())
    period = f"{str(lo)[:4]}-{str(lo)[4:]} to {str(hi)[:4]}-{str(hi)[4:]}"
    return {
        "_meta": {
            "description": (
                "Observed share of completed Medicaid/CHIP renewals conducted on an ex parte (automatic) "
                "basis, by state. Volume-weighted across all reporting periods: rate = sum(renewed_ex_parte) / "
                "sum(renewed_total). 'Updated' records preferred over 'Original' per (state, reporting_period). "
                "Built by 03b_build_observed_ex_parte.py."
            ),
            "source": (
                "CMS State Medicaid and CHIP Eligibility Processing Data (data.medicaid.gov dataset "
                f"5abea2e0-3f8e-4b49-a50d-d63d5fd9103c), September 2026 release, reporting periods {period}."
            ),
            "source_url": RELEASE_URL,
            "interpretation": (
                "This measures realized auto-renewal capability for income/eligibility verification during and "
                "after the unwinding. It is the best available empirical proxy for whether a state can clear an "
                "enrollee without forcing them to act. It is necessary but not sufficient for OBBBA "
                "work-requirement verification, which also needs hours/exemption data feeds (captured separately "
                "in the data_sources score). CMS notes some states undercount ex parte renewals."
            ),
            "national_rate": round(nat, 4),
            "period": period,
            "retrieved": date.today().isoformat(),
        },
        "states": dict(sorted(states.items())),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="local copy of the CMS renewal CSV (skips download)")
    ap.add_argument("--through", type=int, help="last reporting period to include, YYYYMM")
    ap.add_argument("--dry-run", action="store_true", help="print the diff vs the committed file, write nothing")
    args = ap.parse_args()

    csv_path = args.csv or RAW_CSV
    if not args.csv and not RAW_CSV.exists():
        print(f"Downloading {RELEASE_URL}")
        urllib.request.urlretrieve(RELEASE_URL, RAW_CSV)

    payload = build(csv_path, args.through)
    old = json.loads(OUT_JSON.read_text())["states"] if OUT_JSON.exists() else {}
    print(f"{len(payload['states'])} states, national {payload['_meta']['national_rate']:.4f}, {payload['_meta']['period']}")
    for fips, rec in payload["states"].items():
        prev = old.get(fips, {}).get("observed_ex_parte_rate")
        if prev is not None and abs(rec["observed_ex_parte_rate"] - prev) >= 0.01:
            print(f"  {rec['abbr']}: {prev:.4f} -> {rec['observed_ex_parte_rate']:.4f}")
    if args.dry_run:
        return
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"-> {OUT_JSON.relative_to(config.REPO_ROOT)}")


if __name__ == "__main__":
    main()
