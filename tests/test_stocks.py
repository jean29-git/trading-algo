"""
Tests for long/short US stocks, on made-up data where the answer is known.

Run from the project folder:   python tests/test_stocks.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import stocks_backtest as b
import stocks_data as d
import config

SCORES = ["value", "momentum", "profitability"]


def market(months=24, start="2006-04", **legs):
    """Made-up portfolios: every basket returns 0 unless we say otherwise."""
    index = pd.period_range(start, periods=months, freq="M")
    data = pd.DataFrame(0.0, index=index, columns=[f"{s} {x}" for s in SCORES for x in ("long", "short")])
    for name, value in legs.items():
        data[name.replace("_", " ")] = value
    data["market"] = 0.0
    return data


def close(a, b_, tol=1e-12):
    assert abs(a - b_) < tol, f"{a} is not {b_}"


def fails(function, *args):
    try:
        function(*args)
    except SystemExit:
        return
    raise AssertionError("should have refused")


# --- The rules are the ones we committed ------------------------------------

def test_settings_match_the_rules():
    assert config.STOCKS_SCORES == SCORES
    assert (config.STOCKS_START, config.STOCKS_SPLIT, config.STOCKS_END) == ("2006-04", "2016-08", "2026-10")
    assert config.STOCKS_MIN_SHARPE == 0.5
    assert config.STOCKS_SIDE_WEIGHT == 0.5
    assert config.STOCKS_TURNOVER == {"value": 0.05, "momentum": 0.40, "profitability": 0.05}
    assert (config.STOCKS_COST_BPS, config.STOCKS_BORROW) == (10, 0.005)
    assert (config.STOCKS_COST_BPS_STRESS, config.STOCKS_BORROW_STRESS) == (20, 0.010)


def test_we_buy_the_best_and_short_the_worst():
    assert d.PORTFOLIOS == {
        "value": ("6_Portfolios_2x3", "BIG HiBM", "BIG LoBM"),
        "momentum": ("6_Portfolios_ME_Prior_12_2", "BIG HiPRIOR", "BIG LoPRIOR"),
        "profitability": ("6_Portfolios_ME_OP_2x3", "BIG HiOP", "BIG LoOP")}


# --- P&L --------------------------------------------------------------------

def test_long_side_makes_money_when_it_rises():
    # Value longs +6%, everything else flat: 50% / 3 of the book earns 6% = 1%.
    r = b.run(market(value_long=0.06), cost_bps=0, borrow=0)
    close(r["return"].iloc[0], 0.01)
    close(r["value"].iloc[0], 0.01)


def test_short_side_loses_money_when_it_rises():
    r = b.run(market(momentum_short=0.06), cost_bps=0, borrow=0)
    close(r["return"].iloc[0], -0.01)


def test_market_moves_cancel_out():
    data = market()
    data[[c for c in data if c != "market"]] = 0.10       # every stock rises 10%
    close(b.run(data, cost_bps=0, borrow=0)["return"].abs().max(), 0.0)


def test_each_mini_book_has_a_third():
    for s in SCORES:
        r = b.run(market(**{f"{s}_long": 0.03, f"{s}_short": -0.03}), cost_bps=0, borrow=0)
        close(r["return"].iloc[0], 0.5 / 3 * 0.06)


def test_one_score_alone_uses_the_whole_book():
    r = b.run(market(value_long=0.02), scores=["value"], cost_bps=0, borrow=0)
    close(r["return"].iloc[0], 0.01)


def test_returns_compound():
    r = b.run(market(months=2, value_long=0.6), cost_bps=0, borrow=0)     # +10% a month
    close(r["equity"].iloc[-1], 1.21)


def test_parts_add_up_to_the_total():
    rng = np.random.default_rng(1)
    data = market(months=60)
    data.loc[:, :] = rng.normal(0, 0.05, data.shape)
    r = b.run(data)
    close((r[SCORES + ["costs"]].sum(axis=1) - r["return"]).abs().max(), 0.0)


# --- Costs ------------------------------------------------------------------

def test_costs_match_the_document():
    # By hand: 0.40% trading + 0.25% borrowing a year. Under stress: 0.80% + 0.50%.
    close(b.monthly_cost(SCORES, 10, 0.0) * 12, 0.0040)
    close(b.monthly_cost(SCORES, 0, 0.005) * 12, 0.0025)
    close(b.monthly_cost(SCORES, 20, 0.010) * 12, 0.0130)


def test_costs_for_one_score():
    # Momentum alone: 40% replaced x 2 trades x 2 sides x 50% = 80% of the book traded.
    close(b.monthly_cost(["momentum"], 10, 0.0), 0.0008)
    close(b.monthly_cost(["value"], 10, 0.0), 0.0001)


def test_costs_are_charged_every_month():
    r = b.run(market(months=12))
    close(r["return"].sum(), -0.0065)
    assert (r["return"] < 0).all()


# --- Dates ------------------------------------------------------------------

def test_starts_on_the_official_month():
    r = b.run(market(months=120, start="2000-01"))
    assert str(r.index[0]) == "2006-04"


def test_each_month_uses_only_its_own_returns():
    data = market(months=24, value_long=0.01)
    before = b.run(data)["return"]
    data.iloc[12:, :] = 0.9                                # change the future
    pd.testing.assert_series_equal(b.run(data)["return"].iloc[:12], before.iloc[:12])


# --- Measurements -----------------------------------------------------------

def test_sharpe_by_hand():
    r = pd.Series([0.03, -0.01] * 12)
    close(b.sharpe(r), 0.01 / r.std() * 12 ** 0.5)
    close(b.sharpe(pd.Series([0.0] * 12)), 0.0)


def test_drawdown_by_hand():
    close(b.max_drawdown(pd.Series([0.10, -0.20, 0.05])), -0.20)
    close(b.max_drawdown(pd.Series([-0.10, 0.05])), -0.10)  # a loss from day one counts


def test_annual_return():
    r = b.run(market(months=24, value_long=0.06), cost_bps=0, borrow=0)
    assert b.metrics(r)["Annual return"] == "12.7%"        # 1.01 ^ 12 - 1


# --- The pass/fail bar ------------------------------------------------------

def results(first, second, wobble=0.0):
    """247 months: one average return before Aug 2016, another from then on."""
    index = pd.period_range("2006-04", "2026-10", freq="M")
    level = np.where(index < pd.Period("2016-08", freq="M"), first, second)
    return pd.DataFrame({"return": level + wobble * np.where(np.arange(len(index)) % 2, 1, -1)}, index=index)


def test_verdict_needs_all_three():
    good = results(0.01, 0.01, 0.02)
    assert [ok for _, ok in b.verdict(good, good)] == [True, True, True]
    weak = results(0.001, 0.001, 0.02)                      # Sharpe about 0.17
    assert [ok for _, ok in b.verdict(weak, good)] == [False, True, True]
    assert [ok for _, ok in b.verdict(good, results(-0.01, -0.01, 0.02))] == [True, False, True]
    assert [ok for _, ok in b.verdict(results(0.03, -0.001, 0.02), good)] == [True, True, False]
    assert [ok for _, ok in b.verdict(results(-0.001, 0.03, 0.02), good)] == [True, True, False]


def test_august_2016_is_in_the_second_half():
    r = results(0.01, 0.01, 0.0)
    r.loc["2016-08", "return"] = -0.99                      # ruins only the second half
    # 1.01 ^ 124 months, then 1.01 ^ 122 months x 0.01
    assert "+243.4% then -96.6%" in b.verdict(r, r)[2][0]


def test_sharpe_bar_is_exactly_half():
    base = results(0.0, 0.0, 0.02)["return"]
    unit = (base - base.mean()) / base.std()                # average 0, volatility 1
    for target, passes in ((0.499, False), (0.501, True)):
        r = pd.DataFrame({"return": 0.01 * (unit + target / 12 ** 0.5)})
        close(b.sharpe(r["return"]), target, 1e-9)
        assert b.verdict(r, r)[0][1] is passes


# --- The whole official run, start to finish --------------------------------

def full_history(spread, wobble=0.0):
    """1963 to 2026: value longs beat value shorts by `spread` a month, give or take."""
    data = market(months=760, start="1963-07")
    data["value long"] = spread + wobble * np.where(np.arange(len(data)) % 2, 1, -1)
    return data


def test_official_run_uses_the_right_costs_and_dates():
    official, stress, _, _ = b.official_run(full_history(0.06))
    assert (len(official), str(official.index[0]), str(official.index[-1])) == (247, "2006-04", "2026-10")
    close(official["return"].iloc[0], 0.01 - 0.0065 / 12)
    close(stress["return"].iloc[0], 0.01 - 0.0130 / 12)


def test_official_run_verdict():
    assert b.official_run(full_history(0.06, 0.12))[3] is True
    # Earns 0.9% a year: survives official costs (0.65%), not stress costs (1.3%).
    _, _, checks, passed = b.official_run(full_history(0.0045, 0.001))
    assert [ok for _, ok in checks] == [True, False, True] and passed is False
    # Earns 0.5% a year: positive before costs, negative after.
    assert [ok for _, ok in b.official_run(full_history(0.0025, 0.001))[2]] == [False, False, False]


def test_official_run_ignores_later_months_and_refuses_short_data():
    longer = market(months=762, start="1963-07", value_long=0.06)   # up to Dec 2026
    assert str(b.official_run(longer)[0].index[-1]) == "2026-10"
    fails(b.official_run, full_history(0.06).iloc[:-1])
    fails(b.official_run, full_history(0.06).loc["2010-01":])


# --- Reading the files ------------------------------------------------------

SAMPLE = """Some description, with commas, and numbers 200601
  Average Value Weighted Returns -- Monthly
