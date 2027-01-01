"""
Intraday mean reversion: the signal and the position sizes.

Filter: only buy an ETF whose last daily close is above its 200-day average.
Entry: a 15-minute bar closes more than 2 standard deviations below its 20-bar average.
Size: hitting the stop loses 0.5% of capital, capped at 25% per ETF.

Full rules: docs/intraday.md. Fills, stops and costs are in intraday_backtest.py.
"""

import pandas as pd

from config import (INTRADAY_ENTRY_SIGMA, INTRADAY_MA_BARS,
                    INTRADAY_MAX_POSITION, INTRADAY_REGIME_DAYS, INTRADAY_RISK_PER_TRADE,
                    INTRADAY_STOP_SIGMA, INTRADAY_UNIVERSE)

NY = "America/New_York"


def load_bars(path) -> dict:
    """15-min bars from intraday_data.py -> {'open': table, 'high': ..., 'low': ..., 'close': ...}.

    Each table has one row per 15-minute bar (start time, New York) and one
    column per ETF.
    """
    raw = pd.read_csv(path)
    # utc=True first because the file mixes -05:00 (winter) and -04:00 (summer) offsets.
    raw["timestamp"] = pd.to_datetime(raw["timestamp"], utc=True).dt.tz_convert(NY)
    tickers = list(INTRADAY_UNIVERSE)
    return {field: raw.pivot(index="timestamp", columns="symbol", values=field)[tickers]
            for field in ("open", "high", "low", "close")}


def trading_day(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The calendar date (New York) each bar belongs to."""
    return index.tz_localize(None).normalize()


def bar_clock(index: pd.DatetimeIndex) -> tuple:
    """For each bar: its number within the day (0 = 9:30 bar) and how many bars that day has.

    Full days have 26 bars, half days 14, so 'n' tells us when that day ends.
    """
    day = pd.Series(trading_day(index), index=index)
    pos = day.groupby(day).cumcount()
    n = day.groupby(day).transform("size")
    return pos, n


def regime_filter(close: pd.DataFrame) -> pd.DataFrame:
    """True on days when the ETF's PREVIOUS daily close was above its 200-day average.

    Uses yesterday's close only, so nothing from today leaks into today's decision.
    """
    day = trading_day(close.index)
    daily_close = close.groupby(day).last()              # last 15-min close = daily close
    above = daily_close > daily_close.rolling(INTRADAY_REGIME_DAYS).mean()
    allowed_today = above.shift(1, fill_value=False)
    return allowed_today.reindex(day).set_axis(close.index)


def indicators(bars: dict, use_regime: bool = True) -> dict:
    """Everything the backtest needs, bar by bar."""
    close = bars["close"]
    ma = close.rolling(INTRADAY_MA_BARS).mean()
    sd = close.rolling(INTRADAY_MA_BARS).std()
    z = (close - ma) / sd

    pos, n = bar_clock(close.index)
    # Timing: no signal from the opening bar (auction noise), and the last
    # signal is the 15:15 bar, filled at 15:30 (n - 3 = bar 23 on a full day).
    can_enter = (pos >= 1) & (pos <= n - 3)

    entry = (z < -INTRADAY_ENTRY_SIGMA) & can_enter.to_numpy()[:, None]  # same timing for every ETF
    if use_regime:
        entry = entry & regime_filter(close)

    stop_distance = INTRADAY_STOP_SIGMA * sd / close      # stop distance as a % of price
    size = (INTRADAY_RISK_PER_TRADE / stop_distance).clip(upper=INTRADAY_MAX_POSITION)

    return {"ma": ma, "sd": sd, "z": z, "entry": entry.astype(bool), "size": size,
            "pos": pos, "n": n}
