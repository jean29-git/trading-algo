"""
Short volatility: the straddle and its daily hedge.

Everything is per share of SPY. A real contract covers 100 shares.
short_straddle_pnl() takes many price paths at once (one row each), for the Monte Carlo check.
"""

import numpy as np
import pandas as pd

from option_pricing import binomial_tree, black_scholes, greeks


def monthly_expiries(trading_days: pd.DatetimeIndex, until) -> list:
    """Standard monthly expiries: third Friday of each month; if the exchange is
    closed that day (e.g. Good Friday), the trading day before."""
    out = []
    for month in pd.date_range(trading_days[0].replace(day=1), until, freq="MS"):
        third_friday = month + pd.offsets.WeekOfMonth(week=2, weekday=4)
        if third_friday > trading_days[-1]:
            out.append(third_friday)                       # future expiry: assume a normal Friday
        else:
            out.append(trading_days[trading_days <= third_friday][-1])
    return out


def american_straddle(S, K, T, r, q, sigma, steps=300):
    """Call + put, same strike, priced as American options."""
    return (binomial_tree(S, K, T, r, q, sigma, "call", True, steps)
            + binomial_tree(S, K, T, r, q, sigma, "put", True, steps))


def straddle_price(S, K, T, r, q, sigma):
    """Call + put, same strike, with Black-Scholes."""
    return black_scholes(S, K, T, r, q, sigma, "call") + black_scholes(S, K, T, r, q, sigma, "put")


def straddle_delta(S, K, T, r, q, sigma):
    """How many shares we hold to be delta-neutral."""
    return greeks(S, K, T, r, q, sigma, "call")["delta"] + greeks(S, K, T, r, q, sigma, "put")["delta"]


def short_straddle_pnl(paths, K, T, sell_vol, r=0.0, q=0.0, hedge_vol=None, hedge_cost_bps=0.0) -> dict:
    """P&L of selling a straddle at `sell_vol` and delta-hedging at every step.

    paths:     SPY prices, shape (n_paths, n_steps + 1): entry close ... expiry close.
    T:         years to expiry at entry; one step = T / n_steps.
    sell_vol:  the implied vol the straddle is sold at.
    hedge_vol: the vol used to compute deltas. Default: the implied vol we sold at
               With the true vol and continuous hedging, the P&L would be exactly
               V(sold vol) - V(true vol). Hedging once a day leaves noise of about
               sqrt(pi/4) · vol · vega / sqrt(number of hedges) (Derman & Kamal).
    """
    paths = np.atleast_2d(np.asarray(paths, dtype=float))
    n_steps = paths.shape[1] - 1
    dt = T / n_steps
    hedge_vol = sell_vol if hedge_vol is None else hedge_vol
    cost_rate = hedge_cost_bps / 10_000

    S = paths[:, 0]
    premium = straddle_price(S, K, T, r, q, sell_vol)
    shares = straddle_delta(S, K, T, r, q, hedge_vol)
    cash = premium - shares * S                       # premium in, shares bought with it
    hedge = np.zeros(len(S))                          # gains/losses on the shares (+ dividends)
    interest = np.zeros(len(S))
    costs = np.abs(shares) * S * cost_rate

    for t in range(1, n_steps + 1):
        S_prev, S = paths[:, t - 1], paths[:, t]
        hedge += shares * (S - S_prev) + shares * S_prev * q * dt   # price move + dividends on shares
        step_interest = cash * r * dt                               # cash balance earns/pays the rate
        interest += step_interest
        cash += step_interest
        if t < n_steps:                                             # re-hedge, except at expiry
            new_shares = straddle_delta(S, K, T - t * dt, r, q, hedge_vol)
            costs += np.abs(new_shares - shares) * S * cost_rate
            cash -= (new_shares - shares) * S
            shares = new_shares
    costs += np.abs(shares) * S * cost_rate          # sell the last shares at expiry
    payoff = np.abs(S - K)                           # what the straddle is worth at expiry

    return {"premium": premium, "payoff": payoff, "hedge": hedge, "interest": interest,
            "costs": costs, "pnl": premium - payoff + hedge + interest - costs}


def gbm_paths(S0, vol, T, n_steps, n_paths, drift=0.0, seed=0):
    """Simulated SPY prices (geometric Brownian motion) with a realized vol we choose."""
    rng = np.random.default_rng(seed)
    dt = T / n_steps
    z = rng.standard_normal((n_paths, n_steps))
    log_steps = (drift - 0.5 * vol ** 2) * dt + vol * np.sqrt(dt) * z
    return S0 * np.exp(np.concatenate([np.zeros((n_paths, 1)), np.cumsum(log_steps, axis=1)], axis=1))
