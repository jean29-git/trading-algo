"""
Trend following: the backtest.

Every day the portfolio moves with what it holds. Every Friday at the close it trades to
the new weights and pays COST_BPS on every dollar traded. Friday's weights only use prices
up to that close, and only earn returns from the next trading day.

Run from the project folder:   python src/backtest.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import CASH_TICKER, COST_BPS, REBALANCE_DAY, UNIVERSE
from strategy import inverse_vol_weights, target_weights

ROOT = Path(__file__).resolve().parent.parent
PRICES_FILE = ROOT / "data" / "prices.csv"
RESULTS_DIR = ROOT / "results"


def run_backtest(prices: pd.DataFrame, weights: pd.DataFrame, start,
                 cost_bps: float = COST_BPS, trade_day: int = REBALANCE_DAY) -> pd.DataFrame:
    """Hold `weights`, rebalanced weekly, and return daily results."""
    prices = prices.loc[start:]
    columns = prices.columns
    # numpy instead of pandas: same maths, about 50x faster.
    returns = prices.pct_change().fillna(0).to_numpy()
    targets = weights.loc[start:].reindex(columns=columns).fillna(0).to_numpy()
    risky_columns = columns != CASH_TICKER
    cost_rate = cost_bps / 10_000

    holdings = np.zeros(len(columns))
    rows = []
    for i, date in enumerate(prices.index):
        day_return = float((holdings * returns[i]).sum())
        # Winners grow as a share of the portfolio, losers shrink.
        holdings = holdings * (1 + returns[i]) / (1 + day_return)

        traded = 0.0
        if date.weekday() == trade_day:
            traded = float(np.abs(targets[i] - holdings).sum())
            holdings = targets[i].copy()
        cost = traded * cost_rate

        rows.append({"date": date, "return": day_return - cost,
                     "turnover": traded, "cost": cost,
                     "risky": float(holdings[risky_columns].sum())})

    result = pd.DataFrame(rows).set_index("date")
    result["equity"] = (1 + result["return"]).cumprod()
    return result


def sharpe(returns: pd.Series, cash: pd.Series = None) -> float:
    """Yearly return over yearly volatility, both measured above T-bills if `cash` is given."""
    excess = returns if cash is None else returns - cash.reindex(returns.index).fillna(0)
    return float(excess.mean() / excess.std() * np.sqrt(252))


def metrics(result: pd.DataFrame, cash: pd.Series = None) -> dict:
    """The headline numbers. `cash` is the daily T-bill return."""
    r = result["return"]
    years = len(r) / 252
    cagr = result["equity"].iloc[-1] ** (1 / years) - 1
    vol = r.std() * np.sqrt(252)
    drawdown = result["equity"] / result["equity"].cummax() - 1
    weekly = (1 + r).resample("W-FRI").prod() - 1
    return {
        "Annual return": f"{cagr:.1%}",
        "Volatility": f"{vol:.1%}",
        "Sharpe": f"{sharpe(r, cash):.2f}",
        "Max drawdown": f"{drawdown.min():.1%}",
        "Hit rate (weeks)": f"{(weekly > 0).mean():.0%}",
        "Turnover / year": f"{result['turnover'].sum() / years:.1f}x",
        "Costs / year": f"{result['cost'].sum() / years:.2%}",
        "Avg in risky assets": f"{result['risky'].mean():.0%}",
    }


def chart(results: dict) -> None:
    colors = {"Trend following": "#2a78d6", "60/40": "#7a7974", "Same ETFs, always held": "#eb6834"}
    fig, ax = plt.subplots(figsize=(10, 5))
    for a, b, label in (("2008-09-01", "2009-03-09", "2008-09"), ("2022-01-03", "2022-10-12", "2022")):
        ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color="#f0efec", lw=0)
        ax.text(pd.Timestamp(a), 5.3, label, fontsize=10, color="#555555", va="top")
    for name, result in results.items():
        equity = result["equity"]
        ax.plot(equity.index, equity, color=colors[name], lw=1.8, label=name)
        ax.annotate(f"${equity.iloc[-1]:.2f}", (equity.index[-1], equity.iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=10, color="#333333")
    ax.set_yscale("log")
    ax.set_ylim(0.65, 5.5)
    ax.set_yticks([0.75, 1, 1.5, 2, 3, 4], ["$0.75", "$1", "$1.50", "$2", "$3", "$4"])
    ax.minorticks_off()
    ax.set_xlim(results["60/40"].index[0], results["60/40"].index[-1])
    ax.set_title("Growth of $1 after costs (log scale)", loc="left", fontsize=13, fontweight="bold")
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.11, 1.0))
    ax.grid(axis="y", color="#ececec")
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    path = RESULTS_DIR / "trend_following.png"
    fig.savefig(path, dpi=160)
    print(f"\nChart saved to {path}")


def main() -> None:
    all_prices = pd.read_csv(PRICES_FILE, index_col=0, parse_dates=True)
    if CASH_TICKER not in all_prices:
        raise SystemExit(f"{CASH_TICKER} missing: re-run  python src/data.py  first.")
    prices = all_prices[list(UNIVERSE)]
    trade_prices = all_prices[list(UNIVERSE) + [CASH_TICKER]]

    strategy_w = target_weights(prices)
    # Start once every ETF has a signal and a volatility.
    start = strategy_w.dropna().index[0]

    sixty_forty = pd.DataFrame(0.0, index=prices.index, columns=prices.columns)
    sixty_forty["SPY"], sixty_forty["IEF"] = 0.6, 0.4
    # The same ETFs, always held: the difference is what the trend filter adds.
    always_in = inverse_vol_weights(prices)

    results = {
        "Trend following": run_backtest(trade_prices, strategy_w, start),
        "60/40": run_backtest(prices, sixty_forty, start),
        "Same ETFs, always held": run_backtest(prices, always_in, start),
    }

    end = prices.index[-1]
    print(f"\nBacktest {start.date()} to {end.date()}, costs {COST_BPS}bp per trade\n")
    cash = trade_prices[CASH_TICKER].pct_change()
    table = pd.DataFrame({name: metrics(res, cash) for name, res in results.items()})
    print(table.to_string())
    print("\nSharpe is above T-bills (BIL).")

    RESULTS_DIR.mkdir(exist_ok=True)
    chart(results)


if __name__ == "__main__":
    main()
