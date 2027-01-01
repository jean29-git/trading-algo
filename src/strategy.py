"""
Trend following: the signal and the position sizes.

Trend: hold an ETF if it's up over 12 months, otherwise hold T-bills.
Size: weights go by 1 / volatility. With equal dollars, stocks and commodities would
drown out IEF. This gives each ETF about the same risk.

Long only, no leverage.
"""

import numpy as np
import pandas as pd

from config import CASH_TICKER, LOOKBACK_DAYS, VOL_DAYS


def trend_signal(prices: pd.DataFrame) -> pd.DataFrame:
    """1 if the ETF is up over 12 months, else 0. Blank until there are 12 months of history."""
    past_return = prices / prices.shift(LOOKBACK_DAYS) - 1
    signal = (past_return > 0).astype(float)
    return signal.where(past_return.notna())


def volatility(prices: pd.DataFrame) -> pd.DataFrame:
    """Annualised volatility from the last VOL_DAYS daily returns."""
    daily = prices.pct_change()
    return daily.rolling(VOL_DAYS).std() * np.sqrt(252)


def inverse_vol_weights(prices: pd.DataFrame) -> pd.DataFrame:
    """Every ETF, sized by 1 / volatility, adding up to 100%."""
    inv = 1 / volatility(prices)
    return inv.div(inv.sum(axis=1), axis=0)


def target_weights(prices: pd.DataFrame) -> pd.DataFrame:
    """The same weights, but only for ETFs in an uptrend.

    The others are not scaled back up to 100%. Their share goes to T-bills, so if most
    markets are falling the portfolio is mostly in T-bills.
    """
    risky = inverse_vol_weights(prices) * trend_signal(prices)
    weights = risky.copy()
    weights[CASH_TICKER] = 1 - risky.sum(axis=1, min_count=1)
    return weights
