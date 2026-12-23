"""
Hand-checkable tests for Strategy 1 (trend following).

Made-up prices where we can work out the answer on paper, plus the most
important test of all: changing FUTURE prices must never change a PAST decision.

Run from the project folder:   python tests/test_backtest.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from backtest import metrics, run_backtest, sharpe   # noqa: E402
from config import CASH_TICKER, LOOKBACK_DAYS, UNIVERSE  # noqa: E402
from robustness import best_of_several, bootstrap, less_risk, make_weights, random_dates, walk_forward  # noqa: E402
from strategy import inverse_vol_weights, target_weights, trend_signal  # noqa: E402

FRIDAY = pd.Timestamp("2024-01-05")


def random_prices(days=600, seed=1):
    """Eight fake ETFs plus T-bills: random walks with different volatilities."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=days)
    vols = np.array([0.012, 0.012, 0.015, 0.009, 0.004, 0.010, 0.012, 0.005])
    moves = rng.normal(0.0002, 1, (days, 8)) * vols
    prices = pd.DataFrame(100 * np.exp(moves.cumsum(axis=0)), dates, list(UNIVERSE))
    prices[CASH_TICKER] = 100 * 1.0001 ** np.arange(days)
    return prices


def two_assets(a, b, start=FRIDAY):
    """Prices for two made-up assets, one row per weekday from a Friday."""
    return pd.DataFrame({"A": a, "B": b}, index=pd.bdate_range(start, periods=len(a)), dtype=float)


# ---------------------------------------------------------------- the signal

def test_trend_signal_needs_12_months_then_follows_the_sign():
    n = LOOKBACK_DAYS + 1
    prices = pd.DataFrame({"up": np.linspace(100, 110, n), "down": np.linspace(100, 90, n),
                           "flat": np.full(n, 100.0)}, index=pd.bdate_range("2020-01-01", periods=n))
    signal = trend_signal(prices)
    assert signal.iloc[:-1].isna().all().all()          # no opinion before 12 months of history
    assert signal.iloc[-1].tolist() == [1.0, 0.0, 0.0]  # exactly 0% is NOT an uptrend


def test_weights_add_up_to_100_with_no_leverage_and_no_shorts():
    prices = random_prices()
    w = target_weights(prices[list(UNIVERSE)]).dropna()
    assert len(w) > 300
    assert np.allclose(w.sum(axis=1), 1.0)
    assert (w >= -1e-12).all().all()
    # An asset that is switched off sends its share to T-bills, not to the others.
    basket = inverse_vol_weights(prices[list(UNIVERSE)]).loc[w.index]
    on = w[list(UNIVERSE)] > 0
    assert np.allclose(w[list(UNIVERSE)].where(on, 0), basket.where(on, 0))


def test_half_the_volatility_gets_twice_the_weight():
    moves = np.tile([0.01, -0.01], 50)
    prices = pd.DataFrame({"calm": 100 * (1 + moves).cumprod(), "wild": 100 * (1 + 2 * moves).cumprod()},
                          index=pd.bdate_range("2020-01-01", periods=100))
    w = inverse_vol_weights(prices).iloc[-1]
    assert abs(w["calm"] / w["wild"] - 2) < 1e-9


# ---------------------------------------------------------- no look-ahead

def test_future_prices_never_change_past_decisions():
    """Scramble every price after a cut-off date. Weights and results up to that date
    must stay identical. If the strategy peeked at the future, this would fail."""
    prices = random_prices()
    cut = prices.index[450]
    changed = prices.copy()
    rng = np.random.default_rng(9)
    after = changed.index > cut
    changed.loc[after] *= rng.uniform(0.5, 1.5, (after.sum(), changed.shape[1]))

    w1, w2 = target_weights(prices[list(UNIVERSE)]), target_weights(changed[list(UNIVERSE)])
    pd.testing.assert_frame_equal(w1.loc[:cut], w2.loc[:cut])
    start = w1.dropna().index[0]
    r1, r2 = run_backtest(prices, w1, start), run_backtest(changed, w2, start)
    pd.testing.assert_frame_equal(r1.loc[:cut], r2.loc[:cut])
    assert not np.allclose(r1["return"].loc[cut:].iloc[1:], r2["return"].loc[cut:].iloc[1:])


def test_fridays_trade_earns_nothing_on_friday():
    """A jumps 10% on the Friday we buy it. We bought at that close, so we get none of it."""
    prices = two_assets([100, 100, 100, 100, 100, 110, 121], [100] * 7)  # days 0 and 5 are Fridays
    weights = pd.DataFrame({"A": [0, 0, 0, 0, 0, 1, 1], "B": 0}, index=prices.index, dtype=float)
    result = run_backtest(prices, weights, prices.index[0], cost_bps=0)
    assert result["return"].iloc[5] == 0                # bought at Friday's close
    assert abs(result["return"].iloc[6] - 0.10) < 1e-12  # Monday's +10% is ours


# ------------------------------------------------------- trading and costs

def test_only_trades_on_fridays():
    prices = random_prices()
    w = target_weights(prices[list(UNIVERSE)])
    result = run_backtest(prices, w, w.dropna().index[0])
    traded = result[result["turnover"] > 0]
    assert set(traded.index.weekday) == {4}


def test_cost_is_5bp_of_what_is_traded():
    """First Friday: buy 60% A and 40% B, so 100% of the book is traded: 5bp.
    Next Friday, with no price moves: nothing to trade, nothing to pay."""
    prices = two_assets([100] * 6, [100] * 6)
    weights = pd.DataFrame({"A": 0.6, "B": 0.4}, index=prices.index)
    result = run_backtest(prices, weights, prices.index[0], cost_bps=5)
    assert abs(result["cost"].iloc[0] - 0.0005) < 1e-15
    assert abs(result["cost"].iloc[1:].sum()) < 1e-15


