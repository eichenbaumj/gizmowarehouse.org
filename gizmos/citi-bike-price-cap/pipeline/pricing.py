"""Citi Bike NYC ride prices: the single source of truth for this analysis.

Every number here is a posted fee before sales tax (DOT's 2025 financial
report says ridership revenue "includes ... taxes", so riders pay NYC sales
tax on top; the tax-inclusive variant multiplies by TAX_RATE).

Sources (snapshots in raw/):
  2025 rates: Streetsblog 2024-12-29, 6sqft and amNY Jan 2025 (via research
    notes in the methodology file): member e-bike $0.24/min through Jan 5,
    $0.25/min from Jan 6; Manhattan in/out cap $5.00 for e-bike rides of 45
    minutes or less (raised from $4.80, set Jul 10 2024).
  2026 rates: raw/citibike_pricechange2026.txt: $0.27/min from Jan 5 2026,
    Manhattan cap $5.40, Reduced Fare e-bike $0.14/min, non-member $0.41/min.
  Deal: raw/citibike_memberebikecap.txt: from Jan 19 2027, at most $3.65 in
    per-minute fees for a member e-bike ride of 45 minutes or less; past 45
    minutes, $3.65 plus the member rate for each additional minute. Applies
    to annual, Reduced Fare, and Lyft Pink members; replaces the Manhattan
    cap and the 60 bonus e-bike minutes.

Billing granularity (ASSUMPTION; Citi Bike's pages don't say): per started minute (a 13 min 10 s ride is
billed as 14 minutes). The exact-seconds variant is kept for sensitivity.
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

TAX_RATE = 0.08875  # NYC combined sales tax
DEAL_CAP = 3.65
DEAL_CAP_MINUTES = 45
CLASSIC_INCLUDED_MEMBER = 45
CLASSIC_INCLUDED_CASUAL = 30
UNLOCK_CASUAL = 4.99
BONUS_EBIKE_MINUTES = 60  # per membership term; ends Jan 19 2027


@dataclass(frozen=True)
class Schedule:
    name: str
    start: dt.date  # first day in force
    member_ebike: float  # $/min, annual members
    rf_ebike: float  # $/min, Reduced Fare members
    member_overage: float  # $/min past the classic included time
    casual_per_min: float  # $/min, single ride / day pass, e-bike and overage
    manhattan_cap: float | None  # cap on member e-bike rides <=45 min that enter or exit Manhattan
    deal_cap: float | None  # the Jan 2027 flat cap (None before the deal)


SCHEDULES = [
    Schedule("2024H2", dt.date(2024, 7, 10), 0.24, 0.12, 0.24, 0.36, 4.80, None),
    Schedule("2025", dt.date(2025, 1, 6), 0.25, 0.12, 0.25, 0.38, 5.00, None),
    Schedule("2026", dt.date(2026, 1, 5), 0.27, 0.14, 0.27, 0.41, 5.40, None),
    Schedule("deal", dt.date(2027, 1, 19), 0.27, 0.14, 0.27, 0.41, None, DEAL_CAP),
]
BY_NAME = {s.name: s for s in SCHEDULES}


def with_cap(s: Schedule) -> Schedule:
    """The same rates with the $3.65 / 45-minute cap layered on (and the
    Manhattan cap dropped). with_cap(2025) is the counterfactual City Hall
    priced ("using the numbers of prices as they were last year");
    with_cap(2026) is the deal itself, since the deal freezes 2026 rates."""
    from dataclasses import replace

    return replace(s, name=f"{s.name}+cap", manhattan_cap=None, deal_cap=DEAL_CAP)


def schedule_on(day: dt.date) -> Schedule:
    live = [s for s in SCHEDULES if s.start <= day]
    if not live:
        raise ValueError(f"no schedule before {day}")
    return live[-1]


def billed_minutes(seconds: float, granularity: str = "ceil") -> float:
    if seconds <= 0:
        return 0.0
    if granularity == "ceil":
        return float(math.ceil(seconds / 60.0))
    if granularity == "exact":
        return seconds / 60.0
    raise ValueError(granularity)


def member_ebike_fee(minutes: float, s: Schedule, *, crosses_manhattan: bool = False, reduced_fare: bool = False) -> float:
    """Per-minute fees for one member e-bike ride (membership fee excluded)."""
    rate = s.rf_ebike if reduced_fare else s.member_ebike
    full = rate * minutes
    if s.deal_cap is not None:
        if minutes <= DEAL_CAP_MINUTES:
            return min(full, s.deal_cap)
        return s.deal_cap + rate * (minutes - DEAL_CAP_MINUTES)
    if crosses_manhattan and s.manhattan_cap is not None and minutes <= DEAL_CAP_MINUTES:
        return min(full, s.manhattan_cap)
    return full


def member_classic_fee(minutes: float, s: Schedule) -> float:
    return max(0.0, minutes - CLASSIC_INCLUDED_MEMBER) * s.member_overage


def casual_fee(minutes: float, s: Schedule, *, ebike: bool) -> float:
    """Single-ride price: $4.99 unlock covers 30 classic minutes; e-bikes pay per minute from the start."""
    if ebike:
        return UNLOCK_CASUAL + s.casual_per_min * minutes
    return UNLOCK_CASUAL + max(0.0, minutes - CLASSIC_INCLUDED_CASUAL) * s.casual_per_min


def ride_saving(minutes: float, before: Schedule, after: Schedule, *, crosses_manhattan: bool = False, reduced_fare: bool = False) -> float:
    return member_ebike_fee(minutes, before, crosses_manhattan=crosses_manhattan, reduced_fare=reduced_fare) - member_ebike_fee(
        minutes, after, crosses_manhattan=crosses_manhattan, reduced_fare=reduced_fare
    )


def break_even_minutes(s: Schedule, *, reduced_fare: bool = False) -> float:
    rate = s.rf_ebike if reduced_fare else s.member_ebike
    return DEAL_CAP / rate


# ---------------------------------------------------------------------------
# Int. 656 (Council Member Restler; raw/council_committee_report_2026-12-02 and raw/council_int656_fis_2026-11-24):
# a member's usage fee may not exceed the subway base fare when an e-bike ride lasts 1 hour or less or a classic
# ride lasts 2 hours or less. The bill limits rides by how long they last, so coverage is tested on exact time, while
# the fee being limited is the usual per-started-minute fee. Rides past the window pay whatever the schedule says.
# The subway base fare is $3.00 (since January 2026). SUBWAY_FARE_2027 is an ASSUMPTION: the MTA's preliminary
# financial plan calls for about 4% in March 2027, which would round to $3.10 or $3.15; nothing is final.

SUBWAY_FARE = 3.00
SUBWAY_FARE_2027 = 3.15
INT656_EBIKE_MINUTES = 60
INT656_CLASSIC_MINUTES = 120


def int656_fee(fee: float, exact_minutes: float, *, ebike: bool, fare: float = SUBWAY_FARE) -> float:
    """Cap a member's per-ride fee at the subway fare when the ride is inside Int. 656's window."""
    window = INT656_EBIKE_MINUTES if ebike else INT656_CLASSIC_MINUTES
    return min(fee, fare) if exact_minutes <= window else fee


def sql_int656_fee(fee_sql: str, exact_minutes: str, *, ebike: bool, fare: float = SUBWAY_FARE) -> str:
    window = INT656_EBIKE_MINUTES if ebike else INT656_CLASSIC_MINUTES
    return f"(CASE WHEN {exact_minutes} <= {window} THEN LEAST({fee_sql}, {fare}) ELSE {fee_sql} END)"


def sql_member_classic_fee(minutes: str, s: Schedule) -> str:
    return f"(GREATEST({minutes} - {CLASSIC_INCLUDED_MEMBER}, 0) * {s.member_overage})"


# ---------------------------------------------------------------------------
# SQL mirror for duckdb. Same arithmetic as member_ebike_fee; tests assert the
# two agree on a grid of minutes x crossing flags x schedules.

def sql_member_ebike_fee(minutes: str, crosses: str, s: Schedule) -> str:
    r = s.member_ebike
    if s.deal_cap is not None:
        return (
            f"(CASE WHEN {minutes} <= {DEAL_CAP_MINUTES} THEN LEAST({r} * {minutes}, {s.deal_cap}) "
            f"ELSE {s.deal_cap} + {r} * ({minutes} - {DEAL_CAP_MINUTES}) END)"
        )
    if s.manhattan_cap is not None:
        return (
            f"(CASE WHEN {crosses} AND {minutes} <= {DEAL_CAP_MINUTES} "
            f"THEN LEAST({r} * {minutes}, {s.manhattan_cap}) ELSE {r} * {minutes} END)"
        )
    return f"({r} * {minutes})"


def sql_schedule_rate(day_col: str) -> str:
    """CASE expression naming the schedule in force on a ride's start date (pre-deal only)."""
    parts = [f"WHEN {day_col} >= DATE '{s.start.isoformat()}' THEN '{s.name}'" for s in reversed(SCHEDULES) if s.deal_cap is None]
    return "(CASE " + " ".join(parts) + " ELSE NULL END)"


def fixtures() -> list[dict]:
    """Golden values the TypeScript engine is tested against."""
    out = []
    for name in ("2025", "2026", "deal"):
        s = BY_NAME[name]
        for m in [0, 1, 5, 10, 13, 13.5, 14, 15, 20, 25, 26, 27, 30, 44, 45, 46, 50, 60, 90]:
            for crosses in (False, True):
                for rf in (False, True):
                    out.append(
                        {
                            "schedule": name,
                            "minutes": m,
                            "crossesManhattan": crosses,
                            "reducedFare": rf,
                            "memberEbike": round(member_ebike_fee(m, s, crosses_manhattan=crosses, reduced_fare=rf), 6),
                            "memberClassic": round(member_classic_fee(m, s), 6),
                            "casualEbike": round(casual_fee(m, s, ebike=True), 6),
                            "casualClassic": round(casual_fee(m, s, ebike=False), 6),
                        }
                    )
    return out
