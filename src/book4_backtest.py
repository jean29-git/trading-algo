"""
Book 4, step 2: the backtest.

Three mini-books (value, momentum, profitability), a third of the capital each.
Every month, each one buys its best stocks and shorts its worst stocks, for equal
dollar amounts. So the book earns the DIFFERENCE between good and bad stocks,
not the direction of the market.

Rules and pass/fail bar: docs/book4_stock_scores.md, committed before any backtest.

Run from the project folder:   python src/book4_backtest.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # save charts to files, don't open windows
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from book4_data import load
from config import (BOOK4_BORROW, BOOK4_BORROW_STRESS, BOOK4_COST_BPS, BOOK4_COST_BPS_STRESS,
                    BOOK4_END, BOOK4_MIN_SHARPE, BOOK4_SCORES, BOOK4_SIDE_WEIGHT, BOOK4_SPLIT,
                    BOOK4_START, BOOK4_TURNOVER)

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"


def monthly_cost(scores: list, cost_bps: float, borrow: float) -> float:
    """What the book pays each month, as a share of its value.

    Trading: replacing a stock means selling the old one AND buying the new one (x 2),
    and it happens on the long side AND the short side (x 2).
    Borrowing: a yearly fee, paid only on the stocks we short.
    """
    side = BOOK4_SIDE_WEIGHT / len(scores)          # size of one side of one mini-book
    traded = sum(BOOK4_TURNOVER[s] * 2 * 2 * side for s in scores)
    return traded * cost_bps / 10_000 + BOOK4_SIDE_WEIGHT * borrow / 12


def run(data: pd.DataFrame, scores=BOOK4_SCORES, cost_bps=BOOK4_COST_BPS,
        borrow=BOOK4_BORROW, start=BOOK4_START) -> pd.DataFrame:
    """Monthly results. The positions are reset to equal sizes every month."""
    scores = list(scores)
    data = data.loc[start:BOOK4_END]
    side = BOOK4_SIDE_WEIGHT / len(scores)
    result = pd.DataFrame(index=data.index)
    for s in scores:
        # We own the long basket (+) and owe the short basket (-).
        result[s] = side * data[f"{s} long"] - side * data[f"{s} short"]
    result["costs"] = -monthly_cost(scores, cost_bps, borrow)
    result["return"] = result[scores + ["costs"]].sum(axis=1)
    result["equity"] = (1 + result["return"]).cumprod()
    return result


def sharpe(r: pd.Series) -> float:
    """No T-bill rate to subtract: the longs and shorts cancel out in dollars, so the book
    needs no cash of its own. (See the note on interest in the design doc.)"""
    return r.mean() / r.std() * np.sqrt(12) if r.std() > 0 else 0.0


def total_return(r: pd.Series) -> float:
    return (1 + r).prod() - 1


def max_drawdown(r: pd.Series) -> float:
    growth = (1 + r).cumprod()
    return (growth / growth.cummax().clip(lower=1) - 1).min()


def metrics(result: pd.DataFrame) -> dict:
    r = result["return"]
    return {
        "Annual return": f"{(1 + total_return(r)) ** (12 / len(r)) - 1:.1%}",
        "Volatility": f"{r.std() * np.sqrt(12):.1%}",
        "Sharpe": f"{sharpe(r):.2f}",
        "Max drawdown": f"{max_drawdown(r):.1%}",
        "Worst month": f"{r.min():.1%}",
        "Months up": f"{(r > 0).mean():.0%}",
    }


def verdict(official: pd.DataFrame, stress: pd.DataFrame) -> list:
    """The three pre-registered conditions. All must hold."""
    r = official["return"]
    split = pd.Period(BOOK4_SPLIT, freq="M")
    first, second = total_return(r[r.index < split]), total_return(r[r.index >= split])
    stressed = total_return(stress["return"])
    return [
        (f"Sharpe after costs {sharpe(r):.4f} (needs {BOOK4_MIN_SHARPE})", bool(sharpe(r) >= BOOK4_MIN_SHARPE)),
        (f"Total return at stress costs {stressed:+.1%} (needs > 0)", bool(stressed > 0)),
        (f"Both halves positive: {first:+.1%} then {second:+.1%}", bool(first > 0 and second > 0)),
    ]


def official_run(data: pd.DataFrame) -> tuple:
    """The one official test: its results, the stress test, and the three conditions."""
    official = run(data)
    stress = run(data, cost_bps=BOOK4_COST_BPS_STRESS, borrow=BOOK4_BORROW_STRESS)
    expected = pd.period_range(BOOK4_START, BOOK4_END, freq="M")
    if not official.index.equals(expected):
        raise SystemExit(f"The data must cover exactly {BOOK4_START} to {BOOK4_END}.")
    checks = verdict(official, stress)
    return official, stress, checks, all(ok for _, ok in checks)


def book1_monthly() -> pd.Series:
    """Book 1's monthly returns, to see whether Book 4 adds something different."""
    import backtest as book1
    prices = pd.read_csv(book1.PRICES_FILE, index_col=0, parse_dates=True)
    weights = book1.target_weights(prices[list(book1.UNIVERSE)])
    daily = book1.run_backtest(prices, weights, weights.dropna().index[0])["return"]
    monthly = (1 + daily).groupby(daily.index.to_period("M")).prod() - 1
    return monthly.iloc[1:-1]                    # the first and last months are incomplete


def main() -> None:
    data = load()
    official, stress, checks, passed = official_run(data)
    table = {"OFFICIAL": official, "Stress costs": stress,
             "Before costs": run(data, cost_bps=0, borrow=0)}
    for s in BOOK4_SCORES:                        # shown for learning, never selected
        table[f"({s} only)"] = run(data, scores=[s])
    table["(all, since 1963)"] = run(data, start=str(data.index[0]))

    r = official["return"]
    print(f"\nBook 4 backtest, {r.index[0]} to {r.index[-1]} ({len(r)} months)\n")
    print(pd.DataFrame({k: metrics(v) for k, v in table.items()}).to_string())

    print("\nWhere the return came from (sum of monthly returns, each score at 1/3 of the book):")
    print(official[BOOK4_SCORES + ["costs"]].sum().map("{:+.1%}".format).to_string())
    print("\nReturn by year (2006 starts in April, 2026 stops in October):")
    print(r.groupby(r.index.year).apply(total_return).map("{:+.1%}".format).to_string())
    print("\nFive worst months:")
    print(r.nsmallest(5).map("{:+.1%}".format).to_string())

    compare = official[BOOK4_SCORES].assign(BOOK4=r, market=data["market"], book1=book1_monthly())
    print("\nMonthly correlations (with Book 1: from March 2008 only):")
    print(compare.corr().round(2).to_string())

    print("\n=== Pass/fail bar, set before the backtest ===")
    for text, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {text}")
    print("  VERDICT:", "PASSES" if passed else "DOES NOT PASS")

    RESULTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(11, 5.5))
    for name in ("OFFICIAL", "Stress costs", "Before costs"):
        ax.plot(table[name].index.to_timestamp("M"), table[name]["equity"], label=name.capitalize())
    ax.axhline(1, color="grey", lw=0.8)
    ax.set_title("Book 4: long/short US stocks, growth of $1 (above cash)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "book4_equity_curve.png", dpi=150)
    official.to_csv(ROOT / "data" / "book4_monthly.csv")


if __name__ == "__main__":
    main()
