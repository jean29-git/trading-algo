"""
Does the hedging simulator match theory?

Simulates 50,000 months of SPY with a realized vol we choose, sells a 1-month straddle at
20 vol and hedges it once a day. The average P&L should be V(20%) - V(realized vol).
No rates, dividends or costs, so nothing else drives it. It also measures how much noise
hedging once a day leaves.

Run from the project folder:   python src/check_monte_carlo.py
"""

import numpy as np

from vol_engine import gbm_paths, short_straddle_pnl, straddle_price

S0 = K = 690.0
T, DAYS = 21 / 252, 21       # one trading month, hedged at each daily close
N_PATHS = 50_000
SOLD_AT = 0.20


def scenario(realized, hedge_vol=None, sold_at=SOLD_AT, seed=1):
    paths = gbm_paths(S0, realized, T, DAYS, N_PATHS, seed=seed)
    pnl = short_straddle_pnl(paths, K, T, sold_at, hedge_vol=hedge_vol)["pnl"]
    theory = straddle_price(S0, K, T, 0, 0, sold_at) - straddle_price(S0, K, T, 0, 0, realized)
    return pnl, theory


def main() -> None:
    premium = straddle_price(S0, K, T, 0, 0, SOLD_AT)
    print(f"Sell a 1-month ${K:.0f} straddle at {SOLD_AT:.0%} implied vol: premium ${premium:.2f} per share")
    print(f"{N_PATHS:,} simulated months per line, hedged once a day. Per share, before costs.\n")
    print(f"{'Market realizes':<34} {'Avg P&L':>8} {'Theory':>8} {'Std error':>10} {'Std dev':>8} {'Win %':>6}")

    lines = [
        ("20% (same as sold)", 0.20, None),
        ("15% (calmer than priced)", 0.15, None),
        ("25% (wilder than priced)", 0.25, None),
        ("15%, hedged with TRUE vol", 0.15, 0.15),
    ]
    for label, realized, hedge_vol in lines:
        pnl, theory = scenario(realized, hedge_vol)
        print(f"{label:<34} {pnl.mean():>+8.2f} {theory:>+8.2f} {pnl.std() / np.sqrt(len(pnl)):>10.3f} "
              f"{pnl.std():>8.2f} {(pnl > 0).mean():>6.0%}")

    # A 3-point gap is roughly the real size of the premium.
    pnl, theory = scenario(0.15, sold_at=0.18, seed=2)
    months_needed = (2 * pnl.std() / pnl.mean()) ** 2
    print(f"\nRealistic case: sold at 18%, realized 15% -> avg {pnl.mean():+.2f}, "
          f"std {pnl.std():.2f} per month (theory {theory:+.2f})")
    print(f"Months needed before that edge is 2 standard errors from zero: about {months_needed:.0f}")
    print("That's with constant vol and no crashes. Real months are noisier, so it takes more.")


if __name__ == "__main__":
    main()
