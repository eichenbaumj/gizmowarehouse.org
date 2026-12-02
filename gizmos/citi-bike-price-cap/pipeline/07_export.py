#!/usr/bin/env python3
"""Write the page's data files (public/data/citi-bike-price-cap/) and the test fixtures.

  durations.json  2025 member e-bike ride lengths (billed minutes, 61 = 61+), savings per minute at 2026 prices vs
                  the deal, and 200 quantiles of minutes/mean for the calculator
  map.json        SVG geometry (NTAs, boroughs), stations with 2025 member e-bike rides and yearly savings,
                  equal-population income breaks
  ledger.json     who pays and the per-public-dollar ratio
  context.json    every number the prose quotes, for the prose test
  pipeline/fixtures/prices.json   golden prices for the TypeScript engine test
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = HERE / "out"
PUB = REPO / "public" / "data" / "citi-bike-price-cap"
VERSION = 1
sys.path.insert(0, str(HERE))
import pricing as P  # noqa: E402

CITY_CLAIM = 10_932_958
CITY_RIDES = 5_000_000


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n")


def main() -> None:
    sav = json.loads((OUT / "savings_summary.json").read_text())
    led = json.loads((OUT / "ledger.json").read_text())
    if sav.get("months_2025_present") != 12:
        raise SystemExit(f"2025 incomplete ({sav.get('months_2025_present')} months); finish 01-04 first")
    fwd = sav[led["forward_scenario"]]
    rep = sav["replication"]

    # durations
    h = pd.read_csv(OUT / "duration_hist_2025.csv")
    h["minute"] = h["minute"].clip(upper=61).astype(int)
    h = h.groupby("minute", as_index=False)[["rides", "savings_fwd"]].sum()
    q = json.loads((OUT / "duration_ratio_quantiles.json").read_text())
    over30 = h[h.minute > 30]
    import operating_reports
    members_2025 = [r["annual_members"] for r in operating_reports.load() if r["month"].startswith("2025")]
    member_rides_2025 = sum(r["n"] for r in sav["mix_2025"] if r["member_casual"] == "member")
    rides_per_member = member_rides_2025 / (sum(members_2025) / len(members_2025))
    durations = {
        "version": VERSION,
        "meanMinutes": round(q["mean_minutes"], 3),
        "ratios": q["ratios"],
        "bins": [{"minute": int(r.minute), "rides": int(r.rides), "savings": round(float(r.savings_fwd), 2)} for r in h.itertuples()],
        "totals": {
            "rides": int(h.rides.sum()),
            "ridesSaving": int(sav["forward_2025"]["rides_saving"]),
            "savings": round(float(h.savings_fwd.sum()), 2),
            "ridesOver30": int(over30.rides.sum()),
            "savingsOver30": round(float(over30.savings_fwd.sum()), 2),
            # all member rides (classic + e-bike) per average annual membership; Reduced Fare and Lyft Pink
            # riders are "member" in the trip files but may not be in the annual count, so read it as approximate
            "ridesPerMember": round(rides_per_member),
        },
    }
    dump(PUB / "durations.json", durations)

    # map
    geo = json.loads((OUT / "geo.json").read_text())
    st = pd.read_parquet(OUT / "stations.parquet")
    ss = pd.read_parquet(OUT / "station_savings_2025.parquet")
    st = st.merge(ss, on="station_id", how="left").fillna({"member_ebike_rides": 0, "savings_fwd": 0.0})
    stations = []
    for r in st.itertuples():
        xy = geo["stationXY"].get(r.station_id)
        if xy is None or r.member_ebike_rides <= 0:
            continue
        stations.append(
            {
                "id": r.station_id,
                "name": r.name,
                "x": xy[0],
                "y": xy[1],
                "nta": r.nta2020 if isinstance(r.nta2020, str) else "",
                "borough": r.boro_name,
                "nycha": bool(r.near_nycha),
                "rides": int(r.member_ebike_rides),
                "saving": round(float(r.savings_fwd), 2),
            }
        )
    res = [n for n in geo["ntas"] if n["residential"] and n["income"] is not None and n["population"] > 0]
    res.sort(key=lambda n: n["income"])
    pops = np.cumsum([n["population"] for n in res])
    tot = pops[-1]
    breaks = [res[int(np.searchsorted(pops, tot * k / 3))]["income"] for k in (1, 2)]
    mapfile = {
        "version": VERSION,
        "viewBox": geo["viewBox"],
        "boroughs": geo["boroughs"],
        "ntas": [{k: n[k] for k in ("id", "name", "borough", "residential", "income", "population", "servedPopulation", "d")} for n in geo["ntas"]],
        "stations": stations,
        "incomeBreaks": breaks,
    }
    dump(PUB / "map.json", mapfile)

    # ledger
    ledger = {
        "version": VERSION,
        "savingsList": round(led["savings"]["list_price"]),
        "savingsRealized": round(led["savings"]["realized"]),
        "bonusLostMax": round(led["bonus_minutes_value_all_members"]),
        "benefit": {k: round(v) for k, v in led["benefit"].items()},
        "publicCost": {
            "low": round(led["public_cost"]["low"]),
            "mid": round(led["public_cost"]["mid"]),
            "high": round(led["public_cost"]["high"]),
            "revenueShare": round(led["revenue_share"]["forgone_per_year"]),
            "parking": led["public_cost"]["parking_by_contract"],
        },
        "ratio": {k: round(v, 3) for k, v in led["ratio"].items()},
        "yardstick": {"cash": led["yardstick"]["cash"], "groceryStores": led["yardstick"]["grocery_stores"]},
        "lyftOperatingIncome2025": led["lyft"]["operating_income_2025"],
        "revenueShare2025": led["revenue_share"]["2025"],
        "freezeValue": {"low": round(led["freeze_value_over_deal"]["contract_ceiling_cpi_plus_2"]), "high": round(led["freeze_value_over_deal"]["historical_pace_2022_2026"])},
        "dealYears": round(led["deal_years"], 3),
        "replication": {"savings": round(rep["savings"]), "ridesSaving": int(rep["rides_saving"]), "cityClaim": CITY_CLAIM, "cityRides": CITY_RIDES},
    }
    dump(PUB / "ledger.json", ledger)

    # stats the prose quotes
    total_sav = sum(s["saving"] for s in stations)
    by_boro = {}
    for s in stations:
        by_boro[s["borough"]] = by_boro.get(s["borough"], 0) + s["saving"]
    nycha_sav = sum(s["saving"] for s in stations if s["nycha"])
    inc_of = {n["id"]: n["income"] for n in geo["ntas"]}
    pop_of = {n["id"]: n["population"] for n in geo["ntas"]}
    low_ntas = {n["id"] for n in res if n["income"] <= breaks[0]}
    high_ntas = {n["id"] for n in res if n["income"] > breaks[1]}
    served_pop = sum(n["servedPopulation"] for n in geo["ntas"])
    all_pop = sum(n["population"] for n in geo["ntas"])
    context = {
        "replication": ledger["replication"],
        "replication_exact_seconds": round(sav["replication_exact_seconds"]["savings"]),
        "replication_tax_inclusive": round(sav["replication_tax_inclusive"]["savings"]),
        "forward_savings": round(fwd["savings"]),
        "forward_rides_saving": int(fwd["rides_saving"]),
        "member_ebike_rides_2025": int(fwd["rides"]),
        "share_rides_saving": fwd["rides_saving"] / fwd["rides"],
        "realization": led["realization_factor"],
        "ledger": ledger,
        "durations": durations["totals"],
        "mean_minutes": durations["meanMinutes"],
        "savings_share_by_borough": {k: v / total_sav for k, v in by_boro.items()},
        "savings_share_near_nycha": nycha_sav / total_sav,
        "stations_share_near_nycha": sum(s["nycha"] for s in stations) / len(stations),
        "savings_share_low_income_third": sum(s["saving"] for s in stations if s["nta"] in low_ntas) / total_sav,
        "savings_share_high_income_third": sum(s["saving"] for s in stations if s["nta"] in high_ntas) / total_sav,
        "income_breaks": breaks,
        "population_share_served": served_pop / all_pop,
        "members_2026_09": led["annual_members_2026_09"],
        "commute": sav["commute"],
        "bridge_saving_at_45": P.ride_saving(45, P.BY_NAME["2026"], P.BY_NAME["deal"], crosses_manhattan=True),
        "members_saving_over_100": {k: led["members_saving_over_100"][k] for k in ("low", "high", "stress_low", "stress_high", "rides_needed")},
        "members_saving_over_250": {k: led["members_saving_over_250"][k] for k in ("low", "high")},
        # the median annual member's yearly net savings, min and max across the 12 riding-spread scenarios
        "median_member_net": {"low": led["members_saving_over_100"]["median_net_low"], "high": led["members_saving_over_100"]["median_net_high"]},
        "bonus_value_per_member": P.BONUS_EBIKE_MINUTES * P.BY_NAME["deal"].member_ebike,
        "mix_2025": sav["mix_2025"],
    }
    dump(PUB / "context.json", context)

    dump(HERE / "fixtures" / "prices.json", P.fixtures())
    print(json.dumps({k: context[k] for k in ("replication", "forward_savings", "share_rides_saving", "savings_share_by_borough", "savings_share_near_nycha", "stations_share_near_nycha", "savings_share_low_income_third", "savings_share_high_income_third", "population_share_served", "realization")}, indent=1, default=float))
    print(json.dumps(ledger["ratio"]), json.dumps(ledger["publicCost"]), json.dumps(ledger["benefit"]))


if __name__ == "__main__":
    main()
