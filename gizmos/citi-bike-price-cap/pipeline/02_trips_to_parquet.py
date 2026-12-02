#!/usr/bin/env python3
"""Convert each monthly trip zip into one typed parquet file, then QA it.

Kept per ride: ride_id, rideable_type, started_at, ended_at, start/end
station id + name + lat/lng, member_casual, and duration_s (ended - started).

QA flags (kept, not dropped, so every exclusion is countable):
  dur_neg       ended_at before started_at
  dur_over_24h  rides longer than a day (lost/stolen or system artifacts)
  false_start   under 60 seconds and docked where it started (Citi Bike's
                own published data used to drop these as false starts)
  no_end        missing end station (bike not docked at a station)

The QA table (out/qa_monthly.csv) compares each month's ride count with the
trip total in Citi Bike's monthly operating report. Per CLAUDE.md a 2025
month that doesn't reconcile stops the run; it is not patched.
"""
from __future__ import annotations

import csv
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import operating_reports  # noqa: E402

DATA_ROOT = Path(os.environ.get("CITIBIKE_DATA", Path.home() / "Downloads" / "citibike"))
RAW = DATA_ROOT / "raw"
PARQ = DATA_ROOT / "parquet"
OUT = HERE / "out"
TOLERANCE = 0.005  # trip files within 0.5% of the operating report's trip count
# From March 2025 the operating reports' "There were N trips" includes the
# Jersey City/Hoboken system (NYC files + JC files match the reports to within
# a few hundred rides; NYC alone runs ~2% short). Jan-Feb 2025 are NYC only.
REPORT_INCLUDES_JC_FROM = "202503"

COLUMNS = {
    "ride_id": "VARCHAR",
    "rideable_type": "VARCHAR",
    "started_at": "TIMESTAMP",
    "ended_at": "TIMESTAMP",
    "start_station_name": "VARCHAR",
    "start_station_id": "VARCHAR",
    "end_station_name": "VARCHAR",
    "end_station_id": "VARCHAR",
    "start_lat": "DOUBLE",
    "start_lng": "DOUBLE",
    "end_lat": "DOUBLE",
    "end_lng": "DOUBLE",
    "member_casual": "VARCHAR",
}


def convert(zpath: Path, dest: Path) -> None:
    con = duckdb.connect()
    with tempfile.TemporaryDirectory(dir=DATA_ROOT) as tmp:
        with zipfile.ZipFile(zpath) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
            for n in names:
                z.extract(n, tmp)
        files = [str(Path(tmp) / n) for n in names]
        cols = ", ".join(f"'{k}': '{v}'" for k, v in COLUMNS.items())
        con.execute(
            f"""
            COPY (
              SELECT *,
                     date_diff('millisecond', started_at, ended_at) / 1000.0 AS duration_s
              FROM read_csv({files!r}, header = true, columns = {{{cols}}},
                            timestampformat = '%Y-%m-%d %H:%M:%S.%g', ignore_errors = false)
            ) TO '{dest}' (FORMAT parquet, COMPRESSION zstd)
            """
        )


def jc_rides(month: str) -> int | None:
    z = next(iter(RAW.glob(f"JC-{month}-citibike-tripdata*.zip")), None)
    if z is None:
        return None
    n = 0
    with zipfile.ZipFile(z) as zf:
        for info in zf.infolist():
            if info.filename.lower().endswith(".csv") and not info.filename.startswith("__MACOSX"):
                with zf.open(info) as fh:
                    n += sum(1 for _ in fh) - 1
    return n


def qa(dest: Path, month: str, report: dict | None) -> dict:
    con = duckdb.connect()
    r = con.execute(
        f"""
        SELECT count(*) AS rides,
               count(DISTINCT ride_id) AS unique_ids,
               sum((member_casual = 'member')::INT) AS member_rides,
               sum((rideable_type = 'electric_bike')::INT) AS ebike_rides,
               sum((rideable_type = 'electric_bike' AND member_casual = 'member')::INT) AS member_ebike_rides,
               sum((duration_s < 0)::INT) AS dur_neg,
               sum((duration_s > 86400)::INT) AS dur_over_24h,
               sum((duration_s < 60 AND start_station_id = end_station_id)::INT) AS false_start,
               sum((end_station_id IS NULL)::INT) AS no_end,
               min(started_at)::VARCHAR AS first_start,
               max(started_at)::VARCHAR AS last_start,
               sum((strftime(started_at, '%Y-%m') <> '{month[:4]}-{month[4:]}')::INT) AS outside_month
        FROM '{dest}'
        """
    ).fetchdf().iloc[0].to_dict()
    r = {"month": f"{month[:4]}-{month[4:]}", **{k: (int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in r.items()}}
    r["jc_rides"] = jc_rides(month)
    r["report_basis"] = "nyc+jc" if month >= REPORT_INCLUDES_JC_FROM else "nyc"
    compare = r["rides"] + (r["jc_rides"] or 0) if r["report_basis"] == "nyc+jc" else r["rides"]
    if r["report_basis"] == "nyc+jc" and r["jc_rides"] is None:
        compare = None
    if report and report["trips"] and compare is not None:
        r["report_trips"] = report["trips"]
        r["trips_vs_report"] = round(compare / report["trips"] - 1, 5)
    else:
        r["report_trips"] = report["trips"] if report else None
        r["trips_vs_report"] = None
    return r


def main() -> None:
    PARQ.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    reports = {r["month"].replace("-", ""): r for r in operating_reports.load()}
    rows = []
    import json
    done = json.loads((RAW / "manifest.json").read_text()) if (RAW / "manifest.json").exists() else {}
    for zpath in sorted(RAW.glob("2*-citibike-tripdata*.zip")):
        month = zpath.name[:6]
        if zpath.name not in done or done[zpath.name]["bytes"] != zpath.stat().st_size:
            print(f"skip  {zpath.name} (download not finished)", flush=True)
            continue
        dest = PARQ / f"{month}.parquet"
        if not dest.exists() or dest.stat().st_mtime < zpath.stat().st_mtime:
            print(f"convert {zpath.name}", flush=True)
            tmp = dest.with_suffix(".tmp.parquet")
            convert(zpath, tmp)
            tmp.replace(dest)
        row = qa(dest, month, reports.get(month))
        rows.append(row)
        print(
            f"{row['month']}: {row['rides']:,} NYC + {row['jc_rides']} JC rides (report {row['report_trips'] or 'n/a'}, basis {row['report_basis']}), "
            f"diff {row['trips_vs_report']}, member e-bike {row['member_ebike_rides']:,}",
            flush=True,
        )
    with (OUT / "qa_monthly.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    bad_2025 = [r for r in rows if r["month"].startswith("2025") and (r["trips_vs_report"] is None or abs(r["trips_vs_report"]) > TOLERANCE)]
    if bad_2025:
        print("\nSTOP: 2025 months do not reconcile with operating reports:")
        for r in bad_2025:
            print(f"  {r['month']}: files {r['rides']:,} vs report {r['report_trips']}")
        sys.exit(2)


if __name__ == "__main__":
    main()
