"""
Download the rates data. All free and official:
  - the Fed's Treasury curve, every day since 1961, stored as 6 numbers a day (see curve.py)
  - fed funds: the overnight rate, and the Fed's target
  - the latest 2-year and 10-year yields

Run from the project folder:   python src/rates_data.py
"""

import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from curve import PARAMS

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CURVE_FILE = DATA_DIR / "rates_curve.csv"
FUNDS_FILE = DATA_DIR / "rates_funds.csv"
LATEST_FILE = DATA_DIR / "rates_latest.csv"

CURVE_URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def fetch(url):
    for attempt in range(3):
        try:
            reply = requests.get(url, timeout=40)
            reply.raise_for_status()
            return reply.content.decode("utf-8")
        except requests.RequestException:
            if attempt == 2:
                raise


def fred(name):
    table = pd.read_csv(io.StringIO(fetch(FRED_URL + name)), index_col=0, parse_dates=True, na_values=".")
    return table.iloc[:, 0].rename(name)


def download():
    with ThreadPoolExecutor() as pool:
        text = pool.submit(fetch, CURVE_URL)
        series = list(pool.map(fred, ["DFF", "DFEDTAR", "DFEDTARU", "DFEDTARL", "DGS2", "DGS10"]))
        text = text.result()
    skip = next(i for i, line in enumerate(text.splitlines()) if line.startswith("Date,"))
    curve = pd.read_csv(io.StringIO(text), skiprows=skip, index_col=0, parse_dates=True)
    curve = curve[PARAMS + ["SVENY02", "SVENY10", "SVENPY10"]].dropna(subset=PARAMS)

    effective, old_target, upper, lower, two, ten = series
    target = pd.concat([old_target, (upper + lower) / 2]).rename("target")  # middle of the range
    funds = pd.concat([effective.rename("effective"), target], axis=1)
    return curve, funds, pd.concat([two, ten], axis=1).dropna()


def main():
    DATA_DIR.mkdir(exist_ok=True)
    curve, funds, latest = download()
    curve.to_csv(CURVE_FILE)
    funds.to_csv(FUNDS_FILE)
    latest.to_csv(LATEST_FILE)
    print(f"Curve: {curve.index[0].date()} to {curve.index[-1].date()}, {len(curve):,} days")
    print(f"Fed funds: {funds.index[0].date()} to {funds.index[-1].date()}")
    gaps = curve.index.to_series().diff().dt.days
    print(f"Longest gap between two days: {gaps.max():.0f} days, ending {gaps.idxmax().date()}")


if __name__ == "__main__":
    main()
