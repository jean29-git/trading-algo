"""
Can Strategy 1 (trend following) survive a trader's questions?

This changes ONE thing at a time and reruns the backtest. Nothing here picks
new settings: the official strategy stays exactly as it was. The questions,
and what would worry me, were written in docs/trend_robustness.md before
running this on real prices.

Run from the project folder:   python src/robustness.py
"""

import matplotlib
matplotlib.use("Agg")  # save charts to files, don't open windows
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import strategy
from backtest import PRICES_FILE, RESULTS_DIR, run_backtest, sharpe
from config import CASH_TICKER, COST_BPS, LOOKBACK_DAYS, UNIVERSE, VOL_DAYS

ETFS = list(UNIVERSE)
RANDOM_RUNS = 1000
BLOCK_DAYS = 60          # ~3 months, so each block keeps its own calm or stormy market
TRENDS = {f"{round(d / 21)} months": d for d in (63, 126, 189, 252, 315, 378)}
IDEAS_TESTED = 5         # strategies 1, 2a, 2b, 3 and 4
SEED = 2026              # fixed, so everybody gets the same "random" numbers

CRISES = {
    "2008 crash": ("2008-09-01", "2009-03-09"),
    "Euro crisis 2011": ("2011-07-22", "2011-10-03"),
    "China scare 2015-16": ("2015-08-01", "2016-02-11"),
    "Late 2018": ("2018-09-20", "2018-12-24"),
    "Covid": ("2020-02-19", "2020-03-23"),
    "Rate hikes 2022": ("2022-01-03", "2022-10-12"),
}


# ------------------------------------------------------------ building blocks

def make_weights(prices, lookback=LOOKBACK_DAYS, vol_days=VOL_DAYS):
    """Strategy 1's weights with other settings. The defaults are the official ones."""
    inv = 1 / (prices.pct_change().rolling(vol_days).std() * np.sqrt(252))
    basket = inv.div(inv.sum(axis=1), axis=0)
    past = prices / prices.shift(lookback) - 1
    return add_cash(basket * (past > 0).astype(float).where(past.notna()))


def add_cash(risky):
    """Whatever isn't invested goes into T-bills."""
    weights = risky.copy()
    weights[CASH_TICKER] = 1 - risky.sum(axis=1, min_count=1)
    return weights


def yearly(returns):
    return float((1 + returns).prod() ** (252 / len(returns)) - 1)


def max_drawdown(returns):
    equity = (1 + returns).cumprod()
    return float((equity / equity.cummax().clip(lower=1) - 1).min())


def summary(returns, cash):
    return {"Return / yr": yearly(returns), "Vol": returns.std() * np.sqrt(252),
            "Sharpe": sharpe(returns, cash), "Max drawdown": max_drawdown(returns)}


def show(title, rows):
    table = pd.DataFrame(rows).T
    for col in table:
        table[col] = table[col].map("{:.2f}".format if col == "Sharpe" else "{:.1%}".format)
    print(f"\n=== {title} ===\n{table.to_string()}")


# ----------------------------------------------------------------- questions

def late_signal(prices, weights, start, cash):
    """Trade on Friday, but with the signal from 1, 2 or 5 trading days earlier."""
    return {f"{d} day{'s' * (d > 1)} old" if d else "Official (same day)":
            summary(run_backtest(prices, weights.shift(d), start)["return"], cash) for d in (0, 1, 2, 5)}


def other_costs(prices, weights, start, cash):
    return {f"{bps}bp" + (" (official)" if bps == COST_BPS else ""):
            summary(run_backtest(prices, weights, start, cost_bps=bps)["return"], cash)
            for bps in (0, 5, 10, 20, 40)}


def other_days(prices, weights, start, cash):
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday (official)"]
    return {name: summary(run_backtest(prices, weights, start, trade_day=d)["return"], cash)
            for d, name in enumerate(names)}


def other_settings(prices, start, cash):
    """Sharpe for every mix of trend length and volatility window, all on the same dates."""
    grid = {}
    for vol_days in (20, 60, 120):
        grid[f"{vol_days}d vol"] = {
            name: sharpe(run_backtest(
                prices, make_weights(prices[ETFS], days, vol_days), start)["return"], cash)
            for name, days in TRENDS.items()}
    return pd.DataFrame(grid)


def walk_forward(prices, start, cash, first_years=3):
    """Every January, switch to the trend length with the best Sharpe SO FAR.

    This is what "just optimise it" would really have earned: the choice only uses the
    past. (The small cost of switching isn't charged, so it's slightly flattered.)
    """
    runs = pd.DataFrame({name: run_backtest(prices, make_weights(prices[ETFS], days), start)["return"]
                         for name, days in TRENDS.items()})
    picks, pieces = {}, []
    for year in range(start.year + first_years, runs.index[-1].year + 1):
        past = runs.loc[:f"{year - 1}-12-31"]
        picks[year] = max(TRENDS, key=lambda name: sharpe(past[name], cash))
        pieces.append(runs.loc[f"{year}", picks[year]])
    return pd.concat(pieces), picks


