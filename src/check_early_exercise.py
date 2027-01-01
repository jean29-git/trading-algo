"""
How wrong is Black-Scholes for SPY options?

SPY options can be exercised any day. Black-Scholes assumes expiry only. This prices the
same straddle both ways, at entry and after SPY has moved.

Rates are at 5%, which makes early exercise of puts worth more, so this is the bad case.
Dividends are a continuous yield here. Real SPY pays quarterly, so calls just before an
ex-dividend date aren't covered.

Run from the project folder:   python src/check_early_exercise.py
"""

from option_pricing import binomial_tree, black_scholes

K = 690.0       # strike: SPY was ~$690 when the straddle was sold
R, Q = 0.05, 0.012
STEPS = 1000


def straddle(S, T, sigma, american):
    if american:
        return sum(binomial_tree(S, K, T, R, Q, sigma, kind, True, STEPS) for kind in ("call", "put"))
    return sum(black_scholes(S, K, T, R, Q, sigma, kind) for kind in ("call", "put"))


def main() -> None:
    print("Short at-the-money SPY straddle, strike $690: European (Black-Scholes) vs American (tree)\n")
    print(f"{'Situation':<34} {'Vol':>4} {'European':>9} {'American':>9} {'Gap $':>7} {'Gap %':>7}")
    cases = [
        ("Entry: 30 days left, SPY $690", 690, 30),
        ("Mid-month: 15 days, SPY $690", 690, 15),
        ("After a 5% drop: 15 days, $655", 655.5, 15),
        ("After a 10% drop: 15 days, $621", 621, 15),
        ("After a 10% rally: 15 days, $759", 759, 15),
        ("Near expiry: 3 days, $621 (deep put)", 621, 3),
    ]
    worst = 0.0
    for label, S, days in cases:
        for sigma in (0.12, 0.18, 0.35):
            eu, am = straddle(S, days / 365, sigma, False), straddle(S, days / 365, sigma, True)
            gap = am - eu
            worst = max(worst, gap / eu)
            print(f"{label:<34} {sigma:>4.0%} {eu:>9.2f} {am:>9.2f} {gap:>7.3f} {gap / eu:>7.2%}")
        print()
    print(f"Largest gap: {worst:.2%} of the straddle's value.")


if __name__ == "__main__":
    main()
