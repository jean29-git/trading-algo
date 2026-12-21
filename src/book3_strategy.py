"""
Book 3 (FX scorecard), stage 2: the signals.

Turns prices and yields into one score per currency per day, then decides which
currencies to be long and short. Rules: docs/book3_fx_scorecard.md.

Every row of every table here is labelled with the day of its PRICE. The backtest
trades on the NEXT day, so nothing here is ever used on the day it is computed.
"""

import numpy as np
import pandas as pd

from config import (BOOK3_CURRENCIES, BOOK3_FAIR_VALUE_DAYS, BOOK3_FAIR_VALUE_MIN_DAYS,
                    BOOK3_MOMENTUM_DAYS, BOOK3_PER_SIDE, BOOK3_VOL_DAYS, BOOK3_YIELD_LAG_DAYS)


def yield_gap(yields: pd.DataFrame) -> pd.DataFrame:
    """Foreign 2-year yield minus the US one, using the yield from 2 days earlier.

    Some central banks publish late. Lagging every yield means the backtest only
    uses numbers we would really have had on the day.
    """
    gap = yields[BOOK3_CURRENCIES].sub(yields["USD"], axis=0)
    return gap.shift(BOOK3_YIELD_LAG_DAYS)


def momentum(fx: pd.DataFrame) -> pd.DataFrame:
    """Spot return over the last 3 months. Up = the currency beat the dollar."""
    return fx / fx.shift(BOOK3_MOMENTUM_DAYS) - 1


def fair_value(fx: pd.DataFrame, gap: pd.DataFrame) -> pd.DataFrame:
    """How cheap each currency is compared with what yields imply.

    For each currency, over the last 250 days, fit the line
        log(price) = a + b x yield gap
    The score is minus today's distance from the line, in standard deviations:
    price BELOW the line = cheap = positive score.
    """
    # Only use days where both numbers exist.
    y = np.log(fx).where(gap.notna())
    x = gap.where(fx.notna())
    y_roll = y.rolling(BOOK3_FAIR_VALUE_DAYS, min_periods=BOOK3_FAIR_VALUE_MIN_DAYS)
    x_roll = x.rolling(BOOK3_FAIR_VALUE_DAYS, min_periods=BOOK3_FAIR_VALUE_MIN_DAYS)

    # Textbook one-variable regression: slope b = covariance / variance.
    mean_xy = (x * y).rolling(BOOK3_FAIR_VALUE_DAYS, min_periods=BOOK3_FAIR_VALUE_MIN_DAYS).mean()
    cov = mean_xy - x_roll.mean() * y_roll.mean()
    var_x, var_y = x_roll.var(ddof=0), y_roll.var(ddof=0)
    b = cov / var_x
    distance = (y - y_roll.mean()) - b * (x - x_roll.mean())   # today's gap to the line
    spread = np.sqrt((var_y - b * cov).clip(lower=0))          # typical size of that gap

    score = -distance / spread
    # b <= 0: higher yields went with a WEAKER currency. The model makes no economic
    # sense for that currency right now: 0 means "no opinion" (see scorecard()).
    return score.mask(b <= 0, 0.0)


def zscore(raw: pd.DataFrame) -> pd.DataFrame:
    """Compare currencies with each other each day: 0 = average, +1 = one standard
    deviation better than average. This puts the three scores on the same scale."""
    centred = raw.sub(raw.mean(axis=1), axis=0)
    spread = raw.std(axis=1, ddof=0)
    z = centred.div(spread, axis=0)
    return z.where(spread > 1e-12, centred * 0.0)   # all currencies equal: everyone gets 0


def scorecard(fx: pd.DataFrame, yields: pd.DataFrame) -> dict:
    """The three z-scores and their simple average ('total')."""
    gap = yield_gap(yields)
    raw = {"carry": gap, "momentum": momentum(fx), "fair value": fair_value(fx, gap)}
    # A currency needs all three scores and a volatility, or it isn't ranked that day.
    usable = volatility(fx).notna()
    for table in raw.values():
        usable &= table.notna()
    scores = {name: zscore(table.where(usable)) for name, table in raw.items()}
    # "No opinion" on fair value must really be neutral. So those currencies are left
    # out of the comparison, then given exactly 0 (the average) afterwards.
    has_opinion = raw["fair value"] != 0
    scores["fair value"] = (zscore(raw["fair value"].where(usable & has_opinion))
                            .mask(usable & ~has_opinion, 0.0))
    scores["total"] = sum(scores.values()) / len(raw)
    return scores


def volatility(fx: pd.DataFrame) -> pd.DataFrame:
    """Annualized volatility of daily returns over the last 60 days (for sizing)."""
    return fx.pct_change().rolling(BOOK3_VOL_DAYS).std() * np.sqrt(252)


def choose(score: pd.Series, longs: list, shorts: list) -> tuple:
    """Pick the 2 longs and 2 shorts, given today's scores and what we already hold.

    The holding rule: with five currencies, a long stays until it drops out of the
    top 3, and a short stays until it leaves the bottom 3. In other words, a position
    is only closed once it ranks among the best picks for the OPPOSITE side.
    """
    ranked = list(score.dropna().sort_values(ascending=False, kind="stable").index)
    n = BOOK3_PER_SIDE
    if len(ranked) < 2 * n:
        return [], []                               # not enough data: hold nothing
    best, worst = ranked[:n], ranked[-n:]
    longs = [c for c in longs if c in ranked and c not in worst]
    shorts = [c for c in shorts if c in ranked and c not in best]
    # Fill empty slots with the best (or worst) currencies not already held.
    longs += [c for c in ranked if c not in longs + shorts][:n - len(longs)]
    shorts += [c for c in ranked[::-1] if c not in longs + shorts][:n - len(shorts)]
    return longs, shorts
