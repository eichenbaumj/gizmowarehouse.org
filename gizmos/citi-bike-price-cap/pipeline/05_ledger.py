#!/usr/bin/env python3
"""Who pays for the cap, and benefit delivered per public dollar.

The yardstick is the one the warehouse's grocery pieces use: dollars of
benefit reaching people per dollar of public money. Plain cash scores 1.0x by
definition; the city-owned grocery stores score 0.69x (the 2026-08 piece,
central case; a vitest pins that the grocery prose still says 0.69).

Rider benefit (per year, at the frozen 2026 prices):
  + cap savings on member e-bike rides (04_savings forward scenario)
    low end scaled by realization: Lyft's reported e-bike revenue / our
    list-price model of the same rides (Reduced Fare rates, ride credits,
    and bonus minutes mean riders paid less than list, so they save less)
  - the 60 bonus e-bike minutes members lose ($16.20 each at 27c), for
    50%-100% of annual members (I am uncertain how many use them all)

Public cost (per year), what the city gives up:
  revenue share: the city now gets only what exceeds $5.25M (CPI-indexed).
    The share was $4.21M in 2025 and is projected below the threshold
    through May 2029, so the city forgoes all of it.
  parking reimbursement: $1M a year by contract, but the State Comptroller
    found no evidence it was paid in 2019, 2020, 2021, or 2024, so $0-$1M.
  station-panel advertising and charging-station help: real, unpriced.

Also: the price freeze, valued separately (not in the ratio), and Lyft's side.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import operating_reports  # noqa: E402
import pricing as P  # noqa: E402

GROCERY_STORES_RATIO = 0.69  # nyc-public-grocery-new-math, central case
CASH_RATIO = 1.0
THRESHOLD = 5_250_000
CPI = 0.03  # threshold indexation and the freeze counterfactual's inflation term (assumption)
DEAL_START = dt.date(2027, 1, 19)
DEAL_END = dt.date(2029, 5, 26)

# DOT 2025 Report on Bike Share Financial Data (raw/dot_bikeshare_financials_2025.txt)
SHARE_2025_RIDERSHIP = 3_768_759
SHARE_2025_OTHER = 442_114
SHARE_2024_TOTAL = 4_074_915  # Council committee report (2026-12-02)
LYFT_OPERATING_INCOME_2025 = 24_692_000
LYFT_OPERATING_INCOME_2024 = 6_841_000
PARKING_BY_CONTRACT = 1_000_000


def tier_share(r: float) -> float:
    return 0.05 * min(max(r - 30e6, 0), 10e6) + 0.04 * min(max(r - 40e6, 0), 10e6) + 0.02 * max(r - 50e6, 0)


def main() -> None:
    sav = json.loads((OUT / "savings_summary.json").read_text())
    # Primary: the same 2025 rides City Hall used, at the 2026 prices the freeze locks in, so only prices change.
    # The trailing-twelve-month run (when 2026 files reconcile) is a sensitivity in savings_summary.json.
    fwd_key = "forward_2025"
    fwd = sav[fwd_key]
    reps = {r["month"]: r for r in operating_reports.load()}

    # Realization: Lyft's reported 2025 e-bike surcharges vs our list-price model of 2025 e-bike fees.
    eng = sav["engine_check_2025"]
    realization = min(1.0, eng["operating_reports_ebike_surcharges_and_other_fees"] / eng["total"])

    years = (DEAL_END - DEAL_START).days / 365.25
    members = reps["2026-09"]["annual_members"]
    bonus_value = P.BONUS_EBIKE_MINUTES * P.BY_NAME["deal"].member_ebike * members

    savings_hi = fwd["savings"]
    savings_lo = fwd["savings"] * realization
    benefit_hi = savings_hi - 0.5 * bonus_value
    benefit_lo = savings_lo - 1.0 * bonus_value
    benefit_mid = (savings_hi + savings_lo) / 2 - 0.75 * bonus_value

    # Revenue share projection: back out cash-basis ridership revenue from the 2025 tier payment,
    # grow it with the operating reports' Jan-Sep 2026 vs Jan-Sep 2025 non-sponsorship revenue.
    r_cash_2025 = 50e6 + (SHARE_2025_RIDERSHIP - tier_share(50e6)) / 0.02
    ytd = lambda m: reps[m]["total_ytd"] - reps[m]["sponsorship_ytd"]  # noqa: E731
    growth = ytd("2026-09") / ytd("2025-09") - 1
    proj = {}
    for i, yr in enumerate((2026, 2027, 2028, 2029)):
        r = r_cash_2025 * (1 + growth) ** (i + 1)
        share = tier_share(r) + SHARE_2025_OTHER
        thr = THRESHOLD * (1 + CPI) ** max(0, yr - 2027)
        proj[yr] = {"ridership_revenue_cash": r, "share_old_terms": share, "threshold": thr, "city_receives_new_terms": max(0.0, share - thr), "forgone": min(share, thr)}
    forgone_share = sum(proj[y]["forgone"] for y in (2027, 2028)) / 2  # deal years with full-year flows

    cost_lo = forgone_share
    cost_hi = forgone_share + PARKING_BY_CONTRACT
    cost_mid = forgone_share + PARKING_BY_CONTRACT / 2

    ratio = {"low": benefit_lo / cost_hi, "mid": benefit_mid / cost_mid, "high": benefit_hi / cost_lo}

    # Freeze value (kept out of the ratio): if Lyft kept raising prices each January, members would
    # pay more for the membership and more per minute on rides that stay under the $3.65 cap.
    if sav.get("months_2025_present", 12) != 12:
        print("WARNING: savings cover a partial year")
    fee = 239.0

    def freeze_value(rate: float) -> float:
        total = 0.0
        for yr, frac in ((2027, 1.0), (2028, 1.0), (2029, (DEAL_END - dt.date(2029, 1, 1)).days / 365.25)):
            bump = (1 + rate) ** (yr - 2026) - 1
            total += frac * members * fee * bump
            total += frac * fwd["fees_after_below_cap"] * bump
        return total
    freeze = {"contract_ceiling_cpi_plus_2": freeze_value(CPI + 0.02), "historical_pace_2022_2026": freeze_value(0.066)}

    lyft_net_cost = {"low": savings_lo - cost_hi, "high": savings_hi - cost_lo}

    over100 = members_saving_over(100, fwd, sav, members, realization)
    over250 = members_saving_over(250, fwd, sav, members, realization)

    ledger = {
        "members_saving_over_100": over100,
        "members_saving_over_250": over250,
        "deal_years": years,
        "forward_scenario": fwd_key,
        "annual_members_2026_09": members,
        "realization_factor": realization,
        "savings": {"list_price": savings_hi, "realized": savings_lo},
        "bonus_minutes_value_all_members": bonus_value,
        "benefit": {"low": benefit_lo, "mid": benefit_mid, "high": benefit_hi},
        "revenue_share": {"2024": SHARE_2024_TOTAL, "2025": SHARE_2025_RIDERSHIP + SHARE_2025_OTHER, "growth_used": growth, "projection": proj, "forgone_per_year": forgone_share},
        "public_cost": {"low": cost_lo, "mid": cost_mid, "high": cost_hi, "parking_by_contract": PARKING_BY_CONTRACT, "unpriced": ["station-panel advertising from Jan 1 2027", "city help installing 130+ charging stations"]},
        "ratio": ratio,
        "yardstick": {"cash": CASH_RATIO, "grocery_stores": GROCERY_STORES_RATIO},
        "freeze_value_over_deal": freeze,
        "lyft": {"operating_income_2025": LYFT_OPERATING_INCOME_2025, "operating_income_2024": LYFT_OPERATING_INCOME_2024, "net_cost_per_year": lyft_net_cost},
        "over_deal_life": {"benefit_mid": benefit_mid * years, "public_cost_mid": cost_mid * years},
    }
    (OUT / "ledger.json").write_text(json.dumps(ledger, indent=2) + "\n")
    print(f"forward savings ({fwd_key}): list ${savings_hi:,.0f}, realized ${savings_lo:,.0f} (realization {realization:.2f})")
    print(f"bonus minutes lost: up to ${bonus_value:,.0f}")
    print(f"benefit ${benefit_lo:,.0f} - ${benefit_hi:,.0f}; public cost ${cost_lo:,.0f} - ${cost_hi:,.0f}")
    print(f"ratio {ratio['low']:.2f}x - {ratio['high']:.2f}x (mid {ratio['mid']:.2f}x); stores {GROCERY_STORES_RATIO}x, cash {CASH_RATIO}x")
    print(f"revenue share projection: " + ", ".join(f"{y}: ${v['share_old_terms']:,.0f} vs threshold ${v['threshold']:,.0f}" for y, v in proj.items()))
    print(f"freeze value over deal: ${freeze['contract_ceiling_cpi_plus_2']:,.0f} (CPI+2) to ${freeze['historical_pace_2022_2026']:,.0f} (historical)")
    print(f"Lyft net cost per year ${lyft_net_cost['low']:,.0f} - ${lyft_net_cost['high']:,.0f} vs 2025 operating income ${LYFT_OPERATING_INCOME_2025:,.0f}")


def members_saving_over(dollars: float, fwd: dict, sav: dict, members: int, realization: float) -> dict:
    """How many annual members save more than `dollars` a year, net of the 60 lost bonus minutes. MODELED, not
    measured: the trip files carry no rider IDs, so how rides spread across members is unknown. Members' yearly
    rides are drawn from gamma distributions with the observed mean (2025 member rides / average annual members)
    and shapes 0.5-1.2 (heavy to moderate skew); each member also gets a lognormal multiplier on savings per ride
    (spread 0 or 0.6) for riders who habitually go longer or shorter. Savings per ride is the system average at
    list price or scaled by the realization factor. Reported as the min/max across those 12 scenarios."""
    import numpy as np

    import operating_reports

    m25 = [r["annual_members"] for r in operating_reports.load() if r["month"].startswith("2025")]
    member_rides = sum(r["n"] for r in sav["mix_2025"] if r["member_casual"] == "member")
    mean_rides = member_rides / (sum(m25) / len(m25))
    ebike_share = fwd["rides"] / member_rides
    per_ride = fwd["savings"] / fwd["rides"]
    mean_min = sav["member_ebike_mean_minutes_2025"]
    counts = []
    medians = []
    for scale in (1.0, realization):
        for k in (0.5, 0.8, 1.2):
            for sig in (0.0, 0.6):
                rng = np.random.default_rng(20261201)
                rides = rng.gamma(k, mean_rides / k, members)
                mult = np.exp(rng.normal(-(sig**2) / 2, sig, members)) if sig else 1.0
                eb = rides * ebike_share
                net = eb * per_ride * scale * mult - np.minimum(P.BONUS_EBIKE_MINUTES, eb * mean_min) * P.BY_NAME["deal"].member_ebike
                counts.append(int((net > dollars).sum()))
                medians.append(float(np.median(net)))

    # Stress range (Joe, 2026-12-02, asked whether 10,000-20,000 holds): also far more concentrated riding (shapes 0.2
    # and 0.3), and up to 40,000 Reduced Fare / Lyft Pink riders whose rides sit in the member ride counts but not in
    # the annual-member denominator, which lowers rides per member. The prose range must hold across all of these.
    stress = []
    for extra in (0, 20_000, 40_000):
        mean_x = member_rides / (sum(m25) / len(m25) + extra)
        for scale in (1.0, realization):
            for k in (0.2, 0.3, 0.5, 0.8, 1.2):
                for sig in (0.0, 0.6):
                    rng = np.random.default_rng(20261201)
                    rides = rng.gamma(k, mean_x / k, members)
                    mult = np.exp(rng.normal(-(sig**2) / 2, sig, members)) if sig else 1.0
                    eb = rides * ebike_share
                    net = eb * per_ride * scale * mult - np.minimum(P.BONUS_EBIKE_MINUTES, eb * mean_min) * P.BY_NAME["deal"].member_ebike
                    stress.append(int((net > dollars).sum()))
    # Rides a year a member needs to clear `dollars` at the average saving per ride and the average e-bike share.
    rides_needed = (dollars + P.BONUS_EBIKE_MINUTES * P.BY_NAME["deal"].member_ebike) / (per_ride * ebike_share)
    return {"low": min(counts), "high": max(counts), "scenarios": counts, "mean_rides_per_member": mean_rides,
            "median_net_low": min(medians), "median_net_high": max(medians),
            "stress_low": min(stress), "stress_high": max(stress), "rides_needed": rides_needed}


if __name__ == "__main__":
    main()