def best_of_several(n_days, ideas=IDEAS_TESTED, runs=20_000, seed=SEED):
    """The best Sharpe you'd get by testing several ideas that all have zero edge.

    Over n days, a worthless strategy's Sharpe is random: average 0, spread 1 / sqrt(years).
    """
    luck = np.random.default_rng(seed).normal(0, 1 / np.sqrt(n_days / 252), (runs, ideas))
    return luck.max(axis=1)


def drop_one(prices, start, cash):
    """Remove one ETF at a time: is one market doing all the work?"""
    out = {}
    for etf in ETFS:
        rest = [t for t in ETFS if t != etf]
        r = run_backtest(prices[rest + [CASH_TICKER]], make_weights(prices[rest]), start)["return"]
        out[f"Without {etf}"] = summary(r, cash)
    return out


def contributions(prices, weights, start):
    """How much each ETF earned above T-bills, in % per year (before costs)."""
    returns = prices.loc[start:].pct_change().fillna(0)
    # Fridays' targets, held until the next Friday (small drift inside the week is ignored).
    held = weights.loc[start:].copy()
    held[held.index.weekday != 4] = np.nan
    held = held.ffill().shift(1).fillna(0)
    return (held[ETFS] * returns[ETFS].sub(returns[CASH_TICKER], axis=0)).mean() * 252


def less_risk(returns, cash, share):
    """Hold `share` of a portfolio and keep the rest in T-bills."""
    return share * returns + (1 - share) * cash.reindex(returns.index).fillna(0)


def random_dates(prices, start, cash, runs=RANDOM_RUNS, seed=SEED):
    """Keep the real on/off signals but slide them to the wrong dates (all ETFs together).

    Same share of time invested, same number of trades, same streaks: only the
    timing is wrong. If the real strategy isn't better than these, its timing is luck.
    """
    basket = strategy.inverse_vol_weights(prices[ETFS]).loc[start:]
    signal = strategy.trend_signal(prices[ETFS]).loc[start:].to_numpy()
    rng = np.random.default_rng(seed)
    n = len(signal)
    sharpes, drawdowns = [], []
    for shift in rng.integers(LOOKBACK_DAYS, n - LOOKBACK_DAYS, runs):
        wrong = add_cash(basket * np.roll(signal, shift, axis=0))
        r = run_backtest(prices, wrong, start)["return"]
        sharpes.append(sharpe(r, cash))
        drawdowns.append(max_drawdown(r))
    return np.array(sharpes), np.array(drawdowns)


