# trading-algo

Strategies I'm testing in Python. Paper trading only.

| Strategy | Backtest | Return / yr | Sharpe | Status |
|---|---|---|---|---|
| 1. Trend following, 8 ETFs | 2008-2026 | 3.4% | 0.47 | Paper trading starts Dec 22, 2026 |
| 2a. Intraday mean reversion, 10 ETFs | 2016-2026 | -13.7% | -2.82 | Dropped |
| 2b. Short SPY volatility | 2006-2026 | -0.7% | -0.23 | Dropped |
| 3. FX carry, momentum, value | 2006-2026 | -0.5% | -0.10 | Dropped |
| 4. Long/short US stocks | | | | [Rules set](docs/book4_stock_scores.md), not run yet |

After costs, Sharpe above T-bills. For 2 to 4, I set the rules and a 0.5 Sharpe minimum
before running anything.

## 1. Trend following

Hold an ETF if it's up over 12 months, otherwise T-bills. Sized by 1 / 60-day vol, rebalanced
on Fridays, 5bp costs, no leverage. SPY, EFA, EEM, TLT, IEF, GLD, DBC, UUP.

| 2008-2026 | Trend | 60/40 | Same ETFs, always held |
|---|---|---|---|
| Return / yr | 3.4% | 8.5% | 4.7% |
| Vol | 4.5% | 11.3% | 5.7% |
| Sharpe | 0.47 | 0.66 | 0.60 |
| Max drawdown | -7.7% | -31.4% | -12.5% |

![Trend following](results/equity_curve.png)

It loses less in a crash, but it costs you return.

I stress-tested it eleven ways. The result doesn't depend on one ETF, one weekday or one setting.
But holding the same ETFs at a constant 65%, with no timing, gives about the same return and a better
Sharpe (0.60). What the timing adds is long crashes: +3.1% in 2008-09 and +1.4% in 2022.
[More](docs/trend_robustness.md)

## What didn't work

**2a. Intraday mean reversion.** Bought sharp dips, sold the bounce. There was no edge, and
trading five times a day cost 12% a year. [More](docs/book2_design.md)

**2b. Short volatility.** Sold straddles at 14.8 vol, realized 11.7. The spikes and the spreads
cost more than that. My VIX exit didn't help: by the time it triggers, vol has already jumped. [More](docs/book2_attempt2_vol_premium.md)

**3. FX.** Long two currencies, short two, against the dollar. Earned the carry, then lost more
than half of it on spot and the rest on costs. Worst month was October 2008, short yen.
[More](docs/book3_fx_scorecard.md)

## Run

```bash
pip install -r requirements.txt
python src/data.py && python src/backtest.py   # trend following
python src/robustness.py                       # its stress tests, about a minute
python tests/test_backtest.py                  # its tests
python src/rebalance.py                        # this week's orders, prints only
```
