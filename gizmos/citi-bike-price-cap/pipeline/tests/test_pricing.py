import datetime as dt
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pricing as p  # noqa: E402

S25, S26, DEAL = p.BY_NAME["2025"], p.BY_NAME["2026"], p.BY_NAME["deal"]


def test_schedule_dates():
    assert p.schedule_on(dt.date(2025, 1, 5)).name == "2024H2"
    assert p.schedule_on(dt.date(2025, 1, 6)).name == "2025"
    assert p.schedule_on(dt.date(2026, 1, 4)).name == "2025"
    assert p.schedule_on(dt.date(2026, 1, 5)).name == "2026"
    assert p.schedule_on(dt.date(2027, 1, 19)).name == "deal"


def test_break_even():
    assert p.break_even_minutes(S26) == pytest.approx(13.518, abs=1e-3)
    assert p.break_even_minutes(S26, reduced_fare=True) == pytest.approx(26.07, abs=1e-2)
    assert p.break_even_minutes(S25) == pytest.approx(14.6)


@pytest.mark.parametrize(
    "m,expected",
    [(0, 0), (10, 2.70), (13, 3.51), (14, 3.65), (30, 3.65), (45, 3.65), (46, 3.92), (60, 3.65 + 15 * 0.27)],
)
def test_deal_member(m, expected):
    assert p.member_ebike_fee(m, DEAL) == pytest.approx(expected)


def test_deal_ignores_manhattan_flag():
    for m in (5, 20, 45, 60):
        assert p.member_ebike_fee(m, DEAL, crosses_manhattan=True) == p.member_ebike_fee(m, DEAL)


def test_manhattan_cap_2026():
    assert p.member_ebike_fee(30, S26, crosses_manhattan=True) == pytest.approx(5.40)
    assert p.member_ebike_fee(30, S26) == pytest.approx(8.10)
    assert p.member_ebike_fee(45, S26, crosses_manhattan=True) == pytest.approx(5.40)
    # past 45 minutes the old bridge cap no longer applies
    assert p.member_ebike_fee(46, S26, crosses_manhattan=True) == pytest.approx(46 * 0.27)


def test_headline_savings():
    # "save riders up to $8.50 each trip" (City Hall) = 45 min at $0.27 minus $3.65
    assert p.ride_saving(45, S26, DEAL) == pytest.approx(8.50)
    # crossing Manhattan the most anyone saves is $5.40 - $3.65
    assert p.ride_saving(45, S26, DEAL, crosses_manhattan=True) == pytest.approx(1.75)
    # savings plateau past 45 minutes
    assert p.ride_saving(70, S26, DEAL) == pytest.approx(8.50)
    # Reduced Fare: 45 min at $0.14 = $6.30, saving $2.65
    assert p.ride_saving(45, S26, DEAL, reduced_fare=True) == pytest.approx(2.65)
    # short rides never change
    assert p.ride_saving(13, S26, DEAL) == 0


def test_never_raises_a_member_fare():
    for s in (S25, S26):
        for m in range(0, 121):
            for c in (False, True):
                for rf in (False, True):
                    assert p.ride_saving(m, s, p.with_cap(s), crosses_manhattan=c, reduced_fare=rf) >= -1e-9


def test_casual():
    assert p.casual_fee(15, S26, ebike=True) == pytest.approx(4.99 + 15 * 0.41)
    assert p.casual_fee(25, S26, ebike=False) == pytest.approx(4.99)
    assert p.casual_fee(40, S26, ebike=False) == pytest.approx(4.99 + 10 * 0.41)


def test_billed_minutes():
    assert p.billed_minutes(0) == 0
    assert p.billed_minutes(60) == 1
    assert p.billed_minutes(61) == 2
    assert p.billed_minutes(790, "exact") == pytest.approx(13.1667, abs=1e-4)


