#!/usr/bin/env python3
"""Price every member e-bike ride before and after the cap.

Scenarios (all per-minute fees, before sales tax, billed per started minute):

  replication   2025 rides at the prices in force on each ride's date (24c
                then 25c/min, $4.80 then $5.00 Manhattan cap) vs the same rates
                with the $3.65 cap: City Hall's "if this cap had been in place
                just last year ... using the numbers of prices as they were
                last year." Target: $10,932,958 and "roughly five million rides".
  forward_2025  the same 2025 rides at 2026 prices (27c, $5.40 Manhattan cap)
                vs the deal (2026 rates frozen, $3.65 cap): a year of riding
                at the prices the freeze locks in.
  forward_ttm   the most recent twelve months whose files reconcile with the
                operating reports, at 2026 prices vs the deal (run only when
                all twelve months pass QA).

Sensitivities on the replication: exact seconds instead of started minutes,
no Manhattan rule, and tax-inclusive (x 1.08875).

Ride filters: member + electric_bike; 0 < duration <= 24h; deduplicated on
ride_id across monthly files; assigned to the month it started.
A ride "crosses Manhattan" when exactly one of its start and end stations is
in Manhattan (citibikenyc.com: rides "that enter or exit Manhattan"). Rides
with no end station can't be classified and are treated as not crossing
(counted in the output).

Engine check: total 2025 e-bike per-minute fees (member + casual) from the
same files, compared with the operating reports' 2025 "Ebike Surcharges &
Other Fees" ($96.2M; includes other fees and is before refunds).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import duckdb
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pricing as P  # noqa: E402

DATA_ROOT = Path(os.environ.get("CITIBIKE_DATA", Path.home() / "Downloads" / "citibike"))
PARQ = DATA_ROOT / "parquet"
OUT = HERE / "out"
TOL = 0.02


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET threads TO 8")
    files = sorted(str(p) for p in PARQ.glob("*.parquet"))
    stations = pd.read_parquet(OUT / "stations.parquet")[["station_id", "boro_name", "GEOID", "nta2020", "median_hh_income", "near_nycha"]]
    con.register("stations_df", stations)
    con.execute("CREATE TABLE stations AS SELECT * FROM stations_df")
    con.execute(
        f"""
        CREATE VIEW rides AS
        WITH raw AS (
          SELECT * FROM read_parquet({files!r})
          QUALIFY row_number() OVER (PARTITION BY ride_id ORDER BY started_at) = 1
        )
        SELECT r.ride_id, r.rideable_type, r.member_casual, r.started_at,
               r.started_at::DATE AS day,
               strftime(r.started_at, '%Y-%m') AS ym,
               r.duration_s,
               ceil(r.duration_s / 60.0) AS mins,
               r.duration_s / 60.0 AS mins_exact,
               r.start_station_id, r.end_station_id,
               s.boro_name AS start_boro, e.boro_name AS end_boro,
               (e.boro_name IS NOT NULL AND ((s.boro_name = 'Manhattan') <> (e.boro_name = 'Manhattan'))) AS crosses,
               (r.end_station_id IS NULL) AS no_end
        FROM raw r
        LEFT JOIN stations s ON s.station_id = r.start_station_id
        LEFT JOIN stations e ON e.station_id = r.end_station_id
        WHERE r.duration_s > 0 AND r.duration_s <= 86400
        """
    )
    return con


def fee_by_date(minutes: str, crosses: str, capped: bool) -> str:
    """Fee using the schedule in force on `day` (pre-deal schedules), optionally with the cap layered on."""
    parts = []
    for s in reversed([s for s in P.SCHEDULES if s.deal_cap is None]):
        sched = P.with_cap(s) if capped else s
        parts.append(f"WHEN day >= DATE '{s.start.isoformat()}' THEN {P.sql_member_ebike_fee(minutes, crosses, sched)}")
    return "(CASE " + " ".join(parts) + " END)"


def scenario(con, where: str, before: str, after: str) -> dict:
    r = con.execute(
        f"""
        SELECT count(*) AS rides,
               sum(({before}) - ({after})) AS savings,
               sum(((({before}) - ({after})) > 0.005)::INT) AS rides_saving,
               sum(({before})) AS fees_before,
               sum(({after})) AS fees_after,
               sum(CASE WHEN ({after}) < {P.DEAL_CAP} - 0.005 THEN ({after}) ELSE 0 END) AS fees_after_below_cap,
               sum(crosses::INT) AS crossing_rides,
               sum(no_end::INT) AS no_end_rides
        FROM rides
        WHERE member_casual = 'member' AND rideable_type = 'electric_bike' AND {where}
        """
    ).fetchdf().iloc[0]
    return {k: (float(v) if k in ("savings", "fees_before", "fees_after", "fees_after_below_cap") else int(v)) for k, v in r.items()}


def reconciled_months() -> list[str]:
    qa = pd.read_csv(OUT / "qa_monthly.csv")
    ok = qa[(qa.trips_vs_report.abs() <= TOL)]
    return sorted(ok.month.tolist())


def main() -> None:
    con = connect()
    S26, DEAL = P.BY_NAME["2026"], P.BY_NAME["deal"]
    y2025 = "day BETWEEN DATE '2025-01-01' AND DATE '2025-12-31'"
    out: dict = {}

    out["replication"] = scenario(con, y2025, fee_by_date("mins", "crosses", False), fee_by_date("mins", "crosses", True))
    out["replication_exact_seconds"] = scenario(con, y2025, fee_by_date("mins_exact", "crosses", False), fee_by_date("mins_exact", "crosses", True))
    out["replication_no_manhattan_rule"] = scenario(con, y2025, fee_by_date("mins", "FALSE", False), fee_by_date("mins", "FALSE", True))
    t = dict(out["replication"])
    for k in ("savings", "fees_before", "fees_after", "fees_after_below_cap"):
        t[k] *= 1 + P.TAX_RATE
    out["replication_tax_inclusive"] = t

    out["forward_2025"] = scenario(con, y2025, P.sql_member_ebike_fee("mins", "crosses", S26), P.sql_member_ebike_fee("mins", "crosses", DEAL))

    months = reconciled_months()
    ttm = [m for m in months if m >= "2025-11"][-12:]
    expected = pd.period_range(end=pd.Period(ttm[-1]) if ttm else None, periods=12, freq="M").strftime("%Y-%m").tolist() if ttm else []
    if ttm and ttm == expected:
        w = "ym IN (" + ",".join(f"'{m}'" for m in ttm) + ")"
        out["forward_ttm"] = scenario(con, w, P.sql_member_ebike_fee("mins", "crosses", S26), P.sql_member_ebike_fee("mins", "crosses", DEAL))
        out["forward_ttm"]["months"] = ttm
    else:
        out["forward_ttm"] = {"skipped": True, "reason": "twelve consecutive reconciled months after 2025-10 not available", "reconciled_months": months}

    months_2025 = con.execute(f"SELECT count(DISTINCT ym) FROM rides WHERE {y2025}").fetchone()[0]
    out["months_2025_present"] = int(months_2025)
    if months_2025 != 12:
        print(f"WARNING: only {months_2025} months of 2025 present; totals are partial")

    # Sensitivity: the latest twelve months on disk, whether or not each has an operating report to reconcile
    # against (Citi Bike never posted May 2026, and October 2026 isn't out yet). Labeled, never the headline.
    latest = con.execute("SELECT DISTINCT ym FROM rides WHERE ym >= '2025-11' ORDER BY ym").fetchdf().ym.tolist()[-12:]
    if len(latest) == 12:
        w = "ym IN (" + ",".join(f"'{m}'" for m in latest) + ")"
        out["forward_latest12_unreconciled"] = scenario(con, w, P.sql_member_ebike_fee("mins", "crosses", S26), P.sql_member_ebike_fee("mins", "crosses", DEAL))
        out["forward_latest12_unreconciled"]["months"] = latest
        out["forward_latest12_unreconciled"]["months_without_report"] = [m for m in latest if m not in months]

    # Commuting: weekday rush hours (starts 6-9:59am and 4-7:59pm, Mon-Fri) against everything else, and how much of
    # the savings sits on station pairs used over and over at rush hour (100+ cap-saving rush-hour rides a year, either
    # direction), the fingerprint a daily long commute would leave. Commuters who switch docks dilute the pair count.
    sv = f"({P.sql_member_ebike_fee('mins', 'crosses', S26)} - {P.sql_member_ebike_fee('mins', 'crosses', DEAL)})"
    rush = "(isodow(started_at) <= 5 AND (hour(started_at) BETWEEN 6 AND 9 OR hour(started_at) BETWEEN 16 AND 19))"
    cm = con.execute(
        f"""
        WITH r AS (SELECT *, {sv} AS sav, {rush} AS rush FROM rides
                   WHERE member_casual = 'member' AND rideable_type = 'electric_bike' AND {y2025}),
        p AS (SELECT least(start_station_id, end_station_id) a, greatest(start_station_id, end_station_id) b, sum(sav) s,
                     sum(CASE WHEN rush AND sav > 0.005 THEN 1 ELSE 0 END) n
              FROM r WHERE end_station_id IS NOT NULL GROUP BY 1, 2)
        SELECT (SELECT avg(rush::INT) FROM r) AS rush_ride_share,
               (SELECT sum(CASE WHEN rush THEN sav ELSE 0 END) / sum(sav) FROM r) AS rush_savings_share,
               (SELECT sum(CASE WHEN n >= 100 THEN s ELSE 0 END) / sum(s) FROM p) AS repeat_pair_savings_share,
               (SELECT count(*) FROM p WHERE n >= 100) AS repeat_pairs,
               (SELECT sum(CASE WHEN crosses THEN sav ELSE 0 END) / sum(sav) FROM r) AS crossing_savings_share,
               (SELECT avg(crosses::INT) FROM r) AS crossing_ride_share
        """
    ).fetchdf().iloc[0]
    out["commute"] = {k: float(v) for k, v in cm.items()}
    # Where the savings sit by kind of trip: within Manhattan, within one other borough, across the Manhattan line
    # (the old $5.40 cap applied), between two other boroughs, or no end station. Within-Manhattan rides carry the
    # largest block of savings by volume; Manhattan-line rides save the most per ride despite the old cap.
    kind = """CASE WHEN end_boro IS NULL THEN 'no_end' WHEN crosses THEN 'crosses_manhattan'
                   WHEN start_boro = 'Manhattan' THEN 'within_manhattan' WHEN start_boro = end_boro THEN 'within_other_borough'
                   ELSE 'between_other_boroughs' END"""
    kd = con.execute(
        f"""
        WITH r AS (SELECT {sv} AS sav, {kind} AS kind FROM rides
                   WHERE member_casual = 'member' AND rideable_type = 'electric_bike' AND {y2025})
        SELECT kind, count(*) / sum(count(*)) OVER () AS ride_share, sum(sav) / sum(sum(sav)) OVER () AS savings_share,
               sum(sav) / count(*) AS savings_per_ride
        FROM r GROUP BY kind ORDER BY kind
        """
    ).fetchdf()
    out["commute"]["by_kind"] = {row.kind: {"ride_share": float(row.ride_share), "savings_share": float(row.savings_share),
                                            "savings_per_ride": float(row.savings_per_ride)} for row in kd.itertuples()}

    # Engine check against the operating reports' 2025 e-bike surcharge line.
    eb = con.execute(
        f"""
        SELECT
          sum(CASE WHEN member_casual = 'member' THEN {fee_by_date('mins', 'crosses', False)} END) AS member_fees,
          sum(CASE WHEN member_casual = 'casual' THEN mins * (CASE WHEN day >= DATE '2025-01-06' THEN 0.38 ELSE 0.36 END) END) AS casual_fees,
          sum(CASE WHEN member_casual = 'casual' THEN 1 ELSE 0 END) AS casual_rides
        FROM rides WHERE rideable_type = 'electric_bike' AND {y2025}
        """
    ).fetchdf().iloc[0]
    out["engine_check_2025"] = {
        "member_ebike_fees": float(eb.member_fees),
        "casual_ebike_per_minute_fees": float(eb.casual_fees),
        "total": float(eb.member_fees + eb.casual_fees),
        "operating_reports_ebike_surcharges_and_other_fees": 96186451.26,
    }

    # Who: counts by member/casual and bike type in 2025, for context.
    mix = con.execute(f"SELECT member_casual, rideable_type, count(*) n FROM rides WHERE {y2025} GROUP BY 1, 2 ORDER BY 1, 2").fetchdf()
    out["mix_2025"] = mix.to_dict(orient="records")

    # Duration histogram for member e-bike rides (2025), with per-bin savings at 2026 prices vs the deal.
    hist = con.execute(
        f"""
        SELECT LEAST(mins, 121) AS minute, count(*) AS rides,
               sum(crosses::INT) AS crossing_rides,
               sum({P.sql_member_ebike_fee('mins', 'crosses', S26)} - {P.sql_member_ebike_fee('mins', 'crosses', DEAL)}) AS savings_fwd,
               sum({fee_by_date('mins', 'crosses', False)} - {fee_by_date('mins', 'crosses', True)}) AS savings_rep
        FROM rides WHERE member_casual = 'member' AND rideable_type = 'electric_bike' AND {y2025}
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    hist.to_csv(OUT / "duration_hist_2025.csv", index=False)

    # Duration distribution relative to the mean, for the calculator (200 quantiles of minutes/mean).
    q = con.execute(
        f"""
        WITH m AS (SELECT duration_s / 60.0 AS x FROM rides WHERE member_casual = 'member' AND rideable_type = 'electric_bike' AND {y2025}),
        mu AS (SELECT avg(x) AS mean FROM m)
        SELECT (SELECT mean FROM mu) AS mean_minutes,
               quantile_cont(x / (SELECT mean FROM mu), [{','.join(str((i + 0.5) / 200) for i in range(200))}]) AS q
        FROM m
        """
    ).fetchone()
    out["member_ebike_mean_minutes_2025"] = float(q[0])
    (OUT / "duration_ratio_quantiles.json").write_text(json.dumps({"mean_minutes": float(q[0]), "ratios": [round(v, 5) for v in q[1]]}) + "\n")

    # Per-station savings (start station), both scenarios, 2025 rides.
    st = con.execute(
        f"""
        SELECT start_station_id AS station_id,
               count(*) AS all_rides,
               sum((member_casual = 'member' AND rideable_type = 'electric_bike')::INT) AS member_ebike_rides,
               sum(CASE WHEN member_casual = 'member' AND rideable_type = 'electric_bike'
                        THEN {P.sql_member_ebike_fee('mins', 'crosses', S26)} - {P.sql_member_ebike_fee('mins', 'crosses', DEAL)} ELSE 0 END) AS savings_fwd,
               sum(CASE WHEN member_casual = 'member' AND rideable_type = 'electric_bike'
                        THEN {fee_by_date('mins', 'crosses', False)} - {fee_by_date('mins', 'crosses', True)} ELSE 0 END) AS savings_rep,
               sum(CASE WHEN member_casual = 'member' AND rideable_type = 'electric_bike'
                        AND {P.sql_member_ebike_fee('mins', 'crosses', S26)} - {P.sql_member_ebike_fee('mins', 'crosses', DEAL)} > 0.005 THEN 1 ELSE 0 END) AS rides_saving_fwd
        FROM rides WHERE {y2025} AND start_station_id IS NOT NULL
        GROUP BY 1
        """
    ).fetchdf()
    st.to_parquet(OUT / "station_savings_2025.parquet", index=False)

    (OUT / "savings_summary.json").write_text(json.dumps(out, indent=2, default=float) + "\n")
    for k in ("replication", "replication_exact_seconds", "replication_no_manhattan_rule", "replication_tax_inclusive", "forward_2025", "forward_ttm"):
        v = out[k]
        if v.get("skipped"):
            print(f"{k}: skipped ({v['reason']})")
            continue
        print(f"{k:32s} savings ${v['savings']:,.0f}  rides saving {v['rides_saving']:,} of {v['rides']:,}")
    e = out["engine_check_2025"]
    print(f"engine check: modeled 2025 e-bike fees ${e['total']:,.0f} vs reported surcharges+fees ${e['operating_reports_ebike_surcharges_and_other_fees']:,.0f}")


if __name__ == "__main__":
    main()
