"""
Price bonds and a 2s10s trade off the Fed's yield curve.

Yields are in percent (4.85 = 4.85%). Zero yields are continuously compounded.
"""

import numpy as np

PARAMS = ["BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2"]


def zero_yield(params, years):
    """The Fed's formula (Nelson-Siegel-Svensson): 6 numbers -> zero yield at any maturity.

    params: one row of 6 numbers, or a table with one row per day.
    """
    p = np.asarray(params, dtype=float)
    b0, b1, b2, b3, t1, t2 = (p[..., i] for i in range(6))
    x1 = years / t1
    hump1 = (1 - np.exp(-x1)) / x1
    out = b0 + b1 * hump1 + b2 * (hump1 - np.exp(-x1))
    # Before 1980 the Fed uses a simpler curve: b3 is 0 and t2 is a filler value.
    t2_safe = np.where(t2 > 0, t2, 1.0)
    x2 = years / t2_safe
    hump2 = (1 - np.exp(-x2)) / x2 - np.exp(-x2)
    return out + np.where((t2 > 0) & (b3 != 0), b3 * hump2, 0.0)


def discount(params, years):
    """Price today of $1 paid in `years` years."""
    return np.exp(-zero_yield(params, years) / 100 * years)


def constant_maturity_pnl(params, funding, dates, years):
    """Daily P&L of a zero-coupon bond held at a constant maturity, in bp of its yield.

    Each day: buy the bond, borrow the money overnight, sell it the next day when it is
    slightly shorter. So carry and roll are included, not just the change in yield.
    """
    p = np.asarray(params, dtype=float)
    days = np.diff(dates.values).astype("timedelta64[D]").astype(float)
    bought = discount(p[:-1], years)
    sold = discount(p[1:], years - days / 365)
    borrow = np.asarray(funding, dtype=float)[:-1] / 100 * days / 360
    dollars_per_dollar = sold / bought - 1 - borrow
    return np.concatenate([[np.nan], dollars_per_dollar / (years * 1e-4)])


# --- Bonds with coupons ---

def par_yield(params, years):
    """Coupon (in %) that makes a semi-annual bond worth exactly 100 today."""
    times = np.arange(0.5, years + 0.25, 0.5)
    df = np.array([discount(params, t) for t in times])
    return 200 * (1 - df[-1]) / df.sum()


def bond_price(params, coupon, years, elapsed=0.0, shift=0.0):
    """Full price (with accrued interest) of a semi-annual bond first issued `elapsed` years ago.

    shift: move every zero yield by this many bp.
    """
    times = np.arange(0.5, years + 0.25, 0.5) - elapsed
    times = times[times > 1e-9]
    flows = np.full(len(times), coupon / 2)
    flows[-1] += 100
    yields = np.array([zero_yield(params, t) for t in times]) + shift / 100
    return float((flows * np.exp(-yields / 100 * times)).sum())


def bond_dv01(params, coupon, years, elapsed=0.0):
    """Dollars per $100 face for a 1bp fall in all yields."""
    return (bond_price(params, coupon, years, elapsed, -0.5)
            - bond_price(params, coupon, years, elapsed, 0.5))


def carry_and_roll(params, funding, years, horizon=0.25):
    """Gain in bp of a new par bond, financed overnight, if the curve doesn't move."""
    coupon = par_yield(params, years)
    assert horizon < 0.5, "ignores coupons received on the way"
    later = bond_price(params, coupon, years, elapsed=horizon)
    gain = later - 100 * (1 + funding / 100 * horizon * 365 / 360)
    return gain / bond_dv01(params, coupon, years, elapsed=horizon)


def flattener(params, funding, dv01=100.0, horizon=0.25):
    """Sell the 2-year, buy the 10-year, same DV01: size, carry and break-even."""
    legs = {}
    for years in (2, 10):
        coupon = par_yield(params, years)
        per_100 = bond_dv01(params, coupon, years)
        legs[years] = {"yield": coupon, "dv01_per_million": per_100 * 10_000,
                       "face": dv01 / per_100 * 100,
                       "carry_roll": carry_and_roll(params, funding, years, horizon)}
    carry = legs[10]["carry_roll"] - legs[2]["carry_roll"]
    spot = (legs[10]["yield"] - legs[2]["yield"]) * 100
    return {"legs": legs, "spot": spot, "carry_roll": carry, "breakeven": spot + carry}
