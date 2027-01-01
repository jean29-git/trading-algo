"""
Tests for the hiking-cycle study and the flattener, mostly on made-up data where the
answer is known. Two of them need the real data: python src/rates_data.py

Run from the project folder:   python tests/test_hiking_cycles.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import curve as c               # noqa: E402
import flattener_trade as ft    # noqa: E402
import hiking_cycles as h       # noqa: E402

FLAT5 = [5.0, 0, 0, 0, 1.0, 1.0]            # every zero yield is 5%
FREE = (np.exp(0.05 * 0.25) - 1) / 0.25 * 360 / 365 * 100   # overnight rate that matches it over 3 months


def fake_days(pnl=1.0, periods=800):
    return pd.DataFrame({"pnl": pnl}, index=pd.bdate_range("2000-01-03", periods=periods))


def test_decision_dates():
    target = pd.Series([1.0, 1.25, 1.25, 1.5, 1.25],
                       index=pd.to_datetime(["2016-12-13", "2016-12-14", "2017-03-15", "2017-03-16", "2019-08-01"]))
    moves = h.decision_moves(target)
    assert [str(d.date()) for d in moves.index] == ["2016-12-14", "2017-03-15", "2019-07-31"]
    assert np.allclose(moves.values, [0.25, 0.25, -0.25])


def test_real_decision_dates_match_fomc_statements():
    _, target, _ = h.load()
    found = set(h.decision_moves(target).index.strftime("%Y-%m-%d"))
    for day in ["1994-03-22", "2004-08-10", "2015-12-16", "2016-12-14", "2018-12-19",
                "2022-05-04", "2023-07-26", "2026-09-16", "2026-12-09"]:
        assert day in found, day


def test_cycles_end_at_the_first_cut():
    moves = pd.Series([0.25, 0.25, -0.25, -0.25, 0.25], index=pd.date_range("2000-01-01", periods=5, freq="30D"))
    got = h.hiking_cycles(moves)
    assert [len(cy["hikes"]) for cy in got] == [2, 1]
    assert got[0]["cut"] == moves.index[2] and got[1]["cut"] is None


def test_long_and_full_size():
    moves = pd.Series([0.25, 0.0625, 0.25, 0.5], index=pd.date_range("2000-01-01", periods=4, freq="100D"))
    d = list(moves.index)
    assert h.is_long({"hikes": d[:3]}) and not h.is_long({"hikes": d[:2]})
    assert not h.full_size({"hikes": d[:2]}, moves) and h.full_size({"hikes": d[2:]}, moves)


def test_next_meeting():
    moves = pd.Series([0.25, -0.25], index=pd.to_datetime(["2000-02-09", "2000-03-01"]))
    assert h.hike_at(moves, "2000-02-02") == pd.Timestamp("2000-02-09")
    assert h.hike_at(moves, "2000-01-11") is None        # nothing happened
    assert h.hike_at(moves, "2000-02-28") is None        # a cut


def test_entry_day_earns_nothing():
    days = fake_days()
    days.loc["2000-02-02":"2000-02-03", "pnl"] = 1000.0
    entry = h.next_day(days.index, "2000-02-02")         # hike on the 2nd, we trade on the 3rd
    t = h.hold(days, entry, 3)
    assert t["entry"] == pd.Timestamp("2000-02-03") and t["exit"] == pd.Timestamp("2000-05-03")
    assert t["pnl"] == ((days.index > t["entry"]) & (days.index <= t["exit"])).sum()


def test_nothing_after_the_exit_matters():
    days = fake_days(np.random.default_rng(0).normal(size=800))
    before = h.hold(days, days.index[20], 6)
    days.loc[days.index > before["exit"], "pnl"] = 999.0
    assert h.hold(days, days.index[20], 6) == before


def test_unfinished_trades_are_left_out():
    days = fake_days(periods=60)
    assert h.hold(days, days.index[20], 6) is None


def test_real_bonds_agree_with_the_index():
    """Resetting every day and holding two bonds give about the same P&L over 3 months."""
    days, _, params = h.load()
    for start in ("1995-06-01", "2005-03-01", "2013-05-01", "2018-02-01"):
        t = h.hold(days, h.next_day(days.index, start), 3)
        assert abs(h.real_bonds(params, days["funding"], t["entry"], t["exit"]) - t["pnl"]) < 12


def test_flattener_makes_its_dv01_per_bp():
    trade = c.flattener(FLAT5, FREE, dv01=100)
    pnl = lambda s2, s10: ft.flattener_pnl(FLAT5, FREE, trade, s2, s10, horizon=1e-6)   # noqa: E731
    assert abs(pnl(0, 0)) < 1
    assert abs(pnl(0, -1) - 100) < 1                 # 10-year rallies 1bp
    assert abs(pnl(1, 0) - 100) < 1                  # 2-year sells off 1bp
    assert abs(pnl(5, 5)) < 5                        # parallel move: close to nothing


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"  ok  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed.")