def bootstrap(a, b, cash, runs=5000, seed=SEED):
    """Rebuild history from random 3-month blocks, many times.

    Returns the Sharpe of `a`, of `b`, and the gap, for each rebuilt history.
    `a` and `b` always use the same blocks, so the gap is a fair comparison.
    """
    cash = cash.reindex(a.index).fillna(0)
    xa, xb = (a - cash).to_numpy(), (b - cash).to_numpy()
    n = len(xa)
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, (runs, n // BLOCK_DAYS + 1))
    out = np.empty((runs, 2))
    for k in range(runs):
        days = ((starts[k][:, None] + np.arange(BLOCK_DAYS)) % n).ravel()[:n]
        for j, x in enumerate((xa, xb)):
            out[k, j] = x[days].mean() / x[days].std(ddof=1) * np.sqrt(252)
    return out[:, 0], out[:, 1], out[:, 0] - out[:, 1]


# ---------------------------------------------------------------------- main

def main():
    everything = pd.read_csv(PRICES_FILE, index_col=0, parse_dates=True)
    prices = everything[ETFS + [CASH_TICKER]]
    cash = prices[CASH_TICKER].pct_change()
    weights = strategy.target_weights(prices[ETFS])
    start = weights.dropna().index[0]
    # The settings function used below must give the official weights with official settings.
    pd.testing.assert_frame_equal(weights, make_weights(prices[ETFS]))

    trend_run = run_backtest(prices, weights, start)
    trend = trend_run["return"]
    mix = pd.DataFrame(0.0, index=prices.index, columns=ETFS)
    mix["SPY"], mix["IEF"] = 0.6, 0.4
    sixty_forty = run_backtest(prices[ETFS], mix, start)["return"]
    basket = run_backtest(prices[ETFS], strategy.inverse_vol_weights(prices[ETFS]), start)["return"]

    fridays = pd.date_range(start, prices.index[-1], freq="W-FRI")
    closed = len(fridays.difference(prices.index))
    print(f"{start.date()} to {prices.index[-1].date()}, {len(trend):,} days. "
          f"No trade on {closed} of {len(fridays)} Fridays (market closed).")

    show("1. What if the signal is late?", late_signal(prices, weights, start, cash))
    show("2. What if trading costs more?", other_costs(prices, weights, start, cash))
    show("3. What if I traded another day?", other_days(prices, weights, start, cash))
    grid = other_settings(prices, start, cash)
    print(f"\n=== 4. What if I had picked other settings? (Sharpe) ===\n{grid.round(2).to_string()}")
    switched, picks = walk_forward(prices, start, cash)
    show("4b. What if I re-picked the best trend length every January?", {
        "Re-picked every year": summary(switched, cash),
        "Official, same dates": summary(trend.loc[switched.index], cash)})
    print("Picked:", ", ".join(f"{year}: {name}" for year, name in picks.items()))
    show("5. Is it all one market?", drop_one(prices, start, cash))
    print("\nEarned above T-bills, % a year, before costs:")
    print((contributions(prices, weights, start) * 100).round(2).to_string())

    half = trend.index[len(trend) // 2]
    show("6. Does it work in both halves?", {
        f"{name}, {label}": summary(part, cash)
        for name, r in (("Trend", trend), ("Basket", basket), ("60/40", sixty_forty))
        for label, part in ((f"before {half.date()}", r.loc[:half].iloc[:-1]), ("after", r.loc[half:]))})
    print("\nTotal return in each crisis:")
    print(pd.DataFrame({name: {"Trend": (1 + trend.loc[a:b]).prod() - 1,
                               "Basket": (1 + basket.loc[a:b]).prod() - 1,
                               "60/40": (1 + sixty_forty.loc[a:b]).prod() - 1}
                        for name, (a, b) in CRISES.items()}).T.map("{:.1%}".format).to_string())

    exposure = trend_run["risky"].mean()
    safe_mix = less_risk(sixty_forty, cash, trend.std() / sixty_forty.std())
    safe_basket = less_risk(basket, cash, exposure)
    show(f"7. Is it just holding less risk? (average invested: {exposure:.0%})", {
        "Trend": summary(trend, cash),
        "60/40 + T-bills, same vol": summary(safe_mix, cash),
        f"Basket {exposure:.0%} + T-bills, no timing": summary(safe_basket, cash)})

    print(f"\n=== 8. Is the timing better than luck? ({RANDOM_RUNS} runs with the wrong dates) ===")
    s, d = random_dates(prices, start, cash)
    mine, my_dd = sharpe(trend, cash), max_drawdown(trend)
    print(f"Sharpe: mine {mine:.2f}, wrong dates {np.median(s):.2f} (middle), "
          f"mine beats {np.mean(mine > s):.0%} of them")
    print(f"Worst loss: mine {my_dd:.1%}, wrong dates {np.median(d):.1%} (middle), "
          f"mine is smaller than {np.mean(my_dd > d):.0%} of them")

    print("\n=== 9. How sure am I of the Sharpe? (90% range) ===")
    a, b, gap = bootstrap(trend, basket, cash)
    for name, x in (("Trend", a), ("Basket, always held", b), ("Trend minus basket", gap)):
        print(f"{name:<20} {np.percentile(x, 5):+.2f} to {np.percentile(x, 95):+.2f}   "
              f"above zero in {np.mean(x > 0):.0%}")

    best = best_of_several(len(trend))
    print(f"\n=== 10. I tested {IDEAS_TESTED} ideas. Could the best one just be lucky? ===")
    print(f"Best of {IDEAS_TESTED} worthless ideas: Sharpe {np.median(best):.2f} (middle), "
          f"{np.percentile(best, 95):.2f} (top 5%). They reach mine {np.mean(best >= mine):.0%} of the time.")

    # Added AFTER seeing the answers above, so it counts for less. One mix, no search.
    half_half = 0.5 * trend + 0.5 * sixty_forty
    show("11. Does it help next to 60/40? (question added after the results)", {
        "60/40": summary(sixty_forty, cash),
        "Half 60/40, half trend": summary(half_half, cash),
        "Half 60/40, half same ETFs always held": summary(0.5 * basket + 0.5 * sixty_forty, cash)})
    print(f"Daily correlation of trend with 60/40: {trend.corr(sixty_forty):.2f}")

    RESULTS_DIR.mkdir(exist_ok=True)
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.6))
    for name, r, color in (("Trend", trend, "#2a78d6"), ("60/40 + T-bills, same vol", safe_mix, "#898781"),
                           (f"Same ETFs at {exposure:.0%}, no timing", safe_basket, "#eb6834")):
        left.plot((1 + r).cumprod(), label=name, color=color, lw=1.6)
    left.set_title("Growth of $1, at similar risk", loc="left")
    left.legend(frameon=False)
    right.hist(s, bins=40, color="#c3c2b7")
    right.axvline(mine, color="#2a78d6", lw=2)
    right.annotate(f"mine {mine:.2f}", (mine, right.get_ylim()[1] * 0.95), xytext=(6, 0),
                   textcoords="offset points", color="#2a78d6", va="top")
    right.set_title(f"Sharpe of {RANDOM_RUNS:,} runs with the signals on the wrong dates", loc="left")
    right.set_xlabel("Sharpe above T-bills")
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "trend_robustness.png", dpi=150)
    print(f"\nChart saved to {RESULTS_DIR / 'trend_robustness.png'}")


if __name__ == "__main__":
    main()