,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM
200604,    1.00,    2.00,    3.00,    4.00,    5.00,    6.00
200605,   -1.50,    2.00,  -99.99,    4.00, -999.00,    6.00

  Average Equal Weighted Returns -- Monthly
,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM
200604,   77.00,   77.00,   77.00,   77.00,   77.00,   77.00
"""


def test_reads_the_right_table():
    t = d.read_table(SAMPLE, d.MONTHLY)
    assert len(t) == 2 and [str(m) for m in t.index] == ["2006-04", "2006-05"]
    close(t.loc["2006-04", "BIG HiBM"], 0.06)               # percent become fractions
    close(t.loc["2006-05", "SMALL LoBM"], -0.015)
    assert t.loc["2006-05"].isna().tolist() == [False, False, True, False, True, False]


def test_refuses_a_missing_table():
    fails(d.read_table, SAMPLE, "Another title")


def test_build_puts_each_basket_on_the_right_side():
    index = pd.period_range("2006-04", periods=2, freq="M")
    tables = {file: pd.DataFrame({buy: 0.02, short: 0.01}, index=index)
              for file, buy, short in d.PORTFOLIOS.values()}
    out = d.build(tables, pd.DataFrame({"Mkt-RF": 0.05}, index=index))
    for s in SCORES:
        close(out[f"{s} long"].iloc[0], 0.02)
        close(out[f"{s} short"].iloc[0], 0.01)
    close(out["market"].iloc[0], 0.05)


def test_value_factor_check_catches_a_wrong_column():
    t = d.read_table(SAMPLE, d.MONTHLY).iloc[:1]
    hml = pd.DataFrame({"HML": [(0.03 + 0.06) / 2 - (0.01 + 0.04) / 2]}, index=t.index)
    close(d.check_value_factor(t, hml), 0.0)
    swapped = t.rename(columns={"BIG HiBM": "BIG LoBM", "BIG LoBM": "BIG HiBM"})
    assert d.check_value_factor(swapped, hml) > 0.01


def test_refuses_holes():
    data = market(months=6)
    d.check_complete(data)
    fails(d.check_complete, data.drop(data.index[3]))
    holed = data.copy()
    holed.iloc[2, 0] = np.nan
    fails(d.check_complete, holed)


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"  ok  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed.")