def test_positions_drift_and_are_brought_back_on_friday():
    """50/50, then A gains 20% over the week. The book is worth 1.10, A is 60 of it (54.55%).
    Friday sells A from 54.55% to 50% and buys B with it: 9.09% of the book traded."""
    prices = two_assets([100, 120, 120, 120, 120, 120], [100] * 6)
    weights = pd.DataFrame({"A": 0.5, "B": 0.5}, index=prices.index)
    result = run_backtest(prices, weights, prices.index[0], cost_bps=0)
    assert abs(result["equity"].iloc[-1] - 1.10) < 1e-12
    assert abs(result["turnover"].iloc[-1] - 2 * (0.6 / 1.1 - 0.5)) < 1e-12


# --------------------------------------------------------------- metrics

def test_sharpe_is_measured_above_tbills():
    """A strategy that only holds T-bills has taken no risk and must not score."""
    dates = pd.bdate_range("2024-01-01", periods=500)
    rng = np.random.default_rng(3)
    cash = pd.Series(0.0002, dates)
    noise = pd.Series(rng.normal(0, 0.005, 500), dates)
    noise -= noise.mean()                               # average exactly zero
    assert abs(sharpe(cash + noise, cash)) < 1e-9       # T-bills plus noise: 0
    assert sharpe(cash + noise) > 0.5                   # forgetting T-bills looks like skill


def test_metrics_on_a_known_path():
    dates = pd.bdate_range("2024-01-01", periods=252)
    r = pd.Series(0.0, dates)
    r.iloc[10], r.iloc[20] = -0.10, 0.20                # down 10%, then up 20%: 0.9 x 1.2 = 1.08
    result = pd.DataFrame({"return": r, "turnover": 0.0, "cost": 0.0, "risky": 1.0})
    result["equity"] = (1 + r).cumprod()
    m = metrics(result)
    assert m["Annual return"] == "8.0%" and m["Max drawdown"] == "-10.0%"


# ------------------------------------------------------ robustness checks

def test_robustness_uses_the_official_strategy():
    prices = random_prices()[list(UNIVERSE)]
    pd.testing.assert_frame_equal(make_weights(prices), target_weights(prices))
    assert not make_weights(prices, lookback=126).equals(target_weights(prices))


def test_wrong_dates_check_catches_a_strategy_that_really_works():
    """Build a market with obvious trends: good spells and bad spells of uneven length.
    Real timing must beat almost all of the same signals on the wrong dates.
    (Uneven matters: with a regular cycle, sliding the signals can line them up again.)"""
    spells = [700, 400, 1100, 600, 350, 500, 900, 750]
    signs = np.repeat([1, -1] * 4, spells)
    prices = random_prices(days=len(signs), seed=5)
    regime = 0.0015 * signs
    for etf in UNIVERSE:
        prices[etf] *= np.exp(regime.cumsum())
    cash = prices[CASH_TICKER].pct_change()
    weights = target_weights(prices[list(UNIVERSE)])
    start = weights.dropna().index[0]
    mine = sharpe(run_backtest(prices, weights, start)["return"], cash)
    wrong, _ = random_dates(prices, start, cash, runs=60)
    assert np.mean(mine > wrong) > 0.9, (mine, np.percentile(wrong, 90))


def test_bootstrap_range_is_wide_and_centred():
    dates = pd.bdate_range("2010-01-01", periods=2520)
    rng = np.random.default_rng(4)
    a = pd.Series(rng.normal(0.0003, 0.005, 2520), dates)
    cash = pd.Series(0.0, dates)
    same, also, gap = bootstrap(a, a, cash, runs=400)
    assert abs(np.median(same) - sharpe(a)) < 0.1
    assert np.allclose(gap, 0)                          # a strategy never beats itself
    assert 0.2 < same.std() < 0.45                      # theory: about 1 / sqrt(10 years) = 0.32


def test_walk_forward_only_uses_the_past():
    """Scramble the last two years. Every pick made before them must stay the same."""
    prices = random_prices(days=2000)
    cash = prices[CASH_TICKER].pct_change()
    start = target_weights(prices[list(UNIVERSE)]).dropna().index[0]
    _, picks = walk_forward(prices, start, cash, first_years=2)
    changed = prices.copy()
    last = changed.index[-1].year - 1
    late = changed.index >= f"{last}-01-01"
    changed.loc[late, list(UNIVERSE)] *= np.random.default_rng(8).uniform(0.7, 1.3, (late.sum(), 8))
    _, picks2 = walk_forward(changed, start, cash, first_years=2)
    before = [y for y in picks if y <= last]            # the pick for `last` is made the day before it
    assert len(before) >= 2 and [picks[y] for y in before] == [picks2[y] for y in before]


def test_testing_more_ideas_makes_luck_look_better():
    one, five = best_of_several(2520, ideas=1), best_of_several(2520, ideas=5)
    assert abs(np.median(one)) < 0.02                   # one worthless idea: around zero
    assert 0.30 < np.median(five) < 0.40                # best of five over 10 years: about 0.36


def test_mixing_in_tbills_keeps_the_sharpe():
    dates = pd.bdate_range("2010-01-01", periods=1000)
    a = pd.Series(np.random.default_rng(6).normal(0.0005, 0.01, 1000), dates)
    cash = pd.Series(0.0001, dates)
    assert abs(sharpe(less_risk(a, cash, 0.4), cash) - sharpe(a, cash)) < 1e-9


if __name__ == "__main__":
    tests = [f for name, f in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
