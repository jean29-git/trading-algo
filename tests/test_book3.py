"""
Hand-checkable tests for Book 3 (FX scorecard), on made-up data only.

Run from the project folder:   python tests/test_book3.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from book3_backtest import metrics, run, sharpe, side_weights, verdict  # noqa: E402
from book3_data import align_policy, align_yields, check_complete, dollars_per_unit  # noqa: E402
from book3_strategy import choose, fair_value, momentum, scorecard, volatility, yield_gap, zscore  # noqa: E402
from config import BOOK3_CURRENCIES as CCYS                            # noqa: E402


def days(n, start="2010-01-04"):
    return pd.bdate_range(start, periods=n)


def random_market(n, seed):
    """Prices and yields that are pure noise: there is nothing to predict."""
    rng = np.random.default_rng(seed)
    d = days(n)
    fx = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.006, (n, 5)), axis=0)), index=d, columns=CCYS)
    yields = pd.DataFrame(3 + np.cumsum(rng.normal(0, 0.04, (n, 6)), axis=0), index=d, columns=["USD"] + CCYS)
    policy = pd.DataFrame(0.0, index=d, columns=["USD"] + CCYS)
    return fx, yields, policy


def fixed_book(fx, policy, order=("EUR", "GBP", "AUD", "CAD", "JPY"), bps=0, fin=0):
    """Run the engine with a ranking that never changes: long EUR+GBP, short CAD+JPY."""
    score = pd.Series([2.0, 1.0, 0.0, -1.0, -2.0], index=list(order))[CCYS]
    scores = pd.DataFrame([score] * len(fx), index=fx.index)
    vols = pd.DataFrame(0.10, index=fx.index, columns=CCYS)
    return run(fx, policy, scores, vols, bps, fin, start=fx.index[0])


def test_quotes_are_flipped_to_dollars_per_unit():
    out = dollars_per_unit(pd.DataFrame({"USD": [1.10], "GBP": [0.88], "JPY": [165.0], "AUD": [1.65], "CAD": [1.5]}))
    assert abs(out["EUR"][0] - 1.10) < 1e-12 and abs(out["GBP"][0] - 1.25) < 1e-12
    assert abs(out["JPY"][0] - 1.10 / 165) < 1e-12


def test_missing_yields_expire_after_5_business_days():
    d = days(12)
    y = pd.DataFrame({"AUD": [4.0] + [np.nan] * 10 + [5.0]}, index=d)
    out = align_yields(y, d)["AUD"]
    assert (out.iloc[:6] == 4.0).all() and out.iloc[6:11].isna().all() and out.iloc[11] == 5.0


def test_carry_sign_and_two_day_lag():
    d = days(4)
    y = pd.DataFrame(2.0, index=d, columns=["USD"] + CCYS)
    y.loc[d[1], "AUD"] = 5.0                              # Australia pays 3 points more on day 1...
    gap = yield_gap(y)["AUD"]
    assert gap.iloc[2] == 0.0 and gap.iloc[3] == 3.0      # ...and we only see it two days later


def test_momentum_is_the_3_month_return():
    fx = pd.DataFrame({"EUR": np.linspace(1.0, 1.63, 64)}, index=days(64))
    assert abs(momentum(fx)["EUR"].iloc[-1] - 0.63) < 1e-12


def test_fair_value_matches_a_textbook_regression():
    rng = np.random.default_rng(1)
    d = days(300)
    x = pd.Series(np.cumsum(rng.normal(0, 0.05, 300)), index=d)
    price = np.exp(0.1 + 0.08 * x + rng.normal(0, 0.01, 300))
    price.iloc[-1] *= 0.95                                # today: 5% cheaper than yields imply
    got = fair_value(price.to_frame("EUR"), x.to_frame("EUR"))["EUR"].iloc[-1]
    b, a = np.polyfit(x[-250:], np.log(price[-250:]), 1)  # numpy's own regression as referee
    gaps = np.log(price[-250:]) - (a + b * x[-250:])
    assert abs(got - (-gaps.iloc[-1] / gaps.std(ddof=0))) < 1e-6
    assert got > 3                                        # cheap = strongly POSITIVE score


def test_fair_value_is_neutral_when_the_model_makes_no_sense():
    x = pd.Series(np.linspace(0, 1, 260) + 0.1 * np.sin(np.arange(260)), index=days(260))
    price = np.exp(-0.1 * x)                              # higher yields, WEAKER currency
    assert fair_value(price.to_frame("EUR"), x.to_frame("EUR"))["EUR"].iloc[-1] == 0.0


def test_zscore():
    z = zscore(pd.DataFrame([[1.0, 2, 3, 4, 5], [7.0] * 5, [1.0, np.nan, 3, 5, 7]], columns=CCYS))
    assert abs(z.iloc[0].mean()) < 1e-12 and abs(z.iloc[0].std(ddof=0) - 1) < 1e-12
    assert (z.iloc[1] == 0).all()                         # all equal: nobody stands out
    assert np.isnan(z.iloc[2, 1]) and z.iloc[2].notna().sum() == 4


def test_holding_rule():
    def s(*order):
        return pd.Series(range(len(order), 0, -1), index=order, dtype=float)
    assert choose(s("EUR", "GBP", "AUD", "CAD", "JPY"), [], []) == (["EUR", "GBP"], ["JPY", "CAD"])
    # GBP slips to 3rd: we keep it, AUD in 2nd place has to wait.
    assert set(choose(s("EUR", "AUD", "GBP", "CAD", "JPY"), ["EUR", "GBP"], ["CAD", "JPY"])[0]) == {"EUR", "GBP"}
    # GBP falls to 4th: it leaves the longs. CAD, now 3rd, may stay short, so no room for GBP there.
    longs, shorts = choose(s("EUR", "AUD", "CAD", "GBP", "JPY"), ["EUR", "GBP"], ["CAD", "JPY"])
    assert set(longs) == {"EUR", "AUD"} and set(shorts) == {"CAD", "JPY"}
    # CAD jumps to 2nd and GBP falls to last: both go straight to the opposite side.
    longs, shorts = choose(s("EUR", "CAD", "JPY", "AUD", "GBP"), ["EUR", "GBP"], ["CAD", "JPY"])
    assert set(longs) == {"EUR", "CAD"} and set(shorts) == {"JPY", "GBP"}
    # With four currencies there is no middle: 3rd place is already the wrong side for a long.
    longs, shorts = choose(s("EUR", "CAD", "GBP", "JPY"), ["EUR", "GBP"], ["CAD", "JPY"])
    assert set(longs) == {"EUR", "CAD"} and set(shorts) == {"GBP", "JPY"}
    # Only four currencies have data: still 2 long, 2 short. Three: hold nothing.
    longs, shorts = choose(s("EUR", "GBP", "CAD", "JPY"), ["EUR", "AUD"], ["CAD", "JPY"])
    assert set(longs) == {"EUR", "GBP"} and set(shorts) == {"CAD", "JPY"}
    assert choose(s("EUR", "GBP", "CAD"), ["EUR"], ["CAD"]) == ([], [])


def test_calmer_currency_gets_the_bigger_position():
    w = side_weights(["EUR", "JPY"], pd.Series({"EUR": 0.05, "JPY": 0.10}), -1)
    assert abs(w["EUR"] + 1 / 3) < 1e-12 and abs(w["JPY"] + 1 / 6) < 1e-12


def test_short_yen_makes_money_when_the_yen_falls():
    d = days(3)
    fx = pd.DataFrame(1.0, index=d, columns=CCYS)
    fx.loc[d[2], "JPY"] = 0.90
    policy = pd.DataFrame(0.0, index=d, columns=["USD"] + CCYS)
    result, by_ccy = fixed_book(fx, policy)
    # Short yen is 25% of $100,000; the yen loses 10%: we make $2,500.
    assert abs(result["equity"].iloc[-1] - 102_500) < 1e-6
    assert abs(by_ccy["JPY"].iloc[-1] - 2_500) < 1e-6


def test_interest_and_weekend_nights():
    d = days(6)                                           # Monday to the next Monday
    fx = pd.DataFrame(1.0, index=d, columns=CCYS)
    policy = pd.DataFrame(2.0, index=d, columns=["USD"] + CCYS)
    policy["EUR"], policy["JPY"] = 5.6, 0.2
    result, _ = fixed_book(fx, policy)
    # Long EUR earns 3.6%, short JPY earns 2.0 - 0.2 = 1.8%, each on $25,000.
    one_night = 25_000 * (0.036 + 0.018) / 360
    assert abs(result["interest"].loc[d[2]] - one_night) < 1e-9
    assert abs(result["interest"].loc[d[5]] - 3 * one_night) < 1e-9    # Friday to Monday


def test_costs():
    d = days(3)
    fx = pd.DataFrame(1.0, index=d, columns=CCYS)
    policy = pd.DataFrame(0.0, index=d, columns=["USD"] + CCYS)
    result, _ = fixed_book(fx, policy, bps=2, fin=0.0036)
    # Opening trades $100,000 at 2bp = $20. Then one night of markup = $1. Nothing else trades.
    assert abs(result["costs"].iloc[0] + 20) < 1e-9
    assert abs(result["costs"].iloc[1] + 1) < 1e-3 and result["traded"].iloc[1] == 0


def test_future_data_cannot_change_the_past():
    """Shock the prices and yields the SIGNALS see from day 'cut' on, over many days. P&L
    still uses the original prices, so any earlier difference can only be look-ahead."""
    fx, yields, policy = random_market(420, seed=3)
    start = fx.index[270]

    def simulate(f, y, pol):
        return run(fx, pol, scorecard(f, y)["total"], volatility(f), 2, 0.005, start=start)[0]

    base = simulate(fx, yields, policy)
    changed_later = 0
    for cut in range(290, 410, 5):
        fx2, yields2, policy2 = fx.copy(), yields.copy(), policy.copy()
        n = len(fx) - cut
        jumps = np.random.default_rng(cut).normal(0, 0.05, (n, 5)).cumsum(axis=0)
        fx2.iloc[cut:] *= np.exp(jumps)
        yields2.iloc[cut - 2:] += np.random.default_rng(cut + 1).normal(0, 3, 6)  # published late
        new = simulate(fx2, yields2, policy)
        day, after = fx.index[cut], fx.index[cut + 1]
        # Everything up to the shock day is identical: P&L, costs, picks, sizes...
        pd.testing.assert_frame_equal(base.loc[:day], new.loc[:day])
        # ...and so is the next day's P&L, which comes from positions set on the shock day.
        assert abs(base.loc[after, "spot"] - new.loc[after, "spot"]) < 1e-6
        changed_later += base["longs"].iloc[-1] != new["longs"].iloc[-1]
        # Same idea for interest: a rate that changes today only matters from tonight.
        policy2.iloc[cut:, 1:] += np.arange(1, 6)
        rates = simulate(fx, yields, policy2)
        pd.testing.assert_frame_equal(base.loc[:day], rates.loc[:day])
        assert base.loc[after, "interest"] != rates.loc[after, "interest"]
    assert changed_later > 5                              # the shocks do matter afterwards


def test_policy_rate_waits_for_the_decision():
    d = days(4)
    p = pd.DataFrame({"JPY": [np.nan, 1.0, np.nan, 2.0]}, index=d)
    out = align_policy(p, d)["JPY"]
    assert np.isnan(out.iloc[0]) and list(out.iloc[1:]) == [1.0, 1.0, 2.0]   # never filled backwards


def test_volatility_is_60_days_annualized():
    rng = np.random.default_rng(5)
    r = np.concatenate([rng.normal(0, 0.05, 100), rng.normal(0, 0.005, 60)])   # wild, then calm
    fx = pd.DataFrame({"EUR": np.cumprod(1 + r)}, index=days(160))
    assert abs(volatility(fx)["EUR"].iloc[-1] - r[-60:].std(ddof=1) * np.sqrt(252)) < 1e-12


def test_scorecard_directions_and_average():
    fx, yields, _ = random_market(500, seed=8)
    s, gap = scorecard(fx, yields), yield_gap(yields)
    value = fair_value(fx, gap)
    for d in fx.index[300::20]:
        assert s["carry"].loc[d].idxmax() == gap.loc[d].idxmax()              # best payer wins
        assert s["momentum"].loc[d].idxmax() == momentum(fx).loc[d].idxmax()  # strongest wins
        opinion = value.loc[d][value.loc[d] != 0]
        if len(opinion) > 1:
            assert s["fair value"].loc[d][opinion.index].idxmax() == opinion.idxmax()  # cheapest wins
        assert (s["fair value"].loc[d].drop(opinion.index) == 0).all()        # no opinion = neutral
        assert abs(s["fair value"].loc[d].mean()) < 1e-9
        average = (s["carry"].loc[d] + s["momentum"].loc[d] + s["fair value"].loc[d]) / 3
        assert np.allclose(s["total"].loc[d], average)


def test_currency_without_data_is_not_ranked():
    fx, yields, _ = random_market(500, seed=8)
    yields.loc[yields.index[400]:, "AUD"] = np.nan
    s, d = scorecard(fx, yields), fx.index[410]
    for name in s:
        assert np.isnan(s[name].loc[d, "AUD"]) and s[name].loc[d].notna().sum() == 4
    assert abs(s["momentum"].loc[d].mean()) < 1e-9        # the other four are compared without it


def test_every_dollar_is_accounted_for():
    """Change in equity = spot + interest + costs = sum over currencies, every single day."""
    fx, yields, policy = random_market(500, seed=2)
    policy[:] = [4.0, 1.0, 5.0, 0.0, 6.0, 3.0]
    r, by_ccy = run(fx, policy, scorecard(fx, yields)["total"], volatility(fx), 4, 0.01, start=fx.index[270])
    change = r["equity"].diff().fillna(r["equity"].iloc[0] - 100_000)
    assert np.allclose(change, r["spot"] + r["interest"] + r["costs"], atol=1e-6)
    assert np.allclose(change, by_ccy.sum(axis=1), atol=1e-6)
    assert (r["costs"] < 0).all() and (r["interest"] != 0).iloc[1:].all()


def test_drift_rule():
    """Short yen starts at 25% of the book. A 10% move is tolerated, a 25% move is not."""
    d = days(3)
    policy = pd.DataFrame(0.0, index=d, columns=["USD"] + CCYS)
    small, big = (pd.DataFrame(1.0, index=d, columns=CCYS) for _ in range(2))
    small.loc[d[2], "JPY"], big.loc[d[2], "JPY"] = 1.10, 1.25
    assert fixed_book(small, policy)[0]["traded"].iloc[-1] == 0
    last = fixed_book(big, policy)[0].iloc[-1]
    # Loss $6,250, so equity is $93,750 and each short should be 25% of that: $23,437.50.
    # Yen: from 31,250 = 7,812.50 traded. CAD, same side: from 25,000 = 1,562.50. Total 9,375.
    assert abs(last["traded"] * last["equity"] - 9_375) < 1e-6


def test_switching_sides_and_only_touching_the_side_that_changed():
    d = days(4)
    policy = pd.DataFrame(0.0, index=d, columns=["USD"] + CCYS)
    vols = pd.DataFrame(0.10, index=d, columns=CCYS)

    def scores(*orders):
        return pd.DataFrame([{c: -float(o.index(c)) for c in CCYS} for o in orders], index=d)
    start = ["EUR", "GBP", "AUD", "CAD", "JPY"]

    # Everything flips: four positions of $25,000 reversed = $200,000 traded, $40 at 2bp.
    flat = pd.DataFrame(1.0, index=d, columns=CCYS)
    flat.loc[d[3], "EUR"] = 0.90
    r, _ = run(flat, policy, scores(start, start[::-1], start[::-1], start[::-1]), vols, 2, 0, start=d[1])
    assert abs(r["costs"].iloc[1] + 40) < 0.05 and r["shorts"].iloc[1] == "EUR GBP"
    assert abs(r["spot"].iloc[2] - 2_500) < 2             # now short EUR: its 10% fall pays us

    # Yen up 2% (we lose $500) the day AUD replaces GBP. Only the long side trades:
    # sell GBP 25,000, buy AUD 24,875, trim EUR by 125 = $50,000. The shorts are left alone.
    fx = pd.DataFrame(1.0, index=d, columns=CCYS)
    fx.loc[d[2]:, "JPY"] = 1.02
    new = ["AUD", "EUR", "CAD", "GBP", "JPY"]             # GBP is 4th: out. CAD is 3rd: stays short
    r, _ = run(fx, policy, scores(start, new, new, new), vols, 0, 0, start=d[1])
    assert abs(r["traded"].iloc[1] * r["equity"].iloc[1] - 50_000) < 1e-6


def test_incomplete_data_is_refused():
    d = pd.bdate_range("2006-01-02", "2015-12-31")
    fx = pd.DataFrame(1.0, index=d, columns=CCYS)
    good = pd.DataFrame(2.0, index=d, columns=["USD"] + CCYS)
    check_complete(fx, good, align_yields(good, d), good)                # complete data is fine
    hole, stopped, late = good.copy(), good.copy(), good.copy()
    hole.loc["2010-01-01":"2010-06-30", "CAD"] = np.nan
    stopped.loc["2015-06-01":, "GBP"] = np.nan
    late.loc[:"2006-06-30", "JPY"] = np.nan
    for y, p in ((hole, good), (stopped, good), (good, stopped), (good, late)):
        try:
            check_complete(fx, y, align_yields(y, d), p)
        except SystemExit:
            continue
        raise AssertionError("bad data was accepted")


def test_no_edge_in_random_data():
    """On pure noise, average Sharpe before costs must be near zero. A look-ahead bug
    would show up here as a fantastic strategy."""
    results = []
    for seed in range(6):
        fx, yields, policy = random_market(1000, seed)
        r, _ = run(fx, policy, scorecard(fx, yields)["total"], volatility(fx), 0, 0, start=fx.index[270])
        results.append(sharpe(r["return"]))
        assert r["gross"].max() < 1.25                    # no leverage creeping in
        assert r["longs"].str.split().map(len).eq(2).all() and r["shorts"].str.split().map(len).eq(2).all()
    assert abs(np.mean(results)) < 0.9, results


def test_verdict_needs_all_three_conditions():
    d = pd.bdate_range("2015-01-01", "2018-01-01")
    good = pd.DataFrame({"return": np.where(np.arange(len(d)) % 2, 0.002, -0.001)}, index=d)
    assert all(ok for _, ok in verdict(good, good))
    bad_half = good.copy()
    bad_half.loc["2016-08-01":, "return"] *= -1
    assert not verdict(bad_half, good)[2][1]
    assert not verdict(good, -good)[1][1]
    weak = good - good.mean() + good.std() * 0.4 / np.sqrt(252)      # a Sharpe of exactly 0.4
    assert abs(sharpe(weak["return"]) - 0.4) < 1e-9 and not verdict(weak, good)[0][1]


def test_drawdown_counts_a_loss_from_day_one():
    d = days(300)
    r = pd.DataFrame({"return": [-0.10] + [0.0] * 299, "traded": 0.0}, index=d)
    assert metrics(r)["Max drawdown"] == "-10.0%"


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"  ok  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed.")
