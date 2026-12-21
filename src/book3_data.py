"""
Book 3 (FX scorecard), stage 1: market data from official sources.

Downloads three things, all free:
  1. FX prices: the European Central Bank's daily reference rates
  2. 2-year government yields: one official source per country
  3. Overnight interest rates: central bank policy rates (Bank for International
     Settlements), except the euro, where we use the actual overnight rate (ECB)

Then it runs quality checks. It computes NO signal and NO return: this stage
only answers "can we trust the numbers?"

Run from the project folder:   python src/book3_data.py
"""

import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from config import BOOK3_CURRENCIES, BOOK3_MAX_STALE_DAYS, BOOK3_START_DATE

ROOT = Path(__file__).resolve().parent.parent
FX_FILE = ROOT / "data" / "book3_fx.csv"
YIELDS_FILE = ROOT / "data" / "book3_yields.csv"
POLICY_FILE = ROOT / "data" / "book3_policy_rates.csv"
RBA_DIR = ROOT / "data" / "rba"   # Australian files, saved by hand (see australia_yield)

FIRST_DAY = "2004-01-01"   # earlier than the backtest: the signals need history to warm up
BOE = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/"


def fetch(url: str) -> bytes:
    """Download one file. Slow website: try 3 times. Then stop loudly: a silent gap is
    worse than a crash."""
    for attempt in range(3):
        try:
            reply = requests.get(url, timeout=45, headers={"User-Agent": "student-research-script/1.0"})
            reply.raise_for_status()
            return reply.content
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 2:
                raise


# --- 1. FX prices -----------------------------------------------------------

def dollars_per_unit(per_euro: pd.DataFrame) -> pd.DataFrame:
    """Turn 'units per 1 euro' into 'US dollars per 1 unit of the currency'.

    The ECB quotes everything against the euro. Example: if 1 euro = 1.10 dollars
    and 1 euro = 165 yen, then 1 yen = 1.10 / 165 = 0.00667 dollars.
    After this step, UP always means the foreign currency got stronger.
    """
    out = pd.DataFrame(index=per_euro.index)
    out["EUR"] = per_euro["USD"]
    for ccy in ("GBP", "JPY", "AUD", "CAD"):
        out[ccy] = per_euro["USD"] / per_euro[ccy]
    return out[BOOK3_CURRENCIES]


def download_fx() -> pd.DataFrame:
    url = ("https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY+AUD+CAD.EUR.SP00.A"
           f"?format=csvdata&startPeriod={FIRST_DAY}")
    raw = pd.read_csv(io.BytesIO(fetch(url)))
    per_euro = raw.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    per_euro.index = pd.to_datetime(per_euro.index)
    return dollars_per_unit(per_euro.dropna())   # the ECB leaves its holidays blank


# --- 2. Two-year yields, one function per country (each file has its own format) ---

