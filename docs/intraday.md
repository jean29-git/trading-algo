# Intraday mean reversion

Rules set 2026-11-22, before the backtest. Dropped the same day.

**Idea:** when a liquid ETF drops sharply during the day, buy it and sell the bounce.

## Rules

| | |
|---|---|
| ETFs | SPY, QQQ, IWM, DIA, XLF, XLE, XLK, TLT, GLD, EEM |
| Bars | 15 minutes, 9:30-16:00 New York |
| Filter | Only if yesterday's close is above the 200-day average |
| Entry | Close 2σ below the 20-bar average, filled at the next bar's open |
| Target | Back to the 20-bar average |
| Stop | 1σ below entry |
| Size | 0.5% of capital at risk per trade, max 25% per ETF, no leverage |
| Hours | No entries before 9:45 or after 15:30, flat by the close |
| Costs | 2bp per side, stress test at 4bp |

If a bar hits both the stop and the target, I count the stop. If several ETFs signal at once,
the deepest dip goes first. In practice the 25% cap almost always binds, so the real risk per
trade is 0.05-0.1%.

**Minimum to pass:** Sharpe of 0.5 after costs, and still profitable at 4bp.

## Result: fail

Oct 2016 to Nov 2026, 12,505 trades.

| | Before costs | 2bp | 4bp |
|---|---|---|---|
| Return / yr | -2.3% | -13.7% | -23.8% |
| Sharpe | -0.45 | -2.82 | -4.89 |
| Max drawdown | -27% | -78% | -94% |

![Intraday mean reversion](../results/intraday.png)

- The average trade lost 0.7bp before costs. 56% hit the stop and 31% the target, about what
  you'd get from random prices.
- Turnover was 621x a year, so 2bp per side cost 12.4% a year.
- It lost money after costs in every year and every ETF. Without the 200-day filter it was
  worse (-15.7% a year).

Market makers earn the spread on these bounces. This strategy pays it.
