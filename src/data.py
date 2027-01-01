"""
Download daily ETF prices for the trend strategy and check them.

Run from the project folder:   python src/data.py
"""

import time
from pathlib import Path

import pandas as pd
import yfinance as yf

from config import CASH_TICKER, UNIVERSE

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PRICES_FILE = DATA_DIR / "prices.csv"


def yahoo_closes(tickers: list, auto_adjust: bool) -> pd.DataFrame:
    """Yahoo sometimes drops a ticker, so try again, and stop rather than save a hole."""
    for wait in (0, 5, 15):
        time.sleep(wait)
        closes = yf.download(tickers, start="2000-01-01", auto_adjust=auto_adjust, progress=False)["Close"]
        closes = closes.reindex(columns=tickers)
        missing = list(closes.columns[closes.isna().all()])
        if not missing:
            closes.index = pd.to_datetime(closes.index).tz_localize(None)
            return closes
    raise SystemExit(f"Yahoo sent nothing for {', '.join(missing)}. Try again in a few minutes.")


def download_prices() -> pd.DataFrame:
    """Adjusted closes, so dividends count. Raw prices would understate bond ETFs like TLT,
    which pay every month."""
    return yahoo_closes(list(UNIVERSE) + [CASH_TICKER], auto_adjust=True)


def quality_report(prices: pd.DataFrame) -> None:
    print("\n=== Data quality report ===")
    print(f"Date range: {prices.index[0].date()} to {prices.index[-1].date()}"
          f"  ({len(prices):,} trading days)\n")

    print(f"{'Ticker':<6} {'First date':<12} {'Missing':>8} {'Worst day':>10} {'Best day':>9}")
    returns = prices.pct_change()
    for t in prices.columns:
        col = prices[t]
        first = col.first_valid_index()
        # Only count gaps after the ETF existed.
        missing = col.loc[first:].isna().sum()
        r = returns[t].dropna()
        print(f"{t:<6} {str(first.date()):<12} {missing:>8} {r.min():>9.1%} {r.max():>9.1%}")

    # A 15% daily move in a diversified ETF is usually a bad print.
    big = returns[returns.abs() > 0.15].stack()
    if big.empty:
        print("\nNo suspicious daily moves (>15%).")
    else:
        print("\nDaily moves above 15%, check these are real:")
        for (date, t), r in big.items():
            print(f"  {date.date()}  {t}  {r:+.1%}")


def main() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    print(f"Downloading {len(UNIVERSE)} ETFs...")
    prices = download_prices()
    prices.to_csv(PRICES_FILE)
    print(f"Saved to {PRICES_FILE}")
    quality_report(prices)


if __name__ == "__main__":
    main()
