"""
FX: the backtest, at the ECB's daily rate.

Each day: what we hold moves and earns or pays interest, then yesterday's scores decide
today's positions, then we trade at today's rate and pay costs. Rules: docs/fx.md

Run from the project folder:   python src/fx_backtest.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fx_data import load
from fx_strategy import choose, scorecard, volatility
from config import (FX_COST_BPS, FX_COST_BPS_STRESS, FX_CURRENCIES, FX_DRIFT_LIMIT,
                    FX_FINANCING, FX_FINANCING_STRESS, FX_SIDE_WEIGHT, FX_SPLIT_DATE,
                    FX_START_DATE)

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
START_EQUITY = 100_000.0


def side_weights(names: list, vol: pd.Series, sign: int) -> pd.Series:
    """Split 50% of the book between the currencies of one side, by 1 / volatility."""
    inverse = 1 / vol[names]
    return sign * FX_SIDE_WEIGHT * inverse / inverse.sum()


def run(fx, policy, scores, vols, cost_bps, financing, start=FX_START_DATE):
    """Returns daily results and the daily P&L of each currency."""
    ccys = list(fx.columns)
    first = fx.index.searchsorted(pd.Timestamp(start))
    equity = START_EQUITY
    position = pd.Series(0.0, index=ccys)      # dollars held in each currency (negative = short)
    longs, shorts = [], []
    rows, by_currency = [], []

    for i in range(max(first, 1), len(fx)):
        today, yesterday = fx.index[i], fx.index[i - 1]
        nights = (today - yesterday).days      # weekends earn 3 nights of interest
        opening_equity = equity

        # 1) The positions we held overnight.
        spot = position * (fx.iloc[i] / fx.iloc[i - 1] - 1)
        rate_gap = (policy.loc[yesterday, ccys] - policy.loc[yesterday, "USD"]) / 100
        interest = position * rate_gap * nights / 360
        markup = position.abs() * financing * nights / 360     # the broker's cut
        equity += spot.sum() + interest.sum() - markup.sum()
        position = position + spot                             # positions drift with prices

        # 2) Decide with yesterday's scores and volatilities, never today's.
        vol = vols.loc[yesterday]
        new_longs, new_shorts = choose(scores.loc[yesterday], longs, shorts)

        # 3) Trade a side if its currencies changed, or if a position drifted too far.
        target = position.copy()
        for names, old, sign in ((new_longs, longs, 1), (new_shorts, shorts, -1)):
            wanted = side_weights(names, vol, sign) * equity if names else pd.Series(dtype=float)
            changed = set(names) != set(old)
            drifted = any(abs(wanted[c] - position[c]) > FX_DRIFT_LIMIT * equity for c in names)
            if changed or drifted:
                for c in set(old) - set(new_longs) - set(new_shorts):
                    target[c] = 0.0
                for c in names:
                    target[c] = wanted[c]
        longs, shorts = new_longs, new_shorts

        traded = (target - position).abs()
        cost = traded * cost_bps / 10_000
        equity -= cost.sum()
        position = target

        rows.append({"date": today, "return": equity / opening_equity - 1, "equity": equity,
                     "spot": spot.sum(), "interest": interest.sum(),
                     "costs": -(cost.sum() + markup.sum()), "traded": traded.sum() / equity,
                     "gross": position.abs().sum() / equity,
                     "longs": " ".join(sorted(longs)), "shorts": " ".join(sorted(shorts))})
        by_currency.append((spot + interest - markup - cost).rename(today))

    return pd.DataFrame(rows).set_index("date"), pd.DataFrame(by_currency)


def sharpe(r: pd.Series) -> float:
    """Returns here are already 'excess': no interest is credited on the cash."""
    return r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else 0.0


def metrics(result: pd.DataFrame) -> dict:
    r = result["return"]
    years = (result.index[-1] - result.index[0]).days / 365.25
    growth = (1 + r).cumprod()
    return {
        "Annual return": f"{growth.iloc[-1] ** (1 / years) - 1:.1%}",
        "Volatility": f"{r.std() * np.sqrt(252):.1%}",
        "Sharpe": f"{sharpe(r):.2f}",
        "Max drawdown": f"{(growth / growth.cummax().clip(lower=1) - 1).min():.1%}",
        "Worst day": f"{r.min():.1%}",
        "Turnover / year": f"{result['traded'].sum() / years:.1f}x",
    }


def total_return(r: pd.Series) -> float:
    return (1 + r).prod() - 1


def verdict(official: pd.DataFrame, stress: pd.DataFrame) -> list:
    """The three pre-registered conditions. All must hold."""
    r = official["return"]
    before, after = r[r.index < FX_SPLIT_DATE], r[r.index >= FX_SPLIT_DATE]
    return [
        (f"Sharpe after costs {sharpe(r):.3f} (needs 0.500)", sharpe(r) >= 0.5),
        (f"Total return at stress costs {total_return(stress['return']):+.1%} (needs > 0)",
         total_return(stress["return"]) > 0),
        (f"Both halves positive: {total_return(before):+.1%} then {total_return(after):+.1%}",
         total_return(before) > 0 and total_return(after) > 0),
    ]


def correlation_with_trend(result: pd.DataFrame) -> float:
    """Weekly correlation with the trend strategy."""
    import backtest as trend
    prices = pd.read_csv(trend.PRICES_FILE, index_col=0, parse_dates=True)
    weights = trend.target_weights(prices[list(trend.UNIVERSE)])
    r1 = trend.run_backtest(prices, weights, weights.dropna().index[0])["return"]
    weekly = [(1 + r).resample("W-FRI").prod() - 1 for r in (result["return"], r1)]
    return pd.concat(weekly, axis=1).dropna().corr().iloc[0, 1]


def main() -> None:
    fx, yields, policy = load()
    scores, vols = scorecard(fx, yields), volatility(fx)

    def go(name="total", bps=FX_COST_BPS, fin=FX_FINANCING):
        return run(fx, policy, scores[name], vols, bps, fin)

    official, by_currency = go()
    stress, _ = go(bps=FX_COST_BPS_STRESS, fin=FX_FINANCING_STRESS)
    gross, _ = go(bps=0, fin=0)
    table = {"OFFICIAL": official, "Stress costs": stress, "Before costs": gross}
    for name in ("carry", "momentum", "fair value"):      # shown for learning, never selected
        table[f"({name} only)"] = go(name)[0]

    print(f"\nFX, {official.index[0].date()} to {official.index[-1].date()}\n")
    print(pd.DataFrame({k: metrics(v) for k, v in table.items()}).to_string())

    print("\nWhere the money came from ($, on a $100k start):")
    print(official[["spot", "interest", "costs"]].sum().round(0).to_string())
    print("\nBy currency ($):\n" + by_currency.sum().round(0).to_string())
    print("\nReturn by year:")
    print(official["return"].groupby(official.index.year).apply(total_return)
          .map("{:+.1%}".format).to_string())

    print(f"\nWeekly correlation with trend following: {correlation_with_trend(official):.2f}")

    checks = verdict(official, stress)
    print("\n=== Pass/fail bar, set before the backtest ===")
    for text, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {text}")
    print("  VERDICT:", "PASSES" if all(ok for _, ok in checks) else "DOES NOT PASS")

    RESULTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(11, 5.5))
    for name in ("OFFICIAL", "Stress costs", "Before costs"):
        ax.plot(table[name].index, table[name]["equity"] / START_EQUITY, label=name.capitalize())
    ax.set_title("FX: growth of $1")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "fx.png", dpi=150)
    official.to_csv(RESULTS_DIR.parent / "data" / "fx_daily.csv")


if __name__ == "__main__":
    main()
