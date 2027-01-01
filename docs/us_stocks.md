# Long/short US stocks

Rules set 2026-12-22, before looking at any returns. Run once the same day, then dropped.

**Idea:** buy large US stocks that are cheap, rising or very profitable, and short the opposite.
The return should come from the gap between the two, not from the market.

## Rules

| | |
|---|---|
| Stocks | US stocks above the NYSE median size |
| Value | Book value / market value |
| Momentum | 12-month return, skipping the latest month |
| Profitability | Operating profit / book value |
| Positions | For each score, long the top 30% and short the bottom 30% |
| Size | One third of the capital per score. 50% long, 50% short, reset monthly |
| Refresh | Momentum monthly, the other two every June |
| Risk | No leverage, no stop |

    spread = return of the top 30% - return of the bottom 30%
    book return = 50% x average of the three spreads - costs

**Minimum to pass, all three:** Sharpe of 0.5 after costs, profitable in the stress test, and
profitable in both halves (Apr 2006 - Jul 2016, Aug 2016 - Oct 2026).

If it fails, I drop it. No tweaks, no second run.

## Data

Ken French's data library, October 2026 version, monthly value-weighted returns. It's built from
CRSP, so companies that went bust are included.

| Score | File | Long | Short |
|---|---|---|---|
| Value | `6_Portfolios_2x3` | BIG HiBM | BIG LoBM |
| Momentum | `6_Portfolios_ME_Prior_12_2` | BIG HiPRIOR | BIG LoPRIOR |
| Profitability | `6_Portfolios_ME_OP_2x3` | BIG HiOP | BIG LoOP |

## Costs

| | Official | Stress |
|---|---|---|
| Per dollar traded | 10bp | 20bp |
| Borrow fee on shorts | 0.5% / yr | 1.0% / yr |
| Replaced each month, momentum | 40% of each side | same |
| Replaced each month, value and profitability | 5% of each side | same |
| Total | 0.65% / yr | 1.3% / yr |

The data doesn't show turnover, so those numbers are my estimates.

## Limits

- **Period.** April 2006 to October 2026. The data starts in 1963, but the early years are known
  to look good. I'll show the full history without counting it.
- **Not blind.** These signals are well known, including the 2009 momentum crash and value's bad
  late 2010s.
- **Luck.** The margin of error on the Sharpe is about 0.22, and this is my fourth attempt. With
  no real edge, there's still about a 5% chance that one of the four reaches 0.5.
- **Interest.** Results are above cash and assume the account earns the T-bill rate. If the
  broker pays nothing, the real return is lower.
- **Uneven sides.** The 30% cutoffs use all NYSE stocks. In October 2026, value was long 118
  companies and short 427.
- **Monthly reset.** Its cost isn't charged separately (about 0.05% a year).

## Result: fail

April 2006 to October 2026.

| | Official | Stress | Before costs |
|---|---|---|---|
| Return / yr | -0.3% | -0.9% | +0.4% |
| Vol | 3.1% | 3.1% | 3.1% |
| Sharpe | -0.08 | -0.29 | 0.13 |
| Max drawdown | -18.5% | -25.5% | -11.6% |

![US stocks](../results/us_stocks.png)

It failed all three tests: Sharpe -0.08, -17.7% in total under stress, and -1.9% then -4.0% in
the two halves.

- The edge was smaller than the costs: 0.4% a year before, and costs are about 0.65%.
- Profitability was the only score that made money alone (Sharpe 0.26). Value (-0.14) and
  momentum (-0.11) didn't.
- Best years were 2008 and 2022 (+8.5% each). Both reversed the next year: -9.7% and -8.4%.
- Worst month was April 2009 (-4.5%), during the momentum crash.
- Since 1963 the Sharpe is 0.27, so it misses the minimum there too.

I'm not keeping profitability on its own. Picking it after seeing the result would prove nothing.