def test_sql_mirror_matches_python():
    con = duckdb.connect()
    for s in (p.BY_NAME["2024H2"], S25, S26, DEAL):
        for m in [0, 1, 7.5, 13, 14, 19, 20, 21, 45, 46, 80]:
            for c in (False, True):
                sql = p.sql_member_ebike_fee(f"CAST({m} AS DOUBLE)", "TRUE" if c else "FALSE", s)
                got = con.execute(f"SELECT {sql}").fetchone()[0]
                assert got == pytest.approx(p.member_ebike_fee(m, s, crosses_manhattan=c)), (s.name, m, c)


def test_sql_schedule_rate():
    con = duckdb.connect()
    expr = p.sql_schedule_rate("d")
    for day, name in [("2025-01-03", "2024H2"), ("2025-06-01", "2025"), ("2026-01-05", "2026")]:
        assert con.execute(f"SELECT {expr} FROM (SELECT DATE '{day}' AS d)").fetchone()[0] == name


def test_with_cap_2026_is_the_deal():
    for m in (0, 5, 13, 14, 30, 45, 46, 75):
        for rf in (False, True):
            assert p.member_ebike_fee(m, p.with_cap(S26), reduced_fare=rf) == p.member_ebike_fee(m, DEAL, reduced_fare=rf)


def test_2025_counterfactual():
    c = p.with_cap(S25)
    assert p.ride_saving(45, S25, c) == pytest.approx(45 * 0.25 - 3.65)  # $7.60
    assert p.ride_saving(45, S25, c, crosses_manhattan=True) == pytest.approx(5.00 - 3.65)


# Int. 656 layered on the deal.
@pytest.mark.parametrize(
    "billed,exact,ebike,expected",
    [
        (10, 9.5, True, 2.70),  # under the fare: unchanged
        (12, 11.2, True, 3.00),  # $3.24 capped at the fare
        (30, 29.4, True, 3.00),  # deal's $3.65 capped at the fare
        (50, 49.1, True, 3.00),  # deal's $5.00 capped at the fare
        (60, 59.9, True, 3.00),  # deal's $7.70, still inside the hour
        (61, 60.2, True, 3.65 + 0.27 * 16),  # past the hour: the deal's fee, a cliff
        (45, 44.5, False, 0.0),  # classic inside the free 45 minutes
        (90, 89.0, False, 3.00),  # classic overage $12.15 capped
        (121, 120.4, False, 0.27 * 76),  # past two hours: unchanged
    ],
)
def test_int656_on_the_deal(billed, exact, ebike, expected):
    fee = p.member_ebike_fee(billed, DEAL) if ebike else p.member_classic_fee(billed, DEAL)
    assert p.int656_fee(fee, exact, ebike=ebike) == pytest.approx(expected)


def test_int656_never_raises_a_fee():
    for m in range(0, 200):
        for ebike in (True, False):
            fee = p.member_ebike_fee(m, DEAL) if ebike else p.member_classic_fee(m, DEAL)
            assert p.int656_fee(fee, m - 0.5, ebike=ebike) <= fee + 1e-12


def test_int656_sql_mirror():
    con = duckdb.connect()
    for m in [0, 5, 11, 12, 30, 45, 46, 59, 60, 61, 90, 119, 120, 121, 150]:
        for exact in (m - 0.5, m + 0.0):
            for ebike in (True, False):
                for fare in (p.SUBWAY_FARE, p.SUBWAY_FARE_2027):
                    base_sql = p.sql_member_ebike_fee(f"CAST({m} AS DOUBLE)", "FALSE", DEAL) if ebike else p.sql_member_classic_fee(f"CAST({m} AS DOUBLE)", DEAL)
                    got = con.execute("SELECT " + p.sql_int656_fee(base_sql, f"CAST({exact} AS DOUBLE)", ebike=ebike, fare=fare)).fetchone()[0]
                    base = p.member_ebike_fee(m, DEAL) if ebike else p.member_classic_fee(m, DEAL)
                    assert got == pytest.approx(p.int656_fee(base, exact, ebike=ebike, fare=fare)), (m, exact, ebike, fare)
