"""
Book 4, step 1: the data.

Downloads Ken French's free academic portfolios. Each one is a big basket of large US
stocks, sorted by one score. For each score we need two baskets:
  - long:  the 30% of stocks with the best score
  - short: the 30% with the worst score

Why these files? They are built from CRSP, which keeps companies that went bust. If we
used today's list of big companies instead, we would only be testing on survivors.

Run from the project folder:   python src/book4_data.py
(It prints checks on the data. It does NOT show how the strategy did.)
"""

import io
import re
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
BOOK4_FILE = ROOT / "data" / "book4_portfolios.csv"
SITE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"

# score: (file, column we buy, column we short)
PORTFOLIOS = {
    "value": ("6_Portfolios_2x3", "BIG HiBM", "BIG LoBM"),
    "momentum": ("6_Portfolios_ME_Prior_12_2", "BIG HiPRIOR", "BIG LoPRIOR"),
    "profitability": ("6_Portfolios_ME_OP_2x3", "BIG HiOP", "BIG LoOP"),
}
FACTORS_FILE = "F-F_Research_Data_Factors"     # the stock market, T-bills, and HML (a check)
MONTHLY = "Average Value Weighted Returns -- Monthly"


def fetch(name: str) -> str:
    """Download one zipped file and return the text inside."""
    reply = requests.get(f"{SITE}{name}_CSV.zip", timeout=45,
                         headers={"User-Agent": "student-research-script/1.0"})
    reply.raise_for_status()
    archive = zipfile.ZipFile(io.BytesIO(reply.content))
    return archive.read(archive.namelist()[0]).decode("latin-1")


def read_table(text: str, title: str = "") -> pd.DataFrame:
    """Read ONE table out of a file that contains several.

    Each file stacks many tables (monthly, yearly, number of firms...). We find the title,
    take the column names from the next line that starts with a comma, then read rows for as
    long as they start with a month like 200604. The first other line ends the table.
    """
    lines = text.splitlines()
    start = 0
    if title:
        start = next((i for i, line in enumerate(lines) if line.strip() == title), None)
        if start is None:
            raise SystemExit(f"Table '{title}' not found. Has the file layout changed?")
    header = next(i for i in range(start, len(lines)) if lines[i].startswith(","))
    names = [name.strip() for name in lines[header].split(",")[1:]]
    rows = {}
    for line in lines[header + 1:]:
        cells = [cell.strip() for cell in line.split(",")]
        if not re.fullmatch(r"\d{6}", cells[0]):
            break
        rows[cells[0]] = [float(x) for x in cells[1:]]
    table = pd.DataFrame.from_dict(rows, orient="index", columns=names)
    table.index = pd.PeriodIndex([f"{m[:4]}-{m[4:]}" for m in table.index], freq="M", name="month")
    # The files use -99.99 and -999 for "missing", and percent: 1.50 means 1.5%.
    return table.mask(table <= -99.0) / 100


def build(tables: dict, factors: pd.DataFrame) -> pd.DataFrame:
    """One tidy table: for each score, the return of what we buy and of what we short."""
    out = {}
    for score, (file, buy, short) in PORTFOLIOS.items():
        out[f"{score} long"] = tables[file][buy]
        out[f"{score} short"] = tables[file][short]
    out["market"] = factors["Mkt-RF"]          # US stock market, above T-bills
    return pd.DataFrame(out).dropna(how="any")


def check_value_factor(value_table: pd.DataFrame, factors: pd.DataFrame) -> float:
    """French also publishes a value factor, HML. Rebuild it from our file and return the
    largest difference. If we had the wrong columns or units, it would not match."""
    t = value_table
    ours = (t["SMALL HiBM"] + t["BIG HiBM"]) / 2 - (t["SMALL LoBM"] + t["BIG LoBM"]) / 2
    return (ours - factors["HML"]).dropna().abs().max()


def check_complete(data: pd.DataFrame) -> None:
    """Refuse to run on data with holes: missing months would quietly distort the results."""
    expected = pd.period_range(data.index[0], data.index[-1], freq="M")
    if not data.index.equals(expected):
        raise SystemExit(f"Missing months: {list(expected.difference(data.index))[:5]}")
    if data.isna().any().any():
        raise SystemExit("Some returns are blank. Fix the data first.")


def load() -> pd.DataFrame:
    """What the backtest uses."""
    data = pd.read_csv(BOOK4_FILE, index_col=0)
    data.index = pd.PeriodIndex(data.index, freq="M")
    check_complete(data)
    return data


def main() -> None:
    print("Downloading...")
    tables = {file: read_table(fetch(file), MONTHLY) for file, _, _ in PORTFOLIOS.values()}
    factors = read_table(fetch(FACTORS_FILE))
    data = build(tables, factors)
    check_complete(data)
    BOOK4_FILE.parent.mkdir(exist_ok=True)
    data.to_csv(BOOK4_FILE)

    print("\n=== Book 4 data quality report ===")
    print(f"Months: {len(data)}, {data.index[0]} to {data.index[-1]}, none missing")
    gap = check_value_factor(tables[PORTFOLIOS["value"][0]], factors)
    if gap > 0.0002:
        raise SystemExit(f"Our value factor doesn't match the published one (gap {gap:.2%}).")
    print(f"Our rebuilt value factor vs the published one: largest gap {gap:.4%} in a month")
    # Every basket is a pile of large US stocks, so it must move with the stock market.
    # This catches a wrong column or table without showing which side did better.
    legs = data.drop(columns="market")
    print("\nCorrelation with the stock market (each should be high):")
    print(legs.corrwith(data["market"]).round(2).to_string())
    print(f"\nLargest one-month move of any basket: {legs.abs().max().max():.0%} (sanity check)")


if __name__ == "__main__":
    main()
