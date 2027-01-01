"""
Tests for the curve pricer: flat curves and textbook formulas, where the answer is known.

Run from the project folder:   python tests/test_curve.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import curve as c   # noqa: E402

FLAT5 = [5.0, 0, 0, 0, 1.0, 1.0]            # every zero yield is 5%
SLOPED = [5.0, -2.0, 0.5, 0, 2.0, 1.0]      # short yields below long yields


def cc(rate):
    """Overnight rate (act/360, %) that costs the same as `rate`% continuously compounded."""
    return (np.exp(rate / 100 / 365) - 1) * 360 * 100


def test_matches_the_feds_own_yields():
    """Needs the real data: python src/rates_data.py"""
    table = pd.read_csv(ROOT / "data" / "rates_curve.csv", index_col=0, parse_dates=True)
    for years, column in [(2, "SVENY02"), (10, "SVENY10")]:
        both = table[table[column].notna()]
        gap = c.zero_yield(both[c.PARAMS], years) - both[column]
        assert np.abs(gap).max() < 0.001, (column, np.abs(gap).max())
    for _, row in table.loc["1990":].dropna().iloc[::250].iterrows():
        assert abs(c.par_yield(row[c.PARAMS], 10) - row["SVENPY10"]) < 0.001


def test_flat_unchanged_curve_earns_nothing():
    """Borrow at 5%, own a 5% bond, nothing moves: zero profit at any maturity."""
    days = pd.date_range("2026-01-01", periods=30)
    params = np.tile(FLAT5, (30, 1))
    for years in (2, 10, 30):
        pnl = c.constant_maturity_pnl(params, np.full(30, cc(5.0)), days, years)
        assert np.abs(pnl[1:]).max() < 1e-6


def test_one_bp_fall_makes_one_bp():
    days = pd.date_range("2026-01-01", periods=2)
    params = np.array([FLAT5, [4.99, 0, 0, 0, 1.0, 1.0]])
    for years in (2, 10):
        pnl = c.constant_maturity_pnl(params, np.full(2, cc(5.0)), days, years)
        assert abs(pnl[1] - 1) < 0.01


def test_parallel_move_cancels():
    """Each leg loses 10bp, so the flattener makes about 0."""
    days = pd.date_range("2026-01-01", periods=2)
    params = np.array([FLAT5, [5.10, 0, 0, 0, 1.0, 1.0]])
    two, ten = (c.constant_maturity_pnl(params, np.full(2, cc(5.0)), days, y)[1] for y in (2, 10))
    assert abs(two + 10) < 0.1 and abs(ten - two) < 0.1


def test_bond_against_the_textbook_formula():
    semi = 2 * (np.exp(0.025) - 1) * 100             # 5% continuous = 5.063% semi-annual
    assert abs(c.par_yield(FLAT5, 10) - semi) < 1e-9

    def textbook(y, coupon=4.0, n=20):
        v = 1 / (1 + y / 200)
        return coupon / 2 * (1 - v ** n) / (y / 200) + 100 * v ** n
    assert abs(c.bond_price(FLAT5, 4.0, 10) - textbook(semi)) < 1e-9
    expected = textbook(semi - 0.005) - textbook(semi + 0.005)
    assert abs(c.bond_dv01(FLAT5, 4.0, 10) / expected - 1) < 0.03   # same up to compounding


def test_flattener_adds_up():
    funding = 4.0
    t = c.flattener(SLOPED, funding, dv01=100)
    for leg in t["legs"].values():
        assert abs(leg["face"] / 1e6 * leg["dv01_per_million"] - 100) < 1e-6
    # Hold 3 months on an unchanged curve, count dollars, divide by the DV01.
    dollars = {}
    for years, leg in t["legs"].items():
        end = c.bond_price(SLOPED, leg["yield"], years, elapsed=0.25)
        dollars[years] = leg["face"] / 100 * (end - 100 * (1 + funding / 100 * 0.25 * 365 / 360))
    assert abs((dollars[10] - dollars[2]) / 100 - t["carry_roll"]) < 1.5


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"  ok  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed.")
