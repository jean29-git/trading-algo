# FX: carry, momentum, value

Rules set 2026-12-20, before the backtest. Run once on 2026-12-22, then dropped.

**Idea:** rank EUR, GBP, JPY, AUD and CAD against the dollar. Buy the best two, short the worst
two.

## Rules

| | |
|---|---|
| Carry | Foreign 2-year yield minus US 2-year yield |
| Momentum | 63-day spot return |
| Fair value | How far the price is below what yields imply (below) |
| Score | Average of the three z-scores |
| Hold | Longs stay while in the top 3, shorts while in the bottom 3 |
| Size | 50% long, 50% short, by 1 / 60-day vol, no leverage, no stop |
| Resize | When a side changes, or a position is 5% of the book off target |
| Timing | Trade at the ECB fix, using prices to the day before and yields to 3 days before |
| Costs | 2bp per trade + 0.5% a year financing. Stress test: 4bp + 1% |

**Fair value** comes from a 250-day regression (at least 200 valid days) for each currency:

    log(price) = a + b x (foreign 2-year yield - US 2-year yield) + gap
    score = -gap / standard deviation of the gaps

If `b` is zero or negative the model makes no sense, and the currency gets a neutral 0.

**Minimum to pass, all three:** Sharpe of 0.5 after costs, profitable in the stress test, and
profitable in both halves (split at August 2016).

## Data

FX from the ECB. 2-year yields from the US Treasury, ECB, Bank of England, Japan's Ministry of
Finance, Reserve Bank of Australia (saved by hand) and Bank of Canada. Overnight rates from the
BIS.

The Reserve Bank of Australia blocks automated downloads, so save these two into `data/rba/` by hand:
[f02dhist.xls](https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls) and
[f2-data.csv](https://www.rba.gov.au/statistics/tables/csv/f2-data.csv). Then run `src/fx_data.py` and
`src/fx_backtest.py`.

Settled before the run:

- The BIS euro rate never goes below 0%, but real overnight rates did, so I use EONIA, then €STR.
- Australian yields are missing from May to September 2013. AUD sits out until June 2014, when
  the regression has enough data again.
- Missing yields carry forward 5 days at most, then the position is closed. With four
  currencies, a position closes when it ranks in the opposite two. Below four, hold nothing.
- Japan's policy rate is blank from 2013 to 2016 and carried forward.

## Result: fail

April 2006 to December 2026.

| | Official | Stress | Before costs |
|---|---|---|---|
| Return / yr | -0.5% | -1.3% | +0.3% |
| Vol | 3.9% | 3.9% | 3.9% |
| Sharpe | -0.10 | -0.30 | 0.09 |
| Max drawdown | -21.4% | -28.4% | -16.8% |

![FX](../results/fx.png)

It failed all three tests: Sharpe -0.10, -23.2% in total under stress, and -2.4% then -7.3% in
the two halves. The margin of error on the Sharpe is about 0.22.

| On $100k | Spot | Interest | Trading | Financing | Total |
|---|---|---|---|---|---|
| | -7,943 | +14,155 | -5,573 | -10,226 | -9,588 |

- Spot losses took back more than half the carry, and costs took the rest.
- 2008 was the worst year (-11.2%). It was short yen into the crisis and lost 6.4% in October.
- No score worked alone: carry 0.00, momentum -0.14, fair value -0.48 Sharpe.
- GBP (-12,250) and CAD (-7,998) lost the most.
- Weekly correlation with the trend strategy: 0.13.
