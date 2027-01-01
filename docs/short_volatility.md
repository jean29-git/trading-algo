# Short SPY volatility

Rules set 2026-11-23, before the backtest. Dropped the same day.

**Idea:** options usually price in more volatility than actually happens, because investors pay
for crash protection (Carr & Wu, 2009). Sell it and hedge the direction. The risk is a crash.

    daily P&L ≈ ½ · Γ · S² · (σ²_implied - σ²_realized) · dt

## Rules

| | |
|---|---|
| Position | Short 1-month at-the-money SPY straddle, held to the monthly expiry |
| Entry | Close of the first trading day after each expiry, nearest $1 strike |
| Hedge | Delta-neutral with SPY shares, daily at the close |
| Exit | If VIX ≥ VIX3M at the close, buy it back and wait for the next month |
| Size | A crash (SPY -20%, vol x3) loses at most 15%. Notional never above 100% |
| Costs | $0.09 per share per option, stress test at $0.18, 1bp on the hedge |
| Cash | No interest credited |

**Minimum to pass:** Sharpe of 0.5 after costs, profitable in the stress test, and no day worse
than -15%.

## Pricing

Free SPY option prices only go back to 2024, so the backtest uses model prices. I checked them
before running it:

- **Vol level.** Over 679 days of real prices, the VIX was always above at-the-money vol. I use
  VIX x 0.837. The original rule was VIX minus a fixed number, but that overstated the premium
  by 2.3 points when the VIX was above 25. This assumes the 2024-2026 ratio also held earlier.
- **Spreads.** The median half-spread was $0.09, not the $0.05 I first assumed. That's one
  snapshot, on a stressed day.
- **American options.** Black-Scholes is up to 2.9% too low after a selloff, so every trade is
  priced with a binomial tree.
- **Hedging.** 50,000 simulated months match theory (+$7.97 vs +$7.94 when selling 20 vol and
  realizing 15). Hedging once a day leaves noise as big as the monthly edge.

## Result: fail

Jul 2006 to Nov 2026, 221 months traded, 23 skipped by the VIX rule.

| | Official | Stress | No VIX exit | SPY |
|---|---|---|---|---|
| Return / yr | -0.7% | -2.0% | -0.6% | +10.8% |
| Vol | 2.9% | 3.0% | 3.9% | 19.4% |
| Sharpe | -0.23 | -0.65 | -0.14 | 0.63 |
| Max drawdown | -19.9% | -37.7% | -20.9% | -55.2% |
| Worst day | -2.6% | -2.6% | -3.3% | -10.9% |

SPY's Sharpe is the plain one, without subtracting T-bills.

![Short volatility](../results/short_volatility.png)

| Before costs | Months | P&L each, on $100k |
|---|---|---|
| Held to expiry | 154 | +$363 |
| Closed by the VIX rule | 67 | -$597 |

- Sold at 14.8 vol, realized 11.7. Much of the premium is in out-of-the-money puts, which I
  wasn't selling.
- The VIX rule triggers after vol has jumped, so it locks in the loss. Without it, the spikes
  hit in full and the result is about the same.
- It made about 0.8% a year before costs and paid about 1.6%.

I didn't test selling out-of-the-money puts. Free prices cover only 34 months, too few when one
month's noise is as big as the edge.