def us_yield() -> pd.Series:
    parts = []
    for year in range(int(FIRST_DAY[:4]), pd.Timestamp.today().year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={year}&page&_format=csv")
        t = pd.read_csv(io.BytesIO(fetch(url)))
        parts.append(pd.Series(t["2 Yr"].values, index=pd.to_datetime(t["Date"], format="%m/%d/%Y")))
    return pd.concat(parts)


def euro_yield() -> pd.Series:
    url = ("https://data-api.ecb.europa.eu/service/data/YC/"
           "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata")
    t = pd.read_csv(io.BytesIO(fetch(url)))
    return pd.Series(t["OBS_VALUE"].values, index=pd.to_datetime(t["TIME_PERIOD"]))


def uk_yield() -> pd.Series:
    """Spreadsheets inside two zip files: the archive, plus the current month."""
    parts = []
    for name in ("glcnominalddata.zip", "latest-yield-curve-data.zip"):
        with zipfile.ZipFile(io.BytesIO(fetch(BOE + name))) as z:
            for member in z.namelist():
                old = any(s in member for s in ("1979", "1985", "1990", "1995"))
                if "Nominal" not in member or old:
                    continue
                book = pd.ExcelFile(io.BytesIO(z.read(member)))
                t = book.parse(book.sheet_names[-1], header=None)     # last sheet = spot curve
                maturities = pd.to_numeric(t.iloc[3], errors="coerce")
                col = maturities[maturities == 2.0].index[0]           # the 2-year column
                dates = pd.to_datetime(t[0], errors="coerce", format="%Y-%m-%d %H:%M:%S")
                parts.append(pd.Series(t[col].values, index=dates)[dates.notna().values])
    return pd.concat(parts)


def japan_yield() -> pd.Series:
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
    parts = []
    for name in ("historical/jgbcme_all.csv", "jgbcme.csv"):   # history, then current month
        t = pd.read_csv(io.BytesIO(fetch(base + name)), header=1, encoding="latin-1")
        dates = pd.to_datetime(t["Date"], format="%Y/%m/%d", errors="coerce")
        parts.append(pd.Series(t["2Y"].values, index=dates)[dates.notna().values])
    return pd.concat(parts)


def australia_yield() -> pd.Series:
    """The Reserve Bank of Australia refuses automated downloads, so we respect that and
    read two files saved by hand from its website into data/rba/:
      f02dhist.xls  rba.gov.au/statistics/tables/xls-hist/f02dhist.xls  (up to May 2013)
      f2-data.csv   rba.gov.au/statistics/tables/csv/f2-data.csv        (from Sept 2013)
    """
    def check(table):       # make sure column 1 really is the 2-year yield
        if "FCMYGBAG2D" not in table[1].astype(str).str.strip().values:
            raise SystemExit("Australian file: column 1 is not the 2-year yield. Layout changed?")

    old = pd.read_excel(RBA_DIR / "f02dhist.xls", sheet_name="Data", header=None)
    check(old)
    old_dates = pd.to_datetime(old[0], errors="coerce", format="%Y-%m-%d %H:%M:%S")
    history = pd.Series(old[1].values, index=old_dates)[old_dates.notna().values]
    if not (RBA_DIR / "f2-data.csv").exists():
        print("  WARNING: data/rba/f2-data.csv is missing, so AUD stops in 2013.")
        return history
    new = pd.read_csv(RBA_DIR / "f2-data.csv", header=None, names=range(6), encoding="latin-1")
    check(new)
    new_dates = pd.to_datetime(new[0], format="%d-%b-%Y", errors="coerce")
    return pd.concat([history, pd.Series(new[1].values, index=new_dates)[new_dates.notna().values]])


def canada_yield() -> pd.Series:
    url = ("https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/csv"
           f"?start_date={FIRST_DAY}")
    lines = fetch(url).decode("utf-8-sig").splitlines()
    start = lines.index('"OBSERVATIONS"') + 1    # skip the legal text at the top
    t = pd.read_csv(io.StringIO("\n".join(lines[start:])))
    return pd.Series(t.iloc[:, 1].values, index=pd.to_datetime(t["date"]))


def download_yields() -> pd.DataFrame:
    sources = {"USD": us_yield, "EUR": euro_yield, "GBP": uk_yield,
               "JPY": japan_yield, "AUD": australia_yield, "CAD": canada_yield}
    with ThreadPoolExecutor() as pool:           # six different websites, all at the same time
        jobs = {ccy: pool.submit(source) for ccy, source in sources.items()}
    columns = {}
    for ccy, job in jobs.items():
        s = pd.to_numeric(job.result(), errors="coerce").dropna()   # text and blanks become gaps
        s = s[~s.index.duplicated(keep="last")].sort_index()
        columns[ccy] = s.loc[FIRST_DAY:]
    return pd.DataFrame(columns)


# --- 3. Overnight rates (what a position really earns or pays each night) ----

def euro_overnight() -> pd.Series:
    """EONIA until Sept 2019, then its replacement, the euro short-term rate.

    Why not the policy rate? The BIS series for the euro is the rate the ECB charges
    banks, which never went below 0%. Actual overnight rates fell to about -0.5%.
    """
    base = "https://data-api.ecb.europa.eu/service/data/"
    parts = []
    for key in ("EON/D.EONIA_TO.RATE", "EST/B.EU000A2X2A25.WT"):
        t = pd.read_csv(io.BytesIO(fetch(base + key + "?format=csvdata")))
        parts.append(pd.Series(t["OBS_VALUE"].values, index=pd.to_datetime(t["TIME_PERIOD"])))
    eonia, estr = parts
    return pd.concat([eonia[eonia.index < estr.index[0]], estr]).dropna()


def download_policy_rates() -> pd.DataFrame:
    url = ("https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/"
           f"D.US+XM+GB+JP+AU+CA?startPeriod={FIRST_DAY}&format=csv")
    t = pd.read_csv(io.BytesIO(fetch(url)), usecols=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"])
    t = t.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE")
    t.index = pd.to_datetime(t.index)
    names = {"US": "USD", "XM": "EUR", "GB": "GBP", "JP": "JPY", "AU": "AUD", "CA": "CAD"}
    t = t.rename(columns=names)[list(names.values())]
    euro = euro_overnight().loc[FIRST_DAY:]
    t = t.reindex(t.index.union(euro.index))
    t["EUR"] = euro
    return t


# --- Lining everything up on one calendar -----------------------------------

def align_yields(yields: pd.DataFrame, fx_days: pd.DatetimeIndex) -> pd.DataFrame:
    """Yields on the FX calendar. A missing yield keeps its last value for 5 business
    days at most; after that it stays blank and the currency can't be traded."""
    workdays = pd.bdate_range(min(yields.index[0], fx_days[0]), max(yields.index[-1], fx_days[-1]))
    filled = yields.reindex(workdays).ffill(limit=BOOK3_MAX_STALE_DAYS)
    return filled.reindex(fx_days)


def align_policy(policy: pd.DataFrame, fx_days: pd.DatetimeIndex) -> pd.DataFrame:
    """A policy rate stays in force until the next decision, so carry it forward."""
    days = policy.index.union(fx_days)
    return policy.reindex(days).ffill().reindex(fx_days)


def load():
    """What the other Book 3 files use: FX, yields and policy rates on one calendar."""
    fx, yields, policy = (pd.read_csv(f, index_col=0, parse_dates=True)
                          for f in (FX_FILE, YIELDS_FILE, POLICY_FILE))
    aligned = align_yields(yields, fx.index)
    check_complete(fx, yields, aligned, policy)
    return fx, aligned, align_policy(policy, fx.index)


def check_complete(fx, yields, aligned, policy) -> None:
    """Refuse to run on incomplete data: a silent gap would quietly distort the results."""
    for label, table in (("2-year yield", yields), ("overnight rate", policy)):
        for ccy in table:
            last = table[ccy].last_valid_index()
            if last is None or (fx.index[-1] - last).days > 14:
                raise SystemExit(f"{ccy} {label} is out of date (last: {last}). Fix the data first.")
    if align_policy(policy, fx.index).loc[BOOK3_START_DATE:].isna().any().any():
        raise SystemExit("An overnight rate is blank after the backtest start. Fix the data first.")
    blank = aligned.loc[BOOK3_START_DATE:].isna()
    known = (blank.index >= "2013-05-20") & (blank.index <= "2013-09-10")
    blank.loc[known, "AUD"] = False              # the one long gap we know about and accept
    if (blank.sum() > 5).any():
        raise SystemExit(f"Unexpected gaps in the yields:\n{blank.sum()}")


# --- Quality report ---------------------------------------------------------

def quality_report(fx, raw_yields, raw_policy) -> None:
    print("\n=== Book 3 data quality report ===")
    print(f"FX: {len(fx):,} days, {fx.index[0].date()} to {fx.index[-1].date()}")
    print(f"\n{'FX':<5}{'Latest':>10}{'Worst day':>11}{'Best day':>10}{'Longest frozen':>16}")
    moves = fx.pct_change()
    for c in fx:
        frozen = (moves[c] == 0).astype(int)
        run = frozen.groupby((frozen == 0).cumsum()).sum().max()   # days in a row unchanged
        print(f"{c:<5}{fx[c].iloc[-1]:>10.5f}{moves[c].min():>11.1%}{moves[c].max():>10.1%}{run:>11} days")

    aligned = align_yields(raw_yields, fx.index)
    print(f"\n{'2-year':<8}{'First':<12}{'Last':<12}{'Min':>7}{'Max':>7}{'Max 1d move':>13}{'Blank days*':>13}")
    for c in raw_yields:
        s = raw_yields[c].dropna()
        blank = aligned.loc[BOOK3_START_DATE:, c].isna()
        print(f"{c:<8}{str(s.index[0].date()):<12}{str(s.index[-1].date()):<12}{s.min():>7.2f}"
              f"{s.max():>7.2f}{s.diff().abs().max():>13.2f}{blank.sum():>13}")
        if blank.any():
            days = blank[blank].index
            print(f"        blank between {days[0].date()} and {days[-1].date()}")
    print("  * after carrying values forward 5 business days, from April 2006")

    print(f"\n{'Overnight':<10}{'First':<12}{'Last':<12}{'Min':>7}{'Max':>7}   Longest gap")
    for c in raw_policy:
        s = raw_policy[c].dropna()
        gaps = s.index.to_series().diff().dt.days
        print(f"{c:<10}{str(s.index[0].date()):<12}{str(s.index[-1].date()):<12}{s.min():>7.2f}"
              f"{s.max():>7.2f}   {gaps.max():.0f} days, ending {gaps.idxmax().date()}")

    print("\nFX moves above 4% in a day, check these are real:")
    for (day, c), r in moves[moves.abs() > 0.04].stack().items():
        print(f"  {day.date()}  {c}  {r:+.1%}")


def main() -> None:
    print("Downloading (about a minute)...")
    with ThreadPoolExecutor() as pool:           # the three data sets, at the same time
        jobs = [pool.submit(f) for f in (download_fx, download_yields, download_policy_rates)]
        fx, yields, policy = [job.result() for job in jobs]
    FX_FILE.parent.mkdir(exist_ok=True)
    fx.to_csv(FX_FILE)
    yields.to_csv(YIELDS_FILE)
    policy.to_csv(POLICY_FILE)
    quality_report(fx, yields, policy)


if __name__ == "__main__":
    main()
