#!/usr/bin/env python3
"""Price Int. 656 (the Council's $3 bill) against the deal, on every 2025 member ride.

Int. 656 caps a member's usage fee at the subway base fare for e-bike rides of an hour or less and classic rides of
two hours or less (pricing.int656_fee). It is priced two ways, both at the 2026 rates the deal freezes:

  on_deal    the deal ($3.65 for 45 minutes, then the member rate) with Int. 656 layered on: what the bill adds.
  on_today   2026 prices with no deal (including the $5.40 Manhattan cap) with Int. 656 alone: the bill by itself.

Each at the current $3.00 fare and at $3.15 (pricing.SUBWAY_FARE_2027, an assumption about the MTA's 2027 increase).
Same ride filters, started-minute billing, and member-rate convention as 04_savings.py (Reduced Fare and Lyft Pink
riders appear as members in the trip files and are priced at the standard member rate). E-bike figures are also
scaled by the realization factor (Lyft collects about 82% of list-price e-bike fees; context.json). Classic overage
is list price only, since nothing reported isolates it.

Writes out/int656.json.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("savings", HERE / "04_savings.py")
sv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sv)
P = sv.P

S26, DEAL = P.BY_NAME["2026"], P.BY_NAME["deal"]
Y2025 = "day BETWEEN DATE '2025-01-01' AND DATE '2025-12-31'"
CONTEXT = HERE.parents[2] / "public" / "data" / "citi-bike-price-cap" / "context.json"


def price(con, fare: float) -> dict:
    today = P.sql_member_ebike_fee("mins", "crosses", S26)
    deal = P.sql_member_ebike_fee("mins", "crosses", DEAL)
    i_deal = P.sql_int656_fee(deal, "mins_exact", ebike=True, fare=fare)
    i_today = P.sql_int656_fee(today, "mins_exact", ebike=True, fare=fare)
    e = con.execute(
        f"""
        WITH r AS (SELECT mins, mins_exact, {today} AS today, {deal} AS deal, {i_deal} AS i_deal, {i_today} AS i_today
                   FROM rides WHERE member_casual = 'member' AND rideable_type = 'electric_bike' AND {Y2025})
        SELECT count(*) AS rides,
               sum(today) AS fees_today, sum(deal) AS fees_deal, sum(i_deal) AS fees_int656_on_deal,
               sum(i_today) AS fees_int656_on_today,
               sum(CASE WHEN deal - i_deal > 0.005 THEN 1 ELSE 0 END) AS rides_cheaper_than_deal,
               sum(CASE WHEN mins <= 45 THEN deal - i_deal ELSE 0 END) AS extra_45_or_less,
               sum(CASE WHEN mins > 45 THEN deal - i_deal ELSE 0 END) AS extra_over_45,
               sum(CASE WHEN mins > 45 AND mins_exact <= 60 THEN 1 ELSE 0 END) AS rides_46_to_60,
               sum(CASE WHEN mins_exact > 60 THEN 1 ELSE 0 END) AS rides_over_60,
               sum(CASE WHEN today - i_today > 0.005 THEN 1 ELSE 0 END) AS rides_cheaper_than_today
        FROM r
        """
    ).fetchdf().iloc[0]
    classic = P.sql_member_classic_fee("mins", DEAL)
    i_classic = P.sql_int656_fee(classic, "mins_exact", ebike=False, fare=fare)
    c = con.execute(
        f"""
        WITH r AS (SELECT {classic} AS fee, {i_classic} AS i_fee
                   FROM rides WHERE member_casual = 'member' AND rideable_type = 'classic_bike' AND {Y2025})
        SELECT count(*) AS rides, sum(fee) AS fees, sum(i_fee) AS fees_int656,
               sum(CASE WHEN fee - i_fee > 0.005 THEN 1 ELSE 0 END) AS rides_cheaper
        FROM r
        """
    ).fetchdf().iloc[0]
    e = {k: float(v) for k, v in e.items()}
    c = {k: float(v) for k, v in c.items()}
    return {
        "fare": fare,
        "ebike": e,
        "classic": c,
        "ebike_extra_over_deal": e["fees_deal"] - e["fees_int656_on_deal"],
        "ebike_saving_alone_vs_today": e["fees_today"] - e["fees_int656_on_today"],
        "deal_saving_vs_today": e["fees_today"] - e["fees_deal"],
        "classic_extra": c["fees"] - c["fees_int656"],
    }


def main() -> None:
    con = sv.connect()
    realization = json.loads(CONTEXT.read_text())["realization"]
    out = {"realization": realization, "fares": {}}
    for fare in (P.SUBWAY_FARE, P.SUBWAY_FARE_2027):
        r = price(con, fare)
        r["ebike_extra_over_deal_realized"] = r["ebike_extra_over_deal"] * realization
        r["total_extra_list"] = r["ebike_extra_over_deal"] + r["classic_extra"]
        r["total_extra_realized"] = r["ebike_extra_over_deal_realized"] + r["classic_extra"]
        out["fares"][f"{fare:.2f}"] = r
        print(
            f"fare ${fare:.2f}: e-bike extra over the deal ${r['ebike_extra_over_deal']:,.0f} list "
            f"(${r['ebike_extra_over_deal_realized']:,.0f} realized) on {r['ebike']['rides_cheaper_than_deal']:,.0f} rides; "
            f"classic extra ${r['classic_extra']:,.0f} on {r['classic']['rides_cheaper']:,.0f} rides; "
            f"bill alone vs today ${r['ebike_saving_alone_vs_today']:,.0f} (deal ${r['deal_saving_vs_today']:,.0f})"
        )
    (HERE / "out" / "int656.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
